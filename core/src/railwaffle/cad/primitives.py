import math
from collections.abc import Iterator
from dataclasses import asdict, dataclass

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


@dataclass(frozen=True)
class PolygonPrism:
    """A counterclockwise XY outline extruded vertically from z0."""
    points: tuple[tuple[float, float], ...]
    z0: float
    height: float
    role: str


@dataclass(frozen=True)
class Bore:
    x: float
    y: float
    radius: float
    z0: float
    height: float


Primitive = Box | AnnularSector | PolygonPrism
_TYPES = {Box: "box", AnnularSector: "sector", PolygonPrism: "polygon"}


def primitive_payload(primitive: Primitive) -> dict:
    return {"type": _TYPES[type(primitive)], **asdict(primitive)}


def has_integral_rails(model: dict) -> bool:
    return model.get("rails", {}).get("integral") is True


def whole_part_only(model: dict) -> bool:
    return model["centerline"]["kind"] == "transition" or has_integral_rails(model) or has_fastening(model)


def has_fastening(model: dict) -> bool:
    return bool(model.get("mounting_holes") or model.get("end_joiner"))


def mounting_bores(model: dict) -> tuple[Bore, ...]:
    return tuple(Bore(*hole["position"], hole["diameter_mm"] / 2, -0.01, model["z"]["base_top"] + 0.02)
                 for hole in model.get("mounting_holes", ()))


def track_base(length: float, width: float, thickness: float, radius: float | None, sweep: float) -> Box | AnnularSector:
    if radius is None:
        return Box(length / 2, 0.0, 0.0, length, width, thickness, 0.0, "base")
    sign = 1.0 if sweep >= 0 else -1.0
    return AnnularSector(0.0, sign * radius, radius - width / 2, radius + width / 2,
                         -sign * math.pi / 2, sweep, 0.0, thickness, "base")


def sleeper_groups(model: dict) -> Iterator[tuple[Box, ...]]:
    """Yield one sleeper and its rail-seat shoulders, in station order."""
    z, seats = model["z"], model["seats"]
    sl, sw, _ = model["sleepers"]["size_mm"]
    rc, gap = seats["rail_centre_offset_mm"], seats["shoulder_inner_gap_mm"]
    shw, shh = seats["shoulder_width_mm"], seats["shoulder_height_mm"]
    across = [side * rc + k * (gap / 2 + shw / 2) for side in (1, -1) for k in (1, -1)]
    integral = has_integral_rails(model)
    sleepers = model["sleepers"]
    skews = sleepers.get("skew_rad", [0.0] * len(sleepers["poses"]))
    for (x, y, h), skew in zip(sleepers["poses"], skews):
        # The sleeper ends extend past the base and must contact the bed there.
        tie_heading = h + skew
        lower = sleepers.get("lower_top_mm", z["sleeper_top"])
        role = "concrete_tie" if "top_width_mm" in sleepers else "skew_tie" if "skew_rad" in sleepers else "sleeper"
        group = [Box(x, y, 0.0, sw, sl, lower, tie_heading, role)]
        if "top_width_mm" in sleepers:
            group.append(Box(x, y, lower, sleepers["top_width_mm"], sl, z["sleeper_top"] - lower,
                             tie_heading, "concrete_tie"))
        pose = Pose(x, y, h)
        for d in () if integral else across:
            ox, oy = offset_point(pose, d)
            group.append(Box(ox, oy, z["sleeper_top"], seats.get("support_length_mm", sw), shw, shh, h, "shoulder"))
        tie_pose = Pose(x, y, tie_heading)
        for detail in model.get("sleeper_details", ()):
            for side in (-1, 1):
                ox, oy = offset_point(tie_pose, side * detail["across_mm"])
                group.append(Box(ox, oy, detail["z0"], detail["length"], detail["width"], detail["height"],
                                 tie_heading, detail["role"]))
        yield tuple(group)


def from_model(model: dict) -> list:
    """The one primitive list that feeds the CAD builders and the UI preview."""
    params, path = model["params"], model["centerline"]
    if path["kind"] == "transition":
        base = PolygonPrism(tuple(map(tuple, model["base_outline"])), 0.0, params["base_thickness_mm"], "base")
    else:
        base = track_base(path["length_mm"], params["base_width_mm"], params["base_thickness_mm"],
                          path["radius_mm"], path["angle_rad"])
    primitives = [base, *(primitive for group in sleeper_groups(model) for primitive in group)]
    if has_integral_rails(model):
        length = path["length_mm"]
        offset = model["seats"]["rail_centre_offset_mm"]
        height = model["z"]["rail_top"]
        width = model["rail"]["head_width_mm"]
        primitives.extend(Box(length / 2, side * offset, 0.0, length, width, height, 0.0, "rail")
                          for side in (-1, 1))
    return primitives
