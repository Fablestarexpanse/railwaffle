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
export interface Preview {
  primitives: (BoxPrim | SectorPrim)[];
  rails: {
    side: "left" | "right";
    points: [number, number, number][];
    head_width_mm: number;
    height_mm: number;
    preview_only: true;
  }[];
}
export interface Bbox { min: number[]; max: number[]; size: number[] }
export interface TrackModel {
  param_hash: string; gauge_mm: number; params: Record<string, unknown> & { experimental_fields: string[] };
  centerline: { kind: string; length_mm: number; radius_mm: number | null; angle_rad: number; chord_mm: number; sagitta_mm: number };
  rails: { left_gauge_line_mm: number; right_gauge_line_mm: number; inner_gauge_line_mm: number; outer_gauge_line_mm: number; note: string };
  sleepers: { count: number; spacing_mm: number };
  endpoints: { id: string; position: number[]; tangent: number[]; curvature: number; rail_top_z: number }[];
  printed_bbox: Bbox; assembly_bbox: Bbox; rail: { id: string; height_mm: number };
}
export interface TrackResult { model: TrackModel | null; findings: Finding[]; statuses: Statuses; fit: Fit | null; preview: Preview | null; overrides_rejected: unknown[] }
export interface ExportReport { ok: boolean; format: string; path: string; errors: string[] }
