import math

import pytest

from railwaffle import rpc


def call(method, **params):
    return rpc.handle({"id": "transition-test", "method": method, "params": params})


def preview(**changes):
    return call("geometry.transition", **dict(length_mm=120, start_curvature_per_mm=0, end_curvature_per_mm=1/240,
                                             gauge_mm=16.5, base_width_mm=30, rail_top_z=5,
                                             rail_profile_id="nmra-code83", sample_count=9) | changes)


def test_transition_coordinates_mirror_and_match_an_independent_integral():
    left = preview()["result"]
    right = preview(end_curvature_per_mm=-1/240)["result"]
    # Composite midpoint integration uses a different method from production quadrature.
    n = 20000
    ds = 120 / n
    headings = [0.25 * ((i + 0.5) / n) ** 2 for i in range(n)]
    expected = [ds * math.fsum(math.cos(t) for t in headings), ds * math.fsum(math.sin(t) for t in headings), 5]
    assert left["endpoints"][1]["position"] == pytest.approx(expected, abs=1e-8)
    assert right["endpoints"][1]["position"] == pytest.approx([expected[0], -expected[1], 5], abs=1e-8)
    assert left["endpoints"][1]["tangent"] == pytest.approx([math.cos(0.25), math.sin(0.25), 0])
    assert left["centerline"][4]["curvature_per_mm"] == pytest.approx(1/480)
    assert left["left_gauge_line_mm"] == pytest.approx(120 - 8.25 * 0.25)
    assert left["right_gauge_line_mm"] == pytest.approx(120 + 8.25 * 0.25)
    assert len(left["footprint"]) == 18


def test_zero_and_constant_curvature_match_the_existing_paths():
    line = preview(end_curvature_per_mm=0)["result"]
    arc = preview(start_curvature_per_mm=1/240)["result"]
    assert line["endpoints"][1]["position"] == pytest.approx([120, 0, 5])
    assert arc["endpoints"][1]["position"] == pytest.approx([240 * math.sin(0.5), 240 * (1 - math.cos(0.5)), 5])


def test_bounded_reverse_curvature_preserves_offset_lengths_and_stationing():
    transition = preview(start_curvature_per_mm=-1/240)["result"]
    assert transition["heading_change_rad"] == pytest.approx(0)
    assert transition["centerline"][4]["heading_rad"] < 0
    assert transition["centerline"][4]["curvature_per_mm"] == pytest.approx(0)
    assert transition["left_gauge_line_mm"] == transition["right_gauge_line_mm"] == 120


def test_transition_does_not_enter_track_export_without_a_solid(tmp_path):
    response = call("track.export", params={"kind": "transition", "length_mm": 120, "scale_id": "nmra-ho"},
                    out_dir=str(tmp_path / "transition"))
    assert response["error"]["code"] == "invalid_params"
    assert not (tmp_path / "transition").exists()


@pytest.mark.parametrize("changes", [
    {"length_mm": 0}, {"start_curvature_per_mm": True}, {"start_curvature_per_mm": 1},
    {"length_mm": 1200, "start_curvature_per_mm": -1/150, "end_curvature_per_mm": 1/150},
    {"sample_count": 1}, {"gauge_mm": 500}, {"rail_top_z": float("nan")},
])
def test_transition_refuses_invalid_values(changes):
    assert preview(**changes)["error"]["code"] == "invalid_params"


def test_endpoint_solver_rotates_and_translates_the_moving_frame():
    fixed = preview()["result"]["endpoints"][1]
    moving = dict(fixed, id="piece:A", position=[3, 7, 5], tangent=[1, 0, 0])
    alignment = call("geometry.solve_endpoint", fixed=fixed, moving=moving)["result"]
    angle = alignment["rotation_rad"]
    tx, ty = alignment["translation_mm"]
    assert [3 * math.cos(angle) - 7 * math.sin(angle) + tx,
            3 * math.sin(angle) + 7 * math.cos(angle) + ty] == pytest.approx(fixed["position"][:2])
    assert [math.cos(angle), math.sin(angle)] == pytest.approx([-component for component in fixed["tangent"][:2]])
    reverse = call("geometry.solve_endpoint", fixed=fixed, moving=dict(moving, id="B", curvature=-fixed["curvature"]))
    assert reverse["ok"]


@pytest.mark.parametrize("changes", [
    {"gauge_mm": 9}, {"rail_profile_id": "another-rail"}, {"curvature": 0},
    {"position": [0, 0, 6], "rail_top_z": 6}, {"tangent": [1, 0, 0.1]},
])
def test_endpoint_solver_refuses_incompatible_frames(changes):
    fixed = preview()["result"]["endpoints"][1]
    moving = dict(fixed, id="A", tangent=[-1, 0, 0]) | changes
    assert call("geometry.solve_endpoint", fixed=fixed, moving=moving)["error"]["code"] == "invalid_params"
