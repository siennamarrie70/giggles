// A still, faint grain for flat backgrounds, so gradients never band: one small seeded tile, repeated.
import {seeded} from './random';

const made = new Map<string, string>();

/** A data-URL tile of grey specks, each `strength` (0-1) opaque at most. */
export const grainUrl = (strength = 0.05, seed = 3, size = 256): string => {
  const key = `${strength}|${seed}|${size}`;
  const old = made.get(key);
  if (old) return old;
  const c = document.createElement('canvas');
  c.width = c.height = size;
  const g = c.getContext('2d')!;
  const img = g.createImageData(size, size);
  const rnd = seeded(seed);
  for (let i = 0; i < size * size; i++) {
    const v = rnd() - 0.5;
    const k = v > 0 ? 255 : 0;
    img.data[i * 4] = img.data[i * 4 + 1] = img.data[i * 4 + 2] = k;
    img.data[i * 4 + 3] = Math.abs(v) * 2 * strength * 255;
  }
  g.putImageData(img, 0, 0);
  const url = c.toDataURL();
  made.set(key, url);
  return url;
};
