import { Grid, Line, OrbitControls } from "@react-three/drei";
import { Canvas, useThree } from "@react-three/fiber";
import { useEffect, useLayoutEffect, useMemo, useRef } from "react";
import * as THREE from "three";
import { boxMatrices, polygonGeometry, sectorGeometry } from "./geometry";
import type { Bbox, BoxPrim, CadMesh, PolygonPrim, Preview, SectorPrim, TrackModel } from "./types";

const COLORS: Record<string, string> = { base: "#626b75", sleeper: "#936848", shoulder: "#d3a170", rail: "#98a9ba",
  tie_plate: "#a7a5a0", spike: "#c0c6cb", clip: "#c59067", concrete_tie: "#96948c", skew_tie: "#936848" };

function Boxes({ boxes, color }: { boxes: BoxPrim[]; color: string }) {
  const ref = useRef<THREE.InstancedMesh>(null);
  const invalidate = useThree((state) => state.invalidate);
  const mats = useMemo(() => boxMatrices(boxes), [boxes]);
  useLayoutEffect(() => {
    const mesh = ref.current;
    if (!mesh) return;
    mats.forEach((matrix, index) => mesh.setMatrixAt(index, matrix));
    mesh.instanceMatrix.needsUpdate = true;
    mesh.computeBoundingSphere();
    invalidate();
  }, [mats, invalidate]);
  return (
    <instancedMesh ref={ref} args={[undefined, undefined, boxes.length]} key={boxes.length}>
      <boxGeometry args={[1, 1, 1]} /><meshStandardMaterial color={color} />
    </instancedMesh>
  );
}

function Sector({ s }: { s: SectorPrim }) {
  const geo = useMemo(() => sectorGeometry(s), [s]);
  useEffect(() => () => geo.dispose(), [geo]);
  return <mesh geometry={geo} position={[s.cx, s.cy, s.z0]}><meshStandardMaterial color={COLORS.base} /></mesh>;
}

function PolygonBase({ base }: { base: PolygonPrim }) {
  const geo = useMemo(() => polygonGeometry(base.points, base.height), [base]);
  useEffect(() => () => geo.dispose(), [geo]);
  return <mesh geometry={geo} position={[0, 0, base.z0]}><meshStandardMaterial color={COLORS.base} /></mesh>;
}

export type View = "3d" | "top" | "side";

function CameraRig({ bounds, view }: { bounds: Bbox | undefined; view: View }) {
  const { camera, controls, size, invalidate } = useThree();
  const orbit = controls as { target: THREE.Vector3; update: () => void } | null;
  const boundsKey = JSON.stringify(bounds);
  useLayoutEffect(() => {
    if (!bounds || !(camera instanceof THREE.PerspectiveCamera) || size.height === 0) return;
    const b = bounds;
    const c = new THREE.Vector3((b.min[0] + b.max[0]) / 2, (b.min[1] + b.max[1]) / 2, (b.min[2] + b.max[2]) / 2);
    const fov = THREE.MathUtils.degToRad(camera.fov / 2);
    const limit = Math.min(fov, Math.atan(Math.tan(fov) * size.width / size.height));
    const distance = Math.max(20, Math.hypot(...b.size) / 2) / Math.sin(limit) * 1.08;
    const offset = { "3d": [0.45, -1, 0.78], top: [0, -0.00001, 1], side: [0, -1, 0] }[view];
    camera.up.set(0, 0, 1);
    camera.position.copy(c).add(new THREE.Vector3(...offset).setLength(distance));
    camera.lookAt(c);
    if (orbit) { orbit.target.copy(c); orbit.update(); }
    invalidate();
  }, [boundsKey, view, size.width, size.height, camera, orbit, invalidate]);
  return null;
}

function ImportedMesh({ data }: { data: CadMesh }) {
  const geometry = useMemo(() => {
    const mesh = new THREE.BufferGeometry();
    mesh.setAttribute("position", new THREE.Float32BufferAttribute(data.vertices.flat(), 3));
    mesh.setIndex(data.triangles.flat());
    mesh.computeVertexNormals();
    return mesh;
  }, [data]);
  useEffect(() => () => geometry.dispose(), [geometry]);
  return <mesh geometry={geometry}><meshStandardMaterial color={COLORS.sleeper} /></mesh>;
}

export function Viewport({ preview, model, view, imported }: {
  preview: Preview | null; model: TrackModel | null; view: View; imported?: { mesh: CadMesh; bounds: Bbox };
}) {
  const byRole = useMemo(() => {
    const out: Record<string, BoxPrim[]> = {};
    preview?.primitives.forEach((p) => { if (p.type === "box") (out[p.role] ??= []).push(p); });
    return out;
  }, [preview]);
  const sectors = (preview?.primitives.filter((p) => p.type === "sector") ?? []) as SectorPrim[];
  const polygons = preview?.primitives.filter((p) => p.type === "polygon") ?? [];
  return (
    <Canvas frameloop="demand" dpr={[1, 2]} fallback={<p className="preview-unavailable">3D preview requires WebGL.</p>}
      camera={{ fov: 35, near: 0.5, far: 20000, up: [0, 0, 1], position: [150, -250, 200] }} className="viewport">
      <color attach="background" args={["#1a1e24"]} />
      <ambientLight intensity={1.3} /><directionalLight position={[200, -300, 500]} intensity={2.2} />
      <Grid args={[2000, 2000]} cellSize={10} sectionSize={50} position={[0, 0, -0.1]} rotation={[Math.PI / 2, 0, 0]}
        cellColor="#363e48" sectionColor="#506070" fadeDistance={700} infiniteGrid />
      {Object.entries(byRole).map(([role, boxes]) => <Boxes key={`${role}:${boxes.length}`} boxes={boxes} color={COLORS[role] ?? "#999"} />)}
      {sectors.map((s, i) => <Sector key={i} s={s} />)}
      {polygons.map((base, i) => <PolygonBase key={i} base={base} />)}
      {preview?.mesh && <ImportedMesh data={preview.mesh} />}
      {preview?.rails.map((r) => <Line key={r.side} points={r.points} color="#b8c4cf" lineWidth={2} dashed={false} />)}
      {imported && <ImportedMesh data={imported.mesh} />}
      <OrbitControls makeDefault />
      <CameraRig bounds={imported?.bounds ?? model?.assembly_bbox} view={view} />
    </Canvas>
  );
}
