import json
import math
import os
import re
from pathlib import Path
from tempfile import NamedTemporaryFile
from threading import RLock
from urllib.parse import urlsplit

from jsonschema import Draft202012Validator

from railwaffle import REPO_ROOT
from railwaffle.manufacturing.bed import resolve_bed
from railwaffle.manufacturing.printers import DEFAULT_MARGIN_MM

_DATA_ROOT = REPO_ROOT / "engineering-data"
_USER_FILE_LOCK = RLock()


def _validator(root: Path) -> Draft202012Validator:
    schema_path = root / "schemas" / "printer_entry.v1.json"
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    return Draft202012Validator(schema, format_checker=Draft202012Validator.FORMAT_CHECKER)


def _read_entries(path: Path, root: Path) -> list[dict]:
    validator = _validator(root)
    entries = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(entries, list):
        raise ValueError(f"{path.name}: expected an array of printer entries")
    seen = set()
    for index, entry in enumerate(entries):
        label = entry.get("id", index) if isinstance(entry, dict) else index
        _check(validator, entry, label)
        if label in seen:
            raise ValueError(f"printer {label}: duplicate id")
        seen.add(label)
    return entries


def _check(validator: Draft202012Validator, entry: dict, label: str | int) -> None:
    error = next(validator.iter_errors(entry), None)
    if error:
        field = ".".join(map(str, error.absolute_path))
        raise ValueError(f"printer {label}: {field or 'entry'}: {error.message}")
    bed = entry["bed"]
    dimensions = (bed[key] for key in ("x_mm", "y_mm", "diameter_mm", "max_z_mm") if key in bed)
    regions = (bed.get("polygon_mm", []), *bed.get("excluded_regions", []))
    coordinates = (value for region in regions for point in region for value in point)
    controls = (entry["nozzle_mm_default"], entry.get("margin_mm_default", DEFAULT_MARGIN_MM))
    if not all(math.isfinite(value) for value in (*dimensions, *controls, *coordinates)):
        raise ValueError(f"printer {label}: dimensions and coordinates must be finite")
    if entry["verification"] == "verified_manufacturer":
        try:
            url = urlsplit(entry["source"]["url"])
        except ValueError as error:
            raise ValueError(f"printer {label}: invalid manufacturer URL") from error
        if url.scheme not in {"https", "http"} or not url.hostname:
            raise ValueError(f"printer {label}: manufacturer source needs an HTTP(S) URL")


def load(root: Path | None = None) -> list[dict]:
    """Load and validate the shipped printer catalog."""
    root = _DATA_ROOT if root is None else Path(root)
    entries = _read_entries(root / "printer-profiles" / "printers.v1.json", root)
    return sorted(entries, key=lambda entry: (entry["manufacturer"].casefold(), entry["model"].casefold()))


def search(entries: list[dict], query: str) -> list[dict]:
    words = query.casefold().split()
    matches = []
    for entry in entries:
        name = " ".join((entry["manufacturer"], entry["model"], *entry.get("aliases", []))).casefold()
        if all(word in name for word in words):
            matches.append(entry)
    return matches


def to_profile(entry: dict, margin_mm: float | None = None) -> dict:
    """Convert a catalog entry into a printer profile for footprint fit."""
    margin = entry.get("margin_mm_default", DEFAULT_MARGIN_MM) if margin_mm is None else margin_mm
    if not math.isfinite(margin) or margin < 0:
        raise ValueError("printer margin must be finite and non-negative")
    bed = entry["bed"]
    if bed["shape"] == "rect":
        x, y = bed["x_mm"], bed["y_mm"]
        polygon = [[0, 0], [x, 0], [x, y], [0, y]]
    elif bed["shape"] == "circle":
        radius = bed["diameter_mm"] / 2
        angles = (math.tau * index / 64 for index in range(64))
        polygon = [[radius * math.cos(angle), radius * math.sin(angle)] for angle in angles]
    else:
        polygon = bed["polygon_mm"]
    is_user = entry["source"]["type"] == "user"
    prefix = "user" if is_user else "db"
    return {
        "id": f"{prefix}:{entry['id']}",
        "name": f"{entry['manufacturer']} {entry['model']}".strip(),
        "source": "user" if is_user else "database",
        "source_ref": entry["source"],
        "process": entry["process"],
        "nozzle_mm": entry["nozzle_mm_default"],
        "bed": {
            "shape": bed["shape"],
            "polygon_mm": polygon,
            "diameter_mm": bed.get("diameter_mm"),
            "max_z_mm": bed["max_z_mm"],
            "excluded_regions": bed.get("excluded_regions", []),
        },
        "margin_mm": margin,
        "margin_provenance": "user" if margin_mm is not None or "margin_mm_default" in entry else "experimental_user_default",
        "verification": entry["verification"],
    }


def load_user(path: Path) -> list[dict]:
    path = Path(path)
    with _USER_FILE_LOCK:
        if not path.exists():
            return []
        entries = _read_entries(path, _DATA_ROOT)
    for entry in entries:
        if not entry["id"].startswith("user-") or entry["source"]["type"] != "user" or entry["verification"] != "user_defined":
            raise ValueError(f"printer {entry['id']}: expected a user-defined printer")
    return entries


def save_user(path: Path, entry: dict, *, replace_existing: bool = True) -> dict:
    """Save a user-defined profile, optionally replacing a previous entry with the same ID."""
    path = Path(path)
    manufacturer, model = entry.get("manufacturer"), entry.get("model")
    if not isinstance(manufacturer, str) or not isinstance(model, str):
        raise ValueError("printer manufacturer and model must be strings")
    slug = re.sub(r"[^a-z0-9]+", "-", f"{manufacturer} {model}".casefold()).strip("-")
    if not slug:
        raise ValueError("printer manufacturer or model must contain an ASCII letter or digit")
    saved = {
        **entry,
        "id": f"user-{slug}",
        "source": {"type": "user"},
        "values_as_published": None,
        "verification": "user_defined",
        "confidence": "M",
    }
    _check(_validator(_DATA_ROOT), saved, saved["id"])
    resolve_bed(to_profile(saved))
    with _USER_FILE_LOCK:
        previous = load_user(path)
        if not replace_existing and any(current["id"] == saved["id"] for current in previous):
            raise ValueError("A saved printer already uses this name. Choose a new name for the copy.")
        entries = [current for current in previous if current["id"] != saved["id"]]
        entries.append(saved)
        temporary_path = None
        try:
            with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as stream:
                temporary_path = Path(stream.name)
                json.dump(entries, stream, ensure_ascii=False, allow_nan=False, indent=2)
                stream.write("\n")
            os.replace(temporary_path, path)
        finally:
            if temporary_path is not None:
                temporary_path.unlink(missing_ok=True)
    return saved
