// The layers Exploded Teardown can build a product from. Every layer fits the product's footprint (a phone's, a box's,
// a round gadget's) and says how thick it is when the product is closed. No brand, no real product: plain parts.
import type {Block} from '../../kit/blocks';
import {seeded} from '../../kit/random';

export type Foot = {w: number; d: number; r: number; flat: number}; // flat: how thin it's made (1 = as the parts are built)
export const FOOTS: Record<string, Foot> = {
  phone: {w: 2.0, d: 3.8, r: 0.34, flat: 0.6},
  wide: {w: 3.7, d: 2.5, r: 0.26, flat: 1},
  square: {w: 2.8, d: 2.8, r: 0.28, flat: 1},
  round: {w: 2.9, d: 2.9, r: 1.45, flat: 0.8},
};
/** thick: how much it adds to the closed stack. reach: where its edge is when it's smaller than the footprint: a
 * radius, or half its width and how far back its corner is. */
export type Layer = {blocks: Block[]; thick: number; reach?: number | [number, number]};
type Make = (f: Foot, rim: number, seed: number) => Layer; // rim: how high a case's walls must be to hold the rest

const inside = (f: Foot, x: number, z: number, m = 0) => {
  if (f.r >= f.w / 2 - 0.01) return Math.hypot(x, z) < f.w / 2 - m;
  return Math.abs(x) < f.w / 2 - m && Math.abs(z) < f.d / 2 - m;
};
const slab = (f: Foot, k: number, h: number, y: number, tone: string, holes?: Block['holes']): Block => ({
  shape: 'slab', size: [f.w * k, h, f.d * k], at: [0, y, 0], tone, r: Math.max(0.05, f.r * k - (f.r >= f.w / 2 - 0.01 ? 0.002 : 0)), holes,
});
const box = (w: number, h: number, d: number, x: number, y: number, z: number, tone: string, r = 0.02): Block => ({shape: 'box', size: [w, h, d], at: [x, y, z], tone, r});
const cyl = (r: number, h: number, x: number, y: number, z: number, tone: string, top = r): Block => ({shape: 'cyl', size: [r, h, top], at: [x, y, z], tone, r: 36});
const ring = (R: number, r: number, h: number, x: number, y: number, z: number, tone: string): Block => ({shape: 'slab', size: [2 * R, h, 2 * R], at: [x, y, z], tone, r: R, holes: [[0, 0, 2 * r, 2 * r, r]]});

/** Points of a grid `step` apart that stay inside the footprint. */
const grid = (f: Foot, step: number, margin: number): [number, number][] => {
  const out: [number, number][] = [];
  const nx = Math.max(1, Math.floor((f.w - 2 * margin) / step) + 1);
  const nz = Math.max(1, Math.floor((f.d - 2 * margin) / step) + 1);
  for (let j = 0; j < nz; j++) for (let i = 0; i < nx; i++) {
    const [x, z] = [(i - (nx - 1) / 2) * step, (j - (nz - 1) / 2) * step];
    if (inside(f, x, z, margin * 0.9)) out.push([x, z]);
  }
  return out;
};
const gear = (R: number, teeth: number, h: number, x: number, y: number, z: number, tone: string): Block[] => [
  ring(R, R * 0.16, h, x, y, z, tone),
  ...Array.from({length: teeth}, (_, k): Block => {
    const a = (k / teeth) * Math.PI * 2;
    return {shape: 'box', size: [R * 0.2, h, (R * 2.6) / teeth], at: [x + Math.cos(a) * R * 1.06, y, z + Math.sin(a) * R * 1.06], rot: [0, -a, 0], tone, r: 0.008};
  }),
];

export const LAYERS: Record<string, Make> = {
  glass: (f) => ({thick: 0.07, blocks: [slab(f, 1, 0.07, 0, 'glass'), ring(0.05, 0.03, 0.012, 0, 0.066, -f.d * 0.42, 'black')]}),
  screen: (f) => {
    const [w, d] = [f.w * 0.94, f.d * 0.95];
    const cols = f.w < f.d ? 3 : 5;
    const s = (w * 0.86) / cols;
    const tiles: Block[] = [];
    const rows = Math.floor((d * 0.52) / s);
    for (let j = 0; j < rows; j++) for (let i = 0; i < cols; i++) {
      const [x, z] = [(i - (cols - 1) / 2) * s, d * 0.45 - (j + 0.5) * s];
      if (inside(f, x, z, s * 0.6)) tiles.push(box(s * 0.74, 0.01, s * 0.74, x, 0.085, z, (i + 2 * j) % 4 === 1 ? 'litDim' : 'lit', 0.004));
    }
    return {thick: 0.1, blocks: [slab(f, 0.97, 0.09, 0, 'black'), box(w * 0.8, 0.01, d * 0.24, 0, 0.085, -d * 0.26, 'litAccent', 0.004), box(w * 0.4, 0.01, d * 0.03, -w * 0.2, 0.085, -d * 0.43, 'lit', 0.004), ...tiles]};
  },
  battery: (f) => ({thick: 0.24, reach: [f.w * 0.35, f.d * 0.12], blocks: [
    box(f.w * 0.7, 0.22, f.d * 0.62, 0, 0, f.d * 0.06, 'black', 0.07), box(f.w * 0.56, 0.012, f.d * 0.4, 0, 0.215, f.d * 0.09, 'accent', 0.004),
    box(f.w * 0.3, 0.01, f.d * 0.03, -f.w * 0.1, 0.226, f.d * 0.01, 'cream', 0.002), box(f.w * 0.42, 0.01, f.d * 0.03, -f.w * 0.04, 0.226, f.d * 0.07, 'cream', 0.002),
    box(f.w * 0.16, 0.05, f.d * 0.09, f.w * 0.14, 0.1, -f.d * 0.285, 'brass', 0.01), box(f.w * 0.16, 0.05, f.d * 0.09, -f.w * 0.14, 0.1, -f.d * 0.285, 'silver', 0.01),
  ]}),
  cells: (f) => ({thick: 0.6, blocks: grid(f, 0.46, 0.3).flatMap(([x, z]) => [cyl(0.2, 0.5, x, 0.03, z, 'accent'), cyl(0.2, 0.035, x, 0, z, 'silver'), cyl(0.2, 0.04, x, 0.53, z, 'silver'), cyl(0.08, 0.04, x, 0.57, z, 'silver')])}),
  board: (f, _rim, seed) => {
    const rnd = seeded(seed);
    const out: Block[] = [slab(f, 0.95, 0.06, 0, 'green')];
    const used: [number, number, number, number][] = [];
    const put = (w: number, d: number, h: number, tone: string, tries = 60) => {
      for (let k = 0; k < tries; k++) {
        const [x, z] = [(rnd() - 0.5) * f.w * 0.84, (rnd() - 0.5) * f.d * 0.86];
        const corners: [number, number][] = [[x - w / 2, z - d / 2], [x + w / 2, z - d / 2], [x - w / 2, z + d / 2], [x + w / 2, z + d / 2]];
        if (!corners.every(([a, b]) => inside(f, a, b, 0.1)) || used.some(([a, b, c, e]) => Math.abs(a - x) < (c + w) / 2 + 0.05 && Math.abs(b - z) < (e + d) / 2 + 0.05)) continue;
        used.push([x, z, w, d]);
        out.push(box(w, h, d, x, 0.055, z, tone, 0.012));
        return;
      }
    };
    put(0.72, 0.72, 0.09, 'black');
    put(0.56, 0.42, 0.08, 'silver');
    put(0.5, 0.34, 0.07, 'black');
    for (let k = 0; k < 5; k++) put(0.22 + rnd() * 0.16, 0.18 + rnd() * 0.14, 0.06, rnd() < 0.5 ? 'black' : 'silver');
    for (let k = 0; k < 34; k++) put(0.05 + rnd() * 0.05, 0.05 + rnd() * 0.04, 0.035, rnd() < 0.6 ? 'cream' : 'brass', 20);
    for (let k = 0; k < 46; k++) {
      const along = rnd() < 0.5;
      const l = 0.25 + rnd() * 0.7;
      const [x, z] = [(rnd() - 0.5) * f.w * 0.82, (rnd() - 0.5) * f.d * 0.84];
      if (inside(f, x + (along ? l / 2 : 0), z + (along ? 0 : l / 2), 0.1) && inside(f, x - (along ? l / 2 : 0), z - (along ? 0 : l / 2), 0.1)) out.push(box(along ? l : 0.018, 0.004, along ? 0.018 : l, x, 0.059, z, 'trace', 0));
    }
    return {thick: 0.15, blocks: out};
  },
  coil: (f) => {
    const R = Math.min(f.w, f.d) * 0.4;
    return {thick: 0.08, reach: R * 1.06, blocks: [cyl(R * 1.08, 0.03, 0, 0, 0, 'black'), ...Array.from({length: 9}, (_, k) => ring(R * (1 - k * 0.062), R * (1 - k * 0.062 - 0.045), 0.035, 0, 0.03, 0, 'copper')), box(0.06, 0.03, R * 0.5, R * 0.9, 0.03, R * 0.95, 'copper', 0.006)]};
  },
  cameras: (f) => {
    const at: [number, number, number][] = f.w < f.d ? [[-0.42, -1.25, 0.3], [-0.42, -0.5, 0.3], [0.3, -0.88, 0.24]] : [[-0.8, 0, 0.34], [0.1, 0, 0.34], [0.95, 0, 0.26]];
    return {thick: 0.24, reach: f.w < f.d ? [0.56, 0.95] : [1.22, 0.1], blocks: at.flatMap(([x, z, r]) => [box(r * 2.3, 0.1, r * 2.3, x, 0, z, 'black', 0.05), cyl(r, 0.14, x, 0.09, z, 'silver'), cyl(r * 0.82, 0.02, x, 0.222, z, 'black'), cyl(r * 0.52, 0.02, x, 0.232, z, 'lens')])};
  },
  plate: (f) => {
    const holes = grid(f, 0.52, 0.34).map(([x, z]): [number, number, number, number, number] => [x, z, 0.28, 0.28, 0.05]);
    return {thick: 0.07, blocks: [slab(f, 0.97, 0.07, 0, 'alu', holes)]};
  },
  frame: (f) => ({thick: 0.1, blocks: [slab(f, 0.98, 0.1, 0, 'silver', [[0, f.d * 0.1, f.w * 0.76, f.d * 0.62, 0.12], [0, -f.d * 0.34, f.w * 0.5, f.d * 0.14, 0.08]])]}),
  foam: (f) => ({thick: 0.12, blocks: [slab(f, 0.95, 0.12, 0, 'cream', [[0, 0, f.w * 0.46, f.d * 0.46, 0.12]])]}),
  heatsink: (f) => {
    const n = Math.floor((f.w * 0.84) / 0.14);
    const len = (x: number) => (f.r >= f.w / 2 - 0.01 ? 2 * Math.sqrt(Math.max(0.02, (f.w * 0.42) ** 2 - x * x)) : f.d * 0.84);
    return {thick: 0.42, blocks: [slab(f, 0.9, 0.08, 0, 'alu'), ...Array.from({length: n}, (_, k) => {
      const x = (k - (n - 1) / 2) * 0.14;
      return box(0.045, 0.32, len(x), x, 0.07, 0, 'silver', 0.008);
    })]};
  },
  fan: (f) => {
    const R = Math.min(f.w, f.d) * 0.42;
    return {thick: 0.32, blocks: [slab(f, 0.95, 0.3, 0, 'black', [[0, 0, R * 2, R * 2, R]]), cyl(R * 0.3, 0.24, 0, 0.03, 0, 'accent'), ...Array.from({length: 9}, (_, k): Block => {
      const a = (k / 9) * Math.PI * 2;
      return {shape: 'box', size: [R * 0.62, 0.02, R * 0.34], at: [Math.cos(a) * R * 0.6, 0.14, Math.sin(a) * R * 0.6], rot: [0.5, -a, 0], tone: 'grey', r: 0.008};
    })]};
  },
  gears: (f) => {
    const R = Math.min(f.w, f.d) * 0.23;
    return {thick: 0.16, reach: [R * 1.75, R * 0.5], blocks: [...gear(R, 22, 0.09, -R * 0.75, 0.02, -R * 0.7, 'brass'), ...gear(R * 0.72, 16, 0.09, R * 1.07, 0.02, -R * 0.42, 'silver'), ...gear(R * 0.6, 14, 0.09, -R * 0.2, 0.02, R * 1.02, 'accent'), ...gear(R * 0.42, 10, 0.09, R * 1.0, 0.02, R * 0.92, 'brass'), cyl(R * 0.13, 0.17, -R * 0.75, 0, -R * 0.7, 'silver'), cyl(R * 0.11, 0.17, R * 1.07, 0, -R * 0.42, 'brass')]};
  },
  motor: (f) => {
    const R = Math.min(f.w, f.d) * 0.36;
    return {thick: 0.5, reach: R * 0.98, blocks: [ring(R, R * 0.72, 0.46, 0, 0, 0, 'alu'), ...Array.from({length: 9}, (_, k): Block => {
      const a = (k / 9) * Math.PI * 2;
      return {shape: 'box', size: [R * 0.34, 0.36, R * 0.2], at: [Math.cos(a) * R * 0.53, 0.05, Math.sin(a) * R * 0.53], rot: [0, -a, 0], tone: 'copper', r: 0.03};
    }), cyl(R * 0.28, 0.46, 0, 0, 0, 'silver'), cyl(R * 0.08, 0.62, 0, 0, 0, 'silver')]};
  },
  lens: (f) => {
    const R = Math.min(f.w, f.d) * 0.4;
    return {thick: 0.26, reach: R * 0.98, blocks: [ring(R, R * 0.86, 0.22, 0, 0, 0, 'black'), {shape: 'ball', size: [R * 0.85, 0.16, 0], at: [0, 0.02, 0], tone: 'lens'}]};
  },
  solar: (f) => ({thick: 0.08, blocks: [slab(f, 1, 0.05, 0, 'alu'), ...grid(f, 0.42, 0.26).map(([x, z]) => box(0.38, 0.02, 0.38, x, 0.048, z, 'cell', 0.006))]}),
  keys: (f) => {
    const g = grid(f, 0.48, 0.3);
    return {thick: 0.24, blocks: g.map(([x, z], k): Block => ({shape: 'cyl', size: [0.31, 0.2, 0.24], at: [x, 0.02, z], rot: [0, Math.PI / 4, 0], tone: k === g.length - 1 ? 'accent' : Math.abs(x) > f.w / 2 - 0.45 ? 'grey' : 'cream', r: 4}))};
  },
  switches: (f) => ({thick: 0.14, blocks: grid(f, 0.48, 0.3).flatMap(([x, z]) => [box(0.3, 0.12, 0.3, x, 0, z, 'black', 0.03), box(0.1, 0.09, 0.1, x, 0.11, z, 'red', 0.015)])}),
  posts: (f) => {
    const [x, z] = f.r >= f.w / 2 - 0.01 ? [f.w * 0.29, f.d * 0.29] : [f.w * 0.41, f.d * 0.43];
    return {thick: 0.22, reach: [x + 0.04, z], blocks: ([[-x, -z], [x, -z], [x, z], [-x, z]] as const).flatMap(([a, b]) => [cyl(0.06, 0.34, a, 0, b, 'brass'), cyl(0.085, 0.05, a, 0.3, b, 'brass')])};
  },
  tray: (f, rim) => {
    const wall = 0.1;
    return {thick: 0.07, blocks: [slab(f, 1.03, 0.08, -0.01, 'case'), {shape: 'slab', size: [f.w * 1.03, rim + 0.05, f.d * 1.03], at: [0, 0.02, 0], tone: 'case', r: f.r, holes: [[0, 0, f.w * 1.03 - 2 * wall, f.d * 1.03 - 2 * wall, Math.max(0.04, f.r - wall)]]}]};
  },
};
