# EXP-001: geometry stack (build123d vs CadQuery vs Manifold)

Date: 2026-11-28. Script: `core/bench/geometry_stack.py`. Raw numbers: `EXP-001-results.json`. Feeds decision D-11.

## Objective

Choose the geometry backends for STEP and STL export from measured build time, volume, watertightness and independent reopen, not from the research recommendation.

## Hypothesis

build123d (OCCT B-rep) is needed for STEP. Manifold, a mesh kernel, builds the same part much faster and gives a watertight STL. CadQuery offers nothing build123d lacks.

## Approach

Build one test object in each stack: a 200 mm straight base of 31 sleepers (30 x 2.5 x 2 mm, 6.5 mm pitch) on a 200 x 22 x 1.2 mm strip. Export, then reopen the files with readers that did not write them.

## Implementation

`core/bench/geometry_stack.py` prints JSON. Backends build123d and Manifold run in the project environment. CadQuery runs under `uv run --with cadquery` and is not added to `pyproject.toml`. Optional argv names the backends to run (added because of the OCP conflict below). API check before running: manifold3d has no `__version__`; `Manifold.cube`, `Manifold.batch_boolean`, `OpType.Add`, `Mesh.vert_properties` and `Mesh.tri_verts` all exist as the brief used them, and build123d 0.13.0 has `Box`, `Pos`, `export_step`, `export_stl`, `import_step`. No script names changed.

## Test conditions

Windows 11, Python 3.12, build123d 0.13.0, cadquery-ocp 8.0.1.1.0 (CadQuery's), manifold3d, trimesh. Each configuration run 3 times; the third run is kept (the first includes import warm-up). Analytic volume 9930 mm3 (200*22*1.2 + 31*30*2.5*2). Expected bbox 200 x 30 x 3.2. Sleeper edges at +-98.75 stay inside the strip's +-100. SolidCraft CLI 0.47.0 `eval` reads the STEP as an independent, non-OCCT reader.

## Results

Build time, run 3 of 3 (runs 1, 2, 3):

| Backend | build ms | volume mm3 | watertight | bbox | notes |
|---|---|---|---|---|---|
| build123d | 555.2 (583.1, 535.0, 555.2) | 9929.999999999989 | true (STL reopened in trimesh) | STEP reimport 200 x 30 x 3.2; STL 200 x 30 x 3.2 | STEP export 58.3 ms, STL export 28.7 ms, STL 756 faces, trimesh volume 9930.0002 |
| Manifold | 0.4 (0.4, 0.4, 0.4) | 9930.0 | true | 200 x 30 x 3.2000000 | 384 faces, trimesh volume 9930.0002 |
| CadQuery | 611.4 (608.9, 602.8, 611.4) | 9929.999999999989 | not exported | not measured | build and volume only |

Manifold evaluates lazily, so I re-timed it with `volume()` and `to_mesh()` forced: 0.78, 0.35, 0.35 ms. The ratio is still more than 700x.

SolidCraft `eval` on the build123d STEP (exit 0). Top-level keys: `bodies`, `body_count`, `params`, `sketches`, `timeline`, `total`. Body keys: `area_mm2`, `bbox`, `center_of_mass`, `closed`, `density_g_cm3`, `edges`, `face_types`, `faces`, `kernel`, `mass_g`, `material`, `measured_by` ("smlib"), `name`, `notes`, `vertices`, `volume_mm3`. Values: `volume_mm3` 9930.000000000007, `closed` true, `body_count` 1, `faces` 254 (all plane), bbox min [-100, -15, 0] max [100, 15, 3.2], area 14602.8 mm2. Volume and bbox match the analytic values.

D-11 rule applied: Manifold is at least 5x faster (0.4 ms vs 555.2 ms) and both volumes are within 0.1 % of 9930 (differences below 0.001 %). STL comes from Manifold. STEP comes from build123d.

## What worked

- build123d STEP export and reimport: bbox and volume exact. SolidCraft read the STEP as one closed body of 9930 mm3.
- Manifold STL: watertight, volume and bbox correct, reopened independently with trimesh.
- build123d STL also watertight and correct.
- CadQuery built the part correctly and matched the volume.

## What failed

- Installing CadQuery with `uv run --with cadquery` replaces the OCP package with CadQuery's own wheels. In that environment build123d fails: `ModuleNotFoundError("No module named 'OCP.collections'")`. The two cannot share one environment, so they were benchmarked in separate runs.
- CadQuery did not fail on anything build123d passed, and it passed nothing build123d failed.

## Limitations

- One object, one machine, 3 runs each. The 0.4 ms Manifold figure is for 32 boxes with no curves; real rail profiles will cost more.
- CadQuery STL/STEP export and reopen were not measured (it is not adopted).
- The Manifold STL has float32 vertices, so the bbox z is 3.2000000476. The trimesh volume (9930.0002) shows the same float32 rounding for both STLs.
- SolidCraft is optional and external; it is only a second opinion on the STEP.

## Next action

Task 9 consumes `STL_BACKEND = "manifold"`; STEP export uses build123d. Revisit if curved geometry makes Manifold slower or a Manifold STL fails watertight checks. Do not add CadQuery.

## Later API notes (Task 9)

- build123d 0.13: `Solid.is_valid` is a property, not a method.
- Building the solid by folding `part + s` over every primitive re-fuses a growing solid each time. One n-ary `fuse(*rest).clean()` replaced it: 0.7 s against 39 s on an HO R457.2 45 deg curve, same volume (17993.8187 mm3), one solid.
