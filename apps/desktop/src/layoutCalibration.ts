import type { Point2 } from "./types";

export type ImageCalibration = { points: [Point2, Point2]; distance_mm: number; ratio: number };

export function distanceInMillimetres(value: string, unit: "mm" | "in") {
  return value.trim() ? Number(value) * (unit === "in" ? 25.4 : 1) : NaN;
}

export function calibrateReference(reference: { width_mm: number; x_mm: number; top_mm: number },
  ratio: number, points: [Point2, Point2], distance_mm: number) {
  const [[x, y], [endX, endY]] = points;
  if (!Number.isFinite(distance_mm) || distance_mm <= 0 || !Number.isFinite(ratio) || ratio <= 0 ||
    !points.flat().every((value) => value >= 0 && value <= 1)) return null;
  const span = Math.hypot(endX - x, (endY - y) * ratio);
  if (span <= 1e-9) return null;
  const width_mm = distance_mm / span;
  const delta = reference.width_mm - width_mm;
  const x_mm = reference.x_mm + x * delta;
  const top_mm = reference.top_mm - y * ratio * delta;
  if (![width_mm, width_mm * ratio, x_mm, top_mm].every(Number.isFinite) || width_mm <= 0) return null;
  return { width_mm, x_mm, top_mm, calibration: { points, distance_mm, ratio } };
}
