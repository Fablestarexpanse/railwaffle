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
