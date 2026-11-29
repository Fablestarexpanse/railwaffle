from pathlib import Path

from railwaffle.cad import build, solidcraft
from railwaffle.cad.primitives import PolygonPrism
from railwaffle.logs import get_logger, log_event
from railwaffle.manufacturing.support_free import require_flat_support

_log = get_logger("export")
BBOX_TOL_MM = 0.05
VOLUME_TOL = 0.005


def _bbox_errors(size, expected, lo=None):
    """Compare size always; compare min as well when `lo` (the actual min corner) is known."""
    errs = [f"bbox axis {i}: got {size[i]:.4f}, expected {expected['size'][i]:.4f}"
            for i in range(3) if abs(size[i] - expected["size"][i]) > BBOX_TOL_MM]
    if lo is not None and "min" in expected:
        errs += [f"bbox min axis {i}: got {lo[i]:.4f}, expected {expected['min'][i]:.4f}"
                 for i in range(3) if abs(lo[i] - expected["min"][i]) > BBOX_TOL_MM]
    return errs


def _finish(res: dict, path: Path) -> dict:
    res["ok"] = not res["errors"]
    if not res["ok"] and path.exists():
        path.unlink()
    log_event(_log, "export", **{k: res[k] for k in ("format", "path", "backend", "ok")}, errors=res["errors"])
    return res


def _check_flat_part(mesh, res: dict) -> None:
    require_flat_support(mesh)
    if mesh.body_count != 1:
        raise ValueError("track must export as one connected solid")
    res["checks"]["flat_support"] = True


def needs_flat_check(primitives) -> bool:
    return any(isinstance(p, PolygonPrism) or
               p.role in {"rail", "tie_plate", "spike", "clip", "concrete_tie", "skew_tie"} for p in primitives)


def _check_mesh(path: Path, expected_bbox: dict, res: dict, *, flat: bool = False) -> float:
    import trimesh

    back = trimesh.load(path, force="mesh")
    volume = float(back.volume)
    res["checks"].update(reader="trimesh", watertight=bool(back.is_watertight),
                         volume=volume, bbox=[float(value) for value in back.extents])
    if not back.is_watertight:
        res["errors"].append("mesh is not watertight")
    if volume <= 0:
        res["errors"].append("mesh volume is not positive")
    writer_volume = res["checks"]["writer_volume"]
    if abs(volume - writer_volume) > VOLUME_TOL * writer_volume:
        res["errors"].append("reopened volume differs from written volume by more than 0.5%")
    res["errors"] += _bbox_errors(back.extents, expected_bbox, back.bounds[0])
    if flat:
        _check_flat_part(back, res)
    return volume


def export_stl(prims, expected_bbox: dict, path) -> dict:
    import numpy as np
    import trimesh
    path = Path(path)
    flat = needs_flat_check(prims)
    # Keep the planar intersections of verified flat parts in the B-rep.
    backend = "build123d" if flat else build.STL_BACKEND
    res = {"format": "stl", "path": str(path), "backend": backend, "checks": {}, "errors": []}
    try:
        if backend == "manifold":
            m = build.to_manifold(prims)
            mesh = m.to_mesh()
            trimesh.Trimesh(vertices=np.asarray(mesh.vert_properties)[:, :3],
                            faces=np.asarray(mesh.tri_verts)).export(path)
            res["checks"]["writer_volume"] = m.volume()
        else:
            from build123d import export_stl as b_export
            part = build.to_build123d(prims)
            b_export(part, str(path), tolerance=0.01)
            res["checks"]["writer_volume"] = part.volume
        volume = _check_mesh(path, expected_bbox, res, flat=flat)
        # Cross-stack check: the mesh stack must agree with the B-rep stack when both are available.
        if flat:
            v_manifold = build.to_manifold(prims).volume()
            res["checks"]["manifold_volume"] = v_manifold
            if abs(volume - v_manifold) > VOLUME_TOL * v_manifold:
                res["errors"].append("mesh volume differs from Manifold volume by more than 0.5%")
        else:
            try:
                v_brep = build.to_build123d(prims).volume
            except ImportError:
                v_brep = None
            if v_brep is not None:
                res["checks"]["brep_volume"] = v_brep
                if abs(volume - v_brep) > VOLUME_TOL * v_brep:
                    res["errors"].append("mesh volume differs from build123d B-rep volume by more than 0.5%")
    except Exception as e:  # any failure is a failed export, never a success
        res["errors"].append(f"exception: {e!r}")
    return _finish(res, path)


def export_stl_solid(solid, expected_bbox: dict, path, *, flat: bool = False) -> dict:
    """Export a B-rep that includes subtractive features such as engraved text."""
    from build123d import export_stl as b_export

    path = Path(path)
    res = {"format": "stl", "path": str(path), "backend": "build123d", "checks": {}, "errors": []}
    try:
        b_export(solid, str(path), tolerance=0.01, angular_tolerance=0.1)
        res["checks"]["writer_volume"] = solid.volume
        _check_mesh(path, expected_bbox, res, flat=flat)
    except Exception as error:
        res["errors"].append(f"exception: {error!r}")
    return _finish(res, path)


def _solidcraft_check(executable: Path, path: Path, expected: dict, volume: float, res: dict) -> None:
    """Second opinion from a non-OCCT reader; a mismatch or unreadable output is an error, not hidden."""
    try:
        measured = solidcraft.measure_step(executable, path)
        info = dict(measured, bbox=measured["size_mm"], exit=0)
        res["errors"] += [f"independent reader {e}" for e in _bbox_errors(measured["size_mm"], expected, measured["min_mm"])]
        if abs(measured["volume_mm3"] - volume) > VOLUME_TOL * volume:
            res["errors"].append("independent reader volume differs from the authored solid by more than 0.5%")
    except solidcraft.SolidCraftUnavailable as error:
        info = {"tool": "solidcraft-cli eval", "unavailable": str(error)}
    except ValueError as error:
        info = {"tool": "solidcraft-cli eval", "error": str(error)}
        res["errors"].append(f"independent reader: {error}")
    res["checks"]["independent_reader"] = info


def export_step(prims, expected_bbox: dict, path) -> dict:
    return _export_step(lambda: build.to_build123d(prims), expected_bbox, path,
                        flat=needs_flat_check(prims))


def export_step_solid(solid, expected_bbox: dict, path, *, flat: bool = False) -> dict:
    return _export_step(lambda: solid, expected_bbox, path, flat=flat)


def _export_step(make_solid, expected_bbox: dict, path, *, flat: bool = False) -> dict:
    from build123d import export_step as b_export, import_step
    path = Path(path)
    res = {"format": "step", "path": str(path), "backend": "build123d", "checks": {}, "errors": []}
    try:
        part = make_solid()
        b_export(part, str(path))
        back = import_step(str(path))
        solids = back.solids()
        bb = back.bounding_box()
        res["checks"].update({"reader": "build123d (same OCCT kernel; not independent)", "solids": len(solids),
                              "valid": all(s.is_valid for s in solids), "volume": back.volume,
                              "bbox": [bb.size.X, bb.size.Y, bb.size.Z]})
        if len(solids) != 1:
            res["errors"].append(f"expected 1 solid, found {len(solids)}")
        if not res["checks"]["valid"]:
            res["errors"].append("reimported solid is not valid")
        if back.volume <= 0 or abs(back.volume - part.volume) > VOLUME_TOL * part.volume:
            res["errors"].append("reopened solid volume does not match the written volume")
        res["errors"] += _bbox_errors(res["checks"]["bbox"], expected_bbox, [bb.min.X, bb.min.Y, bb.min.Z])
        if flat:
            import trimesh

            vertices, faces = back.tessellate(0.01, 0.1)
            _check_flat_part(trimesh.Trimesh(vertices=[tuple(vertex) for vertex in vertices], faces=faces), res)
        executable = solidcraft.discover()
        if executable is not None:
            _solidcraft_check(executable, path, expected_bbox, part.volume, res)
    except Exception as e:
        res["errors"].append(f"exception: {e!r}")
    return _finish(res, path)
