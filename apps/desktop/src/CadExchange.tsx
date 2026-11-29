import { useState } from "react";
import { rpc } from "./rpc";
import type { CadReturnReview, CatalogGeometry, CatalogRecord } from "./types";

export function formatSize(size: number[]): string {
  return size.map((length) => Number(length.toFixed(2))).join(" × ") + " mm";
}

export function CadValidationSummary({ review }: { review: CadReturnReview }) {
  return <>
    <p>{formatSize(review.original.size_mm)} → {formatSize(review.returned.size_mm)} ·
      {" "}volume change {review.volume_delta_mm3.toFixed(3)} mm³</p>
    {review.envelope_changed && <p>Outer dimensions or position changed.</p>}
    <p>{review.connection_status === "review_required" ? "Connection zones differ. Production stays disabled."
      : "Connection zones match the original."}</p>
    {review.flat_support_error && <p className="error">{review.flat_support_error}</p>}
  </>;
}

export function CadExchange({ record, geometry, projectRoot, onReceive }: {
  record: CatalogRecord; geometry: CatalogGeometry; projectRoot: string; onReceive: (record: CatalogRecord) => void;
}) {
  const files = geometry.files.filter((file) => file.role === "step");
  const [part, setPart] = useState(files[0]?.part_id);
  const [path, setPath] = useState("");
  const [handoff, setHandoff] = useState("");
  const [review, setReview] = useState<CadReturnReview | null>(null);
  const [acknowledged, setAcknowledged] = useState(false);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");
  const key = { asset_id: record.asset_id, revision: record.revision, package_id: geometry.package_id };
  const needsReview = review?.connection_status === "review_required";
  const canReceive = !record.snapshot.cad && files.length === 1;

  async function run(action: "send" | "review" | "receive") {
    setPending(true);
    setError("");
    try {
      if (action === "send") {
        const separator = projectRoot.includes("\\") ? "\\" : "/";
        const copy = await rpc<{ path: string }>("cad.export_catalog_step", {
          ...key, part_id: part, out_dir: `${projectRoot.replace(/[\\/]$/, "")}${separator}cad-handoff`,
        });
        setHandoff(copy.path);
      } else if (action === "review") {
        setReview(null);
        setAcknowledged(false);
        setReview(await rpc<CadReturnReview>("cad.review_return", { ...key, step_path: path.trim() }));
      } else if (review) {
        const saved = await rpc<{ record: CatalogRecord }>("cad.import_return", {
          ...key, step_path: path.trim(), review_id: review.review_id, acknowledge_connection_changes: acknowledged,
        });
        onReceive(saved.record);
      }
    } catch (problem) {
      setError(problem instanceof Error ? problem.message : String(problem));
    } finally {
      setPending(false);
    }
  }

  return <fieldset className="cad-exchange" disabled={pending}>
    <legend>SolidCraft STEP exchange</legend>
    {files.length > 1 && <label>STEP part<select aria-label="STEP part" value={part} onChange={(event) => {
      setPart(event.target.value);
      setHandoff("");
    }}>
      {files.map((file) => <option key={file.file} value={file.part_id}>{file.file}</option>)}
    </select></label>}
    <button type="button" onClick={() => void run("send")}>Export STEP for SolidCraft</button>
    {handoff && <p className="package-path" data-testid="cad-handoff">{handoff}</p>}
    {canReceive ? <>
      <label>Returned STEP path<input value={path} onChange={(event) => {
        setPath(event.target.value);
        setReview(null);
        setAcknowledged(false);
      }} /></label>
      <button type="button" disabled={!path.trim()} onClick={() => void run("review")}>Review returned STEP</button>
      {review && <div data-testid="cad-review">
        <CadValidationSummary review={review} />
        {needsReview && <label><input type="checkbox" checked={acknowledged}
          onChange={(event) => setAcknowledged(event.target.checked)} /> Save the connection changes for review</label>}
        <button type="button" disabled={needsReview && !acknowledged} onClick={() => void run("receive")}>Save returned revision</button>
      </div>}
    </> : <p>Receive from the original whole-track revision with one STEP file.</p>}
    {pending && <p role="status">Checking STEP geometry…</p>}
    {error && <p className="error" role="alert">{error}</p>}
  </fieldset>;
}
