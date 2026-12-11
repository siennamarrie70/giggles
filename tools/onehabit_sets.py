"""
The pieces the new places share (your script writer's world, 2026-12-02): walls, floors, windows, doors, seats, tables,
shelves, screens and the clutter that shows how he lives, drawn as the clips' places are: flat dark colours, ink lines, one
light doing the mood. Night, dawn and day each have their own colours; nothing is ever drained grey.

Everything draws on a Canvas at the clips' frame (1920 x 1080); x and y in px.
"""

import math

import numpy as np

import onehabit_fx as F
import onehabit_objects as OB
import onehabit_rig as R
from onehabit_rig import INK, Canvas, catmull, ell, hexc

W, H, SS = F.W, F.H, F.SS

# a room's colours by its light: (wall top, wall bottom, floor top, floor bottom, its furniture's dark, its light)
PALETTES = {
    "cold": {"night": ("#1A222D", "#10151C", "#151B24", "#0B0E13", "#202833", "#3D6E9E"),
             "dawn": ("#3A4658", "#262E39", "#2F3843", "#1D242D", "#34404E", "#FFB45A"),
             "day": ("#5C7088", "#445468", "#4A5563", "#2E3641", "#52637A", "#CFE3F0")},
    "warm": {"night": ("#2C251F", "#1B1714", "#2A231E", "#16120F", "#3A2F26", "#F5A623"),
             "dawn": ("#6A5846", "#4A3C30", "#4E4034", "#2E261F", "#5E4C3A", "#FFC46A"),
             "day": ("#A08A6E", "#7E6A52", "#6E5C48", "#463A2E", "#8A745A", "#FFE2B0")},
    "sick": {"night": ("#29372F", "#17201B", "#1F2822", "#0F1411", "#2E3B33", "#B4C254"),
             "dawn": ("#4E5E50", "#364238", "#3C4740", "#252C27", "#4A5A4E", "#FFC46A"),
             "day": ("#7E9080", "#5E6E62", "#5A665C", "#39423C", "#6E8072", "#E9EFC0")},
    "clean": {"night": ("#232C3A", "#161C26", "#1C232E", "#0F131A", "#2C3746", "#F5C88A"),
              "dawn": ("#C9B79E", "#A8977E", "#8C7A64", "#5E5142", "#B9A68C", "#FFC46A"),
              "day": ("#D6DDE2", "#B4BEC6", "#9AA4AC", "#6A747C", "#C4CDD4", "#FFE9C4")},
}


def pal(name: str, light: str) -> dict:
    top, bottom, f0, f1, dark, lamp = PALETTES[name].get(light) or PALETTES[name]["night"]
    return {"top": hexc(top), "bottom": hexc(bottom), "floor0": hexc(f0), "floor1": hexc(f1), "dark": hexc(dark),
            "lamp": hexc(lamp)}


def room(p: dict, floor_y: float, boards: bool = False) -> Canvas:
    """A room's wall and floor."""
    cv = Canvas(W, H, SS, R.gradient(W, H, p["top"], p["bottom"], SS), 1.0)
    F.vgrad(cv, 0, floor_y, W, H, p["floor0"], p["floor1"], 14)
    if boards:
        for k in range(9):
            xx = W * (k / 8)
            cv.stroke([(W / 2 + (xx - W / 2) * 0.55, floor_y), (W / 2 + (xx - W / 2) * 1.25, H)], R.scaled(p["floor0"], 0.82), 3,
                      wobble=0.0)
    cv.fill([(0, floor_y - 12), (W, floor_y - 12), (W, floor_y), (0, floor_y)], R.scaled(p["top"], 0.75))
    cv.stroke([(0, floor_y), (W, floor_y)], INK, 5, wobble=0.0)
    return cv


def window(cv, x0, y0, x1, y1, light: str, seed: int = 3, frame: bool = True, spill=None):
    """A window onto the city at its light; spill: the floor points its light reaches."""
    if light == "night":
        F.vgrad(cv, x0, y0, x1, y1, hexc("#0D1724"), hexc("#1C2C42"), 20)
        F.skyline(cv, x0, y0, x1, y1, hexc("#0A111B"), lit=hexc("#C9A25A"), seed=seed)
    elif light == "dawn":
        F.vgrad(cv, x0, y0, x1, y1, hexc("#BFD8EA"), hexc("#F3C890"), 20)
        F.skyline(cv, x0, y0, x1, y1, hexc("#8FA0B4"), seed=seed)
    else:
        F.vgrad(cv, x0, y0, x1, y1, hexc("#8FBDDC"), hexc("#DCE7EE"), 18)
        for cx, cy, r in ((0.25, 0.25, 0.09), (0.36, 0.22, 0.07), (0.72, 0.42, 0.08)):
            cv.fill(ell(x0 + (x1 - x0) * cx, y0 + (y1 - y0) * cy, r * (x1 - x0) * 1.6, r * (x1 - x0), 24), hexc("#F2F5F7"))
        F.skyline(cv, x0, y0, x1, y1, hexc("#7E93A8"), seed=seed, heights=[(0.0, 0.25, 0.14), (0.28, 0.22, 0.20), (0.6, 0.4, 0.12)])
    if frame:
        F.window_frame(cv, x0, y0, x1, y1, ymid=y0 + (y1 - y0) * 0.5)
    if spill is not None:
        col = {"night": hexc("#3D6E9E"), "dawn": hexc("#FFB45A")}.get(light, hexc("#CFE3F0"))
        cv.light([(x0, y0), (x1, y0), *spill], col, {"night": 0.08, "dawn": 0.18}.get(light, 0.12), 60)


def door(cv, x0, x1, y0, y1, col, glass: bool = False):
    cv.part([(x0 - 14, y0 - 14), (x1 + 14, y0 - 14), (x1 + 14, y1), (x0 - 14, y1)], R.scaled(col, 0.6), 5)
    cv.part([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], col, 5)
    w, h = x1 - x0, y1 - y0
    if glass:
        F.vgrad(cv, x0 + 0.2 * w, y0 + 0.1 * h, x1 - 0.2 * w, y0 + 0.45 * h, hexc("#D3E6EE"), hexc("#8DB2C6"), 10)
        cv.stroke([(x0 + 0.2 * w, y0 + 0.1 * h), (x1 - 0.2 * w, y0 + 0.1 * h), (x1 - 0.2 * w, y0 + 0.45 * h),
                   (x0 + 0.2 * w, y0 + 0.45 * h)], INK, 4, closed=True, wobble=0.0)
    else:
        for a, b in ((0.08, 0.42), (0.52, 0.92)):
            cv.stroke([(x0 + 0.18 * w, y0 + a * h), (x1 - 0.18 * w, y0 + a * h), (x1 - 0.18 * w, y0 + b * h),
                       (x0 + 0.18 * w, y0 + b * h)], R.scaled(col, 0.72), 4, closed=True, wobble=0.0)
    cv.part(ell(x1 - 0.12 * w, y0 + 0.53 * h, 10, 10, 18), hexc("#C9B27A"), 3)


def picture(cv, x0, y0, x1, y1, seed=1, frame="#2A221C"):
    cv.part([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], hexc(frame), 4)
    m = 0.10 * (x1 - x0)
    F.vgrad(cv, x0 + m, y0 + m, x1 - m, y1 - m, hexc("#5D7A96"), hexc("#C9A879"), 10)
    rng = np.random.default_rng(seed)
    pts = [(x0 + m, y1 - m)] + [(x0 + m + (x1 - x0 - 2 * m) * u, y1 - m - (y1 - y0) * rng.uniform(0.15, 0.5))
                                for u in np.linspace(0, 1, 5)] + [(x1 - m, y1 - m)]
    cv.fill(pts, hexc("#3D4A5C"))


def poster(cv, x0, y0, x1, y1, col="#7A2E6A", seed=1):
    cv.part([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], hexc(col), 4)
    cx, cy, w = (x0 + x1) / 2, (y0 + y1) / 2, x1 - x0
    rng = np.random.default_rng(seed)
    cv.fill(ell(cx, cy - 0.05 * w, 0.28 * w, 0.28 * w, 30), R.scaled(hexc(col), 1.6))
    for k in range(3):
        a = rng.uniform(0, 6.283)
        cv.stroke([(cx + 0.1 * w * math.cos(a), cy + 0.1 * w * math.sin(a)), (cx + 0.36 * w * math.cos(a), cy + 0.36 * w * math.sin(a))],
                  hexc("#F5C542"), 5)
    cv.stroke([(x0 + 0.15 * w, y1 - 0.14 * w), (x1 - 0.15 * w, y1 - 0.14 * w)], hexc("#EDE6D3"), 6)


def sofa(cv, x0, x1, seat_y, floor_y, col, back_h=190):
    """A sofa facing us: its back, its arms, its seat (people sit in front of it, over it)."""
    dark = R.scaled(col, 0.72)
    cv.part(catmull([(x0 + 20, seat_y + 30), (x0 + 10, seat_y - back_h + 30), (x0 + 60, seat_y - back_h), (x1 - 60, seat_y - back_h),
                     (x1 - 10, seat_y - back_h + 30), (x1 - 20, seat_y + 30)], closed=True, n=6), col, 6)
    mid = (x0 + x1) / 2
    cv.stroke(catmull([(mid, seat_y - back_h + 16), (mid + 4, seat_y - back_h / 2), (mid, seat_y)], n=6), dark, 5)
    cv.part([(x0 + 24, seat_y - 8), (x1 - 24, seat_y - 8), (x1 - 14, seat_y + 54), (x0 + 14, seat_y + 54)], R.scaled(col, 1.12), 6)
    cv.stroke([(mid, seat_y - 8), (mid, seat_y + 52)], dark, 5)
    cv.part([(x0 + 14, seat_y + 54), (x1 - 14, seat_y + 54), (x1 - 20, floor_y - 10), (x0 + 20, floor_y - 10)], dark, 6)
    for sd, ax in ((-1, x0), (1, x1)):
        cv.part(catmull([(ax - 44, floor_y - 10), (ax - 52, seat_y - 60), (ax - 20, seat_y - 92), (ax + 26, seat_y - 78),
                         (ax + 34, floor_y - 10)], closed=True, n=6), R.scaled(col, 0.92), 6)
    for fx in (x0 + 30, x1 - 30):
        cv.fill([(fx - 10, floor_y - 12), (fx + 10, floor_y - 12), (fx + 8, floor_y + 6), (fx - 8, floor_y + 6)], INK)


def low_table(cv, x0, x1, y, floor_y, col="#4A3626"):
    c = hexc(col)
    cv.part([(x0, y), (x1, y), (x1 + 14, y + 26), (x0 - 14, y + 26)], R.scaled(c, 1.15), 5)
    cv.part([(x0 - 14, y + 26), (x1 + 14, y + 26), (x1 + 14, y + 44), (x0 - 14, y + 44)], R.scaled(c, 0.75), 5)
    for fx in (x0 + 20, x1 - 20):
        cv.part([(fx - 9, y + 44), (fx + 9, y + 44), (fx + 6, floor_y + 40), (fx - 6, floor_y + 40)], R.scaled(c, 0.6), 4)


def clutter(cv, x0, x1, y, S, seed=1, n=9):
    """What he's got through, on a surface: cans, bottles, boxes, crisp bags."""
    rng = np.random.default_rng(seed)
    xs = np.sort(rng.uniform(x0, x1, n))
    for k, x in enumerate(xs):
        kind = rng.integers(0, 6)
        if kind <= 1:
            OB.can(cv, (x, y - 0.22 * S), S, rng.uniform(-0.12, 0.12), ("#3F6E8F", "#A33A2B", "#2F6048")[k % 3])
        elif kind == 2:
            OB.can(cv, (x, y - 0.12 * S), S, 1.45 + rng.uniform(-0.2, 0.2), "#B38A2C")
        elif kind == 3:
            OB.bottle(cv, (x, y - 0.34 * S), S, rng.uniform(-0.06, 0.06))
        elif kind == 4:
            OB.crisps(cv, (x, y - 0.16 * S), 0.8 * S, 1.3 + rng.uniform(-0.3, 0.3))
        else:
            cv.part([(x - 0.42 * S, y - 0.12 * S), (x + 0.42 * S, y - 0.12 * S), (x + 0.42 * S, y), (x - 0.42 * S, y)],
                    hexc("#C9A36E"), 4)
            cv.stroke([(x - 0.30 * S, y - 0.06 * S), (x + 0.20 * S, y - 0.06 * S)], hexc("#B8452E"), 4)


def litter(cv, pts, S, seed=1):
    """Rubbish on the floor: cans on their side, paper balls, boxes."""
    rng = np.random.default_rng(seed)
    for k, (x, y) in enumerate(pts):
        if k % 3 == 0:
            OB.can(cv, (x, y - 0.12 * S), S, 1.5 + rng.uniform(-0.4, 0.4), ("#3F6E8F", "#A33A2B")[k % 2])
        elif k % 3 == 1:
            R.paper_ball(cv, x, y - 0.10 * S, 0.14 * S, 4 + k)
        else:
            cv.part([(x - 0.4 * S, y - 0.20 * S), (x + 0.36 * S, y - 0.26 * S), (x + 0.42 * S, y - 0.04 * S),
                     (x - 0.36 * S, y)], hexc("#B08A58"), 4)


def rug(cv, cx, cy, rx, ry, col):
    cv.fill(ell(cx, cy, rx, ry, 60), hexc(col), 0.85)
    cv.stroke(ell(cx, cy, rx * 0.86, ry * 0.8, 60), R.scaled(hexc(col), 1.4), 4, closed=True, wobble=0.0)


def lamp_floor(cv, x, floor_y, lit, warm="#F5A623"):
    cv.part(ell(x, floor_y + 4, 52, 12, 30), hexc("#1B1E23"), 4)
    cv.stroke([(x, floor_y), (x, floor_y - 430)], hexc("#1B1E23"), 10, wobble=0.0)
    cv.part([(x - 40, floor_y - 500), (x + 40, floor_y - 500), (x + 74, floor_y - 410), (x - 74, floor_y - 410)],
            hexc("#E8C27A") if lit else hexc("#39414C"), 5)
    if lit:
        cv.glow(x, floor_y - 440, 300, hexc(warm), 0.42, ry=220)
        cv.light([(x - 60, floor_y - 410), (x + 60, floor_y - 410), (x + 240, floor_y + 60), (x - 240, floor_y + 60)], hexc(warm),
                 0.13, 50)


def shelf(cv, x0, x1, y, books=True, seed=1):
    cv.part([(x0, y), (x1, y), (x1, y + 18), (x0, y + 18)], hexc("#2A221C"), 4)
    if books:
        rng = np.random.default_rng(seed)
        x = x0 + 14
        cols = ["#2B5A78", "#8A3A2E", "#5E6E3A", "#B38A2C", "#4A3A68", "#6E707A"]
        while x < x1 - 40:
            w, h = rng.uniform(18, 34), rng.uniform(70, 110)
            cv.part([(x, y - h), (x + w, y - h), (x + w, y), (x, y)], hexc(cols[int(rng.integers(0, 6))]), 3)
            x += w + (2 if rng.random() < 0.8 else 46)


def screen_light(cv, x, y, t, col="#5AA7D8", r=520, a=0.16, seed=0):
    """A screen's flicker on the room (a TV, a game)."""
    f = 0.65 + 0.20 * math.sin(t * 7.1 + seed) + 0.15 * math.sin(t * 17.3 + 1.7 * seed)
    cv.glow(x, y, r, hexc(col), a * f, ry=r * 0.7)


def counter_front(cv, x0, x1, top, depth, bottom, col, edge=1.25):
    """A counter's or a table's front: its top as a band, its face down to `bottom`."""
    c = hexc(col) if isinstance(col, str) else col
    cv.part([(x0 + 10, top), (x1 - 10, top), (x1, top + depth), (x0, top + depth)], R.scaled(c, edge), 5)
    cv.fill([(x0, top + depth), (x1, top + depth), (x1, bottom), (x0, bottom)], R.scaled(c, 0.72))
    cv.stroke([(x0, top + depth), (x1, top + depth)], R.scaled(c, edge * 1.15), 4, wobble=0.02)
    cv.stroke([(x0, bottom), (x0, top + depth), (x1, top + depth), (x1, bottom)], INK, 5, wobble=0.0)
