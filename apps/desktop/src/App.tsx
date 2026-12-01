import { useEffect, useState } from "react";
import "./App.css";
import { CalibrationResults } from "./CalibrationResults";
import { CatalogPanel } from "./CatalogPanel";
import { CommercialTrack } from "./CommercialTrack";
import { ExportPanel } from "./ExportPanel";
import { LayoutView } from "./LayoutView";
import { ManufacturingPanel } from "./ManufacturingPanel";
import { ParamsPanel } from "./ParamsPanel";
import { PlanEditor } from "./PlanEditor";
import { PrinterPicker, type CustomPrinter } from "./PrinterPicker";
import { rpc } from "./rpc";
import { StatusBar } from "./StatusBar";
import { TurnoutPanel } from "./TurnoutPanel";
import { isSCurve } from "./trackShape";
import type { CatalogRecord, Finding, Meta, PrinterRef, PrinterSummary, RailProfile, Scale } from "./types";
import { useGenerate } from "./useGenerate";
import { Viewport, type View } from "./Viewport";

const INITIAL_PARAMS = { scale_id: "nmra-ho", kind: "straight", length_mm: 120 };
type WorkshopView = View | "edit" | "layout";
const VIEWS: Record<WorkshopView, string> = { "3d": "3D", top: "Top", side: "Side", edit: "Edit shape", layout: "Layout" };

type Catalog = { meta: Meta; scales: Scale[]; rails: RailProfile[]; printers: PrinterSummary[] };
type Dialog = "track" | "calibration" | "calibration-results" | "commercial";

function removeSeatCalibration(params: Record<string, unknown>, resetClearance: boolean) {
  const next = { ...params };
  delete next.seat_calibration;
  if (resetClearance) delete next.seat_clearance_mm;
  return next;
}

export default function App() {
  const [catalog, setCatalog] = useState<Catalog | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [loadAttempt, setLoadAttempt] = useState(0);
  const [generationAttempt, setGenerationAttempt] = useState(0);
  const [params, setParams] = useState<Record<string, unknown>>(INITIAL_PARAMS);
  const [copiedDefaults, setCopiedDefaults] = useState<string[]>([]);
  const [printerId, setPrinterId] = useState("");
  const [custom, setCustom] = useState<CustomPrinter>({ x_mm: 256, y_mm: 256, z_mm: 250, nozzle_mm: 0.4, margin_mm: 5 });
  const [overrides, setOverrides] = useState<object[]>([]);
  const [advanced, setAdvanced] = useState(false);
  const [view, setView] = useState<WorkshopView>("3d");
  const [dialog, setDialog] = useState<Dialog | null>(null);
  const [workspace, setWorkspace] = useState<"track" | "manufacturing" | "catalog" | "turnout">("track");
  const [catalogRecord, setCatalogRecord] = useState<CatalogRecord | null>(null);
  const manufacturing = workspace === "manufacturing";

  useEffect(() => {
    let current = true;
    Promise.all([rpc<Meta>("meta.version"), rpc<Scale[]>("scale.list"), rpc<RailProfile[]>("rail_profile.list"),
      rpc<PrinterSummary[]>("printer.list")])
      .then(([meta, scales, rails, printers]) => { if (current) setCatalog({ meta, scales, rails, printers }); })
      .catch((error: unknown) => { if (current) setLoadError(error instanceof Error ? error.message : String(error)); });
    return () => { current = false; };
  }, [loadAttempt]);

  const printer: PrinterRef | null = printerId === "" ? null : printerId === "custom" ? { id: "custom", ...custom } : { id: printerId };
  const state = useGenerate(params, printer, overrides, catalog !== null, generationAttempt);
  const scale = catalog?.scales.find((entry) => entry.id === params.scale_id);
  const sCurve = isSCurve(params);

  function editParams(next: Record<string, unknown>) {
    if (next.manufacturing_mode === "fully_printed" && next.seat_calibration) {
      next = removeSeatCalibration(next, true);
    }
    if (params.seat_calibration && next.seat_calibration === params.seat_calibration) {
      if (params.rail_profile_id !== next.rail_profile_id) next = removeSeatCalibration(next, true);
      else if (params.seat_clearance_mm !== next.seat_clearance_mm) next = removeSeatCalibration(next, false);
    }
    setParams(next);
    setCopiedDefaults((defaults) => defaults.filter((key) => Object.is(params[key], next[key])));
    setOverrides([]);
  }

  function chooseScale(id: string) {
    const current = params.seat_calibration ? removeSeatCalibration(params, true) : params;
    if (id === "custom" && scale) {
      const { rail_profile, ...defaults } = scale.experimental_defaults;
      const source = { ...defaults, rail_profile_id: rail_profile };
      setCopiedDefaults(Object.keys(source).filter((key) => current[key] === undefined));
      setParams({
        ...Object.fromEntries(Object.entries(current).filter(([, value]) => value !== undefined)),
        ...Object.fromEntries(Object.entries(source).filter(([key]) => current[key] === undefined)),
        scale_id: id,
        custom_scale: { label: "My scale", ratio: scale.ratio, model_gauge_mm: scale.model_gauge_mm },
      });
    } else {
      setParams({ ...Object.fromEntries(Object.entries(current).filter(([key]) => key !== "custom_scale" && !copiedDefaults.includes(key))), scale_id: id });
      setCopiedDefaults([]);
    }
    setOverrides([]);
  }

  function chooseGenerator(kind: "straight" | "curve" | "transition", reverse = false) {
    setWorkspace("track");
    if (params.kind === kind && sCurve === reverse) return;
    const next = { ...params, kind } as Record<string, unknown>;
    if (kind !== "curve") delete next.cant_mm;
    if (kind !== "transition") {
      delete next.start_crosslevel_mm;
      delete next.end_crosslevel_mm;
    }
    if (kind !== "straight" && next.manufacturing_mode === "fully_printed") {
      delete next.manufacturing_mode;
    }
    if (kind !== "straight") {
      delete next.end_joiner;
      delete next.joiner_clearance_mm;
      delete next.joiner_style;
    }
    if (kind === "curve") {
      editParams({ ...next, radius_mm: params.radius_mm ?? 457.2, angle_deg: params.angle_deg ?? 30 });
    } else if (kind === "transition") {
      const radius = typeof params.radius_mm === "number" && params.radius_mm > 0 ? params.radius_mm : 457.2;
      const sign = typeof params.angle_deg === "number" && params.angle_deg < 0 ? -1 : 1;
      const start = isSCurve(next) ? 0 : (params.start_curvature_per_mm ?? 0);
      editParams({ ...next, length_mm: params.length_mm ?? 120,
        start_curvature_per_mm: reverse ? sign / radius : start,
        end_curvature_per_mm: reverse ? -sign / radius : (params.end_curvature_per_mm ?? 1 / 457.2) });
    } else {
      editParams({ ...next, length_mm: params.length_mm ?? 120 });
    }
  }

  function editSaved(record: CatalogRecord) {
    setParams(record.snapshot.params);
    setCopiedDefaults([]);
    setOverrides(record.snapshot.findings.flatMap((finding) => finding.override ? [finding.override] : []));
    setWorkspace("track");
  }

  async function printerSaved(id: string) {
    const printers = await rpc<PrinterSummary[]>("printer.list");
    setCatalog((current) => current && { ...current, printers });
    setPrinterId(id);
  }

  function recordOverride(rule_id: string, reason: string, requested: Finding["value"]) {
    setOverrides((current) => [...current, { rule_id, reason, requested, component: params.kind, scope: "this design" }]);
  }

  if (!catalog) return (
    <main className="startup">
      <h1>Track Workshop</h1>
      {loadError ? <>
        <p role="alert">RailWaffle could not reach the geometry core. {loadError}</p>
        <button onClick={() => { setLoadError(null); setLoadAttempt((attempt) => attempt + 1); }}>Retry</button>
      </> : <p role="status">Connecting to the geometry core…</p>}
    </main>
  );

  return (
    <div className={workspace !== "track" ? "app manufacturing-open" : "app"}
      onDragOver={(event) => { if (event.dataTransfer.types.includes("Files")) event.preventDefault(); }}
      onDrop={(event) => { if (event.dataTransfer.types.includes("Files")) event.preventDefault(); }}>
      <header className="top">
        <div className="identity"><span className="rail-mark" aria-hidden="true" /><span className="brand">RailWaffle</span></div>
        <h1>Track Workshop</h1>
        <div className="top-controls">
          <label htmlFor="scale">Scale</label>
          <select id="scale" value={params.scale_id as string} onChange={(event) => chooseScale(event.target.value)}>
            {catalog.scales.map((entry) => <option key={entry.id} value={entry.id}>{entry.label}</option>)}
            <option value="custom">Custom scale and gauge…</option>
          </select>
          {workspace !== "turnout" && <button className="primary" disabled={state.busy || !state.result?.model} onClick={() => setDialog("track")}>Export…</button>}
        </div>
      </header>
      <aside className="panel left">
        <nav aria-label="Track generators">
          <h2>Track generators</h2>
          <button className="gen" aria-pressed={workspace !== "turnout" && params.kind === "straight"} onClick={() => chooseGenerator("straight")}>Straight track</button>
          <button className="gen" aria-pressed={workspace !== "turnout" && params.kind === "curve"} onClick={() => chooseGenerator("curve")}>Circular curve</button>
          <button className="gen" aria-pressed={workspace !== "turnout" && params.kind === "transition" && !sCurve} onClick={() => chooseGenerator("transition")}>Transition curve</button>
          <button className="gen" aria-pressed={workspace !== "turnout" && sCurve} onClick={() => chooseGenerator("transition", true)}>S-curve</button>
          <button className="gen" aria-pressed={workspace === "turnout"} onClick={() => setWorkspace("turnout")}>Turnout base</button>
          <h2>Production</h2>
          <button className="gen" aria-pressed={manufacturing} onClick={() => setWorkspace(manufacturing ? "track" : "manufacturing")}>
            Manufacturing plan
          </button>
          <button className="gen" aria-pressed={workspace === "catalog"}
            onClick={() => setWorkspace(workspace === "catalog" ? "track" : "catalog")}>Asset catalog</button>
          <button className="gen" onClick={() => setDialog("commercial")}>Commercial track…</button>
          <h2>Test prints</h2>
          <button className="gen" onClick={() => setDialog("calibration")}>Calibration kit…</button>
          <button className="gen" onClick={() => setDialog("calibration-results")}>Calibration results…</button>
        </nav>
        <section className="printer-section" aria-labelledby="printer-heading">
          <h2 id="printer-heading">Print setup</h2>
          <PrinterPicker printers={catalog.printers} printerId={printerId} setPrinterId={setPrinterId}
            custom={custom} setCustom={setCustom} onSaved={printerSaved} />
        </section>
        <p className="engine">Core {catalog.meta.version} · mm</p>
      </aside>
      <main className="center" aria-label="Track preview" hidden={workspace !== "track"}>
        <div className="viewport-toolbar">
          <h2>Preview</h2>
          <div className="views" role="group" aria-label="Camera view">
            {(Object.keys(VIEWS) as WorkshopView[]).map((key) => <button key={key} aria-pressed={view === key} onClick={() => setView(key)}>{VIEWS[key]}</button>)}
          </div>
        </div>
        {view === "edit" && state.result?.model &&
          <PlanEditor model={state.result.model} preview={state.result.preview} params={params} onChange={editParams} />}
        {view !== "edit" && view !== "layout" &&
          <Viewport preview={state.result?.preview ?? null} model={state.result?.model ?? null} view={view} />}
        <LayoutView hidden={view !== "layout"} result={!state.busy && !state.error ? state.result : null}
          printer={printer} projectRoot={catalog.meta.project_root} />
        {view !== "edit" && view !== "layout" && state.result?.preview && <div className="viewport-legend"><span aria-hidden="true" />
          {state.result.preview.rails.length ? "Metal rails · preview only" : "Printed rails · part of the solid"}
        </div>}
      </main>
      <main className="center manufacturing-shell" aria-label="Manufacturing" hidden={!manufacturing}>
        <ManufacturingPanel params={params} printer={printer} projectRoot={catalog.meta.project_root} catalogRecord={catalogRecord}
          sourceReady={!state.busy && state.result?.statuses.geometry === "valid"} />
      </main>
      {workspace === "catalog" && <main className="center manufacturing-shell" aria-label="Catalog">
        <CatalogPanel record={catalogRecord} onSelect={setCatalogRecord} onEdit={editSaved}
          params={params} overrides={overrides} canSave={!state.busy && state.result?.statuses.geometry === "valid"}
          printer={printer} projectRoot={catalog.meta.project_root} />
      </main>}
      {workspace === "turnout" && <main className="center turnout-workspace" aria-label="Turnout base workshop">
        <TurnoutPanel scaleId={String(params.scale_id)} printer={printer} projectRoot={catalog.meta.project_root} />
      </main>}
      {workspace !== "turnout" && <><ParamsPanel params={params} setParams={editParams} scales={catalog.scales} rails={catalog.rails}
        copiedDefaults={copiedDefaults} advanced={advanced} setAdvanced={setAdvanced}
        tieSize={state.result?.model?.sleepers.size_mm}
        onRemoveSeatCalibration={() => editParams(removeSeatCalibration(params, true))} />
      <StatusBar state={state} showSourceTitle={workspace !== "track"} onOverride={recordOverride}
        onRetry={() => setGenerationAttempt((attempt) => attempt + 1)} /></>}
      {dialog === "commercial" && <CommercialTrack scales={catalog.scales} scaleId={String(params.scale_id)}
        projectRoot={catalog.meta.project_root} printer={printer}
        onClose={() => setDialog(null)} />}
      {dialog === "calibration-results" && <CalibrationResults projectRoot={catalog.meta.project_root}
        params={params} printer={printer} onClose={() => setDialog(null)}
        onApply={(next) => { editParams(next); setWorkspace("track"); setDialog(null); }} />}
      {(dialog === "track" || dialog === "calibration") &&
        <ExportPanel kind={dialog} params={params} printer={printer} projectRoot={catalog.meta.project_root}
          tieSize={state.result?.model?.sleepers.size_mm} onClose={() => setDialog(null)} />}
    </div>
  );
}
