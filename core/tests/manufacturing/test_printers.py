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
