// Your look #16, "Finance and data: Stat Chart": one huge number, one line chart, one moment that changed everything.
// The number is always the value under the line's tip; the line turns orange exactly at the event (a spoken word);
// the delta chip pops when the count lands (another word), the end point pings and the value tag slides out.
import React from 'react';
import {AbsoluteFill, CalculateMetadataFunction, useCurrentFrame} from 'remotion';
import {Captions, planCaptions} from '../../kit/captions';
import {clamp, easeInCubic, easeOutCubic, mix, ramp} from '../../kit/ease';
import {loadFamilies, useFonts} from '../../kit/fonts';
import {boxAt, textProblems} from '../../kit/layout';
import {fitLines, measureText, TypeSpec} from '../../kit/measure';
import {through} from '../../kit/path';
import {FPS, HOLD_AT_END, HOLD_BEFORE_CUT, SAFE} from '../../kit/safe';
import {Plan, ShotProps, TextBox, beat} from '../../kit/shot';
import {settleFrames, springAt} from '../../kit/spring';

export type StatSlots = {
  name: string; // the header's left: what the numbers are about (plain text, no logo)
  fine: string; // the header's right: the metric's fine print, e.g. "BALANCE · NOMINAL · USD"
  label: string; // the line over the number
  values: number[]; // the series, evenly spaced
  dates: string[]; // the live date shown for each value ("AGE 38", "MAR 2023")
  ticks: {at: number; text: string}[]; // labels along the base (at = index into values)
  pending?: number; // steps after the last value not reported yet (a hatched strip)
  number: {prefix?: string; divide?: number; unit?: string; decimals?: number};
  event: {at: number; date: string; title: string; line: string}; // the moment the line turns orange
  chip: {text: string; line: string; down?: boolean}; // the delta chip that pops when the count lands
  source: string;
  range?: string; // the period, under the chart on the right
};

const C = {
  bg: '#0A0B0D',
  white: '#F4F5F6',
  grey: '#8B9098',
  dim: '#4A4F57',
  line: '#E9EBEE',
  orange: '#FF5B1F',
};
const PALETTE = Object.values(C);
const SANS = 'Inter Tight';
const MONO = 'IBM Plex Mono';

// the frame, top to bottom (all text inside x 110-970, y 230-1430)
const X0 = SAFE.x0;
const X1 = SAFE.x1;
const HEADER_Y = 262;
const RULE_Y = 292;
const LABEL_Y = 352;
const NUMBER_TOP = 384;
const NUMBER_MAX = 260;
const CHIP_Y = 700;
const PX0 = X0;
const PX1 = 892; // the plot's right edge; the values sit right of it
const PY0 = 790;
const PY1 = 1188;
const TICK_Y = 1220;
const SOURCE_Y = 1264;
const CAPTION_Y = 1355;
const CALLOUT_W = 400; // the callout wraps to this width

const T: Record<string, TypeSpec> = {
  name: {family: MONO, weight: 600, size: 26, tracking: 0.08},
  fine: {family: MONO, weight: 500, size: 19, tracking: 0.06},
  label: {family: SANS, weight: 500, size: 36},
  chip: {family: MONO, weight: 600, size: 26, tracking: 0.02},
  chipLine: {family: SANS, weight: 500, size: 30},
  date: {family: MONO, weight: 500, size: 24, tracking: 0.06},
  axis: {family: MONO, weight: 500, size: 20, tracking: 0.04},
  calloutDate: {family: MONO, weight: 600, size: 22, tracking: 0.06},
  calloutTitle: {family: SANS, weight: 600, size: 34},
  calloutLine: {family: SANS, weight: 500, size: 26},
  source: {family: MONO, weight: 500, size: 17, tracking: 0.05},
  tag: {family: MONO, weight: 600, size: 22, tracking: 0.02},
};

const slotsOf = (p: ShotProps): StatSlots => p.slots as unknown as StatSlots;
const restOf = (p: ShotProps): number => p.frames - (p.last ? HOLD_AT_END : HOLD_BEFORE_CUT);

const format = (v: number, n: StatSlots['number']): string =>
  (v / (n.divide ?? 1)).toLocaleString('en-US', {minimumFractionDigits: n.decimals ?? 0, maximumFractionDigits: n.decimals ?? 0});

/** The y axis: a round top and 3-5 round steps. */
const axisOf = (values: number[]) => {
  const top = Math.max(...values) * 1.08;
  const raw = top / 4;
  const pow = 10 ** Math.floor(Math.log10(raw));
  const step = [1, 2, 2.5, 5, 10].map((m) => m * pow).find((s) => top / s <= 5) ?? 10 * pow;
  const max = Math.ceil(top / step) * step;
  const ticks = Array.from({length: Math.round(max / step)}, (_, i) => (i + 1) * step);
  return {max, ticks};
};

/** Everything that doesn't change from frame to frame. */
const layoutOf = (s: StatSlots) => {
  const n = s.values.length;
  const span = n - 1 + (s.pending ?? 0);
  const axis = axisOf(s.values);
  const x = (i: number) => PX0 + (i / span) * (PX1 - PX0);
  const y = (v: number) => PY1 - (v / axis.max) * (PY1 - PY0);
  const pts = s.values.map((v, i) => [x(i), y(v)] as [number, number]);
  return {n, span, axis, x, y, pts};
};

/** The hero number's size: as big as fits (the largest value the count shows, prefix and unit included). */
const numberSize = (s: StatSlots): number => {
  const widest = format(Math.max(...s.values), s.number);
  for (let size = NUMBER_MAX; size > 120; size -= 4) {
    const w =
      measureText(s.number.prefix ?? '', {family: SANS, weight: 800, size: size * 0.42}) +
      measureText(widest, {family: SANS, weight: 800, size, tracking: -0.035}) +
      measureText(s.number.unit ?? '', {family: SANS, weight: 800, size: size * 0.62});
    if (w <= X1 - X0) return size;
  }
  return 120;
};

/** The callout's lines (the title and the impact line wrap to CALLOUT_W, at most two lines each). */
const calloutLines = (s: StatSlots): {text: string; t: TypeSpec; color: string; top: number}[] => {
  const out: {text: string; t: TypeSpec; color: string; top: number}[] = [];
  let top = 0;
  const add = (text: string, t: TypeSpec, color: string, gap: number) => {
    const words = text.split(/\s+/).filter(Boolean);
    const fit = fitLines(words, t, CALLOUT_W, 2, t.size);
    fit.lines.forEach((idx) => {
      out.push({text: idx.map((i) => words[i]).join(' '), t: {...t, size: fit.size}, color, top});
      top += fit.size * 1.22;
    });
    top += gap;
  };
  add(s.event.date, T.calloutDate, C.orange, 4);
  add(s.event.title, T.calloutTitle, C.white, 2);
  add(s.event.line, T.calloutLine, C.grey, 0);
  return out;
};

/** Where the event's callout goes: beside its leader line, wherever the drawn line, the event and the axes aren't. */
const calloutOf = (s: StatSlots, L: ReturnType<typeof layoutOf>) => {
  const e = s.event.at;
  const ex = L.x(e);
  const ey = L.y(s.values[e]);
  const lines = calloutLines(s);
  const w = Math.max(...lines.map((l) => measureText(l.text, l.t)));
  const last = lines[lines.length - 1];
  const h = last.top + last.t.size * 1.22;
  // the line, sampled every few pixels
  const dense: [number, number][] = [];
  L.pts.forEach((p, i) => {
    if (i === 0) return dense.push(p);
    const [ax, ay] = L.pts[i - 1];
    const steps = Math.max(1, Math.ceil(Math.hypot(p[0] - ax, p[1] - ay) / 4));
    for (let k = 1; k <= steps; k++) dense.push([mix(ax, p[0], k / steps), mix(ay, p[1], k / steps)]);
  });
  const sides: ('left' | 'right')[] = ex > (PX0 + PX1) / 2 ? ['left', 'right'] : ['right', 'left'];
  const tops = [PY0 + 20, PY0 + 0.3 * (PY1 - PY0), ey + 50, PY1 - h - 16].filter((t) => t >= PY0 + 10 && t + h <= PY1 - 10);
  for (const top of tops) {
    for (const side of sides) {
      const x0 = side === 'left' ? ex - 18 - w : ex + 18;
      const box: [number, number, number, number] = [x0, top, x0 + w, top + h];
      const clear = box[0] >= PX0 + 6 && box[2] <= PX1 - 6 && (ey < box[1] - 20 || ey > box[3] + 20) &&
        dense.every(([px, py]) => px < box[0] - 10 || px > box[2] + 10 || py < box[1] - 14 || py > box[3] + 14);
      if (clear) return {side, top, w, h, box, ex, ey, lines, fits: true};
    }
  }
  const x0 = sides[0] === 'left' ? ex - 18 - w : ex + 18;
  return {side: sides[0], top: tops[0] ?? PY0 + 20, w, h, box: [x0, tops[0] ?? PY0 + 20, x0 + w, (tops[0] ?? PY0 + 20) + h] as [number, number, number, number], ex, ey, lines, fits: false};
};

/** An axis label's box: centred on its tick, but kept inside the plot's ends. */
const tickBox = (x: number, w: number): [number, number] => {
  const x0 = Math.min(Math.max(x - w / 2, PX0), PX1 + 40 - w);
  return [x0, x0 + w];
};

// the beats: the line reaches the event on `event` and its last value on `land`
const LEADER = 8; // frames the leader line takes to draw up
const PING = 14; // frames the end ring runs out

export const planStatChart = async (props: ShotProps): Promise<Plan> => {
  await loadFamilies([SANS, MONO]);
  const s = slotsOf(props);
  const restAt = restOf(props);
  const problems: string[] = [];
  const event = props.beats.event;
  const land = props.beats.land;
  if (typeof event !== 'number' || typeof land !== 'number') problems.push('the beats "event" and "land" are both needed');
  else {
    if (event < 8) problems.push(`the event (frame ${event}) comes before the line has started to draw`);
    if (land - event < 18) problems.push(`the count lands only ${land - event} frames after the event`);
    if (land + Math.max(PING + 2, settleFrames(FPS, 'snap')) > restAt) problems.push(`the landing (frame ${land}) is still moving at the hold (frame ${restAt})`);
    if (event + 6 + LEADER + settleFrames(FPS, 'snap') > restAt) problems.push('the callout is still moving at the hold');
  }
  if (s.values.length < 2) problems.push('the series needs at least two values');
  if (s.dates.length !== s.values.length) problems.push('there must be one date per value');
  if (!(s.event.at > 0 && s.event.at < s.values.length - 1)) problems.push('the event must fall inside the series');
  if (s.values.some((v) => v < 0)) problems.push('this chart shows values from 0 up; a negative value would fall below it');

  const L = layoutOf(s);
  const size = numberSize(s);
  const cap = planCaptions(props.captions, CAPTION_Y);
  const all = [0, props.frames];
  const texts: TextBox[] = [...cap.boxes];
  const add = (id: string, text: string, box: TextBox['box'], from: number, to: number, sz: number) => texts.push({id, text, box, from, to, size: sz});
  add('name', s.name.toUpperCase(), boxAt(X0 + 28, HEADER_Y, measureText(s.name.toUpperCase(), T.name), 26), ...(all as [number, number]), 26);
  add('fine', s.fine.toUpperCase(), boxAt(X1, HEADER_Y, measureText(s.fine.toUpperCase(), T.fine), 19, 'right'), ...(all as [number, number]), 19);
  add('label', s.label, boxAt(X0, LABEL_Y, measureText(s.label, T.label), 36), ...(all as [number, number]), 36);
  const final = format(s.values[s.values.length - 1], s.number);
  const nw = measureText(s.number.prefix ?? '', {family: SANS, weight: 800, size: size * 0.42}) + measureText(final, {family: SANS, weight: 800, size, tracking: -0.035}) + measureText(s.number.unit ?? '', {family: SANS, weight: 800, size: size * 0.62});
  add('number', `${s.number.prefix ?? ''}${final}${s.number.unit ?? ''}`, [X0, NUMBER_TOP + size * 0.12, X0 + nw, NUMBER_TOP + size * 0.88], 0, props.frames, size);
  const landF = typeof land === 'number' ? land : props.frames;
  const chipText = `${s.chip.down ? '▼' : '▲'} ${s.chip.text}`;
  const chipW = measureText(chipText, T.chip) + 28;
  add('chip', chipText, [X0, CHIP_Y - 25, X0 + chipW, CHIP_Y + 25], landF, props.frames, 26);
  add('chip-line', s.chip.line, boxAt(X0 + chipW + 18, CHIP_Y, measureText(s.chip.line, T.chipLine), 30), landF, props.frames, 30);
  const widestDate = s.dates.reduce((a, d) => (measureText(d, T.date) > measureText(a, T.date) ? d : a), s.dates[0] ?? '');
  add('date', widestDate, boxAt(X1, CHIP_Y, measureText(widestDate, T.date) + 26, 24, 'right'), ...(all as [number, number]), 24);
  const co = calloutOf(s, L);
  if (!co.fits) problems.push('the callout finds no place clear of the line: shorten its title or line');
  add('callout', `${s.event.date} / ${s.event.title} / ${s.event.line}`, co.box.map(Math.round) as TextBox['box'], typeof event === 'number' ? event : 0, props.frames, 34);
  L.axis.ticks.forEach((t, i) => add(`y-${i + 1}`, format(t, s.number) + (s.number.unit ?? ''), boxAt(X1, L.y(t), measureText(format(t, s.number) + (s.number.unit ?? ''), T.axis), 20, 'right'), ...(all as [number, number]), 20));
  s.ticks.forEach((t, i) => {
    const [a, b] = tickBox(L.x(t.at), measureText(t.text, T.axis));
    add(`x-${i + 1}`, t.text, [a, TICK_Y - 12, b, TICK_Y + 12], ...(all as [number, number]), 20);
  });
  add('source', s.source.toUpperCase(), boxAt(X0, SOURCE_Y, measureText(s.source.toUpperCase(), T.source), 17), ...(all as [number, number]), 17);
  if (s.range) add('range', s.range.toUpperCase(), boxAt(X1, SOURCE_Y, measureText(s.range.toUpperCase(), T.source), 17, 'right'), ...(all as [number, number]), 17);
  if (measureText(s.source.toUpperCase(), T.source) + (s.range ? measureText(s.range.toUpperCase(), T.source) + 30 : 0) > X1 - X0) problems.push('the source and the period are too long for one line');
  if (measureText(`${s.name.toUpperCase()}`, T.name) + 28 + measureText(s.fine.toUpperCase(), T.fine) + 30 > X1 - X0) problems.push('the header is too long for one line');
  if (chipW + 18 + measureText(s.chip.line, T.chipLine) + measureText(widestDate, T.date) + 50 > X1 - X0) problems.push('the chip and its line run into the date');
  return {
    look: 'stat-chart',
    frames: props.frames,
    beats: props.beats,
    restAt,
    texts: texts.map((t) => ({...t, box: t.box.map(Math.round) as TextBox['box']})),
    captions: cap.layouts,
    palette: PALETTE,
    problems: [...problems, ...cap.problems, ...textProblems(texts)],
  };
};

export const statChartMetadata: CalculateMetadataFunction<ShotProps> = async ({props}) => {
  const plan = await planStatChart(props);
  return {durationInFrames: props.frames, props: {...props, plan}};
};

// --- drawing -----------------------------------------------------------------------------------------------------

const Hero: React.FC<{s: StatSlots; value: number; size: number}> = ({s, value, size}) => (
  <div
    style={{
      position: 'absolute', left: X0, top: NUMBER_TOP, height: size, lineHeight: `${size}px`, whiteSpace: 'pre',
      fontFamily: `"${SANS}"`, fontWeight: 800, color: C.white, fontVariantNumeric: 'tabular-nums',
    }}
  >
    {s.number.prefix && (
      <span style={{fontSize: size * 0.42, verticalAlign: 'top', position: 'relative', top: size * 0.1, marginRight: size * 0.02}}>
        {s.number.prefix}
      </span>
    )}
    <span style={{fontSize: size, letterSpacing: '-0.035em'}}>{format(value, s.number)}</span>
    {s.number.unit && <span style={{fontSize: size * 0.62, marginLeft: size * 0.03}}>{s.number.unit}</span>}
  </div>
);

const Mono: React.FC<{t: TypeSpec; color: string; style: React.CSSProperties; children: React.ReactNode}> = ({t, color, style, children}) => (
  <div
    style={{
      position: 'absolute', whiteSpace: 'pre', fontFamily: `"${t.family}"`, fontWeight: t.weight, fontSize: t.size,
      lineHeight: `${t.size * 1.2}px`, letterSpacing: `${t.tracking ?? 0}em`, color, ...style,
    }}
  >
    {children}
  </div>
);

export const StatChart: React.FC<ShotProps> = (props) => {
  const ready = useFonts([SANS, MONO]);
  const frame = useCurrentFrame();
  const s = slotsOf(props);
  const plan = props.plan;
  if (!ready || !plan) return <AbsoluteFill style={{backgroundColor: C.bg}} />;
  const L = layoutOf(s);
  const size = numberSize(s);
  const event = beat(props, 'event', Math.round(props.frames * 0.4));
  const land = beat(props, 'land', Math.round(props.frames * 0.75));
  const last = L.n - 1;
  const e = s.event.at;
  // the tip: moving on frame one, slowing a touch into the event, speeding up the rise, easing into the last value
  const avg1 = e / Math.max(1, event);
  const tipAt = through([
    {frame: 0, value: 0, slope: avg1 * 1.15},
    {frame: event, value: e, slope: avg1 * 0.6},
    {frame: land, value: last, slope: 0},
  ]);
  const tip = clamp(tipAt(frame), 0, last);
  const i0 = Math.floor(tip);
  const f = tip - i0;
  const vAt = (t: number) => {
    const a = Math.floor(t);
    return a >= last ? s.values[last] : mix(s.values[a], s.values[a + 1], t - a);
  };
  const value = frame >= land ? s.values[last] : vAt(tip);
  const tipPt: [number, number] = [L.x(tip), L.y(vAt(tip))];
  const before = L.pts.slice(0, Math.min(i0, e) + 1);
  const whitePts = tip <= e ? [...L.pts.slice(0, i0 + 1), tipPt] : L.pts.slice(0, e + 1);
  const orangePts = tip > e ? [L.pts[e], ...L.pts.slice(e + 1, i0 + 1), ...(f > 0 || i0 < last ? [tipPt] : [])] : [];
  const drawn = tip <= e ? whitePts : [...before, ...orangePts.slice(1)];
  const afterEvent = frame >= event;
  const path = (pts: [number, number][]) => pts.map(([x, y], k) => `${k ? 'L' : 'M'}${x.toFixed(1)},${y.toFixed(1)}`).join(' ');
  const fill = drawn.length > 1 ? `${path(drawn)} L${drawn[drawn.length - 1][0].toFixed(1)},${PY1} L${drawn[0][0].toFixed(1)},${PY1} Z` : '';
  // the event: the dot swells and turns orange, a ring pops on, the leader draws up, the callout snaps in line by line
  const swell = frame >= event ? Math.sin(Math.PI * clamp((frame - event) / 9)) : 0;
  const ringPop = springAt(frame, event, FPS, 'snap');
  const co = calloutOf(s, L);
  const leader = ramp(frame, event + 2, event + 2 + LEADER, easeOutCubic);
  const below = co.top > co.ey;
  const leaderTop = below ? co.top + co.h - 10 : co.top + 13;
  const lines = co.lines.map((_, k) => springAt(frame, event + 2 + LEADER - 2 + k * 3, FPS, 'snap'));
  // the landing: the chip pops, the end point pings, the value tag slides out of the axis
  const chip = springAt(frame, land, FPS, 'snap');
  const ping = clamp((frame - land - 2) / PING);
  const tag = springAt(frame, land + 4, FPS, 'snap');
  const endY = L.y(s.values[last]);
  const tagText = format(s.values[last], s.number) + (s.number.unit ?? '');
  const tagW = measureText(tagText, T.tag) + 18;
  const chipText = `${s.chip.down ? '▼' : '▲'} ${s.chip.text}`;
  const chipW = measureText(chipText, T.chip) + 28;
  const date = s.dates[Math.min(last, Math.round(tip))];
  const cursorOn = frame < land + 6;
  return (
    <AbsoluteFill style={{backgroundColor: C.bg}}>
      {/* the header */}
      <div style={{position: 'absolute', left: X0, top: HEADER_Y - 8, width: 16, height: 16, borderRadius: 3, background: C.white}} />
      <Mono t={T.name} color={C.white} style={{left: X0 + 28, top: HEADER_Y - 26 * 0.6}}>{s.name.toUpperCase()}</Mono>
      <Mono t={T.fine} color={C.grey} style={{right: 1080 - X1, top: HEADER_Y - 19 * 0.6, textAlign: 'right'}}>{s.fine.toUpperCase()}</Mono>
      <div style={{position: 'absolute', left: X0, top: RULE_Y, width: X1 - X0, height: 1.5, background: 'rgba(255,255,255,0.14)'}} />
      <div style={{position: 'absolute', left: X0, top: LABEL_Y - 22, fontFamily: `"${SANS}"`, fontWeight: 500, fontSize: 36, lineHeight: '44px', color: C.grey, whiteSpace: 'pre'}}>
        {s.label}
      </div>
      <Hero s={s} value={value} size={size} />
      {/* the chip row */}
      {frame >= land && (
        <div style={{position: 'absolute', left: X0, top: CHIP_Y - 25, height: 50, display: 'flex', alignItems: 'center', transformOrigin: 'left center', transform: `scale(${mix(0.6, 1, chip)})`}}>
          <div style={{height: 46, width: chipW, borderRadius: 6, background: C.orange, display: 'flex', alignItems: 'center', justifyContent: 'center', fontFamily: `"${MONO}"`, fontWeight: 600, fontSize: 26, letterSpacing: '0.02em', color: C.bg, whiteSpace: 'pre'}}>
            {chipText}
          </div>
          <div style={{marginLeft: 18, fontFamily: `"${SANS}"`, fontWeight: 500, fontSize: 30, color: C.grey, whiteSpace: 'pre'}}>{s.chip.line}</div>
        </div>
      )}
      <div style={{position: 'absolute', right: 1080 - X1, top: CHIP_Y - 15, height: 30, display: 'flex', alignItems: 'center', gap: 12}}>
        <div style={{width: 10, height: 10, borderRadius: 5, background: afterEvent ? C.orange : C.grey}} />
        <div style={{fontFamily: `"${MONO}"`, fontWeight: 500, fontSize: 24, letterSpacing: '0.06em', color: C.white, whiteSpace: 'pre', fontVariantNumeric: 'tabular-nums'}}>{date}</div>
      </div>
      {/* the chart */}
      <svg width={1080} height={1920} style={{position: 'absolute', left: 0, top: 0}}>
        <defs>
          <linearGradient id="under" x1="0" y1={PY0} x2="0" y2={PY1} gradientUnits="userSpaceOnUse">
            <stop offset="0" stopColor="#FFFFFF" stopOpacity={0.1} />
            <stop offset="1" stopColor="#FFFFFF" stopOpacity={0} />
          </linearGradient>
          <pattern id="hatch" width={10} height={10} patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
            <line x1={0} y1={0} x2={0} y2={10} stroke="#FFFFFF" strokeOpacity={0.07} strokeWidth={2} />
          </pattern>
        </defs>
        {L.axis.ticks.map((t) => (
          <line key={t} x1={PX0} x2={PX1} y1={L.y(t)} y2={L.y(t)} stroke="#FFFFFF" strokeOpacity={0.07} strokeWidth={1.5} />
        ))}
        {s.ticks.map((t) => (
          <line key={t.at} x1={L.x(t.at)} x2={L.x(t.at)} y1={PY0} y2={PY1} stroke="#FFFFFF" strokeOpacity={0.05} strokeWidth={1.5} />
        ))}
        <line x1={PX0} x2={PX1} y1={PY1} y2={PY1} stroke="#FFFFFF" strokeOpacity={0.22} strokeWidth={1.5} />
        {(s.pending ?? 0) > 0 && <rect x={L.x(last)} y={PY0} width={PX1 - L.x(last)} height={PY1 - PY0} fill="url(#hatch)" />}
        {fill && <path d={fill} fill="url(#under)" />}
        {cursorOn && <line x1={tipPt[0]} x2={tipPt[0]} y1={PY0} y2={PY1} stroke="#FFFFFF" strokeOpacity={0.18} strokeWidth={1.5} strokeDasharray="4 6" />}
        {whitePts.length > 1 && <path d={path(whitePts)} fill="none" stroke={C.line} strokeWidth={3} strokeLinejoin="round" strokeLinecap="round" />}
        {orangePts.length > 1 && <path d={path(orangePts)} fill="none" stroke={C.orange} strokeWidth={5} strokeLinejoin="round" strokeLinecap="round" />}
        {/* the event marker and its leader */}
        {frame >= event && (
          <>
            <line x1={co.ex} x2={co.ex} y1={co.ey + (below ? 14 : -14)} y2={mix(co.ey + (below ? 14 : -14), leaderTop, leader)} stroke={C.grey} strokeWidth={1.5} />
            {leader >= 1 && <line x1={co.ex} x2={co.ex + (co.side === 'left' ? -10 : 10)} y1={leaderTop} y2={leaderTop} stroke={C.grey} strokeWidth={1.5} />}
            <circle cx={co.ex} cy={co.ey} r={11 * ringPop} fill={C.bg} stroke={C.white} strokeWidth={3} />
          </>
        )}
        {/* the end ping */}
        {frame >= land + 2 && ping < 1 && (
          <circle cx={L.x(last)} cy={endY} r={mix(9, 38, easeOutCubic(ping))} fill="none" stroke={C.orange} strokeWidth={mix(3, 0, easeInCubic(ping))} />
        )}
        {/* the tip's dot */}
        <circle cx={tipPt[0]} cy={tipPt[1]} r={7.5 * (1 + 0.7 * swell)} fill={afterEvent ? C.orange : C.white} stroke={C.bg} strokeWidth={3} />
      </svg>
      {/* the callout */}
      {frame >= event &&
        co.lines.map(({text, t, color, top}, k) => {
          const on = lines[k];
          if (on <= 0) return null;
          return (
            <div
              key={k}
              style={{
                position: 'absolute', top: co.top + top, whiteSpace: 'pre',
                ...(co.side === 'left' ? {right: 1080 - (co.ex - 18), textAlign: 'right'} : {left: co.ex + 18}),
                fontFamily: `"${t.family}"`, fontWeight: t.weight, fontSize: t.size, lineHeight: `${t.size * 1.22}px`,
                letterSpacing: `${t.tracking ?? 0}em`, color, transform: `translateY(${(1 - on) * 18}px)`,
              }}
            >
              {text}
            </div>
          );
        })}
      {/* the axes' labels (the value tag slides out over its own column) */}
      {L.axis.ticks.map((t) => (
        <Mono key={t} t={T.axis} color={C.grey} style={{right: 1080 - X1, top: L.y(t) - 12, textAlign: 'right'}}>
          {format(t, s.number) + (s.number.unit ?? '')}
        </Mono>
      ))}
      {s.ticks.map((t) => (
        <Mono key={t.at} t={T.axis} color={C.grey} style={{left: tickBox(L.x(t.at), measureText(t.text, T.axis))[0], top: TICK_Y - 12}}>
          {t.text}
        </Mono>
      ))}
      {frame >= land + 4 && (
        <div style={{position: 'absolute', left: PX1 + 8, top: endY - 17, width: tagW, height: 34, overflow: 'hidden'}}>
          <div style={{width: tagW, height: 34, borderRadius: 4, background: C.orange, color: C.bg, fontFamily: `"${MONO}"`, fontWeight: 600, fontSize: 22, lineHeight: '34px', textAlign: 'center', transform: `translateX(${(1 - tag) * -tagW}px)`, whiteSpace: 'pre'}}>
            {tagText}
          </div>
        </div>
      )}
      <Mono t={T.source} color={C.dim} style={{left: X0, top: SOURCE_Y - 10}}>{s.source.toUpperCase()}</Mono>
      {s.range && <Mono t={T.source} color={C.dim} style={{right: 1080 - X1, top: SOURCE_Y - 10, textAlign: 'right'}}>{s.range.toUpperCase()}</Mono>}
      <Captions layouts={plan.captions} ink="light" accent={C.orange} />
    </AbsoluteFill>
  );
};

export const STAT_DEFAULT: ShotProps = {
  id: 'stat-default',
  frames: 150,
  beats: {event: 60, land: 120},
  captions: [],
  last: false,
  slots: {
    name: 'Example',
    fine: 'VALUE · USD',
    label: 'An example series',
    values: [1, 1.2, 1.3, 1.5, 1.6, 3, 4.5, 5.5, 6],
    dates: ['Y1', 'Y2', 'Y3', 'Y4', 'Y5', 'Y6', 'Y7', 'Y8', 'Y9'],
    ticks: [{at: 0, text: 'Y1'}, {at: 4, text: 'Y5'}, {at: 8, text: 'Y9'}],
    number: {prefix: '$', unit: 'B', decimals: 1},
    event: {at: 4, date: 'Y5', title: 'Something happens', line: 'and everything changes'},
    chip: {text: '400%', line: 'since then'},
    source: 'Source: example',
  } as unknown as Record<string, unknown>,
};
