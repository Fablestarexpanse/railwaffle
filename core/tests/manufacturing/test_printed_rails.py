from pathlib import Path

import pytest

from railwaffle import rpc
from railwaffle.manufacturing.support_free import load_flat_stl

PARAMS = {"kind": "straight", "scale_id": "nmra-ho", "length_mm": 120, "manufacturing_mode": "fully_printed"}
PRINTER = {"id": "db:bambu-lab-a1-mini"}


def request(method, **params):
    return rpc.handle({"id": "printed-rails", "method": method, "params": params})


def result(method, **params):
    reply = request(method, **params)
    assert reply["ok"], reply
    return reply["result"]


def test_printed_track_exports_two_integral_rails_at_the_intended_gauge(tmp_path, monkeypatch):
    monkeypatch.setenv("RW_PROJECT_ROOT", str(tmp_path))
    generated = result("track.generate", params=PARAMS, printer=PRINTER)
    m = generated["model"]
    rails = sorted((p for p in generated["preview"]["primitives"] if p["role"] == "rail"), key=lambda p: p["y"])
    assert len(rails) == 2 and not generated["preview"]["rails"]
    assert rails[1]["y"] - rails[0]["y"] - rails[0]["width"] == pytest.approx(16.5)
    assert all(p["z0"] == 0 and p["height"] == m["z"]["rail_top"] for p in rails)
    assert m["z"]["printed_top"] == m["z"]["rail_top"]
    assert generated["statuses"]["operating"] == "unverified"
    out = result("track.export", params=PARAMS, out_dir=str(tmp_path / "direct"), formats=["stl", "step"])
    stl, step = out["exports"]
    assert all(item["ok"] and item["checks"]["flat_support"] for item in out["exports"]), out
    mesh = load_flat_stl(Path(stl["path"]).read_bytes())
    assert mesh.body_count == 1 and mesh.bounds[0][2] == 0
    assert stl["checks"]["volume"] == pytest.approx(step["checks"]["volume"], rel=0.005)


def test_printed_rail_plans_whole_and_refuses_cuts_and_oversize(tmp_path, monkeypatch):
    monkeypatch.setenv("RW_PROJECT_ROOT", str(tmp_path))
    plan = result("manufacturing.plan", params=PARAMS, printer=PRINTER, options={})
    assert plan["plan_id"] and len(plan["parts"]) == 1
    refused = result("manufacturing.plan", params=PARAMS, printer=PRINTER,
                     options={"mode": "manual", "cut_stations_mm": [60]})
    assert refused["plan_id"] is None
    assert refused["findings"][-1]["code"] == "printed_rail_whole_only"
    oversize = result("manufacturing.plan", params=dict(PARAMS, length_mm=300), printer=PRINTER, options={})
    assert oversize["plan_id"] is None
    narrow = result("track.generate", params=dict(PARAMS, base_width_mm=16), printer=PRINTER)
    assert narrow["model"] is None
    curved = request("track.generate", params=dict(PARAMS, kind="curve", radius_mm=457.2, angle_deg=30))
    assert curved["error"]["code"] == "invalid_params"


def test_catalog_repeat_needs_no_metal_stock(tmp_path, monkeypatch):
    monkeypatch.setenv("RW_PROJECT_ROOT", str(tmp_path))
    asset = result("catalog.save_track", params=PARAMS, name="Integral HO")
    plan = result("manufacturing.plan", params=PARAMS, printer=PRINTER, options={})
    receipt = result("catalog.attach_geometry", asset_id=asset["asset_id"], revision=1, printer=PRINTER,
                     options={}, plan_id=plan["plan_id"], formats=["stl"])
    order = result("catalog.plan_order", items=[{"asset_id": asset["asset_id"], "revision": 1,
                                                "package_id": receipt["package_id"], "quantity": 1}],
                   printer=PRINTER, material="PLA")
    assert order["estimates"]["rail_gauge_line_length_mm"] == 0
