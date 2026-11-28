import pytest
from railwaffle.data.registry import Registry
from railwaffle.generators.track import GeometryInvalid, generate
from railwaffle.validation.findings import apply_overrides, evaluate, from_invalid, statuses

PRINTER = {"id": "test", "nozzle_mm": 0.4}


@pytest.fixture(scope="module")
def reg():
    return Registry.load()


def ids(fs):
    return {f["rule_id"] for f in fs}


def test_tight_curve_gets_recommended_limit_not_block(reg):
    m = generate(reg, {"scale_id": "nmra-ho", "kind": "curve", "radius_mm": 300, "angle_deg": 30})
    fs = evaluate(reg, m, PRINTER, {"fits": True})
    f = next(f for f in fs if f["rule_id"] == "OPS-001")
    assert f["cls"] == "recommended_limit" and f["overridable"] and f["limit"] == 356
    st = statuses(fs, printer_selected=True)
    assert st == {"geometry": "valid", "manufacturing": "fits_uncalibrated", "operating": "risk"}


def test_defaults_are_flagged_unverified(reg):
    m = generate(reg, {"scale_id": "nmra-ho", "kind": "straight", "length_mm": 100})
    fs = evaluate(reg, m, PRINTER, {"fits": True})
    assert {"DATA-001", "DATA-002", "MFG-003"} <= ids(fs)
    assert statuses(fs, True)["operating"] == "unverified"


def test_shoulder_too_tall_is_flange_risk(reg):
    m = generate(reg, {"scale_id": "nmra-ho", "kind": "straight", "length_mm": 50, "shoulder_height_mm": 1.6})
    f = next(f for f in evaluate(reg, m, PRINTER, {"fits": True}) if f["rule_id"] == "OPS-002")
    assert f["cls"] == "elevated_risk" and f["limit"] == pytest.approx(0.7112)


def test_printer_misfit_cannot_be_overridden(reg):
    m = generate(reg, {"scale_id": "nmra-ho", "kind": "straight", "length_mm": 400})
    fs = evaluate(reg, m, PRINTER, {"fits": False})
    fs, rejected = apply_overrides(fs, [{"rule_id": "MFG-001", "requested": 400, "reason": "please", "component": "x", "scope": "asset"}])
    assert rejected and statuses(fs, True)["manufacturing"] == "not_ready"


def test_override_records_reason_and_clears_risk(reg):
    m = generate(reg, {"scale_id": "nmra-ho", "kind": "curve", "radius_mm": 300, "angle_deg": 30})
    fs = evaluate(reg, m, PRINTER, {"fits": True})
    fs, rejected = apply_overrides(fs, [{"rule_id": "OPS-001", "requested": 300, "reason": "short 4-wheel stock only",
                                         "component": "curve", "scope": "asset"}])
    o = next(f for f in fs if f["rule_id"] == "OPS-001")["override"]
    assert not rejected and o["recommended"] == 356 and o["reason"] and o["date"]
    assert statuses(fs, True)["operating"] == "unverified"


def test_override_without_reason_rejected(reg):
    m = generate(reg, {"scale_id": "nmra-ho", "kind": "curve", "radius_mm": 300, "angle_deg": 30})
    _, rejected = apply_overrides(evaluate(reg, m, PRINTER, {"fits": True}),
                                  [{"rule_id": "OPS-001", "requested": 300, "reason": "", "component": "c", "scope": "asset"}])
    assert rejected


def test_invalid_geometry_status(reg):
    with pytest.raises(GeometryInvalid) as e:
        generate(reg, {"scale_id": "nmra-ho", "kind": "curve", "radius_mm": 10, "angle_deg": 30})
    fs = [from_invalid(e.value)]
    assert statuses(fs, True) == {"geometry": "invalid", "manufacturing": "blocked_by_geometry", "operating": "unverified"}


def test_narrow_shoulder_below_nozzle(reg):
    m = generate(reg, {"scale_id": "nmra-ho", "kind": "straight", "length_mm": 50, "shoulder_width_mm": 0.3})
    assert "MFG-002" in ids(evaluate(reg, m, PRINTER, {"fits": True}))
