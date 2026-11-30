import { useState } from "react";
import { elevationOnProfile, type PlacedElevationPiece, type ProfilePiece, type VerticalEasement } from "./layoutElevation";
import { rpc, RpcError } from "./rpc";
import type { TrackEndpoint } from "./types";

type JointRow = { id: string; height: number; before: number; after: number; message: string };

function spatialFrame(endpoint: TrackEndpoint, height: number, outwardGrade: number) {
  const [x, y] = endpoint.tangent;
  const length = Math.hypot(x, y);
  const grade = outwardGrade / 100;
  const vertical = Math.hypot(1, grade);
  const up = endpoint.up && [
    endpoint.up[0] - (x / length) * grade * endpoint.up[2] / vertical,
    endpoint.up[1] - (y / length) * grade * endpoint.up[2] / vertical,
    endpoint.up[2] / vertical,
  ];
  return { ...endpoint, position: [endpoint.position[0], endpoint.position[1], height], rail_top_z: height,
    tangent: [x, y, length * grade], up };
}

export function JointAlignment({ pieces, curves }: {
  pieces: (PlacedElevationPiece & ProfilePiece)[]; curves: VerticalEasement[];
}) {
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<{ key: string; rows: JointRow[] } | null>(null);
  const joints = pieces.slice(1).map((next, index) => {
    const prior = pieces[index];
    const station = prior.toStation;
    const eased = curves.find(({ from, to }) => from <= station && station <= to);
    const { elevation, gradePercent } = elevationOnProfile(pieces, curves, station);
    const before = eased ? gradePercent : prior.gradePercent;
    const after = eased ? gradePercent : next.gradePercent;
    return { id: `${prior.to} / ${next.from}`, height: elevation, before, after,
      fixed: spatialFrame(prior.toFrame, elevation, before), moving: spatialFrame(next.fromFrame, elevation, -after) };
  });
  if (!joints.length) return null;
  const key = JSON.stringify(joints);

  async function check() {
    setBusy(true);
    setResult(null);
    try {
      const rows = await Promise.all(joints.map(async ({ fixed, moving, ...row }) => {
        try {
          await rpc("geometry.solve_spatial_endpoint", { fixed, moving });
          return { ...row, message: "Frames match" };
        } catch (error) {
          const message = error instanceof Error ? error.message : String(error);
          return { ...row, message: error instanceof RpcError && error.code === "invalid_params" ? message : `Check failed. ${message}` };
        }
      }));
      setResult({ key, rows });
    } finally {
      setBusy(false);
    }
  }

  return <fieldset className="joint-alignment">
    <legend>Spatial joint alignment</legend>
    <button onClick={() => void check()} disabled={busy}>{busy ? "Checking joints…" : "Check 3D joints"}</button>
    {result?.key === key && <div aria-live="polite">
      <table aria-label="3D joint results">
        <thead><tr><th scope="col">Joint</th><th scope="col">Rail height (mm)</th><th scope="col">Grades (%)</th><th scope="col">Result</th></tr></thead>
        <tbody>{result.rows.map(({ id, height, before, after, message }) => <tr key={id}>
          <th scope="row">{id}</th><td>{height.toFixed(2)}</td><td>{before.toFixed(2)} → {after.toFixed(2)}</td><td>{message}</td>
        </tr>)}</tbody>
      </table>
      <p>Checks use the planned rail profile, including any easements.</p>
    </div>}
  </fieldset>;
}
