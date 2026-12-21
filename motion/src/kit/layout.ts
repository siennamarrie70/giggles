import {SAFE} from './safe';
import type {TextBox} from './shot';

// Checks every look's plan runs on its text: all of it inside the safe box (x 110-970, y 230-1430), and no two pieces
// on top of each other while both are on screen (captions follow one another, so only overlaps in time count).

const overlapsInTime = (a: TextBox, b: TextBox) => a.from <= b.to && b.from <= a.to;
const overlapsOnFrame = (a: TextBox, b: TextBox, gap: number) =>
  a.box[0] < b.box[2] - gap && b.box[0] < a.box[2] - gap && a.box[1] < b.box[3] - gap && b.box[1] < a.box[3] - gap;

export const textProblems = (texts: TextBox[], gap = 2): string[] => {
  const out: string[] = [];
  for (const t of texts) {
    const [x0, y0, x1, y1] = t.box;
    if (x0 < SAFE.x0 - 0.5 || x1 > SAFE.x1 + 0.5 || y0 < SAFE.y0 - 0.5 || y1 > SAFE.y1 + 0.5) {
      out.push(`text "${t.id}" ("${t.text}") is outside the safe box (${t.box.map(Math.round).join(', ')})`);
    }
  }
  for (let i = 0; i < texts.length; i++) {
    for (let j = i + 1; j < texts.length; j++) {
      const a = texts[i];
      const b = texts[j];
      if (overlapsInTime(a, b) && overlapsOnFrame(a, b, gap)) out.push(`text "${a.id}" overlaps "${b.id}"`);
    }
  }
  return out;
};

/** A text box from where its text starts (`x`, `align`) and the middle of its line (`y`), its width and size. */
export const boxAt = (
  x: number,
  y: number,
  width: number,
  size: number,
  align: 'left' | 'right' | 'center' = 'left',
  lineHeight = 1.2,
): TextBox['box'] => {
  const x0 = align === 'left' ? x : align === 'right' ? x - width : x - width / 2;
  const h = size * lineHeight;
  return [Math.round(x0), Math.round(y - h / 2), Math.round(x0 + width), Math.round(y + h / 2)];
};
