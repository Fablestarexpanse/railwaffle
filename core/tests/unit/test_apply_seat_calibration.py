import json
from pathlib import Path

import pytest

from railwaffle import rpc, service
from railwaffle.calibration.kit import _measurements, build_kit
from railwaffle.manufacturing.support_free import load_flat_stl


def call(method, **params):
    return rpc.handle({"id": "seat-test", "method": method, "params": params})


@pytest.fixture
def selection(tmp_path, monkeypatch):
    monkeypatch.setenv("RW_PROJECT_ROOT", str(tmp_path))
    params = {"kind": "straight", "length_mm": 120, "scale_id": "nmra-ho"}
    printer = {"id": "db:bambu-lab-a1-mini"}
    kit = build_kit(service.registry(), params)
    manifest = tmp_path / "kit.json"
    manifest.write_text(json.dumps(kit["manifest"]), encoding="utf-8")
    worksheet = tmp_path / "measurements.json"
    form = _measurements(kit)
    form.update(printer=service.printer_get(printer)["name"], nozzle_mm=0.4, material="PLA", date="2026-11-29")
    form["seat_ladder"][3].update(inserts_by_hand=True, rotates=False)
    form["seat_ladder"][0].update(inserts_by_hand=True, rotates=False)
    worksheet.write_text(json.dumps(form), encoding="utf-8")
    result = call("calibration.record", manifest_path=str(manifest), measurements_path=str(worksheet))["result"]
    return dict(params=params, printer=printer, material="pla", kit_id=kit["kit_id"], result_id=result["result_id"],
                delta_mm=0.05, manifest_path=str(manifest))


def test_uses_half_the_gap_and_rechecks_scope_during_generation(selection):
    applied = call("calibration.apply_seat", **selection)["result"]
    assert applied["params"]["seat_clearance_mm"] == pytest.approx(0.025)
    assert applied["params"]["seat_calibration"]["result_id"] == selection["result_id"]
    generated = call("track.generate", params=applied["params"], printer=selection["printer"])["result"]
    model = generated["model"]
    assert model["seats"]["shoulder_inner_gap_mm"] - model["rail"]["foot_width_mm"] == pytest.approx(0.05)
    assert any(row["rule_id"] == "CAL-001" for row in generated["findings"])
    assert call("catalog.save_track", name="Seat reference", params=applied["params"])["ok"]
    assert call("track.generate", params=dict(applied["params"], seat_clearance_mm=0.05))["error"]["code"] == "invalid_params"
    assert call("manufacturing.plan", params=applied["params"], printer=selection["printer"],
                options={"material": "PETG"})["error"]["code"] == "invalid_params"
    assert call("manufacturing.plan", params=applied["params"], printer=selection["printer"],
                options={"material": "PLA"})["result"]["plan_id"]
    export = call("track.export", params=applied["params"], printer=selection["printer"], formats=["stl"],
                  out_dir=str(Path(selection["manifest_path"]).parent / "calibrated"))["result"]["exports"][0]
    assert export["ok"]
    mesh = load_flat_stl(Path(export["path"]).read_bytes())
    assert mesh.bounds[0][2] == pytest.approx(0)


@pytest.mark.parametrize("changes", [
    {"material": "PETG"}, {"delta_mm": -0.10}, {"delta_mm": 0.10}, {"delta_mm": True},
    {"printer": {"id": "db:bambu-lab-p1s"}},
    {"params": {"kind": "straight", "length_mm": 120, "scale_id": "nem-h0"}},
])
def test_refuses_unmatched_or_unusable_observations(selection, changes):
    bad = call("calibration.apply_seat", **dict(selection, **changes))
    assert bad["error"]["code"] == "invalid_params", bad


def test_refuses_modified_manifest(selection):
    with open(selection["manifest_path"], "a", encoding="utf-8") as manifest:
        manifest.write("\n")
    bad = call("calibration.apply_seat", **selection)
    assert "manifest" in bad["error"]["message"]
