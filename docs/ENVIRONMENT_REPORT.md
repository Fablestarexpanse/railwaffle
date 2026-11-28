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
