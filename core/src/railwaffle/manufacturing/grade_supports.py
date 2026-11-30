"""Flat-bottom saddles that mount rigid track at its planned rail heights."""

import math
from dataclasses import dataclass

from railwaffle.cad.build import ARC_CHORD_TOL_MM, to_build123d
from railwaffle.cad.primitives import PolygonPrism, from_model
from railwaffle.cad.print_bounds import Bounds, rotated_bounds
from railwaffle.geometry.path import Arc, offset_point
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


@dataclass(frozen=True)
class CurvedGradeSupport:
    station_mm: float
    center_xy_mm: tuple[float, float]
    footprint: tuple[tuple[float, float], ...]
    center_height_mm: float
    chord_slope: float

    requires_flat = True

    @property
    def expected_bounds(self) -> Bounds:
        xs, ys = zip(*self.footprint)
        low, high = min(xs), max(xs)
        top = self.center_height_mm + max(low * self.chord_slope, high * self.chord_slope)
        return Bounds((low, min(ys), 0.0), (high, max(ys), top))

    def solid(self):
        from build123d import Pos

        bounds = self.expected_bounds
        x0, y0, _ = bounds.min_mm
        x1, y1, top = bounds.max_mm
        footprint = to_build123d([PolygonPrism(self.footprint, 0, top, "curve_support")])
        if not self.chord_slope:
            return footprint
        near = self.center_height_mm + x0 * self.chord_slope
        far = self.center_height_mm + x1 * self.chord_slope
        slope = Pos(x0, (y0 + y1) / 2, 0) * GradeSupport(x1 - x0, y1 - y0, near, far, 0).solid()
        solid = footprint & slope
        if solid is None or len(solid.solids()) != 1 or not solid.is_valid:
            raise ValueError("Curved grade support did not form one solid")
        return solid


def _validate_support_dimensions(start_mm, end_mm, bench_mm, count, run_mm):
    if not all(finite_number(value) for value in (start_mm, end_mm, bench_mm, run_mm)) or run_mm <= 0:
        raise ValueError("Rail heights and benchwork must be finite, and support length must be positive")
    if type(count) is not int or not 2 <= count <= 32:
        raise ValueError("Choose between 2 and 32 supports")


def plan_grade_supports(model: dict, start_mm: float, end_mm: float, bench_mm: float,
                        count: int, run_mm: float) -> tuple[list[GradeSupport], float]:
    centerline = model["centerline"]
    if centerline["kind"] != "straight":
        raise ValueError("Grade supports require a straight track piece or a circular curve")
    _validate_support_dimensions(start_mm, end_mm, bench_mm, count, run_mm)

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


def plan_curved_grade_supports(model: dict, start_end: str, start_mm: float, end_mm: float, bench_mm: float,
                               count: int, run_mm: float) -> tuple[list[CurvedGradeSupport], dict]:
    if model.get("cant"):
        raise ValueError("Set outer rail lift to zero before exporting grade supports")
    _validate_support_dimensions(start_mm, end_mm, bench_mm, count, run_mm)
    centerline = model["centerline"]
    path = Arc(centerline["radius_mm"], centerline["angle_rad"])
    start, stop = path.pose_at(0), path.pose_at(path.length)
    if start_end == "B":
        start, stop = stop, start
    dx, dy = stop.x - start.x, stop.y - start.y
    chord = math.hypot(dx, dy)
    rise = end_mm - start_mm
    if abs(rise) >= chord:
        raise ValueError("The elevation change must be smaller than the curve's end-to-end chord")
    sine = rise / chord
    cosine = math.sqrt((1 - sine) * (1 + sine))
    heading = math.atan2(dy, dx)
    cx, cy = dx / chord, dy / chord
    slope = sine / cosine
    base_z = start_mm - bench_mm - model["z"]["rail_top"] * cosine

    def project(x, y):
        dx, dy = x - start.x, y - start.y
        return (cosine * (cx * dx + cy * dy), -cy * dx + cx * dy)

    # Check the whole rigid underside, including spots between supports.
    track_bounds = rotated_bounds(from_model(model), -math.degrees(heading))
    origin = cx * start.x + cy * start.y
    if base_z + min(sine * (bound[0] - origin) for bound in (track_bounds.min_mm, track_bounds.max_mm)) < 0:
        raise ValueError("Part of the curve falls below benchwork. Lower the benchwork elevation")

    spacing = path.length / count
    if run_mm > spacing:
        raise ValueError("Supports overlap or extend past the track. Reduce the support length or count")
    half_width = model["params"]["base_width_mm"] / 2
    steps = max(1, math.ceil(run_mm / path.radius * math.sqrt((path.radius + half_width) / (8 * ARC_CHORD_TOL_MM))))
    supports = []
    for index in range(count):
        station = spacing * (index + 0.5)
        source_station = station if start_end == "A" else path.length - station
        pose = path.pose_at(source_station)
        center = project(pose.x, pose.y)
        poses = [path.pose_at(source_station + run_mm * (i / steps - 0.5)) for i in range(steps + 1)]
        outline = [offset_point(point, -half_width) for point in poses] + [offset_point(point, half_width) for point in reversed(poses)]
        footprint = tuple((x - center[0], y - center[1]) for x, y in (project(*point) for point in outline))
        height = base_z + slope * center[0]
        if min(height + slope * x for x, _ in footprint) <= 0:
            raise ValueError("A support reaches benchwork. Lower the benchwork elevation")
        supports.append(CurvedGradeSupport(station, center, footprint, height, slope))

    half_sweep = abs(path.angle) / 2
    u, v = math.cos(half_sweep), math.sin(half_sweep)
    end_grade = 100 * sine * u / math.hypot(cosine * u, v)
    rail_center_spacing = model["gauge_mm"] + model["rail"]["head_width_mm"]
    return supports, {
        "source_origin_mm": [start.x, start.y], "source_chord_heading_rad": heading,
        "pitch_rad": math.asin(sine), "base_start_height_mm": base_z, "horizontal_chord_mm": chord * cosine,
        "endpoint_grade_percent": end_grade, "grade_range_percent": sorted((end_grade, 100 * slope)),
        "max_crosslevel_mm": rail_center_spacing * abs(sine) * math.sin(min(half_sweep, math.pi / 2)),
    }
