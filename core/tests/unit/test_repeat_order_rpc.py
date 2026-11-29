import hashlib
import json
from pathlib import Path

import pytest

from railwaffle import rpc, service


def call(method, **params):
    return rpc.handle({"id": "order", "method": method, "params": params})


def result(method, **params):
    reply = call(method, **params)
    assert reply["ok"], reply
    return reply["result"]


@pytest.fixture
def order(tmp_path, monkeypatch):
    monkeypatch.setenv("RW_PROJECT_ROOT", str(tmp_path))
    printer = {"id": "custom", "x_mm": 140, "y_mm": 65, "z_mm": 180, "nozzle_mm": .4, "margin_mm": 0}
    items = []
    for length in (120, 130):
        params = {"kind": "straight", "scale_id": "nmra-ho", "length_mm": length}
        saved = result("catalog.save_track", params=params, name=f"{length} mm track")
        key = {"asset_id": saved["asset_id"], "revision": 1}
        plan = result("manufacturing.plan", params=params, printer=printer, options={})
        receipt = result("catalog.attach_geometry", **key, printer=printer, options={}, plan_id=plan["plan_id"], formats=["stl"])
        result("catalog.set_production", **key, package_id=receipt["package_id"])
        items.append({"asset_id": saved["asset_id"], "quantity": 2 if length == 120 else 1})
    return {"items": items, "printer": printer, "material": "PLA"}


def test_mixed_order_exports_saved_meshes_without_regeneration(order, tmp_path, monkeypatch):
    def unexpected(*args, **kwargs):
        pytest.fail("repeat printing invoked the source generator")

    monkeypatch.setattr(service, "track_generate", unexpected)
    monkeypatch.setattr(service, "generate", unexpected)
    plan = result("catalog.plan_order", **order)
    assert len(plan["plates"]) == 2 and len(plan["parts"]) == 3
    assert result("catalog.plan_order", **dict(order, items=order["items"][::-1]))["order_id"] == plan["order_id"]
    args = dict(order, order_id=plan["order_id"], out_dir=str(tmp_path / "deliveries"))
    output = result("catalog.export_order", **args)
    folder = Path(output["package_dir"])
    manifest = json.loads((folder / "print-order.json").read_text(encoding="utf-8"))
    assert manifest["order_id"] == plan["order_id"]
    for item in manifest["files"]:
        assert hashlib.sha256((folder / item["file"]).read_bytes()).hexdigest() == item["sha256"]
    assert result("catalog.export_order", **args)["reused"]


def test_order_refuses_changed_inputs_and_failed_publication(order, tmp_path, monkeypatch):
    from railwaffle.catalog import repeat

    plan = result("catalog.plan_order", **order)
    root = tmp_path / "deliveries"
    args = dict(order, order_id=plan["order_id"], out_dir=str(root))
    stale = call("catalog.export_order", **dict(args, material="PETG"))
    assert "stale" in stale["error"]["message"]
    assert not root.exists()

    def failed(*args):
        raise ValueError("simulated plate verification failure")

    monkeypatch.setattr(repeat, "_write_plate", failed)
    assert "simulated" in call("catalog.export_order", **args)["error"]["message"]
    assert not list(root.iterdir())
