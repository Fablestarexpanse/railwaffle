import json
import sqlite3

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
    with sqlite3.connect(path) as db:
        db.execute("PRAGMA user_version=99")
    before = path.read_bytes()
    assert call("list")["error"]["code"] == "invalid_params"
    assert path.read_bytes() == before
