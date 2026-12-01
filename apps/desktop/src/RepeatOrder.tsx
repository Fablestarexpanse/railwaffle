import { useEffect, useState } from "react";
import { rpc } from "./rpc";
import type { PrinterRef } from "./types";

export type OrderLine = { asset_id: string; name: string; revision: number; package_id: string; quantity: number };
type PackageKey = Pick<OrderLine, "asset_id" | "revision" | "package_id">;
type OrderStock = PackageKey & { required: number; on_hand: number; from_stock: number; to_print: number };
type OrderPlan = { order_id: string; inventory?: OrderStock[]; estimates: {
  plate_count: number; solid_volume_mm3: number; solid_equivalent_filament_m: number;
  rail_gauge_line_length_mm: number; connector_pairs: number;
} };

function packageKey({ asset_id, revision, package_id }: PackageKey): string {
  return `${asset_id}:${revision}:${package_id}`;
}

function StockCount({ line, onSave }: { line: OrderLine; onSave: (line: PackageKey, count: number) => Promise<void> }) {
  const { asset_id, revision, package_id } = line;
  const [saved, setSaved] = useState<number | null>(null);
  const [count, setCount] = useState("");
  const [error, setError] = useState("");
  const onHand = Number(count);
  const valid = saved !== null && count !== "" && Number.isInteger(onHand) && onHand >= 0 && onHand <= 2147483647;

  useEffect(() => {
    let active = true;
    rpc<{ on_hand: number }>("catalog.get_stock", { asset_id, revision, package_id })
      .then(({ on_hand }) => {
        if (active) {
          setSaved(on_hand);
          setCount(String(on_hand));
        }
      })
      .catch((problem: unknown) => { if (active) setError(problem instanceof Error ? problem.message : String(problem)); });
    return () => { active = false; };
  }, [asset_id, revision, package_id]);

  async function save() {
    setError("");
    try {
      await onSave({ asset_id, revision, package_id }, onHand);
      setSaved(onHand);
    } catch (problem) {
      setError(problem instanceof Error ? problem.message : String(problem));
    }
  }

  return <div className="row">
    <label>Sets on hand<input aria-label={`Sets on hand for ${line.name}, revision ${revision}, package ${package_id.slice(0, 8)}`}
      type="number" min="0" max="2147483647" value={count} disabled={saved === null}
      onChange={(event) => setCount(event.target.value)} /></label>
    <button disabled={!valid || onHand === saved} onClick={() => void save()}>Save stock</button>
    {error && <p className="error" role="alert">{error}</p>}
  </div>;
}

export function RepeatOrder({ lines, onChange, printer, projectRoot }: {
  lines: OrderLine[]; onChange: (lines: OrderLine[]) => void; printer: PrinterRef | null; projectRoot: string;
}) {
  const [material, setMaterial] = useState("PLA");
  const [allowance, setAllowance] = useState("0.5");
  const [useInventory, setUseInventory] = useState(false);
  const [stockVersion, setStockVersion] = useState(0);
  const [planned, setPlanned] = useState<{ key: string; plan: OrderPlan } | null>(null);
  const [busy, setBusy] = useState(false);
  const [savingStock, setSavingStock] = useState(false);
  const [error, setError] = useState("");
  const [output, setOutput] = useState("");
  const items = lines.map(({ asset_id, revision, package_id, quantity }) => ({ asset_id, revision, package_id, quantity }));
  const payload = { items, printer, material: material.trim(), allowance_mm: Number(allowance), use_inventory: useInventory };
  const key = JSON.stringify([payload, useInventory ? stockVersion : 0]);
  const valid = !!printer && !!material.trim() && Number(allowance) >= 0.05 &&
    lines.length > 0 && lines.every((line) => Number.isInteger(line.quantity) && line.quantity >= 1 && line.quantity <= 256);
  const fresh = planned?.key === key;
  const readyToExport = fresh && planned.plan.estimates.plate_count > 0;

  async function saveStock(line: PackageKey, on_hand: number) {
    setSavingStock(true);
    try {
      await rpc("catalog.set_stock", { ...line, on_hand });
      setStockVersion((version) => version + 1);
      if (useInventory) setOutput("");
    } finally {
      setSavingStock(false);
    }
  }

  async function run(exporting: boolean) {
    if (busy || savingStock || !valid || (exporting && !readyToExport)) return;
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
  const counts = new Map((fresh ? planned.plan.inventory : [])?.map((line) => [packageKey(line), line]));
  return (
    <section className="catalog-order" aria-labelledby="repeat-title">
      <h3 id="repeat-title">Repeat-print order</h3>
      <fieldset disabled={busy || savingStock}>
        <legend>Saved parts</legend>
        {lines.map((line, index) => <div className="row" key={packageKey(line)}>
          <span>{line.name} · Revision {line.revision} · Package {line.package_id.slice(0, 8)}</span>
          <label>Quantity<input aria-label={`Quantity for ${line.name}, revision ${line.revision}`}
            type="number" min="1" max="256" value={line.quantity || ""}
            onChange={(event) => onChange(lines.map((item, i) => i === index ? { ...item, quantity: Number(event.target.value) } : item))} /></label>
          <button onClick={() => onChange(lines.filter((_, i) => i !== index))}>Remove</button>
          <StockCount line={line} onSave={saveStock} />
          {counts.has(packageKey(line)) && <StockSummary count={counts.get(packageKey(line))!} />}
        </div>)}
        <div className="row">
          <label>Print material<input value={material} onChange={(event) => setMaterial(event.target.value)} /></label>
          <label>Order allowance per side (mm)<input type="number" min="0.05" step="any" value={allowance}
            onChange={(event) => setAllowance(event.target.value)} /></label>
        </div>
        <label className="stock-toggle"><input type="checkbox" checked={useInventory} onChange={(event) => {
          setUseInventory(event.target.checked);
          setOutput("");
        }} /> Use stock on hand</label>
      </fieldset>
      {!printer && <p>Select a printer to check the order.</p>}
      {estimate?.plate_count === 0 && <p data-testid="repeat-estimate">Stock covers this order. Nothing to print.</p>}
      {!!estimate?.plate_count && <p data-testid="repeat-estimate">{estimate.plate_count} plate(s) ·
        {" "}{estimate.solid_volume_mm3.toFixed(1)} mm³ solid volume ·
        {" "}{estimate.solid_equivalent_filament_m.toFixed(2)} m solid-equivalent filament estimate (1.75 mm) ·
        {" "}{estimate.rail_gauge_line_length_mm.toFixed(1)} mm rail gauge-line length · {estimate.connector_pairs} connector pair(s)</p>}
      <div className="row">
        <button disabled={!valid || busy || savingStock} onClick={() => void run(false)}>Plan repeat order</button>
        <button className="primary" disabled={!valid || !readyToExport || busy || savingStock} onClick={() => void run(true)}>Export repeat order</button>
        {busy && <span role="status">Checking saved geometry…</span>}
      </div>
      {error && <p className="error" role="alert">{error}</p>}
      {output && <p className="package-path" data-testid="repeat-package" role="status">{output}</p>}
    </section>
  );
}

function StockSummary({ count }: { count: OrderStock }) {
  return <span data-testid="repeat-stock">{count.required} required · {count.on_hand} on hand · {count.from_stock} from stock · {count.to_print} to print</span>;
}
