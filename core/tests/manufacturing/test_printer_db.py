import json
import math
from concurrent.futures import ThreadPoolExecutor

import pytest
from jsonschema import Draft202012Validator

from railwaffle import REPO_ROOT
from railwaffle.manufacturing import printer_db
from railwaffle.manufacturing.printers import fit, usable_rects


@pytest.fixture(scope="module")
def database():
    return printer_db.load()


def test_catalog_ids_and_search(database):
    ids = {entry["id"] for entry in database}
    assert len(ids) == len(database) >= 23
    assert [entry["id"] for entry in printer_db.search(database, "BAMBU mini")] == ["bambu-lab-a1-mini"]
    assert printer_db.search(database, "x1c")[0]["id"] == "bambu-lab-x1-carbon"
    assert printer_db.search(database, "") == database


def test_rectangular_profile_fits_and_validates(database):
    entry, = printer_db.search(database, "Bambu A1 mini")
    profile = printer_db.to_profile(entry)
    schema_path = REPO_ROOT / "engineering-data/schemas/printer_profile.v1.json"
    Draft202012Validator(json.loads(schema_path.read_text(encoding="utf-8"))).validate(profile)
    assert profile["bed"]["polygon_mm"] == [[0, 0], [180, 0], [180, 180], [0, 180]]
    assert profile["source"] == "database" and profile["verification"] == entry["verification"]
    assert fit([[0, -15], [160, -15], [160, 15], [0, 15]], 4, profile)["fits"]


def test_circle_fit_uses_inscribed_square_and_exclusions(database):
    entry, = printer_db.search(database, "v400")
    profile = printer_db.to_profile(entry, margin_mm=5)
    (x0, y0, x1, y1), = usable_rects(profile)
    assert x1 - x0 == pytest.approx(entry["bed"]["diameter_mm"] / math.sqrt(2) - 10)
    assert (x0, y0) == pytest.approx((-x1, -y1))
    assert usable_rects(printer_db.to_profile(entry, margin_mm=200)) == []
    profile["bed"]["excluded_regions"] = [[[-10, -10], [10, -10], [10, 10], [-10, 10]]]
    assert len(usable_rects(profile)) == 4
    assert not fit([[0, 0], [150, 0], [150, 150], [0, 150]], 4, profile)["fits"]


@pytest.mark.parametrize("defect", ["missing_evidence", "duplicate_id", "empty_exclusion", "infinite_dimension"])
def test_bad_catalog_entry_is_refused(tmp_path, database, defect):
    import shutil

    root = tmp_path / "engineering-data"
    shutil.copytree(REPO_ROOT / "engineering-data/schemas", root / "schemas")
    path = root / "printer-profiles/printers.v1.json"
    path.parent.mkdir()
    entry = json.loads(json.dumps(database[0]))
    entries = [entry]
    if defect == "missing_evidence":
        entry.update(verification="verified_manufacturer", source={"type": "manufacturer_spec"})
    elif defect == "duplicate_id":
        entries.append(entry)
    elif defect == "empty_exclusion":
        entry["bed"]["excluded_regions"] = [[]]
    else:
        entry["bed"]["max_z_mm"] = float("inf")
    path.write_text(json.dumps(entries), encoding="utf-8")
    with pytest.raises(ValueError, match=entry["id"]):
        printer_db.load(root)


def test_save_user_profile_replaces_same_id_and_drops_manufacturer_claim(tmp_path, database):
    path = tmp_path / "printers.user.json"
    base, = printer_db.search(database, "Bambu A1 mini")
    entry = {**base, "model": "A1 mini (my enclosure)", "bed": {**base["bed"], "max_z_mm": 150}}
    assert printer_db.load_user(path) == []
    saved = printer_db.save_user(path, entry)
    updated = printer_db.save_user(path, {**entry, "bed": {**entry["bed"], "max_z_mm": 140}})
    assert saved["id"] == updated["id"] == "user-bambu-lab-a1-mini-my-enclosure"
    assert saved["source"]["type"] == "user"
    assert saved["verification"] == "user_defined" and saved.get("values_as_published") is None
    assert printer_db.load_user(path) == [updated]
    assert printer_db.to_profile(updated)["source"] == "user"
    assert printer_db.search(printer_db.load(), "Bambu A1 mini")[0]["bed"]["max_z_mm"] == 180
    with pytest.raises(ValueError, match="max_z_mm"):
        printer_db.save_user(path, {**entry, "bed": {**entry["bed"], "max_z_mm": -1}})
    assert printer_db.load_user(path) == [updated]


def test_fit_refuses_invalid_margin(database):
    for margin in (-1, float("nan"), float("inf")):
        with pytest.raises(ValueError, match="margin"):
            printer_db.to_profile(database[0], margin_mm=margin)


def test_concurrent_saves_keep_each_entry(tmp_path, database):
    path = tmp_path / "printers.user.json"
    base = database[0]
    models = {f"Workshop printer {index}" for index in range(12)}

    def save(model):
        return printer_db.save_user(path, {**base, "model": model})

    with ThreadPoolExecutor(max_workers=6) as pool:
        list(pool.map(save, models))

    assert {entry["model"] for entry in printer_db.load_user(path)} == models
