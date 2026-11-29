from pathlib import Path

import pytest

from railwaffle import rpc
from railwaffle.manufacturing.support_free import load_flat_stl

BASE = {"kind": "straight", "length_mm": 120, "scale_id": "nmra-ho"}


def result(method, **params):
    reply = rpc.handle({"id": "tie-styles", "method": method, "params": params})
    assert reply["ok"], reply
    return reply["result"]


def test_timber_and_concrete_presets_change_the_ties_and_preserve_gauge():
    timber = result("track.generate", params=dict(BASE, tie_style="timber"))["model"]
    concrete = result("track.generate", params=dict(BASE, tie_style="concrete"))["model"]
    assert concrete["gauge_mm"] == timber["gauge_mm"] == 16.5
    assert timber["sleepers"]["size_mm"] == pytest.approx(
        [value / timber["scale"]["ratio"] for value in (2590.8, 228.6, 177.8)])
    assert concrete["sleepers"]["top_width_mm"] < concrete["sleepers"]["size_mm"][1]
    assert concrete["sleepers"]["size_mm"] != timber["sleepers"]["size_mm"]


def test_irregular_pattern_reproducible_and_flat_with_a_joiner(tmp_path, monkeypatch):
    monkeypatch.setenv("RW_PROJECT_ROOT", str(tmp_path))
    params = dict(BASE, tie_style="concrete", irregular_ties=True, skew_ties=True, tie_seed=7,
                  end_joiner="both", mounting_holes=True)
    first = result("track.generate", params=params)["model"]["sleepers"]
    repeat = result("track.generate", params=params)["model"]["sleepers"]
    different = result("track.generate", params=dict(params, tie_seed=8))["model"]["sleepers"]
    assert first == repeat
    assert first["stations_mm"] != different["stations_mm"]
    assert any(abs(angle) > 1e-3 for angle in first["skew_rad"])
    assert min(b - a for a, b in zip(first["stations_mm"], first["stations_mm"][1:])) > first["cut_width_mm"]
    export = result("track.export", params=params, formats=["stl"], out_dir=str(tmp_path))["exports"][0]
    assert export["ok"] and export["checks"]["flat_support"], export
    assert load_flat_stl(Path(export["path"]).read_bytes()).body_count == 1
