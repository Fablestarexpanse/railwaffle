# Dependency licences

Rows are filled in Task 2 and Task 13 from installed metadata (never from memory).

| Dependency | Version | Licence | Use | Redistribution notes |
|---|---|---|---|---|
| build123d | 0.13.0 | Apache-2.0 | B-rep CAD, STEP export | Python dependency, not vendored |
| cadquery-ocp-novtk (OCP) | 8.0.1.1.0 | Apache-2.0 (wheel metadata, Python binding) | OCCT bindings for build123d | Wheel metadata does not state the licence of the bundled Open CASCADE libraries; the research report expects LGPL-2.1 + exception. Verify before any redistribution of a bundled build |
| manifold3d | 3.5.5 | Apache-2.0 (LICENSE file in the wheel) | Print-mesh booleans | Python dependency, not vendored |
| trimesh | 5.2.2 | MIT | Independent STL reader for export verification | Python dependency, not vendored |
| jsonschema | 4.26.0 | MIT | Engineering-data schema validation | Python dependency, not vendored |
| numpy | 2.5.5 | BSD-3-Clause AND 0BSD AND MIT AND Zlib AND CC0-1.0 (wheel metadata) | Numerics | Python dependency, not vendored |
| pytest (dev) | 9.2.0 | MIT | Test runner | Dev-only |
| SolidCraft | 0.47.0 | MIT OR Apache-2.0 (LICENSE-MIT header and `solidcraft-cli licences`) | Optional external CAD app: second-opinion STEP measurement, later CAD round-trip | External tool, not bundled or redistributed; the user installs it. See docs/CAD_Integration/SolidCraft-0.47.md |
| Tauri (`tauri`, `@tauri-apps/api`, `@tauri-apps/cli`) | 2.13.0 | Apache-2.0 OR MIT | Desktop shell and native IPC | CLI is dev-only |
| React | 19.3.1 | MIT | Desktop frontend | npm dependency |
| Three.js | 0.187.0 | MIT | Track viewport rendering | npm dependency |
| React Three Fiber | 9.8.2 | MIT | React bindings for Three.js | npm dependency |
| Drei | 10.7.9 | MIT | Track viewport controls and helpers | npm dependency |
| Playwright Test | 1.65.1 | Apache-2.0 | Desktop browser smoke and end-to-end tests | Dev-only |
| Vitest | 4.1.12 | MIT | TypeScript tests | Dev-only |
