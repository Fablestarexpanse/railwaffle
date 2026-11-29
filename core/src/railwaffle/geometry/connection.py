"""Rigid plan-view placement using the Workshop's outward endpoint tangents."""

import math
from dataclasses import dataclass

_MM_TOLERANCE = 1e-6
_CURVATURE_TOLERANCE = 1e-9


def _number(value, label):
    if type(value) not in (int, float) or not math.isfinite(value):
        raise ValueError(f"endpoint {label} must be finite")
    return value


def _vector(value, label):
    if not isinstance(value, (tuple, list)) or len(value) != 3:
        raise ValueError(f"endpoint {label} must contain three coordinates")
    return tuple(_number(component, label) for component in value)


@dataclass(frozen=True)
class _Frame:
    side: str
    position: tuple
    heading: float
    curvature: float
    gauge: float
    rail: str

    @classmethod
    def read(cls, frame: dict):
        if not isinstance(frame, dict) or not isinstance(frame.get("id"), str):
            raise ValueError("endpoint needs an ID identifying its A or B side")
        side = frame["id"].rsplit(":", 1)[-1]
        if side not in ("A", "B"):
            raise ValueError("endpoint ID must be A, B or end in :A or :B")
        position = _vector(frame.get("position"), "position")
        tx, ty, tz = _vector(frame.get("tangent"), "tangent")
        if abs(tz) > 1e-9 or not (tx or ty):
            raise ValueError("endpoint must have a horizontal outward tangent")
        if abs(position[2] - _number(frame.get("rail_top_z"), "rail_top_z")) > _MM_TOLERANCE:
            raise ValueError("endpoint position must be at its rail-top elevation")
        gauge = _number(frame.get("gauge_mm"), "gauge_mm")
        rail = frame.get("rail_profile_id")
        if gauge <= 0 or not isinstance(rail, str) or not rail.strip() or rail == "custom":
            raise ValueError("endpoint needs a positive gauge and a named rail profile")
        curvature = _number(frame.get("curvature"), "curvature")
        return cls(side, position, math.atan2(ty, tx), curvature, gauge, rail)


def solve_endpoint(fixed: dict, moving: dict) -> dict:
    a, b = _Frame.read(fixed), _Frame.read(moving)
    if abs(a.gauge - b.gauge) > _MM_TOLERANCE or a.rail != b.rail:
        raise ValueError("endpoint gauge and rail profile must match")
    if abs(a.position[2] - b.position[2]) > _MM_TOLERANCE:
        raise ValueError("endpoint rail-top elevations must match for planar alignment")
    # Traverse toward the fixed end and away from the moving end. A reversed
    # traversal reverses the sign of that part's stored forward curvature.
    into_joint = a.curvature if a.side == "B" else -a.curvature
    out_of_joint = b.curvature if b.side == "A" else -b.curvature
    if abs(into_joint - out_of_joint) > _CURVATURE_TOLERANCE:
        raise ValueError("endpoint curvature is discontinuous; use a matching transition")
    rotation = math.remainder(a.heading + math.pi - b.heading, math.tau)
    cosine, sine = math.cos(rotation), math.sin(rotation)
    bx, by, _ = b.position
    translation = [a.position[0] - (cosine * bx - sine * by), a.position[1] - (sine * bx + cosine * by)]
    if not all(math.isfinite(value) for value in translation):
        raise ValueError("endpoint translation exceeds the finite coordinate range")
    return {"rotation_rad": rotation, "translation_mm": translation}
