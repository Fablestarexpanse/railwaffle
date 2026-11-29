# RailWaffle desktop

From this directory, run `npm ci` and `npm run tauri dev` with Rust, Node.js, and `uv` on `PATH`. The native app starts the Python core on the first RPC call. Set `RW_CORE_DIR` to point to another checkout of `core`.

For browser development, run `uv run rw rpc --http 8765` from `core`. Run `npm run dev` here and open `http://localhost:1420` so the browser has the origin allowed by the core.

Run the frontend build with `npm run build` and the relay tests with `cargo test --manifest-path src-tauri/Cargo.toml`.

## Fully printed straight track

Choose **Straight track**, then select **Fully printed (straight track)** under **Manufacturing mode**. Export STL or STEP, or plan the complete part on a printer bed with connectors set to **None**. The rails use a solid rectangular section over the flat base. The rail dimensions reference supplies the rail's height and top width. Gauge is the gap between the inner faces at the rail tops.

This mode is experimental for display and unpowered rolling stock. Ordinary print material cannot conduct track power. Check wheel fit and wear on a short part before building a layout. The Workshop returns to hybrid metal rails when you switch to a curved generator.

## Printed details

Under **Printed details**, toggle **Tie plates** independently and set **Fasteners** to **None**, **Square spike heads**, or **Rectangular clip blocks**. These simplified details sit on the sleeper outside each rail or rail seat. They leave the gauge and metal-rail contact surfaces unchanged.

Leave **Detail size (mm)** empty to size the features from the sleeper width, or enter a size that fits your design and printer. The selected FDM nozzle triggers a warning for features narrower than its nominal diameter. A clear width check still leaves layer-height and slicer behavior to verify. Switch both detail controls off for the plain part.

## Transition track

Choose **Transition curve** and enter its length and signed start and end curvatures in 1/mm. Zero is straight, positive bends left, and negative bends right. For a 457.2 mm radius use approximately 0.0021872266. Export the whole part as STL and STEP or plan it on the selected printer bed with connectors set to **None**. Keep its flat orientation when slicing. The visible rails represent the separate metal rails that fit the printed seats. [Transition RPC and CLI](../../core/README.md#planar-transition-rpc)

## Calibration results

Under **Test prints**, export a calibration kit and follow its `PRINT_AND_TEST.md`. Open **Calibration results…** to import the filled worksheet and its original `kit.json`. Look up the kit ID to see previous submissions and expand a run for its print setup, measurements, and optional connector observations. [Worksheet fields](../../core/README.md#calibration-results)

To apply a seat result, select the named printer profile used for the measurement. Open the saved run, enter the material for this design, and choose **Use … mm gap change** on an eligible rung. Leave **Kit manifest path** pointing to the original manifest. RailWaffle fills the clearance per side and saves the measurement reference with the design. Enter the same material when planning manufacture. Use **Remove seat calibration** to restore the scale's starting clearance.

## Asset catalog

Open **Asset catalog** and choose **Save new asset** to save the current design. Search by name or scale, filter by track type, and use **Saved revision** to view any version. **Edit saved design** loads the stored parameters into the Workshop.

Select a catalog revision that matches the current design, then open **Manufacturing plan**, select a printer, and recalculate. **Attach geometry to catalog** saves the verified STL and STEP files for the selected revision. Back in the catalog, choose **Use for production** on the package you want to use.

Choose **STEP exchange** on an original whole-track package to send a copy to SolidCraft and review a returned edit. The Workshop saves the edit as its own catalog revision and keeps the source revision available. [STEP exchange guide](../../docs/CAD_Integration/STEP_HANDOFF.md)

For repeat printing, choose **Add to repeat order** on each saved package, enter the quantities, and select a printer and material. **Plan repeat order** checks the saved mesh and shows estimated plate count, volume, filament, rails, and connectors. **Export repeat order** saves the verified plates under the project's `repeat-print` folder. Import one numbered STL per slicer plate and keep its flat orientation with supports disabled. Review any placement changes the slicer makes.

If an older revision is refused for an unsupported underside, open it with **Edit saved design** and save it as a new revision. Attach a fresh manufacturing plan to that revision and select its verified package for production.

## Catalog backup and restore

Close RailWaffle and any standalone core processes, then copy the project's entire `.railwaffle` folder. It contains both the SQLite catalog and the managed files it references. To restore, copy that folder into a new project directory and set `RW_PROJECT_ROOT` to that directory before opening RailWaffle. Open the catalog and check a saved revision's managed geometry before making a new print order.
