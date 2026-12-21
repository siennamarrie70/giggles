// The whole Earth as a clay model, for Blue Grid's scenes: its continents raised a little off darker seas, thin panel
// lines every 30 degrees. Turning it by +y carries its face to the east (to the right, seen from the front).
import React from 'react';
import {BufferAttribute, CanvasTexture, MeshStandardMaterial, SphereGeometry, SRGBColorSpace} from 'three';
import type {V3} from '../../kit/blocks';
import {LAND} from './land';
import {C} from './stage';

const rad = Math.PI / 180;

/** A place on the globe (radius 1), from its longitude and latitude. Before turning, 90 W faces the front. */
export const place = (lon: number, lat: number, r = 1): V3 => {
  const [p, t] = [(lon + 180) * rad, (90 - lat) * rad];
  return [-r * Math.cos(p) * Math.sin(t), r * Math.cos(t), r * Math.sin(p) * Math.sin(t)];
};
/** How far to turn the globe (about y) for a longitude to face the front. */
export const facing = (lon: number) => -(lon + 90) * rad;

/** A place by its angle from the front (degrees, to the right) instead of its longitude: for lines that stay in space. */
export const around = (angle: number, lat: number, r = 1): V3 => place(angle - 90, lat, r);

const draw = (w: number, land: string, sea: string, blur: number, lines: boolean): HTMLCanvasElement => {
  const c = document.createElement('canvas');
  [c.width, c.height] = [w, w / 2];
  const g = c.getContext('2d', {willReadFrequently: true})!;
  const k = w / 3600;
  g.fillStyle = sea;
  g.fillRect(0, 0, c.width, c.height);
  if (lines) {
    g.fillStyle = C.seam;
    g.globalAlpha = 0.34;
    for (let d = 0; d < 360; d += 30) g.fillRect((d / 360) * w - 1, 0, 2.5, c.height);
    for (let d = 30; d < 180; d += 30) g.fillRect(0, (d / 360) * w - 1, w, d === 90 ? 4 : 2.5);
    g.globalAlpha = 1;
  }
  if (blur) g.filter = `blur(${blur}px)`;
  g.fillStyle = land;
  g.strokeStyle = land;
  g.lineWidth = Math.max(1.5, 5 * k);
  g.lineJoin = 'round';
  g.beginPath();
  for (const r of LAND) {
    r.forEach((v, i) => {
      if (i % 2) return;
      const [x, y] = [(v + 1800) * k, (900 - r[i + 1]) * k];
      if (i) g.lineTo(x, y);
      else g.moveTo(x, y);
    });
    g.closePath();
  }
  g.fill();
  g.stroke();
  return c;
};

let made: {geo: SphereGeometry; mat: MeshStandardMaterial} | null = null;
const globe = () => {
  if (made) return made;
  const W = 1440;
  const heights = draw(W, '#ffffff', '#000000', 1.6, false).getContext('2d')!.getImageData(0, 0, W, W / 2).data;
  const geo = new SphereGeometry(1, 900, 450);
  const p = geo.getAttribute('position');
  const uv = geo.getAttribute('uv');
  for (let i = 0; i < p.count; i++) {
    const x = Math.min(W - 1, Math.round(uv.getX(i) * W) % W);
    const y = Math.min(W / 2 - 1, Math.max(0, Math.round((1 - uv.getY(i)) * (W / 2))));
    const h = 1 + 0.02 * (heights[(y * W + x) * 4] / 255);
    p.setXYZ(i, p.getX(i) * h, p.getY(i) * h, p.getZ(i) * h);
  }
  geo.computeVertexNormals();
  const n = geo.getAttribute('normal') as BufferAttribute;
  for (let j = 0; j <= 450; j++) { // the two sides of the date line share their shading
    const [a, b] = [j * 901, j * 901 + 900];
    const v = [n.getX(a) + n.getX(b), n.getY(a) + n.getY(b), n.getZ(a) + n.getZ(b)];
    const l = Math.hypot(...v) || 1;
    n.setXYZ(a, v[0] / l, v[1] / l, v[2] / l);
    n.setXYZ(b, v[0] / l, v[1] / l, v[2] / l);
  }
  const map = new CanvasTexture(draw(4096, C.clay, '#9FB3CB', 0, true));
  map.colorSpace = SRGBColorSpace;
  map.anisotropy = 8;
  made = {geo, mat: new MeshStandardMaterial({map, roughness: 0.95, metalness: 0})};
  return made;
};

export const Globe: React.FC<{turn: number}> = ({turn}) => {
  const {geo, mat} = globe();
  return <mesh geometry={geo} material={mat} rotation={[0, turn, 0]} castShadow receiveShadow />;
};
