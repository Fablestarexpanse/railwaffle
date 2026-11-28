# Decision register

| ID | Decision | Basis | Status | Date |
|---|---|---|---|---|
| D-00 | Research report kept unchanged at references/RailWaffle Engineering Foundation (Nov 2026).md; SHA-256 9A4EA42CAF2880F2CE80A311BE186FE5707CD5DD3037698CFB62759EF5075A31 (hash of the LF-ending bytes; `.gitattributes` marks `references/**` as `-text` so no clone converts line endings) | Spec §4 | Adopted | 2026-11-28 |
| D-01..D-06 | As in research report §00 | Report | Inherited, D-03/D-06 pending verification | 2026-11-28 |
| D-07 | One Python package `railwaffle` with subpackages instead of many packages/* | Spec §32 "do not prematurely create dozens of empty packages" | Adopted | 2026-11-28 |
| D-08 | Python tests live in core/tests (not root tests/) so `uv run pytest` works from core/ | Tooling simplicity | Adopted | 2026-11-28 |
| D-09 | Browser E2E talks to the real Python core over localhost HTTP; Tauri talks over stdio; same RPC envelope | Real end-to-end without driving the native window | Adopted | 2026-11-28 |
| D-10 | Wheel/track compatibility failure classes (RailWaffle's own classification, not from the research report): R1 check gauge `K_max(W) <= C_min(T)` and R2 back-to-back vs span `B_min(W) >= S_max(T)` and R5 no drop-in `K_min(W)+N_min(W) > G_max(T)` fail as `confirmed_incompatibility`; R3 flange depth `D_max(W) <= H_min(T)` and R4 tread support `N_min(W) >= 2*F_max(T)` fail as `elevated_risk`. A missing input gives `passed=None` and verdict `insufficient_data` unless a confirmed rule has failed | Spec §4 "Audit derived compatibility conclusions against every applicable rule"; research §04 and NEM 310 note 3 | Adopted | 2026-11-28 |
| D-14 | .gitignore keeps the pre-existing `/graft/` line and comment; the plan's entries and `.superpowers/` are appended. The existing `.ignore` file is kept and committed unchanged | Owner ruling; graft cache stays ignored but greppable | Adopted | 2026-11-28 |
| D-15 | The repository is public. No personal home path (`C:\Users\<name>\...`) is written into any committed file; use `%USERPROFILE%` or `$env:USERPROFILE` | Owner ruling; privacy | Adopted | 2026-11-28 |
| D-16 | Licence is MIT, "Copyright (c) 2026 RailWaffle contributors" (`LICENSE` at repo root) | Owner ruling | Adopted | 2026-11-28 |
| D-17 | Datum id pattern in `datum.v1.json` is `^[A-Za-z0-9_.:-]+$` (plan said lowercase only) because the plan's own NEM 310 ids carry the column letter in capitals (`nem310.g16_5.K`); ids kept as planned | Plan internal conflict found by the first registry load | Adopted | 2026-11-28 |
