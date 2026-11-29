# M5 calibration intake

- [x] Import the existing kit worksheet with its exported `kit.json`. Require the printer, nozzle, material, flat orientation, date and at least one concrete observation. Keep partial and failed observations. Match the seat deltas and gauge tabs against the kit. Use `calibration.record` and `calibration.list_results` through the CLI and RPC. Reopen from a fresh process, reject a blank or mismatched worksheet before writing, and keep previous submissions.
- [x] Add a calibration results dialog under Test prints. Import the project-local manifest and worksheet, look up saved runs by kit ID, and show their setup and observations. Add optional connector fit and assembly repeatability fields linked by the connector coupon plan ID. Keep prior worksheets and saved results readable. Verify import, invalid input, and lookup after reload through Playwright.
- [ ] Provide explicit selection of applicable measured values for later generation. Require evidence that scope and provenance match the proposed printer, material and rail. Keep the manufacturing and physical verification states separate.

Physical measurements are needed before accepting M5. Use sample observations only in disposable test projects.
