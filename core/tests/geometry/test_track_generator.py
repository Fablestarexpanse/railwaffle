import math

import pytest
from railwaffle.data.registry import Registry
from railwaffle.generators.track import GeometryInvalid, generate


@pytest.fixture(scope="module")
def reg():
    return Registry.load()


def test_straight_ho_100(reg):
    m = generate(reg, {"scale_id": "nmra-ho", "kind": "straight", "length_mm": 100})
    assert m["sleepers"]["count"] == 16
    st = m["sleepers"]["stations_mm"]
    assert st[0] == pytest.approx(1.25) and st[-1] == pytest.approx(98.75)
    assert m["rails"]["left_gauge_line_mm"] == m["rails"]["right_gauge_line_mm"] == 100
    assert m["endpoints"][1]["position"][:2] == pytest.approx([100, 0])
    assert m["endpoints"][0]["tangent"] == pytest.approx([-1, 0, 0])
    assert m["printed_bbox"]["size"] == pytest.approx([100, 30, 3.8], abs=1e-6)
    assert m["gauge_mm"] == 16.5
    assert "sleeper_length_mm" in m["params"]["experimental_fields"]


def test_curve_ho_457_90_left(reg):
    m = generate(reg, {"scale_id": "nmra-ho", "kind": "curve", "radius_mm": 457.2, "angle_deg": 90})
    assert m["rails"]["inner_gauge_line_mm"] == pytest.approx(705.2090, abs=1e-3)
    assert m["rails"]["outer_gauge_line_mm"] == pytest.approx(731.1272, abs=1e-3)
    e1 = m["endpoints"][1]
    assert e1["position"][:2] == pytest.approx([457.2, 457.2], abs=1e-6)
    assert e1["tangent"] == pytest.approx([0, 1, 0], abs=1e-9)
    assert e1["curvature"] == pytest.approx(1 / 457.2)
    st = m["sleepers"]["stations_mm"]
    assert all(b - a == pytest.approx(6.5) for a, b in zip(st, st[1:]))


def test_right_curve_left_rail_is_outer(reg):
    m = generate(reg, {"scale_id": "nmra-ho", "kind": "curve", "radius_mm": 400, "angle_deg": -30})
    assert m["rails"]["left_gauge_line_mm"] == m["rails"]["outer_gauge_line_mm"]
    assert m["endpoints"][1]["position"][1] < 0


def test_radius_too_tight_is_invalid_geometry(reg):
    with pytest.raises(GeometryInvalid) as e:
        generate(reg, {"scale_id": "nmra-ho", "kind": "curve", "radius_mm": 15, "angle_deg": 45})
    assert e.value.rule_id == "GEO-001"


def test_full_circle_is_self_intersection(reg):
    with pytest.raises(GeometryInvalid) as e:
        generate(reg, {"scale_id": "nmra-ho", "kind": "curve", "radius_mm": 400, "angle_deg": 360})
    assert e.value.rule_id == "GEO-003"


def test_too_short_for_one_sleeper(reg):
    with pytest.raises(GeometryInvalid) as e:
        generate(reg, {"scale_id": "nmra-ho", "kind": "straight", "length_mm": 2})
    assert e.value.rule_id == "GEO-002"


def test_seats_overhanging_sleeper_end_is_invalid(reg):
    with pytest.raises(GeometryInvalid) as e:
        generate(reg, {"scale_id": "nmra-ho", "kind": "straight", "length_mm": 50, "sleeper_length_mm": 18})
    assert e.value.rule_id == "GEO-005"


def test_custom_scale_requires_explicit_dimensions(reg):
    with pytest.raises(ValueError, match="custom scale needs"):
        generate(reg, {"scale_id": "custom", "kind": "straight", "length_mm": 100,
                       "custom_scale": {"label": "Sn3.5", "ratio": 64, "model_gauge_mm": 16.5}})


def test_custom_scale_and_custom_rail(reg):
    raw = {"scale_id": "custom", "kind": "straight", "length_mm": 60,
           "custom_scale": {"label": "Test 1:50", "ratio": 50, "model_gauge_mm": 28.7},
           "rail_profile_id": "custom", "custom_rail": {"height_mm": 2.5, "head_width_mm": 1.2, "foot_width_mm": 2.4},
           "sleeper_length_mm": 50, "sleeper_width_mm": 4, "sleeper_thickness_mm": 3, "sleeper_spacing_mm": 10,
           "base_thickness_mm": 1.5, "base_width_mm": 40, "seat_clearance_mm": 0.1,
           "shoulder_height_mm": 0.8, "shoulder_width_mm": 1.0}
    m = generate(reg, raw)
    assert m["gauge_mm"] == 28.7 and m["rail"]["kind"] == "user_measured"
    assert m["params"]["experimental_fields"] == []


def test_deterministic(reg):
    raw = {"scale_id": "nmra-n", "kind": "curve", "radius_mm": 315, "angle_deg": 45}
    assert generate(reg, raw) == generate(reg, raw)
    assert generate(reg, raw)["param_hash"] != generate(reg, {**raw, "angle_deg": 30})["param_hash"]


@pytest.mark.parametrize("angle", [19.9, -19.9, 16.72, -16.72])
def test_curve_sleeper_corners_stay_behind_end_faces(reg, angle):
    # HO R120 with 30 mm sleepers: at these sweeps the widened end allowance (w_end) drops one sleeper
    # (e.g. 7 -> 6 at 19.9 deg); with plain w the outermost sleeper's inner corner crosses a joint face
    # by about 0.08-0.15 mm (checked by calculation).
    m = generate(reg, {"scale_id": "nmra-ho", "kind": "curve", "radius_mm": 120, "angle_deg": angle})
    length, width = m["sleepers"]["size_mm"][:2]
    end = m["endpoints"][1]
    ex, ey = end["position"][:2]
    eh = math.atan2(end["tangent"][1], end["tangent"][0])
    for x, y, h in (m["sleepers"]["poses"][0], m["sleepers"]["poses"][-1]):
        for da in (-1, 1):
            for dl in (-1, 1):
                cx = x + da * width / 2 * math.cos(h) - dl * length / 2 * math.sin(h)
                cy = y + da * width / 2 * math.sin(h) + dl * length / 2 * math.cos(h)
                assert cx >= -1e-9  # start face is the plane x = 0
                assert (cx - ex) * math.cos(eh) + (cy - ey) * math.sin(eh) <= 1e-9  # end face


def test_null_dimension_keeps_experimental_provenance(reg):
    m = generate(reg, {"scale_id": "nmra-ho", "kind": "straight", "length_mm": 100,
                       "sleeper_length_mm": None, "rail_profile_id": None})
    assert "sleeper_length_mm" in m["params"]["experimental_fields"]
    assert "rail_profile_id" in m["params"]["experimental_fields"]
    assert m["params"]["sleeper_length_mm"] == 30.0


@pytest.mark.parametrize("key,val", [("sleeper_spacing_mm", 0), ("sleeper_width_mm", -1), ("sleeper_length_mm", 0),
                                     ("sleeper_thickness_mm", 0), ("base_thickness_mm", -0.1), ("base_width_mm", 0),
                                     ("shoulder_width_mm", 0), ("shoulder_height_mm", -1), ("seat_clearance_mm", -0.01)])
def test_non_positive_dimensions_refuse(reg, key, val):
    with pytest.raises(GeometryInvalid) as e:
        generate(reg, {"scale_id": "nmra-ho", "kind": "straight", "length_mm": 100, key: val})
    assert e.value.rule_id == "GEO-004" and key in e.value.what


def test_zero_seat_clearance_is_allowed(reg):
    generate(reg, {"scale_id": "nmra-ho", "kind": "straight", "length_mm": 100, "seat_clearance_mm": 0})


def test_unknown_ids_raise_value_error(reg):
    with pytest.raises(ValueError, match="unknown scale"):
        generate(reg, {"scale_id": "nope", "kind": "straight", "length_mm": 100})
    with pytest.raises(ValueError, match="unknown rail profile"):
        generate(reg, {"scale_id": "nmra-ho", "kind": "straight", "length_mm": 100, "rail_profile_id": "nope"})


def test_seats_straddle_rail_foot(reg):
    m = generate(reg, {"scale_id": "nmra-ho", "kind": "straight", "length_mm": 50})
    s = m["seats"]
    rail_c = 16.5 / 2 + 0.040 * 25.4 / 2
    assert s["rail_centre_offset_mm"] == pytest.approx(rail_c)
    assert s["shoulder_inner_gap_mm"] == pytest.approx(0.080 * 25.4 + 2 * 0.10)


def test_default_rail_comes_from_scale_defaults(reg):
    m = generate(reg, {"scale_id": "nmra-ho", "kind": "straight", "length_mm": 100})
    assert m["rail"]["id"] == "nmra-rp15.1-code83"
    assert "rail_profile_id" in m["params"]["experimental_fields"]
    assert "rail_profile" not in m["params"]
    assert m["params"]["rail_profile_id"] == "nmra-rp15.1-code83"
    explicit = generate(reg, {"scale_id": "nmra-ho", "kind": "straight", "length_mm": 100,
                              "rail_profile_id": "nmra-rp15.1-code83"})
    assert "rail_profile_id" not in explicit["params"]["experimental_fields"]


def test_curve_printed_bbox_is_the_solid_extent(reg):
    # HO R400, -30 deg: the printed solid reaches x = (R + base_width/2) * sin(30) at the base end
    # corner, and starts at the joint face x = 0. The footprint envelope would say 207.5 here.
    from railwaffle.cad import build
    from railwaffle.cad.primitives import from_model
    m = generate(reg, {"scale_id": "nmra-ho", "kind": "curve", "radius_mm": 400, "angle_deg": -30})
    bb = m["printed_bbox"]
    assert bb["min"][0] == pytest.approx(0, abs=1e-9)
    assert bb["max"][0] == pytest.approx((400 + m["params"]["base_width_mm"] / 2) * math.sin(math.radians(30)), abs=1e-9)
    b = build.to_build123d(from_model(m)).bounding_box()
    got = [b.min.X, b.min.Y, b.min.Z, b.max.X, b.max.Y, b.max.Z]
    want = bb["min"] + bb["max"]
    assert got == pytest.approx(want, abs=1e-6)
