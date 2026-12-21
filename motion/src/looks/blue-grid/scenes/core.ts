// What every Blue Grid scene is made with: what a scene has to say about itself, its camera, and how things brake and
// start. Directions: east is to the right (+x) everywhere; on a globe, turning by +y carries its face to the east.
import type React from 'react';
import type {V3} from '../../../kit/blocks';
import type {Orbit} from '../../../kit/camera';
import {easeOutCubic, mix, settle} from '../../../kit/ease';
import {H, W} from '../../../kit/safe';
import type {Dim} from '../stage';

/** What a scene knows about its shot: its beats (frames), the frame it rests from, what it was given. */
export type Cue = {b: Record<string, number>; restAt: number; slots: Record<string, unknown>};
/** Where a callout's rule runs: above or below its dot at `y` on the frame, to the left or the right. Without `y` it
 * runs straight out to the side. */
export type Side = {up: boolean; left: boolean; y?: number};
export type SceneDef = {
  needs: string[]; // beats it can't do without
  orbit: (f: number, q: Cue) => Orbit;
  spots: (f: number, q: Cue) => Record<string, V3>; // what a callout can point at, now
  sides: Record<string, Side>;
  Body: React.FC<{f: number; w: number; q: Cue}>; // f: the frame; w: the scene's own time, which eases to a stop at the hold
  count?: (f: number, q: Cue) => number; // how far its number has counted (0-1), when it goes with something in the scene
  dims?: (f: number, q: Cue, o: Orbit) => Dim[];
  Over?: React.FC<{f: number; q: Cue; o: Orbit}>; // drawn on the frame, over the scene
  reach: number; // how far its shadows have to reach (units)
  scroll?: (w: number, q: Cue) => [number, number]; // the sheet sliding by: how far (px) and how fast (px a frame)
  shade?: number; // the frame's height below which the scene sinks into the blue, so the captions stay clear
};

const FOV = 26;
export const rad = Math.PI / 180;

/** A camera that shows `width` units across the frame at its target, which sits at `y` on the frame. */
export const view = (target: V3, width: number, azimuth: number, elevation: number, y = 860, x = 540): Orbit => ({
  target, radius: (H / 2 / Math.tan((FOV * Math.PI) / 360)) / (W / width), azimuth, elevation, fov: FOV, middle: [x, y], near: Math.max(0.3, width * 0.35), far: width * 14,
});

/** One move from a to b, already going on the first frame and at rest at the hold. */
export const move = (a: Orbit, b: Orbit) => (f: number, q: Cue): Orbit => {
  const t = settle(f + 4, q.restAt + 4, easeOutCubic);
  return {
    ...b, target: [0, 1, 2].map((k) => mix(a.target[k], b.target[k], t)) as V3, radius: mix(a.radius, b.radius, t), azimuth: mix(a.azimuth, b.azimuth, t), elevation: mix(a.elevation, b.elevation, t),
    middle: [mix(a.middle![0], b.middle![0], t), mix(a.middle![1], b.middle![1], t)],
  };
};

/** A turn that goes at `speed` (a frame) until `stop`, then brakes hard, rocks back a little and stands. */
export const brake = (w: number, stop: number, speed: number, over = 5): number => {
  if (w <= stop) return speed * w;
  const d = w - stop;
  return speed * stop + speed * over * 0.5 * (1 - Math.exp(-d / (over * 0.35))) * (1 + 0.5 * Math.exp(-d / 5) * Math.sin(d * 0.55));
};
/** A turn that stands until `go`, then starts with a jerk. */
export const jerk = (w: number, go: number, speed: number): number => (w <= go ? 0 : speed * (w - go - 4 * (1 - Math.exp(-(w - go) / 4))));
/** A point turned about z (degrees, anticlockwise). */
export const turned = ([x, y, z]: V3, deg: number): V3 => [x * Math.cos(deg * rad) - y * Math.sin(deg * rad), x * Math.sin(deg * rad) + y * Math.cos(deg * rad), z];
