import math
from copy import deepcopy

import pytest

from railwaffle.cad.primitives import AnnularSector, Box, from_model
from railwaffle.data.registry import Registry
from railwaffle.generators.track import generate
from railwaffle.manufacturing.segments import cut_candidates, slice_track


@pytest.fixture(scope="module")
def registry():
    return Registry.load()


def _source(registry, angle):
    params = {"kind": "straight", "length_mm": 300} if angle is None else {
        "kind": "curve", "radius_mm": 356, "angle_deg": angle,
    }
    return generate(registry, {"scale_id": "nmra-ho", **params})


def _rotate(x, y, heading):
    return x * math.cos(heading) - y * math.sin(heading), x * math.sin(heading) + y * math.cos(heading)


def _world_endpoint(segment, endpoint):
    dx, dy = _rotate(*endpoint.position[:2], segment.pose.heading)
    tx, ty = _rotate(*endpoint.tangent[:2], segment.pose.heading)
    return (segment.pose.x + dx, segment.pose.y + dy, endpoint.position[2]), (tx, ty, endpoint.tangent[2])


@pytest.mark.parametrize("angle", [None, 180, -180])
def test_reassembles_without_moving_sleepers(registry, angle):
    model = _source(registry, angle)
    original = deepcopy(model)
    candidates = cut_candidates(model, ())
    cuts = [candidates[len(candidates) // 3], candidates[2 * len(candidates) // 3]]
    segments = slice_track(model, cuts)
    assert model == original
    assert segments == slice_track(model, cuts)
    assert len({segment.id for segment in segments}) == len(segments) == 3
    original_boxes = from_model(model)[1:]
    box_index = 0
    absolute_stations = []
    for segment in segments:
        start, stop = segment.station_range_mm
        assert stop > start
        base = segment.primitives[0]
        if angle is None:
            assert isinstance(base, Box)
            assert base.length == pytest.approx(stop - start)
            assert segment.pose.x + base.x - base.length / 2 == pytest.approx(start)
        else:
            assert isinstance(base, AnnularSector)
            cx, cy = _rotate(base.cx, base.cy, segment.pose.heading)
            assert (segment.pose.x + cx, segment.pose.y + cy) == pytest.approx((0, math.copysign(356, angle)), abs=1e-6)
            assert base.sweep == pytest.approx((stop - start) * model["centerline"]["curvature"])
        absolute_stations.extend(start + s for s in segment.sleeper_stations_mm)
        for box in segment.primitives[1:]:
            source = original_boxes[box_index]
            box_index += 1
            x, y = _rotate(box.x, box.y, segment.pose.heading)
            assert (segment.pose.x + x, segment.pose.y + y, box.heading + segment.pose.heading) == pytest.approx(
                (source.x, source.y, source.heading), abs=1e-6,
            )
            assert (box.z0, box.length, box.width, box.height, box.role) == (
                source.z0, source.length, source.width, source.height, source.role,
            )
        for endpoint in segment.endpoints:
            assert endpoint.gauge_mm == model["gauge_mm"]
            assert endpoint.rail_top_z == model["z"]["rail_top"]
            assert endpoint.rail_profile_id == model["rail"]["id"]
            assert endpoint.curvature == model["centerline"]["curvature"]
    assert box_index == len(original_boxes)
    assert absolute_stations == pytest.approx(model["sleepers"]["stations_mm"], abs=1e-6)
    for left, right in zip(segments, segments[1:]):
        assert left.station_range_mm[1] == right.station_range_mm[0]
        left_pos, left_tangent = _world_endpoint(left, left.endpoints[1])
        right_pos, right_tangent = _world_endpoint(right, right.endpoints[0])
        assert left_pos == pytest.approx(right_pos, abs=1e-6)
        assert left_tangent == pytest.approx(tuple(-value for value in right_tangent), abs=1e-6)
    outer_frames = [(segments[0], segments[0].endpoints[0]), (segments[-1], segments[-1].endpoints[1])]
    for (segment, endpoint), source in zip(outer_frames, model["endpoints"]):
        position, tangent = _world_endpoint(segment, endpoint)
        assert position == pytest.approx(source["position"], abs=1e-6)
        assert tangent == pytest.approx(source["tangent"], abs=1e-6)


def test_cut_inside_sleeper_or_protected_zone_is_refused(registry):
    model = _source(registry, None)
    original = deepcopy(model)
    with pytest.raises(ValueError, match="between whole sleepers"):
        slice_track(model, [model["sleepers"]["stations_mm"][5]])
    midpoint = cut_candidates(model, ())[5]
    protected = [(midpoint - 0.1, midpoint + 0.1)]
    with pytest.raises(ValueError, match="protected"):
        slice_track(model, [midpoint + 0.1], protected=protected)
    alternatives = [s for s in cut_candidates(model, protected) if abs(s - midpoint) < 2]
    assert len(alternatives) == 2
    for cut in alternatives:
        assert len(slice_track(model, [cut], protected=protected)) == 2
    assert model == original


def test_refuses_empty_segment_duplicate_or_nonfinite_cut(registry):
    model = _source(registry, None)
    midpoint = cut_candidates(model, ())[0]
    with pytest.raises(ValueError, match="whole sleeper"):
        slice_track(model, [midpoint - 0.2, midpoint + 0.2])
    with pytest.raises(ValueError, match="increasing"):
        slice_track(model, [midpoint, midpoint])
    with pytest.raises(ValueError, match="finite"):
        slice_track(model, [float("nan")])
    with pytest.raises(ValueError, match="internal"):
        slice_track(model, [0])


def test_unsplit_and_single_sleeper_source(registry):
    model = generate(registry, {"scale_id": "nmra-ho", "kind": "straight", "length_mm": 4})
    assert cut_candidates(model, ()) == []
    segment, = slice_track(model, [])
    assert segment.station_range_mm == (0, 4)
    assert segment.sleeper_stations_mm == (2,)
    assert segment.primitives == tuple(from_model(model))
