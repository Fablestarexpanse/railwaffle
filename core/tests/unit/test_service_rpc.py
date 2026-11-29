import json

import pytest
from railwaffle import rpc, service


@pytest.fixture(autouse=True)
def project_root(tmp_path, monkeypatch):
    monkeypatch.setenv("RW_PROJECT_ROOT", str(tmp_path))
    return tmp_path


CUSTOM = {"id": "custom", "x_mm": 256, "y_mm": 256, "z_mm": 250, "nozzle_mm": 0.4, "margin_mm": 5}


def call(method, params=None):
    return rpc.handle({"id": "1", "method": method, "params": params or {}})


def test_scale_list():
    r = call("scale.list")
    assert r["ok"] and {s["id"] for s in r["result"]} >= {"nmra-ho", "nmra-n"}


def test_generate_returns_three_statuses_and_preview():
    r = call("track.generate", {"params": {"scale_id": "nmra-ho", "kind": "straight", "length_mm": 100}, "printer": CUSTOM})
    res = r["result"]
    assert res["statuses"]["geometry"] == "valid" and res["fit"]["fits"]
    assert any(p["type"] == "box" for p in res["preview"]["primitives"])
    assert all(rl["preview_only"] for rl in res["preview"]["rails"])


def test_invalid_geometry_is_a_result_not_an_error():
    r = call("track.generate", {"params": {"scale_id": "nmra-ho", "kind": "curve", "radius_mm": 10, "angle_deg": 30}})
    assert r["ok"] and r["result"]["model"] is None
    assert r["result"]["statuses"]["geometry"] == "invalid"


def test_bad_params_are_invalid_params():
    r = call("track.generate", {"params": {"scale_id": "nope", "kind": "straight", "length_mm": 10}})
    assert not r["ok"] and r["error"]["code"] in ("invalid_params", "not_found")


def test_export_inside_root(project_root):
    r = call("track.export", {"params": {"scale_id": "nmra-ho", "kind": "straight", "length_mm": 60},
                              "formats": ["stl", "step"], "out_dir": str(project_root / "out")})
    assert r["ok"] and all(e["ok"] for e in r["result"]["exports"])


def test_export_outside_root_forbidden(tmp_path_factory):
    other = tmp_path_factory.mktemp("elsewhere")
    r = call("track.export", {"params": {"scale_id": "nmra-ho", "kind": "straight", "length_mm": 60},
                              "formats": ["stl"], "out_dir": str(other)})
    assert not r["ok"] and r["error"]["code"] == "forbidden"


def test_export_refuses_invalid_geometry(project_root):
    r = call("track.export", {"params": {"scale_id": "nmra-ho", "kind": "curve", "radius_mm": 10, "angle_deg": 30},
                              "formats": ["stl"], "out_dir": str(project_root)})
    assert not r["ok"] and r["error"]["code"] == "invalid_params"


def test_printer_list_has_database_entries_without_a_slicer(monkeypatch):
    from railwaffle.manufacturing import printers
    monkeypatch.setattr(printers, "bambu_root", lambda: None)
    ids = [p["id"] for p in call("printer.list")["result"]]
    assert "db:bambu-lab-a1-mini" in ids and "db:prusa-mk4s" in ids and ids[-1] == "custom"


def test_database_printer_drives_fit():
    r = call("track.generate", {"params": {"scale_id": "nmra-ho", "kind": "straight", "length_mm": 240},
                                "printer": {"id": "db:bambu-lab-a1-mini"}})
    assert r["result"]["fit"]["fits"] is False  # 240 × 30 does not fit 170 × 170 usable at any rotation


def test_saved_user_printer_is_listed_and_usable(project_root):
    entry = {"manufacturer": "Home", "model": "Big box", "process": "fdm", "nozzle_mm_default": 0.6,
             "bed": {"shape": "rect", "x_mm": 400, "y_mm": 400, "max_z_mm": 400}}
    saved = call("printer.save_user", {"entry": entry})["result"]
    assert (project_root / "printers.user.json").exists()
    r = call("track.generate", {"params": {"scale_id": "nmra-ho", "kind": "straight", "length_mm": 300},
                                "printer": {"id": f"user:{saved['id']}"}})
    assert r["result"]["fit"]["fits"] and r["result"]["fit"]["rotation_deg"] == 0


def test_user_printer_copy_preserves_polygon_and_refuses_name_collision():
    outline = [[-100, -80], [100, -80], [70, 90], [-75, 90]]
    entry = {"manufacturer": "My printers", "model": "Tilted bed copy", "process": "fdm",
             "nozzle_mm_default": 0.4, "margin_mm_default": 7,
             "bed": {"shape": "polygon", "polygon_mm": outline, "max_z_mm": 140}}
    copied = call("printer.save_user", {"entry": entry, "replace_existing": False})
    assert copied["ok"], copied
    printer = {"id": f"user:{copied['result']['id']}"}
    assert call("printer.list")["ok"]
    denied = call("printer.save_user", {"entry": dict(entry, margin_mm_default=15), "replace_existing": False})
    assert denied["error"]["code"] == "invalid_params"
    result = call("printer.get", {"printer": printer})["result"]
    assert result["bed"]["polygon_mm"] == outline
    assert result["margin_mm"] == 7


def test_unknown_method():
    assert call("rw.magic")["error"]["code"] == "not_found"


@pytest.mark.parametrize("request_body", [None, [], {"id": "1", "method": []},
    {"id": "1", "method": "meta.version", "params": []},
    {"id": "1", "method": "track.generate", "params": {}},
    {"id": "1", "method": "track.generate", "params": {"params": [], "overrides": []}},
    {"id": "1", "method": "meta.version", "params": {"unknown": True}},
])
def test_invalid_rpc_envelope_or_arguments(request_body):
    assert rpc.handle(request_body)["error"]["code"] == "invalid_params"


def test_invalid_format_never_writes(project_root):
    target = project_root / "out"
    result = call("track.export", {"params": {"scale_id": "nmra-ho", "kind": "straight", "length_mm": 60},
                                   "formats": ["stl", "invalid"], "out_dir": str(target)})
    assert result["error"]["code"] == "invalid_params"
    assert not target.exists()


def test_saved_printer_creates_project_root(project_root, monkeypatch):
    root = project_root / "new-project"
    monkeypatch.setenv("RW_PROJECT_ROOT", str(root))
    entry = {"manufacturer": "Home", "model": "First printer", "process": "fdm", "nozzle_mm_default": 0.4,
             "bed": {"shape": "rect", "x_mm": 150, "y_mm": 150, "max_z_mm": 150}}
    assert call("printer.save_user", {"entry": entry})["ok"]
    assert (root / "printers.user.json").is_file()


def test_invalid_requests_do_not_interrupt_stdio(monkeypatch):
    import io
    import sys

    monkeypatch.setattr(sys, "stdin", io.StringIO('{broken\n{"id":"next","method":"meta.version"}\n'))
    output = io.StringIO()
    monkeypatch.setattr(sys, "stdout", output)
    rpc.serve_stdio()
    invalid, valid = [json.loads(line) for line in output.getvalue().splitlines()]
    assert invalid["error"]["code"] == "invalid_params"
    assert valid["id"] == "next" and valid["result"]["rpc"] == "railwaffle.rpc/1"


def test_custom_printer_rejects_nonpositive_dimensions():
    response = call("printer.get", {"printer": {**CUSTOM, "z_mm": -1}})
    assert response["error"]["code"] == "invalid_params"
