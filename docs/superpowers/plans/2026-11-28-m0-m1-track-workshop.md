# RailWaffle M0 + M1 (Foundation → First Track Workshop) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A Windows desktop RailWaffle Track Workshop that generates straight and circular-curve hybrid-metal-rail track bases from versioned, provenance-tagged engineering data, previews them in 3D, reports measurements/warnings/printer fit, exports STL and STEP that are verified by reopening them, and exports a first physical calibration kit for the owner's Bambu Lab printer.

**Architecture:** One Python core package (`railwaffle`) holds every engineering rule, geometry calculation, generator, validator and exporter. The CLI, a JSON-lines RPC server (stdio for Tauri, localhost HTTP for browser E2E) and later MCP all call the same `railwaffle.service` functions. The Tauri (Rust) shell spawns the Python RPC server as a child process and relays calls. The React/TypeScript UI renders what the core returns and computes no engineering values itself.

**Tech Stack:** Python 3.12 (uv), build123d (OCCT) for B-rep/STEP, manifold3d for print meshes, trimesh as the independent STL reader, jsonschema, pytest; Tauri 2 + Rust; React 18 + TypeScript + Vite + @react-three/fiber + drei; Vitest; Playwright.

**Spec:** `docs/PRODUCT_SPEC.md` (owner spec). Engineering reference: `references/RailWaffle Engineering Foundation (Nov 2026).md` (copied unchanged in Task 1). Executors read both.

## Global Constraints

- Product name `RailWaffle`; repository name `railwaffle`; repo root is `F:\Tools\RailWaffle`.
- Primary platform Windows desktop; nothing may depend on this machine's hardware.
- Local-first, offline, no paid cloud, no LLM required for generation, validation, CAD creation or manufacturing.
- Millimetres internally for model space; radians internally, degrees only at UI/CLI boundaries.
- "Never invent missing engineering dimensions." Every engineering datum carries: id, source org, document id, revision, URL, locator (page/table/section), original units, normalized units, min/nominal/max where applicable, confidence (H/M/L), verification status, applicable scale/gauge, licensing note, date verified.
- "Never silently merge standards from different organizations." NMRA and NEM values live in separate rule sets keyed by body + revision.
- Values with no verified source (sleeper sizes, seat clearances, base thickness) are `experimental_user_default`, visible as such in UI, CLI and exports.
- "Do not generate a precision rail chair using an incomplete or guessed profile without an explicit warning." RP-15.1 letter semantics other than A (height) and C (head width) are confidence M → any rail seat built from them carries an `unverified_design` finding.
- Three independent statuses on every generated result: `geometry`, `manufacturing`, `operating`.
- Only `invalid_geometry` blocks generation; all other constraint classes are reported and overridable with a recorded reason. Overrides never change `invalid_geometry` or printer fit.
- "Never report a successful export if the generated geometry cannot be reopened or is invalid."
- RailWaffle contains no slicer and never drives a printer (owner ruling 2026-11-28, D-18). It exports standard files (STL now, STEP for CAD, 3MF later) that the user opens in the slicer of their choice. Any slicer-specific reading is optional and limited to bed-size data.
- Do not vendor slicer profiles (AGPL). Read the user's installed Bambu Studio profiles at runtime only; store references + user overrides.
- File writes from RPC/CLI exports are restricted to the configured project root (`RW_PROJECT_ROOT`, default `%USERPROFILE%\Documents\RailWaffle`).
- "Do not create misleading placeholder buttons." UI shows only working generators; unavailable manufacturing modes are visibly disabled with the reason.
- Never claim physical validation; calibration kit output is labelled "unverified until measured".
- Owner's rule (CLAUDE.md): stop after each agreed step and show a real run; each commit message says what now refuses that didn't before. Write durable facts to `docs/DECISION_REGISTER.md` / `docs/CURRENT_STATUS.md` as they happen; keep a `NEXT:` line at the top of `docs/CURRENT_STATUS.md`.

## Conventions (documented in `docs/Engineering/CONVENTIONS.md`, Task 1)

- Right-handed. +X = start tangent of a track piece, +Y = left of travel, +Z = up. Z = 0 is the print-bed face (underside of the base).
- Track starts at origin, heading +X. Positive curve angle = left (counter-clockwise seen from +Z). Curve centre for a left curve at (0, +R).
- Centerline is a 2D path at plan level; solids are derived from it, never the reverse.
- Gauge lines = centerline offset ±G/2, G = the selected rule set's nominal model gauge. Gauge measurement depth below rail top is an open research task (RT-003); in M1 the gauge line is the inner edge of the rail head.
- Rail-top datum `z_rail_top = base_thickness + sleeper_thickness + rail_height` (hybrid mode, rail foot sitting on sleeper top).
- Endpoint = {position[x,y,z], tangent unit vector, curvature κ (1/mm, + = left), rail_top_z}. Endpoint 0 faces −X (outward), endpoint 1 faces outward along travel.
- Sleeper stations by arc length: `s_i = s0 + i·p`, `s0 = (L − (n−1)·p)/2` (centred), `n = floor((L − w_end)/p) + 1`, where `w_end` is the sleeper width on straights and is widened on curves so no sleeper corner crosses a joint face (Task 7).
- Numerical tolerance for geometry tests: 1e-6 mm for analytic results; 0.01 mm for values compared against published 2-decimal references; 0.05 mm for reopened mesh bounding boxes.

## File Structure

Deviation from spec §32 (record in `docs/DECISION_REGISTER.md` as D-07): instead of a dozen `packages/*`, M1 uses one Python package with subpackages, because every engine shares data types and the spec says "Do not prematurely create dozens of empty packages". Split later when a second consumer needs one piece alone.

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

---

### Task 1: Repository, preserved research, knowledge base, environment report

**Files:**
- Create: `.gitignore`, `README.md`, `references/RailWaffle Engineering Foundation (Nov 2026).md` (copy), `docs/ENVIRONMENT_REPORT.md`, `docs/ARCHITECTURE.md`, `docs/CURRENT_STATUS.md`, `docs/KANBAN.md`, `docs/CHANGELOG.md`, `docs/DECISION_REGISTER.md`, `docs/KNOWN_ISSUES.md`, `docs/TEST_RESULTS.md`, `docs/LICENSES.md`, `docs/Engineering/CONVENTIONS.md`, `docs/Engineering/RESEARCH_TASKS.md`, `docs/Milestones/M0.md`, `docs/Milestones/M1.md`
- Existing: `docs/PRODUCT_SPEC.md` (already written), `graft/` (code-index cache of the graft MCP tool — leave untouched, add to `.gitignore`)

**Interfaces:** Produces the folder layout and the docs every later task appends to.

- [ ] **Step 1: Init git and copy the research report unchanged**

```powershell
git init -b main F:\Tools\RailWaffle
New-Item -ItemType Directory -Force F:\Tools\RailWaffle\references | Out-Null
Copy-Item "$env:USERPROFILE\Downloads\RailWaffle Engineering Foundation_ Standards, Geometry, Manufacturing and SolidCraft MCP Integration.md" "F:\Tools\RailWaffle\references\RailWaffle Engineering Foundation (Nov 2026).md"
(Get-FileHash "F:\Tools\RailWaffle\references\RailWaffle Engineering Foundation (Nov 2026).md").Hash
```

Record the SHA-256 in `docs/DECISION_REGISTER.md` (D-00) so later tasks can prove the file is unchanged.

- [ ] **Step 2: Write `.gitignore`**

```gitignore
graft/
.venv/
__pycache__/
*.pyc
.pytest_cache/
node_modules/
dist/
apps/desktop/src-tauri/target/
logs/
out/
*.log
```

- [ ] **Step 3: Write `docs/ENVIRONMENT_REPORT.md` from the 2026-11-28 audit**

```markdown
# Environment report — 2026-11-28

| Item | Found | Notes |
|---|---|---|
| OS | Windows 11 Pro 10.0.26300 | |
| Python | 3.11.9 (PATH), 3.12 via `py -3.12` | Use 3.12 via uv |
| uv | 0.6.14 | |
| Node | v25.5.0; npm, pnpm present | |
| Rust | cargo/rustc 1.97.1 | |
| MSVC | VS Community 2026, Build Tools 2022 (VC x64 tools) | Tauri prerequisite met |
| WebView2 | 158.0.4370.45 | Tauri prerequisite met |
| git / gh | present | Project folder was not a git repo before Task 1 |
| SolidCraft | `F:\SolidCraft\SolidCraft\solidcraft.exe`, `solidcraft-cli.exe` 0.47.0 | Research report described v0.22 → every capability must be re-verified (Task 5). CLI subcommands seen: run, eval/inspect, exec, mcp, check, commands, render, snapshot, … |
| Bambu Studio | user data at `%APPDATA%\BambuStudio` (system/BBL/machine: 182 files; user presets for X1 Carbon, A1, A1 mini) | Executable path not found in Program Files; profiles readable. Machine JSON keys: `inherits`, `printable_area` (["0x0","256x0",…]), `printable_height` (string), `bed_exclude_area`, `nozzle_diameter`; values often inherited (`fdm_bbl_3dp_001_common`, `fdm_machine_common`). |
| Other slicers | Orca/Prusa/Cura not found | |
| Existing project | only `graft/` (index cache) and `docs/PRODUCT_SPEC.md` | Nothing to preserve beyond these |
| MCP servers available to the agent | graft, Blender, SolidCraft not registered as an agent MCP | |

**Blockers:** none for M0/M1. **Open:** which Bambu printer the owner prints on (X1C, A1 or A1 mini presets exist) — the UI lets them pick; calibration kit sized to fit the smallest (A1 mini, 180 mm class).

**Recommended approach:** Python core + Tauri shell per spec §5; benchmark build123d/CadQuery/Manifold in EXP-001 before freezing.
```

- [ ] **Step 4: Write `docs/Engineering/CONVENTIONS.md`** — copy the "Conventions" section of this plan verbatim.

- [ ] **Step 5: Write `docs/Engineering/RESEARCH_TASKS.md`**

```markdown
# Research tasks

| ID | Question | Why it blocks | Status |
|---|---|---|---|
| RT-001 | NMRA S-3.2 N flangeway F: inch .0303 → 0.7696 mm but published mm column says 0.7684 | Unit-conversion audit disagrees by 0.0012 mm | Research |
| RT-002 | RP-15.1 figure letter semantics for B, D, F, H, R | Rail seat geometry uses B as foot width | Research |
| RT-003 | Depth below rail top at which model gauge is measured (NMRA/NEM) | Gauge-line definition | Research |
| RT-004 | Prototype sleeper dimensions (AREMA/BR/DB) | Sleeper defaults are experimental | Research |
| RT-005 | NEM 110 N row values from the primary PDF (current values from Danish secondary source) | NEM N track rule set is confidence M | Research |
| RT-006 | NMRA S-4.2 (2019.01.04) HO and N wheel values | Compatibility checks need NMRA wheels | Research |
| RT-007 | Source for prototype standard gauge 1435 mm in a primary document | scale profile prototype gauge | Research |
| RT-008 | RP-11 per-class minimum radii (only HO 356–1118, N 191–610 ranges extracted) | min-radius warning uses range floor only | Research |
| RT-009 | Owner's printer model and real usable area | Printer fit | Waiting on owner |
```

- [ ] **Step 6: Write `docs/DECISION_REGISTER.md`**

```markdown
# Decision register

| ID | Decision | Basis | Status | Date |
|---|---|---|---|---|
| D-00 | Research report kept unchanged at references/…; SHA-256 <hash from Step 1> | Spec §4 | Adopted | 2026-11-28 |
| D-01..D-06 | As in research report §00 | Report | Inherited, D-03/D-06 pending verification | 2026-11-28 |
| D-07 | One Python package `railwaffle` with subpackages instead of many packages/* | Spec §32 "do not prematurely create dozens of empty packages" | Adopted | 2026-11-28 |
| D-08 | Python tests live in core/tests (not root tests/) so `uv run pytest` works from core/ | Tooling simplicity | Adopted | 2026-11-28 |
| D-09 | Browser E2E talks to the real Python core over localhost HTTP; Tauri talks over stdio; same RPC envelope | Real end-to-end without driving the native window | Adopted | 2026-11-28 |
```

- [ ] **Step 7: Write the remaining docs as short seeded files**

`docs/CURRENT_STATUS.md`:
```markdown
NEXT: Task 2 — Python core scaffold + engineering data registry (plan docs/superpowers/plans/2026-11-28-m0-m1-track-workshop.md)

# Current status
- M0 in progress. Repo initialised, research preserved.
```

`docs/KANBAN.md`:
```markdown
# Kanban
Statuses: Research | Backlog | Ready | In progress | Blocked | Review | Testing | Complete

| Card | Status | Acceptance |
|---|---|---|
| M0-T1 Repo + docs | In progress | Files exist, research hash recorded |
| M0-T2 Data registry | Ready | Schemas validate all datasets; audit tests pass |
| M0-T3 Compatibility rules | Ready | Report matrix re-derived per rule |
| M0-T4 Geometry stack experiment | Ready | EXP-001 written with measured numbers |
| M0-T5 SolidCraft probe | Ready | CAD_Integration/SolidCraft-0.47.md from real output |
| M1-T6..T15 | Backlog | See plan |
| RT-001..RT-009 | Research | See Engineering/RESEARCH_TASKS.md |
```

`docs/ARCHITECTURE.md`: the Architecture paragraph + File Structure tree of this plan, plus the RPC envelope from Task 11.
`docs/CHANGELOG.md`: `# Changelog\n\n## Unreleased\n- Repository initialised.`
`docs/KNOWN_ISSUES.md`: `# Known issues\n\n(none yet)`
`docs/TEST_RESULTS.md`: `# Test results\n\nAppend one dated row per milestone run: command, pass/fail counts, notes.`
`docs/LICENSES.md`: table with columns Dependency | Version | Licence | Use | Redistribution notes — rows filled in Task 2 and Task 13 from installed metadata (never from memory).
`docs/Milestones/M0.md` and `M1.md`: copy the milestone's Objectives + Acceptance from spec §33 and add an empty "Evidence" section.
`README.md`: one paragraph from spec §1 philosophy + "Start here: docs/CURRENT_STATUS.md".

- [ ] **Step 8: Commit**

```powershell
cd F:\Tools\RailWaffle; git add -A; git commit -m "chore: initialise railwaffle repo, preserve research report, seed knowledge base

Research report is now pinned by SHA-256 (D-00); later edits to it are detectable."
```

---

### Task 2: Python core scaffold, structured logging, engineering-data schemas, datasets and registry

**Files:**
- Create: `core/pyproject.toml`, `core/src/railwaffle/__init__.py`, `core/src/railwaffle/logs.py`, `core/src/railwaffle/data/__init__.py`, `core/src/railwaffle/data/registry.py`
- Create: `engineering-data/schemas/datum.v1.json`, `engineering-data/schemas/scale.v1.json`, `engineering-data/references/sources.json`, `engineering-data/scales/scales.v1.json`, `engineering-data/standards/nmra_s3_2_web2014.json`, `engineering-data/standards/nem110_n_secondary.json`, `engineering-data/wheel-profiles/nem310_2009.json`, `engineering-data/rail-profiles/nmra_rp15_1.json`
- Test: `core/tests/data/test_registry.py`

**Interfaces:**
- Produces: `railwaffle.data.registry.Registry` with `Registry.load(root: Path | None = None) -> Registry`; attributes `datums: dict[str, dict]`, `scales: dict[str, dict]`, `rail_profiles: dict[str, dict]`, `rule_sets: dict[str, dict]`; methods `datum(id) -> dict`, `value_mm(id, which="nominal") -> float | None`, `track_rules(rule_set_id) -> dict[str, dict]` (keyed by quantity), `wheel_rules(rule_set_id) -> dict[str, dict]`, `audit() -> list[dict]` (unit-conversion and min≤nom≤max discrepancies, never auto-fixed).
- Produces: `railwaffle.logs.get_logger(name) -> logging.Logger` writing JSON lines to `logs/railwaffle.log` and stderr; `log_event(logger, event: str, **fields)`.
- Produces: `railwaffle.__version__ = "0.1.0"`, `railwaffle.GENERATOR_VERSION = "rw-track/0.1.0"`, `railwaffle.REPO_ROOT: Path`.

- [ ] **Step 1: Create the uv project**

```powershell
cd F:\Tools\RailWaffle\core
uv init --lib --name railwaffle --python 3.12 .
uv add build123d manifold3d trimesh jsonschema numpy
uv add --dev pytest
```

Then make `pyproject.toml` contain (keep uv's generated build-system block):

```toml
[project.scripts]
rw = "railwaffle.cli:main"

[tool.pytest.ini_options]
testpaths = ["tests"]
```

Record each installed version and licence in `docs/LICENSES.md` using `uv pip show build123d manifold3d trimesh jsonschema numpy ocp` (read the `License` field; if blank, read the package's LICENSE file in `.venv\Lib\site-packages`). Expected per research: build123d Apache-2.0, OCP/OCCT LGPL-2.1 + exception, manifold3d Apache-2.0. trimesh: record what `pip show` says.

- [ ] **Step 2: Write `core/src/railwaffle/__init__.py`**

```python
from pathlib import Path

__version__ = "0.1.0"
GENERATOR_VERSION = "rw-track/0.1.0"
REPO_ROOT = Path(__file__).resolve().parents[3]
```

- [ ] **Step 3: Write `core/src/railwaffle/logs.py`**

```python
import json
import logging
import os
import sys
import time
from pathlib import Path

from railwaffle import REPO_ROOT


class _JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "ts": time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(record.created)) + "Z",
            "level": record.levelname,
            "logger": record.name,
            "event": record.getMessage(),
        }
        payload.update(getattr(record, "fields", {}))
        if record.exc_info:
            payload["exc"] = self.formatException(record.exc_info)
        return json.dumps(payload, default=str)


_configured = False


def _configure() -> None:
    global _configured
    if _configured:
        return
    root = logging.getLogger("railwaffle")
    root.setLevel(os.environ.get("RW_LOG_LEVEL", "INFO"))
    log_dir = Path(os.environ.get("RW_LOG_DIR", REPO_ROOT / "logs"))
    log_dir.mkdir(parents=True, exist_ok=True)
    for handler in (logging.FileHandler(log_dir / "railwaffle.log", encoding="utf-8"),
                    logging.StreamHandler(sys.stderr)):
        handler.setFormatter(_JsonFormatter())
        root.addHandler(handler)
    _configured = True


def get_logger(name: str) -> logging.Logger:
    _configure()
    return logging.getLogger(f"railwaffle.{name}")


def log_event(logger: logging.Logger, event: str, level: int = logging.INFO, **fields) -> None:
    logger.log(level, event, extra={"fields": fields})
```

Stderr, not stdout: stdout is the RPC channel in Task 11.

- [ ] **Step 4: Write `engineering-data/schemas/datum.v1.json`**

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "railwaffle/datum.v1",
  "type": "object",
  "required": ["id", "quantity", "applies_to", "source_id", "locator", "original_units",
               "original", "mm", "confidence", "verification", "date_verified"],
  "additionalProperties": false,
  "properties": {
    "id": {"type": "string", "pattern": "^[a-z0-9_.:-]+$"},
    "quantity": {"type": "string"},
    "applies_to": {"type": "object", "required": ["scale"],
                   "properties": {"scale": {"type": "string"}, "gauge_mm": {"type": "number"}}},
    "source_id": {"type": "string"},
    "locator": {"type": "string"},
    "original_units": {"enum": ["in", "mm", "ratio", "deg"]},
    "original": {"$ref": "#/$defs/range"},
    "published_mm": {"$ref": "#/$defs/range"},
    "mm": {"$ref": "#/$defs/range"},
    "confidence": {"enum": ["H", "M", "L"]},
    "verification": {"enum": ["verified_primary", "extracted_unverified", "secondary", "unverified", "user_defined"]},
    "date_verified": {"type": ["string", "null"]},
    "notes": {"type": "string"}
  },
  "$defs": {
    "range": {"type": "object", "minProperties": 1, "additionalProperties": false,
              "properties": {"min": {"type": "number"}, "nominal": {"type": "number"}, "max": {"type": "number"}}}
  }
}
```

`mm` is always computed by the loader-check as `original × 25.4` for inches (the test asserts the stored `mm` equals that to 1e-9); `published_mm` keeps the document's own rounded mm column for audit.

- [ ] **Step 5: Write `engineering-data/references/sources.json`**

```json
{
  "nmra.s-3.2.web2014": {"org": "NMRA", "doc": "S-3.2 Standard Scale Trackwork", "revision": "web edition posted 2014-06-09",
    "url": "https://www.nmra.org/s-32-standard-scale-trackwork", "license": "NMRA standard; numeric values cited for interoperability, text not redistributed"},
  "nmra.rp-15.1": {"org": "NMRA", "doc": "RP-15.1 Rail", "revision": "as published at URL (revision not stated in research; pin on verification)",
    "url": "https://www.nmra.org/rp-151-rail", "license": "NMRA recommended practice; values cited"},
  "nmra.s-1.2": {"org": "NMRA", "doc": "S-1.2 Scales (via research report §01)", "revision": "unpinned",
    "url": "https://en.wikipedia.org/wiki/HO_scale", "license": "secondary citation"},
  "morop.nem010.2011": {"org": "MOROP", "doc": "NEM 010 Scales, Nominal Sizes, Gauges", "revision": "2011 (first English edition)",
    "url": "https://www.morop.org/images/NEM_register/NEM_E/nem010_en_2011.pdf", "license": "MOROP standard; values cited"},
  "morop.nem310.2009": {"org": "MOROP", "doc": "NEM 310 Wheel Sets", "revision": "2009, English 20111116",
    "url": "https://www.morop.org/images/NEM_register/NEM_E/nem310_en_2009_20111116.pdf", "license": "MOROP standard; values cited"},
  "secondary.modelbaneteknik.n": {"org": "modelbaneteknik.dk (secondary)", "doc": "Track and wheel standards in N scale", "revision": "unknown",
    "url": "http://modelbaneteknik.dk/n-scale/stnd/stnd1-e.htm", "license": "secondary web page; values cited"},
  "unsourced.common-knowledge": {"org": "none", "doc": "No primary source recorded yet", "revision": "n/a", "url": "", "license": "n/a"}
}
```

- [ ] **Step 6: Write `engineering-data/standards/nmra_s3_2_web2014.json`** (HO and N rows; values from research §04 table, confidence H; `mm` = inches × 25.4)

```json
{
  "rule_set": {"id": "nmra.s-3.2.web2014", "kind": "track", "body": "NMRA", "source_id": "nmra.s-3.2.web2014"},
  "datums": [
    {"id": "nmra.s32.ho.gauge", "quantity": "track_gauge", "applies_to": {"scale": "HO"}, "source_id": "nmra.s-3.2.web2014", "locator": "Table, HO row, G", "original_units": "in", "original": {"min": 0.649, "max": 0.672}, "published_mm": {"min": 16.5, "max": 17.1}, "mm": {"min": 16.4846, "max": 17.0688}, "confidence": "H", "verification": "extracted_unverified", "date_verified": null},
    {"id": "nmra.s32.ho.check_gauge", "quantity": "check_gauge", "applies_to": {"scale": "HO"}, "source_id": "nmra.s-3.2.web2014", "locator": "Table, HO row, C", "original_units": "in", "original": {"min": 0.605}, "published_mm": {"min": 15.4}, "mm": {"min": 15.367}, "confidence": "H", "verification": "extracted_unverified", "date_verified": null},
    {"id": "nmra.s32.ho.span", "quantity": "span", "applies_to": {"scale": "HO"}, "source_id": "nmra.s-3.2.web2014", "locator": "Table, HO row, S", "original_units": "in", "original": {"max": 0.564}, "published_mm": {"max": 14.3}, "mm": {"max": 14.3256}, "confidence": "H", "verification": "extracted_unverified", "date_verified": null},
    {"id": "nmra.s32.ho.flangeway", "quantity": "flangeway_width", "applies_to": {"scale": "HO"}, "source_id": "nmra.s-3.2.web2014", "locator": "Table, HO row, F", "original_units": "in", "original": {"max": 0.050}, "published_mm": {"max": 1.27}, "mm": {"max": 1.27}, "confidence": "H", "verification": "extracted_unverified", "date_verified": null},
    {"id": "nmra.s32.ho.flangeway_depth", "quantity": "flangeway_depth", "applies_to": {"scale": "HO"}, "source_id": "nmra.s-3.2.web2014", "locator": "Table, HO row, H", "original_units": "in", "original": {"min": 0.028}, "published_mm": {"min": 0.71}, "mm": {"min": 0.7112}, "confidence": "H", "verification": "extracted_unverified", "date_verified": null},
    {"id": "nmra.s32.n.gauge", "quantity": "track_gauge", "applies_to": {"scale": "N"}, "source_id": "nmra.s-3.2.web2014", "locator": "Table, N row, G", "original_units": "in", "original": {"min": 0.353, "max": 0.367}, "published_mm": {"min": 8.97, "max": 9.32}, "mm": {"min": 8.9662, "max": 9.3218}, "confidence": "H", "verification": "extracted_unverified", "date_verified": null},
    {"id": "nmra.s32.n.check_gauge", "quantity": "check_gauge", "applies_to": {"scale": "N"}, "source_id": "nmra.s-3.2.web2014", "locator": "Table, N row, C", "original_units": "in", "original": {"min": 0.323}, "published_mm": {"min": 8.20}, "mm": {"min": 8.2042}, "confidence": "H", "verification": "extracted_unverified", "date_verified": null},
    {"id": "nmra.s32.n.span", "quantity": "span", "applies_to": {"scale": "N"}, "source_id": "nmra.s-3.2.web2014", "locator": "Table, N row, S", "original_units": "in", "original": {"max": 0.296}, "published_mm": {"max": 7.52}, "mm": {"max": 7.5184}, "confidence": "H", "verification": "extracted_unverified", "date_verified": null},
    {"id": "nmra.s32.n.flangeway", "quantity": "flangeway_width", "applies_to": {"scale": "N"}, "source_id": "nmra.s-3.2.web2014", "locator": "Table, N row, F", "original_units": "in", "original": {"max": 0.0303}, "published_mm": {"max": 0.7684}, "mm": {"max": 0.76962}, "confidence": "H", "verification": "extracted_unverified", "date_verified": null, "notes": "RT-001: inch→mm gives 0.76962, published 0.7684; audit() must report this, not fix it"},
    {"id": "nmra.s32.n.flangeway_depth", "quantity": "flangeway_depth", "applies_to": {"scale": "N"}, "source_id": "nmra.s-3.2.web2014", "locator": "Table, N row, H", "original_units": "in", "original": {"min": 0.022}, "published_mm": {"min": 0.56}, "mm": {"min": 0.5588}, "confidence": "H", "verification": "extracted_unverified", "date_verified": null}
  ]
}
```

`verification` is `extracted_unverified` (not `verified_primary`) because the values came through the research report, not a reading of the PDF in this project. `date_verified` stays null until someone checks the PDF.

- [ ] **Step 7: Write `engineering-data/wheel-profiles/nem310_2009.json`** (9 and 16.5 mm rows, research §04, conf H, units mm)

```json
{
  "rule_set": {"id": "morop.nem310.2009", "kind": "wheel", "body": "MOROP", "source_id": "morop.nem310.2009"},
  "datums": [
    {"id": "nem310.g16_5.K", "quantity": "wheel_check_gauge", "applies_to": {"scale": "H0", "gauge_mm": 16.5}, "source_id": "morop.nem310.2009", "locator": "Table, 16.5 row, K", "original_units": "mm", "original": {"min": 15.1, "max": 15.3}, "mm": {"min": 15.1, "max": 15.3}, "confidence": "H", "verification": "extracted_unverified", "date_verified": null},
    {"id": "nem310.g16_5.B", "quantity": "back_to_back", "applies_to": {"scale": "H0", "gauge_mm": 16.5}, "source_id": "morop.nem310.2009", "locator": "Table, 16.5 row, B", "original_units": "mm", "original": {"min": 14.4, "max": 14.6}, "mm": {"min": 14.4, "max": 14.6}, "confidence": "H", "verification": "extracted_unverified", "date_verified": null},
    {"id": "nem310.g16_5.N", "quantity": "wheel_width", "applies_to": {"scale": "H0", "gauge_mm": 16.5}, "source_id": "morop.nem310.2009", "locator": "Table, 16.5 row, N", "original_units": "mm", "original": {"min": 2.7, "max": 2.9}, "mm": {"min": 2.7, "max": 2.9}, "confidence": "H", "verification": "extracted_unverified", "date_verified": null},
    {"id": "nem310.g16_5.D", "quantity": "flange_height", "applies_to": {"scale": "H0", "gauge_mm": 16.5}, "source_id": "morop.nem310.2009", "locator": "Table, 16.5 row, D", "original_units": "mm", "original": {"min": 0.6, "max": 1.2}, "mm": {"min": 0.6, "max": 1.2}, "confidence": "H", "verification": "extracted_unverified", "date_verified": null},
    {"id": "nem310.g9.K", "quantity": "wheel_check_gauge", "applies_to": {"scale": "N", "gauge_mm": 9}, "source_id": "morop.nem310.2009", "locator": "Table, 9 row, K", "original_units": "mm", "original": {"min": 7.9, "max": 8.1}, "mm": {"min": 7.9, "max": 8.1}, "confidence": "H", "verification": "extracted_unverified", "date_verified": null},
    {"id": "nem310.g9.B", "quantity": "back_to_back", "applies_to": {"scale": "N", "gauge_mm": 9}, "source_id": "morop.nem310.2009", "locator": "Table, 9 row, B", "original_units": "mm", "original": {"min": 7.4, "max": 7.6}, "mm": {"min": 7.4, "max": 7.6}, "confidence": "H", "verification": "extracted_unverified", "date_verified": null},
    {"id": "nem310.g9.N", "quantity": "wheel_width", "applies_to": {"scale": "N", "gauge_mm": 9}, "source_id": "morop.nem310.2009", "locator": "Table, 9 row, N", "original_units": "mm", "original": {"min": 2.0, "max": 2.2}, "mm": {"min": 2.0, "max": 2.2}, "confidence": "H", "verification": "extracted_unverified", "date_verified": null},
    {"id": "nem310.g9.D", "quantity": "flange_height", "applies_to": {"scale": "N", "gauge_mm": 9}, "source_id": "morop.nem310.2009", "locator": "Table, 9 row, D", "original_units": "mm", "original": {"min": 0.5, "max": 0.9}, "mm": {"min": 0.5, "max": 0.9}, "confidence": "H", "verification": "extracted_unverified", "date_verified": null}
  ]
}
```

- [ ] **Step 8: Write `engineering-data/standards/nem110_n_secondary.json`** (NEM N track via Danish secondary source, research §04, conf M)

```json
{
  "rule_set": {"id": "secondary.nem110.n", "kind": "track", "body": "MOROP (via secondary)", "source_id": "secondary.modelbaneteknik.n"},
  "datums": [
    {"id": "nem110sec.n.gauge", "quantity": "track_gauge", "applies_to": {"scale": "N", "gauge_mm": 9}, "source_id": "secondary.modelbaneteknik.n", "locator": "N track table, G", "original_units": "mm", "original": {"min": 9.0, "max": 9.3}, "mm": {"min": 9.0, "max": 9.3}, "confidence": "M", "verification": "secondary", "date_verified": null, "notes": "RT-005"},
    {"id": "nem110sec.n.check_gauge", "quantity": "check_gauge", "applies_to": {"scale": "N", "gauge_mm": 9}, "source_id": "secondary.modelbaneteknik.n", "locator": "N track table, C", "original_units": "mm", "original": {"min": 8.1}, "mm": {"min": 8.1}, "confidence": "M", "verification": "secondary", "date_verified": null},
    {"id": "nem110sec.n.span", "quantity": "span", "applies_to": {"scale": "N", "gauge_mm": 9}, "source_id": "secondary.modelbaneteknik.n", "locator": "N track table, S", "original_units": "mm", "original": {"max": 7.3}, "mm": {"max": 7.3}, "confidence": "M", "verification": "secondary", "date_verified": null},
    {"id": "nem110sec.n.flangeway", "quantity": "flangeway_width", "applies_to": {"scale": "N", "gauge_mm": 9}, "source_id": "secondary.modelbaneteknik.n", "locator": "N track table, F", "original_units": "mm", "original": {"max": 1.0}, "mm": {"max": 1.0}, "confidence": "M", "verification": "secondary", "date_verified": null},
    {"id": "nem110sec.n.flangeway_depth", "quantity": "flangeway_depth", "applies_to": {"scale": "N", "gauge_mm": 9}, "source_id": "secondary.modelbaneteknik.n", "locator": "N track table, H", "original_units": "mm", "original": {"min": 0.9}, "mm": {"min": 0.9}, "confidence": "M", "verification": "secondary", "date_verified": null}
  ]
}
```

- [ ] **Step 9: Write `engineering-data/rail-profiles/nmra_rp15_1.json`** (codes 100, 83, 70, 55, 40 from research §02; A and C confidence H; B, D, F, H, R letter meaning unverified → RT-002)

```json
{
  "rule_set": {"id": "nmra.rp-15.1", "kind": "rail_profile", "body": "NMRA", "source_id": "nmra.rp-15.1"},
  "letter_semantics": {"A": {"meaning": "rail height", "confidence": "H"}, "C": {"meaning": "railhead width", "confidence": "H"},
                       "B": {"meaning": "unverified (assumed foot width)", "confidence": "M"},
                       "D": {"meaning": "unverified", "confidence": "M"}, "F": {"meaning": "unverified", "confidence": "M"},
                       "H": {"meaning": "unverified", "confidence": "M"}, "R": {"meaning": "unverified", "confidence": "M"}},
  "profiles": [
    {"id": "nmra-rp15.1-code100", "code": 100, "in": {"A": 0.100, "B": 0.090, "C": 0.045, "D": 0.018, "F": 0.030, "H": 0.023, "R": 0.006}},
    {"id": "nmra-rp15.1-code83",  "code": 83,  "in": {"A": 0.083, "B": 0.080, "C": 0.040, "D": 0.016, "F": 0.027, "H": 0.020, "R": 0.005}},
    {"id": "nmra-rp15.1-code70",  "code": 70,  "in": {"A": 0.070, "B": 0.070, "C": 0.035, "D": 0.014, "F": 0.023, "H": 0.017, "R": 0.004}},
    {"id": "nmra-rp15.1-code55",  "code": 55,  "in": {"A": 0.055, "B": 0.055, "C": 0.028, "D": 0.011, "F": 0.018, "H": 0.014, "R": 0.004}},
    {"id": "nmra-rp15.1-code40",  "code": 40,  "in": {"A": 0.040, "B": 0.040, "C": 0.020, "D": 0.008, "F": 0.013, "H": 0.010, "R": 0.003}}
  ],
  "locator": "Table 1 (nominal dimensions only; no web thickness)",
  "confidence_values": "H",
  "verification": "extracted_unverified"
}
```

Registry converts every letter to mm (`× 25.4`) at load time and exposes `{"height_mm": A, "head_width_mm": C, "foot_width_mm": B, "foot_width_semantics_confidence": "M"}`.

- [ ] **Step 10: Write `engineering-data/schemas/scale.v1.json` and `engineering-data/scales/scales.v1.json`**

Schema:
```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "railwaffle/scale.v1",
  "type": "object",
  "required": ["id", "label", "body", "ratio", "model_gauge_mm", "prototype_gauge_mm", "track_rule_set", "provenance"],
  "properties": {
    "id": {"type": "string"}, "label": {"type": "string"}, "body": {"type": "string"},
    "ratio": {"type": "number", "exclusiveMinimum": 1},
    "model_gauge_mm": {"type": "number", "exclusiveMinimum": 0},
    "prototype_gauge_mm": {"type": ["number", "null"]},
    "track_rule_set": {"type": ["string", "null"]},
    "wheel_rule_set": {"type": ["string", "null"]},
    "min_radius_floor_mm": {"type": ["number", "null"]},
    "experimental_defaults": {"type": "object"},
    "provenance": {"type": "object", "required": ["ratio", "model_gauge", "prototype_gauge"]}
  }
}
```

Data (`experimental_defaults` are owner-overridable starting values, explicitly NOT standards — RT-004):
```json
[
  {"id": "nmra-ho", "label": "HO (NMRA, 1:87.1)", "body": "NMRA", "ratio": 87.0857, "model_gauge_mm": 16.5, "prototype_gauge_mm": 1435,
   "track_rule_set": "nmra.s-3.2.web2014", "wheel_rule_set": null, "min_radius_floor_mm": 356,
   "experimental_defaults": {"sleeper_length_mm": 30.0, "sleeper_width_mm": 2.5, "sleeper_thickness_mm": 2.0, "sleeper_spacing_mm": 6.5, "base_thickness_mm": 1.2, "base_width_mm": 22.0, "rail_profile": "nmra-rp15.1-code83", "seat_clearance_mm": 0.10, "shoulder_height_mm": 0.6, "shoulder_width_mm": 0.8},
   "provenance": {"ratio": "nmra.s-1.2 (3.5 mm/ft = 1:87.0857), conf M", "model_gauge": "nmra.s-3.2.web2014 G min published 16.5", "prototype_gauge": "unsourced.common-knowledge (RT-007)", "min_radius_floor": "RP-11 smallest HO class 356 mm via research §06, conf M (RT-008)"}},
  {"id": "nem-h0", "label": "H0 (NEM, 1:87)", "body": "MOROP", "ratio": 87, "model_gauge_mm": 16.5, "prototype_gauge_mm": 1435,
   "track_rule_set": null, "wheel_rule_set": "morop.nem310.2009", "min_radius_floor_mm": null,
   "experimental_defaults": {"sleeper_length_mm": 30.0, "sleeper_width_mm": 2.5, "sleeper_thickness_mm": 2.0, "sleeper_spacing_mm": 6.5, "base_thickness_mm": 1.2, "base_width_mm": 22.0, "rail_profile": "nmra-rp15.1-code83", "seat_clearance_mm": 0.10, "shoulder_height_mm": 0.6, "shoulder_width_mm": 0.8},
   "provenance": {"ratio": "morop.nem010.2011 conf H", "model_gauge": "morop.nem010.2011 conf H", "prototype_gauge": "unsourced.common-knowledge (RT-007)", "track_rules": "NEM 110 H0 row unresolved (research §04) → none loaded"}},
  {"id": "nmra-n", "label": "N (NMRA, 1:160)", "body": "NMRA", "ratio": 160, "model_gauge_mm": 9.0, "prototype_gauge_mm": 1435,
   "track_rule_set": "nmra.s-3.2.web2014", "wheel_rule_set": null, "min_radius_floor_mm": 191,
   "experimental_defaults": {"sleeper_length_mm": 16.0, "sleeper_width_mm": 1.6, "sleeper_thickness_mm": 1.5, "sleeper_spacing_mm": 3.8, "base_thickness_mm": 1.0, "base_width_mm": 12.0, "rail_profile": "nmra-rp15.1-code55", "seat_clearance_mm": 0.10, "shoulder_height_mm": 0.45, "shoulder_width_mm": 0.7},
   "provenance": {"ratio": "RP-15.1 Table 2 header via research §01, conf H", "model_gauge": "nominal 9 mm; S-3.2 G min is 8.97 (published)", "prototype_gauge": "unsourced.common-knowledge (RT-007)", "min_radius_floor": "RP-11 N range floor 191 mm via research §06, conf M (RT-008)"}},
  {"id": "nem-n", "label": "N (NEM, 1:160)", "body": "MOROP", "ratio": 160, "model_gauge_mm": 9.0, "prototype_gauge_mm": 1435,
   "track_rule_set": "secondary.nem110.n", "wheel_rule_set": "morop.nem310.2009", "min_radius_floor_mm": null,
   "experimental_defaults": {"sleeper_length_mm": 16.0, "sleeper_width_mm": 1.6, "sleeper_thickness_mm": 1.5, "sleeper_spacing_mm": 3.8, "base_thickness_mm": 1.0, "base_width_mm": 12.0, "rail_profile": "nmra-rp15.1-code55", "seat_clearance_mm": 0.10, "shoulder_height_mm": 0.45, "shoulder_width_mm": 0.7},
   "provenance": {"ratio": "morop.nem010.2011 conf H", "model_gauge": "morop.nem010.2011 conf H", "prototype_gauge": "unsourced.common-knowledge (RT-007)"}}
]
```

- [ ] **Step 11: Write the failing tests `core/tests/data/test_registry.py`**

```python
import json
import pytest
from railwaffle.data.registry import Registry


@pytest.fixture(scope="module")
def reg():
    return Registry.load()


def test_all_datasets_schema_valid_and_unique_ids(reg):
    assert len(reg.datums) == len(set(reg.datums))
    assert {"nmra-ho", "nem-h0", "nmra-n", "nem-n"} <= set(reg.scales)


def test_every_datum_has_known_source(reg):
    for d in reg.datums.values():
        assert d["source_id"] in reg.sources, d["id"]


def test_inch_values_normalised_exactly(reg):
    for d in reg.datums.values():
        if d["original_units"] == "in":
            for k, v in d["original"].items():
                assert d["mm"][k] == pytest.approx(v * 25.4, abs=1e-4), (d["id"], k)


def test_min_le_max(reg):
    for d in reg.datums.values():
        r = d["mm"]
        if "min" in r and "max" in r:
            assert r["min"] <= r["max"], d["id"]


def test_audit_reports_n_flangeway_discrepancy_without_fixing(reg):
    issues = reg.audit()
    hit = [i for i in issues if i["datum_id"] == "nmra.s32.n.flangeway"]
    assert hit and hit[0]["kind"] == "published_mm_mismatch"
    assert reg.datum("nmra.s32.n.flangeway")["mm"]["max"] == pytest.approx(0.76962)


def test_nmra_and_nem_rule_sets_not_merged(reg):
    nmra = reg.track_rules("nmra.s-3.2.web2014")
    nem = reg.track_rules("secondary.nem110.n")
    assert nmra["N"]["check_gauge"]["id"].startswith("nmra.")
    assert nem["N"]["check_gauge"]["id"].startswith("nem110sec.")


def test_rail_profile_converted_and_semantics_flagged(reg):
    p = reg.rail_profiles["nmra-rp15.1-code83"]
    assert p["height_mm"] == pytest.approx(2.1082)
    assert p["head_width_mm"] == pytest.approx(1.016)
    assert p["foot_width_semantics_confidence"] == "M"


def test_ho_ratios_kept_distinct(reg):
    assert reg.scales["nmra-ho"]["ratio"] == pytest.approx(87.0857)
    assert reg.scales["nem-h0"]["ratio"] == 87


def test_bad_datum_rejected(tmp_path):
    import shutil
    from railwaffle import REPO_ROOT
    root = tmp_path / "engineering-data"
    shutil.copytree(REPO_ROOT / "engineering-data", root)
    f = root / "standards" / "nmra_s3_2_web2014.json"
    data = json.loads(f.read_text())
    del data["datums"][0]["source_id"]
    f.write_text(json.dumps(data))
    with pytest.raises(ValueError, match="source_id"):
        Registry.load(root)
```

- [ ] **Step 12: Run — expect FAIL** `cd F:\Tools\RailWaffle\core; uv run pytest tests/data -v` → `ModuleNotFoundError: railwaffle.data.registry`.

- [ ] **Step 13: Write `core/src/railwaffle/data/registry.py`** (and empty `data/__init__.py`)

```python
import json
from dataclasses import dataclass, field
from pathlib import Path

from jsonschema import Draft202012Validator

from railwaffle import REPO_ROOT
from railwaffle.logs import get_logger, log_event

_log = get_logger("data")
IN = 25.4


def _read(p: Path):
    return json.loads(p.read_text(encoding="utf-8"))


@dataclass
class Registry:
    root: Path
    sources: dict = field(default_factory=dict)
    datums: dict = field(default_factory=dict)
    rule_sets: dict = field(default_factory=dict)
    scales: dict = field(default_factory=dict)
    rail_profiles: dict = field(default_factory=dict)

    @classmethod
    def load(cls, root: Path | None = None) -> "Registry":
        root = Path(root or REPO_ROOT / "engineering-data")
        reg = cls(root=root)
        datum_v = Draft202012Validator(_read(root / "schemas" / "datum.v1.json"))
        scale_v = Draft202012Validator(_read(root / "schemas" / "scale.v1.json"))
        reg.sources = _read(root / "references" / "sources.json")

        for folder in ("standards", "wheel-profiles"):
            for f in sorted((root / folder).glob("*.json")):
                doc = _read(f)
                rs = doc["rule_set"]
                reg.rule_sets[rs["id"]] = rs
                for d in doc["datums"]:
                    errs = sorted(datum_v.iter_errors(d), key=str)
                    if errs:
                        raise ValueError(f"{f.name}: {d.get('id')}: {errs[0].message}")
                    if d["id"] in reg.datums:
                        raise ValueError(f"duplicate datum id {d['id']}")
                    d["rule_set"] = rs["id"]
                    reg.datums[d["id"]] = d

        for f in sorted((root / "rail-profiles").glob("*.json")):
            doc = _read(f)
            reg.rule_sets[doc["rule_set"]["id"]] = doc["rule_set"]
            for p in doc["profiles"]:
                mm = {k: v * IN for k, v in p["in"].items()}
                reg.rail_profiles[p["id"]] = {
                    "id": p["id"], "code": p["code"], "source_id": doc["rule_set"]["source_id"],
                    "height_mm": mm["A"], "head_width_mm": mm["C"], "foot_width_mm": mm["B"],
                    "foot_width_semantics_confidence": doc["letter_semantics"]["B"]["confidence"],
                    "letters_mm": mm, "verification": doc["verification"], "kind": "standard",
                }

        for s in _read(root / "scales" / "scales.v1.json"):
            errs = sorted(scale_v.iter_errors(s), key=str)
            if errs:
                raise ValueError(f"scale {s.get('id')}: {errs[0].message}")
            reg.scales[s["id"]] = s

        log_event(_log, "registry_loaded", root=str(root), datums=len(reg.datums),
                  scales=len(reg.scales), rail_profiles=len(reg.rail_profiles))
        return reg

    def datum(self, datum_id: str) -> dict:
        return self.datums[datum_id]

    def value_mm(self, datum_id: str, which: str = "nominal") -> float | None:
        return self.datums[datum_id]["mm"].get(which)

    def _rules(self, rule_set_id: str) -> dict:
        out: dict = {}
        for d in self.datums.values():
            if d["rule_set"] == rule_set_id:
                out.setdefault(d["applies_to"]["scale"], {})[d["quantity"]] = d
        return out

    def track_rules(self, rule_set_id: str) -> dict:
        return self._rules(rule_set_id)

    def wheel_rules(self, rule_set_id: str) -> dict:
        return self._rules(rule_set_id)

    def audit(self) -> list[dict]:
        issues = []
        for d in self.datums.values():
            if d["original_units"] == "in" and "published_mm" in d:
                for k, v in d["original"].items():
                    pub = d["published_mm"].get(k)
                    if pub is None:
                        continue
                    decimals = len(repr(pub).split(".")[1]) if "." in repr(pub) else 0
                    if abs(round(v * IN, decimals) - pub) > 1e-9:
                        issues.append({"datum_id": d["id"], "kind": "published_mm_mismatch", "field": k,
                                       "computed_mm": v * IN, "published_mm": pub})
        return issues
```

The audit compares `inch×25.4` rounded to the published precision, so 16.4846→16.5 passes and 0.76962→0.7684 is reported.

- [ ] **Step 14: Run — expect PASS** `uv run pytest tests/data -v` → 9 passed. Also run `uv run python -c "from railwaffle.data.registry import Registry; print(Registry.load().audit())"` and paste the output into `docs/TEST_RESULTS.md`. If any audit entry other than `nmra.s32.n.flangeway` appears, add it to `RESEARCH_TASKS.md` — do not edit values to silence it.

- [ ] **Step 15: Commit**

```powershell
cd F:\Tools\RailWaffle; git add -A; git commit -m "feat(data): provenance-tagged engineering registry with schema validation

Datasets missing a source, with duplicate ids or bad units are now refused at load.
Unit-conversion audit reports the S-3.2 N flangeway discrepancy (RT-001) instead of hiding it."
```

---

### Task 3: Wheel/track compatibility rules, with the report's matrix re-derived rule by rule

**Files:**
- Create: `core/src/railwaffle/engineering/__init__.py` (empty), `core/src/railwaffle/engineering/compat.py`
- Test: `core/tests/unit/test_compat.py`

**Interfaces:**
- Consumes: `Registry.track_rules(rule_set_id) -> {scale: {quantity: datum}}`, `Registry.wheel_rules(rule_set_id)` (Task 2).
- Produces: `check_wheel_on_track(reg, wheel_rule_set: str, wheel_scale: str, track_rule_set: str, track_scale: str) -> dict` returning `{"verdict": "compatible" | "risk" | "incompatible" | "insufficient_data", "rules": [...], "min_confidence": "H"|"M"|"L"|None}`; each rule dict has `rule, passed (bool|None), lhs_mm, rhs_mm, inputs (datum ids), finding_class, explanation`.

Rules come from research §04 "Compatibility rules (formalised)" and NEM 310 note 3. The failure classes are RailWaffle's own classification, recorded as D-10:

| Rule | Test | Class on failure |
|---|---|---|
| R1 check gauge | `K_max(W) ≤ C_min(T)` | confirmed_incompatibility |
| R2 back-to-back vs span | `B_min(W) ≥ S_max(T)` | confirmed_incompatibility |
| R3 flange depth | `D_max(W) ≤ H_min(T)` | elevated_risk |
| R4 tread support | `N_min(W) ≥ 2·F_max(T)` | elevated_risk |
| R5 no drop-in | `K_min(W) + N_min(W) > G_max(T)` | confirmed_incompatibility |

A missing input gives `passed=None` and verdict `insufficient_data`, unless another rule has already failed with `confirmed_incompatibility`.

Hand-checked expectations, recomputed for this plan from the Task 2 data rather than copied from the report:
- NEM 310 16.5 on NMRA S-3.2 HO: R1 15.3 ≤ 15.367 ✓; R2 14.4 ≥ 14.3256 ✓; **R3 1.2 ≤ 0.7112 ✗**; R4 2.7 ≥ 2.54 ✓; R5 17.8 > 17.0688 ✓ → **risk**. The research matrix labels this pairing "Pass" because it only applied R1/R2. This test pins the disagreement (spec §4: "Audit derived compatibility conclusions against every applicable rule").
- NEM 310 9 on NMRA S-3.2 N: R1 8.1 ≤ 8.2042 ✓; **R2 7.4 ≥ 7.5184 ✗**; R3 0.9 ≤ 0.5588 ✗ → **incompatible**.
- NEM 310 9 on NEM N (secondary): R1 8.1 ≤ 8.1 ✓; R2 7.4 ≥ 7.3 ✓; R3 0.9 ≤ 0.9 ✓; R4 2.0 ≥ 2.0 ✓; R5 9.9 > 9.3 ✓ → **compatible**, but every track-side input is confidence M, so the result carries `min_confidence: "M"`.

- [ ] **Step 1: Write the failing test `core/tests/unit/test_compat.py`**

```python
import pytest
from railwaffle.data.registry import Registry
from railwaffle.engineering.compat import check_wheel_on_track


@pytest.fixture(scope="module")
def reg():
    return Registry.load()


def _rule(res, name):
    return next(r for r in res["rules"] if r["rule"] == name)


def test_nem_h0_wheels_on_nmra_ho_is_risk_not_pass(reg):
    res = check_wheel_on_track(reg, "morop.nem310.2009", "H0", "nmra.s-3.2.web2014", "HO")
    assert res["verdict"] == "risk"
    assert _rule(res, "R1")["passed"] and _rule(res, "R2")["passed"]
    r3 = _rule(res, "R3")
    assert r3["passed"] is False and r3["finding_class"] == "elevated_risk"
    assert r3["lhs_mm"] == pytest.approx(1.2) and r3["rhs_mm"] == pytest.approx(0.7112)


def test_nem_n_wheels_on_nmra_n_is_incompatible(reg):
    res = check_wheel_on_track(reg, "morop.nem310.2009", "N", "nmra.s-3.2.web2014", "N")
    assert res["verdict"] == "incompatible"
    assert _rule(res, "R2")["passed"] is False


def test_nem_n_wheels_on_nem_n_secondary_is_compatible_with_confidence_m(reg):
    res = check_wheel_on_track(reg, "morop.nem310.2009", "N", "secondary.nem110.n", "N")
    assert res["verdict"] == "compatible"
    assert res["min_confidence"] == "M"


def test_missing_values_give_insufficient_data(reg):
    res = check_wheel_on_track(reg, "morop.nem310.2009", "H0", "secondary.nem110.n", "N")
    assert res["verdict"] == "insufficient_data"
```

- [ ] **Step 2: Run, expect FAIL:** `cd F:\Tools\RailWaffle\core; uv run pytest tests/unit/test_compat.py -v` → ModuleNotFoundError.

- [ ] **Step 3: Implement `core/src/railwaffle/engineering/compat.py`**

```python
from railwaffle.data.registry import Registry

_CONF_ORDER = {"H": 2, "M": 1, "L": 0}


def _get(rules: dict, quantity: str, which: str):
    d = rules.get(quantity)
    if d is None or which not in d["mm"]:
        return None, None
    return d["mm"][which], d


def check_wheel_on_track(reg: Registry, wheel_rule_set: str, wheel_scale: str,
                         track_rule_set: str, track_scale: str) -> dict:
    w = reg.wheel_rules(wheel_rule_set).get(wheel_scale, {})
    t = reg.track_rules(track_rule_set).get(track_scale, {})
    specs = [
        ("R1", ("wheel_check_gauge", "max"), ("check_gauge", "min"), lambda a, b: a <= b,
         "confirmed_incompatibility", "Wheel check gauge must not exceed track check gauge, or the wheel strikes the frog point."),
        ("R2", ("back_to_back", "min"), ("span", "max"), lambda a, b: a >= b,
         "confirmed_incompatibility", "Back-to-back must clear the guard/wing span, or the wheelset binds."),
        ("R3", ("flange_height", "max"), ("flangeway_depth", "min"), lambda a, b: a <= b,
         "elevated_risk", "A flange deeper than the flangeway may ride on the flangeway floor, chairs or spikes."),
        ("R4", ("wheel_width", "min"), ("flangeway_width", "max"), lambda a, b: a >= 2 * b,
         "elevated_risk", "The tread must span twice the flangeway to stay supported across the frog gap."),
    ]
    results, confs = [], []
    for name, (wq, ww), (tq, tw), ok, cls, why in specs:
        a, da = _get(w, wq, ww)
        b, db = _get(t, tq, tw)
        passed = None if a is None or b is None else bool(ok(a, b))
        rhs = None if b is None else (2 * b if name == "R4" else b)
        confs += [d["confidence"] for d in (da, db) if d]
        results.append({"rule": name, "passed": passed, "lhs_mm": a, "rhs_mm": rhs,
                        "inputs": [d["id"] for d in (da, db) if d], "finding_class": cls, "explanation": why})

    k, dk = _get(w, "wheel_check_gauge", "min")
    n, dn = _get(w, "wheel_width", "min")
    g, dg = _get(t, "track_gauge", "max")
    passed = None if None in (k, n, g) else (k + n) > g
    results.append({"rule": "R5", "passed": passed, "lhs_mm": None if passed is None else k + n, "rhs_mm": g,
                    "inputs": [d["id"] for d in (dk, dn, dg) if d], "finding_class": "confirmed_incompatibility",
                    "explanation": "Check gauge plus wheel width must exceed the maximum track gauge, or the wheelset can drop between the rails."})

    failed = [r for r in results if r["passed"] is False]
    if any(r["finding_class"] == "confirmed_incompatibility" for r in failed):
        verdict = "incompatible"
    elif any(r["passed"] is None for r in results):
        verdict = "insufficient_data"
    elif failed:
        verdict = "risk"
    else:
        verdict = "compatible"
    min_conf = min(confs, key=_CONF_ORDER.get) if confs else None
    return {"verdict": verdict, "rules": results, "min_confidence": min_conf,
            "wheel_rule_set": wheel_rule_set, "track_rule_set": track_rule_set}
```

- [ ] **Step 4: Run, expect PASS:** `uv run pytest tests/unit/test_compat.py -v` → 4 passed.

- [ ] **Step 5: Record** D-10 (rule classes) in `DECISION_REGISTER.md`. Add to `KNOWN_ISSUES.md`: "Research §04 matrix row 'NEM 310 H0 / NMRA S-3.2 HO = Pass' ignores R3; RailWaffle reports risk."

- [ ] **Step 6: Commit**

```powershell
git add -A; git commit -m "feat(engineering): wheel/track compatibility rules R1-R5

A wheelset/track pairing that fails any rule is no longer reported as compatible;
the research report's 'Pass' for NEM H0 on NMRA HO is now flagged as risk (R3)."
```

---

### Task 4: M0 geometry-stack experiment (build123d vs CadQuery vs Manifold, export, independent reopen)

**Files:**
- Create: `core/bench/geometry_stack.py`, `docs/Experiments/EXP-001-geometry-stack.md`, `docs/Experiments/EXP-001-results.json` (generated)

**Interfaces:** Produces decision D-11, `STL_BACKEND ∈ {"manifold", "build123d"}`, which Task 9 consumes.

Test object: a 200 mm straight base made of 31 sleepers (30 × 2.5 × 2 mm at 6.5 mm pitch) sitting on a 200 × 22 × 1.2 mm strip. Analytic volume (sleepers sit on top of the strip, so there is no overlap): `200·22·1.2 + 31·30·2.5·2 = 5280 + 4650 = 9930 mm³`. Bounding box: X 200 (first and last sleeper centres at ±97.5, so sleeper edges at ±98.75 stay inside the strip's ±100), Y 30, Z 3.2.

- [ ] **Step 1: Write `core/bench/geometry_stack.py`**

```python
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
    res = {"analytic_volume": ANALYTIC, "expected_bbox": [L, SL, T + ST]}
    for name, fn in (("build123d", b123d), ("cadquery", cadquery), ("manifold", manifold)):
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
```

The method names `Manifold.cube(...)`, `Manifold.batch_boolean`, `OpType.Add` and `to_mesh().vert_properties/tri_verts` must be checked against the installed manifold3d before running: `uv run python -c "import manifold3d, inspect; print(manifold3d.__version__); print([n for n in dir(manifold3d.Manifold) if not n.startswith('_')])"`. If a name differs, fix the script and say so in EXP-001.

- [ ] **Step 2: Run it three times and keep the third result** (the first run includes import warm-up)

```powershell
cd F:\Tools\RailWaffle\core
uv run --with cadquery python bench/geometry_stack.py > ..\docs\Experiments\EXP-001-results.json
```

Expected: build123d and manifold volumes = 9930 ± 0.1; trimesh `watertight: true`, bbox ≈ [200, 30, 3.2] ± 0.05; STEP reimport bbox the same. If CadQuery fails to install, record the error: it is being evaluated, not adopted.

- [ ] **Step 3: Read the SolidCraft `eval` output** in the JSON. Write down which keys it reports (volume? bbox?) and whether its numbers match 9930 / [200, 30, 3.2]. It is the first reader of our STEP that is not built on OCCT.

- [ ] **Step 4: Write `docs/Experiments/EXP-001-geometry-stack.md`** with the spec §31 headings (Objective, Hypothesis, Approach, Implementation, Test conditions, Results with the measured numbers pasted, What worked, What failed, Limitations, Next action). Apply this decision rule for D-11 to the measured numbers: STEP always comes from build123d. STL comes from manifold if its build is at least 5× faster than build123d's and both volumes match the analytic value within 0.1 %; otherwise STL also comes from build123d. CadQuery is adopted only if it passed something build123d failed. Record D-11 with the numbers in `DECISION_REGISTER.md`.

- [ ] **Step 5: Commit**

```powershell
git add -A; git commit -m "exp(M0): EXP-001 geometry stack benchmark with independent reopen

The backend choice (D-11) now rests on measured build time, volume and reopen checks rather than on the research recommendation."
```

---

### Task 5: SolidCraft 0.47 capability probe (CLI + MCP handshake)

**Files:**
- Create: `core/scripts/probe_solidcraft_mcp.py`, `docs/CAD_Integration/SolidCraft-0.47.md`

**Interfaces:** Documentation only; the Milestone 4 adapter is built from it.

- [ ] **Step 1: Capture CLI help for the subcommands the round-trip needs**

```powershell
$cli = "F:\SolidCraft\SolidCraft\solidcraft-cli.exe"
& $cli mcp --help > $env:TEMP\sc_mcp_help.txt 2>&1
& $cli commands > $env:TEMP\sc_commands.txt 2>&1
Get-Content $env:TEMP\sc_mcp_help.txt -TotalCount 60
```

If `mcp --help` is rejected, run `& $cli --help` and copy its `mcp` section instead.

- [ ] **Step 2: Write `core/scripts/probe_solidcraft_mcp.py`**

```python
"""Start `solidcraft-cli mcp` (headless, stdio), negotiate a protocol version and list tools. Prints JSON."""
import json
import subprocess
import sys
import threading

CLI = r"F:\SolidCraft\SolidCraft\solidcraft-cli.exe"
VERSIONS = ["2026-07-28", "2025-11-25", "2025-06-18"]


def rpc(proc, msg, expect_reply=True, timeout=20):
    proc.stdin.write(json.dumps(msg) + "\n")
    proc.stdin.flush()
    if not expect_reply:
        return None
    out = {}

    def read():
        while True:
            line = proc.stdout.readline()
            if not line:
                return
            try:
                obj = json.loads(line)
            except json.JSONDecodeError:
                continue
            if obj.get("id") == msg["id"]:
                out["r"] = obj
                return

    t = threading.Thread(target=read, daemon=True)
    t.start()
    t.join(timeout)
    return out.get("r", {"timeout": True})


def main():
    report = {"attempts": []}
    for v in VERSIONS:
        proc = subprocess.Popen([CLI, "mcp"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, text=True, encoding="utf-8")
        init = rpc(proc, {"jsonrpc": "2.0", "id": 1, "method": "initialize",
                          "params": {"protocolVersion": v, "capabilities": {},
                                     "clientInfo": {"name": "railwaffle-probe", "version": "0.1.0"}}})
        attempt = {"requested": v, "initialize": init}
        if "result" in init:
            rpc(proc, {"jsonrpc": "2.0", "method": "notifications/initialized"}, expect_reply=False)
            tools = rpc(proc, {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}})
            attempt["tool_names"] = [t["name"] for t in tools.get("result", {}).get("tools", [])]
        proc.kill()
        attempt["stderr_head"] = proc.stderr.read()[:1500]
        report["attempts"].append(attempt)
        if "result" in init:
            break
    json.dump(report, sys.stdout, indent=2)


if __name__ == "__main__":
    main()
```

- [ ] **Step 3: Run it:** `uv run python scripts/probe_solidcraft_mcp.py > $env:TEMP\sc_probe.json; Get-Content $env:TEMP\sc_probe.json`. Expected: one attempt succeeds and returns `result.protocolVersion` and a tool list. If every attempt times out, record that with the stderr and mark MCP "not verified"; file-based STEP exchange through `solidcraft-cli eval` is still covered by Task 4.

- [ ] **Step 4: Write `docs/CAD_Integration/SolidCraft-0.47.md`** containing: install path; version 0.47.0; the negotiated protocol version (actual); the actual tool names; which tools from the research §18 table are present or absent; CLI subcommands seen; whether `eval` measured our STEP correctly (from Task 4); the licence (MIT OR Apache-2.0, confirmed by reading the header of `F:\SolidCraft\SolidCraft\LICENSE-MIT`); and "Pinned tested version: 0.47.0". Add SolidCraft to `docs/LICENSES.md` as "external tool, not bundled".

- [ ] **Step 5: Close M0.** Fill the Evidence section of `docs/Milestones/M0.md` with the registry tests (Task 2), compat tests (Task 3), EXP-001 numbers (Task 4) and SolidCraft probe (Task 5). Tick an M0 acceptance line only where the evidence shows it. Update `KANBAN.md` and the `NEXT:` line (→ Task 6). Append the pytest summary to `TEST_RESULTS.md`.

- [ ] **Step 6: Commit**

```powershell
git add -A; git commit -m "docs(M0): SolidCraft 0.47 capability probe and M0 evidence

SolidCraft features are now recorded from the installed 0.47.0 binary, so research claims written against v0.22 are no longer relied on."
```

**Checkpoint:** stop and show the owner the M0 evidence (EXP-001 numbers, SolidCraft probe) before starting M1.

---

### Task 6: Path engine (lines, circular arcs, offsets) with recalculated reference cases

**Files:**
- Create: `core/src/railwaffle/geometry/__init__.py` (empty), `core/src/railwaffle/geometry/path.py`
- Create: `core/tests/reference_cases/horizontal.json`
- Test: `core/tests/geometry/test_path.py`

**Interfaces:**
- Produces `Pose(x, y, heading)` (heading in radians, 0 = +X).
- Produces `Line(length)` and `Arc(radius, angle)`, where `angle` is signed (+ = left). Both have `.length`, `.pose_at(s) -> Pose`, `.curvature -> float` (1/mm, + = left), `.offset_length(d) -> float` (d + = left of travel), `.offset_valid(max_abs_d, margin) -> bool`, `.chord`, `.sagitta`, `.tangent_length`.
- Produces `offset_point(pose, d) -> (x, y)`, `sagitta_from_chord(radius, chord)`, `radius_from_chord_sagitta(chord, sagitta)`.

Reference values were recomputed independently for this plan (spec §4). They agree with research §05:

| Case | Formula | Value |
|---|---|---|
| R315, 45° length | 315·π/4 | 247.4004 |
| chord | 2·315·sin 22.5° | 241.0906 |
| tangent length | 315·tan 22.5° | 130.4773 |
| sagitta of a 248 chord at R315 | 315 − √(315² − 124²) | 25.4331 |
| HO R457.2, 90°: centreline | 457.2·π/2 | 718.1680 |
| inner gauge line (d = 8.25) | 448.95·π/2 | 705.2090 |
| outer gauge line | 465.45·π/2 | 731.1272 |
| outer − inner | 16.5·π/2 | 25.9181 |

The research table rounds 705.21 to "705.22" and 731.13 to "731.14". Tests use the recomputed values at 1e-3 and assert the report's figures only to ±0.02 mm. Note the discrepancy in `KNOWN_ISSUES.md`.

- [ ] **Step 1: Write `core/tests/reference_cases/horizontal.json`**

```json
[
  {"id": "kato-r315-45", "radius": 315, "angle_deg": 45, "length": 247.4004, "chord": 241.0906, "tangent_length": 130.4773, "report": {"length": 247.40, "chord": 241.09, "tangent_length": 130.48}},
  {"id": "ho-457.2-90", "radius": 457.2, "angle_deg": 90, "gauge": 16.5, "length": 718.1680, "inner": 705.2090, "outer": 731.1272, "diff": 25.9181, "report": {"length": 718.18, "inner": 705.22, "outer": 731.14, "diff": 25.92}}
]
```

- [ ] **Step 2: Write the failing tests `core/tests/geometry/test_path.py`**

```python
import json
import math
from pathlib import Path

import pytest
from railwaffle.geometry.path import (Arc, Line, offset_point, radius_from_chord_sagitta,
                                      sagitta_from_chord)

CASES = {c["id"]: c for c in json.loads((Path(__file__).parents[1] / "reference_cases" / "horizontal.json").read_text())}


def test_kato_r315_45():
    c = CASES["kato-r315-45"]
    a = Arc(315, math.radians(45))
    assert a.length == pytest.approx(c["length"], abs=1e-3)
    assert a.chord == pytest.approx(c["chord"], abs=1e-3)
    assert a.tangent_length == pytest.approx(c["tangent_length"], abs=1e-3)
    for k in ("length", "chord", "tangent_length"):
        assert getattr(a, k) == pytest.approx(c["report"][k], abs=0.02)


def test_sagitta_and_caliper_radius_round_trip():
    s = sagitta_from_chord(315, 248)
    assert s == pytest.approx(25.4331, abs=1e-3)
    assert radius_from_chord_sagitta(248, s) == pytest.approx(315, abs=1e-9)


def test_ho_gauge_line_lengths():
    c = CASES["ho-457.2-90"]
    a = Arc(457.2, math.radians(90))
    inner, outer = a.offset_length(+c["gauge"] / 2), a.offset_length(-c["gauge"] / 2)
    assert a.length == pytest.approx(c["length"], abs=1e-3)
    assert inner == pytest.approx(c["inner"], abs=1e-3)
    assert outer == pytest.approx(c["outer"], abs=1e-3)
    assert outer - inner == pytest.approx(c["gauge"] * math.pi / 2, abs=1e-9)
    for k, v in (("inner", inner), ("outer", outer)):
        assert v == pytest.approx(c["report"][k], abs=0.02)


def test_left_arc_end_pose():
    a = Arc(100, math.pi / 2)
    p = a.pose_at(a.length)
    assert (p.x, p.y, p.heading) == pytest.approx((100, 100, math.pi / 2), abs=1e-9)
    assert a.curvature == pytest.approx(0.01)


def test_right_arc_mirrors_left():
    p = Arc(100, -math.pi / 2).pose_at(100 * math.pi / 2)
    assert (p.x, p.y, p.heading) == pytest.approx((100, -100, -math.pi / 2), abs=1e-9)
    assert Arc(100, -math.pi / 2).offset_length(+5) == pytest.approx(105 * math.pi / 2)


def test_line():
    l = Line(100)
    assert l.pose_at(40) == pytest.approx((40, 0, 0))
    assert l.offset_length(8) == 100 and l.curvature == 0 and l.offset_valid(1e6, 1)


def test_offset_point_is_left_normal():
    from railwaffle.geometry.path import Pose
    assert offset_point(Pose(0, 0, math.pi / 2), 2) == pytest.approx((-2, 0))


def test_offset_validity_boundary():
    a = Arc(16, 1.0)
    assert not a.offset_valid(15, margin=1.0)
    assert Arc(16.01, 1.0).offset_valid(15, margin=1.0)
```

- [ ] **Step 3: Run, expect FAIL:** `uv run pytest tests/geometry/test_path.py -v` → ModuleNotFoundError.

- [ ] **Step 4: Implement `core/src/railwaffle/geometry/path.py`**

```python
"""Plan-level track paths. Units: mm, radians. Start at origin heading +X; + angle/offset = left."""
import math
from dataclasses import dataclass
from typing import NamedTuple


class Pose(NamedTuple):
    x: float
    y: float
    heading: float


def offset_point(pose: Pose, d: float) -> tuple[float, float]:
    return (pose.x - d * math.sin(pose.heading), pose.y + d * math.cos(pose.heading))


def sagitta_from_chord(radius: float, chord: float) -> float:
    return radius - math.sqrt(radius * radius - (chord / 2) ** 2)


def radius_from_chord_sagitta(chord: float, sagitta: float) -> float:
    return chord * chord / (8 * sagitta) + sagitta / 2


@dataclass(frozen=True)
class Line:
    length: float
    curvature: float = 0.0

    def pose_at(self, s: float) -> Pose:
        return Pose(s, 0.0, 0.0)

    def offset_length(self, d: float) -> float:
        return self.length

    def offset_valid(self, max_abs_d: float, margin: float) -> bool:
        return True

    @property
    def chord(self) -> float:
        return self.length

    sagitta = 0.0
    tangent_length = 0.0


@dataclass(frozen=True)
class Arc:
    radius: float
    angle: float  # signed radians, + = left

    @property
    def sign(self) -> float:
        return 1.0 if self.angle >= 0 else -1.0

    @property
    def length(self) -> float:
        return self.radius * abs(self.angle)

    @property
    def curvature(self) -> float:
        return self.sign / self.radius

    def pose_at(self, s: float) -> Pose:
        t = s / self.radius
        return Pose(self.radius * math.sin(t), self.sign * self.radius * (1 - math.cos(t)), self.sign * t)

    def offset_length(self, d: float) -> float:
        return (self.radius - self.sign * d) * abs(self.angle)

    def offset_valid(self, max_abs_d: float, margin: float) -> bool:
        return self.radius - max_abs_d > margin

    @property
    def chord(self) -> float:
        return 2 * self.radius * math.sin(abs(self.angle) / 2)

    @property
    def sagitta(self) -> float:
        return self.radius * (1 - math.cos(abs(self.angle) / 2))

    @property
    def tangent_length(self) -> float:
        return self.radius * math.tan(abs(self.angle) / 2)
```

(`Line` gives `sagitta`/`tangent_length` as class constants 0.0; it compares equal to a tuple through `Pose` being a NamedTuple, which is what `test_line` relies on.)

- [ ] **Step 5: Run, expect PASS:** `uv run pytest tests/geometry/test_path.py -v` → 8 passed.

- [ ] **Step 6: Commit**

```powershell
git add -A; git commit -m "feat(geometry): line/arc path engine with offset validity

Offsets that would collapse inside a curve now return invalid instead of producing a self-crossing outline;
research reference cases are pinned to independently recomputed values."
```

---

### Task 7: Track generator — semantic track model (stations, gauge lines, endpoints, footprint)

**Files:**
- Create: `core/src/railwaffle/generators/__init__.py` (empty), `core/src/railwaffle/generators/track.py`
- Test: `core/tests/geometry/test_track_generator.py`

**Interfaces:**
- Consumes: `Registry` (Task 2), `Line`, `Arc`, `offset_point` (Task 6).
- Produces:
  - `class GeometryInvalid(Exception)` with attributes `rule_id, what, why, action`.
  - `resolve_params(reg, raw: dict) -> tuple[dict, dict, dict]`, returning `(params, scale, rail)`. `params` is the full parameter dict with defaults filled in; `params["experimental_fields"]` lists every value that came from `experimental_defaults` rather than from the user.
  - `generate(reg, raw: dict) -> dict` returning a `railwaffle/track_model.v1` dict with keys `schema, generator, param_hash, params, scale, rail, gauge_mm, centerline, rails, sleepers, endpoints, z, footprint, printed_bbox, assembly_bbox, seats`.
  - Raw parameter keys: `scale_id` ("nmra-ho" | "nem-h0" | "nmra-n" | "nem-n" | "custom"), `kind` ("straight" | "curve"), `length_mm`, `radius_mm`, `angle_deg`, `sleeper_length_mm`, `sleeper_width_mm`, `sleeper_thickness_mm`, `sleeper_spacing_mm`, `base_thickness_mm`, `base_width_mm`, `rail_profile_id` (registry id or "custom"), `custom_rail` ({height_mm, head_width_mm, foot_width_mm}), `custom_scale` ({label, ratio, model_gauge_mm}), `seat_clearance_mm`, `shoulder_height_mm`, `shoulder_width_mm`, `manufacturing_mode` (only "hybrid_metal_rail" in M1).

Geometry rules (from CONVENTIONS):
- Sleeper count `n = floor((L − w_end)/p + 1e-9) + 1`, first station `s0 = (L − (n−1)p)/2`, so the pattern is centred. `w_end = w` on straights and `w·R/(R − sleeper_length/2)` on curves: a radial sleeper's inner corners sweep a wider angle than its centre, and without this a corner pokes through the joint face (≈0.04 mm at HO R457).
- Half width for the offset check is `max(sleeper_length, base_width)/2`. Margin `INNER_RADIUS_MARGIN_MM = 1.0` is a software sanity margin (record as D-12), not an engineering datum.
- `|angle_deg| ≥ 360` → `GEO-003` self-intersection.
- Rail centre offset is `G/2 + head_width/2`, because the gauge line is the inner edge of the railhead. Seat shoulders sit either side of the rail foot: inner faces at `rail_centre ± (foot_width/2 + seat_clearance)`, each shoulder `shoulder_width` wide across the track, `sleeper_width` along it and `shoulder_height` tall.
- `z`: base top = `base_thickness`; sleeper top = base top + `sleeper_thickness`; rail top = sleeper top + rail height. Printed bbox Z = sleeper top + shoulder height. Assembly bbox Z = rail top.
- Footprint = left and right offset polylines at ±half width, sampled every ≤ 2 mm of centreline (at least 2 samples), right side reversed: a closed CCW polygon.
- Custom scale: every key in `EXPERIMENTAL_KEYS` and a rail must be supplied by the user; otherwise `ValueError("custom scale needs: …")`. Values are never derived by scaling another scale (spec §7).

- [ ] **Step 1: Write the failing tests `core/tests/geometry/test_track_generator.py`**

```python
import math

import pytest
from railwaffle.data.registry import Registry
from railwaffle.generators.track import GeometryInvalid, generate


@pytest.fixture(scope="module")
def reg():
    return Registry.load()


def test_straight_ho_100(reg):
    m = generate(reg, {"scale_id": "nmra-ho", "kind": "straight", "length_mm": 100})
    assert m["sleepers"]["count"] == 16
    st = m["sleepers"]["stations_mm"]
    assert st[0] == pytest.approx(1.25) and st[-1] == pytest.approx(98.75)
    assert m["rails"]["left_gauge_line_mm"] == m["rails"]["right_gauge_line_mm"] == 100
    assert m["endpoints"][1]["position"][:2] == pytest.approx([100, 0])
    assert m["endpoints"][0]["tangent"] == pytest.approx([-1, 0, 0])
    assert m["printed_bbox"]["size"] == pytest.approx([100, 30, 3.8], abs=1e-6)
    assert m["gauge_mm"] == 16.5
    assert "sleeper_length_mm" in m["params"]["experimental_fields"]


def test_curve_ho_457_90_left(reg):
    m = generate(reg, {"scale_id": "nmra-ho", "kind": "curve", "radius_mm": 457.2, "angle_deg": 90})
    assert m["rails"]["inner_gauge_line_mm"] == pytest.approx(705.2090, abs=1e-3)
    assert m["rails"]["outer_gauge_line_mm"] == pytest.approx(731.1272, abs=1e-3)
    e1 = m["endpoints"][1]
    assert e1["position"][:2] == pytest.approx([457.2, 457.2], abs=1e-6)
    assert e1["tangent"] == pytest.approx([0, 1, 0], abs=1e-9)
    assert e1["curvature"] == pytest.approx(1 / 457.2)
    st = m["sleepers"]["stations_mm"]
    assert all(b - a == pytest.approx(6.5) for a, b in zip(st, st[1:]))


def test_right_curve_left_rail_is_outer(reg):
    m = generate(reg, {"scale_id": "nmra-ho", "kind": "curve", "radius_mm": 400, "angle_deg": -30})
    assert m["rails"]["left_gauge_line_mm"] == m["rails"]["outer_gauge_line_mm"]
    assert m["endpoints"][1]["position"][1] < 0


def test_radius_too_tight_is_invalid_geometry(reg):
    with pytest.raises(GeometryInvalid) as e:
        generate(reg, {"scale_id": "nmra-ho", "kind": "curve", "radius_mm": 15, "angle_deg": 45})
    assert e.value.rule_id == "GEO-001"


def test_full_circle_is_self_intersection(reg):
    with pytest.raises(GeometryInvalid) as e:
        generate(reg, {"scale_id": "nmra-ho", "kind": "curve", "radius_mm": 400, "angle_deg": 360})
    assert e.value.rule_id == "GEO-003"


def test_too_short_for_one_sleeper(reg):
    with pytest.raises(GeometryInvalid) as e:
        generate(reg, {"scale_id": "nmra-ho", "kind": "straight", "length_mm": 2})
    assert e.value.rule_id == "GEO-002"


def test_seats_overhanging_sleeper_end_is_invalid(reg):
    with pytest.raises(GeometryInvalid) as e:
        generate(reg, {"scale_id": "nmra-ho", "kind": "straight", "length_mm": 50, "sleeper_length_mm": 18})
    assert e.value.rule_id == "GEO-005"


def test_custom_scale_requires_explicit_dimensions(reg):
    with pytest.raises(ValueError, match="custom scale needs"):
        generate(reg, {"scale_id": "custom", "kind": "straight", "length_mm": 100,
                       "custom_scale": {"label": "Sn3.5", "ratio": 64, "model_gauge_mm": 16.5}})


def test_custom_scale_and_custom_rail(reg):
    raw = {"scale_id": "custom", "kind": "straight", "length_mm": 60,
           "custom_scale": {"label": "Test 1:50", "ratio": 50, "model_gauge_mm": 28.7},
           "rail_profile_id": "custom", "custom_rail": {"height_mm": 2.5, "head_width_mm": 1.2, "foot_width_mm": 2.4},
           "sleeper_length_mm": 50, "sleeper_width_mm": 4, "sleeper_thickness_mm": 3, "sleeper_spacing_mm": 10,
           "base_thickness_mm": 1.5, "base_width_mm": 40, "seat_clearance_mm": 0.1,
           "shoulder_height_mm": 0.8, "shoulder_width_mm": 1.0}
    m = generate(reg, raw)
    assert m["gauge_mm"] == 28.7 and m["rail"]["kind"] == "user_measured"
    assert m["params"]["experimental_fields"] == []


def test_deterministic(reg):
    raw = {"scale_id": "nmra-n", "kind": "curve", "radius_mm": 315, "angle_deg": 45}
    assert generate(reg, raw) == generate(reg, raw)
    assert generate(reg, raw)["param_hash"] != generate(reg, {**raw, "angle_deg": 30})["param_hash"]


def test_curve_sleeper_corners_stay_behind_end_faces(reg):
    m = generate(reg, {"scale_id": "nmra-ho", "kind": "curve", "radius_mm": 120, "angle_deg": 20})
    length, width = m["sleepers"]["size_mm"][:2]
    x, y, h = m["sleepers"]["poses"][0]
    # inner (left) back corner of the first sleeper; the start face is the plane x = 0
    cx = x - (width / 2) * math.cos(h) - (length / 2) * math.sin(h)
    assert cx >= -1e-9


def test_seats_straddle_rail_foot(reg):
    m = generate(reg, {"scale_id": "nmra-ho", "kind": "straight", "length_mm": 50})
    s = m["seats"]
    rail_c = 16.5 / 2 + 0.040 * 25.4 / 2
    assert s["rail_centre_offset_mm"] == pytest.approx(rail_c)
    assert s["shoulder_inner_gap_mm"] == pytest.approx(0.080 * 25.4 + 2 * 0.10)
```

- [ ] **Step 2: Run, expect FAIL:** `uv run pytest tests/geometry/test_track_generator.py -v`.

- [ ] **Step 3: Implement `core/src/railwaffle/generators/track.py`**

```python
import hashlib
import json
import math

from railwaffle import GENERATOR_VERSION
from railwaffle.geometry.path import Arc, Line, offset_point

MODEL_SCHEMA = "railwaffle/track_model.v1"
INNER_RADIUS_MARGIN_MM = 1.0  # D-12: software sanity margin, not an engineering datum
EXPERIMENTAL_KEYS = ("sleeper_length_mm", "sleeper_width_mm", "sleeper_thickness_mm", "sleeper_spacing_mm",
                     "base_thickness_mm", "base_width_mm", "seat_clearance_mm", "shoulder_height_mm",
                     "shoulder_width_mm")
MODES = ("hybrid_metal_rail",)


class GeometryInvalid(Exception):
    def __init__(self, rule_id: str, what: str, why: str, action: str):
        super().__init__(f"{rule_id}: {what}")
        self.rule_id, self.what, self.why, self.action = rule_id, what, why, action


def _scale(reg, raw: dict) -> dict:
    if raw.get("scale_id") == "custom":
        cs = raw.get("custom_scale") or {}
        missing = [k for k in ("label", "ratio", "model_gauge_mm") if k not in cs]
        if missing:
            raise ValueError(f"custom scale needs: {', '.join(missing)}")
        return {"id": "custom", "label": cs["label"], "body": "user", "ratio": float(cs["ratio"]),
                "model_gauge_mm": float(cs["model_gauge_mm"]), "prototype_gauge_mm": cs.get("prototype_gauge_mm"),
                "track_rule_set": None, "wheel_rule_set": None, "min_radius_floor_mm": None,
                "experimental_defaults": {}, "provenance": {"all": "user_defined"}}
    return reg.scales[raw["scale_id"]]


def _rail(reg, rail_id: str, raw: dict) -> dict:
    if rail_id == "custom":
        cr = raw.get("custom_rail") or {}
        missing = [k for k in ("height_mm", "head_width_mm", "foot_width_mm") if k not in cr]
        if missing:
            raise ValueError(f"custom rail needs: {', '.join(missing)}")
        return {"id": "custom", "kind": "user_measured", "foot_width_semantics_confidence": "user", **cr}
    return reg.rail_profiles[rail_id]


def resolve_params(reg, raw: dict) -> tuple[dict, dict, dict]:
    scale = _scale(reg, raw)
    defaults = dict(scale["experimental_defaults"])
    p = {**defaults, **{k: v for k, v in raw.items() if v is not None}}
    p.setdefault("manufacturing_mode", "hybrid_metal_rail")
    if scale["id"] == "custom":
        missing = [k for k in EXPERIMENTAL_KEYS + ("rail_profile_id",) if k not in p]
        if missing:
            raise ValueError(f"custom scale needs: {', '.join(missing)}")
    if p["manufacturing_mode"] not in MODES:
        raise ValueError(f"manufacturing_mode {p['manufacturing_mode']!r} is not available in this release")
    p["experimental_fields"] = sorted(k for k in EXPERIMENTAL_KEYS if k in defaults and k not in raw)
    if "rail_profile_id" not in raw and scale["id"] != "custom":
        p["experimental_fields"].append("rail_profile_id")
    return p, scale, _rail(reg, p["rail_profile_id"], raw)


def _path(p: dict):
    if p["kind"] == "straight":
        if not p.get("length_mm") or p["length_mm"] <= 0:
            raise GeometryInvalid("GEO-004", "Length must be greater than zero.",
                                  "A track piece needs a positive length.", "Enter a length in millimetres.")
        return Line(float(p["length_mm"]))
    r, a = p.get("radius_mm"), p.get("angle_deg")
    if not r or r <= 0 or not a:
        raise GeometryInvalid("GEO-004", "Radius and angle must be non-zero.",
                              "A curve needs a positive radius and a non-zero angle.", "Enter both values.")
    if abs(a) >= 360:
        raise GeometryInvalid("GEO-003", f"Angle {a}° overlaps itself.",
                              "A curve of 360° or more crosses its own start.", "Use less than 360°, or split it into pieces.")
    return Arc(float(r), math.radians(a))


def generate(reg, raw: dict) -> dict:
    p, scale, rail = resolve_params(reg, raw)
    path = _path(p)
    G = scale["model_gauge_mm"]
    half = max(p["sleeper_length_mm"], p["base_width_mm"]) / 2
    if not path.offset_valid(half, INNER_RADIUS_MARGIN_MM):
        raise GeometryInvalid(
            "GEO-001", f"Radius {path.radius:g} mm is too tight for a {2 * half:g} mm wide track.",
            "The inner edge of the sleepers/base would fold over itself, so no solid can be made.",
            f"Use a radius above {half + INNER_RADIUS_MARGIN_MM:g} mm, or narrower sleepers and base.")
    L, w, sp = path.length, p["sleeper_width_mm"], p["sleeper_spacing_mm"]
    # On a curve a radial sleeper's inner corners sweep a wider angle than its centre; widen the
    # end allowance so no corner pokes through the joint face of the piece.
    w_end = w if p["kind"] == "straight" else w * path.radius / (path.radius - p["sleeper_length_mm"] / 2)
    n = int(math.floor((L - w_end) / sp + 1e-9)) + 1 if L >= w_end else 0
    if n < 1:
        raise GeometryInvalid("GEO-002", f"Length {L:g} mm is shorter than one sleeper ({w:g} mm).",
                              "A section with no sleepers has nothing to print.", "Increase the length.")
    rail_centre = G / 2 + rail["head_width_mm"] / 2
    seat_outer = rail_centre + (rail["foot_width_mm"] + 2 * p["seat_clearance_mm"]) / 2 + p["shoulder_width_mm"]
    if seat_outer > p["sleeper_length_mm"] / 2:
        raise GeometryInvalid(
            "GEO-005", f"Rail seats reach {seat_outer:.2f} mm from centre but sleepers end at {p['sleeper_length_mm'] / 2:.2f} mm.",
            "The outer shoulders would hang off the sleeper ends with nothing under them.",
            f"Use sleepers at least {2 * seat_outer:.1f} mm long, or a narrower gauge/seat.")
    s0 = (L - (n - 1) * sp) / 2
    stations = [s0 + i * sp for i in range(n)]
    poses = [path.pose_at(s) for s in stations]

    z_base = p["base_thickness_mm"]
    z_sleeper = z_base + p["sleeper_thickness_mm"]
    z_rail = z_sleeper + rail["height_mm"]
    z_printed = z_sleeper + p["shoulder_height_mm"]

    samples = max(2, math.ceil(L / 2.0) + 1)
    cl = [path.pose_at(L * i / (samples - 1)) for i in range(samples)]
    left = [offset_point(q, +half) for q in cl]
    right = [offset_point(q, -half) for q in cl]
    footprint = left + right[::-1]
    xs, ys = [q[0] for q in footprint], [q[1] for q in footprint]

    def bbox(ztop):
        lo, hi = [min(xs), min(ys), 0.0], [max(xs), max(ys), ztop]
        return {"min": lo, "max": hi, "size": [hi[i] - lo[i] for i in range(3)]}

    end = path.pose_at(L)
    left_len, right_len = path.offset_length(+G / 2), path.offset_length(-G / 2)
    params_out = {k: v for k, v in p.items()}
    model = {
        "schema": MODEL_SCHEMA,
        "generator": GENERATOR_VERSION,
        "params": params_out,
        "scale": {k: scale[k] for k in ("id", "label", "body", "ratio", "model_gauge_mm", "track_rule_set",
                                         "wheel_rule_set", "min_radius_floor_mm")},
        "rail": {k: rail[k] for k in ("id", "kind", "height_mm", "head_width_mm", "foot_width_mm",
                                       "foot_width_semantics_confidence") if k in rail},
        "gauge_mm": G,
        "centerline": {"kind": p["kind"], "length_mm": L, "radius_mm": getattr(path, "radius", None),
                       "angle_rad": getattr(path, "angle", 0.0), "curvature": path.curvature,
                       "chord_mm": path.chord, "sagitta_mm": path.sagitta},
        "rails": {"left_gauge_line_mm": left_len, "right_gauge_line_mm": right_len,
                  "inner_gauge_line_mm": min(left_len, right_len), "outer_gauge_line_mm": max(left_len, right_len),
                  "note": "Gauge-line lengths (inner edge of railhead); cut metal rail with a margin."},
        "sleepers": {"count": n, "spacing_mm": sp, "stations_mm": stations,
                     "poses": [[q.x, q.y, q.heading] for q in poses],
                     "size_mm": [p["sleeper_length_mm"], w, p["sleeper_thickness_mm"]]},
        "endpoints": [
            {"id": "A", "position": [0.0, 0.0, z_rail], "tangent": [-1.0, 0.0, 0.0], "curvature": path.curvature,
             "rail_top_z": z_rail, "gauge_mm": G, "rail_profile_id": rail["id"]},
            {"id": "B", "position": [end.x, end.y, z_rail], "tangent": [math.cos(end.heading), math.sin(end.heading), 0.0],
             "curvature": path.curvature, "rail_top_z": z_rail, "gauge_mm": G, "rail_profile_id": rail["id"]},
        ],
        "z": {"base_top": z_base, "sleeper_top": z_sleeper, "rail_top": z_rail, "printed_top": z_printed},
        "footprint": [list(q) for q in footprint],
        "printed_bbox": bbox(z_printed),
        "assembly_bbox": bbox(z_rail),
        "seats": {"rail_centre_offset_mm": rail_centre,
                  "shoulder_inner_gap_mm": rail["foot_width_mm"] + 2 * p["seat_clearance_mm"],
                  "shoulder_width_mm": p["shoulder_width_mm"], "shoulder_height_mm": p["shoulder_height_mm"]},
    }
    canon = json.dumps({"g": GENERATOR_VERSION, "p": {k: v for k, v in p.items() if k != "experimental_fields"}},
                       sort_keys=True, default=str)
    model["param_hash"] = hashlib.sha256(canon.encode()).hexdigest()
    return model
```

- [ ] **Step 4: Run, expect PASS:** `uv run pytest tests/geometry -v` → all pass. If `test_straight_ho_100`'s count is 15, the floating-point guard `+1e-9` is missing (97.5/6.5 lands on 14.999…).

- [ ] **Step 5: Commit**

```powershell
git add -A; git commit -m "feat(generators): straight and circular-curve semantic track model

Curves tighter than the sleeper half-width, sweeps of 360 deg or more, and pieces shorter than one sleeper now refuse with a named rule;
custom scales refuse to borrow another scale's sleeper sizes."
```

---

### Task 8: Constraint findings, overrides and the three independent statuses

**Files:**
- Create: `core/src/railwaffle/validation/__init__.py` (empty), `core/src/railwaffle/validation/findings.py`
- Test: `core/tests/unit/test_findings.py`

**Interfaces:**
- Consumes: the track model dict (Task 7), `Registry.track_rules` (Task 2), `GeometryInvalid` (Task 7).
- Produces:
  - `CLASSES = ("informational", "recommended_limit", "elevated_risk", "confirmed_incompatibility", "invalid_geometry", "manufacturing_limitation", "unverified_design")`
  - `evaluate(reg, model: dict, printer: dict | None, fit: dict | None) -> list[dict]`. Each finding is `{rule_id, cls, what, why, action, overridable, value, limit, sources, override: None}`.
  - `from_invalid(exc: GeometryInvalid) -> dict`
  - `apply_overrides(findings, overrides: list[dict]) -> tuple[list[dict], list[dict]]` returning `(findings, rejected)`. An override is `{rule_id, requested, reason, component, scope}`; when accepted it is stamped with `recommended`, `date` (ISO), `asset_revision: None` and `consequences` = the finding's `why`.
  - `statuses(findings, printer_selected: bool, calibrated: bool = False) -> {"geometry", "manufacturing", "operating"}`.

Rules evaluated in M1:

| Rule | Class | Overridable | Trigger |
|---|---|---|---|
| GEO-00x | invalid_geometry | no | from `GeometryInvalid` |
| OPS-001 | recommended_limit | yes | curve radius < scale `min_radius_floor_mm` (source: RP-11 floor, conf M) |
| OPS-002 | elevated_risk | yes | `rail_height − shoulder_height < H_min` (track rule set flangeway depth): the inner shoulder sits where a flange passes |
| DATA-001 | unverified_design | yes | rail seat uses RP-15.1 letter B with semantics confidence M |
| DATA-002 | unverified_design | yes | any `experimental_fields` |
| DATA-003 | unverified_design | yes | custom scale (no rule set) |
| MFG-001 | manufacturing_limitation | **no** | `fit["fits"] is False` |
| MFG-002 | manufacturing_limitation | **no** | `shoulder_width < printer nozzle diameter` |
| MFG-003 | informational | n/a | minimum printable feature not calibrated for this printer/material |

Statuses:
- geometry: `invalid` if any `invalid_geometry`, else `valid`.
- manufacturing: `blocked_by_geometry` if geometry is invalid; `no_printer` if none selected; `not_ready` if any MFG-001/002; `fits_uncalibrated` if not calibrated; `ready` only when calibrated (never reachable in M1).
- operating: `incompatible` if an un-overridden confirmed_incompatibility exists; `risk` if an un-overridden elevated_risk or recommended_limit exists; `unverified` if any unverified_design; otherwise `ok`.

- [ ] **Step 1: Write the failing tests `core/tests/unit/test_findings.py`**

```python
import pytest
from railwaffle.data.registry import Registry
from railwaffle.generators.track import GeometryInvalid, generate
from railwaffle.validation.findings import apply_overrides, evaluate, from_invalid, statuses

PRINTER = {"id": "test", "nozzle_mm": 0.4}


@pytest.fixture(scope="module")
def reg():
    return Registry.load()


def ids(fs):
    return {f["rule_id"] for f in fs}


def test_tight_curve_gets_recommended_limit_not_block(reg):
    m = generate(reg, {"scale_id": "nmra-ho", "kind": "curve", "radius_mm": 300, "angle_deg": 30})
    fs = evaluate(reg, m, PRINTER, {"fits": True})
    f = next(f for f in fs if f["rule_id"] == "OPS-001")
    assert f["cls"] == "recommended_limit" and f["overridable"] and f["limit"] == 356
    st = statuses(fs, printer_selected=True)
    assert st == {"geometry": "valid", "manufacturing": "fits_uncalibrated", "operating": "risk"}


def test_defaults_are_flagged_unverified(reg):
    m = generate(reg, {"scale_id": "nmra-ho", "kind": "straight", "length_mm": 100})
    fs = evaluate(reg, m, PRINTER, {"fits": True})
    assert {"DATA-001", "DATA-002", "MFG-003"} <= ids(fs)
    assert statuses(fs, True)["operating"] == "unverified"


def test_shoulder_too_tall_is_flange_risk(reg):
    m = generate(reg, {"scale_id": "nmra-ho", "kind": "straight", "length_mm": 50, "shoulder_height_mm": 1.6})
    f = next(f for f in evaluate(reg, m, PRINTER, {"fits": True}) if f["rule_id"] == "OPS-002")
    assert f["cls"] == "elevated_risk" and f["limit"] == pytest.approx(0.7112)


def test_printer_misfit_cannot_be_overridden(reg):
    m = generate(reg, {"scale_id": "nmra-ho", "kind": "straight", "length_mm": 400})
    fs = evaluate(reg, m, PRINTER, {"fits": False})
    fs, rejected = apply_overrides(fs, [{"rule_id": "MFG-001", "requested": 400, "reason": "please", "component": "x", "scope": "asset"}])
    assert rejected and statuses(fs, True)["manufacturing"] == "not_ready"


def test_override_records_reason_and_clears_risk(reg):
    m = generate(reg, {"scale_id": "nmra-ho", "kind": "curve", "radius_mm": 300, "angle_deg": 30})
    fs = evaluate(reg, m, PRINTER, {"fits": True})
    fs, rejected = apply_overrides(fs, [{"rule_id": "OPS-001", "requested": 300, "reason": "short 4-wheel stock only",
                                         "component": "curve", "scope": "asset"}])
    o = next(f for f in fs if f["rule_id"] == "OPS-001")["override"]
    assert not rejected and o["recommended"] == 356 and o["reason"] and o["date"]
    assert statuses(fs, True)["operating"] == "unverified"


def test_override_without_reason_rejected(reg):
    m = generate(reg, {"scale_id": "nmra-ho", "kind": "curve", "radius_mm": 300, "angle_deg": 30})
    _, rejected = apply_overrides(evaluate(reg, m, PRINTER, {"fits": True}),
                                  [{"rule_id": "OPS-001", "requested": 300, "reason": "", "component": "c", "scope": "asset"}])
    assert rejected


def test_invalid_geometry_status(reg):
    with pytest.raises(GeometryInvalid) as e:
        generate(reg, {"scale_id": "nmra-ho", "kind": "curve", "radius_mm": 10, "angle_deg": 30})
    fs = [from_invalid(e.value)]
    assert statuses(fs, True) == {"geometry": "invalid", "manufacturing": "blocked_by_geometry", "operating": "unverified"}


def test_narrow_shoulder_below_nozzle(reg):
    m = generate(reg, {"scale_id": "nmra-ho", "kind": "straight", "length_mm": 50, "shoulder_width_mm": 0.3})
    assert "MFG-002" in ids(evaluate(reg, m, PRINTER, {"fits": True}))
```

- [ ] **Step 2: Run, expect FAIL.**

- [ ] **Step 3: Implement `core/src/railwaffle/validation/findings.py`**

```python
import datetime as _dt

from railwaffle.generators.track import GeometryInvalid

CLASSES = ("informational", "recommended_limit", "elevated_risk", "confirmed_incompatibility",
           "invalid_geometry", "manufacturing_limitation", "unverified_design")


def _f(rule_id, cls, what, why, action, overridable, value=None, limit=None, sources=()):
    assert cls in CLASSES
    return {"rule_id": rule_id, "cls": cls, "what": what, "why": why, "action": action,
            "overridable": overridable, "value": value, "limit": limit, "sources": list(sources), "override": None}


def from_invalid(exc: GeometryInvalid) -> dict:
    return _f(exc.rule_id, "invalid_geometry", exc.what, exc.why, exc.action, False)


def evaluate(reg, model: dict, printer: dict | None, fit: dict | None) -> list[dict]:
    out, scale, p, rail = [], model["scale"], model["params"], model["rail"]
    r = model["centerline"]["radius_mm"]
    floor = scale.get("min_radius_floor_mm")
    if r is not None and floor and r < floor:
        out.append(_f("OPS-001", "recommended_limit", f"Radius {r:g} mm is below {floor:g} mm.",
                      "It is below the smallest RP-11 class radius for this scale; many locomotives and long cars will bind or derail.",
                      f"Use {floor:g} mm or more, or override with a reason if your rolling stock is known to manage it.",
                      True, r, floor, ["scale:" + scale["id"] + ".min_radius_floor_mm"]))

    rs = scale.get("track_rule_set")
    h = None
    if rs:
        rules = reg.track_rules(rs)
        for sc in rules.values():
            if "flangeway_depth" in sc and sc["track_gauge"]["mm"].get("max", 0) >= model["gauge_mm"] >= sc["track_gauge"]["mm"].get("min", 0) - 0.05:
                h = sc["flangeway_depth"]
                break
    if h is not None:
        clear = rail["height_mm"] - p["shoulder_height_mm"]
        if clear < h["mm"]["min"]:
            out.append(_f("OPS-002", "elevated_risk",
                          f"Only {clear:.2f} mm between rail top and the inner seat shoulder.",
                          f"Wheel flanges need at least {h['mm']['min']:.2f} mm ({h['id']}); the flange may strike the shoulder.",
                          "Lower the shoulder height or use taller rail.", True, clear, h["mm"]["min"], [h["id"]]))

    if rail.get("foot_width_semantics_confidence") == "M":
        out.append(_f("DATA-001", "unverified_design", "Rail seat width uses RP-15.1 letter B as the rail foot width.",
                      "The meaning of letter B in RP-15.1 has not been verified (RT-002); the seat may not fit real rail.",
                      "Measure your rail foot with calipers and enter it as a custom rail, or print the calibration kit.",
                      True, rail["foot_width_mm"], None, [rail["id"]]))
    if p.get("experimental_fields"):
        out.append(_f("DATA-002", "unverified_design",
                      "Using experimental default values: " + ", ".join(p["experimental_fields"]) + ".",
                      "No verified standard supplies these dimensions (RT-004); they are starting points, not standards.",
                      "Enter your own values or keep them knowing they are experimental.", True))
    if scale["id"] == "custom":
        out.append(_f("DATA-003", "unverified_design", "Custom scale: no standard rule set is applied.",
                      "Gauge, flangeway and clearance checks cannot run without a rule set.",
                      "Choose a standard scale if one matches.", True))

    if fit is not None and fit.get("fits") is False:
        out.append(_f("MFG-001", "manufacturing_limitation", "The part does not fit the printer's usable area.",
                      fit.get("reason", "Its footprint or height exceeds the usable print volume."),
                      "Shorten the piece, choose a larger printer, or wait for automatic segmentation (Milestone 2).", False,
                      fit.get("needed_mm"), fit.get("available_mm")))
    if printer and p["shoulder_width_mm"] < printer["nozzle_mm"]:
        out.append(_f("MFG-002", "manufacturing_limitation",
                      f"Shoulder width {p['shoulder_width_mm']:g} mm is narrower than the {printer['nozzle_mm']:g} mm nozzle.",
                      "A wall narrower than the nozzle cannot be extruded reliably.", "Widen the shoulder.", False,
                      p["shoulder_width_mm"], printer["nozzle_mm"]))
    if printer:
        out.append(_f("MFG-003", "informational", "Minimum printable feature is not calibrated for this printer and material.",
                      "Feature limits come from the thin-wall calibration, not from scale assumptions (research §13).",
                      "Print the calibration kit and record measurements.", False))
    return out


def apply_overrides(findings: list[dict], overrides: list[dict]):
    rejected, today = [], _dt.date.today().isoformat()
    by_id = {f["rule_id"]: f for f in findings}
    for o in overrides:
        f = by_id.get(o.get("rule_id"))
        if f is None or not f["overridable"] or not (o.get("reason") or "").strip():
            rejected.append({**o, "rejected_because": "unknown rule" if f is None else
                             ("not overridable" if not f["overridable"] else "reason required")})
            continue
        f["override"] = {**o, "recommended": f["limit"], "date": today, "asset_revision": None,
                         "consequences": f["why"]}
    return findings, rejected


def statuses(findings: list[dict], printer_selected: bool, calibrated: bool = False) -> dict:
    live = [f for f in findings if f["override"] is None]
    geo_bad = any(f["cls"] == "invalid_geometry" for f in findings)
    if geo_bad:
        mfg = "blocked_by_geometry"
    elif not printer_selected:
        mfg = "no_printer"
    elif any(f["cls"] == "manufacturing_limitation" for f in findings):
        mfg = "not_ready"
    else:
        mfg = "ready" if calibrated else "fits_uncalibrated"
    if any(f["cls"] == "confirmed_incompatibility" for f in live):
        ops = "incompatible"
    elif any(f["cls"] in ("elevated_risk", "recommended_limit") for f in live):
        ops = "risk"
    elif geo_bad or any(f["cls"] == "unverified_design" for f in findings):
        ops = "unverified"
    else:
        ops = "ok"
    return {"geometry": "invalid" if geo_bad else "valid", "manufacturing": mfg, "operating": ops}
```

The OPS-002 rule-row lookup matches the row whose published gauge range contains the model gauge (16.5 sits in HO 16.48–17.07; 9 in N 8.97–9.32). The −0.05 tolerance covers the published-vs-converted rounding (16.4846). If no row matches, OPS-002 is skipped. This is acceptable because DATA-003 or the missing-rule-set case already marks the design unverified.

- [ ] **Step 4: Run, expect PASS:** `uv run pytest tests/unit -v`.

- [ ] **Step 5: Commit**

```powershell
git add -A; git commit -m "feat(validation): constraint findings, recorded overrides, three statuses

Printer misfit and sub-nozzle walls can no longer be overridden; overrides without a reason are refused;
experimental defaults and unverified rail letters now keep operating status at 'unverified'."
```

---

### Task 9: CAD primitives, solid builders, and exports verified by reopening

**Files:**
- Create: `core/src/railwaffle/cad/__init__.py` (empty), `core/src/railwaffle/cad/primitives.py`, `core/src/railwaffle/cad/build.py`, `core/src/railwaffle/export/__init__.py` (empty), `core/src/railwaffle/export/files.py`
- Test: `core/tests/manufacturing/test_export.py`

**Interfaces:**
- Consumes: track model (Task 7); D-11 `STL_BACKEND` (Task 4).
- Produces:
  - `primitives.Box(x, y, z0, length, width, height, heading, role)`: `length` runs along `heading`, `width` across it, `z0` is the bottom face.
  - `primitives.AnnularSector(cx, cy, r_in, r_out, start, sweep, z0, height, role)` (angles in radians; `sweep` signed).
  - `primitives.from_model(model) -> list[Box | AnnularSector]` with roles `"base" | "sleeper" | "shoulder"`. This one list feeds the CAD builders **and** the UI preview, so the preview shows the actual geometry definition.
  - `build.to_build123d(prims) -> build123d.Part`, `build.to_manifold(prims) -> manifold3d.Manifold`, `build.STL_BACKEND: str` (set from D-11).
  - `files.export_stl(prims, expected_bbox, path) -> dict`, `files.export_step(prims, expected_bbox, path) -> dict`. Both return `{"ok", "format", "path", "backend", "checks", "errors"}`. On a failed check the file is deleted and `ok` is False.

Primitive placement: base = `Box` along the line for straights, or `AnnularSector` centred at `(0, sign·R)` with `start = −sign·π/2`, `sweep = angle`, radii `R ∓ base_width/2`. Sleepers = `Box` at each pose, `length = sleeper_width`, `width = sleeper_length`, `z0 = base_top`. Shoulders = four `Box`es per sleeper at across-offsets `±rail_centre ± (gap/2 + shoulder_width/2)`, `length = sleeper_width`, `width = shoulder_width`, `z0 = sleeper_top`.

Verification on export (spec §25):
- STL: reopen with **trimesh** (a different reader from the writer). Require `is_watertight`, positive volume, and a bounding box within 0.05 mm of `printed_bbox`; when both stacks are available, also require volume within 0.5 % of the build123d B-rep volume.
- STEP: reimport with build123d (same OCCT kernel, so not independent; the report says so). Require exactly one valid solid and a bbox within 0.05 mm. If `solidcraft-cli` exists, also run `solidcraft-cli eval <file>` and attach its output as `checks.independent_reader` (informational; a failure here is reported, not hidden).

- [ ] **Step 1: Verify API names in the installed versions before coding**

```powershell
uv run python -c "import build123d as b; print(b.__version__); print([n for n in ('Box','Pos','Rot','Edge','Wire','Face','Plane','extrude','export_stl','export_step','import_step','Text','Compound') if not hasattr(b,n)])"
uv run python -c "import manifold3d as m; print([n for n in ('Manifold','CrossSection','OpType') if not hasattr(m,n)]); print([n for n in dir(m.Manifold) if n in ('cube','extrude','batch_boolean','rotate','translate','to_mesh','volume','status')])"
```

Expected: the first list is empty. If any name is missing, adapt the code below and note the difference in EXP-001.

- [ ] **Step 2: Write the failing tests `core/tests/manufacturing/test_export.py`**

```python
import math

import pytest
from railwaffle.cad import build
from railwaffle.cad.primitives import AnnularSector, Box, from_model
from railwaffle.data.registry import Registry
from railwaffle.export.files import export_step, export_stl
from railwaffle.generators.track import generate


@pytest.fixture(scope="module")
def reg():
    return Registry.load()


def test_primitives_counts(reg):
    m = generate(reg, {"scale_id": "nmra-ho", "kind": "straight", "length_mm": 100})
    prims = from_model(m)
    roles = [p.role for p in prims]
    assert roles.count("base") == 1 and roles.count("sleeper") == 16 and roles.count("shoulder") == 64


def test_curve_base_is_sector(reg):
    m = generate(reg, {"scale_id": "nmra-ho", "kind": "curve", "radius_mm": 400, "angle_deg": -30})
    base = from_model(m)[0]
    assert isinstance(base, AnnularSector)
    assert (base.cx, base.cy) == pytest.approx((0, -400))
    assert base.start == pytest.approx(math.pi / 2) and base.sweep == pytest.approx(math.radians(-30))


@pytest.mark.parametrize("raw", [
    {"scale_id": "nmra-ho", "kind": "straight", "length_mm": 100},
    {"scale_id": "nmra-n", "kind": "curve", "radius_mm": 315, "angle_deg": 30},
])
def test_stl_and_step_reopen(reg, raw, tmp_path):
    m = generate(reg, raw)
    prims = from_model(m)
    stl = export_stl(prims, m["printed_bbox"], tmp_path / "t.stl")
    assert stl["ok"], stl["errors"]
    assert stl["checks"]["watertight"] is True
    step = export_step(prims, m["printed_bbox"], tmp_path / "t.step")
    assert step["ok"], step["errors"]
    assert step["checks"]["solids"] == 1


def test_bad_bbox_fails_and_removes_file(reg, tmp_path):
    m = generate(reg, {"scale_id": "nmra-ho", "kind": "straight", "length_mm": 100})
    wrong = {**m["printed_bbox"], "size": [101, 30, 3.8]}
    res = export_stl(from_model(m), wrong, tmp_path / "bad.stl")
    assert res["ok"] is False and not (tmp_path / "bad.stl").exists()
    assert any("bbox" in e for e in res["errors"])


def test_backends_agree_on_volume(reg):
    m = generate(reg, {"scale_id": "nmra-ho", "kind": "curve", "radius_mm": 457.2, "angle_deg": 45})
    prims = from_model(m)
    v_b = build.to_build123d(prims).volume
    v_m = build.to_manifold(prims).volume()
    assert v_m == pytest.approx(v_b, rel=5e-3)
```

- [ ] **Step 3: Run, expect FAIL.**

- [ ] **Step 4: Implement `core/src/railwaffle/cad/primitives.py`**

```python
import math
from dataclasses import dataclass

from railwaffle.geometry.path import Pose, offset_point


@dataclass(frozen=True)
class Box:
    x: float
    y: float
    z0: float
    length: float
    width: float
    height: float
    heading: float
    role: str


@dataclass(frozen=True)
class AnnularSector:
    cx: float
    cy: float
    r_in: float
    r_out: float
    start: float
    sweep: float
    z0: float
    height: float
    role: str


def from_model(model: dict) -> list:
    p, z, cl, seats = model["params"], model["z"], model["centerline"], model["seats"]
    bw, bt = p["base_width_mm"], p["base_thickness_mm"]
    prims: list = []
    if cl["kind"] == "straight":
        L = cl["length_mm"]
        prims.append(Box(L / 2, 0.0, 0.0, L, bw, bt, 0.0, "base"))
    else:
        R, a = cl["radius_mm"], cl["angle_rad"]
        sign = 1.0 if a >= 0 else -1.0
        prims.append(AnnularSector(0.0, sign * R, R - bw / 2, R + bw / 2, -sign * math.pi / 2, a, 0.0, bt, "base"))
    sl, sw, st = model["sleepers"]["size_mm"]
    rc, gap = seats["rail_centre_offset_mm"], seats["shoulder_inner_gap_mm"]
    shw, shh = seats["shoulder_width_mm"], seats["shoulder_height_mm"]
    across = [side * rc + k * (gap / 2 + shw / 2) for side in (1, -1) for k in (1, -1)]
    for x, y, h in model["sleepers"]["poses"]:
        prims.append(Box(x, y, z["base_top"], sw, sl, st, h, "sleeper"))
        pose = Pose(x, y, h)
        for d in across:
            ox, oy = offset_point(pose, d)
            prims.append(Box(ox, oy, z["sleeper_top"], sw, shw, shh, h, "shoulder"))
    return prims
```

- [ ] **Step 5: Implement `core/src/railwaffle/cad/build.py`**

```python
import math

from railwaffle.cad.primitives import AnnularSector, Box

STL_BACKEND = "manifold"  # D-11: set to the value EXP-001 measured; change only with a new decision entry
ARC_CHORD_TOL_MM = 0.01


def _b123d_prim(p):
    from build123d import Box as BBox, Edge, Face, Plane, Pos, Rot, Wire, extrude
    if isinstance(p, Box):
        return Pos(p.x, p.y, p.z0 + p.height / 2) * Rot(0, 0, math.degrees(p.heading)) * BBox(p.length, p.width, p.height)
    a0, a1 = sorted((math.degrees(p.start), math.degrees(p.start + p.sweep)))
    outer = Edge.make_circle(p.r_out, Plane.XY, start_angle=a0, end_angle=a1)
    inner = Edge.make_circle(p.r_in, Plane.XY, start_angle=a0, end_angle=a1)
    caps = [Edge.make_line(inner.position_at(0), outer.position_at(0)),
            Edge.make_line(outer.position_at(1), inner.position_at(1))]
    face = Face(Wire([outer, caps[1], inner, caps[0]]))
    return Pos(p.cx, p.cy, p.z0) * extrude(face, amount=p.height)


def to_build123d(prims):
    part = None
    for p in prims:
        s = _b123d_prim(p)
        part = s if part is None else part + s
    return part


def _manifold_prim(p):
    from manifold3d import CrossSection, Manifold
    if isinstance(p, Box):
        return (Manifold.cube([p.length, p.width, p.height], center=True)
                .rotate([0, 0, math.degrees(p.heading)])
                .translate([p.x, p.y, p.z0 + p.height / 2]))
    step = 2 * math.acos(1 - ARC_CHORD_TOL_MM / p.r_out)
    n = max(2, math.ceil(abs(p.sweep) / step) + 1)
    ts = [p.start + p.sweep * i / (n - 1) for i in range(n)]
    pts = [(p.r_out * math.cos(t), p.r_out * math.sin(t)) for t in ts]
    pts += [(p.r_in * math.cos(t), p.r_in * math.sin(t)) for t in reversed(ts)]
    if p.sweep < 0:
        pts.reverse()  # keep the polygon counter-clockwise
    return Manifold.extrude(CrossSection([pts]), p.height).translate([p.cx, p.cy, p.z0])


def to_manifold(prims):
    from manifold3d import Manifold, OpType
    return Manifold.batch_boolean([_manifold_prim(p) for p in prims], OpType.Add)
```

If `Face(Wire([...]))` rejects unordered edges in the installed build123d, use `Face(Wire.combine([outer, *caps, inner])[0])`, which sorts connected edges. Prove it with `test_backends_agree_on_volume`.

- [ ] **Step 6: Implement `core/src/railwaffle/export/files.py`**

```python
import shutil
import subprocess
from pathlib import Path

from railwaffle.cad import build
from railwaffle.logs import get_logger, log_event

_log = get_logger("export")
BBOX_TOL_MM = 0.05
SOLIDCRAFT = Path(r"F:\SolidCraft\SolidCraft\solidcraft-cli.exe")


def _bbox_errors(size, expected):
    return [f"bbox axis {i}: got {size[i]:.4f}, expected {expected['size'][i]:.4f}"
            for i in range(3) if abs(size[i] - expected["size"][i]) > BBOX_TOL_MM]


def _finish(res: dict, path: Path) -> dict:
    res["ok"] = not res["errors"]
    if not res["ok"] and path.exists():
        path.unlink()
    log_event(_log, "export", **{k: res[k] for k in ("format", "path", "backend", "ok")}, errors=res["errors"])
    return res


def export_stl(prims, expected_bbox: dict, path) -> dict:
    import numpy as np
    import trimesh
    path = Path(path)
    res = {"format": "stl", "path": str(path), "backend": build.STL_BACKEND, "checks": {}, "errors": []}
    try:
        if build.STL_BACKEND == "manifold":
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
        back = trimesh.load(path, force="mesh")
        res["checks"].update({"reader": "trimesh", "watertight": bool(back.is_watertight),
                              "volume": float(back.volume), "bbox": [float(v) for v in back.extents]})
        if not back.is_watertight:
            res["errors"].append("mesh is not watertight")
        if back.volume <= 0:
            res["errors"].append("mesh volume is not positive")
        if abs(back.volume - res["checks"]["writer_volume"]) > 0.005 * res["checks"]["writer_volume"]:
            res["errors"].append("reopened volume differs from written volume by more than 0.5%")
        res["errors"] += _bbox_errors(back.extents, expected_bbox)
    except Exception as e:  # any failure is a failed export, never a success
        res["errors"].append(f"exception: {e!r}")
    return _finish(res, path)


def export_step(prims, expected_bbox: dict, path) -> dict:
    from build123d import export_step as b_export, import_step
    path = Path(path)
    res = {"format": "step", "path": str(path), "backend": "build123d", "checks": {}, "errors": []}
    try:
        part = build.to_build123d(prims)
        b_export(part, str(path))
        back = import_step(str(path))
        solids = back.solids()
        bb = back.bounding_box()
        res["checks"].update({"reader": "build123d (same OCCT kernel; not independent)", "solids": len(solids),
                              "valid": all(s.is_valid() for s in solids), "volume": back.volume,
                              "bbox": [bb.size.X, bb.size.Y, bb.size.Z]})
        if len(solids) != 1:
            res["errors"].append(f"expected 1 solid, found {len(solids)}")
        if not res["checks"]["valid"]:
            res["errors"].append("reimported solid is not valid")
        res["errors"] += _bbox_errors(res["checks"]["bbox"], expected_bbox)
        if SOLIDCRAFT.exists():
            r = subprocess.run([str(SOLIDCRAFT), "eval", str(path)], capture_output=True, text=True, timeout=120)
            res["checks"]["independent_reader"] = {"tool": "solidcraft-cli 0.47.0 eval", "exit": r.returncode,
                                                   "stdout_head": r.stdout[:1500]}
    except Exception as e:
        res["errors"].append(f"exception: {e!r}")
    return _finish(res, path)
```

The independent-reader block runs whenever SolidCraft is installed. Once Task 4 shows which keys `eval` prints, add a bbox comparison against them and make a mismatch an error.

- [ ] **Step 7: Run, expect PASS:** `uv run pytest tests/manufacturing/test_export.py -v`. Then open one exported STL in a slicer (whichever is installed; Bambu Studio is on the dev machine) by hand and confirm it shows as a single part measuring about 100 × 30 × 3.8 mm. Record the result in `TEST_RESULTS.md` as a manual check.

- [ ] **Step 8: Commit**

```powershell
git add -A; git commit -m "feat(cad,export): primitive-based solids with STL/STEP export verified by reopening

Exports that reopen non-watertight, with the wrong bounding box or with a volume mismatch are now deleted and reported as failed."
```

---

### Task 10: Printer profiles (Bambu Studio runtime import, custom printer) and footprint fit with rotation

**Files:**
- Create: `engineering-data/schemas/printer_profile.v1.json`, `core/src/railwaffle/manufacturing/__init__.py` (empty), `core/src/railwaffle/manufacturing/printers.py`
- Test: `core/tests/manufacturing/test_printers.py`

**Interfaces:**
- Produces:
  - `bambu_root() -> Path | None` (`%APPDATA%\BambuStudio` if present).
  - `list_bambu_machines(root: Path) -> list[{"id": "bambu:<name>", "name", "source_ref"}]`, covering machines whose resolved profile has a printable area and height.
  - `resolve_bambu(root: Path, name: str) -> dict`, which merges the `inherits` chain (child wins) across `user/*/machine/` and `system/BBL/machine/`.
  - `bambu_profile(root, name) -> profile`, `custom_profile(x_mm, y_mm, z_mm, nozzle_mm, margin_mm) -> profile`.
  - Profile shape (`printer_profile.v1`): `{id, name, source: "slicer_import"|"user", source_ref, process: "fdm", bed: {shape: "polygon", polygon_mm: [[x,y],...], max_z_mm, excluded_regions: [[[x,y],...]]}, nozzle_mm, margin_mm, margin_provenance, verification}`.
  - `usable_rects(profile) -> list[(x0, y0, x1, y1)]`: maximal free rectangles of the bed bounding box shrunk by the margin, minus excluded regions.
  - `fit(model_or_footprint, printed_height, profile) -> {"fits", "rotation_deg", "needed_mm", "available_mm", "reason", "rect"}`.

Rules:
- The margin is RailWaffle's safety allowance for brim/skirt (spec §13 "do not assume nominal build volume is identical to the usable printable area"). Default 5 mm, labelled `experimental_user_default` and editable.
- Fit tries rotations 0–180° in 0.5° steps plus every convex-hull edge angle. A footprint fits when its rotated extents fit inside some usable rectangle and `printed_height ≤ max_z_mm`. The reported rotation is the first that fits, preferring 0°.
- Slicer files are read at runtime and never copied into the repo (D-05).

- [ ] **Step 1: Write `engineering-data/schemas/printer_profile.v1.json`** (the research §14 schema, adapted to the fields above; `required: ["id","source","process","bed","nozzle_mm","margin_mm"]`).

- [ ] **Step 2: Write the failing tests `core/tests/manufacturing/test_printers.py`**

```python
import json
import os
from pathlib import Path

import pytest
from railwaffle.data.registry import Registry
from railwaffle.generators.track import generate
from railwaffle.manufacturing.printers import (bambu_profile, bambu_root, custom_profile, fit,
                                               list_bambu_machines, usable_rects)


@pytest.fixture(scope="module")
def reg():
    return Registry.load()


@pytest.fixture
def fake_bambu(tmp_path):
    sysdir = tmp_path / "system" / "BBL" / "machine"
    userdir = tmp_path / "user" / "123" / "machine"
    sysdir.mkdir(parents=True)
    userdir.mkdir(parents=True)
    (sysdir / "fdm_machine_common.json").write_text(json.dumps({"name": "fdm_machine_common", "printable_height": "250", "nozzle_diameter": ["0.4"]}))
    (sysdir / "base_common.json").write_text(json.dumps({"name": "base_common", "inherits": "fdm_machine_common",
        "printable_area": ["0x0", "256x0", "256x256", "0x256"], "bed_exclude_area": ["0x0", "18x0", "18x28", "0x28"]}))
    (sysdir / "Test Printer 0.4 nozzle.json").write_text(json.dumps({"name": "Test Printer 0.4 nozzle", "inherits": "base_common"}))
    (userdir / "My copy.json").write_text(json.dumps({"name": "My copy", "inherits": "Test Printer 0.4 nozzle", "printable_height": "240"}))
    return tmp_path


def test_bambu_inherits_chain(fake_bambu):
    p = bambu_profile(fake_bambu, "My copy")
    assert p["bed"]["max_z_mm"] == 240
    assert p["bed"]["polygon_mm"][2] == [256, 256]
    assert p["bed"]["excluded_regions"] == [[[0, 0], [18, 0], [18, 28], [0, 28]]]
    assert p["nozzle_mm"] == 0.4 and p["source"] == "slicer_import"


def test_list_machines_skips_abstract_bases(fake_bambu):
    names = {m["name"] for m in list_bambu_machines(fake_bambu)}
    assert {"Test Printer 0.4 nozzle", "My copy"} <= names
    assert "fdm_machine_common" not in names


def test_usable_rects_avoid_exclusion(fake_bambu):
    rects = usable_rects(bambu_profile(fake_bambu, "My copy"))
    for x0, y0, x1, y1 in rects:
        assert x0 >= 18 or y0 >= 28 or x1 <= 0 or y1 <= 0


def test_straight_fits_at_zero_rotation(reg):
    m = generate(reg, {"scale_id": "nmra-ho", "kind": "straight", "length_mm": 240})
    r = fit(m["footprint"], m["printed_bbox"]["size"][2], custom_profile(256, 256, 250, 0.4, 5))
    assert r["fits"] and r["rotation_deg"] == 0


def test_long_straight_fits_diagonally(reg):
    m = generate(reg, {"scale_id": "nmra-ho", "kind": "straight", "length_mm": 300})
    r = fit(m["footprint"], m["printed_bbox"]["size"][2], custom_profile(256, 256, 250, 0.4, 5))
    assert r["fits"] and 30 < r["rotation_deg"] < 60


def test_too_long_does_not_fit(reg):
    m = generate(reg, {"scale_id": "nmra-ho", "kind": "straight", "length_mm": 400})
    r = fit(m["footprint"], m["printed_bbox"]["size"][2], custom_profile(256, 256, 250, 0.4, 5))
    assert not r["fits"] and "usable" in r["reason"]


def test_height_limit(reg):
    m = generate(reg, {"scale_id": "nmra-ho", "kind": "straight", "length_mm": 50})
    r = fit(m["footprint"], 300, custom_profile(256, 256, 250, 0.4, 5))
    assert not r["fits"] and "height" in r["reason"]


@pytest.mark.skipif(bambu_root() is None, reason="Bambu Studio not installed")
def test_real_install_lists_something():
    assert list_bambu_machines(bambu_root())
```

Hand check for the diagonal case: a 300 × 30 footprint at 45° projects to (300 + 30)/√2 = 233.3 per axis, which fits the 246 × 246 usable square. The 400 mm piece projects to 304.1 and does not fit.

- [ ] **Step 3: Run, expect FAIL.**

- [ ] **Step 4: Implement `core/src/railwaffle/manufacturing/printers.py`**

```python
import json
import math
import os
from pathlib import Path

DEFAULT_MARGIN_MM = 5.0


def bambu_root() -> Path | None:
    p = Path(os.environ.get("APPDATA", "")) / "BambuStudio"
    return p if p.is_dir() else None


def _index(root: Path) -> dict[str, Path]:
    files = {}
    for f in sorted((root / "system" / "BBL" / "machine").glob("*.json")):
        files[f.stem] = f
    for f in sorted(root.glob("user/*/machine/*.json")):
        files[f.stem] = f  # user presets shadow system ones of the same name
    return files


def resolve_bambu(root: Path, name: str) -> dict:
    idx, merged, chain, seen = _index(root), {}, [], set()
    while name and name not in seen:
        seen.add(name)
        f = idx.get(name)
        if f is None:
            break
        data = json.loads(f.read_text(encoding="utf-8"))
        chain.append(str(f))
        merged = {**data, **merged}
        name = data.get("inherits")
    merged["_chain"] = chain
    return merged


def _pts(values) -> list[list[float]]:
    out = []
    for v in values or []:
        x, y = str(v).lower().split("x")
        out.append([float(x), float(y)])
    return out


def bambu_profile(root: Path, name: str) -> dict:
    r = resolve_bambu(root, name)
    if "printable_area" not in r or "printable_height" not in r:
        raise ValueError(f"Bambu machine {name!r} has no printable area/height after resolving inherits")
    excl = _pts(r.get("bed_exclude_area"))
    nozzle = r.get("nozzle_diameter", ["0.4"])
    return {"id": f"bambu:{name}", "name": name, "source": "slicer_import", "source_ref": r["_chain"],
            "process": "fdm", "nozzle_mm": float(nozzle[0] if isinstance(nozzle, list) else nozzle),
            "bed": {"shape": "polygon", "polygon_mm": _pts(r["printable_area"]),
                    "max_z_mm": float(r["printable_height"]), "excluded_regions": [excl] if excl else []},
            "margin_mm": DEFAULT_MARGIN_MM, "margin_provenance": "experimental_user_default",
            "verification": "slicer_import_unverified"}


def list_bambu_machines(root: Path) -> list[dict]:
    out = []
    user_dir = root / "user"
    for name, f in _index(root).items():
        r = resolve_bambu(root, name)
        complete = "printable_area" in r and "printable_height" in r
        concrete = user_dir in f.parents or "nozzle" in name.lower()  # drops abstract fdm_* bases
        if complete and concrete:
            out.append({"id": f"bambu:{name}", "name": name, "source_ref": str(f)})
    return out


def custom_profile(x_mm, y_mm, z_mm, nozzle_mm, margin_mm=DEFAULT_MARGIN_MM) -> dict:
    return {"id": f"custom:{x_mm}x{y_mm}x{z_mm}", "name": f"Custom {x_mm}×{y_mm}×{z_mm} mm", "source": "user",
            "source_ref": None, "process": "fdm", "nozzle_mm": float(nozzle_mm),
            "bed": {"shape": "polygon", "polygon_mm": [[0, 0], [x_mm, 0], [x_mm, y_mm], [0, y_mm]],
                    "max_z_mm": float(z_mm), "excluded_regions": []},
            "margin_mm": float(margin_mm), "margin_provenance": "user", "verification": "user_defined"}


def _bbox(poly):
    xs, ys = [p[0] for p in poly], [p[1] for p in poly]
    return min(xs), min(ys), max(xs), max(ys)


def usable_rects(profile: dict) -> list[tuple]:
    m = profile["margin_mm"]
    x0, y0, x1, y1 = _bbox(profile["bed"]["polygon_mm"])
    rects = [(x0 + m, y0 + m, x1 - m, y1 - m)]
    for region in profile["bed"]["excluded_regions"]:
        ex0, ey0, ex1, ey1 = _bbox(region)
        ex0, ey0, ex1, ey1 = ex0 - m, ey0 - m, ex1 + m, ey1 + m
        nxt = []
        for a0, b0, a1, b1 in rects:
            if ex1 <= a0 or ex0 >= a1 or ey1 <= b0 or ey0 >= b1:
                nxt.append((a0, b0, a1, b1))
                continue
            for r in ((a0, b0, ex0, b1), (ex1, b0, a1, b1), (a0, b0, a1, ey0), (a0, ey1, a1, b1)):
                if r[2] - r[0] > 0 and r[3] - r[1] > 0:
                    nxt.append(r)
        rects = nxt
    return rects


def _hull(pts):
    pts = sorted(set(map(tuple, pts)))
    if len(pts) <= 2:
        return pts
    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lower, upper = [], []
    for p in pts:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], p) <= 0:
            lower.pop()
        lower.append(p)
    for p in reversed(pts):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], p) <= 0:
            upper.pop()
        upper.append(p)
    return lower[:-1] + upper[:-1]


def fit(footprint, printed_height: float, profile: dict) -> dict:
    zmax = profile["bed"]["max_z_mm"]
    if printed_height > zmax:
        return {"fits": False, "rotation_deg": None, "needed_mm": printed_height, "available_mm": zmax,
                "reason": f"Part height {printed_height:.1f} mm exceeds the printer's max height {zmax:.1f} mm.", "rect": None}
    hull = _hull(footprint)
    angles = [i * 0.5 for i in range(360)]
    for i in range(len(hull)):
        (ax, ay), (bx, by) = hull[i], hull[(i + 1) % len(hull)]
        angles.append(-math.degrees(math.atan2(by - ay, bx - ax)) % 180)
    rects = usable_rects(profile)
    best = None
    for deg in angles:
        t = math.radians(deg)
        c, s = math.cos(t), math.sin(t)
        xs = [x * c - y * s for x, y in hull]
        ys = [x * s + y * c for x, y in hull]
        w, h = max(xs) - min(xs), max(ys) - min(ys)
        if best is None or w * h < best[1] * best[2]:
            best = (deg, w, h)
        for r in rects:
            if w <= r[2] - r[0] + 1e-9 and h <= r[3] - r[1] + 1e-9:
                return {"fits": True, "rotation_deg": deg, "needed_mm": [w, h], "available_mm": [r[2] - r[0], r[3] - r[1]],
                        "reason": "", "rect": r}
    biggest = max(rects, key=lambda r: (r[2] - r[0]) * (r[3] - r[1]), default=None)
    return {"fits": False, "rotation_deg": None, "needed_mm": [best[1], best[2]],
            "available_mm": None if biggest is None else [biggest[2] - biggest[0], biggest[3] - biggest[1]],
            "reason": f"Footprint {best[1]:.1f} × {best[2]:.1f} mm does not fit any usable bed area at any rotation.",
            "rect": None}
```

The fake fixture's `base_common` has a printable area but no "nozzle" in its name and is not a user preset, so `list_bambu_machines` excludes it; add `assert "base_common" not in names` to `test_list_machines_skips_abstract_bases`.

- [ ] **Step 5: Run, expect PASS:** `uv run pytest tests/manufacturing/test_printers.py -v`. Run once against the real install: `uv run python -c "from railwaffle.manufacturing.printers import *; r=bambu_root(); ms=list_bambu_machines(r); print(len(ms)); print(bambu_profile(r, 'Bambu Lab A1 mini 0.4 nozzle')['bed'])"`. Paste the A1 mini bed into `TEST_RESULTS.md`.

- [ ] **Step 6: Commit**

```powershell
git add -A; git commit -m "feat(manufacturing): Bambu Studio runtime printer import and rotated footprint fit

Parts whose footprint or height exceeds the usable bed (after margin and excluded regions) are now reported as not fitting;
fit uses the real footprint at any rotation rather than centreline length."
```

---

### Task 10b: Printer database (common printers with sourced bed sizes, plus user-saved printers)

The owner's request (2026-11-28): users must be able to pick their printer from a list and get the right bed size, **not only** from printers already set up in their own Bambu Studio. Task 10's runtime slicer import stays as an extra source. This task adds a RailWaffle-owned database of common printers, built from manufacturers' published specifications. Spec §13 says "Provide basic manually verified printer profiles even if no slicer is installed."

**Data rules** (record as D-13):
- A bed size is a manufacturer fact, so it can be recorded with its source. Slicer profile *files* are never copied (D-05).
- Every entry carries the manufacturer, model, process, bed shape and dimensions, default nozzle, `source {type, url, locator, date_verified}`, `values_as_published` (the spec-page wording, e.g. "256 × 256 × 256 mm³"), `verification` and `confidence`.
- `verification: "verified_manufacturer"` needs a manufacturer URL, `date_verified` and `values_as_published`; a test enforces this. Everything else is `unverified`, and the UI badges it.
- The seed values below were written from memory while planning, so they start as **unverified, confidence L**. Step 5 checks each one against the manufacturer's page. A value that cannot be confirmed stays unverified and badged; it is never upgraded by guessing.
- The listed size is the **nominal build volume**. RailWaffle still subtracts the safety margin and excluded regions before fit (spec §13: nominal ≠ usable).
- Users can save their own printers, including edited copies of database entries, to `<project root>\printers.user.json`. The shipped database is never modified.

**Files:**
- Create: `engineering-data/schemas/printer_entry.v1.json`, `engineering-data/printer-profiles/printers.v1.json`, `core/src/railwaffle/manufacturing/printer_db.py`, `docs/Manufacturing/PRINTER_DATABASE.md`
- Modify: `core/src/railwaffle/manufacturing/printers.py` (circular beds in `usable_rects`)
- Test: `core/tests/manufacturing/test_printer_db.py`

**Interfaces:**
- Consumes: `printers.fit`, `printers.usable_rects`, `printers.DEFAULT_MARGIN_MM` (Task 10).
- Produces:
  - `printer_db.load(root: Path | None = None) -> list[dict]`: schema-validated entries; raises `ValueError` naming the entry on a bad record or duplicate id.
  - `printer_db.search(entries, query: str) -> list[dict]`: case-insensitive match on manufacturer, model and aliases; every query word must match.
  - `printer_db.to_profile(entry: dict, margin_mm: float | None = None) -> dict`: a `printer_profile.v1` dict usable by `printers.fit`, with `source: "database"` or `"user"` and the entry's `verification` carried through.
  - `printer_db.load_user(path: Path) -> list[dict]` and `printer_db.save_user(path: Path, entry: dict) -> dict`, which validate, force `source.type = "user"` and give the entry the id `user-<slug>`, replacing an existing user entry with the same id.
  - `printers.usable_rects` gains circular beds: for `bed.shape == "circle"` it returns the inscribed square `side = diameter/√2 − 2·margin`, centred on the bed. This is conservative, and the docs say so.

- [ ] **Step 1: Write `engineering-data/schemas/printer_entry.v1.json`**

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "railwaffle/printer_entry.v1",
  "type": "object",
  "required": ["id", "manufacturer", "model", "process", "bed", "nozzle_mm_default", "source", "verification", "confidence"],
  "additionalProperties": false,
  "properties": {
    "id": {"type": "string", "pattern": "^[a-z0-9-]+$"},
    "manufacturer": {"type": "string"},
    "model": {"type": "string"},
    "aliases": {"type": "array", "items": {"type": "string"}},
    "process": {"enum": ["fdm", "msla", "sls", "belt"]},
    "bed": {
      "type": "object",
      "required": ["shape", "max_z_mm"],
      "additionalProperties": false,
      "properties": {
        "shape": {"enum": ["rect", "circle"]},
        "x_mm": {"type": "number", "exclusiveMinimum": 0},
        "y_mm": {"type": "number", "exclusiveMinimum": 0},
        "diameter_mm": {"type": "number", "exclusiveMinimum": 0},
        "max_z_mm": {"type": "number", "exclusiveMinimum": 0},
        "excluded_regions": {"type": "array", "items": {"type": "array", "items": {"type": "array", "items": {"type": "number"}, "minItems": 2, "maxItems": 2}}}
      },
      "allOf": [
        {"if": {"properties": {"shape": {"const": "rect"}}}, "then": {"required": ["x_mm", "y_mm"]}},
        {"if": {"properties": {"shape": {"const": "circle"}}}, "then": {"required": ["diameter_mm"]}}
      ]
    },
    "nozzle_mm_default": {"type": "number", "exclusiveMinimum": 0},
    "source": {
      "type": "object",
      "required": ["type"],
      "additionalProperties": false,
      "properties": {
        "type": {"enum": ["manufacturer_spec", "slicer_install_observation", "user", "memory_unverified"]},
        "url": {"type": ["string", "null"]},
        "locator": {"type": ["string", "null"]},
        "date_verified": {"type": ["string", "null"]}
      }
    },
    "values_as_published": {"type": ["string", "null"]},
    "verification": {"enum": ["verified_manufacturer", "unverified", "user_defined"]},
    "confidence": {"enum": ["H", "M", "L"]},
    "notes": {"type": "string"}
  }
}
```

- [ ] **Step 2: Write the seed `engineering-data/printer-profiles/printers.v1.json`**

Every row starts as `"source": {"type": "memory_unverified", "url": null, "locator": null, "date_verified": null}`, `"values_as_published": null`, `"verification": "unverified"`, `"confidence": "L"`, `"nozzle_mm_default": 0.4`, `"process": "fdm"`. The data:

| id | manufacturer | model | bed |
|---|---|---|---|
| bambu-lab-x1-carbon | Bambu Lab | X1 Carbon (aliases: X1C) | rect 256 × 256, Z 256 |
| bambu-lab-x1e | Bambu Lab | X1E | rect 256 × 256, Z 256 |
| bambu-lab-p1s | Bambu Lab | P1S | rect 256 × 256, Z 256 |
| bambu-lab-p1p | Bambu Lab | P1P | rect 256 × 256, Z 256 |
| bambu-lab-a1 | Bambu Lab | A1 | rect 256 × 256, Z 256 |
| bambu-lab-a1-mini | Bambu Lab | A1 mini | rect 180 × 180, Z 180 |
| prusa-mk4s | Prusa Research | Original Prusa MK4S (aliases: MK4) | rect 250 × 210, Z 220 |
| prusa-mini-plus | Prusa Research | Original Prusa MINI+ | rect 180 × 180, Z 180 |
| prusa-xl | Prusa Research | Original Prusa XL | rect 360 × 360, Z 360 |
| prusa-core-one | Prusa Research | Prusa CORE One | rect 250 × 220, Z 270 |
| creality-ender-3-v2 | Creality | Ender-3 V2 | rect 220 × 220, Z 250 |
| creality-ender-3-v3-se | Creality | Ender-3 V3 SE | rect 220 × 220, Z 250 |
| creality-ender-3-s1 | Creality | Ender-3 S1 | rect 220 × 220, Z 270 |
| creality-k1 | Creality | K1 (aliases: K1C) | rect 220 × 220, Z 250 |
| creality-k1-max | Creality | K1 Max | rect 300 × 300, Z 300 |
| creality-ender-5-s1 | Creality | Ender-5 S1 | rect 220 × 220, Z 280 |
| elegoo-neptune-4-pro | Elegoo | Neptune 4 Pro | rect 225 × 225, Z 265 |
| elegoo-neptune-4-max | Elegoo | Neptune 4 Max | rect 420 × 420, Z 480 |
| anycubic-kobra-3 | Anycubic | Kobra 3 | rect 250 × 250, Z 260 |
| anycubic-kobra-2-neo | Anycubic | Kobra 2 Neo | rect 220 × 220, Z 250 |
| sovol-sv06 | Sovol | SV06 | rect 220 × 220, Z 250 |
| voron-2-4-350 | Voron Design (open-source kit) | Voron 2.4 350 | rect 350 × 350, Z 340 |
| flsun-v400 | FLSUN | V400 (delta) | circle Ø300, Z 410 |

One extra fact comes from this machine's installed Bambu Studio (2026-11-28 audit): the X1 Carbon system profile declares `bed_exclude_area` `0x0, 18x0, 18x28, 0x28`. Record it on `bambu-lab-x1-carbon` as `excluded_regions: [[[0,0],[18,0],[18,28],[0,28]]]`, noting "observed in Bambu Studio's installed profile; the dimension is recorded, the file is not copied". Do not copy it to other models unless their own manufacturer source or installed profile shows it.

Example of one full row:

```json
{"id": "bambu-lab-a1-mini", "manufacturer": "Bambu Lab", "model": "A1 mini", "aliases": [], "process": "fdm",
 "bed": {"shape": "rect", "x_mm": 180, "y_mm": 180, "max_z_mm": 180, "excluded_regions": []},
 "nozzle_mm_default": 0.4,
 "source": {"type": "memory_unverified", "url": null, "locator": null, "date_verified": null},
 "values_as_published": null, "verification": "unverified", "confidence": "L",
 "notes": "Nominal build volume; usable area is smaller after margin."}
```

- [ ] **Step 3: Write the failing tests `core/tests/manufacturing/test_printer_db.py`**

```python
import json
import math

import pytest
from railwaffle.manufacturing import printer_db
from railwaffle.manufacturing.printers import custom_profile, fit, usable_rects


@pytest.fixture(scope="module")
def db():
    return printer_db.load()


def test_loads_unique_ids(db):
    ids = [e["id"] for e in db]
    assert len(ids) == len(set(ids)) and len(ids) >= 20


def test_verified_entries_carry_their_evidence(db):
    for e in db:
        if e["verification"] == "verified_manufacturer":
            s = e["source"]
            assert s["type"] == "manufacturer_spec" and s["url"] and s["date_verified"] and e["values_as_published"], e["id"]
        else:
            assert e["verification"] in ("unverified", "user_defined")


def test_search_matches_all_words(db):
    hits = printer_db.search(db, "bambu mini")
    assert [h["id"] for h in hits] == ["bambu-lab-a1-mini"]
    assert printer_db.search(db, "x1c")[0]["id"] == "bambu-lab-x1-carbon"


def test_to_profile_rect_and_fit(db):
    e = next(e for e in db if e["id"] == "bambu-lab-a1-mini")
    p = printer_db.to_profile(e)
    assert p["bed"]["polygon_mm"] == [[0, 0], [180, 0], [180, 180], [0, 180]]
    assert p["source"] == "database" and p["verification"] == e["verification"]
    assert fit([[0, -15], [160, -15], [160, 15], [0, 15]], 4, p)["fits"]


def test_circle_bed_uses_inscribed_square(db):
    e = next(e for e in db if e["bed"]["shape"] == "circle")
    p = printer_db.to_profile(e, margin_mm=5)
    (x0, y0, x1, y1), = usable_rects(p)
    assert x1 - x0 == pytest.approx(e["bed"]["diameter_mm"] / math.sqrt(2) - 10)


def test_bad_entry_rejected(tmp_path):
    from railwaffle import REPO_ROOT
    import shutil
    root = tmp_path / "engineering-data"
    shutil.copytree(REPO_ROOT / "engineering-data", root)
    f = root / "printer-profiles" / "printers.v1.json"
    data = json.loads(f.read_text())
    data[0]["verification"] = "verified_manufacturer"  # no URL/date: must be refused
    f.write_text(json.dumps(data))
    with pytest.raises(ValueError, match=data[0]["id"]):
        printer_db.load(root)


def test_user_printers_round_trip_without_touching_database(tmp_path, db):
    path = tmp_path / "printers.user.json"
    base = next(e for e in db if e["id"] == "bambu-lab-a1")
    saved = printer_db.save_user(path, {**base, "model": "A1 (my enclosure)", "bed": {**base["bed"], "max_z_mm": 200}})
    assert saved["id"].startswith("user-") and saved["source"]["type"] == "user"
    assert printer_db.load_user(path)[0]["bed"]["max_z_mm"] == 200
    assert next(e for e in printer_db.load() if e["id"] == "bambu-lab-a1")["bed"]["max_z_mm"] == 256
```

Run: `uv run pytest tests/manufacturing/test_printer_db.py -v` → FAIL (module missing).

- [ ] **Step 4: Implement `core/src/railwaffle/manufacturing/printer_db.py` and the circle case**

```python
import json
import math
import re
from pathlib import Path

from jsonschema import Draft202012Validator

from railwaffle import REPO_ROOT
from railwaffle.manufacturing.printers import DEFAULT_MARGIN_MM


def _validator(root: Path) -> Draft202012Validator:
    return Draft202012Validator(json.loads((root / "schemas" / "printer_entry.v1.json").read_text(encoding="utf-8")))


def _check(v: Draft202012Validator, e: dict) -> None:
    errs = sorted(v.iter_errors(e), key=str)
    if errs:
        raise ValueError(f"printer {e.get('id')}: {errs[0].message}")
    if e["verification"] == "verified_manufacturer":
        s = e["source"]
        if not (s["type"] == "manufacturer_spec" and s.get("url") and s.get("date_verified") and e.get("values_as_published")):
            raise ValueError(f"printer {e['id']}: verified_manufacturer needs a manufacturer URL, date_verified and values_as_published")


def load(root: Path | None = None) -> list[dict]:
    root = Path(root or REPO_ROOT / "engineering-data")
    v = _validator(root)
    entries, seen = json.loads((root / "printer-profiles" / "printers.v1.json").read_text(encoding="utf-8")), set()
    for e in entries:
        _check(v, e)
        if e["id"] in seen:
            raise ValueError(f"printer {e['id']}: duplicate id")
        seen.add(e["id"])
    return sorted(entries, key=lambda e: (e["manufacturer"].lower(), e["model"].lower()))


def search(entries: list[dict], query: str) -> list[dict]:
    words = query.lower().split()
    def text(e):
        return " ".join([e["manufacturer"], e["model"], *e.get("aliases", [])]).lower()
    return [e for e in entries if all(w in text(e) for w in words)]


def to_profile(entry: dict, margin_mm: float | None = None) -> dict:
    b = entry["bed"]
    if b["shape"] == "rect":
        poly = [[0, 0], [b["x_mm"], 0], [b["x_mm"], b["y_mm"]], [0, b["y_mm"]]]
    else:
        r = b["diameter_mm"] / 2
        poly = [[r * math.cos(2 * math.pi * i / 64), r * math.sin(2 * math.pi * i / 64)] for i in range(64)]
    is_user = entry["source"]["type"] == "user"
    return {"id": f"{'user' if is_user else 'db'}:{entry['id']}", "name": f"{entry['manufacturer']} {entry['model']}",
            "source": "user" if is_user else "database", "source_ref": entry["source"], "process": entry["process"],
            "nozzle_mm": entry["nozzle_mm_default"],
            "bed": {"shape": b["shape"], "polygon_mm": poly, "diameter_mm": b.get("diameter_mm"),
                    "max_z_mm": b["max_z_mm"], "excluded_regions": b.get("excluded_regions", [])},
            "margin_mm": DEFAULT_MARGIN_MM if margin_mm is None else margin_mm,
            "margin_provenance": "experimental_user_default" if margin_mm is None else "user",
            "verification": entry["verification"]}


def _slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def load_user(path: Path) -> list[dict]:
    path = Path(path)
    if not path.exists():
        return []
    v = _validator(REPO_ROOT / "engineering-data")
    entries = json.loads(path.read_text(encoding="utf-8"))
    for e in entries:
        _check(v, e)
    return entries


def save_user(path: Path, entry: dict) -> dict:
    e = {**entry, "id": "user-" + _slug(f"{entry['manufacturer']} {entry['model']}"),
         "source": {"type": "user", "url": None, "locator": None, "date_verified": None},
         "verification": "user_defined", "confidence": "M"}
    _check(_validator(REPO_ROOT / "engineering-data"), e)
    entries = [x for x in load_user(path) if x["id"] != e["id"]] + [e]
    Path(path).write_text(json.dumps(entries, indent=2), encoding="utf-8")
    return e
```

In `printers.py`, start `usable_rects` with the circle case:

```python
def usable_rects(profile: dict) -> list[tuple]:
    m = profile["margin_mm"]
    if profile["bed"].get("shape") == "circle":
        half = profile["bed"]["diameter_mm"] / 2 / math.sqrt(2) - m
        return [(-half, -half, half, half)] if half > 0 else []
    ...  # existing rectangle/exclusion logic unchanged
```

Run: `uv run pytest tests/manufacturing -v` → PASS.

- [ ] **Step 5: Verify the seed against manufacturer pages (research step; never guess)**

For each entry, open the manufacturer's own product or specification page (bambulab.com, prusa3d.com, creality.com, elegoo.com, anycubic.com, sovol3d.com, vorondesign.com, flsun3d.com) with the web-fetch tool. Find the build-volume line. Then:
- If it matches, set `source.type = "manufacturer_spec"`, `url`, `locator` (e.g. "Specs → Build Volume"), `date_verified` (today), `values_as_published` (copy the wording exactly), `verification = "verified_manufacturer"`, `confidence = "H"`.
- If it differs, correct the numbers to the published ones and record the old value in `notes`.
- If the page cannot be reached or does not state the volume, leave the entry unverified and say why in `notes`.
- If the page states more than one volume (e.g. single- vs dual-nozzle), make one entry per variant.

Record a summary table (id, published, url, date, outcome) in `docs/Manufacturing/PRINTER_DATABASE.md`, together with the rules from the top of this task and how to add a printer. Add a research card RT-010 "unverified printer entries" listing whatever remains unverified.

- [ ] **Step 6: Commit**

```powershell
git add -A; git commit -m "feat(manufacturing): sourced printer bed database with user-saved printers

Printer entries claiming manufacturer verification without a URL, date and published wording are now refused;
users get correct bed sizes without having a slicer installed, and their own edits never touch the shipped database."
```

---

### Task 11: One service API, used by the `rw` CLI and a JSON-lines RPC server (stdio + localhost HTTP)

**Files:**
- Create: `core/src/railwaffle/service.py`, `core/src/railwaffle/rpc.py`, `core/src/railwaffle/cli.py`
- Test: `core/tests/unit/test_service_rpc.py`

**Interfaces:**
- Consumes: everything above.
- Produces the RPC envelope `railwaffle.rpc/1`. Request `{"id": str, "method": str, "params": {}}`; response `{"id", "ok": true, "result"}` or `{"id", "ok": false, "error": {"code": "invalid_params"|"forbidden"|"not_found"|"internal", "message", "details"}}`. One JSON object per line on stdio; `POST /rpc` with the same body over HTTP on `127.0.0.1` only.
- Methods (only working ones are registered):

| Method | Params | Result |
|---|---|---|
| `meta.version` | – | `{version, generator, rpc, python, deps:{build123d, manifold3d, trimesh}}` |
| `scale.list` | – | list of scale dicts (id, label, body, ratio, model_gauge_mm, track_rule_set, min_radius_floor_mm, experimental_defaults, provenance) |
| `rail_profile.list` | – | list of rail profile dicts |
| `printer.list` | – | `[{id, name, manufacturer, aliases, bed, verification, source}]`: database printers (`db:<id>`, Task 10b), the user's saved printers (`user:<id>`), local Bambu Studio presets (`bambu:<name>`), then `custom` |
| `printer.get` | `{printer}` | profile |
| `printer.save_user` | `{entry}` (a `printer_entry.v1` without id/source) | the saved entry; written to `<project root>\printers.user.json` |
| `track.generate` | `{params, printer?, overrides?}` | `{model|null, findings, statuses, fit|null, preview, overrides_rejected}` |
| `track.export` | `{params, formats: ["stl","step"], out_dir, printer?}` | `{exports: [report...]}` (refuses unless geometry is valid) |
| `calibration.export` | `{params, out_dir, printer?}` | Task 12 |

- `printer` param: `{"id": "db:<id>"}`, `{"id": "user:<id>"}`, `{"id": "bambu:<name>"}` (each may add `margin_mm`), or `{"id": "custom", "x_mm", "y_mm", "z_mm", "nozzle_mm", "margin_mm"}`.
- `preview` = `{"primitives": [{"type": "box"|"sector", ...fields}], "rails": [{"side": "left"|"right", "points": [[x,y,z]...], "head_width_mm", "height_mm", "preview_only": true}]}`. Rail polylines are sampled every ≤ 2 mm at the rail-centre offset and labelled preview-only, because hybrid mode does not print rails and no full cross-section is verified.
- File writes: `out_dir` must resolve inside `RW_PROJECT_ROOT` (default `%USERPROFILE%\Documents\RailWaffle`), otherwise `PermissionError` → `forbidden`.

- [ ] **Step 1: Write the failing tests `core/tests/unit/test_service_rpc.py`**

```python
import json

import pytest
from railwaffle import rpc, service


@pytest.fixture(autouse=True)
def project_root(tmp_path, monkeypatch):
    monkeypatch.setenv("RW_PROJECT_ROOT", str(tmp_path))
    return tmp_path


CUSTOM = {"id": "custom", "x_mm": 256, "y_mm": 256, "z_mm": 250, "nozzle_mm": 0.4, "margin_mm": 5}


def call(method, params=None):
    return rpc.handle({"id": "1", "method": method, "params": params or {}})


def test_scale_list():
    r = call("scale.list")
    assert r["ok"] and {s["id"] for s in r["result"]} >= {"nmra-ho", "nmra-n"}


def test_generate_returns_three_statuses_and_preview():
    r = call("track.generate", {"params": {"scale_id": "nmra-ho", "kind": "straight", "length_mm": 100}, "printer": CUSTOM})
    res = r["result"]
    assert res["statuses"]["geometry"] == "valid" and res["fit"]["fits"]
    assert any(p["type"] == "box" for p in res["preview"]["primitives"])
    assert all(rl["preview_only"] for rl in res["preview"]["rails"])


def test_invalid_geometry_is_a_result_not_an_error():
    r = call("track.generate", {"params": {"scale_id": "nmra-ho", "kind": "curve", "radius_mm": 10, "angle_deg": 30}})
    assert r["ok"] and r["result"]["model"] is None
    assert r["result"]["statuses"]["geometry"] == "invalid"


def test_bad_params_are_invalid_params():
    r = call("track.generate", {"params": {"scale_id": "nope", "kind": "straight", "length_mm": 10}})
    assert not r["ok"] and r["error"]["code"] in ("invalid_params", "not_found")


def test_export_inside_root(project_root):
    r = call("track.export", {"params": {"scale_id": "nmra-ho", "kind": "straight", "length_mm": 60},
                              "formats": ["stl", "step"], "out_dir": str(project_root / "out")})
    assert r["ok"] and all(e["ok"] for e in r["result"]["exports"])


def test_export_outside_root_forbidden(tmp_path_factory):
    other = tmp_path_factory.mktemp("elsewhere")
    r = call("track.export", {"params": {"scale_id": "nmra-ho", "kind": "straight", "length_mm": 60},
                              "formats": ["stl"], "out_dir": str(other)})
    assert not r["ok"] and r["error"]["code"] == "forbidden"


def test_export_refuses_invalid_geometry(project_root):
    r = call("track.export", {"params": {"scale_id": "nmra-ho", "kind": "curve", "radius_mm": 10, "angle_deg": 30},
                              "formats": ["stl"], "out_dir": str(project_root)})
    assert not r["ok"] and r["error"]["code"] == "invalid_params"


def test_printer_list_has_database_entries_without_a_slicer(monkeypatch):
    from railwaffle.manufacturing import printers
    monkeypatch.setattr(printers, "bambu_root", lambda: None)
    ids = [p["id"] for p in call("printer.list")["result"]]
    assert "db:bambu-lab-a1-mini" in ids and "db:prusa-mk4s" in ids and ids[-1] == "custom"


def test_database_printer_drives_fit():
    r = call("track.generate", {"params": {"scale_id": "nmra-ho", "kind": "straight", "length_mm": 240},
                                "printer": {"id": "db:bambu-lab-a1-mini"}})
    assert r["result"]["fit"]["fits"] is False  # 240 × 30 does not fit 170 × 170 usable at any rotation


def test_saved_user_printer_is_listed_and_usable(project_root):
    entry = {"manufacturer": "Home", "model": "Big box", "process": "fdm", "nozzle_mm_default": 0.6,
             "bed": {"shape": "rect", "x_mm": 400, "y_mm": 400, "max_z_mm": 400}}
    saved = call("printer.save_user", {"entry": entry})["result"]
    assert (project_root / "printers.user.json").exists()
    r = call("track.generate", {"params": {"scale_id": "nmra-ho", "kind": "straight", "length_mm": 300},
                                "printer": {"id": f"user:{saved['id']}"}})
    assert r["result"]["fit"]["fits"] and r["result"]["fit"]["rotation_deg"] == 0


def test_unknown_method():
    assert call("rw.magic")["error"]["code"] == "not_found"
```

- [ ] **Step 2: Run, expect FAIL.**

- [ ] **Step 3: Implement `core/src/railwaffle/service.py`**

```python
import os
import platform
import uuid
from functools import lru_cache
from importlib.metadata import version as _v
from pathlib import Path

from railwaffle import GENERATOR_VERSION, __version__
from railwaffle.cad.primitives import AnnularSector, from_model
from railwaffle.data.registry import Registry
from railwaffle.export.files import export_step, export_stl
from railwaffle.generators.track import GeometryInvalid, generate
from railwaffle.geometry.path import Arc, Line, offset_point
from railwaffle.logs import get_logger, log_event
from railwaffle.manufacturing import printer_db, printers
from railwaffle.validation.findings import apply_overrides, evaluate, from_invalid, statuses

_log = get_logger("service")


@lru_cache(maxsize=1)
def registry() -> Registry:
    return Registry.load()


def project_root() -> Path:
    return Path(os.environ.get("RW_PROJECT_ROOT", Path.home() / "Documents" / "RailWaffle")).resolve()


def safe_out_dir(out_dir: str) -> Path:
    root, target = project_root(), Path(out_dir).resolve()
    if target != root and root not in target.parents:
        raise PermissionError(f"{target} is outside the project folder {root}")
    target.mkdir(parents=True, exist_ok=True)
    return target


def meta() -> dict:
    return {"version": __version__, "generator": GENERATOR_VERSION, "rpc": "railwaffle.rpc/1",
            "python": platform.python_version(),
            "deps": {d: _v(d) for d in ("build123d", "manifold3d", "trimesh")}, "project_root": str(project_root())}


def scale_list() -> list:
    return list(registry().scales.values())


def rail_profile_list() -> list:
    return list(registry().rail_profiles.values())


def _user_printers_path() -> Path:
    return project_root() / "printers.user.json"


def _summary(e: dict) -> str:
    b = e["bed"]
    size = f"{b['x_mm']:g} × {b['y_mm']:g}" if b["shape"] == "rect" else f"Ø{b['diameter_mm']:g}"
    return f"{size} × {b['max_z_mm']:g} mm"


def printer_list() -> list:
    """Database printers first, then the user's saved printers, then the local Bambu Studio presets, then custom."""
    out = [{"id": f"db:{e['id']}", "name": f"{e['manufacturer']} {e['model']}", "manufacturer": e["manufacturer"],
            "aliases": e.get("aliases", []), "bed": _summary(e), "verification": e["verification"], "source": "database"}
           for e in printer_db.load()]
    out += [{"id": f"user:{e['id']}", "name": f"{e['manufacturer']} {e['model']}", "manufacturer": e["manufacturer"],
             "aliases": [], "bed": _summary(e), "verification": "user_defined", "source": "user"}
            for e in printer_db.load_user(_user_printers_path())]
    root = printers.bambu_root()
    if root:
        out += [{**m, "manufacturer": "From your Bambu Studio", "aliases": [], "bed": "",
                 "verification": "slicer_import_unverified", "source": "slicer_import"}
                for m in printers.list_bambu_machines(root)]
    out.append({"id": "custom", "name": "Custom printer…", "manufacturer": "", "aliases": [], "bed": "",
                "verification": "user_defined", "source": "user"})
    return out


def printer_save_user(entry: dict) -> dict:
    return printer_db.save_user(_user_printers_path(), entry)


def printer_get(printer: dict | None) -> dict | None:
    if not printer:
        return None
    pid = printer["id"]
    margin = printer.get("margin_mm")
    if pid.startswith(("db:", "user:")):
        kind, key = pid.split(":", 1)
        pool = printer_db.load() if kind == "db" else printer_db.load_user(_user_printers_path())
        entry = next((e for e in pool if e["id"] == key), None)
        if entry is None:
            raise KeyError(f"unknown printer {pid}")
        return printer_db.to_profile(entry, margin)
    if pid == "custom":
        return printers.custom_profile(printer["x_mm"], printer["y_mm"], printer["z_mm"], printer["nozzle_mm"],
                                       printer.get("margin_mm", printers.DEFAULT_MARGIN_MM))
    if pid.startswith("bambu:"):
        root = printers.bambu_root()
        if root is None:
            raise KeyError("Bambu Studio profiles not found on this computer")
        return printers.bambu_profile(root, pid.split(":", 1)[1])
    raise KeyError(f"unknown printer {pid}")


def _preview(model: dict) -> dict:
    prims = []
    for p in from_model(model):
        d = {"type": "sector" if isinstance(p, AnnularSector) else "box", **p.__dict__}
        prims.append(d)
    cl, G, rail = model["centerline"], model["gauge_mm"], model["rail"]
    path = Line(cl["length_mm"]) if cl["kind"] == "straight" else Arc(cl["radius_mm"], cl["angle_rad"])
    n = max(2, int(cl["length_mm"] // 2) + 2)
    rails = []
    for side, sgn in (("left", 1), ("right", -1)):
        d = sgn * model["seats"]["rail_centre_offset_mm"]
        pts = [[*offset_point(path.pose_at(cl["length_mm"] * i / (n - 1)), d), model["z"]["sleeper_top"]] for i in range(n)]
        rails.append({"side": side, "points": pts, "head_width_mm": rail["head_width_mm"],
                      "height_mm": rail["height_mm"], "preview_only": True})
    return {"primitives": prims, "rails": rails}


def track_generate(params: dict, printer: dict | None = None, overrides: list | None = None) -> dict:
    job = uuid.uuid4().hex[:12]
    reg = registry()
    prof = printer_get(printer)
    try:
        model = generate(reg, params)
    except GeometryInvalid as e:
        f = [from_invalid(e)]
        log_event(_log, "generate_invalid", job_id=job, rule=e.rule_id)
        return {"model": None, "findings": f, "statuses": statuses(f, prof is not None), "fit": None,
                "preview": None, "overrides_rejected": []}
    fit = printers.fit(model["footprint"], model["printed_bbox"]["size"][2], prof) if prof else None
    findings = evaluate(reg, model, {"nozzle_mm": prof["nozzle_mm"]} if prof else None, fit)
    findings, rejected = apply_overrides(findings, overrides or [])
    st = statuses(findings, prof is not None)
    log_event(_log, "generate", job_id=job, param_hash=model["param_hash"], statuses=st)
    return {"model": model, "findings": findings, "statuses": st, "fit": fit, "preview": _preview(model),
            "overrides_rejected": rejected}


def track_export(params: dict, formats: list[str], out_dir: str, printer: dict | None = None) -> dict:
    target = safe_out_dir(out_dir)
    res = track_generate(params, printer)
    if res["model"] is None:
        raise ValueError("geometry is invalid: " + res["findings"][0]["what"])
    m = res["model"]
    prims = from_model(m)
    stem = f"rw_{m['scale']['id']}_{m['centerline']['kind']}_{m['param_hash'][:8]}"
    exports = []
    for fmt in formats:
        fn = {"stl": export_stl, "step": export_step}.get(fmt)
        if fn is None:
            raise ValueError(f"unsupported format {fmt}")
        exports.append(fn(prims, m["printed_bbox"], target / f"{stem}.{fmt}"))
    return {"exports": exports, "statuses": res["statuses"], "param_hash": m["param_hash"]}
```

- [ ] **Step 4: Implement `core/src/railwaffle/rpc.py`**

```python
import json
import sys
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from railwaffle import service
from railwaffle.logs import get_logger, log_event

_log = get_logger("rpc")

METHODS = {
    "meta.version": lambda p: service.meta(),
    "scale.list": lambda p: service.scale_list(),
    "rail_profile.list": lambda p: service.rail_profile_list(),
    "printer.list": lambda p: service.printer_list(),
    "printer.get": lambda p: service.printer_get(p["printer"]),
    "printer.save_user": lambda p: service.printer_save_user(p["entry"]),
    "track.generate": lambda p: service.track_generate(p["params"], p.get("printer"), p.get("overrides")),
    "track.export": lambda p: service.track_export(p["params"], p.get("formats", ["stl"]), p["out_dir"], p.get("printer")),
}


def register(name, fn):
    METHODS[name] = fn


def handle(req: dict) -> dict:
    rid, method = req.get("id"), req.get("method")
    fn = METHODS.get(method)
    if fn is None:
        return {"id": rid, "ok": False, "error": {"code": "not_found", "message": f"unknown method {method}", "details": None}}
    try:
        return {"id": rid, "ok": True, "result": fn(req.get("params") or {})}
    except PermissionError as e:
        code, msg = "forbidden", str(e)
    except KeyError as e:
        code, msg = "not_found", f"not found: {e}"
    except (ValueError, TypeError) as e:
        code, msg = "invalid_params", str(e)
    except Exception as e:
        log_event(_log, "rpc_internal_error", method=method, exc=traceback.format_exc())
        code, msg = "internal", repr(e)
    log_event(_log, "rpc_error", method=method, code=code, message=msg)
    return {"id": rid, "ok": False, "error": {"code": code, "message": msg, "details": None}}


def serve_stdio() -> None:
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except json.JSONDecodeError as e:
            resp = {"id": None, "ok": False, "error": {"code": "invalid_params", "message": str(e), "details": None}}
        else:
            resp = handle(req)
        sys.stdout.write(json.dumps(resp, default=str) + "\n")
        sys.stdout.flush()


def serve_http(port: int = 8765) -> None:
    class H(BaseHTTPRequestHandler):
        def _cors(self):
            self.send_header("Access-Control-Allow-Origin", "http://localhost:1420")
            self.send_header("Access-Control-Allow-Headers", "content-type")
            self.send_header("Access-Control-Allow-Methods", "POST, OPTIONS")

        def do_OPTIONS(self):
            self.send_response(204)
            self._cors()
            self.end_headers()

        def do_POST(self):
            if self.path != "/rpc":
                self.send_response(404)
                self.end_headers()
                return
            body = self.rfile.read(int(self.headers.get("content-length", 0)))
            out = json.dumps(handle(json.loads(body)), default=str).encode()
            self.send_response(200)
            self._cors()
            self.send_header("content-type", "application/json")
            self.end_headers()
            self.wfile.write(out)

        def log_message(self, *a):
            pass

    ThreadingHTTPServer(("127.0.0.1", port), H).serve_forever()
```

Port 1420 is the Tauri/Vite default dev port (confirmed in Task 13).

- [ ] **Step 5: Implement `core/src/railwaffle/cli.py`**

```python
import argparse
import json
import sys

from railwaffle import rpc, service


def _printer(arg: str | None):
    if not arg:
        return None
    if arg.startswith("custom:"):
        x, y, z = (float(v) for v in arg.split(":", 1)[1].split("x"))
        return {"id": "custom", "x_mm": x, "y_mm": y, "z_mm": z, "nozzle_mm": 0.4, "margin_mm": 5}
    return {"id": arg}


def _params(a) -> dict:
    p = json.loads(open(a.params, encoding="utf-8").read()) if a.params else {}
    for k in ("scale_id", "kind", "length_mm", "radius_mm", "angle_deg", "rail_profile_id"):
        v = getattr(a, k, None)
        if v is not None:
            p[k] = v
    return p


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="rw", description="RailWaffle core CLI (no desktop or LLM needed)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("version")
    sub.add_parser("scales")
    sub.add_parser("printers")
    for name in ("generate", "export", "calibration"):
        s = sub.add_parser(name)
        s.add_argument("--params", help="JSON file with track params")
        s.add_argument("--scale", dest="scale_id")
        s.add_argument("--kind", choices=["straight", "curve"])
        s.add_argument("--length", dest="length_mm", type=float)
        s.add_argument("--radius", dest="radius_mm", type=float)
        s.add_argument("--angle", dest="angle_deg", type=float)
        s.add_argument("--rail", dest="rail_profile_id")
        s.add_argument("--printer", help="bambu:<machine name> or custom:XxYxZ")
        if name != "generate":
            s.add_argument("--out", required=True)
        if name == "export":
            s.add_argument("--format", action="append", choices=["stl", "step"])
    r = sub.add_parser("rpc")
    r.add_argument("--http", type=int)
    a = ap.parse_args(argv)

    if a.cmd == "rpc":
        rpc.serve_http(a.http) if a.http else rpc.serve_stdio()
        return 0
    method, params = {
        "version": ("meta.version", {}), "scales": ("scale.list", {}), "printers": ("printer.list", {}),
    }.get(a.cmd, (None, None))
    if a.cmd == "generate":
        method, params = "track.generate", {"params": _params(a), "printer": _printer(a.printer)}
    elif a.cmd == "export":
        method, params = "track.export", {"params": _params(a), "formats": a.format or ["stl", "step"],
                                          "out_dir": a.out, "printer": _printer(a.printer)}
    elif a.cmd == "calibration":
        method, params = "calibration.export", {"params": _params(a), "out_dir": a.out, "printer": _printer(a.printer)}
    resp = rpc.handle({"id": "cli", "method": method, "params": params})
    if a.cmd == "generate" and resp.get("ok"):
        resp["result"]["preview"] = "(omitted in CLI output)"
    json.dump(resp, sys.stdout, indent=2, default=str)
    print()
    return 0 if resp["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
```

- [ ] **Step 6: Run, expect PASS:** `uv run pytest -v` (the whole suite). Then run a real CLI round trip and paste it into `TEST_RESULTS.md`:

```powershell
$env:RW_PROJECT_ROOT="$env:USERPROFILE\Documents\RailWaffle"
uv run rw generate --scale nmra-ho --kind curve --radius 457.2 --angle 45 --printer custom:256x256x250
uv run rw export --scale nmra-ho --kind straight --length 120 --out "$env:RW_PROJECT_ROOT\exports"
```

- [ ] **Step 7: Commit**

```powershell
git add -A; git commit -m "feat(service): shared service API, rw CLI and JSON-lines RPC (stdio + localhost HTTP)

Exports outside the project folder are now refused (forbidden); exporting invalid geometry is refused;
CLI and RPC share one code path so they cannot disagree."
```

---

### Task 12: First physical asset — hybrid calibration kit (rail-seat ladder, gauge go/no-go, short curve)

**Files:**
- Create: `core/src/railwaffle/calibration/__init__.py` (empty), `core/src/railwaffle/calibration/kit.py`
- Modify: `core/src/railwaffle/rpc.py` (register `calibration.export`)
- Test: `core/tests/manufacturing/test_calibration_kit.py`

**Interfaces:**
- Consumes: `resolve_params`, `generate` (Task 7); `Box`, `from_model` (Task 9); `build.to_build123d`, `export_step`; printer `fit` (Task 10); `service.safe_out_dir`, `service.printer_get` (Task 11).
- Produces: `build_kit(reg, params) -> dict` returning `{"kit_id", "parts": [{"part_id", "name", "prims", "labels", "expected_bbox", "purpose"}], "manifest"}`, and `export_kit(reg, params, out_dir: Path, printer_profile | None) -> dict` that writes one STL + STEP per part, `kit.json`, `MEASUREMENTS_TEMPLATE.json` and `PRINT_AND_TEST.md`.

Kit contents (research §16 test table; spec §36):
1. **Rail-seat ladder** `SEAT`: five sleepers 10 mm apart on a strip. Sleeper *k* has seat gap `foot_width + δk`, δ ∈ {−0.10, −0.05, 0.00, +0.05, +0.10} mm, with only the right-hand seats varying and the left seats at nominal clearance. Each sleeper's δ is engraved 0.4 mm deep into the strip beside it as `-10 -05 +00 +05 +10` (hundredths of a mm), text height 3 mm.
2. **Gauge go/no-go** `GAUGE`: one bar with two tabs, widths `G_min` ("GO") and `G_max` ("NO") from the selected track rule set, each 8 mm long and 4 mm tall, engraved with the value. If the scale has no track rule set, it makes a single nominal tab labelled `NOM` and the manifest says no tolerance band is available.
3. **Short curve** `CURVE`: the normal generator at radius = `min_radius_floor_mm` (or 2 × the sleeper length when there is no floor), angle 15°, same params. It checks gauge on a curve.

Every part gets `part_id = sha256(kit_id + name)[:10]`. `kit_id` = first 12 hex of the param hash. Both IDs go into every filename and into `kit.json`. Engraving IDs on the parts is deferred: a 10-character ID does not fit legibly on an HO strip at 3 mm text. Every part carries `"verification": "unverified until measured"`.

- [ ] **Step 1: Write the failing tests `core/tests/manufacturing/test_calibration_kit.py`**

```python
import json

import pytest
from railwaffle.calibration.kit import DELTAS, build_kit, export_kit
from railwaffle.data.registry import Registry
from railwaffle.manufacturing.printers import custom_profile


@pytest.fixture(scope="module")
def reg():
    return Registry.load()


def test_seat_ladder_gaps(reg):
    kit = build_kit(reg, {"scale_id": "nmra-ho", "kind": "straight", "length_mm": 50})
    seat = next(p for p in kit["parts"] if p["name"] == "SEAT")
    foot = 0.080 * 25.4
    assert [round(g, 4) for g in seat["gaps_mm"]] == [round(foot + d, 4) for d in DELTAS]


def test_gauge_tabs_from_rule_set(reg):
    kit = build_kit(reg, {"scale_id": "nmra-ho", "kind": "straight", "length_mm": 50})
    g = next(p for p in kit["parts"] if p["name"] == "GAUGE")
    assert g["tabs_mm"] == pytest.approx({"GO": 16.4846, "NO": 17.0688})


def test_gauge_without_rule_set_is_nominal_only(reg):
    kit = build_kit(reg, {"scale_id": "nem-h0", "kind": "straight", "length_mm": 50})
    g = next(p for p in kit["parts"] if p["name"] == "GAUGE")
    assert list(g["tabs_mm"]) == ["NOM"] and "no tolerance band" in kit["manifest"]["notes"]


def test_export_writes_verified_files_and_template(reg, tmp_path):
    out = export_kit(reg, {"scale_id": "nmra-ho", "kind": "straight", "length_mm": 50}, tmp_path,
                     custom_profile(180, 180, 180, 0.4, 5))
    assert all(r["ok"] for part in out["parts"] for r in part["exports"]), out
    assert all(part["fit"]["fits"] for part in out["parts"])
    tmpl = json.loads((tmp_path / "MEASUREMENTS_TEMPLATE.json").read_text())
    assert tmpl["status"] == "unverified until measured" and len(tmpl["seat_ladder"]) == 5
    assert (tmp_path / "PRINT_AND_TEST.md").exists()
```

- [ ] **Step 2: Run, expect FAIL.**

- [ ] **Step 3: Implement `core/src/railwaffle/calibration/kit.py`**

```python
import hashlib
import json
from pathlib import Path

from railwaffle.cad import build
from railwaffle.cad.primitives import Box, from_model
from railwaffle.export.files import _bbox_errors, export_step
from railwaffle.generators.track import generate, resolve_params
from railwaffle.manufacturing.printers import fit

DELTAS = (-0.10, -0.05, 0.0, 0.05, 0.10)
PITCH = 10.0
TEXT_H, TEXT_DEPTH = 3.0, 0.4


def _bbox_of(prims):
    part = build.to_build123d(prims)
    bb = part.bounding_box()
    return {"min": [bb.min.X, bb.min.Y, bb.min.Z], "max": [bb.max.X, bb.max.Y, bb.max.Z],
            "size": [bb.size.X, bb.size.Y, bb.size.Z]}


def _footprint(bbox):
    (x0, y0, _), (x1, y1, _) = bbox["min"], bbox["max"]
    return [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]


def build_kit(reg, raw: dict) -> dict:
    p, scale, rail = resolve_params(reg, {**raw, "kind": "straight", "length_mm": raw.get("length_mm", 50)})
    base_model = generate(reg, {**raw, "kind": "straight", "length_mm": 5 * PITCH})
    kit_id = base_model["param_hash"][:12]
    pid = lambda name: hashlib.sha256((kit_id + name).encode()).hexdigest()[:10]
    z, G = base_model["z"], scale["model_gauge_mm"]
    sl, sw, st = base_model["sleepers"]["size_mm"]
    rc = base_model["seats"]["rail_centre_offset_mm"]
    shw, shh, foot = p["shoulder_width_mm"], p["shoulder_height_mm"], rail["foot_width_mm"]
    nominal_gap = foot + 2 * p["seat_clearance_mm"]

    # 1. seat ladder
    L = len(DELTAS) * PITCH
    # strip extends 5 mm past the sleeper ends so labels sit on bare strip, never under a sleeper
    seat = [Box(L / 2, 0, 0, L, sl + 10, p["base_thickness_mm"], 0, "base")]
    gaps, labels = [], []
    for i, d in enumerate(DELTAS):
        x = PITCH / 2 + i * PITCH
        seat.append(Box(x, 0, z["base_top"], sw, sl, st, 0, "sleeper"))
        for side, gap in ((1, nominal_gap), (-1, foot + d)):
            for k in (1, -1):
                seat.append(Box(x, side * rc + k * (gap / 2 + shw / 2), z["sleeper_top"], sw, shw, shh, 0, "shoulder"))
        gaps.append(foot + d)
        labels.append({"text": f"{'+' if d >= 0 else '-'}{abs(round(d * 100)):02d}",
                       "x": x, "y": -(sl / 2 + 2.5), "z_top": p["base_thickness_mm"]})

    # 2. gauge go/no-go
    gauge_row = None
    if scale.get("track_rule_set"):
        for row in reg.track_rules(scale["track_rule_set"]).values():
            g = row.get("track_gauge")
            if g and g["mm"]["min"] - 0.05 <= G <= g["mm"]["max"]:
                gauge_row = g
    tabs = {"GO": gauge_row["mm"]["min"], "NO": gauge_row["mm"]["max"]} if gauge_row else {"NOM": G}
    # bar is 12 mm wider than the widest tab so each label has a 6 mm strip beside its tab (no overhang)
    bar_w = max(tabs.values()) + 12
    gauge, glabels, x = [Box(10 * len(tabs) + 5, 0, 0, 20 * len(tabs) + 10, bar_w, 3, 0, "base")], [], 10.0
    for name, w in tabs.items():
        gauge.append(Box(x, 0, 3, 8, w, 4, 0, "tab"))
        glabels.append({"text": f"{name} {w:.2f}", "x": x, "y": -(bar_w / 2) + 3, "z_top": 3})
        x += 20
    notes = "" if gauge_row else "This scale has no track rule set, so no tolerance band is available; only a nominal tab is made."

    # 3. short curve
    r = scale.get("min_radius_floor_mm") or 2 * sl
    curve_model = generate(reg, {**raw, "kind": "curve", "radius_mm": r, "angle_deg": 15})

    parts = [
        {"part_id": pid("SEAT"), "name": "SEAT", "prims": seat, "labels": labels, "gaps_mm": gaps,
         "purpose": "Find the seat gap that holds your rail by hand without rotating."},
        {"part_id": pid("GAUGE"), "name": "GAUGE", "prims": gauge, "labels": glabels, "tabs_mm": tabs,
         "purpose": "GO must enter between railheads; NO must not.", "source": gauge_row["id"] if gauge_row else None},
        {"part_id": pid("CURVE"), "name": "CURVE", "prims": from_model(curve_model), "labels": [],
         "purpose": f"Measure gauge on a {r:g} mm radius curve at 5 stations."},
    ]
    manifest = {"kit_id": kit_id, "scale": scale["id"], "rail": rail["id"], "foot_width_mm": foot,
                "deltas_mm": DELTAS, "verification": "unverified until measured", "notes": notes,
                "parts": [{k: v for k, v in pt.items() if k not in ("prims", "labels")} for pt in parts]}
    return {"kit_id": kit_id, "parts": parts, "manifest": manifest}


def _engraved(part):
    from build123d import Pos, Text, extrude
    solid = build.to_build123d(part["prims"])
    for lab in part["labels"]:
        txt = Pos(lab["x"], lab["y"], lab["z_top"] - TEXT_DEPTH) * extrude(Text(lab["text"], font_size=TEXT_H), amount=TEXT_DEPTH + 0.01)
        solid = solid - txt
    return solid


def export_kit(reg, raw: dict, out_dir: Path, printer_profile: dict | None) -> dict:
    from build123d import export_stl
    import trimesh
    out_dir = Path(out_dir)
    kit = build_kit(reg, raw)
    results = []
    for part in kit["parts"]:
        solid = _engraved(part)
        bb = solid.bounding_box()
        expected = {"size": [bb.size.X, bb.size.Y, bb.size.Z]}
        stem = out_dir / f"rw_cal_{kit['kit_id']}_{part['name']}_{part['part_id']}"
        exports = []
        stl = stem.with_suffix(".stl")
        export_stl(solid, str(stl), tolerance=0.01)
        back = trimesh.load(stl, force="mesh")
        errs = ([] if back.is_watertight else ["mesh is not watertight"]) + _bbox_errors(back.extents, expected)
        if errs:
            stl.unlink()
        exports.append({"format": "stl", "path": str(stl), "ok": not errs, "errors": errs})
        exports.append(export_step(part["prims"], _bbox_of(part["prims"]), stem.with_suffix(".step")))
        f = fit(_footprint({"min": [bb.min.X, bb.min.Y, 0], "max": [bb.max.X, bb.max.Y, 0]}), bb.size.Z,
                printer_profile) if printer_profile else None
        results.append({"name": part["name"], "part_id": part["part_id"], "exports": exports, "fit": f})
    (out_dir / "kit.json").write_text(json.dumps(kit["manifest"], indent=2), encoding="utf-8")
    (out_dir / "MEASUREMENTS_TEMPLATE.json").write_text(json.dumps({
        "kit_id": kit["kit_id"], "status": "unverified until measured",
        "printer": None, "nozzle_mm": None, "material": None, "material_lot": None, "orientation": "flat",
        "slicer": None, "slicer_version": None, "print_profile": None, "date": None,
        "seat_ladder": [{"delta_mm": d, "inserts_by_hand": None, "rotates": None, "notes": ""} for d in DELTAS],
        "gauge": {"GO_enters": None, "NO_enters": None},
        "curve_gauge_mm_at_stations": [None] * 5,
    }, indent=2), encoding="utf-8")
    (out_dir / "PRINT_AND_TEST.md").write_text(_instructions(kit), encoding="utf-8")
    return {"kit_id": kit["kit_id"], "parts": results, "out_dir": str(out_dir)}


def _instructions(kit) -> str:
    m = kit["manifest"]
    return f"""# RailWaffle calibration kit {m['kit_id']}

Status: **unverified until measured.** Nothing here is physically validated yet.

1. Open the three `.stl` files in your slicer (Bambu Studio, PrusaSlicer, OrcaSlicer, Cura or any other). Print flat, in PLA, with your normal 0.4 mm nozzle profile.
   Write the printer, filament, lot, slicer version and process preset into `MEASUREMENTS_TEMPLATE.json`.
2. SEAT: slide your {m['rail']} rail (foot width used: {m['foot_width_mm']:.3f} mm, letter B, semantics unverified)
   into each right-hand seat. Record which gaps (`-10` … `+10` hundredths of a mm) accept the rail by hand without it rotating.
3. GAUGE: with rail fitted to the curve, GO must enter between the railheads and NO must not. {m['notes']}
4. CURVE: fit rail to both sides and measure gauge with calipers at 5 stations.
5. Send `MEASUREMENTS_TEMPLATE.json` back to RailWaffle (Milestone 5 records it against this printer/material only).
"""
```

If `Text` needs a font that is not installed, pass `font="Arial"` and record the choice.

- [ ] **Step 4: Register the RPC method** in `rpc.py`:

```python
def _calibration_export(p):
    from railwaffle.calibration.kit import export_kit
    target = service.safe_out_dir(p["out_dir"])
    return export_kit(service.registry(), p["params"], target, service.printer_get(p.get("printer")))


METHODS["calibration.export"] = _calibration_export
```

- [ ] **Step 5: Run, expect PASS:** `uv run pytest tests/manufacturing/test_calibration_kit.py -v`, then the real export for the owner:

```powershell
uv run rw calibration --scale nmra-ho --printer db:bambu-lab-a1-mini --out "$env:USERPROFILE\Documents\RailWaffle\calibration"
```

Open the three STLs in a slicer and check that the engraved labels are legible in the preview. Record this in `TEST_RESULTS.md`, and add a KANBAN card "M5: owner prints and measures calibration kit <kit_id>" with status Blocked (waiting on owner).

- [ ] **Step 6: Commit**

```powershell
git add -A; git commit -m "feat(calibration): hybrid calibration kit (seat ladder, gauge go/no-go, short curve)

The kit refuses to report success for any part that does not reopen watertight at its expected size,
and every output is marked 'unverified until measured'."
```

---

### Task 13: Tauri desktop shell with a Rust relay to the Python core

**Files:**
- Create (scaffold): `apps/desktop/` via create-tauri-app (React + TypeScript + Vite)
- Modify: `apps/desktop/src-tauri/src/lib.rs`, `apps/desktop/src-tauri/tauri.conf.json` (window title "RailWaffle", 1440×900)
- Create: `apps/desktop/src/rpc.ts`, `apps/desktop/src/types.ts`

**Interfaces:**
- Consumes: `rw rpc` (stdio) from Task 11.
- Produces: the Tauri command `rpc_call(request: String) -> Result<String, String>`, which relays one JSON line and returns one JSON line. Also `rpc<T>(method, params) -> Promise<T>` in TypeScript, which uses Tauri `invoke` inside the app and `fetch` to `http://127.0.0.1:8765/rpc` in a plain browser (the E2E path, D-09), and throws `RpcError(code, message)`.

- [ ] **Step 1: Scaffold.** First check the current flags (`npm create tauri-app@latest -- --help`), then create the app non-interactively:

```powershell
cd F:\Tools\RailWaffle\apps
npm create tauri-app@latest desktop -- --template react-ts --manager npm --identifier com.railwaffle.desktop --yes
cd desktop
npm install
npm install three @react-three/fiber @react-three/drei
npm install -D @types/three vitest @playwright/test
npx playwright install chromium
```

Record the Tauri, React, three, R3F and drei versions and licences in `docs/LICENSES.md`, using the `license` field from each `node_modules/<pkg>/package.json`. Confirm the Vite dev port in `vite.config.ts` is 1420, since the RPC HTTP server's CORS allows exactly that origin.

- [ ] **Step 2: Write `apps/desktop/src-tauri/src/lib.rs`**

```rust
use std::io::{BufRead, BufReader, Write};
use std::process::{Child, ChildStdin, ChildStdout, Command, Stdio};
use std::sync::Mutex;

struct Core {
    stdin: ChildStdin,
    stdout: BufReader<ChildStdout>,
    _child: Child,
}

#[derive(Default)]
struct CoreState(Mutex<Option<Core>>);

fn core_dir() -> String {
    std::env::var("RW_CORE_DIR")
        .unwrap_or_else(|_| concat!(env!("CARGO_MANIFEST_DIR"), "/../../../core").to_string())
}

fn spawn_core() -> std::io::Result<Core> {
    let mut cmd = Command::new("uv");
    cmd.args(["run", "--project", &core_dir(), "rw", "rpc"])
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .stderr(Stdio::inherit());
    #[cfg(windows)]
    {
        use std::os::windows::process::CommandExt;
        cmd.creation_flags(0x0800_0000); // CREATE_NO_WINDOW
    }
    let mut child = cmd.spawn()?;
    let stdin = child.stdin.take().expect("piped stdin");
    let stdout = BufReader::new(child.stdout.take().expect("piped stdout"));
    Ok(Core { stdin, stdout, _child: child })
}

/// Write one request line, read one response line. Pure so it can be unit-tested.
pub fn relay<W: Write, R: BufRead>(w: &mut W, r: &mut R, request: &str) -> Result<String, String> {
    if request.contains('\n') {
        return Err("request must be a single JSON line".into());
    }
    writeln!(w, "{request}").map_err(|e| format!("write to core failed: {e}"))?;
    w.flush().map_err(|e| format!("flush to core failed: {e}"))?;
    let mut line = String::new();
    let n = r.read_line(&mut line).map_err(|e| format!("read from core failed: {e}"))?;
    if n == 0 {
        return Err("geometry core exited".into());
    }
    Ok(line.trim_end().to_string())
}

#[tauri::command]
fn rpc_call(state: tauri::State<CoreState>, request: String) -> Result<String, String> {
    let mut guard = state.0.lock().map_err(|e| e.to_string())?;
    if guard.is_none() {
        *guard = Some(spawn_core().map_err(|e| format!("geometry core failed to start (is uv on PATH?): {e}"))?);
    }
    let core = guard.as_mut().expect("core present");
    let out = relay(&mut core.stdin, &mut core.stdout, &request);
    if out.is_err() {
        *guard = None; // respawn on the next call
    }
    out
}

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    tauri::Builder::default()
        .manage(CoreState::default())
        .invoke_handler(tauri::generate_handler![rpc_call])
        .run(tauri::generate_context!())
        .expect("error while running RailWaffle");
}

#[cfg(test)]
mod tests {
    use super::relay;
    use std::io::Cursor;

    #[test]
    fn relays_one_line() {
        let mut out = Vec::new();
        let mut input = Cursor::new(b"{\"id\":\"1\",\"ok\":true}\n".to_vec());
        let resp = relay(&mut out, &mut input, "{\"id\":\"1\"}").unwrap();
        assert_eq!(resp, "{\"id\":\"1\",\"ok\":true}");
        assert_eq!(out, b"{\"id\":\"1\"}\n");
    }

    #[test]
    fn refuses_multiline_request() {
        let mut out = Vec::new();
        let mut input = Cursor::new(Vec::new());
        assert!(relay(&mut out, &mut input, "a\nb").is_err());
    }

    #[test]
    fn reports_core_exit() {
        let mut out = Vec::new();
        let mut input = Cursor::new(Vec::new());
        assert_eq!(relay(&mut out, &mut input, "{}").unwrap_err(), "geometry core exited");
    }
}
```

M1 serialises calls through one mutex. A long STEP export blocks preview until it finishes. Add a KANBAN card "M2: async job queue with cancellation and progress (spec §26/§28)".

- [ ] **Step 3: Run Rust tests:** `cd apps\desktop\src-tauri; cargo test` → 3 passed.

- [ ] **Step 4: Write `apps/desktop/src/types.ts`**

```ts
export type Range = { min?: number; nominal?: number; max?: number };
export interface Scale {
  id: string; label: string; body: string; ratio: number; model_gauge_mm: number;
  track_rule_set: string | null; min_radius_floor_mm: number | null;
  experimental_defaults: Record<string, number | string>; provenance: Record<string, string>;
}
export interface RailProfile { id: string; code: number; height_mm: number; head_width_mm: number; foot_width_mm: number; foot_width_semantics_confidence: string }
export interface Meta { version: string; generator: string; rpc: string; project_root: string; deps: Record<string, string> }
export type PrinterRef = { id: string; x_mm?: number; y_mm?: number; z_mm?: number; nozzle_mm?: number; margin_mm?: number };
export interface PrinterSummary { id: string; name: string; manufacturer: string; aliases: string[]; bed: string; verification: string; source: string }
export interface Finding {
  rule_id: string; cls: string; what: string; why: string; action: string; overridable: boolean;
  value: number | null; limit: number | null; sources: string[]; override: Record<string, unknown> | null;
}
export interface Statuses { geometry: string; manufacturing: string; operating: string }
export interface Fit { fits: boolean; rotation_deg: number | null; needed_mm: number[] | number | null; available_mm: number[] | number | null; reason: string }
export type BoxPrim = { type: "box"; x: number; y: number; z0: number; length: number; width: number; height: number; heading: number; role: string };
export type SectorPrim = { type: "sector"; cx: number; cy: number; r_in: number; r_out: number; start: number; sweep: number; z0: number; height: number; role: string };
export interface Preview { primitives: (BoxPrim | SectorPrim)[]; rails: { side: string; points: [number, number, number][]; preview_only: boolean }[] }
export interface Bbox { min: number[]; max: number[]; size: number[] }
export interface TrackModel {
  param_hash: string; gauge_mm: number; params: Record<string, unknown> & { experimental_fields: string[] };
  centerline: { kind: string; length_mm: number; radius_mm: number | null; angle_rad: number; chord_mm: number; sagitta_mm: number };
  rails: { left_gauge_line_mm: number; right_gauge_line_mm: number; inner_gauge_line_mm: number; outer_gauge_line_mm: number; note: string };
  sleepers: { count: number; spacing_mm: number };
  endpoints: { id: string; position: number[]; tangent: number[]; curvature: number; rail_top_z: number }[];
  printed_bbox: Bbox; assembly_bbox: Bbox; rail: { id: string; height_mm: number };
}
export interface TrackResult { model: TrackModel | null; findings: Finding[]; statuses: Statuses; fit: Fit | null; preview: Preview | null; overrides_rejected: unknown[] }
export interface ExportReport { ok: boolean; format: string; path: string; errors: string[] }
```

- [ ] **Step 5: Write `apps/desktop/src/rpc.ts`**

```ts
import { invoke } from "@tauri-apps/api/core";

export class RpcError extends Error {
  constructor(public code: string, message: string) { super(message); }
}

const inTauri = typeof window !== "undefined" && "__TAURI_INTERNALS__" in window;
const HTTP_URL = (import.meta.env.VITE_RW_HTTP as string | undefined) ?? "http://127.0.0.1:8765/rpc";
let seq = 0;

export async function rpc<T>(method: string, params: object = {}): Promise<T> {
  const req = { id: String(++seq), method, params };
  let resp: { ok: boolean; result?: T; error?: { code: string; message: string } };
  if (inTauri) {
    resp = JSON.parse(await invoke<string>("rpc_call", { request: JSON.stringify(req) }));
  } else {
    const r = await fetch(HTTP_URL, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(req) });
    resp = await r.json();
  }
  if (!resp.ok) throw new RpcError(resp.error!.code, resp.error!.message);
  return resp.result as T;
}
```

- [ ] **Step 6: Smoke run.** Temporarily put `rpc("meta.version").then(m => console.log(m))` in `App.tsx`, run `npm run tauri dev`, and confirm the version JSON appears in the devtools console. Then remove the smoke line.

- [ ] **Step 7: Commit**

```powershell
cd F:\Tools\RailWaffle; git add -A; git commit -m "feat(desktop): Tauri shell relaying JSON-lines RPC to the Python core

Multi-line or post-crash requests now fail with a named error instead of hanging; a crashed core is respawned on the next call."
```

---

### Task 14: Track Workshop UI (parameters, 3D viewport of the core's primitives, measurements, findings, export)

**Files:**
- Create: `apps/desktop/src/App.tsx` (replace scaffold), `apps/desktop/src/App.css` (replace), `apps/desktop/src/useGenerate.ts`, `apps/desktop/src/ParamsPanel.tsx`, `apps/desktop/src/Viewport.tsx`, `apps/desktop/src/geometry.ts`, `apps/desktop/src/StatusBar.tsx`, `apps/desktop/src/ExportPanel.tsx`, `apps/desktop/src/PrinterPicker.tsx`
- Test: `apps/desktop/src/geometry.test.ts`, `apps/desktop/src/format.test.ts`, `apps/desktop/src/PrinterPicker.test.ts`

**Interfaces:**
- Consumes: `rpc` and the types from Task 13; RPC methods from Tasks 11–12.
- Produces: UI controls with stable accessible labels, which the Task 15 E2E tests use: `Scale`, `Printer` (match with `exact: true`, because `Search printers` also contains the word), `Search printers`, `Name` + button `Save as my printer` (custom printer), `Length (mm)`, `Radius (mm)`, `Angle (°, + left)`, `Rail profile`, `Manufacturing mode`, `Advanced`, `Export folder`, buttons `Straight track`, `Circular curve`, `Export…`, `Calibration kit…`, `Export now`, `Reset`. Text hooks: `data-testid="sleeper-count"`, `"status-geometry"`, `"status-manufacturing"`, `"status-operating"`, `"findings"`, `"export-results"`.

UI rules from the spec: the left panel lists only working generators (Straight track, Circular curve, Calibration kit) and no placeholder buttons. Manufacturing modes "Fully printed" and "Conventional track integration" are shown **disabled**, with the reason "Not available in this release". Every value that came from experimental defaults shows an `experimental` badge with the tooltip "No verified standard supplies this value (RT-004)". Every finding shows what / why / action / whether it can be overridden. The geometry shown is the core's primitive list, drawn as-is; the frontend computes no engineering values.

- [ ] **Step 1: Write the failing unit tests**

`apps/desktop/src/geometry.test.ts`:
```ts
import { describe, expect, it } from "vitest";
import { boxMatrices, sectorOutline } from "./geometry";

describe("boxMatrices", () => {
  it("places a box centre at z0 + h/2 and scales to its size", () => {
    const [m] = boxMatrices([{ type: "box", x: 10, y: 2, z0: 1, length: 4, width: 6, height: 2, heading: 0, role: "sleeper" }]);
    const e = m.elements;
    expect([e[12], e[13], e[14]]).toEqual([10, 2, 2]);
    expect([e[0], e[5], e[10]]).toEqual([4, 6, 2]);
  });
});

describe("sectorOutline", () => {
  it("starts on the outer radius at the start angle", () => {
    const pts = sectorOutline({ type: "sector", cx: 0, cy: 100, r_in: 90, r_out: 110, start: -Math.PI / 2, sweep: Math.PI / 2, z0: 0, height: 1, role: "base" }, 16);
    expect(pts[0][0]).toBeCloseTo(0);
    expect(pts[0][1]).toBeCloseTo(-110);
    expect(pts.length).toBe(32);
  });
});
```

`apps/desktop/src/format.test.ts`:
```ts
import { expect, it } from "vitest";
import { mm } from "./geometry";
it("formats millimetres to two decimals with unit", () => { expect(mm(705.20914)).toBe("705.21 mm"); });
```

Run: `npx vitest run` → FAIL (module missing).

- [ ] **Step 2: Write `apps/desktop/src/geometry.ts`**

```ts
import * as THREE from "three";
import type { BoxPrim, SectorPrim } from "./types";

export const mm = (v: number) => `${v.toFixed(2)} mm`;

export function boxMatrices(boxes: BoxPrim[]): THREE.Matrix4[] {
  return boxes.map((b) => {
    const m = new THREE.Matrix4();
    m.compose(
      new THREE.Vector3(b.x, b.y, b.z0 + b.height / 2),
      new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(0, 0, 1), b.heading),
      new THREE.Vector3(b.length, b.width, b.height),
    );
    return m;
  });
}

/** Closed outline in the sector's local frame (centre at origin): outer arc forward, inner arc back. */
export function sectorOutline(s: SectorPrim, segments = 128): [number, number][] {
  const pts: [number, number][] = [];
  for (let i = 0; i < segments; i++) {
    const t = s.start + (s.sweep * i) / (segments - 1);
    pts.push([s.r_out * Math.cos(t), s.r_out * Math.sin(t)]);
  }
  for (let i = segments - 1; i >= 0; i--) {
    const t = s.start + (s.sweep * i) / (segments - 1);
    pts.push([s.r_in * Math.cos(t), s.r_in * Math.sin(t)]);
  }
  return pts;
}

export function sectorGeometry(s: SectorPrim): THREE.ExtrudeGeometry {
  const pts = sectorOutline(s);
  const shape = new THREE.Shape(pts.map(([x, y]) => new THREE.Vector2(x, y)));
  return new THREE.ExtrudeGeometry(shape, { depth: s.height, bevelEnabled: false });
}
```

`npx vitest run` → PASS.

- [ ] **Step 3: Write `apps/desktop/src/useGenerate.ts`** (debounced, ignores stale replies, so the UI never blocks)

```ts
import { useEffect, useRef, useState } from "react";
import { rpc } from "./rpc";
import type { PrinterRef, TrackResult } from "./types";

export function clean(params: Record<string, unknown>) {
  return Object.fromEntries(Object.entries(params).filter(([, v]) => v !== undefined && v !== "" && !(typeof v === "number" && Number.isNaN(v))));
}

export function useGenerate(params: Record<string, unknown>, printer: PrinterRef | null, overrides: object[], delayMs = 250) {
  const [state, setState] = useState<{ result: TrackResult | null; busy: boolean; error: string | null }>({ result: null, busy: false, error: null });
  const seq = useRef(0);
  const key = JSON.stringify([params, printer, overrides]);
  useEffect(() => {
    const mine = ++seq.current;
    setState((s) => ({ ...s, busy: true }));
    const t = setTimeout(() => {
      rpc<TrackResult>("track.generate", { params: clean(params), printer, overrides })
        .then((result) => { if (mine === seq.current) setState({ result, busy: false, error: null }); })
        .catch((e) => { if (mine === seq.current) setState({ result: null, busy: false, error: String(e.message ?? e) }); });
    }, delayMs);
    return () => clearTimeout(t);
  }, [key]); // eslint-disable-line react-hooks/exhaustive-deps
  return state;
}
```

- [ ] **Step 4: Write `apps/desktop/src/ParamsPanel.tsx`**

```tsx
import type { RailProfile, Scale } from "./types";

type P = Record<string, unknown>;
const GEOMETRY: Record<string, [string, string][]> = {
  straight: [["length_mm", "Length (mm)"]],
  curve: [["radius_mm", "Radius (mm)"], ["angle_deg", "Angle (°, + left)"]],
};
const ADVANCED: [string, string, [string, string][]][] = [
  ["sleepers", "Sleepers", [["sleeper_length_mm", "Sleeper length (mm)"], ["sleeper_width_mm", "Sleeper width (mm)"],
    ["sleeper_thickness_mm", "Sleeper thickness (mm)"], ["sleeper_spacing_mm", "Sleeper spacing (mm)"]]],
  ["seat", "Rail seat", [["seat_clearance_mm", "Seat clearance per side (mm)"], ["shoulder_height_mm", "Shoulder height (mm)"],
    ["shoulder_width_mm", "Shoulder width (mm)"]]],
  ["base", "Base", [["base_width_mm", "Base width (mm)"], ["base_thickness_mm", "Base thickness (mm)"]]],
];

function NumberField({ k, label, params, scale, setParams }: { k: string; label: string; params: P; scale?: Scale; setParams: (p: P) => void }) {
  const isDefault = params[k] === undefined && scale?.experimental_defaults[k] !== undefined;
  const value = (params[k] ?? scale?.experimental_defaults[k] ?? "") as number | string;
  return (
    <div className="field">
      <label htmlFor={k}>{label}</label>
      <input id={k} type="number" step="any" value={value}
        onChange={(e) => setParams({ ...params, [k]: e.target.value === "" ? undefined : Number(e.target.value) })} />
      {isDefault && <span className="badge exp" title="No verified standard supplies this value (RT-004)">experimental</span>}
      {params[k] !== undefined && scale?.experimental_defaults[k] !== undefined &&
        <button className="link" onClick={() => { const n = { ...params }; delete n[k]; setParams(n); }}>Reset</button>}
    </div>
  );
}

export function ParamsPanel(props: { params: P; setParams: (p: P) => void; scales: Scale[]; rails: RailProfile[]; advanced: boolean; setAdvanced: (b: boolean) => void }) {
  const { params, setParams, scales, rails, advanced, setAdvanced } = props;
  const scale = scales.find((s) => s.id === params.scale_id);
  const kind = (params.kind as string) ?? "straight";
  const custom = params.scale_id === "custom";
  const cs = (params.custom_scale ?? {}) as Record<string, unknown>;
  const cr = (params.custom_rail ?? {}) as Record<string, unknown>;
  return (
    <aside className="panel right">
      <h2>Geometry</h2>
      {GEOMETRY[kind].map(([k, l]) => <NumberField key={k} k={k} label={l} params={params} scale={scale} setParams={setParams} />)}
      {custom && (
        <fieldset>
          <legend>Custom scale (your values; no standard rules applied)</legend>
          {(["label", "ratio", "model_gauge_mm"] as const).map((k) => (
            <div className="field" key={k}>
              <label htmlFor={`cs_${k}`}>{{ label: "Name", ratio: "Ratio 1:", model_gauge_mm: "Model gauge (mm)" }[k]}</label>
              <input id={`cs_${k}`} type={k === "label" ? "text" : "number"} step="any" value={(cs[k] as string) ?? ""}
                onChange={(e) => setParams({ ...params, custom_scale: { ...cs, [k]: k === "label" ? e.target.value : Number(e.target.value) } })} />
            </div>))}
        </fieldset>)}
      <h2>Rail</h2>
      <div className="field">
        <label htmlFor="rail_profile_id">Rail profile</label>
        <select id="rail_profile_id" value={(params.rail_profile_id as string) ?? (scale?.experimental_defaults.rail_profile as string) ?? "custom"}
          onChange={(e) => setParams({ ...params, rail_profile_id: e.target.value })}>
          {rails.map((r) => <option key={r.id} value={r.id}>NMRA RP-15.1 Code {r.code}</option>)}
          <option value="custom">Measured rail (enter calipers values)</option>
        </select>
      </div>
      {params.rail_profile_id === "custom" && (["height_mm", "head_width_mm", "foot_width_mm"] as const).map((k) => (
        <div className="field" key={k}>
          <label htmlFor={`cr_${k}`}>{{ height_mm: "Rail height (mm)", head_width_mm: "Head width (mm)", foot_width_mm: "Foot width (mm)" }[k]}</label>
          <input id={`cr_${k}`} type="number" step="any" value={(cr[k] as number) ?? ""}
            onChange={(e) => setParams({ ...params, custom_rail: { ...cr, [k]: Number(e.target.value) } })} />
        </div>))}
      <h2>Manufacturing</h2>
      <div className="field">
        <label htmlFor="manufacturing_mode">Manufacturing mode</label>
        <select id="manufacturing_mode" value="hybrid_metal_rail" onChange={() => undefined}>
          <option value="hybrid_metal_rail">Hybrid: printed base, your metal rail</option>
          <option value="fully_printed" disabled title="Not available in this release">Fully printed (not available in this release)</option>
          <option value="conventional" disabled title="Not available in this release">Conventional track integration (not available in this release)</option>
        </select>
      </div>
      <label className="toggle"><input type="checkbox" checked={advanced} onChange={(e) => setAdvanced(e.target.checked)} /> Advanced</label>
      {advanced && ADVANCED.map(([id, title, fields]) => (
        <fieldset key={id}><legend>{title}</legend>
          {fields.map(([k, l]) => <NumberField key={k} k={k} label={l} params={params} scale={scale} setParams={setParams} />)}
        </fieldset>))}
    </aside>
  );
}
```

- [ ] **Step 5: Write `apps/desktop/src/Viewport.tsx`**

```tsx
import { Grid, Line, OrbitControls } from "@react-three/drei";
import { Canvas, useThree } from "@react-three/fiber";
import { useEffect, useMemo, useRef } from "react";
import * as THREE from "three";
import { boxMatrices, sectorGeometry } from "./geometry";
import type { BoxPrim, Preview, SectorPrim, TrackModel } from "./types";

const COLORS: Record<string, string> = { base: "#5b5f66", sleeper: "#8a6a4a", shoulder: "#c79a5b", tab: "#c79a5b" };

function Boxes({ boxes, color }: { boxes: BoxPrim[]; color: string }) {
  const ref = useRef<THREE.InstancedMesh>(null!);
  const mats = useMemo(() => boxMatrices(boxes), [boxes]);
  useEffect(() => { mats.forEach((m, i) => ref.current.setMatrixAt(i, m)); ref.current.instanceMatrix.needsUpdate = true; }, [mats]);
  return (
    <instancedMesh ref={ref} args={[undefined, undefined, boxes.length]} key={boxes.length}>
      <boxGeometry args={[1, 1, 1]} /><meshStandardMaterial color={color} />
    </instancedMesh>
  );
}

function Sector({ s }: { s: SectorPrim }) {
  const geo = useMemo(() => sectorGeometry(s), [s]);
  return <mesh geometry={geo} position={[s.cx, s.cy, s.z0]}><meshStandardMaterial color={COLORS.base} /></mesh>;
}

export type View = "3d" | "top" | "side";

function CameraRig({ model, view }: { model: TrackModel | null; view: View }) {
  const { camera, controls } = useThree() as unknown as { camera: THREE.PerspectiveCamera; controls: { target: THREE.Vector3; update: () => void } | null };
  useEffect(() => {
    if (!model) return;
    const b = model.assembly_bbox;
    const c = new THREE.Vector3((b.min[0] + b.max[0]) / 2, (b.min[1] + b.max[1]) / 2, (b.min[2] + b.max[2]) / 2);
    const s = Math.max(b.size[0], b.size[1], 40);
    const offset = { "3d": [-0.6 * s, -1.0 * s, 0.8 * s], top: [0, -0.001, 1.6 * s], side: [0, -1.6 * s, 0.15 * s] }[view];
    camera.up.set(0, 0, 1);
    camera.position.set(c.x + offset[0], c.y + offset[1], c.z + offset[2]);
    camera.lookAt(c);
    if (controls) { controls.target.copy(c); controls.update(); }
  }, [model?.param_hash, view]); // eslint-disable-line react-hooks/exhaustive-deps
  return null;
}

export function Viewport({ preview, model, view }: { preview: Preview | null; model: TrackModel | null; view: View }) {
  const byRole = useMemo(() => {
    const out: Record<string, BoxPrim[]> = {};
    preview?.primitives.forEach((p) => { if (p.type === "box") (out[p.role] ??= []).push(p); });
    return out;
  }, [preview]);
  const sectors = (preview?.primitives.filter((p) => p.type === "sector") ?? []) as SectorPrim[];
  return (
    <Canvas camera={{ fov: 35, near: 0.5, far: 20000, up: [0, 0, 1], position: [-150, -250, 200] }} className="viewport">
      <color attach="background" args={["#1d2024"]} />
      <ambientLight intensity={0.6} /><directionalLight position={[200, -300, 500]} intensity={1.2} />
      <Grid args={[2000, 2000]} cellSize={10} sectionSize={100} rotation={[Math.PI / 2, 0, 0]} cellColor="#2c3036" sectionColor="#3a4048" infiniteGrid />
      {Object.entries(byRole).map(([role, boxes]) => <Boxes key={role} boxes={boxes} color={COLORS[role] ?? "#999"} />)}
      {sectors.map((s, i) => <Sector key={i} s={s} />)}
      {preview?.rails.map((r) => <Line key={r.side} points={r.points} color="#b8c4cf" lineWidth={2} dashed={false} />)}
      <OrbitControls makeDefault />
      <CameraRig model={model} view={view} />
    </Canvas>
  );
}
```

The rails are drawn as lines and labelled "rail (preview only, not printed)" in the status bar, because hybrid mode prints no rail and no full cross-section is verified.

- [ ] **Step 6: Write `apps/desktop/src/StatusBar.tsx`**

```tsx
import { useState } from "react";
import { mm } from "./geometry";
import type { Finding, TrackResult } from "./types";

const LABEL: Record<string, string> = {
  informational: "Info", recommended_limit: "Recommended limit", elevated_risk: "Elevated risk",
  confirmed_incompatibility: "Incompatible", invalid_geometry: "Invalid geometry",
  manufacturing_limitation: "Manufacturing limit", unverified_design: "Unverified",
};

function FindingRow({ f, onOverride }: { f: Finding; onOverride: (rule: string, reason: string, requested: number | null) => void }) {
  const [reason, setReason] = useState("");
  return (
    <li className={`finding ${f.cls}`}>
      <strong>{LABEL[f.cls]} · {f.rule_id}</strong> {f.what}
      <div className="why">Why it matters: {f.why}</div>
      <div className="action">What you can do: {f.action}</div>
      {f.override ? <div className="override">Overridden: “{String(f.override.reason)}”</div>
        : f.overridable ? (
          <div className="override">
            <label htmlFor={`ovr_${f.rule_id}`}>Override reason for {f.rule_id}</label>
            <input id={`ovr_${f.rule_id}`} value={reason} onChange={(e) => setReason(e.target.value)} />
            <button disabled={!reason.trim()} aria-label={`Record override for ${f.rule_id}`}
              onClick={() => onOverride(f.rule_id, reason, f.value)}>Record override</button>
          </div>) : <div className="override">Cannot be overridden.</div>}
    </li>
  );
}

export function StatusBar({ state, onOverride }: { state: { result: TrackResult | null; busy: boolean; error: string | null }; onOverride: (rule: string, reason: string, requested: number | null) => void }) {
  const { result, busy, error } = state;
  if (error) return <footer className="status error">Core error: {error}</footer>;
  if (!result) return <footer className="status">{busy ? "Generating…" : "Waiting for parameters"}</footer>;
  const m = result.model;
  return (
    <footer className="status">
      <div className="chips">
        <span data-testid="status-geometry">Geometry: {result.statuses.geometry}</span>
        <span data-testid="status-manufacturing">Manufacturing: {result.statuses.manufacturing}</span>
        <span data-testid="status-operating">Operating: {result.statuses.operating}</span>
        {busy && <span>Updating…</span>}
      </div>
      {m && (
        <dl className="measure">
          <dt>Printed size</dt><dd>{m.printed_bbox.size.map((v) => v.toFixed(2)).join(" × ")} mm</dd>
          <dt>Gauge</dt><dd>{mm(m.gauge_mm)}</dd>
          <dt>Rail gauge lines</dt><dd>{m.centerline.kind === "curve" ? `inner ${mm(m.rails.inner_gauge_line_mm)} / outer ${mm(m.rails.outer_gauge_line_mm)}` : mm(m.rails.left_gauge_line_mm)}</dd>
          <dt>Sleepers</dt><dd data-testid="sleeper-count">{m.sleepers.count}</dd>
          <dt>Endpoints</dt><dd>{m.endpoints.map((e) => `${e.id} (${e.position[0].toFixed(2)}, ${e.position[1].toFixed(2)})`).join("  ")}</dd>
          <dt>Printer fit</dt><dd>{result.fit ? (result.fit.fits ? `fits (rotate ${result.fit.rotation_deg}°)` : result.fit.reason) : "no printer selected"}</dd>
          <dt>Rails</dt><dd>preview only, not printed (hybrid: you supply metal rail)</dd>
        </dl>)}
      <ul data-testid="findings">{result.findings.map((f) => <FindingRow key={f.rule_id} f={f} onOverride={onOverride} />)}</ul>
    </footer>
  );
}
```

- [ ] **Step 7: Write `apps/desktop/src/ExportPanel.tsx`**

```tsx
import { useState } from "react";
import { rpc } from "./rpc";
import type { ExportReport, PrinterRef } from "./types";
import { clean } from "./useGenerate";

export function ExportPanel({ kind, params, printer, projectRoot, onClose }: { kind: "track" | "calibration"; params: Record<string, unknown>; printer: PrinterRef | null; projectRoot: string; onClose: () => void }) {
  const [dir, setDir] = useState(`${projectRoot}\\${kind === "track" ? "exports" : "calibration"}`);
  const [formats, setFormats] = useState({ stl: true, step: true });
  const [lines, setLines] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);
  async function run() {
    setBusy(true); setLines([]);
    try {
      if (kind === "track") {
        const r = await rpc<{ exports: ExportReport[] }>("track.export", { params: clean(params), printer, out_dir: dir, formats: Object.entries(formats).filter(([, v]) => v).map(([k]) => k) });
        setLines(r.exports.map((e) => e.ok ? `✓ ${e.format.toUpperCase()} saved and verified: ${e.path}` : `✗ ${e.format.toUpperCase()} failed: ${e.errors.join("; ")}`));
      } else {
        const r = await rpc<{ kit_id: string; parts: { name: string; exports: ExportReport[]; fit: { fits: boolean; reason: string } | null }[] }>("calibration.export", { params: clean(params), printer, out_dir: dir });
        setLines([`Kit ${r.kit_id}: unverified until measured. See PRINT_AND_TEST.md in the folder.`,
          ...r.parts.flatMap((p) => [...p.exports.map((e) => `${e.ok ? "✓" : "✗"} ${p.name} ${e.format.toUpperCase()} ${e.ok ? e.path : e.errors.join("; ")}`),
            p.fit ? `${p.fit.fits ? "✓" : "✗"} ${p.name} printer fit ${p.fit.fits ? "" : p.fit.reason}` : ""]).filter(Boolean)]);
      }
    } catch (e) { setLines([`✗ ${(e as Error).message}`]); }
    setBusy(false);
  }
  return (
    <div className="dialog" role="dialog" aria-label={kind === "track" ? "Export track" : "Export calibration kit"}>
      <h2>{kind === "track" ? "Export track" : "Calibration kit"}</h2>
      <div className="field"><label htmlFor="export_dir">Export folder</label><input id="export_dir" value={dir} onChange={(e) => setDir(e.target.value)} /></div>
      {kind === "track" && (["stl", "step"] as const).map((f) => (
        <label key={f} className="toggle"><input type="checkbox" checked={formats[f]} onChange={(e) => setFormats({ ...formats, [f]: e.target.checked })} /> {f.toUpperCase()}</label>))}
      <div className="row"><button className="primary" disabled={busy} onClick={run}>Export now</button><button onClick={onClose}>Close</button></div>
      <ul data-testid="export-results">{lines.map((l, i) => <li key={i}>{l}</li>)}</ul>
    </div>
  );
}
```

- [ ] **Step 7b: Write `apps/desktop/src/PrinterPicker.tsx` (searchable printer database, Task 10b) and its test**

`apps/desktop/src/PrinterPicker.test.ts`:
```ts
import { expect, it } from "vitest";
import { matches } from "./PrinterPicker";
const a1mini = { id: "db:bambu-lab-a1-mini", name: "Bambu Lab A1 mini", manufacturer: "Bambu Lab", aliases: [], bed: "180 × 180 × 180 mm", verification: "unverified", source: "database" };
it("matches every query word against manufacturer, name and aliases", () => {
  expect(matches(a1mini, "bambu mini")).toBe(true);
  expect(matches(a1mini, "prusa mini")).toBe(false);
  expect(matches({ ...a1mini, aliases: ["X1C"] }, "x1c")).toBe(true);
});
```

`apps/desktop/src/PrinterPicker.tsx`:
```tsx
import { useMemo, useState } from "react";
import { rpc } from "./rpc";
import type { PrinterSummary } from "./types";

export type CustomPrinter = { x_mm: number; y_mm: number; z_mm: number; nozzle_mm: number; margin_mm: number };
const CUSTOM_LABELS: Record<keyof CustomPrinter, string> = { x_mm: "Bed X", y_mm: "Bed Y", z_mm: "Max Z", nozzle_mm: "Nozzle", margin_mm: "Margin" };

export function matches(p: PrinterSummary, query: string): boolean {
  const text = [p.manufacturer, p.name, ...p.aliases].join(" ").toLowerCase();
  return query.toLowerCase().split(/\s+/).filter(Boolean).every((w) => text.includes(w));
}

export function PrinterPicker(props: {
  printers: PrinterSummary[]; printerId: string; setPrinterId: (id: string) => void;
  custom: CustomPrinter; setCustom: (c: CustomPrinter) => void; onSaved: (id: string) => void;
}) {
  const { printers, printerId, setPrinterId, custom, setCustom, onSaved } = props;
  const [query, setQuery] = useState("");
  const [name, setName] = useState("");
  const groups = useMemo(() => {
    const g: Record<string, PrinterSummary[]> = {};
    printers.filter((p) => p.id === "custom" || p.id === printerId || matches(p, query))
      .forEach((p) => (g[p.manufacturer || "Other"] ??= []).push(p));
    return g;
  }, [printers, query, printerId]);
  const selected = printers.find((p) => p.id === printerId);

  async function save() {
    const saved = await rpc<{ id: string }>("printer.save_user", { entry: {
      manufacturer: "My printers", model: name.trim(), process: "fdm", nozzle_mm_default: custom.nozzle_mm,
      bed: { shape: "rect", x_mm: custom.x_mm, y_mm: custom.y_mm, max_z_mm: custom.z_mm } } });
    onSaved(`user:${saved.id}`);
  }

  return (
    <span className="printer">
      <label htmlFor="printer_search">Search printers</label>
      <input id="printer_search" value={query} placeholder="e.g. bambu mini" onChange={(e) => setQuery(e.target.value)} />
      <label htmlFor="printer">Printer</label>
      <select id="printer" value={printerId} onChange={(e) => setPrinterId(e.target.value)}>
        <option value="">No printer selected</option>
        {Object.entries(groups).map(([maker, list]) => (
          <optgroup key={maker} label={maker}>
            {list.map((p) => <option key={p.id} value={p.id}>{p.name}{p.bed ? ` — ${p.bed}` : ""}</option>)}
          </optgroup>))}
      </select>
      {selected?.bed && <span data-testid="printer-bed">{selected.bed} nominal</span>}
      {selected?.verification === "unverified" &&
        <span className="badge exp" title="Bed size not yet checked against the manufacturer's page (RT-010)">unverified size</span>}
      {printerId === "custom" && (
        <>
          {(Object.keys(CUSTOM_LABELS) as (keyof CustomPrinter)[]).map((k) => (
            <span key={k} className="mini"><label htmlFor={`p_${k}`}>{CUSTOM_LABELS[k]}</label>
              <input id={`p_${k}`} type="number" step="any" value={custom[k]} onChange={(e) => setCustom({ ...custom, [k]: Number(e.target.value) })} /></span>))}
          <span className="mini"><label htmlFor="printer_name">Name</label>
            <input id="printer_name" value={name} onChange={(e) => setName(e.target.value)} /></span>
          <button disabled={!name.trim()} onClick={save}>Save as my printer</button>
        </>)}
    </span>
  );
}
```

The size shown is labelled "nominal" because the fit check still subtracts the margin and excluded regions. Unverified database sizes carry a visible badge.

- [ ] **Step 8: Write `apps/desktop/src/App.tsx`**

```tsx
import { useEffect, useState } from "react";
import "./App.css";
import { ExportPanel } from "./ExportPanel";
import { ParamsPanel } from "./ParamsPanel";
import { PrinterPicker } from "./PrinterPicker";
import { rpc } from "./rpc";
import { StatusBar } from "./StatusBar";
import type { Meta, PrinterRef, PrinterSummary, RailProfile, Scale } from "./types";
import { useGenerate } from "./useGenerate";
import { View, Viewport } from "./Viewport";

export default function App() {
  const [meta, setMeta] = useState<Meta | null>(null);
  const [scales, setScales] = useState<Scale[]>([]);
  const [rails, setRails] = useState<RailProfile[]>([]);
  const [printers, setPrinters] = useState<PrinterSummary[]>([]);
  const [params, setParams] = useState<Record<string, unknown>>({ scale_id: "nmra-ho", kind: "straight", length_mm: 120 });
  const [printerId, setPrinterId] = useState("");
  const [custom, setCustom] = useState({ x_mm: 256, y_mm: 256, z_mm: 250, nozzle_mm: 0.4, margin_mm: 5 });
  const [overrides, setOverrides] = useState<object[]>([]);
  const [advanced, setAdvanced] = useState(false);
  const [view, setView] = useState<View>("3d");
  const [dialog, setDialog] = useState<null | "track" | "calibration">(null);
  const [loadError, setLoadError] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([rpc<Meta>("meta.version"), rpc<Scale[]>("scale.list"), rpc<RailProfile[]>("rail_profile.list"),
      rpc<PrinterSummary[]>("printer.list")])
      .then(([m, s, r, p]) => { setMeta(m); setScales(s); setRails(r); setPrinters(p); })
      .catch((e) => setLoadError(String(e.message ?? e)));
  }, []);

  const printer: PrinterRef | null = printerId === "" ? null : printerId === "custom" ? { id: "custom", ...custom } : { id: printerId };
  const state = useGenerate(params, printer, overrides);

  function setScale(id: string) {
    if (id === "custom") {
      const cur = scales.find((s) => s.id === params.scale_id);
      const { rail_profile, ...copied } = cur?.experimental_defaults ?? {};
      setParams({ ...copied, rail_profile_id: rail_profile, ...params, scale_id: "custom", custom_scale: { label: "My scale", ratio: cur?.ratio ?? 87, model_gauge_mm: cur?.model_gauge_mm ?? 16.5 } });
    } else {
      const { custom_scale: _c, ...rest } = params;
      setParams({ ...rest, scale_id: id });
    }
    setOverrides([]);
  }

  if (loadError) return <div className="fatal">RailWaffle could not reach its geometry core: {loadError}</div>;
  return (
    <div className="app">
      <header className="top">
        <span className="brand">RailWaffle</span><span className="ws">Track Workshop</span>
        <label htmlFor="scale">Scale</label>
        <select id="scale" value={params.scale_id as string} onChange={(e) => setScale(e.target.value)}>
          {scales.map((s) => <option key={s.id} value={s.id}>{s.label}</option>)}
          <option value="custom">Custom scale and gauge…</option>
        </select>
        <PrinterPicker printers={printers} printerId={printerId} setPrinterId={setPrinterId} custom={custom} setCustom={setCustom}
          onSaved={(id) => rpc<PrinterSummary[]>("printer.list").then((p) => { setPrinters(p); setPrinterId(id); })} />
        <span className="spacer" />
        <button disabled={!state.result?.model} onClick={() => setDialog("track")}>Export…</button>
      </header>
      <nav className="panel left">
        <h2>Track generators</h2>
        <button className={params.kind === "straight" ? "gen active" : "gen"} onClick={() => setParams({ ...params, kind: "straight", length_mm: params.length_mm ?? 120 })}>Straight track</button>
        <button className={params.kind === "curve" ? "gen active" : "gen"} onClick={() => setParams({ ...params, kind: "curve", radius_mm: params.radius_mm ?? 457.2, angle_deg: params.angle_deg ?? 30 })}>Circular curve</button>
        <h2>Test prints</h2>
        <button className="gen" onClick={() => setDialog("calibration")}>Calibration kit…</button>
        <p className="hint">New here? Pick a scale, choose Straight track, then Export… and open the STL in your slicer. Rails are metal rail you slide into the printed seats.</p>
      </nav>
      <main className="center">
        <div className="views">{(["3d", "top", "side"] as View[]).map((v) => <button key={v} className={view === v ? "active" : ""} onClick={() => setView(v)}>{v === "3d" ? "3D" : v[0].toUpperCase() + v.slice(1)}</button>)}</div>
        <Viewport preview={state.result?.preview ?? null} model={state.result?.model ?? null} view={view} />
      </main>
      <ParamsPanel params={params} setParams={(p) => { setParams(p); }} scales={scales} rails={rails} advanced={advanced} setAdvanced={setAdvanced} />
      <StatusBar state={state} onOverride={(rule_id, reason, requested) => setOverrides([...overrides, { rule_id, reason, requested, component: params.kind, scope: "this design" }])} />
      {dialog && meta && <ExportPanel kind={dialog} params={params} printer={printer} projectRoot={meta.project_root} onClose={() => setDialog(null)} />}
      <div className="engine">Core {meta?.version} · {meta?.generator} · units mm</div>
    </div>
  );
}
```

- [ ] **Step 9: Write `apps/desktop/src/App.css`** (graphite surfaces, amber accent, accessible contrast)

```css
:root { --bg:#16181b; --panel:#202328; --panel2:#2a2e34; --line:#363b42; --text:#e6e8ea; --muted:#9aa3ad; --accent:#d29a52; --ok:#6fbf73; --warn:#e0b04a; --bad:#e0645a; font:14px/1.4 "Segoe UI", system-ui, sans-serif; color:var(--text); background:var(--bg); }
* { box-sizing:border-box; }
body { margin:0; }
.app { display:grid; height:100vh; grid-template:"top top top" auto "left center right" 1fr "left status right" minmax(140px,32vh) / 220px 1fr 320px; }
.top { grid-area:top; display:flex; gap:10px; align-items:center; padding:8px 12px; background:var(--panel); border-bottom:1px solid var(--line); }
.brand { font-weight:700; letter-spacing:.02em; } .ws { color:var(--accent); margin-right:16px; } .spacer { flex:1; }
.panel { background:var(--panel); padding:12px; overflow:auto; border-color:var(--line); }
.left { grid-area:left; border-right:1px solid var(--line); } .right { grid-area:right; border-left:1px solid var(--line); }
.center { grid-area:center; position:relative; } .viewport { width:100%; height:100%; }
.views { position:absolute; z-index:1; top:8px; left:8px; display:flex; gap:4px; }
.status { grid-area:status; overflow:auto; padding:8px 12px; background:var(--panel2); border-top:1px solid var(--line); }
h2 { font-size:12px; text-transform:uppercase; letter-spacing:.08em; color:var(--muted); margin:14px 0 6px; }
button, select, input { font:inherit; color:var(--text); background:var(--panel2); border:1px solid var(--line); border-radius:4px; padding:5px 8px; }
button:focus-visible, select:focus-visible, input:focus-visible { outline:2px solid var(--accent); outline-offset:1px; }
button.gen { display:block; width:100%; text-align:left; margin-bottom:4px; } button.active, .gen.active { border-color:var(--accent); color:var(--accent); }
button.primary { background:var(--accent); color:#1b1b1b; border-color:var(--accent); } button.link { background:none; border:none; color:var(--accent); padding:0 4px; }
.field { display:grid; grid-template-columns:1fr 110px; gap:4px 8px; align-items:center; margin-bottom:6px; } .field .badge, .field .link { grid-column:2; justify-self:start; }
.badge.exp { font-size:11px; color:var(--warn); border:1px solid var(--warn); border-radius:3px; padding:0 4px; }
fieldset { border:1px solid var(--line); border-radius:4px; margin:8px 0; } legend { color:var(--muted); font-size:12px; }
.chips { display:flex; gap:12px; margin-bottom:6px; } .chips span { background:var(--panel); padding:2px 8px; border-radius:3px; }
.measure { display:grid; grid-template-columns:max-content 1fr; gap:2px 12px; margin:0 0 6px; } .measure dt { color:var(--muted); }
.finding { list-style:none; border-left:3px solid var(--muted); padding:4px 8px; margin:4px 0; background:var(--panel); }
.finding.invalid_geometry, .finding.confirmed_incompatibility, .finding.manufacturing_limitation { border-color:var(--bad); }
.finding.elevated_risk, .finding.recommended_limit { border-color:var(--warn); } .finding.unverified_design { border-color:var(--accent); }
.why, .action, .override { color:var(--muted); font-size:13px; } .override input { margin:0 6px; }
.dialog { position:fixed; right:340px; top:60px; width:520px; background:var(--panel); border:1px solid var(--accent); border-radius:6px; padding:12px; z-index:5; }
.mini { display:inline-flex; gap:4px; align-items:center; } .mini input { width:64px; }
.hint { color:var(--muted); font-size:12px; } .engine { position:fixed; bottom:4px; right:8px; color:var(--muted); font-size:11px; }
.fatal { padding:40px; color:var(--bad); } .row { display:flex; gap:8px; margin-top:8px; } .toggle { display:block; margin:6px 0; }
```

- [ ] **Step 10: Typecheck, unit-test and run for real**

```powershell
cd F:\Tools\RailWaffle\apps\desktop
npx tsc --noEmit
npx vitest run
npm run tauri dev
```

In the running app, do the M1 acceptance walk by hand: pick HO, generate straight (Sleepers 19 at 120 mm), switch to Circular curve and set radius 300 (an OPS-001 finding appears), search "a1 mini" and choose the database A1 mini printer, Export… → both lines start with ✓, then Calibration kit… → ✓ lines. Take a screenshot (`docs/Milestones/M1-workshop.png`) and record every step's result in `TEST_RESULTS.md`.

- [ ] **Step 11: Commit**

```powershell
cd F:\Tools\RailWaffle; git add -A; git commit -m "feat(workshop): Track Workshop UI drawing the core's own primitives

Unavailable manufacturing modes are visibly disabled; experimental values are badged;
findings without a reason cannot be overridden from the UI."
```

---

### Task 15: End-to-end acceptance (Playwright against the real core), usability measures, M1 close-out

**Files:**
- Create: `apps/desktop/playwright.config.ts`, `apps/desktop/e2e/workshop.spec.ts`, `apps/desktop/e2e/human.ts`
- Modify: `.gitignore` (add `apps/desktop/e2e-out/`, `apps/desktop/test-results/`, `apps/desktop/playwright-report/`)
- Modify: `docs/Milestones/M1.md`, `docs/KANBAN.md`, `docs/CURRENT_STATUS.md`, `docs/TEST_RESULTS.md`, `docs/CHANGELOG.md`, `docs/DEVELOPMENT_ROADMAP.md` (create)

**Interfaces:** Consumes the UI labels and test ids from Task 14 and `rw rpc --http` from Task 11.

- [ ] **Step 1: Write `apps/desktop/playwright.config.ts`**

```ts
import { defineConfig } from "@playwright/test";
import path from "node:path";

const out = path.resolve(__dirname, "e2e-out");
export default defineConfig({
  testDir: "e2e",
  timeout: 120_000,
  use: { baseURL: "http://localhost:1420", viewport: { width: 1440, height: 900 } },
  webServer: [
    { command: `uv run --project ../../core rw rpc --http 8765`, port: 8765, reuseExistingServer: false,
      env: { RW_PROJECT_ROOT: out }, timeout: 120_000 },
    { command: "npm run dev", port: 1420, reuseExistingServer: false, timeout: 120_000 },
  ],
});
```

- [ ] **Step 2: Write `apps/desktop/e2e/human.ts`** (spec §27: don't assume instant, perfect interaction; count effort)

```ts
import type { Locator, Page } from "@playwright/test";

export class Human {
  clicks = 0; keystrokes = 0; started = Date.now();
  constructor(private page: Page) {}
  /** Reaction + Fitts-style movement time: 300 ms + 100 ms·log2(distance/width + 1), approximated by element size. */
  private async move(target: Locator) {
    const box = await target.boundingBox();
    const w = Math.max(8, box?.width ?? 20);
    await this.page.waitForTimeout(300 + 100 * Math.log2(400 / w + 1));
  }
  async click(target: Locator) { await this.move(target); await target.click(); this.clicks++; }
  async type(target: Locator, text: string) { await this.click(target); await target.fill(""); await target.pressSequentially(text, { delay: 90 }); this.keystrokes += text.length; }
  async select(target: Locator, label: string) { await this.click(target); await target.selectOption({ label }); }
  async read(chars: number) { await this.page.waitForTimeout(Math.min(4000, chars * 15)); } // ~250 wpm
  report(name: string) { return { workflow: name, seconds: (Date.now() - this.started) / 1000, clicks: this.clicks, keystrokes: this.keystrokes }; }
}
```

- [ ] **Step 3: Write `apps/desktop/e2e/workshop.spec.ts`**

```ts
import { expect, test } from "@playwright/test";
import fs from "node:fs";
import path from "node:path";
import { Human } from "./human";

const results: object[] = [];
test.afterAll(() => {
  fs.mkdirSync("test-results", { recursive: true });
  fs.writeFileSync(path.join("test-results", "usability.json"), JSON.stringify(results, null, 2));
});

test("beginner: first straight section, inspect, export STL+STEP", async ({ page }) => {
  const h = new Human(page);
  await page.goto("/");
  await h.select(page.getByLabel("Scale"), "HO (NMRA, 1:87.1)");
  await h.click(page.getByRole("button", { name: "Straight track" }));
  await h.type(page.getByLabel("Length (mm)"), "120");
  await expect(page.getByTestId("sleeper-count")).toHaveText("19");
  await expect(page.getByTestId("status-geometry")).toHaveText("Geometry: valid");
  await h.read(200);
  await h.click(page.getByRole("button", { name: "Export…" }));
  await h.click(page.getByRole("button", { name: "Export now" }));
  await expect(page.getByTestId("export-results")).toContainText("✓ STL saved and verified", { timeout: 60_000 });
  await expect(page.getByTestId("export-results")).toContainText("✓ STEP saved and verified");
  results.push(h.report("beginner-first-straight"));
});

test("experienced: custom radius below recommendation shows reasoned warning and accepts an override", async ({ page }) => {
  const h = new Human(page);
  await page.goto("/");
  await h.click(page.getByRole("button", { name: "Circular curve" }));
  await h.type(page.getByLabel("Radius (mm)"), "300");
  const findings = page.getByTestId("findings");
  await expect(findings).toContainText("OPS-001");
  await expect(findings).toContainText("Why it matters");
  await expect(page.getByTestId("status-operating")).toHaveText("Operating: risk");
  await h.type(page.getByLabel("Override reason for OPS-001"), "Short four-wheel stock only");
  await h.click(page.getByRole("button", { name: "Record override for OPS-001" }));
  await expect(findings).toContainText("Overridden");
  await expect(page.getByTestId("status-operating")).toHaveText("Operating: unverified");
  results.push(h.report("experienced-tight-radius-override"));
});

test("small printer: oversize part is reported and cannot be overridden", async ({ page }) => {
  const h = new Human(page);
  await page.goto("/");
  await h.select(page.getByLabel("Printer", { exact: true }), "Custom printer…");
  await h.type(page.getByLabel("Bed X"), "100");
  await h.type(page.getByLabel("Bed Y"), "100");
  await h.type(page.getByLabel("Length (mm)"), "200");
  await expect(page.getByTestId("findings")).toContainText("MFG-001");
  await expect(page.getByTestId("status-manufacturing")).toHaveText("Manufacturing: not_ready");
  await expect(page.getByTestId("findings")).toContainText("Cannot be overridden");
  results.push(h.report("small-printer"));
});

test("printer database: find a printer by search and get its bed size without any slicer", async ({ page }) => {
  const h = new Human(page);
  await page.goto("/");
  await h.type(page.getByLabel("Search printers"), "a1 mini");
  await page.getByLabel("Printer", { exact: true }).selectOption("db:bambu-lab-a1-mini");
  h.clicks++;
  await expect(page.getByTestId("printer-bed")).toHaveText("180 × 180 × 180 mm nominal");
  await h.type(page.getByLabel("Length (mm)"), "240");
  await expect(page.getByTestId("findings")).toContainText("MFG-001");
  results.push(h.report("printer-database-search"));
});

test("user saves their own printer and it is offered next time", async ({ page }) => {
  await page.goto("/");
  await page.getByLabel("Printer", { exact: true }).selectOption({ label: "Custom printer…" });
  await page.getByLabel("Bed X").fill("400");
  await page.getByLabel("Bed Y").fill("400");
  await page.getByLabel("Name").fill("Garage big box");
  await page.getByRole("button", { name: "Save as my printer" }).click();
  await expect(page.getByLabel("Printer", { exact: true })).toHaveValue(/^user:/);
  await page.reload();
  await expect(page.getByLabel("Printer", { exact: true }).locator("option", { hasText: "Garage big box" })).toHaveCount(1);
});

test("impossible radius is invalid geometry and export is disabled", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Circular curve" }).click();
  await page.getByLabel("Radius (mm)").fill("10");
  await expect(page.getByTestId("status-geometry")).toHaveText("Geometry: invalid");
  await expect(page.getByRole("button", { name: "Export…" })).toBeDisabled();
});

test("custom scale and measured rail generate without borrowed standards", async ({ page }) => {
  await page.goto("/");
  await page.getByLabel("Scale").selectOption({ label: "Custom scale and gauge…" });
  await page.getByLabel("Model gauge (mm)").fill("28.7");
  // HO sleepers copied as a starting point are too short for 28.7 mm gauge: the core must say so (GEO-005)
  await expect(page.getByTestId("findings")).toContainText("GEO-005");
  await page.getByLabel("Advanced").check();
  await page.getByLabel("Sleeper length (mm)").fill("50");
  await page.getByLabel("Base width (mm)").fill("40");
  await page.getByLabel("Rail profile").selectOption("custom");
  await page.getByLabel("Rail height (mm)").fill("2.5");
  await page.getByLabel("Head width (mm)").fill("1.2");
  await page.getByLabel("Foot width (mm)").fill("2.4");
  await expect(page.getByTestId("findings")).toContainText("DATA-003");
  await expect(page.getByTestId("status-geometry")).toHaveText("Geometry: valid");
});

test("calibration kit exports verified files", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Calibration kit…" }).click();
  await page.getByRole("button", { name: "Export now" }).click();
  const r = page.getByTestId("export-results");
  await expect(r).toContainText("unverified until measured", { timeout: 90_000 });
  await expect(r).not.toContainText("✗");
});
```

The custom-scale test first proves the core refuses HO-sized sleepers on a 28.7 mm gauge (GEO-005), then enters real values. If a test fails, fix the product, not the assertion.

- [ ] **Step 4: Run** `npx playwright test`. Expected: 8 passed. Copy `test-results/usability.json` into `docs/TEST_RESULTS.md` as the first usability baseline (seconds, clicks, keystrokes per workflow). These are measured numbers from a simulated user, labelled as such.

- [ ] **Step 5: Close M1.** In `docs/Milestones/M1.md`, link evidence for each acceptance line: launch (Task 13 smoke + screenshot), select/create scale (E2E custom-scale test), straight and curve generation (E2E + pytest), change dimensions (E2E), preview actual geometry (screenshot; the viewport draws `preview.primitives` from the core), inspect measurements (StatusBar), export printable geometry (E2E export + reopen checks). Tick only what the evidence shows. Update `KANBAN.md` (M1 cards → Complete where evidenced). Add Backlog cards for spec items deliberately deferred: undo/redo and project files, async job queue with cancel/progress, section/exploded/wireframe/measure-tool views, print-footprint overlay, presets/favourites, Home workspace, diagnostics panel, and light theme. Create `docs/DEVELOPMENT_ROADMAP.md` listing the follow-up plans in order: M2 printer-aware segmentation + connectors + packing, M3 SQLite catalog + repeat printing, M4 SolidCraft round-trip + MCP server/client, M5 physical testing intake (owner prints the kit), M6 transitions/turnouts. Write the `NEXT:` line pointing at "write M2 plan".

- [ ] **Step 6: Final full run and commit**

```powershell
cd F:\Tools\RailWaffle\core; uv run pytest -q
cd ..\apps\desktop; npx vitest run; npx playwright test; cd src-tauri; cargo test
cd F:\Tools\RailWaffle; git add -A; git commit -m "test(M1): end-to-end Track Workshop acceptance against the real core

M1 is now gated by browser E2E that drives the real Python core: invalid geometry cannot be exported,
printer misfit cannot be overridden, and every export is reopened before it is reported as saved."
```

**Checkpoint:** show the owner the running app, the exported STL opened in a slicer, and the calibration kit folder. Physical results come only from the owner's measurements (Milestone 5).

---

## Self-review (done while writing)

- **Spec coverage for M0:** environment report (T1), repo + preserved research (T1), schemas + loaders (T2), build123d/CadQuery/Manifold prototypes (T4), export + independent mesh inspection (T4, T9), SolidCraft inspection + MCP test (T5), licences (T2, T5, T13), logging (T2), testing (all).
- **Spec coverage for M1 / §36:** HO + N + custom scale (T2, T7, T14); straight + curve (T6, T7); length/radius/angle (T7, T14); sleeper dims + spacing (T7, T14 advanced); rail profile incl. measured (T7, T14); manufacturing mode (hybrid, others visibly unavailable) (T7, T14); printer profile from a sourced database of common printers, the local slicer, or the user's own saved printers (T10, T10b, T14); 3D viewport (T14); overall dims, gauge, inner/outer rail lengths, sleeper count, endpoints, warnings, printer fit (T14 StatusBar); STL + STEP export verified (T9, T11); calibration section with rail-seat variations and gauge features, exportable for the Bambu printer (T12); no physical-validation claims (T12, T15).
- **Deliberately not in this plan** (later plans, listed in DEVELOPMENT_ROADMAP): segmentation, connectors, nesting (M2); catalog/SQLite/inventory (M3); MCP server, SolidCraft adapter (M4); calibration result intake (M5); transitions, turnouts, rolling stock (M6+); Layout designer (M8).
- **Type/name consistency checked:** `generate`/`resolve_params`/`GeometryInvalid` (T7) are used by T8, T11 and T12; `from_model`/`Box`/`AnnularSector` (T9) by T11 and T12; `fit(footprint, printed_height, profile)` (T10) by T10b, T11 and T12; `printer_db.load/search/to_profile/save_user` (T10b) by T11; printer ids `db:`/`user:`/`bambu:`/`custom` (T11) by T12, T14 and T15; `evaluate(reg, model, printer, fit)` and `statuses(findings, printer_selected)` (T8) by T11; RPC method names (T11) by T13–T15; UI labels (T14) by T15.
