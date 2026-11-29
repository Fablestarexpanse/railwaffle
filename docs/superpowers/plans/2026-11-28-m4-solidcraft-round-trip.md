# M4 SolidCraft round-trip and MCP implementation plan

**Goal.** Send a verified RailWaffle STEP to SolidCraft, receive edited geometry into a new asset revision, and check it before production.

**Architecture.** Keep SolidCraft an optional external adapter. The existing file exporters and catalog own exchange files, hashes, revisions, and print validation. Add MCP discovery and transfer after the file workflow works.

## Task 25. Optional SolidCraft discovery and verified STEP handoff

- [x] Discover SolidCraft from `SOLIDCRAFT_CLI` or `PATH` and report its installed version and relevant registered commands. Preserve ordinary STEP export when the optional reader is unavailable.
- [x] Read a project-local STEP through SolidCraft and require one closed solid. Use that same independent reader to cross-check ordinary STEP exports when configured.
- [x] Copy a verified catalog STEP to a project-local handoff folder without changing its bytes. Require a part selection for multipart geometry and refuse conflicting output.
- [x] Demonstrate the handoff and independent measurements on a real stored track STEP. Document the Windows setup and file workflow.

## Task 26. Receive edited STEP as a catalog revision

- [x] Reopen the returned whole-track solid independently, compare measurements, and preserve the original STEP, source parameters, and connection metadata. Append a catalog revision with explicit external origin and a validation report.
- [x] Check changed envelopes and mating geometry. Require explicit review for connection changes. Reuse the flat-support gate before production and repeat printing.
- [x] Add the Workshop send and receive controls. Test an edited return and prove that earlier revisions stay intact.

## Task 27. SolidCraft MCP and milestone acceptance

- [x] Negotiate the installed SolidCraft protocol and capabilities. Use the runtime command schemas for a local transfer and keep verified STEP exchange available.
- [x] Expose the selected RailWaffle operations through MCP with the same input checks as existing RPC endpoints.
- [x] Run a real SolidCraft edit, import it into the catalog, review the validation report, and prepare a repeat order. Document the tested version and remaining limits.
