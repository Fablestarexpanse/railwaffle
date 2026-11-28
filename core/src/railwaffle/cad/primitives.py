import math
from dataclasses import dataclass

from railwaffle.geometry.path import Pose, offset_point


@dataclass(frozen=True)
class Box:
    """`length` runs along `heading`, `width` across it, `z0` is the bottom face."""
    x: float
    y: float
    z0: float
    length: float
    width: float
    height: float
    heading: float
    role: str


@dataclass(frozen=True)
class AnnularSector:
    """Angles in radians; `sweep` is signed."""
    cx: float
    cy: float
    r_in: float
    r_out: float
    start: float
    sweep: float
    z0: float
    height: float
    role: str


def from_model(model: dict) -> list:
    """The one primitive list that feeds the CAD builders and the UI preview."""
    p, z, cl, seats = model["params"], model["z"], model["centerline"], model["seats"]
    bw, bt = p["base_width_mm"], p["base_thickness_mm"]
    prims: list = []
    if cl["kind"] == "straight":
        L = cl["length_mm"]
        prims.append(Box(L / 2, 0.0, 0.0, L, bw, bt, 0.0, "base"))
    else:
        R, a = cl["radius_mm"], cl["angle_rad"]
        sign = 1.0 if a >= 0 else -1.0
        prims.append(AnnularSector(0.0, sign * R, R - bw / 2, R + bw / 2, -sign * math.pi / 2, a, 0.0, bt, "base"))
    sl, sw, st = model["sleepers"]["size_mm"]
    rc, gap = seats["rail_centre_offset_mm"], seats["shoulder_inner_gap_mm"]
    shw, shh = seats["shoulder_width_mm"], seats["shoulder_height_mm"]
    across = [side * rc + k * (gap / 2 + shw / 2) for side in (1, -1) for k in (1, -1)]
    for x, y, h in model["sleepers"]["poses"]:
        prims.append(Box(x, y, z["base_top"], sw, sl, st, h, "sleeper"))
        pose = Pose(x, y, h)
        for d in across:
            ox, oy = offset_point(pose, d)
            prims.append(Box(ox, oy, z["sleeper_top"], sw, shw, shh, h, "shoulder"))
    return prims
