"""Build service-facing plans and publish complete, verified packages."""

import hashlib
import json
import math
from dataclasses import asdict, dataclass, replace
from pathlib import Path
from tempfile import TemporaryDirectory
from time import sleep

from railwaffle import GENERATOR_VERSION
from railwaffle.cad.primitives import Box, primitive_payload
from railwaffle.export.files import export_step, export_step_solid, export_stl, export_stl_solid, needs_flat_check
from railwaffle.manufacturing.bed import Bed, placement_candidates, resolve_bed
from railwaffle.manufacturing.commercial_adapter import CommercialAdapter
from railwaffle.manufacturing.connectors import (
    DEFAULT_JOINER_CLEARANCE_MM, ConnectorProvenance, ConnectorSpec, PrintableGeometry, SegmentGeometry, build_connector_coupon,
    finite_number, validate_connector,
)
from railwaffle.manufacturing.grade_supports import CurvedGradeSupport, GradeSupport, plan_curved_grade_supports, plan_grade_supports
from railwaffle.manufacturing.packing import ManufacturingPlan, PlatePlacement, choose_plan, reposition_plan
from railwaffle.manufacturing.segmentation import SegmentationOptions, plan_segmentation
from railwaffle.manufacturing.turnout import TurnoutBase, rail_guide
from railwaffle.manufacturing.vertical_track import VerticalProfile, VerticalTrack, build_vertical_track

SCHEMA = "railwaffle.manufacturing/1"
ALGORITHM = "rw-manufacturing/1"
ExportGeometry = PrintableGeometry | GradeSupport | CurvedGradeSupport | VerticalTrack | TurnoutBase | CommercialAdapter


def _canonical(value) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def _fingerprint(value) -> str:
    return hashlib.sha256(_canonical(value).encode()).hexdigest()


def _geometry_fingerprint(geometry) -> str:
    data = asdict(geometry)
    data.pop("requires_flat")
    return _fingerprint(data)


def _object(value, name: str) -> dict:
    if not isinstance(value, dict):
        raise ValueError(f"{name} must be an object")
    return value.copy()


def _millimetres(value):
    return float(value) if finite_number(value) else value


def _connector(raw: dict) -> ConnectorSpec:
    fields = _object(raw, "connector")
    if fields.get("style") == "top_slot":
        fields.setdefault("clearance_mm", DEFAULT_JOINER_CLEARANCE_MM)
    if fields.get("provenance") is not None:
        provenance = _object(fields["provenance"], "connector provenance")
        if provenance.get("nozzle_mm") is not None:
            provenance["nozzle_mm"] = _millimetres(provenance["nozzle_mm"])
        fields["provenance"] = ConnectorProvenance(**provenance)
    for key in ("tongue_width_mm", "tongue_length_mm", "height_mm", "clearance_mm"):
        if key in fields:
            fields[key] = _millimetres(fields[key])
    return ConnectorSpec(**fields)


def _provenance(connector: ConnectorSpec) -> dict | None:
    if connector.provenance is None:
        return None
    return {key: value for key, value in asdict(connector.provenance).items() if value is not None}


def _options(raw: dict) -> SegmentationOptions:
    fields = _object(raw, "options")
    if "connector" in fields:
        fields["connector"] = _connector(fields["connector"])
    for key in ("cut_stations_mm", "preferred_stations_mm", "protected_intervals_mm"):
        if key not in fields:
            continue
        values = fields[key]
        if not isinstance(values, list):
            raise ValueError(f"{key} must be an array")
        if key == "protected_intervals_mm":
            if any(not isinstance(pair, list) or len(pair) != 2 for pair in values):
                raise ValueError("protected_intervals_mm must contain pairs")
            fields[key] = tuple(tuple(map(_millimetres, pair)) for pair in values)
        else:
            fields[key] = tuple(map(_millimetres, values))
    for key in ("min_segment_mm", "max_segment_mm", "allowance_mm"):
        if key in fields:
            fields[key] = _millimetres(fields[key])
    if fields.get("material") is not None and (
        not isinstance(fields["material"], str) or not fields["material"].strip()
    ):
        raise ValueError("material must be a non-empty string")
    return SegmentationOptions(**fields)


def _placement_list(raw: list) -> list[PlatePlacement]:
    if not isinstance(raw, list):
        raise ValueError("placements must be an array")
    placements = []
    for item in raw:
        data = _object(item, "placement")
        data.pop("reserved_rect", None)
        if not isinstance(data.get("part_id"), str):
            raise ValueError("placement part_id must be a string")
        if isinstance(data.get("translation_mm"), list):
            data["translation_mm"] = tuple(map(_millimetres, data["translation_mm"]))
        if "rotation_deg" in data:
            data["rotation_deg"] = _millimetres(data["rotation_deg"])
        placements.append(PlatePlacement(**data))
    return placements


def _bounds(geometry: ExportGeometry) -> dict:
    bounds = geometry.expected_bounds
    return {"min": bounds.min_mm, "max": bounds.max_mm,
            "size": tuple(hi - lo for lo, hi in zip(bounds.min_mm, bounds.max_mm))}


def _preview(geometry: PrintableGeometry) -> dict:
    if geometry.slots:
        vertices, triangles = geometry.solid().tessellate(0.05, 0.15)
        return {"mesh": {"vertices": [tuple(vertex) for vertex in vertices], "triangles": triangles}}
    return {"primitives": [primitive_payload(primitive) for primitive in geometry.positives]}


def _part(part: SegmentGeometry, preview: bool) -> dict:
    segment = part.segment
    data = {"id": part.id, "local_bounds": _bounds(part.geometry), "assembly_pose": segment.pose._asdict(),
            "station_range_mm": segment.station_range_mm, "endpoints": [asdict(end) for end in segment.endpoints],
            "connectors": [{"endpoint_id": end.endpoint_id, "role": end.role} for end in part.ends]}
    if preview:
        data["preview"] = _preview(part.geometry)
    return data


@dataclass(frozen=True)
class PlanningRequest:
    source_hash: str | None
    printer: dict
    bed: Bed
    options: SegmentationOptions
    plan: ManufacturingPlan | None
    findings: tuple[dict, ...]
    integral_rails: bool = False

    @property
    def plan_id(self) -> str | None:
        if self.plan is None:
            return None
        bed_limits = asdict(self.bed)
        del bed_limits["description"]
        return _fingerprint({
            "generator": GENERATOR_VERSION, "algorithm": ALGORITHM, "source_hash": self.source_hash,
            "printer_limits": bed_limits, "options": asdict(self.options),
            "parts": [(part.id, _geometry_fingerprint(part.geometry)) for part in self.plan.parts],
            "placement_method": self.plan.placement_method,
            "placements": [asdict(pose) for plate in self.plan.plates for pose in plate.placements],
        })

    def payload(self, *, preview: bool = True) -> dict:
        plan = self.plan
        payload = {
            "schema": SCHEMA, "plan_id": self.plan_id, "source_hash": self.source_hash,
            "printer": self.printer, "bed": asdict(self.bed), "options": asdict(self.options),
            "parts": [_part(part, preview) for part in plan.parts] if plan else [],
            "joints": [dict(asdict(joint), id=_fingerprint(joint.endpoint_ids)[:16])
                       for joint in plan.joints] if plan else [],
            "plates": [asdict(plate) for plate in plan.plates] if plan else [],
            "findings": self.findings, "placement_method": plan.placement_method if plan else None,
        }
        if self.integral_rails:
            payload["manufacturing_mode"] = "fully_printed"
        return payload

    def with_placements(self, placements: list) -> "PlanningRequest":
        if self.plan is None:
            return self
        plan, findings = reposition_plan(self.plan, self.bed, _placement_list(placements))
        if findings:
            return replace(self, plan=None, findings=(*self.findings, *findings))
        return replace(self, plan=plan)

    def require_id(self, plan_id: str) -> None:
        if self.plan is None:
            reasons = "; ".join(f"{finding.get('code', finding.get('rule_id'))}: {finding['why']}"
                                for finding in self.findings)
            raise ValueError(f"manufacturing plan cannot be exported or edited: {reasons}")
        if not isinstance(plan_id, str) or self.plan_id != plan_id:
            raise ValueError("manufacturing plan is stale; recalculate or supply its validated placements")


def prepare(generated: dict, printer: dict, raw_options: dict) -> PlanningRequest:
    bed = resolve_bed(printer)
    options = _options(raw_options)
    model = generated["model"]
    # Segmentation replaces the source's single-part bed-fit finding.
    findings = tuple(f for f in generated["findings"] if f["rule_id"] != "MFG-001")
    if model is None:
        return PlanningRequest(None, printer, bed, options, None, findings)
    result = plan_segmentation(model, bed, options)
    plan = choose_plan(result.candidates, bed, options) if result.candidates else None
    return PlanningRequest(model["param_hash"], printer, bed, options, plan, (*findings, *result.findings),
                           integral_rails=model["rails"].get("integral", False))


def export_formats(formats: list[str]) -> tuple[str, ...]:
    if not isinstance(formats, list) or not formats or any(fmt not in ("stl", "step") for fmt in formats):
        raise ValueError("formats must be a non-empty array of stl or step")
    if len(formats) != len(set(formats)):
        raise ValueError("formats must be unique")
    return tuple(sorted(formats))


def export_plan(request: PlanningRequest, formats: tuple[str, ...], target: Path) -> dict:
    manifest = dict(request.payload(preview=False), kind="track", algorithm=ALGORITHM, generator=GENERATOR_VERSION,
                    calibration=_provenance(request.options.connector), formats=formats)
    geometries = {part.id: part.geometry for part in request.plan.parts}
    return _publish(manifest, geometries, target)


def export_grade_supports(model: dict, printer: dict | None, formats: tuple[str, ...], target: Path, *,
                          start_end: str, start_mm: float, end_mm: float, bench_mm: float,
                          count: int, run_mm: float) -> dict:
    if start_end not in ("A", "B"):
        raise ValueError("Support placement must start at track end A or B")
    if model["centerline"]["kind"] == "curve":
        supports, curve_mount = plan_curved_grade_supports(model, start_end, start_mm, end_mm, bench_mm, count, run_mm)
        horizontal = curve_mount["horizontal_chord_mm"]
    else:
        supports, horizontal = plan_grade_supports(model, start_mm, end_mm, bench_mm, count, run_mm)
        curve_mount = None
    bed = resolve_bed(printer) if printer is not None else None
    geometries = {f"support-{i:02d}": support for i, support in enumerate(supports, 1)}
    plates = []
    for i, (part_id, support) in enumerate(geometries.items()):
        if bed is None:
            break
        x0, y0, _ = support.expected_bounds.min_mm
        x1, y1, top = support.expected_bounds.max_mm
        envelope = Box((x0 + x1) / 2, (y0 + y1) / 2, 0, x1 - x0, y1 - y0, top, 0, "grade_support_bounds")
        pose = next(placement_candidates((envelope,), bed, 0), None)
        if pose is None:
            raise ValueError(f"{part_id} does not fit the usable size of the selected printer")
        plates.append({"plate_index": i, "placements": [dict(asdict(pose), plate_index=i, part_id=part_id)]})
    manifest = {
        "schema": SCHEMA, "kind": "grade_supports", "algorithm": "rw-grade-supports/1",
        "source_hash": model["param_hash"], "printer": printer, "formats": formats,
        "start_end": start_end, "rail_elevations_mm": [start_mm, end_mm], "benchwork_elevation_mm": bench_mm,
        "horizontal_run_mm": horizontal, "installed_grade_percent": 100 * ((end_mm - start_mm) / horizontal),
        "parts": [{"id": part_id, "local_bounds": _bounds(support), **asdict(support)}
                  for part_id, support in geometries.items()],
        "plates": plates,
    }
    if curve_mount is not None:
        manifest["curve_mount"] = curve_mount
    manifest["plan_id"] = _fingerprint(manifest)
    return _publish(manifest, geometries, target)


def export_vertical_transition(model: dict, profile: VerticalProfile, printer: dict | None,
                               formats: tuple[str, ...], target: Path, station: float) -> dict:
    geometry = build_vertical_track(model, profile)
    bounds = geometry.expected_bounds
    part_id = "vertical-transition"
    plates = []
    if printer is not None:
        y0, y1 = bounds.min_mm[1], bounds.max_mm[1]
        x0, x1 = geometry.base_limits
        envelope = Box((x0 + x1) / 2, (y0 + y1) / 2, 0,
                       x1 - x0, y1 - y0, bounds.max_mm[2], 0, "vertical_transition_bounds")
        pose = next(placement_candidates((envelope,), resolve_bed(printer), 0), None)
        if pose is None:
            raise ValueError("Vertical transition does not fit the usable size of the selected printer")
        plates.append({"plate_index": 0, "placements": [dict(asdict(pose), plate_index=0, part_id=part_id)]})
    manifest = {
        "schema": SCHEMA, "kind": "vertical_transition", "algorithm": "rw-vertical-transition/1",
        "source_hash": model["param_hash"], "printer": printer, "formats": formats,
        "profile": asdict(profile), "station_range_mm": [station, station + profile.length_mm],
        "rail_end_mm": profile.rail_height(profile.length_mm),
        "base_end_relief_mm": [geometry.base_limits[0], profile.length_mm - geometry.base_limits[1]],
        "gauge_mm": model["gauge_mm"],
        "rail_profile_id": model["rail"]["id"],
        "parts": [{"id": part_id, "local_bounds": _bounds(geometry)}], "plates": plates,
    }
    manifest["plan_id"] = _fingerprint(manifest)
    return _publish(manifest, {part_id: geometry}, target)


def export_adapter(adapter: CommercialAdapter, plan: dict, printer: dict | None,
                   formats: tuple[str, ...], target: Path) -> dict:
    part_id = "commercial-adapter"
    plates = []
    if printer is not None:
        envelope = Box(adapter.length_mm / 2, 0, 0, adapter.length_mm, adapter.width_mm,
                       adapter.expected_bounds.max_mm[2], 0, "adapter_bounds")
        pose = next(placement_candidates((envelope,), resolve_bed(printer), 0), None)
        if pose is None:
            raise ValueError("The adapter does not fit the selected printer")
        plates.append({"plate_index": 0, "placements": [dict(asdict(pose), plate_index=0, part_id=part_id)]})
    manifest = {
        "schema": SCHEMA, "kind": "commercial_adapter", "algorithm": "rw-commercial-adapter/1",
        "experimental": True, "geometry": plan, "formats": formats, "printer": printer, "plates": plates,
        "parts": [{"id": part_id, "local_bounds": _bounds(adapter)}],
    }
    manifest["plan_id"] = _fingerprint(manifest)
    return _publish(manifest, {part_id: adapter}, target)


def export_coupon(connector: dict, printer: dict, target: Path) -> dict:
    spec = _connector(connector)
    bed = resolve_bed(printer)
    material = spec.provenance.material if spec.provenance else None
    validate_connector(spec, bed, material)
    geometries = build_connector_coupon(spec)
    fit = []
    for index, (part_id, geometry) in enumerate(geometries.items()):
        pose = next(placement_candidates(geometry.positives, bed, 0), None)
        if pose is None:
            raise ValueError(f"coupon {part_id} does not fit the usable bed")
        fit.append({"plate_index": index, "placements": [dict(asdict(pose), plate_index=index, part_id=part_id)]})
    manifest = {
        "schema": SCHEMA, "kind": "connector_coupon", "algorithm": ALGORITHM,
        "printer": printer, "bed": asdict(bed), "connector": asdict(spec), "calibration": _provenance(spec),
        "parts": [{"id": part_id, "local_bounds": _bounds(geometry)} for part_id, geometry in geometries.items()],
        "plates": fit, "joints": [], "formats": ("step", "stl"),
    }
    manifest["plan_id"] = _fingerprint(manifest)
    return _publish(manifest, geometries, target)


def export_turnout(base: TurnoutBase | PrintableGeometry, plan: dict, printer: dict | None,
                   formats: tuple[str, ...], target: Path) -> dict:
    integrated = "frog" in plan
    part_id = "integrated-turnout" if integrated else "turnout-base"
    plates = []
    if printer is not None:
        parts = base.positives if integrated else base.primitives
        pose = next(placement_candidates(parts, resolve_bed(printer), 0), None)
        if pose is None:
            raise ValueError("The whole turnout base does not fit the selected printer")
        plates.append({"plate_index": 0, "placements": [dict(asdict(pose), plate_index=0, part_id=part_id)]})
    guide = rail_guide(plan)
    manifest = {
        "schema": SCHEMA, "kind": "turnout_integrated" if integrated else "turnout_base",
        "algorithm": "rw-turnout-integrated/1" if integrated else "rw-turnout-base/1",
        "experimental": True, "geometry": plan, "printer": printer, "formats": formats, "plates": plates,
        "parts": [{"id": part_id, "local_bounds": _bounds(base)}],
        "guide_sha256": hashlib.sha256(guide).hexdigest(),
    }
    manifest["plan_id"] = _fingerprint(manifest)
    return _publish(manifest, {part_id: base}, target, guide=guide)


def export_frog_coupon(coupon: PrintableGeometry, plan: dict, printer: dict | None,
                       formats: tuple[str, ...], target: Path) -> dict:
    part_id = "frog-coupon"
    plates = []
    if printer is not None:
        pose = next(placement_candidates(coupon.positives, resolve_bed(printer), 0), None)
        if pose is None:
            raise ValueError("The frog coupon does not fit the selected printer")
        plates.append({"plate_index": 0, "placements": [dict(asdict(pose), plate_index=0, part_id=part_id)]})
    manifest = {
        "schema": SCHEMA, "kind": "turnout_frog_coupon", "algorithm": "rw-frog-coupon/1",
        "experimental": True, "geometry": plan, "printer": printer, "formats": formats, "plates": plates,
        "parts": [{"id": part_id, "local_bounds": _bounds(coupon)}],
    }
    manifest["plan_id"] = _fingerprint(manifest)
    return _publish(manifest, {part_id: coupon}, target)


def _assembly(manifest: dict) -> str:
    lines = ["# Assembly", "", f"Package plan ID: `{manifest['plan_id']}`", ""]
    if manifest["kind"] == "track":
        if manifest.get("manufacturing_mode") == "fully_printed":
            lines.extend(["The two rails are part of the print. No metal rail is required.", ""])
        lines.extend(["## Assembly order and orientation", "",
                      "Use the local +X tangent to align each part. Poses below use the source track coordinates.", ""])
        for part in manifest["parts"]:
            pose = part["assembly_pose"]
            start, stop = part["station_range_mm"]
            lines.append(f"- `{part['id']}` spans {start:g} to {stop:g} mm. Place its local origin at "
                         f"({pose['x']:g}, {pose['y']:g}) mm and rotate {math.degrees(pose['heading']):g}° about +Z.")
        for joint in manifest["joints"]:
            left, right = joint["endpoint_ids"]
            lines.append(f"- Seam `{joint['id']}` at {joint['station_mm']:g} mm mates `{left}` to `{right}` "
                         f"({joint['connector']['style']}, {joint['verification']}).")
    elif manifest["kind"] == "grade_supports":
        start = manifest["start_end"]
        stop = "B" if start == "A" else "A"
        curve = manifest.get("curve_mount")
        if curve is None:
            lines.extend(["Print each riser on its flat underside. Dry-fit the straight before gluing its base to the sloped tops.", "",
                          f"Measure horizontally from the projection of track base end {start} onto the benchwork. "
                          f"Point each riser's local +X toward end {stop}. The installed distance between the ends is "
                          f"{manifest['horizontal_run_mm']:.3f} mm.", ""])
            for part in manifest["parts"]:
                lines.append(f"- `{part['id']}` center at {part['center_from_start_mm']:.3f} mm. Top height is "
                             f"{part['near_height_mm']:.3f} mm at the {start}-facing edge and "
                             f"{part['far_height_mm']:.3f} mm at the {stop}-facing edge.")
        else:
            lines.extend(["Print each riser on its flat underside. Dry-fit the curve before gluing it to the sloped tops.", "",
                          f"Set the benchwork origin at the projection of track base end {start}. The +X axis points along the "
                          f"horizontal chord toward end {stop}, and +Y points left when facing that way. Align each riser's +X "
                          f"with the chord. The installed chord measures {curve['horizontal_chord_mm']:.3f} mm.", "",
                          f"The tilted curve meets the planned rail-center heights at the ends. Both end grades are "
                          f"{curve['endpoint_grade_percent']:.3f}% in the travel direction. The grade ranges from "
                          f"{curve['grade_range_percent'][0]:.3f}% to {curve['grade_range_percent'][1]:.3f}%. "
                          f"The maximum height difference between rail centers is {curve['max_crosslevel_mm']:.3f} mm. "
                          "Check the grade and cross-level where the curve meets adjoining track.", ""])
            for part in manifest["parts"]:
                x, y = part["center_xy_mm"]
                lines.append(f"- `{part['id']}` local origin at ({x:.3f}, {y:.3f}) mm on the benchwork. "
                             f"Top height there is {part['center_height_mm']:.3f} mm.")
        if not manifest["plates"]:
            lines.extend(["", "Printer fit was not checked because no printer was selected."])
    elif manifest["kind"] == "vertical_transition":
        start, stop = manifest["station_range_mm"]
        profile = manifest["profile"]
        relief_a, relief_b = manifest["base_end_relief_mm"]
        lines.extend([f"Replace route stations {start:g}–{stop:g} mm with this part. Shorten the adjoining "
                      f"straights by {profile['length_mm'] / 2:g} mm of horizontal run on each side of the original joint.", "",
                      "Print flat and orient local +X in the route's travel direction. Mount it on the specified "
                      "benchwork datum and fit continuous metal rail through the easement.", "",
                      f"Plastic end relief is {relief_a:.3f} mm at the near end and {relief_b:.3f} mm at the far end. "
                      "Position local X = 0 at the start station, referenced to the rail tops.", "",
                      f"Rail reference heights run from {profile['rail_start_mm']:.3f} to {manifest['rail_end_mm']:.3f} mm, "
                      f"with grades {profile['start_grade_percent']:g}% and {profile['end_grade_percent']:g}% at the ends.", "",
                      "Check rail fit and wheel travel on a physical sample before installing it."])
        if not manifest["plates"]:
            lines.extend(["", "Printer fit was not checked because no printer was selected."])
    elif manifest["kind"] == "turnout_base":
        plan = manifest["geometry"]
        lines.extend([
            f"Experimental {plan['hand']}-hand No. {plan['frog_number']:g} handlaying base.",
            "", "Print the base flat. Print `RAIL_GUIDE.svg` at 100% (1:1) and verify the 50 mm scale bar. "
            "Use a large sheet or tile the guide at actual size. The lines mark the inner edges of the railheads.",
            "", f"The theoretical frog is {plan['frog_mm'][0]:.3f} mm from the inlet along the straight route. "
            f"The diverging tangent is {plan['frog_angle_deg']:.3f}° from the straight route.",
            "", "Fit the metal rails and supply the switch points, frog, guard rails, throw mechanism and electrical isolation. "
            "Verify track and check gauge, flangeways, rail fit, and running clearance on a physical build.",
        ])
        if not manifest["plates"]:
            lines.extend(["", "Printer fit was not checked because no printer was selected."])
    elif manifest["kind"] == "commercial_adapter":
        plan = manifest["geometry"]
        low, high = plan["rail_top_end_heights_mm"]
        lines.extend([
            "Experimental straight adapter for separate metal rails.",
            "", "Print flat. A is at X = 0. B is at the opposite end. Place both adjoining track pieces on the same bench datum.",
            "", f"Rail tops above the bed are {low:.4f} mm at A and {high:.4f} mm at B. "
                f"Use {plan['gauge_mm']:.4f} mm gauge and {plan['peak_grade_percent']:.3f}% peak grade.",
            "", f"Each rail-foot gap is {plan['seat_gap_mm']:.4f} mm. Each joiner recess runs "
                f"{plan['joiner_relief_mm']:g} mm inboard and sits {plan['joiner_depth_mm']:g} mm below the rail seat.",
            "", "Fit continuous metal rails to the seats and use separate compatible rail joiners. Confirm rail fit, "
                "check railhead alignment across both joints, and roll a test wheelset through both directions.",
        ])
        if not manifest["plates"]:
            lines.extend(["", "Printer fit was not checked because no printer was selected."])
    elif manifest["kind"] == "turnout_integrated":
        plan = manifest["geometry"]
        frog = plan["frog"]
        guards = frog["guards"]
        lines.extend([
            f"Experimental {plan['hand']}-hand No. {plan['frog_number']:g} integrated turnout.",
            "", "Print flat. Print `RAIL_GUIDE.svg` at 100% (1:1) and verify its 50 mm scale bar. "
                "Shaded areas mark the printed railheads. Fit metal rail to the unshaded approaches and exits.",
            "", f"Use rail profile `{plan['rail_profile_id']}`. The printed running surface is "
                f"{plan['rail_top_mm']:.4f} mm above the bed. The theoretical frog is at X = {plan['frog_mm'][0]:.3f} mm.",
            "", f"Both routes have frog gap {frog['flangeway_mm']:.4f} mm, check gauge {guards['check_gauge_mm']:.4f} mm, "
                f"and span {guards['span_mm']:.4f} mm. Check these at the parallel faces after printing. "
                "The wing and guard ends widen beyond the working gaps.",
            "", "Fit switch points, a throwbar, and any electrical pickups or isolation required for your layout. "
                "Before fitting it into a layout, check the running surfaces with a track gauge and roll a test wheelset "
                "through both routes in both directions.",
        ])
    elif manifest["kind"] == "turnout_frog_coupon":
        plan = manifest["geometry"]
        guards = plan.get("guards")
        lines.extend([
            f"Experimental {plan['hand']}-hand No. {plan['frog_number']:g} frog coupon for {plan['scale_id']}.",
            "", "Print with the flat coupon base on the bed. Keep the slicer at 100% scale.",
            "", f"Each straight flangeway has a nominal width of {plan['flangeway_mm']:.4f} mm "
            f"and a nominal depth of {plan['depth_mm']:.4f} mm. Measure across the parallel channel walls "
            "away from the crossing and truncated nose, then measure down from the running surface.",
            "", "The coupon origin is the theoretical frog. The wings and clipped nose test printed clearances. "
            + ("An operational build requires wing flares, switch hardware and wheel testing."
               if guards else "An operational build requires separate guard rails, wing flares, stock rails and wheel testing."),
        ])
        if guards:
            lines.extend([
                "", f"On both routes, track gauge G is {guards['track_gauge_mm']:.4f} mm, "
                f"check gauge C is {guards['check_gauge_mm']:.4f} mm, and span S is {guards['span_mm']:.4f} mm. "
                f"The guard gap F2 is {guards['guard_gap_mm']:.4f} mm. "
                f"Each guard opens to {guards['mouth_mm']:.4f} mm at an {guards['flare_angle_deg']:g}° flare.",
                "", "Measure at the parallel faces of each guard. Check the two routes separately with an NMRA gauge.",
            ])
        lines.extend(["", f"[NMRA S-3.2 reference]({plan['datum']['source']})"])
    else:
        lines.append("Print the tongue and socket flat. Slide the tongue into the socket and record the measured fit.")
    lines.extend(["", "## Slicer handoff", "",
                  "Import one format per part into your slicer. Files use each part's local coordinates. "
                  "To reproduce the layout, rotate around the local origin about +Z and then apply the XY translation "
                  "recorded for each part and plate in `manufacturing.json`.", ""])
    return "\n".join(lines)


def _sha256(path: Path) -> str:
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def _existing(package: Path, expected: dict, names: dict, assembly_hash: str) -> dict:
    try:
        if package.is_symlink() or package.is_junction():
            raise ValueError("package directory redirects elsewhere")
        manifest_path = package / "manufacturing.json"
        assembly_path = package / "ASSEMBLY.md"
        guide_hash = expected.get("guide_sha256")
        guide_path = package / "RAIL_GUIDE.svg"
        expected_names = {*names, manifest_path.name, assembly_path.name}
        if guide_hash:
            expected_names.add(guide_path.name)
        if set(p.name for p in package.iterdir()) != expected_names:
            raise ValueError("package file list differs")
        if any(p.is_symlink() or not p.is_file() for p in package.iterdir()):
            raise ValueError("package contains an unexpected file type")
        if guide_hash and _sha256(guide_path) != guide_hash:
            raise ValueError("rail guide content hash differs")
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        files = manifest.pop("files")
        if _canonical(manifest) != _canonical(expected):
            raise ValueError("manifest does not match the recomputed package")
        if _sha256(assembly_path) != assembly_hash or len(files) != len(names):
            raise ValueError("assembly or output file list differs")
        seen = set()
        for file in files:
            name = file["file"]
            if name in seen or names.get(name) != (file["part_id"], file["format"]):
                raise ValueError("manifest file list differs")
            report = file["verification"]
            if (report["ok"] is not True or report["errors"] or report["path"] != name
                or report["format"] != file["format"] or _sha256(package / name) != file["sha256"]):
                raise ValueError(f"file verification or content hash differs for {name}")
            seen.add(name)
        return dict(manifest, files=files)
    except (OSError, TypeError, KeyError, ValueError, AttributeError) as error:
        raise ValueError(f"conflicting or corrupt manufacturing package at {package}: {error}") from error


def _verified_files(folder: Path, geometries: dict[str, ExportGeometry], formats: tuple[str, ...]) -> list[dict]:
    files = []
    for part_id, geometry in geometries.items():
        solid = geometry.solid() if geometry.requires_flat or geometry.slots else None
        solid_checks = {"flat": True} if solid is not None and (
            geometry.requires_flat or needs_flat_check(geometry.positives)
        ) else {}
        for fmt in formats:
            name = f"{part_id}.{fmt}"
            path = folder / name
            if solid is None:
                exporter = export_stl if fmt == "stl" else export_step
                report = exporter(geometry.positives, _bounds(geometry), path)
            else:
                exporter = export_stl_solid if fmt == "stl" else export_step_solid
                report = exporter(solid, _bounds(geometry), path, **solid_checks)
            if not report["ok"]:
                raise ValueError(f"verification failed for {name}: {'; '.join(report['errors'])}")
            report["path"] = name
            files.append({"part_id": part_id, "format": fmt, "file": name,
                          "sha256": _sha256(path), "verification": report})
    return files


def _publish(manifest: dict, geometries: dict[str, ExportGeometry], target: Path, *, guide: bytes | None = None) -> dict:
    formats = manifest["formats"]
    package = target / f"rw_{manifest['kind']}_{manifest['plan_id']}_{'-'.join(formats)}"
    names = {f"{part}.{fmt}": (part, fmt) for part in geometries for fmt in formats}
    assembly = _assembly(manifest).encode()
    assembly_hash = hashlib.sha256(assembly).hexdigest()
    manifest["assembly_sha256"] = assembly_hash
    if package.exists() or package.is_symlink() or package.is_junction():
        existing = _existing(package, manifest, names, assembly_hash)
        return {"package_dir": str(package), "manifest": existing, "reused": True}

    with TemporaryDirectory(prefix=".rw-stage-", dir=target) as staging:
        folder = Path(staging) / "package"
        folder.mkdir()
        files = _verified_files(folder, geometries, formats)
        complete = dict(manifest, files=files)
        (folder / "ASSEMBLY.md").write_bytes(assembly)
        if guide is not None:
            (folder / "RAIL_GUIDE.svg").write_bytes(guide)
        (folder / "manufacturing.json").write_text(
            json.dumps(complete, indent=2, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8", newline="\n",
        )
        # A short-lived Windows handle can deny the rename after all writers have closed.
        for delay in (0.025, 0.05, 0.1, 0.2, 0.4, None):
            try:
                folder.rename(package)
                break
            except OSError as error:
                if package.exists() or package.is_symlink() or package.is_junction():
                    existing = _existing(package, manifest, names, assembly_hash)
                    return {"package_dir": str(package), "manifest": existing, "reused": True}
                if delay is None or getattr(error, "winerror", None) != 5:
                    raise
                sleep(delay)
    return {"package_dir": str(package), "manifest": complete, "reused": False}
