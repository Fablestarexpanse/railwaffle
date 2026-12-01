import hashlib
import json
import sqlite3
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


def test_repeat_order_prints_only_missing_exact_sets(order, tmp_path):
    first, second = order["items"]
    available, = result("catalog.geometry", asset_id=first["asset_id"], revision=1)
    key = dict(asset_id=first["asset_id"], revision=1, package_id=available["package_id"])
    with sqlite3.connect(service._catalog().path) as db:
        db.execute("DROP TABLE layouts")
        db.execute("DROP TABLE print_stock")
        db.execute("PRAGMA user_version=3")
    assert result("catalog.get_stock", **key)["on_hand"] == 0
    for invalid in (-1, True, 1.5, 2**31):
        assert not call("catalog.set_stock", **key, on_hand=invalid)["ok"]
    assert result("catalog.set_stock", **key, on_hand=1)["on_hand"] == 1

    default = result("catalog.plan_order", **order)
    assert len(default["parts"]) == 3 and "inventory" not in default
    tracked = dict(order, use_inventory=True)
    plan = result("catalog.plan_order", **tracked)
    assert len(plan["parts"]) == 2
    counts = {line.pop("asset_id"): line for line in map(dict, plan["inventory"])}
    assert counts[first["asset_id"]] == dict(revision=1, package_id=key["package_id"], required=2,
                                            on_hand=1, from_stock=1, to_print=1)
    assert counts[second["asset_id"]]["on_hand"] == 0
    duplicate = call("catalog.plan_order", **dict(tracked, items=[first, dict(key, quantity=1)]))
    assert "duplicate" in duplicate["error"]["message"]

    args = dict(tracked, order_id=plan["order_id"], out_dir=str(tmp_path / "deliveries"))
    exported = result("catalog.export_order", **args)["manifest"]
    assert exported["inventory"] == plan["inventory"]
    assert result("catalog.get_stock", **key)["on_hand"] == 1
    result("catalog.set_stock", **key, on_hand=2)
    assert "stale" in call("catalog.export_order", **args)["error"]["message"]

    # A fully covered order need not fit the selected printer.
    covered = dict(tracked, items=[first], printer=dict(order["printer"], x_mm=40, y_mm=40))
    empty = result("catalog.plan_order", **covered)
    assert empty["parts"] == empty["plates"] == []
    assert empty["inventory"][0]["from_stock"] == 2
    assert empty["inventory"][0]["to_print"] == 0
    failure = call("catalog.export_order", **covered, order_id=empty["order_id"], out_dir=str(tmp_path / "empty"))
    assert "nothing to print" in failure["error"]["message"]
    assert not (tmp_path / "empty").exists()

    params = {"kind": "straight", "scale_id": "nmra-ho", "length_mm": 120}
    planner = result("manufacturing.plan", params=params, printer=order["printer"], options={})
    alternative = result("catalog.attach_geometry", asset_id=key["asset_id"], revision=1, printer=order["printer"],
                         options={}, plan_id=planner["plan_id"], formats=["stl", "step"])
    other_package = dict(key, package_id=alternative["package_id"])
    assert other_package["package_id"] != key["package_id"]
    assert result("catalog.get_stock", **other_package)["on_hand"] == 0
    other_plan = result("catalog.plan_order", **dict(tracked, items=[dict(other_package, quantity=2)]))
    assert other_plan["inventory"][0]["to_print"] == 2
    assert result("catalog.get_stock", **key)["on_hand"] == 2
