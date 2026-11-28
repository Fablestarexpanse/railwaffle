import json
import math
from pathlib import Path

import pytest
from railwaffle.geometry.path import (Arc, Line, offset_point, radius_from_chord_sagitta,
                                      sagitta_from_chord)

CASES = {c["id"]: c for c in json.loads((Path(__file__).parents[1] / "reference_cases" / "horizontal.json").read_text())}


def test_kato_r315_45():
    c = CASES["kato-r315-45"]
    a = Arc(315, math.radians(45))
    assert a.length == pytest.approx(c["length"], abs=1e-3)
    assert a.chord == pytest.approx(c["chord"], abs=1e-3)
    assert a.tangent_length == pytest.approx(c["tangent_length"], abs=1e-3)
    for k in ("length", "chord", "tangent_length"):
        assert getattr(a, k) == pytest.approx(c["report"][k], abs=0.02)


def test_sagitta_and_caliper_radius_round_trip():
    s = sagitta_from_chord(315, 248)
    assert s == pytest.approx(25.4331, abs=1e-3)
    assert radius_from_chord_sagitta(248, s) == pytest.approx(315, abs=1e-9)


def test_ho_gauge_line_lengths():
    c = CASES["ho-457.2-90"]
    a = Arc(457.2, math.radians(90))
    inner, outer = a.offset_length(+c["gauge"] / 2), a.offset_length(-c["gauge"] / 2)
    assert a.length == pytest.approx(c["length"], abs=1e-3)
    assert inner == pytest.approx(c["inner"], abs=1e-3)
    assert outer == pytest.approx(c["outer"], abs=1e-3)
    assert outer - inner == pytest.approx(c["gauge"] * math.pi / 2, abs=1e-9)
    for k, v in (("inner", inner), ("outer", outer)):
        assert v == pytest.approx(c["report"][k], abs=0.02)


def test_left_arc_end_pose():
    a = Arc(100, math.pi / 2)
    p = a.pose_at(a.length)
    assert (p.x, p.y, p.heading) == pytest.approx((100, 100, math.pi / 2), abs=1e-9)
    assert a.curvature == pytest.approx(0.01)


def test_right_arc_mirrors_left():
    p = Arc(100, -math.pi / 2).pose_at(100 * math.pi / 2)
    assert (p.x, p.y, p.heading) == pytest.approx((100, -100, -math.pi / 2), abs=1e-9)
    assert Arc(100, -math.pi / 2).offset_length(+5) == pytest.approx(105 * math.pi / 2)


def test_line():
    l = Line(100)
    assert l.pose_at(40) == pytest.approx((40, 0, 0))
    assert l.offset_length(8) == 100 and l.curvature == 0 and l.offset_valid(1e6, 1)


def test_offset_point_is_left_normal():
    from railwaffle.geometry.path import Pose
    assert offset_point(Pose(0, 0, math.pi / 2), 2) == pytest.approx((-2, 0))


def test_offset_validity_boundary():
    a = Arc(16, 1.0)
    assert not a.offset_valid(15, margin=1.0)
    assert Arc(16.01, 1.0).offset_valid(15, margin=1.0)
