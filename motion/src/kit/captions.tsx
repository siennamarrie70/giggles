import React from 'react';
import {AbsoluteFill, useCurrentFrame} from 'remotion';
import {CAPTION_FAMILY} from './fonts';
import {fitLines, measureText} from './measure';
import {SAFE} from './safe';
import type {CaptionGroup, CaptionLayout, TextBox} from './shot';

// One caption style for every look: 2-4 words at a time, the word being said in the look's accent colour. They cut on
// and off with the words (nothing fades) and sit in the look's caption place, inside the safe box. Ink is white on the
// dark looks and near-black on the light ones.
export const CAPTION_FONT = {family: CAPTION_FAMILY, weight: 800, size: 64, tracking: -0.01};
const MIN_SIZE = 50;
const MAX_WIDTH = 820;
const LINE_HEIGHT = 1.12;

export type Ink = 'light' | 'dark';

export const planCaptions = (
  groups: CaptionGroup[],
  centerY: number,
): {layouts: CaptionLayout[]; boxes: TextBox[]; problems: string[]} => {
  const layouts: CaptionLayout[] = [];
  const boxes: TextBox[] = [];
  const problems: string[] = [];
  groups.forEach((g, k) => {
    const words = g.words.map((w) => w.text);
    const fit = fitLines(words, CAPTION_FONT, MAX_WIDTH, 2, MIN_SIZE);
    if (!fit.fits) problems.push(`caption ${k + 1} ("${words.join(' ')}") doesn't fit in two lines`);
    const lh = fit.size * LINE_HEIGHT;
    const top = centerY - (fit.lines.length * lh) / 2;
    const lines = fit.lines.map((idx, n) => ({
      words: idx.map((i) => g.words[i]),
      y: Math.round(top + n * lh + lh / 2),
      width: Math.round(fit.widths[n]),
    }));
    layouts.push({from: g.from, to: g.to, size: fit.size, lines});
    lines.forEach((l, n) => {
      const x0 = 540 - l.width / 2;
      boxes.push({
        id: `caption-${k + 1}-${n + 1}`,
        text: l.words.map((w) => w.text).join(' '),
        box: [Math.round(x0), Math.round(l.y - lh / 2), Math.round(x0 + l.width), Math.round(l.y + lh / 2)],
        from: g.from,
        to: g.to,
        size: fit.size,
      });
    });
  });
  if (boxes.some((b) => b.box[1] < SAFE.y0 || b.box[3] > SAFE.y1)) problems.push('a caption sits outside the safe box');
  return {layouts, boxes, problems};
};

export const Captions: React.FC<{layouts: CaptionLayout[]; ink: Ink; accent: string}> = ({layouts, ink, accent}) => {
  const frame = useCurrentFrame();
  const group = layouts.find((g) => frame >= g.from && frame <= g.to);
  if (!group) return null;
  const said = group.lines.flatMap((l) => l.words).filter((w) => w.frame <= frame);
  const current = said.length ? said[said.length - 1] : null;
  const color = ink === 'light' ? '#FFFFFF' : '#101318';
  // a soft halo in the background's own tone keeps the words clean over whatever the scene puts behind them
  const halo = ink === 'light' ? 'rgba(0,0,0,0.6)' : 'rgba(245,246,248,0.95)';
  const shadow = ink === 'light'
    ? `0 2px 14px rgba(0,0,0,0.55), 0 0 2px rgba(0,0,0,0.6), 0 0 22px ${halo}`
    : `0 0 4px ${halo}, 0 0 10px ${halo}, 0 0 20px ${halo}, 0 0 30px ${halo}`;
  return (
    <AbsoluteFill style={{pointerEvents: 'none'}}>
      {group.lines.map((line, n) => (
        <div
          key={n}
          style={{
            position: 'absolute',
            left: 0,
            width: 1080,
            top: line.y - (group.size * LINE_HEIGHT) / 2,
            height: group.size * LINE_HEIGHT,
            lineHeight: `${group.size * LINE_HEIGHT}px`,
            textAlign: 'center',
            fontFamily: `"${CAPTION_FONT.family}"`,
            fontWeight: CAPTION_FONT.weight,
            fontSize: group.size,
            letterSpacing: `${CAPTION_FONT.tracking}em`,
            whiteSpace: 'pre',
            color,
            textShadow: shadow,
          }}
        >
          {line.words.map((w, i) => (
            <span key={i} style={{color: w === current ? accent : color}}>
              {(i ? ' ' : '') + w.text}
            </span>
          ))}
        </div>
      ))}
    </AbsoluteFill>
  );
};

/** For a look's plan: the width of a caption's words (used by tests). */
export const captionWidth = (text: string, size = CAPTION_FONT.size): number =>
  measureText(text, {...CAPTION_FONT, size});
