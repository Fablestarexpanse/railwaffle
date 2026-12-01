# Image-to-Layout Importer

Build the importer into the RailWaffle Layout Designer. An authorized diagram, scan, sketch or overhead photo should lead to the same editable track objects used by manually designed layouts. Preserve the reference and calibration so a user can see how the reconstruction was made and revise it later.

## First six phases

| Phase | Deliverable | Acceptance check |
|---|---|---|
| 1. Reference background | Load PNG, JPG, TIFF, SVG and PDF from the Workshop. Choose a page or frame when applicable. Save the reference with the layout. Provide Original, Overlay and Converted views and adjustable opacity. | Reopen a saved layout with an identical reference and overlay. Verify files and pages across the supported formats and explain unreadable or unsupported inputs. |
| 2. Calibration and tracing | Pick points on the image and enter a known distance in inches or millimetres. Support scale, gauge, workspace dimensions, benchwork outline and track system. Add manual tracing with snapping to existing endpoints. Keep perspective adjustment explicit for overhead photos. | Trace a measured straight and curve, reopen the result and compare the saved dimensions and snaps against the source calibration. Report conflicting measurements. |
| 3. Straight and curve detection | Use computer vision to propose centerline evidence, then fit straights, circular arcs and candidate transitions numerically. Show detected features and confidence or residual evidence. | Measure centerline and radius errors on annotated references. Uncertain detections stay available for review and manual correction. |
| 4. Turnouts, crossings and junctions | Recognize these features as candidates and show the evidence. Let the user distinguish a turnout, an at-grade crossing, a grade-separated crossing and a drawing overlap. | Compare classified features and connections against annotated plans. A crossing or ambiguous switch cannot become a connected junction without sufficient evidence or confirmation. |
| 5. Editable track graph | Turn reviewed candidates into RailWaffle track and joint objects. Preserve source references in the graph and allow corrections to geometry and connectivity. | Reopen a graph containing branches and a loop, edit it in the Designer, and verify that the same connectivity reaches the layout and manufacturing checks. |
| 6. Workspace-aware fitting | Add reconstruction modes, rectangular and L- or U-shaped benches, custom and perimeter outlines, and modular boundaries. Run dimensional, gauge, curve, spacing, edge and applicable grade checks against the proposed layout. | Verify both valid and infeasible plans. Report the geometry constraint and where it fails, and label any suggested adjustments for review. |

The current Workshop stores a single connected route assembled from pieces with two endpoints. That is enough for an overlay and initial manual tracing. Allow a reference-only layout to be saved before the first track piece is traced. Turnouts, loops, junctions and future decks require a graph with independent pieces, ports and explicit connections. Version those changes so earlier saved routes can still open.

## Fitting modes

| Mode | Behavior |
|---|---|
| Exact reconstruction | Use documented dimensions and report any measurements that conflict. |
| Fit to workspace | Search for an arrangement with valid track geometry inside the usable benchwork. |
| Preserve proportions | Apply uniform scale and check the resulting geometry against the selected track rules. |
| Adaptive reconstruction | Let straight lengths, curves or siding positions move while preserving the user's specified connections and operating requirements. |
| Reference only | Use the calibrated image as a tracing background without conversion. |
| Change gauge | Reconstruct with the target gauge, rail profile and applicable geometry constraints. |

Calibrate image coordinates to physical space before attempting to fit track. Resizing an image to a table does not establish valid track dimensions. Track geometry comes from calibration, measurements, numerical fits and the existing RailWaffle generator. An optional vision model may interpret labels, symbols or unclear drawings. The review screen should show the original, the candidate and any unresolved evidence. A basic return-loop diameter check is an early indicator. Track spacing, edge clearance and connectivity need separate checks.

## Integration and verification

- Reuse the current track generator, endpoint solver, scale profiles, catalog, CAD handoff and manufacturing checks. Keep the imported and manually drawn track in the same layout model.
- Store the original reference and its provenance with the project. Keep the reference calibration and evidence separate from editable track geometry so a correction does not rewrite the source.
- Use authorized collected references for development, with source, permission, dimensions, known scale and any uncertainties recorded. Keep a separate manually verified holdout set. Record dimensional and curve residuals, endpoint and junction accuracy, and invalid or missed connections. Check fitted workspace bounds and report confidence on unclear examples. Set acceptance tolerances from the quality of each source and the applicable track constraints.
- Follow the first six phases with automatic component matching, multi-deck and dual-gauge recognition, manufacturing and export validation, and continuous regression runs against the authorized image library. Add synthetic and manually verified regression cases from the first phase so that the early implementations can be checked as well.
