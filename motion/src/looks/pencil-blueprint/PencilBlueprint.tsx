// Look 18, Pencil to Blueprint: a graphite sketch on graph paper that ink floods into a white-on-blue technical
// drawing. The sketch goes down in a real order (ground and light axes, confident doubled outlines whose ends
// overshoot, then hatching), the pencil already moving on frame one. On its word the ink floods out from inside the
// drawing with an irregular wet edge and a darker tide line; where it passes, each line turns white and springs
// straight, axes become dash-dot centre lines and the guide circle bends into the angle. Then the dimensions draw in,
// their numbers tick up, and the label rises over its rule. One drawing throughout: no cut, no fade, no glow.
//
// Slots: object (objects.ts) or drawing (a recipe of its own), dims [{at, value, unit, decimals}], label (3-5 words).
// Beats: `ink` (the flood, on its word), `dims` (the dimensions; default 26 frames on), `label` (default 12 after).
import React, {useLayoutEffect, useMemo, useRef} from 'react';
import {AbsoluteFill, CalculateMetadataFunction, useCurrentFrame} from 'remotion';
import {Captions, planCaptions} from '../../kit/captions';
import {clamp, easeInOutSine, easeOutCubic, easeOutQuart, mix} from '../../kit/ease';
import {loadFamilies, useFonts} from '../../kit/fonts';
import {boxAt, textProblems} from '../../kit/layout';
import {fitLines, measureText, TypeSpec} from '../../kit/measure';
import {seeded, seedOf} from '../../kit/random';
import {FPS, H, SAFE, W} from '../../kit/safe';
import {Plan, ShotProps, TextBox} from '../../kit/shot';
import {springAt} from '../../kit/spring';
import {Dim, Drawing, OBJECTS, Pt, Stroke} from './objects';

const C = {paper: '#ECECE6', grid: '#7FA3C4', graphite: '#25262B', blue: '#1C4C8F', tide: '#143C76', ink: '#EEF4FB'};
const PALETTE = Object.values(C);
const NUMBER: TypeSpec = {family: 'Barlow Semi Condensed', weight: 500, size: 46};
const LABEL: TypeSpec = {family: 'Barlow Semi Condensed', weight: 600, size: 84, tracking: 0.07};
const STILL = 15;
const HOLD_LAST = 45; // this look's own final hold: 1.5 s
const CAPTION_Y = 1375;
const STAGE_BOX = {x0: 120, x1: 800, top: 520, ground: 1170}; // where the object goes; dimensions run right and below
const ALONE_TOP = 330; // how high it may reach with no label

type DimSlot = {at: string; value: number; unit?: string; decimals?: number};
type Slots = {object?: string; drawing?: Drawing; dims?: DimSlot[]; label?: string};
const slotsOf = (p: ShotProps): Slots => p.slots as Slots;

// --- the drawing on the frame ----------------------------------------------------------------------------------------

type Path = {kind: Stroke['kind']; pts: Pt[]; len: number; start: number; end: number; seed: number};

const catmull = (p: Pt[], closed: boolean): Pt[] => {
  const n = p.length;
  const at = (i: number) => (closed ? p[(i + n) % n] : p[clamp(i, 0, n - 1)]);
  const out: Pt[] = [];
  for (let i = 0; i < (closed ? n : n - 1); i++) {
    const [a, b, c, d] = [at(i - 1), at(i), at(i + 1), at(i + 2)];
    for (let k = 0; k < 12; k++) {
      const t = k / 12;
      const f = (u: number, v: number, w: number, z: number) =>
        0.5 * (2 * v + (w - u) * t + (2 * u - 5 * v + 4 * w - z) * t * t + (3 * v - u - 3 * w + z) * t ** 3);
      out.push([f(a[0], b[0], c[0], d[0]), f(a[1], b[1], c[1], d[1])]);
    }
  }
  out.push(closed ? p[0] : p[n - 1]);
  return out;
};

const gapOf = (a: Pt, b: Pt) => Math.hypot(b[0] - a[0], b[1] - a[1]);
const lengthOf = (p: Pt[]) => p.slice(1).reduce((s, q, i) => s + gapOf(p[i], q), 0);

/** Points every `step` px along a line. */
const resample = (p: Pt[], step: number): Pt[] => {
  const len = lengthOf(p);
  const n = Math.max(2, Math.round(len / step));
  const out: Pt[] = [];
  let i = 0;
  let gone = 0;
  for (let k = 0; k <= n; k++) {
    const want = (k / n) * len;
    while (i < p.length - 2 && gone + gapOf(p[i], p[i + 1]) < want) {
      gone += gapOf(p[i], p[i + 1]);
      i++;
    }
    const t = clamp((want - gone) / (gapOf(p[i], p[i + 1]) || 1));
    out.push([mix(p[i][0], p[i + 1][0], t), mix(p[i][1], p[i + 1][1], t)]);
  }
  return out;
};

const boundsOf = (d: Drawing) => {
  const pts = d.strokes.filter((s) => s.kind === 'outline' || s.kind === 'hatch').flatMap((s) => s.pts);
  const xs = pts.map((p) => p[0]);
  return {x0: Math.min(...xs), x1: Math.max(...xs), y1: Math.max(...pts.map((p) => p[1]))};
};

const drawingOf = (s: Slots): Drawing => s.drawing ?? (OBJECTS[s.object ?? 'ship'] ?? OBJECTS.ship)();

/** The object's scale and place: as large as fits the stage, standing on the ground line. */
const placeOf = (d: Drawing, hasLabel: boolean) => {
  const b = boundsOf(d);
  const top = hasLabel ? STAGE_BOX.top : ALONE_TOP;
  const scale = Math.min((STAGE_BOX.x1 - STAGE_BOX.x0) / (b.x1 - b.x0), (STAGE_BOX.ground - top) / b.y1);
  const width = (b.x1 - b.x0) * scale;
  const left = STAGE_BOX.x0 + Math.max(0, (STAGE_BOX.x1 - STAGE_BOX.x0 - width) / 2);
  const to = ([x, y]: Pt): Pt => [left + (x - b.x0) * scale, STAGE_BOX.ground - y * scale];
  return {scale, to, left, right: left + width};
};
type Place = ReturnType<typeof placeOf>;

/** Every stroke as a path on the frame with the frames it's drawn in: in order, eased, the last done at `doneAt`. */
const pathsOf = (d: Drawing, to: (p: Pt) => Pt, doneAt: number): Path[] => {
  const raw: {kind: Stroke['kind']; pts: Pt[]}[] = [];
  const rank = {ground: 0, axis: 1, guide: 2, outline: 3, hatch: 4};
  d.strokes.map((s, i) => ({s, i})).sort((a, b) => rank[a.s.kind] - rank[b.s.kind] || a.i - b.i).forEach(({s}) => {
    const pts = s.pts.map(to);
    if (s.smooth) raw.push({kind: s.kind, pts: catmull(pts, !!s.closed)});
    else {
      const all = s.closed ? [...pts, pts[0]] : pts;
      for (let k = 1; k < all.length; k++) raw.push({kind: s.kind, pts: [all[k - 1], all[k]]});
    }
  });
  const weights = raw.map((r) => lengthOf(r.pts) ** 0.62 * (r.kind === 'hatch' ? 0.6 : r.kind === 'ground' ? 1.8 : 1));
  const total = weights.reduce((a, b) => a + b, 0);
  const span = doneAt + 3; // the pencil is already moving on frame one
  let gone = 0;
  return raw.map((r, i) => {
    const dur = (weights[i] / total) * span;
    const start = -3 + gone;
    gone += dur;
    return {...r, len: lengthOf(r.pts), start, end: Math.min(doneAt, start + Math.max(dur * 1.5, 2.2)), seed: 1000 + i * 97};
  });
};

/** Smooth noise along a line (-1..1), its own for every seed. */
const bow = (seed: number) => {
  const rnd = seeded(seed);
  const waves = [0, 1, 2].map((k) => ({f: (0.004 + rnd() * 0.006) * (1 + 1.7 * k), p: rnd() * 6.28, a: 1 / (1 + 1.3 * k)}));
  return (s: number) => waves.reduce((v, w) => v + w.a * Math.sin(s * w.f * 6.28 + w.p), 0) / 1.8;
};

// --- the ink ---------------------------------------------------------------------------------------------------------

const FLOOD = 30; // frames from inside the drawing to past the corners
const REACH = 2300;
const floodR = (f: number) => 26 + REACH * (0.62 * easeOutCubic(clamp(f / FLOOD)) + 0.38 * clamp(f / FLOOD));
const edgeShape = (seed: number) => {
  const rnd = seeded(seed);
  const w = [2, 3, 5, 8, 13, 19, 31, 43, 59, 83].map((k) => ({k, p: rnd() * 6.28, a: ((0.05 + 0.07 * rnd()) / k ** 0.62)}));
  return (a: number) => 1 + w.reduce((s, {k, p, a: amp}) => s + amp * Math.sin(a * k + p), 0);
};
/** The ink's edge `since` frames after it starts, closed. */
const wetEdge = (since: number, heart: Pt, shape: (a: number) => number): Pt[] =>
  Array.from({length: 320}, (_, i) => {
    const a = (i / 320) * Math.PI * 2;
    const r = floodR(since) * shape(a) * (1 + 0.004 * Math.sin(a * 71 + since * 0.35) + 0.004 * Math.sin(a * 97 - since * 0.5));
    return [heart[0] + r * Math.cos(a), heart[1] + r * Math.sin(a)];
  });
const pathOf = (pts: Pt[]) => `M${pts.map(([x, y]) => `${x.toFixed(1)} ${y.toFixed(1)}`).join('L')}Z`;
/** How many frames after the ink starts its edge reaches a point. */
const reachedAt = (p: Pt, heart: Pt, shape: (a: number) => number): number => {
  const want = gapOf(heart, p) / shape(Math.atan2(p[1] - heart[1], p[0] - heart[0]));
  let lo = 0;
  let hi = FLOOD;
  for (let i = 0; i < 14; i++) {
    const mid = (lo + hi) / 2;
    if (floodR(mid) < want) lo = mid;
    else hi = mid;
  }
  return hi;
};

// --- dimensions and label ----------------------------------------------------------------------------------------------

const DIM_Y = STAGE_BOX.ground + 84;
const COUNT = 22; // frames a number ticks up over
const dimText = (d: DimSlot, t = 1) => {
  const [whole, frac] = (d.value * t).toFixed(d.decimals ?? (Number.isInteger(d.value) ? 0 : 1)).split('.');
  return `${whole.replace(/\B(?=(\d{3})+(?!\d))/g, ',')}${frac ? `.${frac}` : ''}${d.unit ?? ''}`;
};
type PlacedDim = {slot: DimSlot; dim: Dim; at: number; text: Pt; width: number; below?: boolean}; // below: too narrow for its number

const placeDims = (s: Slots, d: Drawing, place: Place, at: number): {dims: PlacedDim[]; problems: string[]} => {
  const problems: string[] = [];
  if ((s.dims ?? []).length > 3) problems.push('more than three dimensions crowd the drawing');
  const dims = (s.dims ?? []).slice(0, 3).flatMap((slot, i): PlacedDim[] => {
    const dim = d.dims[slot.at];
    if (!dim) {
      problems.push(`there's no "${slot.at}" to measure on it (it has ${Object.keys(d.dims).join(', ')})`);
      return [];
    }
    const width = measureText(dimText(slot), NUMBER);
    const t0 = at + i * 5;
    if (dim.type === 'v') {
      const x = Math.min(SAFE.x1 - width / 2 - 2, place.right + 96);
      return [{slot, dim, at: t0, text: [x, (place.to([0, dim.from])[1] + place.to([0, dim.to])[1]) / 2], width}];
    }
    if (dim.type === 'h') {
      const [a, b] = [place.to([dim.from, 0])[0], place.to([dim.to, 0])[0]];
      const below = b - a < width + 110;
      return [{slot, dim, at: t0, text: [(a + b) / 2, DIM_Y + (below ? 40 : 0)], width, below}];
    }
    const a = (((dim.a0 + dim.a1) / 2) * Math.PI) / 180;
    const [cx, cy] = place.to(dim.at);
    const r = dim.r * place.scale + 18 + (Math.abs(Math.cos(a)) * width + Math.abs(Math.sin(a)) * NUMBER.size) / 2;
    return [{slot, dim, at: t0, text: [cx + r * Math.cos(a), cy - r * Math.sin(a)], width}];
  });
  return {dims, problems};
};

const LABEL_TOP = 258;
const leftOf = (place: Place) => Math.min(Math.max(SAFE.x0, place.left), 150);
const labelOf = (s: Slots, left: number) => {
  const words = (s.label ?? '').toUpperCase().split(/\s+/).filter(Boolean);
  if (!words.length) return null;
  const fit = fitLines(words, LABEL, SAFE.x1 - left, 2, 56);
  const lh = fit.size * 1.06;
  return {
    fits: fit.fits, size: fit.size, lh, ruleY: LABEL_TOP + fit.lines.length * lh + 14, width: Math.max(...fit.widths),
    lines: fit.lines.map((idx, n) => ({text: idx.map((i) => words[i]).join(' '), y: LABEL_TOP + n * lh + lh / 2, width: fit.widths[n]})),
  };
};

const timesOf = (props: ShotProps) => {
  const s = slotsOf(props);
  const problems: string[] = [];
  const restAt = props.frames - (props.last ? HOLD_LAST : STILL);
  const ink = typeof props.beats.ink === 'number' ? props.beats.ink : 51;
  if (typeof props.beats.ink !== 'number') problems.push('beat "ink" (the flood) is missing');
  const dims = typeof props.beats.dims === 'number' ? props.beats.dims : ink + 26;
  const label = typeof props.beats.label === 'number' ? props.beats.label : dims + 12;
  const count = s.dims?.length ?? 0;
  if (ink < 24) problems.push('the sketch has too little time before the ink (24 frames at least)');
  if (count && dims < ink + 16) problems.push('the dimensions come before the ink has passed');
  if (count && dims + 5 * (count - 1) + COUNT > restAt) problems.push(`the numbers are still ticking at the hold (frame ${restAt})`);
  if (s.label && label + 20 > restAt) problems.push(`the label is still rising at the hold (frame ${restAt})`);
  if (ink + FLOOD > restAt) problems.push(`the ink is still spreading at the hold (frame ${restAt})`);
  return {restAt, ink, dims, label, sketched: Math.max(8, ink - 9), problems};
};

export const planPencil = async (props: ShotProps): Promise<Plan> => {
  await loadFamilies(['Barlow Semi Condensed']);
  const s = slotsOf(props);
  const t = timesOf(props);
  const problems = [...t.problems];
  if (!s.drawing && !OBJECTS[s.object ?? '']) problems.push(`there's no object "${s.object}" (it can draw ${Object.keys(OBJECTS).join(', ')})`);
  const d = drawingOf(s);
  const place = placeOf(d, !!s.label);
  const placed = placeDims(s, d, place, t.dims);
  const cap = planCaptions(props.captions, CAPTION_Y);
  const texts: TextBox[] = [...cap.boxes];
  placed.dims.forEach((p) => texts.push({
    id: `dim ${p.slot.at}`, text: dimText(p.slot), box: boxAt(p.text[0], p.text[1], p.width, NUMBER.size, 'center', 1), from: p.at + 6, to: props.frames, size: NUMBER.size,
  }));
  const left = leftOf(place);
  const label = labelOf(s, left);
  if (label) {
    if (!label.fits) problems.push(`the label "${s.label}" is too long`);
    label.lines.forEach((l, n) => texts.push({
      id: `label ${n + 1}`, text: l.text, box: boxAt(left, l.y, l.width, label.size, 'left', 0.95), from: t.label + 4, to: props.frames, size: label.size,
    }));
  }
  return {
    look: 'pencil-blueprint', frames: props.frames, beats: {...props.beats, ink: t.ink, dims: t.dims, label: t.label}, restAt: t.restAt, texts,
    captions: cap.layouts, palette: PALETTE, problems: [...problems, ...placed.problems, ...cap.problems, ...textProblems(texts)],
  };
};

export const pencilMetadata: CalculateMetadataFunction<ShotProps> = async ({props}) => ({
  durationInFrames: props.frames, props: {...props, plan: await planPencil(props)},
});

// --- painting ------------------------------------------------------------------------------------------------------

type Ctx = CanvasRenderingContext2D | OffscreenCanvasRenderingContext2D;
const canvasOf = (w: number, h: number): [OffscreenCanvas, OffscreenCanvasRenderingContext2D] => {
  const c = new OffscreenCanvas(w, h);
  return [c, c.getContext('2d')!];
};

const gridOn = (g: Ctx, color: string, fine: number, strong: number, seed: number) => {
  const rnd = seeded(seed);
  g.fillStyle = color;
  for (let k = 0, x = 12; x < W; x += 33, k++) {
    g.globalAlpha = (k % 5 === 0 ? strong : fine) * (0.8 + 0.4 * rnd());
    g.fillRect(x, 0, 2, H);
  }
  for (let k = 0, y = 9; y < H; y += 33, k++) {
    g.globalAlpha = (k % 5 === 0 ? strong : fine) * (0.8 + 0.4 * rnd());
    g.fillRect(0, y, W, 2);
  }
  g.globalAlpha = 1;
};

/** Still paper grain: specks `strength` (of 255) lighter or darker, on soft blotches. */
const grain = (g: Ctx, strength: number, blotch: number, seed: number) => {
  const rnd = seeded(seed);
  const img = g.getImageData(0, 0, W, H);
  const cell = 90;
  const cols = Math.ceil(W / cell) + 2;
  const soft = Array.from({length: cols * (Math.ceil(H / cell) + 2)}, () => rnd() - 0.5);
  for (let y = 0; y < H; y++)
    for (let x = 0; x < W; x++) {
      const ix = Math.floor(x / cell);
      const iy = Math.floor(y / cell);
      const fx = x / cell - ix;
      const fy = y / cell - iy;
      const sx = fx * fx * (3 - 2 * fx);
      const sy = fy * fy * (3 - 2 * fy);
      const k = iy * cols + ix;
      const v = (rnd() - 0.5) * 2 * strength + blotch * mix(mix(soft[k], soft[k + 1], sx), mix(soft[k + cols], soft[k + cols + 1], sx), sy);
      const i = (y * W + x) * 4;
      for (let c = 0; c < 3; c++) img.data[i + c] += v;
    }
  g.putImageData(img, 0, 0);
};

type Sheets = {paper: OffscreenCanvas; blue: OffscreenCanvas; tooth: OffscreenCanvas};
let sheets: Sheets | null = null;
const sheetsOf = (): Sheets => {
  if (sheets) return sheets;
  const [paper, p] = canvasOf(W, H);
  p.fillStyle = C.paper;
  p.fillRect(0, 0, W, H);
  gridOn(p, C.grid, 0.16, 0.34, 5);
  grain(p, 5, 5, 6);
  const [blue, b] = canvasOf(W, H);
  b.fillStyle = C.blue;
  b.fillRect(0, 0, W, H);
  gridOn(b, C.ink, 0.045, 0.09, 5);
  grain(b, 3, 7, 7);
  const [tooth, t] = canvasOf(W, H); // where the paper's tooth keeps the graphite off
  const rnd = seeded(8);
  const img = t.createImageData(W, H);
  for (let i = 0; i < W * H; i++) img.data[i * 4 + 3] = rnd() < 0.34 ? 90 + rnd() * 150 : 0;
  t.putImageData(img, 0, 0);
  sheets = {paper, blue, tooth};
  return sheets;
};

const PENCIL = {ground: [4.6, 0.85], axis: [2.6, 0.42], guide: [2.4, 0.4], outline: [4.4, 0.92], hatch: [2.8, 0.55]} as const;
const INK = {ground: 5, axis: 2.4, guide: 2.4, outline: 4.6, hatch: 2.4} as const;
const WOBBLE = {ground: 3.2, axis: 3, guide: 5, outline: 3.6, hatch: 2} as const;

/** A path bent by its own hand wobble, `amp` px at full, its straight ends running on by about `over` px. */
const handDrawn = (p: Path, pass: number, amp: (i: number) => number, over: number): Pt[] => {
  let pts = p.pts;
  if (over && pts.length === 2) {
    const [a, b] = pts;
    const [ux, uy] = [(b[0] - a[0]) / (p.len || 1), (b[1] - a[1]) / (p.len || 1)];
    const rnd = seeded(p.seed + pass);
    const [o0, o1] = [over * (0.4 + rnd() * 0.8), over * (0.5 + rnd())];
    pts = [[a[0] - ux * o0, a[1] - uy * o0], [b[0] + ux * o1, b[1] + uy * o1]];
  }
  const line = resample(pts, 7);
  const w = bow(p.seed * 3 + pass * 31);
  return line.map(([x, y], i): Pt => {
    const q = line[Math.min(i + 1, line.length - 1)];
    const r = line[Math.max(i - 1, 0)];
    const l = gapOf(r, q) || 1;
    const d = w(i * 7) * amp(i) + (pass ? amp(i) * 0.5 : 0);
    return [x - ((q[1] - r[1]) / l) * d, y + ((q[0] - r[0]) / l) * d];
  });
};

const pencilStroke = (g: Ctx, p: Path, f: number) => {
  const t = easeInOutSine(clamp((f - p.start) / (p.end - p.start)));
  if (t <= 0) return;
  const [width, alpha] = PENCIL[p.kind];
  const over = p.kind === 'outline' || p.kind === 'ground' ? Math.min(20, p.len * 0.12) : p.kind === 'hatch' ? 5 : 0;
  for (let pass = 0; pass < (p.kind === 'hatch' ? 1 : 2); pass++) {
    const pts = handDrawn(p, pass, () => Math.min(WOBBLE[p.kind], p.len * 0.03), over);
    const rnd = seeded(p.seed + 7 * pass);
    const n = Math.max(1, Math.round((pts.length - 1) * t));
    for (let i = 0; i < n; i++) {
      const press = 0.72 + 0.28 * Math.sin((i / pts.length) * Math.PI) + (rnd() - 0.5) * 0.24;
      g.globalAlpha = clamp(alpha * press * (pass ? 0.5 : 1));
      g.lineWidth = width * (0.82 + 0.3 * press) * (pass ? 0.75 : 1);
      g.beginPath();
      g.moveTo(...pts[i]);
      g.lineTo(...pts[i + 1]);
      g.stroke();
    }
  }
  g.globalAlpha = 1;
};

const DASH = [26, 8, 5, 8]; // dash-dot centre lines
type Guide = {a0: number; a1: number; t: number; c: Pt};

const inkStroke = (g: Ctx, p: Path, since: number, reach: number[], guide: Guide | null) => {
  g.lineWidth = INK[p.kind];
  g.beginPath();
  if (p.kind === 'guide' && guide) { // the guide circle draws in to the angle's arc
    const mid = (guide.a0 + guide.a1) / 2;
    const half = mix(180, (guide.a1 - guide.a0) / 2, guide.t);
    g.arc(guide.c[0], guide.c[1], gapOf(guide.c, p.pts[0]), (-(mid + half) * Math.PI) / 180, (-(mid - half) * Math.PI) / 180);
    g.stroke();
    return;
  }
  const amp = Math.min(WOBBLE[p.kind], p.len * 0.03);
  const pts = handDrawn(p, 0, (i) => amp * (1 - springAt(since, reach[Math.min(i, reach.length - 1)], FPS, 'snap')), 0);
  g.setLineDash(p.kind === 'axis' ? DASH : []);
  pts.forEach((q, i) => (i ? g.lineTo(...q) : g.moveTo(...q)));
  g.stroke();
  g.setLineDash([]);
};

const arrow = (g: Ctx, [x, y]: Pt, angle: number, s: number) => {
  if (s <= 0) return;
  g.save();
  g.translate(x, y);
  g.rotate(angle);
  g.scale(s, s);
  g.beginPath();
  g.moveTo(0, 0);
  g.lineTo(-19, 6);
  g.lineTo(-19, -6);
  g.closePath();
  g.fill();
  g.restore();
};

const drawDim = (g: Ctx, p: PlacedDim, f: number, place: Place) => {
  const t = f - p.at;
  if (t < 0) return;
  const ext = easeOutQuart(clamp(t / 8));
  const run = easeOutCubic(clamp((t - 4) / 10));
  const pop = t >= 11 ? springAt(f, p.at + 11, FPS, 'snap') : 0;
  g.lineWidth = 2.6;
  const seg = (a: Pt, b: Pt) => {
    g.beginPath();
    g.moveTo(...a);
    g.lineTo(...b);
    g.stroke();
  };
  const dim = p.dim;
  if (dim.type === 'angle') {
    const c = place.to(dim.at);
    const r = dim.r * place.scale;
    for (const [deg, way] of [[dim.a0, 1], [dim.a1, -1]] as const) {
      const a = (-deg * Math.PI) / 180;
      arrow(g, [c[0] + r * Math.cos(a), c[1] + r * Math.sin(a)], a + (way * Math.PI) / 2 - way * 0.07, pop);
    }
    return;
  }
  const v = dim.type === 'v';
  const [a, b] = v ? [place.to([0, dim.from])[1], place.to([0, dim.to])[1]] : [place.to([dim.from, 0])[0], place.to([dim.to, 0])[0]];
  const along = v ? p.text[0] : DIM_Y;
  const root = dim.type === 'v' ? place.to([dim.x, 0])[0] + 14 : STAGE_BOX.ground + 16;
  const pt = (u: number, w: number): Pt => (v ? [w, u] : [u, w]);
  const mid = (a + b) / 2;
  const gap = v ? NUMBER.size * 0.62 : p.below ? 0 : p.width / 2 + 16;
  for (const e of [a, b]) {
    if (!(v && Math.abs(e - STAGE_BOX.ground) < 1)) seg(pt(e, root), pt(e, mix(root, along + 16, ext)));
    const from = mid + Math.sign(e - mid) * gap;
    if (run > 0) seg(pt(from, along), pt(mix(from, e, run), along));
    arrow(g, pt(e, along), v ? (e > mid ? Math.PI / 2 : -Math.PI / 2) : e > mid ? 0 : Math.PI, pop);
  }
};

const Board: React.FC<{frame: number; props: ShotProps}> = ({frame: f, props}) => {
  const ref = useRef<HTMLCanvasElement>(null);
  const t = useMemo(() => timesOf(props), [props]);
  const built = useMemo(() => {
    const s = slotsOf(props);
    const d = drawingOf(s);
    const place = placeOf(d, !!s.label);
    const paths = pathsOf(d, place.to, t.sketched);
    const heart = place.to(d.heart);
    const shape = edgeShape(seedOf(`pencil|${props.id}`));
    const reach = paths.map((p) => resample(p.pts, 7).map((q) => reachedAt(q, heart, shape)));
    return {place, paths, heart, shape, reach, dims: placeDims(s, d, place, t.dims).dims};
  }, [props, t]);
  useLayoutEffect(() => {
    const g = ref.current?.getContext('2d');
    if (!g) return;
    const {paper, blue, tooth} = sheetsOf();
    const since = f - t.ink;
    g.drawImage(paper, 0, 0);
    if (since < FLOOD) {
      const [layer, l] = canvasOf(W, H);
      l.strokeStyle = C.graphite;
      l.lineCap = 'round';
      built.paths.forEach((p) => pencilStroke(l, p, f));
      l.globalCompositeOperation = 'destination-out';
      l.drawImage(tooth, 0, 0);
      g.drawImage(layer, 0, 0);
    }
    if (since < 0) return;
    const wet = new Path2D(pathOf(wetEdge(since, built.heart, built.shape)));
    g.save();
    g.clip(wet);
    g.drawImage(blue, 0, 0);
    if (since < FLOOD + 4) {
      g.strokeStyle = C.tide; // the tide line, darker just inside the edge
      for (const [w, a] of [[64, 0.35], [40, 0.5], [18, 0.9]] as const) {
        g.globalAlpha = a;
        g.lineWidth = w;
        g.stroke(wet);
      }
      g.globalAlpha = 1;
    }
    g.strokeStyle = C.ink;
    g.fillStyle = C.ink;
    g.lineCap = 'butt';
    g.lineJoin = 'round';
    const angle = built.dims.find((x) => x.dim.type === 'angle');
    const guide: Guide | null = angle && angle.dim.type === 'angle'
      ? {a0: angle.dim.a0, a1: angle.dim.a1, c: built.place.to(angle.dim.at), t: easeInOutSine(clamp((f - angle.at) / 12))}
      : null;
    built.paths.forEach((p, i) => {
      if (p.kind === 'guide' && !guide) return; // no angle to measure: the guide stays in the sketch
      inkStroke(g, p, since, built.reach[i], guide);
    });
    built.dims.forEach((x) => drawDim(g, x, f, built.place));
    g.restore();
  });
  return <canvas ref={ref} width={W} height={H} style={{position: 'absolute', inset: 0}} />;
};

export const PencilBlueprint: React.FC<ShotProps> = (props) => {
  const ready = useFonts(['Barlow Semi Condensed']);
  const frame = useCurrentFrame();
  const t = useMemo(() => timesOf(props), [props, ready]);
  if (!ready || !props.plan) return <AbsoluteFill style={{backgroundColor: C.paper}} />;
  const s = slotsOf(props);
  const f = Math.min(frame, t.restAt);
  const d = drawingOf(s);
  const place = placeOf(d, !!s.label);
  const left = leftOf(place);
  const label = labelOf(s, left);
  const since = f - t.ink; // the captions turn white where the ink has passed them, like everything else
  const wet = since >= 0 && since < FLOOD ? pathOf(wetEdge(since, place.to(d.heart), edgeShape(seedOf(`pencil|${props.id}`)))) : '';
  return (
    <AbsoluteFill style={{backgroundColor: C.paper}}>
      <Board frame={f} props={props} />
      {placeDims(s, d, place, t.dims).dims.map((p) => f >= p.at + 6 && (
        <div
          key={p.slot.at}
          style={{
            position: 'absolute', left: p.text[0] - 200, width: 400, top: p.text[1] - 30, height: 60, lineHeight: '60px', textAlign: 'center', color: C.ink,
            fontFamily: `"${NUMBER.family}"`, fontWeight: NUMBER.weight, fontSize: NUMBER.size, fontVariantNumeric: 'tabular-nums', whiteSpace: 'pre',
          }}
        >
          {dimText(p.slot, easeOutQuart(clamp((f - p.at - 4) / (COUNT - 4))))}
        </div>
      ))}
      {label && f >= t.label && (
        <>
          <div style={{position: 'absolute', left, top: label.ruleY, height: 3, width: label.width * easeOutCubic(clamp((f - t.label) / 9)), backgroundColor: C.ink}} />
          {label.lines.map((l, n) => (
            <div key={n} style={{position: 'absolute', left, top: l.y - label.lh / 2, height: label.lh, width: SAFE.x1 - left + 20, overflow: 'hidden'}}>
              <div
                style={{
                  fontFamily: `"${LABEL.family}"`, fontWeight: LABEL.weight, fontSize: label.size, lineHeight: `${label.lh}px`, letterSpacing: `${LABEL.tracking}em`,
                  color: C.ink, whiteSpace: 'pre', transform: `translateY(${(1 - springAt(f, t.label + 4 + n * 3, FPS, 'snap')) * 115}%)`,
                }}
              >
                {l.text}
              </div>
            </div>
          ))}
        </>
      )}
      {since < FLOOD && (
        <AbsoluteFill style={wet ? {clipPath: `path(evenodd, "M0 0H${W}V${H}H0Z${wet}")`} : undefined}>
          <Captions layouts={props.plan.captions} ink="dark" accent={C.blue} />
        </AbsoluteFill>
      )}
      {since >= 0 && (
        <AbsoluteFill style={wet ? {clipPath: `path("${wet}")`} : undefined}>
          <Captions layouts={props.plan.captions} ink="light" accent="#8FC1FF" />
        </AbsoluteFill>
      )}
    </AbsoluteFill>
  );
};

export const PENCIL_DEFAULT: ShotProps = {
  id: 'pencil-default', frames: 150, beats: {ink: 51}, captions: [], last: false,
  slots: {
    object: 'ship', label: 'Built to invade',
    dims: [{at: 'height', value: 46, unit: ' m'}, {at: 'length', value: 55, unit: ' m'}, {at: 'angle', value: 35, unit: '°'}],
  },
};
