"""Flat frog test coupon with two intersecting wheel-flange channels."""

import math

from railwaffle.cad.primitives import Box, PolygonPrism
from railwaffle.cad.print_bounds import convex_hull, rotated_bounds
from railwaffle.manufacturing.connectors import PrintableGeometry, finite_number


# NMRA S-3.2 Jun 28, 2026, sections 2.8.1 and 2.10.1. Imperial data governs.
# Tuple order: F min, F target, F max, H min, C min, C max, S max.
_S32_IN = {"nmra-ho": (0.035, 0.048, 0.050, 0.028, 0.605, 0.614, 0.559),
           "nmra-n": (0.027, 0.028, 0.030, 0.022, 0.323, 0.326, 0.296)}
S32_SOURCE = "https://www.nmra.org/sites/default/files/standards/sandrp/Mech/S/s-3.2_track_standard_scale.pdf"


def frog_reference(scale_id: str) -> dict | None:
    if scale_id not in _S32_IN:
        return None
    fmin, target, fmax, hmin, cmin, cmax, smax = (round(value * 25.4, 6) for value in _S32_IN[scale_id])
    return {"source": S32_SOURCE, "edition": "2026-06-28", "width_min_mm": fmin, "width_target_mm": target,
            "width_max_mm": fmax, "depth_min_mm": hmin, "depth_default_mm": math.ceil(hmin * 5) / 5, "check_gauge_min_mm": cmin,
            "check_gauge_max_mm": cmax, "span_max_mm": smax}


def _clip(polygon, nx, ny, limit):
    """Keep the convex polygon on the n·p >= limit side."""
    clipped = []
    for a, b in zip(polygon, polygon[1:] + polygon[:1]):
        da = nx * a[0] + ny * a[1] - limit
        db = nx * b[0] + ny * b[1] - limit
        if da >= 0:
            clipped.append(a)
        if (da < 0) != (db < 0):
            fraction = da / (da - db)
            clipped.append((a[0] + (b[0] - a[0]) * fraction, a[1] + (b[1] - a[1]) * fraction))
    return clipped


def build_frog_coupon(turnout: dict, flangeway_mm: float | None, depth_mm: float | None) -> tuple[PrintableGeometry, dict]:
    ref = frog_reference(turnout["scale_id"])
    if ref is None:
        raise ValueError("Choose NMRA HO or N to use the frog coupon's reference limits")
    width = ref["width_target_mm"] if flangeway_mm is None else flangeway_mm
    depth = ref["depth_default_mm"] if depth_mm is None else depth_mm
    if not finite_number(width) or not ref["width_min_mm"] <= width <= ref["width_max_mm"]:
        raise ValueError(f"Flangeway width must be {ref['width_min_mm']:g} to {ref['width_max_mm']:g} mm for this scale")
    if not finite_number(depth) or not ref["depth_min_mm"] <= depth <= 3:
        raise ValueError(f"Flangeway depth must be at least {ref['depth_min_mm']:g} mm and no more than 3 mm for this coupon")

    theta = math.radians(turnout["frog_angle_deg"])
    sin, cos = math.sin(theta), math.cos(theta)
    wing_width = 1.4 if turnout["scale_id"] == "nmra-ho" else 0.9
    nose_width = 0.45
    half_angle = theta / 2
    nose_setback = nose_width / (2 * math.tan(half_angle))
    run = 18
    reach = run * math.tan(theta) + (width + wing_width) / cos + 1
    blank = [(-run, -reach), (run, -reach), (run, reach), (-run, reach)]
    through_high = (0, 1, 0)
    through_low = (0, -1, width)
    branch_high = (-sin, cos, width)
    branch_low = (sin, -cos, 0)

    # The gauge lines y=0 and v=-sin(theta)*x+cos(theta)*y=0 meet at
    # the theoretical frog. The two channels occupy -F<y<0 and 0<v<F.
    # Use a truncated positive wedge for the point and two bands per wing.
    constraints = (
        ("nose", (through_high, branch_low, (math.cos(half_angle), math.sin(half_angle), nose_setback))),
        ("wing", (through_high, branch_high, (0, -1, -wing_width))),
        ("wing", (through_high, branch_high, (sin, -cos, -width - wing_width))),
        ("wing", (through_low, branch_low, (-sin, cos, -wing_width))),
        ("wing", (through_low, branch_low, (0, 1, -width - wing_width))),
    )
    sign = 1 if turnout["hand"] == "left" else -1
    floor_mm = 1.2
    floor = Box(0, 0, 0, 2 * run, 2 * reach, floor_mm, 0, "base")
    parts = []
    for role, planes in constraints:
        points = blank
        for plane in planes:
            points = _clip(points, *plane)
        points = convex_hull((x, sign * y) for x, y in points)
        if len(points) < 3:
            raise ValueError("Frog angle and flangeway leave no room for a coupon wing")
        parts.append(PolygonPrism(tuple(points), floor_mm, depth, role))
    primitives = (floor, *parts)
    geometry = PrintableGeometry(primitives, (), rotated_bounds(primitives, 0), requires_flat=True)
    return geometry, {
        **{key: turnout[key] for key in ("scale_id", "hand", "frog_number", "frog_angle_deg", "frog_mm")},
        "datum": ref, "flangeway_mm": width, "depth_mm": depth, "nose_width_mm": nose_width,
        "nose_setback_mm": nose_setback, "theoretical_point_mm": [0, 0],
    }
