"""Capture user-reported observations for an exported calibration kit."""

import hashlib
import json
import math
import re
from datetime import date
from pathlib import Path
from tempfile import NamedTemporaryFile

_KIT_ID = re.compile(r"[0-9a-f]{12}")
_PLAN_ID = re.compile(r"[0-9a-f]{64}")
_RECORD = re.compile(r"[0-9a-f]{64}\.json")
_REQUIRED_TEXT = {"printer", "material"}
_OPTIONAL_TEXT = {"material_lot", "slicer", "slicer_version", "print_profile"}


def _read_json(path: Path) -> tuple[bytes, dict]:
    raw = path.read_bytes()
    value = json.loads(raw)
    if not isinstance(value, dict):
        raise ValueError(f"{path.name} must contain a JSON object")
    return raw, value


def _positive_mm(value) -> bool:
    return type(value) in (int, float) and math.isfinite(value) and value > 0


def _optional_bool(value) -> bool:
    return value is None or type(value) is bool


def _present_text(value) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _kit_folder(root: Path, kit_id: str) -> Path:
    if not isinstance(kit_id, str) or not _KIT_ID.fullmatch(kit_id):
        raise ValueError("kit_id must be the 12-character ID from the exported kit")
    folder = root / ".railwaffle" / "calibration" / kit_id
    if folder.resolve() != folder:
        raise PermissionError("calibration results folder redirects outside its managed path")
    return folder


def _manifest_tabs(manifest: dict) -> set[str]:
    parts = manifest.get("parts")
    if not isinstance(parts, list) or any(not isinstance(part, dict) for part in parts):
        raise ValueError("kit manifest is missing its parts")
    gauges = [part.get("tabs_mm") for part in parts if part.get("name") == "GAUGE"]
    if (len(gauges) != 1 or not isinstance(gauges[0], dict) or set(gauges[0]) not in ({"GO", "NO"}, {"NOM"})
            or any(not _positive_mm(width) for width in gauges[0].values())):
        raise ValueError("kit manifest has invalid gauge tabs")
    return set(gauges[0])


def _check_setup(sheet: dict, kit_id: str) -> None:
    if sheet.get("kit_id") != kit_id:
        raise ValueError("worksheet kit_id does not match the kit manifest")
    if any(not _present_text(sheet.get(field)) for field in _REQUIRED_TEXT):
        raise ValueError("record the printer and material")
    if any(sheet.get(field) is not None and not isinstance(sheet[field], str) for field in _OPTIONAL_TEXT):
        raise ValueError("filament lot, slicer, slicer version, and profile must be text or null")
    if sheet.get("orientation") != "flat" or not _positive_mm(sheet.get("nozzle_mm")):
        raise ValueError("record a positive nozzle diameter in mm and flat print orientation")
    measured_on = sheet.get("date")
    try:
        if not isinstance(measured_on, str) or date.fromisoformat(measured_on).isoformat() != measured_on:
            raise ValueError
    except ValueError:
        raise ValueError("record the measurement date as YYYY-MM-DD") from None


def _connector_observations(sheet: dict) -> tuple[dict, list]:
    fit = sheet.get("connector_fit")
    repeatability = sheet.get("repeatability")
    if fit is None and repeatability is None:
        return {}, []
    flags = ("assembles_by_hand", "retains_engagement")
    if (not isinstance(fit, dict) or fit.keys() - {"coupon_plan_id", *flags}
            or not isinstance(fit.get("coupon_plan_id"), str) or not _PLAN_ID.fullmatch(fit["coupon_plan_id"])):
        raise ValueError("connector fit and repeatability need the 64-character coupon plan ID")
    readings = [fit.get(field) for field in flags]
    if any(not _optional_bool(reading) for reading in readings):
        raise ValueError("connector fit observations must be boolean or null")
    fields = {"connector_fit": {"coupon_plan_id": fit["coupon_plan_id"], **dict(zip(flags, readings, strict=True))}}
    if repeatability is not None:
        if not isinstance(repeatability, dict) or set(repeatability) != {"assemblies_attempted", "assemblies_successful"}:
            raise ValueError("record both attempted and successful connector assemblies")
        attempted = repeatability["assemblies_attempted"]
        successful = repeatability["assemblies_successful"]
        if type(attempted) is not int or type(successful) is not int or not (0 <= successful <= attempted and attempted > 0):
            raise ValueError("connector assembly counts must be integers with 0 ≤ successful ≤ attempted and at least one attempt")
        fields["repeatability"] = repeatability
        readings.append(successful)
    return fields, readings


def _observations(sheet: dict, manifest: dict) -> dict:
    deltas = manifest.get("deltas_mm")
    seats = sheet.get("seat_ladder")
    if (not isinstance(deltas, list) or not deltas
            or any(type(delta) not in (float, int) or not math.isfinite(delta) for delta in deltas)
            or not isinstance(seats, list) or len(seats) != len(deltas)):
        raise ValueError("worksheet seat ladder must match the kit deltas")
    observations = []
    readings = []
    for seat, delta in zip(seats, deltas, strict=True):
        if (not isinstance(seat, dict) or type(seat.get("delta_mm")) not in (float, int)
                or seat["delta_mm"] != delta or not isinstance(seat.get("notes", ""), str)
                or any(not _optional_bool(seat.get(field)) for field in ("inserts_by_hand", "rotates"))):
            raise ValueError("seat ladder needs the original deltas, boolean observations, and text notes")
        observations.append({"delta_mm": delta, "inserts_by_hand": seat.get("inserts_by_hand"),
                             "rotates": seat.get("rotates"), "notes": seat.get("notes", "")})
        readings.extend((seat.get("inserts_by_hand"), seat.get("rotates")))
    enters = {f"{tab}_enters" for tab in _manifest_tabs(manifest)}
    gauge = sheet.get("gauge")
    if not isinstance(gauge, dict) or set(gauge) != enters | {"measured_tab_width_mm"}:
        raise ValueError("worksheet gauge fields must match the kit's gauge tabs")
    width = gauge["measured_tab_width_mm"]
    if (any(not _optional_bool(gauge[field]) for field in enters)
            or (width is not None and not _positive_mm(width))):
        raise ValueError("gauge observations must be boolean and the tab width must be positive mm")
    curve = sheet.get("curve_gauge_mm_at_stations")
    if not isinstance(curve, list) or len(curve) != 5 or any(v is not None and not _positive_mm(v) for v in curve):
        raise ValueError("record five curve stations using positive mm readings or null")
    connector, connector_readings = _connector_observations(sheet)
    if all(value is None for value in [*readings, *gauge.values(), *curve, *connector_readings]):
        raise ValueError("record at least one seat, gauge, curve, or connector observation")
    return {"seat_ladder": observations, "gauge": gauge, "curve_gauge_mm_at_stations": curve, **connector}


def _reopen(path: Path) -> dict:
    if path.is_symlink() or path.is_junction() or not path.is_file():
        raise ValueError(f"invalid calibration result {path.name}")
    data, entry = _read_json(path)
    if hashlib.sha256(data).hexdigest() != path.stem:
        raise ValueError(f"calibration result hash differs for {path.name}")
    return dict(entry, result_id=path.stem)


def record(root: Path, manifest_path: Path, measurements_path: Path) -> dict:
    raw_manifest, manifest = _read_json(manifest_path)
    kit_id = manifest.get("kit_id")
    folder = _kit_folder(root, kit_id)
    if any(not _present_text(manifest.get(field)) for field in ("scale", "rail")):
        raise ValueError("kit manifest is missing the scale or rail profile")
    _, sheet = _read_json(measurements_path)
    _check_setup(sheet, kit_id)
    setup_fields = _REQUIRED_TEXT | _OPTIONAL_TEXT | {"nozzle_mm", "orientation", "date"}
    measurements = {field: sheet.get(field) for field in setup_fields}
    measurements.update(_observations(sheet, manifest))
    entry = {"kit_id": kit_id, "source": "user_reported", "scale": manifest["scale"], "rail": manifest["rail"],
             "kit_sha256": hashlib.sha256(raw_manifest).hexdigest(), "measurements": measurements}
    data = (json.dumps(entry, sort_keys=True, indent=2, allow_nan=False) + "\n").encode("utf-8")
    result_id = hashlib.sha256(data).hexdigest()
    destination = folder / f"{result_id}.json"
    if destination.exists() or destination.is_symlink() or destination.is_junction():
        return _reopen(destination)
    folder.mkdir(parents=True, exist_ok=True)
    staged = None
    try:
        with NamedTemporaryFile(dir=folder, delete=False) as stream:
            staged = Path(stream.name)
            stream.write(data)
        staged.replace(destination)
    except PermissionError:
        if not destination.is_file():
            raise
        return _reopen(destination)
    finally:
        if staged is not None:
            staged.unlink(missing_ok=True)
    return dict(entry, result_id=result_id)


def list_results(root: Path, kit_id: str) -> list[dict]:
    entries = [_reopen(path) for path in _kit_folder(root, kit_id).glob("*.json") if _RECORD.fullmatch(path.name)]
    return sorted(entries, key=lambda entry: (entry["measurements"]["date"], entry["result_id"]), reverse=True)


def seat_result(root: Path, kit_id: str, result_id: str, delta_mm: float) -> dict:
    if not isinstance(result_id, str) or not _PLAN_ID.fullmatch(result_id):
        raise ValueError("select a saved calibration result")
    if type(delta_mm) not in (int, float) or not math.isfinite(delta_mm) or delta_mm < 0:
        raise ValueError("the seat gap delta must be zero or positive")
    path = _kit_folder(root, kit_id) / f"{result_id}.json"
    result = _reopen(path)
    if result["kit_id"] != kit_id:
        raise ValueError("calibration result belongs to another kit")
    if not any(seat["delta_mm"] == delta_mm and seat["inserts_by_hand"] is True and seat["rotates"] is False
               for seat in result["measurements"]["seat_ladder"]):
        raise ValueError("select a measured rung that accepts rail by hand without rotation")
    return result


def kit_foot_width(path: Path, result: dict) -> float:
    data, manifest = _read_json(path)
    if hashlib.sha256(data).hexdigest() != result["kit_sha256"]:
        raise ValueError("kit manifest differs from the one recorded with these measurements")
    width = manifest.get("foot_width_mm")
    if not _positive_mm(width):
        raise ValueError("kit manifest has no positive rail foot width")
    return float(width)
