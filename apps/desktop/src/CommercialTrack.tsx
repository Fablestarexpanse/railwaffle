import { useEffect, useRef, useState, type FormEvent } from "react";
import { CommercialAdapter } from "./CommercialAdapter";
import { rpc } from "./rpc";
import type { PrinterRef, Scale } from "./types";

const RAIL_FIELDS = [
  ["gauge_mm", "Track gauge"], ["rail_height_mm", "Rail height"],
  ["rail_head_width_mm", "Railhead width"], ["rail_foot_width_mm", "Rail foot width"],
] as const;
const OTHER_FIELDS = [
  ["roadbed_width_mm", "Roadbed width"], ["roadbed_height_mm", "Roadbed height"],
  ["tie_spacing_mm", "Tie spacing"], ["joiner_width_mm", "Joiner width"],
  ["joiner_height_mm", "Joiner height"], ["joiner_length_mm", "Joiner length"],
  ["connection_height_mm", "Connection height from bench to rail top"], ["curve_radius_mm", "Curve radius"],
  ["length_mm", "Component length"], ["turnout_angle_deg", "Turnout angle"],
] as const;
const FIELDS = [...RAIL_FIELDS, ...OTHER_FIELDS];

type MeasuredProfile = {
  profile_id: string;
  manufacturer: string;
  family: string;
  component: string;
  scale_id: string;
  sku: string | null;
  source: string;
  uncertainty_mm: number;
  uncertainty_deg: number | null;
  dimensions: Record<string, number>;
};

export function CommercialTrack({ scales, scaleId, projectRoot, printer, onClose }: {
  scales: Scale[]; scaleId: string; projectRoot: string; printer: PrinterRef | null; onClose: () => void;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [profiles, setProfiles] = useState<MeasuredProfile[]>([]);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");
  const [selected, setSelected] = useState("");

  useEffect(() => {
    const element = dialog.current;
    element?.showModal();
    let active = true;
    rpc<MeasuredProfile[]>("commercial.list")
      .then((results) => { if (active) setProfiles(results); })
      .catch((problem: unknown) => { if (active) setError(problem instanceof Error ? problem.message : String(problem)); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; element?.close(); };
  }, []);

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (loading || busy) return;
    setBusy(true);
    setNotice("");
    setError("");
    const fields = new FormData(event.currentTarget);
    const text = (name: string) => String(fields.get(name) ?? "").trim();
    const dimensions = Object.fromEntries(FIELDS.filter(([id]) => text(id)).map(([id]) => [id, Number(text(id))]));
    try {
      const profile = await rpc<MeasuredProfile>("commercial.record", {
        manufacturer: text("manufacturer"), family: text("family"), component: text("component"),
        scale_id: text("profile_scale"), sku: text("sku") || null, source: text("source"),
        uncertainty_mm: Number(text("uncertainty_mm")),
        uncertainty_deg: text("uncertainty_deg") ? Number(text("uncertainty_deg")) : null,
        dimensions,
      });
      setProfiles((current) => current.some(({ profile_id }) => profile_id === profile.profile_id) ? current : [...current, profile]);
      setSelected(profile.profile_id);
      setNotice("Measured profile saved.");
    } catch (problem) {
      setError(problem instanceof Error ? problem.message : String(problem));
    } finally {
      setBusy(false);
    }
  }

  function measure(id: string, label: string) {
    const angle = id === "turnout_angle_deg";
    return <label key={id}>{label} ({angle ? "°" : "mm"})<input name={id} type="number" step="any"
      min={angle ? -90 : 0} max={angle ? 90 : undefined} required={id === "gauge_mm"} /></label>;
  }

  const profile = profiles.find(({ profile_id }) => profile_id === selected);
  return <dialog ref={dialog} className="dialog commercial-dialog" aria-labelledby="commercial-heading"
    onCancel={(event) => { event.preventDefault(); if (!busy) onClose(); }}>
    <h2 id="commercial-heading">Commercial track measurements</h2>
    <form onSubmit={(event) => void save(event)}>
      <fieldset disabled={loading || busy} className="commercial-fields">
        <legend>Component</legend>
        <label>Manufacturer<input name="manufacturer" required /></label>
        <label>Track family<input name="family" required /></label>
        <label>Component name<input name="component" required /></label>
        <label>Part number<input name="sku" /></label>
        <label>Measured scale<select name="profile_scale" defaultValue={scales.some(({ id }) => id === scaleId) ? scaleId : scales[0]?.id}>
          {scales.map(({ id, label }) => <option key={id} value={id}>{label}</option>)}
        </select></label>
      </fieldset>
      <fieldset disabled={loading || busy} className="commercial-fields">
        <legend>Measurements</legend>
        <label className="commercial-source">Measurement source<input name="source" required
          placeholder="Caliper reading or source drawing" /></label>
        <label>Linear uncertainty (± mm)<input name="uncertainty_mm" type="number" min="0" step="any" required /></label>
        {RAIL_FIELDS.map(([id, label]) => measure(id, label))}
        <details className="commercial-extra">
          <summary>Roadbed, joiner and geometry measurements</summary>
          <div className="commercial-fields">
            {OTHER_FIELDS.map(([id, label]) => measure(id, label))}
            <label>Angular uncertainty (± °)<input name="uncertainty_deg" type="number" min="0" step="any" /></label>
          </div>
        </details>
      </fieldset>
      <button className="primary" type="submit" disabled={loading || busy}>Save measured profile</button>
    </form>
    {loading && <p role="status">Loading saved profiles…</p>}
    {error && <p role="alert">{error}</p>}
    {notice && <p role="status">{notice}</p>}
    <label>Saved measured profiles<select value={selected} onChange={(event) => setSelected(event.target.value)}>
      <option value="">Choose a profile</option>
      {profiles.map((item) => <option key={item.profile_id} value={item.profile_id}>
        {item.manufacturer} · {item.family} · {item.component}{item.sku ? ` (${item.sku})` : ""}
      </option>)}
    </select></label>
    {profile && <dl className="commercial-summary" aria-label="Saved profile measurements">
      <div><dt>Scale</dt><dd>{scales.find(({ id }) => id === profile.scale_id)?.label ?? profile.scale_id}</dd></div>
      <div><dt>Source</dt><dd>{profile.source}</dd></div>
      <div><dt>Linear uncertainty</dt><dd>± {profile.uncertainty_mm} mm</dd></div>
      {profile.uncertainty_deg !== null && <div><dt>Angular uncertainty</dt><dd>± {profile.uncertainty_deg}°</dd></div>}
      {FIELDS.filter(([id]) => id in profile.dimensions).map(([id, label]) => <div key={id}>
        <dt>{label}</dt><dd>{profile.dimensions[id]}{id === "turnout_angle_deg" ? "°" : " mm"}</dd>
      </div>)}
    </dl>}
    <CommercialAdapter profiles={profiles} projectRoot={projectRoot} printer={printer} />
    <button type="button" disabled={busy} onClick={onClose}>Close</button>
  </dialog>;
}
