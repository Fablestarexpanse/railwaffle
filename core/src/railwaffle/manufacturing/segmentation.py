"""Find safe cut paths using the actual connector-equipped geometry."""

import math
from dataclasses import dataclass, replace

from railwaffle.cad.primitives import has_fastening
from railwaffle.cad.print_bounds import Bounds
from railwaffle.manufacturing.bed import Bed, placement_candidates
from railwaffle.manufacturing.connectors import (
    ConnectorSpec, SegmentGeometry, apply_connectors, fastened_track, finite_number, validate_connector,
)
from railwaffle.manufacturing.segments import Interval, Segment, TrackSlices, cut_candidates, slice_track

_MAX_CUTS = 256
_MAX_EDGES = 32_768
_MAX_PATHS = 16
_CAD_TOLERANCE_MM = 1e-6


@dataclass(frozen=True)
class SegmentationOptions:
    mode: str = "auto"
    cut_stations_mm: tuple[float, ...] = ()
    protected_intervals_mm: tuple[Interval, ...] = ()
    preferred_stations_mm: tuple[float, ...] = ()
    min_segment_mm: float | None = None
    max_segment_mm: float | None = None
    allowance_mm: float = 0.0
    connector: ConnectorSpec = ConnectorSpec()
    priority: str = "fewest_joints"
    material: str | None = None


@dataclass(frozen=True)
class Joint:
    station_mm: float
    endpoint_ids: tuple[str, str]
    position: tuple[float, float, float]
    tangent: tuple[float, float, float]
    curvature: float
    elevation_mm: float
    cant_rad: float
    rail_top_z: float
    gauge_mm: float
    rail_profile_id: str
    connector: ConnectorSpec
    verification: str
    electrical: str = "unspecified"


@dataclass(frozen=True)
class CutPath:
    parts: tuple[SegmentGeometry, ...]
    joints: tuple[Joint, ...]


@dataclass(frozen=True)
class SegmentationResult:
    candidates: tuple[CutPath, ...] = ()
    code: str | None = None
    findings: tuple[dict, ...] = ()


def _refusal(code: str, why: str, action: str) -> SegmentationResult:
    return SegmentationResult(code=code, findings=({"code": code, "why": why, "action": action, "overridable": False},))


def _validate(options: SegmentationOptions, length: float, bed: Bed) -> None:
    if options.mode not in ("auto", "manual") or options.priority not in ("fewest_joints", "plate_utilization"):
        raise ValueError("choose a supported cut mode and optimization priority")
    if options.mode == "auto" and options.cut_stations_mm:
        raise ValueError("explicit cut stations require manual mode")
    for bound in (options.min_segment_mm, options.max_segment_mm):
        if bound is not None and (not finite_number(bound) or bound <= 0):
            raise ValueError("segment length bounds must be positive finite numbers")
    if options.min_segment_mm is not None and options.max_segment_mm is not None and options.min_segment_mm > options.max_segment_mm:
        raise ValueError("minimum segment length exceeds the maximum")
    if not finite_number(options.allowance_mm) or options.allowance_mm < 0:
        raise ValueError("print allowance must be finite and non-negative")
    if any(not finite_number(s) or not 0 < s < length for s in options.preferred_stations_mm):
        raise ValueError("preferred cut stations must be finite and internal to the source track")
    validate_connector(options.connector, bed, options.material)


def _within_lengths(length: float, options: SegmentationOptions) -> bool:
    return (options.min_segment_mm or 0) <= length <= (options.max_segment_mm or math.inf)


def _fits(part: SegmentGeometry, bed: Bed, allowance: float) -> SegmentGeometry:
    geometry = part.geometry
    placement = next(placement_candidates(geometry.positives, bed, allowance), None)
    if placement is None:
        raise ValueError("part with its connectors and print allowance does not fit the usable bed")
    return replace(part, placement=placement)


def _verify(part: SegmentGeometry, bed: Bed, allowance: float) -> SegmentGeometry:
    if not part.ends:
        return part
    from build123d import Rot

    placement = part.placement
    assert placement is not None
    solid = part.geometry.solid()
    bounds = (Rot(0, 0, placement.rotation_deg) * solid).bounding_box(optimal=True)
    dx, dy = placement.translation_mm
    x0, y0, x1, y1 = placement.reserved_rect
    tol = _CAD_TOLERANCE_MM
    if (abs(bounds.min.Z) > tol or bounds.max.Z > bed.max_z_mm + tol or
        bounds.min.X + dx - allowance < x0 - tol or bounds.min.Y + dy - allowance < y0 - tol or
        bounds.max.X + dx + allowance > x1 + tol or bounds.max.Y + dy + allowance > y1 + tol):
        raise ValueError("finished connector solid does not fit the selected placement")
    local = solid.bounding_box(optimal=True)
    return replace(part, geometry=replace(part.geometry, expected_bounds=Bounds(tuple(local.min), tuple(local.max))))


def _cut_path(parts: tuple[SegmentGeometry, ...], connector: ConnectorSpec) -> CutPath:
    joints = []
    for left, right in zip(parts, parts[1:]):
        pose = right.segment.pose
        first = right.segment.endpoints[0]
        status = "unverified until measured"
        if connector.style != "none" and connector.provenance is not None and connector.provenance.kind == "measured":
            status = "measured clearance; assembly unverified"
        joints.append(Joint(
            right.segment.station_range_mm[0], (left.segment.endpoints[1].id, first.id),
            (pose.x, pose.y, first.rail_top_z), (math.cos(pose.heading), math.sin(pose.heading), 0.0),
            first.curvature, 0.0, 0.0, first.rail_top_z, first.gauge_mm, first.rail_profile_id, connector, status,
        ))
    return CutPath(parts, tuple(joints))


_NO_SOLUTION_ACTION = "Try shorter intervals or more cuts, a smaller connector, a suitable rotation or a larger printer. Review protected intervals or enter safe manual cuts."
_LIMIT_ACTION = "Plan a shorter source, protect intervals where cuts are unnecessary, or enter safe manual cuts."


def _manual(model: dict, bed: Bed, options: SegmentationOptions) -> SegmentationResult:
    try:
        segments = slice_track(model, options.cut_stations_mm, protected=options.protected_intervals_mm)
    except ValueError as error:
        return _refusal("invalid_cut", str(error), "Enter strictly increasing cuts in unprotected gaps between sleepers.")
    parts = []
    for index, segment in enumerate(segments):
        start, stop = segment.station_range_mm
        try:
            if not _within_lengths(stop - start, options):
                raise ValueError("part violates the requested segment length bounds")
            part = apply_connectors(segment, options.connector, (index > 0, index < len(segments) - 1))
            parts.append(_verify(_fits(part, bed, options.allowance_mm), bed, options.allowance_mm))
        except ValueError as error:
            return _refusal("no_solution", f"Part {index + 1} ({start:g}–{stop:g} mm): {error}", _NO_SOLUTION_ACTION)
    return SegmentationResult((_cut_path(tuple(parts), options.connector),))


class _SearchLimit(Exception):
    pass


def _automatic(model: dict, bed: Bed, options: SegmentationOptions, cuts: list[float]) -> SegmentationResult:
    source = TrackSlices(model)
    last = len(cuts) + 1
    stations = (0.0, *cuts, source.path.length)
    diagonal = max((math.hypot(x1 - x0, y1 - y0) for x0, y0, x1, y1 in bed.usable_rects), default=0)
    edges: dict[tuple[int, int], SegmentGeometry | None] = {}
    verified: dict[tuple[int, int], SegmentGeometry] = {}
    limit = _MAX_PATHS if options.priority == "plate_utilization" else 1

    def edge(start: int, stop: int) -> SegmentGeometry | None:
        key = (start, stop)
        if key not in edges:
            if len(edges) >= _MAX_EDGES:
                raise _SearchLimit
            a, b = stations[start], stations[stop]
            pa, pb = source.path.pose_at(a), source.path.pose_at(b)
            part = None
            if _within_lengths(b - a, options) and math.hypot(pb.x - pa.x, pb.y - pa.y) <= diagonal + 1e-9:
                try:
                    raw = source.interval(a, b)
                    part = _fits(apply_connectors(raw, options.connector, (start != 0, stop != last)), bed, options.allowance_mm)
                except ValueError:
                    pass
            edges[key] = part
        return edges[key]

    def paths() -> list[tuple[int, float, tuple[int, ...]]]:
        best: list[list[tuple[int, float, tuple[int, ...]]]] = [[(0, 0, (0,))]]
        for stop, station in enumerate(stations[1:], 1):
            penalty = 0 if stop == last else min((abs(station - preferred) for preferred in options.preferred_stations_mm), default=0)
            candidates = [
                (count + 1, cost + penalty, (*route, stop))
                for start, prefixes in enumerate(best)
                if prefixes and edge(start, stop) is not None
                for count, cost, route in prefixes
            ]
            best.append(sorted(candidates)[:limit])
        return best[-1]

    while routes := paths():
        candidates = []
        for _, _, route in routes:
            parts = []
            for key in zip(route, route[1:]):
                part = edges[key]
                assert part is not None
                if key not in verified:
                    try:
                        verified[key] = _verify(part, bed, options.allowance_mm)
                    except ValueError:
                        edges[key] = None
                        break
                parts.append(verified[key])
            else:
                candidates.append(_cut_path(tuple(parts), options.connector))
                continue
            break  # Recompute ranked routes once an edge is ruled out by its finished solid.
        else:
            return SegmentationResult(tuple(candidates))
    return _refusal("no_solution", "No sequence of unprotected cuts produces parts that fit with the selected constraints.", _NO_SOLUTION_ACTION)


def plan_segmentation(model: dict, bed: Bed, options: SegmentationOptions) -> SegmentationResult:
    try:
        length = model["centerline"]["length_mm"]
        _validate(options, length, bed)
    except ValueError as error:
        return _refusal("invalid_options", str(error), "Correct the bounds, cut options, or connector calibration and try again.")
    if has_fastening(model):
        if options.cut_stations_mm or options.connector.style != "none" or not _within_lengths(length, options):
            return _refusal("fastening_whole_only", "Mounting holes and end joiners require a whole part.",
                            "Remove cut options and use a bed that fits the entire piece.")
        try:
            part = _fits(fastened_track(model), bed, options.allowance_mm)
            part = _verify(part, bed, options.allowance_mm)
        except ValueError as error:
            return _refusal("no_solution", str(error), "Check the whole-part size and fastening settings.")
        return SegmentationResult((_cut_path((part,), options.connector),))
    if model["rails"].get("integral") and (options.cut_stations_mm or options.connector.style != "none"):
        return _refusal("printed_rail_whole_only", "Fully printed rails require a whole straight part without cut connectors.",
                        "Remove cuts and connectors and use a printer bed that fits the entire part.")
    if model["centerline"]["kind"] == "transition" and (options.cut_stations_mm or options.connector.style != "none"):
        return _refusal("transition_whole_only", "Transition manufacturing requires a whole part without cut connectors.",
                        "Remove the cuts and connectors and use a printer bed that fits the complete transition.")
    if options.mode == "manual":
        return _manual(model, bed, options)
    try:
        cuts = cut_candidates(model, options.protected_intervals_mm)
    except ValueError as error:
        return _refusal("invalid_options", str(error), "Enter protected intervals within the source track.")
    if model["printed_bbox"]["size"][2] > bed.max_z_mm:
        return _refusal("no_solution", "Track height exceeds the printer limit; cuts only shorten the part.", "Use a printer with more Z travel or reduce track height.")
    if _within_lengths(length, options):
        try:
            segment, = slice_track(model, (), protected=options.protected_intervals_mm)
            part = _fits(apply_connectors(segment, options.connector, (False, False)), bed, options.allowance_mm)
        except ValueError:
            pass
        else:
            if options.priority == "fewest_joints" or not cuts:
                return SegmentationResult((_cut_path((part,), options.connector),))
    if len(cuts) > _MAX_CUTS:
        return _refusal("search_limit", "The source has more than 256 candidate cut stations.", _LIMIT_ACTION)
    try:
        return _automatic(model, bed, options, cuts)
    except _SearchLimit:
        return _refusal("search_limit", "The search reached 32,768 interval checks.", _LIMIT_ACTION)
