"""Experimental handlaying base and theoretical turnout gauge-line plan."""

import math
from dataclasses import dataclass

from railwaffle.cad.build import ARC_CHORD_TOL_MM, to_build123d
from railwaffle.cad.primitives import Box, PolygonPrism
from railwaffle.cad.print_bounds import rotated_bounds
from railwaffle.manufacturing.connectors import finite_number


@dataclass(frozen=True)
class TurnoutBase:
    web: PolygonPrism
    timbers: tuple[Box, ...]

    requires_flat = True

    @property
    def primitives(self):
        return self.web, *self.timbers

    @property
    def expected_bounds(self):
        return rotated_bounds(self.primitives, 0)

    def solid(self):
        solid = to_build123d(self.primitives)
        if len(solid.solids()) != 1 or not solid.is_valid:
            raise ValueError("Turnout base did not form one valid solid")
        return solid


def build_turnout(scale: dict, hand: str, frog_number: float) -> tuple[TurnoutBase, dict]:
    if hand not in ("left", "right"):
        raise ValueError("Turnout hand must be left or right")
    if not finite_number(frog_number) or not 4 <= frog_number <= 12:
        raise ValueError("Choose a frog number between 4 and 12")
    sign = 1 if hand == "left" else -1
    gauge = scale["model_gauge_mm"]
    half_gauge = gauge / 2
    p = scale["experimental_defaults"]
    width, spacing = p["sleeper_width_mm"], p["sleeper_spacing_mm"]
    base_half, tie_half = p["base_width_mm"] / 2, p["sleeper_length_mm"] / 2
    height = p["base_thickness_mm"] + p["sleeper_thickness_mm"]

    # NMRA TN-12 I-2. The inner branch gauge line intersects the through
    # gauge line after one gauge of straight approach. Solve the normal
    # offset arc's radius from that height at the tangent point.
    theta = 2 * math.atan(1 / (2 * frog_number))
    sine, cosine = math.sin(theta), math.cos(theta)
    tangent = sine / cosine
    inlet = half_gauge
    radius = (half_gauge * (1 + cosine) - gauge * sine) / (1 - cosine)
    frog_x = inlet + (radius + half_gauge) * sine + gauge * cosine
    end = frog_x + 2 * gauge
    closure_x = inlet + radius * sine

    def branch_y(x, offset):
        if x <= inlet:
            return offset
        dx = x - inlet
        r = radius - offset
        if dx >= r * sine:
            return offset + r * (1 - cosine) + (dx - r * sine) * tangent
        return offset + dx**2 / (r + math.sqrt(r**2 - dx**2))

    def branch(offset, *markers):
        # Bound the chord error of the offset arc and include both tangent points.
        r = radius - offset
        count = max(1, math.ceil(theta * math.sqrt(r / (8 * ARC_CHORD_TOL_MM))))
        xs = sorted({0.0, end, *markers, *(inlet + r * math.sin(theta * i / count) for i in range(count + 1))})
        return [(x, sign * branch_y(x, offset)) for x in xs]

    outline = [(0, -sign * base_half), (end, -sign * base_half), *reversed(branch(base_half))]
    if sign < 0:
        outline.reverse()
    web = PolygonPrism(tuple(outline), 0.0, p["base_thickness_mm"], "base")
    count = math.floor((end - width) / spacing) + 1
    first = (end - (count - 1) * spacing) / 2
    timbers = []
    for index in range(count):
        x = first + index * spacing
        outer = branch_y(x + width / 2, tie_half)
        timbers.append(Box(x, sign * (outer - tie_half) / 2, 0, width, tie_half + outer, height, 0, "timber"))
    geometry = TurnoutBase(web, tuple(timbers))
    lo, hi = geometry.expected_bounds.min_mm, geometry.expected_bounds.max_mm
    return geometry, {
        "hand": hand, "frog_number": frog_number, "scale_id": scale["id"], "gauge_mm": gauge,
        "frog_angle_deg": math.degrees(theta), "closure_radius_mm": radius,
        "closure_end_mm": [closure_x, sign * branch_y(closure_x, 0)],
        "frog_mm": [frog_x, sign * half_gauge], "length_mm": end,
        "branch_exit_mm": [end, sign * branch_y(end, 0)], "tie_count": count, "outline": outline,
        "gauge_lines": [
            [(0, -sign * half_gauge), (end, -sign * half_gauge)],
            [(0, sign * half_gauge), (end, sign * half_gauge)],
            branch(-half_gauge, frog_x), branch(half_gauge),
        ],
        "timbers": [[tie.x - tie.length / 2, tie.y - tie.width / 2, tie.length, tie.width] for tie in timbers],
        "bounds_mm": [lo, hi],
    }


def rail_guide(plan: dict) -> bytes:
    low, high = plan["bounds_mm"]
    x0, y0 = low[0] - 5, -high[1] - 13
    width, height = high[0] - low[0] + 10, high[1] - low[1] + 31

    def polyline(points):
        return " ".join(f"{x:.6f},{-y:.6f}" for x, y in points)

    x, y = plan["frog_mm"]
    y = -y
    footer_y = -low[1] + 10
    text = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width:.6f}mm" height="{height:.6f}mm" '
        f'viewBox="{x0:.6f} {y0:.6f} {width:.6f} {height:.6f}">',
        '<g fill="none" stroke-width=".18">',
        f'<polygon points="{polyline(plan["outline"])}" stroke="#888"/>',
        *(f'<polyline points="{polyline(line)}" stroke="#111"/>' for line in plan["gauge_lines"]),
        f'<circle cx="{x:.6f}" cy="{y:.6f}" r="1.25" stroke="#b15417"/>',
        f'<path d="M 0,{footer_y - 1:.6f} v 2 m 0,-1 h 50 m 0,-1 v 2" stroke="#111"/>',
        '</g>',
        f'<text x="0" y="{y0 + 6:.6f}" font-size="3.2">Experimental turnout gauge-line guide</text>',
        f'<text x="54" y="{footer_y + 1:.6f}" font-size="3">50 mm print check</text>',
        f'<text x="0" y="{footer_y + 6:.6f}" font-size="3">'
        f'Theoretical frog at X {x:.2f} mm (circled). Print at 100%.</text>',
        '</svg>',
    ]
    return ("\n".join(text) + "\n").encode()
