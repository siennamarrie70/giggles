// The pieces Blue Grid's scenes are put together from: flow lines that run along any path, arrows, people, a street cut
// out of the ground, its houses and cars. All white clay on the blue sheet; only the flow is warm.
import React, {useMemo} from 'react';
import {CatmullRomCurve3, Color, ConeGeometry, Group, MeshBasicMaterial, MeshStandardMaterial, Quaternion, TubeGeometry, Vector3} from 'three';
import {Block, Blocks, V3} from '../../kit/blocks';
import {BUILDINGS, VEHICLES} from '../../kit/buildings';
import {Figure, makeFigure, Pose} from '../../kit/figure';
import {C, flowMaterial, haloMaterial, S} from './stage';

// --- flow ---------------------------------------------------------------------------------------------------------------

/** A line the flow runs along. `heat`: where along it it turns red (shares); `scale`: how many units across the scene is
 * (a line's thickness and its pulses go with it); `width`: thicker or thinner than usual. */
export type Line = {pts: V3[]; heat?: [number, number]; width?: number; scale: number; seed?: number; closed?: boolean};

export const Flow: React.FC<{line: Line; head: number; tail?: number; run: number; tip?: boolean; heat?: [number, number]}> = ({line, head, tail = -1, run, tip = true, heat}) => {
  const made = useMemo(() => {
    const curve = new CatmullRomCurve3(line.pts.map((p) => new Vector3(...p)), line.closed ?? false, 'centripetal');
    const mat = flowMaterial();
    const k = line.scale / 5.3;
    mat.uniforms.uLen.value = curve.getLength() / k;
    mat.uniforms.uSeed.value = ((line.seed ?? 0) * 0.37) % 1;
    const thick = 0.0165 * (line.width ?? 1) * k;
    const glow = (line.width ?? 1) > 2 ? 3 : 5.5; // a thick line's halo keeps close to it
    mat.uniforms.uSoft.value = line.closed ? 0 : Math.min(0.2, (thick * 5) / curve.getLength());
    const n = Math.min(400, Math.max(80, line.pts.length * 8));
    return {mat, halo: haloMaterial(mat), g: new TubeGeometry(curve, n, thick, 8, line.closed ?? false), soft: new TubeGeometry(curve, n, thick * glow, 18, line.closed ?? false)};
  }, [line]);
  const u = made.mat.uniforms;
  u.uHead.value = head >= 1 ? 1.001 : head <= 0 ? -1 : head;
  u.uTail.value = tail;
  u.uTip.value = tip && head < 1 ? 1 : 0;
  u.uRun.value = run;
  u.uHeat.value = heat ?? line.heat ?? [2, 3];
  if (head <= 0 || tail >= 1) return null;
  return (
    <>
      <mesh geometry={made.g} material={made.mat} frustumCulled={false} />
      <mesh geometry={made.soft} material={made.halo} frustumCulled={false} renderOrder={7} />
    </>
  );
};

/** The glowing point of an arrow: `at` its tip, along `dir`. */
export const Point: React.FC<{at: V3; dir: V3; size: number; hot?: number; show?: number}> = ({at, dir, size, hot = 0, show = 1}) => {
  const {g, m} = useMemo(() => {
    const cone = new ConeGeometry(0.36, 1, 28);
    cone.translate(0, -0.5, 0);
    return {g: cone, m: new MeshBasicMaterial({toneMapped: false})};
  }, []);
  if (show <= 0.01) return null;
  m.color.set(C.cool).lerp(new Color(C.hot), hot).multiplyScalar(1.2);
  const q = new Quaternion().setFromUnitVectors(new Vector3(0, 1, 0), new Vector3(...dir).normalize());
  return <mesh geometry={g} material={m} position={at} quaternion={q} scale={size * show} />;
};

// --- people ---------------------------------------------------------------------------------------------------------------

export const STANDING: Pose = {
  x: 0, z: 0, yaw: 0, lift: 0, squash: 1, crouch: 0.03, lean: 0, twist: 0, nod: 0, look: 0,
  left: {up: 0.05, out: 0.14, bend: 0.2}, right: {up: 0.05, out: 0.14, bend: 0.2},
};
/** Between two poses (`t` 0-1). */
export const between = (a: Pose, b: Pose, t: number): Pose => {
  const m = (x: number, y: number) => x + (y - x) * t;
  const arm = (p: Pose['left'], q: Pose['left']) => ({up: m(p.up, q.up), out: m(p.out, q.out), bend: m(p.bend, q.bend), turn: m(p.turn ?? 0, q.turn ?? 0)});
  return {
    x: m(a.x, b.x), z: m(a.z, b.z), yaw: m(a.yaw, b.yaw), lift: m(a.lift, b.lift), squash: m(a.squash, b.squash), crouch: m(a.crouch, b.crouch), lean: m(a.lean, b.lean), twist: m(a.twist, b.twist),
    nod: m(a.nod, b.nod), look: m(a.look, b.look), stride: m(a.stride ?? 0, b.stride ?? 0), left: arm(a.left, b.left), right: arm(a.right, b.right),
  };
};
/** Thrown off his feet: arms out in front, legs trailing. */
export const THROWN: Pose = {...STANDING, crouch: 0.32, lean: 0.12, nod: -0.5, stride: 0.42, left: {up: 2.0, out: 0.75, bend: 0.35}, right: {up: 1.35, out: 0.95, bend: 0.5}};
/** "So what?": the elbows in, the hands out. */
export const SHRUG: Pose = {...STANDING, nod: 0.06, left: {up: 0.25, out: 0.55, bend: 1.75, turn: 0.95}, right: {up: 0.25, out: 0.55, bend: 1.75, turn: 0.95}};

/** A person `tall` units high with his feet at `at`, turned by `turn` (x, y, z radians; about his middle when `mid`). */
export const Person: React.FC<{at: V3; tall: number; pose: Pose; turn?: V3; mid?: boolean; tone?: string}> = ({at, tall, pose, turn = [0, 0, 0], mid = false, tone = C.clay}) => {
  const fig: Figure = useMemo(() => makeFigure(new MeshStandardMaterial({color: tone, roughness: 0.9, metalness: 0})), [tone]);
  fig.set(pose);
  const k = tall / 1.86;
  const up = mid ? 0.95 : 0;
  return (
    <group position={[at[0], at[1] + up * k, at[2]]} rotation={turn} scale={k}>
      <group position={[0, -up, 0]}><primitive object={fig.root as Group} /></group>
    </group>
  );
};

// --- the street ---------------------------------------------------------------------------------------------------------------

export const TONES: Record<string, string> = {
  white: C.clay, main: C.blade, glass: '#8DA2BC', slate: '#6C7F97', stripe: C.cut, trim: C.cut, cut: C.cut, deep: '#A9BACD', green: '#C9D6E4', roof: C.cut, road: S.road, soil: S.soil, rock: S.rock, paint: C.clay, cargo: C.cut, cargoDeep: '#A9BACD',
};
/** What stands behind the story: a shade darker, so the white people and cars in front of it are seen. */
export const BACK: Record<string, string> = {white: '#B9C7D8', main: '#A6B7CB', glass: '#7089A8', slate: '#5F7590', trim: '#9DB0C6', cut: '#A9BACD', roof: '#9DB0C6'};
/** Every tone a set of blocks uses, in the clay palette (one it doesn't know: plain clay). */
export const Clay: React.FC<{blocks: Block[]; tones?: Record<string, string>}> = ({blocks, tones}) => {
  const all = useMemo(() => ({...Object.fromEntries(blocks.map((b) => [b.tone, C.clay])), ...TONES, ...tones}), [blocks, tones]);
  return <Blocks blocks={blocks} tones={all} roughness={0.95} />;
};

export const box = (size: V3, at: V3, tone = 'white', r = 0.03, rot?: V3): Block => ({shape: 'box', size, at, tone, r, ...(rot ? {rot} : {})});
export const tree = (x: number, z: number, k = 1): Block[] => [
  {shape: 'cyl', size: [0.06 * k, 0.5 * k, 0.05 * k], at: [x, 0, z], tone: 'slate'}, {shape: 'ball', size: [0.36 * k, 1.2, 0], at: [x, 0.4 * k, z], tone: 'main'},
];
export const building = (kind: string, x: number, z: number, k = 1): Block[] =>
  BUILDINGS[kind]().map((b) => ({...b, size: (b.shape === 'ball' ? [b.size[0] * k, b.size[1], 0] : b.size.map((v) => v * k)) as V3, at: [b.at[0] * k + x, b.at[1] * k, b.at[2] * k + z], r: b.r === undefined || b.shape === 'cyl' ? b.r : b.r * k}));

export const VAN = VEHICLES.van();
export const TRUCK = VEHICLES.truck();
/** A small car driving towards +x. */
export const CAR: Block[] = [
  box([1.7, 0.4, 0.82], [0, 0.18, 0], 'white', 0.12), box([0.92, 0.34, 0.74], [-0.08, 0.56, 0], 'white', 0.12), box([0.8, 0.22, 0.78], [-0.08, 0.6, 0], 'slate', 0.05), box([0.96, 0.2, 0.6], [-0.08, 0.6, 0], 'slate', 0.05),
  box([0.04, 0.1, 0.66], [0.85, 0.36, 0], 'trim', 0.01),
  ...[-0.52, 0.52].flatMap((x): Block[] => [0.36, -0.36].map((z) => ({shape: 'wheel', size: [0.18, 0.14, 0], at: [x, 0.18, z], tone: 'slate'}))),
];

/** A street cut out of the ground like a slice of cake, from x0 to x1: a road with its lines, a pavement on each side and
 * the layers under it showing on the cut. `bare`: a stretch of road left out (its asphalt is drawn apart). */
export const ground = (x0: number, x1: number, deep = 1.5, bare?: [number, number]): Block[] => {
  const [w, mid] = [x1 - x0, (x0 + x1) / 2];
  const road = (a: number, b: number): Block => box([b - a, 0.12, 2.3], [(a + b) / 2, -0.1, 1.15], 'road', 0);
  const dashes = Array.from({length: Math.floor(w / 1.1)}, (_, k) => x0 + 0.55 + k * 1.1).filter((x) => !bare || x < bare[0] - 0.3 || x > bare[1] + 0.3);
  return [
    ...(bare ? [road(x0, bare[0]), road(bare[1], x1)] : [road(x0, x1)]),
    ...dashes.map((x) => box([0.5, 0.012, 0.07], [x, 0.018, 1.15], 'paint', 0)),
    box([w, 0.17, 2.6], [mid, -0.1, -1.3], 'cut', 0), box([w, 0.17, 0.5], [mid, -0.1, 2.55], 'cut', 0),
    box([w, 0.34, 5.4], [mid, -0.44, 0.1], 'soil', 0), box([w, deep - 0.44, 5.4], [mid, -deep, 0.1], 'rock', 0),
  ];
};
