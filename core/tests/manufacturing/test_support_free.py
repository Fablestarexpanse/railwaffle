import pytest
import trimesh

from railwaffle.cad.primitives import from_model
from railwaffle.data.registry import Registry
from railwaffle.export.files import export_stl, export_stl_solid
from railwaffle.generators.track import generate
from railwaffle.manufacturing.bed import resolve_bed
from railwaffle.manufacturing.connectors import ConnectorProvenance, ConnectorSpec
from railwaffle.manufacturing.printers import custom_profile
from railwaffle.manufacturing.segmentation import SegmentationOptions, plan_segmentation
from railwaffle.manufacturing.support_free import require_flat_support


@pytest.mark.parametrize("track", [
    {"kind": "straight", "length_mm": 120},
    {"kind": "curve", "radius_mm": 356, "angle_deg": 30},
    {"kind": "curve", "radius_mm": 356, "angle_deg": -30},
])
def test_finished_track_stl_prints_flat_without_unsupported_faces(track, tmp_path):
    model = generate(Registry.load(), dict(track, scale_id="nmra-ho"))
    path = tmp_path / "track.stl"
    report = export_stl(from_model(model), model["printed_bbox"], path)
    assert report["ok"], report
    require_flat_support(trimesh.load(path, force="mesh"))


def test_connector_parts_stay_grounded(tmp_path):
    model = generate(Registry.load(), {"kind": "straight", "scale_id": "nmra-ho", "length_mm": 300})
    spec = ConnectorSpec("top_slot", 5, 1, 0.9, 0.2, ConnectorProvenance("user_experimental"))
    bed = resolve_bed(custom_profile(180, 180, 180, 0.4))
    result = plan_segmentation(model, bed, SegmentationOptions("manual", (150,), connector=spec))
    assert result.candidates, result.findings
    for part in result.candidates[0].parts:
        path = tmp_path / f"{part.id}.stl"
        bounds = part.geometry.expected_bounds
        expected = {"min": bounds.min_mm, "size": [hi - lo for lo, hi in zip(bounds.min_mm, bounds.max_mm)]}
        report = export_stl_solid(part.geometry.solid(), expected, path)
        assert report["ok"], report
        require_flat_support(trimesh.load(path, force="mesh"))


def test_raised_overhang_is_refused_even_on_a_watertight_solid(tmp_path):
    from railwaffle.cad.primitives import Box

    path = tmp_path / "overhang.stl"
    footprint = Box(0, 0, 0, 20, 22, 1.2, 0, "base")
    raised = Box(0, 0, 1.2, 2.5, 30, 2, 0, "sleeper")
    report = export_stl([footprint, raised], {"size": [20, 30, 3.2]}, path)
    assert report["ok"], report
    with pytest.raises(ValueError, match="unsupported underside"):
        require_flat_support(trimesh.load(path, force="mesh"))


def test_floating_part_is_refused():
    model = trimesh.creation.box(extents=(10, 10, 2))
    model.apply_translation((0, 0, 1.2))
    with pytest.raises(ValueError, match="sit flat"):
        require_flat_support(model)
