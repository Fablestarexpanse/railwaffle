import { useMemo, useState } from "react";
import { rpc } from "./rpc";
import type { PrinterSummary } from "./types";

export type CustomPrinter = Record<"x_mm" | "y_mm" | "z_mm" | "nozzle_mm" | "margin_mm", number | undefined>;
const CUSTOM_LABELS: Record<keyof CustomPrinter, string> = { x_mm: "Bed X", y_mm: "Bed Y", z_mm: "Max Z", nozzle_mm: "Nozzle", margin_mm: "Margin" };

export function matches(p: PrinterSummary, query: string): boolean {
  const text = [p.manufacturer, p.name, ...p.aliases].join(" ").toLowerCase();
  return query.toLowerCase().split(/\s+/).filter(Boolean).every((w) => text.includes(w));
}

export function PrinterPicker(props: {
  printers: PrinterSummary[]; printerId: string; setPrinterId: (id: string) => void;
  custom: CustomPrinter; setCustom: (c: CustomPrinter) => void; onSaved: (id: string) => Promise<void>;
}) {
  const { printers, printerId, setPrinterId, custom, setCustom, onSaved } = props;
  const [query, setQuery] = useState("");
  const [name, setName] = useState("");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const groups = useMemo(() => {
    const g: Record<string, PrinterSummary[]> = {};
    printers.filter((p) => p.id === "custom" || p.id === printerId || matches(p, query))
      .forEach((p) => (g[p.manufacturer || "Other"] ??= []).push(p));
    return g;
  }, [printers, query, printerId]);
  const selected = printers.find((p) => p.id === printerId);
  const canSave = name.trim() && [custom.x_mm, custom.y_mm, custom.z_mm, custom.nozzle_mm].every((value) => value !== undefined && value > 0);

  async function save() {
    setSaving(true);
    setError(null);
    try {
      const saved = await rpc<{ id: string }>("printer.save_user", { entry: {
        manufacturer: "My printers", model: name.trim(), process: "fdm", nozzle_mm_default: custom.nozzle_mm,
        bed: { shape: "rect", x_mm: custom.x_mm, y_mm: custom.y_mm, max_z_mm: custom.z_mm } } });
      await onSaved(`user:${saved.id}`);
    } catch (error) {
      setError(error instanceof Error ? error.message : String(error));
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="printer">
      <label htmlFor="printer_search">Search printers</label>
      <input id="printer_search" value={query} placeholder="e.g. bambu mini" onChange={(e) => setQuery(e.target.value)} />
      <label htmlFor="printer">Printer</label>
      <select id="printer" value={printerId} onChange={(e) => setPrinterId(e.target.value)}>
        <option value="">No printer selected</option>
        {Object.entries(groups).map(([maker, list]) => (
          <optgroup key={maker} label={maker}>
            {list.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
          </optgroup>))}
      </select>
      {selected?.bed && <span data-testid="printer-bed">{selected.bed} nominal</span>}
      {selected?.verification === "unverified" &&
        <span className="badge exp" title="Bed size not yet checked against the manufacturer's page (RT-010)">unverified size</span>}
      {printerId === "custom" && (
        <>
          <div className="printer-dimensions">
            {(Object.keys(CUSTOM_LABELS) as (keyof CustomPrinter)[]).map((k) => (
              <div key={k}><label htmlFor={`p_${k}`}>{CUSTOM_LABELS[k]}</label>
                <input id={`p_${k}`} type="number" step="any" value={custom[k] ?? ""} onChange={(e) => setCustom({ ...custom, [k]: e.target.value === "" ? undefined : e.target.valueAsNumber })} /></div>))}
          </div>
          <label htmlFor="printer_name">Name</label>
          <input id="printer_name" value={name} onChange={(e) => setName(e.target.value)} />
          <button disabled={!canSave || saving} onClick={save}>{saving ? "Saving…" : "Save as my printer"}</button>
        </>)}
      {error && <p role="alert" className="error">{error}</p>}
    </div>
  );
}
