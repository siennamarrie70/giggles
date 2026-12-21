// Timing helpers. Every motion in a look is a function of the frame number only (Remotion renders frames out of order
// and in parallel), never of a clock or of what was drawn before.

export type Ease = (t: number) => number;

export const clamp = (x: number, lo = 0, hi = 1): number => Math.min(hi, Math.max(lo, x));
export const mix = (a: number, b: number, t: number): number => a + (b - a) * t;

export const linear: Ease = (t) => t;
export const easeInCubic: Ease = (t) => t ** 3;
export const easeOutCubic: Ease = (t) => 1 - (1 - t) ** 3;
export const easeOutQuart: Ease = (t) => 1 - (1 - t) ** 4;
export const easeOutQuint: Ease = (t) => 1 - (1 - t) ** 5;
export const easeInOutCubic: Ease = (t) => (t < 0.5 ? 4 * t ** 3 : 1 - (-2 * t + 2) ** 3 / 2);
export const easeInOutSine: Ease = (t) => -(Math.cos(Math.PI * t) - 1) / 2;

/** 0 before `start`, 1 after `end`, eased in between. */
export const ramp = (frame: number, start: number, end: number, ease: Ease = linear): number =>
  ease(clamp((frame - start) / Math.max(1e-6, end - start)));

/**
 * The shot's one camera move: already moving on frame one, fastest at the start, coming to rest at `restAt`
 * (your looks: "already moving at frame one", "eases to rest", "the last frames hold completely still").
 */
export const settle = (frame: number, restAt: number, ease: Ease = easeOutCubic): number => ramp(frame, 0, restAt, ease);
