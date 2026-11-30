"""Slice generated track at source stations without regenerating its sleepers."""

import hashlib
import math
from bisect import bisect_left
from collections.abc import Iterator, Sequence
from dataclasses import dataclass, replace

from railwaffle.cad.build import ARC_CHORD_TOL_MM
from railwaffle.cad.primitives import Bore, Box, PolygonPrism, Primitive, from_model, mounting_bores, sleeper_groups, track_base, whole_part_only
from railwaffle.cad.print_bounds import rotated_bounds
from railwaffle.geometry.path import Arc, Line, Pose, sleeper_end_allowance
from railwaffle.geometry.transition import Transition

Interval = tuple[float, float]
_STATION_EPSILON_MM = 1e-9


@dataclass(frozen=True)
class Endpoint:
    id: str
    position: tuple[float, float, float]
    tangent: tuple[float, float, float]
    curvature: float
    rail_top_z: float
    gauge_mm: float
    rail_profile_id: str


@dataclass(frozen=True)
class Segment:
    id: str
    pose: Pose
    station_range_mm: Interval
    sleeper_stations_mm: tuple[float, ...]
    primitives: tuple[Primitive, ...]
    endpoints: tuple[Endpoint, Endpoint]
    holes: tuple[Bore, ...] = ()


def _finite(value: float) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _protected_intervals(protected: Sequence[Interval], length: float) -> list[Interval]:
    intervals = []
    for interval in protected:
        if not isinstance(interval, (tuple, list)) or len(interval) != 2:
            raise ValueError("each protected interval must contain two stations")
        low, high = interval
        if not (_finite(low) and _finite(high) and 0 <= low <= high <= length):
            raise ValueError("protected interval endpoints must be finite, ordered and inside the source track")
        intervals.append((low, high))
    return sorted(intervals)


def _safe_gaps(model: dict) -> Iterator[Interval]:
    stations = model["sleepers"]["stations_mm"]
    length, width, _ = model["sleepers"]["size_mm"]
    width = model["sleepers"].get("cut_width_mm", width)
    length = model["sleepers"].get("cut_length_mm", length)
    if model["centerline"]["kind"] == "transition":
        peak = Transition.from_centerline(model["centerline"]).peak_curvature
        half = (width / 2) / (1 - length * peak / 2)
    else:
        half = sleeper_end_allowance(width, length, model["centerline"]["radius_mm"]) / 2
    for left, right in zip(stations, stations[1:]):
        if right - left > 2 * (half + _STATION_EPSILON_MM):
            yield left + half, right - half


def cut_candidates(model: dict, protected: Sequence[Interval]) -> list[float]:
    """Offer the midpoint of each unprotected span of an inter-sleeper gap."""
    intervals = _protected_intervals(protected, model["centerline"]["length_mm"])
    if whole_part_only(model):
        return []
    cuts = []
    for low, high in _safe_gaps(model):
        for start, stop in intervals:
            if stop <= low:
                continue
            if start >= high:
                break
            if start - low > 2 * _STATION_EPSILON_MM:
                cuts.append((low + start) / 2)
            low = max(low, stop)
            if low >= high:
                break
        if high - low > 2 * _STATION_EPSILON_MM:
            cuts.append((low + high) / 2)
    return cuts


def _path(model: dict) -> Line | Arc | Transition:
    centerline = model["centerline"]
    if centerline["kind"] == "straight":
        return Line(centerline["length_mm"])
    if centerline["kind"] == "curve":
        return Arc(centerline["radius_mm"], centerline["angle_rad"])
    if centerline["kind"] == "transition":
        return Transition.from_centerline(centerline)
    raise ValueError("unknown track path for manufacturing")


def _local_boxes(boxes: Sequence[Box], pose: Pose) -> Iterator[Box]:
    cos, sin = math.cos(pose.heading), math.sin(pose.heading)
    for box in boxes:
        dx, dy = box.x - pose.x, box.y - pose.y
        yield replace(box, x=dx * cos + dy * sin, y=-dx * sin + dy * cos, heading=box.heading - pose.heading)


def _slice(model: dict, path: Line | Arc | Transition, start: float, stop: float,
           local_stations: tuple[float, ...], groups: Sequence[tuple[Box, ...]]) -> Segment:
    segment_id = hashlib.sha256(f"{model['param_hash']}:{start:.6f}:{stop:.6f}".encode()).hexdigest()[:16]
    pose = path.pose_at(start)
    if whole_part_only(model):
        if start != 0 or stop != path.length:
            raise ValueError("this track design can only be manufactured as a whole part")
        endpoints = tuple(Endpoint(
            f"{segment_id}:{frame['id']}", tuple(frame["position"]), tuple(frame["tangent"]), frame["curvature"],
            frame["rail_top_z"], frame["gauge_mm"], frame["rail_profile_id"],
        ) for frame in model["endpoints"])
        return Segment(segment_id, pose, (start, stop), local_stations, tuple(from_model(model)), endpoints, mounting_bores(model))
    distance = stop - start
    params = model["params"]
    width, thickness = params["base_width_mm"], params["base_thickness_mm"]
    if isinstance(path, Transition):
        start_curvature, stop_curvature = path.curvature_at(start), path.curvature_at(stop)
        local_path = Transition(distance, start_curvature, stop_curvature)
        outline = local_path.outline(width / 2, ARC_CHORD_TOL_MM)
        base = PolygonPrism(outline, 0.0, thickness, "base")
    elif isinstance(path, Arc):
        start_curvature = stop_curvature = path.curvature
        sweep = path.angle if start == 0 and stop == path.length else path.curvature * distance
        local_path = Arc(path.radius, sweep)
        base = track_base(distance, width, thickness, path.radius, sweep)
    else:
        start_curvature = stop_curvature = 0.0
        local_path = Line(distance)
        base = track_base(distance, width, thickness, None, 0.0)
    primitives = (base, *(box for group in groups for box in _local_boxes(group, pose)))
    end = local_path.pose_at(distance)
    z = model["z"]["rail_top"]
    metadata = (z, model["gauge_mm"], model["rail"]["id"])
    endpoints = (
        Endpoint(f"{segment_id}:A", (0.0, 0.0, z), (-1.0, 0.0, 0.0), start_curvature, *metadata),
        Endpoint(f"{segment_id}:B", (end.x, end.y, z), (math.cos(end.heading), math.sin(end.heading), 0.0), stop_curvature, *metadata),
    )
    return Segment(segment_id, pose, (start, stop), local_stations, primitives, endpoints)


class TrackSlices:
    """Reuse source primitives when evaluating several intervals at validated cuts."""

    def __init__(self, model: dict):
        self.model = model
        self.path = _path(model)
        self.stations = model["sleepers"]["stations_mm"]
        self.groups = tuple(sleeper_groups(model))

    def clears_cut(self, station: float) -> bool:
        if not isinstance(self.path, Transition):
            return True
        pose = self.path.pose_at(station)
        for sleeper_station, group in zip(self.stations, self.groups, strict=True):
            bounds = rotated_bounds(_local_boxes(group, pose), 0)
            if sleeper_station < station:
                if bounds.max_mm[0] >= -_STATION_EPSILON_MM:
                    return False
            elif bounds.min_mm[0] <= _STATION_EPSILON_MM:
                return False
        return True

    def interval(self, start: float, stop: float) -> Segment:
        first, end = bisect_left(self.stations, start), bisect_left(self.stations, stop)
        if first == end:
            raise ValueError(f"segment from {start:g} to {stop:g} mm must contain at least one whole sleeper")
        local = tuple(station - start for station in self.stations[first:end])
        return _slice(self.model, self.path, start, stop, local, self.groups[first:end])


def slice_track(model: dict, stations_mm: Sequence[float], *, protected: Sequence[Interval] = ()) -> list[Segment]:
    """Apply ordered, interior cuts and return each part in its own start frame."""
    if model.get("cant"):
        raise ValueError("Banked curves use whole-track export")
    length = model["centerline"]["length_mm"]
    intervals = _protected_intervals(protected, length)
    cuts = tuple(stations_mm)
    if cuts and whole_part_only(model):
        raise ValueError("this track design can only be manufactured as a whole part")
    if any(not _finite(cut) for cut in cuts):
        raise ValueError("cut stations must be finite numbers")
    if any(not 0 < cut < length for cut in cuts):
        raise ValueError("cut stations must be internal to the source track")
    if any(left >= right for left, right in zip(cuts, cuts[1:])):
        raise ValueError("cut stations must be strictly increasing")

    gaps = tuple(_safe_gaps(model))
    source = TrackSlices(model)
    for cut in cuts:
        if any(start <= cut <= stop for start, stop in intervals):
            raise ValueError(f"cut at {cut:g} mm is in a protected interval")
        if not any(low + _STATION_EPSILON_MM < cut < high - _STATION_EPSILON_MM for low, high in gaps) or not source.clears_cut(cut):
            raise ValueError(f"cut at {cut:g} mm must lie between whole sleepers")

    boundaries = (0.0, *cuts, length)
    return [source.interval(start, stop) for start, stop in zip(boundaries, boundaries[1:])]
