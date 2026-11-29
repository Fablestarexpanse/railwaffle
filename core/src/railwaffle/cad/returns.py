"""Compare and package a returned whole-track STEP in its original frame."""

import hashlib
import json
import math
from copy import deepcopy
from dataclasses import dataclass
from pathlib import Path

from railwaffle.cad import solidcraft
from railwaffle.export.files import BBOX_TOL_MM, VOLUME_TOL, export_stl_solid
from railwaffle.manufacturing.support_free import load_flat_stl

_END_DEPTH_MM = 3.0
_END_VOLUME_TOL_MM3 = 0.01


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _json(data: dict) -> bytes:
    return json.dumps(data, allow_nan=False, sort_keys=True).encode()


def _read_solid(path: Path):
    from build123d import import_step

    try:
        shape = import_step(str(path))
        solids = shape.solids()
        if len(solids) != 1 or not solids[0].is_valid:
            raise ValueError("expected exactly one valid closed solid")
        solid = solids[0]
        bounds = solid.bounding_box(optimal=True)
        low, high = list(bounds.min), list(bounds.max)
        size = [b - a for a, b in zip(low, high)]
        if any(not math.isfinite(v) for v in (*low, *high, solid.volume)) or min(*size, solid.volume) <= 0:
            raise ValueError("invalid STEP bounds or volume")
    except Exception as error:
        raise ValueError(f"could not reopen {path.name}: {error}") from error
    measured = {"min_mm": low, "max_mm": high, "size_mm": size, "volume_mm3": solid.volume,
                "reader": "OCCT", "closed": True}
    executable = solidcraft.discover()
    if executable is not None:
        try:
            independent = solidcraft.measure_step(executable, path)
        except solidcraft.SolidCraftUnavailable as error:
            measured["independent_reader_unavailable"] = str(error)
        else:
            if (any(abs(a - b) > BBOX_TOL_MM for key in ("min_mm", "max_mm")
                    for a, b in zip(measured[key], independent[key]))
                or abs(solid.volume - independent["volume_mm3"]) > VOLUME_TOL * solid.volume):
                raise ValueError(f"independent measurements disagree for {path.name}")
            measured["independent_reader"] = independent
    return solid, measured


def _volume(shape) -> float:
    if shape is None:
        return 0.0
    if hasattr(shape, "volume"):
        return float(shape.volume)
    return sum(_volume(piece) for piece in shape)


def _connection_check(original, edited, endpoints, span) -> list[dict]:
    from build123d import Box, Pos, Rot

    comparisons = []
    for endpoint in endpoints:
        x, y, z = endpoint["position"]
        tx, ty, _ = endpoint["tangent"]
        zone = Pos(x, y, z) * Rot(0, 0, math.degrees(math.atan2(ty, tx))) * Box(2 * _END_DEPTH_MM, span, span)
        before = original & zone
        after = edited & zone
        overlap = before & after if before and after else None
        difference = max(0.0, _volume(before) + _volume(after) - 2 * _volume(overlap))
        comparisons.append({"endpoint_id": endpoint["id"], "changed_mm3": round(difference, 6),
                            "unchanged": difference <= _END_VOLUME_TOL_MM3})
    return comparisons


@dataclass
class ReturnReview:
    report: dict
    mesh: dict
    step_path: Path
    stl_path: Path
    stl_report: dict

    def write_package(self, source_manifest: dict, folder: Path) -> dict:
        manifest = deepcopy(source_manifest)
        report = self.report
        part, = manifest["parts"]
        measured = report["returned"]
        part["local_bounds"] = {"min": measured["min_mm"], "max": measured["max_mm"], "size": measured["size_mm"]}
        manifest.update(source_hash=report["returned_sha256"], plan_id=report["review_id"], origin="externally_edited",
                        cad_validation=report, plates=[], placement_method=None)
        step = folder / f"{part['id']}.step"
        step.write_bytes(self.step_path.read_bytes())
        files = [{"part_id": part["id"], "format": "step", "file": step.name, "sha256": report["returned_sha256"],
                  "verification": {"ok": True, "errors": [], "format": "step", "path": step.name, "checks": measured}}]
        if report["production_eligible"]:
            stl = folder / f"{part['id']}.stl"
            content = self.stl_path.read_bytes()
            stl.write_bytes(content)
            files.append({"part_id": part["id"], "format": "stl", "file": stl.name, "sha256": digest(content),
                          "verification": dict(self.stl_report, path=stl.name)})
        notes = ("# Returned track geometry\n\nThe catalog retains the original connection landmarks. "
                 "See the validation report in manufacturing.json and recalculate plate placement before printing.\n").encode()
        (folder / "ASSEMBLY.md").write_bytes(notes)
        manifest.update(formats=[item["format"] for item in files], files=files, assembly_sha256=digest(notes))
        (folder / "manufacturing.json").write_bytes(_json(manifest))
        return manifest


def review(original_data: bytes, returned_data: bytes, source_manifest: dict, source_key: dict, staging: Path) -> ReturnReview:
    import trimesh

    if original_data == returned_data:
        raise ValueError("returned STEP is identical to the catalog STEP")
    original_path, returned_path = staging / "original.step", staging / "returned.step"
    original_path.write_bytes(original_data)
    returned_path.write_bytes(returned_data)
    original, before = _read_solid(original_path)
    edited, after = _read_solid(returned_path)
    part, = source_manifest["parts"]
    endpoints = part["endpoints"]
    if len(endpoints) != 2:
        raise ValueError("the catalog STEP requires two verified source connection landmarks")
    span = 4 * (max(abs(v) for point in (before["min_mm"], before["max_mm"], after["min_mm"], after["max_mm"])
                     for v in point) + _END_DEPTH_MM)
    comparisons = _connection_check(original, edited, endpoints, span)
    changed = any(not item["unchanged"] for item in comparisons)
    stl_path = staging / "review.stl"
    stl_report = export_stl_solid(edited, {"min": after["min_mm"], "size": after["size_mm"]}, stl_path)
    if not stl_report["ok"]:
        raise ValueError("returned solid could not be verified as a mesh: " + ", ".join(stl_report["errors"]))
    support_error = None
    data = stl_path.read_bytes()
    try:
        mesh = load_flat_stl(data)
    except ValueError as error:
        support_error = str(error)
        mesh = trimesh.load(stl_path, force="mesh")
    report = {
        "original": before, "returned": after, "source_sha256": digest(original_data),
        "returned_sha256": digest(returned_data),
        "volume_delta_mm3": after["volume_mm3"] - before["volume_mm3"],
        "envelope_changed": any(abs(a - b) > BBOX_TOL_MM for key in ("min_mm", "max_mm")
                                for a, b in zip(before[key], after[key])),
        "connection_status": "review_required" if changed else "unchanged", "connections": comparisons,
        "connection_zone_depth_mm": _END_DEPTH_MM, "flat_support_error": support_error,
        "production_eligible": not changed and support_error is None,
    }
    report["review_id"] = digest(_json(dict(report, source=source_key)))
    return ReturnReview(report, {"vertices": mesh.vertices.tolist(), "triangles": mesh.faces.tolist()},
                        returned_path, stl_path, stl_report)
