from pathlib import Path

import pytest

from railwaffle import rpc
from railwaffle.manufacturing.support_free import load_flat_stl


def result(method, **params):
    reply = rpc.handle({"id": "transition-solid", "method": method, "params": params})
    assert reply["ok"], reply
    return reply["result"]


@pytest.mark.parametrize("sign", [-1, 1])
def test_transition_exports_as_one_grounded_solid(tmp_path, monkeypatch, sign):
    monkeypatch.setenv("RW_PROJECT_ROOT", str(tmp_path))
    params = {"kind": "transition", "scale_id": "nmra-ho", "length_mm": 120,
              "start_curvature_per_mm": 0, "end_curvature_per_mm": sign / 457.2}
    generated = result("track.generate", params=params)
    assert generated["preview"]["primitives"][0]["type"] == "polygon"
    assert generated["model"]["endpoints"][1]["curvature"] == pytest.approx(sign / 457.2)
    out = result("track.export", params=params, formats=["stl", "step"], out_dir=str(tmp_path / "direct"))
    stl, step = out["exports"]
    assert stl["ok"] and step["ok"], out
    mesh = load_flat_stl(Path(stl["path"]).read_bytes())
    assert len(mesh.split()) == 1 and mesh.bounds[0][2] == 0
    assert stl["checks"]["volume"] == pytest.approx(step["checks"]["volume"], rel=0.005)


def test_manufacturing_plans_a_whole_transition_and_refuses_cut(tmp_path, monkeypatch):
    monkeypatch.setenv("RW_PROJECT_ROOT", str(tmp_path))
    request = {"params": {"kind": "transition", "scale_id": "nmra-ho", "length_mm": 120,
                          "start_curvature_per_mm": 0, "end_curvature_per_mm": 1 / 457.2},
               "printer": {"id": "db:bambu-lab-a1-mini"}}
    plan = result("manufacturing.plan", **request, options={})
    assert plan["plan_id"] and len(plan["parts"]) == 1 and not plan["joints"]
    refused = result("manufacturing.plan", **request, options={"mode": "manual", "cut_stations_mm": [60]})
    assert refused["plan_id"] is None
    assert "whole" in str(refused["findings"])
