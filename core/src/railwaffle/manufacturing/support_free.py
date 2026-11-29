"""Check printable solid meshes in their original, flat build orientation."""

from io import BytesIO
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from trimesh import Trimesh

_BED_TOL_MM = 1e-5
# Exported STL uses float32 coordinates, which can tilt nominally vertical faces.
_NORMAL_TOL = 1e-3


def load_flat_stl(data: bytes) -> "Trimesh":
    import trimesh

    mesh = trimesh.load(BytesIO(data), file_type="stl", force="mesh")
    require_flat_support(mesh)
    return mesh


def require_flat_support(mesh: "Trimesh") -> None:
    """Refuse downward-facing surfaces above the bed, including bridge undersides."""
    import numpy as np

    if (not len(mesh.faces) or not np.isfinite(mesh.vertices).all() or not mesh.is_watertight
        or not mesh.is_winding_consistent or not np.isfinite(mesh.volume) or mesh.volume <= 0):
        raise ValueError("track must be a watertight, consistently oriented mesh with positive volume")
    downward = mesh.face_normals[:, 2] < -_NORMAL_TOL
    face_top = mesh.triangles[:, :, 2].max(axis=1)
    if abs(mesh.bounds[0, 2]) > _BED_TOL_MM or not np.any(downward & (face_top <= _BED_TOL_MM)):
        raise ValueError("track must sit flat on the bed at Z = 0")
    raised = face_top[downward & (face_top > _BED_TOL_MM)]
    if len(raised):
        raise ValueError(f"track has an unsupported underside reaching Z = {raised.min():g} mm")
