import hashlib
import json
import math
import os
import platform
import uuid
from functools import lru_cache
from importlib.metadata import version as _v
from pathlib import Path
from tempfile import TemporaryDirectory

from railwaffle import GENERATOR_VERSION, __version__
from railwaffle.calibration import results as calibration_results
from railwaffle.cad import handoff, returns, solidcraft
from railwaffle.cad.cant import BankedTrack
from railwaffle.cad.primitives import from_model, has_fastening, has_integral_rails, primitive_payload
from railwaffle.catalog import repeat
from railwaffle.catalog.commercial import measured_profile
from railwaffle.catalog.store import Catalog
from railwaffle.data.registry import Registry
from railwaffle.export.files import export_step, export_step_solid, export_stl, export_stl_solid
from railwaffle.generators.track import EXPERIMENTAL_KEYS, INNER_RADIUS_MARGIN_MM, GeometryInvalid, generate
from railwaffle.geometry.path import Arc, Line, offset_point
from railwaffle.geometry.transition import Transition
from railwaffle.logs import get_logger, log_event
from railwaffle.manufacturing import delivery, printer_db, printers
from railwaffle.manufacturing.commercial_adapter import build_adapter
from railwaffle.manufacturing.connectors import fastened_track
from railwaffle.manufacturing.frog import build_frog_coupon, frog_reference
from railwaffle.manufacturing.tie_jig import TieJigOptions, build_tie_jig
from railwaffle.manufacturing.turnout import build_integrated_turnout, build_turnout
from railwaffle.manufacturing.vertical_track import VerticalProfile
from railwaffle.validation.findings import apply_overrides, evaluate, from_invalid, statuses

_log = get_logger("service")


@lru_cache(maxsize=1)
def registry() -> Registry:
    return Registry.load()


def project_root() -> Path:
    return Path(os.environ.get("RW_PROJECT_ROOT", Path.home() / "Documents" / "RailWaffle")).resolve()


def safe_out_dir(out_dir: str) -> Path:
    if not isinstance(out_dir, str) or not out_dir.strip():
        raise ValueError("out_dir must be a non-empty path")
    root, target = project_root(), Path(out_dir).resolve()
    if target != root and root not in target.parents:
        raise PermissionError(f"{target} is outside the project folder {root}")
    target.mkdir(parents=True, exist_ok=True)
    return target


def _calibration_json(value: str, parameter: str) -> Path:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{parameter} must be a project-local JSON file")
    path = Path(value).resolve()
    if project_root() not in path.parents:
        raise PermissionError(f"{parameter} is outside the project folder")
    if path.suffix.lower() != ".json" or not path.is_file():
        raise ValueError(f"{parameter} must be an existing JSON file")
    return path


def calibration_record(manifest_path: str, measurements_path: str) -> dict:
    from railwaffle.calibration import results

    manifest = _calibration_json(manifest_path, "manifest_path")
    measurements = _calibration_json(measurements_path, "measurements_path")
    return results.record(project_root(), manifest, measurements)


def calibration_list_results(kit_id: str) -> list[dict]:
    from railwaffle.calibration import results

    return results.list_results(project_root(), kit_id)


def _same_label(first, second) -> bool:
    return isinstance(first, str) and isinstance(second, str) and first.strip().casefold() == second.strip().casefold()


def _seat_evidence(reference: dict, model: dict, printer: dict | None) -> dict:
    fields = {"kit_id", "result_id", "delta_mm", "foot_width_mm"}
    if not isinstance(reference, dict) or reference.keys() != fields:
        raise ValueError("invalid seat calibration reference")
    delta = reference["delta_mm"]
    saved = calibration_results.seat_result(project_root(), reference["kit_id"], reference["result_id"], delta)
    if ("custom" in (saved["scale"], saved["rail"])
            or (saved["scale"], saved["rail"]) != (model["scale"]["id"], model["rail"]["id"])
            or reference["foot_width_mm"] != model["rail"]["foot_width_mm"]):
        raise ValueError("choose seat measurements for this named scale and rail profile")
    if model["params"]["seat_clearance_mm"] != delta / 2:
        raise ValueError("seat clearance differs from its measured rung; remove or reapply the calibration")
    setup = saved["measurements"]
    if printer is not None and (printer.get("id") == "custom" or setup["nozzle_mm"] != printer["nozzle_mm"]
                                or not any(_same_label(setup["printer"], printer.get(field)) for field in ("id", "name"))):
        raise ValueError("select the named printer profile and nozzle recorded in the seat measurements")
    return {key: setup[key] for key in ("printer", "nozzle_mm", "material", "print_profile")}


def calibration_apply_seat(params: dict, printer: dict, material: str, kit_id: str, result_id: str,
                           delta_mm: float, manifest_path: str) -> dict:
    if not isinstance(params, dict):
        raise ValueError("params must be an object")
    profile = _required_printer(printer)
    saved = calibration_results.seat_result(project_root(), kit_id, result_id, delta_mm)
    foot_width = calibration_results.kit_foot_width(_calibration_json(manifest_path, "manifest_path"), saved)
    if not _same_label(material, saved["measurements"]["material"]):
        raise ValueError("material must match the saved seat measurements")
    reference = {"kit_id": kit_id, "result_id": result_id, "delta_mm": float(delta_mm), "foot_width_mm": foot_width}
    applied = dict(params, seat_clearance_mm=delta_mm / 2, seat_calibration=reference)
    generated = _generate_track(applied, profile, preview=False)
    if generated["model"] is None:
        raise ValueError("calibrated geometry is invalid: " + generated["findings"][0]["what"])
    return {"params": applied}


def meta() -> dict:
    return {"version": __version__, "generator": GENERATOR_VERSION, "rpc": "railwaffle.rpc/1",
            "python": platform.python_version(),
            "deps": {d: _v(d) for d in ("build123d", "manifold3d", "trimesh")}, "project_root": str(project_root())}


def scale_list() -> list:
    return list(registry().scales.values())


def rail_profile_list() -> list:
    return list(registry().rail_profiles.values())


def _user_printers_path() -> Path:
    return project_root() / "printers.user.json"


def _summary(e: dict) -> str:
    b = e["bed"]
    if b["shape"] == "rect":
        size = f"{b['x_mm']:g} × {b['y_mm']:g}"
    elif b["shape"] == "circle":
        size = f"Ø{b['diameter_mm']:g}"
    else:
        xs, ys = zip(*b["polygon_mm"])
        size = f"{max(xs) - min(xs):g} × {max(ys) - min(ys):g}"
    return f"{size} × {b['max_z_mm']:g} mm"


def printer_list() -> list:
    """Database printers first, then the user's saved printers, then the local Bambu Studio presets, then custom."""
    out = [{"id": f"db:{e['id']}", "name": f"{e['manufacturer']} {e['model']}", "manufacturer": e["manufacturer"],
            "aliases": e.get("aliases", []), "bed": _summary(e), "verification": e["verification"], "source": "database"}
           for e in printer_db.load()]
    out += [{"id": f"user:{e['id']}", "name": f"{e['manufacturer']} {e['model']}", "manufacturer": e["manufacturer"],
             "aliases": [], "bed": _summary(e), "verification": "user_defined", "source": "user"}
            for e in printer_db.load_user(_user_printers_path())]
    root = printers.bambu_root()
    if root:
        out += [{**m, "manufacturer": "From your Bambu Studio", "aliases": [], "bed": "",
                 "verification": "slicer_import_unverified", "source": "slicer_import"}
                for m in printers.list_bambu_machines(root)]
    out.append({"id": "custom", "name": "Custom printer…", "manufacturer": "", "aliases": [], "bed": "",
                "verification": "user_defined", "source": "user"})
    return out


def printer_save_user(entry: dict, replace_existing: bool = True) -> dict:
    if not isinstance(entry, dict) or not isinstance(replace_existing, bool):
        raise ValueError("entry must be an object and replace_existing must be a boolean")
    path = _user_printers_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    return printer_db.save_user(path, entry, replace_existing=replace_existing)


def _number(value, name: str) -> float:
    if type(value) not in (int, float) or not math.isfinite(value):
        raise ValueError(f"{name} must be a finite number")
    return float(value)


def geometry_transition(length_mm: float, start_curvature_per_mm: float, end_curvature_per_mm: float,
                        gauge_mm: float, base_width_mm: float, rail_top_z: float, rail_profile_id: str,
                        sample_count: int = 65) -> dict:
    from railwaffle.geometry.transition import Transition, preview

    path = Transition(length_mm, start_curvature_per_mm, end_curvature_per_mm)
    return preview(path, gauge_mm=_number(gauge_mm, "gauge_mm"), base_width_mm=_number(base_width_mm, "base_width_mm"),
                   rail_top_z=_number(rail_top_z, "rail_top_z"), rail_profile_id=rail_profile_id,
                   sample_count=sample_count, margin_mm=INNER_RADIUS_MARGIN_MM)


def printer_get(printer: dict | None) -> dict | None:
    if printer is None:
        return None
    if not isinstance(printer, dict) or not isinstance(printer.get("id"), str) or not printer["id"]:
        raise ValueError("printer must be an object with an id")
    pid = printer["id"]
    margin = printer.get("margin_mm")
    if margin is not None:
        margin = _number(margin, "margin_mm")
        if margin < 0:
            raise ValueError("margin_mm must be non-negative")
    if pid.startswith(("db:", "user:")):
        kind, key = pid.split(":", 1)
        pool = printer_db.load() if kind == "db" else printer_db.load_user(_user_printers_path())
        entry = next((e for e in pool if e["id"] == key), None)
        if entry is None:
            raise KeyError(f"unknown printer {pid}")
        return printer_db.to_profile(entry, margin)
    if pid == "custom":
        fields = ("x_mm", "y_mm", "z_mm", "nozzle_mm")
        dimensions = [_number(printer.get(name), name) for name in fields]
        if any(value <= 0 for value in dimensions):
            raise ValueError("custom printer dimensions and nozzle diameter must be positive")
        profile = printers.custom_profile(*dimensions)
        profile["margin_provenance"] = "experimental_user_default"
        return _with_margin(profile, margin)
    if pid.startswith("bambu:"):
        root = printers.bambu_root()
        if root is None:
            raise KeyError("Bambu Studio profiles not found on this computer")
        try:
            profile = printers.bambu_profile(root, pid.split(":", 1)[1])
        except ValueError as error:
            raise KeyError(f"Bambu Studio profile unavailable: {pid}") from error
        return _with_margin(profile, margin)
    raise KeyError(f"unknown printer {pid}")


def _with_margin(profile: dict, margin: float | None) -> dict:
    if margin is not None:
        profile.update(margin_mm=margin, margin_provenance="user")
    return profile


def _preview(model: dict) -> dict:
    banked = BankedTrack(model) if model.get("cant") else None
    if banked or has_fastening(model):
        solid = banked.solid() if banked else fastened_track(model).geometry.solid()
        vertices, faces = solid.tessellate(0.05, 0.15)
        preview = {"primitives": [], "mesh": {"vertices": [tuple(vertex) for vertex in vertices], "triangles": faces}}
    else:
        preview = {"primitives": [primitive_payload(p) for p in from_model(model)]}
    if has_integral_rails(model):
        return dict(preview, rails=[])
    cl, rail = model["centerline"], model["rail"]
    if cl["kind"] == "transition":
        path = Transition.from_centerline(cl)
    else:
        path = Line(cl["length_mm"]) if cl["kind"] == "straight" else Arc(cl["radius_mm"], cl["angle_rad"])
    n = max(2, int(cl["length_mm"] // 2) + 2)
    seat_height = model["z"]["sleeper_top"]
    rails = []
    for side, sgn in (("left", 1), ("right", -1)):
        d = sgn * model["seats"]["rail_centre_offset_mm"]
        pts = []
        for i in range(n):
            station = cl["length_mm"] * (i / (n - 1))
            pose = path.pose_at(station)
            pts.append(banked.profile.at(station).point(pose, 0, d, seat_height) if banked
                       else [*offset_point(pose, d), seat_height])
        rails.append({"side": side, "points": pts, "head_width_mm": rail["head_width_mm"],
                      "height_mm": rail["height_mm"], "preview_only": True})
    return dict(preview, rails=rails)


def track_generate(params: dict, printer: dict | None = None, overrides: list | None = None) -> dict:
    return _generate_track(params, printer_get(printer), overrides)


def _generate_track(params: dict, prof: dict | None, overrides: list | None = None, *, preview: bool = True) -> dict:
    if not isinstance(params, dict) or params.get("kind") not in ("straight", "curve", "transition"):
        raise ValueError("params must specify kind as straight, curve or transition")
    for name in (*EXPERIMENTAL_KEYS, "length_mm", "radius_mm", "angle_deg"):
        if params.get(name) is not None:
            _number(params[name], name)
    for group, required, optional in (
        ("custom_scale", ("ratio", "model_gauge_mm"), ("prototype_gauge_mm",)),
        ("custom_rail", ("height_mm", "head_width_mm", "foot_width_mm"), ()),
    ):
        custom = params.get(group)
        if custom is None:
            continue
        if not isinstance(custom, dict):
            raise ValueError(f"{group} must be an object")
        for name in (*required, *optional):
            if name in optional and custom.get(name) is None:
                continue
            if _number(custom.get(name), f"{group}.{name}") <= 0:
                raise ValueError(f"{group}.{name} must be positive")
    if overrides is not None and (not isinstance(overrides, list) or any(
        not isinstance(override, dict) or
        not isinstance(override.get("rule_id", ""), str) or
        not isinstance(override.get("reason") or "", str)
        for override in overrides
    )):
        raise ValueError("overrides must be an array of objects with string rule IDs and reasons")
    job = uuid.uuid4().hex[:12]
    reg = registry()
    try:
        model = generate(reg, params)
    except GeometryInvalid as e:
        f = [from_invalid(e)]
        log_event(_log, "generate_invalid", job_id=job, rule=e.rule_id)
        return {"model": None, "findings": f, "statuses": statuses(f, prof is not None), "fit": None,
                "preview": None, "overrides_rejected": []}
    fit = printers.fit(model["footprint"], model["printed_bbox"]["size"][2], prof) if prof else None
    reference = params.get("seat_calibration")
    evidence = _seat_evidence(reference, model, prof) if reference is not None else None
    findings = evaluate(reg, model, prof, fit)
    findings, rejected = apply_overrides(findings, overrides or [])
    st = statuses(findings, prof is not None)
    log_event(_log, "generate", job_id=job, param_hash=model["param_hash"], statuses=st)
    result = {"model": model, "findings": findings, "statuses": st, "fit": fit, "preview": _preview(model) if preview else None,
              "overrides_rejected": rejected}
    if evidence is not None:
        result["seat_calibration_setup"] = evidence
    return result


def track_export(params: dict, formats: list[str], out_dir: str, printer: dict | None = None, *,
                 tie_jig_clearance_mm: float | None = None, tie_jig_stock_mm: list[float] | None = None,
                 tie_jig_options: dict | None = None) -> dict:
    exporters = {"stl": export_stl, "step": export_step}
    if not isinstance(formats, list) or not formats or any(fmt not in ("stl", "step") for fmt in formats):
        raise ValueError("formats must be a non-empty array of stl or step")
    if len(formats) != len(set(formats)):
        raise ValueError("formats must be unique")
    if (tie_jig_stock_mm is not None or tie_jig_options is not None) and tie_jig_clearance_mm is None:
        raise ValueError("wood stock dimensions and jig options require a tie jig export")
    profile = printer_get(printer)
    res = _generate_track(params, profile, preview=False)
    if res["model"] is None:
        raise ValueError("geometry is invalid: " + res["findings"][0]["what"])
    m = res["model"]
    target = safe_out_dir(out_dir)
    bounds = m["printed_bbox"]
    if tie_jig_clearance_mm is None:
        if m.get("cant"):
            solid = BankedTrack(m).solid()
        else:
            solid = fastened_track(m).geometry.solid() if has_fastening(m) else None
        stem = f"rw_{m['scale']['id']}_{m['centerline']['kind']}_{m['param_hash'][:8]}"
    else:
        if m.get("cant"):
            raise ValueError("Set cant and cross-level to zero to export a wooden tie jig")
        clearance = float(_number(tie_jig_clearance_mm, "tie_jig_clearance_mm"))
        stock = m["sleepers"]["size_mm"] if tie_jig_stock_mm is None else tie_jig_stock_mm
        if not isinstance(stock, (list, tuple)) or len(stock) != 3:
            raise ValueError("tie jig stock needs length, width and thickness in mm")
        length, width, thickness = (_number(value, f"wood tie {dimension}") for value, dimension in
                                    zip(stock, ("length", "width", "thickness"), strict=True))
        if min(length, width, thickness) <= 0:
            raise ValueError("wood tie dimensions must be positive")
        measured = (length, width, thickness)
        options = TieJigOptions.read(tie_jig_options)
        solid, bounds = build_tie_jig(m, measured, clearance, profile, options)
        jig_key = hashlib.sha256(f"tie-jig/2:{m['param_hash']}:{measured}:{clearance.hex()}:{options}".encode()).hexdigest()[:8]
        stem = f"rw_tie_jig_{m['scale']['id']}_{m['centerline']['kind']}_{jig_key}"
    prims = from_model(m) if solid is None else None
    solid_exporters = {"stl": export_stl_solid, "step": export_step_solid}
    exports = []
    with TemporaryDirectory(dir=target) as staging:
        for fmt in formats:
            destination = target / f"{stem}.{fmt}"
            temporary_path = Path(staging) / destination.name
            report = (exporters[fmt](prims, bounds, temporary_path) if solid is None else
                      solid_exporters[fmt](solid, bounds, temporary_path, flat=True))
            if report["ok"]:
                temporary_path.replace(destination)
            report["path"] = str(destination)
            exports.append(report)
    return {"exports": exports, "statuses": res["statuses"], "param_hash": m["param_hash"]}


def _required_printer(printer: dict) -> dict:
    profile = printer_get(printer)
    if profile is None:
        raise ValueError("select a printer for manufacturing")
    return profile


def _manufacturing_request(params: dict, printer: dict, options: dict) -> delivery.PlanningRequest:
    profile = _required_printer(printer)
    # Use one resolved profile for both the source checks and the manufacturing bed.
    generated = _generate_track(params, profile, preview=False)
    setup = generated.get("seat_calibration_setup")
    if setup is not None and (not isinstance(options, dict) or not _same_label(options.get("material"), setup["material"])):
        raise ValueError("enter the material recorded in the seat calibration for this manufacturing plan")
    return delivery.prepare(generated, profile, options)


def manufacturing_plan(params: dict, printer: dict, options: dict) -> dict:
    return _manufacturing_request(params, printer, options).payload()


def manufacturing_place(params: dict, printer: dict, options: dict, plan_id: str, placements: list,
                        previous_placements: list | None = None) -> dict:
    request = _manufacturing_request(params, printer, options)
    if previous_placements is not None:
        request = request.with_placements(previous_placements)
    request.require_id(plan_id)
    return request.with_placements(placements).payload()


def manufacturing_export(params: dict, printer: dict, options: dict, plan_id: str, formats: list[str],
                         out_dir: str, placements: list | None = None) -> dict:
    selected = delivery.export_formats(formats)
    request = _manufacturing_request(params, printer, options)
    if placements is not None:
        request = request.with_placements(placements)
    request.require_id(plan_id)
    return delivery.export_plan(request, selected, safe_out_dir(out_dir))


def manufacturing_connector_coupon(connector: dict, printer: dict, out_dir: str) -> dict:
    return delivery.export_coupon(connector, _required_printer(printer), safe_out_dir(out_dir))


def _turnout(scale_id: str, hand: str, frog_number: float):
    if not isinstance(scale_id, str) or scale_id not in registry().scales:
        raise ValueError("Choose a named scale for the turnout base")
    return build_turnout(registry().scales[scale_id], hand, frog_number)


def turnout_generate(scale_id: str, hand: str, frog_number: float) -> dict:
    plan = _turnout(scale_id, hand, frog_number)[1]
    return dict(plan, frog_reference=frog_reference(scale_id))


def turnout_export(scale_id: str, hand: str, frog_number: float, formats: list[str], out_dir: str,
                   printer: dict | None = None) -> dict:
    base, plan = _turnout(scale_id, hand, frog_number)
    return delivery.export_turnout(base, plan, printer_get(printer), delivery.export_formats(formats), safe_out_dir(out_dir))


def turnout_frog_export(scale_id: str, hand: str, frog_number: float, formats: list[str], out_dir: str,
                        printer: dict | None = None, flangeway_mm: float | None = None, depth_mm: float | None = None,
                        guarded: bool = False) -> dict:
    plan = _turnout(scale_id, hand, frog_number)[1]
    coupon, detail = build_frog_coupon(plan, flangeway_mm, depth_mm, guarded=guarded)
    return delivery.export_frog_coupon(coupon, detail, printer_get(printer), delivery.export_formats(formats),
                                       safe_out_dir(out_dir))


def _integrated_turnout(scale_id: str, hand: str, frog_number: float, flangeway_mm: float | None):
    reg = registry()
    if not isinstance(scale_id, str) or scale_id not in reg.scales:
        raise ValueError("Choose a named scale for the integrated turnout")
    scale = reg.scales[scale_id]
    rail = reg.rail_profiles[scale["experimental_defaults"]["rail_profile"]]
    return build_integrated_turnout(scale, hand, frog_number, rail, flangeway_mm)


def turnout_integrated_generate(scale_id: str, hand: str, frog_number: float,
                                 flangeway_mm: float | None = None) -> dict:
    _, plan = _integrated_turnout(scale_id, hand, frog_number, flangeway_mm)
    return dict(plan, frog_reference=frog_reference(scale_id))


def turnout_integrated_export(scale_id: str, hand: str, frog_number: float, formats: list[str], out_dir: str,
                               printer: dict | None = None, flangeway_mm: float | None = None) -> dict:
    geometry, plan = _integrated_turnout(scale_id, hand, frog_number, flangeway_mm)
    return delivery.export_turnout(geometry, plan, printer_get(printer), delivery.export_formats(formats), safe_out_dir(out_dir))


def manufacturing_grade_supports(params: dict, out_dir: str, formats: list[str], start_end: str,
                                 start_mm: float, end_mm: float, bench_mm: float, count: int, run_mm: float,
                                 printer: dict | None = None) -> dict:
    selected = delivery.export_formats(formats)
    result = _generate_track(params, None, preview=False)
    if result["model"] is None:
        raise ValueError("geometry is invalid: " + result["findings"][0]["what"])
    return delivery.export_grade_supports(
        result["model"], printer_get(printer), selected, safe_out_dir(out_dir), start_end=start_end,
        start_mm=_number(start_mm, "start rail elevation"), end_mm=_number(end_mm, "end rail elevation"),
        bench_mm=_number(bench_mm, "benchwork elevation"), count=count, run_mm=_number(run_mm, "support length"),
    )


def manufacturing_vertical_transition(params: dict, out_dir: str, formats: list[str], length_mm: float,
                                      rail_start_mm: float, start_grade_percent: float, end_grade_percent: float,
                                      benchwork_mm: float, station_mm: float = 0, printer: dict | None = None) -> dict:
    selected = delivery.export_formats(formats)
    profile = VerticalProfile(_number(length_mm, "transition length"), _number(rail_start_mm, "start rail height"),
                              _number(start_grade_percent, "start grade"), _number(end_grade_percent, "end grade"),
                              _number(benchwork_mm, "benchwork elevation"))
    station = _number(station_mm, "start station")
    if station < 0 or not math.isfinite(station + profile.length_mm):
        raise ValueError("Transition stations must be nonnegative and finite")
    if not isinstance(params, dict) or params.get("kind") != "straight":
        raise ValueError("Printable vertical transitions require a straight track design")
    result = _generate_track({**params, "length_mm": profile.length_mm}, None, preview=False)
    if result["model"] is None:
        raise ValueError("geometry is invalid: " + result["findings"][0]["what"])
    return delivery.export_vertical_transition(result["model"], profile, printer_get(printer), selected,
                                               safe_out_dir(out_dir), station)


def _catalog() -> Catalog:
    root = project_root()
    path = (root / ".railwaffle" / "catalog.sqlite3").resolve()
    if root not in path.parents:
        raise PermissionError("the catalog database is outside the project folder")
    return Catalog(path)


def commercial_record(manufacturer: str, family: str, component: str, scale_id: str, source: str,
                      uncertainty_mm: float, dimensions: dict, uncertainty_deg: float | None = None,
                      sku: str | None = None) -> dict:
    if not isinstance(scale_id, str) or scale_id not in registry().scales:
        raise ValueError("Choose a named scale for the measured profile")
    profile = measured_profile(manufacturer=manufacturer, family=family, component=component, scale_id=scale_id,
                               source=source, uncertainty_mm=uncertainty_mm, dimensions=dimensions,
                               uncertainty_deg=uncertainty_deg, sku=sku)
    return _catalog().record_commercial(profile)


def commercial_list() -> list[dict]:
    return _catalog().list_commercial()


def commercial_adapter_export(start_profile_id: str, end_profile_id: str, formats: list[str], out_dir: str, *,
                               length_mm: float = 100, max_grade_percent: float = 2, seat_clearance_mm: float = 0.1,
                               joiner_relief_mm: float = 3, joiner_depth_mm: float = 0.6,
                               printer: dict | None = None) -> dict:
    catalog = _catalog()
    start, end = catalog.get_commercial(start_profile_id), catalog.get_commercial(end_profile_id)
    scales = registry().scales
    first, second = scales[start["scale_id"]], scales[end["scale_id"]]
    if first["model_gauge_mm"] != second["model_gauge_mm"]:
        raise ValueError("Choose profiles in the same nominal track gauge")
    geometry, plan = build_adapter(start, end, first["experimental_defaults"], length_mm=length_mm,
                                   max_grade_percent=max_grade_percent, seat_clearance_mm=seat_clearance_mm,
                                   joiner_relief_mm=joiner_relief_mm, joiner_depth_mm=joiner_depth_mm)
    return delivery.export_adapter(geometry, plan, printer_get(printer), delivery.export_formats(formats),
                                   safe_out_dir(out_dir))


def catalog_save_track(params: dict, name: str | None = None, asset_id: str | None = None,
                       overrides: list | None = None) -> dict:
    generated = track_generate(params, overrides=overrides)
    if generated["model"] is None:
        raise ValueError("geometry is invalid: " + generated["findings"][0]["what"])
    if generated["overrides_rejected"]:
        raise ValueError("resolve refused track overrides before saving the asset")
    snapshot = {"params": params, "generator": GENERATOR_VERSION, **generated}
    return _catalog().save(generated["model"]["param_hash"], snapshot, name=name, asset_id=asset_id)


def catalog_get(asset_id: str, revision: int | None = None) -> dict:
    return _catalog().get(asset_id, revision)


def layout_save(name: str, snapshot: dict, layout_id: str | None = None, revision: int | None = None) -> dict:
    return _catalog().save_layout(name, snapshot, layout_id, revision)


def layout_get(layout_id: str) -> dict:
    return _catalog().get_layout(layout_id)


def layout_list() -> list[dict]:
    return _catalog().list_layouts()


def layout_reference_import(filename: str, content: str) -> dict:
    return _catalog().import_layout_reference(filename, content)


def layout_reference_view(filename: str, sha256: str, page: int) -> dict:
    return _catalog().view_layout_reference(filename, sha256, page)


def catalog_list(details: bool = False) -> list[dict]:
    return _catalog().list(details)


def catalog_history(asset_id: str) -> list[dict]:
    return _catalog().history(asset_id)


def catalog_geometry(asset_id: str, revision: int) -> list[dict]:
    return _catalog().geometry(asset_id, revision)


def catalog_set_production(asset_id: str, revision: int, package_id: str) -> dict:
    return _catalog().set_production(asset_id, revision, package_id)


def catalog_get_stock(asset_id: str, revision: int, package_id: str) -> dict:
    return _catalog().stock(asset_id, revision, package_id)


def catalog_set_stock(asset_id: str, revision: int, package_id: str, on_hand: int) -> dict:
    if type(on_hand) is not int or not 0 <= on_hand <= 2**31 - 1:
        raise ValueError("on_hand must be a whole number from 0 to 2147483647")
    return _catalog().stock(asset_id, revision, package_id, on_hand=on_hand)


def catalog_attach_geometry(asset_id: str, revision: int, printer: dict, options: dict, plan_id: str,
                            formats: list[str], placements: list | None = None) -> dict:
    selected = delivery.export_formats(formats)
    if type(revision) is not int or revision < 1:
        raise ValueError("revision must be a positive integer")
    catalog = _catalog()
    record = catalog.get(asset_id, revision)
    if record["snapshot"].get("cad"):
        raise ValueError("an externally edited revision uses its stored STEP and cannot be regenerated")
    request = _manufacturing_request(record["snapshot"]["params"], printer, options)
    if request.source_hash != record["source_hash"]:
        raise ValueError("the saved source is stale against the current generator")
    if placements is not None:
        request = request.with_placements(placements)
    request.require_id(plan_id)
    plan_key = f"{plan_id}:{','.join(selected)}"
    previous = catalog.matching_geometry(asset_id, revision, plan_key)
    if previous is not None:
        return previous
    with TemporaryDirectory(prefix="catalog-geometry-", dir=catalog.path.parent) as staging:
        exported = delivery.export_plan(request, selected, Path(staging))
        return catalog.attach(asset_id, revision, plan_key, Path(exported["package_dir"]), exported["manifest"])


def catalog_plan_order(items: list, printer: dict, material: str, allowance_mm: float = 0.5,
                       filament_diameter_mm: float = 1.75, use_inventory: bool = False) -> dict:
    plan, _ = repeat.prepare(_catalog(), items, _required_printer(printer), material, allowance_mm, filament_diameter_mm,
                             use_inventory=use_inventory)
    return plan


def catalog_export_order(items: list, printer: dict, material: str, order_id: str, out_dir: str,
                         allowance_mm: float = 0.5, filament_diameter_mm: float = 1.75, use_inventory: bool = False) -> dict:
    plan, meshes = repeat.prepare(_catalog(), items, _required_printer(printer), material, allowance_mm, filament_diameter_mm,
                                  use_inventory=use_inventory)
    if plan["order_id"] != order_id:
        raise ValueError("repeat-print order is stale; recalculate before exporting")
    if not plan["parts"]:
        raise ValueError("stock covers this order; there is nothing to print")
    return repeat.export(plan, meshes, safe_out_dir(out_dir))


def cad_solidcraft_status() -> dict:
    return solidcraft.status()


def _project_step(step_path: str) -> Path:
    if not isinstance(step_path, str) or not step_path.strip():
        raise ValueError("step_path must be a project-local STEP file")
    path = Path(step_path).resolve()
    if project_root() not in path.parents:
        raise PermissionError("STEP file is outside the project folder")
    if path.suffix.lower() not in (".step", ".stp") or not path.is_file():
        raise ValueError("step_path must be an existing STEP file")
    return path


def cad_solidcraft_measure(step_path: str) -> dict:
    path = _project_step(step_path)
    executable = solidcraft.discover()
    if executable is None:
        raise ValueError("SolidCraft is unavailable; set SOLIDCRAFT_CLI or add solidcraft-cli to PATH")
    return solidcraft.measure_step(executable, path)


def cad_solidcraft_to_native(step_path: str, out_dir: str) -> dict:
    from railwaffle.cad.solidcraft_mcp import transfer

    return transfer(_project_step(step_path), safe_out_dir(out_dir), to_native=True)


def cad_solidcraft_to_step(design_path: str, out_dir: str) -> dict:
    from railwaffle.cad.solidcraft_mcp import transfer

    if not isinstance(design_path, str) or not design_path.strip():
        raise ValueError("design_path must be a project-local SolidCraft file")
    path = Path(design_path).resolve()
    if project_root() not in path.parents:
        raise PermissionError("SolidCraft file is outside the project folder")
    if path.suffix.lower() not in (".sc", ".solidcraft") or not path.is_file():
        raise ValueError("design_path must be an existing SolidCraft file")
    return transfer(path, safe_out_dir(out_dir), to_native=False)


def _cad_package(catalog: Catalog, asset_id: str, revision: int, package_id: str) -> dict:
    package = next((item for item in catalog.geometry(asset_id, revision) if item["package_id"] == package_id), None)
    if package is None:
        raise KeyError("verified package for this revision")
    return package


def cad_export_catalog_step(asset_id: str, revision: int, package_id: str, out_dir: str,
                            part_id: str | None = None) -> dict:
    if part_id is not None and (not isinstance(part_id, str) or not part_id.strip()):
        raise ValueError("part_id must be a non-empty string")
    catalog = _catalog()
    package = _cad_package(catalog, asset_id, revision, package_id)
    files = [item for item in package["files"] if item["role"] == "step" and
             (part_id is None or item["part_id"] == part_id)]
    if len(files) != 1:
        raise ValueError("choose one part with a verified STEP in this package")
    file, = files
    data = catalog.blobs.read(file["sha256"])
    path, reused = handoff.export_copy(safe_out_dir(out_dir), file["sha256"], data)
    return {"asset_id": asset_id, "revision": revision, "package_id": package_id, "part_id": file["part_id"],
            "sha256": file["sha256"], "path": str(path), "reused": reused}


def _cad_return(catalog: Catalog, asset_id: str, revision: int, package_id: str, step_path: str, staging: Path):
    path = _project_step(step_path)
    record = catalog.get(asset_id, revision)
    if record["snapshot"].get("cad"):
        raise ValueError("select the original procedural revision for a STEP return")
    package = _cad_package(catalog, asset_id, revision, package_id)
    manifest = json.loads(catalog.blobs.read(package_id))
    steps = [item for item in package["files"] if item["role"] == "step"]
    if len(steps) != 1 or len(manifest["parts"]) != 1 or manifest["joints"]:
        raise ValueError("STEP return requires a whole-track package with one STEP and no manufacturing seams")
    key = {"asset_id": asset_id, "revision": revision, "package_id": package_id}
    comparison = returns.review(catalog.blobs.read(steps[0]["sha256"]), path.read_bytes(), manifest, key, staging)
    return record, manifest, comparison


def cad_review_return(asset_id: str, revision: int, package_id: str, step_path: str) -> dict:
    catalog = _catalog()
    with TemporaryDirectory(prefix="cad-review-") as folder:
        _, _, comparison = _cad_return(catalog, asset_id, revision, package_id, step_path, Path(folder))
        return comparison.report


def cad_import_return(asset_id: str, revision: int, package_id: str, step_path: str, review_id: str,
                      acknowledge_connection_changes: bool = False) -> dict:
    if type(acknowledge_connection_changes) is not bool:
        raise ValueError("acknowledge_connection_changes must be a boolean")
    catalog = _catalog()
    with TemporaryDirectory(prefix="cad-return-") as folder:
        staging = Path(folder)
        record, source_manifest, comparison = _cad_return(catalog, asset_id, revision, package_id, step_path, staging)
        report = comparison.report
        if review_id != report["review_id"]:
            raise ValueError("the STEP or its validation changed; review the return again")
        if report["connection_status"] == "review_required" and not acknowledge_connection_changes:
            raise ValueError("acknowledge the changed connection geometry before saving the return")
        target = staging / "package"
        target.mkdir()
        manifest = comparison.write_package(source_manifest, target)
        snapshot = dict(record["snapshot"], cad={
            "origin": "externally_edited", "source_revision": revision, "source_package_id": package_id,
            "parameters_historical": True, "validation": report, "mesh": comparison.mesh,
            "connection_changes_acknowledged": report["connection_status"] == "review_required",
        })
        return catalog.save_return(asset_id, snapshot, target, manifest)
