import { useMemo } from "react";
import type { ManufacturingPart, Plate, Point2, PrintBed, Rect2 } from "./types";

function polygon(points: Point2[]) {
  return points.map(([x, y]) => `${x},${y}`).join(" ");
}

function pathFrom(points: Point2[]) {
  const area = points.reduce((sum, [x, y], index) => {
    const [nextX, nextY] = points[(index + 1) % points.length];
    return sum + x * nextY - y * nextX;
  }, 0);
  return area === 0 ? "" : `M${polygon(area > 0 ? points : [...points].reverse())}Z`;
}

function footprint(part: ManufacturingPart) {
  const preview = part.preview;
  if ("mesh" in preview) {
    const { vertices, triangles } = preview.mesh;
    return triangles.map((face) => pathFrom(face.map((index) => {
      const [x, y] = vertices[index];
      return [x, y];
    }))).join("");
  }
  return preview.primitives.map((primitive) => {
    if (primitive.type === "polygon") return pathFrom(primitive.points);
    if (primitive.type === "box") {
      const { x, y, length, width, heading } = primitive;
      const cos = Math.cos(heading), sin = Math.sin(heading);
      const corners: Point2[] = [[-length / 2, -width / 2], [length / 2, -width / 2],
        [length / 2, width / 2], [-length / 2, width / 2]];
      return pathFrom(corners.map(([u, v]) => [x + u * cos - v * sin, y + u * sin + v * cos]));
    }
    const { cx, cy, start, sweep, r_in, r_out } = primitive;
    const steps = Math.max(8, Math.ceil(Math.abs(sweep) * 36));
    const angles = Array.from({ length: steps + 1 }, (_, index) => start + sweep * index / steps);
    const arc = (radius: number, headings: number[]): Point2[] => headings.map((a) =>
      [cx + radius * Math.cos(a), cy + radius * Math.sin(a)]);
    return pathFrom([...arc(r_out, angles), ...arc(r_in, angles.reverse())]);
  }).join("");
}

function rectangle(rect: Rect2) {
  const [x, y, right, top] = rect;
  return { x, y, width: right - x, height: top - y };
}

export function PlatePreview({ bed, plate, parts, selected, onSelect }: {
  bed: PrintBed; plate: Plate; parts: ManufacturingPart[]; selected: string; onSelect: (id: string) => void;
}) {
  const outlines = useMemo(() => new Map(parts.map((part) => [part.id, footprint(part)])), [parts]);
  const xs = bed.outline_mm.map(([x]) => x), ys = bed.outline_mm.map(([, y]) => y);
  const minX = Math.min(...xs), maxX = Math.max(...xs), minY = Math.min(...ys), maxY = Math.max(...ys);
  const width = maxX - minX, height = maxY - minY;
  const padding = Math.max(width, height) * 0.045;

  return (
    <figure className="plate-view">
      <svg role="img" aria-label="Printer bed layout" viewBox={`${minX - padding} ${-maxY - padding} ${width + 2 * padding} ${height + 2 * padding}`}>
        <g transform="scale(1 -1)">
          <polygon className="bed-nominal" data-bed="nominal" points={polygon(bed.outline_mm)} />
          {bed.usable_rects.map((rect) => <rect key={rect.join()} className="bed-usable" data-bed="usable" {...rectangle(rect)} />)}
          {bed.excluded_rects.map((rect) => <rect key={rect.join()} className="bed-exclusion" data-bed="exclusion" {...rectangle(rect)} />)}
          {plate.placements.map((pose) => {
            const [x, y] = pose.translation_mm;
            return <g key={pose.part_id} className="plate-part" data-selected={pose.part_id === selected}
              onClick={() => onSelect(pose.part_id)}>
              <rect className="plate-reserved" {...rectangle(pose.reserved_rect)} />
              <path data-footprint={pose.part_id} className="plate-footprint" d={outlines.get(pose.part_id)}
                transform={`translate(${x} ${y}) rotate(${pose.rotation_deg})`}><title>{pose.part_id}</title></path>
            </g>;
          })}
        </g>
      </svg>
      <figcaption>
        <span className="plate-key"><i className="bed-nominal" />Nominal bed</span>
        <span className="plate-key"><i className="bed-usable" />Usable region</span>
        {bed.excluded_rects.length > 0 && <span className="plate-key"><i className="bed-exclusion" />Exclusion</span>}
        <span className="plate-key"><i className="plate-reserved" />Reserved bounds</span>
      </figcaption>
    </figure>
  );
}
