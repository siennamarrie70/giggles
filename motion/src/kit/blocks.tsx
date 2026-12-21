// Things built from simple blocks: a list of parts, each with a named tone, made into one shape per tone (so a whole
// building is two or three draws). `at` is the middle of a part's base, so parts stack by adding heights. The
// isometric, hologram, map and toy looks build their buildings, vehicles and props with it, each in its own material.
import React, {useEffect, useMemo} from 'react';
import {
  BoxGeometry, BufferGeometry, CylinderGeometry, Euler, ExtrudeGeometry, Material, Matrix4, MeshStandardMaterial, Path, Plane, Quaternion, Shape,
  SphereGeometry, Vector3,
} from 'three';
import {mergeGeometries} from 'three/examples/jsm/utils/BufferGeometryUtils.js';
import {RoundedBoxGeometry} from 'three/examples/jsm/geometries/RoundedBoxGeometry.js';

export type V3 = [number, number, number];
export type Block = {
  shape: 'box' | 'cyl' | 'ball' | 'gable' | 'barrel' | 'wedge' | 'wheel' | 'slab';
  // box: w, h, d; cyl: bottom radius, height, top radius; ball: radius, stretch up; gable / barrel: w, h, d (the ridge
  // runs along z); wedge: w, h, d (tall at -x, down to nothing at +x); wheel: radius, width (its axle along z, `at` its
  // middle); slab: w, h, d with corners rounded only as seen from above
  size: V3;
  at: V3;
  rot?: V3; // about its base point
  tone: string;
  r?: number; // corner radius (box, slab); sides (cyl)
  holes?: [number, number, number, number, number][]; // slab only, cut right through: x, z, w, d, corner radius
};

const roundedRect = <T extends Path>(w: number, d: number, r: number, s: T): T => {
  const [x, y] = [w / 2, d / 2];
  const q = Math.min(r, x - 1e-3, y - 1e-3);
  s.moveTo(-x + q, -y);
  s.lineTo(x - q, -y);
  s.absarc(x - q, -y + q, q, -Math.PI / 2, 0, false);
  s.lineTo(x, y - q);
  s.absarc(x - q, y - q, q, 0, Math.PI / 2, false);
  s.lineTo(-x + q, y);
  s.absarc(-x + q, y - q, q, Math.PI / 2, Math.PI, false);
  s.lineTo(-x, -y + q);
  s.absarc(-x + q, -y + q, q, Math.PI, Math.PI * 1.5, false);
  return s;
};

const shapeOf = (b: Block, sharp: boolean): BufferGeometry => {
  const [p, q, s] = b.size;
  switch (b.shape) {
    case 'cyl': {
      const g = new CylinderGeometry(Math.max(1e-4, s), p, q, b.r ?? 28);
      g.translate(0, q / 2, 0);
      return g;
    }
    case 'ball': {
      const g = new SphereGeometry(p, 28, 20);
      g.scale(1, q || 1, 1);
      g.translate(0, p * (q || 1), 0);
      return g;
    }
    case 'gable': {
      const t = new Shape();
      t.moveTo(-p / 2, 0);
      t.lineTo(p / 2, 0);
      t.lineTo(0, q);
      t.closePath();
      const g = new ExtrudeGeometry(t, {depth: s, bevelEnabled: false});
      g.translate(0, 0, -s / 2);
      return g;
    }
    case 'wedge': {
      const t = new Shape();
      t.moveTo(-p / 2, 0);
      t.lineTo(p / 2, 0);
      t.lineTo(-p / 2, q);
      t.closePath();
      const g = new ExtrudeGeometry(t, {depth: s, bevelEnabled: false});
      g.translate(0, 0, -s / 2);
      return g;
    }
    case 'barrel': {
      const t = new Shape();
      t.moveTo(-p / 2, 0);
      t.lineTo(p / 2, 0);
      for (let i = 1; i < 24; i++) t.lineTo((p / 2) * Math.cos((i / 24) * Math.PI), q * Math.sin((i / 24) * Math.PI));
      t.lineTo(-p / 2, 0);
      const g = new ExtrudeGeometry(t, {depth: s, bevelEnabled: false});
      g.translate(0, 0, -s / 2);
      return g;
    }
    case 'wheel': {
      const g = new CylinderGeometry(p, p, q, 24);
      g.rotateX(Math.PI / 2);
      return g;
    }
    case 'slab': {
      const e = Math.min(0.12 * q, b.holes ? 0.02 : 0.1); // a cut plate's walls may be thin
      const outline = roundedRect(p - 2 * e, s - 2 * e, b.r ?? 0.5, new Shape());
      (b.holes ?? []).forEach(([x, z, w, d, r]) => {
        const hole = roundedRect(w + 2 * e, d + 2 * e, r, new Path());
        outline.holes.push(new Path(hole.getPoints(6).map((v) => v.clone().set(v.x + x, v.y - z)).reverse()));
      });
      const g = new ExtrudeGeometry(outline, {
        depth: q - 2 * e, bevelEnabled: true, bevelThickness: e, bevelSize: e, bevelSegments: 4, curveSegments: 16,
      });
      g.rotateX(-Math.PI / 2);
      g.translate(0, e, 0);
      return g;
    }
    default: {
      const r = sharp ? 0 : Math.min(b.r ?? 0.05, p / 2.01, q / 2.01, s / 2.01);
      const g = r > 0.004 ? new RoundedBoxGeometry(p, q, s, 3, r) : new BoxGeometry(p, q, s);
      g.translate(0, q / 2, 0);
      return g;
    }
  }
};

/** Parts as one shape per tone. `sharp`: boxes keep square corners (for looks that draw their edges as lines). */
export const geometriesOf = (blocks: Block[], sharp = false): Record<string, BufferGeometry> => {
  const byTone: Record<string, BufferGeometry[]> = {};
  for (const b of blocks) {
    let g = shapeOf(b, sharp);
    if (g.index) g = g.toNonIndexed();
    g.deleteAttribute('uv');
    g.applyMatrix4(new Matrix4().compose(new Vector3(...b.at), new Quaternion().setFromEuler(new Euler(...(b.rot ?? [0, 0, 0]))), new Vector3(1, 1, 1)));
    (byTone[b.tone] ??= []).push(g);
  }
  return Object.fromEntries(Object.entries(byTone).map(([tone, gs]) => [tone, mergeGeometries(gs)!]));
};

/** How far a thing reaches: [w, top, d] around its own origin. */
export const sizeOf = (blocks: Block[]): V3 => {
  const out: V3 = [0, 0, 0];
  Object.values(geometriesOf(blocks)).forEach((g) => {
    g.computeBoundingBox();
    const b = g.boundingBox!;
    out[0] = Math.max(out[0], 2 * Math.max(-b.min.x, b.max.x));
    out[1] = Math.max(out[1], b.max.y);
    out[2] = Math.max(out[2], 2 * Math.max(-b.min.z, b.max.z));
    g.dispose();
  });
  return out;
};

/** A set of parts moved (and turned about y) as one. */
export const moved = (blocks: Block[], by: V3, turn = 0): Block[] =>
  blocks.map((b) => {
    const [x, y, z] = b.at;
    const [c, s] = [Math.cos(turn), Math.sin(turn)];
    if (turn && b.rot && (b.rot[0] || b.rot[2])) {
      const q = new Quaternion().setFromEuler(new Euler(0, turn, 0)).multiply(new Quaternion().setFromEuler(new Euler(...b.rot)));
      const e = new Euler().setFromQuaternion(q);
      return {...b, at: [x * c + z * s + by[0], y + by[1], -x * s + z * c + by[2]], rot: [e.x, e.y, e.z]};
    }
    return {...b, at: [x * c + z * s + by[0], y + by[1], -x * s + z * c + by[2]], rot: [b.rot?.[0] ?? 0, (b.rot?.[1] ?? 0) + turn, b.rot?.[2] ?? 0]};
  });

/** The parts drawn in plain matte colours (`tones`), or in materials of the look's own. */
export const Blocks: React.FC<{
  blocks: Block[];
  tones?: Record<string, string>;
  materials?: Record<string, Material>;
  clip?: Plane[]; // cut by these (rising out of the ground)
  shadows?: boolean;
  roughness?: number;
}> = ({blocks, tones, materials, clip, shadows = true, roughness = 0.9}) => {
  const geos = useMemo(() => geometriesOf(blocks), [blocks]);
  const own = useMemo(() => {
    const out: Record<string, Material> = {};
    if (materials || !tones) return out;
    Object.keys(geos).forEach((t) => {
      out[t] = new MeshStandardMaterial({color: tones[t] ?? '#FF00FF', roughness, metalness: 0, clippingPlanes: clip ?? null, clipShadows: true});
    });
    return out;
  }, [geos, tones, materials, clip, roughness]);
  useEffect(() => () => Object.values(geos).forEach((g) => g.dispose()), [geos]);
  useEffect(() => () => Object.values(own).forEach((m) => m.dispose()), [own]);
  return (
    <>
      {Object.entries(geos).map(([tone, geo]) => (
        <mesh key={tone} geometry={geo} material={(materials ?? own)[tone]} castShadow={shadows} receiveShadow={shadows} />
      ))}
    </>
  );
};
