import math

import numpy as np
import pytest

from railwaffle import rpc


def _call(fixed, moving):
    return rpc.handle({"id": "spatial", "method": "geometry.solve_spatial_endpoint",
                       "params": {"fixed": fixed, "moving": moving}})


def _endpoint(side, position, tangent, **extra):
    return {"id": f"track:{side}", "position": list(map(float, position)), "rail_top_z": float(position[2]),
            "tangent": list(map(float, tangent)), "gauge_mm": 16.5, "rail_profile_id": "nmra-rp15.1-code83",
            "curvature": 0.002, **extra}


@pytest.mark.parametrize("cant", [0, math.radians(5)])
def test_spatial_transform_preserves_a_graded_and_canted_frame(cant):
    yaw = math.radians(33)
    c, s = math.cos(yaw), math.sin(yaw)
    rotation = np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])
    offset = np.array([143, -37.5, 12.4])
    position = np.array([154.5, 18.2, 23.6])
    tangent = np.array([1.0, 0, 0.02])
    tangent /= np.linalg.norm(tangent)
    unbanked = np.array([-tangent[2], 0, tangent[0]])
    up = math.cos(cant) * unbanked + math.sin(cant) * np.array([0, 1, 0])
    fixed = _endpoint("B", position, tangent, up=up.tolist())
    moving = _endpoint("B", rotation.T @ (position - offset), -(rotation.T @ tangent),
                       up=(rotation.T @ up).tolist(), curvature=-0.002)
    response = _call(fixed, moving)
    assert response["ok"], response
    transform = response["result"]
    assert transform["rotation_rad"] == pytest.approx(yaw)
    assert transform["translation_mm"] == pytest.approx(offset)
    np.testing.assert_allclose(rotation @ moving["position"] + transform["translation_mm"], fixed["position"])
    np.testing.assert_allclose(rotation @ moving["tangent"], -np.array(fixed["tangent"]), atol=1e-10)
    np.testing.assert_allclose(rotation @ moving["up"], fixed["up"], atol=1e-10)


@pytest.mark.parametrize("change, message", [
    ({"tangent": [-1, 0, -0.01]}, "grades are discontinuous"),
    ({"up": [-0.02, 0.04, 1]}, "cant is discontinuous"),
    ({"up": [1, 0, 1]}, "perpendicular"),
    ({"up": [0.02, 0, -1]}, "upward"),
    ({"tangent": [0, 0, -1]}, "horizontal direction"),
    ({"rail_top_z": 99}, "rail-top elevation"),
    ({"rail_profile_id": "other"}, "gauge and rail profile"),
    ({"gauge_mm": 9}, "gauge and rail profile"),
    ({"curvature": 0}, "curvature is discontinuous"),
])
def test_spatial_alignment_refuses_incompatible_frames(change, message):
    fixed = _endpoint("B", [12, 2, 8], [1, 0, 0.02])
    moving = {**_endpoint("A", [0, 0, 4], [-1, 0, -0.02]), **change}
    reply = _call(fixed, moving)
    assert reply["error"]["code"] == "invalid_params"
    assert message in reply["error"]["message"]
