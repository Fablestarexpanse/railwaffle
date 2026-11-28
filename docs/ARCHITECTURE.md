# Architecture

## Overview

One Python core package (`railwaffle`) holds every engineering rule, geometry calculation, generator, validator and exporter. The CLI, a JSON-lines RPC server (stdio for Tauri, localhost HTTP for browser E2E) and later MCP all call the same `railwaffle.service` functions. The Tauri (Rust) shell spawns the Python RPC server as a child process and relays calls. The React/TypeScript UI renders what the core returns and computes no engineering values itself.

Deviation from spec §32: M1 uses one Python package with subpackages instead of many packages/* (see D-07).

## File structure

```
railwaffle/  (F:\Tools\RailWaffle)
  references/RailWaffle Engineering Foundation (Nov 2026).md   # unchanged copy
  docs/  PRODUCT_SPEC.md ARCHITECTURE.md CURRENT_STATUS.md KANBAN.md CHANGELOG.md
         DECISION_REGISTER.md KNOWN_ISSUES.md TEST_RESULTS.md ENVIRONMENT_REPORT.md
         LICENSES.md
         Engineering/CONVENTIONS.md  Engineering/RESEARCH_TASKS.md
         Experiments/EXP-001-geometry-stack.md  CAD_Integration/SolidCraft-0.47.md
         Milestones/M0.md  Milestones/M1.md
  engineering-data/
    schemas/datum.v1.json  schemas/scale.v1.json  schemas/printer_profile.v1.json
    scales/scales.v1.json
    standards/nmra_s3_2_web2014.json  standards/nem110_n_secondary.json
    wheel-profiles/nem310_2009.json
    rail-profiles/nmra_rp15_1.json
    references/sources.json
    schemas/printer_entry.v1.json  printer-profiles/printers.v1.json
  core/
    pyproject.toml
    src/railwaffle/
      __init__.py              # __version__, GENERATOR_VERSION
      logs.py                  # JSON-lines structured logging
      data/registry.py         # load + schema-validate engineering-data
      engineering/compat.py    # wheel/track compatibility rules
      geometry/path.py         # Line, Arc, sampling, offsets
      generators/track.py      # TrackParams -> TrackModel (semantic)
      validation/findings.py   # Finding, Status, evaluate()
      cad/primitives.py        # Box / AnnularSector primitives from TrackModel
      cad/build.py             # primitives -> build123d solid / manifold mesh
      export/files.py          # STL/STEP export + reopen verification
      manufacturing/printers.py# Bambu import, custom printer, fit check
      manufacturing/printer_db.py # sourced printer database + user-saved printers (Task 10b)
      calibration/kit.py       # calibration kit generator
      service.py               # the one API used by CLI, RPC, (later) MCP
      rpc.py                   # JSON-lines stdio + HTTP dev server
      cli.py                   # `rw` command
    tests/  unit/ geometry/ manufacturing/ reference_cases/ data/
    bench/geometry_stack.py    # M0 experiment
    scripts/probe_solidcraft_mcp.py
  apps/desktop/                # Tauri 2 + React + TS (Tasks 13–15)
```

## RPC envelope

Envelope `railwaffle.rpc/1`. Request `{"id": str, "method": str, "params": {}}`; response `{"id", "ok": true, "result"}` or `{"id", "ok": false, "error": {"code": "invalid_params"|"forbidden"|"not_found"|"internal", "message", "details"}}`. One JSON object per line on stdio; `POST /rpc` with the same body over HTTP on `127.0.0.1` only.
