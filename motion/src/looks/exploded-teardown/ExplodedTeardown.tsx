// Look 15, Exploded Teardown: a plain, unbranded product opens into its layers. Frame one is the product closed, big
// and centred; the camera pulls back and slides it left to make room. From the top down, one layer lifts off every
// third of a second on a fast spring with about 10% overshoot and real motion blur; as each lands, a thin leader draws
// from a dot on its edge and its label (orange number, name, small spec) rises out of a mask. The camera orbits about
// ten degrees and comes to rest. Last, the title builds bottom left under a short orange bar. Nothing fades.
//
// Slots: shape ('phone' | 'wide' | 'square' | 'round'), layers [{kind, name, spec}] x4-6 (top first), title, line.
// Beats: `open` (the first layer lifts, on its word), `title` (default: 14 frames after the last layer lands),
// `layer2` ... `layer6` (a layer on its own word; left out: every 10 frames).
import {ThreeCanvas} from '@remotion/three';
import {useThree} from '@react-three/fiber';
import React, {useLayoutEffect, useMemo, useRef} from 'react';
import {AbsoluteFill, CalculateMetadataFunction, useCurrentFrame} from 'remotion';
import {Group, Material, MeshPhysicalMaterial, MeshStandardMaterial, PerspectiveCamera} from 'three';
import {Blocks} from '../../kit/blocks';
import {MotionBlur} from '../../kit/blur';
import {Orbit, placeCamera, project} from '../../kit/camera';
import {Captions, planCaptions} from '../../kit/captions';
import {clamp, easeInOutSine, easeOutCubic, mix} from '../../kit/ease';
import {loadFamilies, useFonts} from '../../kit/fonts';
import {grainUrl} from '../../kit/grain';
import {textProblems} from '../../kit/layout';
import {fitLines, measureText, TypeSpec} from '../../kit/measure';
import {seedOf} from '../../kit/random';
import {FPS, H, HOLD_AT_END, SAFE, W} from '../../kit/safe';
import {Plan, ShotProps, TextBox} from '../../kit/shot';
import {springAt} from '../../kit/spring';
import {Studio} from '../../kit/studio';
import {FOOTS, LAYERS, Layer} from './layers';

const C = {mid: '#2A2D33', edge: '#0A0A0C', ink: '#ECEEF1', grey: '#A3A8B0', accent: '#FF5A2A'};
const MATERIALS = {
  glass: '#AEB9C6', black: '#1B1D21', alu: '#4A4E56', silver: '#B9BEC6', cream: '#E4DFD3', grey: '#8E949D', green: '#1F7F50', trace: '#49A877', brass: '#C99B4C', copper: '#C9733F',
  red: '#C53A2E', lens: '#22324A', cell: '#1D2C4D', case: '#3A3D44', lit: '#C9CED6', litDim: '#7E8794',
};
const PALETTE = [...Object.values(C), ...Object.values(MATERIALS)];
const NUM: TypeSpec = {family: 'IBM Plex Mono', weight: 500, size: 30};
const NAME: TypeSpec = {family: 'IBM Plex Sans', weight: 600, size: 42};
const SPEC: TypeSpec = {family: 'IBM Plex Mono', weight: 400, size: 30};
const TITLE: TypeSpec = {family: 'IBM Plex Sans', weight: 700, size: 86, tracking: -0.015};
const LINE: TypeSpec = {family: 'IBM Plex Mono', weight: 400, size: 30, tracking: 0.06};
const STILL = 30;
const CAPTION_Y = 1378;
const LABEL_X = 662; // where the label column starts
const NAME_X = LABEL_X + 52;
const TITLE_Y = 1118; // the orange bar
const STACK = {x: 338, y: 668, width: 500}; // where the open product sits, and how wide
const CLOSED = {x: 540, y: 800, width: 820};
const FOV = 24;
const ELEV = 33;

type LayerSlot = {kind: string; name: string; spec?: string};
type Slots = {shape?: string; layers?: LayerSlot[]; title?: string; line?: string};
const slotsOf = (p: ShotProps): Slots => p.slots as Slots;

// --- the stack ------------------------------------------------------------------------------------------------------

const PX = H / 2 / Math.tan((FOV * Math.PI) / 360); // px per unit at distance 1

const stackOf = (s: Slots, id: string) => {
  const foot = FOOTS[s.shape ?? 'phone'] ?? FOOTS.phone;
  const list = (s.layers ?? []).slice(0, 6);
  const seed = seedOf(`teardown|${id}`);
  const plain = list.map((l, k) => (LAYERS[l.kind] ?? LAYERS.plate)(foot, 0, seed + k));
  const sum = plain.reduce((t, l) => t + l.thick, 0);
  const layers: Layer[] = list.map((l, k) => (l.kind === 'tray' ? LAYERS.tray(foot, Math.max(0.1, sum - plain[k].thick - (plain[0]?.thick ?? 0)), seed + k) : plain[k]));
  // closed: each on top of the next, the last on the ground
  const closed = layers.map((_, k) => layers.slice(k + 1).reduce((t, l) => t + l.thick * foot.flat, 0));
  const a = (AZ1 * Math.PI) / 180;
  const across = foot.r >= foot.w / 2 - 0.01 ? foot.w : foot.w * Math.abs(Math.cos(a)) + foot.d * Math.abs(Math.sin(a));
  const scale = STACK.width / across; // px per unit when open
  const n = Math.max(2, layers.length);
  const gapPx = clamp(610 / (n - 1), 112, 165);
  const gap = gapPx / (scale * Math.cos((ELEV * Math.PI) / 180));
  const open = layers.map((_, k) => (n - 1 - k) * gap);
  const mid = ((n - 1) * gap) / 2;
  return {foot, list, layers, closed, open, mid, across, height: sum * foot.flat};
};
type Stack = ReturnType<typeof stackOf>;

// --- timing and camera ------------------------------------------------------------------------------------------------

const AZ0 = 28; // degrees: it orbits about ten over the shot
const AZ1 = 38;

const timesOf = (props: ShotProps) => {
  const problems: string[] = [];
  const s = slotsOf(props);
  const n = Math.min(6, (s.layers ?? []).length);
  const restAt = props.frames - (props.last ? HOLD_AT_END : Math.min(STILL, 24));
  const open = typeof props.beats.open === 'number' ? props.beats.open : 24;
  if (typeof props.beats.open !== 'number') problems.push('beat "open" (the first layer lifts) is missing');
  const lifts = [open];
  for (let k = 1; k < n; k++) lifts.push(typeof props.beats[`layer${k + 1}`] === 'number' ? props.beats[`layer${k + 1}`] : lifts[k - 1] + 10);
  const title = typeof props.beats.title === 'number' ? props.beats.title : lifts[n - 1] + 14;
  const words = (s.title ?? '').split(/\s+/).filter(Boolean).length;
  if (lifts.some((v, k) => k > 0 && v < lifts[k - 1] + 6)) problems.push('two layers lift almost at once (6 frames apart at least)');
  if (s.title && title + 6 + words * 3 + 14 > restAt) problems.push(`the title is still building at the hold (frame ${restAt})`);
  if (lifts[n - 1] + 16 > restAt) problems.push(`the last layer is still landing at the hold (frame ${restAt})`);
  return {lifts, title, restAt, problems};
};
type Times = ReturnType<typeof timesOf>;

const cameraOf = (st: Stack, t: Times) => {
  const slide = [Math.max(0, t.lifts[0] - 16), t.lifts[0] + 22]; // pulls back and slides it left round the first lift
  return (f: number): Orbit => {
    const q = easeInOutSine(clamp((f - slide[0]) / (slide[1] - slide[0])));
    const turn = easeOutCubic(clamp((f + 3) / (t.restAt + 3)));
    const px = mix(CLOSED.width, STACK.width, q) / st.across;
    return {
      target: [0, mix(st.height / 2, st.mid, q), 0], radius: PX / px, azimuth: mix(AZ0, AZ1, turn), elevation: ELEV, fov: FOV,
      middle: [mix(CLOSED.x, STACK.x, q), mix(CLOSED.y, STACK.y, q)], near: 2, far: 200,
    };
  };
};

const heightAt = (st: Stack, t: Times, k: number, f: number): number =>
  k === st.layers.length - 1 && st.open[k] === 0 ? 0 : mix(st.closed[k], st.open[k], t.lifts[k] > f ? 0 : springAt(f, t.lifts[k], FPS, 'pop'));

// --- labels -----------------------------------------------------------------------------------------------------------

/** A point on the layer's edge nearest the labels (world), at mid thickness. */
const edgeOf = (st: Stack, k: number, y: number): [number, number, number] => {
  const {w, d, r} = st.foot;
  const yy = y + Math.min(0.1, st.layers[k].thick / 2) * st.foot.flat;
  const reach = st.layers[k].reach;
  if (Array.isArray(reach)) return [reach[0], yy, -reach[1]];
  if (reach || r >= w / 2 - 0.01) {
    const a = ((AZ1 - 12) * Math.PI) / 180;
    const R = reach ?? (w / 2) * 0.96;
    return [Math.cos(a) * R, yy, -Math.sin(a) * R];
  }
  return [w / 2 - 0.05, yy, -d / 2 + d * 0.16];
};
const labelYs = (st: Stack, o: Orbit): number[] => {
  const ys = st.layers.map((_, k) => project(edgeOf(st, k, st.open[k]), o)[1] + 6);
  for (let k = 1; k < ys.length; k++) ys[k] = Math.max(ys[k], ys[k - 1] + 108);
  return ys;
};
const NUM_DROP = 2;

export const planTeardown = async (props: ShotProps): Promise<Plan> => {
  await loadFamilies(['IBM Plex Sans', 'IBM Plex Mono']);
  const s = slotsOf(props);
  const t = timesOf(props);
  const problems = [...t.problems];
  const n = (s.layers ?? []).length;
  if (n < 4 || n > 6) problems.push(`it needs 4 to 6 layers (got ${n})`);
  (s.layers ?? []).forEach((l) => {
    if (!LAYERS[l.kind]) problems.push(`there's no layer "${l.kind}" (it can build ${Object.keys(LAYERS).join(', ')})`);
  });
  if (s.shape && !FOOTS[s.shape]) problems.push(`there's no shape "${s.shape}" (${Object.keys(FOOTS).join(', ')})`);
  const st = stackOf(s, props.id);
  const o = cameraOf(st, t)(t.restAt);
  const cap = planCaptions(props.captions, CAPTION_Y);
  const texts: TextBox[] = [...cap.boxes];
  const add = (id: string, text: string, x: number, y0: number, w: number, h: number, from: number, size: number) =>
    texts.push({id, text, box: [Math.round(x), Math.round(y0), Math.round(x + w), Math.round(y0 + h)], from, to: props.frames, size});
  labelYs(st, o).forEach((y, k) => {
    const l = st.list[k];
    add(`number ${k + 1}`, `0${k + 1}`, LABEL_X, y - 20, measureText(`0${k + 1}`, NUM), 34, t.lifts[k] + 7, NUM.size);
    add(`name ${k + 1}`, l.name, NAME_X, y - 27, measureText(l.name, NAME), 50, t.lifts[k] + 7, NAME.size);
    if (l.spec) add(`spec ${k + 1}`, l.spec, NAME_X, y + 25, measureText(l.spec, SPEC), 36, t.lifts[k] + 10, SPEC.size);
    if (y + 60 > TITLE_Y - 20 && s.title) problems.push(`the label "${l.name}" runs into the title`);
  });
  const title = titleOf(s);
  if (title) {
    if (!title.fits) problems.push(`the title "${s.title}" is too long`);
    title.lines.forEach((idx, k) => add(`title ${k + 1}`, idx.map((i) => title.words[i]).join(' '), SAFE.x0, title.top + k * title.lh, title.widths[k], title.lh, t.title + 4, title.size));
  }
  if (s.line) add('line', s.line.toUpperCase(), SAFE.x0, title ? title.top + title.lines.length * title.lh + 10 : TITLE_Y + 30, measureText(s.line.toUpperCase(), LINE), 36, t.title + 14, LINE.size);
  const beats: Record<string, number> = {...props.beats, open: t.lifts[0], title: t.title};
  t.lifts.forEach((v, k) => (beats[`layer${k + 1} lifts`] = v));
  return {
    look: 'exploded-teardown', frames: props.frames, beats, restAt: t.restAt, texts, captions: cap.layouts, palette: PALETTE,
    anchors: st.layers.map((_, k) => {
      const [x, y] = project([0, st.open[k], 0], o);
      return {id: `layer ${k + 1}`, frame: t.restAt, x: Math.round(x), y: Math.round(y)};
    }),
    problems: [...problems, ...cap.problems, ...textProblems(texts)],
  };
};

export const teardownMetadata: CalculateMetadataFunction<ShotProps> = async ({props}) => ({
  durationInFrames: props.frames, props: {...props, plan: await planTeardown(props)},
});

const titleOf = (s: Slots) => {
  const words = (s.title ?? '').split(/\s+/).filter(Boolean);
  if (!words.length) return null;
  const one = fitLines(words, TITLE, SAFE.x1 - SAFE.x0, 1, 62);
  return {...one, words, lh: one.size * 1.12, top: TITLE_Y + 24};
};

// --- the scene --------------------------------------------------------------------------------------------------------

const materialsOf = (): Record<string, Material> => {
  const std = (color: string, roughness: number, metalness = 0, env = 1) => new MeshStandardMaterial({color, roughness, metalness, envMapIntensity: env});
  const lit = (color: string, k: number) => new MeshStandardMaterial({color: '#0B0C0E', emissive: color, emissiveIntensity: k, roughness: 0.4});
  return {
    glass: new MeshPhysicalMaterial({color: '#AEB9C6', roughness: 0.04, metalness: 0, clearcoat: 1, clearcoatRoughness: 0.03, transparent: true, opacity: 0.16, envMapIntensity: 1.1}),
    lens: new MeshPhysicalMaterial({color: MATERIALS.lens, roughness: 0.05, clearcoat: 1, transparent: true, opacity: 0.82, envMapIntensity: 1.6}),
    black: std(MATERIALS.black, 0.5), alu: std(MATERIALS.alu, 0.36, 0.75), silver: std(MATERIALS.silver, 0.3, 0.85), case: std(MATERIALS.case, 0.42, 0.55), cream: std(MATERIALS.cream, 0.7),
    grey: std(MATERIALS.grey, 0.65), green: std(MATERIALS.green, 0.5), trace: std(MATERIALS.trace, 0.5), brass: std(MATERIALS.brass, 0.3, 0.85), copper: std(MATERIALS.copper, 0.34, 0.8),
    red: std(MATERIALS.red, 0.55), cell: new MeshPhysicalMaterial({color: MATERIALS.cell, roughness: 0.22, clearcoat: 0.8}), accent: std(C.accent, 0.5), lit: lit(MATERIALS.lit, 0.75), litDim: lit(MATERIALS.litDim, 0.6), litAccent: lit(C.accent, 0.95),
  };
};

const Product: React.FC<{st: Stack; t: Times; frame: number}> = ({st, t, frame}) => {
  const camera = useThree((s) => s.camera) as PerspectiveCamera;
  const groups = useRef<(Group | null)[]>([]);
  const mats = useMemo(materialsOf, []);
  const cam = useMemo(() => cameraOf(st, t), [st, t]);
  const pose = (f: number) => {
    placeCamera(camera, cam(f));
    groups.current.forEach((g, k) => g && g.position.set(0, heightAt(st, t, k, f), 0));
  };
  useLayoutEffect(() => pose(frame));
  const moving = frame < t.restAt && (frame < t.lifts[0] + 30 || t.lifts.some((l) => frame >= l && frame < l + 14));
  const reach = st.mid * 2 + 4;
  return (
    <>
      <Studio strength={0.42} turn={0.6} />
      <hemisphereLight args={['#DCE3EE', '#15161A', 0.55]} />
      <directionalLight
        position={[-5, st.mid + 11, 5.5]} target-position={[0, st.mid, 0]} color="#FFF6EA" intensity={2.6} castShadow shadow-mapSize={[2048, 2048]} shadow-radius={7} shadow-blurSamples={16} shadow-bias={-0.0008}
        shadow-camera-left={-reach} shadow-camera-right={reach} shadow-camera-top={reach} shadow-camera-bottom={-reach} shadow-camera-near={0.5} shadow-camera-far={50}
      />
      <directionalLight position={[7, 3, -5]} color="#B9CCEB" intensity={1.1} />
      {st.layers.map((l, k) => (
        <group key={k} ref={(g) => void (groups.current[k] = g)}>
          <group scale={[1, st.foot.flat, 1]}><Blocks blocks={l.blocks} materials={mats} /></group>
        </group>
      ))}
      <MotionBlur frame={frame} pose={pose} moving={moving} />
    </>
  );
};

/** A line of text rising out of a mask. */
const Rise: React.FC<{show: number; x: number; y: number; h: number; w: number; children: React.ReactNode; style: React.CSSProperties}> = ({show, x, y, h, w, children, style}) => (
  <div style={{position: 'absolute', left: x, top: y, width: w, height: h, overflow: 'hidden'}}>
    <div style={{height: h, lineHeight: `${h}px`, whiteSpace: 'pre', transform: `translateY(${(1 - show) * 112}%)`, ...style}}>{children}</div>
  </div>
);

export const ExplodedTeardown: React.FC<ShotProps> = (props) => {
  const ready = useFonts(['IBM Plex Sans', 'IBM Plex Mono']);
  const frame = useCurrentFrame();
  const s = slotsOf(props);
  const t = useMemo(() => timesOf(props), [props, ready]);
  const st = useMemo(() => stackOf(s, props.id), [props, ready]);
  const cam = useMemo(() => cameraOf(st, t), [st, t]);
  if (!ready || !props.plan) return <AbsoluteFill style={{backgroundColor: C.edge}} />;
  const f = Math.min(frame, t.restAt);
  const o = cam(f);
  const ys = labelYs(st, cam(t.restAt));
  const title = titleOf(s);
  const [gx, gy] = o.middle!;
  return (
    <AbsoluteFill style={{backgroundColor: C.edge}}>
      <AbsoluteFill style={{background: `radial-gradient(circle at ${gx}px ${gy + 60}px, ${C.mid} 0px, #1F2126 260px, #141519 560px, ${C.edge} 980px)`}} />
      <AbsoluteFill style={{backgroundImage: `url(${grainUrl(0.07)})`}} />
      <AbsoluteFill>
        <ThreeCanvas width={W} height={H} dpr={1} flat shadows="variance" gl={{antialias: true, alpha: true}} onCreated={({gl}) => gl.setClearColor(0x000000, 0)}>
          <Product st={st} t={t} frame={f} />
        </ThreeCanvas>
      </AbsoluteFill>
      <svg width={W} height={H} style={{position: 'absolute'}}>
        {st.layers.map((_, k) => {
          const at = t.lifts[k] + 5;
          if (f < at) return null;
          const [dx, dy] = project(edgeOf(st, k, heightAt(st, t, k, f)), o);
          const bend = Math.min(dx + Math.abs(ys[k] - 4 - dy) + 14, LABEL_X - 40);
          const pts = [[dx, dy], [bend, ys[k] - 4], [LABEL_X - 16, ys[k] - 4]];
          const len = [0, Math.hypot(pts[1][0] - dx, pts[1][1] - dy)];
          len.push(len[1] + pts[2][0] - pts[1][0]);
          const q = easeOutCubic(clamp((f - at) / 9)) * len[2];
          const cut = q <= len[1] ? [[dx, dy], [mix(dx, pts[1][0], q / (len[1] || 1)), mix(dy, pts[1][1], q / (len[1] || 1))]] : [pts[0], pts[1], [pts[1][0] + q - len[1], pts[1][1]]];
          return (
            <g key={k}>
              <polyline points={cut.map((p) => p.join(',')).join(' ')} fill="none" stroke={C.grey} strokeWidth={2} strokeLinejoin="round" />
              <circle cx={dx} cy={dy} r={6.5 * springAt(f, at, FPS, 'snap')} fill={C.ink} />
            </g>
          );
        })}
      </svg>
      {st.list.map((l, k) => {
        const a = t.lifts[k] + 7;
        if (f < a) return null;
        const show = springAt(f, a, FPS, 'snap');
        return (
          <React.Fragment key={k}>
            <Rise show={show} x={LABEL_X} y={ys[k] - 27 + NUM_DROP} h={50} w={52} style={{color: C.accent, fontFamily: '"IBM Plex Mono"', fontWeight: NUM.weight, fontSize: NUM.size}}>{`0${k + 1}`}</Rise>
            <Rise show={show} x={NAME_X} y={ys[k] - 30} h={56} w={W - NAME_X} style={{color: C.ink, fontFamily: '"IBM Plex Sans"', fontWeight: NAME.weight, fontSize: NAME.size}}>{l.name}</Rise>
            {l.spec && f >= a + 3 && (
              <Rise show={springAt(f, a + 3, FPS, 'snap')} x={NAME_X} y={ys[k] + 23} h={38} w={W - NAME_X} style={{color: C.grey, fontFamily: '"IBM Plex Mono"', fontWeight: SPEC.weight, fontSize: SPEC.size}}>{l.spec}</Rise>
            )}
          </React.Fragment>
        );
      })}
      {title && f >= t.title && (
        <>
          <div style={{position: 'absolute', left: SAFE.x0, top: TITLE_Y, width: 68 * easeOutCubic(clamp((f - t.title) / 8)), height: 8, backgroundColor: C.accent}} />
          {(() => {
            let x = SAFE.x0;
            const space = measureText(' ', {...TITLE, size: title.size});
            return title.words.map((w, i) => {
              const width = measureText(w, {...TITLE, size: title.size});
              const at = t.title + 5 + i * 3;
              const node = f >= at ? (
                <Rise key={i} show={springAt(f, at, FPS, 'snap')} x={x} y={title.top} h={title.lh} w={width + 12} style={{color: C.ink, fontFamily: '"IBM Plex Sans"', fontWeight: TITLE.weight, fontSize: title.size, letterSpacing: `${TITLE.tracking}em`}}>{w}</Rise>
              ) : null;
              x += width + space;
              return node;
            });
          })()}
          {s.line && f >= t.title + 8 + title.words.length * 3 && (
            <Rise show={springAt(f, t.title + 8 + title.words.length * 3, FPS, 'snap')} x={SAFE.x0} y={title.top + title.lh + 8} h={40} w={W - SAFE.x0} style={{color: C.grey, fontFamily: '"IBM Plex Mono"', fontWeight: LINE.weight, fontSize: LINE.size, letterSpacing: `${LINE.tracking}em`}}>
              {s.line.toUpperCase()}
            </Rise>
          )}
        </>
      )}
      <Captions layouts={props.plan.captions} ink="light" accent={C.accent} />
    </AbsoluteFill>
  );
};

export const TEARDOWN_DEFAULT: ShotProps = {
  id: 'teardown-default', frames: 150, beats: {open: 20}, captions: [], last: false,
  slots: {
    shape: 'phone', title: 'Your phone, opened', line: 'Exploded view · 6 layers',
    layers: [
      {kind: 'glass', name: 'Glass', spec: '0.7 mm'}, {kind: 'screen', name: 'Display', spec: 'OLED'}, {kind: 'battery', name: 'Battery', spec: 'lithium-ion'},
      {kind: 'board', name: 'Circuit board', spec: 'one main chip'}, {kind: 'coil', name: 'Coil', spec: 'copper'}, {kind: 'tray', name: 'Back case', spec: 'aluminium'},
    ],
  },
};
