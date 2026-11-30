import math
from pathlib import Path

import pytest
from build123d import Edge, Pos, Rot, import_step

from railwaffle import service
from railwaffle.cad.build import to_build123d
from railwaffle.cad.primitives import from_model
from railwaffle.manufacturing.support_free import load_flat_stl


TRACK = {"kind": "straight", "scale_id": "nmra-ho"}


def _section_top(solid, x, y):
    probe = Edge.make_line((x, y, -1), (x, y, 50))
    contacts = solid.intersect(probe)
    return max(contact.bounding_box().max.Z for contact in contacts)


@pytest.mark.parametrize("grades", [(0, 2), (2, -2)])
def test_vertical_transition_matches_the_seat_profile_in_reopened_step(tmp_path, monkeypatch, grades):
    monkeypatch.setenv("RW_PROJECT_ROOT", str(tmp_path))
    options = dict(params=TRACK, printer={"id": "db:bambu-lab-a1-mini"}, formats=["stl", "step"], out_dir=str(tmp_path),
                   station_mm=90, length_mm=60, rail_start_mm=10, start_grade_percent=grades[0],
                   end_grade_percent=grades[1], benchwork_mm=0)
    exported = service.manufacturing_vertical_transition(**options)
    folder = Path(exported["package_dir"])
    report = exported["manifest"]
    assert report["station_range_mm"] == [90, 150]
    assert report["rail_end_mm"] == pytest.approx(10 + 60 * (grades[0] + grades[1]) / 200)
    assert "30 mm of horizontal run" in (folder / "ASSEMBLY.md").read_text(encoding="utf-8")
    assert all(item["verification"]["checks"]["flat_support"] for item in report["files"])
    mesh = load_flat_stl((folder / "vertical-transition.stl").read_bytes())
    assert mesh.body_count == 1 and mesh.bounds[0][2] == pytest.approx(0)
    solid = import_step(folder / "vertical-transition.step")
    model = service.track_generate({**TRACK, "length_mm": 60})["model"]
    rail_offset = model["rail"]["height_mm"]
    seat = model["seats"]["rail_centre_offset_mm"]
    for x in model["sleepers"]["stations_mm"]:
        target = 10 + x * (grades[0] + x / 120 * (grades[1] - grades[0])) / 100
        for y in (-seat, seat):
            assert _section_top(solid, x, y) + rail_offset == pytest.approx(target, abs=0.0001)
    delta = 0.01
    near, far = report["base_end_relief_mm"]
    if grades == (2, -2):
        assert near > 0 and far > 0
    start_x, end_x = near + delta, 60 - far - 2 * delta
    for x in (start_x, end_x):
        slope = (_section_top(solid, x + delta, 0) - _section_top(solid, x, 0)) / delta
        assert slope * 100 == pytest.approx(grades[0] + (grades[1] - grades[0]) * (x + delta / 2) / 60, abs=0.003)

    neighbor = to_build123d(from_model(model))
    rail_z = model["z"]["rail_top"]
    for grade, side_x, joint_x, joint_z in ((grades[0], 60, 0, 10), (grades[1], 0, 60, report["rail_end_mm"])):
        angle = math.atan(grade / 100)
        c, s = math.cos(angle), math.sin(angle)
        origin = Pos(joint_x - (c * side_x - s * rail_z), 0, joint_z - (s * side_x + c * rail_z))
        mounted = origin * Rot(0, -math.degrees(angle), 0) * neighbor
        interference = solid.intersect(mounted)
        assert sum(part.volume for part in interference or []) == pytest.approx(0, abs=1e-7)
    assert service.manufacturing_vertical_transition(**options)["reused"]


@pytest.mark.parametrize("change, message", [
    ({"benchwork_mm": 20}, "below benchwork"),
    ({"printer": {"id": "custom", "x_mm": 20, "y_mm": 20, "z_mm": 25, "nozzle_mm": 0.4}}, "selected printer"),
    ({"params": {**TRACK, "manufacturing_mode": "fully_printed"}}, "hybrid track"),
    ({"params": {**TRACK, "irregular_ties": True, "skew_ties": True}}, "unskewed ties"),
])
def test_vertical_transition_refuses_unsupported_geometry(tmp_path, monkeypatch, change, message):
    monkeypatch.setenv("RW_PROJECT_ROOT", str(tmp_path))
    options = dict(params=TRACK, formats=["stl"], out_dir=str(tmp_path), length_mm=60, rail_start_mm=10,
                   start_grade_percent=0, end_grade_percent=2, benchwork_mm=0)
    with pytest.raises(ValueError, match=message):
        service.manufacturing_vertical_transition(**{**options, **change})
    assert not list(tmp_path.glob("rw_vertical_transition*"))
