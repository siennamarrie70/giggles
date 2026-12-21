// The Earth as a globe: it spins and slams to a stop with a stopwatch round it; people at the pole and the equator;
// it starts again and its seas run on into the coasts.
import React, {useMemo} from 'react';
import {CatmullRomCurve3, MeshStandardMaterial, TubeGeometry, Vector3} from 'three';
import type {V3} from '../../../kit/blocks';
import {project} from '../../../kit/camera';
import {clamp, easeInOutSine, easeOutCubic, mix} from '../../../kit/ease';
import {H, W} from '../../../kit/safe';
import {springAt} from '../../../kit/spring';
import {around, facing, Globe, place} from '../globe';
import {between, Flow, Line, Person, Point, SHRUG, STANDING, THROWN} from '../pieces';
import {C, S} from '../stage';
import {brake, Cue, jerk, move, rad, SceneDef, view} from './core';

// --- spinning, then stopped ---------------------------------------------------------------------------------------------

const TILT = -14; // degrees: the north pole leans to the right
const loop = (lat: number, r: number, seed: number, width = 1): Line => ({pts: Array.from({length: 48}, (_, k) => around(k * 7.5, lat, r)), closed: true, scale: 2.9, seed, width});
/** Round the globe's face, then straight on from where it lets go. */
const letGo = (lat: number, from: number, off: number, far: number, seed: number, width = 1): Line => {
  const hug = Array.from({length: 14}, (_, k) => around(mix(from, off, k / 13), lat, 1.07));
  const [p, q] = [hug[12], hug[13]];
  const d = [q[0] - p[0], q[1] - p[1], q[2] - p[2]];
  const l = Math.hypot(...d);
  return {pts: [...hug, ...Array.from({length: 7}, (_, k) => q.map((v, i) => v + (d[i] / l) * far * ((k + 1) / 7)) as V3)], scale: 2.9, seed, width, heat: [0.4, 0.75]};
};
const LOOPS = [loop(46, 1.07, 1, 0.8), loop(24, 1.07, 2), loop(0, 1.07, 3, 1.25), loop(-24, 1.07, 4), loop(-46, 1.07, 5, 0.8)];
const OFFS = [
  letGo(56, -60, 22, 2.2, 1, 0.9), letGo(38, -70, 34, 2.4, 2), letGo(19, -66, 20, 2.6, 3, 1.15), letGo(0, -74, 40, 2.6, 4, 1.4), letGo(-19, -64, 26, 2.5, 5, 1.15), letGo(-38, -70, 36, 2.4, 6),
  letGo(-56, -58, 20, 2.2, 7, 0.9),
];
const SPIN = 2.6 * rad;

export const spinStop: SceneDef = {
  needs: ['stop'],
  orbit: move(view([0.02, 0, 0], 3.2, -10, 12, 872), view([0.04, 0, 0], 3.0, 4, 9, 862)),
  spots: () => ({globe: [0, 0, 1], second: [1.02, 0.62, 0]}),
  sides: {globe: {up: false, left: false, y: 1270}, second: {up: true, left: true, y: 470}},
  Body: ({w, q}) => {
    const turn = facing(-62) + brake(w, q.b.stop, SPIN) - SPIN * q.b.stop;
    const gone = clamp((w - q.b.stop) / 9);
    return (
      <group rotation={[0, 0, TILT * rad]}>
        <Globe turn={turn} />
        {gone < 1 && LOOPS.map((l, k) => <Flow key={k} line={l} head={1} tail={gone ? gone * 1.01 : -1} run={w * 2.2} tip={false} />)}
        {OFFS.map((l, k) => {
          const t = w - q.b.stop - (k % 3);
          return <Flow key={k} line={l} head={easeOutCubic(clamp(t / 17))} tail={clamp((t - 9) / 34) ** 1.2 * 0.52} run={w * 2.2} />;
        })}
      </group>
    );
  },
  Over: ({f, q, o}) => { // a stopwatch round it: one turn of the ring is the one second
    const from = q.b.ring ?? q.b.stop + 24;
    const to = q.b.second ?? from + 16;
    if (f < from - 6) return null;
    const [cx, cy] = project([0, 0, 0], o);
    const r = 1.2 * (W / 3.0);
    const t = clamp((f - from) / Math.max(1, to - from));
    const a = t * 2 * Math.PI;
    const end: [number, number] = [cx + r * Math.sin(a), cy - r * Math.cos(a)];
    const show = springAt(f, from - 6, 30, 'snap');
    return (
      <svg width={W} height={H} style={{position: 'absolute', filter: 'drop-shadow(0 1px 3px rgba(2,20,48,0.5))'}}>
        {Array.from({length: 60}, (_, k) => {
          const [s, c] = [Math.sin(k * 6 * rad), Math.cos(k * 6 * rad)];
          const len = (k % 5 ? 10 : 22) * show;
          return <line key={k} x1={cx + r * s} y1={cy - r * c} x2={cx + (r + len) * s} y2={cy - (r + len) * c} stroke={C.ink} strokeWidth={k % 5 ? 2 : 3.6} opacity={k / 60 <= t ? 1 : 0.45} />;
        })}
        {t >= 1 && <circle cx={cx} cy={cy} r={r} fill="none" stroke={C.ink} strokeWidth={6} />}
        {t > 0 && t < 1 && <path d={`M ${cx} ${cy - r} A ${r} ${r} 0 ${a > Math.PI ? 1 : 0} 1 ${end[0]} ${end[1]}`} fill="none" stroke={C.ink} strokeWidth={6} strokeLinecap="round" />}
        {t > 0 && t < 1 && <circle cx={end[0]} cy={end[1]} r={11} fill={C.ink} />}
      </svg>
    );
  },
  reach: 1.6,
};

// --- people at the pole and the equator -----------------------------------------------------------------------------------

const [EQ, FOLK] = [58, 0.4]; // where the one at the equator stands (degrees from the front, to the right); how tall they are
const LATS = [0, 28, 54];
const SPEEDS: Line[] = LATS.map((lat, k) => ({
  pts: Array.from({length: 26}, (_, i) => around(mix(-72, k ? 46 : 34, i / 25), lat, 1.05)), scale: 2.9, seed: k, width: [1.6, 1.15, 0.75][k], heat: k ? [2, 3] : [0.35, 0.95],
}));
/** How fast the ground goes east at three latitudes, as arrows. `on` 0-1: drawn; `gone` 0-1: let go. */
const Speeds: React.FC<{w: number; on: (k: number) => number; gone?: number; from: number}> = ({w, on, gone = 0, from}) => (
  <>
    {SPEEDS.map((l, k) => {
      const [a, b] = [l.pts[24], l.pts[25]];
      const head = on(k);
      return (
        <React.Fragment key={k}>
          <Flow line={l} head={gone ? 1 : head} tail={gone ? gone : -1} run={w * 2.2 * Math.cos(LATS[k] * rad)} />
          <Point at={b.map((v, i) => v + (v - a[i])) as V3} dir={b.map((v, i) => v - a[i]) as V3} size={[0.15, 0.11, 0.07][k]} hot={k ? 0 : 1} show={(from < 0 ? 1 : springAt(w, from + k * 4, 30, 'pop')) * (1 - gone)} />
        </React.Fragment>
      );
    })}
  </>
);
const flung = (p: V3, off: number): V3 => [p[0] + off * 0.44, p[1] + off * 0.14, p[2] - off * 0.3];
/** One at the pole, one at the equator (`angle`: degrees from the front, to the right), who rides with the ground;
 * `off` 0-1, how far he has been thrown. */
const Folk: React.FC<{w: number; shrug: number; off: number; angle: number}> = ({w, shrug, off, angle}) => {
  const p = around(angle, 0, 1.015);
  return (
    <>
      <Person at={[0, 1.016, 0]} tall={FOLK} pose={between({...STANDING, yaw: 0.15, look: 0.3 * Math.sin(w * 0.05)}, {...SHRUG, yaw: 0.15}, shrug)} />
      <group position={flung(p, off)} rotation={[0, angle * rad, 0]}>
        <group rotation={[Math.PI / 2, 0, 0]}>
          <Person
            at={[0, 0, 0]} tall={FOLK} mid turn={[0, 0, -0.9 * off]}
            pose={between({...STANDING, yaw: Math.PI / 2, stride: 0.2, left: {up: 0.4, out: 0.5, bend: 0.4}, right: {up: 0.2, out: 0.6, bend: 0.4}}, {...THROWN, yaw: Math.PI / 2}, clamp(off * 1.4))}
          />
        </group>
      </group>
    </>
  );
};
const folkSpots = (angle: number, off = 0): Record<string, V3> => {
  const [x, y, z] = flung(around(angle, 0, 1.2), off);
  return {pole: [-0.05, 1.28, 0], equator: [x, y - 0.02, z]};
};
const FOLK_SIDES = {pole: {up: true, left: true}, equator: {up: false, left: false, y: 1234}};
const [RIDES, GLIDES] = [0.62, 0.42]; // degrees a frame the ground goes with him
const flungAt = (w: number, q: Cue) => 1 - Math.exp(-Math.max(0, w - q.b.stop) / 14);
const glideAt = (w: number, q: Cue) => EQ - GLIDES * (q.restAt - EASED - w);
const EASED = 9; // the scene's own time stops this much before the hold
const THROW: Line[] = [-0.07, 0.02, 0.1].map((dy, k) => {
  const p = around(EQ, 0, 1.2);
  return {pts: Array.from({length: 12}, (_, i) => flung([p[0] - 0.16, p[1] + dy, p[2]], i / 11)), scale: 2.6, seed: k + 5, width: 1, heat: [0.1, 0.6]};
});

export const poles: SceneDef = {
  needs: ['stop'],
  orbit: move(view([0.22, 0.2, 0], 3.2, -13, 25, 895), view([0.28, 0.2, 0], 3.0, 2, 21, 890)),
  spots: (f, q) => folkSpots(EQ, flungAt(Math.min(f, q.restAt), q)),
  sides: FOLK_SIDES,
  Body: ({w, q}) => {
    const d = Math.max(0, w - q.b.stop);
    return (
      <>
        <Globe turn={facing(-62) + brake(w, q.b.stop, RIDES * rad)} />
        {d < 10 && <Speeds w={w} from={-1} on={(k) => easeOutCubic(clamp((w + 14 - k * 3) / 22))} gone={clamp(d / 9)} />}
        <Folk w={w} angle={EQ - RIDES * Math.max(0, q.b.stop - w)} off={flungAt(w, q)} shrug={springAt(w, q.b.shrug ?? q.b.stop + 22, 30, 'soft')} />
        {THROW.map((l, k) => <Flow key={k} line={l} head={easeOutCubic(clamp((d - 1 - k) / 16)) * 0.97} tail={clamp((d - 8) / 40) * 0.2} run={w * 2.4} />)}
      </>
    );
  },
  reach: 1.9,
};

export const choice: SceneDef = {
  needs: [],
  orbit: move(view([0.14, 0.2, 0], 3.35, 14, 17, 900), view([0.2, 0.2, 0], 3.0, 0, 21, 890)),
  spots: (f, q) => folkSpots(glideAt(Math.min(f, q.restAt - EASED), q)),
  sides: FOLK_SIDES,
  Body: ({w, q}) => (
    <>
      <Globe turn={facing(-30) + GLIDES * rad * w} />
      <Speeds w={w} from={23} on={(k) => easeOutCubic(clamp((w + 2 - k * 4) / 26))} />
      <Folk w={w} angle={glideAt(w, q)} off={0} shrug={0} />
    </>
  ),
  reach: 1.9,
};

// --- it starts again, and its seas run on ------------------------------------------------------------------------------------

const WEST: [number, number][] = [ // the Americas' west coast: latitude, longitude
  [-48, -74.5], [-38, -73.5], [-28, -71], [-18, -70.8], [-12, -77], [-5, -81], [1, -80], [8, -83], [14, -92.5], [17, -101], [23, -107], [28, -114.5], [34, -120], [41, -124.3], [48, -124.8], [54, -131], [59, -139],
];
const coast = (lat: number) => {
  const k = Math.max(1, WEST.findIndex((p) => p[0] >= lat));
  const [a, b] = [WEST[k - 1], WEST[k]];
  return mix(a[1], b[1], clamp((lat - a[0]) / (b[0] - a[0])));
};
const SLOSH: Line[] = [-44, -34, -24, -14, -4, 6, 16, 26, 35, 44, 52].map((lat, k): Line => ({
  pts: Array.from({length: 24}, (_, i) => place(mix(-196 + 9 * Math.sin(k * 2.1), coast(lat) - 1.5, i / 23), lat + 1.6 * Math.sin(i * 0.5 + k), 1.028)), scale: 2.8, seed: k, width: 1.05, heat: [0.55, 0.98],
}));
const SHORE: Line = {pts: WEST.map(([lat, lon]) => place(lon + 0.8, lat, 1.034)), scale: 2.8, width: 2.1, heat: [-1, -0.5], seed: 3};
const SWELL = new MeshStandardMaterial({color: S.foam, roughness: 0.6});
/** One long wave lying north to south, `t` 0-1 of its way to the coast. */
const Crest: React.FC<{t: number; size: number}> = ({t, size}) => {
  const g = useMemo(() => {
    const pts = Array.from({length: 34}, (_, i) => {
      const lat = mix(-46, 56, i / 33);
      return new Vector3(...place(mix(-182, coast(lat) - 2, t) + 2.2 * Math.sin(i * 0.8 + t * 5) * (1 - t), lat, 1 + 0.012 * Math.sin((i / 33) * Math.PI)));
    });
    return new TubeGeometry(new CatmullRomCurve3(pts, false, 'centripetal'), 120, size, 10);
  }, [t, size]);
  return <mesh geometry={g} material={SWELL} castShadow receiveShadow />;
};
const sloshTurn = (w: number, q: Cue) => facing(-104) + jerk(w, q.b.go, 0.13 * rad);

export const slosh: SceneDef = {
  needs: ['go', 'hit'],
  orbit: move(view([0, 0.02, 0], 2.95, -8, 12, 880), view([0.03, 0.02, 0], 2.6, 6, 8, 868)),
  spots: (f, q) => {
    const t = sloshTurn(Math.min(f, q.restAt), q);
    const at = (lon: number, lat: number): V3 => {
      const [x, y, z] = place(lon, lat, 1.03);
      return [x * Math.cos(t) + z * Math.sin(t), y, -x * Math.sin(t) + z * Math.cos(t)];
    };
    return {ocean: at(-140, 8), coast: at(-118, 33)};
  },
  sides: {ocean: {up: false, left: true, y: 1234}, coast: {up: true, left: false, y: 432}},
  Body: ({w, q}) => {
    const way = clamp((w - q.b.go - 6) / Math.max(10, q.b.hit - q.b.go - 4));
    return (
      <group rotation={[0, sloshTurn(w, q), 0]}>
        <Globe turn={0} />
        {SLOSH.map((l, k) => <Flow key={k} line={l} head={easeInOutSine(clamp(way * 1.18 - (k % 4) * 0.05))} run={w * 1.9} />)}
        {[0, 0.2, 0.4].map((d, k) => {
          const t = clamp((way * 1.4 - d) / (1.4 - d));
          return t > 0.02 ? <Crest key={k} t={Math.round(Math.min(t, 1 - k * 0.07) * 200) / 200} size={mix(0.012, 0.03 - k * 0.006, Math.round(t * 40) / 40)} /> : null;
        })}
        <Flow line={SHORE} head={clamp((w - q.b.hit + 2) / 10)} run={w} tip={false} />
      </group>
    );
  },
  reach: 1.6,
};
