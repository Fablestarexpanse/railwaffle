# M5 calibration intake

- [x] Import the existing kit worksheet with its exported `kit.json`. Require the printer, nozzle, material, flat orientation, date and at least one concrete observation. Keep partial and failed observations. Match the seat deltas and gauge tabs against the kit. Use `calibration.record` and `calibration.list_results` through the CLI and RPC. Reopen from a fresh process, reject a blank or mismatched worksheet before writing, and keep previous submissions.
- [x] Add a calibration results dialog under Test prints. Import the project-local manifest and worksheet, look up saved runs by kit ID, and show their setup and observations. Add optional connector fit and assembly repeatability fields linked by the connector coupon plan ID. Keep prior worksheets and saved results readable. Verify import, invalid input, and lookup after reload through Playwright.
- [x] Apply a selected successful seat-ladder rung through `calibration.apply_seat`. Check the original kit hash, named rail and scale, printer, nozzle and material, then convert the total gap delta to per-side clearance. Save the result reference with the design and recheck it on generation. Show the selection in the Workshop and exercise the resulting geometry and manufacturing checks.

Physical measurements are needed before accepting M5. Use sample observations only in disposable test projects.
