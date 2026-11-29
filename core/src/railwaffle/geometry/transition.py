"""Planar transitions with signed curvature linear in arc length."""

import math
from dataclasses import dataclass

from numpy.polynomial.legendre import leggauss

from railwaffle.geometry.path import Pose, offset_point

# The bounded tangent swing keeps the quadrature integrands smooth.
_NODES, _WEIGHTS = (tuple(values.tolist()) for values in leggauss(12))


@dataclass(frozen=True)
class Transition:
    length: float
    start_curvature: float
    end_curvature: float

    @classmethod
    def from_centerline(cls, centerline: dict) -> "Transition":
        return cls(centerline["length_mm"], centerline["start_curvature_per_mm"], centerline["end_curvature_per_mm"])

    def __post_init__(self):
        if not all(type(value) in (int, float) and math.isfinite(value)
                   for value in (self.length, self.start_curvature, self.end_curvature)) or self.length <= 0:
            raise ValueError("transition needs a positive length and finite signed curvatures")
        # A linear curvature can change sign once. Use total absolute turn so a
        # large reverse curve cannot hide its swing behind a small net heading.
        start = self.length * self.start_curvature
        end = self.length * self.end_curvature
        peak = max(abs(start), abs(end))
        if not math.isfinite(peak) or peak > math.tau:
            raise ValueError("transition total turning must be at most 90 degrees")
        if min(start, end) < 0 < max(start, end):
            share = abs(start) / (abs(start) + abs(end))
            turning = (abs(start) * share + abs(end) * (1 - share)) / 2
        else:
            turning = (abs(start) + abs(end)) / 2
        if turning > math.pi / 2:
            raise ValueError("transition total turning must be at most 90 degrees")

    def _fraction(self, station: float) -> float:
        if type(station) not in (int, float) or not 0 <= station <= self.length:
            raise ValueError("station must be within the transition")
        return station / self.length

    def curvature_at(self, station: float) -> float:
        u = self._fraction(station)
        return (1 - u) * self.start_curvature + u * self.end_curvature

    def _heading(self, fraction: float) -> float:
        half_fraction = fraction / 2
        return fraction * (self.length * self.start_curvature * (1 - half_fraction)
                           + self.length * self.end_curvature * half_fraction)

    def pose_at(self, station: float) -> Pose:
        u = self._fraction(station)
        headings = [self._heading(u * (1 + node) / 2) for node in _NODES]
        # Map the quadrature onto the station interval before scaling by length.
        x = station * math.fsum(weight * math.cos(angle) / 2 for weight, angle in zip(_WEIGHTS, headings))
        y = station * math.fsum(weight * math.sin(angle) / 2 for weight, angle in zip(_WEIGHTS, headings))
        return Pose(x, y, self._heading(u))

    def offset_length(self, distance: float) -> float:
        return self.length - distance * self._heading(1)

    def offset_valid(self, half_width: float, margin: float) -> bool:
        return self.peak_curvature * (half_width + margin) < 1

    @property
    def peak_curvature(self) -> float:
        return max(abs(self.start_curvature), abs(self.end_curvature))

    def outline(self, half_width: float, tolerance: float) -> tuple[tuple[float, float], ...]:
        # For an offset r_d, r'_d = (1 - d*k) * tangent. Bound its second
        # derivative on both edges. Linear interpolation error is at most
        # that bound times the squared station step divided by eight.
        peak = self.peak_curvature
        scaled_bound = self.length * (half_width * abs(self.end_curvature - self.start_curvature)
                                      + (1 + half_width * peak) * peak * self.length)
        steps = max(1, math.ceil(math.sqrt(scaled_bound / (8 * tolerance))))
        poses = [self.pose_at(self.length * (i / steps)) for i in range(steps + 1)]
        return tuple(offset_point(pose, -half_width) for pose in poses) + tuple(
            offset_point(pose, half_width) for pose in reversed(poses))


def preview(path: Transition, *, gauge_mm: float, base_width_mm: float, rail_top_z: float,
            rail_profile_id: str, sample_count: int, margin_mm: float) -> dict:
    if min(gauge_mm, base_width_mm) <= 0 or not math.isfinite(path.length + max(gauge_mm, base_width_mm)):
        raise ValueError("gauge and base width must be positive and the transition envelope must be finite")
    gauge_offset, base_offset = gauge_mm / 2, base_width_mm / 2
    if not path.offset_valid(max(gauge_offset, base_offset), margin_mm):
        raise ValueError("transition curvature is too tight for the base width or gauge")
    if type(sample_count) is not int or not 2 <= sample_count <= 1001:
        raise ValueError("sample_count must be an integer between 2 and 1001")
    if not isinstance(rail_profile_id, str) or not rail_profile_id.strip():
        raise ValueError("rail_profile_id must be a non-empty string")
    step_count = sample_count - 1
    stations = [path.length * (i / step_count) for i in range(sample_count)]
    poses = [path.pose_at(station) for station in stations]
    curvatures = [path.curvature_at(station) for station in stations]
    end = poses[-1]
    attributes = {"rail_top_z": rail_top_z, "gauge_mm": gauge_mm, "rail_profile_id": rail_profile_id}
    return {
        "length_mm": path.length, "heading_change_rad": end.heading,
        "centerline": [{"station_mm": station, "position": [pose.x, pose.y], "heading_rad": pose.heading,
                        "curvature_per_mm": curvature}
                       for station, pose, curvature in zip(stations, poses, curvatures)],
        "footprint": [list(offset_point(pose, base_offset)) for pose in poses]
                     + [list(offset_point(pose, -base_offset)) for pose in reversed(poses)],
        "left_gauge_line_mm": path.offset_length(gauge_offset),
        "right_gauge_line_mm": path.offset_length(-gauge_offset),
        "endpoints": [
            dict(attributes, id="A", position=[0.0, 0.0, rail_top_z], tangent=[-1.0, 0.0, 0.0],
                 curvature=path.start_curvature),
            dict(attributes, id="B", position=[end.x, end.y, rail_top_z],
                 tangent=[math.cos(end.heading), math.sin(end.heading), 0.0], curvature=path.end_curvature),
        ],
    }
