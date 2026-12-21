// The figure Toy Soldiers and Blue Grid's scenes share: an artist's mannequin in one material. Egg head and chest, ball joints, tapered limbs, flat
// paddle hands, no face. About 1.86 units tall, facing +z, its feet always on the ground unless it jumps.
import {BufferGeometry, CapsuleGeometry, Group, LatheGeometry, Material, Mesh, SphereGeometry, Vector2} from 'three';

export type Arm = {up: number; out: number; bend: number; turn?: number}; // radians: up forwards, out sideways, the elbow
export type Pose = {
  x: number; z: number; yaw: number;
  lift: number; // off the ground
  squash: number; // 1: none
  crouch: number; // radians at the hip (the knees bend twice as much, so the feet stay under it)
  lean: number; twist: number; // the chest: forwards, and round
  nod: number; look: number; // the head
  stride?: number; // radians: the left leg forwards and the right one back
  left: Arm; right: Arm;
};

const THIGH = 0.4;
const SHIN = 0.4;
const ANKLE = 0.08;

const lathe = (points: [number, number][], flat = 1): BufferGeometry => {
  const g = new LatheGeometry(points.map(([r, y]) => new Vector2(Math.max(r, 0.0001), y)), 28);
  if (flat !== 1) {
    g.scale(1, 1, flat);
    g.computeVertexNormals();
  }
  return g;
};
/** An egg `h` tall on its small end's point: widest above the middle. */
const egg = (r: number, h: number, flat: number, top = 0.3): BufferGeometry =>
  lathe(Array.from({length: 25}, (_, i): [number, number] => {
    const t = i / 24;
    return [r * Math.sin(Math.PI * t) ** 0.78 * (1 + top * (t - 0.5)), h * t];
  }), flat);
/** A limb hanging down from its joint, thicker at the top. */
const limb = (len: number, a: number, b: number): BufferGeometry =>
  lathe([[0, 0.02], ...Array.from({length: 15}, (_, i): [number, number] => {
    const t = i / 14;
    const r = a + (b - a) * t + 0.14 * a * Math.sin(Math.PI * Math.min(1, t * 1.5));
    const end = Math.min(1, Math.min(t, 1 - t) * 8 + 0.55);
    return [r * end, -len * t];
  }), [0, -len - 0.02]].reverse() as [number, number][]);

/** Broad at the shoulders, in to the waist. */
const CHEST = () => lathe([[0, 0], [0.085, 0.004], [0.122, 0.03], [0.142, 0.1], [0.17, 0.2], [0.198, 0.3], [0.205, 0.36], [0.192, 0.41], [0.15, 0.45], [0.09, 0.474], [0, 0.482]], 0.72);
const HIPS = () => lathe([[0, 0], [0.08, 0.006], [0.135, 0.04], [0.168, 0.09], [0.17, 0.13], [0.15, 0.185], [0.11, 0.22], [0, 0.232]], 0.78);

const PARTS = (() => {
  let made: Record<string, BufferGeometry> | null = null;
  return () => {
    if (made) return made;
    const ball = (r: number) => new SphereGeometry(r, 22, 16);
    const hand = new CapsuleGeometry(0.058, 0.085, 5, 14);
    hand.translate(0, -0.095, 0);
    hand.scale(1, 1, 0.45);
    const foot = new CapsuleGeometry(0.069, 0.13, 5, 14);
    foot.rotateX(Math.PI / 2);
    foot.scale(1, 0.72, 1);
    foot.translate(0, -ANKLE + 0.046, 0.055);
    made = {
      head: egg(0.15, 0.36, 1.1, 0.45), neck: ball(0.07), chest: CHEST(), waist: ball(0.118), pelvis: HIPS(),
      shoulder: ball(0.092), upper: limb(0.27, 0.07, 0.058), elbow: ball(0.063), fore: limb(0.25, 0.062, 0.043), hand,
      hip: ball(0.098), thigh: limb(THIGH, 0.102, 0.074), knee: ball(0.077), shin: limb(SHIN, 0.078, 0.05), ankle: ball(0.056), foot,
    };
    return made;
  };
})();

export type Figure = {root: Group; set: (p: Pose) => void};

export const makeFigure = (mat: Material): Figure => {
  const g = PARTS();
  const add = (to: Group, part: string, at: [number, number, number] = [0, 0, 0]): Mesh => {
    const m = new Mesh(g[part], mat);
    m.position.set(...at);
    m.castShadow = m.receiveShadow = true;
    to.add(m);
    return m;
  };
  const joint = (to: Group, at: [number, number, number]): Group => {
    const j = new Group();
    j.position.set(...at);
    to.add(j);
    return j;
  };
  const root = new Group();
  const hips = joint(root, [0, 0, 0]);
  add(hips, 'pelvis', [0, -0.1, 0]);
  const waist = joint(hips, [0, 0.155, 0]);
  add(waist, 'waist');
  add(waist, 'chest', [0, 0.04, 0]);
  const neck = joint(waist, [0, 0.515, 0]);
  add(neck, 'neck');
  const head = joint(neck, [0, 0.03, 0]);
  add(head, 'head', [0, 0, 0.012]);
  const arm = (side: 1 | -1) => {
    const shoulder = joint(waist, [side * 0.272, 0.4, 0]);
    add(shoulder, 'shoulder');
    add(shoulder, 'upper', [0, -0.04, 0]);
    const elbow = joint(shoulder, [0, -0.34, 0]);
    add(elbow, 'elbow');
    add(elbow, 'fore', [0, -0.03, 0]);
    const wrist = joint(elbow, [0, -0.295, 0]);
    add(wrist, 'hand').rotation.y = side * 0.9;
    return {shoulder, elbow};
  };
  const leg = (side: 1 | -1) => {
    const hip = joint(hips, [side * 0.116, -0.01, 0]);
    add(hip, 'hip');
    add(hip, 'thigh');
    const knee = joint(hip, [0, -THIGH, 0]);
    add(knee, 'knee');
    add(knee, 'shin');
    const ankle = joint(knee, [0, -SHIN, 0]);
    add(ankle, 'ankle');
    add(ankle, 'foot').rotation.y = side * 0.18;
    return {hip, knee, ankle, side};
  };
  const arms = {left: arm(1), right: arm(-1)};
  const legs = [leg(1), leg(-1)];
  const set = (p: Pose) => {
    root.position.set(p.x, p.lift, p.z);
    root.rotation.y = p.yaw;
    root.scale.set(1 / Math.sqrt(p.squash), p.squash, 1 / Math.sqrt(p.squash));
    hips.position.y = (THIGH + SHIN) * Math.cos(p.crouch) + ANKLE + 0.01;
    legs.forEach((l) => {
      l.hip.rotation.set(-p.crouch - l.side * (p.stride ?? 0), 0, l.side * 0.07);
      l.knee.rotation.x = 2 * p.crouch;
      l.ankle.rotation.set(-p.crouch, 0, -l.side * 0.07);
    });
    waist.rotation.set(p.lean, p.twist, 0, 'YXZ');
    neck.rotation.x = p.nod * 0.5;
    head.rotation.set(p.nod * 0.5, p.look, 0, 'YXZ');
    (['left', 'right'] as const).forEach((s) => {
      const a = p[s];
      const side = s === 'left' ? 1 : -1;
      arms[s].shoulder.rotation.set(-a.up, side * (a.turn ?? 0), side * a.out, 'XYZ');
      arms[s].elbow.rotation.x = -a.bend;
    });
  };
  return {root, set};
};
