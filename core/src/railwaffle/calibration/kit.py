import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Lock

from railwaffle.cad import build
from railwaffle.cad.primitives import Box, from_model
from railwaffle.export.files import export_step_solid, export_stl, export_stl_solid
from railwaffle.generators.track import generate
from railwaffle.manufacturing.printers import fit

DELTAS = (-0.10, -0.05, 0.0, 0.05, 0.10)
PITCH = 10.0
TEXT_HEIGHT_MM, TEXT_DEPTH_MM = 3.0, 0.4
UNVERIFIED = "unverified until measured"
_PUBLISH_LOCK = Lock()


def _box_bounds(primitives):
    corners = [
        (box.x + dx * box.length / 2, box.y + dy * box.width / 2, box.z0 + top * box.height)
        for box in primitives for dx in (-1, 1) for dy in (-1, 1) for top in (0, 1)
    ]
    low = [min(axis) for axis in zip(*corners)]
    high = [max(axis) for axis in zip(*corners)]
    return {"min": low, "max": high, "size": [end - start for start, end in zip(low, high)]}


def _seat_ladder(model):
    params, z, rail = model["params"], model["z"], model["rail"]
    sleeper_length, sleeper_width, sleeper_height = model["sleepers"]["size_mm"]
    centre = model["seats"]["rail_centre_offset_mm"]
    shoulder_width = params["shoulder_width_mm"]
    shoulder_height = params["shoulder_height_mm"]
    nominal = model["seats"]["shoulder_inner_gap_mm"]
    gaps = [rail["foot_width_mm"] + delta for delta in DELTAS]
    if z["base_top"] <= TEXT_DEPTH_MM:
        raise ValueError("the seat ladder strip must be thicker than its 0.4 mm engraving")
    if sleeper_width >= PITCH:
        raise ValueError("calibration sleepers must be narrower than the 10 mm ladder pitch")
    if min(gaps) <= 0 or centre + max(*gaps, nominal) / 2 + shoulder_width > sleeper_length / 2:
        raise ValueError("calibration seat gaps must be positive and the shoulders must fit on the sleepers")

    strip_length = len(DELTAS) * PITCH
    primitives = [Box(strip_length / 2, 0, 0, strip_length, sleeper_length + 10, z["base_top"], 0, "base")]
    labels = []
    for index, (delta, gap) in enumerate(zip(DELTAS, gaps)):
        x = PITCH * (index + 0.5)
        primitives.append(Box(x, 0, z["base_top"], sleeper_width, sleeper_length, sleeper_height, 0, "sleeper"))
        for rail_y, width in ((centre, nominal), (-centre, gap)):
            for direction in (-1, 1):
                y = rail_y + direction * (width + shoulder_width) / 2
                primitives.append(Box(x, y, z["sleeper_top"], sleeper_width, shoulder_width, shoulder_height, 0, "shoulder"))
        labels.append({"text": f"{round(delta * 100):+03d}", "x": x, "y": -(sleeper_length / 2 + 2.5),
                       "z_top": z["base_top"]})
    return {"name": "SEAT", "prims": primitives, "labels": labels, "gaps_mm": gaps,
            "expected_bbox": _box_bounds(primitives),
            "purpose": "Find the seat gap that accepts your rail by hand without rotating."}


def _gauge_bar(reg, model):
    rule_set = model["scale"].get("track_rule_set")
    gauge = model["gauge_mm"]
    gauge_row = None
    if rule_set:
        for row in reg.track_rules(rule_set).values():
            datum = row.get("track_gauge") or {}
            mm = datum.get("mm") or {}
            if "min" in mm and "max" in mm and mm["min"] - 0.05 <= gauge <= mm["max"]:
                gauge_row = datum
                break
    tabs = {"GO": gauge_row["mm"]["min"], "NO": gauge_row["mm"]["max"]} if gauge_row else {"NOM": gauge}
    length, width = 20 * len(tabs) + 10, max(tabs.values()) + 12
    primitives = [Box(length / 2, 0, 0, length, width, 3, 0, "base")]
    labels = []
    for index, (name, tab_width) in enumerate(tabs.items()):
        x = 10 + index * 20
        primitives.append(Box(x, 0, 3, 8, tab_width, 4, 0, "tab"))
        labels.append({"text": f"{name} {tab_width:.2f}", "x": x, "y": 3 - width / 2, "z_top": 3})
    return {"name": "GAUGE", "prims": primitives, "labels": labels, "tabs_mm": tabs,
            "expected_bbox": _box_bounds(primitives), "source": gauge_row["id"] if gauge_row else None,
            "purpose": "Compare railhead spacing with the sourced gauge limits." if gauge_row else
                       "Compare railhead spacing with the nominal gauge."}


def build_kit(reg, raw: dict) -> dict:
    if not isinstance(raw, dict):
        raise ValueError("calibration params must be an object")
    track_params = {key: value for key, value in raw.items()
                    if key not in {"kind", "length_mm", "radius_mm", "angle_deg", "cant_mm", "seat_calibration",
                                   "start_crosslevel_mm", "end_crosslevel_mm",
                                   "tie_plates", "fastener_style", "detail_width_mm", "mounting_holes",
                                   "mounting_hole_mm", "mounting_pair_interval_ties", "mounting_pair_count",
                                   "end_joiner", "joiner_clearance_mm", "joiner_style",
                                   "tie_style", "irregular_ties", "skew_ties", "tie_seed"}
                    and (key != "manufacturing_mode" or value != "fully_printed")}
    model = generate(reg, {**track_params, "kind": "straight", "length_mm": len(DELTAS) * PITCH})
    kit_id = model["param_hash"][:12]
    seat = _seat_ladder(model)
    gauge = _gauge_bar(reg, model)
    radius = model["scale"].get("min_radius_floor_mm") or 2 * model["sleepers"]["size_mm"][0]
    curve = generate(reg, {**track_params, "kind": "curve", "radius_mm": radius, "angle_deg": 15})
    parts = [seat, gauge, {"name": "CURVE", "prims": from_model(curve), "labels": [],
                          "expected_bbox": curve["printed_bbox"],
                          "purpose": f"Measure gauge on a {radius:g} mm radius curve at five stations.",
                          "radius_mm": radius, "angle_deg": 15}]
    for part in parts:
        part["part_id"] = hashlib.sha256(f"{kit_id}{part['name']}".encode()).hexdigest()[:10]
        part["verification"] = UNVERIFIED
    rail = model["rail"]
    manifest = {"kit_id": kit_id, "scale": model["scale"]["id"], "rail": rail["id"],
                "foot_width_mm": rail["foot_width_mm"], "rail_foot_confidence": rail.get("foot_width_semantics_confidence"),
                "deltas_mm": DELTAS, "verification": UNVERIFIED,
                "notes": "" if gauge["source"] else "There is no tolerance band for this scale and gauge.",
                "parts": [{key: value for key, value in part.items() if key != "prims"} for part in parts]}
    return {"kit_id": kit_id, "parts": parts, "manifest": manifest}


def _engrave(solid, labels):
    from build123d import Pos, Text, extrude

    for label in labels:
        face = Text(label["text"], font_size=TEXT_HEIGHT_MM, font="Arial")
        cutter = Pos(label["x"], label["y"], label["z_top"] - TEXT_DEPTH_MM) * extrude(face, amount=TEXT_DEPTH_MM + 0.01)
        engraved = solid - cutter
        if solid.volume - engraved.volume <= 0 or len(engraved.solids()) != 1:
            raise ValueError(f"engraving {label['text']!r} did not produce a single engraved solid")
        solid = engraved
    return solid


def _export_part(part, directory: Path, kit_id: str, printer_profile):
    expected = part["expected_bbox"]
    stem = directory / f"rw_cal_{kit_id}_{part['name']}_{part['part_id']}"
    solid = build.to_build123d(part["prims"])
    if part["labels"]:
        before = solid.volume
        solid = _engrave(solid, part["labels"])
        stl = export_stl_solid(solid, expected, stem.with_suffix(".stl"))
    else:
        stl = export_stl(part["prims"], expected, stem.with_suffix(".stl"))
    step = export_step_solid(solid, expected, stem.with_suffix(".step"))
    if part["labels"]:
        for report in (stl, step):
            report["checks"].update(engraving_depth_mm=TEXT_DEPTH_MM,
                                    engraving_volume_removed_mm3=before - solid.volume)
    (x0, y0, _), (x1, y1, _) = expected["min"], expected["max"]
    footprint = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    bed_fit = fit(footprint, expected["size"][2], printer_profile) if printer_profile else None
    return {"name": part["name"], "part_id": part["part_id"], "verification": part["verification"],
            "exports": [stl, step], "fit": bed_fit}


def _measurements(kit):
    tabs = next(part["tabs_mm"] for part in kit["parts"] if part["name"] == "GAUGE")
    gauge = {f"{tab}_enters": None for tab in tabs}
    gauge["measured_tab_width_mm"] = None
    return {"kit_id": kit["kit_id"], "status": UNVERIFIED, "printer": None, "nozzle_mm": None,
            "material": None, "material_lot": None, "orientation": "flat", "slicer": None,
            "slicer_version": None, "print_profile": None, "date": None,
            "seat_ladder": [{"delta_mm": delta, "inserts_by_hand": None, "rotates": None, "notes": ""} for delta in DELTAS],
            "gauge": gauge, "curve_gauge_mm_at_stations": [None] * 5,
            "connector_fit": None, "repeatability": None}


def _instructions(kit) -> str:
    manifest = kit["manifest"]
    gauge = "Place the NOM tab between the railheads and record whether it enters. " + manifest["notes"]
    if not manifest["notes"]:
        gauge = "GO must enter between the railheads and NO must stop. Measure the printed tabs before using them."
    provenance = " The RP-15.1 letter B interpretation is unverified." if manifest["rail_foot_confidence"] == "M" else ""
    return f"""# RailWaffle calibration kit {kit['kit_id']}

Status is **{UNVERIFIED}**.

1. Open the three STL files in your slicer and print them flat. Use PLA and your normal 0.4 mm nozzle profile. Record the printer, nozzle, filament lot, slicer version, and process preset in `MEASUREMENTS_TEMPLATE.json`.
2. SEAT. Test rail profile `{manifest['rail']}` in each labelled seat. The design uses a rail foot of {manifest['foot_width_mm']:.3f} mm.{provenance} Record which gaps accept the rail by hand without rotation.
3. GAUGE. Turn the bar so the tabs face the track. {gauge}
4. CURVE. Fit both rails and measure the inside spacing between railheads with calipers at five stations. Record the readings in order from end A to end B.
5. Optional connector check. Export the connector coupon separately from the Workshop's Manufacturing plan. Print it flat using the worksheet's print setup. Copy the coupon plan ID from the coupon's `ASSEMBLY.md` into `connector_fit` as `coupon_plan_id`. Record `assembles_by_hand` and `retains_engagement` as true, false, or null for untested. In `repeatability` record integer counts as `assemblies_attempted` and `assemblies_successful`. Count each assembly against the same fit and engagement criteria.
"""


def export_kit(reg, raw: dict, out_dir: Path, printer_profile: dict | None = None) -> dict:
    kit = build_kit(reg, raw)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=out_dir) as staging:
        directory = Path(staging)
        results = [_export_part(part, directory, kit["kit_id"], printer_profile) for part in kit["parts"]]
        reports = [report for part in results for report in part["exports"]]
        if not all(report["ok"] for report in reports):
            for report in reports:
                if report["ok"]:
                    report.update(ok=False, errors=["kit not written because another file failed verification"])
        else:
            (directory / "kit.json").write_text(json.dumps(kit["manifest"], indent=2), encoding="utf-8")
            (directory / "PRINT_AND_TEST.md").write_text(_instructions(kit), encoding="utf-8")
            with _PUBLISH_LOCK:
                measurements = out_dir / "MEASUREMENTS_TEMPLATE.json"
                if measurements.exists() and json.loads(measurements.read_text(encoding="utf-8"))["kit_id"] != kit["kit_id"]:
                    raise ValueError("output directory contains measurements for a different kit")
                for artifact in directory.iterdir():
                    artifact.replace(out_dir / artifact.name)
                if not measurements.exists():
                    with measurements.open("x", encoding="utf-8") as stream:
                        json.dump(_measurements(kit), stream, indent=2)
        for report in reports:
            report["path"] = str(out_dir / Path(report["path"]).name)
    return {"kit_id": kit["kit_id"], "parts": results, "out_dir": str(out_dir)}
