"""Flat-bottom track with metal rail seats following a vertical parabola."""

import math
from dataclasses import dataclass

from railwaffle.cad.primitives import Box, from_model, has_fastening, has_integral_rails
from railwaffle.cad.print_bounds import Bounds
from railwaffle.manufacturing.connectors import finite_number


@dataclass(frozen=True)
class VerticalProfile:
    length_mm: float
    rail_start_mm: float
    start_grade_percent: float
    end_grade_percent: float
    benchwork_mm: float

    def grade_at(self, x: float) -> float:
        u = x / self.length_mm
        return (self.start_grade_percent / 100) * (1 - u) + (self.end_grade_percent / 100) * u

    def rail_height(self, x: float) -> float:
        return self.rail_start_mm + x * (self.start_grade_percent / 200 + self.grade_at(x) / 2)

    def extrema(self, start: float, stop: float) -> tuple[float, ...]:
        before, after = self.grade_at(start), self.grade_at(stop)
        if before * after < 0:
            zero = start + (stop - start) * (-before / (after - before))
            return start, zero, stop
        return start, stop


@dataclass(frozen=True)
class VerticalTrack:
    profile: VerticalProfile
    rail_reference_mm: float
    boxes: tuple[Box, ...]

    requires_flat = True

    def height(self, x: float, z: float) -> float:
        return self.profile.rail_height(x) - self.profile.benchwork_mm - self.rail_reference_mm + z

    @property
    def base_limits(self) -> tuple[float, float]:
        # A tilted adjoining end face can reach past the nominal rail-top joint
        # at its underside. Set the vertical print faces back on those ends.
        before = self.profile.start_grade_percent / 100
        after = self.profile.end_grade_percent / 100
        left = max(0, self.rail_reference_mm * before / math.hypot(1, before))
        right = max(0, -self.rail_reference_mm * after / math.hypot(1, after))
        return left, self.profile.length_mm - right

    def _run(self, box: Box) -> tuple[float, float]:
        return self.base_limits if box.role == "base" else (box.x - box.length / 2, box.x + box.length / 2)

    @property
    def expected_bounds(self) -> Bounds:
        left, right = self.base_limits
        minimum = (left, min(box.y - box.width / 2 for box in self.boxes), 0.0)
        top = max(self.height(x, box.z0 + box.height) for box in self.boxes
                  for x in self.profile.extrema(*self._run(box)))
        return Bounds(minimum, (right, max(box.y + box.width / 2 for box in self.boxes), top))

    def solid(self):
        from build123d import Edge, Face, Wire, extrude

        def make_box(box: Box):
            left, right = self._run(box)
            middle, half_run = (left + right) / 2, (right - left) / 2
            y = box.y - box.width / 2

            def edge(z, *, reverse=False):
                a = (left, y, self.height(left, z))
                b = (right, y, self.height(right, z))
                control = (middle, y, a[2] + half_run * self.profile.grade_at(left))
                points = (b, control, a) if reverse else (a, control, b)
                return Edge.make_bezier(*points)

            bottom = edge(box.z0) if box.z0 else Edge.make_line((left, y, 0), (right, y, 0))
            top = edge(box.z0 + box.height, reverse=True)
            side = Face(Wire([bottom, Edge.make_line(bottom.end_point(), top.start_point()), top,
                              Edge.make_line(top.end_point(), bottom.start_point())]))
            return extrude(side, amount=box.width, dir=(0, 1, 0))

        base, *details = [make_box(box) for box in self.boxes]
        solid = base.fuse(*details).clean()
        if len(solid.solids()) != 1 or not solid.is_valid or solid.volume <= 0:
            raise ValueError("Vertical transition did not form one valid solid")
        return solid


def build_vertical_track(model: dict, profile: VerticalProfile) -> VerticalTrack:
    if not all(finite_number(value) for value in (profile.length_mm, profile.rail_start_mm, profile.start_grade_percent,
                                                  profile.end_grade_percent, profile.benchwork_mm)) or profile.length_mm <= 0:
        raise ValueError("Vertical transition heights, grades and positive length must be finite")
    if model["centerline"]["kind"] != "straight" or has_integral_rails(model) or has_fastening(model):
        raise ValueError("Printable vertical transitions require straight hybrid track without mounting holes or end joiners")
    boxes = tuple(from_model(model))
    if any(not isinstance(box, Box) or box.heading != 0 for box in boxes):
        raise ValueError("Printable vertical transitions need unskewed ties and seat geometry")
    transition = VerticalTrack(profile, model["z"]["rail_top"], boxes)
    left, right = transition.base_limits
    if left >= right or any(box.x - box.length / 2 < left or box.x + box.length / 2 > right for box in boxes[1:]):
        raise ValueError("End clearance would reach a sleeper. Use a gentler grade or longer transition")
    base_top = boxes[0].height
    for x in profile.extrema(left, right):
        thickness = transition.height(x, base_top)
        if not math.isfinite(thickness) or thickness <= 0:
            raise ValueError("The transition base reaches or falls below benchwork. Lower the benchwork elevation")
    return transition
