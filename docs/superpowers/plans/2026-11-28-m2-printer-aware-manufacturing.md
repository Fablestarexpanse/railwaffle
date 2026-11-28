# M2 printer-aware manufacturing implementation plan

> **For agentic workers:** Use `superpowers:executing-plans` or `superpowers:subagent-driven-development`. Finish each task with its listed check, a real run where specified, and a checkpoint commit.

**Goal.** Turn a valid straight or circular hybrid track design into printable, aligned segments and a repeatable plate layout for a selected printer.

**Architecture.** The Python core owns the bed limits, original path and sleepers, final segment solids, and plate placements. A manufacturing plan references the source design and keeps assembly transforms independent of printing transforms. The existing CLI and desktop consume the same service and preview geometry.

**Tech stack.** Python, current path and CAD primitives, Manifold and build123d, Tauri/React, Vitest, and Playwright. Reuse the existing stack for the first implementation.

**Spec.** [Product specification](../../PRODUCT_SPEC.md), §§13–17, 26, 28, and 33. [Engineering conventions](../../Engineering/CONVENTIONS.md) define coordinates and tolerances. [M1 acceptance](../../Milestones/M1.md) defines the behavior to preserve.

## Global constraints

- Use mm, +X along the start tangent, and +Z up. Positive rotation is counterclockwise viewed from +Z. All parts stay flat on Z = 0 for printing.
- Preserve the original path, gauge, rail-top height, and source sleeper stations. Keep original STL/STEP export available. Segmentation and packing are explicit manufacturing actions.
- Final fit includes the connector geometry, Z limit, bed margin, exclusions, and any user-entered print allowance. Positive fit results must be geometrically safe. Report the limits of a conservative search and offer alternatives when it finds no solution.
- Support automatic and manual cut placement, bounds on segment arc length, protected intervals, preferred cuts, and a choice of fewest joints or plate utilization. Keep turnout and other track types for their own milestone.
- The first connector styles are `none` and `top_slot`. The latter is an open-top base splice made from a flat tongue and matching slot. Start with explicit experimental inputs or measured calibration for the selected setup. Report the calibration status and scope, and carry clearances in mm independent of scale.
- First packing uses padded rotated bounds and deterministic placement on one or more plates. A failed search is actionable, and a heuristic result carries no optimality claim. Export files for an external slicer. RailWaffle remains export-only.
- Use `1e-6 mm` for analytic geometry comparisons and the existing `0.05 mm` reopening tolerance. Software fit and file verification leave physical operation unverified until measured.

## Review focus

| Failure to catch | Owning test |
|---|---|
| A polygon's bounding box is wider than its usable interior. | Task 16 rejects a 160 × 160 mm part on a triangular 180 mm bed. |
| Regenerating each half shifts sleepers at the seam. | Task 17 compares all source stations and seam tangents after joining both curve signs and a straight. |
| A connector fits alone but protrudes past the actual printer limit. | Task 18 proves the added tongue changes fit and causes a shorter cut or an actionable failure. |
| An imported placement exceeds the plate, or clearing a part opens an overlap across two overlapping usable rectangles. | Task 19 validates submitted poses against one plate-wide occupied list. |
| An export silently uses an old source or printer or replaces one file before another fails. | Task 20 validates the submitted plan fingerprint and stages the entire delivery. |

## Baseline from M1

On 2026-11-28, a 300 mm HO straight failed fit on an A1-mini-sized 180 × 180 × 180 mm custom bed with a 5 mm margin. Its source had 46 sleepers and stations at 146.75 and 153.25 mm around the midpoint. Independently generating two 150 mm parts put those stations at 146.50 and 153.50 mm. M2 must preserve the source lattice.

M1 also accepted a 160 × 160 mm square on the bounding box of the triangle `(0,0), (180,0), (0,180)`. The square has 25,600 mm² of area and the bed has 16,200 mm² before the margin. Correct this fit boundary before using it for cuts or packing.

## Task 16. Usable bed and rotated bounds

**Files.** Add `core/src/railwaffle/manufacturing/bed.py` and `core/src/railwaffle/cad/print_bounds.py`. Modify `manufacturing/printers.py` and test in `core/tests/manufacturing/test_bed.py`.

**Interfaces.** `resolve_bed(profile: dict) -> Bed` exposes `outline_mm`, `usable_rects`, `max_z_mm`, and a description of how the usable area was derived. `rotated_bounds(primitives, rotation_deg: float) -> Bounds` exposes XY min/max and Z min/max for the positive primitives. `placement_candidates(primitives, bed: Bed, allowance_mm: float) -> Iterator[Placement]` yields safe single-part poses with `rotation_deg`, `translation_mm`, and the padded `reserved_rect` in bed coordinates. Keep the current `printers.fit` result contract and route its usable-area computation through `resolve_bed`.

- [ ] Add `test_triangle_rejects_outside_bbox`, `test_circle_keeps_conservative_square`, `test_exclusion_and_margin_are_applied`, and `test_rotated_arc_bounds_cover_cardinal_extrema`. For the last case use positive and negative sectors, rotations `0`, `45`, and `90`, and compare min/max against an independently rotated B-rep within `1e-6 mm`.
- [ ] Run `uv run pytest tests/manufacturing/test_bed.py -v` from `core`. Expect the new cases to fail before the interfaces exist.
- [ ] Move the current rectangular and circular usable-area rules into `resolve_bed`. For a convex non-rectangular polygon, validate the outline, then build an inscribed rectangle cover on a 24 × 24 uniform grid over its bounds. Keep a cell only if every corner is at least the margin inside each edge's inward half-plane. Emit maximal rectangles of adjacent accepted cells, then subtract clearance-expanded exclusion bounds. Reject malformed or nonconvex outlines for M2 fit with an actionable message and offer a measured rectangular profile. Never fall back to the bounding box of an unhandled polygon.
- [ ] For box extrema project all corners. For annular sectors include start/end points and the axis-aligned extrema after applying the requested rotation. Preserve the sign of the sweep. Use the M1 angle search and deduplicate angles in a stable order, preferring 0°. Achieve exact extents per tested angle, then pad by the allowance in mm on each XY side. A clearance-expanded box must fit inside one usable rectangle. Compare Z independently. Keep the original M1 rectangular, exclusion, and circular-bed tests green.
- [ ] Run `uv run pytest tests/manufacturing -v`. Demonstrate the former triangular false fit now refuses. Commit `fix(manufacturing): check actual usable bed before declaring fit`.

## Task 17. Split from the source track

**Files.** Add `core/src/railwaffle/manufacturing/segments.py` and `core/tests/manufacturing/test_segments.py`. Reuse `geometry/path.py` and `cad/primitives.py`.

**Interfaces.** `cut_candidates(model: dict, protected: Sequence[Interval]) -> list[float]` returns ordered mid-gap stations. `slice_track(model: dict, stations_mm: Sequence[float]) -> list[Segment]` returns local primitives, an assembly `pose` (`x`, `y`, `heading` at the start), source station range, local sleeper stations, and endpoints. `Segment.id` is derived from the source parameter hash, canonical interval, and connector geometry revision when present. Canonicalize scalar station values to six decimal places for identifiers and use the original full-precision floats for geometry.

- [ ] Add `test_reassembles_without_moving_sleepers` for the 300 mm HO straight and 180° curves in both directions. Require identical transformed sleeper centres and headings, matching outward endpoint tangents with opposite signs at each seam, and identical gauge and rail-top height. Include `test_cut_inside_sleeper_or_protected_zone_is_refused`. Verify the source model is unchanged after both successful and refused plans.
- [ ] Run `uv run pytest tests/manufacturing/test_segments.py -v`. Expect missing interfaces.
- [ ] Compute safe gaps from adjacent sleeper centres and the existing curve end allowance. Check manual stations against the same gap intervals plus closed protected intervals. Convert existing sleeper and shoulder boxes into each segment's local frame with the inverse start pose. Reconstruct only the base for the corresponding length or signed circular sweep. Keep the original section end frames and match interior joint frames with the source path's pose at the cut. Each segment must contain at least one whole sleeper.
- [ ] Run the segment and geometry tests. Export a selected positive and negative curve slice with the existing exporters and reopen them with the expected local bounds. Commit `feat(manufacturing): preserve source sleeper stations across safe cuts`.

## Task 18. Connector-aware segmentation

**Files.** Add `core/src/railwaffle/manufacturing/connectors.py`, `core/src/railwaffle/manufacturing/segmentation.py`, and `core/tests/manufacturing/test_segmentation.py`. Reuse the calibration and solid exporters. Record the connector geometry decision and calibration evidence as part of the checkpoint.

**Interfaces.** `plan_segmentation(model: dict, bed: Bed, options: SegmentationOptions) -> SegmentationResult`. The result contains ordered candidate paths or a refusal with a code and findings. Options include `mode` (`auto` or `manual`), `cut_stations_mm`, `protected_intervals_mm`, `preferred_stations_mm`, optional `min_segment_mm` and `max_segment_mm`, `allowance_mm`, `connector`, and `priority` (`fewest_joints` or `plate_utilization`). Omitted min/max apply only geometric constraints. `ConnectorSpec` includes `style`, `tongue_width_mm`, `tongue_length_mm`, `height_mm`, `clearance_mm`, and `provenance` with `user_experimental` or measured printer, nozzle, material and measurement reference. `apply_connectors(segment, spec, joins) -> SegmentGeometry` returns positives, subtractive slots, connector metadata, and expected bounds. `build_connector_coupon(spec)` produces a matching tongue and slot as separate test pieces using the same dimensions and verification path.

- [ ] Add `test_oversize_straight_minimum_two_segments` on the 180 mm bed with a 5 mm margin and 300 mm HO source. Assert two parts when no connector is selected and one part for a 120 mm source. Add `test_connector_extension_changes_fit`, `test_connected_parts_reopen_and_assemble_with_clearance`, `test_manual_station_violates_protected_interval`, and `test_no_solution_reports_alternatives` for invalid length ranges, a height-only failure, and protected intervals that eliminate all cuts. Test that changing the connector clearance changes geometry identity, while an equal rerun preserves IDs.
- [ ] Run `uv run pytest tests/manufacturing/test_segmentation.py -v`. Expect the new interfaces to fail.
- [ ] At each internal seam attach the tongue at the upstream B end and subtract its slot from the downstream A end. The tongue lies on Z = 0. The slot opens at the top and joint face and has one clearance per side and at its far end. Test that slot removal clears no sleepers, creates no detached base, and leaves a flat printable contact surface. Use the same transform for positives, cutters, and connector metadata. An experimental source is visibly unverified. Reject incomplete, nonfinite, or incompatible dimensions and calibration metadata. Check that a measured record matches the selected printer, nozzle and material before applying it. Preserve seam position, tangent, curvature, elevation, cant, rail-top height, gauge, rail profile, fit clearance, assembly order, and the two mating endpoint IDs. Record electrical continuity as unspecified.
- [ ] Evaluate interval edges using the geometry with its endpoint connectors applied. For search, use positive extents as a conservative bound around subtractive cuts. Before returning success, build each selected connected solid and rerun fit using its measured rotated bounds. If the final solid is invalid or fails, exclude that candidate and continue the search. Check printer size and Z, including a one-piece candidate before evaluating split candidates.
- [ ] Use an ordered DAG of start, candidate cuts, and end. For `fewest_joints` minimize segment count, then summed distance to the closest preferred cut for interior cuts if supplied, then ordered candidate indices. Preserve at most 16 best complete paths for Task 19's packing comparison. Stop with a distinct `search_limit` result if the source exceeds 256 candidate stations or a request reaches 32,768 interval checks. Explain how to narrow the search. Return actionable findings with an explicit reason and alternatives for infeasible paths. Manual mode evaluates exactly the requested cuts and reports refusals per cut or part.
- [ ] Run the new tests and make a 300 mm HO demo using explicit experimental connector dimensions. Reopen all parts and the coupon; check seam fit and assembly transforms against the reference geometry. Commit `feat(manufacturing): refuse cuts whose connected parts cannot fit`.

## Task 19. Deterministic multiple-plate placement

**Files.** Add `core/src/railwaffle/manufacturing/packing.py` and `core/tests/manufacturing/test_packing.py`.

**Interfaces.** `pack_segments(segments: Sequence[SegmentGeometry], bed: Bed, allowance_mm: float) -> list[Plate]`. Each placement has `part_id`, `plate_index`, `rotation_deg`, `translation_mm`, and a padded `reserved_rect` in bed coordinates. `validate_placements(segments, bed, allowance_mm, placements) -> list[Finding]` accepts manual overrides and recomputes bounds from each part and transform. `choose_plan(candidates, bed, options) -> ManufacturingPlan` scores valid segmentation paths after packing.

- [ ] Add `test_two_parts_move_to_second_plate_when_required`, `test_no_overlap_across_usable_rectangles`, and `test_manual_rotation_and_translation_rechecked`. Include excluded and circular beds, unknown or duplicate IDs, nonfinite transforms, a reserved rectangle touching another at its boundary, and placements failing the Z limit. Require stable output under repeated runs and permuted input order.
- [ ] Run `uv run pytest tests/manufacturing/test_packing.py -v`. Expect missing interfaces.
- [ ] Order parts by descending padded bounds area at their best permitted orientation, then by stable part ID. Try orientations in Task 16 order. Candidate lower-left positions are usable-rectangle minima plus right and top edges of previously placed parts on the plate. Choose the first feasible position in plate, then Y, then X order, with orientation order as the final tie-break. Open another plate only after the existing placements fail. Use one occupied list per plate so parts in overlapping usable rectangles never overlap. Numerical edge contact is permitted between padded rectangles.
- [ ] Validate manual poses with the same bed limits, rectangle containment, clearances, and plate-wide overlap tests. Preserve the last valid placement when an edit is refused. Score automatic `plate_utilization` candidates by plate count, then greatest minimum used area fraction across plates (reserved area divided by the total covered usable area), then joint count, then the Task 18 tie-break. Keep `fewest_joints` independent of the packing score. Report heuristic placement and any search limit encountered.
- [ ] Run the new tests. Record a deterministic two-plate example and an overlap refusal. Commit `feat(manufacturing): validate every placement across the whole plate`.

## Task 20. Shared service and verified manufacturing delivery

**Files.** Add `core/src/railwaffle/manufacturing/delivery.py` and `core/tests/unit/test_manufacturing_rpc.py`. Modify `core/src/railwaffle/service.py`, `rpc.py`, and `cli.py` for the public entry points.

**Interfaces.** `manufacturing.plan(params, printer, options)` returns `{schema, plan_id, source_hash, printer, bed, options, parts, joints, plates, findings}` with `schema: "railwaffle.manufacturing/1"`. `parts` contain model local bounds and final printable preview mesh data, supplying existing primitive preview data when only positive geometry is used. `manufacturing.place({params, printer, options, plan_id, placements})` returns the checked plan with a new fingerprint or structured invalid-placement findings. `manufacturing.export({params, printer, options, plan_id, placements?, formats, out_dir})` recomputes and checks the plan before writing. `manufacturing.connector_coupon({connector, printer, out_dir})` exports Task 18's coupon using the same rules. Add `rw manufacture plan|place|export|coupon --request <json>` with the existing CLI/RPC envelope and errors.

- [ ] Add `test_plan_roundtrip_through_rpc`, `test_plan_fingerprint_rejects_changed_inputs`, `test_manual_placement_rechecked_on_export`, `test_outside_project_forbidden`, and `test_failed_part_leaves_no_partial_delivery`. For the last test inject failure in a later format and compare the existing successful package file hashes before and after. Assert that invalid geometry and malformed or duplicate formats cannot create a package. Assert a request cannot override core-authored solids, part IDs, or the bed.
- [ ] Run `uv run pytest tests/unit/test_manufacturing_rpc.py -v`. Expect unknown methods before registration.
- [ ] Build the fingerprint from canonical source hash, geometry and manufacturing algorithm revision, normalized effective printer limits, options, part IDs, and placements. Reuse `track_generate`, `printer_get`, `safe_out_dir`, and the verified exporters. For subtractive solids, use the same finished B-rep for both formats. Reopen and verify every part including connector bounds before publishing. Stage the complete bundle beside its final destination and rename it as one directory under `out_dir`. If that exact package already exists, reuse it only after validating its manifest and file hashes. Report a conflicting or corrupt package without replacing it.
- [ ] Write one file per part and selected format plus `manufacturing.json` and `ASSEMBLY.md`. The manifest includes content hashes, local part poses, plate transforms, calibration provenance, size and fit evidence. Assembly instructions list the stable part and mating seam IDs, assembly order and orientation, and the external slicer handoff. Preserve independent source and manufacturing exports. The manifest carries repeatable placements for transfer to a slicer. Native slicer projects and print-job execution stay outside this milestone.
- [ ] Run both the new suite and `uv run pytest -q`. Run the installed CLI on the 300 mm reference and verify the package, manifests, and refusal paths. Commit `feat(manufacturing): refuse stale or partially verified manufacturing exports`.

## Task 21. Workshop bed view and planning controls

**Files.** Add `apps/desktop/src/ManufacturingPanel.tsx`, `PlatePreview.tsx`, and `apps/desktop/e2e/manufacturing.spec.ts`. Modify `App.tsx`, `App.css`, `PrinterPicker.tsx`, `ExportPanel.tsx`, and `types.ts` as needed. Add `docs/Milestones/M2.md` for the next close-out.

**Interfaces.** Reuse Task 20's RPC shapes and `rpc<T>()`. Present `Manufacturing plan`, `Automatic`, `Manual`, `Preferred cuts (mm)`, `Protected intervals (mm)`, `Minimum length (mm)`, `Maximum length (mm)`, `Connector style`, `Optimization priority`, `Print allowance (mm)`, `Recalculate`, `Plate`, `Part`, `Rotation (°)`, `X (mm)`, `Y (mm)`, and `Export plan…`. Values are editable controls and server-fed geometry.

- [ ] Add browser cases for a 300 mm HO straight on an A1 mini, automatic and manual split, protected cut refusal, connector calibration source display, accepted and refused plate edits, and verified export. Compare the manifest's stable part IDs with the UI list. Assert ordinary M1 track export stays available when geometry itself is valid. Verify the bed drawing shows the nominal outline, usable rectangles, and exclusions reported by the core.
- [ ] Run `npx playwright test e2e/manufacturing.spec.ts` from `apps/desktop`. Expect the planning controls to be unavailable before wiring.
- [ ] Draw the nominal and usable region, exclusions, footprints, and current plate from RPC output. Keep assembly order visible. Editing a profile copies it into a user-controlled profile. Provide coupon export and clear measurement or experimental status. Manual repositioning and rotation go through `manufacturing.place`. Keep the last valid configuration in view while presenting any refusal. Disable plan export during recalculation, while changes are stale, and when the core reports non-exportable geometry or placement.
- [ ] Run the TypeScript build, Vitest, all Playwright tests, and locked Rust relay tests. Open the native app. Show one oversize source, the resulting segments on a bed, an overlap refusal, a calibration coupon, and one complete verified export. Record measured time and known conservative limits in `docs/Milestones/M2.md`. Commit `feat(workshop): display and verify printer-aware manufacturing plans`.

## M2 close-out gate

M2 software acceptance requires the Task 16–21 tests and demonstrations. Track any unresolved physical tests separately with the kit and measurement owner. Leave the next checkpoint and supported limits in `docs/CURRENT_STATUS.md`.
