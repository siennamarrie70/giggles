// Clay objects made of simple shapes (no textures, no outlines): a person, a car, a bus, a house, a tree, an office
// block, a tower, a rocket, a pyramid, a mountain, a wave, a sphere, a box; or a model of its own (parts of the same simple
// shapes, one unit high: tools/make/objects.py). Each is built at a given height (metres) with its
// base centred on the origin, facing +z; the look picks the tones (clay, the window bands, the windows, the darker
// figure). Used by Scale Lineup now and by later looks.
import React, {useEffect, useMemo} from 'react';
import {
  BufferGeometry, CapsuleGeometry, ConeGeometry, CylinderGeometry, Euler, ExtrudeGeometry, Material, Matrix4, MeshStandardMaterial,
  Plane, Quaternion, Shape, SphereGeometry, Vector3,
} from 'three';
import {RoundedBoxGeometry} from 'three/examples/jsm/geometries/RoundedBoxGeometry.js';

export type Tone = 'clay' | 'band' | 'window' | 'figure';
export const KINDS = ['person', 'car', 'bus', 'house', 'tree', 'office', 'tower', 'rocket', 'pyramid', 'mountain', 'wave', 'sphere', 'box'] as const;
export type Kind = (typeof KINDS)[number];

export type Part = {
  shape: 'box' | 'rbox' | 'cyl' | 'cone' | 'sphere' | 'gable' | 'capsule' | 'taper' | 'curl';
  // box: w, h, d; cyl/cone: radius, height, segments; sphere: radius, y-stretch, 0; gable: w, h, d;
  // curl: a breaking wave, w, h, d; capsule: radius, whole length, 0; taper (a flattened tapering trunk): top radius, height, bottom radius
  size: [number, number, number];
  at: [number, number, number];
  rot?: [number, number, number];
  tone: Tone;
};

/** The ground a kind covers, as multiples of its height: [width along x, depth along z]. */
const FOOT: Record<Kind, [number, number]> = {
  person: [0.27, 0.13], car: [2.6, 1.15], bus: [2.5, 0.58], house: [0.95, 0.8], tree: [0.62, 0.62], office: [0.42, 0.36],
  tower: [0.2, 0.2], rocket: [0.3, 0.3], pyramid: [1.57, 1.57], mountain: [2.4, 2.4], wave: [1.45, 0.75], sphere: [1, 1], box: [0.45, 0.45],
};
export const footprint = (kind: Kind, h: number, model?: Part[]): [number, number] => {
  const [w, d] = model?.length ? reachOf(model) : FOOT[kind];
  return [w * h, d * h];
};

/** How far a model's parts reach along x and z (twice the farthest side: it stands on its own middle). */
const reachOf = (model: Part[]): [number, number] => {
  let x = 0.1;
  let z = 0.1;
  model.forEach((p) => {
    const g = geometryOf(p);
    g.applyMatrix4(new Matrix4().compose(new Vector3(...p.at), new Quaternion().setFromEuler(new Euler(...(p.rot ?? [0, 0, 0]))), new Vector3(1, 1, 1)));
    g.computeBoundingBox();
    x = Math.max(x, 2 * Math.max(-g.boundingBox!.min.x, g.boundingBox!.max.x));
    z = Math.max(z, 2 * Math.max(-g.boundingBox!.min.z, g.boundingBox!.max.z));
    g.dispose();
  });
  return [x, z];
};

/** A model (one unit high) at height h. */
const grown = (model: Part[], h: number): Part[] =>
  model.map((p) => {
    const at = p.at.map((v) => v * h) as Part['at'];
    const [a, b, c] = p.size;
    // only lengths grow: a ball's stretch and a tube's number of sides are numbers of their own
    const size: Part['size'] = p.shape === 'sphere' ? [a * h, b, c] : p.shape === 'cyl' || p.shape === 'cone' ? [a * h, b * h, c] : [a * h, b * h, c * h];
    return {...p, at, size};
  });

/** The parts of a kind at height h (metres). */
export const partsOf = (kind: Kind, h: number): Part[] => {
  const P: Part[] = [];
  const add = (shape: Part['shape'], size: Part['size'], at: Part['at'], tone: Tone = 'clay', rot?: Part['rot']) =>
    P.push({shape, size, at, tone, rot});
  switch (kind) {
    case 'person': {
      // a plain mannequin: slim rounded limbs, a tapering chest, an egg head
      for (const s of [-1, 1]) {
        add('capsule', [0.04 * h, 0.47 * h, 0], [s * 0.043 * h, 0.265 * h, 0], 'figure');
        add('rbox', [0.05 * h, 0.026 * h, 0.088 * h], [s * 0.045 * h, 0.013 * h, 0.018 * h], 'figure');
        add('sphere', [0.036 * h, 1, 0], [s * 0.1 * h, 0.765 * h, 0], 'figure');
        add('capsule', [0.026 * h, 0.35 * h, 0], [s * 0.118 * h, 0.6 * h, 0], 'figure', [0, 0, s * 0.07]);
        add('sphere', [0.028 * h, 1.25, 0], [s * 0.13 * h, 0.42 * h, 0], 'figure');
      }
      add('taper', [0.076 * h, 0.1 * h, 0.088 * h], [0, 0.5 * h, 0], 'figure');
      add('taper', [0.1 * h, 0.28 * h, 0.075 * h], [0, 0.65 * h, 0], 'figure');
      add('cyl', [0.026 * h, 0.06 * h, 16], [0, 0.81 * h, 0], 'figure');
      add('sphere', [0.062 * h, 1.2, 0], [0, 0.918 * h, 0], 'figure');
      break;
    }
    case 'car': {
      const L = 2.6 * h;
      add('rbox', [L, 0.42 * h, 1.15 * h], [0, 0.36 * h, 0]);
      add('rbox', [0.56 * L, 0.38 * h, 1.05 * h], [-0.04 * L, 0.74 * h, 0]);
      add('box', [0.5 * L, 0.24 * h, 1.07 * h], [-0.04 * L, 0.75 * h, 0], 'window');
      for (const sx of [-1, 1]) for (const sz of [-1, 1]) add('cyl', [0.17 * h, 0.12 * h, 20], [sx * 0.31 * L, 0.17 * h, sz * 0.52 * h], 'band', [Math.PI / 2, 0, 0]);
      break;
    }
    case 'bus': {
      const L = 2.5 * h;
      add('rbox', [L, 0.86 * h, 0.58 * h], [0, 0.5 * h, 0]);
      for (const y of [0.42, 0.74]) add('box', [L * 0.95, 0.15 * h, 0.59 * h], [0.01 * L, y * h, 0], 'window');
      for (const sx of [-1, 1]) for (const sz of [-1, 1]) add('cyl', [0.11 * h, 0.08 * h, 20], [sx * 0.33 * L, 0.11 * h, sz * 0.27 * h], 'band', [Math.PI / 2, 0, 0]);
      break;
    }
    case 'house': {
      add('box', [0.9 * h, 0.55 * h, 0.75 * h], [0, 0.275 * h, 0]);
      add('gable', [1.0 * h, 0.45 * h, 0.82 * h], [0, 0.55 * h, 0]);
      add('box', [0.09 * h, 0.22 * h, 0.09 * h], [0.24 * h, 0.78 * h, -0.1 * h]);
      add('box', [0.15 * h, 0.26 * h, 0.02 * h], [-0.15 * h, 0.13 * h, 0.375 * h], 'window');
      for (const x of [0.12, 0.3]) add('box', [0.12 * h, 0.13 * h, 0.02 * h], [x * h, 0.32 * h, 0.375 * h], 'window');
      break;
    }
    case 'tree': {
      add('cyl', [0.035 * h, 0.4 * h, 10], [0, 0.2 * h, 0], 'band');
      add('sphere', [0.3 * h, 1.15, 0], [0, 0.64 * h, 0]);
      break;
    }
    case 'office': {
      const w = 0.42 * h;
      const d = 0.36 * h;
      add('box', [w, 0.965 * h, d], [0, 0.4825 * h, 0]);
      const floors = Math.max(3, Math.round(h / 3.6));
      for (let k = 1; k < floors; k++) {
        const y = (k / floors) * 0.95 * h;
        add('box', [w * 1.012, Math.max(0.12, 0.012 * h), d * 1.012], [0, y, 0], 'band');
      }
      add('box', [0.38 * w, 0.035 * h, 0.4 * d], [0.12 * w, 0.983 * h, 0]);
      add('box', [0.3 * w, 0.06 * h, 0.02 * d], [-0.2 * w, 0.03 * h, d / 2 + 0.01 * d], 'window');
      break;
    }
    case 'tower': {
      const tiers: [number, number][] = [[0.2, 0.52], [0.16, 0.28], [0.12, 0.1]];
      let y = 0;
      tiers.forEach(([w, th], i) => {
        add('box', [w * h, th * h, w * h], [0, y + (th * h) / 2, 0]);
        for (let f = -2; f <= 2; f++) if (i < 2) add('box', [0.006 * h, th * h * 0.98, 0.006 * h], [(f / 5) * w * h, y + (th * h) / 2, (w * h) / 2], 'band');
        add('box', [w * h * 1.04, 0.008 * h, w * h * 1.04], [0, y + th * h, 0], 'band');
        y += th * h;
      });
      add('box', [0.075 * h, 0.03 * h, 0.075 * h], [0, y + 0.015 * h, 0]);
      add('cyl', [0.0035 * h, 0.07 * h, 8], [0, y + 0.03 * h + 0.035 * h, 0]);
      break;
    }
    case 'rocket': {
      add('cyl', [0.065 * h, 0.74 * h, 32], [0, 0.4 * h, 0]);
      add('cone', [0.065 * h, 0.22 * h, 32], [0, 0.88 * h, 0]);
      add('box', [0.135 * h, 0.012 * h, 0.135 * h], [0, 0.6 * h, 0], 'band');
      for (let k = 0; k < 4; k++) {
        const a = (k * Math.PI) / 2 + Math.PI / 4;
        add('box', [0.006 * h, 0.14 * h, 0.08 * h], [Math.sin(a) * 0.09 * h, 0.09 * h, Math.cos(a) * 0.09 * h], 'clay', [0, a, 0]);
      }
      add('cyl', [0.05 * h, 0.04 * h, 24], [0, 0.02 * h, 0], 'band');
      break;
    }
    case 'pyramid':
      add('cone', [1.11 * h, h, 4], [0, h / 2, 0], 'clay', [0, Math.PI / 4, 0]);
      break;
    case 'mountain':
      add('cone', [1.2 * h, h, 7], [0, h / 2, 0], 'clay', [0, 0.3, 0]);
      add('cone', [0.75 * h, 0.62 * h, 6], [0.75 * h, 0.31 * h, -0.2 * h], 'clay', [0, 0.8, 0]);
      break;
    case 'wave':
      add('curl', [1.45 * h, h, 0.75 * h], [0, 0, 0]);
      break;
    case 'sphere':
      add('sphere', [h / 2, 1, 0], [0, h / 2, 0]);
      break;
    default:
      add('rbox', [0.45 * h, h, 0.45 * h], [0, h / 2, 0]);
  }
  return P;
};

const geometryOf = (p: Part): BufferGeometry => {
  const [a, b, c] = p.size;
  switch (p.shape) {
    case 'rbox':
      return new RoundedBoxGeometry(a, b, c, 3, Math.min(a, b, c) * 0.18);
    case 'cyl':
      return new CylinderGeometry(a, a, b, Math.max(3, Math.round(c)));
    case 'cone':
      return new ConeGeometry(a, b, Math.max(3, Math.round(c)));
    case 'capsule':
      return new CapsuleGeometry(a, Math.max(0, b - 2 * a), 8, 20);
    case 'taper': {
      const g = new CylinderGeometry(a, c, b, 28);
      g.scale(1, 1, 0.58);
      return g;
    }
    case 'sphere': {
      const g = new SphereGeometry(a, 32, 24);
      g.scale(1, b || 1, 1);
      return g;
    }
    case 'curl': {
      // a wave about to break: a long back, a steep hollow face and a lip thrown forward
      const s = new Shape();
      s.moveTo(-a / 2, 0);
      s.bezierCurveTo(-0.22 * a, 0.06 * b, -0.16 * a, 0.95 * b, 0.12 * a, b);
      s.bezierCurveTo(0.3 * a, 1.02 * b, 0.43 * a, 0.84 * b, 0.4 * a, 0.6 * b);
      s.bezierCurveTo(0.36 * a, 0.78 * b, 0.2 * a, 0.8 * b, 0.13 * a, 0.6 * b);
      s.bezierCurveTo(0.06 * a, 0.38 * b, 0.16 * a, 0.1 * b, a / 2, 0);
      s.closePath();
      const e = 0.035 * b;
      const g = new ExtrudeGeometry(s, {depth: c - 2 * e, bevelEnabled: true, bevelThickness: e, bevelSize: e * 0.6, bevelSegments: 4, curveSegments: 40});
      g.translate(0, 0, -(c - 2 * e) / 2);
      return g;
    }
    case 'gable': {
      const s = new Shape();
      s.moveTo(-a / 2, 0);
      s.lineTo(a / 2, 0);
      s.lineTo(0, b);
      s.closePath();
      const g = new ExtrudeGeometry(s, {depth: c, bevelEnabled: false});
      g.translate(0, 0, -c / 2);
      return g;
    }
    default: {
      const g = new RoundedBoxGeometry(a, b, c, 1, 0);
      return g;
    }
  }
};

/** One clay object, built once per kind and height. `clip`: planes it's cut by (rising out of the floor). */
export const ClayObject: React.FC<{
  kind: Kind;
  height: number;
  tones: Record<Tone, string>;
  clip?: Plane[];
  shadows?: boolean;
  model?: Part[]; // a model of its own instead of the kind's
}> = ({kind, height, tones, clip, shadows = true, model}) => {
  const parts = useMemo(
    () => (model?.length ? grown(model, height) : partsOf(kind, height)).map((p) => ({p, geo: geometryOf(p)})),
    [kind, height, model],
  );
  const mats = useMemo(() => {
    const out: Record<Tone, Material> = {} as Record<Tone, Material>;
    (Object.keys(tones) as Tone[]).forEach((t) => {
      out[t] = new MeshStandardMaterial({color: tones[t], roughness: 0.92, metalness: 0, clippingPlanes: clip ?? null, clipShadows: true});
    });
    return out;
  }, [tones, clip]);
  useEffect(() => () => parts.forEach(({geo}) => geo.dispose()), [parts]);
  useEffect(() => () => Object.values(mats).forEach((m) => m.dispose()), [mats]);
  return (
    <>
      {parts.map(({p, geo}, i) => (
        <mesh key={i} geometry={geo} material={mats[p.tone]} position={p.at} rotation={p.rot ?? [0, 0, 0]} castShadow={shadows} receiveShadow={shadows} />
      ))}
    </>
  );
};
