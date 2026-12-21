// Toy Soldiers' props: the plastic tables, the black mystery boxes, the chunky icons and the sandy ground. Shapes of our own.
import {
  AdditiveBlending, BufferAttribute, BufferGeometry, CanvasTexture, Color, DoubleSide, ExtrudeGeometry, Group, IcosahedronGeometry, InstancedMesh, Material, Mesh, MeshBasicMaterial,
  MeshLambertMaterial, MeshPhysicalMaterial, MeshStandardMaterial, Object3D, Path, PlaneGeometry, PointLight, Shape, SRGBColorSpace,
} from 'three';
import {RoundedBoxGeometry} from 'three/examples/jsm/geometries/RoundedBoxGeometry.js';
import {seeded} from '../../kit/random';

export const ICON_COLOR = {red: '#FF3A2C', yellow: '#FFC21F', green: '#37C65A'};
export type IconKind = 'no-entry' | 'cross' | 'check' | 'arrow' | 'question' | 'bang' | 'star' | 'lock';
export const ICONS: Record<IconKind, keyof typeof ICON_COLOR> = {'no-entry': 'red', cross: 'red', check: 'green', arrow: 'yellow', question: 'yellow', bang: 'yellow', star: 'yellow', lock: 'yellow'};

type P = [number, number];
const poly = (pts: P[]): Shape => {
  const s = new Shape();
  pts.forEach(([x, y], i) => (i ? s.lineTo(x, y) : s.moveTo(x, y)));
  s.closePath();
  return s;
};
const disc = (x: number, y: number, r: number): Shape => {
  const s = new Shape();
  s.absarc(x, y, r, 0, Math.PI * 2, false);
  return s;
};
/** A line of some width as an outline, with square ends. */
const stroke = (line: P[], w: number): Shape => {
  const side = (k: 1 | -1): P[] => line.map(([x, y], i) => {
    const [a, b] = [line[Math.max(0, i - 1)], line[Math.min(line.length - 1, i + 1)]];
    const l = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1;
    return [x - (k * (b[1] - a[1]) * w) / 2 / l, y + (k * (b[0] - a[0]) * w) / 2 / l];
  });
  return poly([...side(1), ...side(-1).reverse()]);
};
const turned = (pts: P[], a: number): P[] => pts.map(([x, y]) => [x * Math.cos(a) - y * Math.sin(a), x * Math.sin(a) + y * Math.cos(a)]);

/** Each about one unit tall, standing on its middle. */
const SHAPES: Record<IconKind, () => Shape[]> = {
  'no-entry': () => {
    const ring = disc(0, 0, 0.5);
    const hole = new Path();
    hole.absarc(0, 0, 0.345, 0, Math.PI * 2, true);
    ring.holes.push(hole);
    return [ring, poly(turned([[-0.37, -0.075], [0.37, -0.075], [0.37, 0.075], [-0.37, 0.075]], -Math.PI / 4))];
  },
  cross: () => [poly(turned([[-0.11, -0.52], [0.11, -0.52], [0.11, -0.11], [0.52, -0.11], [0.52, 0.11], [0.11, 0.11], [0.11, 0.52], [-0.11, 0.52], [-0.11, 0.11], [-0.52, 0.11], [-0.52, -0.11], [-0.11, -0.11]], Math.PI / 4))],
  check: () => [poly([[-0.5, 0.0], [-0.34, 0.15], [-0.13, -0.07], [0.35, 0.42], [0.5, 0.26], [-0.13, -0.4]])],
  arrow: () => [poly([[-0.15, 0.5], [0.15, 0.5], [0.15, -0.02], [0.4, -0.02], [0, -0.5], [-0.4, -0.02], [-0.15, -0.02]])],
  question: () => {
    const line: P[] = Array.from({length: 25}, (_, i) => {
      const a = Math.PI * (1.02 - (1.42 * i) / 24);
      return [0.235 * Math.cos(a), 0.25 + 0.235 * Math.sin(a)] as P;
    });
    const [ex, ey] = line[line.length - 1];
    for (let i = 1; i <= 10; i++) { // curling in to the stem
      const t = i / 10;
      line.push([(1 - t) ** 2 * ex + 2 * t * (1 - t) * 0.005, (1 - t) ** 2 * ey + 2 * t * (1 - t) * 0.02 + t * t * -0.2]);
    }
    return [stroke(line, 0.17), disc(0, -0.4, 0.1)];
  },
  bang: () => [poly([[-0.12, 0.5], [0.12, 0.5], [0.075, -0.14], [-0.075, -0.14]]), disc(0, -0.37, 0.11)],
  star: () => [poly(Array.from({length: 10}, (_, i): P => [(i % 2 ? 0.25 : 0.54) * Math.sin((i * Math.PI) / 5), (i % 2 ? 0.25 : 0.54) * Math.cos((i * Math.PI) / 5)]))],
  lock: () => {
    const up: P[] = [[-0.2, 0.0], [-0.2, 0.16], ...Array.from({length: 13}, (_, i): P => [0.2 * Math.cos(Math.PI * (1 - i / 12)), 0.2 + 0.2 * Math.sin(Math.PI * (1 - i / 12))]), [0.2, 0.16], [0.2, 0.0]];
    return [poly([[-0.36, -0.48], [0.36, -0.48], [0.36, 0.06], [-0.36, 0.06]]), stroke(up, 0.12)];
  },
};

let glow: CanvasTexture | null = null;
const glowTex = (): CanvasTexture => {
  if (glow) return glow;
  const c = document.createElement('canvas');
  c.width = c.height = 256;
  const g = c.getContext('2d')!;
  const q = g.createRadialGradient(128, 128, 0, 128, 128, 128);
  [[0, 1], [0.25, 0.62], [0.5, 0.25], [0.75, 0.07], [1, 0]].forEach(([r, a]) => q.addColorStop(r, `rgba(255,255,255,${a})`));
  g.fillStyle = q;
  g.fillRect(0, 0, 256, 256);
  glow = new CanvasTexture(c);
  return glow;
};
/** A soft patch of light (on the ground, behind an icon, on a box). */
export const glowPatch = (color: string, size: [number, number]): Mesh<PlaneGeometry, MeshBasicMaterial> => {
  const m = new Mesh(new PlaneGeometry(...size), new MeshBasicMaterial({map: glowTex(), color, transparent: true, opacity: 0, depthWrite: false, blending: AdditiveBlending, side: DoubleSide}));
  m.renderOrder = 3;
  return m;
};

export type Icon = {root: Group; spill: Mesh<PlaneGeometry, MeshBasicMaterial>; set: (scale: number, y: number, turn?: number) => void};
/** A thick rounded icon: a glossy, softly glowing face on darker sides, lighting what's round it. `ground`: its spill on the sand. */
export const makeIcon = (kind: IconKind, at: [number, number], size: number, facing: number, ground: number): Icon => {
  const color = ICON_COLOR[ICONS[kind]];
  const base = new Color(color);
  const face = new MeshPhysicalMaterial({color: base, emissive: base, emissiveIntensity: 0.3, roughness: 0.3, clearcoat: 1, clearcoatRoughness: 0.12});
  const side = new MeshPhysicalMaterial({color: base.clone().multiplyScalar(0.62), emissive: base, emissiveIntensity: 0.1, roughness: 0.35, clearcoat: 1, clearcoatRoughness: 0.2});
  const root = new Group();
  const body = new Group();
  SHAPES[kind]().forEach((s, i) => {
    const g = new ExtrudeGeometry(s, {depth: 0.15 - i * 0.02, bevelEnabled: true, bevelThickness: 0.035, bevelSize: 0.03, bevelOffset: -0.012, bevelSegments: 5, curveSegments: 40});
    g.translate(0, 0, -0.075 + i * 0.01);
    const m = new Mesh(g, [face, side]);
    m.castShadow = true;
    body.add(m);
  });
  const halo = glowPatch(color, [2.1, 2.1]);
  halo.position.z = -0.25;
  body.add(halo);
  const lamp = new PointLight(color, 0, 4.2, 1.6);
  lamp.position.set(0, -0.75, 0.45);
  body.add(lamp);
  body.rotation.set(-0.16, facing, 0, 'YXZ');
  root.add(body);
  const spill = glowPatch(color, [3.6, 2.6]);
  spill.rotation.x = -Math.PI / 2;
  spill.position.set(at[0], 0.012, at[1] + 0.75);
  const set = (scale: number, y: number, turn = 0) => {
    const on = scale > 0.001;
    root.visible = on;
    root.position.set(at[0], y, at[1]);
    root.scale.setScalar(Math.max(0.001, scale) * size);
    body.rotation.y = facing + turn;
    halo.material.opacity = 0.24 * Math.min(1, scale);
    lamp.intensity = on ? 2.4 * Math.min(1.1, scale) : 0;
    spill.visible = on;
    spill.material.opacity = ground * Math.min(1, scale);
  };
  set(0, 0);
  return {root, spill, set};
};

// --- tables and boxes ---------------------------------------------------------------------------------------------------

export const TABLE = {w: 1.95, d: 0.78, h: 0.86};
export const BOX = 0.54;
export const NAME = {w: 1.66, size: 214}; // a name's plate on the table's front, and its letters (px on a 1400-px picture)
export const boxAt = (k: number): number => (k - 1) * (BOX + 0.045); // along the table, left to right

const rounded = (w: number, h: number, d: number, r: number) => new RoundedBoxGeometry(w, h, d, 4, Math.min(r, w / 2.05, h / 2.05, d / 2.05));

export const makeTable = (mat: Material, name?: string): {root: Group; boxes: Group[]; fronts: Mesh<PlaneGeometry, MeshBasicMaterial>[]} => {
  const root = new Group();
  const put = (w: number, h: number, d: number, x: number, y: number, z: number, r = 0.025) => {
    const m = new Mesh(rounded(w, h, d, r), mat);
    m.position.set(x, y + h / 2, z);
    m.castShadow = m.receiveShadow = true;
    root.add(m);
  };
  const {w, d, h} = TABLE;
  put(w, 0.09, d, 0, h - 0.09, 0, 0.03);
  for (const x of [-1, 1]) for (const z of [-1, 1]) put(0.1, h - 0.06, 0.1, x * (w / 2 - 0.09), 0, z * (d / 2 - 0.09));
  put(w - 0.2, 0.06, d - 0.16, 0, 0.2, 0); // the lower shelf
  put(w - 0.2, 0.3, 0.05, 0, h - 0.39, d / 2 - 0.1); // the apron, where a name can stand
  if (name) {
    const c = document.createElement('canvas');
    c.width = 1400;
    c.height = 240;
    const g = c.getContext('2d')!;
    g.fillStyle = '#FFFFFF';
    g.textAlign = 'center';
    g.textBaseline = 'middle';
    let size = NAME.size;
    do g.font = `900 ${size}px Montserrat`;
    while (g.measureText(name).width > 1360 && (size -= 4) > 60);
    g.fillText(name, 700, 128);
    const t = new CanvasTexture(c);
    t.colorSpace = SRGBColorSpace;
    t.anisotropy = 8;
    const m = new Mesh(new PlaneGeometry(NAME.w, (NAME.w * 240) / 1400), new MeshBasicMaterial({map: t, transparent: true, color: '#F6F2EA'}));
    m.position.set(0, h - 0.24, d / 2 - 0.072);
    root.add(m);
  }
  const black = new MeshPhysicalMaterial({color: '#121214', roughness: 0.34, clearcoat: 1, clearcoatRoughness: 0.1});
  const fronts: Mesh<PlaneGeometry, MeshBasicMaterial>[] = [];
  const boxes = [0, 1, 2].map((k) => {
    const b = new Group();
    b.position.set(boxAt(k), h, 0.02);
    const m = new Mesh(rounded(BOX, BOX, BOX, 0.075), black);
    m.position.y = BOX / 2;
    m.castShadow = m.receiveShadow = true;
    b.add(m);
    const f = glowPatch('#FFD36A', [BOX * 1.25, BOX * 1.25]);
    f.position.set(0, BOX / 2, BOX / 2 + 0.012);
    b.add(f);
    fronts.push(f);
    root.add(b);
    return b;
  });
  return {root, boxes, fronts};
};

// --- the ground ---------------------------------------------------------------------------------------------------------

const NOISE = `float h21(vec2 p) { vec3 q = fract(vec3(p.xyx) * 0.1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }
float vn(vec2 p) { vec2 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f);
  return mix(mix(h21(i), h21(i + vec2(1, 0)), f.x), mix(h21(i + vec2(0, 1)), h21(i + vec2(1, 1)), f.x), f.y); }
float fb(vec2 p) { float a = 0.5, s = 0.0; for (int k = 0; k < 5; k++) { s += a * vn(p); p = mat2(1.6, 1.2, -1.2, 1.6) * p + 3.7; a *= 0.5; } return s; }
float bump(vec2 p) { return fb(p * 2.2) * 0.09 + vn(p * 17.0) * 0.011 + vn(p * 39.0) * 0.005; }`;

export const makeGround = (free: (x: number, z: number) => number, seed: number): Group => {
  const root = new Group();
  const sand = new MeshStandardMaterial({color: '#FFFFFF', roughness: 0.96});
  sand.onBeforeCompile = (sh) => {
    sh.vertexShader = sh.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 vW;').replace('#include <begin_vertex>', '#include <begin_vertex>\nvW = (modelMatrix * vec4(position, 1.0)).xyz;');
    sh.fragmentShader = sh.fragmentShader
      .replace('#include <common>', `#include <common>\nvarying vec3 vW;\nuniform vec3 uA, uB, uC;\n${NOISE}`)
      .replace('#include <color_fragment>', `vec2 gp = vW.xz;
float patchy = smoothstep(0.3, 0.72, fb(gp * 0.55 + 4.0));
diffuseColor.rgb = mix(uA, uB, patchy);
diffuseColor.rgb = mix(diffuseColor.rgb, uC, 0.55 * smoothstep(0.52, 0.8, fb(gp * 0.9 + 21.0)));
diffuseColor.rgb *= 0.9 + 0.2 * vn(gp * 46.0) * (0.5 + 0.5 * vn(gp * 9.0));`)
      .replace('#include <normal_fragment_maps>', `float e0 = bump(vW.xz), ex = bump(vW.xz + vec2(0.012, 0.0)), ez = bump(vW.xz + vec2(0.0, 0.012));
vec3 wn = normalize(vec3(-(ex - e0) / 0.012 * 0.55, 1.0, -(ez - e0) / 0.012 * 0.55));
normal = normalize((viewMatrix * vec4(wn, 0.0)).xyz);`);
    sh.uniforms.uA = {value: new Color('#BC9E78')};
    sh.uniforms.uB = {value: new Color('#D2B78D')};
    sh.uniforms.uC = {value: new Color('#A88660')};
  };
  const floor = new Mesh(new PlaneGeometry(70, 60), sand);
  floor.rotation.x = -Math.PI / 2;
  floor.position.z = -8;
  floor.receiveShadow = true;
  root.add(floor);

  const rnd = seeded(seed);
  const root2 = new Color('#46522A');
  const tip = new Color('#B4AD5E');
  const tuft = (): BufferGeometry => {
    const pos: number[] = [];
    const col: number[] = [];
    const nor: number[] = [];
    for (let b = 0; b < 11; b++) {
      const a = rnd() * Math.PI * 2;
      const r = rnd() * 0.07;
      const [bx, bz] = [Math.cos(a) * r, Math.sin(a) * r];
      const len = 0.2 + rnd() * 0.22;
      const out = 0.25 + rnd() * 0.75; // how far it bends over
      const w = 0.013 + rnd() * 0.008;
      const at = (t: number): [number, number, number] => [bx + Math.cos(a) * out * len * t * t, len * t * (1 - 0.28 * out * t), bz + Math.sin(a) * out * len * t * t];
      const [sx, sz] = [-Math.sin(a) * w, Math.cos(a) * w];
      const edge = (t: number) => {
        const [x, y, z] = at(t);
        const k = 1 - t;
        return [[x - sx * k, y, z - sz * k], [x + sx * k, y, z + sz * k]];
      };
      for (let s = 0; s < 3; s++) {
        const [t0, t1] = [s / 3, (s + 1) / 3];
        const [p, q] = edge(t0);
        const [u, v] = edge(t1);
        for (const [pt, t] of [[p, t0], [q, t0], [v, t1], [p, t0], [v, t1], [u, t1]] as const) {
          pos.push(...pt);
          const c = root2.clone().lerp(tip, t);
          col.push(c.r, c.g, c.b);
          nor.push(0, 1, 0.15);
        }
      }
    }
    const g = new BufferGeometry();
    g.setAttribute('position', new BufferAttribute(new Float32Array(pos), 3));
    g.setAttribute('normal', new BufferAttribute(new Float32Array(nor), 3));
    g.setAttribute('color', new BufferAttribute(new Float32Array(col), 3));
    return g;
  };
  const spots: [number, number, number][] = [];
  const wave = (x: number, z: number) => 0.5 + 0.25 * (Math.sin(x * 1.1 + 1.3 + Math.sin(z * 0.7) * 1.4) + Math.sin(z * 1.35 + 0.4 + Math.sin(x * 0.9) * 1.2));
  for (let n = 0; n < 16000 && spots.length < 2600; n++) {
    const [x, z] = [(rnd() - 0.5) * 15, -15 + rnd() * 24];
    const keep = free(x, z) * Math.max(0, wave(x, z) - 0.27) * 2;
    if (rnd() < keep) spots.push([x, z, 0.45 + rnd() * 0.65]);
  }
  const grass = new MeshLambertMaterial({vertexColors: true, side: DoubleSide});
  const o = new Object3D();
  const tint = new Color();
  for (let v = 0; v < 3; v++) {
    const mine = spots.filter((_, i) => i % 3 === v);
    const m = new InstancedMesh(tuft(), grass, mine.length);
    mine.forEach(([x, z, s], i) => {
      o.position.set(x, -0.01, z);
      o.rotation.set(0, rnd() * Math.PI * 2, 0);
      o.scale.setScalar(s);
      o.updateMatrix();
      m.setMatrixAt(i, o.matrix);
      const k = 1.2 + rnd() * 0.5;
      m.setColorAt(i, tint.setRGB(k * (0.98 + rnd() * 0.2), k, k * 0.85));
    });
    m.castShadow = m.receiveShadow = true;
    m.frustumCulled = false;
    root.add(m);
  }
  const stones: [number, number, number][] = [];
  for (let n = 0; n < 3000 && stones.length < 260; n++) {
    const [x, z] = [(rnd() - 0.5) * 15, -14 + rnd() * 23];
    if (rnd() < 0.15 + 0.6 * free(x, z)) stones.push([x, z, 0.018 + rnd() ** 3 * 0.075]);
  }
  const g = new IcosahedronGeometry(1, 2);
  const p = g.getAttribute('position');
  for (let i = 0; i < p.count; i++) {
    const [x, y, z] = [p.getX(i), p.getY(i), p.getZ(i)];
    const k = 1 + 0.13 * Math.sin(x * 4.1 + 1) * Math.cos(z * 3.7) + 0.08 * Math.sin(y * 6.3 + x * 2);
    p.setXYZ(i, x * k, y * k, z * k);
  }
  g.computeVertexNormals();
  const pebbles = new InstancedMesh(g, new MeshStandardMaterial({color: '#FFFFFF', roughness: 0.7}), stones.length);
  stones.forEach(([x, z, s], i) => {
    o.position.set(x, s * 0.25, z);
    o.rotation.set(rnd() * 0.5, rnd() * 6.28, rnd() * 0.5);
    o.scale.set(s * (1 + rnd() * 0.5), s * (0.6 + rnd() * 0.25), s);
    o.updateMatrix();
    pebbles.setMatrixAt(i, o.matrix);
    const k = 0.42 + rnd() * 0.36;
    pebbles.setColorAt(i, tint.setRGB(k, k * 0.93, k * 0.84));
  });
  pebbles.castShadow = pebbles.receiveShadow = true;
  pebbles.frustumCulled = false;
  root.add(pebbles);
  return root;
};
