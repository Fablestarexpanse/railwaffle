from pathlib import Path

import numpy as np
import pytest
from trimesh.intersections import mesh_plane

from railwaffle import service
from railwaffle.manufacturing.support_free import load_flat_stl

TRACK = {"kind": "curve", "scale_id": "nmra-ho", "radius_mm": 457.2, "angle_deg": 12,
         "irregular_ties": True, "skew_ties": True, "tie_seed": 7}


def test_tie_jig_exports_one_flat_tray_with_pockets_at_generated_ties(tmp_path, monkeypatch):
    monkeypatch.setenv("RW_PROJECT_ROOT", str(tmp_path))
    sleepers = service.track_generate(TRACK)["model"]["sleepers"]
    length, width, thickness = 28.4, 2.2, 1.7
    result = service.track_export(TRACK, ["stl", "step"], str(tmp_path), tie_jig_clearance_mm=0.3,
                                  tie_jig_stock_mm=[length, width, thickness])
    stl, step = result["exports"]
    assert all(report["ok"] and report["checks"]["flat_support"] for report in (stl, step)), result
    assert Path(stl["path"]).name.startswith("rw_tie_jig_")
    mesh = load_flat_stl(Path(stl["path"]).read_bytes())
    assert mesh.body_count == 1
    assert mesh.bounds[1, 2] == pytest.approx(1.2 + thickness / 2)
    edges = mesh_plane(mesh, [0, 0, 1], [0, 0, 1.2 + thickness / 4])[:, :, :2]
    half_size = np.array([width, length]) / 2 + 0.3
    for (x, y, heading), skew in zip(sleepers["poses"], sleepers["skew_rad"], strict=True):
        c, s = np.cos(heading + skew), np.sin(heading + skew)
        local = (edges - [x, y]) @ np.array([[c, -s], [s, c]])
        pocket = local[(np.abs(local) <= half_size + 0.001).all(axis=(1, 2))]
        perimeter = np.linalg.norm(pocket[:, 1] - pocket[:, 0], axis=1).sum()
        assert perimeter == pytest.approx(4 * half_size.sum(), abs=0.001)
        np.testing.assert_allclose(np.ptp(pocket.reshape(-1, 2), axis=0), 2 * half_size, atol=0.001)


def test_tie_jig_refuses_overlapping_pockets_and_undersized_bed(tmp_path, monkeypatch):
    monkeypatch.setenv("RW_PROJECT_ROOT", str(tmp_path))
    straight = {"kind": "straight", "scale_id": "nmra-ho", "length_mm": 80}
    with pytest.raises(ValueError, match="pockets overlap"):
        service.track_export(straight, ["stl"], str(tmp_path), tie_jig_clearance_mm=2.5)
    printer = {"id": "custom", "x_mm": 25, "y_mm": 25, "z_mm": 25, "nozzle_mm": 0.4}
    with pytest.raises(ValueError, match="does not fit"):
        service.track_export(straight, ["stl"], str(tmp_path), printer, tie_jig_clearance_mm=0.3)
    with pytest.raises(ValueError, match="must be positive"):
        service.track_export(straight, ["stl"], str(tmp_path), tie_jig_clearance_mm=0.3,
                             tie_jig_stock_mm=[28.4, 2.2, 0])
    assert not list(tmp_path.glob("*.stl"))


def test_jig_wall_check_uses_printer_and_can_be_adjusted_or_disabled(tmp_path, monkeypatch):
    monkeypatch.setenv("RW_PROJECT_ROOT", str(tmp_path))
    printer = {"id": "custom", "x_mm": 180, "y_mm": 180, "z_mm": 180, "nozzle_mm": 0.6}
    args = {"params": {"kind": "straight", "scale_id": "nmra-ho", "length_mm": 30},
            "formats": ["stl"], "out_dir": str(tmp_path), "printer": printer,
            "tie_jig_clearance_mm": 0.3, "tie_jig_stock_mm": [28.4, 5.8, 1.7]}
    with pytest.raises(ValueError, match="thinner than 0.6 mm"):
        service.track_export(**args)
    assert not list(tmp_path.glob("*.stl"))
    for minimum in (0.1, 0):
        result = service.track_export(**args, tie_jig_options={"minimum_wall_mm": minimum})
        assert result["exports"][0]["ok"], result


@pytest.mark.parametrize("track", [
    {"kind": "straight", "length_mm": 40},
    {"kind": "curve", "angle_deg": 12, "radius_mm": 457.2},
    {**TRACK, "angle_deg": -8},
    {"kind": "transition", "length_mm": 50, "start_curvature_per_mm": 0, "end_curvature_per_mm": 1 / 457.2},
])
def test_release_ports_and_full_centerline_export_flat_with_adjusted_floor_and_pocket_depth(tmp_path, monkeypatch, track):
    monkeypatch.setenv("RW_PROJECT_ROOT", str(tmp_path))
    params = {"scale_id": "nmra-ho", **track}
    args = {"params": params, "formats": ["stl", "step"], "out_dir": str(tmp_path), "tie_jig_clearance_mm": 0.3,
            "tie_jig_stock_mm": [28.4, 2.2, 1.7]}
    base = {"floor_mm": 1.4, "pocket_depth_mm": 0.65}
    plain = service.track_export(**args, tie_jig_options=base)["exports"]
    features = service.track_export(**args, tie_jig_options={**base, "port_diameter_mm": 1.2,
                                                            "mark_width_mm": 1.1, "mark_depth_mm": 0.35})["exports"]
    assert all(r["ok"] and r["checks"]["flat_support"] for r in [*plain, *features]), (plain, features)
    assert plain[0]["path"] != features[0]["path"]
    tray = load_flat_stl(Path(plain[0]["path"]).read_bytes())
    jig = load_flat_stl(Path(features[0]["path"]).read_bytes())
    assert tray.body_count == jig.body_count == 1
    assert jig.bounds[1, 2] == pytest.approx(2.05)
    assert len(mesh_plane(tray, [0, 0, 1], [0, 0, 0.7])) == 8
    ends = mesh_plane(jig, [0, 0, 1], [0, 0, 0.7]).reshape(-1, 3)[:, :2]
    for x, y, _ in service.track_generate(params)["model"]["sleepers"]["poses"]:
        nearby = np.linalg.norm(ends - [x, y], axis=1)
        radii = nearby[nearby < 0.8]
        assert len(radii) > 8
        np.testing.assert_allclose(radii, 0.6, atol=0.015)
    groove = jig.triangles[np.isclose(jig.triangles[:, :, 2], 1.7, atol=1e-4).all(axis=1)]
    assert np.ptp(groove[:, :, 0]) >= 0.95 * jig.extents[0]
    pocket_groove = jig.triangles[np.isclose(jig.triangles[:, :, 2], 1.05, atol=1e-4).all(axis=1)]
    assert np.ptp(pocket_groove[:, :, 0]) >= 0.7 * jig.extents[0]
    assert tray.volume > jig.volume


def test_full_centerline_exports_on_a_wrapping_arc(tmp_path, monkeypatch):
    monkeypatch.setenv("RW_PROJECT_ROOT", str(tmp_path))
    params = {"scale_id": "nmra-ho", "kind": "curve", "radius_mm": 45, "angle_deg": 270}
    result = service.track_export(params, ["stl"], str(tmp_path), tie_jig_clearance_mm=0.3,
                                  tie_jig_stock_mm=[28.4, 2.2, 1.7], tie_jig_options={"mark_width_mm": 0.8})
    report = result["exports"][0]
    assert report["ok"] and report["checks"]["flat_support"], report
