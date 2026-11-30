import { useState } from "react";
import { ElevationView } from "./ElevationView";
import type { PlacedElevationPiece } from "./layoutElevation";
import { centerline } from "./PlanEditor";
import { rpc } from "./rpc";
import { isSCurve } from "./trackShape";
import type { Point2, PrinterRef, TrackEndpoint, TrackResult } from "./types";

type Placement = { rotation_rad: number; translation_mm: Point2 };
type Piece = {
  kind: string;
  gauge: number;
  length: number;
  params: Record<string, unknown>;
  line: Point2[];
  ends: TrackEndpoint[];
  joint: { target: string; source: string } | null;
};

const ORIGIN: Placement = { rotation_rad: 0, translation_mm: [0, 0] };
const KIND_LABEL: Record<string, string> = { straight: "Straight", curve: "Circular curve", transition: "Transition" };

function place(result: TrackResult & { model: NonNullable<TrackResult["model"]> }, placement: Placement, joint: Piece["joint"]): Piece {
  const { model, preview } = result;
  const [dx, dy] = placement.translation_mm;
  const c = Math.cos(placement.rotation_rad), s = Math.sin(placement.rotation_rad);
  const rotate = ([x, y]: number[]): Point2 => [c * x - s * y, s * x + c * y];
  const translate = (point: number[]): Point2 => {
    const [x, y] = rotate(point);
    return [x + dx, y + dy];
  };
  return {
    kind: model.centerline.kind,
    gauge: model.gauge_mm,
    length: model.centerline.length_mm,
    params: model.params,
    line: centerline(model, preview).map(translate),
    ends: model.endpoints.map((end) => ({
      ...end,
      position: [...translate(end.position), end.position[2]],
      tangent: [...rotate(end.tangent), end.tangent[2]],
      ...(end.up && { up: [...rotate(end.up), end.up[2]] }),
    })),
    joint,
  };
}

function routeFrom(pieces: Piece[]) {
  const linked = new Map<string, string>();
  pieces.forEach(({ joint }, index) => {
    if (!joint) return;
    const key = `${index + 1}:${joint.source}`;
    linked.set(key, joint.target);
    linked.set(joint.target, key);
  });
  const opposite = (key: string) => `${key.slice(0, -1)}${key.endsWith("A") ? "B" : "A"}`;
  let start = "1:A";
  let previous = linked.get(start);
  while (previous) {
    start = opposite(previous);
    previous = linked.get(start);
  }
  const route: PlacedElevationPiece[] = [];
  for (let from: string | undefined = start; from; from = linked.get(opposite(from))) {
    const id = Number(from.split(":")[0]);
    const piece = pieces[id - 1];
    const to = opposite(from);
    const fromSide = from.slice(-1), toSide = to.slice(-1);
    route.push({ id, from: from.replace(":", ""), to: to.replace(":", ""), length: piece.length,
      kind: piece.kind, params: piece.params, railTop: piece.ends[0].rail_top_z,
      fromFrame: piece.ends.find(({ id }) => id === fromSide)!, toFrame: piece.ends.find(({ id }) => id === toSide)! });
  }
  return route;
}

function LayoutPlan({ pieces, open }: { pieces: Piece[]; open: Set<string> }) {
  const points = pieces.flatMap((piece) => piece.line);
  const xs = points.map(([x]) => x), ys = points.map(([, y]) => -y);
  const x = Math.min(...xs), y = Math.min(...ys);
  const width = Math.max(...xs) - x, height = Math.max(...ys) - y;
  const margin = Math.max(...pieces.map((piece) => piece.gauge * 2), Math.max(width, height) * 0.07);
  return <svg role="img" aria-label="Track layout plan" viewBox={`${x - margin} ${y - margin} ${width + 2 * margin} ${height + 2 * margin}`}>
    {pieces.map((piece, index) => <g key={index}>
      <polyline points={piece.line.map(([px, py]) => `${px},${-py}`).join(" ")} className="edit-centerline" strokeWidth={piece.gauge} />
    </g>)}
    {pieces.flatMap((piece, index) => piece.ends.map(({ id, position: [px, py] }) => {
      const key = `${index + 1}:${id}`;
      if (!open.has(key)) return null;
      const radius = piece.gauge * 0.19;
      return <g key={key}>
        <circle className="edit-anchor" cx={px} cy={-py} r={radius} />
        <text x={px + radius * 1.5} y={-py - radius * 1.5} fontSize={radius * 2.5}>{index + 1}{id}</text>
      </g>;
    }))}
  </svg>;
}

export function LayoutView({ result, hidden, printer, projectRoot }: {
  result: TrackResult | null; hidden: boolean; printer: PrinterRef | null; projectRoot: string;
}) {
  const [pieces, setPieces] = useState<Piece[]>([]);
  const [target, setTarget] = useState("");
  const [source, setSource] = useState("A");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [showElevation, setShowElevation] = useState(false);
  const [locked, setLocked] = useState<Record<number, number>>({});

  const used = new Set(pieces.flatMap(({ joint }, index) => joint ? [joint.target, `${index + 1}:${joint.source}`] : []));
  const open = pieces.flatMap(({ ends }, index) => ends.map((end) => ({ key: `${index + 1}:${end.id}`, end, index })))
    .filter(({ key }) => !used.has(key));
  const fixed = open.find(({ key }) => key === target) ?? open[open.length - 1];
  const moving = result?.model?.endpoints.find(({ id }) => id === source);
  const model = result?.model;

  async function add() {
    if (!result || !model || busy) return;
    setError(null);
    const design = { ...result, model };
    if (!pieces.length) {
      setPieces([place(design, ORIGIN, null)]);
      return;
    }
    if (!fixed || !moving) return;
    setBusy(true);
    try {
      const placement = await rpc<Placement>("geometry.solve_endpoint", { fixed: fixed.end, moving });
      setPieces([...pieces, place(design, placement, { target: fixed.key, source: moving.id })]);
      setTarget("");
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : String(cause));
    } finally {
      setBusy(false);
    }
  }

  function lockGrade(id: number, value?: number) {
    setLocked((current) => {
      const next = { ...current };
      if (value === undefined) delete next[id];
      else next[id] = value;
      return next;
    });
  }

  return <section className="layout-view" aria-label="Layout placement" hidden={hidden}>
    <div className="layout-controls">
      {pieces.length > 0 && <>
        <label>Open end <select value={fixed?.key ?? ""} onChange={(event) => { setTarget(event.target.value); setError(null); }} disabled={busy}>
          {open.map(({ key, end, index }) => <option key={key} value={key}>Piece {index + 1} · End {end.id}</option>)}
        </select></label>
        <label>Current piece end <select value={source} onChange={(event) => { setSource(event.target.value); setError(null); }} disabled={busy}>
          <option value="A">A</option><option value="B">B</option>
        </select></label>
      </>}
      <button className="primary" onClick={() => void add()} disabled={busy || !model}>
        {pieces.length ? "Snap current piece" : "Place first piece"}
      </button>
      {pieces.length > 0 && <button disabled={busy} onClick={() => {
        lockGrade(pieces.length);
        setPieces(pieces.slice(0, -1)); setTarget(""); setError(null);
      }}>Remove last piece</button>}
      {pieces.length > 0 && <button aria-pressed={showElevation} onClick={() => setShowElevation(!showElevation)}>Elevation</button>}
    </div>
    {error && <p className="layout-error" role="alert">{error}</p>}
    {pieces.length > 0 ? <>
      {!showElevation && <LayoutPlan pieces={pieces} open={new Set(open.map(({ key }) => key))} />}
      <div className="elevation-shell" hidden={!showElevation}>
        <ElevationView route={routeFrom(pieces)} locked={locked} setLocked={lockGrade} printer={printer} projectRoot={projectRoot} />
      </div>
    </>
      : <p className="layout-empty">Place the current track to start a layout.</p>}
    <footer className="layout-info">
      <p>Plan view · this session</p>
      {!showElevation && pieces.length > 0 && <ol aria-label="Placed track pieces">{pieces.map((piece, index) => <li key={index}>
        {isSCurve(piece.params) ? "S-curve" : KIND_LABEL[piece.kind]}
        {piece.joint && ` · ${piece.joint.source} to ${piece.joint.target.replace(":", "")}`}
      </li>)}</ol>}
    </footer>
  </section>;
}
