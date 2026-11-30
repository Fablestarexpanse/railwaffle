import { useEffect, useState } from "react";
import { rpc } from "./rpc";
import type { Point2, PrinterRef } from "./types";

type TurnoutPlan = {
  hand: "left" | "right";
  scale_id: string;
  frog_number: number;
  frog_angle_deg: number;
  frog_mm: Point2;
  length_mm: number;
  closure_radius_mm: number;
  branch_exit_mm: Point2;
  outline: Point2[];
  gauge_lines: Point2[][];
  timbers: [number, number, number, number][];
  bounds_mm: [number[], number[]];
  frog?: { guards: GuardDimensions };
  printed_railheads?: { role: string; points: Point2[] }[];
  frog_board_outline_mm?: Point2[];
  frog_reference: {
    width_min_mm: number; width_target_mm: number; width_max_mm: number;
    width_guarded_default_mm: number;
    depth_min_mm: number; depth_default_mm: number; source: string;
  } | null;
};

type GuardDimensions = { check_gauge_mm: number; span_mm: number; guard_gap_mm: number };

function TurnoutDrawing({ plan }: { plan: TurnoutPlan }) {
  const [low, high] = plan.bounds_mm;
  const [fx, fy] = plan.frog_mm;
  const points = (path: Point2[]) => path.map(([x, y]) => `${x},${-y}`).join(" ");
  return <svg className="turnout-drawing" role="img" aria-label="Turnout base and theoretical gauge lines"
    viewBox={`${low[0] - 8} ${-high[1] - 8} ${high[0] - low[0] + 16} ${high[1] - low[1] + 16}`}>
    <polygon points={points(plan.outline)} fill="#304b50" />
    {plan.timbers.map(([x, y, width, height]) =>
      <rect key={x} x={x} y={-y - height} width={width} height={height} fill="#537176" />)}
    {plan.frog_board_outline_mm && <polygon points={points(plan.frog_board_outline_mm)} fill="#537176" />}
    {plan.printed_railheads?.map((rail, index) =>
      <polygon key={index} points={points(rail.points)} fill="#9ababa" stroke="#2c565b" strokeWidth=".2" />)}
    {plan.gauge_lines.map((path, index) =>
      <polyline key={index} points={points(path)} fill="none" stroke={index < 2 ? "#d7e4e7" : "#efbd7b"}
        strokeWidth="1.3" vectorEffect="non-scaling-stroke" />)}
    <circle cx={fx} cy={-fy} r="2" fill="none" stroke="#ffb764" strokeWidth="1.5" vectorEffect="non-scaling-stroke">
      <title>Theoretical frog</title>
    </circle>
  </svg>;
}

export function TurnoutPanel({ scaleId, printer, projectRoot }: { scaleId: string; printer: PrinterRef | null; projectRoot: string }) {
  const [hand, setHand] = useState<"left" | "right">("left");
  const [frog, setFrog] = useState("6");
  const [plan, setPlan] = useState<TurnoutPlan | null>(null);
  const [error, setError] = useState("");
  const [exported, setExported] = useState<{ plan: TurnoutPlan; coupon: boolean; directory: string; guards?: GuardDimensions } | null>(null);
  const [busy, setBusy] = useState(false);
  const [width, setWidth] = useState("");
  const [depth, setDepth] = useState("");
  const [guarded, setGuarded] = useState(false);
  const [integrated, setIntegrated] = useState(false);
  const frogNumber = Number(frog);
  const valid = scaleId !== "custom" && frogNumber >= 4 && frogNumber <= 12;
  const useIntegrated = integrated && (scaleId === "nmra-ho" || scaleId === "nmra-n");
  const current = valid && plan?.scale_id === scaleId && plan.hand === hand && plan.frog_number === frogNumber &&
    Boolean(plan.frog) === useIntegrated ? plan : null;
  const reference = current?.frog_reference;
  const widthValid = !width || (reference && Number(width) >= reference.width_min_mm && Number(width) <= reference.width_max_mm);
  const depthValid = !depth || (reference && Number(depth) >= reference.depth_min_mm && Number(depth) <= 3);

  useEffect(() => {
    let active = true;
    setError("");
    setExported(null);
    if (valid) {
      rpc<TurnoutPlan>(useIntegrated ? "turnout.integrated_generate" : "turnout.generate",
        { scale_id: scaleId, hand, frog_number: frogNumber })
        .then((value) => { if (active) setPlan(value); })
        .catch((reason: unknown) => { if (active) setError(reason instanceof Error ? reason.message : String(reason)); });
    }
    return () => { active = false; };
  }, [scaleId, hand, frogNumber, valid, useIntegrated]);

  useEffect(() => {
    setWidth("");
    setDepth("");
  }, [scaleId]);

  async function exportPart(coupon: boolean) {
    if (!current || busy) return;
    setBusy(true);
    setError("");
    setExported(null);
    const separator = projectRoot.includes("\\") ? "\\" : "/";
    try {
      const method = coupon ? "turnout.frog_export" : useIntegrated ? "turnout.integrated_export" : "turnout.export";
      const result = await rpc<{ package_dir: string; manifest: { geometry: { guards?: GuardDimensions; frog?: { guards: GuardDimensions } } } }>(
        method, {
        scale_id: current.scale_id, hand: current.hand, frog_number: current.frog_number, printer,
        out_dir: `${projectRoot.replace(/[\\/]$/, "")}${separator}turnouts`,
        formats: ["stl", "step"],
        ...(coupon && { guarded, flangeway_mm: width === "" ? null : Number(width), depth_mm: depth === "" ? null : Number(depth) }),
      });
      const geometry = result.manifest.geometry;
      setExported({ plan: current, coupon, directory: result.package_dir, guards: geometry.guards ?? geometry.frog?.guards });
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : String(reason));
    } finally {
      setBusy(false);
    }
  }

  return <>
    <h2>Experimental turnout base</h2>
    <p>{useIntegrated ? "Print the frog, wings and guards with the base. Fit the metal approaches and switch hardware separately."
      : "Print flat for handlaid metal rail. Fit the switch points, frog and guard rails separately."}</p>
    <fieldset className="layout-controls" disabled={busy}>
      <legend>Turnout geometry</legend>
      <label>Hand<select value={hand} onChange={(event) => setHand(event.target.value === "right" ? "right" : "left")}>
        <option value="left">Left</option><option value="right">Right</option>
      </select></label>
      <label>Frog number<input type="number" min="4" max="12" step="any" value={frog}
        onChange={(event) => setFrog(event.target.value)} /></label>
      {(scaleId === "nmra-ho" || scaleId === "nmra-n") && <label className="toggle">
        <input type="checkbox" checked={integrated} onChange={(event) => setIntegrated(event.target.checked)} />
        Print frog and guards with base
      </label>}
    </fieldset>
    {!valid && <p>{scaleId === "custom" ? "Choose a named scale to generate the turnout base." : "Enter a frog number from 4 to 12."}</p>}
    {!current && !error && valid && <p role="status">Calculating turnout geometry…</p>}
    {current && <>
      <TurnoutDrawing plan={current} />
      <dl className="turnout-measurements">
        <div><dt>Frog angle</dt><dd>{current.frog_angle_deg.toFixed(2)}°</dd></div>
        <div><dt>Frog from inlet</dt><dd>{current.frog_mm[0].toFixed(2)} mm</dd></div>
        <div><dt>Closure radius</dt><dd>{current.closure_radius_mm.toFixed(2)} mm</dd></div>
        <div><dt>Base length</dt><dd>{current.length_mm.toFixed(2)} mm</dd></div>
      </dl>
    </>}
    <button className="primary" disabled={!current || busy} onClick={() => void exportPart(false)}>
      {useIntegrated ? "Export integrated turnout…" : "Export turnout base…"}
    </button>
    {reference && <fieldset className="layout-controls frog-coupon" disabled={busy}>
      <legend>Frog test coupon</legend>
      <label>Flangeway width (mm)<input type="number" step="any" value={width}
        placeholder={String(guarded ? reference.width_guarded_default_mm : reference.width_target_mm)}
        min={reference.width_min_mm} max={reference.width_max_mm} aria-invalid={!widthValid}
        onChange={(event) => { setWidth(event.target.value); setExported(null); }} /></label>
      <label>Flangeway depth (mm)<input type="number" step="any" value={depth} placeholder={String(reference.depth_default_mm)}
        min={reference.depth_min_mm} max={3} aria-invalid={!depthValid}
        onChange={(event) => { setDepth(event.target.value); setExported(null); }} /></label>
      <label className="toggle"><input type="checkbox" checked={guarded}
        onChange={(event) => { setGuarded(event.target.checked); setExported(null); }} /> Include flared guard rails</label>
      <button disabled={!widthValid || !depthValid} onClick={() => void exportPart(true)}>Export frog coupon…</button>
      <small>Width {reference.width_min_mm}–{reference.width_max_mm} mm. Minimum depth {reference.depth_min_mm} mm.</small>
    </fieldset>}
    {busy && <p role="status">Verifying turnout files…</p>}
    {error && <p role="alert">{error}</p>}
    {exported && exported.plan === current && <p role="status" data-testid={exported.coupon ? "frog-package" : "turnout-package"}>
      {exported.coupon ? "Verified frog coupon STL and STEP saved." : "Verified STL, STEP and the 1:1 rail guide saved."}
      {exported.guards && <><br />Check gauge {exported.guards.check_gauge_mm.toFixed(4)} mm.
        {" "}Span {exported.guards.span_mm.toFixed(4)} mm. Guard gap {exported.guards.guard_gap_mm.toFixed(4)} mm.</>}
      <br /><code>{exported.directory}</code>
    </p>}
  </>;
}
