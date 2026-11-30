import { useState } from "react";
import { GradeSupports } from "./GradeSupports";
import { JointAlignment } from "./JointAlignment";
import { VerticalTransitionExport } from "./VerticalTransitionExport";
import { elevationOnProfile, elevationProfile, gradeChanges, planVerticalEasements,
  type PlacedElevationPiece, type ProfilePiece, type VerticalEasement } from "./layoutElevation";
import type { PrinterRef } from "./types";

const NMRA_GUIDE = "https://www.nmra.org/beginners-guide-part-2-layout-planning";
const mm = (value: number) => value.toFixed(2);

function ProfileChart({ pieces, curves }: { pieces: ProfilePiece[]; curves: VerticalEasement[] }) {
  const joints = [0, ...pieces.map(({ toStation }) => toStation)];
  const total = joints[joints.length - 1];
  const curveSamples = curves.map(({ from, to, before, after }) => {
    const stations = Array.from({ length: 25 }, (_, i) => from + (to - from) * (i / 24));
    if (before * after < 0) stations.push(from + (to - from) * (-before / (after - before)));
    return stations.sort((a, b) => a - b);
  });
  const stations = [...new Set([...joints, ...curveSamples.flat()])].sort((a, b) => a - b);
  const height = (station: number) => elevationOnProfile(pieces, curves, station).elevation;
  const heights = stations.map(height);
  const base = Math.min(...heights), peak = Math.max(...heights);
  const point = (station: number) => [12 + station / total * 576,
    base === peak ? 50 : 80 - ((height(station) - base) / (peak - base)) * 60];
  const points = (values: number[]) => values.map((station) => point(station).join(",")).join(" ");
  return <svg role="img" aria-label="Side profile of track elevations" viewBox="0 0 600 100">
    <polyline points={points(stations)} className="elevation-line" />
    {curveSamples.map((samples, index) => <polyline key={curves[index].id} points={points(samples)} className="elevation-curve" />)}
    {joints.map((station) => {
      const [cx, cy] = point(station);
      return <circle key={station} cx={cx} cy={cy} r={4} />;
    })}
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
  const [smooth, setSmooth] = useState(false);
  const [curveLength, setCurveLength] = useState("40");
  const [curveOverrides, setCurveOverrides] = useState<Record<string, number>>({});
  const target = targetKind === "height" ? height : grade;
  const inputValid = [start, target, limit].every((value) => value !== "" && Number.isFinite(Number(value))) && Number(limit) > 0;
  const profile = inputValid ? elevationProfile(route, { start: Number(start), target: { kind: targetKind, value: Number(target) }, locked }) : null;
  const steep = profile?.pieces.filter(({ gradePercent }) => Math.abs(gradePercent) > Number(limit) + 1e-9) ?? [];
  const changes = profile ? gradeChanges(profile.pieces) : [];
  const easements = smooth && changes.length ? planVerticalEasements(changes, Number(curveLength), curveOverrides) : null;
  const curves = easements?.curves ?? [];
  const unsmoothed = changes.length > curves.length;
  const blockedPieces = new Set(profile?.pieces.filter((piece) => curves.some((curve) =>
    curve.from < piece.toStation && curve.to > piece.fromStation)).map(({ id }) => id));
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
      {changes.length > 0 && <fieldset className="vertical-easements">
        <legend>Vertical easements</legend>
        <label className="toggle"><input type="checkbox" checked={smooth} onChange={(event) => setSmooth(event.target.checked)} /> Smooth grade changes</label>
        {smooth && <>
          <label>Default easement length (mm)<input type="number" min="0" step="any" value={curveLength}
            onChange={(event) => setCurveLength(event.target.value)} /></label>
          <p>Leave a joint length blank to use the default. Enter 0 to keep that joint sharp.</p>
          <table aria-label="Vertical easement joints">
            <thead><tr><th scope="col">Joint</th><th scope="col">Grades (%)</th><th scope="col">Length (mm)</th><th scope="col">Station range (mm)</th></tr></thead>
            <tbody>{changes.map((change) => {
              const curve = curves.find(({ id }) => id === change.id);
              return <tr key={change.id}>
                <th scope="row">{change.label}</th><td>{mm(change.before)} → {mm(change.after)}</td>
                <td><input type="number" min="0" step="any" aria-label={`Easement length at ${change.label} (mm)`}
                  placeholder={curveLength} value={curveOverrides[change.id] ?? ""} onChange={(event) => {
                    const input = event.target;
                    if (input.validity.badInput) return;
                    const value = input.value === "" ? undefined : input.valueAsNumber;
                    setCurveOverrides((current) => {
                      const next = { ...current };
                      if (value === undefined) delete next[change.id];
                      else next[change.id] = value;
                      return next;
                    });
                  }} /></td>
                <td>{curve ? `${mm(curve.from)}–${mm(curve.to)}` : curveOverrides[change.id] === 0 ? "Sharp joint" : "—"}</td>
              </tr>;
            })}</tbody>
          </table>
        </>}
      </fieldset>}
      {easements?.error && <p className="layout-error" role="alert">{easements.error}</p>}
      {unsmoothed && !easements?.error && <p className="layout-error">A grade changes sharply at a joint. Allow space for a vertical transition when laying track.</p>}
      <figure><ProfileChart pieces={profile.pieces} curves={curves} />
        <figcaption>Side profile · vertical scale exaggerated{curves.length ? " · blue sections are vertical easements" : ""}</figcaption></figure>
    </> : <p className="layout-error" role="alert">Enter finite elevations and grades and a positive warning threshold.</p>}
    <table aria-label="Piece elevations">
      <thead><tr><th scope="col">Piece</th><th scope="col">Run (mm)</th><th scope="col">Start (mm)</th><th scope="col">End (mm)</th><th scope="col">Tangent grade (%)</th><th scope="col">Lock grade (%)</th></tr></thead>
      <tbody>{route.map(({ id, from, to, length }, index) => {
        const piece = profile?.pieces[index];
        return <tr key={id}>
          <th scope="row">{from} → {to}</th><td>{mm(length)}</td>
          <td>{piece && profile && mm(elevationOnProfile(profile.pieces, curves, piece.fromStation).elevation)}</td>
          <td>{piece && profile && mm(elevationOnProfile(profile.pieces, curves, piece.toStation).elevation)}</td>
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
    {profile && !profile.missesTarget && !easements?.error && <JointAlignment pieces={profile.pieces} curves={curves} />}
    {profile && !profile.missesTarget && !easements?.error && <VerticalTransitionExport
      pieces={profile.pieces} curves={curves} printer={printer} projectRoot={projectRoot} />}
    {blockedPieces.size > 0 && <p>Pieces through an easement require a curved profile. Riser export is available for straights and circular curves outside the easements.</p>}
    {profile && !profile.missesTarget && !easements?.error && <GradeSupports
      pieces={profile.pieces} blockedPieces={blockedPieces} printer={printer} projectRoot={projectRoot} />}
  </section>;
}
