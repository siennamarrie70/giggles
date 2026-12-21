// Blue Grid beyond its machines: one of the scenes in scenes/, with a title or a number that counts in the title's place,
// up to three callouts and measuring lines. The scene, the camera and the flow ease to a stop together before the cut.
//
// Slots: scene (SCENES), title or number {name, from, to, unit, over, hot}, parts [{at, word, line}] x0-3, and the scene's own.
// Beats: the scene's own (SceneDef.needs), `number` (the frame the count lands on `to`; it starts `over` frames before),
// `part1` ... `part3` (each callout).
import {Bloom, EffectComposer} from '@react-three/postprocessing';
import {ThreeCanvas} from '@remotion/three';
import React, {useMemo} from 'react';
import {AbsoluteFill, useCurrentFrame} from 'remotion';
import {CanvasTexture, Color, RepeatWrapping, ShaderMaterial, SRGBColorSpace} from 'three';
import {Orbit, OrbitCamera, placeAnchors, project} from '../../kit/camera';
import {Captions, planCaptions} from '../../kit/captions';
import {clamp, easeInOutSine, mix} from '../../kit/ease';
import {loadFamilies, useFonts} from '../../kit/fonts';
import {boxAt, textProblems} from '../../kit/layout';
import {fitLines, measureText} from '../../kit/measure';
import {FPS, H, HOLD_AT_END, HOLD_BEFORE_CUT, SAFE, W} from '../../kit/safe';
import {Plan, ShotProps, TextBox} from '../../kit/shot';
import {springAt} from '../../kit/spring';
import type {Cue, SceneDef} from './scenes/core';
import {choice, poles, slosh, spinStop} from './scenes/globes';
import {gauges, surge} from './scenes/measures';
import {pull, ride} from './scenes/planet';
import {behind, fly, slam, tornado, wind} from './scenes/streets';
import {C, Callout, CalloutLayer, DimLayer, grouped, LINE, NAME, NUMBER, NUMBER_TOP, NumberLayer, numberWidth, PALETTE, S, sheetOf, TITLE, TITLE_TOP, TitleLayer, WORD} from './stage';

export const SCENES: Record<string, SceneDef> = {'spin-stop': spinStop, ride, pull, slam, fly, wind, gauges, tornado, behind, poles, slosh, surge, choice};

type NumberSlot = {name: string; from?: number; to: number; unit?: string; over?: number; hot?: boolean; late?: boolean}; // late: not there until it starts to count
type Slots = {scene?: string; title?: string; number?: NumberSlot; parts?: {at: string; word: string; line?: string}[]};
const slotsOf = (p: ShotProps): Slots => p.slots as Slots;
export const isScene = (p: ShotProps): boolean => Boolean(slotsOf(p).scene);

const CAPTION_Y = 1368;
const EASE = 18; // frames the scene takes to come to rest
const LANDS = 16; // frames a callout takes to land

/** The scene's own time: the frame, but for its last frames, in which it slows down to a stop. */
const timeAt = (f: number, restAt: number): number => {
  const from = restAt - EASE;
  if (f <= from) return f;
  const x = clamp((f - from) / EASE);
  return from + EASE * (x - (x * x) / 2);
};

const cueOf = (props: ShotProps): Cue => {
  const restAt = props.frames - (props.last ? HOLD_AT_END : HOLD_BEFORE_CUT + 1);
  return {b: props.beats, restAt, slots: props.slots};
};

/** When a late number comes on. */
const showsAt = (n: NumberSlot, q: Cue) => (n.late && q.b.number !== undefined ? Math.max(0, q.b.number - (n.over ?? 20)) : 0);
/** What the number reads at a frame, and its colour. */
const numberAt = (n: NumberSlot, d: SceneDef, f: number, q: Cue): {text: string; color: string; pop: number} => {
  const land = q.b.number;
  const from = n.from ?? n.to;
  if (land === undefined || from === n.to) return {text: grouped(n.to), color: n.hot ? C.hot : C.ink, pop: 1};
  const t = d.count ? d.count(f, q) : easeInOutSine(clamp((f - land + (n.over ?? 20)) / (n.over ?? 20)));
  return {text: grouped(mix(from, n.to, t)), color: t >= 1 && n.hot ? C.hot : C.ink, pop: 1 + 0.07 * (f >= land ? Math.exp(-(f - land) / 4) : 0)};
};

const calloutsOf = (s: Slots, d: SceneDef, f: number, q: Cue, o: Orbit): (Callout & {k: number})[] =>
  (s.parts ?? []).slice(0, 3).flatMap((p, k) => {
    const spot = d.spots(f, q)[p.at];
    const side = d.sides[p.at];
    if (!spot || !side) return [];
    const word = p.word.toUpperCase();
    const width = Math.max(measureText(word, WORD) - WORD.size * (WORD.tracking ?? 0), p.line ? measureText(p.line, LINE) : 0);
    const [x, y] = project(spot, o);
    const ruleY = side.y ?? y;
    const len = Math.max(width + 22, 130);
    const [a, b] = side.left ? [x - len, x] : [x, x + len];
    const shift = side.left ? Math.max(0, SAFE.x0 - a) : Math.min(0, SAFE.x1 - b);
    const textX = Math.max(SAFE.x0, side.left ? (side.y ? a : SAFE.x0) : side.y ? Math.min(a, SAFE.x1 - width) : SAFE.x1 - width);
    return [{
      k, dot: [x, y] as [number, number], ruleY, x0: side.left ? (side.y ? a + shift : SAFE.x0) : Math.min(a, textX), x1: side.left ? b : side.y ? Math.max(a, b + shift) : SAFE.x1, textX,
      textY: side.up ? ruleY - (p.line ? 76 : 34) : ruleY + 36, width, word, up: side.up, line: p.line,
    }];
  });

export const planWorld = async (props: ShotProps): Promise<Plan> => {
  await loadFamilies(['Montserrat']);
  const s = slotsOf(props);
  const q = cueOf(props);
  const d = SCENES[s.scene ?? ''];
  const cap = planCaptions(props.captions, CAPTION_Y);
  const texts: TextBox[] = [...cap.boxes];
  const problems: string[] = [];
  const done = (anchors: Plan['anchors'] = []): Plan => ({
    look: 'blue-grid', frames: props.frames, beats: props.beats, restAt: q.restAt, texts, captions: cap.layouts, palette: [...PALETTE, ...Object.values(S)], anchors, problems: [...problems, ...cap.problems, ...textProblems(texts)],
  });
  if (!d) {
    problems.push(`there's no scene "${s.scene}" (it has ${Object.keys(SCENES).join(', ')})`);
    return done();
  }
  for (const name of d.needs) if (typeof props.beats[name] !== 'number') problems.push(`beat "${name}" is missing`);
  if (problems.length) return done();
  if (s.title && s.number) problems.push('a title and a number take the same place: one of them');
  if (s.title) {
    const words = s.title.split(/\s+/).filter(Boolean);
    const fit = fitLines(words, TITLE, SAFE.x1 - SAFE.x0, 2, 54);
    if (!fit.fits) problems.push(`the title "${s.title}" is too long`);
    fit.lines.forEach((idx, n) => {
      const lh = fit.size * 1.14;
      texts.push({id: `title ${n + 1}`, text: idx.map((i) => words[i]).join(' '), box: [SAFE.x0, Math.round(TITLE_TOP + n * lh), Math.round(SAFE.x0 + fit.widths[n]), Math.round(TITLE_TOP + (n + 1) * lh)], from: 0, to: props.frames, size: fit.size});
    });
  }
  if (s.number) {
    const n = s.number;
    const widest = Math.max(...[n.from ?? n.to, n.to].map((v) => numberWidth(grouped(v), n.unit ?? '')));
    const name = n.name.toUpperCase();
    texts.push({id: 'number name', text: name, box: [SAFE.x0, TITLE_TOP, Math.round(SAFE.x0 + measureText(name, NAME)), TITLE_TOP + 44], from: showsAt(n, q), to: props.frames, size: NAME.size});
    texts.push({id: 'number', text: `${grouped(n.to)} ${n.unit ?? ''}`.trim(), box: [SAFE.x0, NUMBER_TOP + 12, Math.round(SAFE.x0 + widest), NUMBER_TOP + 124], from: showsAt(n, q), to: props.frames, size: NUMBER.size});
    if (typeof props.beats.number === 'number' && n.from !== undefined && n.from !== n.to && props.beats.number > q.restAt) problems.push('the number is still counting at the hold');
  }
  const o = d.orbit(q.restAt, q);
  for (const p of s.parts ?? []) if (!d.spots(0, q)[p.at]) problems.push(`there's nothing called "${p.at}" in it (it has ${Object.keys(d.sides).join(', ')})`);
  if ((s.parts ?? []).length > 3) problems.push('more than three callouts crowd the picture');
  const calls = calloutsOf(s, d, q.restAt, q, o);
  for (const c of calls) {
    const at = props.beats[`part${c.k + 1}`];
    if (typeof at !== 'number') problems.push(`beat "part${c.k + 1}" (the callout "${c.word}") is missing`);
    else if (at + LANDS > q.restAt) problems.push(`the callout "${c.word}" is still landing at the hold (frame ${q.restAt})`);
    texts.push({id: `callout ${c.k + 1}`, text: c.word, box: boxAt(c.textX, c.textY, c.width, WORD.size, 'left', 1.15), from: (at ?? 0) + 8, to: props.frames, size: WORD.size});
    if (c.line) texts.push({id: `callout ${c.k + 1} line`, text: c.line, box: boxAt(c.textX, c.up ? c.ruleY - 26 : c.ruleY + 84, measureText(c.line, LINE), LINE.size, 'left', 1.1), from: (at ?? 0) + 11, to: props.frames, size: LINE.size});
  }
  const {placed, problems: off} = placeAnchors((s.parts ?? []).flatMap((p) => (d.spots(q.restAt, q)[p.at] ? [{id: p.at, point: d.spots(q.restAt, q)[p.at], orbit: o, frame: q.restAt}] : [])));
  problems.push(...off);
  return done(placed);
};

// --- the sheet when it slides -----------------------------------------------------------------------------------------------

/** The printed grid as it passes: the sheet's lines drawn over its blue, smeared as far as they move in a frame. */
const slidingSheet = () => {
  const c = document.createElement('canvas');
  [c.width, c.height] = [1056, 66]; // 16 squares of 66 px
  const g = c.getContext('2d')!;
  g.fillStyle = '#FFFFFF';
  for (let k = 0; k < 32; k++) {
    g.globalAlpha = k % 2 ? 0.13 : 0.36;
    g.fillRect(k * 33, 0, 2, 66);
  }
  const t = new CanvasTexture(c);
  t.wrapS = t.wrapT = RepeatWrapping;
  t.colorSpace = SRGBColorSpace;
  return new ShaderMaterial({
    depthTest: false, depthWrite: false, uniforms: {uGrid: {value: t}, uAt: {value: 0}, uFast: {value: 0}, uPool: {value: new Color(C.pool)}, uMid: {value: new Color(C.mid)}, uEdge: {value: new Color(C.edge)}, uLine: {value: new Color(C.grid)}},
    vertexShader: 'varying vec2 vUv;\nvoid main() { vUv = uv; gl_Position = vec4(position.xy, 0.9999, 1.0); }',
    fragmentShader: `varying vec2 vUv;
uniform sampler2D uGrid;
uniform float uAt, uFast;
uniform vec3 uPool, uMid, uEdge, uLine;
void main() {
  vec2 p = vec2(vUv.x * 1080.0, (1.0 - vUv.y) * 1920.0);
  float d = clamp((distance(p, vec2(540.0, 820.0)) - 60.0) / 1180.0, 0.0, 1.0);
  vec3 c = d < 0.45 ? mix(uPool, uMid, d / 0.45) : mix(uMid, uEdge, (d - 0.45) / 0.55);
  float up = 0.0;
  for (int i = 0; i < 24; i++) up += texture2D(uGrid, vec2((p.x - 12.0 + uAt - uFast * float(i) / 24.0) / 1056.0, 0.5)).a;
  up /= 24.0;
  float q = mod(p.y - 24.0, 66.0);
  float across = q < 2.0 ? 0.36 : (q >= 33.0 && q < 35.0 ? 0.13 : 0.0);
  c = mix(c, uLine, max(up, across));
  float grain = fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453) - 0.5;
  gl_FragColor = vec4(c + grain * 0.012, 1.0);
  #include <colorspace_fragment>
}`,
  });
};
const Sliding: React.FC<{at: number; fast: number}> = ({at, fast}) => {
  const m = useMemo(slidingSheet, []);
  m.uniforms.uAt.value = at;
  m.uniforms.uFast.value = fast;
  return <mesh material={m} renderOrder={-10} frustumCulled={false}><planeGeometry args={[2, 2]} /></mesh>;
};

// --- the shot ----------------------------------------------------------------------------------------------------------------

const Scene: React.FC<{d: SceneDef; f: number; w: number; q: Cue; o: Orbit}> = ({d, f, w, q, o}) => {
  const k = d.reach / 4;
  const slide = d.scroll?.(w, q);
  return (
    <>
      <OrbitCamera orbit={o} />
      {slide ? <Sliding at={slide[0]} fast={slide[1]} /> : <primitive attach="background" object={sheetOf()} />}
      <hemisphereLight args={['#E6EEF9', '#4A74A8', 1.5]} />
      <directionalLight
        position={[-6.5 * k, 8 * k, 7 * k]} color="#FFFDF8" intensity={2.65} castShadow shadow-mapSize={[2048, 2048]} shadow-radius={5} shadow-blurSamples={14} shadow-bias={-0.0012}
        shadow-camera-left={-d.reach} shadow-camera-right={d.reach} shadow-camera-top={d.reach} shadow-camera-bottom={-d.reach} shadow-camera-near={0.5 * k} shadow-camera-far={26 * k}
      />
      <directionalLight position={[6, -2, 4]} color="#7FB0EE" intensity={0.55} />
      <d.Body f={f} w={w} q={q} />
      <EffectComposer multisampling={4}>
        <Bloom mipmapBlur luminanceThreshold={1.02} luminanceSmoothing={0.25} intensity={0.85} radius={0.6} />
      </EffectComposer>
    </>
  );
};

export const BlueWorld: React.FC<ShotProps> = (props) => {
  const ready = useFonts(['Montserrat']);
  const frame = useCurrentFrame();
  const s = slotsOf(props);
  const d = SCENES[s.scene ?? ''];
  const q = useMemo(() => cueOf(props), [props]);
  const title = useMemo(() => {
    if (!ready || !s.title) return null;
    const words = s.title.split(/\s+/).filter(Boolean);
    const fit = fitLines(words, TITLE, SAFE.x1 - SAFE.x0, 2, 54);
    return {size: fit.size, lines: fit.lines.map((idx) => idx.map((i) => words[i]).join(' '))};
  }, [s.title, ready]);
  if (!ready || !props.plan || !d || props.plan.problems.some((p) => p.endsWith('is missing'))) return <AbsoluteFill style={{backgroundColor: C.mid}} />;
  const f = Math.min(frame, q.restAt);
  const o = d.orbit(f, q);
  const calls = calloutsOf(s, d, f, q, o);
  const number = s.number && f >= showsAt(s.number, q) ? numberAt(s.number, d, f, q) : null;
  return (
    <AbsoluteFill style={{backgroundColor: C.mid}}>
      <ThreeCanvas width={W} height={H} dpr={1} flat shadows="variance" gl={{antialias: false}}>
        <Scene d={d} f={f} w={timeAt(f, q.restAt)} q={q} o={o} />
      </ThreeCanvas>
      {d.shade && <div style={{position: 'absolute', left: 0, right: 0, top: d.shade, bottom: 0, background: 'linear-gradient(to bottom, rgba(6,44,98,0) 0px, rgba(6,44,98,0.1) 40px, rgba(6,44,98,0.32) 80px, rgba(6,44,98,0.6) 125px, rgba(6,44,98,0.8) 175px, rgba(5,42,94,0.92) 250px, rgba(4,45,97,0.97) 400px, #042D61 100%)'}} />}
      {d.dims && <DimLayer dims={d.dims(f, q, o)} />}
      {d.Over && <d.Over f={f} q={q} o={o} />}
      {title && <TitleLayer lines={title.lines} size={title.size} />}
      {s.number && number && <NumberLayer name={s.number.name} text={number.text} unit={s.number.unit ?? ''} color={number.color} pop={number.pop * springAt(f + (showsAt(s.number, q) ? 0 : 14), showsAt(s.number, q), FPS, 'snap')} />}
      <CalloutLayer f={f} calls={calls} ats={calls.map((c) => props.beats[`part${c.k + 1}`])} />
      <Captions layouts={props.plan.captions} ink="light" accent={C.cool} />
    </AbsoluteFill>
  );
};
