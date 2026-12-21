// Look 14, Map Route: an invented pale city in the style of a phone's 3D map. Frame one is low behind a blue location
// dot, looking up the street with a stub of route ahead. The camera rises and backs away, then pans and narrows onto
// the destination, landing on a high view; the blue route (white casing, always on top) draws along the streets and
// slows as it gets there; the red pin falls in on its word with a small squash and its label snaps in; the white trip
// card springs up and its minutes roll down to the last number. Nothing fades. No real city, map or brand.
//
// Slots: place, minutes, unit ('min'), distance, note ('Fastest route'), places [up to 3 names], button ('Go'), seed.
// Beats: `pin` (it lands, on its word; default 86), `card` (the trip card; default 12 frames after the pin).
import {ThreeCanvas} from '@remotion/three';
import React, {useMemo} from 'react';
import {AbsoluteFill, CalculateMetadataFunction, useCurrentFrame} from 'remotion';
import {BoxGeometry, BufferAttribute, BufferGeometry, InstancedMesh, Matrix4, MeshStandardMaterial, Object3D, Quaternion, SphereGeometry, Vector3} from 'three';
import {Orbit, OrbitCamera, project} from '../../kit/camera';
import {Captions, planCaptions} from '../../kit/captions';
import {clamp, easeInOutSine, easeOutCubic, mix} from '../../kit/ease';
import {loadFamilies, useFonts} from '../../kit/fonts';
import {textProblems} from '../../kit/layout';
import {measureText, TypeSpec} from '../../kit/measure';
import {Odometer, OdoStep, odometerWidth} from '../../kit/odometer';
import {seeded, seedOf} from '../../kit/random';
import {FPS, H, HOLD_AT_END, SAFE, W} from '../../kit/safe';
import {Plan, ShotProps, TextBox} from '../../kit/shot';
import {springAt} from '../../kit/spring';

const C = {
  low: '#F7F7F5', tall: '#EEF0F3', land: '#ECEAE4', street: '#FBFBFA', haze: '#E4E9EE', water: '#8EC6EE', park: '#C9E5BD', tree: '#9FCF8E', main: '#FFE3A3',
  route: '#1A73E8', casing: '#FFFFFF', pin: '#EA4335', ink: '#121417', grey: '#6B737C', green: '#1F9D55', red: '#B3261E',
};
const PALETTE = Object.values(C);
const PLACE: TypeSpec = {family: 'Inter', weight: 600, size: 36, tracking: -0.005};
const DEST: TypeSpec = {family: 'Inter', weight: 700, size: 42, tracking: -0.01};
const MINUTES: TypeSpec = {family: 'Inter', weight: 800, size: 76, tracking: 0};
const DETAIL: TypeSpec = {family: 'Inter', weight: 500, size: 34, tracking: -0.005};
const STILL = 30; // this look holds its last second
const CAPTION_Y = 1365;
const CARD = {x: 90, y: 1070, w: 900, h: 198, r: 44};

// --- the city: streets at X(i) and Z(j), j growing away from the viewer; a river between rows 3 and 4 -------------------

const PX = 12;
const PZ = 10;
const STREET = 2.2;
const RIVER = 11; // how much wider that row gap is
const X = (i: number) => i * PX;
const Z = (j: number) => -(j * PZ + (j >= 4 ? RIVER : 0));
const COLS: [number, number] = [-16, 21];
const ROWS: [number, number] = [-13, 36];
const shore = (x: number, side: -1 | 1) => -41 + 2.2 * Math.sin(x / 15 + 0.6) + 1.2 * Math.sin(x / 7) + side * (5.6 + 0.9 * Math.sin(x / 11 + 2));
const ROUTE: [number, number][] = [[0, 0], [0, 1], [1, 1], [1, 4], [2, 4], [2, 5], [3, 5]]; // street corners, start to end
const PARKS: [number, number][] = [[-1, 1], [2, 1], [0, 5], [3, 4], [-3, 6], [4, 8], [-2, 9], [1, 10], [-4, 2], [6, 5], [2, -2], [-2, -4], [8, 12], [-6, 14]];

type Box = {x: number; z: number; w: number; d: number; h: number; y?: number};
type City = {low: Box[]; tall: Box[]; land: Box[]; parks: Box[]; trees: {x: number; z: number; r: number}[]};

const cityOf = (seed: number): City => {
  const rnd = seeded(seed);
  const out: City = {low: [], tall: [], land: [], parks: [], trees: []};
  for (let i = COLS[0]; i < COLS[1]; i++)
    for (let j = ROWS[0]; j < ROWS[1]; j++) {
      if (j === 3) continue; // the river
      const [x0, x1] = [X(i) + STREET / 2, X(i + 1) - STREET / 2];
      const [z1, z0] = [Z(j) - STREET / 2, Z(j + 1) + STREET / 2];
      const [cx, cz, w, d] = [(x0 + x1) / 2, (z0 + z1) / 2, x1 - x0, z1 - z0];
      if (PARKS.some(([a, b]) => a === i && b === j)) {
        out.parks.push({x: cx, z: cz, w, d, h: 0.1});
        for (let k = 0; k < 11; k++) out.trees.push({x: cx + (rnd() - 0.5) * (w - 2.4), z: cz + (rnd() - 0.5) * (d - 2.2), r: 0.75 + rnd() * 0.55});
        continue;
      }
      out.land.push({x: cx, z: cz, w, d, h: 0.1});
      const far = Math.hypot(cx - 62, cz + 120); // a taller district off to the far right, clear of the route
      const high = Math.exp(-((far / 34) ** 2));
      const nx = 2 + (rnd() < 0.4 ? 1 : 0);
      for (let a = 0; a < nx; a++)
        for (let b = 0; b < 2; b++) {
          if (rnd() < 0.08) continue; // a yard
          const gap = 0.28 + rnd() * 0.25;
          const bw = w / nx - gap;
          const bd = d / 2 - gap - (rnd() < 0.3 ? rnd() * 0.9 : 0);
          const bx = x0 + (a + 0.5) * (w / nx);
          const bz = z0 + (b + 0.5) * (d / 2);
          const h = 1.0 + rnd() * 1.5 + high * (2 + rnd() * 9);
          (h > 3.4 ? out.tall : out.low).push({x: bx, z: bz, w: bw, d: bd, h});
          if (rnd() < 0.4) {
            const k = 0.45 + rnd() * 0.3;
            (h > 3.4 ? out.tall : out.low).push({x: bx + (rnd() - 0.5) * bw * 0.2, z: bz + (rnd() - 0.5) * bd * 0.2, w: bw * k, d: bd * k, h: 0.35 + rnd() * 0.5, y: h});
          }
        }
    }
  return out;
};

// --- the route: along the streets, its corners rounded ----------------------------------------------------------------

type Path = {pts: V2[]; len: number[]; total: number};
type V2 = [number, number]; // x, z
const ROAD: Path = (() => {
  const c: V2[] = ROUTE.map(([i, j]) => [X(i), Z(j)]);
  const pts: V2[] = [c[0]];
  const R = 1.5;
  for (let k = 1; k < c.length - 1; k++) {
    const [a, b, d] = [c[k - 1], c[k], c[k + 1]];
    const u = (p: V2, q: V2): V2 => {
      const l = Math.hypot(q[0] - p[0], q[1] - p[1]);
      return [(q[0] - p[0]) / l, (q[1] - p[1]) / l];
    };
    const [i, o] = [u(b, a), u(b, d)];
    for (let s = 0; s <= 6; s++) {
      const t = s / 6;
      const [p, q] = [1 - t, t];
      pts.push([
        p * p * (b[0] + i[0] * R) + 2 * p * q * b[0] + q * q * (b[0] + o[0] * R),
        p * p * (b[1] + i[1] * R) + 2 * p * q * b[1] + q * q * (b[1] + o[1] * R),
      ]);
    }
  }
  pts.push(c[c.length - 1]);
  const len = [0];
  for (let k = 1; k < pts.length; k++) len.push(len[k - 1] + Math.hypot(pts[k][0] - pts[k - 1][0], pts[k][1] - pts[k - 1][1]));
  return {pts, len, total: len[len.length - 1]};
})();
const routeTo = (s: number): V2[] => {
  const out: V2[] = [ROAD.pts[0]];
  for (let k = 1; k < ROAD.pts.length; k++) {
    if (ROAD.len[k] <= s) out.push(ROAD.pts[k]);
    else {
      const t = (s - ROAD.len[k - 1]) / (ROAD.len[k] - ROAD.len[k - 1]);
      if (t > 0) out.push([mix(ROAD.pts[k - 1][0], ROAD.pts[k][0], t), mix(ROAD.pts[k - 1][1], ROAD.pts[k][1], t)]);
      break;
    }
  }
  return out;
};
const END = ROAD.pts[ROAD.pts.length - 1];

// --- timing and camera ------------------------------------------------------------------------------------------------

type Slots = {place?: string; minutes?: number; unit?: string; distance?: string; note?: string; places?: string[]; button?: string; seed?: number};
const slotsOf = (p: ShotProps): Slots => p.slots as Slots;
const FALL = 9; // frames the pin falls for

const timesOf = (props: ShotProps) => {
  const problems: string[] = [];
  const restAt = props.frames - (props.last ? Math.max(HOLD_AT_END, STILL) : 20);
  const pin = typeof props.beats.pin === 'number' ? props.beats.pin : 86;
  if (typeof props.beats.pin !== 'number') problems.push('beat "pin" (it lands on the destination) is missing');
  const card = typeof props.beats.card === 'number' ? props.beats.card : pin + 12;
  const rolls = [card + 7, card + 14];
  if (pin < 50) problems.push('the pin lands before the route can get there (50 frames at least)');
  if (rolls[1] + 5 > restAt) problems.push(`the minutes are still rolling at the hold (frame ${restAt})`);
  return {pin, card, rolls, cameraRest: Math.min(restAt, pin + 8), restAt, problems};
};

const FINAL = {azimuth: -17, elevation: 55, fov: 30};
const START: Orbit = {target: [0.6, 0, -11], radius: 24, azimuth: 5, elevation: 21, fov: 46};
/** The high view that puts the whole route (and its pin's label) between the top bar and the trip card. */
const finalOrbit = (): Orbit => {
  const o: Orbit = {target: [18, 0, -40], radius: 170, ...FINAL};
  const BOX = {x0: 140, x1: 690, y0: 395, y1: 1000};
  const box = (q: Orbit) => {
    const p = ROAD.pts.map(([x, z]) => project([x, 0, z], q));
    const xs = p.map((v) => v[0]);
    const ys = p.map((v) => v[1]);
    return {x0: Math.min(...xs), x1: Math.max(...xs), y0: Math.min(...ys), y1: Math.max(...ys)};
  };
  for (let n = 0; n < 30; n++) {
    const b = box(o);
    o.radius *= Math.max((b.x1 - b.x0) / (BOX.x1 - BOX.x0), (b.y1 - b.y0) / (BOX.y1 - BOX.y0)) ** 0.8;
    const c = box(o);
    const [ex, ey] = [(BOX.x0 + BOX.x1 - c.x0 - c.x1) / 2, (BOX.y0 + BOX.y1 - c.y0 - c.y1) / 2];
    const shifted = (dx: number, dz: number) => {
      const s = box({...o, target: [o.target[0] + dx, 0, o.target[2] + dz]});
      return [(s.x0 + s.x1 - c.x0 - c.x1) / 2, (s.y0 + s.y1 - c.y0 - c.y1) / 2];
    };
    const [a, d] = [shifted(1, 0), shifted(0, 1)];
    const det = a[0] * d[1] - d[0] * a[1];
    o.target = [o.target[0] + (ex * d[1] - d[0] * ey) / det, 0, o.target[2] + (a[0] * ey - ex * a[1]) / det];
  }
  return o;
};
let fin: Orbit | null = null;
const cameraOf = (rest: number) => {
  const B = (fin ??= finalOrbit());
  return (f: number): Orbit => {
    const q = clamp((f + 5) / (rest + 5)); // already moving on frame one
    const up = easeOutCubic(clamp(q / 0.92)) * 0.55 + easeInOutSine(q) * 0.45; // rises and backs away first ...
    const pan = easeInOutSine(clamp((q - 0.05) / 0.95)); // ... then pans and narrows onto the destination
    const q0 = clamp(5 / (rest + 5));
    const up0 = easeOutCubic(clamp(q0 / 0.92)) * 0.55 + easeInOutSine(q0) * 0.45;
    const t = clamp((up - up0) / (1 - up0));
    return {
      target: [mix(START.target[0], B.target[0], pan), 0, mix(START.target[2], B.target[2], mix(t, pan, 0.5))],
      radius: START.radius * (B.radius / START.radius) ** t,
      azimuth: mix(START.azimuth, B.azimuth, pan),
      elevation: mix(START.elevation, B.elevation, t),
      fov: mix(START.fov, B.fov, pan),
      near: 4,
      far: 900,
    };
  };
};

// --- what sits on the map ---------------------------------------------------------------------------------------------

const PIN = {w: 84, h: 108};
/** Where the labels go: open ground (parks, banks, far blocks) clear of the route, the pin's label and each other. */
const placesOf = (names: string[], dest: [number, number, number, number], o: Orbit): {name: string; at: V2; px: V2; box: [number, number, number, number]}[] => {
  const route = ROAD.pts.flatMap((p, k): V2[] => (k ? [0.25, 0.5, 0.75, 1].map((t) => project([mix(ROAD.pts[k - 1][0], p[0], t), 0, mix(ROAD.pts[k - 1][1], p[1], t)], o)) : [project([p[0], 0, p[1]], o)]));
  const spots: V2[] = [];
  for (let j = 0; j < 12; j++) for (let i = -4; i < 8; i++) spots.push([X(i) + PX / 2, j === 3 ? -41 : (Z(j) + Z(j + 1)) / 2]);
  const taken = [dest];
  const out: ReturnType<typeof placesOf> = [];
  const want: V2[] = [[0.8, 0.55], [0.18, 0.4], [0.62, 0.96]]; // spread round the stage (shares of it)
  names.slice(0, 3).forEach((name, n) => {
    const w = measureText(name, PLACE);
    let best: {score: number; at: V2; px: V2; box: [number, number, number, number]} | null = null;
    for (const at of spots) {
      const px = project([at[0], 0, at[1]], o);
      const box: [number, number, number, number] = [px[0] - w / 2, px[1] - 21, px[0] + w / 2, px[1] + 21];
      if (box[0] < SAFE.x0 + 4 || box[2] > SAFE.x1 - 4 || box[1] < SAFE.y0 + 16 || box[3] > CARD.y - 24) continue;
      const clear = Math.min(...route.map(([x, y]) => Math.hypot(Math.max(box[0] - x, 0, x - box[2]), Math.max(box[1] - y, 0, y - box[3]))));
      if (clear < 46 || taken.some((b) => box[0] < b[2] + 40 && b[0] < box[2] + 40 && box[1] < b[3] + 40 && b[1] < box[3] + 40)) continue;
      const goal: V2 = [mix(SAFE.x0, SAFE.x1, want[n][0]), mix(SAFE.y0, CARD.y, want[n][1])];
      const open = PARKS.some(([a, b]) => Math.abs(X(a) + PX / 2 - at[0]) < 1 && Math.abs((Z(b) + Z(b + 1)) / 2 - at[1]) < 1) ? 90 : 0; // parks first
      const score = Math.hypot(px[0] - goal[0], px[1] - goal[1]) - open;
      if (!best || score < best.score) best = {score, at, px, box};
    }
    if (best) {
      taken.push(best.box);
      out.push({name, at: best.at, px: best.px, box: best.box});
    }
  });
  return out;
};

const destOf = (place: string, o: Orbit) => {
  const [x, y] = project([END[0], 0, END[1]], o);
  const w = measureText(place, DEST);
  const right = x + PIN.w / 2 + 14 + w <= SAFE.x1 - 4;
  const left = right ? PIN.w / 2 + 14 : -PIN.w / 2 - 14 - w; // from the pin's point
  const cy = y - PIN.h * 0.62;
  return {w, left, right, box: [x + left, cy - 26, x + left + w, cy + 26] as [number, number, number, number]};
};

const cardOf = (s: Slots) => {
  const last = Math.max(0, Math.round(s.minutes ?? 12));
  const unit = s.unit ?? 'min';
  const distance = s.distance ?? '';
  const note = s.note ?? 'Fastest route';
  const button = s.button ?? 'Go';
  const steps = [last + 2, last + 1, last].map(String);
  const minutesW = odometerWidth(String(last), MINUTES);
  return {last, unit, distance, note, button, steps, minutesW, unitW: measureText(unit, {...MINUTES, size: 58}), detail: distance ? `${distance} · ` : ''};
};

export const planMapRoute = async (props: ShotProps): Promise<Plan> => {
  await loadFamilies(['Inter']);
  const s = slotsOf(props);
  const t = timesOf(props);
  const problems = [...t.problems];
  const o = cameraOf(t.cameraRest)(t.cameraRest);
  const place = s.place ?? '';
  if (!place) problems.push('the destination has no name');
  const dest = destOf(place, o);
  const spots = placesOf(s.places ?? [], dest.box, o);
  if (spots.length < Math.min(3, (s.places ?? []).length)) problems.push('not every place name found open ground');
  const cap = planCaptions(props.captions, CAPTION_Y);
  const texts: TextBox[] = [...cap.boxes];
  const push = (id: string, text: string, box: [number, number, number, number], from: number, size: number) =>
    texts.push({id, text, box: box.map(Math.round) as TextBox['box'], from, to: props.frames, size});
  push('destination', place, dest.box, t.pin + 4, DEST.size);
  spots.forEach((p, k) => push(`place ${k + 1}`, p.name, p.box, t.pin, PLACE.size)); // where they rest; they ride the map before
  const c = cardOf(s);
  const x = CARD.x + 48;
  push('time', `${c.last} ${c.unit}`, [x, CARD.y + 30, x + c.minutesW + 14 + c.unitW, CARD.y + 112], t.card + 4, MINUTES.size);
  const detailW = measureText(c.detail + c.note, DETAIL);
  push('detail', c.detail + c.note, [x, CARD.y + 122, x + detailW, CARD.y + 164], t.card + 4, DETAIL.size);
  if (detailW > 620 || c.minutesW + c.unitW > 600) problems.push('the trip card has too much on it');
  const [px, py] = project([END[0], 0, END[1]], o);
  const [dx, dy] = project([0, 0, 0], o);
  return {
    look: 'map-route', frames: props.frames, beats: {...props.beats, pin: t.pin, card: t.card}, restAt: t.restAt, texts, captions: cap.layouts, palette: PALETTE,
    anchors: [{id: 'pin', frame: t.cameraRest, x: Math.round(px), y: Math.round(py)}, {id: 'dot', frame: t.cameraRest, x: Math.round(dx), y: Math.round(dy)}],
    problems: [...problems, ...cap.problems, ...textProblems(texts)],
  };
};

export const mapRouteMetadata: CalculateMetadataFunction<ShotProps> = async ({props}) => ({
  durationInFrames: props.frames, props: {...props, plan: await planMapRoute(props)},
});

// --- the scene --------------------------------------------------------------------------------------------------------

/** Matte white blocks, gently darker where their walls meet the ground. */
const wallMaterial = (color: string) => {
  const m = new MeshStandardMaterial({color, roughness: 1, metalness: 0});
  m.onBeforeCompile = (sh) => {
    sh.vertexShader = sh.vertexShader
      .replace('#include <common>', '#include <common>\nvarying float vUp;')
      .replace('#include <begin_vertex>', '#include <begin_vertex>\nvUp = (modelMatrix * instanceMatrix * vec4(transformed, 1.0)).y;');
    sh.fragmentShader = sh.fragmentShader
      .replace('#include <common>', '#include <common>\nvarying float vUp;')
      .replace('#include <color_fragment>', '#include <color_fragment>\ndiffuseColor.rgb *= mix(0.84, 1.0, smoothstep(0.0, 1.2, vUp));');
  };
  m.customProgramCacheKey = () => 'map-wall';
  return m;
};

const Boxes: React.FC<{boxes: Box[]; color: string; walls?: boolean}> = ({boxes, color, walls = false}) => {
  const mesh = useMemo(() => {
    const g = new BoxGeometry(1, 1, 1);
    g.translate(0, 0.5, 0);
    const m = new InstancedMesh(g, walls ? wallMaterial(color) : new MeshStandardMaterial({color, roughness: 1}), boxes.length);
    const o = new Object3D();
    boxes.forEach((b, i) => {
      o.position.set(b.x, b.y ?? 0, b.z);
      o.scale.set(b.w, b.h, b.d);
      o.updateMatrix();
      m.setMatrixAt(i, o.matrix);
    });
    m.instanceMatrix.needsUpdate = true;
    m.castShadow = walls;
    m.receiveShadow = true;
    m.frustumCulled = false;
    return m;
  }, [boxes, color, walls]);
  return <primitive object={mesh} />;
};

const Trees: React.FC<{trees: City['trees']}> = ({trees}) => {
  const mesh = useMemo(() => {
    const m = new InstancedMesh(new SphereGeometry(1, 18, 14), new MeshStandardMaterial({color: C.tree, roughness: 1}), trees.length);
    trees.forEach((t, i) => m.setMatrixAt(i, new Matrix4().compose(new Vector3(t.x, t.r * 1.0, t.z), new Quaternion(), new Vector3(t.r, t.r * 1.1, t.r))));
    m.castShadow = true;
    m.receiveShadow = true;
    m.frustumCulled = false;
    return m;
  }, [trees]);
  return <primitive object={mesh} />;
};

const band = (f: (x: number) => [number, number], y: number): BufferGeometry => {
  const v: number[] = [];
  const ix: number[] = [];
  let n = 0;
  for (let x = X(COLS[0]) - 60; x <= X(COLS[1]) + 60; x += 2, n++) {
    const [a, b] = f(x);
    v.push(x, y, a, x, y, b);
    if (n) ix.push(2 * n - 2, 2 * n - 1, 2 * n, 2 * n, 2 * n - 1, 2 * n + 1);
  }
  const g = new BufferGeometry();
  g.setAttribute('position', new BufferAttribute(new Float32Array(v), 3));
  g.setIndex(ix);
  g.computeVertexNormals();
  if (g.getAttribute('normal').getY(0) < 0) {
    g.setIndex(ix.map((_, k) => ix[k - (k % 3) + [0, 2, 1][k % 3]]));
    g.computeVertexNormals();
  }
  return g;
};

const City3D: React.FC<{orbit: Orbit; seed: number}> = ({orbit, seed}) => {
  const city = useMemo(() => cityOf(seed), [seed]);
  const river = useMemo(() => band((x) => [shore(x, -1), shore(x, 1)], 0.04), []);
  const banks = useMemo(() => band(() => [Z(4) + STREET / 2, Z(3) - STREET / 2], 0.02), []);
  const bridges = useMemo<Box[]>(() => [-4, -2, 1, 4, 7].map((i) => ({x: X(i), z: (Z(3) + Z(4)) / 2, w: STREET, d: PZ + RIVER, h: 0.35})), []);
  const main = useMemo<Box[]>(() => [{x: X(2), z: Z(4), w: 560, d: STREET * 1.15, h: 0.05}], []);
  const mid: [number, number] = [X(2), -40];
  return (
    <>
      <OrbitCamera orbit={orbit} />
      <color attach="background" args={['#EDF3F9']} />
      <fog attach="fog" args={[C.haze, orbit.radius + 40, orbit.radius + 260]} />
      <hemisphereLight args={['#FFFFFF', '#DEDEDD', 2.1]} />
      <directionalLight
        position={[mid[0] - 70, 120, mid[1] + 26]} target-position={[mid[0], 0, mid[1]]} color="#FFFBF2" intensity={1.2} castShadow
        shadow-mapSize={[4096, 4096]} shadow-radius={3} shadow-blurSamples={12} shadow-bias={-0.0006}
        shadow-camera-left={-95} shadow-camera-right={95} shadow-camera-top={95} shadow-camera-bottom={-95} shadow-camera-near={10} shadow-camera-far={300}
      />
      <mesh rotation={[-Math.PI / 2, 0, 0]} receiveShadow><planeGeometry args={[1400, 1400]} /><meshStandardMaterial color={C.street} roughness={1} /></mesh>
      <mesh geometry={banks} receiveShadow><meshStandardMaterial color={C.land} roughness={1} /></mesh>
      <mesh geometry={river} receiveShadow><meshStandardMaterial color={C.water} roughness={1} /></mesh>
      <Boxes boxes={city.land} color={C.land} />
      <Boxes boxes={city.parks} color={C.park} />
      <Boxes boxes={main} color={C.main} />
      <Boxes boxes={bridges} color={C.street} />
      <Boxes boxes={city.low} color={C.low} walls />
      <Boxes boxes={city.tall} color={C.tall} walls />
      <Trees trees={city.trees} />
    </>
  );
};

const halo = (px: number) => Array.from({length: 8}, (_, k) => `${(Math.cos(k * 0.785) * px).toFixed(1)}px ${(Math.sin(k * 0.785) * px).toFixed(1)}px 2px rgba(255,255,255,0.95)`).join(', ');

export const MapRoute: React.FC<ShotProps> = (props) => {
  const ready = useFonts(['Inter']);
  const frame = useCurrentFrame();
  const t = useMemo(() => timesOf(props), [props, ready]);
  const cam = useMemo(() => cameraOf(t.cameraRest), [t.cameraRest]);
  const s = slotsOf(props);
  const last = cam(t.cameraRest);
  const place = s.place ?? '';
  const dest = useMemo(() => (ready ? destOf(place, last) : null), [ready, place, t.cameraRest]);
  const spots = useMemo(() => (dest ? placesOf(s.places ?? [], dest.box, last) : []), [dest, props, ready]);
  if (!ready || !props.plan || !dest) return <AbsoluteFill style={{backgroundColor: C.haze}} />;
  const f = Math.min(frame, t.restAt);
  const orbit = cam(f);
  const seen = (x: number, z: number) => project([x, 0, z], orbit);
  // the route: a stub on frame one, quick along the streets, slowing as it gets there just before the pin
  const q = clamp((f + 2) / (t.pin - FALL + 4));
  const drawn = ROAD.total * mix(0.045, 1, easeInOutSine(q) * 0.5 + easeOutCubic(q) * 0.5);
  const line = routeTo(drawn).map(([x, z], k) => `${k ? 'L' : 'M'}${seen(x, z).map((v) => v.toFixed(1)).join(' ')}`).join('');
  const [dx, dy] = seen(0, 0);
  const small = mix(1.5, 1, easeOutCubic(clamp(f / t.cameraRest))); // near-constant size: only a little bigger up close
  const tilt = Math.sin((orbit.elevation * Math.PI) / 180);
  const pulse = (((f + 10) % 40) + 40) % 40 / 40;
  const [px, py] = seen(END[0], END[1]);
  const down = clamp((f - (t.pin - FALL)) / FALL);
  const hit = f - t.pin;
  const squash = hit >= 0 ? 0.2 * Math.exp(-hit / 3.2) * Math.cos(hit * 0.85) : -0.06 * down;
  const c = cardOf(s);
  const rollSteps: OdoStep[] = [{at: 0, body: c.steps[0]}, {at: t.rolls[0], body: c.steps[1]}, {at: t.rolls[1], body: c.steps[2]}];
  const cardUp = (1 - springAt(f, t.card, FPS, 'pop')) * 900;
  return (
    <AbsoluteFill style={{backgroundColor: C.haze}}>
      <ThreeCanvas width={W} height={H} dpr={1} flat shadows="variance" gl={{antialias: true}}>
        <City3D orbit={orbit} seed={seedOf(`map|${s.seed ?? 0}`)} />
      </ThreeCanvas>
      <svg width={W} height={H} style={{position: 'absolute', overflow: 'hidden'}}>
        <path d={line} fill="none" stroke={C.casing} strokeWidth={34 * small} strokeLinecap="round" strokeLinejoin="round" />
        <path d={line} fill="none" stroke={C.route} strokeWidth={23 * small} strokeLinecap="round" strokeLinejoin="round" />
        {f < t.restAt && <ellipse cx={dx} cy={dy} rx={(28 + 62 * pulse) * small} ry={(28 + 62 * pulse) * small * tilt} fill={C.route} fillOpacity={0.26 * (1 - pulse)} />}
        <ellipse cx={dx} cy={dy} rx={31 * small} ry={31 * small * mix(tilt, 1, 0.5)} fill="#FFFFFF" style={{filter: 'drop-shadow(0 3px 6px rgba(30,40,60,0.35))'}} />
        <ellipse cx={dx} cy={dy} rx={22 * small} ry={22 * small * mix(tilt, 1, 0.5)} fill={C.route} />
      </svg>
      {spots.map((p, k) => {
        const at = t.pin - 26 + k * 7;
        if (f < at) return null;
        const [x, y] = seen(p.at[0], p.at[1]);
        return (
          <div
            key={p.name}
            style={{
              position: 'absolute', left: x - 400, width: 800, top: y - 25, height: 50, lineHeight: '50px', textAlign: 'center', whiteSpace: 'pre', color: C.grey, fontFamily: '"Inter"',
              fontWeight: PLACE.weight, fontSize: PLACE.size, letterSpacing: `${PLACE.tracking}em`, textShadow: halo(3), transform: `scale(${springAt(f, at, FPS, 'snap')})`,
            }}
          >
            {p.name}
          </div>
        );
      })}
      {down > 0 && (
        <svg width={W} height={H} style={{position: 'absolute', overflow: 'hidden'}}>
          <ellipse cx={px} cy={py} rx={mix(6, 20, down)} ry={mix(3, 9, down)} fill="#1E2430" fillOpacity={0.3} />
          <g transform={`translate(${px} ${py - 900 * (1 - down) ** 1.4 * (1 - down)}) scale(${1 + squash * 0.7} ${1 - squash})`}>
            <path
              d={`M0 0C-7 -22 ${-PIN.w / 2} -40 ${-PIN.w / 2} ${-PIN.h + PIN.w / 2}A${PIN.w / 2} ${PIN.w / 2} 0 1 1 ${PIN.w / 2} ${-PIN.h + PIN.w / 2}C${PIN.w / 2} -40 7 -22 0 0Z`}
              fill={C.pin} stroke="#FFFFFF" strokeWidth={6} strokeLinejoin="round" style={{filter: 'drop-shadow(0 5px 8px rgba(30,40,60,0.3))'}}
            />
            <circle cx={0} cy={-PIN.h + PIN.w / 2} r={15} fill="#FFFFFF" />
          </g>
        </svg>
      )}
      {f >= t.pin + 4 && (
        <div
          style={{
            position: 'absolute', left: px + dest.left, top: py - PIN.h * 0.62 - 30, height: 60, lineHeight: '60px', width: dest.w + 8, whiteSpace: 'pre', color: C.red, fontFamily: '"Inter"', fontWeight: DEST.weight,
            fontSize: DEST.size, letterSpacing: `${DEST.tracking}em`, textShadow: halo(4), transform: `scale(${springAt(f, t.pin + 4, FPS, 'pop')})`, transformOrigin: dest.right ? '0% 60%' : '100% 60%',
          }}
        >
          {place}
        </div>
      )}
      {f >= t.card && (
        <div style={{position: 'absolute', left: CARD.x, top: CARD.y + cardUp, width: CARD.w, height: CARD.h, borderRadius: CARD.r, backgroundColor: '#FFFFFF', boxShadow: '0 22px 60px rgba(30,40,60,0.22), 0 4px 14px rgba(30,40,60,0.10)'}}>
          <div style={{position: 'absolute', left: 48, top: 24, display: 'flex', alignItems: 'baseline'}}>
            <Odometer frame={f} steps={rollSteps} font={MINUTES} color={C.ink} />
            <div style={{fontFamily: '"Inter"', fontWeight: 800, fontSize: 58, letterSpacing: '-0.03em', color: C.ink, marginLeft: 14, whiteSpace: 'pre', position: 'absolute', left: c.minutesW, top: 12}}>{c.unit}</div>
          </div>
          <div style={{position: 'absolute', left: 48, top: 120, height: 46, lineHeight: '46px', whiteSpace: 'pre', fontFamily: '"Inter"', fontWeight: DETAIL.weight, fontSize: DETAIL.size, letterSpacing: `${DETAIL.tracking}em`, color: C.grey}}>
            {c.detail}<span style={{color: C.green, fontWeight: 600}}>{c.note}</span>
          </div>
          <div
            style={{
              position: 'absolute', right: 36, top: (CARD.h - 104) / 2, width: 148, height: 104, borderRadius: 30, backgroundColor: C.route, color: '#FFFFFF', textAlign: 'center', lineHeight: '104px', fontFamily: '"Inter"',
              fontWeight: 700, fontSize: 42,
            }}
          >
            {c.button}
          </div>
        </div>
      )}
      <Captions layouts={props.plan.captions} ink="dark" accent={C.route} />
    </AbsoluteFill>
  );
};

export const MAP_DEFAULT: ShotProps = {
  id: 'map-default', frames: 150, beats: {pin: 86}, captions: [], last: false,
  slots: {place: 'The Pharmacy', minutes: 12, distance: '4.2 km', places: ['Riverside', 'Old Market', 'Station Park']},
};
