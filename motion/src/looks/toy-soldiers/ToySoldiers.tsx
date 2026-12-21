// Look 3, Toy Soldiers: two teams of glossy toy figures on a little sand and grass diorama under a low golden sun, to
// explain who can do what. Both teams, both tables and every black box are there from frame one; the camera only
// pushes in slowly, drifting a little. On its word a sign springs up over the front team's table and they flinch with
// their hands up. A yellow arrow points at the end box on the back team's table; their nearest figure crouches, hops over,
// turns and reaches out; the arrow dives into the box, which lights up, and the answer springs out above it. The last
// frames hold completely still. No faces, no particles, nothing fades.
//
// Slots: front {color, name, icon} (the sign over it), back {color, name}, reveal (what springs out of the
// box). Colours: TEAMS below; icons: props.ts. Names are optional, on the tables' fronts.
// Beats: `sign`, `reveal` (both on their words), `arrow` (default: 52 frames before the reveal), `hop` (36 before it).
import {useThree} from '@react-three/fiber';
import {ThreeCanvas} from '@remotion/three';
import React, {useMemo} from 'react';
import {AbsoluteFill, CalculateMetadataFunction, useCurrentFrame} from 'remotion';
import {Color, Group, MeshPhysicalMaterial, PerspectiveCamera, PointLight} from 'three';
import {MotionBlur} from '../../kit/blur';
import {Anchor, Orbit, placeAnchors, placeCamera, project} from '../../kit/camera';
import {Captions, planCaptions} from '../../kit/captions';
import {clamp, easeInCubic, easeInOutSine, easeOutCubic, mix} from '../../kit/ease';
import {loadFamilies, useFonts} from '../../kit/fonts';
import {textProblems} from '../../kit/layout';
import {measureText} from '../../kit/measure';
import {seeded} from '../../kit/random';
import {FPS, H, HOLD_AT_END, W} from '../../kit/safe';
import {Plan, ShotProps, TextBox} from '../../kit/shot';
import {springAt} from '../../kit/spring';
import {Studio} from '../../kit/studio';
import {Figure, makeFigure, Pose} from '../../kit/figure';
import {BOX, boxAt, glowPatch, ICON_COLOR, IconKind, ICONS, makeGround, makeIcon, makeTable, NAME, TABLE} from './props';

export const TEAMS: Record<string, string> = {red: '#E2271D', blue: '#2283F2', green: '#1FA64A', orange: '#F2761B', purple: '#7B45DD', white: '#E9E6DF'};
const C = {sandDark: '#BC9E78', sandLight: '#D2B78D', root: '#46522A', tip: '#B4AD5E', box: '#121214', sun: '#FFCF96', ...ICON_COLOR};
const PALETTE = [...Object.values(C), TEAMS.red, TEAMS.blue];
const STILL = 20;
const CAPTION_Y = 1372;

type Side = {color?: string; name?: string; icon?: IconKind};
type Slots = {front?: Side; back?: Side; reveal?: IconKind};
const PICK = 2; // the end box, nearest the back team
const slotsOf = (p: ShotProps): Slots => p.slots as Slots;
const colorOf = (s: Side | undefined, other: string) => TEAMS[s?.color ?? other] ?? TEAMS[other];
const iconOf = (k: string | undefined, other: IconKind): IconKind => (k && k in ICONS ? (k as IconKind) : other);

// --- where everything stands ---------------------------------------------------------------------------------------------

const FRONT = {table: [1.55, 1.95] as [number, number], group: [-1.5, 2.05] as [number, number]};
const BACK = {table: [-1.66, -2.75] as [number, number], group: [1.62, -2.6] as [number, number]};
const places = ([cx, cz]: [number, number]): [number, number][] => [0, 1, 2, 3, 4, 5].map((k) => (k < 3 ? [cx + (k - 1) * 0.74, cz] : [cx + (k - 4) * 0.74 + 0.16, cz - 0.82])); // three in front, three behind

const SIGN_Y = TABLE.h + BOX + 0.78;
const ARROW_Y = TABLE.h + BOX + 0.66;
const ANSWER_Y = TABLE.h + BOX + 0.62;

const END: Orbit = {target: [0, 0.55, -0.45], radius: 25.6, azimuth: -3, elevation: 38, fov: 26, middle: [540, 815], near: 4, far: 90};
const cameraAt = (f: number, restAt: number): Orbit => {
  const q = 1 - (1 - clamp(f / restAt)) ** 1.8; // moving on frame one, easing to rest
  return {...END, radius: END.radius * mix(1.14, 1, q), azimuth: mix(-9, END.azimuth, q)};
};

const timesOf = (props: ShotProps) => {
  const problems: string[] = [];
  const b = props.beats;
  const restAt = props.frames - (props.last ? HOLD_AT_END : STILL);
  const sign = typeof b.sign === 'number' ? b.sign : 36;
  const reveal = typeof b.reveal === 'number' ? b.reveal : Math.min(sign + 62, restAt - 24);
  if (typeof b.sign !== 'number') problems.push('beat "sign" (the sign springs up over the front table) is missing');
  if (typeof b.reveal !== 'number') problems.push('beat "reveal" (the box lights up) is missing');
  const hop = typeof b.hop === 'number' ? b.hop : reveal - 36;
  const arrow = typeof b.arrow === 'number' ? b.arrow : hop - 16;
  if (arrow < 4) problems.push('the arrow has no time to point before the hop');
  if (hop < arrow + 10) problems.push('the figure hops before the arrow has pointed');
  if (reveal < hop + 30) problems.push('the box lights up before the figure has reached it');
  if (reveal + 18 > restAt) problems.push(`the answer is still springing at the hold (frame ${restAt})`);
  if (sign + 14 > restAt) problems.push(`the sign is still springing at the hold (frame ${restAt})`);
  return {sign, arrow, hop, reveal, restAt, problems};
};
type Times = ReturnType<typeof timesOf>;
const nameWidth = (name: string) => Math.min(NAME.w * 0.97, measureText(name, {family: 'Montserrat', weight: 900, size: 200}) * (NAME.size / 200) * (NAME.w / 1400));

export const planToySoldiers = async (props: ShotProps): Promise<Plan> => {
  await loadFamilies(['Montserrat']);
  const s = slotsOf(props);
  const t = timesOf(props);
  const problems = [...t.problems];
  for (const [side, v] of [['front', s.front], ['back', s.back]] as const) {
    if (v?.color && !TEAMS[v.color]) problems.push(`there's no team colour "${v.color}" (${Object.keys(TEAMS).join(', ')})`);
    if ((v?.name ?? '').length > 12) problems.push(`the ${side} team's name is too long for its table ("${v!.name}")`);
  }
  if (colorOf(s.front, 'red') === colorOf(s.back, 'blue')) problems.push('both teams have the same colour');
  for (const k of [s.front?.icon, s.reveal]) if (k && !(k in ICONS)) problems.push(`there's no icon "${k}" (${Object.keys(ICONS).join(', ')})`);
  const rest = cameraAt(t.restAt, t.restAt);
  const bx = BACK.table[0] + boxAt(PICK);
  const anchors: Anchor[] = [
    {id: 'sign', point: [FRONT.table[0], SIGN_Y, FRONT.table[1]], orbit: rest, frame: t.restAt}, {id: 'arrow', point: [bx, ARROW_Y, BACK.table[1]], orbit: cameraAt(t.arrow + 8, t.restAt), frame: t.arrow + 8},
    {id: 'answer', point: [bx, ANSWER_Y, BACK.table[1]], orbit: rest, frame: t.restAt},
    ...[...places(FRONT.group), ...places(BACK.group)].map(([x, z], k): Anchor => ({id: `figure ${k + 1}`, point: [x, 0.9, z], orbit: rest, frame: t.restAt})),
  ];
  const {placed, problems: off} = placeAnchors(anchors);
  const cap = planCaptions(props.captions, CAPTION_Y);
  const texts: TextBox[] = [...cap.boxes];
  for (const [side, v, at] of [['front', s.front, FRONT.table], ['back', s.back, BACK.table]] as const) {
    if (!v?.name) continue;
    const half = nameWidth(v.name.toUpperCase()) / 2;
    const [x0, y1] = project([at[0] - half, TABLE.h - 0.36, at[1] + 0.32], rest);
    const [x1, y0] = project([at[0] + half, TABLE.h - 0.12, at[1] + 0.32], rest);
    texts.push({id: `${side} team's name`, text: v.name.toUpperCase(), box: [Math.round(x0), Math.round(y0), Math.round(x1), Math.round(y1)], from: 0, to: props.frames, size: Math.round((y1 - y0) * 0.9)});
  }
  return {
    look: 'toy-soldiers', frames: props.frames, beats: {sign: t.sign, arrow: t.arrow, hop: t.hop, reveal: t.reveal}, restAt: t.restAt, texts, captions: cap.layouts, palette: PALETTE,
    anchors: placed.slice(0, 3), problems: [...problems, ...off, ...cap.problems, ...textProblems(texts)],
  };
};

export const toySoldiersMetadata: CalculateMetadataFunction<ShotProps> = async ({props}) => ({
  durationInFrames: props.frames, props: {...props, plan: await planToySoldiers(props)},
});

// --- the scene and its every pose ----------------------------------------------------------------------------------------

type Stand = {x: number; z: number; yaw: number; late: number; phase: number; out: number; bend: number; lean: number};

const makeScene = (s: Slots, t: Times) => {
  const root = new Group();
  const plastic = (color: string) => new MeshPhysicalMaterial({color, roughness: 0.38, clearcoat: 1, clearcoatRoughness: 0.14});
  const teams = [colorOf(s.front, 'red'), colorOf(s.back, 'blue')].map(plastic);
  const rnd = seeded(12);
  const stand = ([x, z]: [number, number], turn: number): Stand => ({
    x: x + (rnd() - 0.5) * 0.09, z: z + (rnd() - 0.5) * 0.12, yaw: turn + (rnd() - 0.5) * 0.4, late: Math.round(rnd() * 3), phase: rnd() * 6.28, out: 0.12 + rnd() * 0.12, bend: 0.18 + rnd() * 0.2, lean: (rnd() - 0.5) * 0.05,
  });
  const front = places(FRONT.group).map((p) => stand(p, 0.12));
  const back = places(BACK.group).map((p) => stand(p, -0.1));
  const rigs: Figure[][] = [front, back].map((list, k) => list.map(() => makeFigure(teams[k])));
  rigs.flat().forEach((r) => root.add(r.root));
  const tables = [makeTable(teams[0], s.front?.name?.toUpperCase()), makeTable(teams[1], s.back?.name?.toUpperCase())];
  tables[0].root.position.set(FRONT.table[0], 0, FRONT.table[1]);
  tables[1].root.position.set(BACK.table[0], 0, BACK.table[1]);
  tables.forEach((v) => root.add(v.root));

  const feet: [number, number, number][] = [...[...front, ...back].map((p): [number, number, number] => [p.x, p.z, 0.5]), [...FRONT.table, 1.25], [...BACK.table, 1.25], [-0.2, BACK.table[1] + 0.2, 0.9]];
  const free = (x: number, z: number) => {
    const d = Math.min(...feet.map(([a, b, r]) => Math.hypot(x - a, (z - b) * 1.15) - r));
    const words = z > 3.2 && z < 5.6 && Math.abs(x) < 3 ? 0.12 : 1; // little behind the captions
    return clamp(d / 0.9) * words;
  };
  root.add(makeGround(free, 31));

  const bx = BACK.table[0] + boxAt(PICK);
  const facing = (END.azimuth * Math.PI) / 180;
  const sign = makeIcon(iconOf(s.front?.icon, 'no-entry'), FRONT.table, 1.22, facing, 0.07);
  const arrow = makeIcon('arrow', [bx, BACK.table[1] + 0.02], 0.98, facing, 0.1);
  const answer = makeIcon(iconOf(s.reveal, 'question'), [bx, BACK.table[1]], 1.02, facing, 0.12);
  for (const i of [sign, arrow, answer]) root.add(i.root, i.spill);
  const lit = tables[1].fronts[PICK];
  const lamp = new PointLight('#FFC65A', 0, 3.6, 1.5);
  lamp.position.set(bx, TABLE.h + BOX / 2, BACK.table[1] + 0.8);
  const wash = glowPatch('#FFB84A', [3.4, 2.2]);
  wash.rotation.x = -Math.PI / 2;
  wash.position.set(bx, 0.014, BACK.table[1] + 0.95);
  root.add(lamp, wash);

  const hopper = 0; // the back team's nearest figure: the left end of their front row
  const goal = {x: bx + BOX / 2 + 0.66, z: BACK.table[1] + 0.1};
  const toTable = -Math.PI / 2;

  const pose = (frame: number) => {
    const f = Math.min(frame, t.restAt);
    const clock = t.restAt * (1 - (1 - clamp(f / t.restAt)) ** 2) * 0.5; // the idle sway, slowing to nothing by the hold
    const idle = (p: Stand): Pose => {
      const w = Math.sin(clock * 0.16 + p.phase);
      return {
        x: p.x, z: p.z, yaw: p.yaw, lift: 0, squash: 1, crouch: 0.05 + 0.012 * w, lean: p.lean + 0.02 * w, twist: 0.05 * Math.sin(clock * 0.11 + p.phase * 2), nod: 0.03 * w, look: 0.12 * Math.sin(clock * 0.09 + p.phase * 3),
        left: {up: 0.05 + 0.04 * w, out: p.out, bend: p.bend}, right: {up: 0.05 - 0.04 * w, out: p.out, bend: p.bend},
      };
    };
    front.forEach((p, i) => {
      const at = t.sign + 2 + p.late;
      const e = f < at ? 0 : springAt(f, at, FPS, 'pop') * (1 - 0.82 * easeInOutSine(clamp((f - at - 15) / 20)));
      const q = idle(p);
      const arm = (a: {up: number; out: number; bend: number}) => ({up: mix(a.up, 0.95, e), out: mix(a.out, 0.62, e), bend: mix(a.bend, 1.85, e)});
      rigs[0][i].set({...q, x: q.x - 0.08 * e, z: q.z - 0.05 * e, crouch: q.crouch + 0.16 * e, lean: q.lean - 0.24 * e, nod: q.nod - 0.12 * e, look: q.look + 0.35 * e, left: arm(q.left), right: arm(q.right)});
    });
    back.forEach((p, i) => {
      const q = idle(p);
      const see = easeInOutSine(clamp((f - t.arrow - 3 - p.late) / 9));
      const to = Math.atan2(BACK.table[0] - p.x, BACK.table[1] + 1.4 - p.z) - p.yaw;
      if (i !== hopper) {
        rigs[1][i].set({...q, look: mix(q.look, clamp(to * 0.62, -1.1, 1.1), see), twist: q.twist + clamp(to * 0.22, -0.4, 0.4) * see, nod: q.nod - 0.05 * see});
        return;
      }
      const h = f - t.hop;
      const [AIR, LAND] = [7, 19];
      const dip = h < 0 ? 0 : h < AIR ? easeInOutSine(clamp(h / 5)) * (1 - clamp((h - 5) / 2)) : 0; // down, then off
      const fly = clamp((h - AIR) / (LAND - AIR));
      const land = h < LAND ? 0 : Math.sin(Math.PI * clamp((h - LAND) / 8)) ** 0.8; // a squash, and up again
      const turn = h < 0 ? 0 : 0.75 * easeInOutSine(clamp(h / 9)) + 0.25 * easeInOutSine(clamp((h - LAND - 1) / 7));
      const reach = h < LAND ? 0 : springAt(f, t.hop + LAND + 4, FPS, 'snap');
      const air = h >= AIR && h < LAND ? Math.sin(Math.PI * fly) : 0;
      const done = f < t.reveal ? 0 : Math.sin(Math.PI * clamp((f - t.reveal) / 12)); // a little start when it lights up
      const go = h < AIR ? 0 : fly;
      const look = mix(q.look, clamp(to * 0.62, -1.1, 1.1), see) * (1 - turn);
      const yaw = mix(p.yaw, toTable, turn);
      rigs[1][i].set({
        ...q, x: mix(p.x, goal.x, go), z: mix(p.z, goal.z, go), yaw, lift: 0.62 * air,
        squash: 1 - 0.07 * dip - 0.13 * land + 0.06 * air, crouch: q.crouch + 0.72 * dip + 0.62 * land + 0.42 * air, lean: q.lean + 0.42 * dip + 0.2 * land + 0.16 * air + 0.1 * reach - 0.12 * done, look,
        nod: q.nod + 0.12 * reach,
        left: {up: mix(mix(q.left.up, -0.7, dip), 1.25, Math.max(air, reach)), out: mix(q.left.out, 0.08, reach), bend: mix(q.left.bend, 0.16, reach)},
        right: {up: mix(mix(q.right.up, -0.7, dip), 1.0, air) + 0.12 * reach, out: q.right.out + 0.5 * air + 0.08 * reach, bend: q.right.bend + 0.2 * reach},
      });
    });

    sign.set(springAt(f, t.sign, FPS, 'pop'), SIGN_Y - 0.35 * (1 - Math.min(1, springAt(f, t.sign, FPS, 'snap'))));
    const dive = clamp((f - (t.reveal - 6)) / 6);
    const nudge = Math.sin(Math.PI * clamp((f - t.arrow - 11) / 9));
    arrow.set(f >= t.reveal ? 0 : springAt(f, t.arrow, FPS, 'pop') * mix(1, 0.34, easeInCubic(dive)), mix(ARROW_Y - 0.15 * nudge, TABLE.h + BOX * 0.45, easeInCubic(dive)) + 0.12 * Math.sin(Math.PI * clamp(dive * 2.2)));
    const bump = f < t.reveal ? 0 : Math.sin(Math.PI * clamp((f - t.reveal) / 8));
    tables[1].boxes[PICK].scale.set(1 + 0.1 * bump, 1 + 0.17 * bump, 1 + 0.1 * bump);
    const on = f < t.reveal ? 0 : easeOutCubic(clamp((f - t.reveal + 1) / 3));
    lit.material.opacity = 0.95 * on;
    lamp.intensity = 2.6 * on;
    wash.material.opacity = 0.26 * on;
    const out = springAt(f, t.reveal + 1, FPS, 'pop');
    answer.set(out, mix(TABLE.h + BOX * 0.6, ANSWER_Y, out));
  };
  return {root, pose};
};

const Scene: React.FC<{slots: Slots; times: Times; frame: number}> = ({slots, times: t, frame}) => {
  const camera = useThree((v) => v.camera) as PerspectiveCamera;
  const made = useMemo(() => makeScene(slots, t), [slots, t]);
  const f = Math.min(frame, t.restAt);
  const within = (a: number, n: number) => f >= a && f <= a + n;
  const moving = f > 0 && f < t.restAt && (within(t.hop + 1, 28) || within(t.sign, 8) || within(t.arrow, 6) || within(t.reveal - 6, 14));
  const pose = (g: number) => {
    made.pose(g);
    placeCamera(camera, cameraAt(g, t.restAt));
  };
  return (
    <>
      <color attach="background" args={[C.sandDark]} />
      <Studio strength={0.32} turn={0.6} />
      <hemisphereLight args={['#A9C4EE', '#B98F62', 0.95]} />
      <directionalLight
        position={[9.2, 5.7, 4.6]} target-position={[0, 0, -0.6]} color={new Color(C.sun)} intensity={3.9} castShadow shadow-mapSize={[4096, 4096]} shadow-radius={4} shadow-blurSamples={14} shadow-bias={-0.0006} shadow-normalBias={0.02}
        shadow-camera-left={-9} shadow-camera-right={9} shadow-camera-top={8} shadow-camera-bottom={-8} shadow-camera-near={0.5} shadow-camera-far={30}
      />
      <primitive object={made.root} />
      <MotionBlur frame={f} pose={pose} moving={moving} samples={8} tilt={{from: 400, to: 1230, soft: 620, blur: 11}} />
    </>
  );
};

export const ToySoldiers: React.FC<ShotProps> = (props) => {
  const ready = useFonts(['Montserrat']);
  const frame = useCurrentFrame();
  const t = useMemo(() => timesOf(props), [props, ready]);
  const slots = slotsOf(props);
  if (!ready || !props.plan) return <AbsoluteFill style={{backgroundColor: C.sandDark}} />;
  return (
    <AbsoluteFill style={{backgroundColor: C.sandDark}}>
      <ThreeCanvas width={W} height={H} dpr={1} flat shadows="soft" gl={{antialias: false}}>
        <Scene slots={slots} times={t} frame={frame} />
      </ThreeCanvas>
      <Captions layouts={props.plan.captions} ink="light" accent="#FFD24A" />
    </AbsoluteFill>
  );
};

export const TOY_SOLDIERS_DEFAULT: ShotProps = {
  id: 'toy-soldiers-default', frames: 150, beats: {sign: 36, reveal: 100}, captions: [], last: false,
  slots: {front: {color: 'red', icon: 'no-entry'}, back: {color: 'blue'}, reveal: 'question'},
};
