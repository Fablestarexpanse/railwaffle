import json
import sys
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from railwaffle import service
from railwaffle.catalog.layout_reference import MAX_UPLOAD_BYTES
from railwaffle.geometry.connection import solve_endpoint, solve_spatial_endpoint
from railwaffle.logs import get_logger, log_event

_log = get_logger("rpc")
_DEV_ORIGIN = "http://localhost:1420"
_MAX_HTTP_BYTES = 1024 * 1024
_REFERENCE_UPLOAD_PATH = "/rpc/layout-reference"


def _track_export(**params):
    params.setdefault("formats", ["stl"])
    return service.track_export(**params)


def _calibration_export(params: dict, out_dir: str, printer: dict | None = None) -> dict:
    from railwaffle.calibration.kit import export_kit
    from railwaffle.generators.track import GeometryInvalid

    target = service.safe_out_dir(out_dir)
    try:
        return export_kit(service.registry(), params, target, service.printer_get(printer))
    except GeometryInvalid as error:
        raise ValueError(str(error)) from error


METHODS = {
    "meta.version": lambda p: service.meta(**p),
    "scale.list": lambda p: service.scale_list(**p),
    "rail_profile.list": lambda p: service.rail_profile_list(**p),
    "printer.list": lambda p: service.printer_list(**p),
    "printer.get": lambda p: service.printer_get(**p),
    "printer.save_user": lambda p: service.printer_save_user(**p),
    "geometry.transition": lambda p: service.geometry_transition(**p),
    "geometry.solve_endpoint": lambda p: solve_endpoint(**p),
    "geometry.solve_spatial_endpoint": lambda p: solve_spatial_endpoint(**p),
    "track.generate": lambda p: service.track_generate(**p),
    "track.export": lambda p: _track_export(**p),
    "turnout.generate": lambda p: service.turnout_generate(**p),
    "turnout.export": lambda p: service.turnout_export(**p),
    "turnout.frog_export": lambda p: service.turnout_frog_export(**p),
    "turnout.integrated_generate": lambda p: service.turnout_integrated_generate(**p),
    "turnout.integrated_export": lambda p: service.turnout_integrated_export(**p),
    "calibration.export": lambda p: _calibration_export(**p),
    "calibration.record": lambda p: service.calibration_record(**p),
    "calibration.list_results": lambda p: service.calibration_list_results(**p),
    "calibration.apply_seat": lambda p: service.calibration_apply_seat(**p),
    "manufacturing.plan": lambda p: service.manufacturing_plan(**p),
    "manufacturing.place": lambda p: service.manufacturing_place(**p),
    "manufacturing.export": lambda p: service.manufacturing_export(**p),
    "manufacturing.connector_coupon": lambda p: service.manufacturing_connector_coupon(**p),
    "manufacturing.grade_supports": lambda p: service.manufacturing_grade_supports(**p),
    "manufacturing.vertical_transition": lambda p: service.manufacturing_vertical_transition(**p),
    "catalog.save_track": lambda p: service.catalog_save_track(**p),
    "commercial.record": lambda p: service.commercial_record(**p),
    "commercial.list": lambda p: service.commercial_list(**p),
    "commercial.adapter_export": lambda p: service.commercial_adapter_export(**p),
    "catalog.get": lambda p: service.catalog_get(**p),
    "layout.save": lambda p: service.layout_save(**p),
    "layout.get": lambda p: service.layout_get(**p),
    "layout.list": lambda p: service.layout_list(**p),
    "layout.reference_import": lambda p: service.layout_reference_import(**p),
    "layout.reference_view": lambda p: service.layout_reference_view(**p),
    "catalog.list": lambda p: service.catalog_list(**p),
    "catalog.history": lambda p: service.catalog_history(**p),
    "catalog.geometry": lambda p: service.catalog_geometry(**p),
    "catalog.set_production": lambda p: service.catalog_set_production(**p),
    "catalog.get_stock": lambda p: service.catalog_get_stock(**p),
    "catalog.set_stock": lambda p: service.catalog_set_stock(**p),
    "catalog.attach_geometry": lambda p: service.catalog_attach_geometry(**p),
    "catalog.plan_order": lambda p: service.catalog_plan_order(**p),
    "catalog.export_order": lambda p: service.catalog_export_order(**p),
    "cad.solidcraft_status": lambda p: service.cad_solidcraft_status(**p),
    "cad.solidcraft_measure": lambda p: service.cad_solidcraft_measure(**p),
    "cad.solidcraft_to_native": lambda p: service.cad_solidcraft_to_native(**p),
    "cad.solidcraft_to_step": lambda p: service.cad_solidcraft_to_step(**p),
    "cad.export_catalog_step": lambda p: service.cad_export_catalog_step(**p),
    "cad.review_return": lambda p: service.cad_review_return(**p),
    "cad.import_return": lambda p: service.cad_import_return(**p),
}


def register(name, fn):
    METHODS[name] = fn


def error_response(rid: str | None, code: str, message: str) -> dict:
    return {"id": rid, "ok": False, "error": {"code": code, "message": message, "details": None}}


def handle(req: dict) -> dict:
    if not isinstance(req, dict) or not isinstance(req.get("id"), str):
        return error_response(None, "invalid_params", "request must be an object with a string id")
    rid, method, params = req["id"], req.get("method"), req.get("params", {})
    if not isinstance(method, str) or not method or not isinstance(params, dict):
        return error_response(rid, "invalid_params", "request needs a method name and object params")
    fn = METHODS.get(method)
    if fn is None:
        return error_response(rid, "not_found", f"unknown method {method}")
    try:
        return {"id": rid, "ok": True, "result": fn(params)}
    except PermissionError as e:
        code, msg = "forbidden", str(e)
    except KeyError as e:
        code, msg = "not_found", f"not found: {e}"
    except (ValueError, TypeError, OverflowError) as e:
        code, msg = "invalid_params", str(e)
    except Exception:
        log_event(_log, "rpc_internal_error", method=method, exc=traceback.format_exc())
        code, msg = "internal", "RailWaffle could not complete the request"
    log_event(_log, "rpc_error", method=method, code=code, message=msg)
    return error_response(rid, code, msg)


def _reject_constant(value: str):
    raise ValueError(f"invalid JSON number {value}")


def _handle_json(body: str | bytes, only_method: str | None = None) -> str:
    try:
        request = json.loads(body, parse_constant=_reject_constant)
    except (ValueError, RecursionError):
        return json.dumps(error_response(None, "invalid_params", "request is not valid JSON"))
    if only_method is not None and (not isinstance(request, dict) or request.get("method") != only_method):
        request_id = request.get("id") if isinstance(request, dict) else None
        return json.dumps(error_response(request_id if isinstance(request_id, str) else None,
                                         "invalid_params", "the upload route only accepts layout reference imports"))
    result = handle(request)
    try:
        return json.dumps(result, allow_nan=False)
    except (ValueError, TypeError, RecursionError):
        return json.dumps(error_response(result["id"], "invalid_params", "request or response has invalid JSON values"))


def serve_stdio() -> None:
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        sys.stdout.write(_handle_json(line) + "\n")
        sys.stdout.flush()


def serve_http(port: int = 8765) -> None:
    class H(BaseHTTPRequestHandler):
        def _cors(self):
            self.send_header("Access-Control-Allow-Origin", _DEV_ORIGIN)
            self.send_header("Access-Control-Allow-Headers", "content-type")
            self.send_header("Access-Control-Allow-Methods", "POST, OPTIONS")

        def _allowed(self):
            host = self.headers.get("Host", "").lower()
            origin = self.headers.get("Origin")
            port = self.server.server_port
            return host in {f"127.0.0.1:{port}", f"localhost:{port}"} and origin in (None, _DEV_ORIGIN)

        def _reply(self, status, body=None):
            self.send_response(status)
            if self._allowed():
                self._cors()
            if body is not None:
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            if body is not None:
                self.wfile.write(body)

        def _rpc_route(self):
            if self.path not in ("/rpc", _REFERENCE_UPLOAD_PATH):
                self._reply(404)
                return False
            if not self._allowed():
                body = error_response(None, "forbidden", "RPC requires a local host and an allowed origin")
                self._reply(403, json.dumps(body).encode("utf-8"))
                return False
            return True

        def do_OPTIONS(self):
            if self._rpc_route():
                self._reply(204)

        def do_POST(self):
            if not self._rpc_route():
                return
            try:
                length = int(self.headers.get("Content-Length", ""))
            except ValueError:
                length = 0
            reference_upload = self.path == _REFERENCE_UPLOAD_PATH
            limit = MAX_UPLOAD_BYTES if reference_upload else _MAX_HTTP_BYTES
            if self.headers.get_content_type() != "application/json" or not 0 < length <= limit:
                message = "expected a reference file of up to 12 MiB" if reference_upload else "expected a JSON body of up to 1 MiB"
                body = error_response(None, "invalid_params", message)
                self._reply(400, json.dumps(body).encode("utf-8"))
                return
            self.connection.settimeout(10)
            try:
                body = self.rfile.read(length)
            except TimeoutError:
                self._reply(408)
                return
            method = "layout.reference_import" if reference_upload else None
            self._reply(200, _handle_json(body, method).encode("utf-8"))

        def log_message(self, *a):
            pass

    with ThreadingHTTPServer(("127.0.0.1", port), H) as server:
        server.serve_forever()
