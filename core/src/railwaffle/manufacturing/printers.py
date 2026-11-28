import json
import math
import os
from pathlib import Path

from railwaffle.cad.print_bounds import convex_hull, rotation_angles
from railwaffle.manufacturing.bed import resolve_bed

DEFAULT_MARGIN_MM = 5.0


def bambu_root() -> Path | None:
    p = Path(os.environ.get("APPDATA", "")) / "BambuStudio"
    return p if p.is_dir() else None


def _index(root: Path) -> dict[str, Path]:
    files = {}
    for f in sorted((root / "system" / "BBL" / "machine").glob("*.json")):
        files[f.stem] = f
    for f in sorted(root.glob("user/*/machine/*.json")):
        files[f.stem] = f  # user presets shadow system ones of the same name
    return files


def resolve_bambu(root: Path, name: str) -> dict:
    idx, merged, chain, seen = _index(root), {}, [], set()
    while name and name not in seen:
        seen.add(name)
        f = idx.get(name)
        if f is None:
            break
        data = json.loads(f.read_text(encoding="utf-8"))
        chain.append(str(f))
        merged = {**data, **merged}
        name = data.get("inherits")
    merged["_chain"] = chain
    return merged


def _pts(values) -> list[list[float]]:
    out = []
    for v in values or []:
        x, y = str(v).lower().split("x")
        out.append([float(x), float(y)])
    return out


def bambu_profile(root: Path, name: str) -> dict:
    r = resolve_bambu(root, name)
    if "printable_area" not in r or "printable_height" not in r:
        raise ValueError(f"Bambu machine {name!r} has no printable area/height after resolving inherits")
    excl = _pts(r.get("bed_exclude_area"))
    nozzle = r.get("nozzle_diameter", ["0.4"])
    return {"id": f"bambu:{name}", "name": name, "source": "slicer_import", "source_ref": r["_chain"],
            "process": "fdm", "nozzle_mm": float(nozzle[0] if isinstance(nozzle, list) else nozzle),
            "bed": {"shape": "polygon", "polygon_mm": _pts(r["printable_area"]),
                    "max_z_mm": float(r["printable_height"]), "excluded_regions": [excl] if excl else []},
            "margin_mm": DEFAULT_MARGIN_MM, "margin_provenance": "experimental_user_default",
            "verification": "slicer_import_unverified"}


def list_bambu_machines(root: Path) -> list[dict]:
    out = []
    user_dir = root / "user"
    for name, f in _index(root).items():
        r = resolve_bambu(root, name)
        complete = "printable_area" in r and "printable_height" in r
        concrete = user_dir in f.parents or "nozzle" in name.lower()  # drops abstract fdm_* bases
        if complete and concrete:
            out.append({"id": f"bambu:{name}", "name": name, "source_ref": str(f)})
    return out


def custom_profile(x_mm, y_mm, z_mm, nozzle_mm, margin_mm=DEFAULT_MARGIN_MM) -> dict:
    return {"id": f"custom:{x_mm}x{y_mm}x{z_mm}", "name": f"Custom {x_mm}×{y_mm}×{z_mm} mm", "source": "user",
            "source_ref": None, "process": "fdm", "nozzle_mm": float(nozzle_mm),
            "bed": {"shape": "polygon", "polygon_mm": [[0, 0], [x_mm, 0], [x_mm, y_mm], [0, y_mm]],
                    "max_z_mm": float(z_mm), "excluded_regions": []},
            "margin_mm": float(margin_mm), "margin_provenance": "user", "verification": "user_defined"}


def usable_rects(profile: dict) -> list[tuple]:
    return list(resolve_bed(profile).usable_rects)


def fit(footprint, printed_height: float, profile: dict) -> dict:
    if len(footprint) == 0:
        raise ValueError("empty footprint")
    bed = resolve_bed(profile)
    zmax = bed.max_z_mm
    if printed_height > zmax:
        return {"fits": False, "rotation_deg": None, "needed_mm": printed_height, "available_mm": zmax,
                "reason": f"Part height {printed_height:.1f} mm exceeds the printer's max height {zmax:.1f} mm.", "rect": None}
    hull = convex_hull(footprint)
    rects = bed.usable_rects
    best = None
    for deg in rotation_angles(hull):
        t = math.radians(deg)
        c, s = math.cos(t), math.sin(t)
        xs = [x * c - y * s for x, y in hull]
        ys = [x * s + y * c for x, y in hull]
        w, h = max(xs) - min(xs), max(ys) - min(ys)
        if best is None or w * h < best[1] * best[2]:
            best = (deg, w, h)
        for r in rects:
            if w <= r[2] - r[0] + 1e-9 and h <= r[3] - r[1] + 1e-9:
                return {"fits": True, "rotation_deg": deg, "needed_mm": [w, h], "available_mm": [r[2] - r[0], r[3] - r[1]],
                        "reason": "", "rect": r}
    biggest = max(rects, key=lambda r: (r[2] - r[0]) * (r[3] - r[1]), default=None)
    return {"fits": False, "rotation_deg": None, "needed_mm": [best[1], best[2]],
            "available_mm": None if biggest is None else [biggest[2] - biggest[0], biggest[3] - biggest[1]],
            "reason": f"Footprint {best[1]:.1f} × {best[2]:.1f} mm did not fit the usable bed area at the tested rotations. "
                      f"{bed.description}.",
            "rect": None}
