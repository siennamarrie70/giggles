// Look 4, Glow World: a flat, glowing illustrated world that makes an invisible idea feel like a place. A magenta
// crystal floats over a pedestal on a violet grid island in deep violet space; energy pulses run in along the cables
// and the camera pushes in through separate layers (near rocks and plants slide faster than far stars). A seam of light
// zips down the crystal, it shudders, squashes and springs apart into two halves: one swings round to show its cut
// face, the other keeps a sliver of its inside showing. The core ignites (orange to yellow to white), circuit traces
// draw out, orbit lines draw on and two dots pop onto them; then one label pill pops in, the pedestal ring flips from
// teal to warm and power runs back out along the cables. No outlines, flat tones, soft glows, nothing fades.
//
// Slots: label (the one pill, e.g. "AI core"), outline (what floats there instead of the crystal: a thing's silhouette
// from tools/make/objects.py; it cracks in two the same way, its cut face rounded like the thing itself).
// Beats: `crack` (the seam zips down, on its word), `label` (the pill pops in; default 35 frames after the crack).
import React, {useMemo} from 'react';
import {AbsoluteFill, CalculateMetadataFunction, useCurrentFrame} from 'remotion';
import {Captions, planCaptions} from '../../kit/captions';
import {clamp, easeInOutCubic, easeOutCubic} from '../../kit/ease';
import {loadFamilies, useFonts} from '../../kit/fonts';
import {textProblems} from '../../kit/layout';
import {measureText} from '../../kit/measure';
import {through} from '../../kit/path';
import {seeded, seedOf} from '../../kit/random';
import {FPS, H, HOLD_AT_END, HOLD_BEFORE_CUT, SAFE, W} from '../../kit/safe';
import {Plan, ShotProps, TextBox} from '../../kit/shot';
import {springAt} from '../../kit/spring';

const C = {
  spaceTop: '#140C40',
  spaceLow: '#2A1E78',
  hill: '#21166C',
  grid: '#3C30A0',
  gridLine: '#2A1D8D',
  rock: '#5B4BC4',
  rockLit: '#7A6AE0',
  near: '#120A35',
  nearLit: '#24185F',
  pedestal: '#2E2290',
  pedestalTop: '#4636B8',
  pedestalIn: '#22176F',
  cable: '#1C1260',
  lit: '#FF5FB2',
  mid: '#E2369A',
  shadow: '#6F1A7E',
  streak: '#FFB3DA',
  orange: '#F36A23',
  yellow: '#FACB22',
  white: '#FFFFFF',
  teal: '#3BE3C6',
  pill: '#1B1150',
};
const PALETTE = Object.values(C);
const FAMILY = 'Nunito';
const PILL_FONT = {family: FAMILY, weight: 800, size: 46};
const CAPTION_Y = 1360;
const FOCUS: [number, number] = [540, 880]; // what the camera pushes in on
const CRYSTAL: [number, number] = [540, 800]; // the crystal's middle
const S = 245; // px per crystal unit
const PILL_Y = 418;
const PILL_X = 440; // over the opened half
const PEDESTAL: [number, number] = [540, 1190];

type P = [number, number];
// 100 wide, y up, the ground at 0; body: its whole silhouette when it's drawn in separate pieces (a brain's two halves)
type Outline = {name: string; h: number; shapes: P[][]; holes: P[][]; body?: P[][]};
type Slots = {label?: string; object?: string; outline?: Outline};
const slotsOf = (p: ShotProps): Slots => p.slots as Slots;
const restOf = (p: ShotProps): number => p.frames - (p.last ? HOLD_AT_END : HOLD_BEFORE_CUT);

const timesOf = (props: ShotProps) => {
  const problems: string[] = [];
  const restAt = restOf(props);
  const crack = typeof props.beats.crack === 'number' ? props.beats.crack : 30;
  if (typeof props.beats.crack !== 'number') problems.push('beat "crack" (the seam zips down) is missing');
  const open = crack + 11;
  const label = typeof props.beats.label === 'number' ? props.beats.label : open + 24;
  if (label < open + 10) problems.push('the label pops in before the crystal has opened');
  const flip = label + 12;
  if (flip + 22 > restAt) problems.push(`the power is still running out at the hold (frame ${restAt})`);
  return {crack, open, label, flip, restAt, problems};
};
type Times = ReturnType<typeof timesOf>;

const pillOf = (text: string) => {
  const tw = measureText(text, PILL_FONT);
  const dot = 18;
  const w = 30 + dot + 16 + tw + 34;
  const h = PILL_FONT.size * 1.25 + 26;
  const x = clamp(PILL_X, SAFE.x0 + w / 2, SAFE.x1 - w / 2);
  return {w, h, tw, dot, x};
};

export const planGlowWorld = async (props: ShotProps): Promise<Plan> => {
  await loadFamilies([FAMILY]);
  const t = timesOf(props);
  const label = slotsOf(props).label ?? '';
  const problems = [...t.problems];
  if (!label) problems.push('the label is empty');
  const s = slotsOf(props);
  if (s.object && s.object !== 'crystal' && !s.outline) problems.push(`"${s.object}" came without its outline`);
  const p = pillOf(label);
  if (p.w > SAFE.x1 - SAFE.x0) problems.push(`the label "${label}" is too long for one pill`);
  const cap = planCaptions(props.captions, CAPTION_Y);
  const texts: TextBox[] = [
    ...cap.boxes,
    {id: 'label', text: label, box: [p.x - p.w / 2, PILL_Y - p.h / 2, p.x + p.w / 2, PILL_Y + p.h / 2].map(Math.round) as TextBox['box'], from: t.label, to: props.frames, size: PILL_FONT.size},
  ];
  return {
    look: 'glow-world',
    frames: props.frames,
    beats: {...props.beats, crack: t.crack, opens: t.open, label: t.label, 'ring flips': t.flip},
    restAt: t.restAt,
    texts,
    captions: cap.layouts,
    palette: PALETTE,
    anchors: [{id: s.outline?.name ?? 'crystal', frame: t.restAt, x: CRYSTAL[0], y: CRYSTAL[1]}, {id: 'pedestal', frame: t.restAt, x: PEDESTAL[0], y: PEDESTAL[1]}],
    problems: [...problems, ...cap.problems, ...textProblems(texts)],
  };
};

export const glowWorldMetadata: CalculateMetadataFunction<ShotProps> = async ({props}) => {
  const plan = await planGlowWorld(props);
  return {durationInFrames: props.frames, props: {...props, plan}};
};

// --- drawing helpers -----------------------------------------------------------------------------------------------

const poly = (pts: P[]) => `M${pts.map(([x, y]) => `${+x.toFixed(4)},${+y.toFixed(4)}`).join('L')}Z`;

/** A closed smooth blob through points (rounded rocks, hills, leaves): Catmull-Rom turned into Béziers. */
const blob = (pts: P[]) => {
  const n = pts.length;
  let d = `M${pts[0][0].toFixed(1)},${pts[0][1].toFixed(1)}`;
  for (let i = 0; i < n; i++) {
    const p0 = pts[(i - 1 + n) % n];
    const p1 = pts[i];
    const p2 = pts[(i + 1) % n];
    const p3 = pts[(i + 2) % n];
    const c1: P = [p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6];
    const c2: P = [p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6];
    d += `C${c1[0].toFixed(1)},${c1[1].toFixed(1)} ${c2[0].toFixed(1)},${c2[1].toFixed(1)} ${p2[0].toFixed(1)},${p2[1].toFixed(1)}`;
  }
  return d + 'Z';
};

/** A rounded leaf from its base, leaning `a` radians from upright. */
const leaf = ([x, y]: P, a: number, len: number) => {
  const tip: P = [x + Math.sin(a) * len, y - Math.cos(a) * len];
  const nx = Math.cos(a) * len * 0.34;
  const ny = Math.sin(a) * len * 0.34;
  const mid: P = [(x + tip[0]) / 2, (y + tip[1]) / 2];
  return `M${x},${y}Q${mid[0] - nx},${mid[1] - ny} ${tip[0]},${tip[1]}Q${mid[0] + nx},${mid[1] + ny} ${x},${y}Z`;
};

const rockAt = (cx: number, cy: number, r: number, seed: number): P[] => {
  const rnd = seeded(seed);
  return Array.from({length: 7}, (_, i) => {
    const a = (i / 7) * Math.PI * 2 + rnd() * 0.3;
    const rr = r * (0.78 + rnd() * 0.32);
    return [cx + Math.cos(a) * rr * 1.15, cy + Math.sin(a) * rr * 0.92] as P;
  });
};

/** A soft glow: a disc fading out (the look's glows come from the objects, no flares). */
const Glow: React.FC<{x: number; y: number; r: number; color: string; a: number; sy?: number}> = ({x, y, r, color, a, sy = 1}) => {
  const id = `g${color.slice(1)}${Math.round(a * 100)}`;
  return (
    <>
      <defs>
        <radialGradient id={id}>
          <stop offset="0%" stopColor={color} stopOpacity={a} />
          <stop offset="40%" stopColor={color} stopOpacity={a * 0.45} />
          <stop offset="100%" stopColor={color} stopOpacity={0} />
        </radialGradient>
      </defs>
      <ellipse cx={x} cy={y} rx={r} ry={r * sy} fill={`url(#${id})`} />
    </>
  );
};

// --- the crystal ---------------------------------------------------------------------------------------------------
// A hexagonal bipyramid with a girdle, in crystal units: x right, y down, z into the screen. Its front ridge (the seam:
// A, F, G, D seen from the front) sits at x = SX. It splits along the plane x = SX; each half turns about the front
// ridge and is drawn flat (an orthographic view), only its faces turned to the camera (a half is convex, so those
// never overlap). The left half turns its cut face to the camera (its outside becomes a thin rim on its left); the
// right half turns a little the other way and keeps a sliver of its cut face showing.
type V = [number, number, number];
const SX = 0.1;
const ZS = 0.39; // depth of the side corners
const ZM = 0.78; // depth of the two points (the middle)
const ZK = 1.56; // depth of the back ridge: the cut face's full width
const VA: V = [SX, -1.0, ZM];
const VD: V = [SX, 1.08, ZM];
const VF: V = [SX, -0.4, 0];
const VG: V = [SX, 0.14, 0];
const VB: V = [-0.74, -0.4, ZS];
const VL: V = [-0.74, 0.14, ZS];
const VE: V = [0.72, -0.42, ZS];
const VR: V = [0.74, 0.12, ZS];
const KT: V = [SX, -0.4, ZK];
const KB: V = [SX, 0.14, ZK];
type Face = {pts: V[]; c: string};
const HALF: {faces: Face[]; cut: V[]; all: V[]}[] = [
  {
    faces: [{pts: [VA, VB, VF], c: C.lit}, {pts: [VB, VL, VG, VF], c: C.lit}, {pts: [VL, VD, VG], c: C.mid}],
    cut: [VA, KT, KB, VD, VG, VF],
    all: [VA, VB, VL, VD, VF, VG, KT, KB],
  },
  {
    faces: [{pts: [VA, VF, VE], c: C.mid}, {pts: [VF, VG, VR, VE], c: C.mid}, {pts: [VG, VD, VR], c: C.shadow}],
    cut: [VA, VF, VG, VD, KB, KT],
    all: [VA, VE, VR, VD, VF, VG, KT, KB],
  },
];
// the seam, a little hand-drawn, down the front ridge
const SEAM: P[] = [[SX, -1.0], [0.07, -0.72], [SX, -0.4], [0.13, -0.12], [SX, 0.14], [0.07, 0.62], [SX, 1.08]];
// highlight streaks, drawn on a face (given in the front view)
const STREAKS: {side: -1 | 1; face: number; a: P; b: P}[] = [
  {side: -1, face: 0, a: [-0.5, -0.5], b: [-0.22, -0.72]},
  {side: -1, face: 1, a: [-0.64, -0.3], b: [-0.65, 0.0]},
  {side: 1, face: 0, a: [0.34, -0.7], b: [0.5, -0.56]},
];

const turnV = ([x, y, z]: V, a: number): V => {
  const c = Math.cos(a);
  const s = Math.sin(a);
  const xr = x - SX;
  return [SX + xr * c + z * s, y, -xr * s + z * c];
};
const mean3 = (pts: V[]): V => pts.reduce<V>((m, p) => [m[0] + p[0] / pts.length, m[1] + p[1] / pts.length, m[2] + p[2] / pts.length], [0, 0, 0]);
const centroid = (pts: P[]): P => [pts.reduce((a, p) => a + p[0], 0) / pts.length, pts.reduce((a, p) => a + p[1], 0) / pts.length];
/** True when the face (already turned) looks at the camera: its outward normal (away from the half's middle) points to -z. */
const facing = (pts: V[], middle: V): boolean => {
  let nx = 0;
  let ny = 0;
  let nz = 0;
  pts.forEach((p, i) => {
    const q = pts[(i + 1) % pts.length];
    nx += (p[1] - q[1]) * (p[2] + q[2]);
    ny += (p[2] - q[2]) * (p[0] + q[0]);
    nz += (p[0] - q[0]) * (p[1] + q[1]);
  });
  const m = mean3(pts);
  const out = nx * (m[0] - middle[0]) + ny * (m[1] - middle[1]) + nz * (m[2] - middle[2]);
  return (out >= 0 ? nz : -nz) < -1e-4;
};
/** A point of the front view lifted onto a face's plane (its depth there). */
const depthOn = (face: V[], x: number, y: number): number => {
  const [p, q, r] = face;
  const u = [q[0] - p[0], q[1] - p[1], q[2] - p[2]];
  const v = [r[0] - p[0], r[1] - p[1], r[2] - p[2]];
  const n = [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]];
  return p[2] - (n[0] * (x - p[0]) + n[1] * (y - p[1])) / n[2];
};

/** One half turned by `turn` (radians, about the front ridge), seen from the front. */
const halfView = (side: -1 | 1, turn: number) => {
  const h = HALF[side === -1 ? 0 : 1];
  const a = side === -1 ? turn : -turn;
  const flat = (p: V): P => {
    const q = turnV(p, a);
    return [q[0], q[1]];
  };
  const middle = mean3(h.all.map((p) => turnV(p, a)));
  const sees = (pts: V[]) => facing(pts.map((p) => turnV(p, a)), middle);
  const faces = h.faces.filter((fc) => sees(fc.pts)).map((fc) => ({pts: fc.pts.map(flat), c: fc.c}));
  const cut = sees(h.cut) ? h.cut.map(flat) : null;
  const w = cut ? Math.max(...cut.map((p) => p[0])) - Math.min(...cut.map((p) => p[0])) : 0;
  const streaks = STREAKS.filter((s) => s.side === side && sees(h.faces[s.face].pts)).map((s) =>
    [s.a, s.b].map(([x, y]) => flat([x, y, depthOn(h.faces[s.face].pts, x, y)])),
  );
  return {faces, cut, w, streaks};
};

/** Where each half ends up once open (`open` 0..1+, overshooting): the left one turns its cut face to the camera and
 * swings left, the right one keeps a sliver showing and leans away to the right. */
const poseOf = (side: -1 | 1, open: number) =>
  side === -1
    ? {turn: 0.95 * open, dx: -1.08 * open, dy: -0.1 * open, rot: -8 * open, pivot: [0.5, 0.05] as P}
    : {turn: 0.22 * open, dx: 0.62 * open, dy: 0.16 * open, rot: 20 * open, pivot: [0.42, 0.1] as P};
const poseTransform = (p: ReturnType<typeof poseOf>) => `translate(${p.dx} ${p.dy}) rotate(${p.rot} ${p.pivot[0]} ${p.pivot[1]})`;
/** The middle of the left half's cut face (the core), in that half's own frame. */
const coreOf = (turn: number): P => {
  const cut = halfView(-1, turn).cut;
  return cut ? centroid(cut) : [SX, 0];
};

const seamX = (seam: P[], y: number) => {
  for (let i = 0; i + 1 < seam.length; i++) {
    const [x0, y0] = seam[i];
    const [x1, y1] = seam[i + 1];
    if (y >= y0 && y <= y1) return x0 + ((x1 - x0) * (y - y0)) / (y1 - y0 || 1);
  }
  return seam[0][0];
};

// --- any other thing ------------------------------------------------------------------------------------------------
// Its silhouette, as big as the crystal, splits along a jagged seam where it's tallest near its middle. A half turns like
// the crystal's: its front narrows toward the seam and the cut face (a rounded slab as tall as the thing is there) swings
// into view.
type Thing = {
  sx: number; // where the seam runs
  seam: P[];
  y0: number; // the cut's top and bottom
  y1: number;
  depth: number; // how thick it is there
  solid: string; // its silhouette
  ink: string; // ... without the shapes inside it
  clips: [string, string]; // left and right of the seam
  half: [number, number]; // how far it reaches on each side of the seam
};
const thingOf = (o: Outline): Thing => {
  const k = Math.min(1.62 / 100, 2.06 / Math.max(1, o.h));
  const to = (pts: P[]): P[] => pts.map(([x, y]) => [(x - 50) * k, -(y - o.h / 2) * k + 0.04]);
  const shapes = o.shapes.map(to);
  const holes = o.holes.map(to);
  const body = (o.body ?? o.shapes).map(to);
  // the tallest unbroken stretch at x
  const chord = (x: number): P => {
    const spans: P[] = [];
    body.forEach((s) => {
      const ys: number[] = [];
      s.forEach(([x0, y0], i) => {
        const [x1, y1] = s[(i + 1) % s.length];
        if (x0 <= x !== x1 <= x) ys.push(y0 + ((y1 - y0) * (x - x0)) / (x1 - x0));
      });
      ys.sort((a, b) => a - b);
      for (let i = 0; i + 1 < ys.length; i += 2) spans.push([ys[i], ys[i + 1]]);
    });
    return spans.sort((a, b) => b[1] - b[0] - (a[1] - a[0]))[0] ?? [-0.1, 0.1];
  };
  let sx = 0;
  let best = 0;
  for (let i = -10; i <= 10; i++) {
    const x = i * 0.02 + 0.003;
    const [a, b] = chord(x);
    const worth = (b - a) * (1 - Math.abs(x) * 0.5);
    if (worth > best + 1e-6) [best, sx] = [worth, x];
  }
  const [y0, y1] = chord(sx);
  const n = Math.max(3, Math.round((y1 - y0) / 0.26));
  const seam = Array.from({length: n + 1}, (_, i): P => [sx + (i === 0 || i === n ? 0 : i % 2 ? 0.032 : -0.03), y0 + ((y1 - y0) * i) / n]);
  const edge = [[seam[0][0], -9], ...seam, [seam[n][0], 9]] as P[];
  const xs = shapes.flat().map((p) => p[0]);
  const all = (list: P[][]) => list.map(poly).join('');
  return {
    sx, seam, y0, y1, depth: Math.min(1.0, Math.max(0.3, 0.62 * (y1 - y0))), solid: all(body), ink: all([...shapes, ...holes]),
    clips: [poly([[-9, -9], ...edge, [-9, 9]]), poly([[9, -9], ...edge, [9, 9]])],
    half: [Math.max(0.1, sx - Math.min(...xs)), Math.max(0.1, Math.max(...xs) - sx)],
  };
};
/** How much narrower its front looks with the half turned by `a`, and its cut face there. */
const thingView = (o: Thing, side: -1 | 1, a: number) => {
  const front = Math.max(0.12, Math.cos(a) - (o.depth * Math.sin(a)) / (2 * o.half[side === -1 ? 0 : 1]));
  const w = o.depth * Math.sin(a);
  const bend = (v: number) => Math.sign(v) * Math.abs(v) ** (2 / 2.6);
  const cut = Array.from({length: 40}, (_, i): P => {
    const q = (i / 40) * Math.PI * 2;
    return [o.sx - side * (w / 2 + (w / 2) * bend(Math.cos(q))), (o.y0 + o.y1) / 2 + ((o.y1 - o.y0) / 2) * bend(Math.sin(q))];
  });
  return {front, w, cut: w > 0.01 ? cut : null};
};
const thingPose = (side: -1 | 1, open: number) => ({...poseOf(side, open), turn: (side === -1 ? 0.72 : 0.24) * open});

const ThingHalf: React.FC<{o: Thing; side: -1 | 1; open: number; f: number; t: Times}> = ({o, side, open, f, t}) => {
  const pose = thingPose(side, open);
  const v = thingView(o, side, pose.turn);
  const id = side === -1 ? 'thingL' : 'thingR';
  return (
    <g transform={poseTransform(pose)}>
      <defs>
        <clipPath id={id}><path d={o.clips[side === -1 ? 0 : 1]} /></clipPath>
        <clipPath id="thingInk"><path d={o.ink} clipRule="evenodd" /></clipPath>
      </defs>
      <g transform={`matrix(${v.front} 0 0 1 ${o.sx * (1 - v.front)} 0)`}>
        <g clipPath={`url(#${id})`}>
          <path d={o.solid} fill={C.shadow} />
          <path d={o.ink} fill={C.mid} fillRule="evenodd" />
          <g clipPath="url(#thingInk)">
            <path d={o.ink} fill={C.lit} fillRule="evenodd" transform="translate(-0.075 -0.06)" />
            <path d={o.ink} fill="url(#dots)" fillRule="evenodd" />
          </g>
        </g>
      </g>
      {v.cut && (
        <>
          {/* its side, between the front and the middle of the cut */}
          <rect x={side === -1 ? o.sx - 0.03 : o.sx - v.w / 2} y={o.y0 + 0.02} width={v.w / 2 + 0.03} height={o.y1 - o.y0 - 0.04} rx={0.04} fill={C.lit} />
          <Inside cut={v.cut} w={v.w} f={f} t={t} full={side === -1} tall={(o.y1 - o.y0) / 2.08} />
        </>
      )}
    </g>
  );
};

const Inside: React.FC<{cut: P[]; w: number; f: number; t: Times; full: boolean; tall?: number}> = ({cut, w, f, t, full, tall = 1}) => {
  if (w < 0.02) return null;
  // the shell's thickness, then orange to yellow inside it
  const centre = centroid(cut);
  const inset = (pts: P[], k: number) => pts.map(([x, y]) => [centre[0] + (x - centre[0]) * k, centre[1] + (y - centre[1]) * (0.94 + 0.06 * k) * k] as P);
  if (!full) {
    return (
      <>
        <path d={poly(cut)} fill={C.mid} />
        <path d={poly(inset(cut, 0.8))} fill={C.yellow} />
      </>
    );
  }
  const ignite = Math.max(0, springAt(f, t.open + 4, FPS, 'pop'));
  const traces = easeOutCubic(clamp((f - t.open - 6) / 14));
  const orbits = easeOutCubic(clamp((f - t.open - 8) / 14));
  const sx = w / ZK; // the face's squeeze as it turns
  const core = centre;
  const tr = (u: number, v: number): P => [core[0] + u * sx, core[1] + v * tall];
  const wires: P[][] = [
    [tr(0, -0.12), tr(0, -0.42), tr(-0.2, -0.6)],
    [tr(0.1, -0.08), tr(0.32, -0.3), tr(0.32, -0.62)],
    [tr(-0.12, 0.02), tr(-0.36, 0.02), tr(-0.4, -0.3)],
    [tr(0.12, 0.06), tr(0.38, 0.22), tr(0.38, 0.5)],
    [tr(-0.06, 0.12), tr(-0.2, 0.46), tr(-0.1, 0.78)],
    [tr(0.04, 0.14), tr(0.14, 0.62)],
  ];
  const dotAt = (ang: number, rx: number, ry: number): P => [core[0] + Math.cos(ang) * rx * sx, core[1] + Math.sin(ang) * ry];
  const dotPop = (k: number) => Math.max(0, springAt(f, t.open + 14 + k * 3, FPS, 'pop'));
  const slide = (k: number) => through([{frame: t.open + 14 + k * 3, value: 0, slope: 0.06}, {frame: t.open + 40 + k * 3, value: 1, slope: 0}])(f);
  return (
    <>
      <path d={poly(cut)} fill={C.mid} />
      <path d={poly(inset(cut, 0.86))} fill={C.orange} />
      <path d={poly(inset(cut, 0.74))} fill={C.yellow} />
      <g transform={`translate(${core[0]} ${core[1]}) scale(${ignite}) translate(${-core[0]} ${-core[1]})`}>
        <Glow x={core[0]} y={core[1]} r={0.5} color={C.white} a={0.95} />
        <ellipse cx={core[0]} cy={core[1]} rx={0.13 * sx} ry={0.15 * tall} fill={C.white} />
      </g>
      {traces > 0 &&
        wires.map((wr, i) => {
          const len = wr.slice(1).reduce((a, p, j) => a + Math.hypot(p[0] - wr[j][0], p[1] - wr[j][1]), 0);
          const end = wr[wr.length - 1];
          return (
            <g key={i}>
              <path d={`M${wr.map((p) => p.join(',')).join('L')}`} fill="none" stroke={C.orange} strokeWidth={0.018} strokeLinecap="round" strokeLinejoin="round"
                strokeDasharray={`${len * traces} ${len}`} />
              {traces > 0.95 && <circle cx={end[0]} cy={end[1]} r={0.03} fill={C.orange} />}
            </g>
          );
        })}
      {orbits > 0 && (
        <>
          <path d={`M${dotAt(Math.PI * 0.05, 0.36, 0.22).join(',')}A${0.36 * sx},0.22 0 0 1 ${dotAt(Math.PI * 0.95, 0.36, 0.22).join(',')}`}
            fill="none" stroke={C.teal} strokeWidth={0.026} strokeLinecap="round" pathLength={1} strokeDasharray={`${orbits} 1`} />
          <path d={`M${dotAt(Math.PI * 0.15, 0.5, 0.34).join(',')}A${0.5 * sx},0.34 0 0 1 ${dotAt(Math.PI * 0.9, 0.5, 0.34).join(',')}`}
            fill="none" stroke={C.mid} strokeWidth={0.022} strokeLinecap="round" pathLength={1} strokeDasharray={`${orbits} 1`} />
          {[0, 1].map((k) => {
            const s = dotPop(k);
            if (s <= 0) return null;
            const [rx, ry, a0, a1, col] = k === 0 ? [0.36, 0.22, 0.12, 0.42, C.teal] : [0.5, 0.34, 0.82, 0.58, C.lit];
            const [x, y] = dotAt(Math.PI * (a0 + (a1 - a0) * slide(k)), rx as number, ry as number);
            return <ellipse key={k} cx={x} cy={y} rx={0.05 * sx * s} ry={0.05 * s} fill={col as string} />;
          })}
        </>
      )}
    </>
  );
};

const Half: React.FC<{side: -1 | 1; open: number; f: number; t: Times}> = ({side, open, f, t}) => {
  const pose = poseOf(side, open);
  const v = halfView(side, pose.turn);
  return (
    <g transform={poseTransform(pose)}>
      {v.faces.map((fc, i) => (
        <path key={i} d={poly(fc.pts)} fill={fc.c} />
      ))}
      {v.faces.map((fc, i) => (
        <path key={`d${i}`} d={poly(fc.pts)} fill="url(#dots)" />
      ))}
      {v.streaks.map(([a, b], i) => (
        <path key={`s${i}`} d={`M${a.join(',')}L${b.join(',')}`} stroke={C.streak} strokeWidth={0.035} strokeLinecap="round" />
      ))}
      {v.cut && <Inside cut={v.cut} w={v.w} f={f} t={t} full={side === -1} />}
    </g>
  );
};

/** The core's light, behind both halves: a warm glow and a few soft rays that fade outward. */
const Light: React.FC<{f: number; t: Times; o: Thing | null}> = ({f, t, o}) => {
  const open = Math.max(0, springAt(f, t.open, FPS, 'pop'));
  const pose = o ? thingPose(-1, open) : poseOf(-1, open);
  const bloom = Math.max(0, springAt(f, t.open + 4, FPS, 'pop'));
  const [cx, cy] = o ? [o.sx + (o.depth * Math.sin(pose.turn)) / 2, (o.y0 + o.y1) / 2] : coreOf(pose.turn);
  const R = 2.6;
  return (
    <g transform={poseTransform(pose)}>
      <g transform={`translate(${cx} ${cy}) scale(${bloom})`}>
        <defs>
          <radialGradient id="rays" gradientUnits="userSpaceOnUse" cx={0} cy={0} r={R}>
            <stop offset="0%" stopColor={C.yellow} stopOpacity={0.12} />
            <stop offset="100%" stopColor={C.yellow} stopOpacity={0} />
          </radialGradient>
        </defs>
        {Array.from({length: 7}, (_, i) => {
          const a = -Math.PI / 2 + (i - 3) * 0.44;
          const half = 0.06;
          return <path key={i} d={poly([[0, 0], [Math.cos(a - half) * R, Math.sin(a - half) * R], [Math.cos(a + half) * R, Math.sin(a + half) * R]])} fill="url(#rays)" />;
        })}
        <Glow x={0} y={0} r={1.6} color={C.yellow} a={0.5} />
      </g>
    </g>
  );
};

const Crystal: React.FC<{f: number; t: Times; o: Thing | null}> = ({f, t, o}) => {
  const seam = o ? o.seam : SEAM;
  const zip = clamp((f - t.crack) / 6);
  const shake = f >= t.crack + 6 && f < t.crack + 10 ? [0.018, -0.022, 0.014, -0.008][f - t.crack - 6] : 0;
  const squash = f >= t.crack + 7 && f < t.open ? Math.sin(((f - t.crack - 7) / (t.open - t.crack - 7)) * Math.PI) : 0;
  const halo = 1 + 0.25 * Math.max(0, springAt(f, t.open, FPS, 'soft'));
  // the seam drawn down to `zip`
  const top = seam[0][1];
  const seamTo = top + (seam[seam.length - 1][1] - top) * zip;
  const seamPts = seam.filter((p) => p[1] <= seamTo);
  if (zip > 0 && zip < 1) seamPts.push([seamX(seam, seamTo), seamTo]);
  const open = f <= t.open ? 0 : Math.max(0, springAt(f, t.open, FPS, 'pop'));
  const line = `M${seamPts.map((p) => p.join(',')).join('L')}`;
  return (
    <g transform={`translate(${shake} 0) scale(${1 + 0.035 * squash} ${1 - 0.045 * squash})`}>
      <Glow x={0} y={0.05} r={1.7 * halo} color={C.lit} a={0.42} />
      {f > t.open && <Light f={f} t={t} o={o} />}
      {o ? <ThingHalf o={o} side={1} open={open} f={f} t={t} /> : <Half side={1} open={open} f={f} t={t} />}
      {o ? <ThingHalf o={o} side={-1} open={open} f={f} t={t} /> : <Half side={-1} open={open} f={f} t={t} />}
      {f <= t.open && zip > 0 && seamPts.length > 1 && (
        <>
          <path d={line} fill="none" stroke={C.yellow} strokeOpacity={0.5} strokeWidth={0.09} strokeLinecap="round" strokeLinejoin="round" />
          <path d={line} fill="none" stroke={C.white} strokeWidth={0.028} strokeLinecap="round" strokeLinejoin="round" />
        </>
      )}
    </g>
  );
};

// --- the world -----------------------------------------------------------------------------------------------------

const ISLAND = {top: [540, 640] as P, right: [2040, 1577] as P, left: [-960, 1577] as P};
const GRID = 38;
const onIsland = (u: number, v: number): P => [
  ISLAND.top[0] + u * (ISLAND.right[0] - ISLAND.top[0]) + v * (ISLAND.left[0] - ISLAND.top[0]),
  ISLAND.top[1] + u * (ISLAND.right[1] - ISLAND.top[1]) + v * (ISLAND.left[1] - ISLAND.top[1]),
];

const CABLES = [
  `M${PEDESTAL[0] - 130},${PEDESTAL[1] + 40} C${PEDESTAL[0] - 250},${PEDESTAL[1] + 70} ${PEDESTAL[0] - 300},${PEDESTAL[1] + 190} ${PEDESTAL[0] - 470},${PEDESTAL[1] + 250} S${-60},${PEDESTAL[1] + 300} ${-120},${PEDESTAL[1] + 330}`,
  `M${PEDESTAL[0] + 130},${PEDESTAL[1] + 40} C${PEDESTAL[0] + 250},${PEDESTAL[1] + 70} ${PEDESTAL[0] + 310},${PEDESTAL[1] + 160} ${PEDESTAL[0] + 450},${PEDESTAL[1] + 200} S${1150},${PEDESTAL[1] + 230} ${1220},${PEDESTAL[1] + 260}`,
];

const World: React.FC<{f: number; t: Times; push: number; label: string; outline?: Outline}> = ({f, t, push, label, outline}) => {
  const thing = useMemo(() => (outline ? thingOf(outline) : null), [outline]);
  // the scatter is drawn from one fresh seeded stream, so every frame (in any render tab) gets the same sky
  const {stars, specks} = useMemo(() => {
    const rnd = seeded(seedOf('glow-world'));
    return {
      stars: Array.from({length: 110}, () => ({x: rnd() * W, y: rnd() * 980, r: 1.2 + rnd() ** 2 * 2.6, a: 0.45 + rnd() * 0.5})),
      specks: Array.from({length: 16}, () => ({x: 120 + rnd() * 840, y: 380 + rnd() * 820, r: 2 + rnd() * 3})),
    };
  }, []);
  const layer = (k: number) => {
    const s = 1 + k * push;
    return `translate(${FOCUS[0]} ${FOCUS[1]}) scale(${s}) translate(${-FOCUS[0]} ${-FOCUS[1]})`;
  };
  const bob = 10 * Math.sin((f / 46) * Math.PI * 2) * (1 - clamp(f / t.restAt)) ** 2;
  const bloom = Math.max(0, springAt(f, t.open + 4, FPS, 'pop'));
  const flipped = f >= t.flip;
  const ringPop = flipped ? 1 + 0.12 * Math.max(0, 1 - springAt(f, t.flip, FPS, 'pop')) : 1;
  const power = easeInOutCubic(clamp((f - t.flip) / 22));
  const pulse = (k: number) => clamp((f + 14 - k * 12) / Math.max(8, t.crack + 4));
  const pill = pillOf(label);
  const ps = f >= t.label ? Math.max(0, springAt(f, t.label, FPS, 'pop')) : 0;
  const grid: React.ReactNode[] = [];
  for (let k = 1; k < GRID; k++) {
    const a = onIsland(k / GRID, 0);
    const b = onIsland(k / GRID, 1);
    const c = onIsland(0, k / GRID);
    const d = onIsland(1, k / GRID);
    grid.push(<path key={`u${k}`} d={`M${a.join(',')}L${b.join(',')}`} stroke={C.gridLine} strokeWidth={2.2} />);
    grid.push(<path key={`v${k}`} d={`M${c.join(',')}L${d.join(',')}`} stroke={C.gridLine} strokeWidth={2.2} />);
  }
  return (
    <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`} style={{position: 'absolute', inset: 0}}>
      <defs>
        <linearGradient id="space" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor={C.spaceTop} />
          <stop offset="62%" stopColor={C.spaceLow} />
        </linearGradient>
        <pattern id="dots" width={0.09} height={0.09} patternUnits="userSpaceOnUse">
          <circle cx={0.045} cy={0.045} r={0.008} fill={C.white} fillOpacity={0.16} />
        </pattern>
        <pattern id="dotsPx" width={16} height={16} patternUnits="userSpaceOnUse">
          <circle cx={8} cy={8} r={1.5} fill={C.white} fillOpacity={0.09} />
        </pattern>
      </defs>
      <rect width={W} height={H} fill="url(#space)" />
      <g transform={layer(0.02)}>
        {stars.map((s, i) => (
          <circle key={i} cx={s.x} cy={s.y} r={s.r} fill={C.white} fillOpacity={s.a} />
        ))}
      </g>
      <g transform={layer(0.05)}>
        {[[150, 260, 44, 3], [890, 330, 30, 5], [760, 150, 18, 7], [300, 520, 22, 9]].map(([x, y, r, sd], i) => (
          <g key={i}>
            <path d={blob(rockAt(x, y, r, sd))} fill={C.rock} />
            <path d={blob(rockAt(x - r * 0.25, y - r * 0.28, r * 0.45, sd + 1))} fill={C.rockLit} />
          </g>
        ))}
        <path d={blob([[-200, 700], [120, 560], [420, 610], [700, 540], [1000, 600], [1300, 700], [1100, 820], [-100, 820]])} fill={C.hill} />
      </g>
      <g transform={layer(0.09)}>
        <path d={poly([ISLAND.top, ISLAND.right, onIsland(1, 1), ISLAND.left])} fill={C.grid} />
        <path d={poly([ISLAND.top, ISLAND.right, onIsland(1, 1), ISLAND.left])} fill="url(#dotsPx)" />
        {grid}
        {/* warm light spilling over the grid once the core is lit */}
        {bloom > 0 && <Glow x={CRYSTAL[0]} y={PEDESTAL[1] - 40} r={560 * bloom} sy={0.5} color={C.orange} a={0.32} />}
        {CABLES.map((d, i) => (
          <g key={i}>
            <path d={d} fill="none" stroke={C.cable} strokeWidth={16} strokeLinecap="round" />
            {f < t.crack + 6 &&
              [0, 1].map((k) => {
                const s = pulse(k);
                return s > 0 && s < 1 ? (
                  <g key={k}>
                    <path d={d} fill="none" stroke={C.teal} strokeOpacity={0.3} strokeWidth={20} strokeLinecap="round" pathLength={1} strokeDasharray="0.06 2" strokeDashoffset={-(1 - s)} />
                    <path d={d} fill="none" stroke={C.teal} strokeWidth={8} strokeLinecap="round" pathLength={1} strokeDasharray="0.06 2" strokeDashoffset={-(1 - s)} />
                  </g>
                ) : null;
              })}
            {power > 0 && (
              <>
                <path d={d} fill="none" stroke={C.orange} strokeOpacity={0.3} strokeWidth={22} strokeLinecap="round" pathLength={1} strokeDasharray={`${power} 2`} />
                <path d={d} fill="none" stroke={C.yellow} strokeWidth={7} strokeLinecap="round" pathLength={1} strokeDasharray={`${power} 2`} />
              </>
            )}
          </g>
        ))}
        {/* the pedestal: two rounded tiers and a ring that flips from teal to warm */}
        <g>
          <ellipse cx={PEDESTAL[0]} cy={PEDESTAL[1] + 44} rx={168} ry={56} fill={C.pedestal} />
          <rect x={PEDESTAL[0] - 168} y={PEDESTAL[1] + 14} width={336} height={30} fill={C.pedestal} />
          <ellipse cx={PEDESTAL[0]} cy={PEDESTAL[1] + 14} rx={168} ry={56} fill={C.pedestalTop} />
          <ellipse cx={PEDESTAL[0]} cy={PEDESTAL[1] - 6} rx={122} ry={42} fill={C.pedestal} />
          <rect x={PEDESTAL[0] - 122} y={PEDESTAL[1] - 26} width={244} height={20} fill={C.pedestal} />
          <ellipse cx={PEDESTAL[0]} cy={PEDESTAL[1] - 26} rx={122} ry={42} fill={C.pedestalTop} />
          <ellipse cx={PEDESTAL[0]} cy={PEDESTAL[1] - 26} rx={88} ry={29} fill={C.pedestalIn} />
          <Glow x={PEDESTAL[0]} y={PEDESTAL[1] - 26} r={110} sy={0.4} color={flipped ? C.orange : C.teal} a={0.35} />
          <ellipse cx={PEDESTAL[0]} cy={PEDESTAL[1] - 26} rx={84 * ringPop} ry={27 * ringPop} fill="none" stroke={flipped ? C.yellow : C.teal} strokeWidth={8} />
        </g>
      </g>
      <g transform={layer(0.12)}>
        <g transform={`translate(${CRYSTAL[0]} ${CRYSTAL[1] + bob}) scale(${S})`}>
          <Crystal f={f} t={t} o={thing} />
        </g>
      </g>
      <g transform={layer(0.16)}>
        {specks.map((s, i) => (
          <circle key={i} cx={s.x} cy={s.y} r={s.r} fill={C.rockLit} fillOpacity={0.55} />
        ))}
      </g>
      <g transform={layer(0.2)}>
        <g transform={`translate(${-60 * push} 0)`}>
          {[[-0.7, 150], [-0.25, 190], [0.2, 170], [0.62, 130], [1.0, 100]].map(([a, len], i) => (
            <path key={i} d={leaf([150, 1560], a, len)} fill={i % 2 ? C.nearLit : C.near} />
          ))}
          <path d={blob(rockAt(50, 1640, 140, 21))} fill={C.near} />
        </g>
        <g transform={`translate(${70 * push} 0)`}>
          <path d={blob(rockAt(1020, 1600, 150, 31))} fill={C.near} />
          <path d={blob(rockAt(965, 1530, 55, 33))} fill={C.nearLit} />
        </g>
      </g>
      {ps > 0 && (
        <g transform={`translate(${pill.x} ${PILL_Y}) scale(${ps})`}>
          <rect x={-pill.w / 2} y={-pill.h / 2} width={pill.w} height={pill.h} rx={pill.h / 2} fill={C.pill} />
          <circle cx={-pill.w / 2 + 30 + pill.dot / 2} cy={0} r={pill.dot / 2} fill={C.yellow} />
          <text x={-pill.w / 2 + 30 + pill.dot + 16} y={PILL_FONT.size * 0.35} fontFamily={`"${FAMILY}"`} fontWeight={PILL_FONT.weight} fontSize={PILL_FONT.size} fill={C.white}>
            {label}
          </text>
        </g>
      )}
    </svg>
  );
};

export const GlowWorld: React.FC<ShotProps> = (props) => {
  const ready = useFonts([FAMILY]);
  const frame = useCurrentFrame();
  const t = useMemo(() => timesOf(props), [props, ready]);
  const pushOf = useMemo(() => through([{frame: 0, value: 0, slope: 1.5 / t.restAt}, {frame: t.restAt, value: 1, slope: 0}]), [t.restAt]);
  if (!ready || !props.plan) return <AbsoluteFill style={{backgroundColor: C.spaceTop}} />;
  const f = Math.min(frame, t.restAt);
  return (
    <AbsoluteFill style={{backgroundColor: C.spaceTop}}>
      <World f={f} t={t} push={pushOf(f)} label={slotsOf(props).label ?? ''} outline={slotsOf(props).outline} />
      <Captions layouts={props.plan.captions} ink="light" accent={C.yellow} />
    </AbsoluteFill>
  );
};

export const GLOW_DEFAULT: ShotProps = {
  id: 'glow-default',
  frames: 150,
  beats: {crack: 30},
  captions: [],
  last: false,
  slots: {label: 'AI core'},
};
