from railwaffle.data.registry import Registry

_CONF_ORDER = {"H": 2, "M": 1, "L": 0}


def _get(rules: dict, quantity: str, which: str):
    d = rules.get(quantity)
    if d is None or which not in d["mm"]:
        return None, None
    return d["mm"][which], d


def check_wheel_on_track(reg: Registry, wheel_rule_set: str, wheel_scale: str,
                         track_rule_set: str, track_scale: str) -> dict:
    w = reg.wheel_rules(wheel_rule_set).get(wheel_scale, {})
    t = reg.track_rules(track_rule_set).get(track_scale, {})
    specs = [
        ("R1", ("wheel_check_gauge", "max"), ("check_gauge", "min"), lambda a, b: a <= b,
         "confirmed_incompatibility", "Wheel check gauge must not exceed track check gauge, or the wheel strikes the frog point."),
        ("R2", ("back_to_back", "min"), ("span", "max"), lambda a, b: a >= b,
         "confirmed_incompatibility", "Back-to-back must clear the guard/wing span, or the wheelset binds."),
        ("R3", ("flange_height", "max"), ("flangeway_depth", "min"), lambda a, b: a <= b,
         "elevated_risk", "A flange deeper than the flangeway may ride on the flangeway floor, chairs or spikes."),
        ("R4", ("wheel_width", "min"), ("flangeway_width", "max"), lambda a, b: a >= 2 * b,
         "elevated_risk", "The tread must span twice the flangeway to stay supported across the frog gap."),
    ]
    results, confs = [], []
    for name, (wq, ww), (tq, tw), ok, cls, why in specs:
        a, da = _get(w, wq, ww)
        b, db = _get(t, tq, tw)
        passed = None if a is None or b is None else bool(ok(a, b))
        rhs = None if b is None else (2 * b if name == "R4" else b)
        confs += [d["confidence"] for d in (da, db) if d]
        results.append({"rule": name, "passed": passed, "lhs_mm": a, "rhs_mm": rhs,
                        "inputs": [d["id"] for d in (da, db) if d], "finding_class": cls, "explanation": why})

    k, dk = _get(w, "wheel_check_gauge", "min")
    n, dn = _get(w, "wheel_width", "min")
    g, dg = _get(t, "track_gauge", "max")
    passed = None if None in (k, n, g) else (k + n) > g
    confs += [d["confidence"] for d in (dk, dn, dg) if d]
    results.append({"rule": "R5", "passed": passed, "lhs_mm": None if passed is None else k + n, "rhs_mm": g,
                    "inputs": [d["id"] for d in (dk, dn, dg) if d], "finding_class": "confirmed_incompatibility",
                    "explanation": "Check gauge plus wheel width must exceed the maximum track gauge, or the wheelset can drop between the rails."})

    failed = [r for r in results if r["passed"] is False]
    if any(r["finding_class"] == "confirmed_incompatibility" for r in failed):
        verdict = "incompatible"
    elif any(r["passed"] is None for r in results):
        verdict = "insufficient_data"
    elif failed:
        verdict = "risk"
    else:
        verdict = "compatible"
    min_conf = min(confs, key=_CONF_ORDER.get) if confs else None
    return {"verdict": verdict, "rules": results, "min_confidence": min_conf,
            "wheel_rule_set": wheel_rule_set, "track_rule_set": track_rule_set}
