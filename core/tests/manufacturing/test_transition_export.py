import math
from pathlib import Path

import pytest

from railwaffle import rpc
from railwaffle.geometry.transition import Transition
from railwaffle.manufacturing.segments import slice_track
from railwaffle.manufacturing.support_free import load_flat_stl


def result(method, **params):
    reply = rpc.handle({"id": "transition-solid", "method": method, "params": params})
    assert reply["ok"], reply
    return reply["result"]


@pytest.mark.parametrize("sign", [-1, 1])
def test_transition_exports_as_one_grounded_solid(tmp_path, monkeypatch, sign):
    monkeypatch.setenv("RW_PROJECT_ROOT", str(tmp_path))
    params = {"kind": "transition", "scale_id": "nmra-ho", "length_mm": 120,
              "start_curvature_per_mm": 0, "end_curvature_per_mm": sign / 457.2}
    generated = result("track.generate", params=params)
    assert generated["preview"]["primitives"][0]["type"] == "polygon"
    assert generated["model"]["endpoints"][1]["curvature"] == pytest.approx(sign / 457.2)
    out = result("track.export", params=params, formats=["stl", "step"], out_dir=str(tmp_path / "direct"))
    stl, step = out["exports"]
    assert stl["ok"] and step["ok"], out
    mesh = load_flat_stl(Path(stl["path"]).read_bytes())
    assert len(mesh.split()) == 1 and mesh.bounds[0][2] == 0
    assert stl["checks"]["volume"] == pytest.approx(step["checks"]["volume"], rel=0.005)


def test_manufacturing_plans_a_whole_transition_and_refuses_protected_cut(tmp_path, monkeypatch):
    monkeypatch.setenv("RW_PROJECT_ROOT", str(tmp_path))
    request = {"params": {"kind": "transition", "scale_id": "nmra-ho", "length_mm": 120,
                          "start_curvature_per_mm": 0, "end_curvature_per_mm": 1 / 457.2},
               "printer": {"id": "db:bambu-lab-a1-mini"}}
    plan = result("manufacturing.plan", **request, options={})
    assert plan["plan_id"] and len(plan["parts"]) == 1 and not plan["joints"]
    refused = result("manufacturing.plan", **request,
                     options={"mode": "manual", "cut_stations_mm": [60], "protected_intervals_mm": [[59, 61]]})
    assert refused["plan_id"] is None
    assert "protected interval" in str(refused["findings"])


@pytest.mark.parametrize("sign", [-1, 1])
def test_segmented_transition_preserves_source_frames_and_exports_mating_parts(tmp_path, monkeypatch, sign):
    from build123d import Pos, Rot, import_step

    monkeypatch.setenv("RW_PROJECT_ROOT", str(tmp_path))
    length, cut = 300, 150
    params = {"kind": "transition", "scale_id": "nmra-ho", "length_mm": length,
              "start_curvature_per_mm": 0, "end_curvature_per_mm": sign / 457.2}
    model = result("track.generate", params=params)["model"]
    source = Transition.from_centerline(model["centerline"])
    pose = source.pose_at(cut)
    left, right = slice_track(model, [cut])
    assert left.sleeper_stations_mm + tuple(station + cut for station in right.sleeper_stations_mm) == tuple(model["sleepers"]["stations_mm"])
    assert left.endpoints[1].position[:2] == pytest.approx(pose[:2], abs=1e-9)
    assert left.endpoints[1].tangent[:2] == pytest.approx((math.cos(pose.heading), math.sin(pose.heading)), abs=1e-9)
    assert left.endpoints[1].curvature == right.endpoints[0].curvature == source.curvature_at(cut)
    with pytest.raises(ValueError, match="between whole sleepers"):
        slice_track(model, [model["sleepers"]["stations_mm"][0]])

    connector = {"style": "top_slot", "tongue_width_mm": 5, "tongue_length_mm": 1,
                 "height_mm": 0.9, "clearance_mm": 0.4, "provenance": {"kind": "user_experimental"}}
    request = {"params": params, "printer": {"id": "db:bambu-lab-a1-mini"},
               "options": {"mode": "manual", "cut_stations_mm": [cut], "connector": connector}}
    plan = result("manufacturing.plan", **request)
    assert plan["plan_id"] and len(plan["parts"]) == 2
    package = result("manufacturing.export", **request, plan_id=plan["plan_id"], formats=["stl", "step"],
                     out_dir=str(tmp_path / "parts"))
    folder = Path(package["package_dir"])
    by_id = {part["id"]: part for part in plan["parts"]}
    solids = {}
    for entry in package["manifest"]["files"]:
        assert entry["verification"]["ok"] and entry["verification"]["checks"]["flat_support"]
        part = by_id[entry["part_id"]]
        path = folder / entry["file"]
        if entry["format"] == "step":
            solids[part["station_range_mm"][0]] = import_step(str(path))
        else:
            assert load_flat_stl(path.read_bytes()).body_count == 1
    placed = Pos(pose.x, pose.y, 0) * Rot(0, 0, math.degrees(pose.heading)) * solids[cut]
    interference = solids[0].intersect(placed)
    assert sum(piece.volume for piece in interference or []) == pytest.approx(0, abs=1e-7)

    wide = {**request["options"], "connector": {**connector, "tongue_width_mm": 100}}
    refused = result("manufacturing.plan", params=params, printer=request["printer"], options=wide)
    assert refused["plan_id"] is None and "base width" in str(refused["findings"])
