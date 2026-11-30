import { useEffect, useRef, useState } from "react";
import { rpc } from "./rpc";
import { hasCant } from "./trackShape";
import type { Connector, ExportReport, Fit, ManufacturingPackage, ManufacturingRequest, PlatePlacement, PrinterRef } from "./types";

type CalibrationReport = {
  kit_id: string;
  parts: { name: string; exports: ExportReport[]; fit: Fit | null }[];
};

type Props = {
  projectRoot: string;
  onClose: () => void;
} & (
  | { kind: "track" | "calibration"; params: Record<string, unknown>; printer: PrinterRef | null; tieSize?: number[] }
  | { kind: "manufacturing"; request: ManufacturingRequest & { plan_id: string; placements?: PlatePlacement[] } }
  | { kind: "coupon"; request: { connector: Connector; printer: PrinterRef } }
);

const destinations = {
  track: ["Export track", "exports"],
  calibration: ["Export calibration kit", "calibration"],
  manufacturing: ["Export manufacturing plan", "manufacturing"],
  coupon: ["Export connector coupon", "manufacturing"],
};
const STOCK_DIMENSIONS = ["Length", "Width", "Thickness"];
const JIG_DEFAULTS = { port: "1.0", markWidth: "0.8", markDepth: "0.3", floor: "1.2", pocketDepth: "", wall: "" };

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
  const bankedTrack = props.kind === "track" && hasCant(props.params);
  const [title, folder] = destinations[kind];
  const separator = projectRoot.includes("\\") ? "\\" : "/";
  const [dir, setDir] = useState(`${projectRoot.replace(/[\\/]$/, "")}${separator}${folder}`);
  const [formats, setFormats] = useState({ stl: true, step: true });
  const [tieJig, setTieJig] = useState(false);
  const [jigClearance, setJigClearance] = useState("0.30");
  const [woodStock, setWoodStock] = useState(() => STOCK_DIMENSIONS.map((_, index) =>
    "tieSize" in props && props.tieSize?.[index] !== undefined ? String(props.tieSize[index]) : ""));
  const [jig, setJig] = useState(JIG_DEFAULTS);
  const [pushOut, setPushOut] = useState(true);
  const [alignment, setAlignment] = useState(true);
  const [wallCheck, setWallCheck] = useState(true);
  const [lines, setLines] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);
  const [packageDir, setPackageDir] = useState("");
  const selected = Object.entries(formats).filter(([, enabled]) => enabled).map(([format]) => format);

  useEffect(() => {
    const element = dialog.current;
    element?.showModal();
    return () => element?.close();
  }, []);

  function jigNumber(field: keyof typeof JIG_DEFAULTS, label: string, placeholder?: string) {
    return <label>{label}<input type="number" min="0" step="any" value={jig[field]} placeholder={placeholder}
      required={placeholder === undefined} disabled={busy} onChange={(event) => setJig({ ...jig, [field]: event.target.value })} /></label>;
  }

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
          { params: props.params, printer: props.printer, out_dir, formats: selected,
            ...(tieJig ? {
              tie_jig_clearance_mm: Number(jigClearance), tie_jig_stock_mm: woodStock.map(Number),
              tie_jig_options: {
                floor_mm: Number(jig.floor), pocket_depth_mm: jig.pocketDepth === "" ? null : Number(jig.pocketDepth),
                ...(pushOut ? { port_diameter_mm: Number(jig.port) } : {}),
                ...(alignment ? { mark_width_mm: Number(jig.markWidth), mark_depth_mm: Number(jig.markDepth) } : {}),
                minimum_wall_mm: wallCheck ? (jig.wall === "" ? null : Number(jig.wall)) : 0,
              },
            } : {}) });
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
        {kind === "track" && <>
          <label className="toggle"><input type="checkbox" checked={tieJig} disabled={busy || bankedTrack}
            onChange={(event) => { setTieJig(event.target.checked); setLines([]); }} /> Wooden tie jig</label>
          {bankedTrack && <p>Set cant and cross-level to zero to export a wooden tie jig.</p>}
          {tieJig && <>
            <p>Export an open tray for spacing wooden ties. Lift them out with masking tape and glue them to the roadbed.</p>
            <fieldset className="stock-options"><legend>Measured wood tie dimensions</legend>
              {STOCK_DIMENSIONS.map((dimension, index) => <label key={dimension}>{dimension} (mm)
                <input type="number" min="0" step="any" required value={woodStock[index]} disabled={busy}
                  onChange={(event) => setWoodStock((stock) => stock.map((value, i) => i === index ? event.target.value : value))} />
              </label>)}
            </fieldset>
            <label htmlFor="tie_jig_clearance">Pocket clearance per side (mm)</label>
            <input id="tie_jig_clearance" type="number" min="0" step="any" required value={jigClearance} disabled={busy}
              onChange={(event) => setJigClearance(event.target.value)} />
            <fieldset><legend>Jig options</legend>
              <label className="toggle"><input type="checkbox" checked={pushOut} disabled={busy}
                onChange={(event) => setPushOut(event.target.checked)} /> Push-out ports</label>
              {pushOut && jigNumber("port", "Port diameter (mm)")}
              <label className="toggle"><input type="checkbox" checked={alignment} disabled={busy}
                onChange={(event) => setAlignment(event.target.checked)} /> Centerline groove</label>
              {alignment && <div className="stock-options">
                {jigNumber("markWidth", "Groove width (mm)")}{jigNumber("markDepth", "Groove depth (mm)")}
              </div>}
              <label className="toggle"><input type="checkbox" checked={wallCheck} disabled={busy}
                onChange={(event) => setWallCheck(event.target.checked)} /> Check minimum wall thickness</label>
              {wallCheck && jigNumber("wall", "Minimum wall (mm)", "Printer nozzle or 0.40 mm")}
              <div className="stock-options">
                {jigNumber("floor", "Floor thickness (mm)")}{jigNumber("pocketDepth", "Pocket depth (mm)", "Half the tie thickness")}
              </div>
            </fieldset>
          </>}
        </>}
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
