// What every shot is given (by tools/make/motion.py, from Agent 3B's shot plan and Agent 3D's word times), and the plan
// it hands back (its beat log: when each beat fires, where every piece of text sits), which the Reviewer checks.

/** A spoken word: its text and the frame it starts on (counted from the shot's first frame). */
export type Word = {text: string; frame: number};

/** Words shown together as a caption, from `from` to `to` (frames). */
export type CaptionGroup = {from: number; to: number; words: Word[]};

export type ShotProps = {
  id: string; // the shot's id (seeds its scatter)
  frames: number; // its length
  beats: Record<string, number>; // named moments -> frame (each on a spoken word)
  captions: CaptionGroup[]; // [] = none
  last: boolean; // the video's last shot: its final second holds still
  slots: Record<string, unknown>; // the look's own inputs (the "[YOUR ...]" parts of your prompts)
  plan?: Plan; // filled in by the look's calculateMetadata
};

export type TextBox = {
  id: string;
  text: string;
  box: [number, number, number, number]; // x0, y0, x1, y1 in px
  from: number; // first frame it's on screen
  to: number; // last frame
  size: number; // px
};

export type CaptionLayout = {
  from: number;
  to: number;
  size: number;
  lines: {words: Word[]; y: number; width: number}[];
};

export type Plan = {
  look: string;
  frames: number;
  beats: Record<string, number>;
  restAt: number; // the frame everything is still from (the hold)
  texts: TextBox[];
  captions: CaptionLayout[];
  palette: string[]; // the only colours the look may use
  anchors?: {id: string; frame: number; x: number; y: number}[]; // where its key objects are on the frame (3D looks)
  problems: string[]; // what the plan itself found wrong (text too long to fit, a beat outside the shot ...)
};

/** The beat `name`, or `fallback` (a beat that wasn't given is noted as a problem by the look's plan). */
export const beat = (props: ShotProps, name: string, fallback: number): number =>
  typeof props.beats[name] === 'number' ? props.beats[name] : fallback;
