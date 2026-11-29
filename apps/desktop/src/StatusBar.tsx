import { useState } from "react";
import { mm } from "./geometry";
import type { Finding } from "./types";
import type { GenerationState } from "./useGenerate";

const LABEL: Record<string, string> = {
  informational: "Info", recommended_limit: "Recommended limit", elevated_risk: "Elevated risk",
  confirmed_incompatibility: "Incompatible", invalid_geometry: "Invalid geometry",
  manufacturing_limitation: "Manufacturing limit", unverified_design: "Unverified",
};

type Override = (rule: string, reason: string, requested: Finding["value"]) => void;

function FindingRow({ f, onOverride, busy }: { f: Finding; onOverride: Override; busy: boolean }) {
  const [reason, setReason] = useState("");
  return (
    <li className={`finding ${f.cls}`}>
      <strong>{LABEL[f.cls]} · {f.rule_id}</strong> {f.what}
      <div className="why">Why it matters: {f.why}</div>
      <div className="action">What you can do: {f.action}</div>
      {f.override ? <div className="override">Overridden: “{String(f.override.reason)}”</div>
        : f.overridable ? (
          <div className="override">
            <label htmlFor={`ovr_${f.rule_id}`}>Override reason for {f.rule_id}</label>
            <input id={`ovr_${f.rule_id}`} disabled={busy} value={reason} onChange={(e) => setReason(e.target.value)} />
            <button disabled={busy || !reason.trim()} aria-label={`Record override for ${f.rule_id}`}
              onClick={() => onOverride(f.rule_id, reason.trim(), f.value)}>Record override</button>
          </div>) : <div className="override">Cannot be overridden.</div>}
    </li>
  );
}

export function StatusBar({ state, onOverride, onRetry, showSourceTitle = false }: {
  state: GenerationState; onOverride: Override; onRetry: () => void; showSourceTitle?: boolean;
}) {
  const { result, busy, error } = state;
  if (error) return <footer className="status"><p className="error" role="alert">{error}</p><button onClick={onRetry}>Retry generation</button></footer>;
  if (!result) return <footer className="status" role="status">{busy ? "Generating…" : "Waiting for parameters"}</footer>;
  const m = result.model;
  return (
    <footer className="status">
      {showSourceTitle && <h2>Source track</h2>}
      <div className="chips" role="status">
        <span data-tone={result.statuses.geometry === "valid" ? "good" : "bad"} data-testid="status-geometry">Geometry: {result.statuses.geometry}</span>
        <span data-tone={result.statuses.manufacturing === "not_ready" ? "bad" : "neutral"} data-testid="status-manufacturing">Manufacturing: {result.statuses.manufacturing}</span>
        <span data-tone={result.statuses.operating === "risk" || result.statuses.operating === "unverified" ? "warning" : "neutral"} data-testid="status-operating">Operating: {result.statuses.operating}</span>
        {busy && <span>Updating…</span>}
      </div>
      <div className="inspection">
      {m && <section aria-labelledby="measurements-heading">
        <h2 id="measurements-heading">Measurements</h2>
        <dl className="measure">
          <dt>Printed size</dt><dd>{m.printed_bbox.size.map((v) => v.toFixed(2)).join(" × ")} mm</dd>
          <dt>Gauge</dt><dd>{mm(m.gauge_mm)}</dd>
          <dt>Rail gauge lines</dt><dd>{m.centerline.kind === "transition" ?
            `left ${mm(m.rails.left_gauge_line_mm)} / right ${mm(m.rails.right_gauge_line_mm)}` :
            m.centerline.kind === "curve" ? `inner ${mm(m.rails.inner_gauge_line_mm)} / outer ${mm(m.rails.outer_gauge_line_mm)}` :
            mm(m.rails.left_gauge_line_mm)}</dd>
          <dt>Sleepers</dt><dd data-testid="sleeper-count">{m.sleepers.count}</dd>
          <dt>Endpoints</dt><dd>{m.endpoints.map((e) => `${e.id} (${e.position[0].toFixed(2)}, ${e.position[1].toFixed(2)})`).join("  ")}</dd>
          <dt>Printer fit</dt><dd>{result.fit ? (result.fit.fits ? `fits (rotate ${result.fit.rotation_deg}°)` : result.fit.reason) : "no printer selected"}</dd>
        </dl>
      </section>}
      <section aria-labelledby="findings-heading">
        <h2 id="findings-heading">Findings</h2>
        <ul data-testid="findings">{result.findings.length ? result.findings.map((f) => <FindingRow key={f.rule_id} f={f} onOverride={onOverride} busy={busy} />) : <li>No findings</li>}</ul>
        {result.overrides_rejected.length > 0 && <p role="alert">The core refused {result.overrides_rejected.length} override(s).</p>}
      </section>
      </div>
    </footer>
  );
}
