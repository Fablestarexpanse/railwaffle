import math
from pathlib import Path

import pytest
from build123d import Pos, Rot, Vertex, import_step
from trimesh.intersections import mesh_plane

from railwaffle import service
from railwaffle.cad.build import to_build123d
from railwaffle.cad.primitives import from_model
from railwaffle.geometry.path import Arc, offset_point
from railwaffle.manufacturing.support_free import load_flat_stl


TRACK = {"kind": "straight", "scale_id": "nmra-ho", "length_mm": 120}
CURVE = {"kind": "curve", "scale_id": "nmra-ho", "radius_mm": 228, "angle_deg": 30}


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


@pytest.mark.parametrize("sweep, start, heights", [(30, "A", (10, 13)), (-30, "B", (13, 10)), (30, "B", (10, 10))])
def test_curve_supports_reopen_flat_and_seat_the_tilted_curve(tmp_path, monkeypatch, sweep, start, heights):
    monkeypatch.setenv("RW_PROJECT_ROOT", str(tmp_path))
    params = {**CURVE, "angle_deg": sweep}
    result = service.manufacturing_grade_supports(
        params=params, out_dir=str(tmp_path), formats=["stl", "step"], start_end=start,
        start_mm=heights[0], end_mm=heights[1], bench_mm=1, count=3, run_mm=12,
        printer={"id": "db:bambu-lab-a1-mini"},
    )
    manifest = result["manifest"]
    folder = Path(result["package_dir"])
    mount = manifest["curve_mount"]
    pitch = mount["pitch_rad"]
    x, y = mount["source_origin_mm"]
    placement = (Pos(0, 0, mount["base_start_height_mm"]) * Rot(0, -math.degrees(pitch), 0)
                 * Rot(0, 0, -math.degrees(mount["source_chord_heading_rad"])) * Pos(-x, -y, 0))
    model = service.track_generate(params)["model"]
    tilted_track = placement * to_build123d(from_model(model))
    arc = Arc(params["radius_mm"], math.radians(sweep))
    ends = (arc.pose_at(0), arc.pose_at(arc.length))
    if start == "B":
        ends = ends[::-1]
    for pose, height in zip(ends, heights):
        rail_center = placement * Vertex(pose.x, pose.y, model["z"]["rail_top"])
        assert rail_center.Z + 1 == pytest.approx(height)

    delta = (model["gauge_mm"] + model["rail"]["head_width_mm"]) / 2
    rail_heights = [(placement * Vertex(*offset_point(ends[0], offset), model["z"]["rail_top"])).Z
                    for offset in (-delta, delta)]
    assert mount["max_crosslevel_mm"] == pytest.approx(abs(rail_heights[0] - rail_heights[1]))
    direction = 1 if start == "A" else -1
    grades = []
    for station in (0, arc.length / 2, arc.length):
        before = placement * Vertex(*arc.pose_at(station - 0.001)[:2], 0)
        after = placement * Vertex(*arc.pose_at(station + 0.001)[:2], 0)
        grades.append(direction * 100 * (after.Z - before.Z) / math.hypot(after.X - before.X, after.Y - before.Y))
    assert (grades[0], grades[-1]) == pytest.approx([mount["endpoint_grade_percent"]] * 2)
    assert (min(grades), max(grades)) == pytest.approx(mount["grade_range_percent"])
    assert all(file["verification"]["checks"]["flat_support"] for file in manifest["files"])
    assert len(manifest["plates"]) == 3 and len(manifest["files"]) == 6
    for part in manifest["parts"]:
        mesh = load_flat_stl((folder / f"{part['id']}.stl").read_bytes())
        assert mesh.body_count == 1
        assert mesh_plane(mesh, [1, 0, 0], [0, 0, 0])[:, :, 2].max() == pytest.approx(part["center_height_mm"], abs=1e-5)
        station = part["station_mm"] if start == "A" else arc.length - part["station_mm"]
        pose = arc.pose_at(station)
        seat = placement * Vertex(pose.x, pose.y, 0)
        assert part["center_xy_mm"] == pytest.approx((seat.X, seat.Y))
        assert part["center_height_mm"] == pytest.approx(seat.Z)
        solid = import_step(folder / f"{part['id']}.step")
        overlap = tilted_track.intersect(Pos(*part["center_xy_mm"], 0) * solid)
        assert sum(shape.volume for shape in overlap or []) == pytest.approx(0, abs=1e-8)


@pytest.mark.parametrize("change, message", [
    ({"bench_mm": 20}, "below benchwork"),
    ({"count": 2, "run_mm": 65}, "Supports overlap"),
    ({"printer": {"id": "custom", "x_mm": 15, "y_mm": 15, "z_mm": 10, "nozzle_mm": 0.4}}, "selected printer"),
    ({"count": True}, "between 2 and 32"),
    ({"params": {"kind": "transition", "scale_id": "nmra-ho", "length_mm": 50,
                 "start_curvature_per_mm": 0, "end_curvature_per_mm": 1 / 457.2}}, "straight track piece"),
    ({"params": CURVE, "end_mm": 140}, "end-to-end chord"),
    ({"params": CURVE, "bench_mm": 6}, "below benchwork"),
    ({"params": CURVE, "run_mm": 65}, "Supports overlap"),
])
def test_grade_support_export_refuses_impossible_placement(tmp_path, monkeypatch, change, message):
    monkeypatch.setenv("RW_PROJECT_ROOT", str(tmp_path))
    options = {"params": TRACK, "out_dir": str(tmp_path), "formats": ["stl"], "start_end": "A",
               "start_mm": 10, "end_mm": 12.4, "bench_mm": 0, "count": 2, "run_mm": 12}
    with pytest.raises(ValueError, match=message):
        service.manufacturing_grade_supports(**{**options, **change})
    assert not list(tmp_path.glob("rw_grade_supports*"))
