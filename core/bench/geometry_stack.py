"""EXP-001: compare B-rep and mesh stacks on a 31-sleeper straight base. Prints JSON."""
import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path

L, W, T = 200.0, 22.0, 1.2
SL, SW, ST, P, N = 30.0, 2.5, 2.0, 6.5, 31
XS = [(-(N - 1) / 2 + i) * P for i in range(N)]
ANALYTIC = L * W * T + N * SL * SW * ST
OUT = Path(tempfile.mkdtemp(prefix="rw-exp001-"))
SOLIDCRAFT = Path(r"F:\SolidCraft\SolidCraft\solidcraft-cli.exe")


def timed(fn):
    t0 = time.perf_counter()
    r = fn()
    return r, round((time.perf_counter() - t0) * 1000, 1)


def b123d():
    from build123d import Box, Pos, export_step, export_stl, import_step

    def build():
        part = Pos(0, 0, T / 2) * Box(L, W, T)
        for x in XS:
            part = part + Pos(x, 0, T + ST / 2) * Box(SW, SL, ST)
        return part

    part, ms = timed(build)
    step, stl = OUT / "b123d.step", OUT / "b123d.stl"
    _, step_ms = timed(lambda: export_step(part, str(step)))
    _, stl_ms = timed(lambda: export_stl(part, str(stl), tolerance=0.01))
    bb = import_step(str(step)).bounding_box()
    return {"build_ms": ms, "step_ms": step_ms, "stl_ms": stl_ms, "volume": part.volume,
            "step_reimport_bbox": [bb.size.X, bb.size.Y, bb.size.Z], "step": str(step), "stl": str(stl)}


def cadquery():
    import cadquery as cq

    def build():
        part = cq.Workplane().box(L, W, T).translate((0, 0, T / 2))
        for x in XS:
            part = part.union(cq.Workplane().box(SW, SL, ST).translate((x, 0, T + ST / 2)))
        return part

    part, ms = timed(build)
    return {"build_ms": ms, "volume": part.val().Volume()}


def manifold():
    import numpy as np
    import trimesh
    from manifold3d import Manifold, OpType

    def build():
        parts = [Manifold.cube([L, W, T], center=True).translate([0, 0, T / 2])]
        parts += [Manifold.cube([SW, SL, ST], center=True).translate([x, 0, T + ST / 2]) for x in XS]
        return Manifold.batch_boolean(parts, OpType.Add)

    m, ms = timed(build)
    mesh = m.to_mesh()
    tm = trimesh.Trimesh(vertices=np.asarray(mesh.vert_properties)[:, :3], faces=np.asarray(mesh.tri_verts))
    stl = OUT / "manifold.stl"
    tm.export(stl)
    return {"build_ms": ms, "volume": m.volume(), "stl": str(stl)}


def reopen_stl(path):
    import trimesh
    m = trimesh.load(path, force="mesh")
    return {"watertight": bool(m.is_watertight), "volume": float(m.volume),
            "bbox": [float(v) for v in m.extents], "faces": int(len(m.faces))}


def solidcraft_eval(step_path):
    if not SOLIDCRAFT.exists():
        return {"available": False}
    r = subprocess.run([str(SOLIDCRAFT), "eval", step_path], capture_output=True, text=True, timeout=120)
    return {"available": True, "exit": r.returncode, "stdout_head": r.stdout[:4000], "stderr_head": r.stderr[:2000]}


if __name__ == "__main__":
    # Optional argv: backend names to run. CadQuery's OCP wheels clobber build123d's when installed
    # together (see EXP-001), so the two are benchmarked in separate environments.
    wanted = sys.argv[1:] or ["build123d", "cadquery", "manifold"]
    res = {"analytic_volume": ANALYTIC, "expected_bbox": [L, SL, T + ST]}
    for name, fn in (("build123d", b123d), ("cadquery", cadquery), ("manifold", manifold)):
        if name not in wanted:
            continue
        try:
            res[name] = fn()
        except Exception as e:  # recorded in the results, not hidden
            res[name] = {"error": repr(e)}
    for name in ("build123d", "manifold"):
        if "stl" in res.get(name, {}):
            res[name]["stl_reopen_trimesh"] = reopen_stl(res[name]["stl"])
    if "step" in res.get("build123d", {}):
        res["solidcraft_eval_step"] = solidcraft_eval(res["build123d"]["step"])
    json.dump(res, sys.stdout, indent=2, default=str)
