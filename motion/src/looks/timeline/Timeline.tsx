// Your look #17, "Stories: Timeline": a walk along the years on a floor in perspective. The blue fill and its
// playhead lead (each milestone's year is reached on its spoken word), each card hinges up off its stem like a pop-up
// book, the NOW card lands last, and the camera walks the years in one eased move, landing a second after the playhead.
import {ThreeCanvas} from '@remotion/three';
import React, {useMemo} from 'react';
import {AbsoluteFill, CalculateMetadataFunction, useCurrentFrame} from 'remotion';
import {CanvasTexture, Color, DoubleSide, LinearFilter, SRGBColorSpace} from 'three';
import {Orbit, OrbitCamera, orbitBetween, placeAnchors, project} from '../../kit/camera';
import {Captions, planCaptions} from '../../kit/captions';
import {clamp, easeInCubic, easeInOutCubic, easeOutCubic, mix, ramp} from '../../kit/ease';
import {fontCss, fitLines, measureText, TypeSpec} from '../../kit/measure';
import {loadFamilies, useFonts} from '../../kit/fonts';
import {Icon} from '../../kit/icons';
import {boxAt, textProblems} from '../../kit/layout';
import {through} from '../../kit/path';
import {FPS, H, HOLD_AT_END, HOLD_BEFORE_CUT, SAFE, W} from '../../kit/safe';
import {Plan, ShotProps, TextBox, beat} from '../../kit/shot';
import {settleFrames, springAt} from '../../kit/spring';

export type Milestone = {year: number; title: string; line: string; icon?: string};
export type TimelineSlots = {
  kicker: string; // "THE WEB · 1991 TO NOW"
  headline: string; // one line, its payoff phrase in blue
  payoff?: string; // the part of the headline shown in blue
  from: number; // the first year on the line
  to: number; // the NOW year
  after?: number; // pale future years after now (default 1)
  milestones: Milestone[]; // 2-4, in order; the last is the NOW card (beats m1, m2, ... and now)
};

const C = {
  floor: '#F5F6F8',
  floorNear: '#E3E6EB',
  ink: '#0E1116',
  grey: '#6A717C',
  pale: '#B7BEC8',
  blue: '#2442F5',
  white: '#FFFFFF',
};
const PALETTE = Object.values(C);
const SANS = 'Schibsted Grotesk';
const MONO = 'JetBrains Mono';

const T: Record<string, TypeSpec> = {
  kicker: {family: MONO, weight: 600, size: 24, tracking: 0.12},
  headline: {family: SANS, weight: 800, size: 66, tracking: -0.03},
  year: {family: MONO, weight: 600, size: 21, tracking: 0.08},
  title: {family: SANS, weight: 700, size: 33, tracking: -0.01},
  line: {family: SANS, weight: 500, size: 23},
  floorYear: {family: SANS, weight: 800, size: 120, tracking: -0.03},
};

// the frame
const LOGO_Y = 262;
const HEAD_TOP = 300;
const CAPTION_Y = 1355;
const LINE_LEN = 10; // world units from the first year to now
const STEM_PX = 84; // a stem's length on the frame at the final framing (shorter where the cards need room)
const MIN_STEM_PX = 26;
const CARD_W = 420;
const THUMB = 86;
const CARD_PAD = 16;
const GAP = 14; // px between cards
// low and close on the first years, turned down the line -> craned up, pulled back, square (found by search: the first
// year at about (250, 690) and now at (470, 1250) at the end, the first year's label inside the frame at the start)
// the opening looks almost straight down the line (as in the reference), then swings out and up to the whole story
const START: Orbit = {target: [-0.5, 0, -1.75], radius: 15.5, azimuth: -2, elevation: 34, fov: 34};
const FINAL: Orbit = {target: [2, 0, 6], radius: 34, azimuth: -16, elevation: 40, fov: 34};
const LANDS_AFTER = FPS; // the camera lands this long after the playhead stops

const slotsOf = (p: ShotProps): TimelineSlots => p.slots as unknown as TimelineSlots;
const restOf = (p: ShotProps): number => p.frames - (p.last ? HOLD_AT_END : HOLD_BEFORE_CUT);
const beatNames = (n: number) => Array.from({length: n}, (_, i) => (i === n - 1 ? 'now' : `m${i + 1}`));

const zOf = (s: TimelineSlots, year: number) => ((year - s.from) / Math.max(1, s.to - s.from)) * LINE_LEN;

/** The camera: one long move, already under way on frame one, landing LANDS_AFTER after the playhead stops. */
const cameraAt = (frame: number, landAt: number): Orbit => {
  const t = clamp(frame / Math.max(1, landAt));
  return orbitBetween(START, FINAL, 0.12 * t + 0.88 * easeInOutCubic(t));
};

/** The card's lines: the title wraps to two lines at most. */
const cardText = (m: Milestone, now: boolean) => {
  const words = m.title.split(/\s+/).filter(Boolean);
  const textW = CARD_W * (now ? 1.08 : 1) - THUMB - CARD_PAD * 3;
  const title = fitLines(words, T.title, textW, 2, 26);
  const lw = m.line.split(/\s+/).filter(Boolean);
  const line = fitLines(lw, T.line, textW, 2, 19);
  const titleLines = title.lines.map((idx) => idx.map((i) => words[i]).join(' '));
  const lineLines = line.lines.map((idx) => idx.map((i) => lw[i]).join(' '));
  const h = CARD_PAD * 2 + 21 * 1.3 + 6 + titleLines.length * title.size * 1.12 + 4 + lineLines.length * line.size * 1.25;
  return {titleLines, titleSize: title.size, lineLines, lineSize: line.size, h: Math.max(h, THUMB + CARD_PAD * 2), fits: title.fits && line.fits};
};

/** Where each card sits at the final framing: above its stem, cascading down and to the right, below the headline and
 * never on another card (a stem gets shorter where the cards need the room). */
const layoutCards = (s: TimelineSlots, headBottom: number) => {
  const n = s.milestones.length;
  const problems: string[] = [];
  let highest = headBottom + 22; // the next card's top may not be above this
  const cards = s.milestones.map((m, i) => {
    const now = i === n - 1;
    const scale = now ? 1.06 : 0.92 + (0.08 * i) / Math.max(1, n - 2);
    const text = cardText(m, now);
    const z = zOf(s, m.year);
    const base = project([0, 0, z], FINAL);
    const up = project([0, 1, z], FINAL);
    const ux = up[0] - base[0];
    const uy = up[1] - base[1];
    const unit = Math.hypot(ux, uy) || 1;
    const w = CARD_W * (now ? 1.08 : 1) * scale;
    const h = text.h * scale;
    let bottom = Math.max(base[1] - STEM_PX, highest + h);
    if (bottom > base[1] - MIN_STEM_PX) {
      if (base[1] - MIN_STEM_PX - h < highest - 0.5) {
        problems.push(i === 0 ? 'the first milestone sits too high for its card to fit under the headline'
          : `milestones ${i} and ${i + 1} are too close in time for their cards to stand apart`);
      }
      bottom = base[1] - MIN_STEM_PX;
    }
    highest = bottom + GAP;
    const stemPx = (base[1] - bottom) / Math.max(0.2, Math.abs(uy / unit)); // along the stem, on the frame
    const topX = base[0] + (ux / unit) * stemPx;
    let left = Math.min(topX - 26 * scale, SAFE.x1 - w);
    if (topX < left + 14 * scale) left = topX - 14 * scale;
    const hinge = clamp((topX - left) / scale, 14, w / scale - 14);
    return {m, i, now, scale, text, z, w, h, bottom, left, stemPx, unit, hinge};
  });
  cards.forEach((c) => {
    if (c.left < SAFE.x0 || c.left + c.w > SAFE.x1) problems.push(`card ${c.i + 1} doesn't fit across the frame`);
    if (!c.text.fits) problems.push(`card ${c.i + 1}'s words are too long for it`);
  });
  return {cards, problems};
};

/** A card's stem for this camera: straight up from its base dot, as long on the frame as at the final framing (a little
 * longer while the camera is close, so it stays standing in the scene). */
const stemAt = (c: ReturnType<typeof layoutCards>['cards'][number], orbit: Orbit) => {
  const base = project([0, 0, c.z], orbit);
  const up = project([0, 1, c.z], orbit);
  const dx = up[0] - base[0];
  const dy = up[1] - base[1];
  const len = Math.hypot(dx, dy) || 1;
  const k = clamp(len / c.unit, 0.9, 1.3);
  const stem = c.stemPx * k;
  return {base, top: [base[0] + (dx / len) * stem, base[1] + (dy / len) * stem] as [number, number], k};
};

const headlineOf = (s: TimelineSlots) => {
  const words = s.headline.split(/\s+/).filter(Boolean);
  const fit = fitLines(words, T.headline, SAFE.x1 - SAFE.x0, 2, 48);
  const lines = fit.lines.map((idx) => idx.map((i) => words[i]).join(' '));
  return {lines, size: fit.size, bottom: HEAD_TOP + lines.length * fit.size * 1.08, fits: fit.fits};
};

const YEAR_GAP = 0.34; // world units between the line and a year's right end

/** The years painted on the floor: the milestones' years and the ends big, others small where there's room. Each is as
 * tall as its neighbours allow, and small enough to stay inside the safe box at the final framing. */
const floorYears = (s: TimelineSlots) => {
  const span = s.to - s.from;
  const every = [1, 2, 5, 10, 20, 25, 50, 100, 200, 250, 500].find((k) => span / k <= (k === 5 ? 13 : 12)) ?? 1000;
  const key = new Set([s.from, s.to, ...s.milestones.map((m) => m.year)]);
  const out: {year: number; big: boolean; future: boolean; h: number; w: number}[] = [];
  for (let y = s.from; y <= s.to + (s.after ?? 1); y++) {
    const big = key.has(y);
    const nearKey = [...key].some((k) => k !== y && Math.abs(k - y) < Math.max(1, every * 0.6));
    if (big || (y % every === 0 && !nearKey)) out.push({year: y, big, future: y > s.to, h: 0, w: 0});
  }
  out.forEach((y, i) => {
    const z = zOf(s, y.year);
    const gap = Math.min(i > 0 ? z - zOf(s, out[i - 1].year) : 9, i < out.length - 1 ? zOf(s, out[i + 1].year) - z : 9);
    const aspect = (measureText(String(y.year), T.floorYear) + 24) / 150;
    let h = Math.min(y.big ? 0.62 : 0.4, 0.85 * gap);
    while (h > 0.12 && project([-YEAR_GAP - h * aspect, 0, z], FINAL)[0] < SAFE.x0 + 2) h *= 0.94;
    y.h = h;
    y.w = h * aspect;
  });
  return out;
};

export const planTimeline = async (props: ShotProps): Promise<Plan> => {
  await loadFamilies([SANS, MONO]);
  const s = slotsOf(props);
  const restAt = restOf(props);
  const n = s.milestones.length;
  const problems: string[] = [];
  if (n < 2 || n > 4) problems.push('a timeline has 2 to 4 milestones (the last is the NOW card)');
  if (s.milestones.some((m, i) => i > 0 && m.year <= s.milestones[i - 1].year)) problems.push('the milestones must go forward in time');
  if (s.milestones.some((m) => m.year < s.from || m.year > s.to)) problems.push('every milestone must fall between the first year and now');
  if (s.milestones[n - 1]?.year !== s.to) problems.push('the last milestone (the NOW card) must be the NOW year');
  const names = beatNames(n);
  const beats = names.map((b) => props.beats[b]);
  beats.forEach((b, i) => {
    if (typeof b !== 'number') problems.push(`beat "${names[i]}" is missing`);
    else if (i > 0 && typeof beats[i - 1] === 'number' && b - (beats[i - 1] as number) < 10)
      problems.push(`"${names[i - 1]}" and "${names[i]}" are only ${b - (beats[i - 1] as number)} frames apart: no room for a click on each`);
  });
  const nowAt = beat(props, 'now', props.frames - 40);
  if (nowAt + 4 + settleFrames(FPS, 'pop') > restAt) problems.push(`the NOW card (frame ${nowAt}) is still landing at the hold (frame ${restAt})`);
  const head = headlineOf(s);
  if (!head.fits) problems.push('the headline is too long for two lines');
  const L = layoutCards(s, head.bottom);
  problems.push(...L.problems);
  const cap = planCaptions(props.captions, CAPTION_Y);
  const texts: TextBox[] = [...cap.boxes];
  const all: [number, number] = [0, props.frames];
  texts.push({id: 'kicker', text: s.kicker.toUpperCase(), box: boxAt(SAFE.x0 + 36, LOGO_Y, measureText(s.kicker.toUpperCase(), T.kicker), 24), from: all[0], to: all[1], size: 24});
  head.lines.forEach((l, i) =>
    texts.push({id: `headline-${i + 1}`, text: l, box: boxAt(SAFE.x0, HEAD_TOP + (i + 0.5) * head.size * 1.08, measureText(l, {...T.headline, size: head.size}), head.size, 'left', 1.08), from: all[0], to: all[1], size: head.size}),
  );
  L.cards.forEach((c, i) => {
    const b = beats[i];
    texts.push({id: c.now ? 'now-card' : `card-${i + 1}`, text: `${c.m.year} ${c.m.title} / ${c.m.line}`, box: [c.left, c.bottom - c.h, c.left + c.w, c.bottom], from: typeof b === 'number' ? b : 0, to: props.frames, size: Math.round(T.title.size * c.scale)});
  });
  const landAt = Math.min(restAt, nowAt + LANDS_AFTER);
  // the years on the floor, where they lie once the camera has landed
  floorYears(s).forEach((y) => {
    const z = zOf(s, y.year);
    const corners = [[-YEAR_GAP - y.w, z - y.h / 2], [-YEAR_GAP, z - y.h / 2], [-YEAR_GAP - y.w, z + y.h / 2], [-YEAR_GAP, z + y.h / 2]].map(([x, zz]) => project([x, 0, zz], FINAL));
    const xs = corners.map((c) => c[0]);
    const ys = corners.map((c) => c[1]);
    texts.push({id: `year-${y.year}`, text: String(y.year), box: [Math.min(...xs), Math.min(...ys), Math.max(...xs), Math.max(...ys)], from: landAt, to: props.frames, size: Math.round(Math.max(...ys) - Math.min(...ys))});
  });
  const anchors = [
    {id: 'first year', point: [0, 0, zOf(s, s.from)] as [number, number, number], orbit: FINAL, frame: landAt},
    {id: 'now', point: [0, 0, zOf(s, s.to)] as [number, number, number], orbit: FINAL, frame: landAt},
  ];
  const staged = placeAnchors(anchors);
  return {
    look: 'timeline',
    frames: props.frames,
    beats: props.beats,
    restAt,
    texts: texts.map((t) => ({...t, box: t.box.map(Math.round) as TextBox['box']})),
    captions: cap.layouts,
    palette: PALETTE,
    anchors: staged.placed,
    problems: [...problems, ...cap.problems, ...staged.problems, ...textProblems(texts)],
  };
};

export const timelineMetadata: CalculateMetadataFunction<ShotProps> = async ({props}) => {
  const plan = await planTimeline(props);
  return {durationInFrames: props.frames, props: {...props, plan}};
};

// --- the floor (three.js) ----------------------------------------------------------------------------------------------

const textures = new Map<string, {tex: CanvasTexture; aspect: number}>();
/** A year painted on the floor: its text drawn once into a texture (the typeface is loaded first). */
const yearTexture = (text: string, color: string) => {
  const key = `${text}|${color}`;
  let t = textures.get(key);
  if (!t) {
    const spec = T.floorYear;
    const w = Math.ceil(measureText(text, spec)) + 24;
    const c = document.createElement('canvas');
    c.width = w;
    c.height = 150;
    const g = c.getContext('2d')!;
    g.font = fontCss(spec);
    g.letterSpacing = `${(spec.tracking ?? 0) * spec.size}px`;
    g.fillStyle = color;
    g.textBaseline = 'middle';
    g.textAlign = 'right';
    g.fillText(text, w - 12, 78);
    const tex = new CanvasTexture(c);
    tex.colorSpace = SRGBColorSpace;
    tex.anisotropy = 8;
    tex.minFilter = LinearFilter;
    t = {tex, aspect: w / 150};
    textures.set(key, t);
  }
  return t;
};

const Strip: React.FC<{x0: number; x1: number; z0: number; z1: number; color: string; y: number; order: number}> = ({x0, x1, z0, z1, color, y, order}) => (
  <mesh position={[(x0 + x1) / 2, y, (z0 + z1) / 2]} rotation={[-Math.PI / 2, 0, 0]} renderOrder={order}>
    <planeGeometry args={[Math.abs(x1 - x0), Math.abs(z1 - z0)]} />
    <meshBasicMaterial color={color} depthWrite={false} toneMapped={false} fog={false} />
  </mesh>
);

const Floor: React.FC = () => {
  const colors = useMemo(() => {
    // the floor shades from the haze far away to a cooler grey near the viewer
    const far = new Color(C.floor);
    const near = new Color(C.floorNear);
    const seg = 40;
    const out = new Float32Array((seg + 1) * (seg + 1) * 3);
    for (let r = 0; r <= seg; r++) {
      const c = far.clone().lerp(near, clamp((r / seg - 0.45) / 0.55));
      for (let k = 0; k <= seg; k++) out.set([c.r, c.g, c.b], (r * (seg + 1) + k) * 3);
    }
    return out;
  }, []);
  return (
    <mesh position={[2, -0.01, 5]} rotation={[-Math.PI / 2, 0, 0]} renderOrder={0}>
      <planeGeometry args={[80, 80, 40, 40]}>
        <bufferAttribute attach="attributes-color" args={[colors, 3]} />
      </planeGeometry>
      <meshBasicMaterial vertexColors toneMapped={false} side={DoubleSide} />
    </mesh>
  );
};

const Scene: React.FC<{s: TimelineSlots; orbit: Orbit; head: number}> = ({s, orbit, head}) => {
  const years = floorYears(s);
  const zEnd = zOf(s, s.to + (s.after ?? 1)) + 0.6;
  return (
    <ThreeCanvas width={W} height={H} dpr={1} gl={{antialias: true}} style={{backgroundColor: C.floor}}>
      <color attach="background" args={[C.floor]} />
      <fog attach="fog" args={[C.floor, 30, 64]} />
      <OrbitCamera orbit={orbit} />
      <Floor />
      <gridHelper args={[80, 80, '#D9DDE3', '#DFE2E7']} position={[2, 0, 5]} renderOrder={1} />
      {/* the line still to come, then the blue fill behind the playhead */}
      <Strip x0={-0.03} x1={0.03} z0={zOf(s, s.from) - 0.8} z1={zEnd} color={C.pale} y={0.002} order={2} />
      {years.map(({year}) => {
        const z = zOf(s, year);
        const crossed = head >= year;
        return <Strip key={year} x0={-0.2} x1={0.2} z0={z - 0.016} z1={z + 0.016} color={crossed ? C.blue : C.pale} y={0.003} order={3} />;
      })}
      <Strip x0={-0.055} x1={0.055} z0={zOf(s, s.from) - 0.8} z1={Math.max(zOf(s, s.from) - 0.79, zOf(s, head))} color={C.blue} y={0.004} order={4} />
      {years.map(({year, big, future, h, w}) => {
        const crossed = head >= year;
        const color = future ? C.pale : crossed ? (big ? C.ink : C.grey) : big ? C.grey : C.pale;
        const {tex} = yearTexture(String(year), color);
        return (
          <mesh key={year} position={[-YEAR_GAP - w / 2, 0.002, zOf(s, year)]} rotation={[-Math.PI / 2, 0, 0]} renderOrder={5}>
            <planeGeometry args={[w, h]} />
            <meshBasicMaterial map={tex} transparent depthWrite={false} toneMapped={false} fog={false} />
          </mesh>
        );
      })}
    </ThreeCanvas>
  );
};

// --- the cards (drawn over the floor, where their stems stand) -------------------------------------------------------------

const Card: React.FC<{c: ReturnType<typeof layoutCards>['cards'][number]; open: number; pill: number; scale: number; hinge: number}> = ({c, open, pill, scale, hinge}) => {
  const now = c.now;
  const w = CARD_W * (now ? 1.08 : 1);
  return (
    <div
      style={{
        width: w, height: c.text.h, borderRadius: 12, background: now ? C.blue : C.white, display: 'flex', gap: CARD_PAD,
        padding: CARD_PAD, boxSizing: 'border-box', position: 'absolute', left: -hinge, top: -c.text.h,
        boxShadow: '0 1px 2px rgba(14,17,22,0.08), 0 6px 14px rgba(14,17,22,0.08), 0 18px 36px rgba(14,17,22,0.10)',
        transformOrigin: `${hinge}px 100%`, transform: `scale(${scale}) perspective(900px) rotateX(${90 * (1 - open)}deg)`,
      }}
    >
      <div style={{width: THUMB, height: THUMB, flex: 'none', borderRadius: 8, background: now ? 'rgba(255,255,255,0.14)' : '#EEF0F3', display: 'flex', alignItems: 'center', justifyContent: 'center'}}>
        <Icon name={c.m.icon} size={54} color={now ? C.white : C.ink} />
      </div>
      <div style={{display: 'flex', flexDirection: 'column', minWidth: 0}}>
        <div style={{fontFamily: `"${MONO}"`, fontWeight: 600, fontSize: 21, lineHeight: '27px', letterSpacing: '0.08em', color: now ? '#C9D1FF' : C.blue}}>{c.m.year}</div>
        <div style={{marginTop: 6}}>
          {c.text.titleLines.map((l, k) => (
            <div key={k} style={{fontFamily: `"${SANS}"`, fontWeight: 700, fontSize: c.text.titleSize, lineHeight: `${c.text.titleSize * 1.12}px`, letterSpacing: '-0.01em', color: now ? C.white : C.ink, whiteSpace: 'pre'}}>{l}</div>
          ))}
        </div>
        <div style={{marginTop: 4}}>
          {c.text.lineLines.map((l, k) => (
            <div key={k} style={{fontFamily: `"${SANS}"`, fontWeight: 500, fontSize: c.text.lineSize, lineHeight: `${c.text.lineSize * 1.25}px`, color: now ? '#DCE1FF' : C.grey, whiteSpace: 'pre'}}>{l}</div>
          ))}
        </div>
      </div>
      {now && pill > 0 && (
        <div style={{position: 'absolute', right: -12, top: -16, height: 34, padding: '0 14px', borderRadius: 17, background: C.ink, color: C.white, display: 'flex', alignItems: 'center', gap: 8, fontFamily: `"${MONO}"`, fontWeight: 700, fontSize: 19, letterSpacing: '0.1em', transform: `scale(${pill})`}}>
          <span style={{width: 8, height: 8, borderRadius: 4, background: C.white}} />
          NOW
        </div>
      )}
    </div>
  );
};

export const Timeline: React.FC<ShotProps> = (props) => {
  const ready = useFonts([SANS, MONO]);
  const frame = useCurrentFrame();
  const s = slotsOf(props);
  const plan = props.plan;
  if (!ready || !plan) return <AbsoluteFill style={{backgroundColor: C.floor}} />;
  const n = s.milestones.length;
  const names = beatNames(n);
  const restAt = plan.restAt;
  const at = names.map((b, i) => beat(props, b, Math.round(((i + 1) * props.frames) / (n + 2))));
  const nowAt = at[n - 1];
  const landAt = Math.min(restAt, nowAt + LANDS_AFTER);
  const orbit = cameraAt(frame, landAt);
  // the playhead: already moving, through each milestone's year on its word, braking into now
  const years = s.milestones.map((m) => m.year);
  const pace = (years[n - 1] - years[0]) / Math.max(1, nowAt - at[0]);
  const startYear = Math.max(s.from - 0.6, years[0] - pace * 0.7 * at[0]);
  const headAt = through([
    {frame: 0, value: startYear, slope: at[0] > 0 ? Math.min(pace * 0.8, (years[0] - startYear) / Math.max(1, at[0]) * 2) : pace * 0.5},
    ...years.map((y, i) => ({frame: at[i], value: y, ...(i === n - 1 ? {slope: 0} : {})})),
  ]);
  const head = headAt(frame);
  const headBottom = HEAD_TOP + headlineOf(s).lines.length * headlineOf(s).size * 1.08;
  const L = layoutCards(s, headBottom);
  const head2d = project([0, 0, zOf(s, head)], orbit);
  const ping = clamp((frame - nowAt - 2) / 16);
  const hl = headlineOf(s);
  const payoff = s.payoff ?? '';
  return (
    <AbsoluteFill style={{backgroundColor: C.floor}}>
      <Scene s={s} orbit={orbit} head={head} />
      {/* the playhead */}
      <svg width={W} height={H} style={{position: 'absolute', left: 0, top: 0}}>
        <circle cx={head2d[0]} cy={head2d[1]} r={22} fill="rgba(36,66,245,0.10)" stroke="rgba(36,66,245,0.35)" strokeWidth={1.5} />
        {frame >= nowAt + 2 && ping < 1 && (
          <circle cx={head2d[0]} cy={head2d[1]} r={mix(22, 120, easeOutCubic(ping))} fill="none" stroke={C.blue} strokeWidth={mix(2.5, 0, easeInCubic(ping))} />
        )}
        {/* the stems and their base dots */}
        {L.cards.map((c, i) => {
          if (frame < at[i]) return null;
          const {base, top} = stemAt(c, orbit);
          const grow = ramp(frame, at[i], at[i] + 5, easeOutCubic);
          const dot = springAt(frame, at[i], FPS, 'snap');
          return (
            <g key={i}>
              <line x1={base[0]} y1={base[1]} x2={mix(base[0], top[0], grow)} y2={mix(base[1], top[1], grow)} stroke={C.ink} strokeWidth={2} />
              <circle cx={base[0]} cy={base[1]} r={7 * dot} fill={C.blue} stroke={C.white} strokeWidth={2.5} />
            </g>
          );
        })}
        <circle cx={head2d[0]} cy={head2d[1]} r={9} fill={C.blue} stroke={C.white} strokeWidth={3} />
      </svg>
      {/* the cards, hinging up off their stems */}
      {L.cards.map((c, i) => {
        const opensAt = at[i] + 4;
        if (frame < opensAt) return null;
        const {top, k} = stemAt(c, orbit);
        const open = springAt(frame, opensAt, FPS, 'pop');
        const pill = c.now ? springAt(frame, opensAt + 6, FPS, 'snap') : 0;
        // while the camera is still moving, a card slides along its stem's top so it never leaves the safe box
        const sc = c.scale * Math.min(1, k); // a card keeps its size; only its stem stretches with the camera
        const wide = CARD_W * (c.now ? 1.08 : 1);
        const left = clamp(top[0] - c.hinge * sc, SAFE.x0, SAFE.x1 - wide * sc);
        const hinge = clamp((top[0] - left) / sc, 14, wide - 14);
        return (
          <div key={i} style={{position: 'absolute', left: top[0], top: top[1], width: 0, height: 0}}>
            <Card c={c} open={open} pill={pill} scale={sc} hinge={hinge} />
          </div>
        );
      })}
      {/* the headline block */}
      <div style={{position: 'absolute', left: SAFE.x0, top: LOGO_Y - 11, width: 22, height: 22, borderRadius: 6, background: C.ink}} />
      <div style={{position: 'absolute', left: SAFE.x0 + 36, top: LOGO_Y - 15, fontFamily: `"${MONO}"`, fontWeight: 600, fontSize: 24, lineHeight: '30px', letterSpacing: '0.12em', color: C.grey, whiteSpace: 'pre'}}>
        {s.kicker.toUpperCase()}
      </div>
      {hl.lines.map((l, i) => {
        const p = payoff && l.includes(payoff) ? l.indexOf(payoff) : -1;
        return (
          <div key={i} style={{position: 'absolute', left: SAFE.x0, top: HEAD_TOP + i * hl.size * 1.08, fontFamily: `"${SANS}"`, fontWeight: 800, fontSize: hl.size, lineHeight: `${hl.size * 1.08}px`, letterSpacing: '-0.03em', color: C.ink, whiteSpace: 'pre'}}>
            {p < 0 ? l : (
              <>
                {l.slice(0, p)}
                <span style={{color: C.blue}}>{payoff}</span>
                {l.slice(p + payoff.length)}
              </>
            )}
          </div>
        );
      })}
      <Captions layouts={plan.captions} ink="dark" accent={C.blue} />
    </AbsoluteFill>
  );
};

export const TIMELINE_DEFAULT: ShotProps = {
  id: 'timeline-default',
  frames: 180,
  beats: {m1: 10, m2: 60, now: 120},
  captions: [],
  last: false,
  slots: {
    kicker: 'Example · 2000 to now',
    headline: 'An example headline',
    from: 2000,
    to: 2024,
    milestones: [
      {year: 2000, title: 'A start', line: 'Something small'},
      {year: 2012, title: 'A middle', line: 'Something bigger'},
      {year: 2024, title: 'Now', line: 'Something huge'},
    ],
  } as unknown as Record<string, unknown>,
};
