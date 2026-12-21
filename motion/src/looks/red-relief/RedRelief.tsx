// Look 6, Red Relief: a black embossed relief map of real land (tools/make/relief.py bakes it from open elevation data), seen
// tilted, lit low from the west, over a black sea with a thin white grid. From frame one the region has a thin red
// outline and white dashes on its land borders, in a slow push and turn; its name writes on in chalk. On its word the
// region floods glowing red outward from its start, a hot rim on the front; a white card drops onto it, slaps down and
// springs to rest; then a neon route draws out, solid over land and in dashes over the sea, and lands: a white dot, one
// ring, the second name. Red and white are the only colours. The last second is completely still.
//
// Slots: map (from tools/make/relief.py; its pictures are the shot's `assets`), name, to (the route's end, when the map has
// one), card {caption, date, emblem (card.ts), tag (1-3 characters)} (optional).
// Beats: `flood` (on its word), `route` (the route sets off, on its word), `card` (default: 16 frames after the flood).
import {Bloom, EffectComposer, Vignette} from '@react-three/postprocessing';
import {ThreeCanvas} from '@remotion/three';
import {Effect, EffectAttribute} from 'postprocessing';
import React, {useMemo} from 'react';
import {AbsoluteFill, CalculateMetadataFunction, useCurrentFrame} from 'remotion';
import {
  AdditiveBlending, BufferAttribute, BufferGeometry, CanvasTexture, CircleGeometry, Color, DoubleSide, NormalBlending, PlaneGeometry, RingGeometry, ShaderMaterial, Vector2, Vector4,
} from 'three';
import {Orbit, OrbitCamera, placeAnchors, project} from '../../kit/camera';
import {Captions, planCaptions} from '../../kit/captions';
import {clamp, easeInCubic, easeInOutSine, easeOutCubic, easeOutQuart, mix} from '../../kit/ease';
import {loadFamilies, useFonts} from '../../kit/fonts';
import {grainUrl} from '../../kit/grain';
import {textProblems} from '../../kit/layout';
import {measureText} from '../../kit/measure';
import {seeded, seedOf} from '../../kit/random';
import {FPS, H, SAFE, W} from '../../kit/safe';
import {Plan, ShotProps, TextBox} from '../../kit/shot';
import {springAt} from '../../kit/spring';
import {CARD, CARD_TEXT, cardTexture, EMBLEMS} from './card';
import {Relief, ReliefMap, useRelief} from './relief';

const C = {
  sea: '#030303', hollow: '#0A0A0A', slope: '#A8A8A8', redDeep: '#9A0A14', red: '#FF5A50', edge: '#FF4D47', neon: '#FF2933', core: '#FFD9D6', chalk: '#FFFFFF', paper: '#EDEAE3', ink: '#24221F', tag: '#C2232E',
};
const PALETTE = Object.values(C);
const MARKER = 'Permanent Marker';
const FAMILIES = [MARKER, CARD_TEXT.family];
const HOLD = 30; // the last second is completely still
const CAPTION_Y = 1372;
const BASE = 0.05; // how far the land stands out of the sea
const UP = 0.4; // ... and its tallest above that
const FOV = 30;

type Card = {caption?: string; date?: string; emblem?: string; tag?: string};
type Slots = {map?: ReliefMap; name?: string; to?: string; card?: Card};
const slotsOf = (p: ShotProps): Slots => p.slots as Slots;

// --- timing and camera ------------------------------------------------------------------------------------------------

const FLOOD = 16; // frames the red takes to fill the region
const DRAW = 30; // ... and the route to get there
const WRITE = 14; // ... and a name to write on

const timesOf = (props: ShotProps) => {
  const problems: string[] = [];
  const b = props.beats;
  const s = slotsOf(props);
  const restAt = props.frames - HOLD;
  const flood = typeof b.flood === 'number' ? b.flood : 30;
  if (typeof b.flood !== 'number') problems.push('beat "flood" (the region turns red) is missing');
  const travels = Boolean(s.map?.route);
  const card = typeof b.card === 'number' ? b.card : flood + FLOOD;
  const route = typeof b.route === 'number' ? b.route : flood + 34;
  if (travels && typeof b.route !== 'number') problems.push('beat "route" (the route sets off) is missing');
  const draw = Math.max(18, Math.min(DRAW, restAt - 14 - route)); // a little quicker when its word comes late
  const lands = route + draw;
  if (travels && route < flood + 10) problems.push('the route sets off before the region has flooded');
  if (travels && lands + 13 > restAt) problems.push(`the route is still landing at the hold (frame ${restAt})`);
  if (s.card && card + 20 > restAt) problems.push(`the card is still landing at the hold (frame ${restAt})`);
  if (flood + FLOOD > restAt) problems.push(`the region is still flooding at the hold (frame ${restAt})`);
  return {flood, card, route, draw, lands, travels, restAt, problems};
};

const REST: Orbit = {target: [0, 0.1, 0], radius: 23.9, azimuth: 3, elevation: 40, fov: FOV, middle: [540, 795], near: 4, far: 90};
const cameraAt = (f: number, restAt: number): Orbit => {
  const q = 1 - (1 - clamp(f / restAt)) ** 1.9;
  return {...REST, radius: REST.radius * mix(1.16, 1, q), azimuth: mix(-10, REST.azimuth, q)};
};

// --- where the names and the card go --------------------------------------------------------------------------------------

const NAME_PX = 150; // the names' letters on their pictures
const NAME_UNIT = 0.0043; // floor units per px of them
const nameOf = (text: string, scale = 1) => {
  const w = measureText(text.toUpperCase(), {family: MARKER, weight: 400, size: NAME_PX, tracking: 0.05});
  const k = Math.min(1, 720 / w) * scale;
  return {w: w * NAME_UNIT * k, h: NAME_PX * 0.76 * NAME_UNIT * k, k};
};
type Spot = {x: number; y: number; w: number; h: number; k: number};
type Box = [number, number, number, number];
const boxOf = (pts: [number, number][]): Box => [Math.min(...pts.map((p) => p[0])), Math.min(...pts.map((p) => p[1])), Math.max(...pts.map((p) => p[0])), Math.max(...pts.map((p) => p[1]))];
const LIE = 0.12; // how high a name hangs over the land
const floorBox = (s: Spot): Box => boxOf([[-1, -1], [1, -1], [1, 1], [-1, 1]].map(([a, b]) => project([s.x + (a * s.w) / 2, LIE, -(s.y + (b * s.h) / 2)], REST)));
const LEAN = 0.72; // radians the card's top is raised off the map, towards the camera
const cardBox = (x: number, y: number): Box =>
  boxOf([[-1, 0], [1, 0], [1, 1], [-1, 1]].map(([a, b]) => project([x + (a * CARD.w) / 2, 0.15 + b * CARD.h * Math.sin(LEAN), -(y + b * CARD.h * Math.cos(LEAN))], REST)));
const overlap = (a: Box, b: Box, gap = 14) => Math.max(0, Math.min(a[2], b[2]) - Math.max(a[0], b[0]) + gap) * Math.max(0, Math.min(a[3], b[3]) - Math.max(a[1], b[1]) + gap);
const outside = (b: Box, low = 1322) => Math.max(0, SAFE.x0 + 6 - b[0]) + Math.max(0, b[2] - SAFE.x1 + 6) + Math.max(0, SAFE.y0 + 10 - b[1]) + Math.max(0, b[3] - low);

/** Names and card where they're whole on the frame and clear of the route, the dots and one another. */
const layoutOf = (s: Slots): {name?: Spot; to?: Spot; card?: {x: number; y: number}; boxes: {name?: Box; to?: Box; card?: Box}; bad: string[]} => {
  const map = s.map!;
  const [sx, sy] = map.start;
  const way = (map.route ?? []).filter((_, i) => i % 4 === 0).map(([x, y]) => project([x, LIE, -y], REST));
  const dots = [map.start, ...(map.to ? [map.to] : [])].map(([x, y]) => project([x, LIE, -y], REST));
  const onWay = (b: Box) => way.filter(([x, y]) => x > b[0] - 16 && x < b[2] + 16 && y > b[1] - 12 && y < b[3] + 12).length * 900 + dots.filter(([x, y]) => x > b[0] - 22 && x < b[2] + 22 && y > b[1] - 18 && y < b[3] + 18).length * 6000;
  const best = <T,>(list: T[], cost: (v: T, i: number) => number): [T, number] => list.reduce<[T, number]>((m, v, i) => {
    const c = cost(v, i) + i * 60;
    return c < m[1] ? [v, c] : m;
  }, [list[0], Infinity]);
  const bad: string[] = [];
  const out: ReturnType<typeof layoutOf> = {boxes: {}, bad};
  const round = ([x, y]: [number, number], n: ReturnType<typeof nameOf>): Spot[] => [
    [n.w / 2 + 0.28, 0.62], [-n.w / 2 - 0.28, 0.62], [n.w / 2 + 0.32, 0], [-n.w / 2 - 0.32, 0], [0, 0.72], [0.5, -0.8], [-0.5, -0.8], [n.w / 2 + 0.1, 1.2], [-n.w / 2 - 0.1, 1.2], [0, -0.85],
  ].map(([dx, dy]) => ({x: x + dx, y: y + dy, w: n.w, h: n.h, k: n.k}));
  // the name and the card are placed together, so neither takes the other's only good place
  const names = s.name ? round(map.start, nameOf(s.name)) : [];
  const spots = s.card ? [1.5, 1.2, 1.9, 0.9, 0.4, 0, 2.3].flatMap((dx) => [-3.0, -2.5, -2.0, -1.4, -0.6].flatMap((dy): [number, number][] => [[sx + dx, sy + dy], [sx - dx, sy + dy]])) : [];
  const costs = names.map((v) => outside(floorBox(v)) * 300 + onWay(floorBox(v)));
  const cards = spots.map(([x, y]) => cardBox(x, y));
  const cardCosts = cards.map((b) => outside(b) * 300 + onWay(b));
  let top = Infinity;
  let [ni, ci] = [0, 0];
  for (let n = 0; n < Math.max(1, names.length); n++)
    for (let c = 0; c < Math.max(1, cards.length); c++) {
      const cost = (names[n] ? costs[n] + n * 60 : 0) + (cards[c] ? cardCosts[c] + c * 12 : 0) + (names[n] && cards[c] ? overlap(cards[c], floorBox(names[n])) * 3 : 0);
      if (cost < top) [top, ni, ci] = [cost, n, c];
    }
  let nameBox: Box | undefined;
  if (names[ni]) {
    out.name = names[ni];
    nameBox = out.boxes.name = floorBox(names[ni]);
  }
  if (cards[ci]) {
    out.card = {x: spots[ci][0], y: spots[ci][1]};
    out.boxes.card = cards[ci];
  }
  if (top > 5000) bad.push(`there's no clear place for ${[s.name && `"${s.name}"`, s.card && 'the card'].filter(Boolean).join(' and ')} by its dot`);
  if (s.to && map.to) {
    const [spot, cost] = best(round(map.to, nameOf(s.to, 1.12)).sort((a, b) => Math.abs(a.x - map.to![0]) - Math.abs(b.x - map.to![0])), (v) => outside(floorBox(v)) * 300 + onWay(floorBox(v)) + (nameBox ? overlap(floorBox(v), nameBox) : 0));
    out.to = spot;
    out.boxes.to = floorBox(spot);
    if (cost > 5000) bad.push(`there's no clear place for "${s.to}" by its dot`);
  }
  return out;
};

export const planRedRelief = async (props: ShotProps): Promise<Plan> => {
  await loadFamilies(FAMILIES);
  const s = slotsOf(props);
  const t = timesOf(props);
  const cap = planCaptions(props.captions, CAPTION_Y);
  const texts: TextBox[] = [...cap.boxes];
  const problems = [...t.problems];
  const base = {look: 'red-relief', frames: props.frames, restAt: t.restAt, captions: cap.layouts, palette: PALETTE};
  if (!s.map) return {...base, beats: {flood: t.flood}, texts, problems: ['the map is missing (tools/make/relief.py bakes it)', ...problems]};
  const l = layoutOf(s);
  const add = (id: string, text: string, box: Box | undefined, from: number, size: number) =>
    box && texts.push({id, text, box: box.map(Math.round) as Box, from, to: props.frames, size: Math.round(size)});
  add('name', (s.name ?? '').toUpperCase(), l.boxes.name, 5, l.boxes.name ? l.boxes.name[3] - l.boxes.name[1] : 0);
  add('to', (s.to ?? '').toUpperCase(), l.boxes.to, t.lands + 1, l.boxes.to ? l.boxes.to[3] - l.boxes.to[1] : 0);
  if (s.card && l.boxes.card) {
    const px = (l.boxes.card[2] - l.boxes.card[0]) / CARD.px[0];
    add('card', [s.card.caption, s.card.date].filter(Boolean).join(' / '), l.boxes.card, t.card, CARD_TEXT.date * 0.75 * px);
    if (s.card.emblem && !EMBLEMS[s.card.emblem]) problems.push(`there's no emblem "${s.card.emblem}" (${Object.keys(EMBLEMS).join(', ')})`);
    if ((s.card.tag ?? '').length > 3) problems.push(`the card's tag holds three characters at most ("${s.card.tag}")`);
    for (const line of [s.card.caption, s.card.date]) if (line && measureText(line, {family: CARD_TEXT.family, weight: 400, size: 84}) > CARD_TEXT.max) problems.push(`"${line}" is too long for the card`);
  }
  if (s.to && !s.map.to) problems.push('the map has no route for its second name');
  const {placed, problems: off} = placeAnchors([
    {id: 'start', point: [s.map.start[0], 0.1, -s.map.start[1]], orbit: REST, frame: t.restAt}, ...(s.map.to ? [{id: 'end', point: [s.map.to[0], 0.1, -s.map.to[1]] as [number, number, number], orbit: REST, frame: t.restAt}] : []),
  ]);
  return {
    ...base, beats: {flood: t.flood, ...(s.card ? {card: t.card} : {}), ...(t.travels ? {route: t.route, lands: t.lands} : {})}, texts, anchors: placed, problems: [...problems, ...l.bad, ...off, ...cap.problems, ...textProblems(texts)],
  };
};

export const redReliefMetadata: CalculateMetadataFunction<ShotProps> = async ({props}) => ({
  durationInFrames: props.frames, props: {...props, plan: await planRedRelief(props)},
});

// --- land and sea ----------------------------------------------------------------------------------------------------------

const COMMON = `
uniform sampler2D uMap; uniform vec4 uRect; uniform vec2 uStart; uniform float uReach, uFlood;
float h21(vec2 p) { vec3 q = fract(vec3(p.xyx) * 0.1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }
float vn(vec2 p) { vec2 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f);
  return mix(mix(h21(i), h21(i + vec2(1, 0)), f.x), mix(h21(i + vec2(0, 1)), h21(i + vec2(1, 1)), f.x), f.y); }
vec4 at(vec2 p) { return texture2D(uMap, vec2((p.x - uRect.x) / (uRect.z - uRect.x), (uRect.w - p.y) / (uRect.w - uRect.y))); }
float rise(vec4 m) { return smoothstep(-0.6, 3.2, m.g) * (${BASE.toFixed(3)} + ${UP.toFixed(3)} * m.a); }
float when(vec2 p) { return (length(p - uStart) + 0.5 * (vn(p * 1.5) - 0.5) + 0.16 * (vn(p * 6.0) - 0.5)) / uReach; } // when the flood gets there
vec3 lin(vec3 c) { return pow(max(c, 0.0), vec3(2.2)); }`;

const LAND_VERT = `varying vec2 vP; ${COMMON}
void main() { vP = vec2(position.x, -position.z); vec3 q = position; q.y = rise(at(vP)); gl_Position = projectionMatrix * modelViewMatrix * vec4(q, 1.0); }`;

const LAND_FRAG = `varying vec2 vP; ${COMMON}
float crumple(vec2 p) { float a = 0.5, s = 0.0; for (int k = 0; k < 4; k++) { s += a * (1.0 - abs(2.0 * vn(p) - 1.0)); p = mat2(1.6, 1.2, -1.2, 1.6) * p + 7.7; a *= 0.52; } return s; }
float full(vec2 p) { vec4 m = at(p); return rise(m) + ${(UP * 0.55).toFixed(3)} * (m.r - m.a) + (0.02 + 0.03 * min(1.0, m.r)) * crumple(p * 7.5) * smoothstep(0.0, 5.0, m.g); }
void main() {
  vec4 m = at(vP);
  float seen = smoothstep(-0.7, 0.7, m.g) * smoothstep(-7.5, -6.3, vP.y);
  if (seen < 0.01) discard;
  const float e = 0.011;
  float h = full(vP);
  vec3 n = normalize(vec3(full(vP - vec2(e, 0)) - full(vP + vec2(e, 0)), 2.0 * e, full(vP + vec2(0, e)) - full(vP - vec2(0, e))));
  const vec3 L = normalize(vec3(-0.86, 0.43, 0.3)); // low, from the west
  float lit = max(0.0, dot(n, L)) / L.y; // 1 on the flat
  float h0 = rise(m) + 0.012, dark = 1.0;
  for (int k = 1; k <= 12; k++) { // the land's own shadows
    float d = 0.028 * float(k) * (1.0 + 0.07 * float(k));
    vec2 q = vP + normalize(vec2(L.x, -L.z)) * d;
    dark = min(dark, 1.0 - smoothstep(0.0, 0.05, rise(at(q)) - h0 - d * 0.47));
  }
  lit *= mix(0.22, 1.0, dark);
  float s = pow(smoothstep(0.0, 2.5, lit), 1.35);
  float grain = 0.86 + 0.28 * h21(floor(vP * 170.0));
  vec3 grey = mix(vec3(${rgb(C.hollow)}), vec3(${rgb(C.slope)}), min(s, 0.86)) * grain;
  float far = (1.0 - 0.8 * smoothstep(3.6, 11.5, vP.y)) * smoothstep(-7.4, -4.6, vP.y); // dark far off, and where the map ends nearby
  vec3 col = lin(grey) * far;
  float t = when(vP);
  float inside = smoothstep(-0.8, 0.8, m.b);
  float on = inside * (1.0 - smoothstep(uFlood - 0.02, uFlood + 0.004, t));
  vec3 red = mix(vec3(${rgb(C.redDeep)}) * 0.62, vec3(${rgb(C.red)}), clamp(s * 0.92 + 0.02, 0.0, 1.0)) * (0.92 + 0.14 * (grain - 0.86) / 0.28);
  col = mix(col, lin(red) * 1.12, on);
  float rim = inside * exp(-(t - uFlood) * (t - uFlood) / 0.0004) * step(0.001, uFlood) * step(uFlood, 1.12);
  col += lin(vec3(1.0, 0.72, 0.66)) * rim * 1.7;
  float flooded = 1.0 - smoothstep(uFlood - 0.02, uFlood + 0.004, t);
  col += lin(vec3(${rgb(C.neon)})) * exp(m.b / 24.0) * (1.0 - inside) * flooded * 0.3; // its light on the land next to it
  float shore = 1.0 - smoothstep(5.0, 9.0, m.g);
  float line = (1.0 - smoothstep(0.8, 1.9, abs(m.b - 0.5))) * shore;
  col = mix(col, lin(vec3(${rgb(C.edge)})) * mix(1.0, 2.6, flooded), line);
  gl_FragColor = vec4(col, seen);
}`;

const SEA_FRAG = `varying vec2 vP; ${COMMON}
void main() {
  vec4 m = at(vP);
  vec3 col = lin(vec3(${rgb(C.sea)}));
  vec2 g = mat2(0.891, 0.454, -0.454, 0.891) * vP / 0.98;
  vec2 w = fwidth(g);
  vec2 d = abs(fract(g - 0.5) - 0.5);
  vec2 l = 1.0 - smoothstep(w * 0.55, w * 1.35, d);
  float grid = max(l.x, l.y) * (1.0 - 0.85 * smoothstep(3.0, 13.0, vP.y));
  bool off = vP.x < uRect.x || vP.x > uRect.z || vP.y < uRect.y || vP.y > uRect.w;
  float out1 = off ? 99.0 : max(0.0, -m.b) / 125.0; // units from the region
  float flooded = (1.0 - smoothstep(uFlood - 0.3, uFlood, when(vP))) * smoothstep(-7.8, -5.6, vP.y) * (1.0 - smoothstep(12.0, 13.8, vP.y)) * (1.0 - smoothstep(5.6, 6.35, abs(vP.x)));
  col += lin(vec3(0.62)) * grid * 0.62;
  col += lin(vec3(${rgb(C.neon)})) * (0.42 * exp(-out1 / 0.16) + 0.11 * exp(-out1 / 0.5)) * flooded;
  float line = 1.0 - smoothstep(0.7, 1.8, abs(m.b - 0.2));
  if (!off) col = mix(col, lin(vec3(${rgb(C.edge)})) * mix(1.0, 2.6, flooded), line);
  gl_FragColor = vec4(col, 1.0);
}`;
const SEA_VERT = `varying vec2 vP; void main() { vP = vec2(position.x, -position.z); gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }`;

function rgb(hex: string): string {
  return [1, 3, 5].map((i) => (parseInt(hex.slice(i, i + 2), 16) / 255).toFixed(4)).join(', ');
}

/** The baked piece as a fine sheet, for the land's shader to raise. */
const sheet = (rect: ReliefMap['rect'], nx: number, ny: number): BufferGeometry => {
  const g = new PlaneGeometry(rect[2] - rect[0], rect[3] - rect[1], nx, ny);
  g.rotateX(-Math.PI / 2);
  g.translate((rect[0] + rect[2]) / 2, 0, -(rect[1] + rect[3]) / 2);
  return g;
};

// --- lines on the map (borders, the route) -----------------------------------------------------------------------------------

type P3 = [number, number, number]; // x, y, and a mark carried along (1: over land)
const ribbon = (line: P3[], width: number, cut = Infinity): BufferGeometry => {
  const pos: number[] = [];
  const info: number[] = []; // along, across (0-1), mark
  const ix: number[] = [];
  let gone = 0;
  let n = 0;
  for (let i = 0; i < line.length; i++) {
    let [x, y, m] = line[i];
    const [a, b] = [line[Math.max(0, i - 1)], line[Math.min(line.length - 1, i + 1)]];
    const l = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1;
    const [dx, dy] = [(b[0] - a[0]) / l, (b[1] - a[1]) / l];
    let stop = false;
    if (i) {
      const step = Math.hypot(x - line[i - 1][0], y - line[i - 1][1]);
      if (gone + step >= cut) {
        const t = (cut - gone) / (step || 1);
        x = mix(line[i - 1][0], x, t);
        y = mix(line[i - 1][1], y, t);
        gone = cut;
        stop = true;
      } else gone += step;
    }
    for (const s of [0, 1]) {
      pos.push(x - dy * width * (s - 0.5), 0, -(y + dx * width * (s - 0.5)));
      info.push(gone, s, m);
    }
    if (n) ix.push(2 * n - 2, 2 * n, 2 * n - 1, 2 * n - 1, 2 * n, 2 * n + 1);
    n++;
    if (stop) break;
  }
  const g = new BufferGeometry();
  g.setAttribute('position', new BufferAttribute(new Float32Array(pos), 3));
  g.setAttribute('info', new BufferAttribute(new Float32Array(info), 3));
  g.setIndex(ix);
  return g;
};
const lengthOf = (l: P3[]) => l.slice(1).reduce((s, p, i) => s + Math.hypot(p[0] - l[i][0], p[1] - l[i][1]), 0);

const LINE_VERT = `attribute vec3 info; varying vec3 vI; ${COMMON}
void main() { vI = info; vec2 p = vec2(position.x, -position.z); vec3 q = position;
  float h = 0.0; for (int k = 0; k < 4; k++) { vec2 o = vec2(k < 2 ? -0.05 : 0.05, (k == 0 || k == 2) ? -0.05 : 0.05); h += rise(at(p + o)) * 0.25; }
  q.y = h + 0.035; gl_Position = projectionMatrix * modelViewMatrix * vec4(q, 1.0); }`;
const LINE_FRAG = `varying vec3 vI; uniform vec3 uColor; uniform float uSoft, uEnd; uniform vec4 uDash; // dash length, share drawn, 1: only over the sea, the line's head
void main() {
  float side = abs(vI.y - 0.5) * 2.0;
  float a = uSoft > 0.5 ? pow(max(0.0, 1.0 - side), 2.2) : 1.0 - smoothstep(0.8, 1.0, side);
  float d = abs(fract(vI.x / uDash.x) - 0.5) * 2.0; // 0 in a dash's middle
  float gap = 1.0 - smoothstep(uDash.y - 0.06, uDash.y + (uSoft > 0.5 ? 0.45 : 0.06), d);
  if (uDash.z > 0.5) gap = mix(gap, 1.0, smoothstep(0.3, 0.7, vI.z));
  gl_FragColor = vec4(uColor, a * gap);
}`;

/** Softens only the far edge, as a tilted lens does. */
class FarBlur extends Effect {
  constructor() {
    super('FarBlur', `void mainImage(const in vec4 inputColor, const in vec2 uv, out vec4 outputColor) {
  float r = 11.0 * smoothstep(0.76, 1.0, uv.y);
  if (r < 0.5) { outputColor = inputColor; return; }
  vec4 s = inputColor; float n = 1.0;
  for (int k = 1; k <= 40; k++) { float a = float(k) * 2.39996323, d = sqrt(float(k) / 40.0) * r; s += texture2D(inputBuffer, uv + vec2(cos(a), sin(a)) * d * texelSize); n += 1.0; }
  outputColor = s / n;
}`, {attributes: EffectAttribute.CONVOLUTION});
  }
}

// --- names ---------------------------------------------------------------------------------------------------------------------

const PAD = 60;
/** A name in worn chalk, with its soft glow in a second channel. */
const chalk = (text: string): {t: CanvasTexture; w: number; h: number} => {
  const spec = {family: MARKER, weight: 400, size: NAME_PX, tracking: 0.05};
  const w = Math.ceil(measureText(text, spec)) + PAD * 2;
  const h = Math.ceil(NAME_PX * 0.76) + PAD * 2;
  const draw = (blur: number) => {
    const c = document.createElement('canvas');
    c.width = w;
    c.height = h;
    const g = c.getContext('2d')!;
    g.fillStyle = '#000';
    g.fillRect(0, 0, w, h);
    if (blur) g.filter = `blur(${blur}px)`;
    g.font = `400 ${NAME_PX}px "${MARKER}"`;
    g.letterSpacing = `${spec.tracking * NAME_PX}px`;
    g.fillStyle = '#fff';
    g.fillText(text, PAD, h - PAD - 2);
    return g;
  };
  const sharp = draw(0);
  const soft = draw(16).getImageData(0, 0, w, h);
  const im = sharp.getImageData(0, 0, w, h);
  const rnd = seeded(seedOf(text));
  const blot: number[] = Array.from({length: Math.ceil(w / 3) * Math.ceil(h / 3)}, () => rnd());
  for (let y = 0; y < h; y++)
    for (let x = 0; x < w; x++) {
      const k = (y * w + x) * 4;
      const worn = blot[Math.floor(y / 3) * Math.ceil(w / 3) + Math.floor(x / 3)] > 0.9 ? 0.45 : 1; // missing specks, like chalk on rock
      im.data[k] *= worn * (0.88 + 0.12 * rnd());
      im.data[k + 1] = soft.data[k];
      im.data[k + 2] = 0;
    }
  sharp.filter = 'none';
  sharp.putImageData(im, 0, 0);
  const t = new CanvasTexture(sharp.canvas);
  t.anisotropy = 8;
  return {t, w, h};
};

const Name: React.FC<{text: string; spot: Spot; height: number; q: number}> = ({text, spot, height, q}) => {
  const made = useMemo(() => chalk(text.toUpperCase()), [text]);
  if (q <= 0) return null;
  const k = NAME_UNIT * spot.k;
  return (
    <mesh position={[spot.x, height, -spot.y]} rotation={[-Math.PI / 2, 0, 0]} renderOrder={20}>
      <planeGeometry args={[made.w * k, made.h * k]} />
      <shaderMaterial
        transparent depthTest={false} depthWrite={false} uniforms={{uT: {value: made.t}, uQ: {value: 0}}} uniforms-uQ-value={mix(PAD / made.w - 0.02, 1.02 - PAD / made.w, q)}
        vertexShader="varying vec2 vUv; void main() { vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }"
        fragmentShader="varying vec2 vUv; uniform sampler2D uT; uniform float uQ; void main() { vec2 c = texture2D(uT, vUv).rg; float w = 1.0 - smoothstep(uQ - 0.012, uQ + 0.004, vUv.x + 0.012 * sin(vUv.y * 31.0)); gl_FragColor = vec4(vec3(0.86), max(c.r, c.g * 0.26) * w); }"
      />
    </mesh>
  );
};

// --- the scene --------------------------------------------------------------------------------------------------------------------

const dotGeo = new CircleGeometry(1, 36);
const ringGeo = new RingGeometry(0.86, 1, 64);

const Scene: React.FC<{slots: Slots; relief: Relief; frame: number; t: ReturnType<typeof timesOf>}> = ({slots: s, relief, frame: f, t}) => {
  const map = s.map!;
  const l = useMemo(() => layoutOf(s), [s]);
  const land = useMemo(() => sheet(map.rect, 620, 1060), [map]);
  const uniforms = useMemo(() => ({
    uMap: {value: relief.texture}, uRect: {value: new Vector4(...map.rect)}, uStart: {value: new Vector2(...map.start)}, uReach: {value: map.reach * 1.04}, uFlood: {value: 0},
  }), [relief, map]);
  const landMat = useMemo(() => new ShaderMaterial({uniforms, vertexShader: LAND_VERT, fragmentShader: LAND_FRAG, transparent: true, depthWrite: true}), [uniforms]);
  const seaMat = useMemo(() => new ShaderMaterial({uniforms, vertexShader: SEA_VERT, fragmentShader: SEA_FRAG, depthWrite: false}), [uniforms]);
  const line = (color: string, strength: number, soft: boolean, dash: [number, number, number], add: boolean) =>
    new ShaderMaterial({
      uniforms: {...uniforms, uColor: {value: new Color(color).multiplyScalar(strength)}, uSoft: {value: soft ? 1 : 0}, uDash: {value: new Vector4(...dash, 0)}, uEnd: {value: 0}},
      vertexShader: LINE_VERT, fragmentShader: LINE_FRAG, transparent: true, depthTest: false, depthWrite: false, side: DoubleSide, blending: add ? AdditiveBlending : NormalBlending,
    });
  const mats = useMemo(() => ({
    border: line('#FFFFFF', 0.95, false, [0.2, 0.56, 0], false),
    glow: line(C.neon, 0.85, true, [0.5, 0.5, 1], true), neon: line(C.neon, 2.1, false, [0.5, 0.56, 1], false), core: line(C.core, 1.5, false, [0.5, 0.5, 1], false),
  }), [uniforms]);
  const borders = useMemo(() => map.borders.map((b) => ribbon(b.map(([x, y]): P3 => [x, y, 1]), 0.036)), [map]);
  const card = useMemo(() => (s.card ? cardTexture(s.card.caption ?? '', s.card.date ?? '', s.card.emblem ?? 'ship', s.card.tag ?? '') : null), [s.card]);
  const total = useMemo(() => (map.route ? lengthOf(map.route) : 0), [map]);

  // the flood: at once at full speed, easing a little at the far coasts
  const fq = clamp((f - t.flood) / FLOOD);
  uniforms.uFlood.value = f < t.flood ? -1 : 1.16 * (0.55 * fq + 0.45 * easeOutCubic(fq)) + 0.004 + Math.max(0, f - t.flood - FLOOD) * 0.14; // and on over the sea, as its light
  const way = t.travels && f >= t.route ? easeInOutSine(clamp((f - t.route + 1) / (t.draw + 1))) * total : 0;
  const floor = (p: [number, number]) => BASE + UP * relief.heightAt(...p);
  const landed = t.lands - 1;
  const pop = t.travels ? springAt(f, landed, FPS, 'pop') : 0;
  const ripple = t.travels ? clamp((f - landed - 1) / 11) : 0;
  const head = useMemo(() => {
    if (!map.route || way <= 0 || f >= t.lands) return null;
    let gone = 0;
    for (let i = 1; i < map.route.length; i++) {
      const [a, b] = [map.route[i - 1], map.route[i]];
      const d = Math.hypot(b[0] - a[0], b[1] - a[1]);
      if (gone + d >= way) return [mix(a[0], b[0], (way - gone) / d), mix(a[1], b[1], (way - gone) / d)] as [number, number];
      gone += d;
    }
    return null;
  }, [map, way, f, t.lands]);

  // the card: falls, slaps down leaning too far back, and its tilt springs to rest
  const drop = clamp((f - t.card) / 7);
  const lean = f < t.card + 7 ? mix(1.15, 0.28, easeInCubic(drop)) : mix(0.28, LEAN, springAt(f, t.card + 7, FPS, 'pop'));
  const high = 4.6 * (1 - easeInCubic(drop));
  const cardY = l.card ? floor([l.card.x, l.card.y]) * 0.6 + 0.04 : 0;
  return (
    <>
      <mesh material={seaMat} renderOrder={0}><primitive object={seaGeo} attach="geometry" /></mesh>
      <mesh geometry={land} material={landMat} renderOrder={1} />
      {borders.map((g, i) => <mesh key={i} geometry={g} material={mats.border} renderOrder={4} />)}
      {way > 0 && ([['glow', 0.62, 5], ['neon', 0.13, 6], ['core', 0.052, 7]] as const).map(([m, w, o]) => <mesh key={m} geometry={ribbon(map.route!, w, way)} material={mats[m]} renderOrder={o} />)}
      {head && (
        <mesh geometry={dotGeo} position={[head[0], floor(head) + 0.05, -head[1]]} rotation={[-Math.PI / 2, 0, 0]} scale={0.1} renderOrder={8}>
          <meshBasicMaterial color={new Color(C.core).multiplyScalar(2.6)} depthTest={false} transparent toneMapped={false} />
        </mesh>
      )}
      <mesh geometry={dotGeo} position={[map.start[0], floor(map.start) + 0.05, -map.start[1]]} rotation={[-Math.PI / 2, 0, 0]} scale={0.1} renderOrder={9}>
        <meshBasicMaterial color="#FFFFFF" depthTest={false} transparent toneMapped={false} />
      </mesh>
      {map.to && pop > 0 && (
        <group position={[map.to[0], floor(map.to) + 0.05, -map.to[1]]} rotation={[-Math.PI / 2, 0, 0]}>
          <mesh geometry={dotGeo} scale={0.125 * pop} renderOrder={9}><meshBasicMaterial color={new Color('#FFFFFF').multiplyScalar(1.25)} depthTest={false} transparent toneMapped={false} /></mesh>
          {ripple > 0 && ripple < 1 && (
            <mesh geometry={ringGeo} scale={mix(0.14, 0.95, easeOutQuart(ripple))} renderOrder={9}><meshBasicMaterial color="#FFFFFF" opacity={(1 - ripple) ** 1.5} depthTest={false} transparent toneMapped={false} /></mesh>
          )}
        </group>
      )}
      {l.name && s.name && <Name text={s.name} spot={l.name} height={Math.max(LIE, floor([l.name.x, l.name.y]) * 0.7)} q={clamp((f - 4) / WRITE)} />}
      {l.to && s.to && <Name text={s.to} spot={l.to} height={Math.max(LIE, floor([l.to.x, l.to.y]) * 0.7)} q={clamp((f - t.lands - 1) / 11)} />}
      {card && l.card && f >= t.card && (
        <group position={[l.card.x, cardY, -l.card.y]} rotation={[0, -0.09, 0]}>
          <mesh position={[0.12, 0.02, -CARD.h * 0.42]} rotation={[-Math.PI / 2, 0, 0]} renderOrder={10} scale={[1 + high * 0.14, 1 + high * 0.14, 1]}>
            <planeGeometry args={[CARD.w * 1.5, CARD.h * 1.35]} />
            <shaderMaterial transparent depthTest={false} depthWrite={false} uniforms={{uA: {value: 0}}} uniforms-uA-value={0.78 * (0.35 + 0.65 * drop)}
              vertexShader="varying vec2 vUv; void main() { vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }"
              fragmentShader="varying vec2 vUv; uniform float uA; void main() { vec2 d = abs(vUv - 0.5) * 2.0; float a = (1.0 - smoothstep(0.35, 1.0, d.x)) * (1.0 - smoothstep(0.35, 1.0, d.y)); gl_FragColor = vec4(vec3(0.0), a * uA); }" />
          </mesh>
          <group position={[0, high, 0]} rotation={[-(Math.PI / 2 - lean), 0, 0.03]}>
            <mesh position={[0, CARD.h / 2, -0.02]} renderOrder={11}><planeGeometry args={[CARD.w * 1.012, CARD.h * 1.01]} /><meshBasicMaterial color="#8F8A80" depthTest={false} transparent toneMapped={false} side={DoubleSide} /></mesh>
            <mesh position={[0, CARD.h / 2, 0]} renderOrder={12}><planeGeometry args={[CARD.w, CARD.h]} /><meshBasicMaterial map={card} depthTest={false} transparent toneMapped={false} side={DoubleSide} /></mesh>
          </group>
        </group>
      )}
    </>
  );
};
const seaGeo = (() => {
  const g = new PlaneGeometry(90, 70, 1, 1);
  g.rotateX(-Math.PI / 2);
  g.translate(0, 0, -16);
  return g;
})();

export const RedRelief: React.FC<ShotProps> = (props) => {
  const ready = useFonts(FAMILIES);
  const frame = useCurrentFrame();
  const t = useMemo(() => timesOf(props), [props, ready]);
  const s = slotsOf(props);
  const relief = useRelief(s.map);
  const far = useMemo(() => new FarBlur(), []);
  if (!ready || !props.plan || !relief || !s.map) return <AbsoluteFill style={{backgroundColor: C.sea}} />;
  const f = Math.min(frame, t.restAt);
  return (
    <AbsoluteFill style={{backgroundColor: C.sea}}>
      <ThreeCanvas width={W} height={H} dpr={1} flat gl={{antialias: false}}>
        <color attach="background" args={[C.sea]} />
        <OrbitCamera orbit={cameraAt(f, t.restAt)} />
        <Scene slots={s} relief={relief} frame={f} t={t} />
        <EffectComposer multisampling={4}>
          <Bloom mipmapBlur luminanceThreshold={0.85} luminanceSmoothing={0.25} intensity={0.9} radius={0.6} />
          <primitive object={far} />
          <Vignette offset={0.32} darkness={0.62} />
        </EffectComposer>
      </ThreeCanvas>
      <AbsoluteFill style={{backgroundImage: `url(${grainUrl(0.06)})`, mixBlendMode: 'overlay'}} />
      <Captions layouts={props.plan.captions} ink="light" accent="#FF5A50" />
    </AbsoluteFill>
  );
};

export const RED_RELIEF_DEFAULT: ShotProps = {id: 'red-relief-default', frames: 150, beats: {flood: 30, route: 66}, captions: [], last: false, slots: {name: 'Spain'}};
