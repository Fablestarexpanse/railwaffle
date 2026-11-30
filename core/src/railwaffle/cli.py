import argparse
import json
import sys
from pathlib import Path

from railwaffle import rpc


def _printer(arg: str | None):
    if not arg:
        return None
    if arg.startswith("custom:"):
        x, y, z = (float(v) for v in arg.split(":", 1)[1].split("x"))
        return {"id": "custom", "x_mm": x, "y_mm": y, "z_mm": z, "nozzle_mm": 0.4, "margin_mm": 5}
    return {"id": arg}


def _params(a) -> dict:
    p = json.loads(Path(a.params).read_text(encoding="utf-8-sig")) if a.params else {}
    if not isinstance(p, dict):
        raise ValueError("the track parameters file must contain a JSON object")
    for k in ("scale_id", "kind", "length_mm", "radius_mm", "angle_deg", "rail_profile_id",
              "start_curvature_per_mm", "end_curvature_per_mm", "manufacturing_mode", "cant_mm",
              "start_crosslevel_mm", "end_crosslevel_mm"):
        v = getattr(a, k, None)
        if v is not None:
            p[k] = v
    return p


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="rw", description="RailWaffle core CLI (no desktop or LLM needed)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("version")
    sub.add_parser("scales")
    sub.add_parser("printers")
    for name in ("generate", "export", "calibration"):
        s = sub.add_parser(name)
        s.add_argument("--params", help="JSON file with track params")
        s.add_argument("--scale", dest="scale_id")
        s.add_argument("--kind", choices=["straight", "curve", "transition"])
        s.add_argument("--length", dest="length_mm", type=float)
        s.add_argument("--radius", dest="radius_mm", type=float)
        s.add_argument("--angle", dest="angle_deg", type=float)
        if name != "calibration":
            s.add_argument("--cant", dest="cant_mm", type=float, help="Outer rail lift in mm on a circular curve")
            s.add_argument("--start-cross-level", dest="start_crosslevel_mm", type=float,
                           help="Left minus right rail height in mm at the start of a transition")
            s.add_argument("--end-cross-level", dest="end_crosslevel_mm", type=float,
                           help="Left minus right rail height in mm at the end of a transition")
            s.add_argument("--start-curvature", dest="start_curvature_per_mm", type=float, help="Signed curvature per mm")
            s.add_argument("--end-curvature", dest="end_curvature_per_mm", type=float, help="Signed curvature per mm")
            s.add_argument("--mode", dest="manufacturing_mode", choices=["hybrid_metal_rail", "fully_printed"])
        s.add_argument("--rail", dest="rail_profile_id")
        s.add_argument("--printer", help="db:<id>, user:<id>, bambu:<machine name>, or custom:XxYxZ")
        if name != "generate":
            s.add_argument("--out", required=True)
        if name == "export":
            s.add_argument("--format", action="append", choices=["stl", "step"])
            s.add_argument("--tie-jig-clearance", type=float, help="Export a wooden-tie jig with this clearance per side in mm")
            s.add_argument("--tie-stock", nargs=3, type=float, metavar=("LENGTH", "WIDTH", "THICKNESS"),
                           help="Measured wooden tie dimensions in mm for the jig")
            s.add_argument("--tie-jig-options", metavar="FILE", help="Read optional jig dimensions from a JSON file")
    r = sub.add_parser("rpc")
    r.add_argument("--http", type=int)
    record = sub.add_parser("calibration-record", help="Save a filled calibration worksheet")
    record.add_argument("--manifest", required=True, help="Project-local kit.json")
    record.add_argument("--measurements", required=True, help="Project-local filled worksheet JSON")
    results = sub.add_parser("calibration-results", help="List saved observations for a calibration kit")
    results.add_argument("--kit-id", required=True)
    mcp_command = sub.add_parser("mcp", help="Serve selected local RailWaffle tools over MCP stdio")
    mcp_command.add_argument("--allow-catalog-writes", action="store_true",
                             help="Enable saving a reviewed STEP return as a new catalog revision")
    manufacture = sub.add_parser("manufacture").add_subparsers(dest="operation", required=True)
    for operation in ("plan", "place", "export", "coupon", "grade-supports", "vertical-transition"):
        command = manufacture.add_parser(operation)
        command.add_argument("--request", required=True, help="JSON object or path to a JSON request file")
    turnout = sub.add_parser("turnout").add_subparsers(dest="operation", required=True)
    for operation in ("generate", "export", "frog-export", "integrated-generate", "integrated-export"):
        turnout.add_parser(operation).add_argument("--request", required=True, help="JSON object or path to a JSON request file")
    commercial = sub.add_parser("commercial").add_subparsers(dest="operation", required=True)
    commercial.add_parser("record").add_argument("--request", required=True, help="JSON object or path to a JSON request file")
    commercial.add_parser("list").set_defaults(request="{}")
    commercial.add_parser("adapter-export").add_argument("--request", required=True, help="JSON object or path to a JSON request file")
    a = ap.parse_args(argv)

    if a.cmd == "mcp":
        from railwaffle import mcp

        mcp.serve_stdio(a.allow_catalog_writes)
        return 0
    if a.cmd == "rpc":
        if a.http is not None and not 0 <= a.http <= 65535:
            r.error("--http must be a port from 0 to 65535")
        rpc.serve_http(a.http) if a.http is not None else rpc.serve_stdio()
        return 0
    try:
        params = {}
        if a.cmd == "calibration-record":
            resp = rpc.handle({"id": "cli", "method": "calibration.record",
                               "params": {"manifest_path": a.manifest, "measurements_path": a.measurements}})
        elif a.cmd == "calibration-results":
            resp = rpc.handle({"id": "cli", "method": "calibration.list_results", "params": {"kit_id": a.kit_id}})
        elif a.cmd in ("manufacture", "turnout", "commercial"):
            operation = "connector_coupon" if a.operation == "coupon" else a.operation.replace("-", "_")
            namespace = "manufacturing" if a.cmd == "manufacture" else a.cmd
            raw = a.request
            if not raw.lstrip().startswith(("{", "[")):
                raw = Path(raw).read_text(encoding="utf-8-sig")
            request = {"id": "cli", "method": f"{namespace}.{operation}", "params": json.loads(raw)}
            resp = json.loads(rpc._handle_json(json.dumps(request)))
        else:
            method = {"version": "meta.version", "scales": "scale.list", "printers": "printer.list",
                      "generate": "track.generate", "export": "track.export", "calibration": "calibration.export"}[a.cmd]
            if a.cmd in ("generate", "export", "calibration"):
                params = {"params": _params(a), "printer": _printer(a.printer)}
            if a.cmd == "export":
                params.update(formats=a.format or ["stl", "step"], out_dir=a.out)
                if a.tie_jig_clearance is not None:
                    params["tie_jig_clearance_mm"] = a.tie_jig_clearance
                if a.tie_stock is not None:
                    params["tie_jig_stock_mm"] = a.tie_stock
                if a.tie_jig_options is not None:
                    params["tie_jig_options"] = json.loads(Path(a.tie_jig_options).read_text(encoding="utf-8-sig"))
            if a.cmd == "calibration":
                params["out_dir"] = a.out
            resp = rpc.handle({"id": "cli", "method": method, "params": params})
    except (OSError, ValueError) as error:
        resp = rpc.error_response("cli", "invalid_params", str(error))
    if a.cmd == "generate" and resp.get("ok"):
        resp["result"]["preview"] = "(omitted in CLI output)"
    json.dump(resp, sys.stdout, indent=2, allow_nan=False)
    print()
    if not resp["ok"]:
        return 1
    if a.cmd == "export":
        return int(any(not report["ok"] for report in resp["result"]["exports"]))
    if a.cmd == "calibration":
        return int(any(not report["ok"] for part in resp["result"]["parts"] for report in part["exports"]))
    if a.cmd == "manufacture" and a.operation in ("plan", "place"):
        return int(resp["result"]["plan_id"] is None)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
