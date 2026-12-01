import sqlite3
from copy import deepcopy

from railwaffle import rpc, service


def call(method, **params):
    return rpc.handle({"id": "layout", "method": method, "params": params})


def result(method, **params):
    reply = call(method, **params)
    assert reply["ok"], reply
    return reply["result"]


def snapshot():
    params = {"kind": "straight", "scale_id": "nmra-ho", "length_mm": 120}
    model = result("track.generate", params=params)["model"]
    first = dict(kind="straight", gauge=model["gauge_mm"], length=120, params=model["params"],
                 ends=model["endpoints"], line=[[0, 0], [120, 0]], joint=None)
    ends = [dict(end, position=[end["position"][0] + 120, *end["position"][1:]]) for end in first["ends"]]
    second = dict(first, line=[[120, 0], [240, 0]], ends=ends, joint={"source": "A", "target": "1:B"})
    return {"schema": "railwaffle.layout/1", "pieces": [first, second],
            "elevation": {"start": "10", "targetKind": "height", "height": "16", "grade": "0", "limit": "3",
                          "smooth": True, "curveLength": "40", "curveOverrides": {"1B/2A": 24}, "locked": {"1": 1}}}


def test_layout_save_migrates_reopens_and_refuses_a_stale_edit(tmp_path, monkeypatch):
    monkeypatch.setenv("RW_PROJECT_ROOT", str(tmp_path / "one"))
    catalog = service._catalog()
    catalog.list()
    with sqlite3.connect(catalog.path) as db:
        db.execute("DROP TABLE layouts")
        db.execute("PRAGMA user_version=4")

    data = snapshot()
    saved = result("layout.save", name=" Yard lead ", snapshot=data)
    layout_id = saved["layout_id"]
    assert saved == dict(layout_id=layout_id, name="Yard lead", revision=1)
    assert result("layout.list") == [saved]
    # Compare the stored JSON representation rather than the in-process tuples in a generated model.
    assert result("layout.get", layout_id=layout_id)["snapshot"]["pieces"][1]["joint"] == {"source": "A", "target": "1:B"}
    assert result("layout.get", layout_id=layout_id)["snapshot"]["elevation"] == data["elevation"]
    assert not call("layout.save", name="yard LEAD", snapshot=data)["ok"]
    update = dict(name="Renamed yard", snapshot=data, layout_id=layout_id, revision=1)
    assert result("layout.save", **update)["revision"] == 2
    stale = call("layout.save", **dict(update, name="Stale title"))
    assert "changed" in stale["error"]["message"]
    assert result("layout.get", layout_id=layout_id)["name"] == "Renamed yard"

    monkeypatch.setenv("RW_PROJECT_ROOT", str(tmp_path / "two"))
    assert result("layout.list") == []
    assert not call("layout.get", layout_id=layout_id)["ok"]


def test_layout_refuses_broken_joints_and_invalid_inputs(tmp_path, monkeypatch):
    monkeypatch.setenv("RW_PROJECT_ROOT", str(tmp_path))
    data = snapshot()
    invalid = deepcopy(data)
    invalid["pieces"].append(dict(invalid["pieces"][1]))
    assert "open end" in call("layout.save", name="Broken", snapshot=invalid)["error"]["message"]
    invalid = deepcopy(data)
    invalid["elevation"]["locked"]["99"] = 1
    assert not call("layout.save", name="Broken", snapshot=invalid)["ok"]
    invalid = deepcopy(data)
    invalid["pieces"][0]["line"][0][0] = float("inf")
    assert not call("layout.save", name="Broken", snapshot=invalid)["ok"]
    assert result("layout.list") == []
