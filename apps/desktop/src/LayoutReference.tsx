import { useState, type ReactNode } from "react";
import { calibrateReference, distanceInMillimetres, type ImageCalibration } from "./layoutCalibration";
import { rpc } from "./rpc";
import type { Point2 } from "./types";

export type LayoutReference = {
  filename: string; sha256: string; page: number; width_mm: number; x_mm: number; top_mm: number;
  opacity: number; mode: "original" | "overlay" | "converted";
  calibration?: ImageCalibration;
};
type PreviewReply = { url: string; pages: number; ratio?: number | null };
export type ReferencePreview = PreviewReply & { ratio: number };

async function screenPreview(reply: PreviewReply): Promise<ReferencePreview> {
  const image = new Image();
  image.src = reply.url;
  try {
    await image.decode();
  } catch {
    throw new Error("The reference could not be displayed as an image.");
  }
  const ratio = reply.ratio ?? image.naturalHeight / image.naturalWidth;
  if (!Number.isFinite(ratio) || ratio <= 0) throw new Error("The reference has no usable aspect ratio.");
  return { ...reply, ratio };
}

export async function importReference(file: File) {
  if (file.size === 0 || file.size > 12 * 1024 * 1024) throw new Error("Choose a reference file up to 12 MiB.");
  const content = await new Promise<string>((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result).split(",", 2)[1]);
    reader.onerror = () => reject(new Error("RailWaffle could not read the reference file."));
    reader.readAsDataURL(file);
  });
  const result = await rpc<{ sha256: string; preview: PreviewReply }>("layout.reference_import", { filename: file.name, content });
  return { sha256: result.sha256, preview: await screenPreview(result.preview) };
}

export async function viewReference({ filename, sha256, page }: LayoutReference): Promise<ReferencePreview> {
  return screenPreview(await rpc<PreviewReply>("layout.reference_view", { filename, sha256, page }));
}

export function ReferenceControls({ reference, preview, busy, onImport, onChange, onPage, onRemove, children }: {
  reference: LayoutReference | null; preview: ReferencePreview | null; busy: boolean;
  onImport: (file: File) => void; onChange: (change: Partial<LayoutReference>) => void;
  onPage: (page: number) => void; onRemove: () => void; children?: ReactNode;
}) {
  return <details className="layout-reference">
    <summary>Reference image{reference ? ` · ${reference.filename}` : ""}</summary>
    <div className="layout-controls">
      <label>Reference file<input type="file" accept=".png,.jpg,.jpeg,.tif,.tiff,.svg,.pdf" disabled={busy}
        onChange={(event) => {
          const file = event.currentTarget.files?.[0];
          if (file) onImport(file);
          event.currentTarget.value = "";
        }} /></label>
      {!reference && <span>Or drop a reference file on the layout.</span>}
      {reference && <>
        {(preview?.pages ?? 0) > 1 && <label>Reference page or frame<select value={reference.page} disabled={busy}
          onChange={(event) => onPage(Number(event.target.value))}>
          {Array.from({ length: preview!.pages }, (_, i) => <option key={i} value={i + 1}>{i + 1}</option>)}
        </select></label>}
        <label>Reference view<select value={reference.mode} disabled={busy}
          onChange={(event) => onChange({ mode: event.target.value as LayoutReference["mode"] })}>
          <option value="original">Original</option><option value="overlay">Overlay</option><option value="converted">Converted</option>
        </select></label>
        <button disabled={busy} onClick={onRemove}>Remove reference</button>
      </>}
    </div>
    {reference && <div className="layout-controls">
      {([ ["width_mm", "Image width (mm)"], ["x_mm", "Image left X (mm)"], ["top_mm", "Image top Y (mm)"] ] as const)
        .map(([key, label]) => <label key={key}>{label}<input type="number" step="any" value={reference[key]} disabled={busy}
          onChange={(event) => {
            const value = event.currentTarget.valueAsNumber;
            if (Number.isFinite(value) && (key !== "width_mm" || value > 0)) onChange({ [key]: value });
          }} /></label>)}
      <label>Source opacity ({reference.opacity}%)<input aria-label="Source opacity" type="range" min="0" max="100"
        value={reference.opacity} disabled={busy || reference.mode !== "overlay"}
        onChange={(event) => onChange({ opacity: Number(event.target.value) })} /></label>
    </div>}
    {children}
  </details>;
}

export function CalibrationControls({ reference, preview, points, busy, onPick, onCancel, onApply }: {
  reference: LayoutReference; preview: ReferencePreview; points: Point2[] | null; busy: boolean;
  onPick: () => void; onCancel: () => void; onApply: (result: Partial<LayoutReference>) => void;
}) {
  const [distance, setDistance] = useState("");
  const [unit, setUnit] = useState<"mm" | "in">("mm");
  const ratio = reference.calibration?.ratio ?? preview.ratio;
  const result = points?.length === 2
    ? calibrateReference(reference, ratio, [points[0], points[1]], distanceInMillimetres(distance, unit)) : null;
  if (!points) return <div className="layout-controls">
    <button disabled={busy} onClick={() => {
      setDistance(reference.calibration ? String(reference.calibration.distance_mm) : "");
      setUnit("mm");
      onPick();
    }}>{reference.calibration ? "Recalibrate image" : "Calibrate image"}</button>
    {reference.calibration && <span>Calibrated distance {Number(reference.calibration.distance_mm.toPrecision(8))} mm</span>}
  </div>;
  return <div className="layout-controls">
    <p>{points.length === 0 ? "Pick the first point on the image." : points.length === 1
      ? "Pick the second point on the image." : "Enter the real distance between the two points."}</p>
    {points.length === 2 && <>
      <label>Known distance<input type="number" min="0" step="any" value={distance} disabled={busy}
        onChange={(event) => setDistance(event.target.value)} /></label>
      <label>Distance unit<select value={unit} disabled={busy} onChange={(event) => setUnit(event.target.value === "in" ? "in" : "mm")}>
        <option value="mm">Millimetres</option><option value="in">Inches</option>
      </select></label>
      <button disabled={busy || !result} onClick={() => { if (result) onApply(result); }}>Apply calibration</button>
    </>}
    {points.length > 0 && <button disabled={busy} onClick={onPick}>Pick points again</button>}
    <button disabled={busy} onClick={onCancel}>Cancel calibration</button>
  </div>;
}
