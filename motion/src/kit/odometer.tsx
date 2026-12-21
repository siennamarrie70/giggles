import React from 'react';
import {clamp, easeOutCubic} from './ease';
import {fontCss, measureText, TypeSpec} from './measure';
import {springAt} from './spring';

// A number that rolls like an odometer: at each step the digits that change roll up (the new one comes in from
// below), and a digit the number didn't have before ("1," when it reaches a million) springs in. Digits sit in
// equal cells (fixed-width figures), so nothing jitters. Used by Money Stack; any look with a counter can use it.

export type OdoStep = {at: number; body: string}; // from frame `at`, the number reads `body` (digits and separators)

const ROLL = 4; // frames a digit takes to roll over

const isDigit = (ch: string | null) => ch !== null && ch >= '0' && ch <= '9';

/** Each character's cell width: every digit gets the zero's width (as fixed-width figures do), the rest their own. */
export const cellWidths = (font: TypeSpec) => {
  const digit = measureText('0', font);
  return (ch: string) => (isDigit(ch) ? digit : measureText(ch, font));
};

/** Where the digits sit inside a line box `lh` tall: the band a rolling digit is seen through (px from its top). */
const digitBand = (font: TypeSpec, lh: number): [number, number] => {
  const c = new OffscreenCanvas(8, 8).getContext('2d');
  if (!c) return [0, lh];
  c.font = fontCss(font);
  const m = c.measureText('0');
  const baseline = (lh - (m.fontBoundingBoxAscent + m.fontBoundingBoxDescent)) / 2 + m.fontBoundingBoxAscent;
  const pad = font.size * 0.05;
  return [baseline - m.actualBoundingBoxAscent - pad, baseline + m.actualBoundingBoxDescent + pad];
};

/** The whole number's width (px) as drawn. */
export const odometerWidth = (text: string, font: TypeSpec): number => {
  const w = cellWidths(font);
  return text.split('').reduce((sum, ch) => sum + w(ch), 0);
};

/** Formats a whole number with thousands commas, the same everywhere (no locale). */
export const grouped = (v: number): string => String(Math.round(v)).replace(/\B(?=(\d{3})+(?!\d))/g, ',');

export const Odometer: React.FC<{
  frame: number;
  steps: OdoStep[]; // in order
  prefix?: string;
  suffix?: string;
  font: TypeSpec;
  color: string;
  roll?: number; // frames a digit takes to roll over (a fast counter rolls in 2)
}> = ({frame, steps, prefix = '', suffix = '', font, color, roll = ROLL}) => {
  const w = cellWidths(font);
  let k = 0;
  while (k + 1 < steps.length && steps[k + 1].at <= frame) k++;
  const cur = steps[k].body;
  const prev = k > 0 ? steps[k - 1].body : cur;
  const at = steps[k].at;
  const p = k > 0 ? easeOutCubic(clamp((frame - at) / roll)) : 1;
  const n = Math.max(cur.length, prev.length);
  const a = prev.padStart(n, '\0');
  const b = cur.padStart(n, '\0');
  const lh = font.size * 1.25;
  const [b0, b1] = digitBand(font, lh);
  const travel = b1 - b0; // a digit rolls exactly out of the band as the next rolls in
  const glyph: React.CSSProperties = {position: 'absolute', left: 0, right: 0, top: 0, height: lh, lineHeight: `${lh}px`, textAlign: 'center'};
  const cells: React.ReactNode[] = [];
  const fixed = (text: string, key: string) =>
    text.split('').map((ch, i) => (
      <span key={`${key}${i}`} style={{display: 'inline-block', width: w(ch), textAlign: 'center'}}>
        {ch}
      </span>
    ));
  for (let i = 0; i < n; i++) {
    const was = a[i] === '\0' ? null : a[i];
    const now = b[i] === '\0' ? null : b[i];
    if (now === null) continue;
    if (was === now || k === 0) {
      cells.push(<span key={i} style={{display: 'inline-block', width: w(now), textAlign: 'center'}}>{now}</span>);
    } else if (was === null) {
      const s = Math.max(0, springAt(frame, at, 30, 'snap'));
      cells.push(
        <span key={i} style={{display: 'inline-block', width: w(now) * s, textAlign: 'center', transform: `scale(${s})`, transformOrigin: '50% 60%'}}>
          {now}
        </span>,
      );
    } else {
      cells.push(
        <span key={i} style={{display: 'inline-block', position: 'relative', width: w(now), height: lh, verticalAlign: 'top', clipPath: `inset(${b0}px 0 ${lh - b1}px 0)`}}>
          <span style={{...glyph, transform: `translateY(${-p * travel}px)`}}>{was}</span>
          <span style={{...glyph, transform: `translateY(${(1 - p) * travel}px)`}}>{now}</span>
        </span>,
      );
    }
  }
  return (
    <div
      style={{
        display: 'flex', justifyContent: 'center', alignItems: 'flex-start', whiteSpace: 'pre', height: lh, lineHeight: `${lh}px`,
        fontFamily: `"${font.family}"`, fontWeight: font.weight, fontSize: font.size, color, letterSpacing: 0,
      }}
    >
      {fixed(prefix, 'p')}
      {cells}
      {fixed(suffix, 's')}
    </div>
  );
};
