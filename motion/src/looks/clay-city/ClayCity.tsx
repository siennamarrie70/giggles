// Look 1, Clay City: an endless matte grey clay city seen from a drone, where one block turns gold. The camera makes
// one steady arc round the block at a low oblique angle (fastest at frame one, pushing in, easing to rest). At about
// 1 s the block's buildings push up out of the streets with a small overshoot, a bright line runs up their walls and
// turns them gold, their edges and kerb light, the gold spills onto the street and the block swells once; then a
// made-up name lights up letter by letter in glowing gold above the roof, with a small tracked line under it. Low sun,
// long soft shadows, haze, strong tilt-shift. The last 20 frames hold completely still.
//
// Slots: name (lowercased), line (caps), seed (another city).
// Beats: `rise` (the block pushes up, on its word), `name` (the letters start; default 22 frames after).
import {Line} from '@react-three/drei';
import {Bloom, EffectComposer, TiltShift2} from '@react-three/postprocessing';
import {ThreeCanvas} from '@remotion/three';
import React, {useMemo} from 'react';
import {AbsoluteFill, CalculateMetadataFunction, useCurrentFrame} from 'remotion';
import {
  AdditiveBlending, BoxGeometry, CanvasTexture, Color, InstancedMesh, Matrix4, MeshStandardMaterial, Object3D,
  SphereGeometry, Vector3,
} from 'three';
import {Orbit, OrbitCamera, STAGE, project} from '../../kit/camera';
import {Captions, planCaptions} from '../../kit/captions';
import {clamp, mix} from '../../kit/ease';
import {loadFamilies, useFonts} from '../../kit/fonts';
import {boxAt, textProblems} from '../../kit/layout';
import {measureText} from '../../kit/measure';
import {through} from '../../kit/path';
import {seeded, seedOf} from '../../kit/random';
import {FPS, H, HOLD_AT_END, SAFE, W} from '../../kit/safe';
import {Plan, ShotProps, TextBox} from '../../kit/shot';
import {springAt} from '../../kit/spring';

const C = {
  roof: '#D2D2D1',
  pavement: '#8B8C8E',
  street: '#646668',
  lane: '#B4B6B8',
  park: '#989E95',
  tree: '#A7ACA4',
  haze: '#C3C5C7',
  gold: '#F9CB21',
  goldHot: '#FFF1B8',
  caption: '#FFFFFF',
};
const PALETTE = Object.values(C).concat(['#FFFFFF']);
const NAME_FONT = {family: 'Sora', weight: 800, size: 124, tracking: -0.02};
const LINE_FONT = {family: 'Montserrat', weight: 700, size: 36, tracking: 0.2};
const STILL = 20;
const CAPTION_Y = 1345;
const BLOCK_Y = 1080; // where the gold block sits on the frame at the end
const NAME_GAP = 150; // px from the main roof up to the name's middle
const LINE_GAP = 92; // px from the name's middle down to the small line's
const FOV = 28;

// --- the city ------------------------------------------------------------------------------------------------------

const BW = 5; // a block across x
const BD = 3.6; // ... and along z
const STREET = 0.9;
const AVENUE = 1.7;
const NX = 9; // blocks each way from the gold one
const NZ = 12;

type Box = {x: number; z: number; w: number; d: number; h: number; y?: number};
type Lot = Box & {h1: number; delay: number; top?: {w: number; d: number; h: number}};

/** Block edges along one axis: block k spans [at(k) - size/2, at(k) + size/2]; avenues every `every` streets. */
const axis = (n: number, size: number, every: number) => {
  const centres = new Map<number, number>();
  centres.set(0, 0);
  for (let k = 1; k <= n; k++) {
    const gapUp = (k % every === 0 ? AVENUE : STREET) + size;
    const gapDown = ((k - 1) % every === 0 && k > 1 ? AVENUE : STREET) + size;
    centres.set(k, centres.get(k - 1)! + gapUp);
    centres.set(-k, centres.get(-(k - 1))! - gapDown);
  }
  return centres;
};

const cityOf = (seed: number) => {
  const rnd = seeded(seed);
  const xs = axis(NX, BW, 4);
  const zs = axis(NZ, BD, 5);
  const buildings: Box[] = [];
  const pavements: Box[] = [];
  const parks: Box[] = [];
  const trees: {x: number; z: number; r: number}[] = [];
  const lanes: Box[] = [];
  const far = new Vector3(6, 0, -46); // a taller cluster off in the haze
  for (let i = -NX; i <= NX; i++)
    for (let j = -NZ; j <= NZ; j++) {
      const cx = xs.get(i)!;
      const cz = zs.get(j)!;
      if (i === 0 && j === 0) {
        pavements.push({x: cx, z: cz, w: BW + 0.3, d: BD + 0.3, h: 0.05});
        continue;
      }
      const near = Math.abs(i) + Math.abs(j) <= 1;
      if (!near && rnd() < 0.06) {
        parks.push({x: cx, z: cz, w: BW + 0.3, d: BD + 0.3, h: 0.05});
        const n = 9 + Math.floor(rnd() * 8);
        for (let t = 0; t < n; t++) trees.push({x: cx + (rnd() - 0.5) * (BW - 0.6), z: cz + (rnd() - 0.5) * (BD - 0.6), r: 0.22 + rnd() * 0.16});
        continue;
      }
      pavements.push({x: cx, z: cz, w: BW + 0.3, d: BD + 0.3, h: 0.05});
      const dist = Math.hypot(cx - far.x, cz - far.z);
      const tall = 1 + 2.4 * Math.exp(-((dist / 14) ** 2));
      const nx = 2 + Math.floor(rnd() * 3);
      const nz = 2 + Math.floor(rnd() * 2);
      const cuts = (n: number, size: number) => {
        const c = [0];
        for (let k = 1; k < n; k++) c.push((k / n + (rnd() - 0.5) * 0.18) * size);
        c.push(size);
        return c;
      };
      const ex = cuts(nx, BW);
      const ez = cuts(nz, BD);
      for (let a = 0; a < nx; a++)
        for (let b = 0; b < nz; b++) {
          if (rnd() < 0.07) continue; // a courtyard
          const inset = 0.09 + rnd() * 0.08;
          const x0 = cx - BW / 2 + ex[a] + inset;
          const x1 = cx - BW / 2 + ex[a + 1] - inset;
          const z0 = cz - BD / 2 + ez[b] + inset;
          const z1 = cz - BD / 2 + ez[b + 1] - inset;
          const h = (0.32 + rnd() ** 2 * 1.5) * tall;
          buildings.push({x: (x0 + x1) / 2, z: (z0 + z1) / 2, w: x1 - x0, d: z1 - z0, h});
          if (rnd() < 0.35) {
            const k = 0.5 + rnd() * 0.25;
            buildings.push({x: (x0 + x1) / 2 + (rnd() - 0.5) * 0.2, z: (z0 + z1) / 2, w: (x1 - x0) * k, d: (z1 - z0) * k, h: 0.25 + rnd() * 0.6, y: h});
          }
        }
    }
  // dashed lane lines down the middle of the avenues
  const span = (m: Map<number, number>) => [Math.min(...m.values()), Math.max(...m.values())];
  const [zA, zB] = span(zs);
  const [xA, xB] = span(xs);
  for (let i = -NX; i < NX; i++) {
    if ((i + 1) % 4 !== 0) continue;
    const x = (xs.get(i)! + xs.get(i + 1)!) / 2;
    for (let z = zA; z < zB; z += 1.1) lanes.push({x, z, w: 0.06, d: 0.55, h: 0.012});
  }
  for (let j = -NZ; j < NZ; j++) {
    if ((j + 1) % 5 !== 0) continue;
    const z = (zs.get(j)! + zs.get(j + 1)!) / 2;
    for (let x = xA; x < xB; x += 1.1) lanes.push({x, z, w: 0.55, d: 0.06, h: 0.012});
  }
  // the gold block: a main building well clear of its neighbours, ringed by lower ones (all ordinary until it rises)
  const lots: Lot[] = [];
  const ring: [number, number, number, number][] = [
    [-1.75, -1.15, 1.25, 1.0], [0, -1.2, 1.9, 0.9], [1.75, -1.15, 1.25, 1.0],
    [-1.8, 0.05, 1.1, 1.15], [1.8, 0.05, 1.1, 1.15],
    [-1.75, 1.2, 1.25, 0.95], [0, 1.25, 1.9, 0.85], [1.75, 1.2, 1.25, 0.95],
  ];
  ring.forEach(([x, z, w, d], k) => {
    const h0 = 0.5 + rnd() * 0.5;
    lots.push({x, z, w, d, h: h0, h1: 0.95 + rnd() * 0.55, delay: 2 + (k % 3)});
  });
  lots.push({x: 0, z: 0.02, w: 2.0, d: 1.3, h: 0.9, h1: 2.5, delay: 0, top: {w: 1.15, d: 0.8, h: 0.5}});
  return {buildings, pavements, parks, trees, lanes, lots};
};
type City = ReturnType<typeof cityOf>;

// --- timing and camera ---------------------------------------------------------------------------------------------

type Slots = {name?: string; line?: string; seed?: number};
const slotsOf = (p: ShotProps): Slots => p.slots as Slots;
const restOf = (p: ShotProps): number => p.frames - (p.last ? HOLD_AT_END : STILL);
const LINE_UP = 16; // frames the bright line takes to run up the walls
const LETTER = 2.5; // frames between letters (quicker, down to LETTER_MIN, when the name's word comes late)
const LETTER_MIN = 1.2;

const timesOf = (props: ShotProps) => {
  const problems: string[] = [];
  const restAt = restOf(props);
  const rise = typeof props.beats.rise === 'number' ? props.beats.rise : 30;
  if (typeof props.beats.rise !== 'number') problems.push('beat "rise" (the block pushes up) is missing');
  const name = typeof props.beats.name === 'number' ? props.beats.name : rise + 22;
  const s = slotsOf(props);
  const letters = (s.name ?? '').length;
  const letter = Math.max(LETTER_MIN, Math.min(LETTER, (restAt - 18 - name) / Math.max(1, letters)));
  const lineAt = name + letters * letter + 4;
  if (name < rise + LINE_UP) problems.push('the name lights before the block has turned gold');
  if (lineAt + 14 > restAt) problems.push(`the name is still lighting up at the hold (frame ${restAt})`);
  return {rise, name, letter, lineAt, restAt, problems};
};

const START: Orbit = {target: [0, 0, 0], radius: 52, azimuth: -34, elevation: 36, fov: FOV};
const FINAL: Orbit = {target: [0, 0, 0], radius: 40, azimuth: 8, elevation: 36, fov: FOV};

const cameraOf = (restAt: number, lift: number) => {
  const az = through([{frame: 0, value: START.azimuth, slope: (1.7 * (FINAL.azimuth - START.azimuth)) / restAt}, {frame: restAt, value: FINAL.azimuth, slope: 0}]);
  const r = through([{frame: 0, value: START.radius, slope: (1.4 * (FINAL.radius - START.radius)) / restAt}, {frame: restAt, value: FINAL.radius, slope: 0}]);
  return (f: number): Orbit => {
    const g = Math.min(f, restAt);
    return {...FINAL, target: [0, lift, 0], azimuth: az(g), radius: r(g)};
  };
};

/** How high to aim above the block so it sits at BLOCK_Y at the end. */
const liftOf = () => {
  let lift = 0;
  for (let i = 0; i < 40; i++) {
    const [, y] = project([0, 0.8, 0], {...FINAL, target: [0, lift, 0]});
    lift -= (y - BLOCK_Y) / 60; // aiming lower lifts the block up the frame
  }
  return lift;
};

const fitName = (text: string) => {
  let size = NAME_FONT.size;
  while (size > 72 && measureText(text, {...NAME_FONT, size}) > SAFE.x1 - SAFE.x0 - 20) size -= 2;
  return {...NAME_FONT, size};
};

const nameSpot = (orbit: Orbit, mainTop: number): [number, number] => {
  const [x, y] = project([0, mainTop, 0], orbit);
  return [x, y - NAME_GAP];
};

export const planClayCity = async (props: ShotProps): Promise<Plan> => {
  await loadFamilies(['Sora', 'Montserrat']);
  const s = slotsOf(props);
  const t = timesOf(props);
  const problems = [...t.problems];
  const name = (s.name ?? '').toLowerCase();
  const line = (s.line ?? '').toUpperCase();
  if (!name) problems.push('the name is empty');
  const nf = fitName(name);
  if (measureText(name, nf) > SAFE.x1 - SAFE.x0) problems.push(`the name "${name}" is too long for the frame`);
  const city = cityOf(seedOf(`clay-city|${s.seed ?? 0}`));
  const main = city.lots[city.lots.length - 1];
  const mainTop = main.h1 + (main.top?.h ?? 0);
  const cam = cameraOf(t.restAt, liftOf());
  const end = cam(t.restAt);
  const [nx, ny] = nameSpot(end, mainTop);
  const cap = planCaptions(props.captions, CAPTION_Y);
  const texts: TextBox[] = [...cap.boxes];
  texts.push({id: 'name', text: name, box: boxAt(nx, ny, measureText(name, nf), nf.size, 'center', 1.0), from: t.name, to: props.frames, size: nf.size});
  if (line) texts.push({id: 'line', text: line, box: boxAt(nx, ny + LINE_GAP, measureText(line, LINE_FONT), LINE_FONT.size, 'center'), from: t.lineAt, to: props.frames, size: LINE_FONT.size});
  const [bx, by] = project([0, 0.8, 0], end);
  if (bx < STAGE.x0 || bx > STAGE.x1 || by < STAGE.y0 || by > STAGE.y1) problems.push(`the gold block is off the stage (${Math.round(bx)}, ${Math.round(by)})`);
  return {
    look: 'clay-city',
    frames: props.frames,
    beats: {...props.beats, rise: t.rise, name: t.name, 'line lights': Math.round(t.lineAt)},
    restAt: t.restAt,
    texts,
    captions: cap.layouts,
    palette: PALETTE,
    anchors: [{id: 'gold block', frame: t.restAt, x: Math.round(bx), y: Math.round(by)}],
    problems: [...problems, ...cap.problems, ...textProblems(texts)],
  };
};

export const clayCityMetadata: CalculateMetadataFunction<ShotProps> = async ({props}) => {
  const plan = await planClayCity(props);
  return {durationInFrames: props.frames, props: {...props, plan}};
};

// --- the scene -----------------------------------------------------------------------------------------------------

const unitBox = (() => {
  let g: BoxGeometry | null = null;
  return () => {
    if (!g) {
      g = new BoxGeometry(1, 1, 1);
      g.translate(0, 0.5, 0); // its base on the ground
    }
    return g;
  };
})();

const Boxes: React.FC<{boxes: Box[]; color: string; shadows?: boolean}> = ({boxes, color, shadows = true}) => {
  const mesh = useMemo(() => {
    const m = new InstancedMesh(unitBox(), new MeshStandardMaterial({color, roughness: 1, metalness: 0}), boxes.length);
    const o = new Object3D();
    boxes.forEach((b, i) => {
      o.position.set(b.x, b.y ?? 0, b.z);
      o.scale.set(b.w, b.h, b.d);
      o.updateMatrix();
      m.setMatrixAt(i, o.matrix);
    });
    m.instanceMatrix.needsUpdate = true;
    m.castShadow = shadows;
    m.receiveShadow = true;
    return m;
  }, [boxes, color, shadows]);
  return <primitive object={mesh} />;
};

const Trees: React.FC<{trees: City['trees']}> = ({trees}) => {
  const mesh = useMemo(() => {
    const m = new InstancedMesh(new SphereGeometry(1, 16, 12), new MeshStandardMaterial({color: C.tree, roughness: 1}), trees.length);
    const mat = new Matrix4();
    trees.forEach((t, i) => m.setMatrixAt(i, mat.compose(new Vector3(t.x, t.r * 0.95 + 0.05, t.z), new Object3D().quaternion, new Vector3(t.r, t.r, t.r))));
    m.instanceMatrix.needsUpdate = true;
    m.castShadow = true;
    m.receiveShadow = true;
    return m;
  }, [trees]);
  return <primitive object={mesh} />;
};

/** Grey clay that turns gold below `line` (world height), with a bright band just under the line as it runs up. */
const goldMaterial = () => {
  const m = new MeshStandardMaterial({color: C.roof, roughness: 1, metalness: 0});
  const u = {uLine: {value: -1}, uGold: {value: new Color(C.gold)}, uHot: {value: new Color(C.goldHot)}};
  m.onBeforeCompile = (sh) => {
    Object.assign(sh.uniforms, u);
    sh.vertexShader = sh.vertexShader
      .replace('#include <common>', '#include <common>\nvarying float vWorldY;')
      .replace('#include <begin_vertex>', '#include <begin_vertex>\nvWorldY = (modelMatrix * vec4(transformed, 1.0)).y;');
    sh.fragmentShader = sh.fragmentShader
      .replace('#include <common>', '#include <common>\nvarying float vWorldY;\nuniform float uLine;\nuniform vec3 uGold;\nuniform vec3 uHot;')
      .replace('#include <color_fragment>', '#include <color_fragment>\nfloat gold = step(vWorldY, uLine);\ndiffuseColor.rgb = mix(diffuseColor.rgb, uGold, gold);')
      .replace(
        '#include <emissivemap_fragment>',
        '#include <emissivemap_fragment>\nfloat band = gold * (1.0 - smoothstep(0.0, 0.16, uLine - vWorldY));\ntotalEmissiveRadiance += uGold * gold * 0.42 + uHot * band * 2.6;',
      );
  };
  m.customProgramCacheKey = () => 'clay-gold';
  return {m, u};
};

const HOT = new Color(C.gold).multiplyScalar(3.2); // above 1: only this blooms
const KERB = new Color(C.gold).multiplyScalar(2.4);

/** A box's edges up to the line: verticals grow with it, a ring of edges lights when it passes. */
const edgesOf = (x: number, z: number, w: number, d: number, y0: number, h: number, line: number): Vector3[] => {
  const out: Vector3[] = [];
  if (line <= y0) return out;
  const xs = [x - w / 2, x + w / 2];
  const zs = [z - d / 2, z + d / 2];
  const top = Math.min(line, y0 + h);
  for (const a of xs) for (const b of zs) out.push(new Vector3(a, y0, b), new Vector3(a, top, b));
  const ring = (y: number) => {
    const c = [new Vector3(xs[0], y, zs[0]), new Vector3(xs[1], y, zs[0]), new Vector3(xs[1], y, zs[1]), new Vector3(xs[0], y, zs[1])];
    for (let k = 0; k < 4; k++) out.push(c[k], c[(k + 1) % 4]);
  };
  ring(y0 + 0.01);
  if (line >= y0 + h) ring(y0 + h);
  return out;
};

let spillTex: CanvasTexture | null = null;
const spill = () => {
  if (spillTex) return spillTex;
  const c = document.createElement('canvas');
  c.width = c.height = 256;
  const g = c.getContext('2d')!;
  const grad = g.createRadialGradient(128, 128, 30, 128, 128, 128);
  grad.addColorStop(0, 'rgba(249,203,33,0.85)');
  grad.addColorStop(0.45, 'rgba(249,203,33,0.35)');
  grad.addColorStop(1, 'rgba(249,203,33,0)');
  g.fillStyle = grad;
  g.fillRect(0, 0, 256, 256);
  spillTex = new CanvasTexture(c);
  return spillTex;
};

const Hero: React.FC<{city: City; frame: number; rise: number}> = ({city, frame, rise}) => {
  const mats = useMemo(() => city.lots.map(() => goldMaterial()), [city]);
  const hs = city.lots.map((l) => mix(l.h, l.h1, springAt(frame, rise + l.delay, FPS, 'pop')));
  const tallest = Math.max(...city.lots.map((l) => l.h1 + (l.top?.h ?? 0)));
  const line = frame < rise + 3 ? -1 : ((frame - rise - 3) / LINE_UP) * (tallest + 0.4);
  mats.forEach(({u}) => (u.uLine.value = line));
  const done = rise + 3 + LINE_UP;
  const t = (frame - done) / 4;
  const swell = frame >= done ? 0.035 * t * Math.exp(1 - t) : 0;
  const lit = clamp(line / 0.3);
  const spread = Math.max(0, springAt(frame, rise + 4, FPS, 'soft'));
  const edges: Vector3[] = [];
  city.lots.forEach((l, i) => {
    edges.push(...edgesOf(l.x, l.z, l.w, l.d, 0, hs[i], line));
    if (l.top) edges.push(...edgesOf(l.x, l.z, l.top.w, l.top.d, hs[i], l.top.h, line));
  });
  const kerb = [[-1, -1], [1, -1], [1, 1], [-1, 1], [-1, -1]].map(([a, b]) => new Vector3((a * (BW + 0.3)) / 2, 0.07, (b * (BD + 0.3)) / 2));
  return (
    <group scale={[1 + swell, 1, 1 + swell]}>
      {city.lots.map((l, i) => (
        <React.Fragment key={i}>
          <mesh geometry={unitBox()} material={mats[i].m} position={[l.x, 0, l.z]} scale={[l.w, hs[i], l.d]} castShadow receiveShadow />
          {l.top && <mesh geometry={unitBox()} material={mats[i].m} position={[l.x, hs[i], l.z]} scale={[l.top.w, l.top.h, l.top.d]} castShadow receiveShadow />}
        </React.Fragment>
      ))}
      {edges.length > 1 && <Line points={edges} segments color={HOT} lineWidth={2.2} toneMapped={false} />}
      {lit > 0 && <Line points={kerb} color={KERB} lineWidth={2.6} toneMapped={false} />}
      {spread > 0.001 && (
        <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.06, 0]} scale={[(BW + 4.5) * spread, (BD + 4.5) * spread, 1]}>
          <planeGeometry args={[1, 1]} />
          <meshBasicMaterial map={spill()} transparent depthWrite={false} blending={AdditiveBlending} toneMapped={false} opacity={0.55} />
        </mesh>
      )}
      {spread > 0.001 && <pointLight position={[0, 1.6, 0]} color={C.gold} intensity={14 * spread} distance={11} decay={1.6} />}
    </group>
  );
};

/** The sun's shadow follows the camera's target, so shadows stay sharp where the eye is. */
const SUN_DIR = new Vector3(0.82, 0.42, 0.38).normalize();
const Sun: React.FC = () => (
  <directionalLight
    position={SUN_DIR.clone().multiplyScalar(60).toArray()}
    intensity={2.4}
    castShadow
    shadow-mapSize={[4096, 4096]}
    shadow-radius={5}
    shadow-blurSamples={12}
    shadow-bias={-0.0006}
    shadow-camera-left={-46}
    shadow-camera-right={46}
    shadow-camera-top={46}
    shadow-camera-bottom={-46}
    shadow-camera-near={1}
    shadow-camera-far={160}
  />
);

const Scene: React.FC<{city: City; orbit: Orbit; frame: number; rise: number}> = ({city, orbit, frame, rise}) => (
  <>
    <OrbitCamera orbit={orbit} />
    <color attach="background" args={[C.haze]} />
    <fog attach="fog" args={[C.haze, 46, 118]} />
    <hemisphereLight args={['#E9EDF2', '#6F7276', 1.15]} />
    <Sun />
    <mesh rotation={[-Math.PI / 2, 0, 0]} receiveShadow>
      <planeGeometry args={[400, 400]} />
      <meshStandardMaterial color={C.street} roughness={1} />
    </mesh>
    <Boxes boxes={city.pavements} color={C.pavement} shadows={false} />
    <Boxes boxes={city.parks} color={C.park} shadows={false} />
    <Boxes boxes={city.lanes} color={C.lane} shadows={false} />
    <Boxes boxes={city.buildings} color={C.roof} />
    <Trees trees={city.trees} />
    <Hero city={city} frame={frame} rise={rise} />
  </>
);

/** Tilt-shift: sharp in a band through the block, soft near and far. */
const Lens: React.FC<{focusY: number}> = ({focusY}) => {
  const y = 1 - focusY / H;
  return (
    <EffectComposer multisampling={4}>
      <Bloom mipmapBlur luminanceThreshold={1} luminanceSmoothing={0.2} intensity={1.1} radius={0.62} />
      <TiltShift2 blur={0.13} taper={0.2} start={[0, y]} end={[1, y]} samples={12} direction={[1, 0]} />
      <TiltShift2 blur={0.13} taper={0.2} start={[0, y]} end={[1, y]} samples={12} direction={[0, 1]} />
    </EffectComposer>
  );
};

const Name: React.FC<{x: number; y: number; name: string; line: string; frame: number; at: number; letter: number; lineAt: number}> = ({x, y, name, line, frame, at, letter, lineAt}) => {
  const nf = fitName(name);
  const glow = '0 0 10px rgba(249,203,33,0.95), 0 0 26px rgba(249,203,33,0.6), 0 3px 20px rgba(24,18,0,0.5)';
  const hot = new Color(C.goldHot);
  const gold = new Color(C.gold);
  return (
    <>
      <div style={{position: 'absolute', left: x - 540, width: 1080, top: y - nf.size * 0.5, height: nf.size, display: 'flex', justifyContent: 'center', alignItems: 'center', whiteSpace: 'pre'}}>
        {name.split('').map((ch, i) => {
          const t0 = at + i * letter;
          if (frame < t0) return <span key={i} style={{fontFamily: `"${nf.family}"`, fontWeight: nf.weight, fontSize: nf.size, letterSpacing: `${nf.tracking}em`, color: 'transparent'}}>{ch}</span>;
          const s = springAt(frame, t0, FPS, 'snap');
          const strike = clamp((frame - t0) / 6);
          const c = hot.clone().lerp(gold, strike);
          return (
            <span
              key={i}
              style={{
                display: 'inline-block', fontFamily: `"${nf.family}"`, fontWeight: nf.weight, fontSize: nf.size, lineHeight: 1,
                letterSpacing: `${nf.tracking}em`, color: `#${c.getHexString()}`, textShadow: glow,
                transform: `translateY(${(1 - s) * 46}px)`,
              }}
            >
              {ch}
            </span>
          );
        })}
      </div>
      {line && frame >= lineAt && (
        <div
          style={{
            position: 'absolute', left: x - 540, width: 1080, top: y + LINE_GAP - LINE_FONT.size * 0.6, textAlign: 'center', whiteSpace: 'pre',
            fontFamily: `"${LINE_FONT.family}"`, fontWeight: LINE_FONT.weight, fontSize: LINE_FONT.size, lineHeight: `${LINE_FONT.size * 1.2}px`,
            letterSpacing: `${LINE_FONT.tracking}em`, color: '#FFFFFF', textShadow: '0 0 3px rgba(18,14,4,0.95), 0 0 10px rgba(18,14,4,0.85), 0 0 22px rgba(18,14,4,0.7)',
            transform: `translateY(${(1 - springAt(frame, lineAt, FPS, 'snap')) * 14}px)`,
          }}
        >
          {line}
        </div>
      )}
    </>
  );
};

export const ClayCity: React.FC<ShotProps> = (props) => {
  const ready = useFonts(['Sora', 'Montserrat']);
  const frame = useCurrentFrame();
  const s = slotsOf(props);
  const t = useMemo(() => timesOf(props), [props, ready]);
  const city = useMemo(() => cityOf(seedOf(`clay-city|${s.seed ?? 0}`)), [s.seed]);
  const cam = useMemo(() => cameraOf(t.restAt, liftOf()), [t.restAt]);
  if (!ready || !props.plan) return <AbsoluteFill style={{backgroundColor: C.haze}} />;
  const f = Math.min(frame, t.restAt);
  const orbit = cam(f);
  const main = city.lots[city.lots.length - 1];
  const [nx, ny] = nameSpot(orbit, main.h1 + (main.top?.h ?? 0));
  const [, by] = project([0, 0.8, 0], orbit);
  return (
    <AbsoluteFill style={{backgroundColor: C.haze}}>
      <ThreeCanvas width={W} height={H} dpr={1} flat shadows="variance" gl={{antialias: false}}>
        <Scene city={city} orbit={orbit} frame={f} rise={t.rise} />
        <Lens focusY={by - 60} />
      </ThreeCanvas>
      {f >= t.name && <Name x={nx} y={ny} name={(s.name ?? '').toLowerCase()} line={(s.line ?? '').toUpperCase()} frame={f} at={t.name} letter={t.letter} lineAt={t.lineAt} />}
      <Captions layouts={props.plan.captions} ink="light" accent={C.gold} />
    </AbsoluteFill>
  );
};

export const CLAY_DEFAULT: ShotProps = {
  id: 'clay-default',
  frames: 150,
  beats: {rise: 30},
  captions: [],
  last: false,
  slots: {name: 'northwind', line: 'Headquarters'},
};
