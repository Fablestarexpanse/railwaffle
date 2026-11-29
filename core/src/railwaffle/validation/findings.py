import datetime as _dt

from railwaffle.generators.track import GeometryInvalid

CLASSES = ("informational", "recommended_limit", "elevated_risk", "confirmed_incompatibility",
           "invalid_geometry", "manufacturing_limitation", "unverified_design")


def _f(rule_id, cls, what, why, action, overridable, value=None, limit=None, sources=()):
    assert cls in CLASSES
    return {"rule_id": rule_id, "cls": cls, "what": what, "why": why, "action": action,
            "overridable": overridable, "value": value, "limit": limit, "sources": list(sources), "override": None}


def from_invalid(exc: GeometryInvalid) -> dict:
    return _f(exc.rule_id, "invalid_geometry", exc.what, exc.why, exc.action, False)


def evaluate(reg, model: dict, printer: dict | None, fit: dict | None) -> list[dict]:
    out, scale, p, rail = [], model["scale"], model["params"], model["rail"]
    integral = model["rails"].get("integral", False)
    r = model["centerline"].get("min_radius_mm", model["centerline"]["radius_mm"])
    floor = scale.get("min_radius_floor_mm")
    if r is not None and floor and r < floor:
        out.append(_f("OPS-001", "recommended_limit", f"Radius {r:g} mm is below {floor:g} mm.",
                      "It is below the smallest RP-11 class radius for this scale; many locomotives and long cars will bind or derail.",
                      f"Use {floor:g} mm or more, or override with a reason if your rolling stock is known to manage it.",
                      True, r, floor, ["scale:" + scale["id"] + ".min_radius_floor_mm"]))

    rs = scale.get("track_rule_set")
    h = None
    if rs:
        rules = reg.track_rules(rs)
        for sc in rules.values():
            fw = sc.get("flangeway_depth")
            tg = (sc.get("track_gauge") or {}).get("mm") or {}
            if not fw or "min" not in ((fw.get("mm")) or {}) or "min" not in tg or "max" not in tg:
                continue  # row lacks usable mm values: skip rather than fail
            if tg["max"] >= model["gauge_mm"] >= tg["min"] - 0.05:
                h = fw
                break
    if h is not None and not integral:
        clear = rail["height_mm"] - p["shoulder_height_mm"]
        if clear < h["mm"]["min"]:
            out.append(_f("OPS-002", "elevated_risk",
                          f"Only {clear:.2f} mm between rail top and the inner seat shoulder.",
                          f"Wheel flanges need at least {h['mm']['min']:.2f} mm ({h['id']}); the flange may strike the shoulder.",
                          "Lower the shoulder height or use taller rail.", True, clear, h["mm"]["min"], [h["id"]]))

    if not integral and rail.get("foot_width_semantics_confidence") == "M":
        out.append(_f("DATA-001", "unverified_design", "Rail seat width uses RP-15.1 letter B as the rail foot width.",
                      "The meaning of letter B in RP-15.1 has not been verified (RT-002); the seat may not fit real rail.",
                      "Measure your rail foot with calipers and enter it as a custom rail, or print the calibration kit.",
                      True, rail["foot_width_mm"], None, [rail["id"]]))
    if integral:
        out.append(_f("PRINT-001", "unverified_design", "Integral rectangular rails are experimental.",
                      "Plastic rails are nonconductive. Wheel fit and wear depend on the print and rolling stock.",
                      "Test unpowered rolling stock on a short section before printing more.", False))
    if p.get("experimental_fields"):
        out.append(_f("DATA-002", "unverified_design",
                      "Using experimental default values: " + ", ".join(p["experimental_fields"]) + ".",
                      "No verified standard supplies these dimensions (RT-004); they are starting points, not standards.",
                      "Enter your own values or keep them knowing they are experimental.", True))
    if scale["id"] == "custom":
        out.append(_f("DATA-003", "unverified_design", "Custom scale: no standard rule set is applied.",
                      "Gauge, flangeway and clearance checks cannot run without a rule set.",
                      "Choose a standard scale if one matches.", True))

    calibration = p.get("seat_calibration")
    if calibration is not None:
        out.append(_f("CAL-001", "unverified_design", "Rail seat clearance uses a user-reported coupon result.",
                      "The coupon supplies fit evidence for its recorded setup. Track fit remains unverified.",
                      "Use the recorded print setup and test the finished track.", False, p["seat_clearance_mm"],
                      sources=[calibration["result_id"]]))

    if fit is not None and fit.get("fits") is False:
        out.append(_f("MFG-001", "manufacturing_limitation", "The part does not fit the printer's usable area.",
                      fit.get("reason", "Its footprint or height exceeds the usable print volume."),
                      "Shorten the piece, choose a larger printer, or wait for automatic segmentation (Milestone 2).", False,
                      fit.get("needed_mm"), fit.get("available_mm")))
    if printer and integral and rail["head_width_mm"] < printer["nozzle_mm"]:
        out.append(_f("MFG-004", "manufacturing_limitation",
                      f"Printed rail width {rail['head_width_mm']:g} mm is narrower than the {printer['nozzle_mm']:g} mm nozzle.",
                      "The rail can be lost or distorted during slicing.", "Use a smaller nozzle or a wider rail.", False))
    if printer and not integral and p["shoulder_width_mm"] < printer["nozzle_mm"]:
        out.append(_f("MFG-002", "manufacturing_limitation",
                      f"Shoulder width {p['shoulder_width_mm']:g} mm is narrower than the {printer['nozzle_mm']:g} mm nozzle.",
                      "A wall narrower than the nozzle cannot be extruded reliably.", "Widen the shoulder.", False,
                      p["shoulder_width_mm"], printer["nozzle_mm"]))
    details = model.get("sleeper_details", ())
    undersized = []
    if printer and printer.get("process", "fdm") == "fdm":
        undersized = [detail for detail in details if min(detail["width"], detail["length"]) < printer["nozzle_mm"]]
    if undersized:
        names = {"tie_plate": "tie plates", "spike": "spike heads", "clip": "clip blocks"}
        affected = ", ".join(names[detail["role"]] for detail in undersized)
        out.append(_f("MFG-005", "manufacturing_limitation",
                      f"Optional {affected} are narrower than the {printer['nozzle_mm']:g} mm nozzle.",
                      "Small details may disappear during slicing.",
                      "Increase detail size, use a finer nozzle, or turn off the affected details.", False))
    if printer and fit is None:
        out.append(_f("MFG-000", "informational", "Printer fit was not checked.",
                      "No footprint fit result was supplied, so RailWaffle cannot say whether the part fits.",
                      "Generate with a printer selected to run the fit check.", False))
    if printer:
        out.append(_f("MFG-003", "informational", "Minimum printable feature is not calibrated for this printer and material.",
                      "Feature limits come from the thin-wall calibration, not from scale assumptions (research §13).",
                      "Print the calibration kit and record measurements.", False))
    return out


def apply_overrides(findings: list[dict], overrides: list[dict]):
    rejected, today = [], _dt.date.today().isoformat()
    by_id = {f["rule_id"]: f for f in findings}
    for o in overrides:
        f = by_id.get(o.get("rule_id"))
        if f is None or not f["overridable"] or not (o.get("reason") or "").strip():
            rejected.append({**o, "rejected_because": "unknown rule" if f is None else
                             ("not overridable" if not f["overridable"] else "reason required")})
            continue
        missing = [k for k in ("requested", "component", "scope")
                   if k not in o or (k != "requested" and not str(o.get(k) or "").strip())]
        if missing:
            rejected.append({**o, "rejected_because": "incomplete: missing " + ", ".join(missing)})
            continue
        if f["override"] is not None:
            rejected.append({**o, "rejected_because": "duplicate override"})
            continue
        f["override"] = {**o, "recommended": f["limit"], "date": today, "asset_revision": None,
                         "consequences": f["why"]}
    return findings, rejected


def statuses(findings: list[dict], printer_selected: bool, calibrated: bool = False) -> dict:
    live = [f for f in findings if f["override"] is None]
    geo_bad = any(f["cls"] == "invalid_geometry" for f in findings)
    if geo_bad:
        mfg = "blocked_by_geometry"
    elif not printer_selected:
        mfg = "no_printer"
    elif any(f["cls"] == "manufacturing_limitation" for f in findings):
        mfg = "not_ready"
    elif any(f["rule_id"] == "MFG-000" for f in findings):
        mfg = "fit_unknown"
    else:
        mfg = "ready" if calibrated else "fits_uncalibrated"
    if any(f["cls"] == "confirmed_incompatibility" for f in live):
        ops = "incompatible"
    elif any(f["cls"] in ("elevated_risk", "recommended_limit") for f in live):
        ops = "risk"
    elif geo_bad or any(f["cls"] == "unverified_design" for f in findings):
        ops = "unverified"
    else:
        ops = "ok"
    return {"geometry": "invalid" if geo_bad else "valid", "manufacturing": mfg, "operating": ops}
