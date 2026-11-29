import json

import pytest

from railwaffle import rpc, service
from railwaffle.calibration.kit import _measurements, build_kit


def call(method, **params):
    return rpc.handle({"id": "calibration-test", "method": f"calibration.{method}", "params": params})


@pytest.fixture
def worksheet(tmp_path, monkeypatch):
    monkeypatch.setenv("RW_PROJECT_ROOT", str(tmp_path))
    kit = build_kit(service.registry(), {"scale_id": "nmra-ho"})
    manifest = tmp_path / "kit.json"
    manifest.write_text(json.dumps(kit["manifest"]), encoding="utf-8")
    results = tmp_path / "measurements.json"
    form = _measurements(kit)
    form.update(printer="Test printer", nozzle_mm=0.4, material="PLA", date="2026-11-29")
    return manifest, results, form


def submit(worksheet):
    manifest, results, form = worksheet
    results.write_text(json.dumps(form), encoding="utf-8")
    return call("record", manifest_path=str(manifest), measurements_path=str(results))


def test_partial_failed_measurement_is_reopened_and_resubmission_is_idempotent(worksheet):
    _, _, form = worksheet
    form["seat_ladder"][0]["inserts_by_hand"] = False
    first = submit(worksheet)["result"]
    assert first["source"] == "user_reported"
    assert first["measurements"]["seat_ladder"][0]["inserts_by_hand"] is False
    assert submit(worksheet)["result"] == first
    form["curve_gauge_mm_at_stations"][0] = 16.58
    second = submit(worksheet)["result"]
    assert first["result_id"] != second["result_id"]
    reopened = call("list_results", kit_id=form["kit_id"])["result"]
    assert {entry["result_id"] for entry in reopened} == {first["result_id"], second["result_id"]}


@pytest.mark.parametrize("field, value", [
    ("kit_id", "000000000000"), ("nozzle_mm", True), ("date", "2026-02-31"),
    ("orientation", "upright"), ("gauge", {"NOM_enters": True, "measured_tab_width_mm": None}),
    ("curve_gauge_mm_at_stations", [None, 16.4]), ("material", ""),
])
def test_invalid_worksheet_is_refused_before_writing(worksheet, field, value):
    manifest, _, form = worksheet
    form["seat_ladder"][0]["rotates"] = True
    form[field] = value
    assert submit(worksheet)["error"]["code"] == "invalid_params"
    assert not (manifest.parent / ".railwaffle").exists()


def test_blank_and_out_of_project_worksheets_are_refused(worksheet):
    manifest, results, form = worksheet
    assert submit(worksheet)["error"]["code"] == "invalid_params"
    outside = call("record", manifest_path=str(manifest), measurements_path=str(results.parent.parent / "outside.json"))
    assert outside["error"]["code"] == "forbidden"
    assert call("list_results", kit_id=form["kit_id"])["result"] == []


def test_changed_saved_record_is_refused_on_read_and_resubmission(worksheet):
    manifest, _, form = worksheet
    form["gauge"]["GO_enters"] = False
    result = submit(worksheet)["result"]
    saved = manifest.parent / ".railwaffle" / "calibration" / form["kit_id"] / f"{result['result_id']}.json"
    saved.write_text("{}", encoding="utf-8")
    assert "hash differs" in call("list_results", kit_id=form["kit_id"])["error"]["message"]
    assert "hash differs" in submit(worksheet)["error"]["message"]
    assert saved.read_text(encoding="utf-8") == "{}"


def test_connector_only_observations_survive_reopen(worksheet):
    _, _, form = worksheet
    form["connector_fit"] = {"coupon_plan_id": "b" * 64, "assembles_by_hand": False,
                             "retains_engagement": None}
    form["repeatability"] = {"assemblies_attempted": 5, "assemblies_successful": 0}
    receipt = submit(worksheet)["result"]
    stored = call("list_results", kit_id=form["kit_id"])["result"]
    assert stored == [receipt]
    assert stored[0]["measurements"]["connector_fit"]["assembles_by_hand"] is False
    assert stored[0]["measurements"]["repeatability"]["assemblies_successful"] == 0


@pytest.mark.parametrize("fit, repeatability", [
    ({"coupon_plan_id": "bad", "assembles_by_hand": True}, None),
    ({"coupon_plan_id": "b" * 64, "retains_engagement": 1}, None),
    (None, {"assemblies_attempted": 4, "assemblies_successful": 3}),
    ({"coupon_plan_id": "b" * 64}, {"assemblies_attempted": 3, "assemblies_successful": 4}),
    ({"coupon_plan_id": "b" * 64}, {"assemblies_attempted": True, "assemblies_successful": 0}),
])
def test_refuses_invalid_connector_observations(worksheet, fit, repeatability):
    _, _, form = worksheet
    form["gauge"]["GO_enters"] = True
    form["connector_fit"] = fit
    form["repeatability"] = repeatability
    assert submit(worksheet)["error"]["code"] == "invalid_params"


def test_empty_new_fields_preserve_original_result_id(worksheet):
    _, _, form = worksheet
    form["gauge"]["GO_enters"] = False
    form.pop("connector_fit", None)
    form.pop("repeatability", None)
    original = submit(worksheet)["result"]
    form.update(connector_fit=None, repeatability=None)
    assert submit(worksheet)["result"] == original
