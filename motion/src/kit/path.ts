// Motion through given points: something (a chart's tip, a timeline's playhead) that has to be at `value` on frame
// `frame` for each knot, each on a spoken word, moving smoothly in between: never backwards, never overshooting a
// knot, and at each knot with the speed it's given (`slope`, value per frame) or a natural one.

export type Knot = {frame: number; value: number; slope?: number};

/** A function of the frame through the knots (cubic Hermite, kept monotone); before the first knot it holds the
 * first value, after the last the last. */
export const through = (knots: Knot[]): ((frame: number) => number) => {
  const k = [...knots].sort((a, b) => a.frame - b.frame);
  const n = k.length;
  if (n === 0) return () => 0;
  if (n === 1) return () => k[0].value;
  const secant = k.slice(0, -1).map((a, i) => (k[i + 1].value - a.value) / Math.max(1e-9, k[i + 1].frame - a.frame));
  const slopes = k.map((p, i) => {
    if (p.slope !== undefined) return p.slope;
    if (i === 0) return secant[0];
    if (i === n - 1) return secant[n - 2];
    const a = secant[i - 1];
    const b = secant[i];
    return a * b <= 0 ? 0 : (2 * a * b) / (a + b); // harmonic mean: no overshoot
  });
  // keep each segment monotone (Fritsch-Carlson): a slope may be at most 3x its segment's secant
  for (let i = 0; i < n - 1; i++) {
    const s = secant[i];
    if (s === 0) {
      slopes[i] = 0;
      slopes[i + 1] = 0;
      continue;
    }
    slopes[i] = Math.sign(s) * Math.min(Math.abs(slopes[i]), 3 * Math.abs(s));
    slopes[i + 1] = Math.sign(s) * Math.min(Math.abs(slopes[i + 1]), 3 * Math.abs(s));
  }
  return (frame: number) => {
    if (frame <= k[0].frame) return k[0].value;
    if (frame >= k[n - 1].frame) return k[n - 1].value;
    let i = 0;
    while (frame > k[i + 1].frame) i++;
    const h = k[i + 1].frame - k[i].frame;
    const t = (frame - k[i].frame) / h;
    const t2 = t * t;
    const t3 = t2 * t;
    return (
      (2 * t3 - 3 * t2 + 1) * k[i].value +
      (t3 - 2 * t2 + t) * h * slopes[i] +
      (-2 * t3 + 3 * t2) * k[i + 1].value +
      (t3 - t2) * h * slopes[i + 1]
    );
  };
};
