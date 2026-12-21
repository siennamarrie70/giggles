// The Earth under your feet: the globe with its equator running over the top from left to right (the south towards the
// viewer) and one person standing on it. He rides it to the east; then the pull down on him beside the pull outwards.
import React from 'react';
import type {V3} from '../../../kit/blocks';
import {project} from '../../../kit/camera';
import {clamp, easeInOutSine, easeOutCubic, mix} from '../../../kit/ease';
import {seeded} from '../../../kit/random';
import {H, W} from '../../../kit/safe';
import {springAt} from '../../../kit/spring';
import {around, facing, Globe} from '../globe';
import {Flow, Line, Person, Point, STANDING} from '../pieces';
import {C} from '../stage';
import {Cue, move, rad, SceneDef, turned, view} from './core';

const ME = 0.46; // a person's height on this Earth
const UNDER = 22; // the longitude under him

/** `a`: degrees it has turned from the place where UNDER is on top. */
const Planet: React.FC<{a: number}> = ({a}) => (
  <group rotation={[-Math.PI / 2, 0, 0]}><Globe turn={facing(UNDER) + a * rad} /></group>
);
/** A line over the top, along a latitude, from one angle (degrees from the top, to the right) to another. */
const over = (lat: number, from: number, to: number, r: number, seed: number, width = 1): Line => ({
  pts: Array.from({length: 30}, (_, k) => {
    const [x, y, z] = around(mix(from, to, k / 29), lat, r);
    return [x, z, -y] as V3;
  }),
  scale: 2.6, seed, width,
});
const RIDE = [over(0, -84, 62, 1.045, 1, 1.5), over(-13, -78, 58, 1.045, 2), over(-26, -72, 52, 1.045, 3, 0.8), over(12, -76, 56, 1.045, 4, 0.8)];
const rideAt = (w: number, q: Cue) => mix(-34, 8, easeInOutSine(clamp((w + 30) / (q.restAt + 30))));

export const ride: SceneDef = {
  needs: ['go'],
  orbit: move(view([-0.12, 0.98, 0], 2.75, -12, 15, 880), view([0.02, 1.0, 0], 2.45, 6, 12, 900)),
  spots: (f, q) => ({you: turned([0, 1 + ME * 0.86, 0], -rideAt(Math.min(f, q.restAt), q)), equator: [Math.sin(-40 * rad) * 1.03, Math.cos(-40 * rad) * 1.03, 0]}),
  sides: {you: {up: true, left: false, y: 560}, equator: {up: true, left: true, y: 700}},
  Body: ({w, q}) => {
    const a = rideAt(w, q);
    return (
      <>
        <Planet a={a} />
        <Person at={turned([0, 1.018, 0], -a)} tall={ME} turn={[0, 0, -a * rad]} pose={{...STANDING, yaw: 0.95, left: {up: 0.45, out: 0.3, bend: 0.5}, right: {up: -0.3, out: 0.3, bend: 0.3}, look: 0.2, stride: 0.16}} />
        {RIDE.map((l, k) => {
          const [p1, p2] = [l.pts[28], l.pts[29]];
          return (
            <React.Fragment key={k}>
              <Flow line={l} head={easeInOutSine(clamp((w - q.b.go - k * 2) / 26))} run={w * 1.6} />
              <Point at={p2.map((v, i) => v + (v - p1[i]) * 0.9) as V3} dir={p2.map((v, i) => v - p1[i]) as V3} size={0.075 * (l.width ?? 1) ** 0.6} show={springAt(w, q.b.go + k * 2 + 24, 30, 'pop')} />
            </React.Fragment>
          );
        })}
      </>
    );
  },
  reach: 1.7, shade: 1170,
};

const RAIN: Line[] = (() => { // the pull is everywhere: thin lines coming down onto the ground
  const rnd = seeded(4);
  return [-0.9, -0.7, 0.26, 0.5, 0.74, 0.94].map((x, k): Line => {
    const z = -0.22 - 0.3 * rnd();
    const y = Math.sqrt(Math.max(0.02, 1 - x * x - z * z)) + 0.03;
    const high = y + 1.15 + 0.2 * rnd();
    return {pts: [0, 0.33, 0.66, 1].map((t) => [x, mix(high, y, t), z] as V3), scale: 1.5, seed: k, width: 0.7};
  });
})();
const PULL_X = -0.47;
const PULL: Line = {pts: [0, 0.3, 0.6, 1].map((t) => [PULL_X, mix(2.04, 1.12, t), 0.12] as V3), scale: 2.2, width: 4.2, seed: 2, heat: [0.45, 1]};
const PUSH: V3 = [0.4, 0.955, 0.16]; // where the tiny pull outwards stands

export const pull: SceneDef = {
  needs: ['down'],
  orbit: move(view([-0.04, 1.36, 0], 2.15, 14, 11, 830), view([-0.02, 1.36, 0], 1.98, 1, 8, 840)),
  spots: () => ({gravity: [PULL_X + 0.055, 1.6, 0.12], outward: [PUSH[0], PUSH[1] - 0.073, PUSH[2]], you: [0, 1.4, 0]}),
  sides: {gravity: {up: true, left: false, y: 600}, outward: {up: false, left: false, y: 1235}, you: {up: true, left: false, y: 560}},
  Body: ({w, q}) => {
    const fall = clamp((w - q.b.down) / 12);
    const press = Math.exp(-Math.max(0, w - q.b.down - 11) / 7) * (fall >= 1 ? 1 : 0); // it lands: he gives at the knees
    const arm = {up: 0.1, out: 0.16 + 0.35 * press, bend: 0.2};
    return (
      <>
        <Planet a={6} />
        <Person at={[0, 1.018, 0]} tall={ME} pose={{...STANDING, yaw: 0.35, crouch: 0.04 + 0.32 * press, nod: 0.25 * press, lean: 0.12 * press, left: arm, right: arm}} />
        {RAIN.map((l, k) => (
          <React.Fragment key={k}>
            <Flow line={l} head={easeOutCubic(clamp((w - 2 - k * 2) / 20))} run={w * 1.4} />
            <Point at={[l.pts[3][0], l.pts[3][1] - 0.035, l.pts[3][2]]} dir={[0, -1, 0]} size={0.065} show={springAt(w, 20 + k * 2, 30, 'pop')} />
          </React.Fragment>
        ))}
        <Flow line={PULL} head={fall ** 1.6} run={w * 1.4} />
        <Point at={[PULL_X, 0.94, 0.12]} dir={[0, -1, 0]} size={0.24} hot={1} show={springAt(w, q.b.down + 10, 30, 'pop')} />
        <Point at={[PUSH[0], PUSH[1] + 0.022, PUSH[2]]} dir={[0, 1, 0]} size={0.024} hot={0.2} />
      </>
    );
  },
  Over: ({f, q, o}) => { // a ring round what's too small to see
    const at = q.b.part2;
    if (at === undefined || f < at - 4) return null;
    const [x, y] = project([PUSH[0], PUSH[1] + 0.012, PUSH[2]], o);
    return <svg width={W} height={H} style={{position: 'absolute'}}><circle cx={x} cy={y} r={46 * springAt(f, at - 4, 30, 'pop')} fill="none" stroke={C.ink} strokeWidth={3.4} /></svg>;
  },
  reach: 1.4, shade: 1190,
};
