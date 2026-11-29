import { useState } from "react";
import { ExportPanel } from "./ExportPanel";
import { PlatePreview } from "./PlatePreview";
import { rpc } from "./rpc";
import type {
  CatalogRecord, Connector, ManufacturingFinding, ManufacturingOptions, ManufacturingPlan, ManufacturingRequest,
  PlatePlacement, Point2, PrinterRef,
} from "./types";

const initial = {
  mode: "auto" as ManufacturingOptions["mode"], cuts: "", preferred: "", protected: "", min: "", max: "",
  allowance: "0", priority: "fewest_joints" as ManufacturingOptions["priority"], style: "none" as Connector["style"],
  width: "", length: "", height: "", clearance: "0.40", provenance: "user_experimental" as "user_experimental" | "measured",
  nozzle: "", material: "", reference: "",
};
type Draft = typeof initial;
type NumberField = "min" | "max" | "allowance" | "width" | "length" | "height" | "clearance" | "nozzle";
type Move = { plate: number; rotation: string; x: string; y: string };
type Accepted = { key: string; request: ManufacturingRequest; result: ManufacturingPlan; manual?: PlatePlacement[] };

function number(text: string, label: string): number {
  const value = Number(text);
  if (!text.trim() || !Number.isFinite(value)) throw new Error(`Enter a number for ${label}.`);
  return value;
}

function stations(text: string, label: string): number[] {
  return text.trim().split(/[,\s]+/).filter(Boolean).map((entry) => number(entry, label));
}

function connector(draft: Draft, printerId: string): Connector {
  if (draft.style === "none") return { style: "none" };
  let provenance: NonNullable<Connector["provenance"]> = { kind: draft.provenance };
  if (draft.provenance === "measured") {
    if (!draft.material.trim() || !draft.reference.trim()) throw new Error("Enter a material and measurement reference.");
    provenance = { kind: "measured", printer_id: printerId, nozzle_mm: number(draft.nozzle, "Measured nozzle"),
      material: draft.material.trim(), measurement_ref: draft.reference.trim() };
  }
  return {
    style: "top_slot", tongue_width_mm: number(draft.width, "Tongue width"),
    tongue_length_mm: number(draft.length, "Tongue length"), height_mm: number(draft.height, "Connector height"),
    clearance_mm: number(draft.clearance, "Connector clearance"), provenance,
  };
}

function options(draft: Draft, printerId: string): ManufacturingOptions {
  const protectedIntervals = draft.protected.trim() ? draft.protected.split(/[,;]+/).map((interval): Point2 => {
    const ends = interval.trim().split(/\s*[-–:]\s*/);
    if (ends.length !== 2) throw new Error("Enter protected intervals as start–end, separated by commas.");
    return [number(ends[0], "Protected interval start"), number(ends[1], "Protected interval end")];
  }) : [];
  return {
    mode: draft.mode, cut_stations_mm: draft.mode === "manual" ? stations(draft.cuts, "Cut stations") : [],
    preferred_stations_mm: stations(draft.preferred, "Preferred cuts"), protected_intervals_mm: protectedIntervals,
    min_segment_mm: draft.min ? number(draft.min, "Minimum length") : undefined,
    max_segment_mm: draft.max ? number(draft.max, "Maximum length") : undefined,
    allowance_mm: number(draft.allowance, "Print allowance"), priority: draft.priority,
    material: draft.material.trim() || undefined, connector: connector(draft, printerId),
  };
}

function moveFrom(pose: PlatePlacement): Move {
  return { plate: pose.plate_index, rotation: String(pose.rotation_deg),
    x: String(pose.translation_mm[0]), y: String(pose.translation_mm[1]) };
}

function short(value: number): string {
  return Number(value.toFixed(3)).toString();
}

export function ManufacturingPanel({ params, printer, sourceReady, projectRoot, catalogRecord }: {
  params: Record<string, unknown>; printer: PrinterRef | null; sourceReady: boolean; projectRoot: string;
  catalogRecord: CatalogRecord | null;
}) {
  const [draft, setDraft] = useState<Draft>(initial);
  const [accepted, setAccepted] = useState<Accepted | null>(null);
  const [busy, setBusy] = useState<"plan" | "place" | "attach" | null>(null);
  const [attachment, setAttachment] = useState<{ planId: string; assetId: string; revision: number } | null>(null);
  const [error, setError] = useState("");
  const [findings, setFindings] = useState<ManufacturingFinding[]>([]);
  const [refused, setRefused] = useState<"plan" | "place" | null>(null);
  const [plateIndex, setPlateIndex] = useState(0);
  const [partId, setPartId] = useState("");
  const [move, setMove] = useState<Move | null>(null);
  const [dialog, setDialog] = useState<"manufacturing" | "coupon" | null>(null);
  const [coupon, setCoupon] = useState<{ connector: Connector; printer: PrinterRef } | null>(null);
  const key = JSON.stringify({ params, printer, draft });
  const plan = accepted?.result;
  const fresh = sourceReady && accepted?.key === key;
  const poses = plan?.plates.flatMap((plate) => plate.placements) ?? [];
  const active = poses.find((pose) => pose.part_id === partId);
  const displayed = plan?.plates.find((plate) => plate.plate_index === plateIndex);
  const editor = move ?? (active ? moveFrom(active) : null);
  const freshForPlacement = fresh && refused !== "plan" && !busy;
  const canExport = fresh && !busy && !move && !refused && !!plan?.plan_id;
  const matchesCatalog = catalogRecord !== null && plan?.source_hash === catalogRecord.source_hash;
  const attached = attachment !== null && attachment.planId === plan?.plan_id &&
    attachment.assetId === catalogRecord?.asset_id && attachment.revision === catalogRecord?.revision;
  const nextPlate = plan ? Math.max(...plan.plates.map((plate) => plate.plate_index)) + 1 : 0;
  const shownFindings = [...findings, ...(plan?.findings ?? []).filter((finding) =>
    !findings.some((refusal) => (refusal.code ?? refusal.rule_id) === (finding.code ?? finding.rule_id)))];

  function field<K extends keyof Draft>(name: K, value: Draft[K]) {
    setDraft((current) => ({ ...current, [name]: value }));
  }

  function numeric(name: NumberField, label: string) {
    return <label key={name}>{label}<input type="number" step="any" value={draft[name]}
      onChange={(event) => field(name, event.target.value)} /></label>;
  }

  function selectPart(id: string, targetPlate?: number) {
    const pose = poses.find((item) => item.part_id === id);
    setPartId(id);
    setPlateIndex(targetPlate ?? pose?.plate_index ?? 0);
    setMove(null);
    if (refused === "place") {
      setRefused(null);
      setError("");
      setFindings([]);
    }
  }

  async function recalculate() {
    if (!printer || !sourceReady || busy) return;
    setBusy("plan");
    setError("");
    setFindings([]);
    try {
      const request = { params, printer, options: options(draft, printer.id) };
      const result = await rpc<ManufacturingPlan>("manufacturing.plan", request);
      if (!result.plan_id) {
        setFindings(result.findings);
        setRefused("plan");
        return;
      }
      setAccepted({ key, request, result });
      setRefused(null);
      setMove(null);
      setPartId(result.parts[0].id);
      setPlateIndex(result.plates.find((plate) => plate.placements.some((pose) => pose.part_id === result.parts[0].id))!.plate_index);
    } catch (problem) {
      setError(problem instanceof Error ? problem.message : String(problem));
      setRefused("plan");
    } finally {
      setBusy(null);
    }
  }

  async function applyPlacement() {
    if (!accepted || !plan?.plan_id || !move || !freshForPlacement) return;
    setBusy("place");
    setError("");
    setFindings([]);
    try {
      const { plate, rotation, x, y } = move;
      const placements = poses.map((pose) => pose.part_id === partId ? {
        ...pose, plate_index: plate, rotation_deg: number(rotation, "Rotation"),
        translation_mm: [number(x, "X"), number(y, "Y")] as Point2,
      } : pose);
      const result = await rpc<ManufacturingPlan>("manufacturing.place", {
        ...accepted.request, plan_id: plan.plan_id, placements, previous_placements: accepted.manual,
      });
      if (!result.plan_id) {
        setFindings(result.findings);
        setRefused("place");
        return;
      }
      setAccepted({ ...accepted, result, manual: result.plates.flatMap((item) => item.placements) });
      setRefused(null);
      setMove(null);
      setPlateIndex(plate);
    } catch (problem) {
      setError(problem instanceof Error ? problem.message : String(problem));
      setRefused("place");
    } finally {
      setBusy(null);
    }
  }

  function openCoupon() {
    if (!printer || busy) return;
    try {
      setCoupon({ connector: connector(draft, printer.id), printer });
      setDialog("coupon");
      setError("");
    } catch (problem) {
      setError(problem instanceof Error ? problem.message : String(problem));
    }
  }

  async function attachGeometry() {
    if (!canExport || !accepted || !plan?.plan_id || !catalogRecord || !matchesCatalog) return;
    setError("");
    setBusy("attach");
    try {
      const { printer, options } = accepted.request;
      await rpc("catalog.attach_geometry", {
        asset_id: catalogRecord.asset_id, revision: catalogRecord.revision, printer, options,
        plan_id: plan.plan_id, placements: accepted.manual, formats: ["stl", "step"],
      });
      setAttachment({ planId: plan.plan_id, assetId: catalogRecord.asset_id, revision: catalogRecord.revision });
    } catch (problem) {
      setError(problem instanceof Error ? problem.message : String(problem));
    } finally {
      setBusy(null);
    }
  }

  return (
    <section className="manufacturing-panel" aria-labelledby="manufacturing-heading">
      <div className="manufacturing-title">
        <div>
          <h2 id="manufacturing-heading">Manufacturing plan</h2>
          {accepted && !fresh && <span className="manufacturing-hint">Inputs changed. Recalculate to export.</span>}
        </div>
        <div className="row">
          {catalogRecord && <button disabled={!canExport || !matchesCatalog} onClick={() => void attachGeometry()}>
            Attach geometry to catalog
          </button>}
          <button className="primary" disabled={!canExport} onClick={() => setDialog("manufacturing")}>Export plan…</button>
        </div>
      </div>
      {catalogRecord && <p className="manufacturing-hint">Catalog target · {catalogRecord.name} · Revision {catalogRecord.revision}</p>}
      {attached && fresh && <p className="catalog-production" role="status">Verified geometry saved to the catalog.</p>}
      <div className="manufacturing-grid">
        <div className="manufacturing-options">
          <form onSubmit={(event) => { event.preventDefault(); void recalculate(); }}>
            <fieldset disabled={!!busy}>
              <legend>Segmentation</legend>
              <label>Cut mode<select aria-label="Cut mode" value={draft.mode}
                onChange={(event) => field("mode", event.target.value as Draft["mode"])}>
                <option value="auto">Automatic</option><option value="manual">Manual</option>
              </select></label>
              {draft.mode === "manual" && <label>Cut stations (mm)<input value={draft.cuts}
                placeholder="150" onChange={(event) => field("cuts", event.target.value)} /></label>}
              <label>Preferred cuts (mm)<input value={draft.preferred} onChange={(event) => field("preferred", event.target.value)} /></label>
              <label>Protected intervals (mm)<input value={draft.protected}
                placeholder="140–160" onChange={(event) => field("protected", event.target.value)} /></label>
              <div className="manufacturing-fields">
                {numeric("min", "Minimum length (mm)")}{numeric("max", "Maximum length (mm)")}
              </div>
              <label>Optimization priority<select aria-label="Optimization priority" value={draft.priority}
                onChange={(event) => field("priority", event.target.value as Draft["priority"])}>
                <option value="fewest_joints">Fewest joints</option><option value="plate_utilization">Plate utilization</option>
              </select></label>
              {numeric("allowance", "Print allowance (mm)")}
            </fieldset>
            <fieldset disabled={!!busy}>
              <legend>Connectors</legend>
              <label>Connector style<select aria-label="Connector style" value={draft.style}
                onChange={(event) => field("style", event.target.value as Draft["style"])}>
                <option value="none">None</option><option value="top_slot">Flat tongue and open-top slot</option>
              </select></label>
              {draft.style === "top_slot" && <>
                <div className="manufacturing-fields">
                  {numeric("width", "Tongue width (mm)")}{numeric("length", "Tongue length (mm)")}
                  {numeric("height", "Connector height (mm)")}{numeric("clearance", "Connector clearance (mm)")}
                </div>
                <label>Calibration source<select aria-label="Calibration source" value={draft.provenance}
                  onChange={(event) => field("provenance", event.target.value as Draft["provenance"])}>
                  <option value="user_experimental">Experimental dimensions</option><option value="measured">Measured clearance</option>
                </select></label>
                {draft.provenance === "user_experimental"
                  ? <p className="manufacturing-hint">Experimental dimensions · unverified until measured</p>
                  : <>
                    {numeric("nozzle", "Measured nozzle (mm)")}
                    <label>Material<input value={draft.material} onChange={(event) => field("material", event.target.value)} /></label>
                    <label>Measurement reference<input value={draft.reference} onChange={(event) => field("reference", event.target.value)} /></label>
                  </>}
                <button type="button" disabled={!printer} onClick={openCoupon}>Export connector coupon…</button>
              </>}
            </fieldset>
            <button type="submit" className="primary" disabled={!printer || !sourceReady || !!busy}>Recalculate</button>
            {busy && <span className="manufacturing-hint" role="status">{busy === "plan" ? "Calculating plan…" :
              busy === "place" ? "Checking placement…" : "Verifying and storing geometry…"}</span>}
            {!printer && <p className="manufacturing-hint">Select a printer to plan a layout.</p>}
          </form>
        </div>
        <div className="manufacturing-layout">
          {(error || refused) && <div className="manufacturing-refusal" role="alert">
            {error || (refused === "plan" ? "The core could not produce a plan." : "The core refused this placement.")}
            {accepted && <> Showing the last accepted layout.</>}
          </div>}
          {shownFindings.length > 0 && <details open={!!refused} data-testid="manufacturing-findings">
            <summary>Planning findings</summary>
            <ul>{shownFindings.map((finding, index) => <li key={index}>
              <strong>{finding.code ?? finding.rule_id}</strong> {finding.what ?? finding.why} {finding.action}
            </li>)}</ul>
          </details>}
          {plan && displayed && <>
            <div className="plate-toolbar">
              <label>Plate<select aria-label="Plate" value={plateIndex} disabled={!!busy} onChange={(event) => {
                const target = plan.plates.find((plate) => plate.plate_index === Number(event.target.value));
                if (target) selectPart(target.placements[0].part_id, target.plate_index);
              }}>
                {plan.plates.map((plate) => <option key={plate.plate_index} value={plate.plate_index}>
                  {plate.plate_index + 1}
                </option>)}
              </select></label>
              <span className="manufacturing-hint">{short(displayed.used_fraction * 100)}% reserved · {
                plan.placement_method === "manual" ? "Manual placement" : "Heuristic placement"}</span>
            </div>
            <PlatePreview bed={plan.bed} plate={displayed} parts={plan.parts} selected={partId}
              onSelect={(id) => { if (!busy) selectPart(id); }} />
            <p className="manufacturing-hint">{plan.bed.description} · {plan.bed.max_z_mm} mm max Z</p>
            <section className="assembly" aria-labelledby="assembly-heading">
              <h3 id="assembly-heading">Assembly order</h3>
              <ol>{plan.parts.map((part) => {
                const pose = poses.find((item) => item.part_id === part.id);
                return <li key={part.id} data-testid="assembly-part" data-part-id={part.id}><code>{part.id}</code>
                  <span>{part.station_range_mm.map(short).join("–")} mm · Plate {pose ? pose.plate_index + 1 : "—"}</span>
                </li>;
              })}</ol>
              {plan.joints.length > 0 && <details><summary>Seams</summary><ul>{plan.joints.map((joint) => (
                <li key={joint.id}>{joint.endpoint_ids.join(" → ")} · {joint.verification}</li>
              ))}</ul></details>}
            </section>
            {editor && <fieldset disabled={!freshForPlacement}>
              <legend>Placement</legend>
              <div className="manufacturing-fields">
                <label>Part<select aria-label="Part" value={partId} onChange={(event) => selectPart(event.target.value)}>
                  {plan.parts.map((part, index) => <option key={part.id} value={part.id}>{index + 1} · {part.id}</option>)}
                </select></label>
                <label>Move to plate<select aria-label="Move to plate" value={editor.plate}
                  onChange={(event) => setMove({ ...editor, plate: Number(event.target.value) })}>
                  {plan.plates.map((plate) => <option key={plate.plate_index} value={plate.plate_index}>{plate.plate_index + 1}</option>)}
                  <option value={nextPlate}>New plate ({nextPlate + 1})</option>
                </select></label>
                {([["rotation", "Rotation (°)"], ["x", "X (mm)"], ["y", "Y (mm)"]] as const).map(([name, label]) => (
                  <label key={name}>{label}<input type="number" step="any" value={editor[name]}
                    onChange={(event) => setMove({ ...editor, [name]: event.target.value })} /></label>
                ))}
              </div>
              <div className="row">
                <button disabled={!move} onClick={() => void applyPlacement()}>Apply placement</button>
                {move && <button onClick={() => selectPart(partId)}>Discard move</button>}
              </div>
            </fieldset>}
          </>}
        </div>
      </div>
      {dialog === "manufacturing" && canExport && accepted && plan?.plan_id && <ExportPanel
        kind="manufacturing" request={{ ...accepted.request, plan_id: plan.plan_id, placements: accepted.manual }}
        projectRoot={projectRoot} onClose={() => setDialog(null)} />}
      {dialog === "coupon" && coupon && <ExportPanel kind="coupon" request={coupon} projectRoot={projectRoot}
        onClose={() => setDialog(null)} />}
    </section>
  );
}
