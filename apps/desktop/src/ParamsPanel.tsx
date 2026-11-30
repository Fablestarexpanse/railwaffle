import { useState } from "react";
import type { RailProfile, Scale } from "./types";

type P = Record<string, unknown>;
export const EXPERIMENTAL_TOOLTIP = "No verified standard supplies this value (RT-004)";
const GEOMETRY: Record<string, [string, string][]> = {
  straight: [["length_mm", "Length (mm)"]],
  curve: [["radius_mm", "Radius (mm)"], ["angle_deg", "Angle (°, + left)"]],
  transition: [["length_mm", "Length (mm)"], ["start_curvature_per_mm", "Start curvature (1/mm)"],
    ["end_curvature_per_mm", "End curvature (1/mm)"], ["start_crosslevel_mm", "Start cross-level (mm)"],
    ["end_crosslevel_mm", "End cross-level (mm)"]],
};
const ADVANCED: [string, string, [string, string][]][] = [
  ["sleepers", "Sleepers", [["sleeper_length_mm", "Sleeper length (mm)"], ["sleeper_width_mm", "Sleeper width (mm)"],
    ["sleeper_thickness_mm", "Sleeper thickness (mm)"], ["sleeper_spacing_mm", "Sleeper spacing (mm)"]]],
  ["seat", "Rail seat", [["seat_clearance_mm", "Seat clearance per side (mm)"], ["shoulder_height_mm", "Shoulder height (mm)"],
    ["shoulder_width_mm", "Shoulder width (mm)"]]],
  ["base", "Base", [["base_width_mm", "Base width (mm)"], ["base_thickness_mm", "Base thickness (mm)"]]],
];

function NumberField({ k, label, params, scale, setParams, copied = false, preset }: {
  k: string; label: string; params: P; scale?: Scale; setParams: (p: P) => void; copied?: boolean; preset?: number;
}) {
  const [draft, setDraft] = useState<string | null>(null);
  const isDefault = preset === undefined && (copied || (params[k] === undefined && scale?.experimental_defaults[k] !== undefined));
  const value = (params[k] ?? preset ?? scale?.experimental_defaults[k] ?? "") as number | string;
  return (
    <div className="field">
      <label htmlFor={k}>{label}</label>
      <input id={k} type="number" step="any" value={draft ?? value} onBlur={() => setDraft(null)}
        onChange={(e) => {
          setDraft(e.target.value);
          setParams({ ...params, [k]: e.target.value === "" ? undefined : e.target.valueAsNumber });
        }} />
      {isDefault && <span className="badge exp" title={EXPERIMENTAL_TOOLTIP}>experimental</span>}
      {params[k] === undefined && preset !== undefined && <span className="badge exp">preset</span>}
      {params[k] !== undefined && (preset !== undefined || scale?.experimental_defaults[k] !== undefined) &&
        <button className="link" title={`Restore the default for ${label}`} onClick={() => { const n = { ...params }; delete n[k]; setParams(n); }}>Reset</button>}
    </div>
  );
}

export function ParamsPanel(props: { params: P; setParams: (p: P) => void; scales: Scale[]; rails: RailProfile[];
  copiedDefaults: string[]; advanced: boolean; setAdvanced: (b: boolean) => void; onRemoveSeatCalibration: () => void;
  tieSize?: number[] }) {
  const { params, setParams, scales, rails, copiedDefaults, advanced, setAdvanced } = props;
  const scale = scales.find((s) => s.id === params.scale_id);
  const kind = (params.kind as string) ?? "straight";
  const integral = params.manufacturing_mode === "fully_printed";
  const plates = params.tie_plates === true;
  const fastener = (params.fastener_style as string | undefined) ?? "none";
  const custom = params.scale_id === "custom";
  const cs = (params.custom_scale ?? {}) as Record<string, unknown>;
  const cr = (params.custom_rail ?? {}) as Record<string, unknown>;
  const railId = (params.rail_profile_id as string) ?? (scale?.experimental_defaults.rail_profile as string) ?? "custom";
  return (
    <aside className="panel right">
      <h2>Geometry</h2>
      {GEOMETRY[kind].map(([k, l]) => <NumberField key={k} k={k} label={l} params={params} scale={scale} setParams={setParams} />)}
      {kind === "curve" && <NumberField k="cant_mm" label="Outer rail lift (mm)" params={params} setParams={setParams} />}
      {kind === "curve" && Number(params.cant_mm) > 0 && <p>Banked curves export as one flat-bottom part for metal rails.</p>}
      {kind === "transition" && <p>Positive curvature bends left. Positive cross-level raises the left rail. Zero cross-level is level.</p>}
      {custom && (
        <fieldset>
          <legend>Custom scale</legend>
          {(["label", "ratio", "model_gauge_mm"] as const).map((k) => (
            <div className="field" key={k}>
              <label htmlFor={`cs_${k}`}>{{ label: "Name", ratio: "Ratio 1:", model_gauge_mm: "Model gauge (mm)" }[k]}</label>
              <input id={`cs_${k}`} type={k === "label" ? "text" : "number"} step="any" value={(cs[k] as string) ?? ""}
                onChange={(e) => setParams({ ...params, custom_scale: { ...cs, [k]: k === "label" ? e.target.value : e.target.value === "" ? undefined : e.target.valueAsNumber } })} />
            </div>))}
        </fieldset>)}
      <h2>Rail</h2>
      <div className="field">
        <label htmlFor="rail_profile_id">{integral ? "Rail dimensions reference" : "Rail profile"}</label>
        <select id="rail_profile_id" value={railId}
          onChange={(e) => {
            const next = { ...params, rail_profile_id: e.target.value };
            if (e.target.value !== "custom") delete (next as P).custom_rail;
            setParams(next);
          }}>
          {rails.map((r) => <option key={r.id} value={r.id}>NMRA RP-15.1 Code {r.code}</option>)}
          <option value="custom">{integral ? "Custom rail dimensions" : "Measured rail"}</option>
        </select>
        {(copiedDefaults.includes("rail_profile_id") || (!params.rail_profile_id && scale?.experimental_defaults.rail_profile)) &&
          <span className="badge exp" title={EXPERIMENTAL_TOOLTIP}>experimental</span>}
      </div>
      {railId === "custom" && (["height_mm", "head_width_mm", "foot_width_mm"] as const).map((k) => (
        <div className="field" key={k}>
          <label htmlFor={`cr_${k}`}>{{ height_mm: "Rail height (mm)", head_width_mm: "Head width (mm)", foot_width_mm: "Foot width (mm)" }[k]}</label>
          <input id={`cr_${k}`} type="number" step="any" value={(cr[k] as number) ?? ""}
            onChange={(e) => setParams({ ...params, custom_rail: { ...cr, [k]: e.target.value === "" ? undefined : e.target.valueAsNumber } })} />
        </div>))}
      {params.seat_calibration != null && <section aria-label="Applied seat reading">
        <p>Seat clearance {String(params.seat_clearance_mm)} mm per side · User-reported</p>
        <button type="button" className="link" onClick={props.onRemoveSeatCalibration}>Remove seat calibration</button>
      </section>}
      <h2>Manufacturing</h2>
      <div className="field">
        <label htmlFor="manufacturing_mode">Manufacturing mode</label>
        <select id="manufacturing_mode" value={integral ? "fully_printed" : "hybrid_metal_rail"}
          onChange={(event) => {
            const next = { ...params };
            if (event.target.value === "fully_printed") next.manufacturing_mode = "fully_printed";
            else delete next.manufacturing_mode;
            setParams(next);
          }}>
          <option value="hybrid_metal_rail">Hybrid: printed base, your metal rail</option>
          <option value="fully_printed" disabled={kind !== "straight"}>Fully printed (straight track)</option>
          <option value="conventional" disabled title="Not available in this release">Conventional track integration (not available in this release)</option>
        </select>
      </div>
      <fieldset>
        <legend>Ties</legend>
        <div className="field">
          <label htmlFor="tie_style">Tie style</label>
          <select id="tie_style" value={(params.tie_style as string | undefined) ?? "default"}
            onChange={(event) => {
              const next = { ...params };
              if (event.target.value === "default") delete next.tie_style;
              else next.tie_style = event.target.value;
              setParams(next);
            }}>
            <option value="default">Scale default</option>
            <option value="timber">Timber · rectangular</option>
            <option value="concrete">Concrete · stepped profile</option>
          </select>
          {props.tieSize && <span>{props.tieSize.map((value) => value.toFixed(2)).join(" × ")} mm</span>}
        </div>
        <label className="toggle"><input type="checkbox" checked={params.irregular_ties === true}
          onChange={(event) => setParams({ ...params, irregular_ties: event.target.checked })}/> Irregular spacing</label>
        {params.irregular_ties === true && <>
          <label className="toggle"><input type="checkbox" checked={params.skew_ties === true}
            onChange={(event) => setParams({ ...params, skew_ties: event.target.checked })}/> Slightly skewed ties</label>
          <div className="field">
            <label htmlFor="tie_seed">Pattern seed</label>
            <input id="tie_seed" type="number" min={0} max={4294967295} step={1} placeholder="1"
              value={(params.tie_seed as number | undefined) ?? ""}
              onChange={(event) => setParams({ ...params, tie_seed: event.target.value === "" ? undefined : event.target.valueAsNumber })}/>
          </div>
        </>}
      </fieldset>
      <fieldset>
        <legend>Printed details</legend>
        <label className="toggle"><input type="checkbox" checked={plates} onChange={(event) => {
          const next = { ...params };
          if (event.target.checked) next.tie_plates = true;
          else delete next.tie_plates;
          setParams(next);
        }} /> Tie plates</label>
        <div className="field">
          <label htmlFor="fastener_style">Fasteners</label>
          <select id="fastener_style" value={fastener} onChange={(event) => {
            const next = { ...params };
            if (event.target.value === "none") delete next.fastener_style;
            else next.fastener_style = event.target.value;
            setParams(next);
          }}>
            <option value="none">None</option>
            <option value="spike">Square spike heads</option>
            <option value="clip">Rectangular clip blocks</option>
          </select>
        </div>
        {(plates || fastener !== "none") && <div className="field">
          <label htmlFor="detail_width_mm">Detail size (mm)</label>
          <input id="detail_width_mm" type="number" step="any" value={(params.detail_width_mm as number | undefined) ?? ""}
            placeholder="Auto" onChange={(event) => {
              const next = { ...params };
              if (event.target.value === "") delete next.detail_width_mm;
              else next.detail_width_mm = event.target.valueAsNumber;
              setParams(next);
            }} />
        </div>}
      </fieldset>
      <fieldset>
        <legend>Fastening</legend>
        {kind === "straight" && <div className="field">
          <label htmlFor="end_joiner">End joiner</label>
          <select id="end_joiner" value={(params.end_joiner as string | undefined) ?? "none"}
            onChange={(event) => {
              const next = { ...params };
              if (event.target.value === "none") delete next.end_joiner;
              else next.end_joiner = event.target.value;
              setParams(next);
            }}>
            <option value="none">None</option>
            <option value="both">Socket A and tongue B</option>
            <option value="socket">Socket A only</option>
            <option value="tongue">Tongue B only</option>
          </select>
        </div>}
        {kind === "straight" && typeof params.end_joiner === "string" && params.end_joiner !== "none" && <>
          <div className="field">
            <label htmlFor="joiner_style">Joiner style</label>
            <select id="joiner_style" value={(params.joiner_style as string | undefined) ?? "straight"}
              onChange={(event) => setParams({ ...params, joiner_style: event.target.value })}>
              <option value="straight">Straight tongue</option>
              <option value="dovetail">Drop-in dovetail</option>
            </select>
            {params.joiner_style === "dovetail" && <span>Lower the tab into the socket. Lift to release.</span>}
          </div>
          <div className="field">
            <label htmlFor="joiner_clearance_mm">Joiner clearance (mm)</label>
            <input id="joiner_clearance_mm" type="number" min={0.3} step="any" placeholder="0.40"
              value={(params.joiner_clearance_mm as number | undefined) ?? ""}
              onChange={(event) => setParams({ ...params, joiner_clearance_mm: event.target.value === "" ? undefined : event.target.valueAsNumber })}/>
          </div>
        </>}
        <label className="toggle"><input type="checkbox" checked={params.mounting_holes === true}
          onChange={(event) => setParams({ ...params, mounting_holes: event.target.checked })}/> Mounting holes</label>
        {params.mounting_holes === true && <>
          <div className="field">
            <label htmlFor="mounting_hole_mm">Hole diameter (mm)</label>
            <input id="mounting_hole_mm" type="number" step="any" placeholder="1.20"
              value={(params.mounting_hole_mm as number | undefined) ?? ""}
              onChange={(event) => setParams({ ...params, mounting_hole_mm: event.target.value === "" ? undefined : event.target.valueAsNumber })}/>
            <span>Starting holes: SL-14 0.80 mm · ST-280 1.20 mm</span>
          </div>
          {([
            ["mounting_pair_interval_ties", "Ties between pairs", "6"],
            ["mounting_pair_count", "Number of pairs", "Auto"],
          ] as const).map(([key, label, fallback]) => <div className="field" key={key}>
            <label htmlFor={key}>{label}</label>
            <input id={key} type="number" min={1} step={1} placeholder={fallback}
              value={(params[key] as number | undefined) ?? ""}
              onChange={(event) => setParams({ ...params, [key]: event.target.value === "" ? undefined : event.target.valueAsNumber })}/>
          </div>)}
        </>}
      </fieldset>
      <label className="toggle"><input type="checkbox" checked={advanced} onChange={(e) => setAdvanced(e.target.checked)} /> Advanced</label>
      {advanced && ADVANCED.filter(([id]) => !integral || id !== "seat").map(([id, title, fields]) => (
        <fieldset key={id}><legend>{title}</legend>
          {fields.map(([k, l], index) => <NumberField key={k} k={k} label={l} params={params} scale={scale}
            setParams={setParams} copied={copiedDefaults.includes(k)}
            preset={id === "sleepers" && index < 3 && (params.tie_style === "concrete" || params.tie_style === "timber")
              ? props.tieSize?.[index] : undefined} />)}
        </fieldset>))}
    </aside>
  );
}
