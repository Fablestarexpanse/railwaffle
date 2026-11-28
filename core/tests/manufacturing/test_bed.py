import math

import pytest
from build123d import Rot

from railwaffle.cad.build import to_build123d
from railwaffle.cad.primitives import AnnularSector, Box
from railwaffle.cad.print_bounds import rotated_bounds
from railwaffle.manufacturing.bed import placement_candidates, resolve_bed
from railwaffle.manufacturing.printers import custom_profile, fit


def test_triangle_rejects_outside_bbox():
    profile = custom_profile(180, 180, 180, 0.4, 5)
    profile["bed"]["polygon_mm"] = [[0, 0], [180, 0], [0, 180]]
    footprint = [[0, 0], [160, 0], [160, 160], [0, 160]]
    assert not fit(footprint, 4, profile)["fits"]
    bed = resolve_bed(profile)
    assert bed.usable_rects
    for x_min, y_min, x_max, y_max in bed.usable_rects:
        assert x_min >= 5 and y_min >= 5
        assert (180 - x_max - y_max) / math.sqrt(2) >= 5
    assert next(placement_candidates([Box(20, 10, 0, 40, 20, 2, 0, "base")], bed, 0), None)


def test_circle_keeps_conservative_square():
    profile = custom_profile(100, 100, 100, 0.4, 5)
    profile["bed"].update(shape="circle", diameter_mm=100)
    bed = resolve_bed(profile)
    half = 50 / math.sqrt(2) - 5
    assert bed.usable_rects == ((-half, -half, half, half),)
    assert all(math.hypot(x, y) == pytest.approx(50) for x, y in bed.outline_mm)


def test_exclusion_and_margin_are_applied():
    profile = custom_profile(100, 100, 100, 0.4, 5)
    profile["bed"]["excluded_regions"] = [[[0, 0], [18, 0], [18, 28], [0, 28]]]
    bed = resolve_bed(profile)
    assert bed.usable_rects == ((23, 5, 95, 95), (5, 33, 95, 95))
    part = Box(20, 10, 0, 40, 20, 2, 0, "base")
    placements = list(placement_candidates([part], bed, 2))
    assert placements[0].rotation_deg == 0
    assert placements[0].translation_mm == (25, 7)
    assert placements[0].reserved_rect == (23, 5, 67, 29)
    assert len(placements) == len({(p.rotation_deg, p.translation_mm) for p in placements})


def test_placement_refuses_height_allowance_and_below_bed():
    bed = resolve_bed(custom_profile(50, 50, 5, 0.4, 0))
    assert list(placement_candidates([Box(0, 0, 0, 10, 10, 6, 0, "base")], bed, 0)) == []
    assert list(placement_candidates([Box(0, 0, -1, 10, 10, 2, 0, "base")], bed, 0)) == []
    part = Box(0, 0, 0, 47, 47, 1, 0, "base")
    assert next(placement_candidates([part], bed, 0), None)
    assert list(placement_candidates([part], bed, 2)) == []


@pytest.mark.parametrize("outline", [
    [[0, 0], [100, 0], [40, 40], [100, 100], [0, 100]],
    [[0, 0], [100, 100], [0, 100], [100, 0]],
    [[0, 0], [100, 0], [50, 0]],
])
def test_refuses_malformed_or_concave_bed(outline):
    profile = custom_profile(100, 100, 100, 0.4, 5)
    profile["bed"]["polygon_mm"] = outline
    with pytest.raises(ValueError, match="rectangular profile"):
        resolve_bed(profile)


def test_closed_clockwise_rectangle_keeps_full_extent():
    profile = custom_profile(100, 100, 100, 0.4, 5)
    profile["bed"]["polygon_mm"] = [[0, 0], [0, 100], [100, 100], [100, 0], [50, 0], [0, 0]]
    assert resolve_bed(profile).usable_rects == ((5, 5, 95, 95),)


@pytest.mark.parametrize("rotation", [0, 45, 90])
@pytest.mark.parametrize("sign", [1, -1])
def test_rotated_arc_bounds_cover_cardinal_extrema(rotation, sign):
    sector = AnnularSector(12, 20, 81, 96, math.radians(350), sign * math.radians(110), 1, 3, "base")
    actual = rotated_bounds([sector], rotation)
    solid = Rot(0, 0, rotation) * to_build123d([sector])
    bounds = solid.bounding_box(optimal=True)
    assert actual.min_mm == pytest.approx(tuple(bounds.min), abs=1e-6)
    assert actual.max_mm == pytest.approx(tuple(bounds.max), abs=1e-6)


def test_rotated_box_bounds_match_cad():
    parts = [Box(10, 3, 0, 8, 20, 1, math.radians(25), "base"), Box(-7, 0, 0, 3, 4, 5, 0, "other")]
    actual = rotated_bounds(parts, 45)
    bounds = (Rot(0, 0, 45) * to_build123d(parts)).bounding_box(optimal=True)
    assert actual.min_mm == pytest.approx(tuple(bounds.min), abs=1e-6)
    assert actual.max_mm == pytest.approx(tuple(bounds.max), abs=1e-6)
