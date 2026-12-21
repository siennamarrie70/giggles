// Look 11, Scale Lineup: things everyone knows rise one by one in a calm clay studio, smallest to biggest, while the
// camera makes one straight pull-back; a plain label under each says what it is and how tall. Seen side-on through an
// (orthographic) long lens, so nothing distorts and the ground line never moves.
//
// Slots: objects [{name, height (m), label? (default "<height> m"), kind?, model? (clay parts of its own)}], 2-5, smallest
// first.
// Beats: o2 .. oN (object k rises and lands on its word); the last one is needed, the others rise evenly between
// their neighbours. The pull-back is paced by them: each thing has just come into view as it rises.
import {ThreeCanvas} from '@remotion/three';
import {useThree} from '@react-three/fiber';
import React, {useLayoutEffect, useMemo} from 'react';
import {AbsoluteFill, CalculateMetadataFunction, useCurrentFrame} from 'remotion';
import {CanvasTexture, DirectionalLight, Object3D, OrthographicCamera, Plane, Vector3} from 'three';
import {Captions, planCaptions} from '../../kit/captions';
import {ClayObject, KINDS, Kind, Part, Tone, footprint} from '../../kit/clay';
import {clamp} from '../../kit/ease';
import {loadFamilies, useFonts} from '../../kit/fonts';
import {textProblems, boxAt} from '../../kit/layout';
import {measureText} from '../../kit/measure';
import {Knot, through} from '../../kit/path';
import {FPS, H, HOLD_AT_END, HOLD_BEFORE_CUT, SAFE, W} from '../../kit/safe';
import {Plan, ShotProps, TextBox} from '../../kit/shot';
import {settleFrames, springAt} from '../../kit/spring';

const C = {
  top: '#D2D7DD',
  horizon: '#E4E7EB',
  floor: '#CFD4DA',
  clay: '#F1F2F4',
  band: '#D6DBE1',
  window: '#C9CFD7',
  figure: '#6A717B',
  name: '#111316',
  height: '#5B626B',
};
const PALETTE = Object.values(C).concat(['#FFFFFF']);
const TONES: Record<Tone, string> = {clay: C.clay, band: C.band, window: C.window, figure: C.figure};
const FAMILY = 'Instrument Sans';
const NAME_FONT = {family: FAMILY, weight: 600, size: 42};
const HEIGHT_FONT = {family: FAMILY, weight: 500, size: 30};
const GROUND_Y = 1150; // the ground line on the frame (it never moves)
const NAME_Y = 1198; // label lines (centres)
const HEIGHT_Y = 1240;
const CAPTION_Y = 1345;
const TOP_Y = 300; // the tallest thing reaches up to about here at the end
const START_X = 420; // where the first (smallest) thing stands at frame one
const START_SIZE = 0.33; // its height then, as a share of the frame
const YAW = -0.6; // every object turned the same three-quarter view
const PITCH = (6 * Math.PI) / 180; // the camera looks down a touch, so the floor shows
const MIN_GAP = 40; // px between neighbours at the end, at least
const LABEL_GAP = 32; // px between neighbouring labels, at least
const NAME_AFTER = 4; // frames after an object lands that its name snaps in
const HEIGHT_AFTER = 9; // ... and its height
const STOP_AFTER = 30; // the camera stops this long after the biggest lands

type Item = {name: string; height: number; label?: string; kind?: string; model?: Part[]};
type Slots = {objects?: Item[]};
const slotsOf = (p: ShotProps): Slots => p.slots as Slots;
const restOf = (p: ShotProps): number => p.frames - (p.last ? HOLD_AT_END : HOLD_BEFORE_CUT);
const heightText = (h: number) => `${h >= 100 ? Math.round(h) : Number(h.toPrecision(3))} m`;

/** The row at the end: the scale (px per metre), each thing's place, the label size; and the zoom's anchor. */
const layoutOf = (s: Slots) => {
  const problems: string[] = [];
  const raw = s.objects ?? [];
  if (raw.length < 2 || raw.length > 5) problems.push('a lineup has 2 to 5 things');
  if (raw.some((o, i) => i > 0 && o.height < raw[i - 1].height)) problems.push('the things must go from smallest to biggest');
  const items = raw.map((o) => {
    const kind = (KINDS as readonly string[]).includes(o.kind ?? '') ? (o.kind as Kind) : 'box';
    const h = Math.max(0.05, Number(o.height) || 1);
    const [w, d] = footprint(kind, h, o.model);
    const across = w * Math.abs(Math.cos(YAW)) + d * Math.abs(Math.sin(YAW)); // metres across the frame
    return {name: o.name, label: o.label ?? heightText(h), kind, h, across, w, d, model: o.model};
  });
  const hMax = Math.max(1e-3, ...items.map((o) => o.h));
  let best: {k1: number; size: number; centres: number[]; labelW: number[]} | null = null;
  outer: for (let step = 0; step < 30; step++) {
    const k1 = ((GROUND_Y - TOP_Y) / (hMax * Math.cos(PITCH))) * 0.95 ** step;
    for (const ls of [1, 0.9, 0.8, 0.72]) {
      const labelW = items.map((o) =>
        Math.max(measureText(o.name, {...NAME_FONT, size: NAME_FONT.size * ls}), measureText(o.label, {...HEIGHT_FONT, size: HEIGHT_FONT.size * ls})));
      const pw = items.map((o) => o.across * k1);
      const own = items.slice(1).map((_, i) => Math.max(MIN_GAP, (labelW[i] + labelW[i + 1]) / 2 + LABEL_GAP - (pw[i] + pw[i + 1]) / 2));
      for (const gaps of [own.map(() => Math.max(...own)), own]) { // evenly apart when that fits, else each pair as its names need
        const centres = [0];
        for (let i = 1; i < items.length; i++) centres.push(centres[i - 1] + pw[i - 1] / 2 + gaps[i - 1] + pw[i] / 2);
        const left = Math.min(...centres.map((c, i) => c - Math.max(pw[i], labelW[i]) / 2));
        const right = Math.max(...centres.map((c, i) => c + Math.max(pw[i], labelW[i]) / 2));
        if (right - left <= SAFE.x1 - SAFE.x0) {
          const shift = SAFE.x0 + (SAFE.x1 - SAFE.x0 - (right - left)) / 2 - left;
          best = {k1, size: ls, centres: centres.map((c) => c + shift), labelW};
          break outer;
        }
      }
    }
  }
  if (!best) {
    problems.push("the things and their labels don't fit across the frame");
    best = {k1: 1, size: 1, centres: items.map((_, i) => SAFE.x0 + i * 100), labelW: items.map(() => 80)};
  }
  const {k1} = best;
  const xs = best.centres.map((c) => (c - best!.centres[0]) / k1); // metres, the first thing at 0
  const k0 = (START_SIZE * H) / Math.max(0.05, items[0]?.h ?? 1);
  if (k0 < k1 * 1.3) problems.push('the first thing is too big for a pull-back: start the lineup with something small');
  // the zoom's anchor: a point on the ground line that stays put on the frame while the scale changes
  const XA = (best.centres[0] - START_X) / (k0 - k1 || 1);
  const a = best.centres[0] + k1 * XA;
  return {items, xs, k0, k1, XA, a, size: best.size, labelW: best.labelW, problems};
};
type Layout = ReturnType<typeof layoutOf>;

const screenX = (L: Layout, x: number, k: number) => L.a + k * (x - L.XA);

/** The largest scale (px per metre) at which thing i is all in the frame: the view must be pulled back at least this
 * far when it rises. */
const fitOf = (L: Layout, i: number) => {
  const ok = (k: number) => {
    const x = screenX(L, L.xs[i], k);
    const half = (L.items[i].across * k) / 2;
    const top = GROUND_Y - L.items[i].h * k * Math.cos(PITCH);
    return x + half <= W - 24 && x - half >= 24 && top >= 200;
  };
  if (ok(L.k0)) return L.k0;
  let lo = L.k1;
  let hi = L.k0;
  for (let it = 0; it < 40; it++) {
    const m = Math.sqrt(lo * hi);
    if (ok(m)) lo = m;
    else hi = m;
  }
  return lo;
};

const MAX_PULL = 0.11; // the fastest pull-back: the scale may shrink by about this share a frame

/** When each thing rises (on its word; without one, between its neighbours), and the pull-back: one move in one
 * direction, paced by the rises, so each thing has just come into view as it rises, easing to a stop after the
 * biggest lands. */
const timesOf = (props: ShotProps, L: Layout) => {
  const restAt = restOf(props);
  const n = L.items.length;
  const problems: string[] = [];
  const given = L.items.map((_, i) => (i === 0 ? 0 : typeof props.beats[`o${i + 1}`] === 'number' ? props.beats[`o${i + 1}`] : null));
  if (n > 1 && given[n - 1] === null) problems.push(`beat "o${n}" (the biggest landing) is missing`);
  const last = given[n - 1] ?? Math.round(props.frames * 0.55);
  // things without a word rise evenly between the ones that have one
  const known = given.map((g, i) => (i === n - 1 ? last : i === 0 ? Math.round(last * 0.2) : g));
  const rise = known.map((g, i) => {
    if (g !== null) return g;
    let a = i - 1;
    while (known[a] === null) a--;
    let b = i + 1;
    while (known[b] === null) b++;
    return Math.round((known[a] as number) + (((known[b] as number) - (known[a] as number)) * (i - a)) / (b - a));
  });
  rise[0] = -999;
  rise.forEach((r, i) => {
    if (i > 0 && i + 1 < n && r > rise[i + 1]) problems.push(`${L.items[i].name} would land after ${L.items[i + 1].name}`);
  });
  const T = Math.min(restAt, last + STOP_AFTER);
  let level = Math.log(L.k0);
  const knots: Knot[] = [{frame: 0, value: level}];
  for (let i = 1; i < n; i++) {
    const want = i === n - 1 ? Math.log(Math.max(L.k1, fitOf(L, i) * 0.97)) : Math.log(fitOf(L, i) * 0.94);
    level = Math.max(Math.log(L.k1), Math.min(level, want));
    const prev = knots[knots.length - 1];
    if (rise[i] > prev.frame) knots.push({frame: rise[i], value: level});
    const speed = (prev.value - level) / Math.max(1, rise[i] - prev.frame);
    if (speed > MAX_PULL) problems.push(`${L.items[i].name} comes too soon after the one before: the view would have to whip back`);
  }
  knots.push({frame: Math.max(T, knots[knots.length - 1].frame + 1), value: Math.log(L.k1), slope: 0});
  const path = through(knots);
  const scale = (f: number) => Math.exp(path(f));
  return {restAt, T, rise, scale, problems};
};

export const planScaleLineup = async (props: ShotProps): Promise<Plan> => {
  await loadFamilies([FAMILY]);
  const L = layoutOf(slotsOf(props));
  const T = timesOf(props, L);
  const problems = [...L.problems, ...T.problems];
  const lastLabel = Math.max(...T.rise) + HEIGHT_AFTER + settleFrames(FPS, 'snap');
  if (lastLabel > T.restAt) problems.push(`the last label is still landing at the hold (frame ${T.restAt})`);
  if (T.T > T.restAt) problems.push('the camera is still moving at the hold');
  const cap = planCaptions(props.captions, CAPTION_Y);
  const texts: TextBox[] = [...cap.boxes];
  L.items.forEach((o, i) => {
    const x = screenX(L, L.xs[i], L.k1);
    const from = Math.max(0, T.rise[i] + NAME_AFTER);
    const ns = NAME_FONT.size * L.size;
    const hs = HEIGHT_FONT.size * L.size;
    texts.push({id: `name-${i + 1}`, text: o.name, box: boxAt(x, NAME_Y, measureText(o.name, {...NAME_FONT, size: ns}), ns, 'center'), from, to: props.frames, size: Math.round(ns)});
    texts.push({id: `height-${i + 1}`, text: o.label, box: boxAt(x, HEIGHT_Y, measureText(o.label, {...HEIGHT_FONT, size: hs}), hs, 'center'), from: Math.max(0, T.rise[i] + HEIGHT_AFTER), to: props.frames, size: Math.round(hs)});
  });
  const beats: Record<string, number> = {...props.beats, 'camera stops': T.T};
  T.rise.forEach((r, i) => {
    if (i > 0) beats[`${L.items[i].name} lands`] = r;
  });
  return {
    look: 'scale-lineup',
    frames: props.frames,
    beats,
    restAt: T.restAt,
    texts,
    captions: cap.layouts,
    palette: PALETTE,
    anchors: L.items.map((o, i) => ({id: o.name, frame: T.restAt, x: Math.round(screenX(L, L.xs[i], L.k1)), y: GROUND_Y})),
    problems: [...problems, ...cap.problems, ...textProblems(texts)],
  };
};

export const scaleLineupMetadata: CalculateMetadataFunction<ShotProps> = async ({props}) => {
  const plan = await planScaleLineup(props);
  return {durationInFrames: props.frames, props: {...props, plan}};
};

// --- the studio ---------------------------------------------------------------------------------------------------

const FORWARD = new Vector3(0, -Math.sin(PITCH), -Math.cos(PITCH));
const UP = new Vector3(0, Math.cos(PITCH), -Math.sin(PITCH));
const RIGHT = new Vector3(1, 0, 0);
const KEY = new Vector3(-0.42, 0.86, 0.3).normalize(); // toward the key light: high on the left, a little in front

/** The long-lens camera for this frame: k px per metre, the anchor held at (a, GROUND_Y). */
const LensCamera: React.FC<{L: Layout; k: number}> = ({L, k}) => {
  const set = useThree((s) => s.set);
  const cam = useMemo(() => {
    const c = new OrthographicCamera(-W / 2, W / 2, H / 2, -H / 2, 0.1, 4000);
    c.up.set(0, 1, 0);
    return c;
  }, []);
  useLayoutEffect(() => {
    set({camera: cam});
  }, [cam, set]);
  useLayoutEffect(() => {
    const target = new Vector3(L.XA, 0, 0)
      .addScaledVector(RIGHT, -(L.a - W / 2) / k)
      .addScaledVector(UP, (GROUND_Y - H / 2) / k);
    cam.left = -W / 2 / k;
    cam.right = W / 2 / k;
    cam.top = H / 2 / k;
    cam.bottom = -H / 2 / k;
    cam.position.copy(target).addScaledVector(FORWARD, -1500);
    cam.lookAt(target);
    cam.updateProjectionMatrix();
    cam.updateMatrixWorld(true);
  }, [cam, L, k]);
  return null;
};

/** The key light: its shadow covers just what's in view, so shadows stay soft and sharp enough at every scale. */
const KeyLight: React.FC<{L: Layout; k: number}> = ({L, k}) => {
  const light = useMemo(() => {
    const l = new DirectionalLight('#FFFFFF', 2.1);
    l.castShadow = true;
    l.shadow.mapSize.set(2048, 2048);
    l.shadow.radius = 7;
    l.shadow.blurSamples = 16;
    l.shadow.bias = -0.0018; // (the shadow map keeps depths in steps: less than this, and the floor shades itself in a pattern)
    return l;
  }, []);
  const target = useMemo(() => new Object3D(), []);
  useLayoutEffect(() => {
    const x0 = L.XA + (0 - L.a) / k;
    const x1 = L.XA + (W - L.a) / k;
    const cx = (x0 + x1) / 2;
    const hView = GROUND_Y / k;
    const half = Math.max(x1 - x0, hView) * 0.7;
    target.position.set(cx, 0, 0);
    target.updateMatrixWorld();
    light.target = target;
    light.position.set(cx + KEY.x * half * 4, KEY.y * half * 4, KEY.z * half * 4);
    const sc = light.shadow.camera;
    sc.left = -half;
    sc.right = half;
    sc.top = half;
    sc.bottom = -half;
    sc.near = half * 2; // only as deep as the things reach, so the steps stay fine
    sc.far = half * 6;
    sc.updateProjectionMatrix();
    light.shadow.needsUpdate = true;
  }, [light, target, L, k]);
  return (
    <>
      <primitive object={light} />
      <primitive object={target} />
    </>
  );
};

const blobTexture = (() => {
  let tex: CanvasTexture | null = null;
  return () => {
    if (tex) return tex;
    const c = document.createElement('canvas');
    c.width = c.height = 128;
    const g = c.getContext('2d')!;
    const grad = g.createRadialGradient(64, 64, 0, 64, 64, 64);
    grad.addColorStop(0, 'rgba(60,68,80,0.42)');
    grad.addColorStop(0.55, 'rgba(60,68,80,0.16)');
    grad.addColorStop(1, 'rgba(60,68,80,0)');
    g.fillStyle = grad;
    g.fillRect(0, 0, 128, 128);
    tex = new CanvasTexture(c);
    return tex;
  };
})();

const FLOOR_CLIP = [new Plane(new Vector3(0, 1, 0), 0)]; // things rise out of the floor: nothing shows below it

const Scene: React.FC<{L: Layout; k: number; ys: number[]}> = ({L, k, ys}) => (
  <>
    <LensCamera L={L} k={k} />
    <hemisphereLight args={['#FFFFFF', '#C3CAD3', 1.55]} />
    <KeyLight L={L} k={k} />
    {/* the floor, as big as the view needs: one far bigger than the things loses the fine depths their shadows need */}
    <mesh rotation={[-Math.PI / 2, 0, 0]} position={[L.XA + (W / 2 - L.a) / k, 0, 0]} scale={(H / k) * 8} receiveShadow renderOrder={0}>
      <planeGeometry args={[1, 1]} />
      <shadowMaterial opacity={0.2} color="#3C4450" />
    </mesh>
    {L.items.map((o, i) => {
      const {w, d} = o;
      const up = clamp(1 + ys[i] / o.h);
      if (up <= 0) return null;
      return (
        <group key={i} position={[L.xs[i], 0, 0]}>
          {/* contact darkening where it meets the floor */}
          <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.002 * o.h, 0]} scale={[w * 1.5 * up, d * 2.2 * up, 1]} renderOrder={1}>
            <planeGeometry args={[1, 1]} />
            <meshBasicMaterial map={blobTexture()} transparent depthWrite={false} />
          </mesh>
          <group position={[0, ys[i], 0]} rotation={[0, YAW, 0]}>
            <ClayObject kind={o.kind} height={o.h} tones={TONES} clip={FLOOR_CLIP} model={o.model} />
          </group>
        </group>
      );
    })}
  </>
);

const Label: React.FC<{x: number; y: number; text: string; font: typeof NAME_FONT; color: string; s: number}> = ({x, y, text, font, color, s}) => (
  <div
    style={{
      position: 'absolute', left: x - 400, width: 800, top: y - font.size * 0.6, textAlign: 'center', whiteSpace: 'pre',
      fontFamily: `"${font.family}"`, fontWeight: font.weight, fontSize: font.size, lineHeight: `${font.size * 1.2}px`, color,
      transform: `translateY(${(1 - s) * 16}px) scale(${0.9 + 0.1 * s})`, transformOrigin: '50% 50%',
    }}
  >
    {text}
  </div>
);

export const ScaleLineup: React.FC<ShotProps> = (props) => {
  const ready = useFonts([FAMILY]);
  const frame = useCurrentFrame();
  const L = useMemo(() => layoutOf(slotsOf(props)), [props, ready]);
  const T = useMemo(() => timesOf(props, L), [props, L, ready]);
  const k = T.scale(frame);
  // waiting things sit a little deeper than their height, so no roof edge shows through the floor
  const ys = L.items.map((o, i) => (i === 0 ? 0 : (springAt(frame, T.rise[i], FPS, 'snap') - 1) * o.h * 1.03));
  if (!ready || !props.plan) return <AbsoluteFill style={{backgroundColor: C.horizon}} />;
  const ns = NAME_FONT.size * L.size;
  const hs = HEIGHT_FONT.size * L.size;
  return (
    <AbsoluteFill
      style={{
        background: `radial-gradient(ellipse 70% 22% at 50% ${GROUND_Y - 160}px, rgba(255,255,255,0.45), rgba(255,255,255,0) 70%),
          linear-gradient(${C.top} 0px, ${C.horizon} ${GROUND_Y - 40}px, ${C.horizon} ${GROUND_Y + 30}px, ${C.floor} ${H}px)`,
      }}
    >
      <ThreeCanvas width={W} height={H} dpr={1} flat shadows="variance" gl={{antialias: true, alpha: true, localClippingEnabled: true} as never}
        onCreated={({gl}) => { gl.localClippingEnabled = true; gl.setClearColor(0x000000, 0); }}>
        <Scene L={L} k={k} ys={ys} />
      </ThreeCanvas>
      {L.items.map((o, i) => {
        const x = screenX(L, L.xs[i], k);
        const sn = i === 0 ? 1 : springAt(frame, T.rise[i] + NAME_AFTER, FPS, 'snap');
        const sh = i === 0 ? 1 : springAt(frame, T.rise[i] + HEIGHT_AFTER, FPS, 'snap');
        return (
          <React.Fragment key={i}>
            {(i === 0 || frame >= T.rise[i] + NAME_AFTER) && <Label x={x} y={NAME_Y} text={o.name} font={{...NAME_FONT, size: ns}} color={C.name} s={sn} />}
            {(i === 0 || frame >= T.rise[i] + HEIGHT_AFTER) && <Label x={x} y={HEIGHT_Y} text={o.label} font={{...HEIGHT_FONT, size: hs}} color={C.height} s={sh} />}
          </React.Fragment>
        );
      })}
      <Captions layouts={props.plan.captions} ink="dark" accent={C.name} />
    </AbsoluteFill>
  );
};

export const SCALE_DEFAULT: ShotProps = {
  id: 'scale-default',
  frames: 150,
  beats: {o5: 75},
  captions: [],
  last: false,
  slots: {
    objects: [
      {name: 'Person', height: 1.8, kind: 'person'},
      {name: 'Bus', height: 4.4, kind: 'bus'},
      {name: 'House', height: 10, kind: 'house'},
      {name: 'Office block', height: 60, kind: 'office'},
      {name: 'Tower', height: 120, kind: 'tower'},
    ],
  },
};
