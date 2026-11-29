# RailWaffle

*Design the track you need, rather than designing your railroad around the track you can buy.*

RailWaffle is a local-first, procedural model-railroad track engineering and 3D-print manufacturing application. You describe the scale, gauge and geometry you want; it generates the track components from engineering data, checks them, and exports printable geometry. No LLM or cloud service is needed for generation, validation, CAD creation or manufacturing.

RailWaffle exports STL/STEP for your slicer of choice; RailWaffle does not slice or control printers.

## Status

Milestones 0 through 4 are complete. The desktop Workshop generates and verifies track, plans cuts and print plates, exports repeat orders, and receives edited STEP as new catalog revisions. The optional SolidCraft integration supports local MCP file transfer. Physical measurements are pending. [Track Workshop](apps/desktop/README.md) · [Manufacturing acceptance](docs/Milestones/M2.md) · [Catalog and repeat-print acceptance](docs/Milestones/M3.md) · [SolidCraft and MCP acceptance](docs/Milestones/M4.md) · [Development roadmap](docs/DEVELOPMENT_ROADMAP.md)

## Planned architecture

A Python core (`railwaffle`) holds every engineering rule, geometry calculation, generator, validator and exporter. Geometry uses build123d (OpenCASCADE) for B-rep and STEP, and Manifold for print meshes. A Tauri 2 + React desktop app renders what the core returns and computes no engineering values itself. The same core is driven from the command line as `rw`.

## Documentation

- [Download, start, and upgrade on Windows](docs/INSTALL_WINDOWS.md)
- [Current status](docs/CURRENT_STATUS.md)
- [Kanban](docs/KANBAN.md)
- [Product specification](docs/PRODUCT_SPEC.md)
- [Implementation plan, M0 + M1](docs/superpowers/plans/2026-11-28-m0-m1-track-workshop.md)
- [Wiki home](wiki/Home.md)

## Engineering data honesty

Every engineering value carries its source: organisation, document, revision, locator, original units and a confidence level. Values with no verified source are labelled as unverified (for example `experimental_user_default`) wherever they appear. RailWaffle does not invent missing dimensions.

## Licence

MIT. See [LICENSE](LICENSE).
