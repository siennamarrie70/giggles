// Look 2, Math Space: thin crisp blue lines on pure black and one yellow thing to watch. A flat grid bends up into a
// landscape while small arrows grow across it pointing downhill; the moment it settles, a yellow ball drops onto a
// hillside and rolls the steepest way down to the lowest point, swings up the far wall, rolls back and settles with a
// soft pulse. No text: the picture carries the idea (the captions are the only words).
//
// Beats: `drop` (the ball hits the hillside, on its word) and `settle` (it comes to rest at the bottom, on its word).
// Slots: shape ('valley' | 'well' | 'bowl'), seed (moves the hills a little).
import {Line} from '@react-three/drei';
import {ThreeCanvas} from '@remotion/three';
import React, {useEffect, useMemo} from 'react';
import {AbsoluteFill, CalculateMetadataFunction, useCurrentFrame} from 'remotion';
import {
  AdditiveBlending, BufferAttribute, BufferGeometry, CanvasTexture, Color, DoubleSide, LinearMipmapLinearFilter,
  SRGBColorSpace,
} from 'three';
import {Anchor, Orbit, OrbitCamera, STAGE, orbitBetween, orbitPosition, placeAnchors, project} from '../../kit/camera';
import {Captions, planCaptions} from '../../kit/captions';
import {clamp, easeInCubic, easeOutCubic, mix, settle} from '../../kit/ease';
import {loadFamilies, useFonts} from '../../kit/fonts';
import {textProblems} from '../../kit/layout';
import {through} from '../../kit/path';
import {FPS, H, HOLD_AT_END, W} from '../../kit/safe';
import {Plan, ShotProps, TextBox, beat} from '../../kit/shot';
import {springAt} from '../../kit/spring';
import {SHAPES, Shape, Terrain, ballAt, bumpsOf, dropPoint, terrainOf} from './terrain';

const C = {
  black: '#000000',
  blue: '#58C4DD',
  teal: '#5CD0B3',
  pale: '#9CDCEB',
  yellow: '#FFFF00',
  skinA: '#0A1B20',
  skinB: '#10252B',
  caption: '#FFFFFF',
};
const PALETTE = Object.values(C);

const HALF = 9; // the grid's half width (world units); it melts into the black well before its edge
const CELL = 0.5; // grid spacing
const LINES = Math.round((2 * HALF) / CELL) + 1;
const SAMPLES = 4 * (LINES - 1) + 1; // points along each line
const SKIN = 2 * (LINES - 1); // skin squares along a side
const MELT = [4.6, 7.4] as const; // the grid melts into the black between these distances from the landscape's middle
const ARROW_STEP = 1.0;
const BALL_R = 0.24;
const FALL = 9; // frames the ball falls before it hits on its word
const RING = 16; // frames the ring of light runs out from where it hits
const PULSE = 18; // frames of the soft pulse as it settles
const HOLD = 20; // the last 20 frames hold completely still (your spec), the video's last shot holds a full second
const MIN_RISE = 24; // frames the hills need to rise
const MIN_ROLL = 36; // frames the roll needs
const CAPTION_Y = 1380;

type Slots = {shape?: Shape; seed?: number};
const slotsOf = (p: ShotProps): Slots => p.slots as Slots;
const restOf = (p: ShotProps): number => p.frames - (p.last ? HOLD_AT_END : HOLD);
const shapeOf = (s: Slots): Shape => (SHAPES.includes(s.shape as Shape) ? (s.shape as Shape) : 'valley');

/** Everything about one shot that doesn't depend on the frame: the landscape, the cameras, the ball's roll. */
const worldOf = (props: ShotProps) => {
  const s = slotsOf(props);
  const t = terrainOf(bumpsOf(shapeOf(s), s.seed ?? 1));
  const [lx, lz] = t.low;
  const mid: [number, number] = [lx * 0.5, lz * 0.5];
  // the final framing looks at a point just in front of the lowest point, so the valley sits a little above the middle
  const AZ = -24;
  const toward = [Math.sin((AZ * Math.PI) / 180), Math.cos((AZ * Math.PI) / 180)];
  const FINAL: Orbit = {target: [lx + 1.9 * toward[0], t.lowH * 0.45, lz + 1.9 * toward[1]], radius: 21, azimuth: AZ, elevation: 48, fov: 40};
  const START: Orbit = {target: [lx, -0.2, lz + 1.6], radius: 13, azimuth: -70, elevation: 17, fov: 40};
  // the ball drops somewhere well inside the stage, both as it lands (the camera still moving) and at the end
  const margin = 130;
  const landing = orbitBetween(START, FINAL, settle(beat(props, 'drop', Math.round(props.frames * 0.3)), restOf(props), easeOutCubic));
  const inside = ([x, y]: [number, number]) =>
    x >= STAGE.x0 + margin && x <= STAGE.x1 - margin && y >= STAGE.y0 + margin && y <= STAGE.y1 - margin;
  const drop = dropPoint(t, orbitPosition(FINAL), (p) => project(p, FINAL), (p) => inside(project(p, FINAL)) && inside(project(p, landing)));
  return {t, mid, FINAL, START, drop};
};

const timesOf = (props: ShotProps, w: ReturnType<typeof worldOf>) => {
  const restAt = restOf(props);
  const drop = beat(props, 'drop', Math.round(props.frames * 0.3));
  const rest = beat(props, 'settle', Math.round(props.frames * 0.75));
  const riseEnd = drop - FALL; // the hills settle the moment the ball starts to fall: no pause
  const S = w.drop.roll.restS;
  const sAt = (f: number) => clamp((f - drop) / Math.max(1, rest - drop)) * S; // seconds of the roll at frame f
  const turn = drop + Math.round((w.drop.roll.turnS / S) * (rest - drop));
  const grow = through([
    {frame: 0, value: 0.14, slope: 1.6 / Math.max(1, riseEnd)},
    {frame: Math.max(1, riseEnd), value: 1, slope: 0},
  ]);
  return {restAt, drop, rest, riseEnd, sAt, turn, grow};
};

const cameraAt = (frame: number, w: ReturnType<typeof worldOf>, restAt: number) =>
  orbitBetween(w.START, w.FINAL, settle(frame, restAt, easeOutCubic));

export const planMathSpace = async (props: ShotProps): Promise<Plan> => {
  await loadFamilies(['Inter Tight']);
  const s = slotsOf(props);
  const problems: string[] = [];
  if (s.shape !== undefined && !SHAPES.includes(s.shape)) problems.push(`unknown shape "${s.shape}" (one of ${SHAPES.join(', ')})`);
  for (const b of ['drop', 'settle']) if (typeof props.beats[b] !== 'number') problems.push(`beat "${b}" is missing`);
  const w = worldOf(props);
  const T = timesOf(props, w);
  if (T.riseEnd < MIN_RISE) problems.push(`the ball drops at frame ${T.drop}: the hills need ${MIN_RISE + FALL} frames to rise first`);
  if (T.rest - T.drop < MIN_ROLL) problems.push(`only ${T.rest - T.drop} frames from the drop to the settle: the roll needs ${MIN_ROLL}`);
  if (T.rest + PULSE > T.restAt) problems.push(`the ball settles at frame ${T.rest}: its pulse is still going at the hold (frame ${T.restAt})`);
  if (w.drop.score < -50) problems.push('no hillside here rolls into the lowest point');
  const [fx, fz] = w.drop.from;
  const turnAt = ballAt(w.drop.roll, w.drop.roll.turnS);
  const anchors: Anchor[] = [
    {id: 'where the ball drops', point: [fx, w.t.h(fx, fz), fz], orbit: cameraAt(T.drop, w, T.restAt), frame: T.drop},
    {id: 'the top of its swing', point: [turnAt[0], w.t.h(...turnAt), turnAt[1]], orbit: cameraAt(T.turn, w, T.restAt), frame: T.turn},
    {id: 'the lowest point', point: [w.t.low[0], w.t.lowH, w.t.low[1]], orbit: w.FINAL, frame: T.restAt},
  ];
  const staged = placeAnchors(anchors);
  const cap = planCaptions(props.captions, CAPTION_Y);
  const texts: TextBox[] = [...cap.boxes];
  return {
    look: 'math-space',
    frames: props.frames,
    beats: {...props.beats, 'hills settle': T.riseEnd, 'turns back': T.turn},
    restAt: T.restAt,
    texts,
    captions: cap.layouts,
    palette: PALETTE,
    anchors: staged.placed,
    problems: [...problems, ...cap.problems, ...staged.problems, ...textProblems(texts)],
  };
};

export const mathSpaceMetadata: CalculateMetadataFunction<ShotProps> = async ({props}) => {
  const plan = await planMathSpace(props);
  return {durationInFrames: props.frames, props: {...props, plan}};
};

// --- the landscape -----------------------------------------------------------------------------------------------

const smooth = (x: number) => {
  const t = clamp(x);
  return t * t * (3 - 2 * t);
};
const BLUE = new Color(C.blue);
const TEAL = new Color(C.teal);
const PALE = new Color(C.pale);

/** The final heights and line colours on the grid, worked out once per shot. */
const fieldOf = (t: Terrain, mid: [number, number]) => {
  const n = SAMPLES;
  const height = new Float32Array(n * n);
  const melt = new Float32Array(n * n);
  const tint = new Float32Array(n * n * 3);
  const c = new Color();
  for (let i = 0; i < n; i++) {
    for (let k = 0; k < n; k++) {
      const x = -HALF + (2 * HALF * k) / (n - 1);
      const z = -HALF + (2 * HALF * i) / (n - 1);
      const h = t.h(x, z);
      const j = i * n + k;
      height[j] = h;
      melt[j] = 1 - smooth((Math.hypot(x - mid[0], z - mid[1]) - MELT[0]) / (MELT[1] - MELT[0]));
      const u = (h - t.lowH) / Math.max(0.1, t.highH - t.lowH); // 0 at the bottom, 1 on the highest ridge
      if (h < 0) c.copy(TEAL).lerp(BLUE, smooth(u / Math.max(0.05, -t.lowH / (t.highH - t.lowH))));
      else c.copy(BLUE).lerp(PALE, smooth(h / Math.max(0.1, t.highH)));
      tint.set([c.r, c.g, c.b], j * 3);
    }
  }
  return {n, height, melt, tint};
};
type Field = ReturnType<typeof fieldOf>;
const at = (f: Field, i: number, k: number) => i * f.n + k;
const xOf = (f: Field, k: number) => -HALF + (2 * HALF * k) / (f.n - 1);

/** A line's colour at a point: by height, brighter on the ridges while they rise, melting into the black outward. */
const lineColor = (f: Field, j: number, grow: number, rising: number, t: Terrain): [number, number, number] => {
  const m = f.melt[j];
  const ridge = Math.max(0, f.height[j] / Math.max(0.1, t.highH));
  const boost = 1 + 0.75 * rising * ridge;
  const r = mix(BLUE.r, f.tint[j * 3], grow) * boost * m;
  const g = mix(BLUE.g, f.tint[j * 3 + 1], grow) * boost * m;
  const b = mix(BLUE.b, f.tint[j * 3 + 2], grow) * boost * m;
  return [Math.min(1, r), Math.min(1, g), Math.min(1, b)];
};

const GridLines: React.FC<{f: Field; grow: number; rising: number; t: Terrain}> = ({f, grow, rising, t}) => {
  const lines = useMemo(() => {
    const out: {pts: [number, number, number][]; cols: [number, number, number][]}[] = [];
    const every = (f.n - 1) / (LINES - 1);
    for (let l = 0; l < LINES; l++) {
      for (const along of [0, 1]) {
        const pts: [number, number, number][] = [];
        const cols: [number, number, number][] = [];
        let any = false;
        for (let s = 0; s < f.n; s++) {
          const i = along ? l * every : s;
          const k = along ? s : l * every;
          const j = at(f, i, k);
          if (f.melt[j] > 0.002) any = true;
          pts.push([xOf(f, k), f.height[j] * grow + 0.006, xOf(f, i)]);
          cols.push(lineColor(f, j, grow, rising, t));
        }
        if (any) out.push({pts, cols});
      }
    }
    return out;
  }, [f, grow, rising, t]);
  return (
    <>
      {lines.map((l, i) => (
        <Line key={i} points={l.pts} vertexColors={l.cols} lineWidth={2} toneMapped={false} />
      ))}
    </>
  );
};

const dotTexture = (() => {
  let tex: CanvasTexture | null = null;
  return () => {
    if (tex) return tex;
    const c = document.createElement('canvas');
    c.width = c.height = 64;
    const g = c.getContext('2d')!;
    const grad = g.createRadialGradient(32, 32, 0, 32, 32, 32);
    grad.addColorStop(0, 'rgba(255,255,255,1)');
    grad.addColorStop(0.38, 'rgba(255,255,255,1)');
    grad.addColorStop(0.5, 'rgba(255,255,255,0.45)');
    grad.addColorStop(1, 'rgba(255,255,255,0)');
    g.fillStyle = grad;
    g.fillRect(0, 0, 64, 64);
    tex = new CanvasTexture(c);
    return tex;
  };
})();

/** A small dot at every crossing of the grid. */
const Dots: React.FC<{f: Field; grow: number; rising: number; t: Terrain}> = ({f, grow, rising, t}) => {
  const geo = useMemo(() => new BufferGeometry(), []);
  useEffect(() => () => geo.dispose(), [geo]);
  useMemo(() => {
    const every = (f.n - 1) / (LINES - 1);
    const pos: number[] = [];
    const col: number[] = [];
    for (let a = 0; a < LINES; a++) {
      for (let b = 0; b < LINES; b++) {
        const j = at(f, a * every, b * every);
        if (f.melt[j] < 0.02) continue;
        pos.push(xOf(f, b * every), f.height[j] * grow + 0.01, xOf(f, a * every));
        const [r, g, bl] = lineColor(f, j, grow, rising, t);
        const m = f.melt[j];
        col.push(Math.min(1, r * 1.25 + 0.3 * m), Math.min(1, g * 1.25 + 0.3 * m), Math.min(1, bl * 1.25 + 0.3 * m));
      }
    }
    geo.setAttribute('position', new BufferAttribute(new Float32Array(pos), 3));
    geo.setAttribute('color', new BufferAttribute(new Float32Array(col), 3));
  }, [geo, f, grow, rising, t]);
  return (
    <points geometry={geo} renderOrder={3}>
      <pointsMaterial size={11} sizeAttenuation={false} map={dotTexture()} vertexColors transparent alphaTest={0.05} depthWrite={false} toneMapped={false} />
    </points>
  );
};

const checkerTexture = (() => {
  let tex: CanvasTexture | null = null;
  return () => {
    if (tex) return tex;
    const cells = LINES - 1;
    const px = 32;
    const c = document.createElement('canvas');
    c.width = c.height = cells * px;
    const g = c.getContext('2d')!;
    for (let a = 0; a < cells; a++) {
      for (let b = 0; b < cells; b++) {
        g.fillStyle = (a + b) % 2 ? C.skinA : C.skinB;
        g.fillRect(b * px, a * px, px, px);
      }
    }
    tex = new CanvasTexture(c);
    tex.colorSpace = SRGBColorSpace;
    tex.minFilter = LinearMipmapLinearFilter;
    tex.anisotropy = 8;
    return tex;
  };
})();

/** The near-black checkerboard skin under the lines, lit from one side, so hills hide what's behind them. */
const Skin: React.FC<{f: Field; grow: number}> = ({f, grow}) => {
  const geo = useMemo(() => {
    const g = new BufferGeometry();
    const n = SKIN + 1;
    const pos = new Float32Array(n * n * 3);
    const uv = new Float32Array(n * n * 2);
    const col = new Float32Array(n * n * 3);
    const index: number[] = [];
    const every = (f.n - 1) / SKIN;
    for (let i = 0; i < n; i++) {
      for (let k = 0; k < n; k++) {
        const v = i * n + k;
        const j = at(f, i * every, k * every);
        pos.set([xOf(f, k * every), 0, xOf(f, i * every)], v * 3);
        uv.set([k / SKIN, 1 - i / SKIN], v * 2);
        const m = f.melt[j];
        col.set([m, m, m], v * 3);
        if (i < SKIN && k < SKIN) index.push(v, v + n, v + 1, v + 1, v + n, v + n + 1);
      }
    }
    g.setAttribute('position', new BufferAttribute(pos, 3));
    g.setAttribute('uv', new BufferAttribute(uv, 2));
    g.setAttribute('color', new BufferAttribute(col, 3));
    g.setIndex(index);
    return g;
  }, [f]);
  useEffect(() => () => geo.dispose(), [geo]);
  useMemo(() => {
    const n = SKIN + 1;
    const every = (f.n - 1) / SKIN;
    const pos = geo.getAttribute('position') as BufferAttribute;
    for (let i = 0; i < n; i++) for (let k = 0; k < n; k++) pos.setY(i * n + k, f.height[at(f, i * every, k * every)] * grow);
    pos.needsUpdate = true;
    geo.computeVertexNormals();
  }, [geo, f, grow]);
  return (
    <mesh geometry={geo} renderOrder={0}>
      <meshLambertMaterial map={checkerTexture()} vertexColors side={DoubleSide} polygonOffset polygonOffsetFactor={2} polygonOffsetUnits={8} />
    </mesh>
  );
};

/** Small flat arrows lying on the surface, pointing downhill, longer where it's steeper; they grow in from the middle. */
const Arrows: React.FC<{t: Terrain; mid: [number, number]; grow: number; frame: number; riseEnd: number}> = ({t, mid, grow, frame, riseEnd}) => {
  const spots = useMemo(() => {
    const out: {x: number; z: number; d: number; m: number}[] = [];
    for (let x = -HALF + ARROW_STEP / 2; x < HALF; x += ARROW_STEP) {
      for (let z = -HALF + ARROW_STEP / 2; z < HALF; z += ARROW_STEP) {
        const d = Math.hypot(x - mid[0], z - mid[1]);
        const m = 1 - smooth((d - MELT[0]) / (MELT[1] - MELT[0]));
        if (m > 0.15) out.push({x, z, d, m});
      }
    }
    return out;
  }, [mid]);
  const geo = useMemo(() => new BufferGeometry(), []);
  useEffect(() => () => geo.dispose(), [geo]);
  const start = Math.round(riseEnd * 0.12);
  const per = (riseEnd * 0.62 - start) / MELT[1]; // frames per world unit outward
  useMemo(() => {
    const pos: number[] = [];
    const col: number[] = [];
    const y = (x: number, z: number) => t.h(x, z) * grow + 0.025;
    for (const s of spots) {
      const appear = springAt(frame, start + s.d * per, FPS, 'pop');
      if (appear <= 0) continue;
      const [gx, gz] = t.grad(s.x, s.z);
      const slope = Math.hypot(gx, gz) * grow;
      const len = Math.min(0.62, 0.42 * slope) * appear;
      if (len < 0.1) continue;
      const dx = -gx / (slope / grow || 1);
      const dz = -gz / (slope / grow || 1);
      const px = -dz;
      const pz = dx;
      const head = Math.min(0.16, len * 0.45);
      const half = 0.075 * Math.min(1, len / 0.3);
      const tip = [s.x + dx * len * 0.5, s.z + dz * len * 0.5];
      const neck = [tip[0] - dx * head, tip[1] - dz * head];
      const tail = [s.x - dx * len * 0.5, s.z - dz * len * 0.5];
      const wv = 0.016;
      const quad = [
        [tail[0] + px * wv, tail[1] + pz * wv], [tail[0] - px * wv, tail[1] - pz * wv],
        [neck[0] + px * wv, neck[1] + pz * wv], [neck[0] - px * wv, neck[1] - pz * wv],
      ];
      const tri = [[tip[0], tip[1]], [neck[0] + px * half, neck[1] + pz * half], [neck[0] - px * half, neck[1] - pz * half]];
      for (const [a, b, c] of [[0, 1, 2], [2, 1, 3]]) for (const v of [quad[a], quad[b], quad[c]]) pos.push(v[0], y(v[0], v[1]), v[1]);
      for (const v of tri) pos.push(v[0], y(v[0], v[1]), v[1]);
      for (let k = 0; k < 9; k++) col.push(PALE.r * s.m, PALE.g * s.m, PALE.b * s.m);
    }
    geo.setAttribute('position', new BufferAttribute(new Float32Array(pos), 3));
    geo.setAttribute('color', new BufferAttribute(new Float32Array(col), 3));
  }, [geo, spots, t, grow, frame, start, per]);
  return (
    <mesh geometry={geo} renderOrder={2}>
      <meshBasicMaterial vertexColors side={DoubleSide} toneMapped={false} />
    </mesh>
  );
};

// --- the ball -----------------------------------------------------------------------------------------------------

const glowTexture = (() => {
  let tex: CanvasTexture | null = null;
  return () => {
    if (tex) return tex;
    const c = document.createElement('canvas');
    c.width = c.height = 256;
    const g = c.getContext('2d')!;
    const grad = g.createRadialGradient(128, 128, 0, 128, 128, 128);
    grad.addColorStop(0, 'rgba(255,255,170,0.95)');
    grad.addColorStop(0.22, 'rgba(255,255,0,0.42)');
    grad.addColorStop(0.55, 'rgba(255,255,0,0.08)');
    grad.addColorStop(1, 'rgba(0,0,0,0)');
    g.fillStyle = grad;
    g.fillRect(0, 0, 256, 256);
    tex = new CanvasTexture(c);
    return tex;
  };
})();

/** A point on the surface and its upward normal. */
const surfaceAt = (t: Terrain, x: number, z: number): {p: [number, number, number]; n: [number, number, number]} => {
  const [gx, gz] = t.grad(x, z);
  const l = Math.hypot(gx, 1, gz);
  return {p: [x, t.h(x, z), z], n: [-gx / l, 1 / l, -gz / l]};
};

const ringOn = (t: Terrain, cx: number, cz: number, r: number): [number, number, number][] =>
  Array.from({length: 97}, (_, k) => {
    const a = (k / 96) * Math.PI * 2;
    const x = cx + r * Math.cos(a);
    const z = cz + r * Math.sin(a);
    return [x, t.h(x, z) + 0.04, z];
  });

const Ball: React.FC<{w: ReturnType<typeof worldOf>; T: ReturnType<typeof timesOf>; frame: number}> = ({w, T, frame}) => {
  const {t} = w;
  const roll = w.drop.roll;
  if (frame < T.drop - FALL) return null;
  const s = T.sAt(frame);
  const [bx, bz] = ballAt(roll, s);
  const {p, n} = surfaceAt(t, bx, bz);
  const rest: [number, number, number] = [p[0] + n[0] * BALL_R, p[1] + n[1] * BALL_R, p[2] + n[2] * BALL_R];
  // the fall: straight down onto the hillside, gathering speed, a short streak above it
  const fall = clamp((frame - (T.drop - FALL)) / FALL);
  const height = frame < T.drop ? (1 - fall * fall) * 7 : 0;
  const centre: [number, number, number] = [rest[0], rest[1] + height, rest[2]];
  const streak = frame < T.drop ? 2.4 * fall : 0;
  const squash = frame < T.drop ? 1 : 0.78 + 0.22 * springAt(frame, T.drop, FPS, 'snap');
  // the trail: everywhere it has rolled, lying on the surface
  let trail: [number, number, number][] | null = null;
  if (frame >= T.drop) {
    const pts: [number, number, number][] = [];
    for (let u = 0; u < s; u += 1 / 90) {
      const [x, z] = ballAt(roll, u);
      pts.push([x, t.h(x, z) + 0.035, z]);
    }
    pts.push([bx, t.h(bx, bz) + 0.035, bz]);
    if (pts.length > 1) trail = pts;
  }
  const ring = clamp((frame - T.drop) / RING);
  const pulse = clamp((frame - T.rest) / PULSE);
  const swell = frame >= T.rest ? Math.sin(Math.PI * pulse) * (1 - 0.35 * pulse) : 0;
  return (
    <>
      {trail && (
        <>
          <Line points={trail} color={C.yellow} lineWidth={16} transparent opacity={0.16} blending={AdditiveBlending} depthWrite={false} toneMapped={false} renderOrder={5} />
          <Line points={trail} color={C.yellow} lineWidth={5} toneMapped={false} renderOrder={6} />
        </>
      )}
      {streak > 0.05 && (
        <Line points={[centre, [centre[0], centre[1] + streak, centre[2]]]} color={C.yellow} lineWidth={5} toneMapped={false} renderOrder={6} />
      )}
      {frame >= T.drop && ring < 1 && (
        // a ring of light runs out through the grid from where it hits, thinning away to nothing
        <Line points={ringOn(t, w.drop.from[0], w.drop.from[1], mix(0.3, 1.5, easeOutCubic(ring)))} color={C.yellow} lineWidth={mix(5, 0, easeInCubic(ring))} toneMapped={false} renderOrder={6} />
      )}
      <group position={centre}>
        <mesh scale={[1 / Math.sqrt(squash), squash, 1 / Math.sqrt(squash)]} renderOrder={7}>
          <sphereGeometry args={[BALL_R, 40, 40]} />
          <meshBasicMaterial color={C.yellow} toneMapped={false} />
        </mesh>
        <sprite scale={[1.9 * (1 + 0.9 * swell), 1.9 * (1 + 0.9 * swell), 1]} renderOrder={8}>
          <spriteMaterial map={glowTexture()} blending={AdditiveBlending} depthWrite={false} depthTest={false} transparent toneMapped={false} />
        </sprite>
      </group>
    </>
  );
};

// --- the shot -----------------------------------------------------------------------------------------------------

export const MathSpace: React.FC<ShotProps> = (props) => {
  const ready = useFonts(['Inter Tight']);
  const frame = useCurrentFrame();
  const w = useMemo(() => worldOf(props), [props, ready]);
  const T = useMemo(() => timesOf(props, w), [props, w, ready]);
  const f = useMemo(() => fieldOf(w.t, w.mid), [w]);
  const grow = T.grow(frame);
  const speed = (T.grow(frame + 1) - T.grow(frame - 1)) / 2;
  const top = 1.7 / Math.max(1, T.riseEnd);
  const rising = clamp(speed / top);
  const orbit = cameraAt(frame, w, T.restAt);
  if (!ready || !props.plan) return <AbsoluteFill style={{backgroundColor: C.black}} />;
  return (
    <AbsoluteFill style={{backgroundColor: C.black}}>
      <ThreeCanvas width={W} height={H} dpr={1} flat gl={{antialias: true}} style={{backgroundColor: C.black}}>
        <color attach="background" args={[C.black]} />
        <OrbitCamera orbit={orbit} />
        <ambientLight intensity={0.9} />
        <directionalLight position={[9, 5, 2]} intensity={2.2} />
        <Skin f={f} grow={grow} />
        <GridLines f={f} grow={grow} rising={rising} t={w.t} />
        <Dots f={f} grow={grow} rising={rising} t={w.t} />
        <Arrows t={w.t} mid={w.mid} grow={grow} frame={frame} riseEnd={T.riseEnd} />
        <Ball w={w} T={T} frame={frame} />
      </ThreeCanvas>
      <Captions layouts={props.plan.captions} ink="light" accent={C.yellow} />
    </AbsoluteFill>
  );
};

export const MATH_DEFAULT: ShotProps = {
  id: 'math-default',
  frames: 210,
  beats: {drop: 70, settle: 160},
  captions: [],
  last: false,
  slots: {shape: 'valley', seed: 1},
};
