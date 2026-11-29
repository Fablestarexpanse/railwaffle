from pathlib import Path

import pytest

from railwaffle import rpc
from railwaffle.manufacturing.support_free import load_flat_stl

BASE = {"kind": "straight", "scale_id": "nmra-ho", "length_mm": 60}


def result(method, **params):
    reply = rpc.handle({"id": "details", "method": method, "params": params})
    assert reply["ok"], reply
    return reply["result"]


@pytest.mark.parametrize("plate,fastener,expected", [
    (False, "none", set()), (True, "none", {"tie_plate"}), (False, "spike", {"spike"}),
    (True, "clip", {"tie_plate", "clip"}),
])
def test_choices_keep_gauge_and_do_not_cross_the_rail(plate, fastener, expected):
    plain = result("track.generate", params=BASE)["model"]
    made = result("track.generate", params=dict(BASE, tie_plates=plate, fastener_style=fastener))
    roles = {"tie_plate", "spike", "clip"}
    details = [p for p in made["preview"]["primitives"] if p["role"] in roles]
    assert {p["role"] for p in details} == expected
    model = made["model"]
    assert model["gauge_mm"] == plain["gauge_mm"] and model["seats"] == plain["seats"]
    assert model["endpoints"] == plain["endpoints"]
    assert all(abs(p["y"]) - p["width"] / 2 > model["gauge_mm"] / 2 for p in details)
    if not expected:
        assert model["param_hash"] == plain["param_hash"]


def test_nozzle_feedback_respects_the_selected_printer():
    params = dict(BASE, fastener_style="spike", detail_width_mm=0.25)
    printer = {"id": "custom", "x_mm": 180, "y_mm": 180, "z_mm": 180}
    coarse = result("track.generate", params=params, printer=dict(printer, nozzle_mm=0.4))
    fine = result("track.generate", params=params, printer=dict(printer, nozzle_mm=0.2))
    assert any(f["rule_id"] == "MFG-005" for f in coarse["findings"])
    assert all(f["rule_id"] != "MFG-005" for f in fine["findings"])
    assert coarse["model"]["param_hash"] == fine["model"]["param_hash"]


def test_oversized_detail_refuses_geometry():
    bad = result("track.generate", params=dict(BASE, tie_plates=True, detail_width_mm=10))
    assert bad["model"] is None
    assert bad["findings"][0]["rule_id"] == "GEO-008"
    off = result("track.generate", params=dict(BASE, tie_plates=False, detail_width_mm=0))
    assert off["model"] is not None


@pytest.mark.parametrize("mode", ["hybrid_metal_rail", "fully_printed"])
def test_both_detail_layers_export_flat(tmp_path, monkeypatch, mode):
    monkeypatch.setenv("RW_PROJECT_ROOT", str(tmp_path))
    params = dict(BASE, manufacturing_mode=mode, tie_plates=True, fastener_style="spike")
    files = result("track.export", params=params, formats=["stl", "step"], out_dir=str(tmp_path / "files"))["exports"]
    assert all(file["ok"] and file["checks"]["flat_support"] for file in files), files
    assert load_flat_stl(Path(files[0]["path"]).read_bytes()).body_count == 1


def test_slotted_package_keeps_the_flat_support_check(tmp_path, monkeypatch):
    monkeypatch.setenv("RW_PROJECT_ROOT", str(tmp_path))
    request = {"params": dict(BASE, length_mm=300, tie_plates=True, fastener_style="clip"),
               "printer": {"id": "db:bambu-lab-a1-mini"},
               "options": {"mode": "manual", "cut_stations_mm": [150],
                           "connector": {"style": "top_slot", "tongue_width_mm": 5, "tongue_length_mm": 1,
                                         "height_mm": 0.9, "clearance_mm": 0.2,
                                         "provenance": {"kind": "user_experimental"}}}}
    plan = result("manufacturing.plan", **request)
    assert plan["plan_id"], plan["findings"]
    output = result("manufacturing.export", **request, plan_id=plan["plan_id"], formats=["stl"], out_dir=str(tmp_path))
    files = output["manifest"]["files"]
    assert len(files) == 2 and all(file["verification"]["checks"]["flat_support"] for file in files)
