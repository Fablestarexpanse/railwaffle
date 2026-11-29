# Verified STEP handoff

Save a track design in the asset catalog and attach the matching manufacturing plan with STEP enabled. Use the saved asset ID, revision, package ID, and part ID for the handoff. A one-part package can omit the part ID. The original STEP stays in the managed catalog and its copy goes to the selected project-local output folder.

## Core commands

Start `uv run rw rpc` from `core` and send one JSON object per line.

- `cad.solidcraft_status` takes empty parameters and reports the installed version and relevant enabled commands.
- `cad.export_catalog_step` takes `asset_id`, `revision`, `package_id`, `out_dir`, and an optional `part_id`. It returns the copy's path and SHA-256. Calling it again returns the original copy if the bytes still match. A changed copy is refused and preserved.
- `cad.solidcraft_measure` takes the project-local `step_path` and reports the measured bounds, size, volume, and closure of a single STEP solid.

Open the copy as an imported solid in SolidCraft and save edits to a separate file. STEP preserves B-rep geometry and does not carry the procedural track generator's feature history. The next catalog step will receive edited files as new revisions with a validation report.

SolidCraft is optional for making the handoff copy. A configured, available reader cross-checks new RailWaffle STEP exports against their expected bounds and authored volume. If the adapter cannot return a measurement, the export report records the reason and the built-in reopening check still applies. A measurement that contradicts the expected solid refuses the export. [Windows setup](../INSTALL_WINDOWS.md#optional-solidcraft-setup)
