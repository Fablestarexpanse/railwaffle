# Engineering Data

## Provenance rules

- Never invent missing engineering dimensions.
- Every engineering datum carries: id, source organisation, document id, revision, URL, locator (page, table or section), original units, normalised units, min/nominal/max where applicable, confidence (H/M/L), verification status, applicable scale and gauge, licensing note, and date verified.
- Standards from different organisations are never silently merged. NMRA and NEM values live in separate rule sets keyed by body and revision.
- Values with no verified source (sleeper sizes, seat clearances, base thickness) are labelled `experimental_user_default` and shown as such in the UI, the CLI and exports.
- A precision rail chair is never generated from an incomplete or guessed profile without an explicit warning. RP-15.1 letter meanings other than A (height) and C (head width) are medium confidence, so any rail seat built from them carries an `unverified_design` finding.
- Every generated result has three independent statuses: `geometry`, `manufacturing` and `operating`.
- Only `invalid_geometry` blocks generation. Other findings are reported and can be overridden with a recorded reason. Overrides never change `invalid_geometry` or printer fit.
- An export is never reported successful unless the file can be reopened and the geometry is valid.
- Nothing is claimed as physically validated. Calibration output is labelled "unverified until measured".

## Open research tasks

| ID | Question | Why it blocks | Status |
|---|---|---|---|
| RT-001 | NMRA S-3.2 N flangeway F: inch .0303 gives 0.7696 mm but the published mm column says 0.7684 | Unit-conversion audit disagrees by 0.0012 mm | Research |
| RT-002 | RP-15.1 figure letter meanings for B, D, F, H, R | Rail seat geometry uses B as foot width | Research |
| RT-003 | Depth below rail top at which model gauge is measured (NMRA/NEM) | Gauge-line definition | Research |
| RT-004 | Prototype sleeper dimensions (AREMA/BR/DB) | Sleeper defaults are experimental | Research |
| RT-005 | NEM 110 N row values from the primary PDF | NEM N track rule set is medium confidence | Research |
| RT-006 | NMRA S-4.2 (2019.01.04) HO and N wheel values | Compatibility checks need NMRA wheels | Research |
| RT-007 | Primary-document source for prototype standard gauge 1435 mm | Scale profile prototype gauge | Research |
| RT-008 | RP-11 per-class minimum radii (only HO 356-1118 and N 191-610 ranges extracted) | Minimum-radius warning uses range floor only | Research |
| RT-009 | Owner's printer model and real usable area | Printer fit | Waiting on owner |
