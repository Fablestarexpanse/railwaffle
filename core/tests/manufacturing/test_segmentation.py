from dataclasses import replace

import pytest

from railwaffle.data.registry import Registry
from railwaffle.export.files import export_step_solid, export_stl_solid
from railwaffle.generators.track import generate
from railwaffle.manufacturing.bed import resolve_bed
from railwaffle.manufacturing.connectors import ConnectorProvenance, ConnectorSpec, build_connector_coupon
from railwaffle.manufacturing.printers import custom_profile
from railwaffle.manufacturing.segmentation import SegmentationOptions, plan_segmentation


@pytest.fixture(scope="module")
def registry():
    return Registry.load()


def _model(registry, length=300):
    return generate(registry, {"scale_id": "nmra-ho", "kind": "straight", "length_mm": length})


def _spec(clearance=0.4):
    return ConnectorSpec("top_slot", 5, 1, 0.9, clearance, ConnectorProvenance("user_experimental"))


def _bed(width=180, depth=180, z=180, margin=5):
    return resolve_bed(custom_profile(width, depth, z, 0.4, margin))


def test_oversize_straight_minimum_two_segments(registry):
    bed = _bed()
    long = plan_segmentation(_model(registry), bed, SegmentationOptions())
    short = plan_segmentation(_model(registry, 120), bed, SegmentationOptions())
    assert len(long.candidates[0].parts) == 2
    assert len(short.candidates[0].parts) == 1


def test_connector_extension_changes_fit(registry):
    model = _model(registry)
    bed = _bed(150, 30, margin=0)
    options = SegmentationOptions(mode="manual", cut_stations_mm=(150,))
    assert plan_segmentation(model, bed, options).candidates
    result = plan_segmentation(model, bed, replace(options, connector=_spec()))
    assert result.code == "no_solution"
    assert "fit" in result.findings[0]["why"]


def test_auto_finds_a_shorter_cut_path_with_connectors(registry):
    model = _model(registry)
    options = SegmentationOptions(connector=_spec(), preferred_stations_mm=(150,))
    result = plan_segmentation(model, _bed(150, 30, margin=0), options)
    path = result.candidates[0]
    assert len(path.parts) == 3
    assert all(part.placement is not None for part in path.parts)
    assert all(part.geometry.expected_bounds.max_mm[0] <= 150 + 1e-6 for part in path.parts)


def test_connected_parts_reopen_and_assemble_with_clearance(registry, tmp_path):
    from build123d import Pos

    model = _model(registry)
    options = SegmentationOptions(mode="manual", cut_stations_mm=(150,), connector=_spec())
    result = plan_segmentation(model, _bed(), options)
    left, right = result.candidates[0].parts
    join, = result.candidates[0].joints
    assert join.position == (150, 0, model["z"]["rail_top"])
    assert join.endpoint_ids == (left.segment.endpoints[1].id, right.segment.endpoints[0].id)
    assert join.verification == "unverified until measured"
    lsolid, rsolid = left.geometry.solid(), right.geometry.solid()
    inter = lsolid & (Pos(150, 0, 0) * rsolid)
    assert inter is None or sum(solid.volume for solid in inter.solids()) == pytest.approx(0, abs=1e-7)
    slot, = right.geometry.slots
    assert slot.width == pytest.approx(5.8)
    assert slot.x + slot.length / 2 == pytest.approx(1.4)
    assert result == plan_segmentation(model, _bed(), options)
    revised = plan_segmentation(model, _bed(), replace(options, connector=_spec(0.3)))
    assert [p.id for p in revised.candidates[0].parts] != [left.id, right.id]
    for name, geometry in (("track", right.geometry), *build_connector_coupon(_spec()).items()):
        solid = geometry.solid()
        bounds = geometry.expected_bounds
        expected = {"min": bounds.min_mm, "size": [hi - lo for lo, hi in zip(bounds.min_mm, bounds.max_mm)]}
        assert export_stl_solid(solid, expected, tmp_path / f"{name}.stl")["ok"]
        assert export_step_solid(solid, expected, tmp_path / f"{name}.step")["ok"]


def test_manual_station_violates_protected_interval(registry):
    options = SegmentationOptions(mode="manual", cut_stations_mm=(150,), protected_intervals_mm=((149, 151),))
    result = plan_segmentation(_model(registry), _bed(), options)
    assert result.code == "invalid_cut"
    assert "protected" in result.findings[0]["why"]


@pytest.mark.parametrize("bed,options,code", [
    (_bed(), SegmentationOptions(min_segment_mm=120, max_segment_mm=100), "invalid_options"),
    (_bed(z=2), SegmentationOptions(), "no_solution"),
    (_bed(), SegmentationOptions(protected_intervals_mm=((0, 300),)), "no_solution"),
    (_bed(), SegmentationOptions(connector=ConnectorSpec("top_slot", 5, 1, 0.9, float("nan"))), "invalid_options"),
    (_bed(), SegmentationOptions(connector=_spec(0.29)), "invalid_options"),
])
def test_no_solution_reports_alternatives(registry, bed, options, code):
    result = plan_segmentation(_model(registry), bed, options)
    assert result.code == code
    assert not result.candidates and result.findings[0]["action"]


def test_measured_connector_requires_matching_setup(registry):
    spec = replace(_spec(), provenance=ConnectorProvenance("measured", "model-A", 0.4, "PLA", "measurement-7"))
    options = SegmentationOptions(connector=spec, material="PETG")
    profile = {**custom_profile(180, 180, 180, 0.4), "id": "model-A"}
    result = plan_segmentation(_model(registry), resolve_bed(profile), options)
    assert result.code == "invalid_options"
    assert "material" in result.findings[0]["why"]
