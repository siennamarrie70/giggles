// Math Space's landscape and its ball, as plain maths (no drawing here), so the plan and the picture agree exactly:
// the surface is a sum of smooth bumps, and the ball really rolls on it (gravity down the slope, a little friction),
// from the hillside it drops on to the lowest point, swinging up the far wall once before it settles.

export type Bump = {x: number; z: number; a: number; s: number}; // centre, height (negative = a dip), width
export type Shape = 'valley' | 'well' | 'bowl';
export const SHAPES: Shape[] = ['valley', 'well', 'bowl'];

const rand = (seed: number) => {
  let t = seed >>> 0;
  return () => {
    t = (t + 0x6d2b79f5) >>> 0;
    let r = Math.imul(t ^ (t >>> 15), 1 | t);
    r ^= r + Math.imul(r ^ (r >>> 7), 61 | r);
    return ((r ^ (r >>> 14)) >>> 0) / 4294967296;
  };
};

/** The bumps of a shape. `seed` moves the hills a little, so no two videos have the same landscape. */
export const bumpsOf = (shape: Shape, seed: number): Bump[] => {
  const r = rand(seed);
  const j = (v: number, by: number) => v + (r() * 2 - 1) * by;
  if (shape === 'well') return [{x: 0, z: 0, a: -2.8, s: 2.2}];
  if (shape === 'bowl') return [{x: 0, z: 0, a: -2.4, s: 3.6}, {x: j(-3.2, 0.4), z: j(-3.6, 0.4), a: 0.5, s: 1.6}];
  // hills all around and one deep valley a little off centre (your reference)
  return [
    {x: j(0.5, 0.3), z: j(0.6, 0.3), a: -2.6, s: 1.9},
    {x: j(-3.1, 0.35), z: j(-2.5, 0.35), a: j(1.7, 0.2), s: 1.45},
    {x: j(2.8, 0.35), z: j(-3.1, 0.35), a: j(1.45, 0.2), s: 1.35},
    {x: j(3.7, 0.35), z: j(2.6, 0.35), a: j(1.2, 0.2), s: 1.3},
    {x: j(-3.5, 0.35), z: j(2.5, 0.35), a: j(1.1, 0.2), s: 1.4},
    {x: j(-0.3, 0.35), z: j(-5.2, 0.35), a: j(1.0, 0.15), s: 1.6},
    {x: j(0.6, 0.35), z: j(4.8, 0.35), a: j(0.8, 0.15), s: 1.5},
  ];
};

export type Terrain = {
  bumps: Bump[];
  h: (x: number, z: number) => number;
  grad: (x: number, z: number) => [number, number];
  low: [number, number]; // the lowest point
  lowH: number;
  highH: number;
};

export const terrainOf = (bumps: Bump[]): Terrain => {
  const h = (x: number, z: number) => {
    let v = 0;
    for (const b of bumps) v += b.a * Math.exp(-((x - b.x) ** 2 + (z - b.z) ** 2) / (b.s * b.s));
    return v;
  };
  const grad = (x: number, z: number): [number, number] => {
    let gx = 0;
    let gz = 0;
    for (const b of bumps) {
      const e = b.a * Math.exp(-((x - b.x) ** 2 + (z - b.z) ** 2) / (b.s * b.s));
      gx += (-2 * (x - b.x) * e) / (b.s * b.s);
      gz += (-2 * (z - b.z) * e) / (b.s * b.s);
    }
    return [gx, gz];
  };
  // the lowest point: start at the deepest dip's centre and walk downhill to the exact bottom
  const deepest = [...bumps].sort((a, b) => a.a - b.a)[0];
  let p: [number, number] = [deepest.x, deepest.z];
  for (let k = 0; k < 4000; k++) {
    const g = grad(p[0], p[1]);
    p = [p[0] - 0.02 * g[0], p[1] - 0.02 * g[1]];
  }
  let highH = 0;
  for (let x = -8; x <= 8; x += 0.25) for (let z = -8; z <= 8; z += 0.25) highH = Math.max(highH, h(x, z));
  return {bumps, h, grad, low: p, lowH: h(p[0], p[1]), highH};
};

export const G = 9; // gravity along the slope (world units / s^2)
// friction, as a damping ratio of the valley's own swing: little on the way down, so it swings well up the far wall;
// more once it turns back there, so it rolls back and settles instead of rocking to and fro
export const RATIO_DOWN = 0.17;
export const RATIO_BACK = 0.75;
const DT = 1 / 240;
const STILL = 0.04; // world units: closer than this to its resting place, the ball reads as still

export type Roll = {
  path: [number, number][]; // the ball's place every DT seconds, from the drop to rest
  dt: number;
  turnS: number; // seconds until it turns back at the top of the far wall
  restS: number; // seconds until it has settled (it never strays more than STILL from its resting place after)
  climb: number; // how far it swung up the far wall past the bottom (world units, along the ground)
  rise: number; // how far up the far wall that is (world units, height)
};

/** The ball let go at `from` with no speed: where it rolls, until it has settled at the bottom. */
export const roll = (t: Terrain, from: [number, number]): Roll => {
  const e = 0.05;
  const [lx, lz] = t.low;
  const k = (t.h(lx + e, lz) + t.h(lx - e, lz) + t.h(lx, lz + e) + t.h(lx, lz - e) - 4 * t.h(lx, lz)) / (2 * e * e);
  const omega = Math.sqrt(G * Math.max(0.05, k));
  let q: [number, number] = [...from];
  let v: [number, number] = [0, 0];
  const path: [number, number][] = [[...q]];
  const dir0 = [lx - from[0], lz - from[1]];
  const n0 = Math.hypot(dir0[0], dir0[1]) || 1;
  // down the hillside, then up the far wall (climbing), then it turns back at the top of its swing
  let phase: 'down' | 'up' | 'back' = 'down';
  let turned = 0;
  let climb = 0;
  let rise = 0;
  let hq = t.h(q[0], q[1]);
  const h0 = hq;
  for (let n = 1; n <= 10 / DT; n++) {
    const damping = 2 * (phase === 'back' ? RATIO_BACK : RATIO_DOWN) * omega;
    const g = t.grad(q[0], q[1]);
    v = [v[0] + (-G * g[0] - damping * v[0]) * DT, v[1] + (-G * g[1] - damping * v[1]) * DT];
    q = [q[0] + v[0] * DT, q[1] + v[1] * DT];
    path.push([...q]);
    const hn = t.h(q[0], q[1]);
    if (phase === 'down' && hn > hq && h0 - hq > 0.5 * (h0 - t.lowH)) phase = 'up';
    else if (phase === 'up') {
      climb = Math.max(climb, ((q[0] - lx) * dir0[0] + (q[1] - lz) * dir0[1]) / n0);
      rise = Math.max(rise, hn - t.lowH);
      if (hn < hq) {
        phase = 'back';
        turned = n;
      }
    }
    hq = hn;
  }
  const end = path[path.length - 1];
  let last = path.length - 1;
  while (last > 0 && Math.hypot(path[last][0] - end[0], path[last][1] - end[1]) < STILL) last--;
  return {path: path.slice(0, last + 2), dt: DT, turnS: turned * DT, restS: (last + 1) * DT, climb, rise};
};

/** Where the ball is `s` seconds after it lands (it stays at its resting place after). */
export const ballAt = (r: Roll, s: number): [number, number] => {
  const i = Math.min(r.path.length - 1, Math.max(0, s / r.dt));
  const a = Math.floor(i);
  const b = Math.min(r.path.length - 1, a + 1);
  const f = i - a;
  return [r.path[a][0] + (r.path[b][0] - r.path[a][0]) * f, r.path[a][1] + (r.path[b][1] - r.path[a][1]) * f];
};

/** Is the ground point (x, z) seen from `eye`, or hidden behind a hill? */
export const seen = (t: Terrain, eye: [number, number, number], x: number, z: number, lift = 0.25): boolean => {
  const p: [number, number, number] = [x, t.h(x, z) + lift, z];
  for (let k = 1; k < 60; k++) {
    const u = k / 60;
    const qx = p[0] + (eye[0] - p[0]) * u;
    const qy = p[1] + (eye[1] - p[1]) * u;
    const qz = p[2] + (eye[2] - p[2]) * u;
    if (t.h(qx, qz) > qy) return false;
  }
  return true;
};

/** The hillside to drop the ball on: one from which it rolls the steepest way into the lowest point, a good long way,
 * swinging visibly up the far wall, with all of its path in view of the final camera. */
export const dropPoint = (
  t: Terrain,
  eye: [number, number, number],
  screen: (p: [number, number, number]) => [number, number] = () => [540, 900], // where a point lands on the frame (px)
  fits: (p: [number, number, number]) => boolean = () => true, // is the drop well inside the frame, whenever it's seen?
): {from: [number, number]; roll: Roll; score: number} => {
  const lowOn = screen([t.low[0], t.lowH, t.low[1]]);
  let best: {from: [number, number]; roll: Roll; score: number} | null = null;
  const [lx, lz] = t.low;
  for (let ring = 1.6; ring <= 4.2; ring += 0.3) {
    for (let deg = 0; deg < 360; deg += 12) {
      const a = (deg * Math.PI) / 180;
      const from: [number, number] = [lx + ring * Math.cos(a), lz + ring * Math.sin(a)];
      const rise = t.h(from[0], from[1]) - t.lowH;
      if (rise < 0.9) continue;
      const r = roll(t, from);
      const end = r.path[r.path.length - 1];
      if (Math.hypot(end[0] - lx, end[1] - lz) > 0.1) continue; // it must end in the lowest point
      let length = 0;
      let hidden = 0;
      const step = Math.max(1, Math.floor(r.path.length / 120));
      for (let i = step; i < r.path.length; i += step) {
        length += Math.hypot(r.path[i][0] - r.path[i - step][0], r.path[i][1] - r.path[i - step][1]);
        if (!seen(t, eye, r.path[i][0], r.path[i][1], 0.08)) hidden++;
      }
      // how much it bends on its way down (a sharp kink reads as wrong; your reference curves gently)
      let bend = 0;
      let heading: number | null = null;
      const upto = Math.max(2, Math.round(r.turnS / r.dt));
      for (let i = 24; i < upto; i += 24) {
        const dx = r.path[i][0] - r.path[i - 24][0];
        const dz = r.path[i][1] - r.path[i - 24][1];
        if (Math.hypot(dx, dz) < 1e-3) continue;
        const a = Math.atan2(dz, dx);
        if (heading !== null) bend += Math.abs(Math.atan2(Math.sin(a - heading), Math.cos(a - heading)));
        heading = a;
      }
      if (!seen(t, eye, from[0], from[1], 0.5)) hidden += 8;
      const on = screen([from[0], t.h(from[0], from[1]), from[1]]);
      if (!fits([from[0], t.h(from[0], from[1]), from[1]])) continue; // it must drop in plain view
      // on the frame: a diagonal run reads better than one straight down, and the swing must be big enough to see
      const across = Math.min(1, Math.abs(on[0] - lowOn[0]) / 260);
      const down = Math.min(1, Math.max(0, lowOn[1] - on[1]) / 320); // it starts higher up the frame and rolls down it
      const top = ballAt(r, r.turnS);
      const turnOn = screen([top[0], t.h(top[0], top[1]), top[1]]);
      const swingPx = Math.min(1, Math.hypot(turnOn[0] - lowOn[0], turnOn[1] - lowOn[1]) / 110);
      const swing = Math.min(r.rise, 1.2);
      // it rolls toward the camera: dropped on the far side of the valley, its whole path faces the viewer
      const toEye = [eye[0] - lx, eye[2] - lz];
      const far = -((from[0] - lx) * toEye[0] + (from[1] - lz) * toEye[1]) / (Math.hypot(toEye[0], toEye[1]) * ring);
      const score = 0.5 * far + 1.5 * across + 2 * down + 2 * swingPx + Math.min(length, 9) + 3 * swing + 0.8 * Math.min(rise, 2.5) - 6 * hidden - 2 * Math.max(0, r.turnS - 2.8) - Math.max(0, r.restS - 4.5) - 3 * Math.max(0, bend - 0.7);
      if (!best || score > best.score) best = {from, roll: r, score};
    }
  }
  if (!best) {
    const from: [number, number] = [lx + 2.4, lz - 2.4];
    return {from, roll: roll(t, from), score: -99};
  }
  return best;
};
