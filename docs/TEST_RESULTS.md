# Test results

Append one dated row per milestone run: command, pass/fail counts, notes.


## 2026-11-28, Task 2 (engineering-data registry)

Command: `cd core; uv run pytest tests/data -v`
Result: 9 passed.

Command: `uv run python -c "from railwaffle.data.registry import Registry; print(Registry.load().audit())"`
Output (verbatim):

```
[{'datum_id': 'nmra.s32.n.flangeway', 'kind': 'published_mm_mismatch', 'field': 'max', 'computed_mm': 0.76962, 'published_mm': 0.7684}]
```

Only the known RT-001 discrepancy is reported; no data was edited to silence it.

## 2026-11-28, Task 3 (wheel/track compatibility rules R1-R5)

Command: `cd core; uv run pytest tests/unit -v`
Result: 4 passed (compatibility tests). With the 9 registry tests, 13 in total (`cd core; uv run pytest -q`).

## 2026-11-28, Task 4 (EXP-001 geometry stack)

Result: measurements, method and limitations are in `docs/Experiments/EXP-001-geometry-stack.md`; raw numbers in `docs/Experiments/EXP-001-results.json`. Script: `core/bench/geometry_stack.py`. Feeds D-11.

## 2026-11-28, Task 5 (M0 close)

Command: `cd core; uv run pytest -q`
Result: 13 passed in 0.18s (9 registry tests from Task 2, 4 compatibility tests from Task 3).

Command: `cd core; uv run python scripts/probe_solidcraft_mcp.py`
Result: initialize answered with protocolVersion 2025-06-18 (offered 2026-07-28), serverInfo solidcraft 0.47.0, 23 tools listed.


## 2026-11-28, Task 9 (CAD primitives, solid builders, STL/STEP export verified by reopening)

Command: `cd core; uv run pytest -q`
Result: 80 passed in 13.4s (7 new in `tests/manufacturing/test_export.py`).

Independent readers on a curve piece (HO, R400, -30 deg): STL reopened with trimesh is watertight, volume 10482.63 mm3, bbox 205.5 x 80.29 x 3.80. STEP reimported with build123d (same OCCT kernel, not independent) is 1 valid solid, volume 10482.80 mm3. `solidcraft-cli eval` (independent, non-OCCT) reads 1 closed body, volume 10482.80 mm3, bbox 205.50 x 80.29 x 3.80; the exporter compares that bbox to the model and fails on a mismatch.

Manual check, PENDING OWNER: open one exported STL in a slicer (Bambu Studio) and confirm it shows as a single part measuring about 100 x 30 x 3.8 mm for the HO 100 mm straight. Not done by the agent. RailWaffle only exports files (D-18).

## 2026-11-28, Task 10 (printer profiles, Bambu Studio runtime import, rotated footprint fit)

Command: `cd core; uv run pytest tests/manufacturing/test_printers.py -v`
Result: 8 passed. Full suite: 91 passed.

Real Bambu Studio install (read at runtime, nothing copied, D-05/D-18): 65 machines listed with a resolved printable area and height. `bambu_profile(root, 'Bambu Lab A1 mini 0.4 nozzle')['bed']` is
`{'shape': 'polygon', 'polygon_mm': [[0.0, 0.0], [180.0, 0.0], [180.0, 180.0], [0.0, 180.0]], 'max_z_mm': 180.0, 'excluded_regions': []}`.

Fit check: an HO 300 mm straight on a 256 x 256 custom bed (5 mm margin) fits at 41.5 deg, needing 244.6 x 221.3 mm inside the 246 x 246 usable square. The brief's hand figure (233.3 per axis at 45 deg) is the symmetric case; the search returns the first angle in 0.5 deg steps that fits, which is 41.5.

## 2026-11-28, Task 10b (printer database and saved profiles)

Run from `core` with `.\.venv\Scripts\python.exe -m pytest -p no:cacheprovider`. All 108 passed in 16.16 s, including 10 catalog tests.

A direct core run loaded 23 sourced nominal volumes, found the A1 mini with `bambu mini`, and fit a generated HO 160 mm straight at 0° in the 170 × 170 mm usable area. The V400 yielded a 202.13 × 202.13 mm conservative usable square at a 5 mm margin. The run saved a 150 mm Z user copy of the A1 mini, refused a negative Z edit, reloaded the saved copy, and checked the shipped Z was still 180 mm.

## 2026-11-28, Task 11 (shared service, CLI, and RPC)

Run from `core` with `.\.venv\Scripts\python.exe -m pytest -p no:cacheprovider`. All 130 passed in 16.39 s, including 22 service and RPC tests.

- `rw generate --scale nmra-ho --kind curve --radius 457.2 --angle 45 --printer custom:256x256x250` returned valid geometry, manufacturing `not_ready`, and operating `unverified`. No rotation fit within the 246 × 246 mm usable area.
- `rw export --scale nmra-ho --kind straight --length 120 --out <project>/exports` created an STL and STEP. Trimesh and build123d reopened them at approximately 120 × 30 × 3.8 mm. The same command with an output directory outside `RW_PROJECT_ROOT` returned `forbidden` and created no directory.
- `rw rpc` continued with the next valid request after malformed JSON. `rw rpc --http <port>` on loopback returned the same four scale records as stdio, answered the local browser preflight with 204, and refused an unapproved origin and host with 403.

## 2026-11-28, Task 12 (hybrid calibration kit)

- Core suite from `core` using `.\.venv\Scripts\python.exe -m pytest -p no:cacheprovider`. All 137 passed, including seven calibration tests.
- `rw calibration --scale nmra-ho --printer db:bambu-lab-a1-mini --out <project>/out/calibration` produced kit `86a303f5c9d7`. All three parts fit. Seat ladder measured 50 × 40 × 3.80 mm, gauge 50 × 29.07 × 7 mm, and the 15° curve 94.99 × 40.86 × 3.80 mm by file bounds. Trimesh found each STL watertight. The STEP files reopened in build123d, and SolidCraft independently reported one closed body per part.
- Bambu Studio's command-line slicer arranged and sliced the three STLs on one A1 mini plate using 0.4 mm nozzle, 0.20 mm Standard, and Bambu PLA Basic profiles. Inspecting its generated extrusion paths at 1.2 and 3.0 mm showed readable `-10`, `-05`, `+00`, `+05`, `+10`, `GO 16.48`, and `NO 17.07` labels. Physical printing and measurements remain pending.

## 2026-11-28, Task 13 (Tauri desktop shell and RPC relay)

- `cargo test --locked --manifest-path src-tauri/Cargo.toml` from `apps/desktop`. All three relay tests passed, covering one-line exchange, rejection of carriage returns and newlines before writes, and EOF or an interrupted reply.
- `npm run build` from `apps/desktop` compiled TypeScript and built the frontend with Vite.
- `npm run tauri dev` opened the RailWaffle window with the 1440 × 900 configuration. A temporary smoke view displayed `Core 0.1.0 · railwaffle.rpc/1 · HO 100 mm · not_found` from the real Python core. Chromium at `http://localhost:1420` displayed the same values and issued the three requests via HTTP. Removed the temporary view after verification.

## 2026-11-28, Task 14 (Track Workshop)

- `npx tsc --noEmit` and `npm run build` passed. All four Vitest tests passed across three files.
- Native Workshop run over Tauri IPC. The default 120 mm HO straight measured 19 sleepers. Changing sleeper spacing to 7 mm produced 17, and Reset restored 19. The Top and 3D camera controls switched correctly.
- A 300 mm-radius HO curve produced `OPS-001`; adding a reason recorded the override. Searching for `a1 mini` and selecting the database printer displayed the 180 × 180 × 180 mm nominal volume. The curve fit the usable area. The [native screenshot](Milestones/M1-workshop.png) shows the curve and recommendation before override.
- The curve's STL and STEP and all six calibration files reopened successfully. A 10 mm radius reported invalid geometry and disabled track export.
- Chromium against the local Python HTTP server reported a 200 mm straight too large for a 100 × 100 mm printer. The misfit could not be overridden. A saved printer reappeared after reload. A 28.7 mm custom gauge triggered `GEO-005` with the starting sleepers, then generated successfully after the sleeper, base, and measured rail inputs were changed.

## 2026-11-28, Task 15 (Milestone 1 software acceptance)

| Check | Result |
|---|---|
| Installed Python environment, `python -m pytest -q -p no:cacheprovider` | 137 passed in 32.18 s |
| Desktop `npx vitest run` | Four passed across three files |
| Desktop `npm run build` | TypeScript and Vite build passed |
| Desktop `cargo test --locked --offline --manifest-path src-tauri/Cargo.toml` | Three passed |
| Desktop `npx playwright test` | Eight passed in 50.4 s against Vite and the real Python HTTP core |
| Exported straight in Bambu Studio | One watertight STL at 120 × 30 × 3.80 mm. Bambu Studio sliced it into one A1 mini plate with 522,119 bytes of G-code. |

The Playwright user simulation adds reaction and click time, types at 90 ms per character, and pauses for reading where specified. The result includes loading, checks, and export time. Click totals count each simulated action, including selecting a dropdown choice. Keystrokes count entered characters.

| Simulated workflow | Seconds | Clicks | Keystrokes |
|---|---:|---:|---:|
| First straight, inspect, and export STL and STEP | 14.083 | 5 | 3 |
| Tight radius and reasoned operating override | 7.518 | 4 | 30 |
| Detect an oversized part on a small printer | 4.889 | 4 | 9 |
| Find the A1 mini in the catalog and check fit | 4.427 | 3 | 10 |

Physical print and measurement results are pending for kit `86a303f5c9d7`.

## 2026-11-28, Task 16 (usable bed and rotated bounds)

- From `core`, `.venv/Scripts/python.exe -m pytest -q -p no:cacheprovider` passed all 152 tests in 21.96 s. The 15 new cases check bed validation, clearance, and analytical bounds against independently rotated CAD solids.
- The 160 × 160 mm square still fits on the rectangular 180 × 180 mm profile with a 5 mm margin. The former false fit on the triangle `(0,0), (180,0), (0,180)` is now refused. The triangle produced 20 safe rectangles and found a 0° placement for a 40 × 20 mm part with 2 mm allowance on each XY side.
- All 65 installed Bambu profiles resolved. 44 were rectangular beds with edge margin and 21 also had excluded regions.

## 2026-11-28, Task 17 (source-preserving track cuts)

- From `core`, `.venv/Scripts/python.exe -m pytest -q -p no:cacheprovider` reported 158 passed in 29.80 s. Six new segmentation cases covered the 300 mm straight, both 180° curve directions, protected and unsafe cuts, and a single-sleeper source.
- A manual cut at 150 mm in the 300 mm HO straight preserved the neighboring source sleeper stations at 146.75 and 153.25 mm.
- The downstream slices of HO R356 curves at +30° and −30° each retained 14 sleepers. Both STL meshes reopened watertight and both STEP files reopened as valid solids at 91.746 × 40.608 × 3.800 mm. Local exports are in `out/task17/`.

## 2026-11-28, Task 18 (connector-aware segmentation)

- From `core`, `.venv/Scripts/python.exe -m pytest -q -p no:cacheprovider` passed all 168 tests in 41.06 s. Ten new cases covered length limits, protected cuts, connector calibration metadata, automatic replanning, assembly clearance, and coupon exports.
- A 300 mm HO straight on the A1 mini profile split at 150 mm. The 5 × 1 × 0.9 mm experimental tongue extended the upstream piece to 151 × 30 × 3.8 mm. The downstream piece was 150 × 30 × 3.8 mm. The slot gave 0.2 mm clearance on each side and at its far end. Assembled solids had no volumetric overlap.
- Both track pieces and both coupon pieces reopened successfully from STL and STEP. Local exports are in `out/task18/`. Physical connector fit is unverified until measured.

## 2026-11-28, Windows download and launch scripts

- Extracted a fresh source ZIP to a workspace folder containing spaces. `startup.bat --prepare` created the Python 3.12 environment and installed the locked desktop dependencies. `startup.bat` then launched Tauri and generated the default straight through the extracted Python core. The smoke copy used port 1428 because the existing Workshop already occupied 1420.
- With a disposable local Git remote, `upgrade.bat` fast-forwarded a clean clone and invoked preparation. It refused a dirty clone, a diverged branch, and an extracted ZIP. The dirty and diverged cases preserved the local edits and commit, respectively.

## 2026-11-28, Task 19 (multiple-plate placement)

- From `core`, `.venv/Scripts/python.exe -m pytest -q -p no:cacheprovider` passed all 176 tests in 36.87 s. Eight new cases cover deterministic packing, shared plate space, print allowances, invalid poses, conservative circular-bed and height limits, and cut-path priorities.
- A 300 mm HO straight split at 150 mm and used two 160 × 40 mm plates. Each held one 150 × 30 mm section at 0° and reserved 70.3125% of the usable area. Reversing the input part order produced the same layout. Attempting to move the second section onto the first returned an overlap finding and preserved the previous plan.

## 2026-11-28, Task 20 (manufacturing RPC and delivery)

- From `core`, the 11 focused manufacturing RPC tests passed. The full core suite passed 187 tests in 95.19 s. A forced STEP verification failure after earlier writes removed the staged package and preserved every hash in an existing successful delivery. A corrupted existing file was refused and preserved.
- Installed `rw.exe` planned the 300 mm HO straight at a 150 mm cut on the A1 mini profile in 5.54 s. It packed the 151 × 30 × 3.8 mm tongue section and 150 × 30 × 3.8 mm socket section on one plate. A manual edit moved the socket to a second plate. The CLI refused overlap during placement and export and rejected stale fingerprints for changed source and layout options.
- The edited plan exported in 8.53 s and the connector coupon in 3.60 s. Each package contains two STL files, two STEP files, the manifest, and assembly instructions. The exporters reopened every part file and the CLI check matched all part and assembly hashes. Repeat export reused the verified track package. Local packages are in `out/task20/`. Physical connector fit remains unmeasured.

## 2026-11-28, Task 21 (Workshop manufacturing)

- The TypeScript and Vite production build passed. Vitest passed four tests. The locked, offline Rust relay run passed three tests. The full Python core passed 189 tests in 104.47 s, including a polygon profile copy and an injected Windows rename denial during package publication.
- All 11 Playwright scenarios passed in 1.2 minutes on the real core, using separate loopback ports to keep an existing Workshop open. The new cases checked automatic and manual cuts, protected-cut refusal, assembly IDs, usable and excluded bed areas, printer copying, placement acceptance and refusal, ordinary source export availability, and verified package hashes.
- Native WebView2 over Tauri planned the A1 mini reference in 2.86 s. After an overlap refusal, the socket moved to a second plate. Track and coupon exports took 5.97 s and 0.85 s. The native packages each contained four verified files with matching hashes and a matching assembly hash. Local output is under `out/task21/native/manufacturing/`. [M2 acceptance](Milestones/M2.md)

## 2026-11-28, Task 22 (catalog revisions)

- All 193 core tests passed in 95.41 s. The four catalog RPC cases cover immutable snapshots, identical saves, unknown revisions, invalid geometry, and refusal of a newer database version.
- Fresh installed `rw rpc` processes saved and reopened a 120 mm and 150 mm HO straight as revisions 1 and 2 of one asset. Reopening returned both stored snapshots without generator calls. SQLite's read-only integrity check passed.
- Four simultaneous installed RPC writers assigned revisions 2 through 5 to a second asset. All five snapshots reopened with the recorded lengths. Local smoke databases are under `out/task22/`.

## 2026-11-28, Task 23 (managed geometry and Workshop catalog)

- The core suite passed 199 tests in 103.41 s. The final focused catalog suite passed 10 tests, including file deduplication, failed export, missing or corrupt files, STEP-only production refusal, and migration from catalog schema 1.
- The desktop build and four Vitest tests passed. The 12 real-core Playwright scenarios passed in 1.3 minutes. The catalog scenario saved and filtered an asset, attached verified geometry, marked revision 1 for production, saved revision 2, and reopened both revisions after reload.
- Fresh installed RPC processes migrated a copy of the actual Task 22 catalog from schema 1 to 2, verified four managed file hashes, and reopened revision 1 as production with revision 2 still available. SQLite integrity passed. The local smoke catalog is under `out/task23/migrated-qlxdikt2/`.

## 2026-11-28, Task 24 (flat geometry and repeat orders)

- The legacy HO straight had 38 downward-facing STL triangles 1.2 mm above the bed. Grounded sleepers preserved the 120 × 30 × 3.8 mm envelope. Fresh straight, left- and right-hand curve STLs and both connector-equipped parts passed the flat mesh checks. The catalog refused the verified legacy mesh for production and accepted the corrected geometry as revision 3.
- All 208 core tests passed in 126.66 s. The production desktop build, four Vitest tests, and 12 real-core Playwright scenarios passed. The browser reopened a saved revision, chose two copies, and exported their plate. Core tests verified mixed orders, stale inputs, and cleanup after a simulated publication failure.
- Fresh installed RPC processes reopened a backup copy and planned a batch with two 120 mm straights and both halves of a 300 mm straight. The exported STL reopened as four bed-contact bodies. The plan used one plate and one connector pair. The package file hashes matched.
- Bambu Studio sliced that plate with supports disabled on the A1 mini 0.4 mm profile, using 0.20 mm Standard and PLA Basic. The 3MF included 2,695,205 bytes of G-code with `enable_support = 0`. The slicer reported no bridge, overhang-wall, or support toolpaths and estimated 35.04 g. Local outputs are under `out/task24-flat/`. Physical printing is pending.

## 2026-11-29, Task 25 (SolidCraft discovery and STEP handoff)

- The full core suite passed 213 tests in 135.99 s. The nine exporter tests passed separately with the actual SolidCraft CLI configured. Task 25 tests covered native export with the reader absent or unavailable, runtime discovery, open-body refusal, project-local path enforcement, and preserving a conflicting handoff file.
- Installed RailWaffle RPC handed off a stored 120 mm HO straight with its original SHA-256. The catalog and handoff bytes matched. SolidCraft 0.47.0 measured one closed 120 × 30 × 3.8 mm body at 6,565.200 mm³.
- In a separate local headless session, SolidCraft imported the handoff in its Z-up orientation and re-exported the unedited STEP. SolidCraft and OCCT both reopened one valid body at the same dimensions and volume. The local files are under `out/task25/step-98z5x9ev/`. [Handoff guide](CAD_Integration/STEP_HANDOFF.md)

## 2026-11-29, Task 26 (edited STEP return)

- The full core suite passed 217 tests in 144.41 s. The four return cases checked revision preservation and repeat printing, changed connections, a file edited after review, and the changed envelope and flat-support check. The desktop build, four Vitest cases, and 13 real-core Playwright scenarios passed. The final focused browser run verified that the saved report opens in the Workshop.
- SolidCraft 0.47.0 cut an open pocket into the 120 mm HO reference. The returned solid measured 6,564.400 mm³, a reduction of 0.800 mm³. Both original connection zones matched and the finished STL passed the flat-support check. Fresh installed RPC processes saved and reopened revision 2, verified revision 1's original snapshot and package, and exported the edited revision for repeat printing without regeneration.
- Bambu Studio sliced the edited repeat-print plate on the A1 mini with supports disabled. It reported no bridge, overhang-wall, or support toolpaths. The sliced project contained 636,209 G-code bytes. Local artifacts are under `out/task26/edit-suvuw92h/`. [STEP exchange guide](CAD_Integration/STEP_HANDOFF.md)

## 2026-11-29, Task 27 (MCP and M4 acceptance)

- All 219 core tests passed in 146.09 s. The two new stdio tests verified tool discovery, the shared scale results, invalid argument and out-of-project refusal, and opt-in catalog writes without production approval access.
- The installed `rw mcp` served protocol 2025-11-25 and used SolidCraft 0.47.0 over 2025-06-18 to stage the 120 mm HO track as a native design and return an edited STEP. Both connection zones matched. The revised solid measured 6,564.400 mm³ and passed the flat-support check. MCP saved revision 2, preserved the source package at revision 1, and exported a one-plate repeat order with verified hashes.
- After an initial Bambu Studio process failure, the same STL sliced successfully from a shorter path on the A1 mini 0.4 mm preset, with 0.20 mm Standard, PLA Basic and supports disabled. The 3MF archive passed its integrity check and contained 652,009 bytes of G-code. There were no support, bridge, or overhang-wall toolpaths. The G-code also contained a `Floating vertical shell` feature. Local artifacts are under `out/task27/mcp-nk1k4ciz/`. [M4 acceptance](Milestones/M4.md)

## 2026-11-29, M5 calibration worksheet intake

- All 229 core tests passed in 143.00 s. The ten new cases cover partial results, mismatched worksheets, invalid print data, path containment, and refusal of tampered records.
- Separate installed CLI processes refused the blank HO worksheet, captured a synthetic failed seat observation, reopened it, deduplicated a retry, and retained the original after the addition of a curve reading. Local proof is under `out/m5-intake-hykpqap4.5rk/`. The project used only synthetic test observations.
- In a separate project, six concurrent installed CLI writers submitted the same worksheet. They returned one result ID and left one intact record.

## 2026-11-29, M5 Workshop calibration results

- All 236 core tests passed in 144.38 s. Seven new cases covered connector-only observations, zero successes, count and coupon reference validation, and unchanged IDs when optional fields are left blank.
- The production desktop build and four Vitest cases passed.
- All 13 Playwright scenarios passed in 1.4 minutes against the installed core on localhost. The calibration scenario exported six verified kit files, refused a blank worksheet, imported synthetic failed connector fit and zero of four successes, and reopened both observations after reload. The disposable project is under `apps/desktop/e2e-out/m5-live-onfnwitw.mza/`.

## 2026-11-29, M5 applying a seat reading

- All 244 core tests passed in 150.13 s. Eight new cases covered scoped application, mismatch refusal, catalog save, and flat STL verification.
- Fresh installed RPC processes recorded a synthetic successful +0.05 mm seat-ladder rung. They refused PETG for the PLA reading, applied 0.025 mm per side with the matching setup, retained the 16.5 mm gauge, and saved the measurement reference in the catalog. The exported manufacturing STL passed the flat-support check and was bed-aligned at Z = 0. Local proof is in `out/m5-seat-smoke/seat-7yizk69c/`.
- The production desktop build and four Vitest cases passed.
- All 13 Playwright scenarios passed in 1.5 minutes against the installed core. The updated calibration scenario applied the PLA reading after refusing PETG, displayed the clearance and user-reported finding, and removed the calibration on request.

## 2026-11-29, M6 planar transitions and endpoint alignment

- All 261 core tests passed in 146.25 s. The 17 new cases covered reference coordinates, left/right symmetry, straight and arc limits, signed curvature, offset refusal, endpoint compatibility, and the existing print export boundary.
- Installed RPC generated a 120 mm HO transition from a straight to a 457.2 mm radius arc. The transition ended at local XY (119.793498, 5.242890) mm with a 7.519131° heading change. The endpoint agreed with a separate power-series calculation to within 0.000000000001 mm.
- Two rigid placements joined the rotated straight, transition, and arc with zero measured position error and opposing tangent vectors within 0.000000000001. Direct straight-to-arc alignment was refused for its curvature jump. Transition export was refused at the existing solid boundary. The plan and receipt are under `out/m6-planar/join-52fd7o67/`.

## 2026-11-29, M6 flat transition solids

- All 264 core tests passed in 158.96 s. The desktop production build and four Vitest cases passed. The 14 Playwright scenarios passed in 1.6 minutes, including preview, direct export and one-part plate planning in the Workshop.
- The installed CLI exported left and right 120 mm HO transitions to STL and STEP. SolidCraft 0.47.0 independently read one closed body per STEP at 6,565.178 mm³. Both STLs and both reopened STEP tessellations passed flat-support verification.
- Bambu Studio sliced both reference parts on the A1 mini 0.4 mm profile with 0.20 mm Standard, PLA Basic, and supports disabled. Both sliced archives passed integrity checks. Neither G-code file contained bridge, overhang-wall, or support toolpaths. Both included Bambu Studio's `Floating vertical shell` feature. The local outputs are under `out/m6-flat-or4lpeyp.uqj/`.
- The installed manufacturing CLI planned and exported one transition with the same flat-support checks. A requested internal cut returned `transition_whole_only` and no plan ID.

## 2026-11-29, fully printed straight rails

- All 267 core tests passed in 159.15 s. The new cases covered two rails in one flat solid, intended gauge, whole-only planning, and zero metal rail stock in repeat orders.
- The desktop production build, four Vitest cases, and 15 Playwright scenarios passed. The new real-core browser scenario switched to fully printed, exported both formats, and returned to hybrid mode when changing to a curve.
- An installed CLI run exported the 120 mm HO fully printed straight as one connected flat STL and one independently inspected STEP solid. SolidCraft measured 7,282.703 mm³. An end section of the STL measured 16.50 mm between the inner faces, with a 5.3082 mm rail-top height.
- Bambu Studio sliced the same STL on the A1 mini 0.4 mm profile using 0.20 mm Standard, PLA Basic and supports disabled. The sliced archive passed integrity checks and contained 703,158 G-code bytes. Toolpaths contained no bridges, overhang walls, or supports. The slicer's `Floating vertical shell` label appeared. The exported solids, end-view render and slice are under `out/printed-rail-q5d2crb5.ras/`.

## 2026-11-29, optional sleeper details

- All 276 core tests passed in 135.45 s. Nine new cases covered optional styles, unchanged gauge, printer feedback, unsupported-size refusal, direct STL and STEP, and flat checks on a slotted manufacturing package.
- The desktop production build, four Vitest tests, and all 16 real-core Playwright scenarios passed. The new scenario enabled plates and spikes, switched to clips, showed a warning for a 0.25 mm detail on the selected 0.4 mm printer, and removed the warning by switching the details off.
- Installed CLI exports for 60 mm HO straights with plates plus spikes and clips alone both passed the flat-support checks. SolidCraft independently reopened one body per STEP. The same STLs sliced on the A1 mini with 0.20 mm Standard, PLA Basic and supports disabled. Both sliced archives passed integrity checks and contained no bridge, overhang, or support toolpaths. The slicer labeled some toolpaths `Floating vertical shell`. The STLs, STEP, sliced projects, and render are under `out/details-femyhdnn.ud3/`.
- A separate project saved a 0.25 mm spike-head part in the catalog. The repeat order accepted a 0.2 mm nozzle and refused a 0.4 mm nozzle. This verifies the width check. Physical detail retention at the smaller size is pending.

## 2026-11-29, track fastening, visual sizing and tie styles

- All 281 core tests passed in 142.55 s. The desktop build, four Vitest cases, and 18 real-core browser tests passed. Playwright dragged a default straight longer, bent it by dragging sideways, and exported a concrete part with seeded variation, a joiner, and holes.
- The installed CLI exported a 120 mm fully printed HO straight with concrete ties, seed 7 spacing and skew, matching joiner ends, and two pin holes. OCCT found zero solid overlap when two STEP copies were placed at the nominal 120 mm joint. STL sections at two heights measured both bores at 1.20 mm, between sleepers.
- SolidCraft reopened the STEP as one closed body. Bambu Studio sliced the STL with supports disabled and produced 760,898 G-code bytes with no bridge, overhang-wall, or support toolpaths. The model, slice, CAD fit receipt, and end views are under `out/fastened-faksafin.4k2/`. Physical joiner and pin fit have yet to be tested.
- An ordinary HO curve and a custom 10.5 mm gauge HOn3 example with seeded skew each generated two base holes without moving the rails.

## 2026-11-29, paired mounting holes

- All 283 core tests and 18 real-core Playwright scenarios passed. The browser set spacing to four ties, saw a refusal for 99 pairs, changed the count to two, and exported the part. The desktop production build and four Vitest cases passed.
- The installed CLI exported a 120 mm HO straight with three pin pairs, every four ties. STL sections at two heights measured six 1.20 mm bores at stations 34, 60, and 86 mm. Both holes at each station cleared the sleepers and rails.
- Both exports passed the flat-support check, and SolidCraft reopened the STEP as one closed body. Bambu Studio sliced the STL with supports disabled and generated no bridge, overhang-wall, or support toolpaths. The slicer also labeled some paths `Floating vertical shell`. The part, top-view render and slice are under `out/paired-holes-s5htpwp3.rii/`.

## 2026-11-29, drop-in dovetail

- All 288 core tests, 18 real-core Playwright scenarios, four Vitest cases and the desktop production build passed. Coverage includes refusing new straight, dovetail and cut joints below 0.30 mm.
- The CLI exported a flat, single-body 120 mm fully printed HO straight with dovetail ends. STL sections measured 0.400 mm normal to the dovetail flanks and 0.400 mm at the socket back. Two STEP copies had zero volume overlap when seated, midway through insertion or lifted 1.3 mm. A 2 mm straight pull at bed level produced 1.549 mm³ of interference.
- Bambu Studio sliced the STL with supports disabled and generated 706,725 G-code bytes, with no bridge, overhang-wall or support toolpaths. The slicer labeled some paths `Floating vertical shell`. The verified exports and slice are under `out/dovetail-release-jjmza25b.ui4/`. Printed fit and repeated assembly are pending.

## 2026-11-29, Workshop layout, elevation and wooden tie jig

- All 290 core tests, 21 real-core browser scenarios, four Vitest cases and the desktop production build passed. The browser snapped a 120 mm straight, transition and circular curve and preserved the plan when asked to join a straight directly to a curve. It also checked a 6 mm rise over 300 mm, an adjusted 2.67% segment after locking a 1% grade, a locked-grades target miss, and a downhill route.
- The browser entered measured 28.40 × 2.20 × 1.70 mm wooden stock and exported the jig as STL and STEP. The curved STL regression test measured the pocket walls at the generated tie angles and confirmed the dimensions with 0.30 mm clearance added per side. Overlapping pockets, zero thickness, and a tray outside the selected bed were refused.
- The installed CLI exported a 15-pocket curved HO jig, 100.14 × 42.49 × 2.05 mm overall, for that stock and 0.30 mm clearance. Bambu Studio produced 573,122 G-code bytes on an A1 mini profile at 0.20 mm layers with eight bottom shell layers and supports disabled. The resulting toolpaths contained no bridges, overhang walls or supports. A prior slice with sparse infill labeled internal floor paths as bridges. The measured sample and final slice are under `out/measured-tie-jig/`. Physical wood fit and tape transfer are pending.

### Tie jig research and follow-up

- Close-fitting printed slots can grip the ties. A printed PCB tie-cutting fixture documents using a toothpick through an access window to release a stuck tie. RailWaffle leaves half the wood thickness exposed and lets the user adjust clearance. Lift straight and curved rows of real stock before deciding whether a release notch is needed. [Builder's fixture report](https://forum.mrhmag.com/post/3d-printing-turnout-tie-strips-and-construction-fixtures-for-any-nmra-turnout-and-scale-13897924)
- Tie tops should stand above the separators so painter's tape can lift the row. Builders also mark a centerline to register the tape and ties on the roadbed. RailWaffle leaves the tops exposed. Centerline marks at the ends or a removable transfer guide are follow-ups. [Twin Cities NMRA turnout guide](https://www.tc-nmra.org/TC-Library/Hand%20Laying%20Turnouts2.pdf) · [Fast Tracks tie rack](https://handlaidtrack.com/product/TR-HO-8.5-9-20-1/)
- A 30 mm HO straight at 6.50 mm pitch and 0.30 mm clearance exported with a measured 3.70 mm separator for 2.20 mm stock. With 5.80 mm stock it still exported and reopened as a flat body, with a measured 0.10 mm separator. A printer-aware thin-wall check is pending. [Prusa thin-wall guidance](https://help.prusa3d.com/article/layers-and-perimeters_1748#detect-thin-walls)
- The short A1 mini slice verifies the reference geometry and toolpaths. On the physical test, check that both trays lie flat after cooling, a full row of ties releases without tools, and transfer preserves spacing and alignment. Check flatness again if a longer tray is printed. [Prusa warping guidance](https://help.prusa3d.com/article/warping_2011)

### Adjustable release ports, full-length centerline and wall check

- All 21 Workshop browser scenarios and the 295-test core suite passed. The final jig regression run passed eight tests, including a 270° arc whose groove stops at the track endpoints. The browser toggled all three options and exported STL and STEP with edited dimensions. The old 0.10 mm separator case is refused with a 0.60 mm nozzle. An explicit 0.10 mm threshold and the disabled check both accept it. Default options exported flat STL on all four built-in scale profiles.
- The 96 mm straight and 12° curved HO samples each opened as one flat solid in both formats. The test sections located the 1.20 mm push-out ports under the tie centers, with a 1.40 mm floor and 0.65 mm pocket depth. The 1.10 mm wide, 0.35 mm deep centerline groove reaches both edges and continues through the pocket floors. Regression tests covered straight, left and right arcs, and a transition. Bambu Studio produced 665,753 and 744,645 G-code bytes on an A1 mini at 0.20 mm layers with eight bottom shell layers and supports disabled. Neither slice contained bridge, overhang or support toolpaths. See `out/jig-full-centerline/` for the exports, render and slices. Physical wood fit and transfer remain pending.

### Segmented planar transitions

- The Workshop exported verified STL and STEP files for a 300 mm HO transition on an A1 mini. Both the manual and automatic connector plans selected a single cut at 150 mm. Tests preserved the source sleeper stations and matching tangent and curvature for both handed transitions. Cuts through a sleeper or protected interval and a connector that penetrated a side wall were refused. All 298 core tests and 22 browser scenarios passed.
- The installed CLI produced a two-part package with a 5 × 1 × 0.9 mm tongue and 0.40 mm clearance. Reopened STL sections measured 0.400 mm on each side and at the back. Reassembled STEP parts had zero solid interference. Bambu Studio sliced the two parts at 0.20 mm with supports disabled. Neither part produced bridge, overhang or support toolpaths. Both included toolpaths labeled `Floating vertical shell`. The package, measurement and slices are under `out/transition-segmentation/`. Physical fit remains pending.

### Separate grade risers for a straight

- The CLI exported three flat STL and STEP risers for a 120 mm HO straight rising from 10.0 to 12.4 mm above the benchwork. Measured support center heights were 5.093, 5.893, and 6.693 mm at horizontal stations 19.996, 59.988, and 99.980 mm. The tilted STEP track seated on all three with zero solid overlap. A regression test also checked a downhill installation from end B, package reuse and refusal of impossible placements.
- Bambu Studio produced 125,977, 141,699 and 157,366 G-code bytes at 0.20 mm on the A1 mini profile with 48 solid bottom layers and supports disabled. No bridge, overhang or support toolpaths appeared. The sample package, render and slicer evidence are under `out/grade-support-proof/`. Physical attachment remains pending.
- All 304 core tests, 23 browser scenarios, four Vitest cases and the desktop production build passed. The browser exported all six verified files for a three-riser set from the elevation planner.

### Vertical easement planning

- The browser placed three 120 mm straights and applied a 60 mm easement from 0% to 2%. The curve ran from station 90 to 150 mm. Rail height was 10.15 mm at the joint, and the route retained its 14.80 mm target. Riser export stayed available for the third piece. A zero override restored the sharp joint, and an oversize length was refused.
- All 24 browser scenarios, seven Vitest cases, and the desktop production build passed. Unit tests checked adjoining tangent heights and grades for rising and falling curves, overlap refusal, and adjoining easements that meet at a common tangent. The rendered example and profile data are under `out/vertical-easement-proof/`.

### Spatial joint alignment

- Through the installed `rw rpc`, two 2.5% approaches aligned with a 90° yaw and a `[105, 197, 22]` mm translation. Changing the moving approach to 1% returned a grade discontinuity. Inputs and receipts are under `out/spatial-joint-proof/`. Regression cases also cover canted frames, travel reversal, and incompatible gauge, curvature, rail profile and up vectors.
- In the real Workshop, **Check 3D joints** reported the sharp 0% to 2% break. Adding a 60 mm easement matched both approaches at 1.00% and a 10.15 mm joint rail height. The check applies to the planned profile. Printable vertical transitions and physical joint tests are pending.
- All 315 core tests, 24 browser scenarios, seven Vitest cases, and the desktop production build passed.

### Flat-bottom printable vertical transition

- The installed CLI exported a 60 mm HO easement for stations 90–150 mm, with a rail reference rising from 10.0 to 10.6 mm and grades of 0% and 2% at the ends. The manifest records 30 mm of horizontal cutback on each adjoining straight. Reopened STEP measured both rail seats on all nine sleepers within 0.0001 mm of their nominal curve. Reopened STL passed the flat-support check as one solid.
- Regression cases checked a crest, plastic end relief and zero CAD overlap with tilted adjoining straights. Bambu Studio generated 1,034,118 G-code bytes on an A1 mini at 0.20 mm with supports disabled and 48 solid bottom layers. The slice contained no bridge, overhang or support toolpaths. See `out/vertical-transition-print/` for the files, measurements and render. Rail seating and wheel travel are physically unverified.
- All 321 core tests, 24 browser scenarios, seven Vitest cases and the desktop production build passed. The Workshop exported verified STL and STEP directly from the eased span. Spot checks also exported flat STL for N scale and for HO concrete ties with plates and spike heads.

### Separate grade risers for a circular curve

- The installed CLI exported three STL and three STEP risers for a 30° HO curve at a 228 mm radius, with rail center heights of 10 and 13 mm above the benchwork. The installed chord measured 117.983 mm. The end grades were 2.456% and the maximum grade was 2.543%. Maximum rail cross-level was 0.115 mm. The reopened STEP track seated on all three risers with zero solid interference. Regression cases covered both curve directions, downhill installation from end B, and level installation.
- Bambu Studio sliced the curve and all three risers on an A1 mini at 0.20 mm with supports disabled and 48 solid bottom layers. The slices contained no bridge, overhang or support toolpaths. The export, render and slicer evidence are under `out/curved-grade-support-proof/`. Physical fit and running tests are pending.
- All 327 core tests, 25 browser scenarios, seven Vitest cases and the desktop production build passed. The Workshop exported the six verified riser files and displayed the installed grade range and cross-level.

### Flat-print S-curve

- The Workshop seeded a transition between left and right 457.2 mm radius bends. The browser edited the length to 150 mm, snapped both ends to matching circular pieces, and exported verified STL and STEP files. The equivalent CLI sample crossed zero curvature at 75 mm and finished parallel to the start at (149.731, 8.196) mm. Reopened STL was one flat solid and reopened STEP passed CAD validity checks.
- Bambu Studio sliced the sample on the A1 mini at 0.20 mm with supports disabled. Its 807,859 G-code bytes contained no bridge, overhang or support toolpaths. Evidence is under `out/s-curve-proof/`. Rail seating and running clearance require a physical trial.
- All 26 Workshop browser scenarios, 22 focused core tests, seven Vitest cases and the desktop production build passed.

### Flat-bottom circular cant

- The CLI exported a 15° HO curve at 457.2 mm radius and 0.75 mm outer rail lift. Reopened STEP measured seat centers at 2.827 and 3.577 mm above the bed, with 2.454° of roll. Two copies joined in STEP with zero solid interference. Reopened STL passed the flat-support check as one solid. Regressions measured both turn directions, rejected a thin base and verified that zero lift produces the existing level design. An N-scale right curve with concrete ties, plates and 0.40 mm lift also exported as flat STL.
- Bambu Studio generated 895,671 G-code bytes on an A1 mini at 0.20 mm with supports disabled. No bridge, overhang or support toolpaths appeared. See `out/cant-proof/` for the export, section image and verification output. Physical rail fit and running tests are pending.
- All 330 core tests, 27 Workshop browser scenarios, seven Vitest cases and the desktop production build passed. The Workshop refused a joint to a level curve, accepted a matching bank and exported both verified file formats.

### Experimental turnout base

- The CLI exported a right-hand N-scale No. 6 base, 121.50 mm long with 32 ties. The 9.53° diverging tangent crossed the straight gauge line at the theoretical frog 103.50 mm from the inlet. The closure radius was 540 mm. Reopened STL and STEP passed the flat-support checks. The package verified the full-size SVG and included a 50 mm print scale.
- Bambu Studio generated 578,365 G-code bytes on the A1 mini at 0.20 mm with supports disabled and produced no bridge, overhang, or support toolpaths. See `out/turnout-proof/` for the package, render and slicer evidence. Operational components and physical running tests are pending.
- The full core run passed 332 tests. The final three focused tests also checked invalid frog numbers, undersized beds and altered guides. The desktop build, seven Vitest cases and 28 browser scenarios passed. The browser turnout test verified mirrored frog locations, an edited frog angle and package export.

### Flat-bottom cant easement

- The CLI exported a 120 mm HO transition from level straight to a 457.2 mm radius left curve with 0.75 mm of outer rail lift. STEP measurements at all 19 ties matched the intended cross-level to within 0.000001 mm. Both end frames matched their neighbors, and the three reopened solids joined without interference. An 85 mm N-scale example easing from a 0.40 mm right-hand bank to level also exported a flat STL with concrete ties and tie plates.
- Bambu Studio generated 811,764 G-code bytes on the A1 mini at 0.20 mm with supports disabled and no bridge, overhang, or support toolpaths. See `out/cant-easement-proof/` for the files and measurement plot. Physical rail fit and wheel travel are pending.
- The full runs passed 334 core tests, 29 browser scenarios, seven Vitest cases and the desktop build. The Workshop verified both joints and exported the cant easement as STL and STEP.

### Flat turnout frog coupons

- The CLI exported left-hand HO and right-hand N No. 6 coupons. Both reopened as one flat solid. STEP measured each channel at 1.2192 mm wide and 0.8000 mm deep for HO and 0.7112 mm wide and 0.6000 mm deep for N. A full-length sweep 0.002 mm under each nominal channel width and depth had zero solid interference.
- Bambu Studio generated 110,354 G-code bytes for HO and 80,729 for N at 0.20 mm on the A1 mini. Supports were disabled. Neither slice contained bridge, overhang or support toolpaths. See `out/frog-coupon-proof/` for models, measured profiles and slicer receipts. Physical flange clearance and assembled wheel travel are pending.
- The full runs passed 340 core tests, 30 browser scenarios, seven Vitest cases and the desktop build. The browser refused an oversize flangeway and exported the entered width and depth. A separate sweep built valid No. 4 and No. 12 coupons in both hands and both scales.

### Guarded frog coupons

- Reopened STEP measured check gauge, span and guard gap of 15.3924, 14.1732 and 1.1076 mm on both HO routes, and 8.2532, 7.5032 and 0.7468 mm on both N routes. Probes near each end confirmed the 8° taper. The nominal mouths are 1.905 mm in HO and 1.143 mm in N. The previous unguarded N package was reused at the same ID.
- Bambu Studio generated 164,697 HO and 99,691 N G-code bytes on an A1 mini at 0.20 mm with supports disabled. Neither slice contained bridge, overhang or support toolpaths. Exports, measured routes and renders are in `out/guarded-frog-proof/`. Wing flares and physical wheel travel remain to be checked.
- The full runs passed 343 core tests, 31 browser scenarios, seven Vitest cases and the desktop build. The browser rejected an incompatible N frog gap and exported the guarded default. The No. 4 and No. 12 geometry also formed valid solids for both scales and hands.

### Integrated turnout prototypes

- The CLI exported a left-hand HO No. 6 and a right-hand N No. 6, respectively 219.93 mm and 117.10 mm long. Both reopened as one flat solid. Printed running surfaces measured 5.3082 mm (Code 83) and 3.8970 mm (Code 55) above the bed. The deck is at tie-top height. Both gauge routes had the intended straight reach through the frog.
- STEP probes measured check gauge and span at 15.3924 and 14.1732 mm in HO and 8.2532 and 7.5032 mm in N. The wing mouths measured 1.9671 mm in HO and 1.1289 mm in N at 0.10 mm from the ends. Nominal tip openings are 1.9812 and 1.1430 mm.
- Bambu Studio generated 1,374,323 G-code bytes on an A1 for HO and 663,923 on an A1 mini for N. Both used 0.20 mm layers and supports disabled. Neither contained bridge, overhang or support toolpaths. Files, measurements and render are in `out/integrated-turnout-proof/`. [Physical acceptance](Milestones/M6.md)
- The full runs passed 344 core tests, 32 browser scenarios, seven Vitest cases and the desktop build. The browser previewed the integrated geometry and reopened its export receipt and rail guide. No. 4 and No. 12 plans passed the tangent-length check in both scales and hands.

### Commercial track measurement intake

- Separate installed CLI processes saved, resubmitted and reopened one synthetic HO profile with 16.53 mm gauge, 2.7 mm joiner width and ±0.03 mm uncertainty. The same project returned the same profile ID, while the project-isolation regression returned an empty list in a second project. The fixture and receipts are under `out/commercial-profile-proof/`.
- The catalog migration from schema 2 preserved both revisions of an existing asset. Missing gauge, missing uncertainty and unsupported fields were refused. The [physical test list](PHYSICAL_TESTS.md) contains nine open items and all checklist links resolve.
- The Workshop saved a profile and recovered gauge, joiner width, source and uncertainty after reloading. The full runs passed 347 core tests and 33 browser scenarios. The desktop build and seven Vitest cases passed.

### Straight commercial adapter

- The installed CLI exported a 100 mm HO adapter from two synthetic measured profiles. Reopened STEP checked A at 5.00 mm and B at 6.00 mm above the bed using the planned rail datum, a 1.90 mm rail-foot slot, and under-rail joiner clearance. The shared gauge was 16.51 mm and peak grade 1.50%. STL reopened as one flat solid.
- Bambu Studio generated 353,897 G-code bytes on an A1 mini at 0.20 mm with supports disabled. No bridge, overhang or support toolpaths appeared. The example, render and independent measurements are in `out/commercial-adapter-proof/`. Fit against real commercial components is pending.
- A level adapter between synthetic NMRA N and NEM N profiles also reopened flat in both formats. The Workshop refused a 3% peak grade when the limit was 2%, then exported the same measured ends after the adapter was lengthened. All 352 core tests, 34 browser scenarios, seven Vitest cases and the desktop build passed.

### Inventory-aware repeat printing

- The Workshop reopened a saved stock count of one set for a 120 mm HO straight. Ordering two sets exported one placement. The plate hash matched the manifest and the STL reopened as one watertight body, with a 120 × 30 mm footprint and an underside at Z = 0. When the count reached two, the Workshop showed that stock covered the order and disabled export.
- Core checks migrated a schema 3 catalog, kept a second package for the same revision separate, and refused export when the count changed after planning. All 353 core tests, 34 browser scenarios, seven Vitest cases and the desktop build passed.

### Saved Workshop layouts

- The Workshop saved `HO yard approach` with a straight and transition joined at `1B / 2A`. After a reload, both centerlines had the same SVG coordinates. The reopened route rose from 10 to 16 mm, with piece 1 locked at 1%, a 5% warning threshold and a 24 mm joint easement. Editing the target to 17 mm and saving again produced revision 2 with the other inputs intact.
- The core migrated a schema 4 project, isolated layouts by project and refused broken joints and stale saves. All 355 core tests, 35 browser scenarios, seven Vitest cases and the desktop build passed.

### Image-to-Layout reference backgrounds

- The core opened synthetic PNG, JPG, TIFF, SVG and PDF originals. Second-page PDF and second-frame TIFF previews kept their 1:2 proportions. Invalid content, unavailable pages and missing stored originals were refused. Every imported original retained its recorded SHA-256.
- The browser dropped an 800,190-byte SVG, saved it at 450 × 150 mm, X = −20 mm, top Y = 80 mm and 42% opacity, and reopened it without track. It then added a straight and verified Original, Overlay and Converted visibility. A separate reference-only save restored the taller second PDF page after reload.
- A native Tauri run used WebView2 to drop, save and reopen a 300 × 130 mm synthetic yard diagram with one placed straight. Capture `out/layout-reference-native/reference-overlay.png` shows the reopened overlay.
- All 361 core tests, 37 browser scenarios, seven Vitest cases and three Rust relay tests passed. The desktop build and offline dependency lock check passed.

### Two-point reference calibration

- The Workshop set two points on a yard SVG 10 inches apart. The first point stayed at its original layout coordinates and the final markers were 254 mm apart. Saving and reopening preserved both positions. A manual width edit cleared the calibration.
- Eight focused core tests passed, including acceptance of consistent saved calibration and refusal of inconsistent widths, coincident points and points outside the image. Four layout browser scenarios, nine Vitest cases and the desktop build passed.
