import { useState } from "react";
import { GradeSupports } from "./GradeSupports";
import { elevationProfile, type PlacedElevationPiece } from "./layoutElevation";
import type { PrinterRef } from "./types";

const NMRA_GUIDE = "https://www.nmra.org/beginners-guide-part-2-layout-planning";
const mm = (value: number) => value.toFixed(2);

function ProfileChart({ pieces }: { pieces: NonNullable<ReturnType<typeof elevationProfile>>["pieces"] }) {
  const heights = [pieces[0].fromElevation, ...pieces.map(({ toElevation }) => toElevation)];
  const total = pieces.reduce((run, piece) => run + piece.length, 0);
  const base = Math.min(...heights), peak = Math.max(...heights);
  let run = 0;
  const x = [0, ...pieces.map(({ length }) => { run += length; return run / total; })];
  const points = heights.map((height, index) => [12 + x[index] * 576,
    base === peak ? 50 : 80 - ((height - base) / (peak - base)) * 60]);
  return <svg role="img" aria-label="Side profile of track elevations" viewBox="0 0 600 100">
    <polyline points={points.map((point) => point.join(",")).join(" ")} className="elevation-line" />
    {points.map(([cx, cy], index) => <circle key={index} cx={cx} cy={cy} r={4} />)}
  </svg>;
}

export function ElevationView({ route, locked, setLocked, printer, projectRoot }: {
  route: PlacedElevationPiece[]; locked: Record<number, number>; setLocked: (id: number, value?: number) => void;
  printer: PrinterRef | null; projectRoot: string;
}) {
  const [start, setStart] = useState("0");
  const [targetKind, setTargetKind] = useState<"height" | "grade">("height");
  const [height, setHeight] = useState("0");
  const [grade, setGrade] = useState("0");
  const [limit, setLimit] = useState("2");
  const target = targetKind === "height" ? height : grade;
  const inputValid = [start, target, limit].every((value) => value !== "" && Number.isFinite(Number(value))) && Number(limit) > 0;
  const profile = inputValid ? elevationProfile(route, { start: Number(start), target: { kind: targetKind, value: Number(target) }, locked }) : null;
  const steep = profile?.pieces.filter(({ gradePercent }) => Math.abs(gradePercent) > Number(limit) + 1e-9) ?? [];
  const stepGrade = profile?.pieces.some(({ gradePercent }, index, pieces) => index > 0 && Math.abs(gradePercent - pieces[index - 1].gradePercent) > 1e-9);
  const end = route[route.length - 1].to;
  return <section className="elevation-view" aria-label="Elevation planning">
    <div className="layout-controls">
      <label>Start elevation (mm)<input type="number" step="any" value={start} onChange={(event) => setStart(event.target.value)} /></label>
      <label>Set by<select value={targetKind} onChange={(event) => setTargetKind(event.target.value === "grade" ? "grade" : "height")}>
        <option value="height">Target elevation</option><option value="grade">Route grade</option>
      </select></label>
      {targetKind === "height"
        ? <label>Target elevation (mm)<input type="number" step="any" value={height} onChange={(event) => setHeight(event.target.value)} /></label>
        : <label>Route grade (%)<input type="number" step="any" value={grade} onChange={(event) => setGrade(event.target.value)} /></label>}
      <label>Warn above (%)<input type="number" step="any" min="0" value={limit} onChange={(event) => setLimit(event.target.value)} /></label>
    </div>
    <p>Route {route[0].from} to {end}. Leave a piece grade blank to calculate it automatically.</p>
    {profile ? <>
      <p role="status">End elevation {mm(profile.end)} mm. Rise {mm(profile.end - Number(start))} mm.</p>
      {profile.missesTarget && <p className="layout-error" role="alert">The locked grades miss the target elevation. Clear or change a piece grade.</p>}
      {steep.length > 0 && <p className="layout-error" role="alert">Above {limit}% on {steep.map(({ id }) => `piece ${id}`).join(", ")}.</p>}
      {stepGrade && <p className="layout-error">The grade changes at a joint. Allow space for a vertical transition when laying track.</p>}
      <figure><ProfileChart pieces={profile.pieces} /><figcaption>Side profile · vertical scale exaggerated</figcaption></figure>
    </> : <p className="layout-error" role="alert">Enter finite elevations and grades and a positive warning threshold.</p>}
    <table aria-label="Piece elevations">
      <thead><tr><th scope="col">Piece</th><th scope="col">Run (mm)</th><th scope="col">Start (mm)</th><th scope="col">End (mm)</th><th scope="col">Grade (%)</th><th scope="col">Lock grade (%)</th></tr></thead>
      <tbody>{route.map(({ id, from, to, length }, index) => {
        const piece = profile?.pieces[index];
        return <tr key={id}>
          <th scope="row">{from} → {to}</th><td>{mm(length)}</td>
          <td>{piece && mm(piece.fromElevation)}</td><td>{piece && mm(piece.toElevation)}</td>
          <td>{piece && mm(piece.gradePercent)}</td>
          <td><input type="number" step="any" aria-label={`Piece ${id} locked grade (%)`} value={locked[id] ?? ""} placeholder="Auto"
            onChange={(event) => {
              const input = event.target;
              if (!input.validity.badInput) setLocked(id, input.value === "" ? undefined : input.valueAsNumber);
            }} /></td>
        </tr>;
      })}</tbody>
    </table>
    <p>Grades are rise divided by horizontal run. The default 2% warning is a planning guideline. <a href={NMRA_GUIDE}>NMRA layout planning guide</a></p>
    {profile && !profile.missesTarget && <GradeSupports pieces={profile.pieces} printer={printer} projectRoot={projectRoot} />}
  </section>;
}
