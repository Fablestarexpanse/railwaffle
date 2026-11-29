NEXT: M6 endpoint placement in the Workshop. Scope attaching planar parts by compatible endpoints and showing their assembled layout. Physical measurements for kit `86a303f5c9d7` are pending. [M6 plan](superpowers/plans/2026-11-29-m6-advanced-trackwork.md)

# Current status
- M0 complete. See [foundation acceptance](Milestones/M0.md).
- M1 Tasks 6–9 add straight and circular track generation, constraint findings and recorded overrides, CAD solids, and STL/STEP exports verified by reopening.
- M1 Task 10 is complete in `f803d37` and `64723e5`: runtime Bambu Studio profile import, custom beds, and rotated footprint fit with margin and exclusion checks.
- M1 Task 10b adds 23 sourced nominal builds, local user profiles, and conservative circular-bed fit. Audit and limitations are in [Printer database](Manufacturing/PRINTER_DATABASE.md).
- M1 Task 11 adds the shared service, `rw` CLI, and JSON-lines RPC over stdio and loopback HTTP. The live CLI export and transport checks are in [Test results](TEST_RESULTS.md).
- M1 Task 12 adds the hybrid calibration kit. HO kit `86a303f5c9d7` was exported to `out/calibration/` and sliced offline. Physical measurements are pending.
- M1 Task 13 adds the Tauri desktop shell with native stdio RPC and the browser fallback on localhost. Both generated the same 100 mm HO straight in live smoke runs.
- M1 Task 14 adds the Track Workshop UI. The native run checked geometry, an operating override, printer fit, track export, and calibration export. See [the Workshop screenshot](Milestones/M1-workshop.png) and [test results](TEST_RESULTS.md).
- M1 Task 15 passed eight browser scenarios on the real core. Bambu Studio sliced the exported HO straight as one object. See [M1 acceptance](Milestones/M1.md).
- M2 Task 16 corrects convex-bed fit and computes rotated bounds of print primitives. All 152 core tests passed and all 65 installed Bambu profiles resolved. See [test results](TEST_RESULTS.md).
- M2 Task 17 slices straight and circular track from the original sleeper positions and preserves the endpoint frames. Both curve directions reopened as STL and STEP. See [test results](TEST_RESULTS.md).
- M2 Task 18 plans connector-aware cuts and rechecks the finished solids. The 300 mm HO demo and two coupon pieces reopened in both formats. Physical connector fit remains unverified.
- M2 Task 19 packs finished parts across plates and revalidates manual moves. The 300 mm HO demo used two plates and retained its original layout after an overlapping move was refused. All 176 core tests passed.
- M2 Task 20 exposes manufacturing plans, manual placement, track packages, and connector coupons through RPC and the CLI. The installed CLI produced complete verified packages for the 300 mm HO reference and its coupon. All 187 core tests passed.
- M2 software acceptance is complete. The native Workshop planned and exported the 300 mm HO reference and connector coupon. All 189 core, 11 Playwright, four Vitest, and three Rust relay tests passed. [M2 acceptance](Milestones/M2.md)
- M3 Task 22 saves immutable track snapshots in SQLite. Separate installed RPC processes reopened revisions without running the generator, and all 193 core tests passed. [Test results](TEST_RESULTS.md)
- M3 Task 23 adds managed geometry, production revision selection, and a searchable Workshop catalog. The Task 22 database migrated, and the Workshop reopened an earlier production revision. [Test results](TEST_RESULTS.md)
- M3 software acceptance is complete. Repeat orders use saved geometry, refuse unsupported parts, and export verified plates without regenerating the source. Bambu Studio sliced the four-part reference plate with supports disabled. [M3 acceptance](Milestones/M3.md)
- M4 Task 25 discovers the optional SolidCraft reader and exports byte-identical catalog STEP handoffs. SolidCraft 0.47.0 imported and re-exported the unedited HO reference. Both readers agreed on the closed solid's dimensions and volume. [Test results](TEST_RESULTS.md)
- M4 Task 26 receives edited whole-track STEP files as new revisions. The SolidCraft pocket edit retained both end zones, preserved revision 1, and produced a repeat-print STL that sliced with supports disabled. [Test results](TEST_RESULTS.md)
- M4 software acceptance is complete. The installed MCP integration exchanged a native SolidCraft design, reviewed and saved the edited revision, and exported one repeat-print plate. All 219 core tests passed. [M4 acceptance](Milestones/M4.md)
- M5 worksheet intake saves and lists user-reported observations through the CLI and RPC, including partial readings and observed failures. [Calibration commands](../core/README.md#calibration-results)
- M5 Workshop opens saved runs and imports worksheets that can include connector fit and repeat assembly counts. The real-core browser test reopened a synthetic failed fit and zero successes after reload. [Workshop guide](../apps/desktop/README.md#calibration-results)
- M5 calibration can apply an eligible seat observation to matching track and print settings. The synthetic +0.05 mm reference produced a flat STL at 0.025 mm clearance per side. The full track still requires physical validation. [Test results](TEST_RESULTS.md)
- M6 planar transitions and endpoint alignment are available over RPC. The 120 mm HO reference joined a straight to a 457.2 mm radius arc with matching position, tangent and curvature. [Test results](TEST_RESULTS.md)
- M6 whole transitions are printable through the Workshop and CLI. Both handed HO references passed the flat-support checks and sliced with supports disabled. Transition cutting and connectors are pending. [Test results](TEST_RESULTS.md)
- Straight and circular track STL use Manifold. Transition STL, STEP and engraved calibration STL use build123d. SolidCraft 0.47.0 is optional and external. Physical validation is pending.
