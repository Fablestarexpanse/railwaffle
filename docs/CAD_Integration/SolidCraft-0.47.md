# SolidCraft 0.47 capability record

Date: 2026-11-28. Source of every statement below: the installed binary (`solidcraft-cli --version`, `--help`, `commands`, `licences`, `mcp`), run headless. The research report (§18) described v0.22 and is used only as the checklist to compare against, never as evidence. The desktop app (`solidcraft.exe`) was not started and no SolidCraft file or setting was changed.

Pinned tested version: 0.47.0

## Install and licence

- Install path: `F:\SolidCraft\SolidCraft` (`solidcraft-cli.exe`, `solidcraft.exe`, `LICENSE-MIT`, `LICENSE-APACHE`, `NOTICE`, `THIRD-PARTY-LICENSES.txt`).
- `solidcraft-cli --version` prints `solidcraft-cli 0.47.0`.
- Licence: the `LICENSE-MIT` header reads "MIT License, Copyright (c) 2026 SolidCraft contributors". `solidcraft-cli licences` states "MIT License or the Apache License, Version 2.0, at your option". So MIT OR Apache-2.0, as the research said.
- SolidCraft is an optional external tool, not bundled and not required by RailWaffle (see `docs/LICENSES.md`).

## MCP handshake (measured)

Probe: `core/scripts/probe_solidcraft_mcp.py`, which starts `solidcraft-cli mcp --headless` on stdio. It offers protocol versions in the order 2026-07-28, 2025-11-25, 2025-06-18 and stops at the first `initialize` that returns a result.

- Requested 2026-07-28. The server answered `initialize` with a result and **protocolVersion `2025-06-18`**. So it does not speak 2026-07-28 and counter-offers its own version; a client that supports 2025-06-18 completes the handshake. Only one attempt was needed, so 2025-11-25 was never tried.
- `serverInfo`: name `solidcraft`, title `SolidCraft`, version `0.47.0`.
- Capabilities: `tools` (listChanged false) and `resources` (listChanged false). No prompts, logging or tasks capability.
- The server returns an `instructions` string that tells the agent to call `skill_reference {"skill":"solidcraft-modeling"}` first.
- Headless sandbox (from stderr): file access is limited to SolidCraft's recovery folder, a per-session temp folder, and the folders of designs opened or saved in the session. `--allow-path DIR` adds a folder, `--allow-any-path` lifts the limit, `--require-allow-path` is also accepted.
- Adapter consequence: the Milestone 4 client must work with protocol version 2025-06-18 and the stateful `initialize` handshake. Offering 2026-07-28 first is harmless.

### Tools actually listed (23)

`version`, `list_commands`, `describe_command`, `execute`, `batch`, `inspect_design`, `measure`, `body_topology`, `set_parameter`, `check_parameters`, `screenshot`, `compare_picture`, `export`, `crash_reports`, `running`, `pending`, `cancel`, `undo`, `redo`, `new_design`, `open`, `save`, `skill_reference`.

Comparison with the research §18 table (20 tool names, plus a third-party report of 27 headless tools):

| Research §18 name | Present in 0.47.0 |
|---|---|
| list_commands, describe_command, execute, batch | present |
| inspect_design, measure, body_topology | present |
| set_parameter, check_parameters | present |
| screenshot, compare_picture | present |
| export, save, open, new_design | present |
| undo, redo | present |
| crash_reports, pending, skill_reference | present |
| not in the research table | `version`, `running`, `cancel` are extra |

All 20 research names are present. The total of 23 is below the research's "27 tools headless" figure, so that count did not hold for this build. Plugin tools of the form `<plugin>.<entry>` were not listed in this headless session, which had no plugins installed.

Tool behaviour read from the schemas (not exercised on RailWaffle geometry yet):

- `export` takes `format` in `step, stp, iges, igs, 3mf, 3mf-tagged, stl, stla, obj, glb, usd, usda, usdc, usdz, urdf, sdf` and an optional list of `bodies`.
- `measure` returns volume, surface area, centre of mass, bounding box and face, edge and vertex counts per body; its `summary` option gives name, `volume_mm3`, `bbox`, face count and `closed`.
- `batch` runs steps in order, stops at the first error, and accepts an `expect` check on the resulting design (volume and body count with a relative tolerance). Whether it rolls back a failed batch was not tested, so the research's rollback claim is not recorded as verified.
- `version` returns `{version, commit, mode}` with mode `headless` or `app`.

## CLI (measured)

`solidcraft-cli --help` lists these subcommands: `run`, `eval`, `check`, `script`, `textconv`, `bench-open`, `bench-agent`, `bench-assistant`, `snapshot`, `render`, `exec`, `commands`, `recipe`, `oracle`, `kernel-cases`, `fuzz`, `mcp` (and `mcp setup`), `plugin check`, `plugin test`, `crashes`, `licences`, `gpu`, `icon`. Global flags include `--max-file-size`, `--plugins-dir`, `--keep-plugin-approvals`, `--debug`.

- `mcp --help` is accepted and prints the `mcp` usage block (flags: `--headless`, `--in`, `--connect HOST:PORT [--token T]`, `--allow-path`, `--allow-any-path`, `--require-allow-path`, `--param-check off|warn|strict`, `--render-gpu`, `--compact`). `mcp setup` writes a server entry into AI clients' configs; it was not run.
- `solidcraft-cli commands` prints the command registry as JSON: 854 commands. Largest groups by id prefix: sketch 136, drawing 124, render 65, view 47, solid 37, component 32, tab 30, file 26, panel 25, construct 24, inspect 22, timeline 22, joint 19, surface 19.
- Commands relevant to a RailWaffle round-trip: `file.export_step`, `file.export_stl`, `file.export_3mf`, `file.insert_step`, `file.import`, `file.save`, `solid.box`, `solid.extrude`, `solid.sweep`, `solid.loft`, `solid.combine`, `solid.pattern.path`, `inspect.measure`, `parameters.change`, `edit.checkpoint`, `edit.restore_checkpoint`.
- `file.send_to_slicer`, `file.slicers` and `file.open_in_easyprint` exist in the registry. RailWaffle will not call them: owner rule D-18 says RailWaffle never includes or drives a slicer and only exports files for the user's slicer.
- `eval <part.step>` reads a STEP and prints a measurement report as JSON (`--json-out FILE` writes plain UTF-8).

## Did `eval` measure our STEP correctly?

Yes. Task 4 ran `solidcraft-cli eval` on the build123d STEP of the 31-sleeper base (EXP-001, `docs/Experiments/EXP-001-geometry-stack.md`; raw numbers in `EXP-001-results.json` under `solidcraft_eval_step`). It reported one closed body, `volume_mm3` 9930.000000000007 against the analytic 9930, bbox min [-100, -15, 0] and max [100, 15, 3.2], 254 plane faces, `measured_by` "smlib". That matches the analytic values, so SolidCraft works as a non-OCCT second reader of our STEP.

## Not verified

- A design built through the MCP tools (only the handshake and tool list were probed).
- Rollback behaviour of `batch`, sweep robustness along 3D paths, and performance with hundreds of components.
- The `--connect` mode against a running desktop app (the app was not launched).
- Protocol versions 2025-11-25 and 2026-07-28 as accepted versions: the server answered an offer of 2026-07-28 with 2025-06-18.

Re-run `core/scripts/probe_solidcraft_mcp.py` after any SolidCraft upgrade and compare with this record before changing the pin.

## Task 25 STEP exchange

On 2026-11-29, the runtime adapter discovered SolidCraft 0.47.0 through `SOLIDCRAFT_CLI`. A saved 120 mm HO straight was handed off with its catalog SHA-256 intact. A separate headless session negotiated MCP 2025-06-18, imported the copy in its Z-up orientation, and exported an unedited STEP. SolidCraft and OCCT reopened one body at 120 × 30 × 3.8 mm and 6,565.200 mm³. The historical capability limits above still apply to parametric editing and live desktop control. [File workflow](STEP_HANDOFF.md)
