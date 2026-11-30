export type ElevationPiece = { id: number; from: string; to: string; length: number };
export type PlacedElevationPiece = ElevationPiece & {
  kind: string; params: Record<string, unknown>; railTop: number;
};
type ProfileInput = {
  start: number;
  target: { kind: "height" | "grade"; value: number };
  locked: Readonly<Record<number, number>>;
};

export function elevationProfile<T extends ElevationPiece>(route: T[], { start, target, locked }: ProfileInput) {
  let lockedRise = 0;
  let remainingRun = 0;
  for (const { id, length } of route) {
    if (locked[id] === undefined) remainingRun += length;
    else lockedRise += length * (locked[id] / 100);
  }
  const grade = target.kind === "grade" ? target.value
    : remainingRun ? ((target.value - start - lockedRise) / remainingRun) * 100 : 0;

  let elevation = start;
  const pieces = route.map((piece) => {
    const fromElevation = elevation;
    const gradePercent = locked[piece.id] ?? grade;
    elevation += piece.length * (gradePercent / 100);
    return { ...piece, fromElevation, toElevation: elevation, gradePercent };
  });
  if (!Number.isFinite(elevation) || !Number.isFinite(grade) ||
    pieces.some(({ toElevation }) => !Number.isFinite(toElevation))) return null;
  return { pieces, end: elevation, missesTarget: target.kind === "height" && Math.abs(target.value - elevation) > 1e-6 };
}
