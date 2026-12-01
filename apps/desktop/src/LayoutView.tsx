import { useEffect, useMemo, useState } from "react";
import { ElevationView } from "./ElevationView";
import { CalibrationControls, importReference, ReferenceControls, viewReference,
  type LayoutReference, type ReferencePreview } from "./LayoutReference";
import { DEFAULT_ELEVATION, type ElevationInputs, type PlacedElevationPiece } from "./layoutElevation";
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
type LayoutSnapshot = { schema: "railwaffle.layout/1"; pieces: Piece[]; elevation: ElevationInputs; reference?: LayoutReference | null };
type SavedLayout = { layout_id: string; name: string; revision: number };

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

function LayoutPlan({ pieces, open, reference, preview, calibrationPoints, onCalibrationPoint }: {
  pieces: Piece[]; open: Set<string>; reference: LayoutReference | null; preview: ReferencePreview | null;
  calibrationPoints: Point2[] | null; onCalibrationPoint: (point: Point2) => void;
}) {
  const points = pieces.flatMap((piece) => piece.line);
  const image = reference && preview ? { x: reference.x_mm, y: -reference.top_mm,
    width: reference.width_mm, height: reference.width_mm * (reference.calibration?.ratio ?? preview.ratio) } : null;
  if (image) points.push([image.x, -image.y], [image.x + image.width, -image.y - image.height]);
  if (!points.length) return null;
  const xs = points.map(([x]) => x), ys = points.map(([, y]) => -y);
  const x = Math.min(...xs), y = Math.min(...ys);
  const width = Math.max(...xs) - x, height = Math.max(...ys) - y;
  const margin = Math.max(...pieces.map((piece) => piece.gauge * 2), Math.max(width, height) * 0.07);
  const picking = calibrationPoints !== null;
  const showImage = reference && preview && image && (picking || reference.mode !== "converted");
  const showTrack = !picking && (reference?.mode !== "original" || !preview);
  const marks = showImage && image ? (calibrationPoints ?? reference.calibration?.points ?? [])
    .map(([u, v]) => [image.x + u * image.width, image.y + v * image.height]) : [];
  return <svg role="img" aria-label="Track layout plan" className={picking ? "layout-picking" : undefined}
    viewBox={`${x - margin} ${y - margin} ${width + 2 * margin} ${height + 2 * margin}`}
    onClick={(event) => {
      if (!image || calibrationPoints === null || calibrationPoints.length >= 2) return;
      const transform = event.currentTarget.getScreenCTM();
      if (!transform) return;
      const point = new DOMPoint(event.clientX, event.clientY).matrixTransform(transform.inverse());
      const u = (point.x - image.x) / image.width, v = (point.y - image.y) / image.height;
      if (u >= 0 && u <= 1 && v >= 0 && v <= 1) onCalibrationPoint([u, v]);
    }}>
    {showImage && <image {...image} href={preview.url}
      opacity={picking || reference.mode === "original" ? 1 : reference.opacity / 100} data-testid="layout-reference-image" />}
    {showTrack && pieces.map((piece, index) => <g key={index}>
      <polyline points={piece.line.map(([px, py]) => `${px},${-py}`).join(" ")} className="edit-centerline" strokeWidth={piece.gauge} />
    </g>)}
    {showTrack && pieces.flatMap((piece, index) => piece.ends.map(({ id, position: [px, py] }) => {
      const key = `${index + 1}:${id}`;
      if (!open.has(key)) return null;
      const radius = piece.gauge * 0.19;
      return <g key={key}>
        <circle className="edit-anchor" cx={px} cy={-py} r={radius} />
        <text x={px + radius * 1.5} y={-py - radius * 1.5} fontSize={radius * 2.5}>{index + 1}{id}</text>
      </g>;
    }))}
    {marks.length > 0 && <g className="calibration-marks" aria-hidden="true" data-testid="layout-calibration-marks">
      {marks.length === 2 && <line x1={marks[0][0]} y1={marks[0][1]} x2={marks[1][0]} y2={marks[1][1]} vectorEffect="non-scaling-stroke" />}
      {marks.map(([cx, cy], index) => <circle key={index} cx={cx} cy={cy} r={Math.max(width, height) * 0.009} vectorEffect="non-scaling-stroke" />)}
    </g>}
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
  const [status, setStatus] = useState("");
  const [showElevation, setShowElevation] = useState(false);
  const [elevation, setElevation] = useState(DEFAULT_ELEVATION);
  const [reference, setReference] = useState<LayoutReference | null>(null);
  const [preview, setPreview] = useState<ReferencePreview | null>(null);
  const [calibrationPoints, setCalibrationPoints] = useState<Point2[] | null>(null);
  const [savedLayouts, setSavedLayouts] = useState<SavedLayout[]>([]);
  const [active, setActive] = useState<SavedLayout | null>(null);
  const [selected, setSelected] = useState("");
  const [name, setName] = useState("");
  const [savedKey, setSavedKey] = useState("");
  const [opened, setOpened] = useState(0);
  const editKey = useMemo(() => JSON.stringify([name.trim(), pieces, elevation, reference]), [name, pieces, elevation, reference]);
  const dirty = active ? editKey !== savedKey : pieces.length > 0 || !!reference || !!name.trim();

  useEffect(() => {
    if (hidden) return;
    let current = true;
    rpc<SavedLayout[]>("layout.list")
      .then((layouts) => { if (current) setSavedLayouts(layouts); })
      .catch((cause: unknown) => { if (current) setError(cause instanceof Error ? cause.message : String(cause)); });
    return () => { current = false; };
  }, [hidden, active]);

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

  function removeLast() {
    const id = pieces.length;
    const locked = { ...elevation.locked };
    delete locked[id];
    const curveOverrides = Object.fromEntries(Object.entries(elevation.curveOverrides)
      .filter(([joint]) => joint.split("/").every((side) => Number(side.slice(0, -1)) !== id)));
    setElevation(id === 1 ? DEFAULT_ELEVATION : { ...elevation, locked, curveOverrides });
    setPieces(pieces.slice(0, -1));
    setTarget("");
    setError(null);
    if (id === 1) setShowElevation(false);
  }

  function canReplace() {
    return !busy && (!dirty || window.confirm("Discard unsaved layout changes?"));
  }

  function replaceLayout(next: SavedLayout | null, nextPieces: Piece[], nextElevation: ElevationInputs,
    nextReference: LayoutReference | null = null, nextPreview: ReferencePreview | null = null) {
    const nextName = next?.name ?? "";
    setActive(next);
    setName(nextName);
    setSelected(next?.layout_id ?? "");
    setSavedKey(JSON.stringify([nextName, nextPieces, nextElevation, nextReference]));
    setPieces(nextPieces);
    setElevation(nextElevation);
    setReference(nextReference);
    setPreview(nextPreview);
    setCalibrationPoints(null);
    setOpened((count) => count + 1);
    setShowElevation(false);
    setTarget("");
    setSource("A");
    setStatus(next ? `Opened ${next.name}.` : "");
    setError(null);
  }

  async function openLayout() {
    if (!selected || !canReplace()) return;
    setBusy(true);
    setStatus("");
    setError(null);
    try {
      const { snapshot, ...record } = await rpc<SavedLayout & { snapshot: LayoutSnapshot }>("layout.get", { layout_id: selected });
      const nextReference = snapshot.reference ?? null;
      let nextPreview: ReferencePreview | null = null;
      let referenceError: string | null = null;
      if (nextReference) {
        try {
          nextPreview = await viewReference(nextReference);
        } catch (cause) {
          referenceError = cause instanceof Error ? cause.message : String(cause);
        }
      }
      replaceLayout(record, snapshot.pieces, snapshot.elevation, nextReference, nextPreview);
      if (referenceError) setError(`Reference could not be opened. ${referenceError}`);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : String(cause));
    } finally {
      setBusy(false);
    }
  }

  async function saveLayout() {
    if (busy || (!pieces.length && !reference) || !name.trim() || !dirty) return;
    const snapshot: LayoutSnapshot = { schema: "railwaffle.layout/1", pieces, elevation, reference };
    setBusy(true);
    setError(null);
    setStatus("");
    try {
      const record = await rpc<SavedLayout>("layout.save", {
        name: name.trim(), snapshot, ...(active && { layout_id: active.layout_id, revision: active.revision }),
      });
      setActive(record);
      setName(record.name);
      setSelected(record.layout_id);
      setSavedKey(editKey);
      setStatus(`Saved ${record.name}.`);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : String(cause));
    } finally {
      setBusy(false);
    }
  }

  async function loadReference(file: File) {
    if (busy) return;
    setBusy(true);
    setError(null);
    try {
      const imported = await importReference(file);
      const width = 300;
      setReference({ filename: file.name, sha256: imported.sha256, page: 1, width_mm: width, x_mm: 0,
        top_mm: width * imported.preview.ratio / 2, opacity: 35, mode: "overlay" });
      setPreview(imported.preview);
      setCalibrationPoints(null);
      setShowElevation(false);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : String(cause));
    } finally {
      setBusy(false);
    }
  }

  async function changeReferencePage(page: number) {
    if (!reference || busy) return;
    const next = { ...reference, page, calibration: undefined };
    setBusy(true);
    setError(null);
    try {
      const nextPreview = await viewReference(next);
      setReference(next);
      setPreview(nextPreview);
      setCalibrationPoints(null);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : String(cause));
    } finally {
      setBusy(false);
    }
  }

  return <section className="layout-view" aria-label="Layout placement" hidden={hidden}
    onDrop={(event) => {
      if (!event.dataTransfer.files.length) return;
      event.preventDefault();
      void loadReference(event.dataTransfer.files[0]);
    }}>
    <div className="layout-controls">
      <label>Layout name<input value={name} maxLength={80} onChange={(event) => setName(event.target.value)} disabled={busy} /></label>
      <button onClick={() => void saveLayout()} disabled={busy || !name.trim() || (!pieces.length && !reference) || !dirty}>Save layout</button>
      <button onClick={() => { if (canReplace()) replaceLayout(null, [], DEFAULT_ELEVATION); }} disabled={busy || (!active && !dirty)}>New layout</button>
      <label>Saved layout<select value={selected} onChange={(event) => setSelected(event.target.value)} disabled={busy}>
        <option value="">Choose a layout</option>
        {savedLayouts.map((layout) => <option key={layout.layout_id} value={layout.layout_id}>{layout.name}</option>)}
      </select></label>
      <button onClick={() => void openLayout()} disabled={busy || !selected}>Open layout</button>
    </div>
    <ReferenceControls reference={reference} preview={preview} busy={busy} onImport={(file) => void loadReference(file)}
      onPage={(page) => void changeReferencePage(page)} onChange={(change) => setReference((current) => current && {
        ...current, ...change, calibration: change.width_mm !== undefined && change.width_mm !== current.width_mm ? undefined : current.calibration,
      })}
      onRemove={() => { setReference(null); setPreview(null); setCalibrationPoints(null); setError(null); }}>
      {reference && preview && <CalibrationControls reference={reference} preview={preview} points={calibrationPoints} busy={busy}
        onPick={() => { setShowElevation(false); setCalibrationPoints([]); }} onCancel={() => setCalibrationPoints(null)}
        onApply={(change) => { setReference({ ...reference, ...change }); setCalibrationPoints(null); }} />}
    </ReferenceControls>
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
      {pieces.length > 0 && <button disabled={busy} onClick={removeLast}>Remove last piece</button>}
      {pieces.length > 0 && <button aria-pressed={showElevation} disabled={busy} onClick={() => setShowElevation(!showElevation)}>Elevation</button>}
    </div>
    {error && <p className="layout-error" role="alert">{error}</p>}
    {!showElevation && (pieces.length > 0 || preview) &&
      <LayoutPlan pieces={pieces} open={new Set(open.map(({ key }) => key))} reference={reference} preview={preview}
        calibrationPoints={calibrationPoints} onCalibrationPoint={(point) => {
          setCalibrationPoints((current) => current && current.length < 2 ? [...current, point] : current);
        }} />}
    {pieces.length > 0 ?
      <div className="elevation-shell" hidden={!showElevation} inert={busy}>
        <ElevationView key={opened} route={routeFrom(pieces)} inputs={elevation}
          onChange={(change) => setElevation((current) => ({ ...current, ...change }))} printer={printer} projectRoot={projectRoot} />
      </div>
      : !preview && <p className="layout-empty">Place the current track or import a reference image to start a layout.</p>}
    <footer className="layout-info">
      <p role="status">{dirty ? "Unsaved changes" : status || "Plan view"}</p>
      {!showElevation && pieces.length > 0 && <ol aria-label="Placed track pieces">{pieces.map((piece, index) => <li key={index}>
        {isSCurve(piece.params) ? "S-curve" : KIND_LABEL[piece.kind]}
        {piece.joint && ` · ${piece.joint.source} to ${piece.joint.target.replace(":", "")}`}
      </li>)}</ol>}
    </footer>
  </section>;
}
