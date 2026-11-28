# RailWaffle

*Design the track you need, rather than designing your railroad around the track you can buy.*

RailWaffle is a local-first, procedural model-railroad track engineering and 3D-print manufacturing application. You describe the scale, gauge and geometry you want; it generates the track components from engineering data, checks them, and exports printable geometry. No LLM or cloud service is needed for generation, validation, CAD creation or manufacturing.

RailWaffle exports STL/STEP for your slicer of choice; RailWaffle does not slice or control printers.

## Status

Milestone 0 (foundation and feasibility) is complete: see [docs/Milestones/M0.md](docs/Milestones/M0.md). Milestone 1 (First functional Track Workshop) is in progress. Nothing in this repository has been physically validated yet: no printed part has been measured against a real wheel, gauge or printer. The app is not runnable yet. Anything the software produces is unverified until measured.

## Planned architecture

A Python core (`railwaffle`) holds every engineering rule, geometry calculation, generator, validator and exporter. Geometry uses build123d (OpenCASCADE) for B-rep and STEP, and Manifold for print meshes. A Tauri 2 + React desktop app renders what the core returns and computes no engineering values itself. The same core is driven from the command line as `rw`.

## Documentation

- [Current status](docs/CURRENT_STATUS.md)
- [Kanban](docs/KANBAN.md)
- [Product specification](docs/PRODUCT_SPEC.md)
- [Implementation plan, M0 + M1](docs/superpowers/plans/2026-11-28-m0-m1-track-workshop.md)
- [Wiki home](wiki/Home.md)

## Engineering data honesty

Every engineering value carries its source: organisation, document, revision, locator, original units and a confidence level. Values with no verified source are labelled as unverified (for example `experimental_user_default`) wherever they appear. RailWaffle does not invent missing dimensions.

## Licence

MIT. See [LICENSE](LICENSE).
