# Architecture

One Python core package (`railwaffle`) holds every engineering rule, geometry calculation, generator, validator and exporter. The `rw` command line, a JSON-lines RPC server (stdio for the desktop shell, localhost HTTP for browser end-to-end tests) and later an MCP server all call the same `railwaffle.service` functions. The Tauri (Rust) shell spawns the Python RPC server as a child process and relays calls. The React/TypeScript UI renders what the core returns and computes no engineering values itself.

**Tech stack:** Python 3.12 (uv), build123d (OpenCASCADE) for B-rep and STEP, manifold3d for print meshes, trimesh as an independent STL reader, jsonschema, pytest; Tauri 2 and Rust; React 18, TypeScript, Vite, react-three-fiber; Vitest; Playwright.

## Planned layout

```
railwaffle/
  references/   preserved research report (unchanged)
  docs/         status, kanban, decisions, spec, plans, engineering notes
  wiki/         mirrored to the GitHub wiki
  engineering-data/
    schemas/  scales/  standards/  wheel-profiles/  rail-profiles/
    references/  printer-profiles/
  core/
    src/railwaffle/
      logs.py                 structured JSON-lines logging
      data/registry.py        load and schema-validate engineering data
      engineering/compat.py   wheel/track compatibility rules
      geometry/path.py        lines, arcs, sampling, offsets
      generators/track.py     parameters -> semantic track model
      validation/findings.py  findings and the three statuses
      cad/                    primitives, solid builders
      export/files.py         STL/STEP export with reopen verification
      manufacturing/          printer profiles, printer database, fit check
      calibration/kit.py      calibration kit generator
      service.py              the one API used by CLI, RPC and MCP
      rpc.py                  JSON-lines stdio + HTTP dev server
      cli.py                  the `rw` command
    tests/   bench/   scripts/
  apps/desktop/   Tauri 2 + React + TypeScript
```

One package with subpackages is used instead of many packages, to avoid creating empty packages early. It can be split when a second consumer needs one piece alone.

## RPC envelope

`railwaffle.rpc/1`. Request `{"id", "method", "params"}`; response `{"id", "ok": true, "result"}` or `{"id", "ok": false, "error": {"code", "message", "details"}}`. One JSON object per line on stdio; `POST /rpc` with the same body over HTTP on `127.0.0.1` only.

## Conventions

Units are millimetres internally and radians internally (degrees only at the UI and CLI boundary). Right-handed axes: +X is the start tangent of a track piece, +Y is left of travel, +Z is up, and Z = 0 is the print-bed face.
