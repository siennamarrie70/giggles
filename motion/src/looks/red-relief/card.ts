// The card that drops onto the map: off-white paper, a thin double frame, a round engraved seal (beaded ring, laurel
// wreath, a hatched emblem), a short caption above, a date below, a red tag on its corner. Drawn here, line by line:
// objects and emblems only, never a face.
import {CanvasTexture, SRGBColorSpace} from 'three';

export const CARD = {w: 1.68, h: 2.227, px: [750, 994] as [number, number]};
export const CARD_TEXT = {family: 'IM Fell English SC', caption: 104, date: 98, max: 600}; // px on the card's picture
const PAPER = '#EDEAE3';
const INK = '#24221F';
const TAG = '#C2232E';

type Draw = (g: CanvasRenderingContext2D) => void; // fills shapes inside a circle of radius 100 round 0,0 (y down)
const shape = (g: CanvasRenderingContext2D, d: string) => g.fill(new Path2D(d), 'evenodd');
const ring = (n: number, f: (a: number, i: number) => void) => {
  for (let i = 0; i < n; i++) f((i / n) * Math.PI * 2, i);
};

export const EMBLEMS: Record<string, Draw> = {
  ship: (g) => {
    shape(g, 'M-74 22 L-58 24 L-50 34 L44 34 L58 18 L76 14 L66 44 Q58 62 40 62 L-44 62 Q-64 58 -74 22Z');
    for (const [x, top, w] of [[-44, -46, 15], [0, -70, 21], [44, -42, 14]]) {
      g.fillRect(x - 2, top - 8, 4, 108 + (-72 - top) * 0.2);
      const mid = top + (34 - top) * 0.5;
      shape(g, `M${x - w} ${top} L${x + w} ${top} Q${x + w + 9} ${(top + mid) / 2} ${x + w} ${mid - 3} L${x - w} ${mid - 3} Q${x - w + 9} ${(top + mid) / 2} ${x - w} ${top}Z`);
      shape(g, `M${x - w - 2} ${mid + 1} L${x + w + 2} ${mid + 1} Q${x + w + 12} ${(mid + 28) / 2} ${x + w + 2} 27 L${x - w - 2} 27 Q${x - w + 8} ${(mid + 28) / 2} ${x - w - 2} ${mid + 1}Z`);
      shape(g, `M${x} ${top - 20} L${x + 17} ${top - 14} L${x} ${top - 8}Z`);
    }
    shape(g, 'M60 16 L92 -8 L94 -4 L66 20Z');
    for (const y of [70, 80]) shape(g, `M-88 ${y} Q-66 ${y - 9} -44 ${y} T0 ${y} T44 ${y} T88 ${y} L88 ${y + 4} Q66 ${y - 5} 44 ${y + 4} T0 ${y + 4} T-44 ${y + 4} T-88 ${y + 4}Z`);
  },
  crown: (g) => {
    shape(g, 'M-62 46 L62 46 L66 62 L-66 62Z');
    shape(g, 'M-60 40 L-76 -24 L-40 8 L-30 -44 L0 4 L30 -44 L40 8 L76 -24 L60 40Z');
    for (const [x, y, r] of [[-76, -32, 9], [-30, -54, 10], [30, -54, 10], [76, -32, 9]]) { g.beginPath(); g.arc(x, y, r, 0, 7); g.fill(); }
    shape(g, 'M-5 -58 L5 -58 L5 -42 L17 -42 L17 -32 L5 -32 L5 -14 L-5 -14 L-5 -32 L-17 -32 L-17 -42 L-5 -42Z');
  },
  helmet: (g) => {
    shape(g, 'M-44 64 L-48 10 Q-50 -44 4 -50 Q54 -48 54 4 Q54 24 46 34 L40 66 L16 72 L20 30 Q34 28 34 16 L-2 12 Q4 26 8 30 L2 70 L-18 72Z');
    shape(g, 'M-66 34 Q-84 -78 10 -82 Q60 -82 74 -42 L60 -36 Q46 -64 8 -64 Q-62 -62 -52 30Z');
  },
  swords: (g) => {
    for (const s of [1, -1]) {
      g.save();
      g.scale(s, 1);
      g.rotate(0.72);
      shape(g, 'M-6 -88 L0 -102 L6 -88 L6 34 L-6 34Z');
      shape(g, 'M-26 34 L26 34 L26 42 L-26 42Z');
      shape(g, 'M-5 42 L5 42 L5 70 L-5 70Z');
      g.beginPath(); g.arc(0, 76, 9, 0, 7); g.fill();
      g.restore();
    }
  },
  rocket: (g) => {
    shape(g, 'M0 -92 Q32 -56 30 4 L30 40 L-30 40 L-30 4 Q-32 -56 0 -92Z M0 -36 a13 13 0 1 0 0.1 0Z');
    shape(g, 'M-34 6 L-62 44 L-62 64 L-34 46Z M34 6 L62 44 L62 64 L34 46Z');
    shape(g, 'M-18 46 L18 46 Q20 66 0 92 Q-20 66 -18 46Z');
  },
  atom: (g) => {
    for (let k = 0; k < 3; k++) {
      g.save();
      g.rotate((k * Math.PI) / 3);
      shape(g, 'M-88 0 a88 32 0 1 0 176 0 a88 32 0 1 0 -176 0Z M-80 0 a80 25 0 1 0 160 0 a80 25 0 1 0 -160 0Z');
      g.beginPath(); g.arc(84, 0, 9, 0, 7); g.fill();
      g.restore();
    }
    g.beginPath(); g.arc(0, 0, 17, 0, 7); g.fill();
  },
  flame: (g) => shape(g, 'M4 -92 Q10 -52 38 -26 Q64 2 56 38 Q46 78 0 82 Q-48 78 -56 36 Q-60 4 -36 -22 Q-34 2 -20 8 Q-28 -44 4 -92Z M2 14 Q24 34 18 54 Q10 68 0 68 Q-18 66 -18 48 Q-16 32 2 14Z'),
  gear: (g) => {
    g.beginPath();
    ring(10, (a) => { for (const [d, r] of [[-0.17, 62], [-0.12, 84], [0.12, 84], [0.17, 62]] as const) g.lineTo(r * Math.cos(a + d), r * Math.sin(a + d)); });
    g.closePath();
    g.moveTo(26, 0);
    g.arc(0, 0, 26, 0, Math.PI * 2, true);
    g.fill('evenodd');
  },
  coin: (g) => {
    for (const [y, w] of [[54, 66], [34, 66], [14, 66]]) shape(g, `M${-w} ${y} a${w} 18 0 0 0 ${2 * w} 0 L${w} ${y + 14} a${w} 18 0 0 1 ${-2 * w} 0Z`);
    shape(g, 'M-66 -14 a66 22 0 1 0 132 0 a66 22 0 1 0 -132 0Z M-50 -14 a50 15 0 1 0 100 0 a50 15 0 1 0 -100 0Z');
    shape(g, 'M-24 -15 a24 8 0 1 0 48 0 a24 8 0 1 0 -48 0Z');
  },
  anchor: (g) => {
    shape(g, 'M0 -90 a18 18 0 1 0 0.1 0Z M0 -81 a9 9 0 1 1 -0.1 0Z');
    shape(g, 'M-6 -56 L6 -56 L6 60 L-6 60Z M-34 -44 L34 -44 L34 -33 L-34 -33Z');
    shape(g, 'M-76 14 L-54 30 L-62 34 Q-44 66 0 70 Q44 66 62 34 L54 30 L76 14 L80 46 L72 40 Q52 84 0 90 Q-52 84 -72 40 L-80 46Z');
  },
  volcano: (g) => {
    shape(g, 'M-88 74 L-26 -18 L-12 -10 L0 -20 L14 -10 L26 -18 L88 74Z M-6 2 L-16 40 L-4 30 L4 62 L12 22 L20 34 L10 2Z');
    for (const [x, y, r] of [[-18, -42, 17], [14, -48, 21], [-2, -68, 18], [30, -70, 13], [-28, -64, 11]]) { g.beginPath(); g.arc(x, y, r, 0, 7); g.fill(); }
  },
  tree: (g) => {
    shape(g, 'M-8 84 L-6 10 L6 10 L9 84 Q0 78 -8 84Z');
    for (const [x, y, r] of [[0, -44, 38], [-34, -22, 29], [34, -22, 29], [-18, 4, 24], [20, 4, 24]]) { g.beginPath(); g.arc(x, y, r, 0, 7); g.fill(); }
  },
};

/** Ink cut by fine paper-white lines, thicker towards the light (upper left), as an engraver shades. */
const engraved = (draw: Draw, size: number): HTMLCanvasElement => {
  const c = document.createElement('canvas');
  c.width = c.height = size;
  const g = c.getContext('2d')!;
  g.translate(size / 2, size / 2);
  g.scale(size / 220, size / 220);
  g.fillStyle = INK;
  draw(g);
  g.globalCompositeOperation = 'destination-out';
  g.strokeStyle = '#000';
  g.rotate(-Math.PI / 4);
  for (let y = -150; y < 150; y += 5.4) {
    g.lineWidth = 0.5 + 2.6 * Math.max(0, Math.min(1, 0.5 - y / 150));
    g.beginPath();
    for (let x = -150; x <= 150; x += 6) g.lineTo(x, y + 1.1 * Math.sin(x / 11 + y));
    g.stroke();
  }
  g.globalCompositeOperation = 'destination-over'; // a thin whole outline behind the cuts
  g.rotate(Math.PI / 4);
  const o = document.createElement('canvas');
  o.width = o.height = size;
  const q = o.getContext('2d')!;
  q.translate(size / 2, size / 2);
  q.scale(size / 220, size / 220);
  q.fillStyle = INK;
  draw(q);
  q.globalCompositeOperation = 'destination-out';
  q.setTransform(1, 0, 0, 1, 0, 0);
  const inner = document.createElement('canvas');
  inner.width = inner.height = size;
  const i = inner.getContext('2d')!;
  i.translate(size / 2, size / 2);
  i.scale(size / 220, size / 220);
  i.fillStyle = INK;
  draw(i);
  const px = Math.max(1.5, size / 170);
  const keep = document.createElement('canvas'); // the shape, a little smaller on every side
  keep.width = keep.height = size;
  const k = keep.getContext('2d')!;
  k.drawImage(inner, 0, 0);
  k.globalCompositeOperation = 'destination-in';
  ring(8, (a) => k.drawImage(inner, px * Math.cos(a), px * Math.sin(a)));
  q.drawImage(keep, 0, 0);
  g.setTransform(1, 0, 0, 1, 0, 0);
  g.drawImage(o, 0, 0);
  return c;
};

export const cardTexture = (caption: string, date: string, emblem: string, tag: string): CanvasTexture => {
  const [w, h] = CARD.px;
  const c = document.createElement('canvas');
  c.width = w;
  c.height = h;
  const g = c.getContext('2d')!;
  g.fillStyle = PAPER;
  g.fillRect(0, 0, w, h);
  const warm = g.createRadialGradient(w / 2, h / 2, 200, w / 2, h / 2, 640);
  warm.addColorStop(0, 'rgba(120,96,60,0)');
  warm.addColorStop(1, 'rgba(120,96,60,0.16)');
  g.fillStyle = warm;
  g.fillRect(0, 0, w, h);
  g.strokeStyle = INK;
  g.lineWidth = 7;
  g.strokeRect(30, 30, w - 60, h - 60);
  g.lineWidth = 2.5;
  g.strokeRect(46, 46, w - 92, h - 92);
  g.fillStyle = INK;
  g.textAlign = 'center';
  g.textBaseline = 'alphabetic';
  const line = (text: string, size: number, y: number) => {
    let s = size;
    do g.font = `400 ${s}px "${CARD_TEXT.family}"`;
    while (g.measureText(text).width > CARD_TEXT.max && (s -= 2) > 40);
    g.fillText(text, w / 2, y);
  };
  if (caption) line(caption, CARD_TEXT.caption, 168);
  if (date) line(date, CARD_TEXT.date, h - 92);
  // the seal
  const [cx, cy, r] = [w / 2, h / 2 + (caption ? 14 : -20), 258];
  g.save();
  g.translate(cx, cy);
  for (const [rr, lw] of [[r, 6], [r - 34, 3]] as const) { g.lineWidth = lw; g.beginPath(); g.arc(0, 0, rr, 0, 7); g.stroke(); }
  ring(56, (a) => { g.beginPath(); g.arc((r - 17) * Math.cos(a), (r - 17) * Math.sin(a), 7.5, 0, 7); g.fill(); });
  for (const side of [1, -1]) // the laurel: leaves in pairs up each side, open at the top
    for (let k = 0; k < 13; k++) {
      const a = Math.PI / 2 - side * (0.2 + k * 0.185);
      for (const d of [1, -1]) {
        g.save();
        g.translate((r - 64) * Math.cos(a), (r - 64) * Math.sin(a));
        g.rotate(a - side * (Math.PI / 2) + d * 0.62 * side);
        g.beginPath();
        g.ellipse(17, 0, 19, 6.5, 0, 0, 7);
        g.fill();
        g.restore();
      }
    }
  const size = 320;
  g.drawImage(engraved(EMBLEMS[emblem] ?? EMBLEMS.ship, size * 2), -size / 2, -size / 2, size, size);
  g.restore();
  // the tag
  g.save();
  g.translate(w - 92, 84);
  g.rotate(0.07);
  g.fillStyle = TAG;
  g.fillRect(-66, -62, 132, 124);
  g.fillStyle = '#FFF4EE';
  g.font = `400 ${[104, 104, 84, 62][Math.min(3, tag.length)]}px "${CARD_TEXT.family}"`;
  g.textBaseline = 'middle';
  g.fillText(tag, 0, 4);
  g.restore();
  const t = new CanvasTexture(c);
  t.colorSpace = SRGBColorSpace;
  t.anisotropy = 8;
  return t;
};
