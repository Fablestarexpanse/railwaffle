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
};

function TurnoutDrawing({ plan }: { plan: TurnoutPlan }) {
  const [low, high] = plan.bounds_mm;
  const [fx, fy] = plan.frog_mm;
  const points = (path: Point2[]) => path.map(([x, y]) => `${x},${-y}`).join(" ");
  return <svg className="turnout-drawing" role="img" aria-label="Turnout base and theoretical gauge lines"
    viewBox={`${low[0] - 8} ${-high[1] - 8} ${high[0] - low[0] + 16} ${high[1] - low[1] + 16}`}>
    <polygon points={points(plan.outline)} fill="#304b50" />
    {plan.timbers.map(([x, y, width, height]) =>
      <rect key={x} x={x} y={-y - height} width={width} height={height} fill="#537176" />)}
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
  const [exported, setExported] = useState<{ plan: TurnoutPlan; directory: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const frogNumber = Number(frog);
  const valid = scaleId !== "custom" && frogNumber >= 4 && frogNumber <= 12;
  const current = valid && plan?.scale_id === scaleId && plan.hand === hand && plan.frog_number === frogNumber ? plan : null;

  useEffect(() => {
    let active = true;
    setError("");
    setExported(null);
    if (valid) {
      rpc<TurnoutPlan>("turnout.generate", { scale_id: scaleId, hand, frog_number: frogNumber })
        .then((value) => { if (active) setPlan(value); })
        .catch((reason: unknown) => { if (active) setError(reason instanceof Error ? reason.message : String(reason)); });
    }
    return () => { active = false; };
  }, [scaleId, hand, frogNumber, valid]);

  async function exportBase() {
    if (!current || busy) return;
    setBusy(true);
    setError("");
    setExported(null);
    const separator = projectRoot.includes("\\") ? "\\" : "/";
    try {
      const result = await rpc<{ package_dir: string }>("turnout.export", {
        scale_id: current.scale_id, hand: current.hand, frog_number: current.frog_number, printer,
        out_dir: `${projectRoot.replace(/[\\/]$/, "")}${separator}turnouts`,
        formats: ["stl", "step"],
      });
      setExported({ plan: current, directory: result.package_dir });
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : String(reason));
    } finally {
      setBusy(false);
    }
  }

  return <>
    <h2>Experimental turnout base</h2>
    <p>Print flat for handlaid metal rail. Fit the switch points, frog and guard rails separately.</p>
    <fieldset className="layout-controls" disabled={busy}>
      <legend>Turnout geometry</legend>
      <label>Hand<select value={hand} onChange={(event) => setHand(event.target.value === "right" ? "right" : "left")}>
        <option value="left">Left</option><option value="right">Right</option>
      </select></label>
      <label>Frog number<input type="number" min="4" max="12" step="any" value={frog}
        onChange={(event) => setFrog(event.target.value)} /></label>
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
    <button className="primary" disabled={!current || busy} onClick={() => void exportBase()}>Export turnout base…</button>
    {busy && <p role="status">Verifying turnout files…</p>}
    {error && <p role="alert">{error}</p>}
    {exported && exported.plan === current && <p role="status" data-testid="turnout-package">
      Verified STL, STEP and the 1:1 rail guide saved.<br /><code>{exported.directory}</code>
    </p>}
  </>;
}
