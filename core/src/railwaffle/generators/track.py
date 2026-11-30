import hashlib
import json
import math
import random

from railwaffle import GENERATOR_VERSION
from railwaffle.cad.build import ARC_CHORD_TOL_MM
from railwaffle.cad.cant import BankedTrack
from railwaffle.cad.print_bounds import convex_hull
from railwaffle.geometry.path import Arc, Line, offset_point, sleeper_end_allowance
from railwaffle.geometry.transition import Transition
from railwaffle.manufacturing.connectors import (
    DEFAULT_JOINER_CLEARANCE_MM, MIN_JOINER_CLEARANCE_MM, dovetail_socket_offset,
)

MODEL_SCHEMA = "railwaffle/track_model.v1"
INNER_RADIUS_MARGIN_MM = 1.0  # D-12: software sanity margin, not an engineering datum
EXPERIMENTAL_KEYS = ("sleeper_length_mm", "sleeper_width_mm", "sleeper_thickness_mm", "sleeper_spacing_mm",
                     "base_thickness_mm", "base_width_mm", "seat_clearance_mm", "shoulder_height_mm",
                     "shoulder_width_mm")
MODES = ("hybrid_metal_rail", "fully_printed")
_TIE_DIMENSIONS_MM = {"timber": (2590.8, 228.6, 177.8), "concrete": (2515, 264, 203)}
_TIE_FIELDS = ("sleeper_length_mm", "sleeper_width_mm", "sleeper_thickness_mm")


class GeometryInvalid(Exception):
    def __init__(self, rule_id: str, what: str, why: str, action: str):
        super().__init__(f"{rule_id}: {what}")
        self.rule_id, self.what, self.why, self.action = rule_id, what, why, action


def _scale(reg, raw: dict) -> dict:
    if raw.get("scale_id") == "custom":
        cs = raw.get("custom_scale") or {}
        missing = [k for k in ("label", "ratio", "model_gauge_mm") if k not in cs]
        if missing:
            raise ValueError(f"custom scale needs: {', '.join(missing)}")
        return {"id": "custom", "label": cs["label"], "body": "user", "ratio": float(cs["ratio"]),
                "model_gauge_mm": float(cs["model_gauge_mm"]), "prototype_gauge_mm": cs.get("prototype_gauge_mm"),
                "track_rule_set": None, "wheel_rule_set": None, "min_radius_floor_mm": None,
                "experimental_defaults": {}, "provenance": {"all": "user_defined"}}
    try:
        return reg.scales[raw["scale_id"]]
    except KeyError:
        raise ValueError(f"unknown scale {raw.get('scale_id')!r}") from None


def _rail(reg, rail_id: str, raw: dict) -> dict:
    if rail_id == "custom":
        cr = raw.get("custom_rail") or {}
        missing = [k for k in ("height_mm", "head_width_mm", "foot_width_mm") if k not in cr]
        if missing:
            raise ValueError(f"custom rail needs: {', '.join(missing)}")
        return {"id": "custom", "kind": "user_measured", "foot_width_semantics_confidence": "user", **cr}
    try:
        return reg.rail_profiles[rail_id]
    except KeyError:
        raise ValueError(f"unknown rail profile {rail_id!r}") from None


POSITIVE_KEYS = ("sleeper_length_mm", "sleeper_width_mm", "sleeper_thickness_mm", "sleeper_spacing_mm",
                 "base_thickness_mm", "base_width_mm", "shoulder_height_mm", "shoulder_width_mm")


def _check_dimensions(p: dict) -> None:
    for k in POSITIVE_KEYS:
        if p[k] <= 0:
            raise GeometryInvalid("GEO-004", f"{k} must be greater than zero (got {p[k]:g}).",
                                  "A zero or negative dimension cannot be built or spaced out.",
                                  f"Enter a positive value for {k}.")
    if p["seat_clearance_mm"] < 0:
        raise GeometryInvalid("GEO-004", f"seat_clearance_mm must not be negative (got {p['seat_clearance_mm']:g}).",
                              "A negative clearance would make the rail foot overlap the shoulders.",
                              "Enter zero or a positive seat_clearance_mm.")


def resolve_params(reg, raw: dict) -> tuple[dict, dict, dict]:
    scale = _scale(reg, raw)
    defaults = dict(scale["experimental_defaults"])
    # Scale data stores the default rail under "rail_profile"; params call it "rail_profile_id".
    if "rail_profile" in defaults:
        defaults["rail_profile_id"] = defaults.pop("rail_profile")
    style = raw.get("tie_style", "default")
    if style not in ("default", "timber", "concrete"):
        raise ValueError("tie_style must be default, timber or concrete")
    if style != "default":
        defaults.update({key: value / scale["ratio"] for key, value in zip(_TIE_FIELDS, _TIE_DIMENSIONS_MM[style])})
    p = {**defaults, **{k: v for k, v in raw.items() if v is not None}}
    if style == "default":
        p.pop("tie_style", None)
    p.setdefault("manufacturing_mode", "hybrid_metal_rail")
    if scale["id"] == "custom":
        missing = [k for k in EXPERIMENTAL_KEYS + ("rail_profile_id",) if k not in p]
        if missing:
            raise ValueError(f"custom scale needs: {', '.join(missing)}")
    if p["manufacturing_mode"] not in MODES:
        raise ValueError(f"manufacturing_mode {p['manufacturing_mode']!r} is not available in this release")
    if p["manufacturing_mode"] == "fully_printed":
        if p["kind"] != "straight":
            raise ValueError("fully printed rails are currently available for straight track")
        if p.get("seat_calibration") is not None:
            raise ValueError("metal rail-seat calibration does not apply to fully printed rails")
    p["experimental_fields"] = sorted(k for k in EXPERIMENTAL_KEYS if k in defaults and raw.get(k) is None)
    if raw.get("rail_profile_id") is None and scale["id"] != "custom":
        p["experimental_fields"].append("rail_profile_id")
    _check_dimensions(p)
    return p, scale, _rail(reg, p["rail_profile_id"], raw)


def _path(p: dict):
    if p["kind"] == "straight":
        if not p.get("length_mm") or p["length_mm"] <= 0:
            raise GeometryInvalid("GEO-004", "Length must be greater than zero.",
                                  "A track piece needs a positive length.", "Enter a length in millimetres.")
        return Line(float(p["length_mm"]))
    if p["kind"] == "transition":
        return Transition(p.get("length_mm"), p.get("start_curvature_per_mm"), p.get("end_curvature_per_mm"))
    r, a = p.get("radius_mm"), p.get("angle_deg")
    if not r or r <= 0 or not a:
        raise GeometryInvalid("GEO-004", "Radius and angle must be non-zero.",
                              "A curve needs a positive radius and a non-zero angle.", "Enter both values.")
    if abs(a) >= 360:
        raise GeometryInvalid("GEO-003", f"Angle {a}° overlaps itself.",
                              "A curve of 360° or more crosses its own start.", "Use less than 360°, or split it into pieces.")
    return Arc(float(r), math.radians(a))


def _sleeper_details(params: dict, outer_edge: float, sleeper_top: float, rail_top: float) -> list[dict]:
    plates = params.get("tie_plates", False)
    style = params.get("fastener_style", "none")
    if type(plates) is not bool or style not in ("none", "spike", "clip"):
        raise ValueError("tie_plates must be a boolean and fastener_style must be none, spike or clip")
    if not plates and style == "none":
        return []
    width = params.get("detail_width_mm", 0.35 * params["sleeper_width_mm"])
    if type(width) not in (int, float) or not math.isfinite(width) or width <= 0:
        raise ValueError("detail_width_mm must be a positive finite number")
    layers = []
    if plates:
        layers.append(("tie_plate", 1.8 * width, 1.3 * width, 0.3 * width))
    if style != "none":
        layers.append((style, (1.5 if style == "clip" else 1) * width, width, 0.55 * width))
    max_width = max(layer[2] for layer in layers)
    across = outer_edge + 0.15 * width + max_width / 2
    if (across + max_width / 2 > params["sleeper_length_mm"] / 2
            or max(layer[1] for layer in layers) > params["sleeper_width_mm"]
            or sleeper_top + sum(layer[3] for layer in layers) > rail_top):
        raise GeometryInvalid("GEO-008", "The selected details do not fit on the sleeper below the railhead.",
                              "The details need material underneath and clearance beside the rail or seat.",
                              "Reduce detail size or turn off one of the detail layers.")
    features = []
    bottom = sleeper_top
    for role, length, width, height in layers:
        features.append({"role": role, "across_mm": across, "length": length, "width": width,
                         "height": height, "z0": bottom})
        bottom += height
    return features


def _joiner(params: dict) -> dict | None:
    mode = params.get("end_joiner", "none")
    if mode not in ("none", "both", "socket", "tongue"):
        raise ValueError("end_joiner must be none, both, socket or tongue")
    if mode == "none":
        params.pop("end_joiner", None)
        params.pop("joiner_clearance_mm", None)
        params.pop("joiner_style", None)
        return None
    if params["kind"] != "straight":
        raise ValueError("whole-part end joiners are currently available for straight track")
    style = params.get("joiner_style", "straight")
    if style not in ("straight", "dovetail"):
        raise ValueError("joiner_style must be straight or dovetail")
    if style == "straight":
        params.pop("joiner_style", None)
    clearance = params.setdefault("joiner_clearance_mm", DEFAULT_JOINER_CLEARANCE_MM)
    if type(clearance) not in (int, float) or not math.isfinite(clearance) or not MIN_JOINER_CLEARANCE_MM <= clearance <= 1:
        raise ValueError("joiner_clearance_mm must be between 0.30 and 1 mm")
    width, length = (6, 4) if style == "dovetail" else (5, 3)
    socket_width = width + 2 * clearance
    if style == "dovetail":
        slope, offset = dovetail_socket_offset(width, 3, length, clearance)
        socket_width = width + 2 * (offset + slope * clearance)
    if params["base_width_mm"] < socket_width + 0.5:
        raise GeometryInvalid("GEO-010", "The base is too narrow for the end joiner.",
                              "The open slot needs solid walls on both sides.", "Widen the base or turn off the joiner.")
    joiner = {"mode": mode, "tongue_width_mm": width, "tongue_length_mm": length,
              "height_mm": params["base_thickness_mm"], "clearance_mm": clearance}
    if style == "dovetail":
        joiner.update(style=style, neck_width_mm=3)
    return joiner


def _planar_distance(point: tuple, pose, half_width: float, half_length: float) -> float:
    dx, dy = point[0] - pose.x, point[1] - pose.y
    cosine, sine = math.cos(pose.heading), math.sin(pose.heading)
    along = max(0, abs(dx * cosine + dy * sine) - half_width)
    across = max(0, abs(-dx * sine + dy * cosine) - half_length)
    return math.hypot(along, across)


def _mounting_holes(params: dict, path, stations: list, poses: list, gauge: float) -> list[dict]:
    enabled = params.get("mounting_holes", False)
    if type(enabled) is not bool:
        raise ValueError("mounting_holes must be a boolean")
    if not enabled:
        for key in ("mounting_holes", "mounting_hole_mm", "mounting_pair_interval_ties", "mounting_pair_count"):
            params.pop(key, None)
        return []
    diameter = params.get("mounting_hole_mm", 1.2)
    if type(diameter) not in (int, float) or not math.isfinite(diameter) or diameter <= 0:
        raise ValueError("mounting_hole_mm must be a positive finite number")
    interval = params.setdefault("mounting_pair_interval_ties", 6)
    count = params.get("mounting_pair_count")
    if type(interval) is not int or interval < 1:
        raise ValueError("mounting_pair_interval_ties must be a positive integer")
    if count is not None and (type(count) is not int or count < 1):
        raise ValueError("mounting_pair_count must be a positive integer or omitted for automatic")
    clearance = diameter / 2 + 0.25
    half_width = params["sleeper_width_mm"] / 2
    half_length = params["sleeper_length_mm"] / 2
    lateral = min(params["base_width_mm"], gauge) / 4
    base_half = params["base_width_mm"] / 2
    caps = (path.pose_at(0), path.pose_at(path.length))
    candidates = {}
    if clearance <= lateral:
        for index, (left, right) in enumerate(zip(stations, stations[1:])):
            station = (left + right) / 2
            pose = path.pose_at(station)
            pair = (offset_point(pose, -lateral), offset_point(pose, lateral))
            if all(_planar_distance(point, cap, 0, base_half) >= clearance
                   for point in pair for cap in caps) and all(
                _planar_distance(point, sleeper, half_width, half_length) >= clearance
                for point in pair for sleeper in poses
            ):
                candidates[index] = (station, pair)
    if not candidates:
        raise GeometryInvalid("GEO-009", "No sleeper gap can fit a pair of the selected mounting holes.",
                              "Both holes must pass through the base and clear all sleepers and rails.",
                              "Reduce the hole diameter, increase sleeper spacing, or turn mounting holes off.")
    chosen = []
    for start in candidates:
        pattern = []
        index = start
        while index in candidates and (count is None or len(pattern) < count):
            station, pair = candidates[index]
            if any(math.dist(a, b) < 2 * clearance for a in pair for _, previous in pattern for b in previous):
                break
            pattern.append((station, pair))
            index += interval
        midpoint = (pattern[0][0] + pattern[-1][0]) / 2
        if (len(pattern) > len(chosen) or (len(pattern) == len(chosen) and
                abs(midpoint - path.length / 2) < abs((chosen[0][0] + chosen[-1][0] - path.length) / 2))):
            chosen = pattern
    if count is not None and len(chosen) < count:
        raise GeometryInvalid("GEO-012", f"Only {len(chosen)} mounting pairs fit at this tie interval.",
                              "Each pair has to fit in a clear sleeper gap.",
                              "Reduce the number of pairs or change the interval.")
    return [{"position": list(point), "diameter_mm": diameter} for _, pair in chosen for point in pair]


def generate(reg, raw: dict) -> dict:
    p, scale, rail = resolve_params(reg, raw)
    path = _path(p)
    joiner = _joiner(p)
    integral_rails = p["manufacturing_mode"] == "fully_printed"
    transition = isinstance(path, Transition)
    G = scale["model_gauge_mm"]
    half = max(p["sleeper_length_mm"], p["base_width_mm"]) / 2
    tightest_radius = (1 / path.peak_curvature if path.peak_curvature else None) if transition else getattr(path, "radius", None)
    if transition and tightest_radius is not None and not math.isfinite(tightest_radius):
        tightest_radius = None
    if not path.offset_valid(max(half, G / 2) if transition else half, INNER_RADIUS_MARGIN_MM):
        raise GeometryInvalid(
            "GEO-001", f"Radius {tightest_radius:g} mm is too tight for a {2 * half:g} mm wide track.",
            "The inner edge of the sleepers/base would fold over itself, so no solid can be made.",
            f"Use a radius above {half + INNER_RADIUS_MARGIN_MM:g} mm, or narrower sleepers and base.")
    L, w, sp = path.length, p["sleeper_width_mm"], p["sleeper_spacing_mm"]
    sl = p["sleeper_length_mm"]
    irregular = p.get("irregular_ties", False)
    skew = p.get("skew_ties", False)
    if type(irregular) is not bool or type(skew) is not bool:
        raise ValueError("irregular_ties and skew_ties must be booleans")
    if not irregular:
        for key in ("irregular_ties", "tie_seed", "skew_ties"):
            p.pop(key, None)
        skew = False
    seed = p.get("tie_seed", 1)
    if type(seed) is not int or not 0 <= seed <= 4294967295:
        raise ValueError("tie_seed must be an integer from 0 to 4294967295")
    max_skew = math.radians(2) if skew else 0
    cut_width = w + sl * math.sin(max_skew)
    # On a curve a radial sleeper's inner corners sweep a wider angle than its centre; widen the
    # end allowance so no corner pokes through the joint face of the piece.
    w_end = sleeper_end_allowance(cut_width, sl + w * math.sin(max_skew), tightest_radius)
    end_reserve = (joiner["tongue_length_mm"] + joiner["clearance_mm"] + 0.25
                   if joiner and joiner["mode"] in ("both", "socket") else 0)
    usable_length = L - 2 * end_reserve
    n = int(math.floor((usable_length - w_end) / sp + 1e-9)) + 1 if usable_length >= w_end else 0
    if n < 1:
        raise GeometryInvalid("GEO-002", f"Length {L:g} mm is shorter than one sleeper ({w:g} mm).",
                              "A section with no sleepers has nothing to print.", "Increase the length.")
    rail_centre = G / 2 + rail["head_width_mm"] / 2
    seat_outer = rail_centre + (rail["foot_width_mm"] + 2 * p["seat_clearance_mm"]) / 2 + p["shoulder_width_mm"]
    if integral_rails and rail_centre + rail["head_width_mm"] / 2 > p["base_width_mm"] / 2:
        raise GeometryInvalid("GEO-007", "The printed rails extend beyond the base.",
                              "The base needs to support the full width of both rails.",
                              f"Use a base at least {G + 2 * rail['head_width_mm']:.3f} mm wide.")
    if not integral_rails and seat_outer > p["sleeper_length_mm"] / 2:
        raise GeometryInvalid(
            "GEO-005", f"Rail seats reach {seat_outer:.2f} mm from centre but sleepers end at {p['sleeper_length_mm'] / 2:.2f} mm.",
            "The outer shoulders would hang off the sleeper ends with nothing under them.",
            f"Use sleepers at least {2 * seat_outer:.1f} mm long, or a narrower gauge/seat.")
    s0 = (L - (n - 1) * sp) / 2
    stations = [s0 + i * sp for i in range(n)]
    randomizer = random.Random(seed)
    if irregular:
        jitter = max(0, min(0.18 * sp, (sp - w_end) / 4))
        stations = [station + (randomizer.uniform(-jitter, jitter) if 0 < index < n - 1 else 0)
                    for index, station in enumerate(stations)]
    poses = [path.pose_at(s) for s in stations]
    skews = [randomizer.uniform(-max_skew, max_skew) if skew else 0 for _ in poses]
    physical_poses = [pose._replace(heading=pose.heading + offset) for pose, offset in zip(poses, skews)]
    holes = _mounting_holes(p, path, stations, physical_poses, G)

    z_base = p["base_thickness_mm"]
    z_sleeper = z_base + p["sleeper_thickness_mm"]
    z_rail = z_sleeper + rail["height_mm"]
    z_printed = z_rail if integral_rails else z_sleeper + p["shoulder_height_mm"]
    detail_edge = rail_centre + rail["head_width_mm"] / 2 if integral_rails else seat_outer
    concrete = p.get("tie_style") == "concrete"
    top_width = w * (183 / 265) if concrete else w
    shoulder_length = (top_width - 2 * seat_outer * math.sin(max_skew)) / math.cos(max_skew)
    if not integral_rails and (shoulder_length <= 0 or
            seat_outer * math.cos(max_skew) + shoulder_length / 2 * math.sin(max_skew) > sl / 2):
        raise GeometryInvalid("GEO-011", "Skewed ties cannot fully support the rail seats.",
                              "The seats must stay tangent to the track while the tie turns.",
                              "Turn off tie skew or increase the sleeper dimensions.")
    details = _sleeper_details(dict(p, sleeper_width_mm=top_width), detail_edge, z_sleeper, z_rail)
    if details:
        z_printed = max(z_printed, details[-1]["z0"] + details[-1]["height"])
    else:
        for key in ("tie_plates", "fastener_style", "detail_width_mm"):
            p.pop(key, None)
    end = path.pose_at(L)

    samples = max(2, math.ceil(L / 2.0) + 1)
    cl = [path.pose_at(L * i / (samples - 1)) for i in range(samples)]
    left = [offset_point(q, +half) for q in cl]
    right = [offset_point(q, -half) for q in cl]
    footprint = left + right[::-1]
    xs, ys = [q[0] for q in footprint], [q[1] for q in footprint]

    def bbox(ztop, xs=xs, ys=ys):
        lo, hi = [min(xs), min(ys), 0.0], [max(xs), max(ys), ztop]
        return {"min": lo, "max": hi, "size": [hi[i] - lo[i] for i in range(3)]}

    # The footprint is the envelope of the piece. The printed solid can be smaller: on a curve the
    # first and last sleepers are inset from the joint faces, so sleepers wider than the base leave
    # the envelope's end corners empty. printed_bbox is measured on the solid's own corners.
    bw = p["base_width_mm"]
    pts = []
    for q in physical_poses:
        for da in (-w / 2, w / 2):
            for dc in (-p["sleeper_length_mm"] / 2, p["sleeper_length_mm"] / 2):
                pts.append((q.x + da * math.cos(q.heading) - dc * math.sin(q.heading),
                            q.y + da * math.sin(q.heading) + dc * math.cos(q.heading)))
    if transition:
        cos_end, sin_end = math.cos(end.heading), math.sin(end.heading)
        if any(x < -1e-9 or (x - end.x) * cos_end + (y - end.y) * sin_end > 1e-9 for x, y in pts):
            raise GeometryInvalid("GEO-006", "A transition sleeper crosses a joint face.",
                                  "The sleeper would interfere with an adjoining track part.",
                                  "Change the transition length or sleeper dimensions.")
        base_outline = path.outline(bw / 2, ARC_CHORD_TOL_MM)
        pts.extend(base_outline)
        footprint = convex_hull(pts)
        xs, ys = zip(*footprint)
    elif p["kind"] == "straight":
        pts += [(x, y) for x in (0.0, L) for y in (-bw / 2, bw / 2)]
        if joiner and joiner["mode"] in ("both", "tongue"):
            half_tongue = joiner["tongue_width_mm"] / 2
            pts.extend((L + joiner["tongue_length_mm"], y) for y in (-half_tongue, half_tongue))
            footprint = convex_hull(pts)
            xs, ys = zip(*footprint)
    else:
        sign = 1.0 if path.angle >= 0 else -1.0
        a0 = -sign * math.pi / 2
        angles = [a0, a0 + path.angle]
        angles += [k * math.pi / 2 for k in range(-8, 9)
                   if min(a0, a0 + path.angle) < k * math.pi / 2 < max(a0, a0 + path.angle)]
        for r in (path.radius - bw / 2, path.radius + bw / 2):
            pts += [(r * math.cos(t), sign * path.radius + r * math.sin(t)) for t in angles]
    solid_bbox = bbox(z_printed, [q[0] for q in pts], [q[1] for q in pts])

    left_len, right_len = path.offset_length(+G / 2), path.offset_length(-G / 2)
    start_curvature = path.start_curvature if transition else path.curvature
    end_curvature = path.end_curvature if transition else path.curvature
    centerline = {"kind": p["kind"], "length_mm": L, "radius_mm": getattr(path, "radius", None),
                  "angle_rad": end.heading if transition else getattr(path, "angle", 0.0),
                  "curvature": None if transition else path.curvature,
                  "chord_mm": math.hypot(end.x, end.y) if transition else path.chord,
                  "sagitta_mm": None if transition else path.sagitta}
    if transition:
        centerline.update(start_curvature_per_mm=start_curvature, end_curvature_per_mm=end_curvature,
                          min_radius_mm=tightest_radius)
    params_out = {k: v for k, v in p.items()}
    model = {
        "schema": MODEL_SCHEMA,
        "generator": GENERATOR_VERSION,
        "params": params_out,
        "scale": {k: scale[k] for k in ("id", "label", "body", "ratio", "model_gauge_mm", "track_rule_set",
                                         "wheel_rule_set", "min_radius_floor_mm")},
        "rail": {k: rail[k] for k in ("id", "kind", "height_mm", "head_width_mm", "foot_width_mm",
                                       "foot_width_semantics_confidence") if k in rail},
        "gauge_mm": G,
        "centerline": centerline,
        "rails": {"left_gauge_line_mm": left_len, "right_gauge_line_mm": right_len,
                  "inner_gauge_line_mm": min(left_len, right_len), "outer_gauge_line_mm": max(left_len, right_len),
                  "note": "Gauge-line lengths (inner edge of railhead); cut metal rail with a margin."},
        "sleepers": {"count": n, "spacing_mm": sp, "stations_mm": stations,
                     "poses": [[q.x, q.y, q.heading] for q in poses],
                     "size_mm": [p["sleeper_length_mm"], w, p["sleeper_thickness_mm"]]},
        "endpoints": [
            {"id": "A", "position": [0.0, 0.0, z_rail], "tangent": [-1.0, 0.0, 0.0], "curvature": start_curvature,
             "rail_top_z": z_rail, "gauge_mm": G, "rail_profile_id": rail["id"]},
            {"id": "B", "position": [end.x, end.y, z_rail], "tangent": [math.cos(end.heading), math.sin(end.heading), 0.0],
             "curvature": end_curvature, "rail_top_z": z_rail, "gauge_mm": G, "rail_profile_id": rail["id"]},
        ],
        "z": {"base_top": z_base, "sleeper_top": z_sleeper, "rail_top": z_rail, "printed_top": z_printed},
        "footprint": [list(q) for q in footprint],
        "printed_bbox": solid_bbox,
        "assembly_bbox": bbox(z_rail, xs, ys),
        "seats": {"rail_centre_offset_mm": rail_centre,
                  "shoulder_inner_gap_mm": rail["foot_width_mm"] + 2 * p["seat_clearance_mm"],
                  "shoulder_width_mm": p["shoulder_width_mm"], "shoulder_height_mm": p["shoulder_height_mm"]},
    }
    if transition:
        model["base_outline"] = [list(point) for point in base_outline]
    if integral_rails:
        model["rails"].update(integral=True, note="The rails are part of this print.")
    if details:
        model["sleeper_details"] = details
    if concrete:
        model["sleepers"].update(top_width_mm=top_width, lower_top_mm=z_base + 0.45 * p["sleeper_thickness_mm"])
    if skew:
        model["sleepers"].update(skew_rad=skews, cut_width_mm=cut_width, cut_length_mm=sl + w * math.sin(max_skew))
        if not transition:
            # The rotated tie ends can extend past the nominal equal-width strip.
            model["footprint"] = [list(point) for point in convex_hull(pts)]
            model["assembly_bbox"] = bbox(z_rail, [p[0] for p in pts], [p[1] for p in pts])
    if concrete or skew:
        model["seats"]["support_length_mm"] = shoulder_length
    if holes:
        model["mounting_holes"] = holes
    if joiner:
        model["end_joiner"] = joiner
    cant_mm = p.get("cant_mm", 0)
    if type(cant_mm) not in (int, float) or not math.isfinite(cant_mm) or cant_mm < 0:
        raise ValueError("Outer rail lift must be a finite nonnegative number")
    crosslevel_keys = ("start_crosslevel_mm", "end_crosslevel_mm")
    crosslevels = tuple(p.get(key, 0.0) for key in crosslevel_keys)
    if not all(type(value) in (int, float) and math.isfinite(value) for value in crosslevels):
        raise ValueError("Transition cross-level values must be finite numbers")
    if (any(crosslevels) and not transition) or (cant_mm and not isinstance(path, Arc)):
        raise GeometryInvalid("GEO-012", "Cant requires a circular curve or a transition curve with end cross-level settings.",
                              "Outer rail lift applies to circular curves. End cross-level applies to transitions.",
                              "Use the cant settings for the selected geometry.")
    for key in ("cant_mm", *crosslevel_keys):
        if not p.get(key):
            p.pop(key, None)
            model["params"].pop(key, None)
    if cant_mm or any(crosslevels):
        if skew or holes or joiner:
            raise GeometryInvalid("GEO-012", "Cant requires unskewed ties and no mounting holes or joiners.",
                                  "The banked solid uses continuous rail seats and a flat base.",
                                  "Turn off tie skew and fastening.")
        signed_lift = crosslevels if transition else (-path.sign * cant_mm,) * 2
        ratios = tuple(lift / (2 * rail_centre) for lift in signed_lift)
        if max(map(abs, ratios)) > math.sin(math.radians(10)):
            raise GeometryInvalid("GEO-012", "Cant exceeds the prototype's 10° roll limit.",
                                  "Steeper banks can leave too little printable base under the lower rail.",
                                  "Reduce the outer rail lift.")
        start_roll, end_roll = map(math.asin, ratios)
        if transition:
            model["cant"] = {"start_roll_rad": start_roll, "end_roll_rad": end_roll,
                             **dict(zip(crosslevel_keys, crosslevels, strict=True))}
            centerline["points_mm"] = [[pose.x, pose.y] for pose in cl]
        else:
            model["cant"] = {"outer_rail_lift_mm": cant_mm, "roll_rad": start_roll}
        banked = BankedTrack(model)
        try:
            model["printed_bbox"], model["footprint"] = banked.dimensions(model["footprint"])
        except ValueError as error:
            raise GeometryInvalid("GEO-012", str(error), "Banked track needs a flat base and clear joint faces.",
                                  "Reduce the rail height difference or check the base and tie dimensions.") from error
        for frame, pose, station in zip(model["endpoints"], (cl[0], end), (0, L), strict=True):
            frame["up"] = list(banked.profile.at(station).up(pose.heading))
        model["z"]["printed_top"] = model["printed_bbox"]["max"][2]
        high_rail_edge = rail_centre + rail["head_width_mm"] / 2
        assembly_top = max(z_rail + high_rail_edge * max(map(abs, ratios)), model["z"]["printed_top"])
        outline_xs, outline_ys = zip(*model["footprint"])
        model["assembly_bbox"] = bbox(assembly_top, outline_xs, outline_ys)
        if transition:
            left_len, right_len = (banked.profile.gauge_line_length(path, d) for d in (G / 2, -G / 2))
        else:
            offset = G / 2 * math.cos(start_roll)
            left_len, right_len = path.offset_length(offset), path.offset_length(-offset)
        model["rails"].update(left_gauge_line_mm=left_len, right_gauge_line_mm=right_len,
                              inner_gauge_line_mm=min(left_len, right_len), outer_gauge_line_mm=max(left_len, right_len))
    canon = json.dumps({"g": GENERATOR_VERSION, "p": {k: v for k, v in p.items() if k != "experimental_fields"}},
                       sort_keys=True, default=str)
    model["param_hash"] = hashlib.sha256(canon.encode()).hexdigest()
    return model
