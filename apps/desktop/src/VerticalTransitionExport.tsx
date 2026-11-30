import { useState } from "react";
import { defaultBenchwork, elevationOnProfile, type PlacedElevationPiece, type ProfilePiece, type VerticalEasement } from "./layoutElevation";
import { rpc } from "./rpc";
import type { PrinterRef } from "./types";

function supported(piece: PlacedElevationPiece) {
  const params = piece.params;
  return piece.kind === "straight" && params.manufacturing_mode !== "fully_printed" && !params.skew_ties &&
    !params.mounting_holes && (!params.end_joiner || params.end_joiner === "none");
}

export function VerticalTransitionExport({ pieces, curves, printer, projectRoot }: {
  pieces: (PlacedElevationPiece & ProfilePiece)[]; curves: VerticalEasement[];
  printer: PrinterRef | null; projectRoot: string;
}) {
  const [jointId, setJointId] = useState("");
  const [bench, setBench] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [output, setOutput] = useState<{ joint: string; folder: string } | null>(null);
  if (!curves.length) return null;
  const candidates = curves.flatMap((curve) => {
    const prior = pieces.find((piece) => piece.toStation === curve.station);
    const next = pieces.find((piece) => piece.fromStation === curve.station);
    return prior && next && supported(prior) && supported(next) ? [{ curve, params: prior.params }] : [];
  });
  const selected = candidates.find(({ curve }) => curve.id === jointId) ?? candidates[0];
  if (!selected) return <p>Printable vertical transitions need two straight hybrid pieces with unskewed ties and no mounting holes or end joiners.</p>;
  const { curve, params } = selected;
  const datum = defaultBenchwork(pieces);

  async function exportTransition() {
    setError(null);
    setOutput(null);
    setBusy(true);
    const separator = projectRoot.includes("\\") ? "\\" : "/";
    try {
      const { package_dir } = await rpc<{ package_dir: string }>("manufacturing.vertical_transition", {
        params, station_mm: curve.from, length_mm: curve.length,
        rail_start_mm: elevationOnProfile(pieces, [curve], curve.from).elevation,
        start_grade_percent: curve.before, end_grade_percent: curve.after, benchwork_mm: bench === "" ? datum : Number(bench),
        printer, formats: ["stl", "step"], out_dir: `${projectRoot.replace(/[\\/]$/, "")}${separator}vertical-transitions`,
      });
      setOutput({ joint: curve.label, folder: package_dir });
    } catch (error) {
      setError(error instanceof Error ? error.message : String(error));
    } finally {
      setBusy(false);
    }
  }

  return <form className="elevation-export" onSubmit={(event) => { event.preventDefault(); if (!busy) void exportTransition(); }}>
    <fieldset disabled={busy}>
      <legend>Printable vertical transition</legend>
      <div className="layout-controls">
        <label>Easement <select value={curve.id} onChange={(event) => setJointId(event.target.value)}>
          {candidates.map(({ curve }) => <option key={curve.id} value={curve.id}>{curve.label}</option>)}
        </select></label>
        <label>Benchwork elevation (mm)<input type="number" step="any" value={bench} placeholder={datum.toFixed(2)}
          onChange={(event) => setBench(event.target.value)} /></label>
      </div>
      <p>Replaces stations {curve.from.toFixed(2)}–{curve.to.toFixed(2)} mm. Fit metal rail through the printed seats.</p>
      <button className="primary" type="submit">Export vertical transition</button>
    </fieldset>
    {busy && <p role="status">Verifying transition files…</p>}
    {error && <p className="layout-error" role="alert">{error}</p>}
    {output && <p role="status" data-testid="vertical-transition-package">
      Transition for {output.joint} saved and verified as STL and STEP.<br /><code>{output.folder}</code><br />See ASSEMBLY.md for cutbacks and placement.
    </p>}
  </form>;
}
