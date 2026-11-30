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
