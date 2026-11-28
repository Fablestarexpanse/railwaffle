import pytest
from railwaffle.data.registry import Registry
from railwaffle.engineering.compat import check_wheel_on_track


@pytest.fixture(scope="module")
def reg():
    return Registry.load()


def _rule(res, name):
    return next(r for r in res["rules"] if r["rule"] == name)


def test_nem_h0_wheels_on_nmra_ho_is_risk_not_pass(reg):
    res = check_wheel_on_track(reg, "morop.nem310.2009", "H0", "nmra.s-3.2.web2014", "HO")
    assert res["verdict"] == "risk"
    assert _rule(res, "R1")["passed"] and _rule(res, "R2")["passed"]
    r3 = _rule(res, "R3")
    assert r3["passed"] is False and r3["finding_class"] == "elevated_risk"
    assert r3["lhs_mm"] == pytest.approx(1.2) and r3["rhs_mm"] == pytest.approx(0.7112)


def test_nem_n_wheels_on_nmra_n_is_incompatible(reg):
    res = check_wheel_on_track(reg, "morop.nem310.2009", "N", "nmra.s-3.2.web2014", "N")
    assert res["verdict"] == "incompatible"
    assert _rule(res, "R2")["passed"] is False


def test_nem_n_wheels_on_nem_n_secondary_is_compatible_with_confidence_m(reg):
    res = check_wheel_on_track(reg, "morop.nem310.2009", "N", "secondary.nem110.n", "N")
    assert res["verdict"] == "compatible"
    assert res["min_confidence"] == "M"


def test_missing_values_give_insufficient_data(reg):
    # H0 wheels on the N track is not a missing-data case: R1 genuinely fails (confirmed).
    # The secondary.nem110.n rule set has no wheel-side quantities, so every rule lacks input.
    res = check_wheel_on_track(reg, "secondary.nem110.n", "N", "secondary.nem110.n", "N")
    assert res["verdict"] == "insufficient_data"
    assert all(r["passed"] is None for r in res["rules"])
