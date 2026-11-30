import { useRef, useState, type PointerEvent } from "react";
import type { Point2, Preview, TrackModel } from "./types";

type Params = Record<string, unknown>;
const RAD = Math.PI / 180;
const round = (value: number) => Math.round(value * 1000) / 1000;

function curvePoints(radius: number, angle: number): Point2[] {
  return Array.from({ length: 65 }, (_, index) => {
    const turn = angle * index / 64;
    return [radius * Math.sin(Math.abs(turn)), Math.sign(angle) * radius * (1 - Math.cos(turn))];
  });
}

export function centerline(model: TrackModel, preview: Preview | null): Point2[] {
  const line = model.centerline;
  if (line.points_mm) return line.points_mm;
  if (line.kind === "curve" && line.radius_mm) return curvePoints(line.radius_mm, line.angle_rad);
  if (line.kind === "transition" && preview?.rails.length === 2) {
    const [left, right] = preview.rails;
    return left.points.map(([x, y], index) => [(x + right.points[index][0]) / 2, (y + right.points[index][1]) / 2]);
  }
  return model.endpoints.map(({ position }) => [position[0], position[1]]);
}

export function dragTrackEnd(point: Point2, model: TrackModel, params: Params): Params {
  const [x, y] = point;
  const line = model.centerline;
  const sleeperWidth = Number(model.params.sleeper_width_mm);
  const radiusFloor = Math.max(Number(model.params.base_width_mm), Number(model.params.sleeper_length_mm)) / 2 + 1.1;
  if (line.kind === "transition") {
    const end = model.endpoints[1].position;
    const change = (x - end[0]) * Math.cos(line.angle_rad) + (y - end[1]) * Math.sin(line.angle_rad);
    return { ...params, length_mm: round(Math.max(sleeperWidth + 1, line.length_mm + change)) };
  }
  const restricted = params.manufacturing_mode === "fully_printed" ||
    (typeof params.end_joiner === "string" && params.end_joiner !== "none");
  if (line.kind === "straight" && (restricted || Math.abs(y) < model.gauge_mm / 3)) {
    const socket = params.end_joiner === "both" || params.end_joiner === "socket";
    const joinerLength = params.joiner_style === "dovetail" ? 4 : 3;
    const endReserve = socket ? 2 * (joinerLength + Number(params.joiner_clearance_mm ?? 0.4) + 0.25) : 0;
    return { ...params, length_mm: round(Math.max(sleeperWidth + Math.max(1, endReserve + 0.1), x)) };
  }
  const lateral = Math.abs(y) > 0.001 ? y : (Math.sign(line.angle_rad) || 1) * 0.001;
  const sweep = 2 * Math.atan2(lateral, x);
  const radius = Math.max(radiusFloor, (x * x + lateral * lateral) / (2 * Math.abs(lateral)));
  const angle = Math.min(359, Math.max((sleeperWidth + 1) / radius / RAD, 0.01, Math.abs(sweep / RAD)));
  return { ...params, kind: "curve", radius_mm: round(radius), angle_deg: Math.sign(lateral) * round(angle) };
}

export function PlanEditor({ model, preview, params, onChange }: {
  model: TrackModel; preview: Preview | null; params: Params; onChange: (params: Params) => void;
}) {
  const svg = useRef<SVGSVGElement>(null);
  const drag = useRef<{ id: number; bounds: string } | null>(null);
  const [draft, setDraft] = useState<Params | null>(null);
  const points = centerline(model, preview);
  const far = points[points.length - 1];
  const margin = Math.max(model.gauge_mm * 2, model.centerline.length_mm * 0.32);
  const xs = points.map(([x]) => x), ys = points.map(([, y]) => -y);
  const bounds = [Math.min(...xs) - margin, Math.min(...ys) - margin,
    Math.max(...xs) - Math.min(...xs) + 2 * margin, Math.max(...ys) - Math.min(...ys) + 2 * margin].join(" ");
  let shown = points;
  if (draft && draft.kind === "curve") shown = curvePoints(Number(draft.radius_mm), Number(draft.angle_deg) * RAD);
  else if (draft) {
    const factor = Number(draft.length_mm) / model.centerline.length_mm;
    shown = points.map(([x, y]) => [x * factor, y * factor]);
  }
  const end = shown[shown.length - 1];
  const marker = Math.max(model.centerline.length_mm * 0.027, model.gauge_mm * 0.16);

  function pointerParams(event: PointerEvent): Params | null {
    const matrix = svg.current?.getScreenCTM();
    if (!matrix) return null;
    const point = new DOMPoint(event.clientX, event.clientY).matrixTransform(matrix.inverse());
    return dragTrackEnd([point.x, -point.y], model, params);
  }

  return <section className="plan-editor" aria-label="Visual track sizing">
    <svg ref={svg} viewBox={drag.current?.bounds ?? bounds} aria-label="Track centerline and endpoint"
      onPointerMove={(event) => { if (drag.current?.id === event.pointerId) setDraft(pointerParams(event)); }}
      onPointerUp={(event) => {
        if (drag.current?.id !== event.pointerId) return;
        const next = pointerParams(event);
        drag.current = null;
        setDraft(null);
        if (next) onChange(next);
      }}
      onPointerCancel={() => { drag.current = null; setDraft(null); }}>
      <polyline points={shown.map(([x, y]) => `${x},${-y}`).join(" ")} className="edit-centerline"
        strokeWidth={model.gauge_mm} />
      <circle cx={0} cy={0} r={marker * 0.65} className="edit-anchor" />
      <text x={-marker * 2.25} y={-marker * 1.5} fontSize={marker * 2}>A</text>
      <circle cx={end[0]} cy={-end[1]} r={marker} className="edit-handle" tabIndex={0}
        role="button" aria-label="Drag end B"
        onPointerDown={(event) => {
          if (event.button !== 0) return;
          event.preventDefault();
          svg.current?.setPointerCapture(event.pointerId);
          drag.current = { id: event.pointerId, bounds };
        }}
        onKeyDown={(event) => {
          const delta: Record<string, Point2> = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowDown: [0, -1], ArrowUp: [0, 1] };
          const move = delta[event.key];
          if (!move) return;
          event.preventDefault();
          const step = event.shiftKey ? 10 : 1;
          onChange(dragTrackEnd([far[0] + move[0] * step, far[1] + move[1] * step], model, params));
        }} />
      <text x={end[0] + marker * 1.4} y={-end[1] - marker} fontSize={marker * 2}>B</text>
    </svg>
    <p>A stays fixed. Drag B to resize. Drag sideways to bend compatible straights. Transitions keep their end curvatures.</p>
  </section>;
}
