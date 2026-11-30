import math
from pathlib import Path

import pytest
from build123d import Edge, import_step

from railwaffle import service
from railwaffle.geometry.connection import solve_endpoint, solve_spatial_endpoint


CURVE = {"kind": "curve", "scale_id": "nmra-ho", "radius_mm": 457.2, "angle_deg": 15}
EASEMENT = {"kind": "transition", "scale_id": "nmra-ho", "length_mm": 120,
            "start_curvature_per_mm": 0, "end_curvature_per_mm": 1 / 457.2}


@pytest.mark.parametrize("sign", [-1, 1])
def test_circular_cant_keeps_flat_floor_and_rolls_the_rail_seats(tmp_path, monkeypatch, sign):
    monkeypatch.setenv("RW_PROJECT_ROOT", str(tmp_path))
    params = {**CURVE, "angle_deg": 15 * sign, "cant_mm": 0.75}
    generated = service.track_generate(params)
    model = generated["model"]
    first, last = model["endpoints"]
    assert solve_endpoint(last, first)
    assert solve_spatial_endpoint(last, first)
    flat = service.track_generate({**params, "cant_mm": 0})["model"]
    uncanted = service.track_generate({**CURVE, "angle_deg": 15 * sign})["model"]
    assert flat == uncanted
    with pytest.raises(ValueError, match="cant is discontinuous"):
        solve_endpoint(flat["endpoints"][1], first)

    exported = service.track_export(params, ["stl", "step"], str(tmp_path))
    stl, step = exported["exports"]
    assert all(report["ok"] and report["checks"]["flat_support"] for report in (stl, step))
    shape = import_step(Path(step["path"]))
    assert shape.is_valid and len(shape.solids()) == 1
    assert shape.bounding_box().min.Z == pytest.approx(0)

    middle = len(model["sleepers"]["poses"]) // 2
    x, y, heading = model["sleepers"]["poses"][middle]
    rc = model["seats"]["rail_centre_offset_mm"]
    h = model["rail"]["height_mm"]
    roll = math.asin(-sign * 0.75 / (2 * rc))
    centers = []
    for d in (-rc, rc):
        across = d * math.cos(roll) + h * math.sin(roll)
        sx, sy = x - across * math.sin(heading), y + across * math.cos(heading)
        probe = Edge.make_line((sx, sy, -1), (sx, sy, 15))
        points = shape.intersect(probe)
        centers.append(max(vertex.Z for intersection in points for vertex in intersection.vertices()))
    assert centers[1] - centers[0] == pytest.approx(-sign * 0.75, abs=1e-6)
    rails = generated["preview"]["rails"]
    assert rails[0]["points"][0][2] - rails[1]["points"][0][2] == pytest.approx(-sign * 0.75)


def test_cant_refuses_thin_bases_and_paths_that_would_drop_the_bank(tmp_path, monkeypatch):
    monkeypatch.setenv("RW_PROJECT_ROOT", str(tmp_path))
    params = {**CURVE, "cant_mm": 0.75}
    invalid = service.track_generate({**params, "base_thickness_mm": 0.1})
    assert invalid["model"] is None
    assert "below the bed" in invalid["findings"][0]["what"]
    invalid = service.track_generate({"kind": "straight", "scale_id": "nmra-ho", "length_mm": 100, "cant_mm": 0.75})
    assert invalid["model"] is None
    assert "circular curve" in invalid["findings"][0]["what"]
    plan = service.manufacturing_plan(params, {"id": "db:bambu-lab-a1-mini"}, {})
    assert plan["plan_id"] is None
    assert any("whole-track export" in finding["why"] for finding in plan["findings"])
    with pytest.raises(ValueError, match="to zero before exporting grade supports"):
        service.manufacturing_grade_supports(params, str(tmp_path), ["stl"], "A", 12, 14, 0, 2, 12)


def test_cant_easement_seats_follow_crosslevel_and_match_both_joints(tmp_path, monkeypatch):
    from build123d import Pos, Rot

    monkeypatch.setenv("RW_PROJECT_ROOT", str(tmp_path))
    params = {**EASEMENT, "end_crosslevel_mm": -0.75}
    level = {"kind": "straight", "scale_id": "nmra-ho", "length_mm": 100}
    banked = {**CURVE, "cant_mm": 0.75}
    plain = service.track_generate(EASEMENT)["model"]
    assert service.track_generate({**EASEMENT, "start_crosslevel_mm": 0, "end_crosslevel_mm": 0})["model"] == plain
    generated = service.track_generate(params)
    model = generated["model"]
    first, last = model["endpoints"]
    for neighbor, endpoint, at_start in ((level, first, True), (banked, last, False)):
        frames = service.track_generate(neighbor)["model"]["endpoints"]
        matching_end = frames[1 if at_start else 0]
        assert solve_spatial_endpoint(endpoint, matching_end)

    def export_solid(source):
        exports = service.track_export(source, ["step", "stl"], str(tmp_path))["exports"]
        assert all(report["ok"] and report["checks"].get("flat_support", not source.get("end_crosslevel_mm"))
                   for report in exports), exports
        return import_step(Path(exports[0]["path"]))

    solid = export_solid(params)
    for neighbor, frame, end_index in ((level, first, 1), (banked, last, 0)):
        neighbor_frame = service.track_generate(neighbor)["model"]["endpoints"][end_index]
        transform = solve_endpoint(frame, neighbor_frame)
        installed = (Pos(*transform["translation_mm"], 0) * Rot(0, 0, math.degrees(transform["rotation_rad"]))
                     * export_solid(neighbor))
        assert sum(shape.volume for shape in solid.intersect(installed) or []) == pytest.approx(0, abs=1e-8)

    rc = model["seats"]["rail_centre_offset_mm"]
    h = model["rail"]["height_mm"]
    poses, stations = model["sleepers"]["poses"], model["sleepers"]["stations_mm"]
    for i in (0, len(poses) // 3, len(poses) - 1):
        x, y, heading = poses[i]
        u = stations[i] / EASEMENT["length_mm"]
        delta = -0.75 * u * u * (3 - 2 * u)
        roll = math.asin(delta / (2 * rc))
        seat_heights = []
        for d in (-rc, rc):
            across = d * math.cos(roll) + h * math.sin(roll)
            sx, sy = x - across * math.sin(heading), y + across * math.cos(heading)
            points = solid.intersect(Edge.make_line((sx, sy, -1), (sx, sy, 15)))
            seat_heights.append(max(vertex.Z for hit in points for vertex in hit.vertices()))
        assert seat_heights[1] - seat_heights[0] == pytest.approx(delta, abs=1e-6)
