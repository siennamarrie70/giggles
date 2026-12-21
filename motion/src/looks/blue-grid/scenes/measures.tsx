// Two things to measure: the wind in two tubes cut open, each as high as it is fast; and a wave running up a mountain
// shore beside a landmark at its true height.
import React, {useMemo} from 'react';
import {BufferGeometry, DoubleSide, ExtrudeGeometry, MeshStandardMaterial, Shape} from 'three';
import type {V3} from '../../../kit/blocks';
import {project} from '../../../kit/camera';
import {ClayObject, Part as ClayPart} from '../../../kit/clay';
import {clamp, easeInOutSine, easeOutCubic, mix} from '../../../kit/ease';
import {seeded} from '../../../kit/random';
import {springAt} from '../../../kit/spring';
import {cutFace, P2, revolve} from '../machines';
import {box, Clay, Flow, Line, tree} from '../pieces';
import {C, S} from '../stage';
import {Cue, move, SceneDef, view} from './core';

// --- two wind gauges ----------------------------------------------------------------------------------------------------------

const TALL = 3.72; // the bigger one's height, in units
const [BIG_X, SMALL_X, R] = [0.98, -1.02, 0.62];
const twist = (h: number, k: number): Line => {
  const n = Math.max(10, Math.round(h * 22));
  return {
    pts: Array.from({length: n}, (_, i) => {
      const t = i / (n - 1);
      const p = (k / 3) * Math.PI * 2 + t * h * 3.4;
      return [Math.cos(p) * 0.3, 0.05 + t * (h - 0.16), Math.sin(p) * 0.3] as V3;
    }),
    scale: 5, seed: k, width: 1.15, heat: [0.1, 0.75],
  };
};
/** A tube of white clay with its front cut away, `h` high, on a foot. */
const tube = (h: number) => {
  const wall: P2[] = [[0, R - 0.1], [h, R - 0.1], [h + 0.035, R - 0.05], [h, R], [0, R]];
  const foot: P2[] = [[-0.16, 0], [-0.16, R + 0.14], [-0.02, R + 0.14], [0, R + 0.1], [0, 0]];
  return {skin: revolve('y', wall, 52, 308), faces: [cutFace('y', wall, 52), cutFace('y', wall, -52)], foot: revolve('y', foot, 0, 360)};
};
const Gauge: React.FC<{x: number; h: number; w: number; at: number}> = ({x, h, w, at}) => {
  const made = useMemo(() => ({
    t: tube(h), lines: [0, 1, 2].map((k) => twist(h, k)), clay: new MeshStandardMaterial({color: C.clay, roughness: 0.95}), cut: new MeshStandardMaterial({color: C.cut, roughness: 0.95, side: DoubleSide}),
  }), [h]);
  const up = Math.max(0.004, springAt(w, at, 30, 'snap'));
  return (
    <group position={[x, 0, 0]}>
      <mesh geometry={made.t.foot} material={made.clay} castShadow receiveShadow />
      <group scale={[1, up, 1]}>
        <mesh geometry={made.t.skin} material={made.clay} castShadow receiveShadow />
        {made.t.faces.map((g, k) => <mesh key={k} geometry={g} material={made.cut} receiveShadow />)}
      </group>
      {made.lines.map((l, k) => <Flow key={k} line={l} head={easeOutCubic(clamp((w - at - 6 - k * 2) / 16))} run={w * 2.4} />)}
      {up > 0.5 && <pointLight position={[0, h * 0.5, 0.5]} color="#FF7A40" intensity={0.5} distance={h * 0.9 + 1} decay={1.2} />}
    </group>
  );
};
const ratioOf = (q: Cue) => clamp(Number(q.slots.small ?? 1) / Number(q.slots.big ?? 2), 0.08, 0.95);
const PLINTH = [box([5.0, 0.16, 2.2], [0, -0.34, 0], 'main', 0.06)];

export const gauges: SceneDef = {
  needs: ['big', 'small'],
  orbit: move(view([0, 1.68, 0], 5.25, 15, 10, 890), view([0, 1.68, 0], 4.9, 2, 7, 880)),
  spots: (_, q) => ({big: [BIG_X - 0.56, TALL - 0.12, 0.2], small: [SMALL_X - 0.2, TALL * ratioOf(q) + 0.02, 0.2]}),
  sides: {big: {up: true, left: true, y: 560}, small: {up: true, left: true, y: 930}},
  Body: ({w, q}) => (
    <>
      <Clay blocks={PLINTH} />
      <Gauge x={BIG_X} h={TALL} w={w} at={q.b.big} />
      <Gauge x={SMALL_X} h={TALL * ratioOf(q)} w={w} at={q.b.small} />
    </>
  ),
  dims: (f, q, o) => { // the small one's height, marked off along the big one
    if (q.b.number === undefined) return [];
    const r = ratioOf(q);
    const x = BIG_X + R + 0.2;
    return [{a: project([x, 0, 0], o), b: project([x, TALL, 0], o), grow: easeInOutSine(clamp((f - q.b.number + 12) / 16)), marks: Array.from({length: Math.floor(1 / r)}, (_, k) => (k + 1) * r), tick: 24}];
  },
  reach: 4.2, shade: 1268,
};

// --- a wave running up a mountain shore ----------------------------------------------------------------------------------------

const TOP = 3.35; // how high the wave gets, in units
const DEPTH = 2.9;
const SLOPE: P2[] = [[-0.9, 0], [-0.45, 0.12], [0.1, 0.62], [0.65, 1.4], [1.2, 2.35], [1.7, 3.1], [2.15, 3.85], [2.75, 4.5], [3.4, 4.75]]; // the mountain's side: x, y
const BED: P2[] = [[-1.4, -0.28], [-2.2, -0.55], [-4.1, -0.7]]; // the sea's floor, going out
const slopeX = (y: number) => {
  const k = Math.max(1, SLOPE.findIndex((p) => p[1] >= y));
  const [a, b] = [SLOPE[k - 1], SLOPE[k]];
  return mix(a[0], b[0], clamp((y - a[1]) / (b[1] - a[1] || 1)));
};
const slab = (pts: P2[], depth: number): BufferGeometry => {
  const s = new Shape();
  pts.forEach(([x, y], i) => (i ? s.lineTo(x, y) : s.moveTo(x, y)));
  s.closePath();
  const g = new ExtrudeGeometry(s, {depth, bevelEnabled: false});
  g.translate(0, 0, -depth / 2);
  return g;
};
/** The water's top from the open sea to where it touches the mountain, `h` up it; `roll` 0-1: the wave on its way in. */
const waterTop = (h: number, roll: number): P2[] => {
  const x1 = slopeX(Math.max(0.02, h)) + 0.02;
  const back = 1.9 + 0.5 * h;
  return Array.from({length: 40}, (_, i) => {
    const x = mix(-4.1, x1, i / 39);
    const wave = 0.95 * Math.exp(-(((x - mix(-5.2, -0.9, roll)) / 0.62) ** 2)) * (1 - clamp(h / 0.9));
    return [x, h * clamp((x - x1 + back) / back) ** 1.7 + wave + 0.02] as P2;
  });
};
const runUp = (w: number, q: Cue) => {
  const land = q.b.number;
  const hit = q.b.hit ?? land - 30;
  return {roll: easeInOutSine(clamp((w - q.b.flow) / Math.max(8, hit - q.b.flow))), h: TOP * easeOutCubic(clamp((w - hit) / Math.max(8, land - hit)))};
};
const STREAM: Line[] = [-0.95, -0.35, 0.3, 0.95].map((z, k) => ({
  pts: waterTop(TOP * (0.97 - 0.03 * k), 1).filter((_, i) => i % 2 === 0 || i === 39).map(([x, y]) => [x, y + 0.05, z] as V3), scale: 5.6, seed: k, width: 1.35, heat: [0.5, 0.98],
}));
const [TOWER_X, TOWER_Z] = [-2.35, -0.75];

export const surge: SceneDef = {
  needs: ['flow', 'number'],
  orbit: move(view([-0.35, 1.55, 0], 7.2, -20, 13, 900), view([-0.3, 1.6, 0], 6.55, -9, 10, 890)),
  spots: (f, q) => {
    const {h} = runUp(Math.min(f, q.restAt), q);
    return {wave: [slopeX(Math.max(h, 1.5) * 0.6) - 0.95, Math.max(h, 1.5) * 0.5, 0.95], tower: [TOWER_X, 1.9, TOWER_Z], top: [slopeX(TOP), TOP, 0.6]};
  },
  sides: {wave: {up: true, left: true, y: 800}, tower: {up: true, left: true, y: 640}, top: {up: true, left: false, y: 470}},
  Body: ({w, q}) => {
    const {roll, h} = runUp(w, q);
    const made = useMemo(() => {
      const rnd = seeded(12);
      return {
        land: slab([[-4.1, -1.1], [3.4, -1.1], ...[...SLOPE].reverse(), ...BED], DEPTH), rock: new MeshStandardMaterial({color: C.clay, roughness: 0.95}),
        water: new MeshStandardMaterial({color: S.water, roughness: 0.35, transparent: true, opacity: 0.86, side: DoubleSide}),
        trees: Array.from({length: 26}, (_, k) => {
          const y = 0.5 + (k / 26) * 3.9 + 0.1 * rnd();
          return {y, b: tree(0, 0, 0.5 + 0.12 * rnd()), x: slopeX(y), z: -1.25 + 2.5 * rnd()};
        }),
        tones: {clay: C.clay, band: C.cut, window: '#8DA2BC', figure: C.clay},
      };
    }, []);
    const body = useMemo(() => slab([...waterTop(h, roll), ...[...SLOPE].reverse().filter(([, y]) => y < h), [-0.9, 0], ...BED], DEPTH - 0.04), [h, roll]);
    const model = q.slots.model as ClayPart[] | undefined;
    return (
      <>
        <mesh geometry={made.land} material={made.rock} castShadow receiveShadow />
        <mesh geometry={body} material={made.water} receiveShadow renderOrder={3} />
        {made.trees.map(({x, y, z, b}, k) => {
          const hit = clamp((h - y + 0.1) / 0.5); // the water takes them as it passes
          return hit < 1 ? <group key={k} position={[x, y - 0.05, z]} rotation={[0, 0, -1.1 * hit]}><Clay blocks={b} /></group> : null;
        })}
        {model && <group position={[TOWER_X, 0, TOWER_Z]}><ClayObject kind="tower" model={model} height={(TOP * Number(q.slots.tower)) / Number(q.slots.up)} tones={made.tones} /></group>}
        {w >= q.b.flow && STREAM.map((l, k) => <Flow key={k} line={l} head={clamp(0.06 + 0.46 * roll + 0.5 * (h / TOP))} run={w * 2} />)}
      </>
    );
  },
  count: (f, q) => runUp(f, q).h / TOP,
  dims: (f, q, o) => {
    const {h} = runUp(Math.min(f, q.restAt), q);
    if (h <= 0.03) return [];
    const x = Math.min(project([3.05, 0, DEPTH / 2], o)[0], 960);
    const at = (y: number): [number, number] => [x, project([slopeX(Math.max(y, 0.02)), y, DEPTH / 2], o)[1]];
    return [{a: at(0), b: at(h), grow: 1, tick: 26}];
  },
  reach: 5, shade: 1290,
};
