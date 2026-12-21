// Look 7, Deep Time: a cinematic space simulation in a letterboxed window. A black hole (a pure black shadow, a
// hairline white-gold ring tight on its edge, a smoky orange disk whose far side gravity bends up and over the top)
// pulls a passing star apart: the star stretches, tears open, and pours a white-hot stream that falls in, swings up
// the side, passes behind the hole (bent into a bright arc over the top) and wraps round the front into a ring of
// fire, the star's remains still feeding it. One small grey caption in the lower bar: the year rolls up and lands,
// then the line joins it after a thin divider. Time slows to a stop: the last frames hold like a photograph.
//
// The light bending is real (Schwarzschild): each ray's path is integrated once (Binet's equation, tabled by impact
// parameter and angle, which doesn't depend on the camera), and the shader looks up where each pixel's ray crosses
// the disk's plane, first and second time round. The shadow's edge is exact (b = 3√3 M).
//
// Slots: label ("Year"), value (the number it lands on), from (where it starts rolling; default value * 0.961),
// line (the plain line after the divider).
// Beats: `tear` (the star tears open, on its word), `year` (the year lands; default tear + 16), `line` (the line
// joins; default year + 26).
import {Bloom, EffectComposer} from '@react-three/postprocessing';
import {ThreeCanvas} from '@remotion/three';
import React, {useMemo} from 'react';
import {AbsoluteFill, CalculateMetadataFunction, useCurrentFrame} from 'remotion';
import {BufferAttribute, BufferGeometry, Color, DataTexture, DataUtils, HalfFloatType, LinearFilter, RepeatWrapping, RGBAFormat, RGFormat, ShaderMaterial, UnsignedByteType, Vector2, Vector3} from 'three';
import {Captions, planCaptions} from '../../kit/captions';
import {clamp} from '../../kit/ease';
import {loadFamilies, useFonts} from '../../kit/fonts';
import {textProblems} from '../../kit/layout';
import {fontCss, measureText} from '../../kit/measure';
import {grouped, Odometer, OdoStep, odometerWidth} from '../../kit/odometer';
import {through} from '../../kit/path';
import {seeded, seedOf} from '../../kit/random';
import {FPS, H, HOLD_AT_END, HOLD_BEFORE_CUT, SAFE, W} from '../../kit/safe';
import {Plan, ShotProps, TextBox} from '../../kit/shot';
import {springAt} from '../../kit/spring';

const C = {
  space: '#070504',
  ember: '#613821',
  body: '#B26D3C',
  amber: '#EEB86F',
  hot: '#FCFADA',
  ring: '#FFF1E0',
  caption: '#B6B6B4',
  bar: '#000000',
  white: '#FFFFFF',
};
const PALETTE = Object.values(C);
const FAMILY = 'Source Sans 3';
const CAP_FONT = {family: FAMILY, weight: 400, size: 30};
const WIN_TOP = 220; // the letterbox window (px from the top)
const WIN_BOT = 1340;
const YEAR_Y = 1386; // the caption line, in the lower bar (inside the safe box)
const CAPTION_Y = 1226; // spoken captions, low in the window
const CENTRE: [number, number] = [540, 668]; // the black hole on the frame
const ZOOM = 35; // px per M at rest
const INCL = (66 * Math.PI) / 180; // the camera's angle from the disk's axis
const DIVIDER = 40; // px the divider takes (with its gaps)
const TYPE_RATE = 2.2; // characters a frame

// the star and its stream, in the disk's plane (M units)
const R_STAR = 19;
const PSI_STAR = (-80 * Math.PI) / 180; // a little right of straight in front
const R_RING = 10.6;

type Slots = {label?: string; value?: number; from?: number; line?: string};
const slotsOf = (p: ShotProps): Slots => p.slots as Slots;
const restOf = (p: ShotProps): number => p.frames - (p.last ? HOLD_AT_END : HOLD_BEFORE_CUT);

const timesOf = (props: ShotProps) => {
  const problems: string[] = [];
  const restAt = restOf(props);
  const s = slotsOf(props);
  const tear = typeof props.beats.tear === 'number' ? props.beats.tear : 39;
  if (typeof props.beats.tear !== 'number') problems.push('beat "tear" (the star tears open) is missing');
  if (tear < 12) problems.push('the star tears before frame 12: frame one must show it whole');
  const ringAt = Math.min(tear + 72, restAt - 6);
  if (ringAt - tear < 30) problems.push('the shot ends too soon after the tear for the ring of fire to close');
  const year = typeof props.beats.year === 'number' ? props.beats.year : tear + 16;
  const line = typeof props.beats.line === 'number' ? props.beats.line : year + 26;
  if (line < year + 8) problems.push('the line joins before the year has landed');
  const typed = line + 6 + Math.ceil((s.line ?? '').length / TYPE_RATE);
  if (typed > restAt) problems.push(`the line is still typing at the hold (frame ${restAt})`);
  return {tear, ringAt, year, line, typed, restAt, problems};
};
type Times = ReturnType<typeof timesOf>;

// --- the caption ---------------------------------------------------------------------------------------------------

const yearSteps = (s: Slots, at: number): OdoStep[] => {
  const value = Math.round(s.value ?? 0);
  const from = Math.round(s.from ?? value * 0.96112816);
  const fmt = (v: number) => (Math.abs(value) >= 10000 ? grouped(v) : String(Math.round(v)));
  const steps: OdoStep[] = [];
  for (let f = 0; f < at; f += 2) {
    const k = 1 - (1 - f / at) ** 3; // fast, then easing onto the value
    const body = fmt(Math.min(value - 1, Math.floor(from + (value - from) * k)));
    if (!steps.length || steps[steps.length - 1].body !== body) steps.push({at: f, body});
  }
  steps.push({at, body: fmt(value)});
  return steps;
};

const captionLayout = (s: Slots) => {
  const label = `${s.label ?? 'Year'} `;
  const value = Math.round(s.value ?? 0);
  const body = Math.abs(value) >= 10000 ? grouped(value) : String(value);
  const head = measureText(label, CAP_FONT) + odometerWidth(body, CAP_FONT);
  const tail = s.line ? DIVIDER + measureText(s.line, CAP_FONT) : 0;
  return {label, head, tail, width: head + tail};
};

const YearLine: React.FC<{s: Slots; t: Times; f: number}> = ({s, t, f}) => {
  const steps = useMemo(() => yearSteps(s, t.year), [s, t.year]);
  const lay = captionLayout(s);
  const open = s.line && f >= t.line ? Math.max(0, springAt(f, t.line, FPS, 'snap')) : 0;
  const divider = s.line && f >= t.line + 3 ? Math.max(0, springAt(f, t.line + 3, FPS, 'snap')) : 0;
  const shown = s.line && f >= t.line + 6 ? Math.min(s.line.length, Math.floor((f - t.line - 6) * TYPE_RATE) + 1) : 0;
  const lh = CAP_FONT.size * 1.25;
  return (
    <div style={{position: 'absolute', left: 0, width: W, top: YEAR_Y - lh / 2, height: lh, display: 'flex', justifyContent: 'center', alignItems: 'center',
      font: fontCss(CAP_FONT), color: C.caption, whiteSpace: 'pre', lineHeight: `${lh}px`}}>
      <span>{lay.label}</span>
      <Odometer frame={f} steps={steps} font={CAP_FONT} color={C.caption} roll={2} />
      {lay.tail > 0 && (
        <span style={{display: 'inline-block', width: lay.tail * open, height: lh, position: 'relative', overflow: 'hidden'}}>
          <span style={{position: 'absolute', left: DIVIDER / 2 - 0.75, top: lh * 0.2, width: 1.5, height: lh * 0.6 * divider, background: C.caption}} />
          <span style={{position: 'absolute', left: DIVIDER, top: 0}}>{(s.line ?? '').slice(0, shown)}</span>
        </span>
      )}
    </div>
  );
};

// --- the light bending: a table of 1/r along every ray ------------------------------------------------------------
// A ray from the far-away camera with impact parameter b travels in its own plane; with u = 1/r and its angle φ there
// (0 where it starts, far away), u'' = -u + 3u² (M = 1), u(0) = 0, u'(0) = 1/b. The table holds u and whether the
// ray is still on its way (not yet fallen in, not yet gone) at each (b, φ).
const NB = 1024;
const NP = 1024;
const B_MAX = 28;
const B_C = 3 * Math.sqrt(3);
const TAU = Math.PI * 2;

let TABLE: Float32Array | null = null;
const lensTable = (): Float32Array => {
  if (TABLE) return TABLE;
  const out = new Float32Array(NB * NP * 2);
  const SUB = 4;
  const h = TAU / (NP - 1) / SUB;
  const acc = (u: number) => -u + 3 * u * u;
  for (let i = 0; i < NB; i++) {
    const b = (i / (NB - 1)) * B_MAX;
    let u = 0;
    let w = b > 1e-6 ? 1 / b : 1e6;
    let alive = b > 0.05;
    for (let j = 0; j < NP; j++) {
      const o = (j * NB + i) * 2;
      out[o] = alive ? u : u >= 0.5 ? 0.5 : 0;
      out[o + 1] = alive ? 1 : 0;
      if (!alive || j === NP - 1) continue;
      for (let k = 0; k < SUB && alive; k++) {
        // RK4 on (u, w)
        const k1u = w;
        const k1w = acc(u);
        const k2u = w + (h / 2) * k1w;
        const k2w = acc(u + (h / 2) * k1u);
        const k3u = w + (h / 2) * k2w;
        const k3w = acc(u + (h / 2) * k2u);
        const k4u = w + h * k3w;
        const k4w = acc(u + h * k3u);
        u += (h / 6) * (k1u + 2 * k2u + 2 * k3u + k4u);
        w += (h / 6) * (k1w + 2 * k2w + 2 * k3w + k4w);
        if (u >= 0.5) {
          alive = false; // through the horizon
          u = 0.5;
        } else if (u < 0) {
          alive = false; // gone back out to the stars
          u = 0;
        }
      }
    }
  }
  TABLE = out;
  return out;
};

const lensTexture = (tab: Float32Array) => {
  const half = new Uint16Array(tab.length);
  for (let i = 0; i < tab.length; i++) half[i] = DataUtils.toHalfFloat(tab[i]);
  const t = new DataTexture(half, NB, NP, RGFormat, HalfFloatType);
  t.minFilter = LinearFilter;
  t.magFilter = LinearFilter;
  t.generateMipmaps = false;
  t.needsUpdate = true;
  return t;
};

/** The same lookup on the CPU: where the ray through screen point (X, Y) (M units, y up) first crosses the disk. */
const diskOf = (tab: Float32Array, X: number, Y: number): [number, number] | null => {
  const b = Math.hypot(X, Y);
  if (b >= B_MAX) return null;
  const al = Math.atan2(Y, X);
  let phi = Math.atan2(-Math.cos(INCL), Math.sin(INCL) * Math.sin(al));
  if (phi <= 0) phi += Math.PI;
  const x = (b / B_MAX) * (NB - 1);
  const y = (phi / TAU) * (NP - 1);
  const i = Math.min(NB - 2, Math.floor(x));
  const j = Math.min(NP - 2, Math.floor(y));
  const fx = x - i;
  const fy = y - j;
  const at = (ii: number, jj: number, c: number) => tab[(jj * NB + ii) * 2 + c];
  const lerp = (c: number) =>
    (at(i, j, c) * (1 - fx) + at(i + 1, j, c) * fx) * (1 - fy) + (at(i, j + 1, c) * (1 - fx) + at(i + 1, j + 1, c) * fx) * fy;
  const u = lerp(0);
  if (lerp(1) < 0.5 || u <= 0) return null;
  const r = 1 / u;
  return [r * Math.sin(phi) * Math.cos(al), r * (Math.sin(phi) * Math.sin(al) * Math.cos(INCL) - Math.cos(phi) * Math.sin(INCL))];
};

/** Where a point of the disk's plane shows on the frame (M units, y up): the straight view, then corrected for the
 * bending until the ray through it lands on the point. */
const screenOf = (tab: Float32Array, dx: number, dy: number): [number, number] => {
  let X = dx;
  let Y = dy * Math.cos(INCL);
  for (let k = 0; k < 16; k++) {
    const d = diskOf(tab, X, Y);
    if (!d) break;
    X += (dx - d[0]) * 0.8;
    Y += (dy - d[1]) * Math.cos(INCL) * 0.8;
  }
  return [X, Y];
};

// --- the gas's grain: four tiling smoke noises in one small texture ------------------------------------------------
const noiseTexture = () => {
  const N = 256;
  const rnd = seeded(seedOf('deep-time'));
  const layer = (period: number, octaves: number) => {
    const out = new Float32Array(N * N);
    let amp = 1;
    let p = period;
    let total = 0;
    for (let o = 0; o < octaves; o++) {
      const g = Float32Array.from({length: p * p}, () => rnd());
      const cell = N / p;
      for (let y = 0; y < N; y++) {
        for (let x = 0; x < N; x++) {
          const gx = x / cell;
          const gy = y / cell;
          const x0 = Math.floor(gx);
          const y0 = Math.floor(gy);
          const sx = (gx - x0) ** 2 * (3 - 2 * (gx - x0));
          const sy = (gy - y0) ** 2 * (3 - 2 * (gy - y0));
          const v = (a: number, b: number) => g[((b % p) * p + (a % p)) | 0];
          const top = v(x0, y0) * (1 - sx) + v(x0 + 1, y0) * sx;
          const bot = v(x0, y0 + 1) * (1 - sx) + v(x0 + 1, y0 + 1) * sx;
          out[y * N + x] += amp * (top * (1 - sy) + bot * sy);
        }
      }
      total += amp;
      amp *= 0.5;
      p *= 2;
    }
    let lo = Infinity;
    let hi = -Infinity;
    for (const v of out) {
      lo = Math.min(lo, v);
      hi = Math.max(hi, v);
    }
    return out.map((v) => (v - lo) / (hi - lo || total));
  };
  const chans = [layer(8, 4), layer(16, 4), layer(4, 5), layer(32, 3)];
  const data = new Uint8Array(N * N * 4);
  for (let i = 0; i < N * N; i++) for (let c = 0; c < 4; c++) data[i * 4 + c] = Math.round(chans[c][i] * 255);
  const t = new DataTexture(data, N, N, RGBAFormat, UnsignedByteType);
  t.wrapS = RepeatWrapping;
  t.wrapT = RepeatWrapping;
  t.minFilter = LinearFilter;
  t.magFilter = LinearFilter;
  t.generateMipmaps = false;
  t.needsUpdate = true;
  return t;
};

const lin = (hex: string) => {
  const c = new Color(hex); // linear: the composer turns the frame back into sRGB at the end
  return new Vector3(c.r, c.g, c.b);
};

const spaceMaterial = () =>
  new ShaderMaterial({
    depthTest: false,
    depthWrite: false,
    uniforms: {
      uLens: {value: null},
      uNoise: {value: null},
      uRes: {value: new Vector2(W, H)},
      uWin: {value: new Vector2(WIN_TOP, WIN_BOT)},
      uCentre: {value: new Vector2(...CENTRE)},
      uZoom: {value: ZOOM},
      uIncl: {value: INCL},
      uAzim: {value: 0},
      uT: {value: 0},
      uHead: {value: 0},
      uWide: {value: 0},
      uFlare: {value: 0},
      uStarPx: {value: new Vector2()},
      uStarDir: {value: new Vector2(1, 0)},
      uStarR: {value: 20},
      uStretch: {value: 1},
      uDustT: {value: 0},
      uDrift: {value: new Vector2()},
      cSpace: {value: lin(C.space)},
      cEmber: {value: lin(C.ember)},
      cBody: {value: lin(C.body)},
      cAmber: {value: lin(C.amber)},
      cHot: {value: lin(C.hot)},
      cRing: {value: lin(C.ring)},
    },
    vertexShader: /* glsl */ `
      void main() { gl_Position = vec4(position.xy, 0.0, 1.0); }`,
    fragmentShader: /* glsl */ `
      uniform sampler2D uLens; uniform sampler2D uNoise;
      uniform vec2 uRes; uniform vec2 uWin; uniform vec2 uCentre; uniform float uZoom; uniform float uIncl;
      uniform float uAzim; uniform float uT; uniform float uHead; uniform float uWide; uniform float uFlare;
      uniform vec2 uStarPx; uniform vec2 uStarDir; uniform float uStarR; uniform float uStretch;
      uniform float uDustT; uniform vec2 uDrift;
      uniform vec3 cSpace; uniform vec3 cEmber; uniform vec3 cBody; uniform vec3 cAmber; uniform vec3 cHot; uniform vec3 cRing;
      const float PI = 3.14159265; const float TAU = 6.28318531;
      const float BC = ${B_C.toFixed(6)}; const float BMAX = ${B_MAX.toFixed(1)};
      const float NB = ${NB.toFixed(1)}; const float NP = ${NP.toFixed(1)};
      const float R_STAR = ${R_STAR.toFixed(3)}; const float PSI_STAR = ${PSI_STAR.toFixed(5)}; const float R_RING = ${R_RING.toFixed(3)};

      // a hash without sin(): sin() loses precision at large arguments on GPUs and draws patterns into the stars
      float hash(vec2 p) {
        vec3 p3 = fract(vec3(p.xyx) * 0.1031);
        p3 += dot(p3, p3.yzx + 33.33);
        return fract((p3.x + p3.y) * p3.z);
      }

      vec3 fire(float h) {
        vec3 c = mix(cEmber, cBody, smoothstep(0.0, 0.35, h));
        c = mix(c, cAmber, smoothstep(0.35, 0.72, h));
        return mix(c, cHot, smoothstep(0.72, 1.0, h));
      }

      vec2 lens(float b, float phi) {
        vec2 uv = vec2((b / BMAX) * (NB - 1.0) + 0.5, (phi / TAU) * (NP - 1.0) + 0.5) / vec2(NB, NP);
        return texture2D(uLens, uv).rg;
      }

      // the gas at a point of the disk's plane: premultiplied colour and opacity
      vec4 gas(float r, float psi) {
        // the disk: a dense body of smoke turning round, the inside faster (Kepler)
        float a = psi - uT * pow(r / 8.0, -1.5);
        float ua = a / TAU;
        // smoke streaked along the orbit: slow round the hole, quick across it
        vec4 n1 = texture2D(uNoise, vec2(ua * 2.0, r * 0.09));
        vec4 n2 = texture2D(uNoise, vec2(ua * 4.0 + (n1.r - 0.5) * 0.3, r * 0.42 + (n1.g - 0.5) * 0.5));
        float smoke = smoothstep(0.18, 0.95, 0.55 * n1.b + 0.6 * n2.r);
        float body = smoothstep(5.0, 6.0, r) * (1.0 - smoothstep(7.8 + n1.a * 0.7, 10.2 + n1.g * 0.8, r));
        float dD = body * (0.6 + 1.0 * smoke);
        float hD = 0.08 + 0.5 * smoke + 0.12 * (1.0 - smoothstep(6.0, 8.5, r)) - 0.1 * smoothstep(8.5, 10.2, r);
        // the stream: out of the star, round the hole (anticlockwise seen from above), settling onto the ring
        float s = fract((psi - PSI_STAR) / TAU);
        float rc = R_RING + (R_STAR - R_RING) * exp(-s * 5.5);
        float tip = smoothstep(uHead - 0.16, uHead, s);
        float w = (0.3 + uWide * (1.1 * exp(-s * 5.0) + 0.06)) * (0.3 + 0.7 * smoothstep(0.0, 0.07, s)) * (1.0 - 0.6 * tip);
        float along = s * 5.0 - uT * 1.2;
        vec4 n3 = texture2D(uNoise, vec2(along, 0.5 + (r - rc) / w * 0.11));
        vec4 n4 = texture2D(uNoise, vec2(s * 12.0 - uT * 2.0, 0.25 + (r - rc) / w * 0.2));
        float head = 1.0 - smoothstep(uHead - 0.1, uHead, s);
        float start = smoothstep(0.0, 0.012, s);
        float dS = exp(-pow((r - rc) / w, 2.0)) * head * start * (0.35 + 0.75 * n3.r * (0.6 + 0.8 * n4.a)) * 1.7;
        float hot = exp(-s * 5.0);
        float hS = 0.42 + 0.22 * n3.g + hot * (0.25 + 0.45 * uFlare);
        float boost = 2.0 + hot * (0.3 + 1.6 * uFlare);
        // fine glowing grains riding with the gas
        float grain = step(0.985, hash(floor(vec2(ua * 1100.0, r * 36.0))));
        float d = dD + dS;
        float op = 1.0 - exp(-d * 5.0);
        vec3 col = (fire(hD) * dD * (0.5 + 1.0 * smoke + grain * 0.7) + fire(hS) * dS * boost) / max(d, 1e-4);
        return vec4(col * op, op);
      }

      vec3 stars(vec2 px) {
        vec2 sp = px + uDrift;
        vec2 cell = floor(sp / 4.0);
        float h = hash(cell);
        if (h < 0.972) return vec3(0.0);
        vec2 pos = (cell + vec2(hash(cell + 1.7), hash(cell + 3.1))) * 4.0;
        float d2 = dot(sp - pos, sp - pos);
        float k = pow(hash(cell + 5.3), 4.0);
        return vec3(1.0) * (0.05 + 0.9 * k) * exp(-d2 / 0.7);
      }

      void main() {
        vec2 px = vec2(gl_FragCoord.x, uRes.y - gl_FragCoord.y);
        if (px.y < uWin.x || px.y > uWin.y) { gl_FragColor = vec4(0.0, 0.0, 0.0, 1.0); return; }
        vec2 q = (px - uCentre) / uZoom;
        vec2 XY = vec2(q.x, -q.y);
        float b = length(XY);
        float al = atan(XY.y, XY.x);
        float si = sin(uIncl);
        float ci = cos(uIncl);
        float phi1 = atan(-ci, si * sin(al));
        if (phi1 <= 0.0) phi1 += PI;
        vec3 col = vec3(0.0);
        float trans = 1.0;
        for (int k = 0; k < 2; k++) {
          float phi = phi1 + float(k) * PI;
          if (phi >= TAU || b >= BMAX) break;
          vec2 L = lens(b, phi);
          if (L.y < 0.5 || L.x <= 0.0) break;
          float r = 1.0 / L.x;
          if (r < 3.4 || r > 24.0) continue;
          float sp = sin(phi);
          float dx = r * sp * cos(al);
          float dy = r * (sp * sin(al) * ci - cos(phi) * si);
          vec4 g = gas(r, atan(dy, dx) + uAzim) * (k == 0 ? 1.0 : 0.3);
          col += trans * g.rgb;
          trans *= 1.0 - g.a;
        }
        // behind the gas: the shadow and its ring, or the stars
        vec3 back = b < BC ? vec3(0.0) : cSpace + stars(px);
        float e = b - BC;
        float core = exp(-pow(e / 0.03, 2.0));
        float glow = e > 0.0 ? exp(-e / 0.3) : 0.0;
        float lit = 0.55 + 0.45 * max(abs(cos(al)), smoothstep(0.2, 0.9, sin(al)));
        back += cRing * (core * 2.4 + glow * 0.16) * lit;
        col += trans * back;
        // the star (between the hole and the camera): a white-hot body pulled long toward the stream
        vec2 d = px - uStarPx;
        vec2 dir = uStarDir;
        vec2 perp = vec2(-dir.y, dir.x);
        float along = dot(d, dir) - uStarR * (uStretch - 1.0) * 0.55;
        float e2 = pow(along / (uStarR * uStretch), 2.0) + pow(dot(d, perp) / uStarR, 2.0);
        col += cHot * 2.6 * exp(-e2 * 1.8) + cAmber * 0.4 * exp(-sqrt(e2) * 1.1);
        // dust drifting past the lens
        for (int i = 0; i < 4; i++) {
          float fi = float(i);
          vec2 h = vec2(hash(vec2(fi, 1.3)), hash(vec2(fi, 7.9)));
          vec2 p = vec2(h.x * uRes.x, uWin.x + h.y * (uWin.y - uWin.x)) + vec2(-70.0 - 60.0 * h.y, 18.0 - 36.0 * h.x) * uDustT;
          p.x = mod(p.x + 100.0, uRes.x + 200.0) - 100.0;
          float rad = 10.0 + 12.0 * hash(vec2(fi, 4.4));
          float dd = length(px - p) / rad;
          col += vec3(0.5) * 0.022 * exp(-dd * dd * 1.5);
        }
        float n = (hash(gl_FragCoord.xy + fract(uT)) - 0.5) / 255.0;
        gl_FragColor = vec4(col + n, 1.0);
      }`,
  });

const screenTriangle = () => {
  const g = new BufferGeometry();
  g.setAttribute('position', new BufferAttribute(new Float32Array([-1, -1, 0, 3, -1, 0, -1, 3, 0]), 3));
  return g;
};

// --- motion --------------------------------------------------------------------------------------------------------

const T_END = 1.0; // how far the gas turns (rad at r = 8) before time stops

const motionOf = (t: Times) => {
  const r = t.restAt;
  const time = through([{frame: 0, value: 0, slope: (1.8 * T_END) / r}, {frame: r, value: T_END, slope: 0}]);
  const zoom = through([{frame: 0, value: ZOOM * 0.86, slope: (0.14 * ZOOM * 1.7) / r}, {frame: r, value: ZOOM, slope: 0}]);
  const azim = through([{frame: 0, value: 0.09, slope: (-0.09 * 1.7) / r}, {frame: r, value: 0, slope: 0}]);
  const head = through([{frame: t.tear, value: 0.12, slope: 0.03}, {frame: t.ringAt, value: 1, slope: 0}]);
  return (f: number) => {
    const tear = f >= t.tear;
    const pull = clamp(f / t.tear);
    const snap = tear ? Math.max(0, springAt(f, t.tear, FPS, 'pop')) : 0;
    return {
      T: time(f),
      zoom: zoom(f),
      azim: azim(f),
      head: tear ? head(f) : 0.075 + 0.045 * pull,
      wide: tear ? 0.3 + 0.7 * snap : 0.3,
      flare: tear ? 1.3 * Math.exp(-(f - t.tear) / 11) : 0,
      stretch: 1 + 0.35 * pull * pull + 1.25 * snap - 0.45 * Math.max(0, springAt(f, t.tear + 8, FPS, 'soft')),
      radius: 1 - 0.32 * Math.max(0, springAt(f, t.tear, FPS, 'soft')),
    };
  };
};

/** The star on the frame (px) and the way its stream leaves it, for the camera at `azim`. */
const starOn = (tab: Float32Array, zoom: number, azim: number) => {
  const at = (r: number, psi: number): [number, number] => {
    const [X, Y] = screenOf(tab, r * Math.cos(psi - azim), r * Math.sin(psi - azim));
    return [CENTRE[0] + X * zoom, CENTRE[1] - Y * zoom];
  };
  const p = at(R_STAR, PSI_STAR);
  const s = 0.03;
  const q = at(R_RING + (R_STAR - R_RING) * Math.exp(-s * 5.5), PSI_STAR + s * TAU);
  const len = Math.hypot(q[0] - p[0], q[1] - p[1]) || 1;
  return {p, dir: [(q[0] - p[0]) / len, (q[1] - p[1]) / len] as [number, number]};
};

// --- the plan ------------------------------------------------------------------------------------------------------

export const planDeepTime = async (props: ShotProps): Promise<Plan> => {
  await loadFamilies([FAMILY]);
  const t = timesOf(props);
  const s = slotsOf(props);
  const problems = [...t.problems];
  if (typeof s.value !== 'number' || !Number.isFinite(s.value)) problems.push('the year (value) is missing');
  if (!s.line) problems.push('the line after the divider is empty');
  const lay = captionLayout(s);
  if (lay.width > SAFE.x1 - SAFE.x0) problems.push(`the caption line is ${Math.round(lay.width)} px wide, more than the ${SAFE.x1 - SAFE.x0} px there is`);
  const cap = planCaptions(props.captions, CAPTION_Y);
  const lh = CAP_FONT.size * 1.25;
  const x0 = 540 - lay.width / 2;
  const texts: TextBox[] = [
    ...cap.boxes,
    {id: 'year', text: `${lay.label}${s.value}`, box: [x0, YEAR_Y - lh / 2, x0 + lay.head, YEAR_Y + lh / 2].map(Math.round) as TextBox['box'], from: 0, to: props.frames, size: CAP_FONT.size},
  ];
  if (s.line) {
    texts.push({id: 'line', text: s.line, box: [x0 + lay.head + DIVIDER, YEAR_Y - lh / 2, x0 + lay.width, YEAR_Y + lh / 2].map(Math.round) as TextBox['box'], from: t.line, to: props.frames, size: CAP_FONT.size});
  }
  const star = starOn(lensTable(), ZOOM, 0).p;
  return {
    look: 'deep-time',
    frames: props.frames,
    beats: {...props.beats, tear: t.tear, year: t.year, line: t.line, 'ring closes': t.ringAt},
    restAt: t.restAt,
    texts,
    captions: cap.layouts,
    palette: PALETTE,
    anchors: [
      {id: 'black hole', frame: t.restAt, x: CENTRE[0], y: CENTRE[1]},
      {id: 'star', frame: t.restAt, x: Math.round(star[0]), y: Math.round(star[1])},
    ],
    problems: [...problems, ...cap.problems, ...textProblems(texts)],
  };
};

export const deepTimeMetadata: CalculateMetadataFunction<ShotProps> = async ({props}) => {
  const plan = await planDeepTime(props);
  return {durationInFrames: props.frames, props: {...props, plan}};
};

// --- the shot ------------------------------------------------------------------------------------------------------

export const DeepTime: React.FC<ShotProps> = (props) => {
  const ready = useFonts([FAMILY]);
  const frame = useCurrentFrame();
  const t = useMemo(() => timesOf(props), [props, ready]);
  const s = slotsOf(props);
  const move = useMemo(() => motionOf(t), [t]);
  const tab = useMemo(lensTable, []);
  const mat = useMemo(() => {
    const m = spaceMaterial();
    m.uniforms.uLens.value = lensTexture(tab);
    m.uniforms.uNoise.value = noiseTexture();
    return m;
  }, [tab]);
  const tri = useMemo(screenTriangle, []);
  if (!ready || !props.plan) return <AbsoluteFill style={{backgroundColor: C.bar}} />;
  const f = Math.min(frame, t.restAt);
  const m = move(f);
  const star = starOn(tab, m.zoom, m.azim);
  const u = mat.uniforms;
  u.uZoom.value = m.zoom;
  u.uAzim.value = m.azim;
  u.uT.value = m.T;
  u.uHead.value = m.head;
  u.uWide.value = m.wide;
  u.uFlare.value = m.flare;
  u.uStarPx.value.set(star.p[0], star.p[1]);
  u.uStarDir.value.set(star.dir[0], star.dir[1]);
  u.uStarR.value = 1.25 * m.zoom * m.radius;
  u.uStretch.value = m.stretch;
  u.uDustT.value = m.T * 3.2;
  u.uDrift.value.set(m.azim * 160, 0);
  return (
    <AbsoluteFill style={{backgroundColor: C.bar}}>
      <ThreeCanvas width={W} height={H} dpr={1} flat gl={{antialias: false}}>
        <mesh geometry={tri} material={mat} frustumCulled={false} />
        <EffectComposer multisampling={0}>
          <Bloom mipmapBlur luminanceThreshold={0.75} luminanceSmoothing={0.35} intensity={1.2} radius={0.72} />
        </EffectComposer>
      </ThreeCanvas>
      <div style={{position: 'absolute', left: 0, top: 0, width: W, height: WIN_TOP, background: C.bar}} />
      <div style={{position: 'absolute', left: 0, top: WIN_BOT, width: W, height: H - WIN_BOT, background: C.bar}} />
      <YearLine s={s} t={t} f={f} />
      <Captions layouts={props.plan.captions} ink="light" accent={C.amber} />
    </AbsoluteFill>
  );
};

export const DEEP_DEFAULT: ShotProps = {
  id: 'deep-default',
  frames: 150,
  beats: {tear: 39},
  captions: [],
  last: false,
  slots: {label: 'Year', value: 1000000000, line: 'A stray black hole meets its first star'},
};
