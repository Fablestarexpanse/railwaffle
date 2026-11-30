# Development roadmap

The [Milestone 1 acceptance record](Milestones/M1.md) covers the first Track Workshop. The [M2 implementation plan](superpowers/plans/2026-11-28-m2-printer-aware-manufacturing.md) starts with usable-bed geometry. Detailed requirements are in [the product specification](PRODUCT_SPEC.md).

| Milestone | Scope | Completion check |
|---|---|---|
| M2 · Printer-aware manufacturing | Bed visualization, connectors, automatic segmentation, and basic plate packing | Segments preserve alignment and fit their assigned bed with the connectors included. Unsolvable parts give an actionable reason. |
| M3 · Asset catalog and repeat printing | SQLite catalog, managed files, versions, quantities, and batch export | A saved revision can be reopened and exported for repeat printing. Earlier revisions remain available. |
| M4 · SolidCraft round-trip and MCP | CAD adapter, import and export, revision comparison, MCP server and client | A part modified in SolidCraft can return as a new catalog revision with a validation report. |
| M5 · Physical testing intake | Collect printer, material, rail-retention, gauge, and repeatability results | Owner measurements can be recorded and applied to later designs. The [current HO calibration kit](TEST_RESULTS.md) is waiting on printed measurements. |
| M6 · Advanced trackwork | Transition curves, endpoint solving, elevations, and turnouts | Generated parts preserve valid geometry and show the provenance and physical verification of the design. |
| M7 · Commercial compatibility and inventory | Measured commercial track profiles, adapters, and inventory-aware orders | Save and reopen a measured profile with source and uncertainty, inspect an adapter, and calculate missing quantities. |

M8 and M9 remain in the product specification. Open hardware checks are tracked in the [physical test list](PHYSICAL_TESTS.md). The [Kanban](KANBAN.md) tracks deferred UI and workflow work.
