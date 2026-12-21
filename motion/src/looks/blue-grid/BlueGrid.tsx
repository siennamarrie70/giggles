// Look 8, Blue Grid: how a machine works. A matte white clay model with its front quarter cut away turns slowly on a
// deep blue engineering grid, the title in place. On its word, glowing orange flow lines pour in with bright tips and
// run through it; where it's squeezed or burned they turn red, the core flares from inside and a hot jet leaves. Pulses
// travel along every line. Then three callouts land one after another: a dot on the part, a hairline drawn to a rule,
// the word springing up onto it. The orbit, the blades and the flow ease to a stop together. Nothing flies apart.
//
// Slots: machine (machines.ts), title, parts [{at, word}] x1-3.
// Beats: `flow` (the lines pour in, on its word), `hot` (the core flares; default 22 frames on), `part1` ... `part3`
// (each callout; default 12 frames after `hot`, then 9 apart).
import {Bloom, EffectComposer} from '@react-three/postprocessing';
import {ThreeCanvas} from '@remotion/three';
import React, {useMemo} from 'react';
import {AbsoluteFill, CalculateMetadataFunction, useCurrentFrame} from 'remotion';
import {
  BoxGeometry, BufferGeometry, CatmullRomCurve3, Color, CylinderGeometry, DoubleSide, Float32BufferAttribute, InstancedMesh, MeshStandardMaterial, Object3D, ShaderMaterial, TubeGeometry, Vector3,
} from 'three';
import {Orbit, OrbitCamera, project} from '../../kit/camera';
import {Captions, planCaptions} from '../../kit/captions';
import {clamp, easeInOutSine, easeOutCubic, mix} from '../../kit/ease';
import {loadFamilies, useFonts} from '../../kit/fonts';
import {boxAt, textProblems} from '../../kit/layout';
import {fitLines, measureText} from '../../kit/measure';
import {H, HOLD_AT_END, SAFE, W} from '../../kit/safe';
import {Plan, ShotProps, TextBox} from '../../kit/shot';
import {C, CalloutLayer, Callout, flowMaterial, haloMaterial, PALETTE, sheetOf, TITLE, TITLE_TOP, TitleLayer, WORD} from './stage';
import {BlueWorld, isScene, planWorld} from './World';
import {CUT, Machine, MACHINES, P2, Ring, cutFace, revolve, toWorld} from './machines';

const STILL = 30;
const CAPTION_Y = 1368;
const FOV = 26;

type Slots = {machine?: string; title?: string; parts?: {at: string; word: string}[]};
const slotsOf = (p: ShotProps): Slots => p.slots as Slots;
const machineOf = (s: Slots): Machine => (MACHINES[s.machine ?? 'jet'] ?? MACHINES.jet)();

// --- timing -----------------------------------------------------------------------------------------------------------

const POUR = 30; // frames a line takes to run from its start to its end

const timesOf = (props: ShotProps) => {
  const problems: string[] = [];
  const s = slotsOf(props);
  const b = props.beats;
  const restAt = props.frames - (props.last ? HOLD_AT_END : Math.min(STILL, 22));
  const flow = typeof b.flow === 'number' ? b.flow : 30;
  if (typeof b.flow !== 'number') problems.push('beat "flow" (the lines pour in) is missing');
  const hot = typeof b.hot === 'number' ? b.hot : flow + 22;
  const parts: number[] = [];
  (s.parts ?? []).slice(0, 3).forEach((_, k) => parts.push(typeof b[`part${k + 1}`] === 'number' ? b[`part${k + 1}`] : k ? parts[k - 1] + 9 : hot + 12));
  if (hot < flow + 10) problems.push('the core flares before the flow has reached it');
  if (parts.length && parts[parts.length - 1] + 18 > restAt) problems.push(`the last callout is still landing at the hold (frame ${restAt})`);
  return {flow, hot, parts, restAt, problems};
};
type Times = ReturnType<typeof timesOf>;

/** How fast things run at frame f (0-1): idling, spinning up with the flow, easing to a stop at the hold. */
const speedAt = (f: number, t: Times): number => {
  const up = mix(0.1, 1, easeInOutSine(clamp((f - t.flow) / 22)));
  return up * (1 - easeInOutSine(clamp((f - (t.restAt - 34)) / 34)));
};
/** How far they've run by frame f. */
const runAt = (f: number, t: Times): number => {
  let sum = 0;
  for (let k = 0; k < Math.floor(f); k++) sum += speedAt(k, t);
  return sum;
};

const orbitOf = (m: Machine, t: Times) => {
  const v = m.view;
  const radius = (H / 2 / Math.tan((FOV * Math.PI) / 360)) / (W / v.size);
  return (f: number): Orbit => {
    const q = easeOutCubic(clamp((f + 6) / (t.restAt + 6)));
    return {
      target: m.axis === 'x' ? [v.centre, 0, 0] : [0, v.centre, 0], radius: radius * mix(1.05, 1, q), azimuth: v.azimuth - mix(13, 0, q), elevation: v.elevation, fov: FOV, middle: v.middle, near: 2, far: 120,
    };
  };
};

// --- callouts ---------------------------------------------------------------------------------------------------------

const calloutsOf = (s: Slots, m: Machine, o: Orbit): Callout[] =>
  (s.parts ?? []).slice(0, 3).flatMap((p): Callout[] => {
    const part = m.parts[p.at];
    if (!part) return [];
    const word = p.word.toUpperCase();
    const width = measureText(word, WORD) - WORD.size * (WORD.tracking ?? 0);
    const [x, y] = project(toWorld(m.axis, part.at), o);
    if (!part.y) { // straight out to the side
      const textX = part.left ? SAFE.x0 : SAFE.x1 - width;
      return [{dot: [x, y], ruleY: y, x0: part.left ? textX : x, x1: part.left ? x : SAFE.x1, textX, textY: y - 34, width, word, up: true}];
    }
    const len = Math.max(width + 12, 150);
    const [x0, x1] = part.left ? [x - len, x] : [x, x + len];
    const shift = part.left ? Math.max(0, SAFE.x0 - x0) : Math.min(0, SAFE.x1 - x1);
    const textX = part.left ? Math.max(SAFE.x0, x0) : Math.min(x0, SAFE.x1 - width);
    return [{dot: [x, y], ruleY: part.y, x0: part.left ? x0 + shift : Math.min(x0, textX), x1: part.left ? x1 : Math.max(x0, x1 + shift), textX, textY: part.up ? part.y - 34 : part.y + 36, width, word, up: part.up}];
  });

const titleOf = (s: Slots) => {
  const words = (s.title ?? '').split(/\s+/).filter(Boolean);
  if (!words.length) return null;
  return {...fitLines(words, TITLE, SAFE.x1 - SAFE.x0, 2, 54), words};
};

export const planBlueGrid = async (props: ShotProps): Promise<Plan> => {
  await loadFamilies(['Montserrat']);
  const s = slotsOf(props);
  const t = timesOf(props);
  const problems = [...t.problems];
  if (!MACHINES[s.machine ?? '']) problems.push(`there's no machine "${s.machine}" (it can open ${Object.keys(MACHINES).join(', ')})`);
  const m = machineOf(s);
  const o = orbitOf(m, t)(t.restAt);
  const cap = planCaptions(props.captions, CAPTION_Y);
  const texts: TextBox[] = [...cap.boxes];
  const title = titleOf(s);
  if (title) {
    if (!title.fits) problems.push(`the title "${s.title}" is too long`);
    title.lines.forEach((idx, n) => {
      const lh = title.size * 1.14;
      texts.push({id: `title ${n + 1}`, text: idx.map((i) => title.words[i]).join(' '), box: [SAFE.x0, Math.round(TITLE_TOP + n * lh), Math.round(SAFE.x0 + title.widths[n]), Math.round(TITLE_TOP + (n + 1) * lh)], from: 0, to: props.frames, size: title.size});
    });
  }
  (s.parts ?? []).forEach((p) => {
    if (!m.parts[p.at]) problems.push(`there's no part "${p.at}" on it (it has ${Object.keys(m.parts).join(', ')})`);
  });
  if ((s.parts ?? []).length > 3) problems.push('more than three callouts crowd the machine');
  const calls = calloutsOf(s, m, o);
  calls.forEach((c, k) => texts.push({id: `callout ${k + 1}`, text: c.word, box: boxAt(c.textX, c.textY, c.width, WORD.size, 'left', 1.15), from: t.parts[k] + 8, to: props.frames, size: WORD.size}));
  for (let i = 0; i < calls.length; i++) for (let j = i + 1; j < calls.length; j++) {
    const [a, b] = [calls[i], calls[j]];
    if (Math.abs(a.ruleY - b.ruleY) < 60 && a.x0 < b.x1 + 16 && b.x0 < a.x1 + 16) problems.push(`the callouts "${a.word}" and "${b.word}" run into each other`);
  }
  const beats: Record<string, number> = {...props.beats, flow: t.flow, hot: t.hot};
  t.parts.forEach((v, k) => (beats[`part${k + 1}`] = v));
  return {
    look: 'blue-grid', frames: props.frames, beats, restAt: t.restAt, texts, captions: cap.layouts, palette: PALETTE,
    anchors: calls.map((c, k) => ({id: `part ${k + 1}`, frame: t.restAt, x: Math.round(c.dot[0]), y: Math.round(c.dot[1])})),
    problems: [...problems, ...cap.problems, ...textProblems(texts)],
  };
};

export const blueGridMetadata: CalculateMetadataFunction<ShotProps> = async ({props}) => ({
  durationInFrames: props.frames, props: {...props, plan: await (isScene(props) ? planWorld : planBlueGrid)(props)},
});

// --- the scene --------------------------------------------------------------------------------------------------------

const bladesOf = (axis: Machine['axis'], ring: Ring): {mesh: InstancedMesh; place: (turn: number) => void} => {
  const h = ring.r1 - ring.r0;
  const g = new BoxGeometry(ring.chord, h, 0.02, 3, 8, 1); // a blade: root at the hub, twisting towards its tip
  const p = g.getAttribute('position');
  for (let i = 0; i < p.count; i++) {
    const q = p.getY(i) / h + 0.5;
    const a = ring.twist * mix(0.55, 1.35, q);
    const w = mix(0.85, 1.12, q);
    const [x, z] = [p.getX(i) * w, p.getZ(i)];
    p.setXYZ(i, x * Math.cos(a) - z * Math.sin(a), p.getY(i) + h / 2 + ring.r0, x * Math.sin(a) + z * Math.cos(a));
  }
  g.computeVertexNormals();
  const mesh = new InstancedMesh(g, undefined, ring.n);
  mesh.castShadow = true;
  mesh.receiveShadow = true;
  mesh.frustumCulled = false;
  const o = new Object3D();
  o.rotation.order = axis === 'x' ? 'XYZ' : 'YXZ';
  return {
    mesh,
    place: (turn) => {
      for (let i = 0; i < ring.n; i++) {
        const a = (i / ring.n) * Math.PI * 2 + turn;
        if (axis === 'x') {
          o.position.set(ring.a, 0, 0);
          o.rotation.set(a, 0, 0);
        } else {
          o.position.set(0, ring.a, 0);
          o.rotation.set(0, a, -Math.PI / 2);
        }
        o.updateMatrix();
        mesh.setMatrixAt(i, o.matrix);
      }
      mesh.instanceMatrix.needsUpdate = true;
    },
  };
};

/** A ring of blades; at speed it's drawn as several see-through copies along its travel, as a shutter would see it. */
const Blades: React.FC<{axis: Machine['axis']; ring: Ring; turn: number; step: number; material: MeshStandardMaterial}> = ({axis, ring, turn, step, material}) => {
  const COPIES = 6;
  const solid = useMemo(() => bladesOf(axis, ring), [axis, ring]);
  const ghosts = useMemo(() => Array.from({length: COPIES}, () => bladesOf(axis, ring)), [axis, ring]);
  const thin = useMemo(() => new MeshStandardMaterial({roughness: 1, transparent: true, opacity: 0.34, depthWrite: false}), []);
  const fast = step > 0.045;
  if (fast) {
    thin.color.copy(material.color);
    thin.emissive.copy(material.emissive);
    thin.emissiveIntensity = material.emissiveIntensity;
    ghosts.forEach((g, k) => {
      g.place(turn - step * 0.85 * (k / COPIES));
      g.mesh.material = thin;
      g.mesh.castShadow = k === 0;
    });
    return <>{ghosts.map((g, k) => <primitive key={k} object={g.mesh} />)}</>;
  }
  solid.place(turn);
  solid.mesh.material = material;
  return <primitive object={solid.mesh} />;
};

const plumeMaterial = () =>
  new ShaderMaterial({
    transparent: true, depthWrite: false, side: DoubleSide,
    uniforms: {uReach: {value: 0}, uRun: {value: 0}, uHot: {value: new Color(C.hot)}},
    vertexShader: 'varying vec2 vUv;\nvarying vec3 vN;\nvarying vec3 vE;\nvoid main() { vUv = uv; vec4 p = modelViewMatrix * vec4(position, 1.0); vN = normalize(normalMatrix * normal); vE = normalize(-p.xyz); gl_Position = projectionMatrix * p; }',
    fragmentShader: `varying vec2 vUv;
varying vec3 vN;
varying vec3 vE;
uniform float uReach, uRun;
uniform vec3 uHot;
void main() {
  if (vUv.y > uReach) discard;
  float body = pow(clamp(abs(dot(normalize(vN), normalize(vE))), 0.0, 1.0), 1.8); // thick in the middle, gone at its sides
  float far = pow(clamp(1.0 - vUv.y, 0.0, 1.0), 1.35);
  float streak = 0.82 + 0.18 * sin(vUv.y * 46.0 - uRun * 1.3);
  gl_FragColor = vec4(uHot * 1.15, body * far * streak * 0.62);
}`,
  });

const tubeOf = (p0: P2, p1: P2, axis: Machine['axis']): BufferGeometry => { // an open cone along the axis, uv.y from start to end
  const n = 40;
  const pos: number[] = [];
  const uv: number[] = [];
  const nor: number[] = [];
  const ix: number[] = [];
  for (let j = 0; j <= 24; j++) for (let i = 0; i <= n; i++) {
    const q = j / 24;
    const d = (i / n) * 360;
    pos.push(...toWorld(axis, [mix(p0[0], p1[0], q), mix(p0[1], p1[1], q), d]));
    nor.push(...toWorld(axis, [0, 1, d]));
    uv.push(i / n, q);
    if (i && j) {
      const k = j * (n + 1) + i;
      ix.push(k, k - 1, k - n - 1, k - 1, k - n - 2, k - n - 1);
    }
  }
  const g = new BufferGeometry();
  g.setAttribute('position', new Float32BufferAttribute(pos, 3));
  g.setAttribute('normal', new Float32BufferAttribute(nor, 3));
  g.setAttribute('uv', new Float32BufferAttribute(uv, 2));
  g.setIndex(ix);
  return g;
};

const Scene: React.FC<{m: Machine; t: Times; frame: number; orbit: Orbit}> = ({m, t, frame: f, orbit}) => {
  const run = runAt(f, t);
  const speed = speedAt(f, t);
  const hot = clamp((f - t.hot) / 12);
  const flare = hot * (1 + 0.35 * Math.exp(-Math.max(0, f - t.hot - 8) / 7)); // flares, then holds
  const [c0, c1] = CUT[m.axis];
  const built = useMemo(() => ({
    shells: m.shells.map((s) => ({s, skin: revolve(m.axis, s.outline, c1, c0 + 360), faces: [cutFace(m.axis, s.outline, c0), cutFace(m.axis, s.outline, c1)]})),
    solids: m.solids.map((s) => ({s, g: revolve(m.axis, s.outline, 0, 360)})),
    pegs: (m.pegs ?? []).flatMap((p) => Array.from({length: p.n}, (_, k) => {
      const g = new CylinderGeometry(p.radius, p.radius, p.a1 - p.a0, 14);
      const [x, y, z] = toWorld(m.axis, [(p.a0 + p.a1) / 2, p.from, (k / p.n) * 360 + 8]);
      if (m.axis === 'x') g.rotateZ(Math.PI / 2);
      return g.translate(x, y, z);
    })),
    seams: m.seams.map(([a, r]) => revolve(m.axis, [[a, r], [a + 0.014, r], [a + 0.014, r + 0.004], [a, r + 0.004]], c1, c0 + 360)),
    flows: m.flows.map((w, k) => {
      const curve = new CatmullRomCurve3(w.pts.map((p) => new Vector3(...toWorld(m.axis, p))), false, 'centripetal');
      const mat = flowMaterial();
      mat.uniforms.uHeat.value = [w.heat[0], w.heat[1]];
      mat.uniforms.uLen.value = curve.getLength();
      mat.uniforms.uSeed.value = (k * 0.37) % 1;
      const thick = 0.0165 * (w.width ?? 1) * (m.view.size / 5.3);
      return {w, k, g: new TubeGeometry(curve, 160, thick, 8), soft: new TubeGeometry(curve, 160, thick * 5.5, 18), mat, halo: haloMaterial(mat)};
    }),
    plume: m.plume ? {g: tubeOf(m.plume.from, m.plume.to, m.axis), g2: tubeOf([m.plume.from[0], m.plume.from[1] * 0.55], [mix(m.plume.from[0], m.plume.to[0], 0.6), m.plume.to[1] * 0.4], m.axis), mat: plumeMaterial()} : null,
  }), [m]);
  const mats = useMemo(() => {
    const clay = (color: string, side = false) => new MeshStandardMaterial({color, roughness: 0.95, metalness: 0, ...(side ? {side: DoubleSide} : {})});
    return {clay: clay(C.clay), inner: clay(C.clay), hot: clay(C.clay), glow: clay(C.clay), cut: clay(C.cut, true), cutHot: clay(C.cut, true), seam: clay(C.seam), blade: clay(C.blade), bladeHot: clay(C.blade)};
  }, []);
  const red = new Color('#F23A22'); // deeper than the lines: on white clay it reads as C.hot
  const heat = (mat: MeshStandardMaterial, k: number) => {
    mat.emissive.copy(red);
    mat.emissiveIntensity = k * flare;
  };
  heat(mats.hot, 0.4);
  heat(mats.glow, 0.8);
  heat(mats.bladeHot, 0.34);
  heat(mats.cutHot, 0.55);
  mats.glow.color.set(C.clay).lerp(new Color('#F0693F'), 0.8 * hot);
  mats.bladeHot.color.set(C.blade).lerp(new Color('#F07A5A'), 0.6 * hot);
  mats.cutHot.color.set(C.cut).lerp(new Color('#F0693F'), 0.6 * hot);
  built.flows.forEach(({w, k, mat}) => {
    const from = w.late ? t.hot + (k % 3) * 2 : t.flow + (k % 4) * 2.5 + (k % 3);
    const q = clamp((f - from) / (w.late ? POUR * 0.7 : POUR));
    mat.uniforms.uHead.value = f < from ? -1 : 1.001 * (0.35 * q + 0.65 * easeInOutSine(q));
    mat.uniforms.uTip.value = q < 1 ? 1 : 0;
    mat.uniforms.uRun.value = run;
  });
  if (built.plume) {
    built.plume.mat.uniforms.uReach.value = easeOutCubic(clamp((f - t.hot - 2) / 16));
    built.plume.mat.uniforms.uRun.value = run;
  }
  const TURN = 0.17; // radians a frame at full speed
  const core = toWorld(m.axis, [m.core[0], m.core[1] + 0.75, (c0 + c1) / 2]); // in the opening, so it never burns a spot
  const key: [number, number, number] = m.axis === 'x' ? [-5.5, 9, 6] : [-6.5, 8, 7];
  return (
    <>
      <OrbitCamera orbit={orbit} />
      <primitive attach="background" object={sheetOf()} />
      <hemisphereLight args={['#DCE8F8', '#3E6AA0', 1.35]} />
      <directionalLight
        position={key} color="#FFFDF8" intensity={2.1} castShadow shadow-mapSize={[2048, 2048]} shadow-radius={8} shadow-blurSamples={18} shadow-bias={-0.0015}
        shadow-camera-left={-4} shadow-camera-right={4} shadow-camera-top={4} shadow-camera-bottom={-4} shadow-camera-near={1} shadow-camera-far={26}
      />
      <directionalLight position={[6, -2, 4]} color="#7FB0EE" intensity={0.55} />
      {flare > 0 && <pointLight position={core} color="#FF6630" intensity={1.5 * flare} distance={3.2} decay={1.4} />}
      {built.shells.map(({s, skin, faces}, k) => (
        <React.Fragment key={k}>
          <mesh geometry={skin} material={s.hot ? mats.hot : s.inner ? mats.inner : mats.clay} castShadow receiveShadow />
          {faces.map((g, i) => <mesh key={i} geometry={g} material={s.hot ? mats.cutHot : mats.cut} receiveShadow />)}
        </React.Fragment>
      ))}
      {built.solids.map(({s, g}, k) => <mesh key={k} geometry={g} material={s.glow ? mats.glow : s.hot ? mats.hot : mats.clay} castShadow receiveShadow />)}
      {built.pegs.map((g, k) => <mesh key={k} geometry={g} material={mats.glow} castShadow receiveShadow />)}
      {built.seams.map((g, k) => <mesh key={k} geometry={g} material={mats.seam} />)}
      {m.rings.map((r, k) => <Blades key={k} axis={m.axis} ring={r} turn={r.spins ? run * TURN * (k ? 1.15 : 1) : 0} step={r.spins ? speed * TURN * (k ? 1.15 : 1) : 0} material={r.hot ? mats.bladeHot : mats.blade} />)}
      {built.flows.map(({g, soft, mat, halo, k}) => <React.Fragment key={k}><mesh geometry={g} material={mat} frustumCulled={false} /><mesh geometry={soft} material={halo} frustumCulled={false} renderOrder={7} /></React.Fragment>)}
      {built.plume && <><mesh geometry={built.plume.g} material={built.plume.mat} renderOrder={5} /><mesh geometry={built.plume.g2} material={built.plume.mat} renderOrder={6} /></>}
      <EffectComposer multisampling={4}>
        <Bloom mipmapBlur luminanceThreshold={1.02} luminanceSmoothing={0.25} intensity={0.85} radius={0.6} />
      </EffectComposer>
    </>
  );
};

/** One machine (the slot `machine`), or one of the scenes round it (`scene`: World.tsx). */
export const BlueGrid: React.FC<ShotProps> = (props) => (isScene(props) ? <BlueWorld {...props} /> : <MachineShot {...props} />);

const MachineShot: React.FC<ShotProps> = (props) => {
  const ready = useFonts(['Montserrat']);
  const frame = useCurrentFrame();
  const s = slotsOf(props);
  const t = useMemo(() => timesOf(props), [props, ready]);
  const m = useMemo(() => machineOf(s), [s.machine]);
  const cam = useMemo(() => orbitOf(m, t), [m, t]);
  if (!ready || !props.plan) return <AbsoluteFill style={{backgroundColor: C.mid}} />;
  const f = Math.min(frame, t.restAt);
  const o = cam(f);
  const title = titleOf(s);
  const calls = calloutsOf(s, m, o);
  return (
    <AbsoluteFill style={{backgroundColor: C.mid}}>
      <ThreeCanvas width={W} height={H} dpr={1} flat shadows="variance" gl={{antialias: false}}>
        <Scene m={m} t={t} frame={f} orbit={o} />
      </ThreeCanvas>
      {title && <TitleLayer lines={title.lines.map((idx) => idx.map((i) => title.words[i]).join(' '))} size={title.size} />}
      <CalloutLayer f={f} calls={calls} ats={t.parts} />
      <Captions layouts={props.plan.captions} ink="light" accent={C.cool} />
    </AbsoluteFill>
  );
};

export const BLUE_DEFAULT: ShotProps = {
  id: 'blue-default', frames: 150, beats: {flow: 30}, captions: [], last: false,
  slots: {machine: 'jet', title: 'How a jet breathes', parts: [{at: 'fan', word: 'Fan'}, {at: 'compressor', word: 'Squeeze'}, {at: 'exhaust', word: 'Exhaust'}]},
};
