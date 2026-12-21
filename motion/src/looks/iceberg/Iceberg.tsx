// Look 10, Iceberg: the iceberg chart as a real 3D shot. The camera starts on the small faceted tip above calm water
// ("The result" beside it, the mass faint under the frosted surface), dives (the surface lifts off the bottom of the
// frame like a curtain, a crisp white waterline on its edge, and closes on the sea line at about one second), then
// pulls back down the huge mass on one long ease and comes to rest level with the waterline: an over-under split. As
// it passes each layer, that layer's white pill label snaps on; for the deeper ones a white contour draws round the
// ice from the front while a dashed slice line runs out to the edges. The last 20 frames are completely still.
//
// Slots: result (the label by the tip, default "The result"), layers (2-4 labels, top to bottom).
// Beats: l1 .. lN (each layer's label snaps on, on its word).
import {Line} from '@react-three/drei';
import {ThreeCanvas} from '@remotion/three';
import React, {useMemo} from 'react';
import {AbsoluteFill, CalculateMetadataFunction, useCurrentFrame} from 'remotion';
import {BufferAttribute, BufferGeometry, DoubleSide, PerspectiveCamera, ShaderMaterial, Vector3} from 'three';
import {Orbit, OrbitCamera, STAGE, orbitPosition, placeCamera, project} from '../../kit/camera';
import {Captions, planCaptions} from '../../kit/captions';
import {clamp, easeOutCubic} from '../../kit/ease';
import {loadFamilies, useFonts} from '../../kit/fonts';
import {textProblems} from '../../kit/layout';
import {measureText} from '../../kit/measure';
import {through} from '../../kit/path';
import {seeded, seedOf} from '../../kit/random';
import {FPS, H, HOLD_AT_END, SAFE, W} from '../../kit/safe';
import {Plan, ShotProps, TextBox} from '../../kit/shot';
import {springAt} from '../../kit/spring';

const C = {
  skyTop: '#CFE5F4',
  skyLow: '#F2F8FC',
  sea0: '#A6DDEF',
  sea1: '#5BAEDA',
  sea2: '#2C74B1',
  sea3: '#205A93',
  ice: '#FFFFFF',
  shade: '#A5CBE6',
  surface: '#DCEFF7',
  navy: '#0C2A4A',
};
const PALETTE = Object.values(C);
const FAMILY = 'Figtree';
const PILL_FONT = {family: FAMILY, weight: 700, size: 40};
const PILL_PAD = {x: 24, y: 11};
const STILL = 20; // the last frames hold completely still
const CAPTION_Y = 1385;
const WATER_Y = 540; // the sea line on the frame at the end
const FOV = 38;
const SUN = new Vector3(-0.5, 0.78, 0.42).normalize();

// --- the berg ------------------------------------------------------------------------------------------------------
// A faceted solid of turn: rings of jittered points between a tip apex (above the water) and a deep point (below).
const PROFILE: [number, number][] = [
  [2.1, 0], [1.55, 0.4], [0.95, 0.74], [0.42, 0.98], [0.02, 1.12], [-0.4, 2.15], [-1.1, 2.78], [-2.0, 3.04],
  [-3.0, 3.0], [-4.0, 2.78], [-5.0, 2.36], [-5.9, 1.76], [-6.7, 0.96], [-7.25, 0],
];
const DEEP = 7.25; // the mass's depth
const SEG = 10;

type Berg = {tris: Float32Array; radiusAt: (y: number) => number};

const bergOf = (seed: number): Berg => {
  const rnd = seeded(seed);
  const rings = PROFILE.map(([y, r], i) => {
    const twist = rnd() * ((2 * Math.PI) / SEG);
    return Array.from({length: SEG}, (_, j) => {
      if (r === 0) return new Vector3(i === 0 ? 0.18 : 0.1, y, i === 0 ? -0.08 : 0.05);
      const a = twist + ((j + (rnd() - 0.5) * 0.35) * 2 * Math.PI) / SEG;
      const rr = r * (0.88 + rnd() * 0.24);
      const yy = y + (Math.abs(y) < 0.05 ? 0 : (rnd() - 0.5) * 0.22);
      return new Vector3(Math.cos(a) * rr, yy, Math.sin(a) * rr);
    });
  });
  const out: number[] = [];
  const push = (...v: Vector3[]) => v.forEach((p) => out.push(p.x, p.y, p.z));
  for (let i = 0; i + 1 < rings.length; i++) {
    for (let j = 0; j < SEG; j++) {
      const a = rings[i][j];
      const b = rings[i][(j + 1) % SEG];
      const c = rings[i + 1][j];
      const d = rings[i + 1][(j + 1) % SEG];
      if (i > 0) push(a, c, b);
      if (i + 2 < rings.length) push(b, c, d);
    }
  }
  const radiusAt = (y: number) => {
    for (let i = 0; i + 1 < PROFILE.length; i++) {
      const [y0, r0] = PROFILE[i];
      const [y1, r1] = PROFILE[i + 1];
      if (y <= y0 && y >= y1) return r0 + ((r1 - r0) * (y0 - y)) / (y0 - y1);
    }
    return 0;
  };
  return {tris: new Float32Array(out), radiusAt};
};

/** The berg's outline at height y (a closed loop, ordered round the axis), pushed a little outward. */
const sliceAt = (berg: Berg, y: number): {a: number; p: Vector3}[] => {
  const t = berg.tris;
  const pts: {a: number; p: Vector3}[] = [];
  for (let i = 0; i < t.length; i += 9) {
    const v = [0, 1, 2].map((k) => new Vector3(t[i + 3 * k], t[i + 3 * k + 1], t[i + 3 * k + 2]));
    for (let k = 0; k < 3; k++) {
      const p = v[k];
      const q = v[(k + 1) % 3];
      if ((p.y - y) * (q.y - y) < 0) {
        const m = p.clone().lerp(q, (y - p.y) / (q.y - p.y));
        pts.push({a: Math.atan2(m.z, m.x), p: m.multiply(new Vector3(1.015, 1, 1.015))});
      }
    }
  }
  pts.sort((u, v) => u.a - v.a);
  return pts.filter((u, i) => i === 0 || Math.abs(u.a - pts[i - 1].a) > 1e-4);
};

// --- the camera ----------------------------------------------------------------------------------------------------

type Slots = {result?: string; layers?: string[]};
const slotsOf = (p: ShotProps): Slots => p.slots as Slots;
const restOf = (p: ShotProps): number => p.frames - (p.last ? HOLD_AT_END : STILL);
const focal = (H / 2) / Math.tan(((FOV / 2) * Math.PI) / 180);
const PITCH_END = (Math.atan((H / 2 - WATER_Y) / focal) * 180) / Math.PI; // puts the sea line at WATER_Y

const D_END = (() => {
  // the distance that puts the berg's point just above the captions
  const want = 1318;
  const p = (PITCH_END * Math.PI) / 180;
  const below = Math.atan((want - H / 2) / focal) + p;
  return DEEP / Math.tan(below);
})();

/** The camera at frame f: its height, distance from the berg's axis, pitch (down) and the way round it looks from. */
const cameraOf = (restAt: number) => {
  const dive = Math.min(32, restAt - 10);
  const height = through([{frame: 0, value: 1.6, slope: -0.035}, {frame: dive, value: 0, slope: 0}]);
  const pitch = through([{frame: 0, value: 4, slope: 0.12}, {frame: dive, value: PITCH_END, slope: 0}]);
  const dist = through([{frame: 0, value: 9.2, slope: 0.012}, {frame: dive + 2, value: 9.8}, {frame: restAt, value: D_END, slope: 0}]);
  const azim = through([{frame: 0, value: -10, slope: 0.2}, {frame: restAt, value: 6, slope: 0}]);
  // the tip starts left of centre (its label beside it on the right) and the berg ends centred
  const side = through([{frame: 0, value: 0.3, slope: -0.005}, {frame: restAt, value: 0, slope: 0}]);
  return (f: number) => {
    const g = Math.min(f, restAt);
    const h = height(g);
    const pt = pitch(g);
    const d = dist(g);
    const pr = (pt * Math.PI) / 180;
    const a = azim(g);
    const ar = (a * Math.PI) / 180;
    const lat = side(g); // along the camera's right
    const orbit: Orbit = {target: [lat * Math.cos(ar), h - d * Math.tan(pr), -lat * Math.sin(ar)], radius: d / Math.cos(pr), azimuth: a, elevation: pt, fov: FOV};
    return {orbit, height: h, pitch: pt};
  };
};

/** Where the waterline on the lens is (px from the top): below the frame while the camera is in the air, rising to the
 * sea line as the lens goes under. */
const LENS = 0.55;
const curtainOf = (height: number, pitch: number) => {
  const horizon = H / 2 - focal * Math.tan((pitch * Math.PI) / 180);
  const c = clamp(1 - height / LENS);
  return c <= 0 ? H + 40 : H + 40 + (horizon - (H + 40)) * easeOutCubic(c);
};

const worldOf = (props: ShotProps) => {
  const s = slotsOf(props);
  const problems: string[] = [];
  const restAt = restOf(props);
  const layers = (s.layers ?? []).map(String);
  if (layers.length < 2 || layers.length > 4) problems.push('an iceberg has 2 to 4 layers');
  const n = Math.max(1, layers.length);
  // the boundaries between layers (as a share of the mass's depth), and the middle of each layer for its label
  const cuts = Array.from({length: n - 1}, (_, k) => ((k + 1) / n) ** 0.9);
  const edges = [0, ...cuts, 1];
  const mids = layers.map((_, k) => (edges[k] + edges[k + 1]) / 2);
  const cam = cameraOf(restAt);
  const beats = layers.map((_, k) => (typeof props.beats[`l${k + 1}`] === 'number' ? props.beats[`l${k + 1}`] : null));
  beats.forEach((b, k) => {
    if (b === null) problems.push(`beat "l${k + 1}" (layer ${k + 1}'s label) is missing`);
  });
  const at = beats.map((b, k) => b ?? Math.round(40 + (k * (restAt - 60)) / Math.max(1, n - 1)));
  at.forEach((f, k) => {
    if (k > 0 && f < at[k - 1]) problems.push(`layer ${k + 1}'s label comes before layer ${k}'s`);
    const [, y] = project([0, -DEEP * mids[k], 0], cam(f).orbit);
    if (y < SAFE.y0 + 20 || y > SAFE.y1 - 20) problems.push(`layer ${k + 1}'s label snaps on at frame ${f}, before the camera reaches it (y ${Math.round(y)})`);
    if (f + 12 > restAt) problems.push(`layer ${k + 1}'s label is still landing at the hold (frame ${restAt})`);
  });
  return {result: s.result ?? 'The result', layers, cuts, mids, at, restAt, cam, problems};
};
type World = ReturnType<typeof worldOf>;

const pillFont = (texts: string[]) => {
  let size = PILL_FONT.size;
  while (size > 30 && Math.max(...texts.map((t) => measureText(t, {...PILL_FONT, size}))) + 2 * PILL_PAD.x > SAFE.x1 - SAFE.x0) size -= 1;
  return {...PILL_FONT, size};
};

/** Each label's place on the frame at frame f: the result beside the tip, the layers centred on the mass. */
const labelsAt = (w: World, f: number, berg: Berg) => {
  const {orbit} = w.cam(f);
  const az = (orbit.azimuth * Math.PI) / 180;
  const right = new Vector3(Math.cos(az), 0, -Math.sin(az));
  const beside = right.clone().multiplyScalar(berg.radiusAt(1.05) + 0.35).add(new Vector3(0, 1.05, 0));
  const result = project([beside.x, beside.y, beside.z], orbit);
  const layers = w.mids.map((m) => project([0, -DEEP * m, 0], orbit));
  return {result, layers};
};

/** The result's typeface: as big as the layers', or smaller when a long word beside the tip wouldn't fit at the end. */
const resultFont = (w: World, berg: Berg, font: typeof PILL_FONT) => {
  const x = labelsAt(w, w.restAt, berg).result[0];
  let size = font.size;
  while (size > 30 && measureText(w.result, {...font, size}) + 2 * PILL_PAD.x > SAFE.x1 - x) size -= 1;
  return {...font, size};
};

/** Where the result's label starts: beside the tip, but never so far right that its end leaves the frame (it slides along
 * the ice for a moment as the camera swings past). */
const resultX = (w: World, x: number, font: typeof PILL_FONT) => Math.min(x, SAFE.x1 - measureText(w.result, font) - 2 * PILL_PAD.x);

const pillBox = (x: number, y: number, text: string, font: typeof PILL_FONT, align: 'left' | 'center') => {
  const tw = measureText(text, font) + 2 * PILL_PAD.x;
  const h = font.size * 1.2 + 2 * PILL_PAD.y;
  const x0 = align === 'left' ? x : x - tw / 2;
  return {x0, y0: y - h / 2, w: tw, h};
};

export const planIceberg = async (props: ShotProps): Promise<Plan> => {
  await loadFamilies([FAMILY]);
  const w = worldOf(props);
  const berg = bergOf(seedOf(`iceberg|${props.id}`));
  const font = pillFont(w.layers);
  const rf = resultFont(w, berg, font);
  const cap = planCaptions(props.captions, CAPTION_Y);
  const texts: TextBox[] = [...cap.boxes];
  const end = labelsAt(w, w.restAt, berg);
  const pr = pillBox(resultX(w, end.result[0], rf), end.result[1], w.result, rf, 'left');
  texts.push({id: 'result', text: w.result, box: [pr.x0, pr.y0, pr.x0 + pr.w, pr.y0 + pr.h].map(Math.round) as TextBox['box'], from: 0, to: props.frames, size: rf.size});
  w.layers.forEach((t, k) => {
    const b = pillBox(end.layers[k][0], end.layers[k][1], t, font, 'center');
    texts.push({id: `layer-${k + 1}`, text: t, box: [b.x0, b.y0, b.x0 + b.w, b.y0 + b.h].map(Math.round) as TextBox['box'], from: w.at[k], to: props.frames, size: font.size});
  });
  // the result's label must stay in the frame from the first frame (the camera moves under it)
  const moving: string[] = [];
  for (let f = 0; f <= w.restAt; f += 5) {
    const r = labelsAt(w, f, berg).result;
    const b = pillBox(resultX(w, r[0], rf), r[1], w.result, rf, 'left');
    if (b.x0 + b.w > W - 20 || b.y0 < 20) {
      moving.push(`"${w.result}" runs out of the frame at frame ${f} while the camera moves`);
      break;
    }
  }
  const {orbit} = w.cam(w.restAt);
  const anchors = [
    {id: 'tip', point: [0.18, 2.1, -0.08] as [number, number, number]},
    {id: 'deep point', point: [0.1, -DEEP, 0.05] as [number, number, number]},
  ].map((a) => {
    const [x, y] = project(a.point, orbit);
    return {id: a.id, frame: w.restAt, x: Math.round(x), y: Math.round(y)};
  });
  const off = anchors.filter((a) => a.x < STAGE.x0 || a.x > STAGE.x1 || a.y < STAGE.y0 - 40 || a.y > STAGE.y1).map((a) => `the berg's ${a.id} is off the stage (${a.x}, ${a.y})`);
  const beats: Record<string, number> = {...props.beats, 'under the surface': 32};
  return {
    look: 'iceberg',
    frames: props.frames,
    beats,
    restAt: w.restAt,
    texts,
    captions: cap.layouts,
    palette: PALETTE,
    anchors,
    problems: [...w.problems, ...moving, ...off, ...cap.problems, ...textProblems(texts)],
  };
};

export const icebergMetadata: CalculateMetadataFunction<ShotProps> = async ({props}) => {
  const plan = await planIceberg(props);
  return {durationInFrames: props.frames, props: {...props, plan}};
};

// --- the shaders ---------------------------------------------------------------------------------------------------

/** A colour exactly as written (the shaders mix and write sRGB values straight out: no tone mapping, no conversion). */
const rgb = (hex: string) => {
  const n = parseInt(hex.slice(1), 16);
  return new Vector3(((n >> 16) & 255) / 255, ((n >> 8) & 255) / 255, (n & 255) / 255);
};
const COMMON = /* glsl */ `
  uniform vec3 uSea0; uniform vec3 uSea1; uniform vec3 uSea2; uniform vec3 uSea3;
  uniform float uSeaMax; uniform float uCurtain; uniform float uH;
  vec3 sea(float s) {
    if (s < 0.33) return mix(uSea0, uSea1, s / 0.33);
    if (s < 0.7) return mix(uSea1, uSea2, (s - 0.33) / 0.37);
    return mix(uSea2, uSea3, (s - 0.7) / 0.3);
  }
  float dither(vec2 p) { return (fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453) - 0.5) / 255.0; }
  bool under() { return (uH - gl_FragCoord.y) > uCurtain; }
`;

const seaUniforms = () => ({
  uSea0: {value: rgb(C.sea0)}, uSea1: {value: rgb(C.sea1)}, uSea2: {value: rgb(C.sea2)}, uSea3: {value: rgb(C.sea3)},
  uSeaMax: {value: 0.45}, uCurtain: {value: H + 40}, uH: {value: H},
});

const iceMaterial = () =>
  new ShaderMaterial({
    side: DoubleSide,
    uniforms: {
      ...seaUniforms(), uCam: {value: new Vector3()}, uSun: {value: SUN}, uIce: {value: rgb(C.ice)}, uShade: {value: rgb(C.shade)},
      uSurface: {value: rgb(C.surface)}, uDeep: {value: DEEP},
    },
    vertexShader: /* glsl */ `
      varying vec3 vWorld;
      void main() {
        vec4 w = modelMatrix * vec4(position, 1.0);
        vWorld = w.xyz;
        gl_Position = projectionMatrix * viewMatrix * w;
      }`,
    fragmentShader: /* glsl */ `
      ${COMMON}
      uniform vec3 uCam; uniform vec3 uSun; uniform vec3 uIce; uniform vec3 uShade; uniform vec3 uSurface; uniform float uDeep;
      varying vec3 vWorld;
      void main() {
        vec3 n = normalize(cross(dFdx(vWorld), dFdy(vWorld)));
        if (dot(n, uCam - vWorld) < 0.0) n = -n;
        float lit = smoothstep(-0.3, 0.95, dot(n, uSun));
        vec3 c = mix(uShade, uIce, lit);
        if (vWorld.y < 0.0) {
          // tinted by the sea at its depth (as deep as the water beside it looks at the end), always lighter than it
          vec3 water = sea(clamp(-vWorld.y / uDeep, 0.0, 1.0) * 0.72);
          vec3 wet = mix(water, vec3(1.0), mix(0.2, 0.56, lit));
          c = under() ? wet : mix(wet, uSurface, 0.5); // from the air, seen through the frosted surface
        }
        float px = fwidth(vWorld.y);
        c = mix(c, vec3(1.0), 1.0 - smoothstep(0.012, 0.012 + 1.5 * px, abs(vWorld.y))); // the white waterline
        gl_FragColor = vec4(c + dither(gl_FragCoord.xy), 1.0);
      }`,
  });

const backMaterial = () =>
  new ShaderMaterial({
    depthTest: false,
    depthWrite: false,
    uniforms: {
      ...seaUniforms(), uProjInv: {value: new PerspectiveCamera().projectionMatrixInverse.clone()}, uCamWorld: {value: new PerspectiveCamera().matrixWorld.clone()},
      uSkyTop: {value: rgb(C.skyTop)}, uSkyLow: {value: rgb(C.skyLow)}, uSurface: {value: rgb(C.surface)}, uSkyMax: {value: 0.3},
    },
    vertexShader: /* glsl */ `
      varying vec2 vNdc;
      void main() { vNdc = position.xy; gl_Position = vec4(position.xy, 0.999, 1.0); }`,
    fragmentShader: /* glsl */ `
      ${COMMON}
      uniform mat4 uProjInv; uniform mat4 uCamWorld; uniform vec3 uSkyTop; uniform vec3 uSkyLow; uniform vec3 uSurface;
      uniform float uSkyMax;
      varying vec2 vNdc;
      void main() {
        vec4 v = uProjInv * vec4(vNdc, 1.0, 1.0);
        vec3 dir = normalize((uCamWorld * vec4(v.xyz / v.w, 0.0)).xyz);
        vec3 c;
        if (under()) c = sea(clamp(-dir.y / uSeaMax, 0.0, 1.0));
        else if (dir.y >= 0.0) c = mix(uSkyLow, uSkyTop, clamp(dir.y / uSkyMax, 0.0, 1.0));
        else c = mix(uSurface, vec3(0.93, 0.97, 0.99), clamp(1.0 + dir.y / 0.08, 0.0, 1.0)); // the frosted surface
        gl_FragColor = vec4(c + dither(gl_FragCoord.xy), 1.0);
      }`,
  });

const screenTriangle = () => {
  const g = new BufferGeometry();
  g.setAttribute('position', new BufferAttribute(new Float32Array([-1, -1, 0, 3, -1, 0, -1, 3, 0]), 3));
  return g;
};

// --- the lines -----------------------------------------------------------------------------------------------------

const DRAW = 16; // frames a contour takes to draw round and its slice line to run out

/** A boundary's outline as seen at the end: from the point facing the camera round each way to the outline's left and
 * right edges on the frame (so it never runs past the ice's silhouette). */
type Outline = {left: Vector3[]; right: Vector3[]};
const outlineOf = (ring: {a: number; p: Vector3}[], orbit: Orbit): Outline => {
  const n = ring.length;
  if (n < 3) return {left: [], right: []};
  const cam = new Vector3(...orbitPosition(orbit));
  const xs = ring.map((r) => project([r.p.x, r.p.y, r.p.z], orbit)[0]);
  let front = 0;
  ring.forEach((r, i) => {
    if (r.p.distanceTo(cam) < ring[front].p.distanceTo(cam)) front = i;
  });
  const lo = xs.indexOf(Math.min(...xs));
  const hi = xs.indexOf(Math.max(...xs));
  const walk = (to: number) => {
    // the way round from the front to `to` that doesn't pass the other edge
    const other = to === lo ? hi : lo;
    for (const step of [1, -1]) {
      const pts = [ring[front].p];
      let i = front;
      let ok = true;
      while (i !== to) {
        i = (i + step + n) % n;
        if (i === other) {
          ok = false;
          break;
        }
        pts.push(ring[i].p);
      }
      if (ok) return pts;
    }
    return [ring[front].p];
  };
  return {left: walk(lo), right: walk(hi)};
};

/** Draws the first share p of a polyline. */
const partOf = (pts: Vector3[], p: number): Vector3[] => {
  if (pts.length < 2 || p <= 0) return [];
  const lens = pts.slice(1).map((q, i) => q.distanceTo(pts[i]));
  let left = p * lens.reduce((a, b) => a + b, 0);
  const out = [pts[0]];
  for (let i = 0; i < lens.length; i++) {
    if (left >= lens[i]) {
      out.push(pts[i + 1]);
      left -= lens[i];
    } else {
      out.push(pts[i].clone().lerp(pts[i + 1], left / lens[i]));
      break;
    }
  }
  return out;
};

/** The contour at a layer boundary, drawn from the front round both ways to the edges; its dashed slice line runs on
 * from each edge out across the water. */
const Boundary: React.FC<{outline: Outline; right: Vector3; p: number}> = ({outline, right, p}) => {
  if (p <= 0) return null;
  const sides = [
    {pts: outline.left, dir: right.clone().multiplyScalar(-1)},
    {pts: outline.right, dir: right},
  ];
  return (
    <>
      {sides.map(({pts, dir}, k) => {
        const drawn = partOf(pts, Math.min(1, p * 1.6));
        const edge = pts[pts.length - 1];
        const run = clamp((p - 0.35) / 0.65);
        return (
          <React.Fragment key={k}>
            {drawn.length > 1 && <Line points={drawn} color="#FFFFFF" lineWidth={3.2} toneMapped={false} />}
            {edge && run > 0 && (
              <Line
                points={[edge.clone().addScaledVector(dir, 0.18), edge.clone().addScaledVector(dir, 0.18 + run * 9)]}
                color="#FFFFFF" lineWidth={2.4} dashed dashSize={0.32} gapSize={0.24} transparent opacity={0.85} toneMapped={false}
              />
            )}
          </React.Fragment>
        );
      })}
    </>
  );
};

// --- the shot ------------------------------------------------------------------------------------------------------

const Pill: React.FC<{x: number; y: number; text: string; font: typeof PILL_FONT; align: 'left' | 'center'; s: number}> = ({x, y, text, font, align, s}) => {
  const b = pillBox(x, y, text, font, align);
  return (
    <div
      style={{
        position: 'absolute', left: b.x0, top: b.y0, width: b.w, height: b.h, borderRadius: b.h / 2, background: '#FFFFFF',
        boxShadow: '0 6px 18px rgba(12,42,74,0.16), 0 1px 3px rgba(12,42,74,0.12)', boxSizing: 'border-box',
        display: 'flex', alignItems: 'center', justifyContent: 'center', whiteSpace: 'pre',
        fontFamily: `"${font.family}"`, fontWeight: font.weight, fontSize: font.size, color: C.navy,
        transform: `scale(${s})`, transformOrigin: align === 'left' ? '0% 50%' : '50% 50%',
      }}
    >
      {text}
    </div>
  );
};

export const Iceberg: React.FC<ShotProps> = (props) => {
  const ready = useFonts([FAMILY]);
  const frame = useCurrentFrame();
  const w = useMemo(() => worldOf(props), [props, ready]);
  const berg = useMemo(() => bergOf(seedOf(`iceberg|${props.id}`)), [props.id]);
  const geo = useMemo(() => {
    const g = new BufferGeometry();
    g.setAttribute('position', new BufferAttribute(berg.tris, 3));
    return g;
  }, [berg]);
  const outlines = useMemo(() => w.cuts.map((c) => outlineOf(sliceAt(berg, -DEEP * c), w.cam(w.restAt).orbit)), [w, berg]);
  const ice = useMemo(iceMaterial, []);
  const back = useMemo(backMaterial, []);
  const tri = useMemo(screenTriangle, []);
  const font = useMemo(() => pillFont(w.layers), [w, ready]); // eslint-disable-line react-hooks/exhaustive-deps
  const rf = useMemo(() => resultFont(w, berg, font), [w, berg, font]);
  if (!ready || !props.plan) return <AbsoluteFill style={{backgroundColor: C.skyLow}} />;

  const f = Math.min(frame, w.restAt);
  const {orbit, height, pitch} = w.cam(f);
  const cam = new PerspectiveCamera();
  placeCamera(cam, orbit);
  const curtain = curtainOf(height, pitch);
  const seaMax = Math.sin(((pitch + FOV / 2) * Math.PI) / 180);
  for (const m of [ice, back]) {
    m.uniforms.uCurtain.value = curtain;
    m.uniforms.uSeaMax.value = seaMax;
  }
  ice.uniforms.uCam.value.copy(cam.position);
  back.uniforms.uProjInv.value.copy(cam.projectionMatrixInverse);
  back.uniforms.uCamWorld.value.copy(cam.matrixWorld);
  back.uniforms.uSkyMax.value = Math.sin(((FOV / 2 - pitch) * Math.PI) / 180);

  const endAz = (w.cam(w.restAt).orbit.azimuth * Math.PI) / 180;
  const right = new Vector3(Math.cos(endAz), 0, -Math.sin(endAz));
  const labels = labelsAt(w, f, berg);
  return (
    <AbsoluteFill style={{backgroundColor: C.skyLow}}>
      <ThreeCanvas width={W} height={H} dpr={1} flat gl={{antialias: true}}>
        <OrbitCamera orbit={orbit} />
        <mesh geometry={tri} material={back} frustumCulled={false} renderOrder={-1} />
        <mesh geometry={geo} material={ice} />
        {w.cuts.map((_, k) => (
          <Boundary key={k} outline={outlines[k]} right={right} p={easeOutCubic(clamp((f - w.at[k + 1]) / DRAW))} />
        ))}
      </ThreeCanvas>
      {curtain < H && <div style={{position: 'absolute', left: 0, width: W, top: curtain - 1.5, height: 3, background: '#FFFFFF'}} />}
      <Pill x={resultX(w, labels.result[0], rf)} y={labels.result[1]} text={w.result} font={rf} align="left" s={1} />
      {w.layers.map((t, k) =>
        f >= w.at[k] ? (
          <Pill key={k} x={labels.layers[k][0]} y={labels.layers[k][1]} text={t} font={font} align="center" s={springAt(f, w.at[k], FPS, 'snap')} />
        ) : null,
      )}
      <Captions layouts={props.plan.captions} ink="light" accent={C.sea0} />
    </AbsoluteFill>
  );
};

export const ICEBERG_DEFAULT: ShotProps = {
  id: 'iceberg-default',
  frames: 150,
  beats: {l1: 44, l2: 70, l3: 92},
  captions: [],
  last: false,
  slots: {result: 'The result', layers: ['Failed attempts', 'Late nights', 'The system']},
};
