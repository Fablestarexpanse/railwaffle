"""Validation for saved Workshop layout snapshots."""

import json
import math

from railwaffle.catalog.layout_reference import validate_reference
from railwaffle.geometry.connection import solve_endpoint

_SCHEMA = "railwaffle.layout/1"
_MODES = ("straight", "curve", "transition")
_ELEVATION_INPUTS = {"start", "height", "grade", "limit", "curveLength"}


def _finite(value):
    return type(value) in (int, float) and math.isfinite(value)


def _vector(value, size):
    return isinstance(value, (list, tuple)) and len(value) == size and all(map(_finite, value))


def _endpoints(piece, index):
    ends = piece.get("ends")
    if not isinstance(ends, list) or len(ends) != 2 or not all(isinstance(end, dict) for end in ends):
        raise ValueError(f"layout piece {index} needs two endpoint frames")
    if [end.get("id") for end in ends] != ["A", "B"]:
        raise ValueError(f"layout piece {index} needs endpoints A and B")
    for end in ends:
        if (not all(_vector(end.get(key), 3) for key in ("position", "tangent"))
                or not all(_finite(end.get(key)) for key in ("curvature", "rail_top_z", "gauge_mm"))
                or ("up" in end and not _vector(end["up"], 3))
                or abs(end["position"][2] - end["rail_top_z"]) > 1e-6
                or not any(end["tangent"][:2]) or abs(end["tangent"][2]) > 1e-9
                or end["gauge_mm"] != piece["gauge"]
                or not isinstance(end.get("rail_profile_id"), str) or not end["rail_profile_id"].strip()):
            raise ValueError(f"layout piece {index} has an invalid endpoint frame")
    return {end["id"]: end for end in ends}


def _layout_joints(pieces):
    available = {}
    joints = set()
    for index, piece in enumerate(pieces, 1):
        if not isinstance(piece, dict) or piece.get("kind") not in _MODES:
            raise ValueError(f"layout piece {index} needs a supported track kind")
        params, line = piece.get("params"), piece.get("line")
        if not isinstance(params, dict) or params.get("kind") != piece["kind"]:
            raise ValueError(f"layout piece {index} needs matching source parameters")
        if not all(_finite(piece.get(key)) and piece[key] > 0 for key in ("gauge", "length")):
            raise ValueError(f"layout piece {index} needs a positive gauge and length")
        if not isinstance(line, list) or len(line) < 2 or not all(_vector(point, 2) for point in line):
            raise ValueError(f"layout piece {index} needs a finite centerline")
        ends = _endpoints(piece, index)
        joint = piece.get("joint")
        if index == 1:
            if joint is not None:
                raise ValueError("the first layout piece cannot have a joint")
        else:
            if (not isinstance(joint, dict) or joint.get("source") not in ("A", "B")
                    or not isinstance(joint.get("target"), str) or joint["target"] not in available):
                raise ValueError(f"layout piece {index} must join a previous open end")
            target, side = joint["target"], joint["source"]
            fixed, moving = available.pop(target), ends.pop(side)
            pose = solve_endpoint(fixed, moving)
            if abs(pose["rotation_rad"]) > 1e-9 or math.dist(fixed["position"][:2], moving["position"][:2]) > 1e-6:
                raise ValueError(f"layout piece {index} does not line up with its joint")
            fixed_label, moving_label = target.replace(":", ""), f"{index}{side}"
            joints.update((f"{fixed_label}/{moving_label}", f"{moving_label}/{fixed_label}"))
        available.update({f"{index}:{side}": end for side, end in ends.items()})
    return joints


def _numeric_input(value):
    if not isinstance(value, str) or len(value) > 64:
        return False
    return value == "" or math.isfinite(float(value))


def encode_snapshot(snapshot):
    if not isinstance(snapshot, dict) or snapshot.get("schema") != _SCHEMA:
        raise ValueError("unsupported layout snapshot schema")
    pieces = snapshot.get("pieces")
    reference = snapshot.get("reference")
    if reference is not None:
        validate_reference(reference)
    if not isinstance(pieces, list) or (not pieces and reference is None):
        raise ValueError("a saved layout needs a track piece or reference image")
    try:
        encoded = json.dumps(snapshot, separators=(",", ":"), allow_nan=False)
    except (ValueError, RecursionError) as error:
        raise ValueError("layout snapshot must contain finite JSON data") from error
    joints = _layout_joints(pieces)
    elevation = snapshot.get("elevation")
    if (not isinstance(elevation, dict) or elevation.get("targetKind") not in ("height", "grade")
            or type(elevation.get("smooth")) is not bool
            or not all(_numeric_input(elevation.get(key)) for key in _ELEVATION_INPUTS)):
        raise ValueError("layout snapshot has invalid elevation inputs")
    for field, valid_keys in (("locked", {str(i) for i in range(1, len(pieces) + 1)}), ("curveOverrides", joints)):
        values = elevation.get(field)
        if not isinstance(values, dict) or not values.keys() <= valid_keys or not all(map(_finite, values.values())):
            raise ValueError(f"layout snapshot has invalid {field} entries")
    return encoded
