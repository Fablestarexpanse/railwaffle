import { useEffect, useRef, useState } from "react";
import { rpc } from "./rpc";
import type { PrinterRef } from "./types";

type Observation = boolean | null;
type Run = {
  result_id: string;
  kit_id: string;
  scale: string;
  rail: string;
  measurements: {
    date: string;
    printer: string;
    nozzle_mm: number;
    material: string;
    material_lot: string | null;
    orientation: string;
    slicer: string | null;
    slicer_version: string | null;
    print_profile: string | null;
    seat_ladder: { delta_mm: number; inserts_by_hand: Observation; rotates: Observation; notes: string }[];
    gauge: { measured_tab_width_mm: number | null } & Partial<Record<"GO_enters" | "NO_enters" | "NOM_enters", Observation>>;
    curve_gauge_mm_at_stations: (number | null)[];
    connector_fit?: { coupon_plan_id: string; assembles_by_hand: Observation; retains_engagement: Observation };
    repeatability?: { assemblies_attempted: number; assemblies_successful: number };
  };
};

function observed(value: Observation) {
  return value === null ? "Unmeasured" : value ? "Yes" : "No";
}

function RunDetails({ run, canApply, onApply }: { run: Run; canApply: boolean; onApply: (delta: number) => void }) {
  const m = run.measurements;
  const connector = m.connector_fit;
  const repeatability = m.repeatability;
  return <details className="calibration-run">
    <summary>{m.date} · {m.printer} · {m.material}</summary>
    <p>User-reported · {run.scale} · {run.rail}</p>
    <p>{m.nozzle_mm} mm nozzle · {m.orientation}{m.material_lot && ` · Lot ${m.material_lot}`}</p>
    {(m.slicer || m.slicer_version || m.print_profile) &&
      <p>{[m.slicer, m.slicer_version, m.print_profile].filter(Boolean).join(" · ")}</p>}
    <h3>Seat ladder</h3>
    <ul>{m.seat_ladder.map((seat) => <li key={seat.delta_mm}>
      {seat.delta_mm} mm · Inserts by hand {observed(seat.inserts_by_hand)} · Rotates {observed(seat.rotates)}
      {seat.notes && ` · ${seat.notes}`}
      {seat.delta_mm >= 0 && seat.inserts_by_hand === true && seat.rotates === false &&
        <button type="button" className="link" disabled={!canApply}
          onClick={() => onApply(seat.delta_mm)}>Use {seat.delta_mm} mm gap change</button>}
    </li>)}</ul>
    <h3>Gauge</h3>
    <ul>
      {(["GO", "NO", "NOM"] as const).map((tab) => {
        const enters = m.gauge[`${tab}_enters`];
        return enters !== undefined && <li key={tab}>{tab} enters · {observed(enters)}</li>;
      })}
      <li>Measured tab width · {m.gauge.measured_tab_width_mm === null ? "Unmeasured" : `${m.gauge.measured_tab_width_mm} mm`}</li>
    </ul>
    <p>Curve gauge from A to B · {m.curve_gauge_mm_at_stations.map((value) =>
      value === null ? "Unmeasured" : `${value} mm`).join(" · ")}</p>
    {connector && <>
      <h3>Connector coupon</h3>
      <p className="package-path"><code>{connector.coupon_plan_id}</code></p>
      <ul>
        <li>Assembly by hand · {observed(connector.assembles_by_hand)}</li>
        <li>Retains engagement · {observed(connector.retains_engagement)}</li>
        {repeatability && <li>Successful assemblies · {repeatability.assemblies_successful} of {repeatability.assemblies_attempted}</li>}
      </ul>
    </>}
  </details>;
}

export function CalibrationResults({ projectRoot, params, printer, onApply, onClose }: {
  projectRoot: string; params: Record<string, unknown>; printer: PrinterRef | null;
  onApply: (params: Record<string, unknown>) => void; onClose: () => void;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const separator = projectRoot.includes("\\") ? "\\" : "/";
  const directory = [projectRoot.replace(/[\\/]$/, ""), "calibration"].join(separator);
  const [manifest, setManifest] = useState(`${directory}${separator}kit.json`);
  const [worksheet, setWorksheet] = useState(`${directory}${separator}MEASUREMENTS.json`);
  const [kitId, setKitId] = useState("");
  const [material, setMaterial] = useState("");
  const [loaded, setLoaded] = useState<{ kitId: string; runs: Run[] } | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  useEffect(() => {
    const element = dialog.current;
    element?.showModal();
    return () => element?.close();
  }, []);

  async function run(importWorksheet: boolean) {
    setBusy(true);
    setError("");
    setNotice("");
    let id = kitId.trim();
    try {
      if (importWorksheet) {
        const result = await rpc<Run>("calibration.record", {
          manifest_path: manifest.trim(), measurements_path: worksheet.trim(),
        });
        id = result.kit_id;
        setKitId(id);
        setLoaded({ kitId: id, runs: [result] });
        setNotice("Observation saved.");
      } else {
        setLoaded(null);
      }
      const runs = await rpc<Run[]>("calibration.list_results", { kit_id: id });
      setLoaded({ kitId: id, runs });
    } catch (problem) {
      setError(problem instanceof Error ? problem.message : String(problem));
    } finally {
      setBusy(false);
    }
  }

  async function apply(run: Run, delta_mm: number) {
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const result = await rpc<{ params: Record<string, unknown> }>("calibration.apply_seat", {
        params, printer, material: material.trim(), kit_id: run.kit_id, result_id: run.result_id,
        delta_mm, manifest_path: manifest.trim(),
      });
      onApply(result.params);
    } catch (problem) {
      setError(problem instanceof Error ? problem.message : String(problem));
    } finally {
      setBusy(false);
    }
  }

  return <dialog ref={dialog} className="dialog" aria-labelledby="calibration-heading"
    onCancel={(event) => { event.preventDefault(); if (!busy) onClose(); }}>
    <h2 id="calibration-heading">Calibration results</h2>
    <form onSubmit={(event) => { event.preventDefault(); if (!busy) void run(true); }}>
      <p>Import a filled worksheet and its exported kit manifest from the project folder.</p>
      <label htmlFor="calibration-manifest">Kit manifest path</label>
      <input id="calibration-manifest" value={manifest} required disabled={busy} onChange={(event) => setManifest(event.target.value)} />
      <label htmlFor="calibration-worksheet">Worksheet path</label>
      <input id="calibration-worksheet" value={worksheet} required disabled={busy} onChange={(event) => setWorksheet(event.target.value)} />
      <button type="submit" className="primary" disabled={busy || !manifest.trim() || !worksheet.trim()}>Import worksheet</button>
    </form>
    <form className="calibration-lookup" onSubmit={(event) => { event.preventDefault(); if (!busy) void run(false); }}>
      <label htmlFor="calibration-kit">Kit ID</label>
      <input id="calibration-kit" value={kitId} required disabled={busy} onChange={(event) => setKitId(event.target.value)} />
      <button type="submit" disabled={busy || !kitId.trim()}>Find results</button>
    </form>
    {notice && <p role="status">{notice}</p>}
    {error && <p role="alert">{error}</p>}
    {loaded && <section aria-label={`Results for kit ${loaded.kitId}`}>
      <h3>Kit {loaded.kitId}</h3>
      {loaded.runs.length ? <>
        <label htmlFor="calibration-material">Material for this design</label>
        <input id="calibration-material" value={material} disabled={busy} onChange={(event) => setMaterial(event.target.value)} />
        {!printer && <p>Select the matching printer in Print setup to apply a seat reading.</p>}
        {loaded.runs.map((item) => <RunDetails key={item.result_id} run={item}
          canApply={!busy && !!printer && !!manifest.trim() && !!material.trim()}
          onApply={(delta) => void apply(item, delta)} />)}
      </> : <p>No saved observations.</p>}
    </section>}
    <div className="row"><button type="button" disabled={busy} onClick={onClose}>Close</button>
      {busy && <span>Reading calibration results…</span>}
    </div>
  </dialog>;
}
