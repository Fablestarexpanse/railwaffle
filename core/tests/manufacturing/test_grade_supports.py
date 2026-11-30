import math
from pathlib import Path

import pytest
from build123d import Pos, Rot, import_step
from trimesh.intersections import mesh_plane

from railwaffle import service
from railwaffle.cad.build import to_build123d
from railwaffle.cad.primitives import from_model
from railwaffle.manufacturing.support_free import load_flat_stl


TRACK = {"kind": "straight", "scale_id": "nmra-ho", "length_mm": 120}


def test_grade_support_bundle_reopens_flat_and_seats_the_straight(tmp_path, monkeypatch):
    monkeypatch.setenv("RW_PROJECT_ROOT", str(tmp_path))
    options = {"params": TRACK, "printer": {"id": "db:bambu-lab-a1-mini"}, "out_dir": str(tmp_path),
               "formats": ["stl", "step"], "start_end": "B", "start_mm": 12.4, "end_mm": 10,
               "bench_mm": 0, "count": 2, "run_mm": 12}
    exported = service.manufacturing_grade_supports(**options)
    verified = exported["manifest"]
    folder = Path(exported["package_dir"])
    assert verified["kind"] == "grade_supports" and len(verified["files"]) == 4
    assert len(verified["plates"]) == 2 and (folder / "ASSEMBLY.md").exists()
    assert all(file["verification"]["checks"]["flat_support"] for file in verified["files"])

    angle = math.asin(-2.4 / 120)
    model = service.track_generate(TRACK)["model"]
    rail_height = model["z"]["rail_top"] * math.cos(angle)
    base_a = 12.4 - rail_height
    tilted_track = Pos(0, 0, base_a) * Rot(0, -math.degrees(angle), 0) * to_build123d(from_model(model))
    assert verified["horizontal_run_mm"] == pytest.approx(120 * math.cos(angle))
    for part in verified["parts"]:
        mesh = load_flat_stl((folder / f"{part['id']}.stl").read_bytes())
        assert mesh.body_count == 1
        x = part["center_from_start_mm"] - 6
        for edge in (0.1, 11.9):
            actual = mesh_plane(mesh, [1, 0, 0], [edge, 0, 0])[:, :, 2].max()
            assert actual + rail_height == pytest.approx(12.4 + (x + edge) * math.tan(angle), abs=1e-5)
        solid = import_step(folder / f"{part['id']}.step")
        overlap = tilted_track.intersect(Pos(x, 0, 0) * solid)
        assert sum(shape.volume for shape in overlap or []) == pytest.approx(0, abs=1e-8)
    assert service.manufacturing_grade_supports(**options)["reused"]


@pytest.mark.parametrize("change, message", [
    ({"bench_mm": 20}, "below benchwork"),
    ({"count": 2, "run_mm": 65}, "Supports overlap"),
    ({"printer": {"id": "custom", "x_mm": 15, "y_mm": 15, "z_mm": 10, "nozzle_mm": 0.4}}, "selected printer"),
    ({"count": True}, "between 2 and 32"),
    ({"params": {"kind": "curve", "scale_id": "nmra-ho", "radius_mm": 457.2, "angle_deg": 20}}, "straight track piece"),
])
def test_grade_support_export_refuses_impossible_placement(tmp_path, monkeypatch, change, message):
    monkeypatch.setenv("RW_PROJECT_ROOT", str(tmp_path))
    options = {"params": TRACK, "out_dir": str(tmp_path), "formats": ["stl"], "start_end": "A",
               "start_mm": 10, "end_mm": 12.4, "bench_mm": 0, "count": 2, "run_mm": 12}
    with pytest.raises(ValueError, match=message):
        service.manufacturing_grade_supports(**{**options, **change})
    assert not list(tmp_path.glob("rw_grade_supports*"))
