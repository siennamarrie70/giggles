import {useThree} from '@react-three/fiber';
import {useLayoutEffect} from 'react';
import {PerspectiveCamera, Vector3} from 'three';
import {mix} from './ease';
import {H, W} from './safe';

// The shot's one camera move: an orbit around a target, from one pose to another, eased to rest. It never reverses
// and never changes direction (your looks: "one camera move only", "one arc, one way").
export type Orbit = {
  target: [number, number, number];
  radius: number;
  azimuth: number; // degrees, around the target (0 = looking from +z)
  elevation: number; // degrees above the target's level
  fov: number; // degrees, vertical
  near?: number; // how near and far it sees (far-off scenes need a farther `near`, or surfaces close together flicker)
  far?: number;
  middle?: [number, number]; // where on the frame the target sits (px); left out: the frame's middle
};

export const orbitBetween = (a: Orbit, b: Orbit, t: number): Orbit => ({
  target: [mix(a.target[0], b.target[0], t), mix(a.target[1], b.target[1], t), mix(a.target[2], b.target[2], t)],
  radius: mix(a.radius, b.radius, t),
  azimuth: mix(a.azimuth, b.azimuth, t),
  elevation: mix(a.elevation, b.elevation, t),
  fov: mix(a.fov, b.fov, t),
});

export const orbitPosition = (o: Orbit): [number, number, number] => {
  const az = (o.azimuth * Math.PI) / 180;
  const el = (o.elevation * Math.PI) / 180;
  return [
    o.target[0] + o.radius * Math.cos(el) * Math.sin(az),
    o.target[1] + o.radius * Math.sin(el),
    o.target[2] + o.radius * Math.cos(el) * Math.cos(az),
  ];
};

export const placeCamera = (cam: PerspectiveCamera, o: Orbit, aspect = W / H): void => {
  cam.position.set(...orbitPosition(o));
  cam.fov = o.fov;
  cam.aspect = aspect;
  cam.near = o.near ?? 0.05;
  cam.far = o.far ?? 500;
  if (o.middle) cam.setViewOffset(W, H, W / 2 - o.middle[0], H / 2 - o.middle[1], W, H);
  else cam.clearViewOffset();
  cam.up.set(0, 1, 0);
  cam.lookAt(...o.target);
  cam.updateProjectionMatrix();
  cam.updateMatrixWorld(true);
};

/** Puts the canvas's camera on `orbit` for this frame. */
export const OrbitCamera: React.FC<{orbit: Orbit}> = ({orbit}) => {
  const camera = useThree((s) => s.camera) as PerspectiveCamera;
  useLayoutEffect(() => {
    placeCamera(camera, orbit);
  }, [camera, orbit]);
  return null;
};

/** Where a 3D point lands on the 1080x1920 frame (px), seen from `orbit`: for a look's plan (labels on objects). */
export const project = (point: [number, number, number], orbit: Orbit): [number, number] => {
  const cam = new PerspectiveCamera();
  placeCamera(cam, orbit);
  const v = new Vector3(...point).project(cam);
  return [((v.x + 1) / 2) * W, ((1 - v.y) / 2) * H];
};

/** Where a shot's subject must stay: inside the frame's sides, below YouTube's top bar, above its title and buttons. */
export const STAGE = {x0: 60, x1: W - 60, y0: 230, y1: 1430} as const;

/** A key object's place, seen from the camera at one moment (`frame`), for the plan to check and log. */
export type Anchor = {id: string; point: [number, number, number]; orbit: Orbit; frame: number};

/** Each anchor's place on the frame, and a problem for each one off the stage. */
export const placeAnchors = (anchors: Anchor[]): {placed: {id: string; frame: number; x: number; y: number}[]; problems: string[]} => {
  const placed = anchors.map(({id, point, orbit, frame}) => {
    const [x, y] = project(point, orbit);
    return {id, frame, x: Math.round(x), y: Math.round(y)};
  });
  const problems = placed
    .filter(({x, y}) => x < STAGE.x0 || x > STAGE.x1 || y < STAGE.y0 || y > STAGE.y1)
    .map(({id, frame, x, y}) => `${id} is off the stage at frame ${frame} (${x}, ${y})`);
  return {placed, problems};
};
