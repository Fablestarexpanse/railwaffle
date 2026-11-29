from pathlib import Path

import pytest

from railwaffle import rpc
from railwaffle.manufacturing.support_free import load_flat_stl

TRACK = {"kind": "straight", "length_mm": 120, "scale_id": "nmra-ho"}


def call(method, **params):
    return rpc.handle({"id": "fastening", "method": method, "params": params})


def result(method, **params):
    reply = call(method, **params)
    assert reply["ok"], reply
    return reply["result"]


def test_mounting_holes_clear_sleepers_and_can_be_disabled():
    plain = result("track.generate", params=TRACK)["model"]
    enabled = result("track.generate", params=dict(TRACK, mounting_holes=True))["model"]
    assert len(enabled["mounting_holes"]) == 2
    for hole in enabled["mounting_holes"]:
        x, y = hole["position"]
        assert y == 0 and hole["diameter_mm"] == 1.2
        assert min(abs(x - s) for s in enabled["sleepers"]["stations_mm"]) > (enabled["sleepers"]["size_mm"][1] + 1.2) / 2
    assert "mounting_holes" not in plain
    assert result("track.generate", params=dict(TRACK, mounting_holes=False, mounting_hole_mm=10))["model"]["param_hash"] == plain["param_hash"]


def test_joiner_reopens_as_flat_and_checks_whole_printer_fit(tmp_path, monkeypatch):
    monkeypatch.setenv("RW_PROJECT_ROOT", str(tmp_path))
    params = dict(TRACK, mounting_holes=True, end_joiner="both", manufacturing_mode="fully_printed")
    source = result("track.generate", params=params)["model"]
    assert source["endpoints"][1]["position"][0] == 120
    assert source["printed_bbox"]["max"][0] == pytest.approx(123)
    files = result("track.export", params=params, formats=["stl", "step"], out_dir=str(tmp_path))["exports"]
    assert all(file["ok"] and file["checks"]["flat_support"] for file in files), files
    stl = load_flat_stl(Path(files[0]["path"]).read_bytes())
    assert stl.body_count == 1 and stl.bounds[1][0] == pytest.approx(123)
    printer = {"id": "db:bambu-lab-a1-mini"}
    plan = result("manufacturing.plan", params=params, printer=printer, options={})
    assert plan["plan_id"] and len(plan["parts"]) == 1
    cut = result("manufacturing.plan", params=params, printer=printer,
                 options={"mode": "manual", "cut_stations_mm": [60]})
    assert cut["plan_id"] is None


def test_impossible_holes_refuse_instead_of_cutting_sleepers():
    track = result("track.generate", params=dict(TRACK, mounting_holes=True, mounting_hole_mm=10))
    assert track["model"] is None and track["findings"][0]["rule_id"] == "GEO-009"
