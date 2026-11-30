"""Flat frog test coupon with two intersecting wheel-flange channels."""

import math

from railwaffle.cad.primitives import Box, PolygonPrism
from railwaffle.cad.print_bounds import convex_hull, rotated_bounds
from railwaffle.manufacturing.connectors import PrintableGeometry, finite_number


# NMRA S-3.2 Jun 28, 2026, sections 2.8.1 and 2.10.1. Imperial data governs.
# Tuple order: F min, F target, F max, H min, C min, C max, S min, S max.
_S32_IN = {"nmra-ho": (0.035, 0.048, 0.050, 0.028, 0.605, 0.614, 0.555, 0.559),
           "nmra-n": (0.027, 0.028, 0.030, 0.022, 0.323, 0.326, 0.293, 0.296)}
S32_SOURCE = "https://www.nmra.org/sites/default/files/standards/sandrp/Mech/S/s-3.2_track_standard_scale.pdf"
_RP13_ROOT = "https://www.nmra.org/sites/default/files/standards/sandrp/General/RP"


def frog_reference(scale_id: str) -> dict | None:
    if scale_id not in _S32_IN:
        return None
    fmin, target, fmax, hmin, cmin, cmax, smin, smax = (round(value * 25.4, 6) for value in _S32_IN[scale_id])
    return {"source": S32_SOURCE, "edition": "2026-06-28", "width_min_mm": fmin, "width_target_mm": target,
            "width_guarded_default_mm": 0.75 if scale_id == "nmra-n" else target,
            "width_max_mm": fmax, "depth_min_mm": hmin, "depth_default_mm": math.ceil(hmin * 5) / 5, "check_gauge_min_mm": cmin,
            "check_gauge_max_mm": cmax, "span_min_mm": smin, "span_max_mm": smax}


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


def _guard_rails(turnout: dict, ref: dict, f1: float, theta: float, nose_setback: float, rail_width: float,
                 floor_mm: float, depth: float) -> tuple[list[PolygonPrism], dict]:
    gauge = turnout["gauge_mm"]
    fmin, fmax = ref["width_min_mm"], ref["width_max_mm"]
    low = max(ref["check_gauge_min_mm"], gauge - fmax, f1 + ref["span_min_mm"])
    high = min(ref["check_gauge_max_mm"], gauge - fmin, f1 + ref["span_max_mm"])
    if high < low:
        raise ValueError("The frog gap cannot meet both check gauge and span limits at this track gauge. Adjust the flangeway width.")
    check = (low + high) / 2
    guard_gap = gauge - check

    # Both routes see the same open gap length in local tangent coordinates.
    # Protect it with the parallel portion. Keep the bends outside that area.
    ho = turnout["scale_id"] == "nmra-ho"
    setback = 25.4 * (1 / 16 if ho else 1 / 32)
    parallel_end = nose_setback / math.cos(theta / 2) + setback
    parallel_start = -f1 / math.sin(theta) - 0.5
    long_guard = turnout["frog_number"] >= 8
    reference_run = 25.4 * ((11 / 16 if long_guard else 1 / 2) if ho else (7 / 16 if long_guard else 5 / 16))
    parallel_start = min(parallel_start, parallel_end - reference_run)
    mouth = max(1.5 * fmax, guard_gap + 25.4 * (0.030 if ho else 0.015))
    flare_deg = 8.0
    flare_length = (mouth - guard_gap) / math.tan(math.radians(flare_deg))
    start, end = parallel_start - flare_length, parallel_end + flare_length
    rail_front = [(start, gauge - mouth), (parallel_start, check),
                  (parallel_end, check), (end, gauge - mouth)]
    outlines = [
        ("guard", [*rail_front, *((x, y - rail_width) for x, y in reversed(rail_front))]),
        ("stock", [(start - 2, gauge), (end + 2, gauge), (end + 2, gauge + rail_width), (start - 2, gauge + rail_width)]),
    ]
    hand = 1 if turnout["hand"] == "left" else -1
    primitives = []
    for heading, direction in ((0, -hand), (hand * theta, hand)):
        sin, cos = math.sin(heading), math.cos(heading)
        for role, polygon in outlines:
            points = tuple((s * cos - direction * d * sin, s * sin + direction * d * cos) for s, d in polygon)
            reverse = direction < 0 if role == "stock" else direction > 0
            primitives.append(PolygonPrism(points[::-1] if reverse else points, floor_mm, depth, role))
    return primitives, {
        "track_gauge_mm": gauge, "check_gauge_mm": check, "span_mm": check - f1, "guard_gap_mm": guard_gap,
        "mouth_mm": mouth, "flare_length_mm": flare_length, "flare_angle_deg": flare_deg,
        "parallel_start_mm": parallel_start, "parallel_end_mm": parallel_end,
        "references": [f"{_RP13_ROOT}/rp-{number}.pdf" for number in ("13.5", "13.6", "13.8")],
    }


def build_frog_coupon(turnout: dict, flangeway_mm: float | None, depth_mm: float | None, *,
                       guarded: bool = False, flare_wings: bool = False) -> tuple[PrintableGeometry, dict]:
    ref = frog_reference(turnout["scale_id"])
    if ref is None:
        raise ValueError("Choose NMRA HO or N to use the frog coupon's reference limits")
    if type(guarded) is not bool:
        raise ValueError("Guarded must be true or false")
    default_width = ref["width_guarded_default_mm"] if guarded else ref["width_target_mm"]
    width = default_width if flangeway_mm is None else flangeway_mm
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
    wings = None
    if flare_wings:
        ho = turnout["scale_id"] == "nmra-ho"
        mouth = max(1.5 * ref["width_max_mm"], width + 25.4 * (0.030 if ho else 0.015))
        angle_deg = 8.0
        start = nose_setback / math.cos(half_angle) + 0.5
        stop = start + (mouth - width) / math.tan(math.radians(angle_deg))
        wings = {"start_mm": start, "end_mm": stop, "mouth_mm": mouth, "angle_deg": angle_deg,
                 "references": [f"{_RP13_ROOT}/rp-{number}.pdf" for number in ("13.7", "13.8")]}
    parts = []
    for index, (role, planes) in enumerate(constraints):
        points = blank
        for plane in planes:
            points = _clip(points, *plane)
        if wings and role == "wing":
            tx, ty = (cos, sin) if index <= 2 else (1, 0)
            points = _clip(points, -tx, -ty, -wings["start_mm"])
        points = convex_hull((x, sign * y) for x, y in points)
        if len(points) < 3:
            raise ValueError("Frog angle and flangeway leave no room for a coupon wing")
        parts.append(PolygonPrism(tuple(points), floor_mm, depth, role))
    if wings:
        for tx, ty, nx, ny in ((1, 0, 0, -1), (cos, sin, -sin, cos)):
            # Move both faces at the open end so the printed rail keeps its width.
            face = [(wings["start_mm"], width), (wings["end_mm"], wings["mouth_mm"]),
                    (wings["end_mm"], wings["mouth_mm"] + wing_width),
                    (wings["start_mm"], width + wing_width)]
            points = convex_hull((s * tx + n * nx, sign * (s * ty + n * ny)) for s, n in face)
            parts.append(PolygonPrism(tuple(points), floor_mm, depth, "wing_flare"))
    guards = None
    if guarded:
        rails, guards = _guard_rails(turnout, ref, width, theta, nose_setback, wing_width, floor_mm, depth)
        parts.extend(rails)
        rail_bounds = rotated_bounds(parts, 0)
        lo, hi = rail_bounds.min_mm, rail_bounds.max_mm
        floor = Box((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, 0, hi[0] - lo[0] + 2,
                    hi[1] - lo[1] + 2, floor_mm, 0, "base")
    else:
        floor = Box(0, 0, 0, 2 * run, 2 * reach, floor_mm, 0, "base")
    primitives = (floor, *parts)
    geometry = PrintableGeometry(primitives, (), rotated_bounds(primitives, 0), requires_flat=True)
    plan = {
        **{key: turnout[key] for key in ("scale_id", "hand", "frog_number", "frog_angle_deg", "frog_mm")},
        "datum": ref if guarded else {key: value for key, value in ref.items()
                                      if key not in ("width_guarded_default_mm", "span_min_mm")},
        "flangeway_mm": width, "depth_mm": depth, "nose_width_mm": nose_width,
        "nose_setback_mm": nose_setback, "theoretical_point_mm": [0, 0],
    }
    if guarded:
        plan["guards"] = guards
    if wings:
        plan["wing_flares"] = wings
    return geometry, plan
