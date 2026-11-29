# M3 asset catalog and repeat printing implementation plan

**Goal.** Save a generated track design, reopen an earlier revision, and prepare a repeat print order from saved geometry.

**Architecture.** Keep metadata in a project-local SQLite catalog. Store verified geometry in managed files keyed by content hash. The Python core owns revision identity, file verification, and plate compatibility. The Workshop and CLI call the same RPC methods.

## Task 22. Save and reopen track revisions

**Files.** Add the `core/src/railwaffle/catalog/` package and `core/tests/unit/test_catalog_rpc.py`. Wire the service and RPC entry points. Store the catalog at `.railwaffle/catalog.sqlite3` under the configured project root.

- [x] Add RPC tests for saving a generated track, loading it without invoking the generator, appending a revision while preserving the first, retrying a save, and refusing invalid input.
- [x] Record each asset under a stable ID. Store immutable numbered snapshots of the original parameters and core-generated model, findings, and preview. Check the database schema version and assign revision numbers in one transaction.
- [x] Expose `catalog.save_track`, `catalog.get`, and `catalog.list`. Verify persistence from separate installed `rw rpc` invocations.

## Task 23. Attach verified files to catalog revisions

- [x] Reuse manufacturing delivery verification. Store approved package manifests and geometry in the project-local managed store. Record file roles and hashes per revision.
- [x] Test file deduplication, missing or corrupt geometry, incomplete verification, and old revision readability. Allow selecting a production revision after its required geometry verifies.
- [x] Add a catalog list, previews, metadata search and filtering, and revision history to the Workshop. Verify saving, reopening in the Workshop, and loading a prior revision from fresh RPC processes.

## Task 24. Repeat-print orders and batch export

- [x] Select a saved revision and quantity per asset. Revalidate against the selected printer, nozzle, material, and allowance. Arrange the order from saved geometry without invoking the original generator.
- [x] Keep parts flat on the bed and check the saved track and connector geometry for unsupported overhangs and bridges before accepting a repeat-print order. Include a refusal case and inspect the reference batch with slicer supports disabled.
- [x] Export one verified batch with plate transforms and labeled estimates for plates, material volume, rail lengths, and connectors. Test mixed asset orders, stale compatibility, and refusal without a partial batch.
- [x] Verify a saved asset through a real repeat-print workflow in fresh RPC processes and a reopened Workshop. Record backup and restore behavior, acceptance evidence, and limitations in the M3 milestone notes.
