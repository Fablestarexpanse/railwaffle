import json
import sqlite3
from contextlib import closing

import pytest

from railwaffle import rpc, service


STRAIGHT = {"kind": "straight", "scale_id": "nmra-ho", "length_mm": 120}


@pytest.fixture(autouse=True)
def project_root(tmp_path, monkeypatch):
    monkeypatch.setenv("RW_PROJECT_ROOT", str(tmp_path))
    return tmp_path


def call(method, **params):
    return json.loads(rpc._handle_json(json.dumps({"id": "catalog", "method": f"catalog.{method}", "params": params})))


def result(method, **params):
    reply = call(method, **params)
    assert reply["ok"], reply
    return reply["result"]


def test_save_and_reopen_immutable_revisions_without_generating(monkeypatch):
    initial = result("save_track", name="Yard lead", params=STRAIGHT)
    asset_id = initial["asset_id"]
    changed = result("save_track", asset_id=asset_id, params=dict(STRAIGHT, length_mm=150))
    assert (initial["revision"], changed["revision"]) == (1, 2)
    assert initial["source_hash"] != changed["source_hash"]

    def unexpected(*args, **kwargs):
        pytest.fail("Opening a saved revision called the generator")

    monkeypatch.setattr(service, "track_generate", unexpected)
    first = result("get", asset_id=asset_id, revision=1)
    latest = result("get", asset_id=asset_id)
    assert first == initial
    assert latest == changed
    assert latest["snapshot"]["params"]["length_mm"] == 150
    assert first["snapshot"]["preview"]["primitives"]
    assert result("list") == [{"asset_id": asset_id, "name": "Yard lead", "latest_revision": 2}]


def test_retry_keeps_latest_revision_and_unknown_revision_is_refused():
    first = result("save_track", name="Yard lead", params=STRAIGHT)
    retry = result("save_track", asset_id=first["asset_id"], params=STRAIGHT)
    assert retry == first
    assert call("get", asset_id=first["asset_id"], revision=2)["error"]["code"] == "not_found"
    assert call("get", asset_id=first["asset_id"], revision=True)["error"]["code"] == "invalid_params"


def test_invalid_track_cannot_create_catalog(project_root):
    bad = dict(STRAIGHT, length_mm=0)
    assert call("save_track", name="Invalid track", params=bad)["error"]["code"] == "invalid_params"
    assert not (project_root / ".railwaffle").exists()


def test_newer_database_version_is_refused_without_mutation(project_root):
    folder = project_root / ".railwaffle"
    folder.mkdir()
    path = folder / "catalog.sqlite3"
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("PRAGMA user_version=99")
    before = path.read_bytes()
    assert call("list")["error"]["code"] == "invalid_params"
    assert path.read_bytes() == before


PRINTER = {"id": "db:bambu-lab-a1-mini"}


def attach(record, formats=None):
    request = {"printer": PRINTER, "options": {}}
    plan = rpc.handle({"id": "plan", "method": "manufacturing.plan",
                       "params": dict(request, params=record["snapshot"]["params"])})["result"]
    return call("attach_geometry", asset_id=record["asset_id"], revision=record["revision"],
                **request, formats=formats or ["stl", "step"], plan_id=plan["plan_id"])


def test_geometry_deduplicates_and_preserves_revision_history(project_root):
    first = result("save_track", name="Yard lead", params=STRAIGHT)
    second_asset = result("save_track", name="Other yard", params=STRAIGHT)
    args = {"asset_id": first["asset_id"], "revision": first["revision"]}
    attached = attach(first)
    assert attached["ok"], attached
    package = attached["result"]
    other = attach(second_asset, ["stl"])["result"]
    stl = next(item for item in package["files"] if item["role"] == "stl")
    assert next(item for item in other["files"] if item["role"] == "stl")["sha256"] == stl["sha256"]
    assert attach(first)["result"] == package
    hashes = {item["sha256"] for receipt in (package, other) for item in receipt["files"]}
    assert {path.name for path in (project_root / ".railwaffle" / "blobs").iterdir()} == hashes
    geometry = result("geometry", **args)
    assert geometry == [package]
    assert result("set_production", **args, package_id=package["package_id"])["revision"] == 1
    second = result("save_track", asset_id=first["asset_id"], params=dict(STRAIGHT, length_mm=130))
    assert second["revision"] == 2
    history = result("history", asset_id=first["asset_id"])
    assert [(item["revision"], item["production"]) for item in history] == [(2, False), (1, True)]
    assert result("get", **args) == first


@pytest.mark.parametrize("mode", ["missing", "corrupt"])
def test_missing_or_corrupt_geometry_refuses_production(project_root, mode):
    first = result("save_track", name="Yard lead", params=STRAIGHT)
    args = {"asset_id": first["asset_id"], "revision": 1}
    attached = attach(first, ["stl"])
    assert attached["ok"], attached
    package = attached["result"]
    file = next(item for item in package["files"] if item["role"] == "stl")
    path = project_root / ".railwaffle" / "blobs" / file["sha256"]
    if mode == "missing":
        path.unlink()
    else:
        path.write_bytes(b"damaged")
    assert call("geometry", **args)["error"]["code"] == "invalid_params"
    assert call("set_production", **args, package_id=package["package_id"])["error"]["code"] == "invalid_params"
    assert not result("history", asset_id=first["asset_id"])[0]["production"]


def test_step_only_package_cannot_become_production():
    first = result("save_track", name="Yard lead", params=STRAIGHT)
    package = attach(first, ["step"])["result"]
    reply = call("set_production", asset_id=first["asset_id"], revision=1, package_id=package["package_id"])
    assert "STL" in reply["error"]["message"]


def test_verified_legacy_overhang_cannot_become_production(monkeypatch):
    from dataclasses import replace

    from railwaffle.manufacturing import segments

    record = result("save_track", name="Legacy track", params=STRAIGHT)
    original = segments.sleeper_groups

    def raised_sleepers(model):
        for sleeper, *shoulders in original(model):
            yield (replace(sleeper, z0=model["z"]["base_top"], height=model["sleepers"]["size_mm"][2]), *shoulders)

    monkeypatch.setattr(segments, "sleeper_groups", raised_sleepers)
    package = attach(record, ["stl"])["result"]
    refused = call("set_production", asset_id=record["asset_id"], revision=1, package_id=package["package_id"])
    assert "unsupported underside" in refused["error"]["message"]
    assert result("get", asset_id=record["asset_id"], revision=1) == record


def test_failed_verification_cannot_attach(monkeypatch):
    from railwaffle.manufacturing import delivery

    first = result("save_track", name="Yard lead", params=STRAIGHT)
    monkeypatch.setattr(delivery, "export_stl", lambda *_: {"ok": False, "errors": ["simulated failed reopening"]})
    reply = attach(first, ["stl"])
    assert "simulated failed reopening" in reply["error"]["message"]
    assert result("geometry", asset_id=first["asset_id"], revision=1) == []


def test_existing_v1_snapshot_is_preserved_when_opening_catalog(project_root):
    from railwaffle.catalog.store import _SCHEMA

    folder = project_root / ".railwaffle"
    folder.mkdir()
    path = folder / "catalog.sqlite3"
    snapshot = {"params": STRAIGHT}
    with closing(sqlite3.connect(path)) as db, db:
        for table in _SCHEMA:
            db.execute(table)
        db.execute("INSERT INTO assets VALUES (?, ?)", ("old-asset", "Old track"))
        db.execute("INSERT INTO revisions VALUES (?, ?, ?, ?)", ("old-asset", 1, "source", json.dumps(snapshot)))
        db.execute("PRAGMA user_version=1")
    assert result("get", asset_id="old-asset")["snapshot"] == snapshot
    assert result("geometry", asset_id="old-asset", revision=1) == []
    with closing(sqlite3.connect(path)) as db:
        assert db.execute("PRAGMA user_version").fetchone() == (2,)
