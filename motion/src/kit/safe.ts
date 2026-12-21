// The 9:16 frame and where things may go.
//   0 - 230    YouTube's top bar: nothing here
//   230 - 1430 the look's title, its stage and the captions; all text inside x 110 - 970 (your Blueprint spec's box)
//   1430 - 1920 the scene may go on, but no text: YouTube's title and buttons sit here
export const W = 1080;
export const H = 1920;
export const FPS = 30;
export const SAFE = {x0: 110, x1: 970, y0: 230, y1: 1430} as const;
export const SAFE_W = SAFE.x1 - SAFE.x0;

/** Still frames before a cut (at least), and at the end of the video's last shot. */
export const HOLD_BEFORE_CUT = 10;
export const HOLD_AT_END = FPS;
