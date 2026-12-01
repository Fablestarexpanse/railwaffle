import type { TrackEndpoint } from "./types";

export type ElevationInputs = {
  start: string; targetKind: "height" | "grade"; height: string; grade: string; limit: string;
  smooth: boolean; curveLength: string; curveOverrides: Record<string, number>; locked: Record<number, number>;
};

export const DEFAULT_ELEVATION: ElevationInputs = {
  start: "0", targetKind: "height", height: "0", grade: "0", limit: "2",
  smooth: false, curveLength: "40", curveOverrides: {}, locked: {},
};

export type ElevationPiece = { id: number; from: string; to: string; length: number };
export type PlacedElevationPiece = ElevationPiece & {
  kind: string; params: Record<string, unknown>; railTop: number;
  fromFrame: TrackEndpoint; toFrame: TrackEndpoint;
};
export type ProfilePiece = ElevationPiece & {
  fromStation: number; toStation: number; fromElevation: number; toElevation: number; gradePercent: number;
};
export type GradeChange = {
  id: string; label: string; station: number; elevation: number;
  before: number; after: number; maxLength: number;
};
export type VerticalEasement = GradeChange & { from: number; to: number; length: number };

export function defaultBenchwork(pieces: (PlacedElevationPiece & ProfilePiece)[]) {
  return Math.min(...pieces.map((piece) => Math.min(piece.fromElevation, piece.toElevation) - piece.railTop)) - 2;
}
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
  let station = 0;
  const pieces = route.map((piece) => {
    const fromElevation = elevation;
    const fromStation = station;
    const gradePercent = locked[piece.id] ?? grade;
    elevation += piece.length * (gradePercent / 100);
    station += piece.length;
    return { ...piece, fromElevation, toElevation: elevation, gradePercent, fromStation, toStation: station };
  });
  if (!Number.isFinite(elevation) || !Number.isFinite(grade) || !Number.isFinite(station) ||
    pieces.some(({ toElevation }) => !Number.isFinite(toElevation))) return null;
  return { pieces, end: elevation, missesTarget: target.kind === "height" && Math.abs(target.value - elevation) > 1e-6 };
}

export function gradeChanges(pieces: ProfilePiece[]): GradeChange[] {
  return pieces.slice(1).flatMap((after, index) => {
    const before = pieces[index];
    if (Math.abs(after.gradePercent - before.gradePercent) <= 1e-9) return [];
    return [{
      id: `${before.to}/${after.from}`,
      label: `${before.to} / ${after.from}`,
      station: before.toStation,
      elevation: before.toElevation,
      before: before.gradePercent,
      after: after.gradePercent,
      maxLength: 2 * Math.min(before.length, after.length),
    }];
  });
}

export function planVerticalEasements(changes: GradeChange[], defaultLength: number, overrides: Readonly<Record<string, number>>) {
  if (!Number.isFinite(defaultLength) || defaultLength <= 0) {
    return { curves: [], error: "Enter a positive default easement length." };
  }
  const curves: VerticalEasement[] = [];
  for (const change of changes) {
    const length = overrides[change.id] ?? defaultLength;
    if (length === 0) continue;
    if (!Number.isFinite(length) || length < 0 || length > change.maxLength) {
      return { curves: [], error: `The easement at ${change.label} must fit in the adjoining pieces. Maximum ${change.maxLength.toFixed(2)} mm.` };
    }
    const from = change.station - length / 2, to = change.station + length / 2;
    const previous = curves[curves.length - 1];
    if (previous && previous.to > from + 1e-9) {
      return { curves: [], error: `Easements at ${previous.label} and ${change.label} overlap. Shorten either one.` };
    }
    curves.push({ ...change, from, to, length });
  }
  return { curves, error: null };
}

export function elevationOnProfile(pieces: ProfilePiece[], curves: VerticalEasement[], station: number) {
  const curve = curves.find(({ from, to }) => from <= station && station <= to);
  if (curve) {
    const t = station - curve.from;
    const gradePercent = (1 - t / curve.length) * curve.before + (t / curve.length) * curve.after;
    const start = curve.elevation - (curve.length / 2) * (curve.before / 100);
    return { elevation: start + t * (curve.before / 200 + gradePercent / 200), gradePercent };
  }
  const piece = pieces.find(({ toStation }) => station <= toStation) ?? pieces[pieces.length - 1];
  return { elevation: piece.fromElevation + (station - piece.fromStation) * (piece.gradePercent / 100),
    gradePercent: piece.gradePercent };
}
