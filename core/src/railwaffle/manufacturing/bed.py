"""Conservative usable bed rectangles and single-part placements."""

import math
from collections.abc import Iterable, Iterator
from dataclasses import dataclass

from railwaffle.cad.print_bounds import Point, Primitive, primitive_rotation_angles, rotated_bounds

Rect = tuple[float, float, float, float]
_GRID_SIZE = 24
_OUTLINE_ERROR = "bed outline must be a simple convex polygon; select or measure a rectangular profile"


@dataclass(frozen=True)
class Bed:
    outline_mm: tuple[Point, ...]
    usable_rects: tuple[Rect, ...]
    max_z_mm: float
    description: str
    excluded_rects: tuple[Rect, ...]
    printer_id: str | None = None
    nozzle_mm: float | None = None


@dataclass(frozen=True)
class Placement:
    rotation_deg: float
    translation_mm: Point
    reserved_rect: Rect


def _number(value: object, field: str) -> float:
    if not isinstance(value, (int, float)) or isinstance(value, bool) or not math.isfinite(value):
        raise ValueError(f"{field} must be a finite number")
    return float(value)


def _points(raw, error: str) -> tuple[Point, ...]:
    if not isinstance(raw, (tuple, list)):
        raise ValueError(error)
    points = []
    for point in raw:
        if not isinstance(point, (tuple, list)) or len(point) != 2:
            raise ValueError(error)
        points.append((_number(point[0], error), _number(point[1], error)))
    if points and points[0] == points[-1]:
        points.pop()
    if len(points) < 3 or len(set(points)) < 3:
        raise ValueError(error)
    return tuple(points)


def _bbox(points: Iterable[Point]) -> Rect:
    xs, ys = zip(*points)
    return min(xs), min(ys), max(xs), max(ys)


def _polygon_edges(outline: tuple[Point, ...]) -> list[tuple[float, float, float]]:
    if len(set(outline)) != len(outline):
        raise ValueError(_OUTLINE_ERROR)
    edges = list(zip(outline, outline[1:] + outline[:1]))
    twice_area = sum(ax * by - ay * bx for (ax, ay), (bx, by) in edges)
    if not math.isfinite(twice_area) or twice_area == 0:
        raise ValueError(_OUTLINE_ERROR)
    direction = 1 if twice_area > 0 else -1
    half_planes = []
    for (ax, ay), (bx, by) in edges:
        length = math.hypot(bx - ax, by - ay)
        nx = direction * (ay - by) / length
        ny = direction * (bx - ax) / length
        offset = nx * ax + ny * ay
        # Every vertex must lie on or inside every directed edge.
        if any(nx * x + ny * y < offset - 1e-9 for x, y in outline):
            raise ValueError(_OUTLINE_ERROR)
        half_planes.append((nx, ny, offset))
    return half_planes


def _inscribed_cover(bounds: Rect, edges: list[tuple[float, float, float]], margin: float) -> list[Rect]:
    min_x, min_y, max_x, max_y = bounds
    xs = [min_x + (max_x - min_x) * i / _GRID_SIZE for i in range(_GRID_SIZE + 1)]
    ys = [min_y + (max_y - min_y) * i / _GRID_SIZE for i in range(_GRID_SIZE + 1)]
    # For each edge, the rectangle corner with the smallest inward projection decides containment.
    cells = [
        [all(nx * (left if nx >= 0 else right) + ny * (bottom if ny >= 0 else top) >= offset + margin
             for nx, ny, offset in edges)
         for left, right in zip(xs, xs[1:])]
        for bottom, top in zip(ys, ys[1:])
    ]
    rectangles = []
    for bottom in range(_GRID_SIZE):
        columns = [True] * _GRID_SIZE
        for top in range(bottom, _GRID_SIZE):
            columns = [valid and cell for valid, cell in zip(columns, cells[top])]
            if not any(columns):
                break
            start = None
            for end, valid in enumerate([*columns, False]):
                if valid and start is None:
                    start = end
                if valid or start is None:
                    continue
                can_grow_down = bottom > 0 and all(cells[bottom - 1][start:end])
                can_grow_up = top + 1 < _GRID_SIZE and all(cells[top + 1][start:end])
                if not (can_grow_down or can_grow_up):
                    rectangles.append((xs[start], ys[bottom], xs[end], ys[top + 1]))
                start = None
    return rectangles


def _positive_rect(rect: Rect) -> bool:
    return rect[0] < rect[2] and rect[1] < rect[3]


def _subtract(rect: Rect, excluded: Rect) -> Iterator[Rect]:
    x0, y0, x1, y1 = rect
    ex0, ey0, ex1, ey1 = excluded
    if ex1 <= x0 or ex0 >= x1 or ey1 <= y0 or ey0 >= y1:
        yield rect
        return
    for candidate in ((x0, y0, ex0, y1), (ex1, y0, x1, y1), (x0, y0, x1, ey0), (x0, ey1, x1, y1)):
        if _positive_rect(candidate):
            yield candidate


def resolve_bed(profile: dict) -> Bed:
    bed = profile["bed"]
    margin = _number(profile["margin_mm"], "bed margin")
    max_z = _number(bed["max_z_mm"], "maximum print height")
    if margin < 0 or max_z <= 0:
        raise ValueError("bed margin must be non-negative and maximum print height must be positive")
    shape = bed.get("shape", "polygon")
    if shape == "circle":
        radius = _number(bed["diameter_mm"], "bed diameter") / 2
        if radius <= 0:
            raise ValueError("bed diameter must be positive")
        outline = tuple((radius * math.cos(i * math.tau / 64), radius * math.sin(i * math.tau / 64)) for i in range(64))
        half = radius / math.sqrt(2) - margin
        usable = [(-half, -half, half, half)]
        description = "Inscribed square with edge margin"
    elif shape in ("polygon", "rect"):
        outline = _points(bed.get("polygon_mm"), _OUTLINE_ERROR)
        edges = _polygon_edges(outline)
        x0, y0, x1, y1 = _bbox(outline)
        corners = {(x0, y0), (x0, y1), (x1, y0), (x1, y1)}
        if corners <= set(outline):
            usable = [(x0 + margin, y0 + margin, x1 - margin, y1 - margin)]
            description = "Rectangular bed with edge margin"
        else:
            usable = _inscribed_cover((x0, y0, x1, y1), edges, margin)
            description = "Conservative rectangular cover of the convex bed with edge margin"
    else:
        raise ValueError("unsupported bed shape; select or measure a rectangular profile")
    usable = [rect for rect in usable if _positive_rect(rect)]

    excluded = []
    for region in bed.get("excluded_regions", []):
        x0, y0, x1, y1 = _bbox(_points(region, "bed exclusion must have at least three finite XY points"))
        rect = (x0 - margin, y0 - margin, x1 + margin, y1 + margin)
        excluded.append(rect)
        usable = list(dict.fromkeys(piece for current in usable for piece in _subtract(current, rect)))
    if excluded:
        description += " and clearance around exclusions"
    return Bed(outline, tuple(usable), max_z, description, tuple(excluded), profile.get("id"), profile.get("nozzle_mm"))


def placement_candidates(primitives: Iterable[Primitive], bed: Bed, allowance_mm: float) -> Iterator[Placement]:
    allowance = _number(allowance_mm, "print allowance")
    if allowance < 0:
        raise ValueError("print allowance must be non-negative")
    parts = tuple(primitives)
    original = rotated_bounds(parts, 0)
    if not bed.usable_rects or abs(original.min_mm[2]) > 1e-9 or original.max_mm[2] > bed.max_z_mm:
        return
    for rotation in primitive_rotation_angles(parts):
        bounds = original if rotation == 0 else rotated_bounds(parts, rotation)
        min_x, min_y, _ = bounds.min_mm
        width = bounds.max_mm[0] - min_x + 2 * allowance
        depth = bounds.max_mm[1] - min_y + 2 * allowance
        origins = set()
        for x0, y0, x1, y1 in bed.usable_rects:
            if width > x1 - x0 + 1e-9 or depth > y1 - y0 + 1e-9 or (x0, y0) in origins:
                continue
            origins.add((x0, y0))
            yield Placement(rotation, (x0 + allowance - min_x, y0 + allowance - min_y), (x0, y0, x0 + width, y0 + depth))
