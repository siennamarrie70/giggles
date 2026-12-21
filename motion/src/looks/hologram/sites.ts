// The places Hologram can rebuild, each a small site seen from above: buildings and props (blocks, in units of about a
// storey), things that can be the one red object, named points for the labels, and the ways a route can run. All are
// invented: no real site, company or vehicle mark.
import {Block, moved, V3} from '../../kit/blocks';
import {BUILDINGS, VEHICLES} from '../../kit/buildings';
import {seeded} from '../../kit/random';

export type XZ = [number, number];
export type Thing = {blocks: Block[]; at: V3; turn: number; size: V3; axis: 'x' | 'y'; vehicle: boolean}; // size: its box (w, h, d) before turning; axis: the way the scan runs
export type Site = {
  solid: Block[]; // everything that stays blue
  things: Record<string, Thing>; // any of these can be the red one
  points: Record<string, V3>;
  routes: Record<string, {pts: XZ[]; door?: Block[]}>; // "gate>dock": the way, and what turns red where it ends
  fence: XZ[][];
  wide: number; // how many units fill the frame's width
  middle: V3; // what the camera turns round
};

const box = (size: V3, at: V3, tone = 'main'): Block => ({shape: 'box', size, at, tone, r: 0});
const cyl = (size: V3, at: V3, tone = 'main'): Block => ({shape: 'cyl', size, at, tone});
const put = (kind: string, x: number, z: number, scale = 1, turn = 0): Block[] =>
  moved(BUILDINGS[kind]().map((b) => ({...b, size: b.size.map((v, i) => (b.shape === 'ball' && i === 1 ? v : v * scale)) as V3, at: b.at.map((v) => v * scale) as V3})), [x, 0, z], turn);
const drive = (kind: string, x: number, z: number, turn: number): Thing => ({
  blocks: VEHICLES[kind](), at: [x, 0, z], turn, size: kind === 'van' ? [1.95, 1.3, 0.98] : [2.3, 1.36, 1.02], axis: 'x', vehicle: true,
});
const person = (x: number, z: number): Block[] => [cyl([0.07, 0.3, 0.1], [x, 0, z], 'white'), {shape: 'ball', size: [0.065, 1.15, 0], at: [x, 0.31, z], tone: 'white'}];
const fan = (x: number, y: number, z: number, r: number): Block[] => [cyl([r, 0.07, r], [x, y, z], 'trim'), cyl([r * 0.82, 0.02, r * 0.82], [x, y + 0.065, z], 'slate'), ...[0, 1, 2].map((k): Block => ({shape: 'box', size: [r * 1.5, 0.012, r * 0.16], at: [x, y + 0.085, z], rot: [0, (k * Math.PI) / 3, 0], tone: 'white', r: 0}))];
/** A long hall: rows of units on its roof, a canopy and doors on its front. */
const hall = (x: number, z: number, w: number, h: number, d: number, cols: number, rows: number): Block[] => [
  box([w, h, d], [x, 0, z]), box([w + 0.14, 0.1, d + 0.14], [x, h, z], 'trim'), box([w - 0.2, 0.06, d - 0.2], [x, h + 0.08, z], 'white'),
  ...Array.from({length: cols * rows}, (_, k): Block[] => {
    const [ux, uz] = [x - w / 2 + (w * ((k % cols) + 0.5)) / cols, z - d / 2 + (d * (Math.floor(k / cols) + 0.5)) / rows];
    const s = Math.min(w / cols, d / rows) * 0.62;
    return [box([s, 0.2, s], [ux, h + 0.12, uz], 'trim'), ...fan(ux, h + 0.32, uz, s * 0.36)];
  }).flat(),
  ...Array.from({length: Math.floor(w / 0.5)}, (_, k) => box([0.05, h * 0.92, 0.04], [x - w / 2 + 0.25 + k * 0.5, 0, z + d / 2 + 0.02], 'trim')),
];
const cooler = (x: number, z: number): Block[] => [box([0.95, 0.8, 0.95], [x, 0, z]), cyl([0.42, 0.28, 0.42], [x, 0.8, z], 'trim'), ...fan(x, 1.06, z, 0.4)];
const pylon = (x: number, z: number, h = 3.2): Block[] => [
  ...([[-1, -1], [1, -1], [1, 1], [-1, 1]] as const).map(([a, b]): Block => ({shape: 'box', size: [0.05, h, 0.05], at: [x + a * 0.3, 0, z + b * 0.3], rot: [-b * 0.085, 0, a * 0.085], tone: 'trim', r: 0})),
  ...[0.62, 0.82].map((k) => box([1.5 - k, 0.05, 0.05], [x, h * k, z], 'trim')), ...[0.25, 0.5].map((k) => box([0.5, 0.04, 0.5], [x, h * k, z], 'trim')),
];
const trees = (seed: number, spots: XZ[]): Block[] => {
  const rnd = seeded(seed);
  return spots.flatMap(([x, z]): Block[] => [cyl([0.05, 0.4, 0.05], [x, 0, z], 'trim'), {shape: 'ball', size: [0.3 + rnd() * 0.12, 1.15, 0], at: [x, 0.3, z], tone: 'deep'}]);
};
const ring = (x0: number, z0: number, x1: number, z1: number, gap: [number, number]): XZ[][] => [
  [[gap[0], z1], [x0, z1], [x0, z0], [x1, z0], [x1, z1], [gap[1], z1]], // open at the front, between the gap's two x's
];

const depot = (): Site => ({
  solid: [
    ...hall(-3.0, -2.5, 5.6, 1.75, 3.0, 7, 2), ...hall(2.6, -2.35, 4.2, 1.5, 2.9, 4, 2),
    box([4.0, 0.08, 0.7], [2.6, 1.12, -0.6], 'white'), ...[1.0, 2.2, 3.4, 4.3].map((x) => box([0.8, 0.95, 0.06], [x, 0, -0.88], 'slate')),
    ...cooler(5.95, -3.1), ...cooler(5.95, -1.7), ...cooler(5.95, -0.3), box([0.95, 0.95, 0.85], [5.7, 0, 3.5]), box([1.1, 0.1, 1.0], [5.7, 0.95, 3.5], 'white'), box([0.5, 0.35, 0.04], [5.5, 0.45, 3.94], 'slate'),
    box([0.1, 0.8, 0.1], [3.1, 0, 4.4], 'trim'), box([0.1, 0.8, 0.1], [4.95, 0, 4.4], 'trim'), ...person(5.0, 3.6), ...person(0.2, 0.2), ...person(-1.6, 0.6), ...person(-4.4, 0.4),
  ],
  things: {truck: drive('truck', 2.2, 0.95, -Math.PI / 2), 'truck 1': drive('truck', 0.95, 0.95, -Math.PI / 2), van: drive('van', -3.2, 1.7, 0.2), 'van 2': drive('van', -5.2, 0.9, -Math.PI / 2)},
  points: {gate: [4.95, 0.05, 4.4], dock: [3.4, 0.95, -0.86], truck: [2.2, 0.75, 1.95], hall: [-3.0, 2.2, -2.5], cooling: [5.95, 1.3, -1.7], van: [-3.2, 1.0, 1.7], office: [5.7, 1.05, 3.5]},
  routes: {
    'gate>dock': {pts: [[4.0, 6.2], [4.0, 3.0], [3.4, 2.1], [3.4, -0.45]], door: [box([0.82, 0.97, 0.08], [3.4, 0, -0.87])]},
    'gate>hall': {pts: [[4.0, 6.2], [4.0, 3.1], [-1.0, 3.1], [-1.0, -0.65]], door: [box([0.9, 1.0, 0.08], [-1.0, 0, -0.98])]},
  },
  fence: ring(-6.5, -4.7, 7.0, 4.4, [3.1, 4.95]), wide: 15.4, middle: [0.35, 0.5, 0.1],
});

const launch = (): Site => ({
  solid: [
    box([3.6, 0.12, 3.2], [2.9, 0, -1.3], 'deep'), ...put('depot', -3.6, -2.0, 1.45), ...put('lab', -4.7, 2.5, 0.85, 0.35), ...moved(BUILDINGS.launchpad().filter((b) => b.at[0] < 0 || b.at[1] < 0.4).map((b) => ({...b, size: b.size.map((v) => v * 1.35) as V3, at: b.at.map((v) => v * 1.35) as V3})), [2.9, 0, -1.3]), // its own rocket left out
    ...([[5.9, -3.2], [6.1, -1.5]] as const).flatMap(([x, z]): Block[] => [{shape: 'ball', size: [0.62, 1, 0], at: [x, 0.35, z], tone: 'white'}, ...[0, 1, 2, 3].map((k) => cyl([0.04, 0.6, 0.04], [x + 0.42 * Math.cos(k * 1.57 + 0.8), 0, z + 0.42 * Math.sin(k * 1.57 + 0.8)], 'trim'))]),
    cyl([0.07, 0.07, 0.07], [5.0, 0.25, -1.9], 'trim'), box([1.9, 0.08, 0.08], [5.0, 0.25, -1.9], 'trim'), ...pylon(-0.9, -4.0, 3.6), ...person(-2.6, 2.2), ...person(0.9, 2.1), ...person(4.6, 1.6),
  ],
  things: {
    rocket: {blocks: [cyl([0.54, 2.9, 0.54], [0, 0, 0], 'white'), cyl([0.54, 1.15, 0.02], [0, 2.9, 0], 'main'), cyl([0.56, 0.25, 0.56], [0, 1.5, 0], 'main'), ...[0, 1, 2, 3].map((k): Block => ({shape: 'box', size: [0.08, 0.8, 0.5], at: [0.68 * Math.sin(k * 1.57 + 0.78), 0, 0.68 * Math.cos(k * 1.57 + 0.78)], rot: [0, k * 1.57 + 0.78, 0], tone: 'main', r: 0}))], at: [3.24, 0.62, -1.16], turn: 0, size: [1.5, 4.1, 1.5], axis: 'y', vehicle: false},
    tanker: drive('tanker', 0.1, 3.5, 0.06), van: drive('van', -2.3, 3.6, 0.1),
  },
  points: {pad: [3.24, 2.2, -0.65], rocket: [3.24, 4.4, -1.16], hangar: [-3.6, 3.4, -2.0], tanks: [5.9, 1.55, -3.2], control: [-4.7, 1.5, 2.5], gate: [2.2, 0.05, 4.4], tanker: [0.1, 1.0, 3.5]},
  routes: {
    'hangar>pad': {pts: [[-3.6, 0.4], [-3.6, 1.15], [2.0, 1.15], [2.9, 0.75]]}, 'gate>pad': {pts: [[2.2, 6.0], [2.2, 2.6], [2.9, 0.75]]},
    'control>pad': {pts: [[-3.0, 2.3], [-1.6, 1.3], [1.6, 1.3], [2.9, 0.75]]},
  },
  fence: ring(-6.4, -4.7, 7.0, 4.4, [1.4, 3.0]), wide: 15.4, middle: [0.3, 0.9, -0.1],
});

const power = (): Site => ({
  solid: [
    ...put('power', -3.5, -1.9, 1.5), ...hall(2.9, -3.0, 4.6, 1.5, 2.1, 5, 1), box([0.16, 0.16, 2.2], [0.1, 1.0, -0.6], 'trim'), box([2.2, 0.16, 0.16], [1.2, 1.0, 0.4], 'trim'),
    ...pylon(6.1, -1.0), ...pylon(6.1, 0.9), ...cooler(4.9, 3.7), ...cooler(6.1, 3.7), ...person(0.6, 1.4), ...person(-2.2, 1.6), ...person(-4.6, 1.3),
  ],
  things: {
    reactor: {blocks: [cyl([1.05, 1.5, 1.05], [0, 0, 0], 'white'), {shape: 'ball', size: [1.05, 0.75, 0], at: [0, 0.72, 0], tone: 'white'}, cyl([1.08, 0.12, 1.08], [0, 1.4, 0], 'trim'), cyl([0.16, 1.5, 0.12], [1.1, 0.8, -0.8], 'trim')], at: [2.9, 0, -0.35], turn: 0, size: [2.4, 2.4, 2.4], axis: 'y', vehicle: false},
    truck: drive('truck', -0.5, 3.3, 0.1), van: drive('van', -3.4, 3.2, 0.1),
  },
  points: {reactor: [2.9, 2.3, -0.35], towers: [-4.8, 3.5, -2.8], turbines: [2.9, 2.0, -3.0], grid: [6.1, 2.8, 0.9], gate: [2.0, 0.05, 4.4], truck: [-0.5, 1.2, 3.3], cooling: [4.9, 1.2, 3.7]},
  routes: {
    'reactor>grid': {pts: [[3.4, 0.85], [3.9, 1.9], [5.6, 1.9]]}, 'gate>reactor': {pts: [[2.0, 6.0], [2.0, 2.1], [2.6, 0.95]]}, 'reactor>towers': {pts: [[1.8, -0.1], [0.6, 0.9], [-1.4, 0.9], [-2.4, 0.4]]},
  },
  fence: ring(-6.6, -4.7, 7.0, 4.4, [1.2, 2.8]), wide: 15.4, middle: [0.25, 0.7, -0.1],
});

const town = (): Site => ({
  solid: [
    ...put('bank', -5.0, -3.2, 0.9), ...put('office', -2.3, -3.4, 0.9), ...put('office', 0.2, -3.5, 1.1), ...put('hospital', 3.7, -1.7, 1.35), ...put('house', -5.0, 0.3, 0.9), ...put('shop', -1.9, 0.2, 0.88),
    ...trees(5, [[-3.4, 0.9], [0.1, 0.8], [0.9, -0.5], [6.2, 0.9], [6.4, -3.7], [-3.6, -2.0], [-6.5, 1.2]]), ...person(-0.4, 1.7), ...person(1.5, 1.4), ...person(4.9, 1.2), ...person(-3.4, 1.7),
    box([13.4, 0.02, 0.06], [0.1, 0, 2.0], 'white'), box([13.4, 0.02, 0.06], [0.1, 0, 4.2], 'white'), ...Array.from({length: 11}, (_, k) => box([0.55, 0.02, 0.05], [-6.0 + k * 1.22, 0, 3.1], 'white')),
  ],
  things: {ambulance: drive('van', -2.9, 2.55, 0), van: drive('van', -4.6, 3.65, Math.PI), truck: drive('truck', 4.9, 3.65, Math.PI)},
  points: {hospital: [3.2, 3.75, -2.1], home: [-5.0, 2.2, 0.3], ambulance: [-2.9, 1.2, 2.55], office: [0.2, 4.3, -3.5], bank: [-5.0, 2.6, -3.2], shop: [-1.9, 1.85, 0.2], road: [0.8, 0.05, 4.2]},
  routes: {
    'home>hospital': {pts: [[-4.6, 1.5], [-4.6, 2.55], [2.9, 2.55], [2.9, 0.4]], door: [box([1.1, 1.25, 0.08], [2.89, 0, -0.06])]},
    'shop>home': {pts: [[-2.5, 1.4], [-2.5, 2.55], [-5.4, 2.55], [-5.4, 1.5]]}, 'bank>office': {pts: [[-4.0, -2.0], [-4.0, -1.35], [0.2, -1.35], [0.2, -2.2]]},
  },
  fence: [], wide: 15, middle: [0.3, 0.6, 0.3],
});

export const SITES: Record<string, () => Site> = {depot, launch, power, town};
