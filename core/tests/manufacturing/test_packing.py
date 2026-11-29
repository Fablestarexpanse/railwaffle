from dataclasses import replace

import pytest

from railwaffle.cad.primitives import Box
from railwaffle.cad.print_bounds import rotated_bounds
from railwaffle.data.registry import Registry
from railwaffle.generators.track import generate
from railwaffle.manufacturing.bed import resolve_bed
from railwaffle.manufacturing.connectors import ConnectorSpec, PrintableGeometry, apply_connectors
from railwaffle.manufacturing.packing import PlatePlacement, choose_plan, pack_segments, reposition_plan, validate_placements
from railwaffle.manufacturing.printers import custom_profile
from railwaffle.manufacturing.segmentation import CutPath, SegmentationOptions
from railwaffle.manufacturing.segments import slice_track


@pytest.fixture(scope="module")
def part_factory():
    model = generate(Registry.load(), {"scale_id": "nmra-ho", "kind": "straight", "length_mm": 100})
    segment, = slice_track(model, [])
    default = apply_connectors(segment, ConnectorSpec(), (False, False))

    def part(part_id, width, depth, height=2):
        boxes = (Box(width / 2, depth / 2, 0, width, depth, height, 0, "base"),)
        return replace(default, id=part_id, geometry=PrintableGeometry(boxes, (), rotated_bounds(boxes, 0)))

    return part


def _bed(width, depth, height=100):
    return resolve_bed(custom_profile(width, depth, height, 0.4, 0))


def test_two_parts_move_to_second_plate_when_required(part_factory):
    parts = [part_factory("b", 80, 80), part_factory("a", 80, 80)]
    bed = _bed(100, 100)
    plates = pack_segments(parts, bed, 0)
    assert [plate.plate_index for plate in plates] == [0, 1]
    placements = [placement for plate in plates for placement in plate.placements]
    assert [p.part_id for p in placements] == ["a", "b"]
    assert [p.rotation_deg for p in placements] == [0, 0]
    assert [p.reserved_rect for p in placements] == [(0, 0, 80, 80)] * 2
    assert validate_placements(parts, bed, 0, placements) == []
    assert pack_segments(list(reversed(parts)), bed, 0) == plates


def test_no_overlap_across_usable_rectangles(part_factory):
    profile = custom_profile(100, 100, 100, 0.4, 0)
    profile["bed"]["excluded_regions"] = [[[0, 0], [30, 0], [30, 30], [0, 30]]]
    bed = resolve_bed(profile)
    parts = [part_factory("a", 45, 40), part_factory("b", 40, 45)]
    submitted = [PlatePlacement("a", 0, 0, (35, 20)), PlatePlacement("b", 0, 0, (20, 35))]
    findings = validate_placements(parts, bed, 0, submitted)
    assert [finding["code"] for finding in findings] == ["overlap"]
    assert set(findings[0]["part_ids"]) == {"a", "b"}
    plates = pack_segments(parts, bed, 0)
    assert len(plates) == 1
    assert validate_placements(parts, bed, 0, plates[0].placements) == []


def test_manual_rotation_and_translation_rechecked(part_factory):
    part = part_factory("a", 70, 20)
    bed = _bed(40, 100)
    plan = choose_plan([CutPath((part,), ())], bed, SegmentationOptions(allowance_mm=2))
    valid = PlatePlacement("a", 0, 90, (30, 5), (0, 0, 1, 1))
    revised, findings = reposition_plan(plan, bed, [valid])
    assert not findings
    assert revised.plates[0].placements[0].reserved_rect == pytest.approx((8, 3, 32, 77))
    moved, findings = reposition_plan(revised, bed, [replace(valid, rotation_deg=0)])
    assert findings[0]["code"] == "outside_usable_bed"
    assert moved is revised


def test_padded_edges_may_touch(part_factory):
    parts = [part_factory("a", 46, 20), part_factory("b", 46, 20)]
    bed = _bed(100, 24)
    plate, = pack_segments(parts, bed, 2)
    assert [p.reserved_rect for p in plate.placements] == [(0, 0, 50, 24), (50, 0, 100, 24)]


def test_circular_bed_uses_safe_area_and_height(part_factory):
    profile = custom_profile(100, 100, 5, 0.4, 5)
    profile["bed"].update(shape="circle", diameter_mm=100)
    bed = resolve_bed(profile)
    part = part_factory("a", 20, 20)
    plate, = pack_segments([part], bed, 0)
    assert plate.placements[0].reserved_rect[0] < 0
    assert validate_placements([part], bed, 0, [PlatePlacement("a", 0, 0, (29, 0))])[0]["code"] == "outside_usable_bed"
    too_high = part_factory("a", 20, 20, height=6)
    assert validate_placements([too_high], bed, 0, plate.placements)[0]["code"] == "height_limit"


def test_invalid_manual_ids_and_pose_are_refused(part_factory):
    parts = [part_factory("a", 10, 10)]
    pin = PlatePlacement("a", 0, 0, (0, 0))
    bed = _bed(100, 100)
    assert {f["code"] for f in validate_placements(parts, bed, 0, [replace(pin, part_id="z")])} == {"unknown_part", "missing_part"}
    assert validate_placements(parts, bed, 0, [pin, pin])[0]["code"] == "duplicate_part"
    for invalid in [replace(pin, rotation_deg=float("inf")), replace(pin, translation_mm=(0, float("nan"))), replace(pin, plate_index=-1)]:
        assert validate_placements(parts, bed, 0, [invalid])[0]["code"] == "invalid_pose"


def test_priority_fewest_joints_is_independent_of_plates(part_factory):
    two = CutPath((part_factory("a", 80, 80), part_factory("b", 80, 80)), ())
    three = CutPath(tuple(part_factory(ch, 29, 80) for ch in "cde"), ())
    bed = _bed(100, 100)
    assert len(choose_plan([three, two], bed, SegmentationOptions()).parts) == 2
    best = choose_plan([two, three], bed, SegmentationOptions(priority="plate_utilization"))
    assert len(best.parts) == 3 and len(best.plates) == 1
    assert best.plates[0].used_fraction == pytest.approx(3 * 29 * 80 / 100**2)


def test_report_fraction_uses_union_of_overlapping_usable_rectangles(part_factory):
    profile = custom_profile(100, 100, 100, 0.4, 0)
    profile["bed"]["excluded_regions"] = [[[0, 0], [30, 0], [30, 30], [0, 30]]]
    plate, = pack_segments([part_factory("a", 25, 20)], resolve_bed(profile), 0)
    assert plate.used_fraction == pytest.approx(500 / 9100)
