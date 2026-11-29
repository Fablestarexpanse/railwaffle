import { useEffect, useRef, useState } from "react";
import { rpc } from "./rpc";
import type { Connector, ExportReport, Fit, ManufacturingPackage, ManufacturingRequest, PlatePlacement, PrinterRef } from "./types";

type CalibrationReport = {
  kit_id: string;
  parts: { name: string; exports: ExportReport[]; fit: Fit | null }[];
};

type Props = {
  projectRoot: string;
  onClose: () => void;
} & (
  | { kind: "track" | "calibration"; params: Record<string, unknown>; printer: PrinterRef | null }
  | { kind: "manufacturing"; request: ManufacturingRequest & { plan_id: string; placements?: PlatePlacement[] } }
  | { kind: "coupon"; request: { connector: Connector; printer: PrinterRef } }
);

const destinations = {
  track: ["Export track", "exports"],
  calibration: ["Export calibration kit", "calibration"],
  manufacturing: ["Export manufacturing plan", "manufacturing"],
  coupon: ["Export connector coupon", "manufacturing"],
};

function fileResult(report: ExportReport, part?: string): string {
  const label = [part, report.format.toUpperCase()].filter(Boolean).join(" ");
  return report.ok
    ? `✓ ${label} saved and verified: ${report.path}`
    : `✗ ${label} failed: ${report.errors.join(". ")}`;
}

export function ExportPanel(props: Props) {
  const { kind, projectRoot, onClose } = props;
  const dialog = useRef<HTMLDialogElement>(null);
  const chooseFormats = kind === "track" || kind === "manufacturing";
  const [title, folder] = destinations[kind];
  const separator = projectRoot.includes("\\") ? "\\" : "/";
  const [dir, setDir] = useState(`${projectRoot.replace(/[\\/]$/, "")}${separator}${folder}`);
  const [formats, setFormats] = useState({ stl: true, step: true });
  const [lines, setLines] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);
  const [packageDir, setPackageDir] = useState("");
  const selected = Object.entries(formats).filter(([, enabled]) => enabled).map(([format]) => format);

  useEffect(() => {
    const element = dialog.current;
    element?.showModal();
    return () => element?.close();
  }, []);

  async function run() {
    setBusy(true);
    setLines([]);
    setPackageDir("");
    try {
      const out_dir = dir.trim();
      if (props.kind === "manufacturing" || props.kind === "coupon") {
        const result = props.kind === "manufacturing"
          ? await rpc<ManufacturingPackage>("manufacturing.export", { ...props.request, out_dir, formats: selected })
          : await rpc<ManufacturingPackage>("manufacturing.connector_coupon", { ...props.request, out_dir });
        setPackageDir(result.package_dir);
        setLines([result.reused ? "Reused the verified package." : "Package saved and verified.",
          ...result.manifest.files.map((entry) => fileResult(entry.verification, entry.part_id))]);
      } else if (props.kind === "track") {
        const result = await rpc<{ exports: ExportReport[] }>("track.export",
          { params: props.params, printer: props.printer, out_dir, formats: selected });
        setLines(result.exports.map((report) => fileResult(report)));
      } else {
        const result = await rpc<CalibrationReport>("calibration.export", { params: props.params, printer: props.printer, out_dir });
        const files = result.parts.flatMap((part) => part.exports.map((report) => fileResult(report, part.name)));
        const misfits = result.parts.flatMap((part) => part.fit && !part.fit.fits ? [`✗ ${part.name} printer fit: ${part.fit.reason}`] : []);
        const allVerified = result.parts.every((part) => part.exports.every((report) => report.ok));
        setLines([
          allVerified ? `Kit ${result.kit_id} is unverified until measured. See PRINT_AND_TEST.md in the export folder.` : "Kit export failed verification.",
          ...files, ...misfits,
        ]);
      }
    } catch (error) {
      setLines([`✗ ${error instanceof Error ? error.message : String(error)}`]);
    } finally {
      setBusy(false);
    }
  }

  return (
    <dialog ref={dialog} className="dialog" aria-labelledby="export-heading"
      onCancel={(event) => { event.preventDefault(); if (!busy) onClose(); }}>
      <h2 id="export-heading">{title}</h2>
      <form onSubmit={(event) => { event.preventDefault(); if (!busy && dir.trim() && (!chooseFormats || selected.length)) void run(); }}>
        <label htmlFor="export_dir">Export folder</label>
        <input id="export_dir" value={dir} disabled={busy} onChange={(event) => setDir(event.target.value)} />
        {chooseFormats && <fieldset className="format-options"><legend>File formats</legend>
          {(["stl", "step"] as const).map((format) => (
            <label key={format} className="toggle"><input type="checkbox" checked={formats[format]} disabled={busy}
              onChange={(event) => setFormats({ ...formats, [format]: event.target.checked })} /> {format.toUpperCase()}</label>))}
        </fieldset>}
        <div className="row"><button type="submit" className="primary" disabled={busy || !dir.trim() || (chooseFormats && !selected.length)}>Export now</button>
          <button type="button" disabled={busy} onClick={onClose}>Close</button>
          {busy && <span role="status">Exporting and verifying…</span>}
        </div>
      </form>
      {packageDir && <p className="package-path"><code data-testid="manufacturing-package-dir">{packageDir}</code></p>}
      <ul data-testid="export-results" aria-live="polite">{lines.map((line, index) => <li key={index}>{line}</li>)}</ul>
    </dialog>
  );
}
