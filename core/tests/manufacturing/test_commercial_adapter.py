from pathlib import Path

import pytest
from build123d import Edge, import_step

from railwaffle import service
from railwaffle.manufacturing.support_free import load_flat_stl


def profile(name, height, **changed):
    dims = {"gauge_mm": 16.5, "rail_height_mm": 2.1, "rail_head_width_mm": 0.85,
            "rail_foot_width_mm": 1.6, "connection_height_mm": height, **changed}
    return service.commercial_record("Synthetic sample", name, "Straight end", "nmra-ho", "Test inputs", 0.02, dims)


def test_adapter_measures_both_rail_height_datums_and_the_joiner_relief(tmp_path, monkeypatch):
    monkeypatch.setenv("RW_PROJECT_ROOT", str(tmp_path))
    a, b = profile("Low", 5), profile("High", 6, gauge_mm=16.52)
    options = dict(start_profile_id=a["profile_id"], end_profile_id=b["profile_id"],
                   length_mm=100, joiner_relief_mm=4, seat_clearance_mm=0.15,
                   formats=["stl", "step"], out_dir=str(tmp_path), printer={"id": "db:bambu-lab-a1-mini"})
    receipt = service.commercial_adapter_export(**options)
    folder = Path(receipt["package_dir"])
    manifest = receipt["manifest"]
    plan = manifest["geometry"]
    assert plan["gauge_mm"] == pytest.approx(16.51)
    assert plan["peak_grade_percent"] == pytest.approx(1.5)
    assert [x["profile_id"] for x in plan["ends"]] == [a["profile_id"], b["profile_id"]]
    assert load_flat_stl((folder / "commercial-adapter.stl").read_bytes()).body_count == 1
    solid = import_step(folder / "commercial-adapter.step")
    assert solid.is_valid and len(solid.solids()) == 1

    def height(x, y):
        probe = Edge.make_line((x, y, -1), (x, y, 20))
        return max(vertex.Z for hit in solid.intersect(probe) for vertex in hit.vertices())

    centre = (16.51 + 0.85) / 2
    assert height(0, centre) + plan["joiner_depth_mm"] + 2.1 == pytest.approx(5)
    assert height(100, centre) + plan["joiner_depth_mm"] + 2.1 == pytest.approx(6)
    assert height(50, -centre) + 2.1 == pytest.approx(5.5)
    # No shoulders in the first 4 mm, but a full rail seat at midspan.
    assert height(2, centre) == pytest.approx(height(2, centre + 1.1))
    assert height(3.99, centre) + plan["joiner_depth_mm"] == pytest.approx(height(4.01, centre), abs=0.0001)
    assert height(50, centre + 1.1) - height(50, centre) == pytest.approx(0.6)
    assert service.commercial_adapter_export(**options)["reused"]


@pytest.mark.parametrize("changes, length, error", [
    ({"gauge_mm": 16.7}, 100, "track gauge"),
    ({"rail_foot_width_mm": 2.0}, 100, "rail foot width"),
    ({"connection_height_mm": 2.3}, 250, "thickness"),
    ({}, 50, "above the 2% limit"),
])
def test_adapter_refuses_unsupported_joints(tmp_path, monkeypatch, changes, length, error):
    monkeypatch.setenv("RW_PROJECT_ROOT", str(tmp_path))
    a = profile("Low", 5)
    dims = {"connection_height_mm": 6, **changes}
    b = profile("Other", dims.pop("connection_height_mm"), **dims)
    with pytest.raises(ValueError, match=error):
        service.commercial_adapter_export(a["profile_id"], b["profile_id"], ["stl"], str(tmp_path), length_mm=length)
    assert not list(tmp_path.glob("rw_commercial_adapter*"))
