import math

import pytest
from railwaffle.cad import build
from railwaffle.cad.primitives import AnnularSector, Box, from_model
from railwaffle.data.registry import Registry
from railwaffle.export.files import export_step, export_stl
from railwaffle.generators.track import generate


@pytest.fixture(scope="module")
def reg():
    return Registry.load()


def test_primitives_counts(reg):
    m = generate(reg, {"scale_id": "nmra-ho", "kind": "straight", "length_mm": 100})
    prims = from_model(m)
    roles = [p.role for p in prims]
    assert roles.count("base") == 1 and roles.count("sleeper") == 16 and roles.count("shoulder") == 64


def test_curve_base_is_sector(reg):
    m = generate(reg, {"scale_id": "nmra-ho", "kind": "curve", "radius_mm": 400, "angle_deg": -30})
    base = from_model(m)[0]
    assert isinstance(base, AnnularSector)
    assert (base.cx, base.cy) == pytest.approx((0, -400))
    assert base.start == pytest.approx(math.pi / 2) and base.sweep == pytest.approx(math.radians(-30))


@pytest.mark.parametrize("raw", [
    {"scale_id": "nmra-ho", "kind": "straight", "length_mm": 100},
    {"scale_id": "nmra-n", "kind": "curve", "radius_mm": 315, "angle_deg": 30},
    {"scale_id": "nmra-ho", "kind": "curve", "radius_mm": 400, "angle_deg": -30},
])
def test_stl_and_step_reopen(reg, raw, tmp_path):
    m = generate(reg, raw)
    prims = from_model(m)
    stl = export_stl(prims, m["printed_bbox"], tmp_path / "t.stl")
    assert stl["ok"], stl["errors"]
    assert stl["checks"]["watertight"] is True
    step = export_step(prims, m["printed_bbox"], tmp_path / "t.step")
    assert step["ok"], step["errors"]
    assert step["checks"]["solids"] == 1


def test_bad_bbox_fails_and_removes_file(reg, tmp_path):
    m = generate(reg, {"scale_id": "nmra-ho", "kind": "straight", "length_mm": 100})
    wrong = {**m["printed_bbox"], "size": [101, 30, 3.8]}
    res = export_stl(from_model(m), wrong, tmp_path / "bad.stl")
    assert res["ok"] is False and not (tmp_path / "bad.stl").exists()
    assert any("bbox" in e for e in res["errors"])


def test_backends_agree_on_volume(reg):
    m = generate(reg, {"scale_id": "nmra-ho", "kind": "curve", "radius_mm": 457.2, "angle_deg": 45})
    prims = from_model(m)
    v_b = build.to_build123d(prims).volume
    v_m = build.to_manifold(prims).volume()
    assert v_m == pytest.approx(v_b, rel=5e-3)


def test_step_bad_bbox_fails_and_removes_file(reg, tmp_path):
    m = generate(reg, {"scale_id": "nmra-ho", "kind": "straight", "length_mm": 100})
    wrong = {**m["printed_bbox"], "size": [101, 30, 3.8]}
    res = export_step(from_model(m), wrong, tmp_path / "bad.step")
    assert res["ok"] is False and not (tmp_path / "bad.step").exists()
    assert any("bbox" in e for e in res["errors"])


def test_translated_solid_fails_bbox(reg, tmp_path):
    m = generate(reg, {"scale_id": "nmra-ho", "kind": "straight", "length_mm": 100})
    bb = m["printed_bbox"]
    shifted = {"min": [v + 5 for v in bb["min"]], "max": [v + 5 for v in bb["max"]], "size": bb["size"]}
    res = export_stl(from_model(m), shifted, tmp_path / "shift.stl")
    assert res["ok"] is False and not (tmp_path / "shift.stl").exists()
    assert any("bbox min" in e for e in res["errors"])
