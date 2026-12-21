// The baked map (tools/make/relief.py): two pictures of exact numbers, read once into one texture for the land's shader.
import {useLayoutEffect, useState} from 'react';
import {cancelRender, continueRender, delayRender, staticFile} from 'remotion';
import {ClampToEdgeWrapping, DataTexture, DataUtils, HalfFloatType, LinearFilter, RGBAFormat} from 'three';

/** What tools/make/relief.py puts in the `map` slot. Units: the look's own floor (about 7.2 fill the frame's width). */
export type ReliefMap = {
  a: string; b: string; rect: [number, number, number, number]; px: number; km: number; start: [number, number]; reach: number;
  borders: [number, number][][]; to?: [number, number]; route?: [number, number, number][];
};
export type Relief = {texture: DataTexture; heightAt: (x: number, y: number) => number};

const pixels = async (name: string): Promise<ImageData> => {
  if (!/^[\w.-]+\.png$/.test(name)) throw new Error(`"${name}" isn't a baked map`);
  const r = await fetch(staticFile(`shots/${name}`));
  if (!r.ok) throw new Error(`the baked map ${name} isn't there (${r.status})`);
  const im = await createImageBitmap(await r.blob(), {colorSpaceConversion: 'none', premultiplyAlpha: 'none'});
  const c = new OffscreenCanvas(im.width, im.height).getContext('2d', {willReadFrequently: true})!;
  c.drawImage(im, 0, 0);
  return c.getImageData(0, 0, im.width, im.height);
};

const made = new Map<string, Promise<Relief>>();
const load = (map: ReliefMap): Promise<Relief> => {
  const key = `${map.a}|${map.b}`;
  let p = made.get(key);
  if (!p) {
    p = Promise.all([pixels(map.a), pixels(map.b)]).then(([a, b]) => {
      const n = a.width * a.height;
      const out = new Uint16Array(n * 4);
      const half = DataUtils.toHalfFloat;
      for (let i = 0; i < n; i++) {
        const k = i * 4;
        out[k] = half(((a.data[k] * 256 + a.data[k + 1]) / 65535) * 1.5); // height, 1: the land's tallest
        out[k + 1] = half((a.data[k + 2] - 128) / 8); // px to the coast, positive on land
        out[k + 2] = half((b.data[k] * 256 + b.data[k + 1] - 32768) / 64); // px to the region's edge, positive inside
        out[k + 3] = half((b.data[k + 2] / 255) * 1.5); // the height smoothed: what the ground rises by
      }
      const t = new DataTexture(out, a.width, a.height, RGBAFormat, HalfFloatType);
      t.minFilter = t.magFilter = LinearFilter;
      t.wrapS = t.wrapT = ClampToEdgeWrapping;
      t.needsUpdate = true;
      const [x0, , , y1] = map.rect;
      const heightAt = (x: number, y: number) => {
        const [i, j] = [Math.round((x - x0) * map.px), Math.round((y1 - y) * map.px)];
        let s = 0;
        let c = 0;
        for (let dj = -6; dj <= 6; dj += 3) for (let di = -6; di <= 6; di += 3) {
          const k = (Math.min(a.height - 1, Math.max(0, j + dj)) * a.width + Math.min(a.width - 1, Math.max(0, i + di))) * 4;
          s += (b.data[k + 2] / 255) * 1.5;
          c++;
        }
        return s / c;
      };
      return {texture: t, heightAt};
    });
    made.set(key, p);
  }
  return p;
};

/** Holds every frame until the map is in. */
export const useRelief = (map: ReliefMap | undefined): Relief | null => {
  const [relief, setRelief] = useState<Relief | null>(null);
  useLayoutEffect(() => {
    if (!map) return;
    const handle = delayRender('Reading the baked map');
    load(map).then((r) => {
      setRelief(r);
      continueRender(handle);
    }).catch((e) => cancelRender(e));
  }, [map?.a, map?.b]);
  return relief;
};
