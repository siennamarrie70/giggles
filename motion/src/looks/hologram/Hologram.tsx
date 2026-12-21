// Look 5, Hologram: a whole place rebuilt as a glowing ice-blue model on black, to show exactly where things were and
// how a plan moved through them. The camera is already orbiting and pushing in on frame one and eases to a full stop.
// On its word a hot scan line runs along the one thing that matters and leaves it glowing red; then a red route draws
// along the ground with a bright head, a ring lands where it ends and the door there turns red. Labels hang in the
// black on thin hairlines, one above and two below. Red is only ever that one story. Nothing fades; no HUD clutter.
//
// Slots: place (sites.ts), key (the thing that turns red), route ("gate>dock"), labels [{at, name, line}] x1-3.
// Beats: `scan` (it turns red, on its word), `route` (default 20 frames on), `label1` ... `label3` (default: the first
// 14 frames in, the next with the scan, the last where the route ends).
import {Line} from '@react-three/drei';
import {Bloom, EffectComposer} from '@react-three/postprocessing';
import {ThreeCanvas} from '@remotion/three';
import React, {useMemo} from 'react';
import {AbsoluteFill, CalculateMetadataFunction, useCurrentFrame} from 'remotion';
import {
  AdditiveBlending, BufferAttribute, BufferGeometry, CanvasTexture, Color, DoubleSide, EdgesGeometry, Plane, RingGeometry, ShaderMaterial, SRGBColorSpace, Vector3,
} from 'three';
import {Block, geometriesOf, V3} from '../../kit/blocks';
import {Orbit, OrbitCamera, project} from '../../kit/camera';
import {Captions, planCaptions} from '../../kit/captions';
import {clamp, easeInOutSine, easeOutCubic, mix} from '../../kit/ease';
import {loadFamilies, useFonts} from '../../kit/fonts';
import {textProblems} from '../../kit/layout';
import {measureText, TypeSpec} from '../../kit/measure';
import {seeded} from '../../kit/random';
import {FPS, H, HOLD_AT_END, SAFE, W} from '../../kit/safe';
import {Plan, ShotProps, TextBox} from '../../kit/shot';
import {springAt} from '../../kit/spring';
import {Site, SITES, Thing, XZ} from './sites';

const C = {
  black: '#03070D', haze: '#172734', roof: '#85C9FB', wall: '#69B3E8', base: '#0C3F78', navy: '#0A1B2C', red: '#CF3538', redCore: '#FFD9D2', name: '#EEF8FF', line: '#93A9BC',
};
const PALETTE = Object.values(C);
const NAME: TypeSpec = {family: 'JetBrains Mono', weight: 600, size: 40, tracking: 0.02};
const LINE: TypeSpec = {family: 'JetBrains Mono', weight: 400, size: 32, tracking: 0.01};
const STILL = 30;
const CAPTION_Y = 1368;
const DOWN_Y = 1176; // where the lower labels hang
const FOV = 24;

type Label = {at: string; name: string; line?: string};
type Slots = {place?: string; key?: string; route?: string; labels?: Label[]};
const slotsOf = (p: ShotProps): Slots => p.slots as Slots;
const siteOf = (s: Slots): Site => (SITES[s.place ?? 'depot'] ?? SITES.depot)();
const keyOf = (s: Slots, site: Site) => (s.key && site.things[s.key] ? s.key : Object.keys(site.things)[0]);
const routeOf = (s: Slots, site: Site) => (s.route && site.routes[s.route] ? s.route : Object.keys(site.routes)[0]);

// --- timing and camera ------------------------------------------------------------------------------------------------

const SCAN = 13; // frames the scan line takes
const DRAW = 26; // ... and the route

const timesOf = (props: ShotProps) => {
  const problems: string[] = [];
  const b = props.beats;
  const s = slotsOf(props);
  const restAt = props.frames - (props.last ? HOLD_AT_END : Math.min(STILL, 24));
  const scan = typeof b.scan === 'number' ? b.scan : 30;
  if (typeof b.scan !== 'number') problems.push('beat "scan" (the key thing turns red) is missing');
  const route = typeof b.route === 'number' ? b.route : scan + 20;
  const n = (s.labels ?? []).length;
  const late = [14, scan + 6, route + DRAW - 4];
  const labels = (s.labels ?? []).slice(0, 3).map((_, k) => (typeof b[`label${k + 1}`] === 'number' ? b[`label${k + 1}`] : n === 1 ? scan + 6 : late[k]));
  if (route < scan + 8) problems.push('the route starts before the key thing has turned red');
  if (route + DRAW + 12 > restAt) problems.push(`the route is still landing at the hold (frame ${restAt})`);
  if (labels.some((l) => l + 18 > restAt)) problems.push(`a label is still rising at the hold (frame ${restAt})`);
  return {scan, route, labels, restAt, problems};
};

const cameraOf = (site: Site, restAt: number) => {
  const end = Math.min(restAt, 120);
  const radius = H / 2 / Math.tan((FOV * Math.PI) / 360) / (W / site.wide);
  return (f: number): Orbit => {
    const q = clamp((f + 8) / (end + 8)); // already orbiting on frame one
    const q0 = 8 / (end + 8);
    const e = (v: number) => 0.75 * easeOutCubic(v) + 0.25 * easeInOutSine(v);
    const t = (e(q) - e(q0)) / (1 - e(q0));
    return {target: site.middle, radius: radius * mix(1.22, 1, t), azimuth: mix(62, 31, t), elevation: mix(37, 31, t), fov: FOV, middle: [540, 778], near: 6, far: 160};
  };
};

// --- the route --------------------------------------------------------------------------------------------------------

const lengthOf = (p: XZ[]) => p.slice(1).reduce((s, q, i) => s + Math.hypot(q[0] - p[i][0], q[1] - p[i][1]), 0);
/** The way with its corners rounded. */
const rounded = (p: XZ[]): XZ[] => {
  const out: XZ[] = [p[0]];
  for (let k = 1; k < p.length - 1; k++) {
    const [a, b, c] = [p[k - 1], p[k], p[k + 1]];
    const [la, lc] = [Math.hypot(b[0] - a[0], b[1] - a[1]), Math.hypot(c[0] - b[0], c[1] - b[1])];
    const r = Math.min(0.55, la / 2, lc / 2);
    const [i, o]: XZ[] = [[b[0] + ((a[0] - b[0]) / la) * r, b[1] + ((a[1] - b[1]) / la) * r], [b[0] + ((c[0] - b[0]) / lc) * r, b[1] + ((c[1] - b[1]) / lc) * r]];
    for (let s = 0; s <= 8; s++) {
      const t = s / 8;
      out.push([(1 - t) ** 2 * i[0] + 2 * t * (1 - t) * b[0] + t * t * o[0], (1 - t) ** 2 * i[1] + 2 * t * (1 - t) * b[1] + t * t * o[1]]);
    }
  }
  out.push(p[p.length - 1]);
  return out;
};
const upTo = (p: XZ[], s: number): XZ[] => {
  const out: XZ[] = [p[0]];
  let gone = 0;
  for (let k = 1; k < p.length; k++) {
    const l = Math.hypot(p[k][0] - p[k - 1][0], p[k][1] - p[k - 1][1]);
    if (gone + l >= s) {
      const t = (s - gone) / (l || 1);
      out.push([mix(p[k - 1][0], p[k][0], t), mix(p[k - 1][1], p[k][1], t)]);
      return out;
    }
    gone += l;
    out.push(p[k]);
  }
  return out;
};
/** A flat strip along the way, `uv.y` across it (0-1), with round ends. */
const strip = (p: XZ[], width: number, y: number): BufferGeometry => {
  const v: number[] = [];
  const uv: number[] = [];
  const ix: number[] = [];
  const dir = (i: number): XZ => {
    const [a, b] = [p[Math.max(0, i - 1)], p[Math.min(p.length - 1, i + 1)]];
    const l = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1;
    return [(b[0] - a[0]) / l, (b[1] - a[1]) / l];
  };
  p.forEach(([x, z], i) => {
    const [dx, dz] = dir(i);
    v.push(x - (dz * width) / 2, y, z + (dx * width) / 2, x + (dz * width) / 2, y, z - (dx * width) / 2);
    uv.push(0, 0, 0, 1);
    if (i) ix.push(2 * i - 2, 2 * i, 2 * i - 1, 2 * i - 1, 2 * i, 2 * i + 1);
  });
  for (const [i, s] of [[0, -1], [p.length - 1, 1]] as const) {
    const [dx, dz] = dir(i);
    const [x, z] = p[i];
    const c = v.length / 3;
    v.push(x, y, z);
    uv.push(0, 0.5);
    for (let k = 0; k <= 16; k++) {
      const a = (k / 16 - 0.5) * Math.PI;
      const [u, w] = [Math.cos(a) * s, Math.sin(a)];
      v.push(x + ((dx * u - dz * w) * width) / 2, y, z + ((dz * u + dx * w) * width) / 2);
      uv.push(0, 0);
      if (k) ix.push(c, c + k, c + k + 1);
    }
  }
  const g = new BufferGeometry();
  g.setAttribute('position', new BufferAttribute(new Float32Array(v), 3));
  g.setAttribute('uv', new BufferAttribute(new Float32Array(uv), 2));
  g.setIndex(ix);
  return g;
};

// --- labels -----------------------------------------------------------------------------------------------------------

/** Where the upper label hangs: in the black, clear of the tallest thing. */
const upOf = (site: Site, rest: Orbit): number => {
  const high = (b: Block) => (b.shape === 'ball' ? b.size[0] * b.size[1] * 2 : b.size[1]);
  const tops = [...site.solid.map((b): V3 => [b.at[0], b.at[1] + high(b), b.at[2]]), ...Object.values(site.things).flatMap((t) => t.blocks.map((b): V3 => [t.at[0] + b.at[0], t.at[1] + b.at[1] + high(b), t.at[2] + b.at[2]]))];
  return clamp(Math.min(...tops.map((v) => project(v, rest)[1])) - 128, SAFE.y0 + 12, 400);
};
type Hung = {x: number; y: number; up: boolean; right: boolean; w: number; label: Label};
const hungOf = (s: Slots, site: Site, o: Orbit, rest: Orbit): Hung[] => {
  const list = (s.labels ?? []).slice(0, 3).filter((l) => site.points[l.at]);
  const end = list.map((l) => project(site.points[l.at], rest));
  const top = end.length > 1 ? end.reduce((b, p, i) => (p[1] < end[b][1] ? i : b), 0) : end[0] && end[0][1] < 760 ? 0 : -1;
  return list.map((label, k) => {
    const [x, y] = project(site.points[label.at], o);
    const w = Math.max(measureText(label.name.toUpperCase(), NAME), label.line ? measureText(label.line, LINE) : 0);
    const up = k === top;
    const other = end.findIndex((_, i) => i !== k && i !== top);
    const room = end[k][0] + 18 + w <= SAFE.x1 && end[k][0] >= SAFE.x0 - 18;
    const clash = !up && other >= 0 && end[other][0] > end[k][0] && end[other][0] - end[k][0] < w + 60; // another to its right: write to the left
    return {x, y, up, right: end[k][0] - 18 - w < SAFE.x0 ? true : room && !clash, w, label};
  });
};

/** When each label may start: its word, or later if the turning camera would still carry it into another. */
const clearOf = (s: Slots, site: Site, at: number[], restAt: number): number[] => {
  const cam = cameraOf(site, restAt);
  const rest = cam(restAt);
  const list = Array.from({length: restAt + 1}, (_, f) => hungOf(s, site, cam(f), rest));
  const span = (h: Hung) => (h.right ? [h.x - 8, h.x + 18 + h.w] : [h.x - 18 - h.w, h.x + 8]);
  const out: number[] = [];
  at.forEach((want, k) => {
    let from = want;
    for (let f = want; f <= restAt; f++)
      for (let j = 0; j < list[f].length; j++) {
        if (j >= k || !list[f][k] || list[f][j].up !== list[f][k].up || out[j] > f) continue;
        const [a, b] = [span(list[f][k]), span(list[f][j])];
        if (a[0] < b[1] + 14 && b[0] < a[1] + 14) from = f + 1;
      }
    out.push(from);
  });
  return out;
};

export const planHologram = async (props: ShotProps): Promise<Plan> => {
  await loadFamilies(['JetBrains Mono']);
  const s = slotsOf(props);
  const t = timesOf(props);
  const problems = [...t.problems];
  if (!SITES[s.place ?? '']) problems.push(`there's no place "${s.place}" (it can build ${Object.keys(SITES).join(', ')})`);
  const site = siteOf(s);
  t.labels = clearOf(s, site, t.labels, t.restAt);
  if (t.labels.some((l) => l + 18 > t.restAt)) problems.push('two labels hang too close together');
  if (s.key && !site.things[s.key]) problems.push(`there's no "${s.key}" there to turn red (${Object.keys(site.things).join(', ')})`);
  if (s.route && !site.routes[s.route]) problems.push(`there's no route "${s.route}" there (${Object.keys(site.routes).join(', ')})`);
  (s.labels ?? []).forEach((l) => {
    if (!site.points[l.at]) problems.push(`there's no point "${l.at}" there (${Object.keys(site.points).join(', ')})`);
  });
  if ((s.labels ?? []).length > 3) problems.push('more than three labels');
  const rest = cameraOf(site, t.restAt)(t.restAt);
  const cap = planCaptions(props.captions, CAPTION_Y);
  const texts: TextBox[] = [...cap.boxes];
  const hung = hungOf(s, site, rest, rest);
  const upY = upOf(site, rest);
  hung.forEach((h, k) => {
    const x0 = h.right ? h.x + 18 : h.x - 18 - h.w;
    const y0 = h.up ? upY : DOWN_Y;
    const nameW = measureText(h.label.name.toUpperCase(), NAME);
    const put = (id: string, text: string, w: number, y: number, size: number) =>
      texts.push({id, text, box: [Math.round(h.right ? x0 : h.x - 18 - w), Math.round(y), Math.round(h.right ? x0 + w : h.x - 18), Math.round(y + size * 1.2)], from: t.labels[k] + 6, to: props.frames, size});
    put(`label ${k + 1}`, h.label.name.toUpperCase(), nameW, y0 - 8, NAME.size);
    if (h.label.line) put(`line ${k + 1}`, h.label.line, measureText(h.label.line, LINE), y0 + 44, LINE.size);
    if (h.up ? h.y < upY + 90 : h.y > DOWN_Y - 20) problems.push(`the point "${h.label.at}" leaves no black for its label`);
  });
  const beats: Record<string, number> = {...props.beats, scan: t.scan, route: t.route, 'route lands': t.route + DRAW};
  t.labels.forEach((v, k) => (beats[`label${k + 1}`] = v));
  return {
    look: 'hologram', frames: props.frames, beats, restAt: t.restAt, texts, captions: cap.layouts, palette: PALETTE,
    anchors: hung.map((h) => ({id: h.label.at, frame: t.restAt, x: Math.round(h.x), y: Math.round(h.y)})),
    problems: [...problems, ...cap.problems, ...textProblems(texts)],
  };
};

export const hologramMetadata: CalculateMetadataFunction<ShotProps> = async ({props}) => ({
  durationInFrames: props.frames, props: {...props, plan: await planHologram(props)},
});

// --- the light it's made of ---------------------------------------------------------------------------------------------

const SHADE: Record<string, number> = {white: 1.12, main: 1, deep: 0.72, trim: 0.92, slate: 0.26, glass: 0.36, cargo: 0.9, cargoDeep: 0.7, stripe: 0.8};

type Kind = 'place' | 'vehicle' | 'red';
/** Frosted light: speckled, pale on top, sinking to deep blue at the base, brighter where a surface turns away. */
const frosted = (kind: Kind, shade: number, mirror: boolean) =>
  new ShaderMaterial({
    transparent: true, side: DoubleSide, clipping: true,
    uniforms: {
      uTop: {value: new Color(kind === 'red' ? '#F2564E' : kind === 'vehicle' ? '#1D4468' : C.roof)}, uWall: {value: new Color(kind === 'red' ? C.red : kind === 'vehicle' ? '#12304C' : C.wall)},
      uBase: {value: new Color(kind === 'red' ? '#A81F24' : kind === 'vehicle' ? C.navy : C.base)}, uEdge: {value: new Color(kind === 'red' ? '#FF8A7A' : '#6FC6FF')},
      uShade: {value: kind === 'vehicle' ? mix(shade, 1, 0.6) : shade}, uMirror: {value: mirror ? 1 : 0}, uGlow: {value: kind === 'red' ? 1.25 : 1},
    },
    vertexShader: `varying vec3 vP; varying vec3 vN; varying vec3 vE;
#include <common>
#include <clipping_planes_pars_vertex>
void main() {
  vec4 w = modelMatrix * vec4(position, 1.0);
  vP = w.xyz; vN = normalize(mat3(modelMatrix) * normal); vE = cameraPosition - w.xyz;
  vec4 mvPosition = viewMatrix * w;
  #include <clipping_planes_vertex>
  gl_Position = projectionMatrix * mvPosition;
}`,
    fragmentShader: `varying vec3 vP; varying vec3 vN; varying vec3 vE;
uniform vec3 uTop, uWall, uBase, uEdge; uniform float uShade, uMirror, uGlow;
#include <common>
#include <clipping_planes_pars_fragment>
float h13(vec3 p) { p = fract(p * 0.1031); p += dot(p, p.zyx + 31.32); return fract((p.x + p.y) * p.z); }
void main() {
  #include <clipping_planes_fragment>
  vec3 n = normalize(vN), e = normalize(vE);
  float up = abs(vP.y);
  float roof = smoothstep(0.55, 0.9, abs(n.y));
  vec3 c = mix(uBase, uWall, smoothstep(-0.15, 1.5, up)) * (0.62 + 0.38 * abs(dot(n, normalize(vec3(-0.35, 0.2, 0.9)))));
  c = mix(c, uTop * (0.62 + 0.3 * smoothstep(0.0, 1.6, up)), roof);
  float grain = h13(floor(vP * 34.0) + 7.0) * 0.6 + h13(floor(vP * 15.0)) * 0.4;
  c *= (0.74 + 0.5 * grain) * uShade;
  float turn = pow(1.0 - abs(dot(n, e)), 3.0);
  c += uEdge * turn * 0.4;
  float a = mix(0.9, 0.1 * exp(-up * 1.1), uMirror);
  gl_FragColor = vec4(c * uGlow * 0.92, a);
}`,
  });

const pool = (() => {
  let t: CanvasTexture | null = null;
  return () => {
    if (t) return t;
    const c = document.createElement('canvas');
    c.width = c.height = 256;
    const g = c.getContext('2d')!;
    const q = g.createRadialGradient(128, 128, 8, 128, 128, 128);
    q.addColorStop(0, 'rgba(255,255,255,0.95)');
    q.addColorStop(0.4, 'rgba(255,255,255,0.32)');
    q.addColorStop(1, 'rgba(255,255,255,0)');
    g.fillStyle = q;
    g.fillRect(0, 0, 256, 256);
    t = new CanvasTexture(c);
    return t;
  };
})();
const night = (() => {
  let t: CanvasTexture | null = null;
  return () => {
    if (t) return t;
    const c = document.createElement('canvas');
    c.width = W / 2;
    c.height = H / 2;
    const g = c.getContext('2d')!;
    g.fillStyle = C.black;
    g.fillRect(0, 0, W, H);
    const q = g.createRadialGradient(270, 340, 20, 270, 340, 430);
    q.addColorStop(0, 'rgba(23,39,52,0.95)');
    q.addColorStop(0.55, 'rgba(15,27,39,0.6)');
    q.addColorStop(1, 'rgba(3,7,13,0)');
    g.fillStyle = q;
    g.fillRect(0, 0, W, H);
    const rnd = seeded(4);
    const img = g.getImageData(0, 0, W / 2, H / 2);
    for (let i = 0; i < img.data.length; i += 4) for (let k = 0; k < 3; k++) img.data[i + k] += (rnd() - 0.5) * 2.4;
    g.putImageData(img, 0, 0);
    t = new CanvasTexture(c);
    t.colorSpace = SRGBColorSpace;
    return t;
  };
})();

const edgesOf = (geos: Record<string, BufferGeometry>): Vector3[] => {
  const out: Vector3[] = [];
  for (const g of Object.values(geos)) {
    const e = new EdgesGeometry(g, 32).getAttribute('position');
    for (let i = 0; i < e.count; i++) out.push(new Vector3(e.getX(i), e.getY(i), e.getZ(i)));
  }
  return out;
};

/** Blocks as light: their frosted faces and glowing edges, with a dim reflection in the floor. */
const Light: React.FC<{blocks: Block[]; kind: Kind; clip?: Plane[]; clipDown?: Plane[]; width?: number; boost?: number}> = ({blocks, kind, clip, clipDown, width = 1.5, boost = 1}) => {
  const geos = useMemo(() => geometriesOf(blocks, true), [blocks]);
  const edges = useMemo(() => edgesOf(geos), [geos]);
  const mats = useMemo(() => Object.fromEntries(Object.keys(geos).map((t) => [t, [frosted(kind, SHADE[t] ?? 1, false), frosted(kind, SHADE[t] ?? 1, true)]])), [geos, kind]);
  Object.values(mats).forEach(([up, down]) => {
    up.clippingPlanes = clip ?? null;
    down.clippingPlanes = clipDown ?? clip ?? null;
  });
  const glow = kind === 'red' ? 2.5 : kind === 'vehicle' ? 2.1 : 1.25;
  const line = useMemo(() => new Color(kind === 'red' ? '#FF7A6C' : kind === 'vehicle' ? '#7CCBFF' : '#7FC8FF').multiplyScalar(glow * boost), [kind, glow, boost]);
  const dim = useMemo(() => line.clone().multiplyScalar(0.09), [line]);
  return (
    <>
      <group scale={[1, -1, 1]}>
        {Object.entries(geos).map(([t, g]) => <mesh key={t} geometry={g} material={mats[t][1]} renderOrder={-2} />)}
        {edges.length > 1 && <Line points={edges} segments color={dim} lineWidth={width} renderOrder={-1} clippingPlanes={clipDown ?? clip ?? null} />}
      </group>
      {Object.entries(geos).map(([t, g]) => <mesh key={t} geometry={g} material={mats[t][0]} />)}
      {edges.length > 1 && <Line points={edges} segments color={line} lineWidth={width} clippingPlanes={clip ?? null} polygonOffset polygonOffsetFactor={-2} polygonOffsetUnits={-2} />}
    </>
  );
};

const Pool: React.FC<{at: V3; size: [number, number]; turn: number; color: string; strength: number}> = ({at, size, turn, color, strength}) => (
  <mesh position={[at[0], 0.015, at[2]]} rotation={[-Math.PI / 2, 0, turn]} renderOrder={1}>
    <planeGeometry args={size} />
    <meshBasicMaterial map={pool()} color={new Color(color).multiplyScalar(strength)} transparent depthWrite={false} blending={AdditiveBlending} toneMapped={false} />
  </mesh>
);

/** One thing on the site; the key one turns red behind a hot line that runs along it. */
const Thing3D: React.FC<{thing: Thing; isKey: boolean; frame: number; scan: number}> = ({thing, isKey, frame: f, scan}) => {
  const kind: Kind = thing.vehicle ? 'vehicle' : 'place';
  const tall = thing.axis === 'y';
  const span = tall ? thing.size[1] : thing.size[0];
  const q = isKey ? clamp((f - scan) / SCAN) : 0;
  const along = tall ? mix(0, span + 0.05, q) : mix(-span / 2 - 0.03, span / 2 + 0.03, q); // from its back (or foot) to its front (or tip)
  const planes = useMemo(() => [new Plane(), new Plane(), new Plane(), new Plane()], []);
  const dir = tall ? new Vector3(0, 1, 0) : new Vector3(Math.cos(thing.turn), 0, -Math.sin(thing.turn));
  const p = new Vector3(...thing.at).addScaledVector(dir, along);
  planes[0].setFromNormalAndCoplanarPoint(dir, p); // still blue: ahead of the line
  planes[1].setFromNormalAndCoplanarPoint(dir.clone().negate(), p); // red: behind it
  if (tall) { // its reflection runs the other way
    const m = new Vector3(p.x, -p.y, p.z);
    planes[2].setFromNormalAndCoplanarPoint(dir.clone().negate(), m);
    planes[3].setFromNormalAndCoplanarPoint(dir, m);
  } else {
    planes[2].copy(planes[0]);
    planes[3].copy(planes[1]);
  }
  const started = isKey && f >= scan;
  const done = q >= 1;
  const eager = isKey && f >= scan - 8 && f < scan ? 1 + 0.8 * ((f - scan + 8) / 8) : 1; // its edges brighten just before
  const foot: [number, number] = [thing.size[0] * 1.75, thing.size[2] * 2.5];
  return (
    <>
      <group position={thing.at} rotation={[0, thing.turn, 0]}>
        {!done && <Light blocks={thing.blocks} kind={kind} clip={started ? [planes[0]] : undefined} clipDown={started ? [planes[2]] : undefined} width={thing.vehicle ? 2 : 1.5} boost={eager} />}
        {started && <Light blocks={thing.blocks} kind="red" clip={done ? undefined : [planes[1]]} clipDown={done ? undefined : [planes[3]]} width={2.2} />}
        {started && !done && (
          <mesh position={tall ? [0, along, 0] : [along, thing.size[1] / 2 + 0.05, 0]} rotation={tall ? [-Math.PI / 2, 0, 0] : [0, Math.PI / 2, 0]}>
            <planeGeometry args={tall ? [thing.size[0] * 1.15, thing.size[2] * 1.15] : [thing.size[2] * 1.25, thing.size[1] * 1.15]} />
            <meshBasicMaterial color={new Color('#FF8B78').multiplyScalar(2.2)} transparent opacity={0.6} side={DoubleSide} depthWrite={false} blending={AdditiveBlending} toneMapped={false} />
          </mesh>
        )}
      </group>
      {thing.vehicle && !done && <Pool at={thing.at} size={foot} turn={thing.turn} color="#1E9BE0" strength={0.75} />}
      {started && <Pool at={thing.at} size={[foot[0] * 1.1, foot[1] * (thing.vehicle ? 1.2 : 0.95)]} turn={thing.turn} color="#FF2A22" strength={0.95 * q} />}
    </>
  );
};

const Route: React.FC<{pts: XZ[]; frame: number; at: number; door?: Block[]}> = ({pts, frame: f, at, door}) => {
  const way = useMemo(() => rounded(pts), [pts]);
  const total = useMemo(() => lengthOf(way), [way]);
  const landed = at + DRAW;
  if (f < at) return null;
  const q = easeInOutSine(clamp((f - at + 1) / (DRAW + 1)));
  const part = upTo(way, Math.max(0.05, q * total));
  const [hx, hz] = part[part.length - 1];
  const [ex, ez] = way[way.length - 1];
  const pop = f >= landed - 2 ? springAt(f, landed - 2, FPS, 'pop') : 0;
  const red = (k: number) => new Color('#FF3B34').multiplyScalar(k);
  return (
    <>
      <mesh geometry={strip(part, 1.5, 0.02)} renderOrder={2}>
        <shaderMaterial transparent depthWrite={false} side={DoubleSide} blending={AdditiveBlending} uniforms={{uC: {value: new Color('#FF2A22')}}}
          vertexShader="varying vec2 vUv; void main() { vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }"
          fragmentShader="varying vec2 vUv; uniform vec3 uC; void main() { float s = clamp(1.0 - abs(vUv.y - 0.5) * 2.0, 0.0, 1.0); gl_FragColor = vec4(uC * s * s * 0.75, 1.0); }" />
      </mesh>
      <mesh geometry={strip(part, 0.44, 0.03)} renderOrder={3}><meshBasicMaterial color={red(1.5)} side={DoubleSide} toneMapped={false} /></mesh>
      <mesh geometry={strip(part, 0.2, 0.04)} renderOrder={4}><meshBasicMaterial color={new Color(C.redCore).multiplyScalar(1.3)} side={DoubleSide} toneMapped={false} /></mesh>
      {f < landed && (
        <mesh position={[hx, 0.06, hz]} rotation={[-Math.PI / 2, 0, 0]} renderOrder={5}><circleGeometry args={[0.2, 28]} /><meshBasicMaterial color={new Color('#FFE9E2').multiplyScalar(2.6)} toneMapped={false} /></mesh>
      )}
      {pop > 0 && (
        <group position={[ex, 0.06, ez]} scale={pop} rotation={[-Math.PI / 2, 0, 0]}>
          <mesh geometry={RING} renderOrder={5}><meshBasicMaterial color={red(2.4)} side={DoubleSide} toneMapped={false} /></mesh>
          <mesh renderOrder={5}><circleGeometry args={[0.16, 28]} /><meshBasicMaterial color={new Color(C.redCore).multiplyScalar(1.8)} toneMapped={false} /></mesh>
        </group>
      )}
      {door && f >= landed && <Light blocks={door} kind="red" width={2.4} />}
      {f >= landed && <Pool at={[ex, 0, ez]} size={[2.6, 2.6]} turn={0} color="#FF2A22" strength={0.5} />}
    </>
  );
};
const RING = new RingGeometry(0.42, 0.53, 48);

const Fence: React.FC<{runs: XZ[][]}> = ({runs}) => {
  const pts = useMemo(() => {
    const out: Vector3[] = [];
    for (const run of runs)
      for (let i = 1; i < run.length; i++) {
        const [a, b] = [run[i - 1], run[i]];
        const l = Math.hypot(b[0] - a[0], b[1] - a[1]);
        const n = Math.max(1, Math.round(l / 0.85));
        for (let k = 0; k <= n; k++) {
          const [x, z] = [mix(a[0], b[0], k / n), mix(a[1], b[1], k / n)];
          out.push(new Vector3(x, 0, z), new Vector3(x, 0.72, z));
        }
        for (const y of [0.04, 0.38, 0.68]) out.push(new Vector3(a[0], y, a[1]), new Vector3(b[0], y, b[1]));
      }
    return out;
  }, [runs]);
  if (pts.length < 2) return null;
  return (
    <>
      <Line points={pts} segments color={new Color('#5FB9EE').multiplyScalar(0.85)} lineWidth={1.4} />
      <group scale={[1, -1, 1]}><Line points={pts} segments color={new Color('#5FB9EE').multiplyScalar(0.07)} lineWidth={1.4} /></group>
    </>
  );
};

/** Low fog lying round the site: thin wisps on the floor, none under the model. */
const Fog: React.FC<{middle: V3; frame: number}> = ({middle, frame}) => (
  <mesh position={[middle[0], 0.01, middle[2]]} rotation={[-Math.PI / 2, 0, 0]} renderOrder={-3}>
    <planeGeometry args={[70, 70]} />
    <shaderMaterial
      transparent depthWrite={false} blending={AdditiveBlending} uniforms={{uC: {value: new Color('#3E6C88')}, uT: {value: frame * 0.004}}}
      vertexShader="varying vec2 vP; void main() { vP = position.xy; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }"
      fragmentShader={`varying vec2 vP; uniform vec3 uC; uniform float uT;
float h(vec2 p) { vec3 q = fract(vec3(p.xyx) * 0.1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }
float n(vec2 p) { vec2 i = floor(p), f = fract(p); f = f * f * f * (f * (f * 6.0 - 15.0) + 10.0);
  return mix(mix(h(i), h(i + vec2(1, 0)), f.x), mix(h(i + vec2(0, 1)), h(i + vec2(1, 1)), f.x), f.y); }
float fbm(vec2 p) { float a = 0.5, s = 0.0; for (int k = 0; k < 6; k++) { s += a * n(p); p = mat2(1.6, 1.2, -1.2, 1.6) * p + 5.3; a *= 0.5; } return s; }
void main() {
  vec2 p = vP * 0.2;
  vec2 w = vec2(fbm(p + uT), fbm(p + 9.1 - uT));
  float m = smoothstep(0.42, 0.78, fbm(p * 1.3 + w * 1.7));
  float r = length(vP);
  float ring = smoothstep(4.5, 9.0, r) * (1.0 - smoothstep(9.0, 19.0, r));
  gl_FragColor = vec4(uC * m * ring * 0.24, 1.0);
}`}
    />
  </mesh>
);

export const Hologram: React.FC<ShotProps> = (props) => {
  const ready = useFonts(['JetBrains Mono']);
  const frame = useCurrentFrame();
  const s = slotsOf(props);
  const t = useMemo(() => timesOf(props), [props, ready]);
  const site = useMemo(() => siteOf(s), [s.place]);
  const cam = useMemo(() => cameraOf(site, t.restAt), [site, t.restAt]);
  if (!ready || !props.plan) return <AbsoluteFill style={{backgroundColor: C.black}} />;
  const f = Math.min(frame, t.restAt);
  const o = cam(f);
  const key = keyOf(s, site);
  const route = site.routes[routeOf(s, site)];
  const hung = hungOf(s, site, o, cam(t.restAt));
  const upY = upOf(site, cam(t.restAt));
  const starts = t.labels.map((v, k) => props.plan!.beats[`label${k + 1}`] ?? v);
  return (
    <AbsoluteFill style={{backgroundColor: C.black}}>
      <ThreeCanvas width={W} height={H} dpr={1} flat gl={{antialias: false}} onCreated={({gl}) => { gl.localClippingEnabled = true; }}>
        <OrbitCamera orbit={o} />
        <primitive attach="background" object={night()} />
        <Light blocks={site.solid} kind="place" />
        <Fence runs={site.fence} />
        {Object.entries(site.things).map(([name, thing]) => <Thing3D key={name} thing={thing} isKey={name === key} frame={f} scan={t.scan} />)}
        <Route pts={route.pts} door={route.door} frame={f} at={t.route} />
        <Fog middle={site.middle} frame={f} />
        <EffectComposer multisampling={4}>
          <Bloom mipmapBlur luminanceThreshold={0.55} luminanceSmoothing={0.5} intensity={0.62} radius={0.7} />
        </EffectComposer>
      </ThreeCanvas>
      <svg width={W} height={H} style={{position: 'absolute'}}>
        {hung.map((h, k) => {
          const at = starts[k];
          if (f < at) return null;
          const end = h.up ? upY + 14 : DOWN_Y + 14;
          const q = easeOutCubic(clamp((f - at - 1) / 7));
          const r = springAt(f, at, FPS, 'pop');
          const tick = q >= 1 ? (h.right ? 12 : -12) : 0;
          return (
            <g key={k} stroke={C.name} strokeWidth={2} fill="none">
              <line x1={h.x} y1={h.y + (h.up ? -8 : 8)} x2={h.x} y2={mix(h.y, end, q)} strokeOpacity={0.85} />
              {tick !== 0 && <line x1={h.x} y1={end} x2={h.x + tick} y2={end} strokeOpacity={0.85} />}
              <circle cx={h.x} cy={h.y} r={8 * r} strokeWidth={2.6} />
              <circle cx={h.x} cy={h.y} r={2.6 * r} fill={C.name} stroke="none" />
            </g>
          );
        })}
      </svg>
      {hung.map((h, k) => {
        const at = starts[k] + 6;
        if (f < at) return null;
        const y0 = h.up ? upY : DOWN_Y;
        const row = (text: string, y: number, spec: TypeSpec, color: string, from: number) => f >= from && (
          <div style={{position: 'absolute', left: h.right ? h.x + 18 : h.x - 18 - 700, width: 700, top: y, height: spec.size * 1.3, overflow: 'hidden', textAlign: h.right ? 'left' : 'right'}}>
            <div
              style={{
                whiteSpace: 'pre', lineHeight: `${spec.size * 1.3}px`, color, fontFamily: '"JetBrains Mono"', fontWeight: spec.weight, fontSize: spec.size, letterSpacing: `${spec.tracking}em`,
                transform: `translateY(${(1 - springAt(f, from, FPS, 'snap')) * 115}%)`,
              }}
            >
              {text}
            </div>
          </div>
        );
        return <React.Fragment key={k}>{row(h.label.name.toUpperCase(), y0 - 10, NAME, C.name, at)}{h.label.line && row(h.label.line, y0 + 42, LINE, C.line, at + 3)}</React.Fragment>;
      })}
      <Captions layouts={props.plan.captions} ink="light" accent="#FF6A60" />
    </AbsoluteFill>
  );
};

export const HOLOGRAM_DEFAULT: ShotProps = {
  id: 'hologram-default', frames: 150, beats: {scan: 30}, captions: [], last: false,
  slots: {place: 'depot', key: 'truck', route: 'gate>dock', labels: [{at: 'gate', name: 'Gate', line: '02:14'}, {at: 'truck', name: 'Truck 3'}, {at: 'dock', name: 'Dock 2', line: '02:16'}]},
};
