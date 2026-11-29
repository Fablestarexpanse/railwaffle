import { useState } from "react";
import { rpc } from "./rpc";
import type { PrinterRef } from "./types";

export type OrderLine = { asset_id: string; name: string; revision: number; package_id: string; quantity: number };
type OrderPlan = { order_id: string; estimates: {
  plate_count: number; solid_volume_mm3: number; solid_equivalent_filament_m: number;
  rail_gauge_line_length_mm: number; connector_pairs: number;
} };

export function RepeatOrder({ lines, onChange, printer, projectRoot }: {
  lines: OrderLine[]; onChange: (lines: OrderLine[]) => void; printer: PrinterRef | null; projectRoot: string;
}) {
  const [material, setMaterial] = useState("PLA");
  const [allowance, setAllowance] = useState("0.5");
  const [planned, setPlanned] = useState<{ key: string; plan: OrderPlan } | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [output, setOutput] = useState("");
  const items = lines.map(({ asset_id, revision, package_id, quantity }) => ({ asset_id, revision, package_id, quantity }));
  const payload = { items, printer, material: material.trim(), allowance_mm: Number(allowance) };
  const key = JSON.stringify(payload);
  const valid = !!printer && !!material.trim() && Number(allowance) >= 0.05 &&
    lines.length > 0 && lines.every((line) => Number.isInteger(line.quantity) && line.quantity >= 1 && line.quantity <= 256);
  const fresh = planned?.key === key;

  async function run(exporting: boolean) {
    if (busy || !valid || (exporting && !fresh)) return;
    setBusy(true);
    setError("");
    setOutput("");
    try {
      if (exporting) {
        const separator = projectRoot.includes("\\") ? "\\" : "/";
        const out_dir = `${projectRoot.replace(/[\\/]$/, "")}${separator}repeat-print`;
        const result = await rpc<{ package_dir: string }>("catalog.export_order",
          { ...payload, out_dir, order_id: planned?.plan.order_id });
        setOutput(result.package_dir);
      } else {
        setPlanned(null);
        const plan = await rpc<OrderPlan>("catalog.plan_order", payload);
        setPlanned({ key, plan });
      }
    } catch (problem) {
      setError(problem instanceof Error ? problem.message : String(problem));
    } finally {
      setBusy(false);
    }
  }

  if (!lines.length) return null;
  const estimate = fresh ? planned.plan.estimates : null;
  return (
    <section className="catalog-order" aria-labelledby="repeat-title">
      <h3 id="repeat-title">Repeat-print order</h3>
      <fieldset disabled={busy}>
        <legend>Saved parts</legend>
        {lines.map((line, index) => <div className="row" key={`${line.asset_id}:${line.revision}:${line.package_id}`}>
          <span>{line.name} · Revision {line.revision}</span>
          <label>Quantity<input aria-label={`Quantity for ${line.name}, revision ${line.revision}`}
            type="number" min="1" max="256" value={line.quantity || ""}
            onChange={(event) => onChange(lines.map((item, i) => i === index ? { ...item, quantity: Number(event.target.value) } : item))} /></label>
          <button onClick={() => onChange(lines.filter((_, i) => i !== index))}>Remove</button>
        </div>)}
        <div className="row">
          <label>Print material<input value={material} onChange={(event) => setMaterial(event.target.value)} /></label>
          <label>Order allowance per side (mm)<input type="number" min="0.05" step="any" value={allowance}
            onChange={(event) => setAllowance(event.target.value)} /></label>
        </div>
      </fieldset>
      {!printer && <p>Select a printer to check the order.</p>}
      {estimate && <p data-testid="repeat-estimate">{estimate.plate_count} plate(s) ·
        {" "}{estimate.solid_volume_mm3.toFixed(1)} mm³ solid volume ·
        {" "}{estimate.solid_equivalent_filament_m.toFixed(2)} m solid-equivalent filament estimate (1.75 mm) ·
        {" "}{estimate.rail_gauge_line_length_mm.toFixed(1)} mm rail gauge-line length · {estimate.connector_pairs} connector pair(s)</p>}
      <div className="row">
        <button disabled={!valid || busy} onClick={() => void run(false)}>Plan repeat order</button>
        <button className="primary" disabled={!valid || !fresh || busy} onClick={() => void run(true)}>Export repeat order</button>
        {busy && <span role="status">Checking saved geometry…</span>}
      </div>
      {error && <p className="error" role="alert">{error}</p>}
      {output && <p className="package-path" data-testid="repeat-package" role="status">{output}</p>}
    </section>
  );
}
