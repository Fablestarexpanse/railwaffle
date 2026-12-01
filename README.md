# RailWaffle

*Design the track you need, rather than designing your railroad around the track you can buy.*

RailWaffle is a local-first, procedural model-railroad track engineering and 3D-print manufacturing application. You describe the scale, gauge and geometry you want; it generates the track components from engineering data, checks them, and exports printable geometry. No LLM or cloud service is needed for generation, validation, CAD creation or manufacturing.

RailWaffle exports STL/STEP for your slicer of choice; RailWaffle does not slice or control printers.

## Easy install on Windows 11

1. **One-time setup.** Install Node.js LTS, `uv`, and the Tauri Windows prerequisites (Rust, MSVC C++ Build Tools, and WebView2 if missing). [Step-by-step prerequisite guide](docs/INSTALL_WINDOWS.md#install-the-prerequisites-once)
2. **Download and extract.** Open the RailWaffle repository, choose **Code → Download ZIP**, and extract the whole ZIP to a folder you own, such as Downloads. [RailWaffle on GitHub](https://github.com/Fablestarexpanse/railwaffle)
3. **Launch.** Open the extracted folder and double-click **`startup.bat`**. The first run needs internet access and can take several minutes while it downloads dependencies and builds the Workshop. Keep the console open while you use the app.

**To update**, close RailWaffle. If you installed from ZIP, download and extract the new ZIP to a fresh folder, then run `startup.bat` again. If you installed with Git, double-click `upgrade.bat`, then run `startup.bat`. [Git install and upgrade instructions](docs/INSTALL_WINDOWS.md#get-railwaffle)

![RailWaffle Workshop showing a fully printed straight with dovetail ends and paired mounting holes](docs/Workshop.png)

## Status

The Workshop generates straights, circular curves, and transition curves, including an S-curve preset. Banked curves and the transitions into them print with a flat underside. Use **Manufacturing plan** to split an oversized level transition into parts that fit the printer bed. Drag the free endpoint to resize the default preview or use the dimension fields. Track options include integral rails on whole straights, timber and concrete tie presets, seeded irregular sleepers, optional details, paired mounting holes, and drop-in dovetail joiners. You can also export a wooden tie jig sized to your measured stock. [Track Workshop guide](apps/desktop/README.md)

Milestones 0 through 4 are complete. Calibration capture and application are available, with physical measurements still pending. The Workshop snaps pieces into named layouts that you can save and reopen with their elevation settings. It exports flat-bottom vertical transitions and risers for straights and circular curves. [Layout and elevation guide](apps/desktop/README.md#layout-and-elevation) · [Current status](docs/CURRENT_STATUS.md)

Drop a track diagram into **Layout** to use it as a scalable reference background. RailWaffle saves the original file, placement and selected page with the project. [Layout reference guide](apps/desktop/README.md#layout-reference-images)

The experimental turnout tool exports a flat handlaying base or an integrated base with the frog, wings and guards printed in place. Both exports include a full-size gauge-line guide. [Turnout guide](apps/desktop/README.md#experimental-turnout-base)

The asset catalog can count complete sets you already have and export only the missing pieces in a repeat-print order. [Catalog guide](apps/desktop/README.md#asset-catalog)

## Architecture

The Python core owns generation, validation, manufacturing plans, and exports. The Tauri and React Workshop uses the same core as the `rw` CLI. build123d and OpenCASCADE provide STEP and detailed solids. Manifold supplies hybrid straight and circular print meshes. The optional SolidCraft adapter verifies STEP and supports local MCP exchange. [SolidCraft and MCP acceptance](docs/Milestones/M4.md)

## Documentation

- [Download, start, and upgrade on Windows](docs/INSTALL_WINDOWS.md)
- [Current status](docs/CURRENT_STATUS.md)
- [Pending physical print and running tests](docs/PHYSICAL_TESTS.md)
- [Kanban](docs/KANBAN.md)
- [Product specification](docs/PRODUCT_SPEC.md)
- [Implementation plan, M0 + M1](docs/superpowers/plans/2026-11-28-m0-m1-track-workshop.md)
- [Wiki home](wiki/Home.md)

## Engineering data honesty

Every engineering value carries its source: organisation, document, revision, locator, original units and a confidence level. Values with no verified source are labelled as unverified (for example `experimental_user_default`) wherever they appear. RailWaffle does not invent missing dimensions.

## Licence

MIT. See [LICENSE](LICENSE).
