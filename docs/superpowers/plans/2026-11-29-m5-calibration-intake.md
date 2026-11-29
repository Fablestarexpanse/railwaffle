# M5 calibration intake

- [x] Import the existing kit worksheet with its exported `kit.json`. Require the printer, nozzle, material, flat orientation, date and at least one concrete observation. Keep partial and failed observations. Match the seat deltas and gauge tabs against the kit. Use `calibration.record` and `calibration.list_results` through the CLI and RPC. Reopen from a fresh process, reject a blank or mismatched worksheet before writing, and keep previous submissions.
- [ ] Add Workshop access to recorded results and extend capture for connector fit and repeatability. Show the print setup and observed outcomes alongside the kit.
- [ ] Provide explicit selection of applicable measured values for later generation. Require evidence that scope and provenance match the proposed printer, material and rail. Keep the manufacturing and physical verification states separate.

Physical measurements are needed before accepting M5. Use sample observations only in disposable test projects.
