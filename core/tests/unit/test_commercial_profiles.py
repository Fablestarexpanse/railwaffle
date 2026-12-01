import sqlite3

from railwaffle import rpc
from railwaffle.catalog.store import Catalog


READING = {
    "manufacturer": "Test fixture manufacturer", "family": "Bench sample", "component": "Straight 100",
    "scale_id": "nmra-ho", "source": "Synthetic caliper readings for software testing",
    "uncertainty_mm": 0.03, "dimensions": {"gauge_mm": 16.53, "rail_height_mm": 2.1, "joiner_width_mm": 2.7},
}


def call(method, **params):
    return rpc.handle({"id": "commercial", "method": method, "params": params})


def test_measured_profile_is_project_local_and_retried_without_duplicate(tmp_path, monkeypatch):
    project = tmp_path / "first"
    monkeypatch.setenv("RW_PROJECT_ROOT", str(project))
    saved = call("commercial.record", **READING)
    assert saved["ok"], saved
    profile = saved["result"]
    assert profile["dimensions"] == READING["dimensions"]
    assert profile["source"] == READING["source"]
    assert profile["uncertainty_mm"] == 0.03
    assert call("commercial.record", **READING)["result"] == profile
    assert call("commercial.list")["result"] == [profile]
    monkeypatch.setenv("RW_PROJECT_ROOT", str(tmp_path / "second"))
    assert call("commercial.list")["result"] == []


def test_measured_profile_refuses_missing_uncertainty_and_unsupported_measurements(tmp_path, monkeypatch):
    monkeypatch.setenv("RW_PROJECT_ROOT", str(tmp_path))
    for change in (
        {"source": " "}, {"uncertainty_mm": 0}, {"dimensions": {"rail_height_mm": 2}},
        {"dimensions": {"gauge_mm": True}}, {"dimensions": {"gauge_mm": 9, "made_up": 2}},
        {"dimensions": {"gauge_mm": 9, "turnout_angle_deg": 12}},
    ):
        reply = call("commercial.record", **{**READING, **change})
        assert not reply["ok"] and reply["error"]["code"] == "invalid_params"
    assert call("commercial.list")["result"] == []


def test_catalog_v2_migration_preserves_saved_track_revisions(tmp_path):
    path = tmp_path / "catalog.sqlite3"
    catalog = Catalog(path)
    first = catalog.save("first", {"params": {"kind": "straight", "length_mm": 12}}, name="Existing track")
    second = catalog.save("second", {"params": {"kind": "straight", "length_mm": 15}}, asset_id=first["asset_id"])
    with sqlite3.connect(path) as connection:
        connection.execute("DROP TABLE layouts")
        connection.execute("DROP TABLE print_stock")
        connection.execute("DROP TABLE commercial_profiles")
        connection.execute("PRAGMA user_version=2")

    reopened = Catalog(path)
    assert reopened.record_commercial(READING)["source"] == READING["source"]
    assert reopened.get(first["asset_id"]) == second
    assert reopened.get(first["asset_id"], 1) == first
