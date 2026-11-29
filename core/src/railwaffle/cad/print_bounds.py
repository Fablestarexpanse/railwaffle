"""Analytic bounds of positive print primitives after rotation about bed Z."""

import math
from collections.abc import Iterable, Iterator
from dataclasses import dataclass

from railwaffle.cad.primitives import Box, PolygonPrism, Primitive

Point = tuple[float, float]
_QUADRANTS = (0.0, math.pi / 2, math.pi, 3 * math.pi / 2)


@dataclass(frozen=True)
class Bounds:
    min_mm: tuple[float, float, float]
    max_mm: tuple[float, float, float]


def _extreme_points(primitive: Primitive, angle: float) -> Iterator[Point]:
    cos, sin = math.cos(angle), math.sin(angle)
    if isinstance(primitive, Box):
        x = primitive.x * cos - primitive.y * sin
        y = primitive.x * sin + primitive.y * cos
        heading = primitive.heading + angle
        along = (primitive.length * math.cos(heading) / 2, primitive.length * math.sin(heading) / 2)
        across = (-primitive.width * math.sin(heading) / 2, primitive.width * math.cos(heading) / 2)
        for end in (-1, 1):
            for side in (-1, 1):
                yield x + end * along[0] + side * across[0], y + end * along[1] + side * across[1]
    elif isinstance(primitive, PolygonPrism):
        yield from ((x * cos - y * sin, x * sin + y * cos) for x, y in primitive.points)
    else:
        x = primitive.cx * cos - primitive.cy * sin
        y = primitive.cx * sin + primitive.cy * cos
        start = primitive.start + angle
        sweep = primitive.sweep
        direction = 1 if sweep >= 0 else -1
        angles = [start, start + sweep]
        angles.extend(q for q in _QUADRANTS if ((q - start) * direction) % math.tau <= abs(sweep))
        for radius in (primitive.r_in, primitive.r_out):
            for heading in angles:
                yield x + radius * math.cos(heading), y + radius * math.sin(heading)


def rotated_bounds(primitives: Iterable[Primitive], rotation_deg: float) -> Bounds:
    parts = tuple(primitives)
    if not parts:
        raise ValueError("cannot bound an empty set of print primitives")
    if not math.isfinite(rotation_deg):
        raise ValueError("print rotation must be finite")
    angle = math.radians(rotation_deg % 360)
    points = (point for part in parts for point in _extreme_points(part, angle))
    xs, ys = zip(*points)
    return Bounds(
        (min(xs), min(ys), min(part.z0 for part in parts)),
        (max(xs), max(ys), max(part.z0 + part.height for part in parts)),
    )


def convex_hull(points: Iterable[Point]) -> list[Point]:
    ordered = sorted(set(map(tuple, points)))
    if len(ordered) <= 2:
        return ordered

    def half(chain: Iterable[Point]) -> list[Point]:
        result: list[Point] = []
        for x, y in chain:
            while len(result) >= 2:
                ax, ay = result[-2]
                bx, by = result[-1]
                if (bx - ax) * (y - ay) - (by - ay) * (x - ax) > 0:
                    break
                result.pop()
            result.append((x, y))
        return result[:-1]

    return half(ordered) + half(reversed(ordered))


def rotation_angles(hull: list[Point]) -> Iterator[float]:
    """Search half-degree steps first, then orientations aligned with hull edges."""
    angles = [step * 0.5 for step in range(360)]
    for (ax, ay), (bx, by) in zip(hull, hull[1:] + hull[:1]):
        angles.append(-math.degrees(math.atan2(by - ay, bx - ax)) % 180)
    yield from dict.fromkeys(angles)


def primitive_rotation_angles(primitives: Iterable[Primitive]) -> Iterator[float]:
    points = (point for primitive in primitives for point in _extreme_points(primitive, 0))
    return rotation_angles(convex_hull(points))
