// A street cut out of the ground like a slice of cake: it slams to a stop and what stands on it doesn't; people and
// cars fly on to the east; a wall of air comes through a town; a tornado tears the asphalt off; the place you stood
// falls behind.
import React, {useMemo} from 'react';
import {BufferGeometry, Color, DoubleSide, Float32BufferAttribute, MeshBasicMaterial, ShaderMaterial} from 'three';
import type {Block, V3} from '../../../kit/blocks';
import {project} from '../../../kit/camera';
import {clamp, easeInOutSine, easeOutCubic, mix} from '../../../kit/ease';
import {seeded} from '../../../kit/random';
import {BACK, between, box, building, CAR, Clay, Flow, ground, Line, Person, STANDING, THROWN, tree, VAN} from '../pieces';
import {C, S} from '../stage';
import {Cue, move, SceneDef, view} from './core';

// --- the ground stops -----------------------------------------------------------------------------------------------------

const ROW: Block[] = [
  ...building('house', -2.9, -1.45, 0.95), ...building('shop', 0.35, -1.5, 0.95), ...building('house', 3.5, -1.45, 0.95), ...tree(-1.25, -0.55, 1.1), ...tree(1.95, -0.6, 1), ...tree(5.1, -0.8, 1.2), ...tree(-4.6, -0.7, 1.1),
];
const SLAM_GROUND = ground(-8, 8, 1.75);
/** How far what stood on it has slid on. */
const slid = (w: number, q: Cue) => 1.75 * (1 - Math.exp(-Math.max(0, w - q.b.stop) / 30));
const UNDER: Line[] = [-0.62, -0.92, -1.22].map((y, k) => ({pts: [-9, -3, 3, 9].map((x) => [x, y, 2.83] as V3), scale: 4.6, seed: k, width: 1.2}));
const WAKE: Line[] = [[0.28, 1.62], [0.72, 1.46], [1.08, 1.58]].map(([y, z], k) => ({pts: [-5.5, -3.5, -1.5, 0.2].map((x) => [x, y, z] as V3), scale: 4.2, seed: k + 3, width: 0.9, heat: [0.5, 1]}));

export const slam: SceneDef = {
  needs: ['stop'],
  orbit: move(view([0.15, 0.62, 1.1], 5.3, -30, 13, 850), view([0.5, 0.62, 1.1], 4.7, -18, 10, 860)),
  spots: (f, q) => ({ground: [0.2, -0.28, 2.82], feet: [slid(Math.min(f, q.restAt), q), 0.1, 1.5]}),
  sides: {ground: {up: false, left: false, y: 1262}, feet: {up: false, left: true, y: 1262}},
  Body: ({w, q}) => {
    const hit = w < q.b.stop ? 0 : 0.72 + 0.28 * Math.exp(-(w - q.b.stop) / 9);
    const s = slid(w, q);
    const t = clamp((w - q.b.stop) / 34);
    const tip = easeOutCubic(t);
    const red = useMemo(() => new MeshBasicMaterial({color: C.hot, toneMapped: false}), []);
    red.color.set(S.rock).lerp(new Color(C.hot), hit);
    return (
      <>
        <Clay blocks={SLAM_GROUND} />
        <Clay blocks={ROW} tones={BACK} />
        {hit > 0.02 && <mesh position={[0, -1.1, 2.815]} material={red}><planeGeometry args={[16, 1.3]} /></mesh>}
        {UNDER.map((l, k) => <Flow key={k} line={l} head={w < q.b.stop ? 1 : 0} run={w * 5} tip={false} />)}
        <Person at={[s * 1.05, 0.02 + 0.34 * tip, 1.5]} tall={1.35} mid turn={[0, 0, -0.95 * tip]} pose={between({...STANDING, yaw: 1.25, look: -0.25}, {...THROWN, yaw: 1.25}, easeOutCubic(clamp(t * 1.6)))} />
        <group position={[-2.75 + s, 0.02 + 0.1 * tip, 1.0]} rotation={[0, 0, -0.16 * tip]}><Clay blocks={VAN} /></group>
        {WAKE.map((l, k) => <group key={k} position={[s * 1.05 - 0.2, 0.28 * tip, 0]}><Flow line={l} head={easeOutCubic(clamp((w - q.b.stop - 3 - k * 2) / 14))} tail={0.4} run={w * 3} /></group>)}
      </>
    );
  },
  reach: 5.5, shade: 1250,
  scroll: (w, q) => (w < q.b.stop ? [w * 30, 30] : [q.b.stop * 30, 0]),
};

// --- everyone flies on --------------------------------------------------------------------------------------------------------

const FLY_ROW: Block[] = [
  ...building('office', -4.6, -1.5, 0.92), ...building('house', -1.9, -1.55, 0.95), ...building('shop', 0.9, -1.55, 0.95), ...building('office', 4.1, -1.5, 1.05), ...tree(-3.15, -0.45), ...tree(-0.6, -0.4, 0.9), ...tree(2.45, -0.45), ...tree(5.6, -0.4, 0.9),
];
const FLY_GROUND = ground(-6.2, 6.2, 0.95);
type Flyer = {from: V3; to: V3; roll: number; what: 'person' | 'van' | 'car'; seed: number; size: number};
const FLYERS: Flyer[] = [
  {from: [-3.0, 0, 2.0], to: [0.75, 2.35, 2.5], roll: -1.2, what: 'person', seed: 1, size: 2.0}, {from: [-1.1, 0, 0.75], to: [2.75, 0.8, 0.9], roll: -0.24, what: 'van', seed: 3, size: 1.1},
  {from: [-5.0, 0, 0.8], to: [-1.75, 0.75, 1.0], roll: -0.2, what: 'car', seed: 2, size: 1.15}, {from: [-4.9, 0, 1.9], to: [-2.7, 2.6, 1.9], roll: -0.95, what: 'person', seed: 5, size: 1.65},
];
const goOf = (q: Cue) => q.b.go ?? 12;
/** Where a flyer is: sliding along the road until `go`, then off it. */
const flyAt = (p: Flyer, w: number, q: Cue): {at: V3; lift: number} => {
  const go = goOf(q);
  const t = w < go ? (0.16 * w) / go : 0.16 + 0.84 * easeOutCubic(clamp((w - go) / (q.restAt + 14 - go)));
  const lift = easeOutCubic(clamp((w - go + 2) / 42));
  return {at: [mix(p.from[0], p.to[0], t), mix(p.from[1], p.to[1], lift) + 0.02, mix(p.from[2], p.to[2], t)], lift};
};
/** The way a flyer came: lines behind it that grow as it goes. */
const Trail: React.FC<{p: Flyer; w: number; q: Cue}> = ({p, w, q}) => {
  const person = p.what === 'person';
  const lines = useMemo(() => (person ? [0.75, 1.05, 1.3] : [0.35, 0.75, 1.0]).map((up, k): Line => ({
    pts: Array.from({length: 22}, (_, i) => {
      const {at} = flyAt(p, mix(0, q.restAt, i / 21), q);
      return [at[0] - (person ? 0.45 : 1.0), at[1] + up, at[2] + (k - 1) * 0.18] as V3;
    }),
    scale: 8.6, seed: p.seed * 3 + k, width: 0.95, heat: [0.45, 0.95],
  })), [p, q, person]);
  // the line's share of its length that the flyer has covered by now
  const x0 = flyAt(p, 0, q).at[0];
  const head = clamp((flyAt(p, w, q).at[0] - x0) / (flyAt(p, q.restAt, q).at[0] - x0));
  return <>{lines.map((l, k) => <Flow key={k} line={l} head={w > 2 ? head : 0} tail={Math.max(0, head - 0.62)} run={w * 2} tip={false} />)}</>;
};

export const fly: SceneDef = {
  needs: ['go'],
  orbit: move(view([-0.7, 1.35, 0.4], 10.4, -32, 17, 880), view([-0.1, 1.4, 0.4], 9.1, -22, 14, 880)),
  spots: (f, q) => {
    const w = Math.min(f, q.restAt);
    const [you, van] = [flyAt(FLYERS[0], w, q).at, flyAt(FLYERS[1], w, q).at];
    return {you: [you[0] - 0.12, you[1] + 1.1, you[2]], car: [van[0] + 0.3, van[1] + 0.3, van[2] + 0.5]};
  },
  sides: {you: {up: true, left: true, y: 560}, car: {up: false, left: false, y: 1226}},
  Body: ({w, q}) => (
    <>
      <Clay blocks={FLY_GROUND} />
      <Clay blocks={FLY_ROW} tones={BACK} />
      {FLYERS.map((p) => {
        const {at, lift} = flyAt(p, w, q);
        const turn: V3 = [0.08 * lift * (p.seed % 2 ? 1 : -1), 0, p.roll * lift];
        return (
          <React.Fragment key={p.seed}>
            {p.what === 'person'
              ? <Person at={at} tall={p.size} mid turn={turn} pose={between({...STANDING, yaw: 1.2}, {...THROWN, yaw: 1.2, stride: p.seed === 1 ? 0.42 : -0.35}, clamp(lift * 1.5))} />
              : <group position={at} rotation={turn} scale={p.size}><Clay blocks={p.what === 'van' ? VAN : CAR} /></group>}
            <Trail p={p} w={w} q={q} />
          </React.Fragment>
        );
      })}
    </>
  ),
  reach: 8, shade: 1270,
};

// --- a town in the wind -----------------------------------------------------------------------------------------------------------

const TOWN: Block[] = [...building('office', -4.3, -1.35, 1.05), ...building('house', -1.95, -1.5, 0.95), ...building('office', 0.45, -1.5, 1.45), ...building('house', 2.75, -1.45, 0.95), ...building('office', 4.85, -1.4, 0.95)];
const TOWN_GROUND = ground(-6.2, 6.2, 1.2);
const TREES: [number, number, number][] = [[-5.6, 2.4, 0.95], [-3.1, -0.2, 1], [-0.9, 2.42, 0.95], [1.75, -0.2, 1.05], [3.9, 2.42, 1]];
const WIND: Line[] = (() => {
  const rnd = seeded(21);
  return Array.from({length: 34}, (_, k): Line => {
    const y = 0.25 + (k % 17) * 0.33 + 0.12 * rnd();
    const z = k < 17 ? 0.4 + 2.3 * rnd() : -0.2 - 0.25 * rnd() + (y > 4 ? -1.2 * rnd() : 0);
    const wave = rnd() * 6;
    return {pts: Array.from({length: 18}, (_, i) => [-10.5 + i * 1.25, y + 0.1 * Math.sin(i * 0.9 + wave), z] as V3), scale: 7.5, seed: k, width: 0.85 + 0.6 * rnd(), heat: [0.12, 0.5]};
  });
})();
const frontAt = (w: number, q: Cue) => mix(-8.2, 8.6, clamp((w - q.b.flow) / 26));

const bowMaterial = () =>
  new ShaderMaterial({
    transparent: true, depthWrite: false, side: DoubleSide, uniforms: {uSee: {value: 0}},
    vertexShader: 'varying vec2 vUv;\nvarying vec3 vN;\nvarying vec3 vE;\nvoid main() { vUv = uv; vec4 p = modelViewMatrix * vec4(position, 1.0); vN = normalize(normalMatrix * normal); vE = normalize(-p.xyz); gl_Position = projectionMatrix * p; }',
    fragmentShader: `varying vec2 vUv;
varying vec3 vN;
varying vec3 vE;
uniform float uSee;
void main() {
  float rim = pow(1.0 - clamp(abs(dot(normalize(vN), normalize(vE))), 0.0, 1.0), 1.5);
  float edge = smoothstep(0.0, 0.12, vUv.x) * smoothstep(1.0, 0.88, vUv.x) * smoothstep(1.0, 0.8, vUv.y);
  gl_FragColor = vec4(vec3(1.0, 0.72, 0.55), (0.2 + 0.6 * rim) * edge * uSee);
}`,
  });
/** The bow of the wall of air: a curved sheet standing across the street. */
const bow = (): BufferGeometry => {
  const [pos, uv, ix]: number[][] = [[], [], []];
  const [n, m] = [40, 30];
  for (let j = 0; j <= m; j++) for (let i = 0; i <= n; i++) {
    const z = mix(-3.6, 3.8, i / n);
    const y = (j / m) * 6.4;
    pos.push(-0.085 * (z - 0.1) ** 2 - 0.05 * y * y, y, z);
    uv.push(i / n, j / m);
    if (i && j) {
      const k = j * (n + 1) + i;
      ix.push(k, k - 1, k - n - 1, k - 1, k - n - 2, k - n - 1);
    }
  }
  const g = new BufferGeometry();
  g.setAttribute('position', new Float32BufferAttribute(pos, 3));
  g.setAttribute('uv', new Float32BufferAttribute(uv, 2));
  g.setIndex(ix);
  g.computeVertexNormals();
  return g;
};

export const wind: SceneDef = {
  needs: ['flow'],
  orbit: move(view([0.1, 1.95, 0], 12.2, -38, 17, 900), view([0.1, 2.05, 0], 11.0, -27, 14, 890)),
  spots: () => ({air: [-3.3, 4.7, 1.2], town: [4.85, 3.6, -0.4]}),
  sides: {air: {up: true, left: true, y: 500}, town: {up: true, left: false, y: 560}},
  Body: ({w, q}) => {
    const x = frontAt(w, q);
    const sheet = useMemo(() => ({g: bow(), m: bowMaterial()}), []);
    sheet.m.uniforms.uSee.value = w < q.b.flow ? 0 : clamp((8.4 - x) / 2.5);
    const leaves = useMemo(() => TREES.map(([, , k]) => tree(0, 0, k)), []);
    return (
      <>
        <Clay blocks={TOWN_GROUND} />
        <Clay blocks={TOWN} />
        {TREES.map(([tx, tz], k) => {
          const past = Math.max(0, x - tx);
          const lean = 0.62 * (1 - Math.exp(-past / 1.6)) * (1 + 0.07 * Math.sin(w * 0.8 + k * 2) * clamp((q.restAt - w) / 14));
          return <group key={k} position={[tx, 0.06, tz]} rotation={[0, 0, x > tx ? -lean : 0]}><Clay blocks={leaves[k]} /></group>;
        })}
        {w >= q.b.flow && WIND.map((l, k) => <Flow key={k} line={l} head={clamp((x - 0.3 * (k % 4) + 10.5) / 21.25)} run={w * 4.5} />)}
        {w >= q.b.flow && x < 8.4 && <mesh geometry={sheet.g} material={sheet.m} position={[x + 0.5, 0, 0]} renderOrder={8} />}
      </>
    );
  },
  reach: 8.5, shade: 1270,
};

// --- a tornado on a road --------------------------------------------------------------------------------------------------------------

const FUNNEL: Line[] = (() => {
  const rnd = seeded(9);
  return Array.from({length: 11}, (_, k): Line => {
    const turns = 3.1 + 0.8 * rnd();
    const wide = 0.62 + 0.5 * rnd();
    const phase = (k / 11) * Math.PI * 2;
    return {
      pts: Array.from({length: 70}, (_, i) => { // from the cloud down to the road
        const t = i / 69;
        const y = 4.75 * (1 - t) + 0.12;
        const r = wide * (0.22 + 0.23 * (y / 2) ** 1.55);
        const a = phase + t * turns * Math.PI * 2;
        return [r * Math.cos(a) + 0.24 * Math.sin(y * 0.9), y, r * Math.sin(a)] as V3;
      }),
      scale: 6.2, seed: k, width: 0.8 + 0.5 * rnd(), heat: [0.5, 0.95],
    };
  });
})();
const PLATES = (() => { // the stretch of asphalt that comes off: where each plate lies, and how it goes
  const rnd = seeded(33);
  return Array.from({length: 24}, (_, k) => ({
    x: -1.4 + (k % 6) * 0.56, z: 0.29 + Math.floor(k / 6) * 0.575, spin: (rnd() - 0.5) * 2.4, high: 0.5 + 2.6 * rnd(), out: 0.75 + 0.7 * rnd(), late: rnd() * 10, tip: 0.5 + rnd(), off: rnd() < 0.8,
  }));
})();
const PLATE = [box([0.54, 0.09, 0.555], [0, -0.045, 0], 'road', 0.012)];
const TORN_GROUND = [...ground(-6, 6, 1.3, [-1.68, 1.68]), box([3.36, 0.05, 2.3], [0, -0.1, 1.15], 'soil', 0)];
const TORN_ROW = [...building('house', -3.9, -1.5, 0.95), ...building('house', 3.9, -1.5, 0.95), ...tree(-2.2, -0.9, 1), ...tree(2.3, -1.0, 0.95)];
const EYE: V3 = [-0.14, 0, 1.15];
const plateAt = (p: (typeof PLATES)[number], w: number, q: Cue): {at: V3; turn: V3} => {
  const up = p.off ? easeOutCubic(clamp((w - q.b.rip - p.late) / 34)) : 0;
  const [dx, dz] = [p.x - EYE[0], p.z - EYE[2]];
  const a = Math.atan2(dz, dx) + 2.3 * up;
  const r = mix(Math.hypot(dx, dz), p.out * (0.9 + 0.35 * p.high), up);
  return {at: [EYE[0] + r * Math.cos(a), 0.02 + p.high * up, EYE[2] + r * Math.sin(a)], turn: [p.tip * 1.4 * up, p.spin * up, -p.tip * 1.1 * up]};
};
const SHOWN = PLATES.reduce((best, p, k) => (p.off && p.high > 1.4 && p.high < 2.4 && PLATES[best].late > p.late ? k : best), 9); // the plate its callout points at

export const tornado: SceneDef = {
  needs: ['flow', 'rip'],
  orbit: move(view([0.1, 1.75, 0.8], 8.0, -30, 21, 905), view([0.1, 1.75, 0.8], 7.2, -16, 18, 895)),
  spots: (f, q) => ({tornado: [0.84, 3.92, 1.2], asphalt: plateAt(PLATES[SHOWN], Math.min(f, q.restAt), q).at, road: [-2.6, 0.06, 1.6]}),
  sides: {tornado: {up: true, left: false}, asphalt: {up: true, left: true, y: 660}, road: {up: false, left: true, y: 1255}},
  Body: ({w, q}) => (
    <>
      <Clay blocks={TORN_GROUND} />
      <Clay blocks={TORN_ROW} />
      {PLATES.map((p, k) => {
        const {at, turn} = plateAt(p, w, q);
        return <group key={k} position={at} rotation={turn}><Clay blocks={PLATE} /></group>;
      })}
      <group position={EYE} rotation={[0, -w * 0.085, 0]}>
        {FUNNEL.map((l, k) => <Flow key={k} line={l} head={easeInOutSine(clamp((w - q.b.flow - (k % 4) * 2) / 24))} run={w * 2.6} />)}
      </group>
    </>
  ),
  reach: 6.2, shade: 1265,
};

// --- how far behind the ground falls --------------------------------------------------------------------------------------------------

const LONG: Block[] = ['house', 'office', 'shop', 'house', 'office', 'house', 'shop', 'office'].flatMap((k, i) => [...building(k, -8.4 + i * 2.75, -1.55, k === 'office' ? 0.85 : 0.92), ...tree(-7.05 + i * 2.75, -0.5, 0.85)]);
const LONG_GROUND = ground(-9.6, 13, 1.2);
const [FROM_X, TO_X] = [-7.6, 7.4];
const FLAG: Block[] = [
  {shape: 'cyl', size: [0.24, 0.05, 0.24], at: [FROM_X, 0.02, 1.5], tone: 'paint'}, {shape: 'cyl', size: [0.035, 1.5, 0.035], at: [FROM_X, 0.02, 1.5], tone: 'paint'}, box([0.62, 0.36, 0.03], [FROM_X + 0.33, 1.1, 1.5], 'paint', 0.01),
];
const BEHIND: Line[] = [[1.35, 1.35], [1.75, 1.62], [2.2, 1.45]].map(([y, z], k) => ({pts: Array.from({length: 14}, (_, i) => [mix(FROM_X - 0.2, TO_X - 0.6, i / 13), y, z] as V3), scale: 9, seed: k, width: 1.1, heat: [0.55, 1]}));
/** How much of the way he has gone (0-1): all of it when the number lands. */
export const goneAt = (f: number, land: number) => 0.03 + 0.97 * easeInOutSine(clamp((f + 10) / (land + 10)));
const xAt = (f: number, q: Cue) => mix(FROM_X, TO_X, goneAt(Math.min(f, q.restAt), q.b.number));

export const behind: SceneDef = {
  needs: ['number'],
  orbit: move(view([-2.4, 0.9, 1.1], 11.2, -56, 24, 960), view([0.2, 1.0, 1.1], 13.4, -47, 24, 900)),
  spots: (f, q) => ({you: [xAt(f, q), 2.4, 1.5], start: [FROM_X, 0.1, 1.5]}),
  sides: {you: {up: true, left: true, y: 560}, start: {up: false, left: false, y: 1262}},
  Body: ({f, w, q}) => {
    const t = goneAt(f, q.b.number);
    return (
      <>
        <Clay blocks={LONG_GROUND} />
        <Clay blocks={LONG} tones={BACK} />
        <Clay blocks={FLAG} />
        <Person at={[xAt(f, q), 1.05, 1.5]} tall={2.1} mid turn={[0, 0, -1.2]} pose={{...THROWN, yaw: 1.2}} />
        {BEHIND.map((l, k) => <Flow key={k} line={l} head={clamp(t - 0.03)} tail={Math.max(0, t - 0.55)} run={w * 2.4} tip={false} />)}
      </>
    );
  },
  count: (f, q) => (goneAt(f, q.b.number) - 0.03) / 0.97,
  dims: (f, q, o) => [{a: project([FROM_X, 0.04, 2.16], o), b: project([xAt(f, q), 0.04, 2.16], o), grow: 1, tick: 20}],
  reach: 10, shade: 1290,
};
