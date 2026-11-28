NEXT: Task 14 is complete. Start Task 15 (end-to-end acceptance and M1 close-out). From `apps/desktop`, run `npm run build` and `npx vitest run` to check the Workshop.

# Current status
- M0 complete (tasks 1-5, acceptance evidence in docs/Milestones/M0.md). Owner checkpoint reported; M1 starts at Task 6.
- M1 Tasks 6–9 are complete: straight and circular track generation, constraint findings and recorded overrides, CAD solids, and STL/STEP exports verified by reopening. The manual Bambu Studio STL check is pending. Physical validation is pending.
- M1 Task 10 is complete in `f803d37` and `64723e5`: runtime Bambu Studio profile import, custom beds, and rotated footprint fit with margin and exclusion checks.
- M1 Task 10b adds 23 sourced nominal builds, local user profiles, and conservative circular-bed fit. Audit and limitations are in [Printer database](Manufacturing/PRINTER_DATABASE.md).
- M1 Task 11 adds the shared service, `rw` CLI, and JSON-lines RPC over stdio and loopback HTTP. The live CLI export and transport checks are in [Test results](TEST_RESULTS.md).
- M1 Task 12 adds the hybrid calibration kit. HO kit `86a303f5c9d7` was exported to `out/calibration/` and sliced offline. Physical measurements are pending.
- M1 Task 13 adds the Tauri desktop shell with native stdio RPC and the browser fallback on localhost. Both generated the same 100 mm HO straight in live smoke runs.
- M1 Task 14 adds the Track Workshop UI. The native run checked geometry, an operating override, printer fit, track export, and calibration export. See [the Workshop screenshot](Milestones/M1-workshop.png) and [test results](TEST_RESULTS.md).
- Geometry: STL from Manifold, STEP from build123d (D-11). SolidCraft 0.47.0 is optional and external; MCP handshake verified headless (protocol 2025-06-18, 23 tools).
