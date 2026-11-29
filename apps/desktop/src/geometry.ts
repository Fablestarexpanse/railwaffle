import * as THREE from "three";
import type { BoxPrim, SectorPrim } from "./types";

export const mm = (v: number) => `${v.toFixed(2)} mm`;

export function boxMatrices(boxes: BoxPrim[]): THREE.Matrix4[] {
  return boxes.map((b) => {
    const m = new THREE.Matrix4();
    m.compose(
      new THREE.Vector3(b.x, b.y, b.z0 + b.height / 2),
      new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(0, 0, 1), b.heading),
      new THREE.Vector3(b.length, b.width, b.height),
    );
    return m;
  });
}

/** Closed outline in the sector's local frame (centre at origin): outer arc forward, inner arc back. */
export function sectorOutline(s: SectorPrim, segments = 128): [number, number][] {
  const pts: [number, number][] = [];
  for (let i = 0; i < segments; i++) {
    const t = s.start + (s.sweep * i) / (segments - 1);
    pts.push([s.r_out * Math.cos(t), s.r_out * Math.sin(t)]);
  }
  for (let i = segments - 1; i >= 0; i--) {
    const t = s.start + (s.sweep * i) / (segments - 1);
    pts.push([s.r_in * Math.cos(t), s.r_in * Math.sin(t)]);
  }
  return pts;
}

export function sectorGeometry(s: SectorPrim): THREE.ExtrudeGeometry {
  return polygonGeometry(sectorOutline(s), s.height);
}

export function polygonGeometry(points: [number, number][], height: number): THREE.ExtrudeGeometry {
  const shape = new THREE.Shape(points.map(([x, y]) => new THREE.Vector2(x, y)));
  return new THREE.ExtrudeGeometry(shape, { depth: height, bevelEnabled: false });
}
