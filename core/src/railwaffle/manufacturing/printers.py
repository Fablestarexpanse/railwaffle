import json
import math
import os
from pathlib import Path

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


def _bbox(poly):
    xs, ys = [p[0] for p in poly], [p[1] for p in poly]
    return min(xs), min(ys), max(xs), max(ys)


def usable_rects(profile: dict) -> list[tuple]:
    m = profile["margin_mm"]
    bed = profile["bed"]
    if bed.get("shape") == "circle":
        half = bed["diameter_mm"] / (2 * math.sqrt(2))
        x0, y0, x1, y1 = -half, -half, half, half
    else:
        x0, y0, x1, y1 = _bbox(bed["polygon_mm"])
    rects = [(x0 + m, y0 + m, x1 - m, y1 - m)]
    if rects[0][2] <= rects[0][0] or rects[0][3] <= rects[0][1]:
        return []  # margin consumes the whole bed
    for region in bed["excluded_regions"]:
        ex0, ey0, ex1, ey1 = _bbox(region)
        ex0, ey0, ex1, ey1 = ex0 - m, ey0 - m, ex1 + m, ey1 + m
        nxt = []
        for a0, b0, a1, b1 in rects:
            if ex1 <= a0 or ex0 >= a1 or ey1 <= b0 or ey0 >= b1:
                nxt.append((a0, b0, a1, b1))
                continue
            for r in ((a0, b0, ex0, b1), (ex1, b0, a1, b1), (a0, b0, a1, ey0), (a0, ey1, a1, b1)):
                if r[2] - r[0] > 0 and r[3] - r[1] > 0:
                    nxt.append(r)
        rects = nxt
    return rects


def _hull(pts):
    pts = sorted(set(map(tuple, pts)))
    if len(pts) <= 2:
        return pts
    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lower, upper = [], []
    for p in pts:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], p) <= 0:
            lower.pop()
        lower.append(p)
    for p in reversed(pts):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], p) <= 0:
            upper.pop()
        upper.append(p)
    return lower[:-1] + upper[:-1]


def fit(footprint, printed_height: float, profile: dict) -> dict:
    if len(footprint) == 0:
        raise ValueError("empty footprint")
    zmax = profile["bed"]["max_z_mm"]
    if printed_height > zmax:
        return {"fits": False, "rotation_deg": None, "needed_mm": printed_height, "available_mm": zmax,
                "reason": f"Part height {printed_height:.1f} mm exceeds the printer's max height {zmax:.1f} mm.", "rect": None}
    hull = _hull(footprint)
    angles = [i * 0.5 for i in range(360)]
    for i in range(len(hull)):
        (ax, ay), (bx, by) = hull[i], hull[(i + 1) % len(hull)]
        angles.append(-math.degrees(math.atan2(by - ay, bx - ax)) % 180)
    rects = usable_rects(profile)
    best = None
    for deg in angles:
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
            "reason": f"Footprint {best[1]:.1f} × {best[2]:.1f} mm does not fit any usable bed area at any rotation.",
            "rect": None}
