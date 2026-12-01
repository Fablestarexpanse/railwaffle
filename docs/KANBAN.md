# Kanban
Statuses: Research | Backlog | Ready | In progress | Blocked | Review | Testing | Complete

| Card | Status | Acceptance |
|---|---|---|
| M0-T1 Repo + docs | Complete | Files exist, research hash recorded |
| M0-T2 Data registry | Complete | Schemas validate all datasets; audit tests pass |
| M0-T3 Compatibility rules | Complete | Report matrix re-derived per rule |
| M0-T4 Geometry stack experiment | Complete | EXP-001 written with measured numbers |
| M0-T5 SolidCraft probe | Complete | CAD_Integration/SolidCraft-0.47.md from real output |
| M1-T6..T10 | Complete | Path, generation, validation, CAD export, and printer fit |
| M1-T10b Printer database | Complete | 23 sourced entries, user profile round-trip, circular-bed fit |
| M1-T11 Service and RPC | Complete | Installed CLI, JSON lines, loopback HTTP, and output directory enforcement |
| M1-T12 Hybrid calibration kit | Complete | CLI produced three parts, verified both formats, and checked the lettering in sliced toolpaths |
| M1-T13 Desktop shell and RPC relay | Complete | Real Python version and HO geometry through native and browser RPC |
| M1-T14 Track Workshop | Complete | Native preview, editing, findings, printer fit, and verified track and calibration exports |
| M1-T15 End-to-end acceptance | Complete | Eight browser scenarios passed against the real core and the first usability baseline was recorded |
| M2 Printer-aware manufacturing | Complete | Tasks 16–21 and native Workshop acceptance for the A1 mini reference |
| M2-T16 Usable bed and rotated bounds | Complete | Triangular false fit refused, bounds compared with CAD, installed profiles checked |
| M2-T17 Split from source track | Complete | Sleeper positions and endpoint frames preserved for straight and both curve directions |
| M2-T18 Connector-aware segmentation | Complete | Auto and manual cuts use connector-equipped solids and reject parts that exceed bed limits |
| M2-T19 Multiple-plate placement | Complete | Deterministic placements, overlap checks, and manual pose validation |
| M2-T20 Service and verified delivery | Complete | RPC and CLI rebuild plans before export, verify both formats, reject stale or overlapping poses, and preserve existing packages |
| M2-T21 Workshop bed view and planning controls | Complete | Plan and edit plate layouts in the Workshop, retain the last accepted layout on refusal, and export verified track and coupon packages |
| M3 Asset catalog and repeat printing | Complete | Restore the catalog, reopen a prior revision, and export a mixed print order without regeneration |
| M3-T22 Save and reopen track revisions | Complete | Separate RPC processes reopened both saved revisions and concurrent saves kept their own revision numbers |
| M3-T23 Managed geometry and Workshop catalog | Complete | Verify managed files, select a production revision, and reopen saved designs from the Workshop |
| M3-T24 Repeat-print orders and batch export | Complete | Refuse unsupported or stale layouts, export verified plates, and slice the reference with supports disabled |
| M4 SolidCraft round-trip and MCP | Complete | Returned an edited design as a new catalog revision with a validation report and exported its repeat plate |
| M4-T25 SolidCraft discovery and STEP handoff | Complete | Detect the optional reader, hand off unchanged catalog bytes, and verify a headless round trip |
| M4-T26 Receive edited STEP | Complete | Append an externally edited whole-track revision, preserve its source, and refuse changed or unsupported geometry for production |
| M4-T27 MCP integration and acceptance | Complete | Negotiated SolidCraft MCP, transferred a native design and prepared a flat-printable repeat order from the reviewed return |
| M2 Async job queue | Backlog | Progress and cancellation for long exports without making previews wait (spec §26 and §28) |
| Project files and undo/redo | Backlog | Save editable project inputs and reverse edits |
| Additional viewport tools | Backlog | Section, exploded, and wireframe views plus a measurement tool |
| Print-footprint overlay | Backlog | Show the usable bed, margins, and exclusions |
| Presets and favourites | Backlog | Save and find commonly reused inputs |
| Home workspace | Backlog | Open and resume projects |
| Diagnostics panel | Backlog | Inspect core, toolchain, and integration status |
| Light theme | Backlog | Provide an accessible light appearance |
| M5 Calibration worksheet intake | Complete | Save and reopen project-local kit observations through the CLI and RPC |
| M5 Workshop results and fit observations | Complete | View recorded kit results and capture connector fit and repeatability |
| M5 Apply calibration to later designs | Complete | Select a successful seat result for a matching print setup and retain its reference with the design |
| M5 Hardware check for kit `86a303f5c9d7` | Blocked | Printer repair. [Physical test list](PHYSICAL_TESTS.md) |
| M6 Planar transitions and endpoint alignment | Complete | A transition joins compatible straight and arc endpoints with continuous curvature |
| M6 Flat transition solid and export | Complete | Left and right whole parts passed STL and STEP checks and sliced with supports disabled |
| M6 Printable S-curve | Software complete | Workshop preset snapped between opposite circular bends and exported as one flat part. A1 mini slice passed with supports disabled |
| M6 Constant cant on circular track | Software complete | Reopened and measured banked rail seats on a flat base. Layout refuses unmatched banks. Physical fit is pending |
| M6 Cant easements | Software complete | Signed end cross-levels ease between level and banked track. Both HO joints matched in CAD and the part sliced flat |
| M6 Experimental turnout base | Prototype verified | Mirrored turnout guide and flat STL and STEP export. N-scale No. 6 sliced without supports. Operational hardware remains pending |
| M6 Frog flangeway coupons | Prototype verified | HO and N No. 6 coupons reopen at the selected F1 width and depth and slice flat. Guard rails and physical validation are pending |
| M6 Guard rails and guard flares | Prototype verified | Both routes meet check gauge, span and F2 limits in reopened CAD |
| M6 Integrated turnout | Software prototype verified | Printed frog, flared wings and guards with a matching handlaying guide. Physical switch and wheel testing is pending |
| M7 Measured commercial track profiles | Software complete | Save and reopen user measurements with source and uncertainty in the project catalog |
| M7 Measured straight adapter | Software prototype verified | Compatible saved ends drive flat STL and STEP. Physical rail and joiner fit are pending |
| M7 Inventory-aware orders | Software complete | Save stock per exact STL package and export repeat-print plates for shortages |
| M8 Save Layout Designer work | Software complete | Save and reopen named editable layouts with their joints, elevations, grade locks and easements |
| M8 Image-to-Layout phase 1 | Software complete | Save proportionally placed PNG, JPG, TIFF, SVG and PDF references in Layout. [Image-to-Layout phases](IMAGE_TO_LAYOUT.md) |
| M8 Image-to-Layout phase 2 calibration | Software complete | Set uniform scale from two points and a known distance in millimetres or inches |
| M8 Image-to-Layout phase 2 tracing | Next | Add workspace boundaries and manually trace track with endpoint snapping |
| M8 Image-to-Layout phases 3–6 | Prioritized | Add detection, junction review, the editable track graph and workspace fitting |
| M8 Insert catalog track into layouts | Planned | Select a saved catalog revision and snap it into the layout with procedural track |
| M6 Workshop layout and elevation | Complete | Snap planar track pieces and distribute target rise with editable per-piece grades |
| Wooden tie jig export | Software complete | Open-top tray uses stock dimensions entered in the Workshop and places ties at the generated stations and angles |
| M6 Transition cuts and connectors | Complete | Preserve sleepers and matching end frames, verify the assembled CAD joint and slice the finished parts flat |
| M6 Printable grade supports for straights | Software complete | Flat-bottom risers seat the straight at its target end elevations in CAD. Physical fit is pending |
| M6 Printable grade supports for circular curves | Software complete | Curved risers seat the tilted curve at its target end elevations in CAD. The export reports grade and rail cross-level. Physical fit is pending |
| M6 Vertical easement planning | Complete | Plan editable crest and sag profiles with continuous grades and fixed route endpoint heights |
| M6 Spatial joint alignment | Complete | Solve compatible graded rail frames and flag slope mismatches in the elevation planner |
| M6 Printable vertical transition | Software complete | Export a flat-bottom easement with curved metal rail seats. Physical rail fit is pending |
| Fully printed straight rail mode | Complete | Whole HO reference passed flat checks and sliced with supports disabled |
| Fully printed rail wheel fit and wear | Blocked | Requires physical parts and tests with the intended rolling stock |
| Optional sleeper details | Complete | Toggle tie plates, select fastener style, and resize detail to suit the printer |
| Whole-track fastening | Complete | Optional base-only bores plus an alignment tongue and open socket on whole straights |
| Visual sizing and tie style | Complete | Drag the end of a default preview, select timber or concrete, and reproduce irregular spacing and skew |
| RT-001..RT-009 | Research | See Engineering/RESEARCH_TASKS.md |
