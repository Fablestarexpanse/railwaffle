import hashlib
from pathlib import Path

import pytest
from build123d import Box, Pos, export_step, import_step

from railwaffle import rpc


def call(method, **params):
    return rpc.handle({"id": "return", "method": method, "params": params})


def result(method, **params):
    reply = call(method, **params)
    assert reply["ok"], reply
    return reply["result"]


@pytest.fixture
def saved_step(tmp_path, monkeypatch):
    monkeypatch.setenv("RW_PROJECT_ROOT", str(tmp_path))
    monkeypatch.setenv("SOLIDCRAFT_CLI", str(tmp_path / "unavailable.exe"))
    params = {"kind": "straight", "scale_id": "nmra-ho", "length_mm": 60}
    asset = result("catalog.save_track", name="CAD track", params=params)
    printer = {"id": "db:bambu-lab-a1-mini"}
    plan = result("manufacturing.plan", params=params, printer=printer, options={})
    key = {"asset_id": asset["asset_id"], "revision": 1}
    package = result("catalog.attach_geometry", **key, printer=printer, options={}, plan_id=plan["plan_id"], formats=["step"])
    args = dict(key, package_id=package["package_id"])
    handoff = result("cad.export_catalog_step", **args, out_dir=str(tmp_path / "send"))
    return asset, args, Path(handoff["path"])


def test_return_preserves_source_and_can_repeat_print(saved_step, tmp_path):
    original, args, source = saved_step
    source_bytes = source.read_bytes()
    target = tmp_path / "edited.step"
    # A shallow open pocket between sleepers changes the solid away from the ends.
    export_step(import_step(str(source)) - Pos(7, 0, 1.2) * Box(1, 4, 0.4), target)
    request = dict(args, step_path=str(target))
    review = result("cad.review_return", **request)
    assert review["volume_delta_mm3"] < 0
    assert review["connection_status"] == "unchanged" and review["production_eligible"], review
    received = result("cad.import_return", **request, review_id=review["review_id"])
    record = received["record"]
    assert record["revision"] == 2
    assert record["snapshot"]["cad"]["origin"] == "externally_edited"
    assert record["snapshot"]["cad"]["source_revision"] == 1
    assert record["snapshot"]["params"] == original["snapshot"]["params"]
    assert received == result("cad.import_return", **request, review_id=review["review_id"])
    assert result("catalog.get", asset_id=args["asset_id"], revision=1) == original
    assert source.read_bytes() == source_bytes
    assert any(file["sha256"] == hashlib.sha256(target.read_bytes()).hexdigest() for file in received["package"]["files"])
    result("catalog.set_production", asset_id=args["asset_id"], revision=2, package_id=received["package"]["package_id"])
    plan = result("catalog.plan_order", items=[{"asset_id": args["asset_id"], "quantity": 1}],
                  printer={"id": "db:bambu-lab-a1-mini"}, material="PLA")
    assert plan["selections"][0]["revision"] == 2


def test_connection_edit_requires_review_and_stays_out_of_production(saved_step, tmp_path):
    _, args, source = saved_step
    target = tmp_path / "changed-end.step"
    export_step(import_step(str(source)) - Pos(0, 0, 1.2) * Box(1, 4, 0.4), target)
    request = dict(args, step_path=str(target))
    review = result("cad.review_return", **request)
    assert review["connection_status"] == "review_required"
    assert not review["production_eligible"]
    assert not call("cad.import_return", **request, review_id=review["review_id"])["ok"]
    assert len(result("catalog.history", asset_id=args["asset_id"])) == 1
    received = result("cad.import_return", **request, review_id=review["review_id"], acknowledge_connection_changes=True)
    assert received["package"]["formats"] == ["step"]
    assert not call("catalog.set_production", asset_id=args["asset_id"], revision=2,
                    package_id=received["package"]["package_id"])["ok"]


def test_changed_file_after_review_is_refused(saved_step, tmp_path):
    _, args, source = saved_step
    target = tmp_path / "edited.step"
    solid = import_step(str(source))
    export_step(solid - Pos(7, 0, 1.2) * Box(1, 4, 0.4), target)
    request = dict(args, step_path=str(target))
    review = result("cad.review_return", **request)
    export_step(solid - Pos(7, 0, 1.2) * Box(1, 5, 0.4), target)
    assert "changed" in call("cad.import_return", **request, review_id=review["review_id"])["error"]["message"]
    assert len(result("catalog.history", asset_id=args["asset_id"])) == 1


def test_flat_support_failure_is_retained_for_review_without_print_files(saved_step, tmp_path):
    _, args, source = saved_step
    target = tmp_path / "overhang.step"
    export_step(import_step(str(source)) + Pos(7, 13, 1.2) * Box(0.5, 6, 0.4), target)
    request = dict(args, step_path=str(target))
    review = result("cad.review_return", **request)
    assert review["connection_status"] == "unchanged"
    assert review["envelope_changed"]
    assert "unsupported underside" in review["flat_support_error"]
    received = result("cad.import_return", **request, review_id=review["review_id"])
    assert received["package"]["formats"] == ["step"]
