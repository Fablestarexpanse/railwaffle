import json

import pytest
from railwaffle.data.registry import Registry
from railwaffle.generators.track import generate
from railwaffle.manufacturing.printers import (bambu_profile, bambu_root, custom_profile, fit,
                                               list_bambu_machines, usable_rects)


@pytest.fixture(scope="module")
def reg():
    return Registry.load()


@pytest.fixture
def fake_bambu(tmp_path):
    sysdir = tmp_path / "system" / "BBL" / "machine"
    userdir = tmp_path / "user" / "123" / "machine"
    sysdir.mkdir(parents=True)
    userdir.mkdir(parents=True)
    (sysdir / "fdm_machine_common.json").write_text(json.dumps({"name": "fdm_machine_common", "printable_height": "250", "nozzle_diameter": ["0.4"]}))
    (sysdir / "base_common.json").write_text(json.dumps({"name": "base_common", "inherits": "fdm_machine_common",
        "printable_area": ["0x0", "256x0", "256x256", "0x256"], "bed_exclude_area": ["0x0", "18x0", "18x28", "0x28"]}))
    (sysdir / "Test Printer 0.4 nozzle.json").write_text(json.dumps({"name": "Test Printer 0.4 nozzle", "inherits": "base_common"}))
    (userdir / "My copy.json").write_text(json.dumps({"name": "My copy", "inherits": "Test Printer 0.4 nozzle", "printable_height": "240"}))
    return tmp_path


def test_bambu_inherits_chain(fake_bambu):
    p = bambu_profile(fake_bambu, "My copy")
    assert p["bed"]["max_z_mm"] == 240
    assert p["bed"]["polygon_mm"][2] == [256, 256]
    assert p["bed"]["excluded_regions"] == [[[0, 0], [18, 0], [18, 28], [0, 28]]]
    assert p["nozzle_mm"] == 0.4 and p["source"] == "slicer_import"


def test_list_machines_skips_abstract_bases(fake_bambu):
    names = {m["name"] for m in list_bambu_machines(fake_bambu)}
    assert {"Test Printer 0.4 nozzle", "My copy"} <= names
    assert "fdm_machine_common" not in names
    assert "base_common" not in names


def test_usable_rects_avoid_exclusion(fake_bambu):
    rects = usable_rects(bambu_profile(fake_bambu, "My copy"))
    for x0, y0, x1, y1 in rects:
        assert x0 >= 18 or y0 >= 28 or x1 <= 0 or y1 <= 0


def test_straight_fits_at_zero_rotation(reg):
    m = generate(reg, {"scale_id": "nmra-ho", "kind": "straight", "length_mm": 240})
    r = fit(m["footprint"], m["printed_bbox"]["size"][2], custom_profile(256, 256, 250, 0.4, 5))
    assert r["fits"] and r["rotation_deg"] == 0


def test_long_straight_fits_diagonally(reg):
    m = generate(reg, {"scale_id": "nmra-ho", "kind": "straight", "length_mm": 300})
    r = fit(m["footprint"], m["printed_bbox"]["size"][2], custom_profile(256, 256, 250, 0.4, 5))
    assert r["fits"] and 30 < r["rotation_deg"] < 60


def test_too_long_does_not_fit(reg):
    m = generate(reg, {"scale_id": "nmra-ho", "kind": "straight", "length_mm": 400})
    r = fit(m["footprint"], m["printed_bbox"]["size"][2], custom_profile(256, 256, 250, 0.4, 5))
    assert not r["fits"] and "usable" in r["reason"]


def test_height_limit(reg):
    m = generate(reg, {"scale_id": "nmra-ho", "kind": "straight", "length_mm": 50})
    r = fit(m["footprint"], 300, custom_profile(256, 256, 250, 0.4, 5))
    assert not r["fits"] and "height" in r["reason"]


@pytest.mark.skipif(bambu_root() is None, reason="Bambu Studio not installed")
def test_real_install_lists_something():
    assert list_bambu_machines(bambu_root())


def _rect_fp(w, h):
    return [[0, -h / 2], [w, -h / 2], [w, h / 2], [0, h / 2]]


X1C_EXCL = [[0, 0], [18, 0], [18, 28], [0, 28]]


def _excl_profile():
    p = custom_profile(100, 100, 100, 0.4, 5)
    p["bed"]["excluded_regions"] = [X1C_EXCL]
    return p


def test_usable_rects_plain_margin():
    assert usable_rects(custom_profile(100, 100, 100, 0.4, 5)) == [(5, 5, 95, 95)]


def test_usable_rects_exclusion_exact():
    assert set(usable_rects(_excl_profile())) == {(23, 5, 95, 95), (5, 33, 95, 95)}


def test_fit_plain_vs_exclusion_rotation_zero():
    plain = custom_profile(100, 100, 100, 0.4, 5)
    # 90 x 70 fills the 90 x 90 usable square at 0 deg; the exclusion leaves only 72 x 90 and 90 x 62.
    assert fit(_rect_fp(90, 70), 4, plain)["rotation_deg"] == 0
    r = fit(_rect_fp(90, 70), 4, _excl_profile())
    assert not r["fits"] or r["rotation_deg"] != 0


def test_fit_91_wide_exceeds_90_usable_at_zero():
    r = fit(_rect_fp(91, 10), 4, custom_profile(100, 100, 100, 0.4, 5))
    assert r["fits"] and r["rotation_deg"] != 0  # usable square is 90 mm, so 91 needs a turn


def test_rotation_sign_pinned_by_thin_footprint():
    import math
    fp = _rect_fp(200, 20)
    r = fit(fp, 4, custom_profile(40, 230, 100, 0.4, 5))
    assert r["fits"] and abs(r["rotation_deg"] - 90) < 5
    t = math.radians(r["rotation_deg"])
    xs = [x * math.cos(t) - y * math.sin(t) for x, y in fp]
    ys = [x * math.sin(t) + y * math.cos(t) for x, y in fp]
    x0, y0, x1, y1 = r["rect"]
    assert max(xs) - min(xs) <= x1 - x0 + 1e-9 and max(ys) - min(ys) <= y1 - y0 + 1e-9


def test_margin_half_bed_leaves_no_rects():
    p = custom_profile(100, 100, 100, 0.4, 50)
    assert usable_rects(p) == []
    r = fit(_rect_fp(10, 10), 4, p)
    assert not r["fits"] and r["available_mm"] is None


def test_empty_footprint_raises():
    with pytest.raises(ValueError, match="empty footprint"):
        fit([], 4, custom_profile(100, 100, 100, 0.4, 5))
