// Look 13, Isometric flow: a chain of three steps as a toy diorama on a rounded white slab, seen by a flat (no
// perspective) camera. Frame one is already the slab, the road, the trees and the vehicle, with the camera drifting.
// Each step's building pops up out of the ground on its word, hops and lands with a small squash, and its white label
// (number, word, grey time) pops above it. The road's centre line draws itself; cargo slides out of the middle
// building and hops in, the vehicle dipping each time; it eases away, rounds the bends and brakes with a nose dip at
// the last step, whose number turns into a green tick (or a coral cross, when the chain breaks). Nothing fades.
//
// Slots: title, steps [{word, time, building}] x3, vehicle, cargo, ends ('tick' | 'cross').
// Beats: `one`, `two`, `three` (each building rises, on its word; two and three default 10 frames apart), `arrive`
// (the vehicle reaches the last step, on its word; default 108).
import {ThreeCanvas} from '@remotion/three';
import {useThree} from '@react-three/fiber';
import React, {useLayoutEffect, useMemo} from 'react';
import {AbsoluteFill, CalculateMetadataFunction, useCurrentFrame} from 'remotion';
import {BufferAttribute, BufferGeometry, OrthographicCamera, Plane, Shape, ShapeGeometry, Vector3} from 'three';
import {Block, Blocks, V3, sizeOf} from '../../kit/blocks';
import {Contact} from '../../kit/contact';
import {Captions, planCaptions} from '../../kit/captions';
import {clamp, easeInOutSine, easeOutCubic, mix} from '../../kit/ease';
import {loadFamilies, useFonts} from '../../kit/fonts';
import {grainUrl} from '../../kit/grain';
import {textProblems} from '../../kit/layout';
import {fitLines, measureText, TypeSpec} from '../../kit/measure';
import {seeded, seedOf} from '../../kit/random';
import {FPS, H, HOLD_AT_END, SAFE, W} from '../../kit/safe';
import {Plan, ShotProps, TextBox} from '../../kit/shot';
import {springAt} from '../../kit/spring';
import {BUILDINGS, CARGO, VEHICLES} from '../../kit/buildings';

const C = {
  sky0: '#EEF2F7', sky1: '#E3E9F1', slab: '#F7F9FC', road: '#3A4458', mint: '#36C39A', blue: '#3B6CF6', coral: '#FF6A4D',
  slate: '#2B3445', white: '#FFFFFF', grey: '#7C8798', tick: '#22B07D',
};
const STEP_TONES = [C.mint, C.blue, C.coral];
const PALETTE = Object.values(C);
const darker = (hex: string, k: number) =>
  `#${[1, 3, 5].map((i) => Math.round(parseInt(hex.slice(i, i + 2), 16) * k).toString(16).padStart(2, '0')).join('')}`;

const TITLE: TypeSpec = {family: 'Inter Tight', weight: 800, size: 88, tracking: -0.025};
const WORD: TypeSpec = {family: 'Inter Tight', weight: 700, size: 42, tracking: -0.015};
const TIME: TypeSpec = {family: 'Inter Tight', weight: 500, size: 30};
const TITLE_TOP = 256;
const STILL = 20;
const CAPTION_Y = 1362;

// --- the diorama: places are given as [u, d], right on the screen and towards the viewer -------------------------------

const R2 = Math.SQRT2;
const at = (u: number, d: number): [number, number] => [(u + d) / R2, (d - u) / R2]; // -> x, z
const HALF = 6.15; // the slab's half side
const EDGE = HALF * R2;
const SPOTS: [number, number][] = [[-4.75, -1.25], [0.35, -3.75], [4.9, -1.15]]; // where the three buildings stand
const ROAD: [number, number][] = [[-5.1, 1.95], [-4.2, 1.65], [-2.9, 0.55], [-1.5, 0.05], [0, 0.6], [1.5, 1.95], [2.9, 2.75], [4.2, 2.45], [5.1, 1.75]];
const ROAD_W = 1.25;

type Curve = {pts: Vector3[]; len: number[]; total: number};
const curveOf = (): Curve => {
  const p = ROAD.map(([u, d]) => new Vector3(at(u, d)[0], 0, at(u, d)[1]));
  const pts: Vector3[] = [];
  const g = (i: number) => p[clamp(i, 0, p.length - 1)];
  for (let i = 0; i < p.length - 1; i++)
    for (let k = 0; k < 24; k++) {
      const t = k / 24;
      const [a, b, c, e] = [g(i - 1), g(i), g(i + 1), g(i + 2)];
      const f = (w: number, x: number, y: number, z: number) => 0.5 * (2 * x + (y - w) * t + (2 * w - 5 * x + 4 * y - z) * t * t + (3 * x - w - 3 * y + z) * t ** 3);
      pts.push(new Vector3(f(a.x, b.x, c.x, e.x), 0, f(a.z, b.z, c.z, e.z)));
    }
  pts.push(p[p.length - 1]);
  const len = [0];
  for (let i = 1; i < pts.length; i++) len.push(len[i - 1] + pts[i].distanceTo(pts[i - 1]));
  return {pts, len, total: len[len.length - 1]};
};
const CURVE = curveOf();
/** The road's point and heading (radians about y) at `s` along it. */
const along = (s: number): {p: Vector3; yaw: number} => {
  const q = clamp(s, 0, CURVE.total);
  let i = 1;
  while (i < CURVE.len.length - 1 && CURVE.len[i] < q) i++;
  const t = (q - CURVE.len[i - 1]) / (CURVE.len[i] - CURVE.len[i - 1]);
  const p = CURVE.pts[i - 1].clone().lerp(CURVE.pts[i], t);
  const [a, b] = [CURVE.pts[Math.max(0, i - 4)], CURVE.pts[Math.min(CURVE.pts.length - 1, i + 3)]];
  return {p, yaw: Math.atan2(-(b.z - a.z), b.x - a.x)};
};
const nearest = (x: number, z: number) => Math.min(...CURVE.pts.map((p) => Math.hypot(p.x - x, p.z - z)));
const ROAD_UD = CURVE.pts.map((p): [number, number] => [(p.x - p.z) / R2, (p.x + p.z) / R2]);
/** Whether something `tall` units high at (u, d) would stand in front of the road, as the camera sees it. */
const hidesRoad = (u: number, d: number, r: number, tall: number) =>
  ROAD_UD.some(([ru, rd]) => Math.abs(ru - u) < r + 0.3 && d > rd && d - rd < tall * 1.2 + ROAD_W / 2);

/** A flat strip along the road from `s0` to `s1`, with round ends. */
const strip = (s0: number, s1: number, width: number, y: number, round = true): BufferGeometry => {
  const v: number[] = [];
  const ix: number[] = [];
  const n = Math.max(2, Math.ceil((s1 - s0) / 0.12));
  for (let i = 0; i <= n; i++) {
    const {p, yaw} = along(mix(s0, s1, i / n));
    const [nx, nz] = [Math.sin(yaw), Math.cos(yaw)];
    v.push(p.x + (nx * width) / 2, y, p.z + (nz * width) / 2, p.x - (nx * width) / 2, y, p.z - (nz * width) / 2);
    if (i) ix.push(2 * i - 2, 2 * i, 2 * i - 1, 2 * i - 1, 2 * i, 2 * i + 1);
  }
  if (round)
    for (const s of [s0, s1]) {
      const {p} = along(s);
      const c = v.length / 3;
      v.push(p.x, y, p.z);
      for (let k = 0; k <= 28; k++) v.push(p.x + (width / 2) * Math.cos((k / 28) * 2 * Math.PI), y, p.z + (width / 2) * Math.sin((k / 28) * 2 * Math.PI));
      for (let k = 1; k <= 28; k++) ix.push(c, c + k + 1, c + k);
    }
  const g = new BufferGeometry();
  g.setAttribute('position', new BufferAttribute(new Float32Array(v), 3));
  g.setIndex(ix);
  g.computeVertexNormals();
  return g;
};

const VAN_AT = CURVE.total * 0.36; // beside the middle building's door
const VAN_TO = CURVE.total * 0.93;

const greenery = (seed: number): {trees: {x: number; z: number; r: number; h: number}[]; bushes: {x: number; z: number; r: number}[]} => {
  const rnd = seeded(seed);
  const trees: {x: number; z: number; r: number; h: number}[] = [];
  const bushes: {x: number; z: number; r: number}[] = [];
  const free = (u: number, d: number, room: number) => {
    const [x, z] = at(u, d);
    if (Math.abs(x) > HALF - 0.7 || Math.abs(z) > HALF - 0.7 || nearest(x, z) < room + ROAD_W / 2) return false;
    if (Math.hypot((u - POND[0]) / 1.45, (d - POND[1]) / 1.0) < 1.2) return false;
    if (Math.abs(u + 1.5) < 1.5 && d > -2.4 && d < 0.2) return false; // the conveyor
    return !SPOTS.some(([bu, bd]) => Math.abs(u - bu) < 2.35 && d > bd - 2.1 && d < bd + 3);
  };
  for (let k = 0; k < 900 && trees.length < 14; k++) {
    const [u, d] = [(rnd() * 2 - 1) * EDGE, (rnd() * 2 - 1) * EDGE];
    const [x, z] = at(u, d);
    if (free(u, d, 0.5) && !hidesRoad(u, d, 0.6, 1.5) && trees.every((t) => Math.hypot(t.x - x, t.z - z) > 1.25)) trees.push({x, z, r: 0.42 + rnd() * 0.2, h: 0.45 + rnd() * 0.25});
  }
  for (let k = 0; k < 200 && bushes.length < 7; k++) {
    const [u, d] = [(rnd() * 2 - 1) * EDGE, (rnd() * 2 - 1) * EDGE];
    const [x, z] = at(u, d);
    if (free(u, d, 0.2) && [...trees, ...bushes].every((t) => Math.hypot(t.x - x, t.z - z) > 0.8)) bushes.push({x, z, r: 0.16 + rnd() * 0.1});
  }
  return {trees, bushes};
};
const POND: [number, number] = [-2.2, 3.5];

// --- camera --------------------------------------------------------------------------------------------------------

type Iso = {azimuth: number; zoom: number}; // degrees; px per unit
const ELEV = 40;
const CENTRE_Y = 898; // where the slab's middle sits on the frame
const camOf = (restAt: number) => {
  const end = Math.min(restAt, 120);
  return (f: number): Iso => {
    const t = easeOutCubic(clamp(f / end));
    return {azimuth: mix(39, 45, t), zoom: mix(73, 65.5, t)};
  };
};
const setCamera = (c: OrthographicCamera, iso: Iso) => {
  const [a, e] = [(iso.azimuth * Math.PI) / 180, (ELEV * Math.PI) / 180];
  Object.assign(c, {left: -W / 2, right: W / 2, top: CENTRE_Y, bottom: CENTRE_Y - H, near: 1, far: 120, zoom: 1});
  // zoom about the slab's middle (0,0,0 at CENTRE_Y), not the frame's
  c.left = -W / 2 / iso.zoom;
  c.right = W / 2 / iso.zoom;
  c.top = CENTRE_Y / iso.zoom;
  c.bottom = (CENTRE_Y - H) / iso.zoom;
  c.position.set(50 * Math.cos(e) * Math.sin(a), 50 * Math.sin(e), 50 * Math.cos(e) * Math.cos(a));
  c.up.set(0, 1, 0);
  c.lookAt(0, 0, 0);
  c.updateProjectionMatrix();
  c.updateMatrixWorld(true);
};
const seen = (p: V3, iso: Iso): [number, number] => {
  const c = new OrthographicCamera();
  setCamera(c, iso);
  const v = new Vector3(...p).project(c);
  return [((v.x + 1) / 2) * W, ((1 - v.y) / 2) * H];
};
const IsoCamera: React.FC<{iso: Iso}> = ({iso}) => {
  const camera = useThree((s) => s.camera) as OrthographicCamera;
  useLayoutEffect(() => setCamera(camera, iso), [camera, iso]);
  return null;
};

// --- timing --------------------------------------------------------------------------------------------------------

type Step = {word: string; time?: string; building?: string};
type Slots = {title?: string; steps?: Step[]; vehicle?: string; cargo?: string; ends?: 'tick' | 'cross'};
const slotsOf = (p: ShotProps): Slots => p.slots as Slots;
const stepsOf = (s: Slots): Step[] => (s.steps ?? []).slice(0, 3);
const DRIVE = 40; // frames from setting off to stopping
const CARGO_GAP = 9;
const LOADS = 3;
const TRAVEL = 20; // frames a piece takes from the door to inside the vehicle

const timesOf = (props: ShotProps) => {
  const b = props.beats;
  const problems: string[] = [];
  const restAt = props.frames - (props.last ? HOLD_AT_END : STILL);
  const one = typeof b.one === 'number' ? b.one : 6;
  const two = typeof b.two === 'number' ? b.two : one + 10;
  const three = typeof b.three === 'number' ? b.three : two + 10;
  if (typeof b.arrive !== 'number') problems.push('beat "arrive" (the last step is reached) is missing');
  const arrive = typeof b.arrive === 'number' ? b.arrive : 108;
  const go = arrive - DRIVE;
  const loads = Array.from({length: LOADS}, (_, k) => go - 7 - (LOADS - 1 - k) * CARGO_GAP); // when each lands inside
  if (!(one < two && two < three)) problems.push('the steps rise out of order');
  if (three + 12 > arrive) problems.push('the vehicle arrives before the last building is up');
  if (arrive + 16 > restAt) problems.push(`it arrives too late to settle before the hold (frame ${restAt})`);
  return {rises: [one, two, three], go, arrive, restAt, loads: loads.filter((l) => l - TRAVEL > two + 5), problems};
};

const driveAt = (f: number, go: number, arrive: number): number => {
  const t = clamp((f - go) / (arrive - go));
  const e = t < 0.4 ? 0.5 * (t / 0.4) ** 2 * 0.8 : 0; // pull away, then a long brake
  const s = t < 0.4 ? e : 0.4 + 0.6 * (1 - (1 - (t - 0.4) / 0.6) ** 2);
  return mix(VAN_AT, VAN_TO, s);
};

// --- labels --------------------------------------------------------------------------------------------------------

const CHIP = 56;
const PAD = 16;
const GAP = 14;
type Pill = {w: number; h: number; word: TypeSpec; textW: number; timeW: number};
const pillOf = (s: Step): Pill => {
  let size = WORD.size;
  while (size > 32 && measureText(s.word, {...WORD, size}) > 190) size -= 1;
  const word = {...WORD, size};
  const timeW = s.time ? measureText(s.time, TIME) : 0;
  const textW = Math.max(measureText(s.word, word), timeW);
  return {w: PAD + CHIP + GAP + textW + PAD + 8, h: s.time ? 98 : 80, word, textW, timeW};
};
/** Where each label sits: above its building, kept inside the safe box, its tail on the building. */
const pillAt = (k: number, top: number, pill: Pill, iso: Iso): {x: number; y: number; tail: number} => {
  const [x, z] = at(...SPOTS[k]);
  const [px, py] = seen([x, top, z], iso);
  const cx = clamp(px, SAFE.x0 - 30 + pill.w / 2, SAFE.x1 + 22 - pill.w / 2);
  return {x: cx, y: py - 34 - pill.h / 2, tail: clamp(px - cx, -pill.w / 2 + 34, pill.w / 2 - 34)};
};

const titleOf = (s: Slots) => {
  const words = (s.title ?? '').split(/\s+/).filter(Boolean);
  if (!words.length) return null;
  const one = fitLines(words, TITLE, SAFE.x1 - SAFE.x0, 1, 68); // one line if it'll go
  const fit = one.fits ? one : fitLines(words, TITLE, SAFE.x1 - SAFE.x0, 2, 56);
  return {...fit, words, lh: fit.size * 1.08};
};

const blocksFor = (k: number, s: Step) => (BUILDINGS[s.building ?? ''] ?? [BUILDINGS.shop, BUILDINGS.depot, BUILDINGS.house][k])();

export const planIsometric = async (props: ShotProps): Promise<Plan> => {
  await loadFamilies(['Inter Tight']);
  const s = slotsOf(props);
  const t = timesOf(props);
  const steps = stepsOf(s);
  const problems = [...t.problems];
  if ((s.steps ?? []).length !== 3) problems.push(`it needs exactly three steps (got ${(s.steps ?? []).length})`);
  steps.forEach((x) => {
    if (x.building && !BUILDINGS[x.building]) problems.push(`there's no building "${x.building}" (it can build ${Object.keys(BUILDINGS).join(', ')})`);
  });
  if (s.vehicle && !VEHICLES[s.vehicle]) problems.push(`there's no vehicle "${s.vehicle}" (${Object.keys(VEHICLES).join(', ')})`);
  if (s.cargo && !CARGO[s.cargo]) problems.push(`there's no cargo "${s.cargo}" (${Object.keys(CARGO).join(', ')})`);
  const cap = planCaptions(props.captions, CAPTION_Y);
  const texts: TextBox[] = [...cap.boxes];
  const title = titleOf(s);
  let titleEnd: number = SAFE.y0;
  if (title) {
    if (!title.fits) problems.push(`the title "${s.title}" is too long`);
    title.lines.forEach((idx, n) => {
      const y = TITLE_TOP + n * title.lh;
      titleEnd = y + title.lh;
      texts.push({id: `title ${n + 1}`, text: idx.map((i) => title.words[i]).join(' '), box: [Math.round(540 - title.widths[n] / 2), Math.round(y), Math.round(540 + title.widths[n] / 2), Math.round(y + title.lh)], from: 0, to: props.frames, size: title.size});
    });
  }
  const iso = camOf(t.restAt)(t.restAt);
  steps.forEach((x, k) => {
    const pill = pillOf(x);
    const p = pillAt(k, sizeOf(blocksFor(k, x))[1], pill, iso);
    const x0 = p.x - pill.w / 2 + PAD + CHIP + GAP;
    if (pill.textW > 230) problems.push(`the label "${x.word}${x.time ? ` / ${x.time}` : ''}" is too long`);
    if (p.y - pill.h / 2 < titleEnd + 6) problems.push(`the label "${x.word}" runs into the title`);
    texts.push({id: `step ${k + 1}`, text: [x.word, x.time].filter(Boolean).join(' / '), box: [Math.round(x0), Math.round(p.y - pill.h / 2 + 8), Math.round(x0 + pill.textW), Math.round(p.y + pill.h / 2 - 8)], from: t.rises[k] + 6, to: props.frames, size: x.time ? TIME.size : pill.word.size});
  });
  return {
    look: 'isometric-flow', frames: props.frames, beats: {...props.beats, one: t.rises[0], two: t.rises[1], three: t.rises[2], 'sets off': t.go, arrive: t.arrive},
    restAt: t.restAt, texts, captions: cap.layouts, palette: PALETTE,
    anchors: steps.map((_, k) => {
      const [x, z] = at(...SPOTS[k]);
      const [px, py] = seen([x, 1, z], iso);
      return {id: `building ${k + 1}`, frame: t.restAt, x: Math.round(px), y: Math.round(py)};
    }),
    problems: [...problems, ...cap.problems, ...textProblems(texts)],
  };
};

export const isometricMetadata: CalculateMetadataFunction<ShotProps> = async ({props}) => ({
  durationInFrames: props.frames, props: {...props, plan: await planIsometric(props)},
});

// --- the scene -----------------------------------------------------------------------------------------------------

const GROUND = [new Plane(new Vector3(0, 1, 0), 0)];
const tonesOf = (main: string) => ({main, deep: darker(main, 0.82), white: '#FFFFFF', trim: '#DDE3EC', slate: C.slate, glass: '#52617A', cargo: C.coral, cargoDeep: darker(C.coral, 0.8)});

/** Out of the ground: fast up, a small hop past its height, a crisp landing with a tiny squash. */
const rise = (f: number, t0: number): {y: number; squash: number} => {
  if (f < t0) return {y: -1, squash: 1};
  const s = springAt(f, t0, FPS, 'pop');
  const t = f - t0 - 11; // the landing
  const squash = t > 0 ? 1 - 0.07 * Math.exp(-t / 3) * Math.cos(t * 0.9) : 1;
  return {y: s - 1, squash: t > 0 && t < 1 ? 1 : squash};
};

const Building: React.FC<{k: number; step: Step; frame: number; at0: number}> = ({k, step, frame, at0}) => {
  const blocks = useMemo(() => blocksFor(k, step), [k, step]);
  const tones = useMemo(() => tonesOf(STEP_TONES[k]), [k]);
  const top = useMemo(() => sizeOf(blocks)[1], [blocks]);
  if (frame < at0) return null;
  const [x, z] = at(...SPOTS[k]);
  const r = rise(frame, at0);
  const y = r.y < 0 ? r.y * (top + 0.1) : r.y * top * 0.85;
  return (
    <>
      <Contact size={[2.7, 2.4]} at={[x, 0, z]} strength={0.4 * clamp(1 + r.y)} />
      <group position={[x, y, z]} scale={[1 + (1 - r.squash) * 0.5, r.squash, 1 + (1 - r.squash) * 0.5]}>
        <Blocks blocks={blocks} tones={tones} clip={GROUND} />
      </group>
    </>
  );
};

const SLAB: Block[] = [{shape: 'slab', size: [HALF * 2, 1.05, HALF * 2], at: [0, -1.05, 0], tone: 'slab', r: 1.35}];
const BELT = (() => {
  // out of the middle building's big door (+z), down its ramp to just short of the van
  const [x, z] = at(...SPOTS[1]);
  return {x, z0: z + 1.35, z1: z + 3.05, y: 0.78};
})();

/** The buildings that load by belt; from the others the cargo hops out of the door. */
const BELTED = ['depot', 'factory', 'port', 'farm', 'power'];

const Conveyor: React.FC<{frame: number; from: number}> = ({frame, from}) => {
  const out = easeOutCubic(clamp((frame - from) / 8));
  const len = BELT.z1 - BELT.z0;
  const blocks = useMemo<Block[]>(() => [
    {shape: 'box', size: [0.62, 0.12, len], at: [0, BELT.y - 0.12, 0], tone: 'slate', r: 0.04},
    {shape: 'box', size: [0.1, 0.1, len], at: [0.33, BELT.y - 0.06, 0], tone: 'trim', r: 0.02}, {shape: 'box', size: [0.1, 0.1, len], at: [-0.33, BELT.y - 0.06, 0], tone: 'trim', r: 0.02},
    ...[0.1, 0.42].flatMap((q): Block[] => [-0.24, 0.24].map((x) => ({shape: 'box', size: [0.08, BELT.y - 0.1, 0.08], at: [x, 0, q * len], tone: 'slate', r: 0.01}))),
  ], [len]);
  const tones = useMemo(() => tonesOf(C.blue), []);
  if (frame < from) return null;
  return <group position={[BELT.x, 0, (BELT.z0 + BELT.z1) / 2 - (1 - out) * len]}><Blocks blocks={blocks} tones={tones} /></group>;
};

/** One piece of cargo: out along the belt, then a hop into the vehicle. */
const Load: React.FC<{frame: number; lands: number; blocks: Block[]; belt: boolean}> = ({frame, lands, blocks, belt}) => {
  const tones = useMemo(() => tonesOf(C.blue), []);
  const HOP = belt ? 8 : 12;
  const t = frame - lands;
  if (t >= 0 || t < -TRAVEL) return null;
  const van = along(VAN_AT).p;
  const s = clamp((t + TRAVEL) / (TRAVEL - HOP));
  const h = clamp((t + HOP) / HOP);
  const [z0, z1, y] = belt ? [BELT.z0 - 0.5, BELT.z1 - 0.2, BELT.y] : [BELT.z0 - 0.5, BELT.z0 + 0.25, 0.05];
  const p: V3 = h <= 0 ? [BELT.x, y, mix(z0, z1, easeInOutSine(s))] : [mix(BELT.x, van.x, h), mix(y, 0.62, h) + (belt ? 0.63 : 1.3) * 4 * h * (1 - h), mix(z1, van.z, h)];
  const size = h > 0.75 ? mix(1, 0.6, (h - 0.75) / 0.25) : 1;
  return <group position={p} scale={size}><Blocks blocks={blocks} tones={tones} /></group>;
};

const Vehicle: React.FC<{frame: number; kind: string; t: ReturnType<typeof timesOf>; tones: Record<string, string>}> = ({frame: f, kind, t, tones}) => {
  const blocks = useMemo(() => (VEHICLES[kind] ?? VEHICLES.van)(), [kind]);
  const s = driveAt(f, t.go, t.arrive);
  const {p, yaw} = along(s);
  const a = driveAt(f + 1.5, t.go, t.arrive) - 2 * s + driveAt(f - 1.5, t.go, t.arrive); // its push, for the springs
  let dip = 0;
  t.loads.forEach((l) => {
    const q = f - l;
    if (q >= 0) dip += 0.13 * Math.exp(-q / 4.5) * Math.cos(q * 0.75);
  });
  const after = f - t.arrive;
  const nose = clamp(a * 0.9, -0.06, 0.05) + (after >= 0 ? -0.05 * Math.exp(-after / 4) * Math.cos(after * 0.85) : 0);
  return (
    <group position={[p.x, 0.02, p.z]} rotation={[0, yaw, 0]}>
      <group rotation={[0, 0, nose]} position={[0, -dip * 0.5, 0]} scale={[1, 1 - dip * 0.6, 1]}>
        <Blocks blocks={blocks} tones={tones} />
      </group>
    </group>
  );
};

const flat = (shape: Shape, y: number) => {
  const g = new ShapeGeometry(shape, 24);
  g.rotateX(-Math.PI / 2);
  g.translate(0, y, 0);
  return g;
};
const pond = () => {
  const s = new Shape();
  const [x, z] = at(...POND);
  for (let i = 0; i <= 64; i++) {
    const a = (i / 64) * Math.PI * 2;
    const r = 1 + 0.12 * Math.sin(2 * a + 0.6) + 0.07 * Math.sin(3 * a + 2);
    const [px, pz] = at(Math.cos(a) * 1.35 * r, Math.sin(a) * 0.78 * r);
    if (i) s.lineTo(x + px, -(z + pz));
    else s.moveTo(x + px, -(z + pz));
  }
  return flat(s, 0.012);
};

const Diorama: React.FC<{props: ShotProps; frame: number; iso: Iso}> = ({props, frame: f, iso}) => {
  const s = slotsOf(props);
  const t = useMemo(() => timesOf(props), [props]);
  const steps = useMemo(() => stepsOf(s), [s]);
  const green = useMemo(() => greenery(seedOf(`iso|${props.id}`)), [props.id]);
  const plants = useMemo<Block[]>(() => [
    ...green.trees.flatMap((p): Block[] => [{shape: 'cyl', size: [0.07, p.h + 0.2, 0.06], at: [p.x, 0, p.z], tone: 'slate', r: 10}, {shape: 'ball', size: [p.r, 1.14, 0], at: [p.x, p.h, p.z], tone: 'leaf'}]),
    ...green.bushes.map((p): Block => ({shape: 'ball', size: [p.r, 0.9, 0], at: [p.x, -0.04, p.z], tone: 'leaf'})),
  ], [green]);
  const road = useMemo(() => strip(0, CURVE.total, ROAD_W, 0.02), []);
  const dashes = useMemo(() => {
    const out: {g: BufferGeometry; s: number}[] = [];
    for (let q = 0.5; q + 0.42 < CURVE.total - 0.3; q += 0.86) out.push({g: strip(q, q + 0.42, 0.11, 0.03, false), s: q});
    return out;
  }, []);
  const water = useMemo(pond, []);
  const cargo = useMemo(() => (CARGO[s.cargo ?? 'box'] ?? CARGO.box)(), [s.cargo]);
  const belt = BELTED.includes(steps[1]?.building ?? 'depot');
  const line = ((f - (t.rises[0] + 8)) / 36) * CURVE.total; // the centre line draws from the first step to the last
  const world = useMemo(() => ({slab: C.slab, leaf: '#35B08C', slate: C.slate}), []);
  const vehicle = useMemo(() => ({white: '#FFFFFF', stripe: C.blue, slate: C.slate, trim: '#DDE3EC'}), []);
  return (
    <>
      <IsoCamera iso={iso} />
      <hemisphereLight args={['#E3ECFF', '#B9C6E0', 1.95]} />
      <directionalLight
        position={[-9, 17, 13]} color="#FFF8EE" intensity={1.95} castShadow shadow-mapSize={[4096, 4096]} shadow-radius={6} shadow-blurSamples={16} shadow-bias={-0.0005}
        shadow-camera-left={-13} shadow-camera-right={13} shadow-camera-top={13} shadow-camera-bottom={-13} shadow-camera-near={2} shadow-camera-far={50}
      />
      <Blocks blocks={SLAB} tones={world} />
      <Blocks blocks={plants} tones={world} />
      <mesh geometry={road} receiveShadow><meshStandardMaterial color={C.road} roughness={1} /></mesh>
      <mesh geometry={water} receiveShadow><meshStandardMaterial color="#A9C0FB" roughness={1} /></mesh>
      {dashes.filter((d) => d.s < line).map((d) => <mesh key={d.s} geometry={d.g} receiveShadow><meshStandardMaterial color="#FFFFFF" roughness={1} /></mesh>)}
      {steps.map((x, k) => <Building key={k} k={k} step={x} frame={f} at0={t.rises[k]} />)}
      {t.loads.length > 0 && belt && <Conveyor frame={f} from={t.rises[1] + 9} />}
      {t.loads.map((l) => <Load key={l} frame={f} lands={l} blocks={cargo} belt={belt} />)}
      <Vehicle frame={f} kind={s.vehicle ?? 'van'} t={t} tones={vehicle} />
    </>
  );
};

const Label: React.FC<{k: number; step: Step; frame: number; at0: number; iso: Iso; done: number; ends: 'tick' | 'cross'}> = ({k, step, frame: f, at0, iso, done, ends}) => {
  const pill = useMemo(() => pillOf(step), [step]);
  const top = useMemo(() => sizeOf(blocksFor(k, step))[1], [k, step]);
  if (f < at0) return null;
  const p = pillAt(k, top, pill, iso);
  const s = springAt(f, at0, FPS, 'pop');
  const turned = f >= done;
  const chip = turned ? 0.55 + 0.45 * springAt(f, done, FPS, 'pop') : 1;
  const lh = pill.word.size * 1.1;
  return (
    <div
      style={{
        position: 'absolute', left: p.x - pill.w / 2, top: p.y - pill.h / 2, width: pill.w, height: pill.h, borderRadius: pill.h / 2, backgroundColor: C.white,
        boxShadow: '0 14px 30px rgba(43,52,69,0.16), 0 3px 8px rgba(43,52,69,0.08)', transform: `scale(${s})`, transformOrigin: `${pill.w / 2 + p.tail}px ${pill.h + 22}px`,
      }}
    >
      <div style={{position: 'absolute', left: pill.w / 2 + p.tail - 13, top: pill.h - 15, width: 26, height: 26, backgroundColor: C.white, transform: 'rotate(45deg)', borderRadius: 5}} />
      <div
        style={{
          position: 'absolute', left: PAD, top: (pill.h - CHIP) / 2, width: CHIP, height: CHIP, borderRadius: CHIP / 2, backgroundColor: turned ? (ends === 'cross' ? C.coral : C.tick) : C.blue,
          transform: `scale(${chip})`, color: C.white, fontFamily: '"Inter Tight"', fontWeight: 800, fontSize: 32, lineHeight: `${CHIP}px`, textAlign: 'center',
        }}
      >
        {turned ? (
          <svg width={CHIP} height={CHIP} viewBox="0 0 56 56" fill="none" stroke={C.white} strokeWidth={6} strokeLinecap="round" strokeLinejoin="round">
            <path d={ends === 'cross' ? 'M19 19L37 37M37 19L19 37' : 'M16 29L25 38L41 20'} />
          </svg>
        ) : k + 1}
      </div>
      <div style={{position: 'absolute', left: PAD + CHIP + GAP, top: step.time ? 10 : (pill.h - lh) / 2, whiteSpace: 'pre', color: C.slate, fontFamily: '"Inter Tight"', fontWeight: 700, fontSize: pill.word.size, lineHeight: `${lh}px`, letterSpacing: `${WORD.tracking}em`}}>
        {step.word}
      </div>
      {step.time && (
        <div style={{position: 'absolute', left: PAD + CHIP + GAP, top: 54, whiteSpace: 'pre', color: C.grey, fontFamily: '"Inter Tight"', fontWeight: 500, fontSize: TIME.size, lineHeight: '34px'}}>{step.time}</div>
      )}
    </div>
  );
};

export const IsometricFlow: React.FC<ShotProps> = (props) => {
  const ready = useFonts(['Inter Tight']);
  const frame = useCurrentFrame();
  const t = useMemo(() => timesOf(props), [props, ready]);
  const s = slotsOf(props);
  const f = Math.min(frame, t.restAt);
  const cam = useMemo(() => camOf(t.restAt), [t.restAt]);
  if (!ready || !props.plan) return <AbsoluteFill style={{backgroundColor: C.sky0}} />;
  const iso = cam(f);
  const title = titleOf(s);
  const h = HALF - 0.4;
  const under = [[-h, -h], [h, -h], [h, h], [-h, h]].map(([x, z]) => seen([x, -1.9, z], iso).map((v) => v.toFixed(1)).join(',')).join(' ');
  return (
    <AbsoluteFill style={{background: `linear-gradient(180deg, ${C.sky0} 0%, ${C.sky1} 100%)`}}>
      <AbsoluteFill style={{backgroundImage: `url(${grainUrl(0.035)})`}} />
      <svg width={W} height={H} style={{position: 'absolute', filter: 'blur(34px)'}}><polygon points={under} fill="#8E9BB5" fillOpacity={0.55} /></svg>
      <AbsoluteFill>
        <ThreeCanvas
          width={W} height={H} dpr={1} flat orthographic shadows="variance" gl={{antialias: true, alpha: true} as never}
          onCreated={({gl}) => { gl.localClippingEnabled = true; gl.setClearColor(0x000000, 0); }}
        >
          <Diorama props={props} frame={f} iso={iso} />
        </ThreeCanvas>
      </AbsoluteFill>
      {title && title.lines.map((idx, n) => (
        <div
          key={n}
          style={{
            position: 'absolute', left: 0, width: W, top: TITLE_TOP + n * title.lh, height: title.lh, lineHeight: `${title.lh}px`, textAlign: 'center', whiteSpace: 'pre', color: C.slate,
            fontFamily: '"Inter Tight"', fontWeight: TITLE.weight, fontSize: title.size, letterSpacing: `${TITLE.tracking}em`,
          }}
        >
          {idx.map((i) => title.words[i]).join(' ')}
        </div>
      ))}
      {stepsOf(s).map((x, k) => <Label key={k} k={k} step={x} frame={f} at0={t.rises[k] + 6} iso={iso} done={k === 2 ? t.arrive + 3 : Infinity} ends={s.ends ?? 'tick'} />)}
      <Captions layouts={props.plan.captions} ink="dark" accent={C.blue} />
    </AbsoluteFill>
  );
};

export const ISOMETRIC_DEFAULT: ShotProps = {
  id: 'isometric-default', frames: 150, beats: {one: 6, arrive: 108}, captions: [], last: false,
  slots: {
    title: 'How dinner reaches a city',
    steps: [{word: 'Grow', time: '4 months', building: 'farm'}, {word: 'Pack', time: '1 day', building: 'depot'}, {word: 'Sell', time: '3 days', building: 'shop'}],
    vehicle: 'van', cargo: 'box',
  },
};
