import hashlib
import json
from copy import deepcopy
from pathlib import Path

import pytest

from railwaffle import rpc


CONNECTOR = {
    "style": "top_slot",
    "tongue_width_mm": 5,
    "tongue_length_mm": 1,
    "height_mm": 0.9,
    "clearance_mm": 0.2,
    "provenance": {"kind": "user_experimental"},
}


@pytest.fixture
def request_data(tmp_path, monkeypatch):
    monkeypatch.setenv("RW_PROJECT_ROOT", str(tmp_path))
    return {
        "params": {"kind": "straight", "scale_id": "nmra-ho", "length_mm": 300},
        "printer": {"id": "custom", "x_mm": 160, "y_mm": 40, "z_mm": 180, "nozzle_mm": 0.4, "margin_mm": 0},
        "options": {"mode": "manual", "cut_stations_mm": [150], "connector": deepcopy(CONNECTOR)},
    }


def call(method, **params):
    request = {"id": "m2", "method": f"manufacturing.{method}", "params": params}
    return json.loads(rpc._handle_json(json.dumps(request)))


def plan_for(data):
    response = call("plan", **data)
    assert response["ok"], response
    return response["result"]


def export_params(data, plan, output, formats=None):
    return dict(data, plan_id=plan["plan_id"], formats=formats if formats is not None else ["stl"],
                out_dir=str(output))


def test_plan_roundtrip_through_rpc(request_data):
    plan = plan_for(request_data)
    assert plan["schema"] == "railwaffle.manufacturing/1"
    assert len(plan["plan_id"]) == len(plan["source_hash"]) == 64
    assert plan == plan_for(request_data)
    tongue, socket = plan["parts"]
    assert tongue["local_bounds"]["size"][0] == pytest.approx(151)
    assert tongue["preview"]["primitives"]
    assert socket["preview"]["mesh"]["vertices"] and socket["preview"]["mesh"]["triangles"]
    assert len(plan["plates"]) == 2
    assert set(plan["joints"][0]["endpoint_ids"]) == {tongue["endpoints"][1]["id"], socket["endpoints"][0]["id"]}


@pytest.mark.parametrize("changed", ["params", "printer", "options"])
def test_plan_fingerprint_rejects_changed_inputs(request_data, tmp_path, changed):
    initial = plan_for(request_data)
    modified = deepcopy(request_data)
    if changed == "params":
        modified[changed]["length_mm"] = 301
    elif changed == "printer":
        modified[changed]["z_mm"] = 182
    else:
        modified[changed]["allowance_mm"] = 0.1
    assert plan_for(modified)["plan_id"] != initial["plan_id"]
    response = call("export", **export_params(modified, initial, tmp_path / "out"))
    assert response["error"]["code"] == "invalid_params"
    assert "stale" in response["error"]["message"]
    assert not (tmp_path / "out").exists()


def test_manual_placement_rechecked_on_export(request_data, tmp_path):
    plan = plan_for(request_data)
    first, second = [plate["placements"][0] for plate in plan["plates"]]
    edited = [dict(first, translation_mm=[2, 17], reserved_rect=[0, 0, 0, 0]), second]
    response = call("place", **request_data, plan_id=plan["plan_id"], placements=edited)
    assert response["ok"], response
    placed = response["result"]
    assert placed["plan_id"] != plan["plan_id"]
    assert placed["plates"][0]["placements"][0]["reserved_rect"] == pytest.approx([2, 2, 153, 32])
    assert call("place", **request_data, plan_id=placed["plan_id"],
                previous_placements=edited, placements=edited)["result"]["plan_id"] == placed["plan_id"]
    overlapping = [first, dict(second, plate_index=0)]
    invalid = call("place", **request_data, plan_id=plan["plan_id"], placements=overlapping)
    assert invalid["result"]["plan_id"] is None
    assert any(f.get("code") == "overlap" for f in invalid["result"]["findings"])
    args = export_params(request_data, placed, tmp_path / "out")
    assert "overlap" in call("export", **args, placements=overlapping)["error"]["message"]
    assert not (tmp_path / "out").exists()
    delivery = call("export", **args, placements=edited)
    assert delivery["ok"], delivery
    assert delivery["result"]["manifest"]["plates"] == placed["plates"]


def test_outside_project_forbidden(request_data, tmp_path_factory):
    plan = plan_for(request_data)
    outside = tmp_path_factory.mktemp("outside") / "out"
    response = call("export", **export_params(request_data, plan, outside))
    assert response["error"]["code"] == "forbidden"
    assert not outside.exists()


def file_hashes(folder):
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in folder.iterdir()}


def test_failed_part_leaves_no_partial_delivery(request_data, tmp_path, monkeypatch):
    plan = plan_for(request_data)
    outgoing = tmp_path / "out"
    first = call("export", **export_params(request_data, plan, outgoing))
    assert first["ok"], first
    package = Path(first["result"]["package_dir"])
    before = file_hashes(package)
    from railwaffle.manufacturing import delivery

    original = delivery.export_step_solid

    def fail_after_write(solid, bounds, path):
        report = original(solid, bounds, path)
        assert report["ok"]
        return dict(report, ok=False, errors=["injected verification failure"])

    monkeypatch.setattr(delivery, "export_step_solid", fail_after_write)
    second = call("export", **export_params(request_data, plan, outgoing, ["stl", "step"]))
    assert not second["ok"]
    assert "injected verification failure" in second["error"]["message"]
    assert list(outgoing.iterdir()) == [package]
    assert file_hashes(package) == before


def test_duplicate_bad_formats_and_invalid_geometry_cannot_publish(request_data, tmp_path):
    plan = plan_for(request_data)
    output = tmp_path / "out"
    for formats in (["stl", "stl"], ["stl", "bogus"], "stl", [{}], []):
        result = call("export", **export_params(request_data, plan, output, formats))
        assert result["error"]["code"] == "invalid_params"
    request_data["params"] = {"kind": "curve", "scale_id": "nmra-ho", "radius_mm": 10, "angle_deg": 30}
    denied = plan_for(request_data)
    assert denied["plan_id"] is None
    result = call("export", **export_params(request_data, plan, output))
    assert result["error"]["code"] == "invalid_params"
    assert not output.exists()


def test_caller_cannot_supply_core_geometry_or_bed(request_data):
    plan = plan_for(request_data)
    for key in ("bed", "parts", "solids"):
        assert call("plan", **request_data, **{key: {}})["error"]["code"] == "invalid_params"
    placement = dict(plan["plates"][0]["placements"][0], part_id="untrusted")
    response = call("place", **request_data, plan_id=plan["plan_id"], placements=[placement])
    assert response["result"]["plan_id"] is None
    assert "unknown_part" in {f.get("code") for f in response["result"]["findings"]}


def test_verified_package_reuse_and_corruption(request_data, tmp_path):
    plan = plan_for(request_data)
    args = export_params(request_data, plan, tmp_path, ["step", "stl"])
    created = call("export", **args)
    assert created["ok"], created
    result = created["result"]
    package = Path(result["package_dir"])
    manifest = json.loads((package / "manufacturing.json").read_text(encoding="utf-8"))
    assert result["manifest"] == manifest
    assert manifest["plan_id"] == plan["plan_id"]
    assert manifest["calibration"] == CONNECTOR["provenance"]
    assert len(manifest["files"]) == 4
    assembly = (package / "ASSEMBLY.md").read_text(encoding="utf-8")
    assert all(key in assembly for key in manifest["joints"][0]["endpoint_ids"])
    for entry in manifest["files"]:
        assert entry["verification"]["ok"]
        assert file_hashes(package)[entry["file"]] == entry["sha256"]
    assert call("export", **dict(args, formats=["stl", "step"]))["result"]["reused"]
    corrupted = package / manifest["files"][0]["file"]
    corrupted.write_bytes(b"corrupted")
    refused = call("export", **args)
    assert "corrupt" in refused["error"]["message"]
    assert corrupted.read_bytes() == b"corrupted"


def test_connector_coupon_uses_verified_delivery(request_data, tmp_path):
    result = call("connector_coupon", connector=CONNECTOR, printer=request_data["printer"], out_dir=str(tmp_path))
    assert result["ok"], result
    manifest = result["result"]["manifest"]
    assert {part["id"] for part in manifest["parts"]} == {"tongue", "socket"}
    assert len(manifest["files"]) == 4
    assert all(entry["verification"]["ok"] for entry in manifest["files"])


def test_verified_package_retries_transient_windows_rename_denial(request_data, tmp_path, monkeypatch):
    original_rename = Path.rename
    calls = []

    def rename(path, target):
        calls.append(target)
        if len(calls) == 1:
            error = PermissionError("transient Windows access denial")
            error.winerror = 5
            raise error
        return original_rename(path, target)

    monkeypatch.setattr(Path, "rename", rename)
    result = call("connector_coupon", connector=CONNECTOR, printer=request_data["printer"], out_dir=str(tmp_path))
    assert result["ok"], result
    package = Path(result["result"]["package_dir"])
    assert calls == [package, package]
    assert list(tmp_path.iterdir()) == [package]
