import json
import pytest
from railwaffle.data.registry import Registry


@pytest.fixture(scope="module")
def reg():
    return Registry.load()


def test_all_datasets_schema_valid_and_unique_ids(reg):
    assert len(reg.datums) == len(set(reg.datums))
    assert {"nmra-ho", "nem-h0", "nmra-n", "nem-n"} <= set(reg.scales)


def test_every_datum_has_known_source(reg):
    for d in reg.datums.values():
        assert d["source_id"] in reg.sources, d["id"]


def test_inch_values_normalised_exactly(reg):
    for d in reg.datums.values():
        if d["original_units"] == "in":
            for k, v in d["original"].items():
                assert d["mm"][k] == pytest.approx(v * 25.4, abs=1e-4), (d["id"], k)


def test_min_le_max(reg):
    for d in reg.datums.values():
        r = d["mm"]
        if "min" in r and "max" in r:
            assert r["min"] <= r["max"], d["id"]


def test_audit_reports_n_flangeway_discrepancy_without_fixing(reg):
    issues = reg.audit()
    hit = [i for i in issues if i["datum_id"] == "nmra.s32.n.flangeway"]
    assert hit and hit[0]["kind"] == "published_mm_mismatch"
    assert reg.datum("nmra.s32.n.flangeway")["mm"]["max"] == pytest.approx(0.76962)


def test_nmra_and_nem_rule_sets_not_merged(reg):
    nmra = reg.track_rules("nmra.s-3.2.web2014")
    nem = reg.track_rules("secondary.nem110.n")
    assert nmra["N"]["check_gauge"]["id"].startswith("nmra.")
    assert nem["N"]["check_gauge"]["id"].startswith("nem110sec.")


def test_rail_profile_converted_and_semantics_flagged(reg):
    p = reg.rail_profiles["nmra-rp15.1-code83"]
    assert p["height_mm"] == pytest.approx(2.1082)
    assert p["head_width_mm"] == pytest.approx(1.016)
    assert p["foot_width_semantics_confidence"] == "M"


def test_ho_ratios_kept_distinct(reg):
    assert reg.scales["nmra-ho"]["ratio"] == pytest.approx(87.0857)
    assert reg.scales["nem-h0"]["ratio"] == 87


def test_bad_datum_rejected(tmp_path):
    import shutil
    from railwaffle import REPO_ROOT
    root = tmp_path / "engineering-data"
    shutil.copytree(REPO_ROOT / "engineering-data", root)
    f = root / "standards" / "nmra_s3_2_web2014.json"
    data = json.loads(f.read_text())
    del data["datums"][0]["source_id"]
    f.write_text(json.dumps(data))
    with pytest.raises(ValueError, match="source_id"):
        Registry.load(root)
