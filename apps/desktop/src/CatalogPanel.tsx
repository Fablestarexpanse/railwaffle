import { useEffect, useState } from "react";
import { rpc } from "./rpc";
import { CadExchange, CadValidationSummary, formatSize } from "./CadExchange";
import { RepeatOrder, type OrderLine } from "./RepeatOrder";
import type { CatalogAsset, CatalogGeometry, CatalogRecord, CatalogRevision, PrinterRef } from "./types";
import { Viewport } from "./Viewport";

function message(error: unknown): string {
  return error instanceof Error ? error.message : String(error);
}

export function CatalogPanel({ record, onSelect, onEdit, params, overrides, canSave, printer, projectRoot }: {
  record: CatalogRecord | null; onSelect: (record: CatalogRecord) => void;
  onEdit: (record: CatalogRecord) => void; params: Record<string, unknown>; overrides: object[]; canSave: boolean;
  printer: PrinterRef | null; projectRoot: string;
}) {
  const [assets, setAssets] = useState<CatalogAsset[]>([]);
  const [revisions, setRevisions] = useState<CatalogRevision[]>([]);
  const [packages, setPackages] = useState<CatalogGeometry[]>([]);
  const [name, setName] = useState("");
  const [search, setSearch] = useState("");
  const [kind, setKind] = useState("");
  const [pending, setPending] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [geometryError, setGeometryError] = useState("");
  const [refresh, setRefresh] = useState(0);
  const [order, setOrder] = useState<OrderLine[]>([]);
  const [exchange, setExchange] = useState("");
  const assetId = record?.asset_id;
  const revision = record?.revision;
  const shown = assets.filter((asset) => (!kind || asset.kind === kind) &&
    `${asset.name} ${asset.scale_id} ${asset.asset_id}`.toLowerCase().includes(search.trim().toLowerCase()));

  useEffect(() => {
    let active = true;
    rpc<CatalogAsset[]>("catalog.list", { details: true })
      .then((value) => { if (active) setAssets(value); })
      .catch((problem: unknown) => { if (active) setError(message(problem)); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [refresh]);

  useEffect(() => {
    let active = true;
    setRevisions([]);
    setPackages([]);
    setGeometryError("");
    if (assetId && revision) {
      rpc<CatalogRevision[]>("catalog.history", { asset_id: assetId })
        .then((value) => { if (active) setRevisions(value); })
        .catch((problem: unknown) => { if (active) setError(message(problem)); });
      rpc<CatalogGeometry[]>("catalog.geometry", { asset_id: assetId, revision })
        .then((value) => { if (active) setPackages(value); })
        .catch((problem: unknown) => { if (active) setGeometryError(message(problem)); });
    }
    return () => { active = false; };
  }, [assetId, revision, refresh]);

  async function open(id: string, number?: number) {
    setPending(true);
    setError("");
    try {
      onSelect(await rpc<CatalogRecord>("catalog.get", { asset_id: id, revision: number }));
    } catch (problem) {
      setError(message(problem));
    } finally {
      setPending(false);
    }
  }

  async function save(id?: string) {
    if (!canSave || pending || (!id && !name.trim())) return;
    setPending(true);
    setError("");
    try {
      onSelect(await rpc<CatalogRecord>("catalog.save_track",
        { params, overrides, asset_id: id, name: id ? undefined : name.trim() }));
      setName("");
      setRefresh((value) => value + 1);
    } catch (problem) {
      setError(message(problem));
    } finally {
      setPending(false);
    }
  }

  async function production(packageId: string) {
    if (!record || pending) return;
    setPending(true);
    setError("");
    try {
      await rpc("catalog.set_production", { asset_id: record.asset_id, revision: record.revision, package_id: packageId });
      setRefresh((value) => value + 1);
    } catch (problem) {
      setError(message(problem));
    } finally {
      setPending(false);
    }
  }

  function addToOrder(packageId: string) {
    if (!record) return;
    const { asset_id, revision, name } = record;
    setOrder((lines) => [...lines, { asset_id, revision, name, package_id: packageId, quantity: 1 }]);
  }

  const model = record?.snapshot.model;
  const cad = record?.snapshot.cad;
  const returned = cad?.validation.returned;
  const selected = revisions.find((item) => item.revision === revision);
  return (
    <section className="catalog-panel" aria-labelledby="catalog-heading">
      <h2 id="catalog-heading">Asset catalog</h2>
      {error && <p className="error" role="alert">{error}</p>}
      <div className="catalog-grid">
        <div className="catalog-assets">
          <label>Search assets<input value={search} onChange={(event) => setSearch(event.target.value)} /></label>
          <label>Track type<select aria-label="Filter by track type" value={kind} onChange={(event) => setKind(event.target.value)}>
            <option value="">All track types</option><option value="straight">Straight</option><option value="curve">Circular curve</option>
            <option value="transition">Transition curve</option>
          </select></label>
          {loading ? <p role="status">Loading assets…</p> : shown.length === 0 ? <p>No matching assets.</p> :
            <ul className="catalog-list">{shown.map((asset) => <li key={asset.asset_id}>
              <button aria-pressed={asset.asset_id === assetId} disabled={pending}
                onClick={() => void open(asset.asset_id)}>
                <strong>{asset.name}</strong>
                <span>{asset.scale_id} · {asset.kind === "transition" ? "Transition" : asset.kind === "curve" ? "Curve" : "Straight"} · Rev {asset.latest_revision}</span>
              </button>
            </li>)}</ul>}
          <form onSubmit={(event) => { event.preventDefault(); void save(); }}>
            <fieldset disabled={!canSave || pending}>
              <legend>Save current design</legend>
              <label>Asset name<input value={name} onChange={(event) => setName(event.target.value)} /></label>
              <button className="primary" disabled={!name.trim()}>Save new asset</button>
            </fieldset>
          </form>
        </div>
        {record && model && <div className="catalog-details">
          <div className="catalog-title">
            <h3>{record.name}</h3>
            {selected?.production && <span className="catalog-production" data-testid="catalog-production">
              {geometryError ? "Production files unavailable" : "Production revision"}
            </span>}
          </div>
          <div className="row">
            <label>Saved revision<select aria-label="Saved revision" value={revision} disabled={pending || !revisions.length}
              onChange={(event) => void open(record.asset_id, Number(event.target.value))}>
              {(revisions.length ? revisions : [{ revision: record.revision, production: false }]).map((item) => (
                <option key={item.revision} value={item.revision}>
                  Revision {item.revision}{item.production ? " · Production" : ""}
                </option>
              ))}
            </select></label>
            <p data-testid="catalog-length">{returned ? formatSize(returned.size_mm)
              : `${Number(model.centerline.length_mm.toFixed(3))} mm`}</p>
          </div>
          <div className="catalog-preview"><Viewport model={model} preview={cad ? null : record.snapshot.preview} view="top"
            imported={cad && returned ? {
              mesh: cad.mesh, bounds: { min: returned.min_mm, max: returned.max_mm, size: returned.size_mm },
            } : undefined} /></div>
          {cad ? <>
            <p data-testid="catalog-cad-origin">External STEP from revision {cad.source_revision} · Historical source parameters. {
              cad.validation.production_eligible ? "Connection zones and flat mesh verified." : "Production held for review."}</p>
            <details><summary>CAD validation report</summary><CadValidationSummary review={cad.validation} /></details>
          </> :
          <div className="row">
            <button disabled={pending} onClick={() => onEdit(record)}>Edit saved design</button>
            <button disabled={!canSave || pending} onClick={() => void save(record.asset_id)}>Save current design as revision</button>
          </div>}
          <h3>Managed geometry</h3>
          {geometryError ? <p className="error" role="alert">{geometryError}</p> :
            packages.length === 0 ? <p>Open Manufacturing plan to attach verified geometry for this revision.</p> :
              <ul className="catalog-packages">{packages.map((item) => <li key={item.package_id}>
                <span>{[...item.formats].reverse().map((format) => format.toUpperCase()).join(" + ")}
                  <small>{item.files.filter((file) => file.role === "stl" || file.role === "step").length} verified part files</small></span>
                <div className="row">
                {item.formats.includes("step") && <button onClick={() => setExchange(item.package_id)}>STEP exchange</button>}
                {item.formats.includes("stl") && <>
                  <button disabled={pending} onClick={() => void production(item.package_id)}>Use for production</button>
                  <button disabled={order.some((line) => line.asset_id === record.asset_id
                    && line.revision === record.revision && line.package_id === item.package_id)}
                    onClick={() => addToOrder(item.package_id)}>Add to repeat order</button>
                </>}
                </div>
              </li>)}</ul>}
          {packages.filter((item) => item.package_id === exchange).map((item) =>
            <CadExchange key={`${record.asset_id}:${record.revision}:${item.package_id}`} record={record} geometry={item}
              projectRoot={projectRoot} onReceive={(saved) => { onSelect(saved); setRefresh((value) => value + 1); }} />)}
        </div>}
      </div>
      <RepeatOrder lines={order} onChange={setOrder} printer={printer} projectRoot={projectRoot} />
    </section>
  );
}
