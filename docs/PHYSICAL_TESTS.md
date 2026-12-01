# Physical print and running tests

All boxes below are open. The printer is being repaired. Reopened CAD and offline slicer checks are logged separately in [Test results](TEST_RESULTS.md).

## First prints once the printer is ready

- [ ] **Calibration and rail fit.** Print the hybrid calibration kit for the scale and rail actually on hand. The previous HO reference is kit `86a303f5c9d7`. Record the seat ladder, gauge and curve observations in the kit worksheet. Import it under **Calibration results** and confirm the chosen clearance on a short piece of straight hybrid track. [Calibration workflow](../apps/desktop/README.md#calibration-results)
- [ ] **Connectors and mounting.** Dry-fit the flat tongue and open-top slot coupon and the drop-in dovetail pair. Record the clearance, engagement, release direction, hand force and fit over repeated assembly. Follow with a segmented straight and a segmented transition to check alignment and wheel travel across the seams. Test paired mounting holes with the intended pins on scrap benchwork and check that fastening does not distort the track. [Connector and mounting guide](../apps/desktop/README.md#joining-and-mounting-track)
- [ ] **Wooden tie jigs.** Print short straight and curved jigs for stock measured with calipers. Check cooled flatness, pocket fit and spacing, the full-length centerline, tape transfer, and release both by hand and through the push-out ports. Repeat the flatness check on a long jig only if needed. [Wooden tie jig guide](../apps/desktop/README.md#wooden-tie-jig)

## Track and turnout checks

- [ ] **Fully printed rails.** Check gauge, flange clearance, railhead finish, and wheel travel in both directions on a short straight. Record wear after repeated passes with the intended wheels.
- [ ] **Optional tie details.** Check whether tie plates, spike heads and clips survive printing, cleanup and rail installation. Record the smallest usable feature size for the selected nozzle. Check the fit of the timber, concrete or irregular ties intended for the layout.
- [ ] **Planar transitions and S-curves.** Fit continuous metal rail, check gauge and seating along the curve and at both joints, then roll through both directions.
- [ ] **Grades and cant.** Fit straight and curved risers to their tracks. Measure the two rail heights at the ends, check attachment and any side-to-side height difference, and run through adjoining track. Separately check metal rail seating and wheel travel on the vertical transition, constant-bank curve, and cant easement. Check uphill traction with the intended consist if grade is a design constraint.
- [ ] **Frog coupons and integrated turnout.** Measure both flangeways on the frog and guarded coupons before committing to the larger print. On the integrated turnout, fit the specified metal rail and switch hardware, measure gauge and railhead height at the joins, then test both routes in both directions. Check electrical continuity and pickup if using powered equipment. [M6 physical acceptance](Milestones/M6.md)
- [ ] **Repeat print.** Record one complete set already on hand, order two sets from the same catalog package, and print the one missing set. Compare the new parts against the stocked reference and record whether tolerances and fit survive the repeat. Update the saved stock count after checking the new print.
- [ ] **Commercial straight adapter.** Measure both actual track ends from the common bench surface to the rail tops. Print an adapter from those records, seat the matching metal rail, and dry-fit the separate joiners in both recesses. Check gauge and railhead alignment at both joints, then roll a test wheelset through in both directions. [Adapter workflow](../apps/desktop/README.md#measured-straight-adapter)

For each run, record the part or package ID, version, printer, nozzle, material, layer height, orientation, any slicer compensation, actual measurements, and a pass, fail or untested result. A failed print or fit is worth recording before adjusting the settings. Use the kit worksheet for calibration readings and retain other observations alongside the matched export.
