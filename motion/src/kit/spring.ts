import {spring} from 'remotion';

// How things land. Your looks: things spring, pop, rise or draw on, and nothing fades; "one bounce moment per
// shot", so `pop` (the overshoot your specs ask for, "about 10%") is for the shot's event and `snap` (a small
// overshoot) / `soft` (none) for everything else.
export type Feel = 'pop' | 'snap' | 'soft';

// measured at 30 fps: pop overshoots 9.9% (peak at frame 8), snap 4.8%, soft 0; at rest
// (CALM) after 19, 12 and 21 frames
export const FEELS: Record<Feel, {damping: number; stiffness: number; mass: number}> = {
  pop: {damping: 15.5, stiffness: 190, mass: 0.9},
  snap: {damping: 20, stiffness: 260, mass: 0.8},
  soft: {damping: 40, stiffness: 120, mass: 1},
};

/** 0 before `at`, then springs to 1 with the feel's overshoot. */
export const springAt = (frame: number, at: number, fps: number, feel: Feel = 'pop'): number =>
  frame < at ? 0 : spring({frame: frame - at, fps, config: FEELS[feel]});

/** At rest: from here on it moves less than 0.5% of its travel (half a pixel on a 100-px move). */
export const CALM = 0.005;

/** Frames until a spring of this feel is at rest. */
export const settleFrames = (fps: number, feel: Feel = 'pop'): number => {
  for (let f = 1; f < fps * 4; f++) {
    let calm = true;
    for (let g = f; g < f + fps; g++) {
      if (Math.abs(spring({frame: g, fps, config: FEELS[feel]}) - 1) > CALM) {
        calm = false;
        break;
      }
    }
    if (calm) return f;
  }
  return fps * 4;
};
