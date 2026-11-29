from pathlib import Path

import pytest

from railwaffle import rpc
from railwaffle.manufacturing.support_free import load_flat_stl

TRACK = {"kind": "straight", "length_mm": 120, "scale_id": "nmra-ho"}


def call(method, **params):
    return rpc.handle({"id": "fastening", "method": method, "params": params})


def result(method, **params):
    reply = call(method, **params)
    assert reply["ok"], reply
    return reply["result"]


def test_mounting_holes_clear_sleepers_and_can_be_disabled():
    plain = result("track.generate", params=TRACK)["model"]
    enabled = result("track.generate", params=dict(TRACK, mounting_holes=True))["model"]
    assert len(enabled["mounting_holes"]) == 6
    for hole in enabled["mounting_holes"]:
        x, y = hole["position"]
        assert abs(y) == pytest.approx(16.5 / 4) and hole["diameter_mm"] == 1.2
        assert min(abs(x - s) for s in enabled["sleepers"]["stations_mm"]) > (enabled["sleepers"]["size_mm"][1] + 1.2) / 2
    assert "mounting_holes" not in plain
    assert result("track.generate", params=dict(TRACK, mounting_holes=False, mounting_hole_mm=10))["model"]["param_hash"] == plain["param_hash"]


def test_mounting_pair_interval_and_count_center_the_pattern():
    model = result("track.generate", params=dict(TRACK, mounting_holes=True, mounting_pair_count=2,
                                               mounting_pair_interval_ties=4))["model"]
    a, b, c, d = (hole["position"] for hole in model["mounting_holes"])
    assert a[0] == b[0] and c[0] == d[0]
    assert a[1] == -b[1] and c[1] == -d[1]
    assert c[0] - a[0] == pytest.approx(4 * model["sleepers"]["spacing_mm"])
    assert abs((a[0] + c[0]) / 2 - 60) <= model["sleepers"]["spacing_mm"] / 2


def test_unbuildable_pair_count_and_invalid_interval_are_refused():
    too_many = result("track.generate", params=dict(TRACK, mounting_holes=True, mounting_pair_count=20))
    assert too_many["model"] is None and too_many["findings"][0]["rule_id"] == "GEO-012"
    invalid = call("track.generate", params=dict(TRACK, mounting_holes=True, mounting_pair_interval_ties=0))
    assert invalid["error"]["code"] == "invalid_params"


def test_joiner_reopens_as_flat_and_checks_whole_printer_fit(tmp_path, monkeypatch):
    monkeypatch.setenv("RW_PROJECT_ROOT", str(tmp_path))
    params = dict(TRACK, mounting_holes=True, end_joiner="both", manufacturing_mode="fully_printed")
    source = result("track.generate", params=params)["model"]
    assert source["endpoints"][1]["position"][0] == 120
    assert source["printed_bbox"]["max"][0] == pytest.approx(123)
    files = result("track.export", params=params, formats=["stl", "step"], out_dir=str(tmp_path))["exports"]
    assert all(file["ok"] and file["checks"]["flat_support"] for file in files), files
    stl = load_flat_stl(Path(files[0]["path"]).read_bytes())
    assert stl.body_count == 1 and stl.bounds[1][0] == pytest.approx(123)
    printer = {"id": "db:bambu-lab-a1-mini"}
    plan = result("manufacturing.plan", params=params, printer=printer, options={})
    assert plan["plan_id"] and len(plan["parts"]) == 1
    cut = result("manufacturing.plan", params=params, printer=printer,
                 options={"mode": "manual", "cut_stations_mm": [60]})
    assert cut["plan_id"] is None


def test_impossible_holes_refuse_instead_of_cutting_sleepers():
    track = result("track.generate", params=dict(TRACK, mounting_holes=True, mounting_hole_mm=10))
    assert track["model"] is None and track["findings"][0]["rule_id"] == "GEO-009"


def test_dovetail_drops_in_but_blocks_a_straight_pull(tmp_path, monkeypatch):
    from build123d import Pos, import_step

    monkeypatch.setenv("RW_PROJECT_ROOT", str(tmp_path))
    params = dict(TRACK, end_joiner="both", joiner_style="dovetail", mounting_holes=True)
    files = result("track.export", params=params, formats=["stl", "step"], out_dir=str(tmp_path))["exports"]
    assert all(file["ok"] and file["checks"]["flat_support"] for file in files), files
    assert load_flat_stl(Path(files[0]["path"]).read_bytes()).bounds[1][0] == pytest.approx(124)
    part = import_step(files[1]["path"])
    def overlap(x, z):
        common = part.intersect(Pos(x, 0, z) * part)
        return sum(piece.volume for piece in common or [])
    assert overlap(120, 0) == pytest.approx(0, abs=1e-8)
    assert overlap(120, 0.6) == pytest.approx(0, abs=1e-8)
    assert overlap(122, 0) > 0.1
    assert overlap(122, 1.3) == pytest.approx(0, abs=1e-8)


def test_dovetail_modes_and_style_validation():
    socket = result("track.generate", params=dict(TRACK, end_joiner="socket", joiner_style="dovetail"))["model"]
    tongue = result("track.generate", params=dict(TRACK, end_joiner="tongue", joiner_style="dovetail"))["model"]
    assert socket["printed_bbox"]["max"][0] == 120
    assert tongue["printed_bbox"]["max"][0] == 124
    assert socket["end_joiner"]["clearance_mm"] == 0.4
    assert call("track.generate", params=dict(TRACK, end_joiner="both", joiner_style="other"))["error"]["code"] == "invalid_params"


@pytest.mark.parametrize("style", ["straight", "dovetail"])
def test_joiner_clearance_floor(style):
    params = dict(TRACK, end_joiner="both", joiner_style=style)
    refused = call("track.generate", params=dict(params, joiner_clearance_mm=0.29))
    assert refused["error"]["code"] == "invalid_params"
    accepted = result("track.generate", params=dict(params, joiner_clearance_mm=0.30))
    assert accepted["model"]["end_joiner"]["clearance_mm"] == 0.30
