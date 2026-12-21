// Text measured with the real typeface (loaded first: loadFamilies), so the plan knows exactly where every word sits
// before a frame is drawn, and the Reviewer can check it against the safe box.

export type TypeSpec = {
  family: string;
  weight: number;
  size: number; // px
  tracking?: number; // em (letter spacing)
  stretch?: string;
};

let ctx: OffscreenCanvasRenderingContext2D | null = null;

const context = (): OffscreenCanvasRenderingContext2D => {
  if (!ctx) {
    const c = new OffscreenCanvas(16, 16).getContext('2d');
    if (!c) throw new Error('No 2D canvas to measure text with');
    ctx = c;
  }
  return ctx;
};

export const fontCss = (t: TypeSpec): string =>
  `${t.stretch ? `${t.stretch} ` : ''}${t.weight} ${t.size}px "${t.family}"`;

/** The width of `text` in px. */
export const measureText = (text: string, t: TypeSpec): number => {
  const c = context();
  c.font = fontCss(t);
  c.letterSpacing = `${(t.tracking ?? 0) * t.size}px`;
  return c.measureText(text).width;
};

/** The most even way to break words (their widths) into exactly `k` lines: the one whose widest line is narrowest. */
const evenBreaks = (ws: number[], space: number, k: number): {lines: number[][]; widths: number[]} | null => {
  if (k > ws.length) return null;
  const widthOf = (a: number, b: number) => ws.slice(a, b).reduce((sum, w) => sum + w, 0) + space * (b - a - 1);
  let best: {lines: number[][]; widths: number[]; widest: number} | null = null;
  const walk = (from: number, left: number, lines: number[][], widths: number[]) => {
    if (left === 1) {
      const w = widthOf(from, ws.length);
      const widest = Math.max(w, ...widths);
      if (!best || widest < best.widest) {
        best = {lines: [...lines, range(from, ws.length)], widths: [...widths, w], widest};
      }
      return;
    }
    for (let end = from + 1; end <= ws.length - left + 1; end++) {
      walk(end, left - 1, [...lines, range(from, end)], [...widths, widthOf(from, end)]);
    }
  };
  walk(0, k, [], []);
  return best;
};

const range = (a: number, b: number): number[] => Array.from({length: b - a}, (_, i) => a + i);

/** How far a line may shrink to stay one line before it's broken into more (a share of its size). */
export const ONE_LINE_SHRINK = 0.85;

/**
 * Words set as few lines as they'll go in, no wider than `maxWidth`: first one line, its size going down to
 * ONE_LINE_SHRINK of `t.size`; then 2 .. `maxLines` evenly broken lines, from `t.size` down to `minSize`. Returns the
 * lines (word indices), the size used and each line's width; `fits` false when nothing fits (one line at minSize).
 */
export const fitLines = (
  words: string[],
  t: TypeSpec,
  maxWidth: number,
  maxLines: number,
  minSize: number,
): {lines: number[][]; size: number; widths: number[]; fits: boolean} => {
  const tries: [number, number][] = []; // [lines, size]
  const oneLineFloor = maxLines === 1 ? minSize : Math.max(minSize, Math.round(t.size * ONE_LINE_SHRINK));
  for (let size = t.size; size >= oneLineFloor; size -= 2) tries.push([1, size]);
  for (let k = 2; k <= maxLines; k++) for (let size = t.size; size >= minSize; size -= 2) tries.push([k, size]);
  for (const [k, size] of tries) {
    const spec = {...t, size};
    const space = measureText(' ', spec);
    const ws = words.map((w) => measureText(w, spec));
    const set = evenBreaks(ws, space, k);
    if (set && Math.max(...set.widths) <= maxWidth) return {lines: set.lines, size, widths: set.widths, fits: true};
  }
  const spec = {...t, size: minSize};
  return {lines: [range(0, words.length)], size: minSize, widths: [measureText(words.join(' '), spec)], fits: false};
};
