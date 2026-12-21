// The machines Blue Grid can open up, each turned round an axis with its front quarter cut away. Everything is given
// along the axis (`a`) and out from it (`r`): closed outlines that are revolved (shells with the quarter missing,
// solids all the way round), rings of blades, the paths the flow takes ([a, r, degrees round]) and where it runs hot.
import {BufferAttribute, BufferGeometry, Shape, ShapeGeometry, Vector2, Vector3} from 'three';
import {toCreasedNormals} from 'three/examples/jsm/utils/BufferGeometryUtils.js';

export type P2 = [number, number]; // a, r
export type P3 = [number, number, number]; // a, r, degrees
export type Axis = 'x' | 'y'; // x: lying down, its intake to the left; y: standing up
export type Ring = {a: number; r0: number; r1: number; n: number; chord: number; twist: number; spins: boolean; hot?: boolean};
export type Flow = {pts: P3[]; heat: [number, number]; width?: number; late?: boolean}; // heat: where along it turns red (shares); late: part of the hot stream
/** The callout's dot; its rule above or below the model, running left or right, at `y` on the frame. `y` 0: straight
 * out to the side at the dot's own height (for a standing machine, with room beside it). */
export type Part = {at: P3; up: boolean; left: boolean; y: number};
export type Pegs = {a0: number; a1: number; from: number; n: number; radius: number}; // rods standing in a ring
export type Machine = {
  axis: Axis;
  shells: {outline: P2[]; inner?: boolean; hot?: boolean}[]; // cut open
  solids: {outline: P2[]; hot?: boolean; glow?: boolean}[]; // whole
  rings: Ring[];
  pegs?: Pegs[];
  seams: P2[]; // thin dark panel lines: a, r
  flows: Flow[];
  plume?: {from: P2; to: P2}; // the hot jet: where it starts and ends, and how wide
  core: [number, number]; // where the red light sits (a, r)
  parts: Record<string, Part>;
  view: {azimuth: number; elevation: number; size: number; centre: number; middle: [number, number]}; // size: units across the frame's 1080 px; centre: along the axis
};

/** The open quarter, in degrees round the axis: for a lying machine from straight up (0) to the viewer (90). */
export const CUT: Record<Axis, [number, number]> = {x: [2, 92], y: [-62, 34]};

export const toWorld = (axis: Axis, [a, r, deg]: P3): [number, number, number] => {
  const t = (deg * Math.PI) / 180;
  return axis === 'x' ? [a, r * Math.cos(t), r * Math.sin(t)] : [r * Math.sin(t), a, r * Math.cos(t)];
};

/** A smooth line through points. */
export const smooth = (p: P2[], k = 8): P2[] => {
  const g = (i: number) => p[Math.max(0, Math.min(p.length - 1, i))];
  const out: P2[] = [];
  for (let i = 0; i < p.length - 1; i++)
    for (let s = 0; s < k; s++) {
      const t = s / k;
      const [a, b, c, d] = [g(i - 1), g(i), g(i + 1), g(i + 2)];
      const f = (u: number, v: number, w: number, z: number) => 0.5 * (2 * v + (w - u) * t + (2 * u - 5 * v + 4 * w - z) * t * t + (3 * v - u - 3 * w + z) * t ** 3);
      out.push([f(a[0], b[0], c[0], d[0]), Math.max(0, f(a[1], b[1], c[1], d[1]))]);
    }
  out.push(p[p.length - 1]);
  return out;
};

/** A closed outline turned round the axis from `d0` to `d1` degrees. */
export const revolve = (axis: Axis, outline: P2[], d0: number, d1: number): BufferGeometry => {
  const n = Math.max(8, Math.round((d1 - d0) / 3));
  const v: number[] = [];
  const at = (i: number, k: number) => toWorld(axis, [outline[i % outline.length][0], outline[i % outline.length][1], d0 + ((d1 - d0) * k) / n]);
  for (let k = 0; k < n; k++)
    for (let i = 0; i < outline.length; i++) {
      const [p, q, r, s] = [at(i, k), at(i + 1, k), at(i + 1, k + 1), at(i, k + 1)];
      v.push(...p, ...r, ...q, ...p, ...s, ...r);
    }
  return finish(v, outline, axis);
};
const finish = (v: number[], outline: P2[], axis: Axis): BufferGeometry => {
  let area = 0; // which way the outline runs decides which way its faces look
  for (let i = 0; i < outline.length; i++) {
    const [p, q] = [outline[i], outline[(i + 1) % outline.length]];
    area += p[0] * q[1] - q[0] * p[1];
  }
  const flip = axis === 'x' ? area > 0 : area < 0;
  if (flip) for (let i = 0; i < v.length; i += 9) for (let k = 0; k < 3; k++) [v[i + 3 + k], v[i + 6 + k]] = [v[i + 6 + k], v[i + 3 + k]];
  const keep: number[] = [];
  const [a, b, c] = [new Vector3(), new Vector3(), new Vector3()];
  for (let i = 0; i < v.length; i += 9) { // points on the axis leave triangles with no area
    a.fromArray(v, i);
    b.fromArray(v, i + 3);
    c.fromArray(v, i + 6);
    if (b.sub(a).cross(c.sub(a)).lengthSq() > 1e-14) keep.push(...v.slice(i, i + 9));
  }
  const g = new BufferGeometry();
  g.setAttribute('position', new BufferAttribute(new Float32Array(keep), 3));
  return toCreasedNormals(g, 0.7);
};

/** The flat face where the outline is cut, at `deg`. */
export const cutFace = (axis: Axis, outline: P2[], deg: number): BufferGeometry => {
  const g = new ShapeGeometry(new Shape(outline.map(([a, r]) => new Vector2(a, r))));
  const p = g.getAttribute('position');
  for (let i = 0; i < p.count; i++) p.setXYZ(i, ...toWorld(axis, [p.getX(i), p.getY(i), deg]));
  g.deleteAttribute('uv');
  g.computeVertexNormals();
  return g;
};

/** A tube's wall: the outer line there, the inner one back. */
const wall = (outer: P2[], inner: P2[]): P2[] => [...smooth(outer), ...smooth(inner)];
const arc = (r: number, d0: number, d1: number, n = 28): P2[] => // a half circle round the middle, pole to pole
  Array.from({length: n + 1}, (_, i) => {
    const t = ((d0 + ((d1 - d0) * i) / n) * Math.PI) / 180;
    return [r * Math.sin(t), Math.max(0, r * Math.cos(t))] as P2;
  });

const jet = (): Machine => ({
  axis: 'x',
  shells: [
    {outline: wall([[-1.87, 1.32], [-1.85, 1.39], [-1.74, 1.47], [-1.4, 1.56], [-0.7, 1.6], [0.4, 1.5], [1.55, 1.2]], [[1.55, 1.16], [0.5, 1.33], [-0.6, 1.38], [-1.35, 1.27], [-1.74, 1.24], [-1.84, 1.27]])},
    {outline: wall([[-0.36, 0.82], [0.3, 0.92], [1.2, 0.82], [2.1, 0.56]], [[2.1, 0.52], [1.2, 0.75], [0.3, 0.84], [-0.36, 0.78]]), inner: true},
  ],
  solids: [
    {outline: [...smooth([[-1.42, 0], [-1.28, 0.2], [-1.0, 0.36], [-0.62, 0.42]]), [-0.62, 0.3], [-0.62, 0]]},
    {outline: [[-0.62, 0], ...smooth([[-0.62, 0.3], [0.1, 0.4], [0.75, 0.5], [1.15, 0.48], [1.55, 0.38]]), [1.55, 0]], hot: true},
    {outline: [[1.5, 0], ...smooth([[1.5, 0.44], [1.85, 0.4], [2.4, 0.22], [2.95, 0.0]])]},
  ],
  rings: [
    {a: -0.8, r0: 0.36, r1: 1.33, n: 16, chord: 0.4, twist: 0.85, spins: true},
    ...[-0.16, 0.06, 0.28, 0.5].map((a, k): Ring => ({a, r0: 0.34 + k * 0.03, r1: 0.79 + 0.015 * k, n: 30, chord: 0.11, twist: 0.6, spins: true, hot: k > 1})),
    ...[1.12, 1.36].map((a, k): Ring => ({a, r0: 0.42 - 0.04 * k, r1: 0.71 - 0.07 * k, n: 30, chord: 0.12, twist: -0.6, spins: true, hot: true})),
  ],
  seams: [[-1.0, 1.588], [-0.1, 1.563], [0.75, 1.432]],
  flows: [
    ...[18, 44, 70, 100, 152, 208].map((d, k): Flow => ({pts: [[-7, 1.5 + 0.25 * (k % 2), d], [-3.6, 1.28, d], [-1.8, 1.08, d], [-0.8, 1.07, d + 4], [0.4, 1.13, d + 12], [1.6, 1.0, d + 14], [3.4, 1.02, d + 14], [8.5, 1.5, d + 14]], heat: [2, 3]})),
    ...[26, 50, 78].map((d): Flow => ({pts: [[-7, 0.9, d], [-3.4, 0.82, d], [-1.7, 0.74, d], [-0.8, 0.66, d + 5], [0.1, 0.62, d + 14], [0.95, 0.64, d + 22], [1.6, 0.52, d + 26], [2.4, 0.44, d + 28], [4.4, 0.42, d + 28], [8.5, 0.62, d + 28]], heat: [0.42, 0.56]})),
    ...[12, 62].map((d): Flow => ({pts: [[1.2, 0.6, d], [2.1, 0.46, d + 4], [4, 0.36, d + 6], [8.5, 0.5, d + 6]], heat: [-1, 0], late: true})),
  ],
  plume: {from: [1.95, 0.46], to: [6.6, 0.62]},
  core: [0.95, 0.62],
  parts: {
    fan: {at: [-0.86, 0.98, 40], up: true, left: true, y: 530}, intake: {at: [-1.78, 1.33, 94], up: false, left: false, y: 1180}, compressor: {at: [0.28, 0.74, 34], up: true, left: false, y: 480},
    burner: {at: [0.85, 0.5, 40], up: true, left: false, y: 480}, turbine: {at: [1.22, 0.66, 36], up: true, left: false, y: 480}, exhaust: {at: [2.5, 0.2, 60], up: false, left: true, y: 1160}, casing: {at: [0.3, 1.5, 100], up: false, left: false, y: 1200},
  },
  view: {azimuth: -27, elevation: 21, size: 5.6, centre: 0.48, middle: [550, 812]},
});

const rocket = (): Machine => ({
  axis: 'y',
  shells: [
    {outline: wall([[1.62, 0.72], [0.75, 0.74], [0.3, 0.62], [-0.02, 0.36], [-0.3, 0.46], [-1.0, 0.92], [-2.0, 1.3]], [[-2.0, 1.25], [-1.0, 0.86], [-0.3, 0.39], [-0.02, 0.29], [0.3, 0.52], [0.75, 0.64], [1.62, 0.62]])},
    {outline: [[1.94, 0.82], [1.6, 0.82], [1.6, 0], [1.74, 0], [1.74, 0.6], [1.94, 0.6]], inner: true},
  ],
  solids: [{outline: [[1.94, 0], [1.94, 0.6], [2.06, 0.58], [2.12, 0.34], [2.46, 0.3], [2.46, 0]]}],
  rings: [{a: 1.56, r0: 0.08, r1: 0.5, n: 10, chord: 0.07, twist: 0, spins: false}],
  seams: [[0.9, 0.742], [-0.75, 0.772], [-1.3, 1.075], [-1.7, 1.205]],
  flows: [
    ...[-48, -24, 0, 22].map((d, k): Flow => ({pts: [[2.72 - 0.16 * k, 6, 92], [2.6 - 0.14 * k, 2.2, 86], [2.36 - 0.1 * k, 0.7, 60], [1.95, 0.5, d + 20], [1.3, 0.42, d], [0.6, 0.36, d], [-0.02, 0.15, d], [-0.6, 0.36, d], [-1.6, 0.78, d], [-3.4, 1.0, d], [-6.5, 1.35, d]], heat: [0.46, 0.56]})),
    ...[-36, -10, 14].map((d): Flow => ({pts: [[1.2, 0.18, d], [0.5, 0.16, d], [-0.02, 0.06, d], [-0.8, 0.18, d], [-2, 0.38, d], [-6.5, 0.6, d]], heat: [-1, 0], late: true})),
    ...[0, 1, 2].map((k): Flow => ({pts: [[-1.5 + 0.2 * k, 6, -112], [-1.6 + 0.2 * k, 2.6, -108], [-1.2 + 0.24 * k, 1.26 - 0.12 * k, -96], [-0.5 + 0.1 * k, 0.78, -90], [0.05, 0.5, -84], [0.6, 0.86, -80], [1.5, 0.92, -76]], heat: [2, 3]})),
  ],
  plume: {from: [-0.1, 0.24], to: [-5.4, 1.25]},
  core: [0.9, 0.3],
  parts: {
    pump: {at: [2.3, 0.26, 60], up: true, left: false, y: 0}, injector: {at: [1.67, 0.62, 33], up: true, left: false, y: 0}, chamber: {at: [0.95, 0.69, -64], up: true, left: true, y: 0},
    throat: {at: [-0.02, 0.33, 33], up: true, left: false, y: 0}, nozzle: {at: [-1.35, 1.06, 36], up: true, left: false, y: 0},
  },
  view: {azimuth: -14, elevation: 14, size: 5.7, centre: 0.25, middle: [540, 852]},
});

const earth = (): Machine => {
  const layer = (r1: number, r0: number): P2[] => [...arc(r1, -90, 90), ...arc(r0, 90, -90)];
  return {
    axis: 'y',
    shells: [{outline: layer(2.0, 1.93)}, {outline: layer(1.925, 1.12), inner: true}, {outline: layer(1.115, 0.62), inner: true, hot: true}],
    solids: [{outline: arc(0.6, -90, 90), hot: true, glow: true}],
    rings: [],
    seams: [],
    flows: [
      ...[[-62, 36], [-62, -4], [-62, -44], [34, 30], [34, -12], [34, -48]].map(([face, lat], k): Flow => {
        const at = (r: number, l: number): P3 => [r * Math.sin((l * Math.PI) / 180), r * Math.cos((l * Math.PI) / 180), face + (face < 0 ? 2.5 : -2.5)];
        return {pts: [at(0.66, lat), at(1.1, lat + 5), at(1.55, lat + 7), at(1.82, lat + 16), at(1.72, lat + 27), at(1.4, lat + 27), at(1.18, lat + 19)], heat: [-1.2 + 0.2 * (k % 2), -0.4], width: 1.15};
      }),
    ],
    core: [0, 0.7],
    parts: {
      crust: {at: [1.35, 1.44, 40], up: true, left: false, y: 470}, mantle: {at: [0.75, 1.32, -60], up: true, left: true, y: 440}, core: {at: [-0.2, 0.5, 0], up: false, left: false, y: 1240}, 'outer core': {at: [-0.5, 0.72, 33], up: false, left: false, y: 1240},
    },
    view: {azimuth: -14, elevation: 18, size: 5.0, centre: 0, middle: [540, 850]},
  };
};

const reactor = (): Machine => ({
  axis: 'y',
  shells: [
    {outline: wall([[2.1, 0.0], [2.05, 0.4], [1.75, 0.82], [1.3, 1.0], [0, 1.02], [-1.3, 1.0], [-1.75, 0.82], [-2.05, 0.4], [-2.1, 0.0]], [[-1.96, 0.0], [-1.9, 0.36], [-1.64, 0.72], [-1.25, 0.88], [0, 0.9], [1.25, 0.88], [1.64, 0.72], [1.9, 0.36], [1.96, 0.0]])},
    {outline: [[0.95, 0.74], [-1.2, 0.74], [-1.2, 0.68], [0.95, 0.68]], inner: true},
  ],
  solids: [
    {outline: [[-1.05, 0], [-1.05, 0.66], [-0.95, 0.66], [-0.95, 0]]}, {outline: [[0.75, 0], [0.75, 0.66], [0.83, 0.66], [0.83, 0]]},
    {outline: [[0.83, 0], [0.83, 0.05], [2.35, 0.05], [2.35, 0]]}, {outline: [[2.0, 0], [2.0, 0.3], [2.2, 0.28], [2.2, 0]]},
  ],
  pegs: [{a0: -0.95, a1: 0.79, from: 0.56, n: 16, radius: 0.066}, {a0: -0.95, a1: 0.79, from: 0.36, n: 10, radius: 0.066}, {a0: -0.95, a1: 0.79, from: 0.16, n: 5, radius: 0.066}],
  rings: [],
  seams: [[1.3, 1.006], [0.45, 1.024], [-0.45, 1.024], [-1.3, 1.006]],
  flows: [
    ...[-52, -22, 8, 28].map((d): Flow => ({pts: [[1.0, 5.5, d - 70], [0.95, 2.4, d - 52], [0.8, 1.1, d - 34], [0.4, 0.81, d - 12], [-0.6, 0.81, d], [-1.35, 0.7, d], [-1.5, 0.36, d], [-1.0, 0.3, d], [0, 0.34, d], [0.9, 0.34, d], [1.35, 0.5, d + 20], [1.45, 1.1, d + 50], [1.6, 2.4, d + 70], [1.9, 5.5, d + 82]], heat: [0.5, 0.66]})),
    ...[-40, -8, 18].map((d, k): Flow => ({pts: [[-0.9, 0.22 + 0.1 * k, d], [0, 0.22 + 0.1 * k, d], [0.85, 0.24 + 0.1 * k, d], [1.4, 0.6, d + 24], [1.6, 2.4, d + 70], [1.9, 5.5, d + 84]], heat: [-1, 0], late: true})),
  ],
  core: [-0.1, 0.45],
  parts: {
    'control rod': {at: [1.3, 0.05, 20], up: true, left: false, y: 430}, vessel: {at: [-1.1, 0.96, 35], up: true, left: false, y: 0}, rods: {at: [-0.35, 0.6, -40], up: true, left: true, y: 0}, core: {at: [0.1, 0.6, 24], up: true, left: false, y: 0}, water: {at: [-1.42, 0.66, -50], up: true, left: true, y: 0},
  },
  view: {azimuth: -14, elevation: 16, size: 5.2, centre: 0.1, middle: [540, 852]},
});

const volcano = (): Machine => ({
  axis: 'y',
  shells: [
    {outline: [...smooth([[-0.55, 2.2], [-0.2, 1.6], [0.45, 1.0], [1.15, 0.5], [1.5, 0.34]]), ...smooth([[1.42, 0.24], [1.1, 0.14], [0.2, 0.13], [-0.55, 0.14]])]},
    {outline: [...smooth([[-0.56, 2.2], [-0.56, 0.14], [-0.9, 0.16]]), ...smooth([[-1.05, 0.6], [-1.35, 0.95], [-1.7, 0.75], [-1.82, 0.0]]), [-2.0, 0], [-2.0, 2.2]], inner: true},
  ],
  solids: [{outline: [...smooth([[-1.8, 0], [-1.68, 0.72], [-1.35, 0.9], [-1.06, 0.56], [-0.94, 0.1]]), [-0.9, 0]], hot: true, glow: true}],
  rings: [],
  seams: [],
  flows: [
    ...[-44, -12, 18].map((d, k): Flow => ({pts: [[-1.6, 0.3, d], [-1.2, 0.5 - 0.1 * k, d], [-0.9, 0.12, d], [0.2, 0.08, d], [1.2, 0.1, d], [1.9, 0.2, d + 30 * k - 30], [2.2 - 0.08 * k, 0.5, d + 60 * k - 60], [2.22 - 0.1 * k, 0.95, d + 70 * k - 70], [1.8, 1.35, d + 75 * k - 75], [1.2, 1.6, d + 78 * k - 78]], heat: [0.0, 0.3]})),
    ...[-82, -108, 52, 78].map((d): Flow => ({pts: [[1.45, 0.16, d], [1.62, 0.34, d], [1.2, 0.56, d], [0.5, 1.03, d], [-0.1, 1.6, d], [-0.45, 2.2, d]], heat: [-0.5, 0.2], late: true})),
  ],
  plume: {from: [1.3, 0.16], to: [2.45, 0.36]},
  core: [-1.3, 0.5],
  parts: {
    crater: {at: [1.46, 0.3, 40], up: true, left: false, y: 0}, vent: {at: [0.55, 0.13, -50], up: true, left: true, y: 0}, magma: {at: [-1.3, 0.78, 8], up: false, left: false, y: 1270}, chamber: {at: [-1.3, 0.78, 8], up: false, left: false, y: 1270}, crust: {at: [-0.9, 1.9, 36], up: false, left: false, y: 1270},
  },
  view: {azimuth: -14, elevation: 16, size: 5.25, centre: -0.2, middle: [540, 905]},
});

export const MACHINES: Record<string, () => Machine> = {jet, rocket, earth, reactor, volcano};
