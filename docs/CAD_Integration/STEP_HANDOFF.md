# Verified STEP handoff

Save a track design in the asset catalog and attach the matching manufacturing plan with STEP enabled. Use the saved asset ID, revision, package ID, and part ID for the handoff. A one-part package can omit the part ID. The original STEP stays in the managed catalog and its copy goes to the selected project-local output folder.

## Core commands

Start `uv run rw rpc` from `core` and send one JSON object per line.

- `cad.solidcraft_status` takes empty parameters and reports the installed version and relevant enabled commands.
- `cad.export_catalog_step` takes `asset_id`, `revision`, `package_id`, `out_dir`, and an optional `part_id`. It returns the copy's path and SHA-256. Calling it again returns the original copy if the bytes still match. A changed copy is refused and preserved.
- `cad.solidcraft_measure` takes the project-local `step_path` and reports the measured bounds, size, volume, and closure of a single STEP solid.

Open the copy as an imported solid in SolidCraft and save edits to a separate STEP under the RailWaffle project folder. STEP preserves B-rep geometry and does not carry the procedural track generator's feature history.

SolidCraft is optional for making the handoff copy. A configured, available reader cross-checks new RailWaffle STEP exports against their expected bounds and authored volume. If the adapter cannot return a measurement, the export report records the reason and the built-in reopening check still applies. A measurement that contradicts the expected solid refuses the export. [Windows setup](../INSTALL_WINDOWS.md#optional-solidcraft-setup)

## Receive edited geometry

Open the original revision in the Workshop catalog. Under **Managed geometry**, select **STEP exchange** on its package and export a copy. After editing and saving a separate STEP in the project folder, enter its path and select **Review returned STEP**. Inspect the dimensions, volume, and connection results before saving a returned revision.

The return workflow accepts an original whole-track package with one STEP solid and zero manufacturing seams. It compares the solid within 3 mm either side of each original end plane. A changed connection zone must be acknowledged before saving. A changed connection zone or failed flat-support check limits the new revision to STEP for review. An eligible return also receives a verified STL. Select **Use for production** when that revision is ready for repeat printing.

The source revision and its original file remain accessible. The returned revision shows the edited geometry and preserves the source parameters as historical data. Its validation report and package identify the source and returned file hashes. Repeat printing checks the actual saved mesh against the selected bed. Connection-zone and mesh checks leave physical fit and operating clearances for separate review.

Via RPC, call `cad.review_return` with `asset_id`, `revision`, `package_id`, and `step_path`. Pass the same inputs plus the returned `review_id` to `cad.import_return`. Include `acknowledge_connection_changes: true` when saving a return with changed connection geometry. If the file changes after review, review it again.

The optional MCP workflow can turn a handoff into a SolidCraft design and export the edited design to STEP. [RailWaffle over MCP](MCP.md)
