import json
import subprocess
from pathlib import Path

import pytest

from railwaffle import rpc
from railwaffle.cad import solidcraft


def call(method, **params):
    return rpc.handle({"id": "solidcraft", "method": method, "params": params})


def result(method, **params):
    reply = call(method, **params)
    assert reply["ok"], reply
    return reply["result"]


@pytest.fixture(autouse=True)
def project(tmp_path, monkeypatch):
    monkeypatch.setenv("RW_PROJECT_ROOT", str(tmp_path))
    monkeypatch.setenv("SOLIDCRAFT_CLI", str(tmp_path / "missing-cli.exe"))
    return tmp_path


def test_missing_solidcraft_is_optional(project):
    assert result("cad.solidcraft_status")["available"] is False
    report = result("track.export", params={"scale_id": "nmra-ho", "kind": "straight", "length_mm": 60},
                    formats=["step"], out_dir=str(project))
    assert report["exports"][0]["ok"]


def test_unavailable_independent_reader_leaves_native_step_export_usable(project, monkeypatch):
    exe = project / "solidcraft-cli.exe"
    exe.touch()
    monkeypatch.setenv("SOLIDCRAFT_CLI", str(exe))

    def run(args, **_):
        return subprocess.CompletedProcess(args, 3, stdout="", stderr="")

    monkeypatch.setattr(solidcraft.subprocess, "run", run)
    report = result("track.export", params={"scale_id": "nmra-ho", "kind": "straight", "length_mm": 60},
                    formats=["step"], out_dir=str(project))["exports"][0]
    assert report["ok"]
    assert "exited with code 3" in report["checks"]["independent_reader"]["unavailable"]


def test_runtime_probe_and_closed_solid_measurement(project, monkeypatch):
    exe = project / "solidcraft-cli.exe"
    exe.touch()
    monkeypatch.setenv("SOLIDCRAFT_CLI", str(exe))
    model = project / "sample.step"
    model.touch()
    body = {"bbox": {"min": [0, -15, 0], "max": [60, 15, 3.8]}, "closed": True, "volume_mm3": 4000}

    def run(args, **_):
        assert args[0] == str(exe)
        if args[1] == "--version":
            reply = "solidcraft-cli 0.47.0"
        elif args[1] == "commands":
            reply = json.dumps([{"id": "file.insert_step", "enabled": True}, {"id": "file.export_step", "enabled": False}])
        else:
            assert args[1:] == ["eval", str(model)]
            reply = json.dumps({"bodies": [body]})
        return subprocess.CompletedProcess(args, 0, stdout=reply, stderr="")

    monkeypatch.setattr(solidcraft.subprocess, "run", run)
    status = result("cad.solidcraft_status")
    assert status["version"] == "0.47.0"
    assert status["commands"] == ["file.insert_step"]
    assert result("cad.solidcraft_measure", step_path=str(model))["size_mm"] == [60.0, 30.0, 3.8]
    body["closed"] = False
    assert "closed" in call("cad.solidcraft_measure", step_path=str(model))["error"]["message"]


def test_measure_refuses_a_path_outside_the_project(tmp_path_factory):
    outside = tmp_path_factory.mktemp("other") / "source.step"
    outside.touch()
    assert call("cad.solidcraft_measure", step_path=str(outside))["error"]["code"] == "forbidden"


def test_handoff_matches_catalog_bytes_and_preserves_existing_file(project):
    params = {"scale_id": "nmra-ho", "kind": "straight", "length_mm": 60}
    asset = result("catalog.save_track", params=params, name="SolidCraft example")
    key = {"asset_id": asset["asset_id"], "revision": asset["revision"]}
    request = {"printer": {"id": "db:bambu-lab-a1-mini"}, "options": {}}
    plan = result("manufacturing.plan", params=params, **request)
    package = result("catalog.attach_geometry", **key, **request, plan_id=plan["plan_id"], formats=["step"])
    args = dict(key, package_id=package["package_id"], out_dir=str(project / "handoff"))
    exported = result("cad.export_catalog_step", **args)
    destination = Path(exported["path"])
    stored = project / ".railwaffle" / "blobs" / exported["sha256"]
    assert destination.read_bytes() == stored.read_bytes()
    assert result("cad.export_catalog_step", **args)["reused"]
    destination.write_bytes(b"locally edited")
    assert "conflict" in call("cad.export_catalog_step", **args)["error"]["message"]
    assert destination.read_bytes() == b"locally edited"
