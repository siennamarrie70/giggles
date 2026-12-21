// Look 9, Money Stack: a tower of cash builds itself on a pallet in a clean light studio. Banded bricks of invented
// notes slam down layer by layer (eight to a layer, a quick ripple, a squash on landing) while the camera cranes up
// from a low three-quarter view to a hero three-quarter; under the pallet a big number rolls up one step per layer and
// lands on the total with the last one, punches a little and turns green. Then everything holds still.
//
// Slots: label (the small line above the number), total, prefix ("$"), suffix (""), layers (4-12, default 10: the
// number steps total/layers each time).
// Beats: `land` (the last layer lands and the number turns green, on its word).
import {ThreeCanvas} from '@remotion/three';
import React, {useMemo} from 'react';
import {AbsoluteFill, CalculateMetadataFunction, useCurrentFrame} from 'remotion';
import {BoxGeometry, CanvasTexture, Material, MeshStandardMaterial, SRGBColorSpace} from 'three';
import {Orbit, OrbitCamera, orbitBetween, project} from '../../kit/camera';
import {Captions, planCaptions} from '../../kit/captions';
import {loadFamilies, useFonts} from '../../kit/fonts';
import {boxAt, textProblems} from '../../kit/layout';
import {measureText} from '../../kit/measure';
import {Odometer, OdoStep, grouped, odometerWidth} from '../../kit/odometer';
import {through} from '../../kit/path';
import {H, HOLD_AT_END, HOLD_BEFORE_CUT, SAFE, W} from '../../kit/safe';
import {seeded, seedOf} from '../../kit/random';
import {Plan, ShotProps, TextBox} from '../../kit/shot';

const C = {
  top: '#F3F5F7',
  floor: '#E3E7EB',
  note: '#CFDCCF',
  noteLine: '#B3C5B4',
  edge: '#D9E3D8',
  band: '#EEF2EF',
  rule: '#3F8A5F',
  pallet: '#5C6774',
  ink: '#101B16',
  green: '#0E7A4C',
  label: '#5B6A63',
};
const PALETTE = Object.values(C).concat(['#FFFFFF']);
const FAMILY = 'Plus Jakarta Sans';
const NUMBER_FONT = {family: FAMILY, weight: 800, size: 150};
const LABEL_FONT = {family: FAMILY, weight: 700, size: 46};
const BASE_Y = 1000; // the pallet's foot on the frame
const TOP_Y = 330; // the finished tower's top
const LABEL_Y = 1068;
const NUMBER_Y = 1192;
const CAPTION_Y = 1345;

const B = {L: 1, D: 0.43, H: 0.32}; // a brick (world units): length across the front, depth, height
const GAP = 0.012;
const COLS = 2; // bricks across the front
const ROWS = 4; // ... and deep: eight to a layer
const PALLET_H = 0.215;
const PALLET = {w: 2.2, d: 1.95};
const FIRST = 7; // frame the second layer lands (the first is down before frame one)
const RIPPLE = 0.6; // frames between the bricks of one layer
const FALL = 10; // frames a brick falls
const DROP = 3.4; // from this far above its place (out of the frame)
const SETTLE = 24; // frames the camera takes to come to rest after the last layer
const PUNCH = 20; // frames the number's punch lasts
const LEAD = 2; // frames the number's roll starts before its layer lands
const MAX_GAP = 10; // the slowest the layers come (frames apart, on average)

type Slots = {label?: string; total?: number; prefix?: string; suffix?: string; layers?: number};
const slotsOf = (p: ShotProps): Slots => p.slots as Slots;
const restOf = (p: ShotProps): number => p.frames - (p.last ? HOLD_AT_END : HOLD_BEFORE_CUT);

const towerTop = (n: number) => PALLET_H + n * B.H;
const across = COLS * B.L + (COLS - 1) * GAP;
const deep = ROWS * B.D + (ROWS - 1) * GAP;

/** Where the tower's lowest and highest corners land on the frame, and how wide its pallet is. */
const extent = (o: Orbit, layers: number) => {
  const ys: number[] = [];
  const xs: number[] = [];
  let top = Infinity;
  for (const sx of [-1, 1])
    for (const sz of [-1, 1]) {
      const [x, y] = project([(sx * PALLET.w) / 2, 0, (sz * PALLET.d) / 2], o);
      ys.push(y);
      xs.push(x);
      top = Math.min(top, project([(sx * across) / 2, towerTop(layers), (sz * deep) / 2], o)[1]);
    }
  return {base: Math.max(...ys), top, width: Math.max(...xs) - Math.min(...xs)};
};

/** Moves an orbit's target and radius until the tower sits where it should: `want` gives the error to remove. */
const fit = (o: Orbit, layers: number, want: (e: ReturnType<typeof extent>) => {scale: number; shift: number}): Orbit => {
  let cur = {...o, target: [...o.target] as Orbit['target']};
  for (let i = 0; i < 60; i++) {
    const e = extent(cur, layers);
    const {scale, shift} = want(e);
    const ppu = (e.base - e.top) / Math.max(0.1, towerTop(layers));
    cur = {...cur, radius: cur.radius * scale, target: [cur.target[0], cur.target[1] - shift / Math.max(1, ppu), cur.target[2]]};
  }
  return cur;
};

const worldOf = (props: ShotProps) => {
  const s = slotsOf(props);
  const problems: string[] = [];
  const restAt = restOf(props);
  const asked = Math.round(Number(s.layers ?? 10));
  const N = Math.min(12, Math.max(4, Number.isFinite(asked) ? asked : 10));
  if (N !== asked) problems.push('layers must be 4 to 12');
  const total = Number(s.total);
  if (!(total > 0)) problems.push('the total must be a number above 0');
  const land = typeof props.beats.land === 'number' ? props.beats.land : Math.round(props.frames * 0.5);
  if (typeof props.beats.land !== 'number') problems.push('beat "land" (the last layer lands) is missing');
  // a late land (its word comes long after the shot opens) gets a calm set-up, the camera craning over the first
  // layer, then the run at a lively pace: never slower than MAX_GAP frames a layer
  const first = Math.max(FIRST, land - MAX_GAP * Math.max(1, N - 2));
  const mean = (land - first) / Math.max(1, N - 2);
  if (mean < 3.5) problems.push(`the layers would land ${mean.toFixed(1)} frames apart: too fast (land later or use fewer layers)`);
  // the run speeds up through the middle: intervals 1.4x the mean at the ends, 0.6x in the middle
  const g = (x: number) => x + (0.4 * Math.sin(2 * Math.PI * x)) / (2 * Math.PI);
  const T = Array.from({length: N}, (_, k) => (k === 0 ? -14 : first + (land - first) * g((k - 1) / Math.max(1, N - 2))));
  const value = (k: number) => (total > 0 ? Math.round((total * (k + 1)) / N) : 0);
  // the number starts rolling just before each layer lands, so it reads the new value as the bricks hit
  const steps: OdoStep[] = T.map((t, k) => ({at: k === 0 ? -999 : t - LEAD, body: grouped(value(k))}));
  const settleAt = land + SETTLE;
  if (Math.max(settleAt, land + PUNCH) > restAt) problems.push(`the camera is still settling at the hold (frame ${restAt}): land earlier`);
  // the crane: low and close on the pallet to a hero three-quarter of the whole tower
  const START = fit({target: [0, 0.4, 0], radius: 7, azimuth: 36, elevation: 4, fov: 30}, 1, (e) => ({
    scale: Math.pow(e.width / (0.8 * W), 0.7),
    shift: e.base - (BASE_Y + 20),
  }));
  const FINAL = fit({target: [0, towerTop(N) / 2, 0], radius: 12, azimuth: 28, elevation: 19, fov: 30}, N, (e) => ({
    scale: Math.pow((e.base - e.top) / (BASE_Y - TOP_Y), 0.7),
    shift: (e.base + e.top) / 2 - (BASE_Y + TOP_Y) / 2,
  }));
  const knots = [{frame: 0, value: 0}, ...T.slice(1).map((t, k) => ({frame: t, value: (0.94 * (k + 1)) / (N - 1)})), {frame: settleAt, value: 1, slope: 0}];
  const crane = through(knots);
  const orbitAt = (f: number) => orbitBetween(START, FINAL, crane(Math.min(f, restAt)));
  // the stack's top must stay in the picture as it grows (falling bricks come in from above)
  T.forEach((t, k) => {
    if (k > 0 && t >= 0) {
      const top = extent(orbitAt(t), k + 1).top;
      if (top < SAFE.y0) problems.push(`layer ${k + 1} lands out of the top of the frame (y ${Math.round(top)})`);
    }
  });
  return {N, T, steps, land, restAt, orbitAt, prefix: s.prefix ?? '$', suffix: s.suffix ?? '', label: s.label ?? '', problems};
};
type World = ReturnType<typeof worldOf>;

/** The number's size: 150 px, smaller if the total is too wide for the safe box (not under 96). */
const numberFontOf = (w: World) => {
  const final = w.prefix + w.steps[w.steps.length - 1].body + w.suffix;
  let size = NUMBER_FONT.size;
  while (size > 96 && odometerWidth(final, {...NUMBER_FONT, size}) > SAFE.x1 - SAFE.x0 - 20) size -= 2;
  return {...NUMBER_FONT, size};
};
const labelFontOf = (w: World) => {
  let size = LABEL_FONT.size;
  while (size > 34 && measureText(w.label, {...LABEL_FONT, size}) > SAFE.x1 - SAFE.x0) size -= 1;
  return {...LABEL_FONT, size};
};

export const planMoneyStack = async (props: ShotProps): Promise<Plan> => {
  await loadFamilies([FAMILY]);
  const w = worldOf(props);
  const problems = [...w.problems];
  const nf = numberFontOf(w);
  const lf = labelFontOf(w);
  const final = w.prefix + w.steps[w.steps.length - 1].body + w.suffix;
  if (odometerWidth(final, nf) > SAFE.x1 - SAFE.x0) problems.push(`the total "${final}" is too wide for the frame`);
  if (measureText(w.label, lf) > SAFE.x1 - SAFE.x0) problems.push(`the label "${w.label}" is too long for one line`);
  const cap = planCaptions(props.captions, CAPTION_Y);
  const texts: TextBox[] = [...cap.boxes];
  if (w.label) texts.push({id: 'label', text: w.label, box: boxAt(540, LABEL_Y, measureText(w.label, lf), lf.size, 'center'), from: 0, to: props.frames, size: lf.size});
  texts.push({id: 'number', text: final, box: boxAt(540, NUMBER_Y, odometerWidth(final, nf), nf.size, 'center'), from: 0, to: props.frames, size: nf.size});
  const end = w.orbitAt(w.restAt);
  const e = extent(end, w.N);
  const beats: Record<string, number> = {...props.beats};
  w.T.forEach((t, k) => {
    if (k > 0) beats[`layer ${k + 1}`] = Math.round(t);
  });
  return {
    look: 'money-stack',
    frames: props.frames,
    beats,
    restAt: w.restAt,
    texts,
    captions: cap.layouts,
    palette: PALETTE,
    anchors: [
      {id: 'tower top', frame: w.restAt, x: 540, y: Math.round(e.top)},
      {id: 'pallet foot', frame: w.restAt, x: 540, y: Math.round(e.base)},
    ],
    problems: [...problems, ...cap.problems, ...textProblems(texts)],
  };
};

export const moneyStackMetadata: CalculateMetadataFunction<ShotProps> = async ({props}) => {
  const plan = await planMoneyStack(props);
  return {durationInFrames: props.frames, props: {...props, plan}};
};

// --- the bricks -------------------------------------------------------------------------------------------------

const canvasTexture = (w: number, h: number, draw: (g: CanvasRenderingContext2D) => void) => {
  const c = document.createElement('canvas');
  c.width = w;
  c.height = h;
  draw(c.getContext('2d')!);
  const t = new CanvasTexture(c);
  t.colorSpace = SRGBColorSpace;
  t.anisotropy = 8;
  return t;
};

/** The white paper band round the middle (a vertical strip on a face whose width runs along the brick's length). */
const band = (g: CanvasRenderingContext2D, w: number, h: number) => {
  const bw = w * 0.13;
  const x0 = (w - bw) / 2;
  g.fillStyle = C.band;
  g.fillRect(x0, 0, bw, h);
  g.fillStyle = C.rule;
  const r = Math.max(2, w * 0.005);
  g.fillRect(x0 + bw * 0.16, 0, r, h);
  g.fillRect(x0 + bw * 0.84 - r, 0, r, h);
};

/** The sides of a stack of notes: fine paper edges. */
const edges = (g: CanvasRenderingContext2D, w: number, h: number, seed: number) => {
  const rnd = seeded(seed);
  g.fillStyle = C.edge;
  g.fillRect(0, 0, w, h);
  for (let y = 1; y < h; y += 4) {
    g.fillStyle = rnd() < 0.55 ? 'rgba(165,185,167,0.3)' : 'rgba(255,255,255,0.4)';
    g.fillRect(0, y, w, 1.5);
  }
  for (let k = 1; k < 5; k++) {
    g.fillStyle = 'rgba(150,172,155,0.3)';
    g.fillRect(0, (k * h) / 5 + (rnd() - 0.5) * 6, w, 2);
  }
};

/** The top note: an invented design, a thin border and two fine rosettes (no faces, no real currency marks). */
const noteFace = (g: CanvasRenderingContext2D, w: number, h: number) => {
  g.fillStyle = C.note;
  g.fillRect(0, 0, w, h);
  g.strokeStyle = C.noteLine;
  g.lineWidth = 4;
  g.strokeRect(12, 12, w - 24, h - 24);
  g.lineWidth = 1.5;
  g.strokeRect(22, 22, w - 44, h - 44);
  for (const cx of [0.25 * w, 0.75 * w]) {
    for (let i = 0; i < 16; i++) {
      g.beginPath();
      g.ellipse(cx, h / 2, h * 0.27, h * 0.1, (i / 16) * Math.PI, 0, 2 * Math.PI);
      g.stroke();
    }
  }
};

let brickParts: {geo: BoxGeometry; mats: Material[]} | null = null;
const brick = () => {
  if (brickParts) return brickParts;
  const mat = (map: CanvasTexture) => new MeshStandardMaterial({map, roughness: 0.88, metalness: 0});
  const end = mat(canvasTexture(256, 256, (g) => edges(g, 256, 256, 3)));
  const side = mat(canvasTexture(512, 256, (g) => {
    edges(g, 512, 256, 7);
    band(g, 512, 256);
  }));
  const top = mat(canvasTexture(512, 256, (g) => {
    noteFace(g, 512, 256);
    band(g, 512, 256);
  }));
  // BoxGeometry's faces: +x, -x (the ends), +y, -y (top, bottom), +z, -z (the long sides)
  brickParts = {geo: new BoxGeometry(B.L, B.H, B.D), mats: [end, end, top, top, side, side]};
  return brickParts;
};

type Brick = {x: number; z: number; layer: number; at: number; tilt: [number, number, number]; slide: [number, number]};

const bricksOf = (w: World, id: string): Brick[] => {
  const rnd = seeded(seedOf(`money-stack|${id}`));
  const out: Brick[] = [];
  for (let k = 0; k < w.N; k++)
    for (let r = 0; r < ROWS; r++)
      for (let c = 0; c < COLS; c++) {
        const i = r * COLS + c; // back row first, so the front ones land last, in full view
        out.push({
          x: (c - (COLS - 1) / 2) * (B.L + GAP) + (rnd() - 0.5) * 0.012,
          z: (r - (ROWS - 1) / 2) * (B.D + GAP) + (rnd() - 0.5) * 0.008,
          layer: k,
          at: w.T[k] - (COLS * ROWS - 1 - i) * RIPPLE,
          tilt: [(rnd() - 0.5) * 0.36, (rnd() - 0.5) * 0.16, (rnd() - 0.5) * 0.36],
          slide: [(rnd() - 0.5) * 0.12, (rnd() - 0.5) * 0.12],
        });
      }
  return out;
};

const Brick: React.FC<{b: Brick; frame: number}> = ({b, frame}) => {
  const {geo, mats} = brick();
  if (frame < b.at - FALL) return null;
  const floor = PALLET_H + b.layer * B.H;
  let y = floor;
  let sy = 1;
  let sxz = 1;
  let u = 0; // 1 at the top of the fall, 0 on landing
  if (frame < b.at) {
    u = (b.at - frame) / FALL;
    y = floor + DROP * u * u; // falling under gravity
    sy = 1 + 0.06 * (1 - u); // a little stretch at speed
    sxz = 1 - 0.025 * (1 - u);
  } else {
    const d = frame - b.at;
    const squash = d < 12 ? 0.13 * Math.exp(-d / 2.2) * Math.cos(d * 0.8) : 0;
    sy = 1 - squash;
    sxz = 1 + squash * 0.45;
  }
  return (
    <mesh
      geometry={geo}
      material={mats}
      position={[b.x + b.slide[0] * u, y + (B.H * sy) / 2, b.z + b.slide[1] * u]}
      rotation={[b.tilt[0] * u, b.tilt[1] * u, b.tilt[2] * u]}
      scale={[sxz, sy, sxz]}
      castShadow
      receiveShadow
    />
  );
};

const Pallet: React.FC = () => {
  const boards: {size: [number, number, number]; at: [number, number, number]}[] = [];
  const zs = [-(PALLET.d / 2 - 0.11), 0, PALLET.d / 2 - 0.11];
  const xs = [-(PALLET.w / 2 - 0.11), 0, PALLET.w / 2 - 0.11];
  for (const z of zs) boards.push({size: [PALLET.w, 0.035, 0.22], at: [0, 0.0175, z]});
  for (const x of xs) for (const z of zs) boards.push({size: [0.2, 0.11, 0.22], at: [x, 0.035 + 0.055, z]});
  for (const x of xs) boards.push({size: [0.22, 0.03, PALLET.d], at: [x, 0.145 + 0.015, 0]});
  const n = 7;
  const bw = 0.2;
  for (let i = 0; i < n; i++) boards.push({size: [PALLET.w, 0.04, bw], at: [0, 0.175 + 0.02, -PALLET.d / 2 + bw / 2 + (i * (PALLET.d - bw)) / (n - 1)]});
  return (
    <>
      {boards.map((b, i) => (
        <mesh key={i} position={b.at} castShadow receiveShadow>
          <boxGeometry args={b.size} />
          <meshStandardMaterial color={C.pallet} roughness={0.8} metalness={0} />
        </mesh>
      ))}
    </>
  );
};

let blob: CanvasTexture | null = null;
const blobTexture = () => {
  if (blob) return blob;
  blob = canvasTexture(128, 128, (g) => {
    const grad = g.createRadialGradient(64, 64, 0, 64, 64, 64);
    grad.addColorStop(0, 'rgba(70,80,92,0.38)');
    grad.addColorStop(0.6, 'rgba(70,80,92,0.14)');
    grad.addColorStop(1, 'rgba(70,80,92,0)');
    g.fillStyle = grad;
    g.fillRect(0, 0, 128, 128);
  });
  return blob;
};

const KEY: [number, number, number] = [-5.5, 9, 5]; // one big soft light, high on the left

const Scene: React.FC<{w: World; bricks: Brick[]; frame: number}> = ({w, bricks, frame}) => (
  <>
    <OrbitCamera orbit={w.orbitAt(frame)} />
    <hemisphereLight args={['#FFFFFF', '#DCE1E6', 1.9]} />
    <directionalLight
      position={KEY}
      intensity={1.9}
      castShadow
      shadow-mapSize={[2048, 2048]}
      shadow-radius={9}
      shadow-blurSamples={16}
      shadow-bias={-0.0004}
      shadow-camera-left={-4}
      shadow-camera-right={4}
      shadow-camera-top={4}
      shadow-camera-bottom={-4}
      shadow-camera-near={1}
      shadow-camera-far={30}
    />
    <mesh rotation={[-Math.PI / 2, 0, 0]} receiveShadow>
      <planeGeometry args={[60, 60]} />
      <shadowMaterial opacity={0.18} color="#3C4652" />
    </mesh>
    <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.001, 0]} scale={[PALLET.w * 1.7, PALLET.d * 1.7, 1]}>
      <planeGeometry args={[1, 1]} />
      <meshBasicMaterial map={blobTexture()} transparent depthWrite={false} />
    </mesh>
    <Pallet />
    {bricks.map((b, i) => (
      <Brick key={i} b={b} frame={frame} />
    ))}
  </>
);

export const MoneyStack: React.FC<ShotProps> = (props) => {
  const ready = useFonts([FAMILY]);
  const frame = useCurrentFrame();
  const w = useMemo(() => worldOf(props), [props, ready]);
  const bricks = useMemo(() => bricksOf(w, props.id), [w, props.id]);
  if (!ready || !props.plan) return <AbsoluteFill style={{backgroundColor: C.top}} />;
  const f = Math.min(frame, w.restAt);
  const nf = numberFontOf(w);
  const lf = labelFontOf(w);
  const landed = f >= w.land;
  const t = (f - w.land) / 3;
  const punch = landed && f - w.land < PUNCH ? 0.08 * t * Math.exp(1 - t) : 0;
  return (
    <AbsoluteFill style={{background: `linear-gradient(${C.top} 0px, ${C.top} 300px, #EDF0F2 ${BASE_Y - 120}px, ${C.floor} ${BASE_Y + 60}px, ${C.floor} ${H}px)`}}>
      <ThreeCanvas width={W} height={H} dpr={1} flat shadows="variance" gl={{antialias: true, alpha: true}} onCreated={({gl}) => gl.setClearColor(0x000000, 0)}>
        <Scene w={w} bricks={bricks} frame={f} />
      </ThreeCanvas>
      {w.label && (
        <div
          style={{
            position: 'absolute', left: 0, width: W, top: LABEL_Y - lf.size * 0.6, textAlign: 'center', whiteSpace: 'pre',
            fontFamily: `"${FAMILY}"`, fontWeight: lf.weight, fontSize: lf.size, lineHeight: `${lf.size * 1.2}px`, color: C.label,
          }}
        >
          {w.label}
        </div>
      )}
      <div style={{position: 'absolute', left: 0, width: W, top: NUMBER_Y - nf.size * 0.625, transform: `scale(${1 + punch})`, transformOrigin: `50% 50%`}}>
        <Odometer frame={f} steps={w.steps} prefix={w.prefix} suffix={w.suffix} font={nf} color={landed ? C.green : C.ink} />
      </div>
      <Captions layouts={props.plan.captions} ink="dark" accent={C.green} />
    </AbsoluteFill>
  );
};

export const MONEY_DEFAULT: ShotProps = {
  id: 'money-default',
  frames: 150,
  beats: {land: 75},
  captions: [],
  last: false,
  slots: {label: 'What $1M looks like', total: 1000000, prefix: '$', layers: 10},
};
