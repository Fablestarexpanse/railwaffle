export type Range = { min?: number; nominal?: number; max?: number };
export interface Scale {
  id: string; label: string; body: string; ratio: number; model_gauge_mm: number;
  track_rule_set: string | null; min_radius_floor_mm: number | null;
  experimental_defaults: Record<string, number | string>; provenance: Record<string, string>;
}
export interface RailProfile { id: string; code: number; height_mm: number; head_width_mm: number; foot_width_mm: number; foot_width_semantics_confidence: string }
export interface Meta { version: string; generator: string; rpc: string; python: string; project_root: string; deps: Record<string, string> }
export type PrinterRef = { id: string; x_mm?: number; y_mm?: number; z_mm?: number; nozzle_mm?: number; margin_mm?: number };
export interface PrinterSummary { id: string; name: string; manufacturer: string; aliases: string[]; bed: string; verification: string; source: string }
export interface Finding {
  rule_id: string; cls: string; what: string; why: string; action: string; overridable: boolean;
  value: number | number[] | null;
  limit: number | number[] | null;
  sources: string[];
  override: Record<string, unknown> | null;
}
export interface Statuses { geometry: string; manufacturing: string; operating: string }
export interface Fit { fits: boolean; rotation_deg: number | null; needed_mm: number[] | number | null; available_mm: number[] | number | null; reason: string }
export type BoxPrim = { type: "box"; x: number; y: number; z0: number; length: number; width: number; height: number; heading: number; role: string };
export type SectorPrim = { type: "sector"; cx: number; cy: number; r_in: number; r_out: number; start: number; sweep: number; z0: number; height: number; role: string };
export type PolygonPrim = { type: "polygon"; points: Point2[]; z0: number; height: number; role: string };
export interface Preview {
  primitives: (BoxPrim | SectorPrim | PolygonPrim)[];
  mesh?: CadMesh;
  rails: {
    side: "left" | "right";
    points: [number, number, number][];
    head_width_mm: number;
    height_mm: number;
    preview_only: true;
  }[];
}
export interface Bbox { min: number[]; max: number[]; size: number[] }
export type TrackEndpoint = {
  id: string; position: number[]; tangent: number[]; curvature: number;
  rail_top_z: number; gauge_mm: number; rail_profile_id: string;
  up?: number[];
};
export interface TrackModel {
  param_hash: string; gauge_mm: number; params: Record<string, unknown> & { experimental_fields: string[] };
  centerline: { kind: string; length_mm: number; radius_mm: number | null; angle_rad: number; chord_mm: number;
    sagitta_mm: number | null; points_mm?: Point2[] };
  rails: { left_gauge_line_mm: number; right_gauge_line_mm: number; inner_gauge_line_mm: number; outer_gauge_line_mm: number; note: string };
  sleepers: { count: number; spacing_mm: number; size_mm: number[] };
  endpoints: TrackEndpoint[];
  printed_bbox: Bbox; assembly_bbox: Bbox; rail: { id: string; height_mm: number };
}
export interface TrackResult { model: TrackModel | null; findings: Finding[]; statuses: Statuses; fit: Fit | null; preview: Preview | null; overrides_rejected: unknown[] }
export interface ExportReport { ok: boolean; format: string; path: string; errors: string[] }

export type Point2 = [number, number];
export type Rect2 = [number, number, number, number];
export type Connector = {
  style: "none" | "top_slot";
  tongue_width_mm?: number;
  tongue_length_mm?: number;
  height_mm?: number;
  clearance_mm?: number;
  provenance?: { kind: "user_experimental" | "measured"; printer_id?: string; nozzle_mm?: number;
    material?: string; measurement_ref?: string };
};
export type ManufacturingOptions = {
  mode: "auto" | "manual"; cut_stations_mm: number[]; preferred_stations_mm: number[];
  protected_intervals_mm: Point2[]; min_segment_mm?: number; max_segment_mm?: number;
  allowance_mm: number; priority: "fewest_joints" | "plate_utilization"; connector: Connector; material?: string;
};
export type ManufacturingRequest = {
  params: Record<string, unknown>; printer: PrinterRef; options: ManufacturingOptions;
};
export type PlatePlacement = {
  part_id: string; plate_index: number; rotation_deg: number; translation_mm: Point2; reserved_rect: Rect2;
};
export type Plate = { plate_index: number; placements: PlatePlacement[]; used_fraction: number };
export type PrintBed = {
  outline_mm: Point2[]; usable_rects: Rect2[]; excluded_rects: Rect2[]; max_z_mm: number; description: string;
};
export type ManufacturingPart = {
  id: string; station_range_mm: Point2; local_bounds: Bbox; endpoints: { id: string }[];
  preview: { primitives: Preview["primitives"] } | {
    mesh: { vertices: [number, number, number][]; triangles: [number, number, number][] };
  };
};
export type ManufacturingFinding = { code?: string; rule_id?: string; what?: string; why: string; action: string };
export type ManufacturingPlan = {
  plan_id: string | null; source_hash: string | null; bed: PrintBed; parts: ManufacturingPart[]; plates: Plate[];
  joints: { id: string; endpoint_ids: [string, string]; verification: string }[];
  findings: ManufacturingFinding[]; placement_method: "heuristic" | "manual" | null;
};
export type ManufacturingPackage = {
  package_dir: string; reused: boolean; manifest: { files: { part_id: string; verification: ExportReport }[] };
};

export type CatalogAsset = {
  asset_id: string; name: string; latest_revision: number; kind: string; scale_id: string;
  production_revision: number | null;
};
export type CatalogRecord = {
  asset_id: string; name: string; revision: number; source_hash: string;
  snapshot: TrackResult & { params: Record<string, unknown>; cad?: {
    origin: "externally_edited"; source_revision: number; validation: CadReturnReview; mesh: CadMesh;
  } };
};
export type CatalogRevision = { revision: number; package_count: number; production: boolean };
export type CatalogGeometry = {
  package_id: string; formats: string[]; files: { file: string; role: string; sha256: string; part_id?: string }[];
};
export type CadMesh = { vertices: number[][]; triangles: number[][] };
type CadMeasurement = { min_mm: number[]; max_mm: number[]; size_mm: number[]; volume_mm3: number };
export type CadReturnReview = {
  review_id: string; original: CadMeasurement; returned: CadMeasurement; volume_delta_mm3: number;
  envelope_changed: boolean; connection_status: "unchanged" | "review_required";
  flat_support_error: string | null; production_eligible: boolean;
};
export type PrinterProfile = {
  name: string; process: "fdm" | "msla" | "sls" | "belt"; nozzle_mm: number; margin_mm: number;
  bed: { shape?: "rect" | "circle" | "polygon"; polygon_mm: Point2[]; diameter_mm?: number | null;
    max_z_mm: number; excluded_regions?: Point2[][] };
};
