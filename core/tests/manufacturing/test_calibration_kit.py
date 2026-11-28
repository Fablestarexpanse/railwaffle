import json

import pytest
from railwaffle.calibration.kit import DELTAS, build_kit, export_kit
from railwaffle.data.registry import Registry
from railwaffle.manufacturing.printers import custom_profile


@pytest.fixture(scope="module")
def reg():
    return Registry.load()


def test_seat_ladder_gaps(reg):
    kit = build_kit(reg, {"scale_id": "nmra-ho", "kind": "straight", "length_mm": 50})
    seat = next(p for p in kit["parts"] if p["name"] == "SEAT")
    foot = 0.080 * 25.4
    assert [round(g, 4) for g in seat["gaps_mm"]] == [round(foot + d, 4) for d in DELTAS]


def test_gauge_tabs_from_rule_set(reg):
    kit = build_kit(reg, {"scale_id": "nmra-ho", "kind": "straight", "length_mm": 50})
    g = next(p for p in kit["parts"] if p["name"] == "GAUGE")
    assert g["tabs_mm"] == pytest.approx({"GO": 16.4846, "NO": 17.0688})


def test_gauge_without_rule_set_is_nominal_only(reg):
    kit = build_kit(reg, {"scale_id": "nem-h0", "kind": "straight", "length_mm": 50})
    g = next(p for p in kit["parts"] if p["name"] == "GAUGE")
    assert list(g["tabs_mm"]) == ["NOM"] and "no tolerance band" in kit["manifest"]["notes"]


def test_export_writes_verified_files_and_template(reg, tmp_path):
    out = export_kit(reg, {"scale_id": "nmra-ho", "kind": "straight", "length_mm": 50}, tmp_path,
                     custom_profile(180, 180, 180, 0.4, 5))
    assert all(r["ok"] for part in out["parts"] for r in part["exports"]), out
    assert all(part["fit"]["fits"] for part in out["parts"])
    tmpl = json.loads((tmp_path / "MEASUREMENTS_TEMPLATE.json").read_text())
    assert tmpl["status"] == "unverified until measured" and len(tmpl["seat_ladder"]) == 5
    assert (tmp_path / "PRINT_AND_TEST.md").exists()
    manifest = json.loads((tmp_path / "kit.json").read_text())
    assert all(part["verification"] == "unverified until measured" and part["expected_bbox"] for part in manifest["parts"])
    for part in out["parts"]:
        assert part["verification"] == "unverified until measured"
        stl, step = part["exports"]
        assert stl["checks"]["volume"] == pytest.approx(step["checks"]["volume"], rel=0.005)
        assert all(part["part_id"] in report["path"] and out["kit_id"] in report["path"] for report in part["exports"])
        if part["name"] != "CURVE":
            assert step["checks"]["engraving_depth_mm"] == 0.4
            assert step["checks"]["engraving_volume_removed_mm3"] > 0


def test_nominal_gauge_instructions_and_template(reg):
    from railwaffle.calibration.kit import _instructions, _measurements

    kit = build_kit(reg, {"scale_id": "nem-h0"})
    assert _measurements(kit)["gauge"] == {"NOM_enters": None, "measured_tab_width_mm": None}
    assert "NOM" in _instructions(kit) and "GO must" not in _instructions(kit)


def test_refuses_a_strip_too_thin_for_engraving(reg):
    with pytest.raises(ValueError, match="engraving"):
        build_kit(reg, {"scale_id": "nmra-ho", "base_thickness_mm": 0.4})


def test_kit_rpc_refuses_outside_root(tmp_path, monkeypatch):
    from railwaffle import rpc

    root = tmp_path / "project"
    monkeypatch.setenv("RW_PROJECT_ROOT", str(root))
    outside = tmp_path / "outside"
    response = rpc.handle({"id": "kit", "method": "calibration.export", "params": {
        "params": {"scale_id": "nmra-ho"}, "out_dir": str(outside),
    }})
    assert response["error"]["code"] == "forbidden"
    assert not outside.exists()
