// The things Pencil to Blueprint can draw, side view, as strokes in a 100-wide box (x right, y up, the ground at 0):
// light construction axes first, then outlines, joints and a little hatching. Each also says where its dimensions go.
export type Pt = [number, number];
export type Stroke = {
  kind: 'ground' | 'axis' | 'outline' | 'hatch' | 'guide'; // guide: the circle that bends into the angle dimension
  pts: Pt[];
  smooth?: boolean; // a curve through the points (else straight edges, each with overshooting ends)
  closed?: boolean;
};
export type Dim =
  | {type: 'h'; from: number; to: number; y: number} // below the ground: y is the object's own edge it's measured from
  | {type: 'v'; from: number; to: number; x: number} // to the right
  | {type: 'angle'; at: Pt; r: number; a0: number; a1: number}; // degrees, counter-clockwise
export type Drawing = {strokes: Stroke[]; dims: Record<string, Dim>; heart: Pt}; // heart: where the ink starts

const line = (kind: Stroke['kind'], ...pts: Pt[]): Stroke => ({kind, pts});
const loop = (kind: Stroke['kind'], ...pts: Pt[]): Stroke => ({kind, pts, closed: true});
const curve = (kind: Stroke['kind'], ...pts: Pt[]): Stroke => ({kind, pts, smooth: true});
const circle = (kind: Stroke['kind'], cx: number, cy: number, r: number): Stroke => ({
  kind, smooth: true, closed: true,
  pts: Array.from({length: 16}, (_, i) => [cx + r * Math.cos((i * Math.PI) / 8 + 0.6), cy + r * Math.sin((i * Math.PI) / 8 + 0.6)] as Pt),
});
const hatch = (a: Pt, b: Pt, c: Pt, d: Pt, n: number): Stroke[] => // n strokes from edge a-b to edge c-d
  Array.from({length: n}, (_, i) => {
    const t = (i + 0.5) / n;
    return line('hatch', [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t], [c[0] + (d[0] - c[0]) * t, c[1] + (d[1] - c[1]) * t]);
  });

const ship = (): Drawing => {
  const sail = (x: number, y0: number, y1: number, w0: number, w1: number): Stroke[] => [
    line('outline', [x - w1 / 2 - 1.5, y1], [x + w1 / 2 + 1.5, y1]),
    curve('outline', [x - w1 / 2, y1], [x - (w0 + w1) / 4 + 1.6, (y0 + y1) / 2], [x - w0 / 2, y0]),
    curve('outline', [x + w1 / 2, y1], [x + (w0 + w1) / 4 + 2.6, (y0 + y1) / 2], [x + w0 / 2, y0]),
    curve('outline', [x - w0 / 2, y0], [x, y0 + 2.2], [x + w0 / 2, y0]),
  ];
  return {
    heart: [50, 34],
    strokes: [
      line('ground', [-4, 0], [108, 0]),
      line('axis', [48, -4], [48, 99]),
      line('axis', [72, 6], [72, 86]),
      line('axis', [25, 12], [25, 76]),
      curve('outline', [8, 47], [10, 30], [14, 13], [24, 3], [42, 0.4], [64, 0.6], [78, 5], [86, 16], [91, 31]),
      curve('outline', [91, 31], [80, 27.5], [66, 24], [46, 22.5], [33, 23.5]),
      line('outline', [33, 23.5], [32.5, 33], [19, 36], [18.5, 46], [8, 47]),
      curve('outline', [11, 25], [30, 16], [52, 14], [74, 17], [88, 24]),
      line('outline', [46.8, 23], [47.4, 95]), line('outline', [49.2, 23], [48.6, 95]),
      line('outline', [71, 26], [71.5, 82]), line('outline', [73, 26], [72.5, 82]),
      line('outline', [24.5, 35], [25, 73]),
      line('outline', [89, 30], [109, 44]), line('outline', [90.5, 29], [109, 44]),
      ...sail(48, 33, 56, 36, 31), ...sail(48, 60, 80, 27, 20),
      ...sail(72, 36, 55, 25, 21), ...sail(72, 59, 73, 18, 13),
      curve('outline', [12, 44], [22, 60], [36, 72]), curve('outline', [36, 72], [33, 56], [31, 40]),
      line('outline', [48.6, 95], [60, 92], [48.6, 89]), line('outline', [72.5, 82], [82, 79.5], [72.5, 77]),
      ...[32, 41, 50, 59, 68].map((x) => loop('outline', [x - 1.4, 8], [x + 1.4, 8], [x + 1.4, 11], [x - 1.4, 11])),
      circle('guide', 91, 31, 13),
      line('axis', [91, 31], [109, 31]),
      ...hatch([12, 28], [12, 38], [17, 33], [17, 43], 4),
      ...hatch([38, 36], [44, 36], [52, 54], [58, 54], 4),
    ],
    dims: {
      height: {type: 'v', from: 0, to: 95, x: 49},
      length: {type: 'h', from: 8, to: 91, y: 0},
      angle: {type: 'angle', at: [91, 31], r: 13, a0: 0, a1: 35},
    },
  };
};

const rocket = (): Drawing => ({
  heart: [50, 60],
  strokes: [
    line('ground', [6, 0], [96, 0]),
    line('axis', [50, -5], [50, 150]),
    line('axis', [30, 58], [70, 58]), line('axis', [30, 98], [70, 98]),
    line('outline', [38, 14], [38, 112]), line('outline', [62, 14], [62, 112]),
    curve('outline', [38, 112], [40.5, 124], [45, 136], [50, 143]), curve('outline', [62, 112], [59.5, 124], [55, 136], [50, 143]),
    line('outline', [38, 112], [62, 112]), line('outline', [38, 98], [62, 98]), line('outline', [38, 58], [62, 58]),
    line('outline', [38, 14], [62, 14]),
    line('outline', [38, 40], [24, 18], [24, 3], [38, 14]), line('outline', [62, 40], [76, 18], [76, 3], [62, 14]),
    line('outline', [50, 36], [50, 8]),
    curve('outline', [43, 14], [41, 8], [39.5, 4]), curve('outline', [57, 14], [59, 8], [60.5, 4]), line('outline', [39.5, 4], [60.5, 4]),
    circle('outline', 50, 104.5, 3.6),
    circle('guide', 50, 143, 15),
    ...hatch([39, 62], [39, 92], [61, 70], [61, 97], 6),
    ...hatch([26, 8], [26, 17], [36, 18], [36, 32], 3),
  ],
  dims: {
    height: {type: 'v', from: 0, to: 143, x: 51},
    width: {type: 'h', from: 24, to: 76, y: 3},
    angle: {type: 'angle', at: [50, 143], r: 15, a0: 248, a1: 292},
  },
});

const bridge = (): Drawing => {
  const tower = (x: number): Stroke[] => [
    line('outline', [x - 2, 0], [x - 1.4, 50]), line('outline', [x + 2, 0], [x + 1.4, 50]), line('outline', [x - 1.6, 50], [x + 1.6, 50]),
    line('outline', [x - 1.8, 36], [x + 1.8, 36]), loop('outline', [x - 5, 0], [x + 5, 0], [x + 5, 4], [x - 5, 4]),
  ];
  const cable = (f: (t: number) => Pt): Stroke => curve('outline', ...[0, 0.2, 0.4, 0.6, 0.8, 1].map(f));
  const sag = (x: number) => 21 + 29 * ((x - 50) / 31) ** 2;
  const side = (x: number) => 50 - 32 * ((19 - x) / 25) ** 0.92;
  return {
    heart: [50, 24],
    strokes: [
      line('ground', [-8, 0], [108, 0]),
      line('axis', [50, -5], [50, 58]), line('axis', [19, 4], [19, 60]), line('axis', [81, 4], [81, 60]),
      line('outline', [-6, 18], [106, 18]), line('outline', [-6, 15], [106, 15]),
      ...tower(19), ...tower(81),
      cable((t) => [19 + 62 * t, sag(19 + 62 * t)]),
      cable((t) => [19 - 25 * t, side(19 - 25 * t)]), cable((t) => [81 + 25 * t, side(19 - 25 * t)]),
      ...[26, 32, 38, 44, 50, 56, 62, 68, 74].map((x) => line('outline', [x, 18], [x, sag(x)])),
      ...[2, 8, 14].flatMap((x) => [line('outline', [x, 18], [x, side(x)]), line('outline', [100 - x, 18], [100 - x, side(x)])]),
      ...hatch([-5, 15.4], [40, 15.4], [-2, 17.6], [43, 17.6], 10),
    ],
    dims: {span: {type: 'h', from: 19, to: 81, y: 0}, height: {type: 'v', from: 0, to: 50, x: 83}},
  };
};

const tower = (): Drawing => {
  const tiers: [number, number, number][] = [[17, 0, 66], [12.5, 66, 108], [8, 108, 132]];
  return {
    heart: [50, 62],
    strokes: [
      line('ground', [8, 0], [94, 0]),
      line('axis', [50, -5], [50, 156]), line('axis', [26, 66], [74, 66]), line('axis', [30, 108], [70, 108]),
      ...tiers.flatMap(([w, a, b]) => [line('outline', [50 - w, a], [50 - w, b]), line('outline', [50 + w, a], [50 + w, b]), line('outline', [50 - w, b], [50 + w, b])]),
      line('outline', [49.4, 132], [49.8, 152]), line('outline', [50.6, 132], [50.2, 152]),
      ...[11, 22, 33, 44, 55].map((y) => line('outline', [33, y], [67, y])),
      ...[76.5, 87, 97.5].map((y) => line('outline', [37.5, y], [62.5, y])), line('outline', [42, 120], [58, 120]),
      loop('outline', [46, 0], [54, 0], [54, 7], [46, 7]),
      ...hatch([34, 2], [34, 60], [44, 10], [44, 65], 8), ...hatch([38.5, 68], [38.5, 100], [45, 76], [45, 107], 5),
    ],
    dims: {height: {type: 'v', from: 0, to: 152, x: 51}, width: {type: 'h', from: 33, to: 67, y: 0}},
  };
};

const wall = (): Drawing => ({
  heart: [46, 22],
  strokes: [
    line('ground', [-4, 0], [106, 0]),
    line('axis', [52, -5], [52, 62]), line('axis', [0, 30], [34, 30]),
    line('outline', [22, 0], [44, 52], [60, 52], [64, 46], [64, 6], [84, 6], [84, 0]),
    curve('outline', [44, 52], [41, 55], [38, 59], [41, 60]), curve('outline', [41, 60], [50, 59], [60, 57], [60, 52]),
    line('outline', [30, 0], [30, -6], [36, -6], [36, 0]), line('outline', [66, 0], [66, -6], [72, -6], [72, 0]),
    curve('outline', [-3, 30], [3, 32.5], [9, 30], [15, 27.5], [21, 30], [27, 32.5], [33, 30]),
    curve('outline', [-3, 21], [4, 23], [10, 21], [17, 19], [24, 21], [29, 22]),
    curve('outline', [-3, 12], [4, 14], [10, 12], [16, 10], [22, 12]),
    loop('outline', [72, 6], [82, 6], [82, 16], [72, 16]), line('outline', [70.5, 16], [77, 22], [83.5, 16]),
    circle('guide', 22, 0, 17),
    ...hatch([28, 3], [44, 42], [58, 3], [62, 42], 8),
  ],
  dims: {
    height: {type: 'v', from: 0, to: 52, x: 64},
    width: {type: 'h', from: 22, to: 84, y: 0},
    angle: {type: 'angle', at: [22, 0], r: 17, a0: 0, a1: 67},
  },
});

export const OBJECTS: Record<string, () => Drawing> = {ship, rocket, bridge, tower, wall};
