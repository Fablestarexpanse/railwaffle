import { useState } from "react";
import { defaultBenchwork, type PlacedElevationPiece, type ProfilePiece } from "./layoutElevation";
import { rpc } from "./rpc";
import type { PrinterRef } from "./types";

type SupportPackage = {
  package_dir: string;
  manifest: {
    parts: { id: string }[];
    curve_mount?: {
      endpoint_grade_percent: number;
      grade_range_percent: [number, number];
      max_crosslevel_mm: number;
    };
  };
};

export function GradeSupports({ pieces, blockedPieces, printer, projectRoot }: {
  pieces: (PlacedElevationPiece & ProfilePiece)[]; blockedPieces: ReadonlySet<number>; printer: PrinterRef | null; projectRoot: string;
}) {
  const [pieceId, setPieceId] = useState("");
  const [bench, setBench] = useState("");
  const [count, setCount] = useState("2");
  const [run, setRun] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [output, setOutput] = useState<{ id: number; label: string; supports: SupportPackage } | null>(null);
  const eligible = pieces.filter(({ kind, id, params }) => (kind === "straight" || kind === "curve") &&
    !params.cant_mm && !blockedPieces.has(id));
  const selected = eligible.find(({ id }) => String(id) === pieceId) ?? eligible[0];
  if (!selected) return null;
  const defaultBench = defaultBenchwork(pieces);
  const defaultRun = Math.min(12, selected.length / (2 * Math.max(2, Number(count))));
  const curveMount = output?.supports.manifest.curve_mount;

  async function exportSupports() {
    setOutput(null);
    setError(null);
    setBusy(true);
    const separator = projectRoot.includes("\\") ? "\\" : "/";
    try {
      const supports = await rpc<SupportPackage>("manufacturing.grade_supports", {
        params: selected.params, start_end: selected.from.endsWith("A") ? "A" : "B",
        start_mm: selected.fromElevation, end_mm: selected.toElevation,
        bench_mm: bench === "" ? defaultBench : Number(bench), count: Number(count),
        run_mm: run === "" ? defaultRun : Number(run), printer,
        formats: ["stl", "step"], out_dir: `${projectRoot.replace(/[\\/]$/, "")}${separator}grade-supports`,
      });
      setOutput({ id: selected.id, label: `${selected.from} → ${selected.to}`, supports });
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : String(reason));
    } finally {
      setBusy(false);
    }
  }

  return <form className="elevation-export" onSubmit={(event) => { event.preventDefault(); if (!busy) void exportSupports(); }}>
    <fieldset disabled={busy}>
      <legend>Printable grade supports</legend>
      <div className="layout-controls">
        <label>Track piece <select value={selected.id} onChange={(event) => setPieceId(event.target.value)}>
          {eligible.map(({ id, from, to }) => <option key={id} value={id}>{from} → {to}</option>)}
        </select></label>
        <label>Benchwork elevation (mm)<input type="number" step="any" value={bench} placeholder={defaultBench.toFixed(2)}
          onChange={(event) => setBench(event.target.value)} /></label>
        <label>Support count<input type="number" min="2" max="32" step="1" required value={count}
          onChange={(event) => setCount(event.target.value)} /></label>
        <label>Support length (mm)<input type="number" min="0" step="any" value={run} placeholder={defaultRun.toFixed(2)}
          onChange={(event) => setRun(event.target.value)} /></label>
      </div>
      <p>Leave benchwork elevation blank to give the route at least 2 mm of space below the track.</p>
      {selected.kind === "curve" && <p>Support length follows the flat curve. Tilting the curve also tilts the rails across the track.</p>}
      <button className="primary" type="submit">Export grade supports…</button>
    </fieldset>
    {busy && <p role="status">Verifying support files…</p>}
    {error && <p className="layout-error" role="alert">{error}</p>}
    {output && !blockedPieces.has(output.id) && <p role="status" data-testid="grade-support-package">
      {output.supports.manifest.parts.length} supports for {output.label} saved and verified as STL and STEP.
      {curveMount && <><br />Installed curve end grades {curveMount.endpoint_grade_percent.toFixed(2)}%.
        {" "}Grade range {curveMount.grade_range_percent.map((grade) => grade.toFixed(2)).join(" to ")}%.
        {" "}Maximum rail cross-level {curveMount.max_crosslevel_mm.toFixed(3)} mm.</>}
      <br /><code>{output.supports.package_dir}</code><br />See ASSEMBLY.md for placement and orientation.
    </p>}
  </form>;
}
