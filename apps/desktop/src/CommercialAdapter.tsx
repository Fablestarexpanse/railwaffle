import { useState, type FormEvent } from "react";
import { rpc } from "./rpc";
import type { PrinterRef } from "./types";

type ProfileChoice = { profile_id: string; manufacturer: string; family: string; component: string; sku: string | null };
type Adapter = { package_dir: string; manifest: { geometry: {
  gauge_mm: number; peak_grade_percent: number; rail_top_end_heights_mm: [number, number];
} } };

const OPTIONS = [
  ["length_mm", "Adapter length (mm)", 100],
  ["max_grade_percent", "Maximum grade (%)", 2],
  ["seat_clearance_mm", "Seat clearance per side (mm)", 0.1],
  ["joiner_relief_mm", "Joiner recess length per end (mm)", 3],
  ["joiner_depth_mm", "Joiner recess depth (mm)", 0.6],
] as const;

export function CommercialAdapter({ profiles, projectRoot, printer }: {
  profiles: ProfileChoice[]; projectRoot: string; printer: PrinterRef | null;
}) {
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<Adapter | null>(null);
  const [error, setError] = useState("");

  async function exportAdapter(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy) return;
    const fields = new FormData(event.currentTarget);
    setBusy(true);
    setResult(null);
    setError("");
    const separator = projectRoot.includes("\\") ? "\\" : "/";
    try {
      const receipt = await rpc<Adapter>("commercial.adapter_export", {
        start_profile_id: fields.get("start_profile_id"), end_profile_id: fields.get("end_profile_id"),
        ...Object.fromEntries(OPTIONS.map(([key]) => [key, Number(fields.get(key))])),
        printer, formats: ["stl", "step"], out_dir: `${projectRoot.replace(/[\\/]$/, "")}${separator}commercial-adapters`,
      });
      setResult(receipt);
    } catch (problem) {
      setError(problem instanceof Error ? problem.message : String(problem));
    } finally {
      setBusy(false);
    }
  }

  function endChoice(name: string, label: string) {
    return <label>{label}<select name={name} defaultValue="" required>
      <option value="">Choose a profile</option>
      {profiles.map(({ profile_id, manufacturer, family, component, sku }) =>
        <option key={profile_id} value={profile_id}>{manufacturer} · {family} · {component}{sku ? ` (${sku})` : ""}</option>)}
    </select></label>;
  }

  const plan = result?.manifest.geometry;
  return <details>
    <summary>Measured straight adapter</summary>
    <p>Choose saved profiles with matching gauge and rail sections. Measure each connection height from the bench to the rail top.</p>
    <form onSubmit={(event) => void exportAdapter(event)}>
      <fieldset disabled={busy || profiles.length === 0} className="commercial-fields">
        <legend>Adapter</legend>
        {endChoice("start_profile_id", "Start profile (A)")}
        {endChoice("end_profile_id", "End profile (B)")}
        {OPTIONS.map(([key, label, value]) => <label key={key}>{label}
          <input name={key} type="number" step="any" min="0" defaultValue={value} required />
        </label>)}
      </fieldset>
      <button type="submit" disabled={busy || profiles.length === 0}>Export straight adapter…</button>
    </form>
    {busy && <p role="status">Verifying adapter files…</p>}
    {error && <p role="alert">{error}</p>}
    {plan && <p role="status" data-testid="commercial-adapter-package">Verified adapter STL and STEP saved.
      <br />Rail tops {plan.rail_top_end_heights_mm[0].toFixed(2)} mm at A and {plan.rail_top_end_heights_mm[1].toFixed(2)} mm at B.
      Gauge {plan.gauge_mm.toFixed(2)} mm. Peak grade {plan.peak_grade_percent.toFixed(2)}%.
      <br /><code>{result.package_dir}</code></p>}
  </details>;
}
