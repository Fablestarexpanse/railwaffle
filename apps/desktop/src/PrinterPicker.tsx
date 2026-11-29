import { useMemo, useState } from "react";
import { rpc } from "./rpc";
import type { PrinterProfile, PrinterSummary } from "./types";

export type CustomPrinter = Record<"x_mm" | "y_mm" | "z_mm" | "nozzle_mm" | "margin_mm", number | undefined>;
const CUSTOM_LABELS: Record<keyof CustomPrinter, string> = { x_mm: "Bed X", y_mm: "Bed Y", z_mm: "Max Z", nozzle_mm: "Nozzle", margin_mm: "Margin" };
type PrinterCopy = { name: string; profile: PrinterProfile; x: string; y: string; height: string;
  diameter: string; margin: string; nozzle: string };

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
  const [loadingCopy, setLoadingCopy] = useState(false);
  const [copy, setCopy] = useState<PrinterCopy | null>(null);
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
        margin_mm_default: custom.margin_mm,
        bed: { shape: "rect", x_mm: custom.x_mm, y_mm: custom.y_mm, max_z_mm: custom.z_mm } } });
      await onSaved(`user:${saved.id}`);
    } catch (error) {
      setError(error instanceof Error ? error.message : String(error));
    } finally {
      setSaving(false);
    }
  }

  async function loadCopy() {
    setError(null);
    setLoadingCopy(true);
    try {
      const profile = await rpc<PrinterProfile>("printer.get", { printer: { id: printerId } });
      const { polygon_mm, max_z_mm, diameter_mm } = profile.bed;
      const xs = polygon_mm.map(([x]) => x), ys = polygon_mm.map(([, y]) => y);
      setCopy({ profile, name: `${profile.name} copy`, x: String(Math.max(...xs) - Math.min(...xs)),
        y: String(Math.max(...ys) - Math.min(...ys)), height: String(max_z_mm),
        diameter: diameter_mm == null ? "" : String(diameter_mm), margin: String(profile.margin_mm), nozzle: String(profile.nozzle_mm) });
    } catch (problem) {
      setError(problem instanceof Error ? problem.message : String(problem));
    } finally {
      setLoadingCopy(false);
    }
  }

  async function saveCopy() {
    if (!copy || saving) return;
    setError(null);
    setSaving(true);
    try {
      const source = copy.profile.bed;
      const shape = source.shape ?? "polygon";
      const size = shape === "rect" ? { x_mm: Number(copy.x), y_mm: Number(copy.y) }
        : shape === "circle" ? { diameter_mm: Number(copy.diameter) } : { polygon_mm: source.polygon_mm };
      const saved = await rpc<{ id: string }>("printer.save_user", { replace_existing: false, entry: {
        manufacturer: "My printers", model: copy.name.trim(), process: copy.profile.process ?? "fdm",
        nozzle_mm_default: Number(copy.nozzle), margin_mm_default: Number(copy.margin),
        bed: { shape, max_z_mm: Number(copy.height), excluded_regions: source.excluded_regions, ...size },
      } });
      await onSaved(`user:${saved.id}`);
      setCopy(null);
    } catch (problem) {
      setError(problem instanceof Error ? problem.message : String(problem));
    } finally {
      setSaving(false);
    }
  }

  function copyNumber(key: "x" | "y" | "height" | "diameter" | "margin" | "nozzle", label: string) {
    if (!copy) return null;
    return <label>{label}<input type="number" step="any" min={key === "margin" ? 0 : undefined} required
      value={copy[key]} onChange={(event) => setCopy({ ...copy, [key]: event.target.value })} /></label>;
  }

  return (
    <div className="printer">
      <label htmlFor="printer_search">Search printers</label>
      <input id="printer_search" value={query} placeholder="e.g. bambu mini" onChange={(e) => setQuery(e.target.value)} />
      <label htmlFor="printer">Printer</label>
      <select id="printer" value={printerId} disabled={saving || loadingCopy}
        onChange={(e) => { setPrinterId(e.target.value); setCopy(null); setError(null); }}>
        <option value="">No printer selected</option>
        {Object.entries(groups).map(([maker, list]) => (
          <optgroup key={maker} label={maker}>
            {list.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
          </optgroup>))}
      </select>
      {selected?.bed && <span data-testid="printer-bed">{selected.bed} nominal</span>}
      {selected?.verification === "unverified" &&
        <span className="badge exp" title="Bed size not yet checked against the manufacturer's page (RT-010)">unverified size</span>}
      {selected && printerId !== "custom" && !copy &&
        <button disabled={loadingCopy} onClick={() => void loadCopy()}>{loadingCopy ? "Loading profile…" : "Edit a copy…"}</button>}
      {copy && <form onSubmit={(event) => { event.preventDefault(); void saveCopy(); }}>
        <fieldset className="printer-copy" disabled={saving}>
          <legend>Printer copy</legend>
          <label>Copy name<input required value={copy.name} onChange={(event) => setCopy({ ...copy, name: event.target.value })} /></label>
          {copy.profile.bed.shape === "rect" && <>{copyNumber("x", "Copy bed X (mm)")}{copyNumber("y", "Copy bed Y (mm)")}</>}
          {copy.profile.bed.shape === "circle" && copyNumber("diameter", "Copy bed diameter (mm)")}
          {copyNumber("height", "Copy max Z (mm)")}{copyNumber("nozzle", "Copy nozzle (mm)")}{copyNumber("margin", "Copy margin (mm)")}
          <button type="submit" disabled={!copy.name.trim()}>Save printer copy</button>
          <button type="button" onClick={() => setCopy(null)}>Cancel</button>
        </fieldset>
      </form>}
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
