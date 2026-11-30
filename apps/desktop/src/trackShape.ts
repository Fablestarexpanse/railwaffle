export function isSCurve(params: Record<string, unknown>): boolean {
  const { kind, start_curvature_per_mm: start, end_curvature_per_mm: end } = params;
  return kind === "transition" && typeof start === "number" && typeof end === "number"
    && ((start > 0 && end < 0) || (start < 0 && end > 0));
}
