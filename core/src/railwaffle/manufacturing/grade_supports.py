"""Flat-bottom saddles that mount a rigid straight at its planned elevations."""

import math
from dataclasses import dataclass

from railwaffle.cad.build import to_build123d
from railwaffle.cad.primitives import PolygonPrism
from railwaffle.cad.print_bounds import Bounds
from railwaffle.manufacturing.connectors import finite_number


@dataclass(frozen=True)
class GradeSupport:
    run_mm: float
    width_mm: float
    near_height_mm: float
    far_height_mm: float
    center_from_start_mm: float

    requires_flat = True

    @property
    def expected_bounds(self) -> Bounds:
        return Bounds((0.0, -self.width_mm / 2, 0.0),
                      (self.run_mm, self.width_mm / 2, max(self.near_height_mm, self.far_height_mm)))

    def solid(self):
        from build123d import Rot

        # Extrude the side profile across the track, then turn it into print orientation.
        side = PolygonPrism(((0.0, 0.0), (self.run_mm, 0.0), (self.run_mm, self.far_height_mm),
                             (0.0, self.near_height_mm)), -self.width_mm / 2, self.width_mm, "grade_support")
        return Rot(90, 0, 0) * to_build123d([side])


def plan_grade_supports(model: dict, start_mm: float, end_mm: float, bench_mm: float,
                        count: int, run_mm: float) -> tuple[list[GradeSupport], float]:
    centerline = model["centerline"]
    if centerline["kind"] != "straight":
        raise ValueError("Grade supports currently require a straight track piece")
    if not all(finite_number(value) for value in (start_mm, end_mm, bench_mm, run_mm)) or run_mm <= 0:
        raise ValueError("Rail heights and benchwork must be finite, and support length must be positive")
    if type(count) is not int or not 2 <= count <= 32:
        raise ValueError("Choose between 2 and 32 supports")

    length = centerline["length_mm"]
    rise = end_mm - start_mm
    sine = rise / length
    if not -1 < sine < 1:
        raise ValueError("The elevation change must be smaller than the track part's length")
    cosine = math.sqrt((1 - sine) * (1 + sine))
    horizontal = length * cosine
    grade = sine / cosine
    spacing = horizontal / count
    if run_mm > spacing:
        raise ValueError("Supports overlap or extend past the track. Reduce the support length or count")
    base_at_start = start_mm - bench_mm - model["z"]["rail_top"] * cosine
    width = model["params"]["base_width_mm"]
    supports = []
    for index in range(count):
        center = spacing * (index + 0.5)
        near = base_at_start + grade * (center - run_mm / 2)
        far = base_at_start + grade * (center + run_mm / 2)
        if not all(math.isfinite(height) and height > 0 for height in (near, far)):
            raise ValueError("A support reaches or falls below benchwork. Lower the benchwork elevation or revise the grade")
        supports.append(GradeSupport(run_mm, width, near, far, center))
    return supports, horizontal
