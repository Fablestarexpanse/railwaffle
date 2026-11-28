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


GOOD = {"requested": 300, "reason": "short 4-wheel stock only", "component": "curve", "scope": "asset"}


def _curve_findings(reg):
    m = generate(reg, {"scale_id": "nmra-ho", "kind": "curve", "radius_mm": 300, "angle_deg": 30})
    return evaluate(reg, m, PRINTER, {"fits": True})


@pytest.mark.parametrize("override, reason", [
    ({**GOOD, "reason": "   "}, "reason required"),
    ({**GOOD, "reason": ""}, "reason required"),
    ({k: v for k, v in GOOD.items() if k != "component"}, "incomplete: missing component"),
    ({**GOOD, "component": "  "}, "incomplete: missing component"),
    ({k: v for k, v in GOOD.items() if k != "scope"}, "incomplete: missing scope"),
    ({**GOOD, "scope": ""}, "incomplete: missing scope"),
    ({k: v for k, v in GOOD.items() if k not in ("component", "scope")}, "incomplete: missing component, scope"),
    ({k: v for k, v in GOOD.items() if k != "requested"}, "incomplete: missing requested"),
])
def test_incomplete_override_rejected_with_reason(reg, override, reason):
    fs, rejected = apply_overrides(_curve_findings(reg), [{"rule_id": "OPS-001", **override}])
    assert len(rejected) == 1
    assert rejected[0]["rejected_because"] == reason
    assert next(f for f in fs if f["rule_id"] == "OPS-001")["override"] is None


def test_requested_may_be_none(reg):
    fs, rejected = apply_overrides(_curve_findings(reg), [{"rule_id": "OPS-001", **GOOD, "requested": None}])
    assert not rejected
    assert next(f for f in fs if f["rule_id"] == "OPS-001")["override"]["requested"] is None


def test_unknown_rule_rejected_with_reason(reg):
    _, rejected = apply_overrides(_curve_findings(reg), [{"rule_id": "NOPE-999", **GOOD}])
    assert rejected[0]["rejected_because"] == "unknown rule"


def test_not_overridable_rejected_with_reason(reg):
    fs = [from_invalid(GeometryInvalid("GEO-001", "w", "y", "z"))]
    _, rejected = apply_overrides(fs, [{"rule_id": "GEO-001", **GOOD}])
    assert rejected[0]["rejected_because"] == "not overridable"


def test_geometry_override_refused(reg):
    fs = [from_invalid(GeometryInvalid("GEO-001", "w", "y", "z"))]
    fs, rejected = apply_overrides(fs, [{"rule_id": "GEO-001", **GOOD}])
    assert rejected and fs[0]["override"] is None
    assert statuses(fs, True)["geometry"] == "invalid"


def test_narrow_shoulder_mfg002_override_refused(reg):
    m = generate(reg, {"scale_id": "nmra-ho", "kind": "straight", "length_mm": 50, "shoulder_width_mm": 0.3})
    fs = evaluate(reg, m, PRINTER, {"fits": True})
    fs, rejected = apply_overrides(fs, [{"rule_id": "MFG-002", **GOOD}])
    assert rejected[0]["rejected_because"] == "not overridable"
    assert statuses(fs, True)["manufacturing"] == "not_ready"


def test_duplicate_override_rejected(reg):
    fs, rejected = apply_overrides(_curve_findings(reg), [
        {"rule_id": "OPS-001", **GOOD},
        {"rule_id": "OPS-001", **GOOD, "reason": "second try"},
    ])
    assert len(rejected) == 1 and rejected[0]["rejected_because"] == "duplicate override"
    assert next(f for f in fs if f["rule_id"] == "OPS-001")["override"]["reason"] == "short 4-wheel stock only"


def test_fit_none_with_printer_is_fit_unknown(reg):
    m = generate(reg, {"scale_id": "nmra-ho", "kind": "straight", "length_mm": 100})
    fs = evaluate(reg, m, PRINTER, None)
    f = next(f for f in fs if f["rule_id"] == "MFG-000")
    assert f["cls"] == "informational" and not f["overridable"]
    assert f["why"] == "No footprint fit result was supplied, so RailWaffle cannot say whether the part fits."
    assert statuses(fs, True)["manufacturing"] == "fit_unknown"


def test_fit_present_has_no_mfg000(reg):
    m = generate(reg, {"scale_id": "nmra-ho", "kind": "straight", "length_mm": 100})
    fs = evaluate(reg, m, PRINTER, {"fits": True})
    assert "MFG-000" not in ids(fs)
    assert statuses(fs, True)["manufacturing"] == "fits_uncalibrated"
