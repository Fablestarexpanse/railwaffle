"""RailWaffle's local MCP stdio tools."""

import json
import sys

from jsonschema import Draft202012Validator

from railwaffle import rpc

VERSIONS = ("2025-11-25", "2025-06-18")

_TEXT = {"type": "string", "minLength": 1}
_OBJECT = {"type": "object"}
_ARRAY = {"type": "array"}
_BOOL = {"type": "boolean"}
_NUMBER = {"type": "number"}
_PACKAGE = {"asset_id": _TEXT, "revision": {"type": "integer", "minimum": 1}, "package_id": _TEXT}
_RETURN = dict(_PACKAGE, step_path=_TEXT)
_ORDER = {"items": _ARRAY, "printer": _OBJECT, "material": _TEXT}
_ORDER_OPTIONS = {"allowance_mm": _NUMBER, "filament_diameter_mm": _NUMBER, "use_inventory": _BOOL}


def _tool(method, description, required=None, optional=None, output=_OBJECT):
    required = required or {}
    return {
        "name": f"rw.{method}",
        "description": description,
        "inputSchema": {"type": "object", "properties": {**required, **(optional or {})},
                        "required": list(required), "additionalProperties": False},
        "outputSchema": {"type": "object", "properties": {"result": output},
                         "required": ["result"], "additionalProperties": False},
    }


_TOOLS = [
    _tool("scale.list", "List supported model railroad scales.", output=_ARRAY),
    _tool("printer.list", "List printer profiles.", output=_ARRAY),
    _tool("track.generate", "Generate and validate track geometry.", {"params": _OBJECT},
          {"printer": _OBJECT, "overrides": _ARRAY}),
    _tool("manufacturing.plan", "Plan flat-printable track parts and check printer fit.",
          {"params": _OBJECT, "printer": _OBJECT, "options": _OBJECT}),
    _tool("catalog.list", "List local catalog assets.", optional={"details": _BOOL}, output=_ARRAY),
    _tool("catalog.geometry", "List geometry packages for a saved revision.",
          {key: _PACKAGE[key] for key in ("asset_id", "revision")}, output=_ARRAY),
    _tool("catalog.get_stock", "Read the stock count for an exact saved STL package.", _PACKAGE),
    _tool("catalog.plan_order", "Prepare a repeat-print plan for explicit saved revisions.", _ORDER, _ORDER_OPTIONS),
    _tool("catalog.export_order", "Write a verified repeat-print package to the project folder.",
          dict(_ORDER, order_id=_TEXT, out_dir=_TEXT), _ORDER_OPTIONS),
    _tool("cad.solidcraft_status", "Check for the optional local SolidCraft executable."),
    _tool("cad.export_catalog_step", "Copy verified catalog geometry to an editable STEP file.",
          dict(_PACKAGE, out_dir=_TEXT), {"part_id": _TEXT}),
    _tool("cad.solidcraft_to_native", "Convert a project STEP file to a new SolidCraft design.",
          {"step_path": _TEXT, "out_dir": _TEXT}),
    _tool("cad.solidcraft_to_step", "Export a project SolidCraft design as a new STEP file.",
          {"design_path": _TEXT, "out_dir": _TEXT}),
    _tool("cad.review_return", "Compare a STEP return to its original revision and check print suitability.", _RETURN),
]
_IMPORT = _tool("cad.import_return", "Save a reviewed STEP as a new catalog revision.",
                dict(_RETURN, review_id=_TEXT), {"acknowledge_connection_changes": _BOOL})


def _error(code, message):
    return {"error": {"code": code, "message": message}}


class _Server:
    def __init__(self, allow_catalog_writes):
        tools = [*_TOOLS, _IMPORT] if allow_catalog_writes else _TOOLS
        self.tools = {tool["name"]: tool for tool in tools}
        self.version = None
        self.ready = False

    def request(self, message):
        if not isinstance(message, dict) or message.get("jsonrpc") != "2.0":
            return {"id": None, **_error(-32600, "Invalid Request")}
        method, request_id = message.get("method"), message.get("id")
        if not isinstance(method, str) or ("id" in message and type(request_id) not in (int, str)):
            return {"id": None, **_error(-32600, "Invalid Request")}
        if "id" not in message:
            if method == "notifications/initialized" and self.version:
                self.ready = True
            return None
        return {"id": request_id, **self.dispatch(method, message.get("params", {}), request_id)}

    def dispatch(self, method, params, request_id):
        if not isinstance(params, dict):
            return _error(-32602, "Expected object params")
        if method == "ping":
            return {"result": {}}
        if method == "initialize":
            requested = params.get("protocolVersion")
            if self.version or not isinstance(requested, str):
                return _error(-32602, "Expected initial protocol negotiation")
            self.version = requested if requested in VERSIONS else VERSIONS[0]
            return {"result": {"protocolVersion": self.version, "capabilities": {"tools": {}},
                               "serverInfo": {"name": "RailWaffle", "version": rpc.service.meta()["version"]}}}
        if not self.ready:
            return _error(-32002, "Initialize RailWaffle before calling tools")
        if method == "tools/list":
            return {"result": {"tools": list(self.tools.values())}}
        if method == "tools/call":
            name = params.get("name")
            if not isinstance(name, str) or name not in self.tools:
                return _error(-32602, "Unknown RailWaffle tool")
            return {"result": self.call(name, params.get("arguments", {}), request_id)}
        return _error(-32601, "Method not found")

    def call(self, name, arguments, request_id):
        validator = Draft202012Validator(self.tools[name]["inputSchema"])
        problem = next(validator.iter_errors(arguments), None)
        if problem:
            response = rpc.error_response(str(request_id), "invalid_params", problem.message)
        else:
            response = rpc.handle({"id": str(request_id), "method": name.removeprefix("rw."), "params": arguments})
        payload = {"result": response["result"]} if response["ok"] else {"error": response["error"]}
        result = {"content": [{"type": "text", "text": json.dumps(payload, allow_nan=False)}],
                  "isError": not response["ok"]}
        if response["ok"]:
            result["structuredContent"] = payload
        return result


def serve_stdio(allow_catalog_writes=False):
    server = _Server(allow_catalog_writes)
    for line in sys.stdin.buffer:
        try:
            message = json.loads(line.decode("utf-8"), parse_constant=rpc._reject_constant)
        except (ValueError, RecursionError):
            reply = {"id": None, **_error(-32700, "Parse error")}
        else:
            try:
                reply = server.request(message)
            except (ValueError, TypeError, RecursionError):
                reply = {"id": message.get("id"), **_error(-32603, "Could not encode tool result")}
        if reply is not None:
            print(json.dumps({"jsonrpc": "2.0", **reply}, allow_nan=False), flush=True)
