import math
from pathlib import Path
from xml.etree import ElementTree

import pytest

from railwaffle import rpc
from railwaffle.manufacturing.support_free import load_flat_stl


def request(method, **params):
    result = rpc.handle({"id": "turnout", "method": method, "params": params})
    assert result["ok"], result
    return result["result"]


def test_turnout_uses_the_frog_gauge_line_and_mirrors_the_branch():
    left = request("turnout.generate", scale_id="nmra-ho", hand="left", frog_number=6)
    right = request("turnout.generate", scale_id="nmra-ho", hand="right", frog_number=6)
    assert left["gauge_mm"] == 16.5
    assert left["frog_angle_deg"] == pytest.approx(math.degrees(2 * math.atan(1 / 12)))
    assert left["frog_mm"][0] > left["closure_end_mm"][0]
    assert left["frog_mm"][1] == pytest.approx(8.25)
    assert right["frog_mm"] == pytest.approx((left["frog_mm"][0], -left["frog_mm"][1]))
    branch_inside = left["gauge_lines"][2]
    assert any(math.dist(point, left["frog_mm"]) < 1e-8 for point in branch_inside)
    x, y = branch_inside[-1]
    fx, fy = left["frog_mm"]
    assert (y - fy) / (x - fx) == pytest.approx(math.tan(math.radians(left["frog_angle_deg"])))
    for original, reflected in zip(left["gauge_lines"], right["gauge_lines"], strict=True):
        assert [x for x, _ in original] == pytest.approx([x for x, _ in reflected])
        assert [y for _, y in original] == pytest.approx([-y for _, y in reflected])


def test_turnout_publishes_verified_flat_parts_and_a_full_size_guide(tmp_path, monkeypatch):
    monkeypatch.setenv("RW_PROJECT_ROOT", str(tmp_path))
    options = dict(scale_id="nmra-n", hand="right", frog_number=6, formats=["stl", "step"],
                   printer={"id": "db:bambu-lab-a1-mini"}, out_dir=str(tmp_path))
    result = request("turnout.export", **options)
    manifest = result["manifest"]
    folder = Path(result["package_dir"])
    assert len(manifest["files"]) == 2
    assert all(file["verification"]["checks"]["flat_support"] for file in manifest["files"])
    assert load_flat_stl((folder / "turnout-base.stl").read_bytes()).body_count == 1
    guide = ElementTree.parse(folder / "RAIL_GUIDE.svg").getroot()
    assert guide.attrib["width"].endswith("mm")
    assert guide.attrib["height"].endswith("mm")
    assert "1:1" in (folder / "ASSEMBLY.md").read_text(encoding="utf-8")
    assert request("turnout.export", **options)["reused"]
    (folder / "RAIL_GUIDE.svg").write_bytes(b"changed")
    invalid = rpc.handle({"id": "turnout", "method": "turnout.export", "params": options})
    assert "rail guide content hash differs" in invalid["error"]["message"]


def test_turnout_refuses_invalid_input_and_a_bed_that_cannot_fit(tmp_path, monkeypatch):
    monkeypatch.setenv("RW_PROJECT_ROOT", str(tmp_path))
    options = dict(scale_id="nmra-ho", hand="left", frog_number=6)
    invalid = rpc.handle({"id": "turnout", "method": "turnout.generate", "params": {**options, "frog_number": 3}})
    assert "between 4 and 12" in invalid["error"]["message"]
    too_small = {"id": "custom", "x_mm": 70, "y_mm": 70, "z_mm": 50, "nozzle_mm": 0.4}
    export = dict(options, formats=["stl"], printer=too_small, out_dir=str(tmp_path))
    invalid = rpc.handle({"id": "turnout", "method": "turnout.export", "params": export})
    assert "does not fit" in invalid["error"]["message"]
    assert not list(tmp_path.glob("rw_turnout_base*"))


@pytest.mark.parametrize("hand, scale, width, depth", [("left", "nmra-ho", 1.18, 0.9),
                                                        ("right", "nmra-n", 0.72, 0.6)])
def test_frog_coupon_flange_channels_reopen_at_the_selected_width_and_depth(tmp_path, monkeypatch, hand, scale, width, depth):
    from build123d import Edge, import_step

    monkeypatch.setenv("RW_PROJECT_ROOT", str(tmp_path))
    result = request("turnout.frog_export", scale_id=scale, hand=hand, frog_number=6,
                     flangeway_mm=width, depth_mm=depth, formats=["stl", "step"], out_dir=str(tmp_path))
    plan = result["manifest"]["geometry"]
    assert plan["flangeway_mm"] == width and plan["depth_mm"] == depth
    folder = Path(result["package_dir"])
    mesh = load_flat_stl((folder / "frog-coupon.stl").read_bytes())
    assert mesh.body_count == 1
    solid = import_step(folder / "frog-coupon.step")
    z = mesh.bounds[1][2] - depth / 2
    angle = math.radians(plan["frog_angle_deg"])
    sign = 1 if hand == "left" else -1
    for along, normal, flange_sign in (((1, 0), (0, sign), -1),
                                      ((math.cos(angle), sign * math.sin(angle)),
                                       (-math.sin(angle), sign * math.cos(angle)), 1)):
        x, y = (8 * value for value in along)
        nx, ny = normal
        probe = Edge.make_line((x - 3 * nx, y - 3 * ny, z), (x + 3 * nx, y + 3 * ny, z))
        ends = sorted({round((v.X - x) * nx + (v.Y - y) * ny, 6)
                       for edge in solid.intersect(probe) for v in edge.vertices()})
        assert 0 in ends and flange_sign * width in ends
        channel = (x + nx * flange_sign * width / 2, y + ny * flange_sign * width / 2)
        vertical = Edge.make_line((*channel, -1), (*channel, 5))
        floor = max(v.Z for edge in solid.intersect(vertical) for v in edge.vertices())
        assert mesh.bounds[1][2] - floor == pytest.approx(depth, abs=1e-6)


@pytest.mark.parametrize("changes, message", [
    ({"flangeway_mm": 0.8}, "0.889 to 1.27"),
    ({"flangeway_mm": 1.3}, "0.889 to 1.27"),
    ({"depth_mm": 0.7}, "at least 0.7112"),
    ({"scale_id": "nem-h0"}, "Choose NMRA HO or N"),
])
def test_frog_coupon_refuses_incompatible_dimensions(tmp_path, monkeypatch, changes, message):
    monkeypatch.setenv("RW_PROJECT_ROOT", str(tmp_path))
    params = {"scale_id": "nmra-ho", "hand": "left", "frog_number": 6, "formats": ["stl"], "out_dir": str(tmp_path)}
    response = rpc.handle({"id": "frog", "method": "turnout.frog_export", "params": {**params, **changes}})
    assert not response["ok"] and message in response["error"]["message"]
    assert not list(tmp_path.glob("rw_turnout_frog_coupon*"))


@pytest.mark.parametrize("scale, hand, gauge", [("nmra-ho", "left", 16.5), ("nmra-n", "right", 9.0)])
def test_guarded_coupon_measures_check_gauge_span_and_flares(tmp_path, monkeypatch, scale, hand, gauge):
    from build123d import Edge, import_step

    monkeypatch.setenv("RW_PROJECT_ROOT", str(tmp_path))
    exported = request("turnout.frog_export", scale_id=scale, hand=hand, frog_number=6, guarded=True,
                       formats=["stl", "step"], out_dir=str(tmp_path))
    folder = Path(exported["package_dir"])
    assert load_flat_stl((folder / "frog-coupon.stl").read_bytes()).body_count == 1
    solid = import_step(folder / "frog-coupon.step")
    plan = exported["manifest"]["geometry"]
    guarded = plan["guards"]
    ref = plan["datum"]
    width = plan["flangeway_mm"]
    check = guarded["check_gauge_mm"]
    span = guarded["span_mm"]
    assert ref["check_gauge_min_mm"] < check < ref["check_gauge_max_mm"]
    assert ref["span_min_mm"] < span < ref["span_max_mm"]
    assert guarded["guard_gap_mm"] == pytest.approx(gauge - check)
    assert span == pytest.approx(check - width)
    assert guarded["mouth_mm"] >= 1.5 * ref["width_max_mm"]
    assert guarded["flare_angle_deg"] <= 10

    sign = 1 if hand == "left" else -1
    angle = math.radians(plan["frog_angle_deg"])
    height = solid.bounding_box().max.Z - plan["depth_mm"] / 2
    for heading, side in ((0, -sign), (sign * angle, sign)):
        nx, ny = -math.sin(heading), math.cos(heading)

        def faces(station):
            x, y = station * math.cos(heading), station * math.sin(heading)
            probe = Edge.make_line((x - 25 * nx, y - 25 * ny, height), (x + 25 * nx, y + 25 * ny, height))
            return {round(side * ((v.X - x) * nx + (v.Y - y) * ny), 6)
                    for edge in solid.intersect(probe) for v in edge.vertices()}

        center = faces(guarded["parallel_end_mm"] - 0.1)
        assert {0, round(check, 6), round(width, 6), gauge} <= center
        for end in (guarded["parallel_start_mm"], guarded["parallel_end_mm"]):
            direction = -1 if end < 0 else 1
            taper = guarded["flare_length_mm"] - 0.1
            opening = guarded["guard_gap_mm"] + taper * math.tan(math.radians(guarded["flare_angle_deg"]))
            assert round(gauge - opening, 6) in faces(end + direction * taper)


def test_guarded_coupon_refuses_an_n_frog_gap_with_no_feasible_check_gauge(tmp_path, monkeypatch):
    monkeypatch.setenv("RW_PROJECT_ROOT", str(tmp_path))
    params = dict(scale_id="nmra-n", hand="right", frog_number=6, guarded=True, flangeway_mm=0.7112,
                  formats=["stl"], out_dir=str(tmp_path))
    result = rpc.handle({"id": "frog", "method": "turnout.frog_export", "params": params})
    assert not result["ok"] and "check gauge and span" in result["error"]["message"]


def test_integrated_turnout_reopens_flat_with_tangent_frog_and_rail_height(tmp_path, monkeypatch):
    from build123d import Edge, import_step

    monkeypatch.setenv("RW_PROJECT_ROOT", str(tmp_path))
    opts = dict(scale_id="nmra-n", hand="right", frog_number=6, formats=["stl", "step"],
                printer={"id": "db:bambu-lab-a1-mini"}, out_dir=str(tmp_path))
    result = request("turnout.integrated_export", **opts)
    plan = result["manifest"]["geometry"]
    frog = plan["frog"]
    wings = frog["wing_flares"]
    assert plan["frog_mm"] == frog["frog_mm"]
    assert wings["mouth_mm"] >= 1.5 * frog["datum"]["width_max_mm"]
    assert plan["tangent_before_frog_mm"] >= -plan["frog_board_tangent_bounds_mm"][0]
    folder = Path(result["package_dir"])
    solid = import_step(folder / "integrated-turnout.step")
    mesh = load_flat_stl((folder / "integrated-turnout.stl").read_bytes())
    assert mesh.body_count == 1
    assert solid.bounding_box().max.Z == pytest.approx(plan["rail_top_mm"])
    assert plan["flangeway_floor_mm"] == plan["tie_top_mm"]
    assert plan["rail_top_mm"] - plan["tie_top_mm"] == pytest.approx(frog["depth_mm"])
    check = frog["guards"]["check_gauge_mm"]
    gauge = frog["guards"]["track_gauge_mm"]
    fx, fy = plan["frog_mm"]
    z = plan["rail_top_mm"] - frog["depth_mm"] / 2
    # Near the two open wing ends, the channel reaches its predicted taper.
    theta = math.radians(plan["frog_angle_deg"])
    for heading, sign in ((0, 1), (-theta, -1)):
        nx, ny = -math.sin(heading), math.cos(heading)
        s = wings["end_mm"] - 0.1
        x, y = fx + s * math.cos(heading), fy + s * math.sin(heading)
        probe = Edge.make_line((x - 22*nx, y - 22*ny, z), (x + 22*nx, y + 22*ny, z))
        edges = {round(sign * ((v.X-x)*nx + (v.Y-y)*ny), 6)
                 for part in solid.intersect(probe) for v in part.vertices()}
        expected = wings["mouth_mm"] - 0.1 * math.tan(math.radians(wings["angle_deg"]))
        assert {0, round(expected, 6)} <= edges
        assert check < gauge
    assert (folder / "RAIL_GUIDE.svg").exists()
    assert request("turnout.integrated_export", **opts)["reused"]
