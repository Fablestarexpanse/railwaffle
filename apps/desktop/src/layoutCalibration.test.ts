import { expect, it } from "vitest";
import { calibrateReference, distanceInMillimetres } from "./layoutCalibration";

it("scales a diagonal reference around its first point", () => {
  const anchor = { width_mm: 300, x_mm: 5, top_mm: 80 };
  const calibrated = calibrateReference(anchor, 0.5, [[0.2, 0.2], [0.5, 1]], distanceInMillimetres("10", "in"));
  expect(calibrated?.width_mm).toBeCloseTo(508);
  expect(calibrated?.x_mm).toBeCloseTo(-36.6);
  expect(calibrated?.top_mm).toBeCloseTo(100.8);
  expect(calibrated?.calibration.distance_mm).toBe(254);
});

it("refuses coincident, out-of-image and non-finite measurements", () => {
  const reference = { width_mm: 300, x_mm: 0, top_mm: 0 };
  expect(calibrateReference(reference, 0.5, [[0.4, 0.4], [0.4, 0.4]], 200)).toBeNull();
  expect(calibrateReference(reference, 0.5, [[0.4, 0.4], [1.1, 0.4]], 200)).toBeNull();
  expect(calibrateReference(reference, 0.5, [[0, 0], [1, 1]], Infinity)).toBeNull();
  expect(distanceInMillimetres("", "mm")).toBeNaN();
});
