"""Rigid endpoint placement using outward track tangents and rail-top positions."""

import math
from dataclasses import dataclass

_MM_TOLERANCE = 1e-6
_CURVATURE_TOLERANCE = 1e-9
_DIRECTION_TOLERANCE = 1e-9


def _number(value, label):
    if type(value) not in (int, float) or not math.isfinite(value):
        raise ValueError(f"endpoint {label} must be finite")
    return value


def _vector(value, label):
    if not isinstance(value, (tuple, list)) or len(value) != 3:
        raise ValueError(f"endpoint {label} must contain three coordinates")
    return tuple(_number(component, label) for component in value)


def _unit(vector, label):
    scale = max(map(abs, vector))
    if not scale:
        raise ValueError(f"endpoint {label} must be nonzero")
    scaled = tuple(value / scale for value in vector)
    length = math.hypot(*scaled)
    return tuple(value / length for value in scaled)


@dataclass(frozen=True)
class _Frame:
    side: str
    position: tuple
    tangent: tuple
    curvature: float
    gauge: float
    rail: str
    up: tuple | None

    @property
    def heading(self):
        return math.atan2(self.tangent[1], self.tangent[0])

    @classmethod
    def read(cls, frame: dict, *, spatial: bool = False):
        if not isinstance(frame, dict) or not isinstance(frame.get("id"), str):
            raise ValueError("endpoint needs an ID identifying its A or B side")
        side = frame["id"].rsplit(":", 1)[-1]
        if side not in ("A", "B"):
            raise ValueError("endpoint ID must be A, B or end in :A or :B")
        position = _vector(frame.get("position"), "position")
        tangent = _vector(frame.get("tangent"), "tangent")
        up = None
        if spatial:
            tangent = _unit(tangent, "tangent")
            tx, ty, tz = tangent
            horizontal = math.hypot(tx, ty)
            if horizontal <= _DIRECTION_TOLERANCE:
                raise ValueError("endpoint tangent needs a horizontal direction")
            if frame.get("up") is None:
                # Unbanked rail-up is perpendicular to the tangent and its horizontal lateral axis.
                up = (-tz * (tx / horizontal), -tz * (ty / horizontal), horizontal)
            else:
                up = _unit(_vector(frame["up"], "up"), "up")
                if up[2] <= 0 or abs(math.fsum(a * b for a, b in zip(up, tangent, strict=True))) > _DIRECTION_TOLERANCE:
                    raise ValueError("endpoint up must point upward and be perpendicular to its tangent")
        elif abs(tangent[2]) > _DIRECTION_TOLERANCE or not (tangent[0] or tangent[1]):
            raise ValueError("endpoint must have a horizontal outward tangent")
        if abs(position[2] - _number(frame.get("rail_top_z"), "rail_top_z")) > _MM_TOLERANCE:
            raise ValueError("endpoint position must be at its rail-top elevation")
        gauge = _number(frame.get("gauge_mm"), "gauge_mm")
        rail = frame.get("rail_profile_id")
        if gauge <= 0 or not isinstance(rail, str) or not rail.strip() or rail == "custom":
            raise ValueError("endpoint needs a positive gauge and a named rail profile")
        curvature = _number(frame.get("curvature"), "curvature")
        return cls(side, position, tangent, curvature, gauge, rail, up)


def _match_rail(a: _Frame, b: _Frame) -> None:
    if abs(a.gauge - b.gauge) > _MM_TOLERANCE or a.rail != b.rail:
        raise ValueError("endpoint gauge and rail profile must match")


def _match_curvature(a: _Frame, b: _Frame) -> None:
    # Traverse toward the fixed end and away from the moving end. A reversed
    # traversal reverses the sign of that part's stored forward curvature.
    into_joint = a.curvature if a.side == "B" else -a.curvature
    out_of_joint = b.curvature if b.side == "A" else -b.curvature
    if abs(into_joint - out_of_joint) > _CURVATURE_TOLERANCE:
        raise ValueError("endpoint curvature is discontinuous; use a matching transition")


def solve_endpoint(fixed: dict, moving: dict) -> dict:
    # Planar callers still need matching rail-up directions if either part is banked.
    a, b = _Frame.read(fixed), _Frame.read(moving)
    _match_rail(a, b)
    if abs(a.position[2] - b.position[2]) > _MM_TOLERANCE:
        raise ValueError("endpoint rail-top elevations must match for planar alignment")
    _match_curvature(a, b)
    rotation = math.remainder(a.heading + math.pi - b.heading, math.tau)
    cosine, sine = math.cos(rotation), math.sin(rotation)
    if fixed.get("up") is not None or moving.get("up") is not None:
        ua = _Frame.read(fixed, spatial=True).up
        ux, uy, uz = _Frame.read(moving, spatial=True).up
        if math.dist(ua, (cosine * ux - sine * uy, sine * ux + cosine * uy, uz)) > _DIRECTION_TOLERANCE:
            raise ValueError("endpoint cant is discontinuous; use a matching transition")
    bx, by, _ = b.position
    translation = [a.position[0] - (cosine * bx - sine * by), a.position[1] - (sine * bx + cosine * by)]
    if not all(math.isfinite(value) for value in translation):
        raise ValueError("endpoint translation exceeds the finite coordinate range")
    return {"rotation_rad": rotation, "translation_mm": translation}


def solve_spatial_endpoint(fixed: dict, moving: dict) -> dict:
    """Translate XYZ and rotate about world Z while preserving the designed pitch and cant."""
    a, b = _Frame.read(fixed, spatial=True), _Frame.read(moving, spatial=True)
    _match_rail(a, b)
    _match_curvature(a, b)
    rotation = math.remainder(a.heading + math.pi - b.heading, math.tau)
    cosine, sine = math.cos(rotation), math.sin(rotation)

    def rotate(vector):
        x, y, z = vector
        return cosine * x - sine * y, sine * x + cosine * y, z

    if math.hypot(*(x + y for x, y in zip(a.tangent, rotate(b.tangent), strict=True))) > _DIRECTION_TOLERANCE:
        raise ValueError("endpoint grades are discontinuous; use a vertical easement")
    if math.dist(a.up, rotate(b.up)) > _DIRECTION_TOLERANCE:
        raise ValueError("endpoint cant is discontinuous; use a matching transition")
    translation = [x - y for x, y in zip(a.position, rotate(b.position), strict=True)]
    if not all(map(math.isfinite, translation)):
        raise ValueError("endpoint translation exceeds the finite coordinate range")
    return {"rotation_rad": rotation, "translation_mm": translation}
