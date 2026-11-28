NEXT: Task 11 is complete. Start Task 12 (hybrid calibration kit). Core check from `core` is `.\.venv\Scripts\python.exe -m pytest -p no:cacheprovider` (130 passed on 2026-11-28).

# Current status
- M0 complete (tasks 1-5, acceptance evidence in docs/Milestones/M0.md). Owner checkpoint reported; M1 starts at Task 6.
- M1 Tasks 6–9 are complete: straight and circular track generation, constraint findings and recorded overrides, CAD solids, and STL/STEP exports verified by reopening. The manual Bambu Studio STL check is pending. Physical validation is pending.
- M1 Task 10 is complete in `f803d37` and `64723e5`: runtime Bambu Studio profile import, custom beds, and rotated footprint fit with margin and exclusion checks.
- M1 Task 10b adds 23 sourced nominal builds, local user profiles, and conservative circular-bed fit. Audit and limitations are in [Printer database](Manufacturing/PRINTER_DATABASE.md).
- M1 Task 11 adds the shared service, `rw` CLI, and JSON-lines RPC over stdio and loopback HTTP. The live CLI export and transport checks are in [Test results](TEST_RESULTS.md).
- Geometry: STL from Manifold, STEP from build123d (D-11). SolidCraft 0.47.0 is optional and external; MCP handshake verified headless (protocol 2025-06-18, 23 tools).
