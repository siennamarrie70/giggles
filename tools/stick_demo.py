"""The first stick film (2026-12-10): the user's own nine-panel storyboard ("I want to be disciplined..." to "And I...
Never Give Up.") brought to life in their new look, the demo they asked for before any plan. All drawn in code ($0):
stick_rig (his body and poses), stick_draw (the glowing light); the sound from onehabit_sound (its CC0 recordings, the
Kevin MacLeod music already credited in assets/music/tracks.yaml, and its mastering to -17 LUFS).

    python tools/stick_demo.py                      # both films in .tmp/stick_demo: _wide (16:9) and _upright (9:16)
    python tools/stick_demo.py --only wide
    python tools/stick_demo.py --stills 1.5 8.8 19.5     # a sheet of frames to look at, both shapes
"""
from __future__ import annotations

import argparse
import math
import multiprocessing as mp
import subprocess
import sys
import tempfile
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import stick_draw as D  # noqa: E402
import stick_rig as R  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / ".tmp" / "stick_demo"
FPS = 30
END = 44.6
A = R.ANKLE_UP
SIZES = {"wide": (1920, 1080), "upright": (1080, 1920)}


# --- little helpers ----------------------------------------------------------------------------------------------------------
def ease(x: float) -> float:
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


def ramp(t: float, a: float, b: float) -> float:
    """0 before a, 1 after b, smoothly between."""
    return ease((t - a) / (b - a)) if b > a else float(t >= a)


def pulse(t: float, at: float, decay: float) -> float:
    return math.exp(-(t - at) / decay) if t >= at else 0.0


def lerp(a, b, w):
    return tuple(float(x) + (float(y) - float(x)) * w for x, y in zip(a, b))


class Cam:
    """The camera: keys (time, box on a wide frame, box on an upright one), eased between."""

    def __init__(self, keys):
        self.keys = keys

    def box(self, t: float, tall: bool):
        i = 2 if tall else 1
        ks = self.keys
        if t <= ks[0][0]:
            return ks[0][i]
        for a, b in zip(ks, ks[1:]):
            if a[0] <= t < b[0]:
                return lerp(a[i], b[i], ease((t - a[0]) / (b[0] - a[0])))
        return ks[-1][i]

    def at(self, t: float, W: int, H: int):
        return D.fit(W, H, self.box(t, H > W), 0.04)


def text_px(fr: D.Frame) -> float:
    return 0.060 * fr.H if fr.W >= fr.H else 0.064 * fr.W


def say(fr: D.Frame, t: float, spec: dict):
    """Words written on: spec {text, t0, t1 (written by), out (fading from), wide / tall (stage point, or ("screen", fx,
    fy)), color, bold, rotate, tail (a stage point the little speech mark points at), stages ((at, progress), ...)
    for words written in parts}."""
    if t < spec["t0"]:
        return
    tall = fr.H > fr.W
    vis = 1.0 - ramp(t, spec.get("out", 1e9), spec.get("out", 1e9) + 0.45)
    if vis <= 0:
        return
    if "stages" in spec:   # (written in parts, with pauses: ((by when, how much), ...))
        prog, last_t, last_p = 0.0, spec["t0"], 0.0
        for at, p in spec["stages"]:
            if t < at:
                prog = last_p + (p - last_p) * (t - last_t) / max(1e-6, at - last_t)
                break
            last_t, last_p, prog = at, p, p
    else:
        prog = (t - spec["t0"]) / max(1e-6, spec["t1"] - spec["t0"])
    pos = spec["tall"] if tall else spec["wide"]
    if pos[0] == "screen":
        P = (pos[1] * fr.W, pos[2] * fr.H)
    else:
        P = fr.px([pos])[0]
    color = spec.get("color", D.WHITE)
    px = text_px(fr) * spec.get("scale", 1.0)
    jit = (0.0, 0.0)
    if color == D.RED:   # (the shadows' words never sit still)
        rng = np.random.default_rng(int(t * 12) + hash(spec["text"]) % 997)
        jit = tuple(rng.normal(0, px * 0.035, 2))
    box = D.words(fr, spec["text"], P, px, prog, color, vis, spec.get("bold", False), "center",
                  spec.get("rotate_tall" if tall else "rotate", spec.get("rotate", 0.0)), jit, spec.get("backing", 0.0))
    tgt = spec.get("tail_tall" if tall else "tail")
    if tgt is not None and prog >= 1.0:
        T = fr.px([tgt])[0]
        x0, y0, x1, y1 = box
        cx = (x0 + x1) / 2
        sx = x0 + (x1 - x0) * 0.22 if T[0] < cx else x1 - (x1 - x0) * 0.22
        sy = y1 + px * 0.25 if T[1] > y1 else y0 - px * 0.1
        d = np.array([T[0] - sx, T[1] - sy])
        L = float(np.hypot(*d))
        e = np.array([sx, sy]) + d / max(1.0, L) * min(L * 0.55, px * 1.1)
        grow = ramp(t, spec["t1"] + 0.05, spec["t1"] + 0.3)
        D.tail(fr, (sx, sy), e, bend=0.28 if T[0] < cx else -0.28, progress=grow, width_px=max(2.0, px * 0.06),
               value=0.85 * vis, color=color)


def motes(fr: D.Frame, t: float, box, n: int, seed: int, color, value: float, rise: float = 0.05, size=0.006):
    """Specks of light drifting up through a box of the stage, twinkling."""
    rng = np.random.default_rng(seed)
    x0, y0, x1, y1 = box
    for i in range(n):
        x = rng.uniform(x0, x1) + 0.03 * math.sin(t * 0.7 + i)
        y = y0 + (rng.uniform(0, 1) * (y1 - y0) + rise * t) % (y1 - y0)
        tw = 0.5 + 0.5 * math.sin(t * rng.uniform(1.5, 4.0) + i * 1.3)
        fr.disc((x, y), size * rng.uniform(0.6, 1.4), color, value * tw * rng.uniform(0.4, 1.0))


# --- 1-5: the dark (his struggle, the shadows, the fight), one continuous place -------------------------------------------
SIT = R.moved(R.SIT_HUG, -0.22)
CROUCHED = R.moved(R.CROUCH, -0.22)
STAND0 = R.STAND
LUNGE = R.LUNGE_LEFT
PUNCH = R.moved(R.PUNCH, -0.12)
WIND = R.moved(R.WIND_UP, -0.12)
VOID_TRACK = R.Track([
    (0.0, SIT, "lin"), (5.0, SIT, "lin"), (5.65, CROUCHED, "io"),
    (6.35, {**STAND0, "leg1": dict(STAND0["leg1"], lift=0.035), "leg2": dict(STAND0["leg2"], lift=0.03)}, "io"),
    (7.15, R.SCARED, "out"), (10.75, R.SCARED, "lin"), (11.35, R.HAND_ON_HEAD, "io"), (14.55, R.HAND_ON_HEAD, "lin"),
    (15.0, LUNGE, "back"), (18.85, R.moved(LUNGE, -0.10), "lin"),
    (19.22, {**WIND, "leg1": dict(WIND["leg1"], lift=0.03)}, "io"), (19.45, PUNCH, "snap"),
    (20.3, R.moved(PUNCH, 0.01), "out"), (21.3, R.moved(R.STAND_CALM, -0.06), "io"),
])
VOID_CAM = Cam([
    (0.0, (-0.95, -0.12, 1.45, 1.05), (-0.62, -0.3, 0.78, 1.8)),
    (4.9, (-0.85, -0.10, 1.35, 1.0), (-0.58, -0.28, 0.74, 1.74)),
    (6.7, (-1.75, -0.08, 1.75, 2.38), (-1.05, -0.28, 1.05, 3.0)),
    (10.6, (-1.62, -0.04, 1.62, 2.3), (-1.0, -0.25, 1.0, 2.9)),
    (11.7, (-1.15, -0.1, 1.35, 1.38), (-0.82, -0.25, 0.82, 1.98)),
    (14.5, (-1.08, -0.08, 1.28, 1.33), (-0.80, -0.23, 0.80, 1.94)),
    (15.3, (-1.55, -0.1, 1.55, 1.62), (-0.90, -0.25, 1.00, 2.1)),
    (19.2, (-1.42, -0.08, 1.42, 1.52), (-0.86, -0.22, 0.96, 2.04)),
    (19.5, (-1.25, -0.04, 1.35, 1.42), (-0.80, -0.18, 0.92, 1.98)),
    (23.0, (-1.3, -0.06, 1.4, 1.46), (-0.82, -0.2, 0.94, 2.0)),
])
SHADOWS = [   # (kind, seed, flip, wide (head point, size), tall (...), comes in (from, to), eyes open at, whispers at)
    ("head", 3, False, ((0.0, 1.72), 0.78), ((0.0, 2.2), 0.62), (6.2, 7.4), 7.15, 7.75),
    ("wisp", 5, False, ((-1.05, 1.05), 0.62), ((-0.64, 1.32), 0.46), (6.5, 7.6), 7.45, 8.5),
    ("wisp", 8, True, ((1.05, 1.05), 0.62), ((0.64, 1.32), 0.46), (6.8, 7.85), 7.7, 9.3),
]
BRUTE = ("brute", 11, True, ((0.56, 0.74), 0.56), ((0.52, 0.78), 0.54))
PUNCH_AT = 19.45
VOID_WORDS = [
    dict(text="I want to\nbe disciplined...", t0=1.2, t1=2.9, out=4.65, wide=(0.78, 0.66), tall=(0.08, 1.36),
         tail=(-0.02, 0.52), tail_tall=None),
    dict(text="Just one\nmore video...", t0=7.75, t1=8.45, out=10.7, wide=(-0.62, 1.98), tall=(-0.05, 2.78),
         color=D.RED, rotate=8.0, rotate_tall=5.0, scale=0.92),
    dict(text="You can\nsleep more...", t0=8.5, t1=9.2, out=10.75, wide=(-1.22, 0.52), tall=(-0.6, 0.40),
         color=D.RED, rotate=6.0, scale=0.92),
    dict(text="It's fine...\njust today...", t0=9.3, t1=10.0, out=10.8, wide=(1.25, 0.56), tall=(0.6, 0.40),
         color=D.RED, rotate=-7.0, scale=0.92),
    dict(text="This is hard...", t0=12.0, t1=12.9, out=14.45, wide=(0.80, 1.06), tall=(0.12, 1.50),
         tail=(0.12, 0.92), tail_tall=None),
    dict(text="But I won't\nlose!", t0=16.3, t1=17.2, out=18.75, wide=(-0.95, 1.18), tall=(-0.12, 1.62),
         tail=(-0.28, 0.80), tail_tall=None, bold=True),
    dict(text="I choose\ndiscipline!", t0=19.8, t1=20.7, out=22.45, wide=(-0.92, 1.14), tall=(-0.12, 1.62),
         tail=(-0.02, 0.86), tail_tall=None, bold=True),
]


def void(t: float, W: int, H: int):
    tall = H > W
    shake = (0.0, 0.0)
    hit = pulse(t, PUNCH_AT, 0.13)
    if hit > 0.01:
        rng = np.random.default_rng(int(t * 60))
        shake = tuple(rng.normal(0, 18 * hit * (W / 1920), 2))
    fr = D.Frame(W, H, VOID_CAM.at(t, W, H), shake)
    # the shadows
    gone = ramp(t, 10.7, 11.7)
    haze = 0.0
    for kind, seed, flip, wide, tl, (r0, r1), eyes_at, says_at in SHADOWS:
        (c, size) = tl if tall else wide
        rev = ramp(t, r0, r1) * (1 - gone)
        if rev <= 0.003:
            continue
        haze = max(haze, rev)
        e = R.EASES["back"](min(1.0, max(0.0, (t - eyes_at) / 0.14))) if t >= eyes_at else 0.0
        if 8.95 < t < 9.1 and seed == 3:   # (a blink)
            e *= 0.15
        reach = 0.25 + 0.5 * ramp(t, says_at - 0.2, says_at + 0.7) if kind == "wisp" else 0.0
        c = (c[0], c[1] - 0.25 * (1 - ramp(t, r0, r1)))
        D.shadow(fr, c, size, t, seed=seed, kind=kind, reveal=rev, eyes=e * (1 - gone), dissolve=gone * 0.8,
                 reach=reach, flip=flip, glare=1.5 * pulse(t, says_at, 0.5))
    kind, seed, flip, wide, tl = BRUTE
    (c, size) = tl if tall else wide
    brev = ramp(t, 15.0, 16.0)
    if brev > 0.003 and t < 21.6:
        recoil = R.EASES["out"](min(1.0, max(0.0, (t - PUNCH_AT) / 0.35))) if t >= PUNCH_AT else 0.0
        c = (c[0] + 0.32 * recoil, c[1] - 0.2 * (1 - brev) + 0.04 * recoil)
        e = R.EASES["back"](min(1.0, max(0.0, (t - 15.85) / 0.14))) if t >= 15.85 else 0.0
        e *= 1 - ramp(t, PUNCH_AT + 0.1, PUNCH_AT + 0.45)
        D.shadow(fr, c, size, t, seed=seed, kind=kind, reveal=brev, eyes=e, dissolve=ramp(t, PUNCH_AT + 0.05, 21.2),
                 reach=0.15 + 0.55 * ramp(t, 16.0, 18.6) - 0.5 * ramp(t, 18.85, 19.3) - 0.2 * recoil, flip=flip,
                 glare=2.5 * pulse(t, PUNCH_AT, 0.25))
        haze = max(haze, brev * (1 - ramp(t, PUNCH_AT, 20.6)))
        D.sparks(fr, (c[0], c[1] - 0.05), t, PUNCH_AT + 0.05, 21.0, seed=21, rate=40, angles=(0, 360),
                 speed=(0.25, 0.8), life=(0.5, 1.1), gravity=-0.5, color=D.RED, value=0.9, width=0.007)
    fr.wash(D.HAZE, 0.10 * haze, top=0.65, bottom=0.25)
    # him
    p = VOID_TRACK.at(t)
    if t < 5.0:
        p = dict(p, lean=p["lean"] + 2.5 * math.sin(2 * math.pi * t / 2.6))
    look = 0.0
    if 7.6 < t < 11.0:
        look = -9.0 * ramp(t, 8.4, 8.7) * (1 - ramp(t, 9.2, 9.5)) + 9.0 * ramp(t, 9.2, 9.5) * (1 - ramp(t, 10.4, 10.9))
    p = dict(p, head=p.get("head", 0.0) + look)
    if 7.0 < t < 11.0:
        p = R.trembling(p, t, 0.7 * ramp(t, 7.0, 7.4) * (1 - ramp(t, 10.6, 11.0)))
    if 11.2 < t < 14.8:
        p = R.breathing(p, t, depth=2.4, rate=0.55)
    if 15.3 < t < 19.0:
        p = R.trembling(p, t, 0.45, seed=2)
    if 21.0 < t:
        p = R.breathing(p, t, depth=1.4, rate=0.4)
    j = R.body(p)
    D.ground(fr, float(j["hip"][0]), spread=0.5 if not tall else 0.4, value=0.85)
    if 19.22 <= t < PUNCH_AT + 0.05:
        D.speed_lines(fr, j["shoulder"], j["arm2"][2], t, count=4, spread=0.06, value=0.7)
    D.draw_figure(fr, p)
    fist = j["arm2"][2]
    D.burst(fr, (fist[0] + 0.03, fist[1]), t, PUNCH_AT, size=0.30)
    if 15.45 < t < 18.95:   # (his back foot digging in)
        back = j["leg2"][2]
        D.sparks(fr, (back[0] + 0.03, back[1] - 0.015), t, 15.45, 18.95, seed=9, rate=34, angles=(8.0, 62.0),
                 speed=(0.7, 1.7), life=(0.15, 0.32), gravity=3.0, width=0.0055)
    # a mess in his head, then the coil of strain
    if 0.4 < t < 5.2:
        vis = 1 - ramp(t, 4.65, 5.1)
        D.scribble(fr, (-0.15, 0.86), 0.12, t, seed=4, progress=ramp(t, 0.45, 2.0), value=0.9 * vis,
                   tail_to=(-0.12, 0.645))
    if 11.4 < t < 15.0:
        vis = 1 - ramp(t, 14.45, 14.9)
        D.coil(fr, (-0.40, 1.08), (-0.13, 1.20), t, loops=6, r=0.035, progress=ramp(t, 11.45, 11.95), value=0.9 * vis)
    for w in VOID_WORDS:
        say(fr, t, w)
    flash = 0.20 * pulse(t, PUNCH_AT, 0.07)
    fade = 1.0 - ramp(t, 22.75, 23.0)
    return fr, dict(flash=flash, fade=fade)


# --- 6: the climb ----------------------------------------------------------------------------------------------------------
SLOPE_FROM, SLOPE = -1.1, 0.52


def _rock_top() -> np.ndarray:
    """The rock's top edge: flat ground, then a steep slope of broken stone (small jags and ledges)."""
    rng = np.random.default_rng(31)
    xs = np.arange(-4.0, 4.0001, 0.045)
    y = np.where(xs < SLOPE_FROM, 0.0, SLOPE * (xs - SLOPE_FROM))
    y += np.where(xs < SLOPE_FROM, 0.0, rng.uniform(-0.010, 0.010, len(xs)))
    steps = np.cumsum(np.where((xs > SLOPE_FROM) & (rng.random(len(xs)) < 0.18), rng.uniform(-0.03, 0.03, len(xs)), 0))
    y += np.clip(steps - np.convolve(steps, np.ones(9) / 9, mode="same"), -0.03, 0.03)
    return np.stack([xs, y], 1)


ROCK = _rock_top()


def surface(x: float) -> float:
    return float(np.interp(x, ROCK[:, 0], ROCK[:, 1]))


def _climb_track() -> R.Track:
    """Walking up the slope: each foot planted on the stone, the hip rising over it, knee high on the way."""
    T, stride = 0.78, 0.30
    plant = lambda x: (x, surface(x) + A)
    feet = {"leg1": plant(-1.78), "leg2": plant(-1.48)}
    fwd, bwd = {"ang": (34.0, 78.0)}, {"ang": (-32.0, -14.0)}

    def stance(back_leg, lean):
        front_leg = "leg2" if back_leg == "leg1" else "leg1"
        bk, fr_ = feet[back_leg], feet[front_leg]
        hx = (bk[0] + fr_[0]) / 2 + 0.03
        hy = min(bk[1] + math.sqrt(0.41 ** 2 - (hx - bk[0]) ** 2), fr_[1] + 0.40)
        arm_f = "arm1" if front_leg == "leg2" else "arm2"
        arm_b = "arm2" if arm_f == "arm1" else "arm1"
        return {"hip": (hx, hy), "lean": lean, "head": -4.0, arm_f: fwd, arm_b: bwd,
                back_leg: {"to": bk, "bend": 1}, front_leg: {"to": fr_, "bend": 1, "lift": 0.03},
                "toe1": 12.0, "toe2": 12.0}

    keys = [(23.0, stance("leg1", 4.0), "lin"), (23.3, stance("leg1", 4.0), "lin")]
    t, swing = 23.3, "leg1"
    for _ in range(7):
        support = "leg2" if swing == "leg1" else "leg1"
        sp = feet[support]
        target = plant(feet[support][0] + stride)
        on_slope = target[0] > SLOPE_FROM
        lean = 20.0 if on_slope else 6.0
        mid = {"hip": (sp[0] + 0.03, sp[1] + 0.405), "lean": lean - 4.0, "head": -3.0,
               "arm1": {"ang": (12.0, 34.0)}, "arm2": {"ang": (-10.0, -2.0)},
               support: {"to": sp, "bend": 1},
               swing: {"to": (sp[0] + 0.11, max(sp[1], target[1]) + (0.17 if on_slope else 0.09)), "bend": 1},
               "toe1": 12.0, "toe2": 12.0}
        feet[swing] = target
        keys += [(t + T * 0.5, mid, "io"), (t + T, stance(support, lean), "io")]
        t += T
        swing = support
    last = feet["leg1"] if feet["leg1"][0] > feet["leg2"][0] else feet["leg2"]
    other = "leg2" if last is feet["leg1"] else "leg1"
    end = {"hip": (last[0] - 0.04, last[1] + 0.39), "lean": 2.0, "head": -8.0,
           "arm1": {"ang": (-14.0, -6.0)}, "arm2": {"ang": (14.0, 6.0)},
           ("leg1" if other == "leg2" else "leg2"): {"to": last, "bend": 1},
           other: {"to": plant(last[0] - 0.1), "bend": 1, "lift": 0.05}, "toe1": 12.0, "toe2": 12.0}
    keys += [(t + 0.6, end, "io")]
    return R.Track(keys)


CLIMB_TRACK = _climb_track()
CLIMB_STEPS = [k[0] for k in CLIMB_TRACK.keys[2:] if k[2] == "io"][1::2]   # (each foot landing)
CLIMB_WORDS = [dict(text="One small\nstep at a time...", t0=24.0, t1=25.2, out=28.0, wide=("screen", 0.74, 0.2),
                    tall=("screen", 0.5, 0.17))]


def climb(t: float, W: int, H: int):
    tall = H > W
    p = CLIMB_TRACK.at(t)
    if t > CLIMB_TRACK.keys[-1][0]:
        p = R.breathing(p, t, 1.4, 0.5)
    hx, hy = p["hip"]
    cx, cy = (hx + 0.32, hy + 0.08) if not tall else (hx + 0.14, hy + 0.30)
    bw, bh = (2.7, 1.52) if not tall else (1.66, 2.95)
    fr = D.Frame(W, H, D.fit(W, H, (cx - bw / 2, cy - bh / 2, cx + bw / 2, cy + bh / 2), 0.0))
    fr.wash((0.55, 0.60, 0.72), 0.075, top=1.0, bottom=0.25)   # (a faint night sky, so the rock stands out black)
    fr.hide(np.concatenate([ROCK, [(4.0, -3.0), (-4.0, -3.0)]]))
    j = R.body(p)
    low = min(j["leg1"][2][1], j["leg2"][2][1]) - A
    D.ground(fr, float(j["hip"][0]), spread=0.3, value=0.0, y=low, pool=0.10)
    D.draw_figure(fr, p)
    fr.line(ROCK, 0.0055, D.SOFTWHITE, 0.8)
    rng = np.random.default_rng(5)
    for x in np.arange(-0.9, 3.0, 0.33):   # (cracks and broken stone on the face)
        top = surface(x)
        a = np.array([x, top - 0.03])
        pts = [a, a + (-0.04, -0.08), a + (0.01, -0.16), a + (-0.06, -0.24 - rng.uniform(0, 0.12))]
        fr.line(pts, 0.004, D.SOFTWHITE, 0.26)
        if rng.random() < 0.5:
            b = a + (rng.uniform(0.05, 0.12), -rng.uniform(0.1, 0.25))
            fr.line([b, b + (0.07, -0.03), b + (0.12, 0.01)], 0.0035, D.SOFTWHITE, 0.2)
    for n, at in enumerate(CLIMB_STEPS):   # (pebbles knocked loose as each foot pushes off)
        age = t - (at - 0.78 * 0.6)
        if not 0 < age < 1.5:
            continue
        r2 = np.random.default_rng(100 + n)
        x0 = j["hip"][0] - 0.25 if False else -1.48 + 0.30 * (n - 1)
        y0 = surface(x0) + 0.02
        for i in range(3):
            vx, vy = r2.uniform(-0.45, -0.12), r2.uniform(0.1, 0.45)
            px_, py_ = x0 + vx * age, y0 + vy * age - 0.5 * 3.4 * age * age
            px_ = max(px_, -4.0)
            py_ = max(py_, surface(px_) + 0.012)
            s = r2.uniform(0.010, 0.022)
            ang = r2.uniform(0, 6.28) + age * r2.uniform(-9, 9)
            th = ang + np.linspace(0, 2 * math.pi, 6, endpoint=False)
            shape = np.stack([px_ + s * np.cos(th) * r2.uniform(0.7, 1.2, 6), py_ + s * np.sin(th)], 1)
            fr.line(shape, 0.0035, D.SOFTWHITE, 0.85 * (1 - ramp(age, 1.1, 1.5)), closed=True)
    motes(fr, t, (hx - 1.6, hy - 1.0, hx + 1.6, hy + 1.6), 18, 3, D.SOFTWHITE, 0.25, rise=0.04, size=0.004)
    for w in CLIMB_WORDS:
        say(fr, t, w)
    fade = ramp(t, 23.0, 23.25)
    return fr, dict(fade=fade)


# --- 7: the desk at night ------------------------------------------------------------------------------------------------------
DESK_Y, DESK_BACK = 0.28, 0.345
DESK_X0, DESK_X1 = -1.02, 0.82
LAMP_ON = 28.95
BOOKS_AT = [30.5, 31.7, 32.9]
DESK_WORDS = [dict(text="...Consistent effort...", t0=29.4, t1=30.7, out=33.2, wide=(-0.08, 1.04),
                   tall=(-0.08, 1.30))]
WRITE = {"hip": (0.17, 0.30), "lean": -28.0, "bend": 8.0, "head": -14.0,
         "arm1": {"to": (-0.12, 0.32), "bend": 1}, "arm2": {"to": (0.05, 0.315), "bend": 1},
         "leg1": {"to": (-0.12, A), "bend": -1}, "leg2": {"to": (-0.08, A), "bend": -1}, "toe1": 180.0, "toe2": 180.0}


def _book(fr: D.Frame, x: float, y: float, w: float, h: float, value: float = 0.8):
    pts = [(x - w / 2, y), (x + w / 2, y), (x + w / 2, y + h), (x - w / 2, y + h)]
    fr.hide(pts)
    fr.line(pts, 0.0045, D.WHITE, value, closed=True)
    fr.line([(x - w / 2 + 0.02, y + h * 0.35), (x + w / 2 - 0.035, y + h * 0.35)], 0.0025, D.WHITE, value * 0.4)
    fr.line([(x - w / 2 + 0.02, y + h * 0.65), (x + w / 2 - 0.035, y + h * 0.65)], 0.0025, D.WHITE, value * 0.4)


def desk(t: float, W: int, H: int):
    tall = H > W
    box = lerp((-1.10, -0.10, 1.00, 1.20), (-1.02, -0.06, 0.92, 1.16), ramp(t, 28.6, 33.6)) if not tall else \
        lerp((-1.04, -0.35, 0.94, 1.62), (-0.98, -0.3, 0.88, 1.56), ramp(t, 28.6, 33.6))
    fr = D.Frame(W, H, D.fit(W, H, box, 0.03))
    on = ramp(t, LAMP_ON, LAMP_ON + 0.05)
    if LAMP_ON < t < LAMP_ON + 0.35:
        on *= 0.55 + 0.45 * (math.sin(t * 90) > -0.3)
    # the lamp: base, arm, shade, and its light
    base = (-0.80, DESK_Y + 0.035)
    elbow, head = (-0.88, DESK_Y + 0.40), (-0.63, DESK_Y + 0.54)
    axis = np.array([0.45, -0.89])
    axis /= np.hypot(*axis)
    rot = lambda v, a: np.array([v[0] * math.cos(a) - v[1] * math.sin(a), v[0] * math.sin(a) + v[1] * math.cos(a)])
    L = 0.17
    e1, e2 = np.asarray(head) + rot(axis, 0.5) * L, np.asarray(head) + rot(axis, -0.5) * L
    mouth = (e1 + e2) / 2
    D.cone(fr, mouth, (-0.72, DESK_Y + 0.02), (0.18, DESK_Y + 0.02), D.WARM, 0.42 * on, soft=0.05)
    fr.soft((-0.28, DESK_Y + 0.05), 0.5, 0.06, D.WARM, 0.32 * on)
    fr.soft(tuple(mouth), 0.16, 0.16, D.WARM, 0.45 * on)
    fr.wash(D.WARM, 0.025 * on, top=0.4, bottom=1.0)
    # him (body behind the desk), the desk over his legs, then his arms on it
    p = dict(WRITE)
    line_t = (t - 28.6) % 1.35
    across = line_t / 1.35
    pen = (-0.21 + 0.17 * across + 0.012 * math.sin(2 * math.pi * 5.5 * t),
           DESK_Y + 0.04 + 0.005 * math.sin(2 * math.pi * 8 * t))
    if t > LAMP_ON + 0.3:
        p["arm1"] = {"to": pen, "bend": 1}
    p["head"] = WRITE["head"] + 2.0 * math.sin(2 * math.pi * 0.45 * t)
    p = R.breathing(p, t, 0.8, 0.3)
    val = 0.55 + 0.45 * on
    D.draw_figure(fr, p, value=val, parts=("head", "body", "legs"))
    top = [(DESK_X0, DESK_Y), (DESK_X1, DESK_Y), (DESK_X1 + 0.05, DESK_BACK), (DESK_X0 + 0.05, DESK_BACK)]
    front = [(DESK_X0, -0.4), (DESK_X1, -0.4), (DESK_X1, DESK_Y), (DESK_X0, DESK_Y)]
    fr.cover(np.concatenate([front, top[1:3], top[3:]]))
    D.draw_figure(fr, p, value=val, parts=("arms",))
    fr.line(top, 0.0055, D.WHITE, 0.75 * val, closed=True)
    fr.line([(DESK_X0, DESK_Y), (DESK_X0, -0.4)], 0.0055, D.WHITE, 0.6 * val)
    fr.line([(DESK_X1, DESK_Y), (DESK_X1, -0.4)], 0.0055, D.WHITE, 0.6 * val)
    fr.line([(DESK_X0 + 0.06, DESK_Y - 0.06), (DESK_X1 - 0.06, DESK_Y - 0.06)], 0.003, D.WHITE, 0.25 * val)
    # the paper, lines of writing on it as he goes
    paper = [(-0.27, DESK_Y + 0.006), (0.04, DESK_Y + 0.006), (0.065, DESK_Y + 0.055), (-0.245, DESK_Y + 0.055)]
    fr.line(paper, 0.004, D.WHITE, 0.85 * val, closed=True)
    done = min(4, int(max(0.0, t - 28.6) / 1.35))
    for i in range(done + 1):
        frac = 1.0 if i < done else across
        if t <= LAMP_ON + 0.3:
            break
        y = DESK_Y + 0.016 + i * 0.008
        x0 = -0.235 + i * 0.006
        xs = np.linspace(x0, x0 + 0.25 * frac, max(2, int(30 * frac)))
        ys = y + 0.0025 * np.sin(xs * 160)
        fr.line(np.stack([xs, ys], 1), 0.0022, D.WHITE, 0.5 * val)
    # the books, more of them as the nights go by
    y = DESK_Y + 0.008
    rng = np.random.default_rng(12)
    for i in range(3 + len(BOOKS_AT)):
        w, h, dx = rng.uniform(0.25, 0.31), rng.uniform(0.042, 0.055), rng.uniform(-0.018, 0.018)
        if i >= 3:
            at = BOOKS_AT[i - 3]
            if t < at:
                break
            drop = 1 - R.EASES["back"](min(1.0, (t - at) / 0.28))
            _book(fr, 0.56 + dx, y + 0.35 * drop, w, h, 0.8 * val)
        else:
            _book(fr, 0.56 + dx, y, w, h, 0.8 * val)
        y += h + 0.004
    # the lamp itself, over its light
    shade = np.concatenate([[head], [e1], [mouth + (e1 - mouth) * 0.5 + axis * 0.012], [mouth + axis * 0.02],
                            [mouth + (e2 - mouth) * 0.5 + axis * 0.012], [e2]])
    fr.hide(shade)
    fr.line(shade, 0.0055, D.WHITE, 0.85 * val, closed=True)
    fr.line([base, elbow, head], 0.0065, D.WHITE, 0.85 * val)
    th = np.linspace(0, 2 * math.pi, 30)
    fr.line(np.stack([base[0] + 0.085 * np.cos(th), base[1] - 0.025 + 0.018 * np.sin(th)], 1), 0.005, D.WHITE,
            0.8 * val)
    fr.disc(tuple(mouth + axis * 0.008), 0.024, D.WARM, on)
    for w in DESK_WORDS:
        say(fr, t, w)
    return fr, {}


# --- 8: the top --------------------------------------------------------------------------------------------------------------
PEAK = np.array([(-4.0, -3.0), (-2.3, -1.5), (-1.6, -1.02), (-1.32, -0.92), (-1.0, -0.66), (-0.76, -0.55), (-0.5, -0.33),
                 (-0.33, -0.15), (-0.2, -0.05), (-0.13, 0.0), (0.13, 0.0), (0.21, -0.05), (0.37, -0.21), (0.6, -0.37),
                 (0.82, -0.45), (1.08, -0.68), (1.5, -0.93), (2.35, -1.5), (4.0, -3.0)])
RAISE = 34.25
TOP_WORDS = [dict(text="...Builds\nTrue Discipline.", t0=34.7, t1=36.0, out=38.25, wide=(1.08, 0.80),
                  tall=(0.05, 1.62), tail=(0.30, 0.86), tail_tall=None, color=D.GOLDWHITE, backing=1.0)]
TOP_TRACK = R.Track([(33.6, R.STAND, "lin"), (33.95, R.STAND, "lin"), (RAISE, R.FIST_UP, "back")])


def summit(t: float, W: int, H: int):
    tall = H > W
    box = lerp((-1.75, -0.78, 1.75, 1.48), (-1.52, -0.62, 1.52, 1.36), ramp(t, 33.6, 38.6)) if not tall else \
        lerp((-1.02, -0.9, 1.02, 2.0), (-0.92, -0.8, 0.92, 1.9), ramp(t, 33.6, 38.6))
    fr = D.Frame(W, H, D.fit(W, H, box, 0.0))
    glow = 0.62 + 0.38 * ramp(t, RAISE - 0.15, RAISE + 0.25) + 0.05 * math.sin(t * 2.2)
    D.rays(fr, (0.0, 0.12), t, value=glow + 0.6 * pulse(t, RAISE, 0.35), reach=5.0, spin=2.5, core=0.55)
    fr.soft((0.0, 0.1), 0.5, 0.35, D.GOLD, 0.30 * glow)
    motes(fr, t, (-1.8, -0.8, 1.8, 1.8), 34, 7, D.GOLD, 0.6, rise=0.07, size=0.006)
    fr.hide(PEAK)
    xs = PEAK[1:-1]
    for a, b in zip(xs, xs[1:]):
        v = 0.95 * math.exp(-abs((a[0] + b[0]) / 2) / 1.3)
        fr.line([a, b], 0.006, D.GOLD, v)
    p = R.breathing(TOP_TRACK.at(t), t, 1.0, 0.35)
    D.draw_figure(fr, p, color=D.GOLDWHITE, backing=3.2)
    for w in TOP_WORDS:
        say(fr, t, w)
    return fr, dict(flash=0.75 * pulse(t, 33.6, 0.12), bloom=1.15)


# --- 9: calm -----------------------------------------------------------------------------------------------------------------
HILL_X = np.linspace(-4.0, 4.0, 120)
HILL = np.stack([HILL_X, -0.55 * (HILL_X / 1.9) ** 2], 1)
END_WORDS = [dict(text="And I...\nNever Give Up.", t0=39.6, t1=41.9, stages=((40.25, 8 / 22), (40.85, 8 / 22), (41.9, 1.0)),
                  wide=(1.02, 0.84), tall=(0.05, 1.56), tail=(0.30, 0.86), tail_tall=None)]


def _cloud(fr: D.Frame, x: float, y: float, w: float, value: float):
    bumps = [(0.16, 0.10), (0.36, 0.15), (0.6, 0.12), (0.82, 0.08)]
    pts = []
    for (u, r) in bumps:
        cx = x - w / 2 + w * u
        th = np.linspace(math.pi, 0, 14)
        pts += list(zip(cx + r * w * 0.9 * np.cos(th), y + r * w * 0.75 * np.sin(th)))
    fr.line(pts, 0.004, D.SOFTWHITE, value)
    fr.line([(x - w / 2 + 0.03, y), (x + w / 2 - 0.02, y)], 0.004, D.SOFTWHITE, value * 0.8)


def hill(t: float, W: int, H: int):
    tall = H > W
    box = lerp((-1.78, -0.62, 1.78, 1.5), (-1.6, -0.52, 1.6, 1.4), ramp(t, 38.6, 44.6)) if not tall else \
        lerp((-1.02, -0.75, 1.02, 2.0), (-0.95, -0.68, 0.95, 1.92), ramp(t, 38.6, 44.6))
    fr = D.Frame(W, H, D.fit(W, H, box, 0.0))
    fr.wash((0.30, 0.38, 0.62), 0.05, top=1.0, bottom=0.15)
    rng = np.random.default_rng(17)
    for i in range(40):   # (a few faint stars)
        x, y = rng.uniform(-2.0, 2.0), rng.uniform(0.6, 2.2)
        fr.disc((x, y), 0.004 * rng.uniform(0.6, 1.3), D.WHITE,
                rng.uniform(0.15, 0.5) * (0.6 + 0.4 * math.sin(t * rng.uniform(1, 3) + i)))
    drift = 0.02 * (t - 38.6)
    _cloud(fr, -1.45 + drift, 0.16, 0.95, 0.36)
    _cloud(fr, 1.5 - drift * 0.7, 0.02, 0.8, 0.32)
    _cloud(fr, -0.55 + drift * 0.5, 0.52, 0.5, 0.16)
    fr.hide(np.concatenate([HILL, [(4.0, -3.0), (-4.0, -3.0)]]))
    for a, b in zip(HILL, HILL[1:]):
        fr.line([a, b], 0.005, D.SOFTWHITE, 0.7 * math.exp(-abs(a[0]) / 1.4))
    D.ground(fr, 0.0, spread=0.35, value=0.0, pool=0.12)
    D.draw_figure(fr, R.breathing(R.STAND_CALM, t, 1.1, 0.3))
    for w in END_WORDS:
        say(fr, t, w)
    return fr, dict(fade=1.0 - ramp(t, 43.55, 44.55))


# --- the film ----------------------------------------------------------------------------------------------------------------
SCENES = [(0.0, 23.0, void), (23.0, 28.6, climb), (28.6, 33.6, desk), (33.6, 38.6, summit), (38.6, END, hill)]
DISSOLVES = {28.6: 0.5, 38.6: 0.8}


def frame_at(t: float, W: int, H: int, seed: int = 0) -> np.ndarray:
    def one(fn):
        fr, kw = fn(t, W, H)
        return fr.finish(seed=seed, **kw)

    for i, (a, b, fn) in enumerate(SCENES):
        if a <= t < b or (i == len(SCENES) - 1 and t >= a):
            nxt = SCENES[i + 1] if i + 1 < len(SCENES) else None
            if nxt and nxt[0] in DISSOLVES and t > b - DISSOLVES[nxt[0]] / 2:
                w = ramp(t, b - DISSOLVES[nxt[0]] / 2, b + DISSOLVES[nxt[0]] / 2)
                return cv2.addWeighted(one(fn), 1 - w, one(nxt[2]), w, 0)
            if a in DISSOLVES and t < a + DISSOLVES[a] / 2:
                prev = SCENES[i - 1]
                w = ramp(t, a - DISSOLVES[a] / 2, a + DISSOLVES[a] / 2)
                return cv2.addWeighted(one(prev[2]), 1 - w, one(fn), w, 0)
            return one(fn)
    return np.zeros((H, W, 3), np.uint8)


# --- its sound -------------------------------------------------------------------------------------------------------------
def sound(seconds: float) -> np.ndarray:
    import onehabit_sound as OS
    OS.KINDS.update({
        "book": dict(tag="book_drop_b", gain=-17, verb=0.15, align=True),
        "lamp": dict(tag="switch_click", gain=-11, verb=0.10, align=True),
        "scrape": dict(tag="body_slide", gain=-12, speed=(0.9, 1.1), verb=0.10),
        "wind": dict(tag="wind_soft", gain=-22, loop=True, verb=0.0),
    })
    ev = [(0.5, "marker", 0.1, 0, "room"), (0.85, "marker", 0.1, 0, "room"), (1.25, "marker", 0.1, 0, "room"),
          (1.6, "marker", 0.1, 0, "room"), (0.2, "heart", 0.0, 0, None), (5.3, "rustle", 0.0, 0, "room"),
          (6.1, "rumble", 0.0, 0, "inner"), (7.15, "blink", 0.0, 0, "inner"), (7.45, "blink", -0.5, 0, "inner"),
          (7.7, "blink", 0.5, 0, "inner"), (7.75, "whisper", 0.0, 0, "inner"), (8.5, "whisper", -0.55, 0, "inner"),
          (9.3, "whisper", 0.55, 0, "inner"), (10.75, "falter", 0.0, 0, "inner"), (11.25, "exhale", 0.0, 0, "room"),
          (12.4, "heart", 0.0, 0, None), (14.85, "whoosh", 0.0, 0, "room"), (15.1, "rumble", 0.3, 0, "inner"),
          (15.85, "blink", 0.35, 0, "inner"), (15.5, "scrape", 0.3, 0, "room"), (16.7, "scrape", 0.3, 0, "room"),
          (17.9, "scrape", 0.3, 0, "room"), (18.3, "swell", 0.0, 0, "inner"), (19.2, "whoosh", 0.0, 0, "room"),
          (PUNCH_AT, "punch_big", 0.2, 0, "room"), (PUNCH_AT + 0.02, "shatter", 0.3, 0, "inner"),
          (PUNCH_AT + 0.15, "breaks", 0.3, 0, "inner"), (22.9, "whoosh", 0.0, 0, "room")]
    ev += [(at, "step", 0.0, 0, "street") for at in CLIMB_STEPS]
    ev += [(at - 0.5, "crunch", -0.2, 0, "street") for at in CLIMB_STEPS]
    ev += [(LAMP_ON, "lamp", -0.4, 0, "room"), (LAMP_ON + 0.3, "writing", 0.0, 4.2, "room"),
           (31.05, "page", 0.0, 0, "room")]
    ev += [(at + 0.25, "book", 0.4, 0, "room") for at in BOOKS_AT]
    ev += [(33.55, "whoosh_big", 0.0, 0, "inner"), (33.6, "shine", 0.0, 0, "inner"), (RAISE, "swell", 0.0, 0, "inner"),
           (38.6, "wind", 0.0, 6.0, None), (40.85, "chime", 0.0, 0, "inner")]
    parts = [dict(file="parts/Oppressive Gloom.mp3", mood="dark", start=0.0, end=PUNCH_AT, **{"from": 28.0}, rise=2.0),
             dict(file="parts/The Escalation.mp3", mood="driving", start=PUNCH_AT, end=38.6, hard=True,
                  **{"from": 176.0}, rise=3.0),
             dict(file="full/Inspired.mp3", mood="warm", start=38.6, end=seconds, **{"from": 62.0})]
    music = OS.score(parts, [], seconds)
    return OS.mix(ev, seconds, seed=3, music=music)


# --- drawing it ------------------------------------------------------------------------------------------------------------
def _segment(job):
    W, H, f0, f1, path = job
    cv2.setNumThreads(2)
    ff = _ffmpeg()
    proc = subprocess.Popen([ff, "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r",
                             str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "16", "-pix_fmt",
                             "yuv420p", "-g", str(FPS), str(path)], stdin=subprocess.PIPE)
    for f in range(f0, f1):
        proc.stdin.write(frame_at(f / FPS, W, H, seed=f).tobytes())
    proc.stdin.close()
    proc.wait()
    return path


def _ffmpeg() -> str:
    import imageio_ffmpeg
    import shutil
    return shutil.which("ffmpeg") or imageio_ffmpeg.get_ffmpeg_exe()


def render(shape: str, workers: int = 12) -> Path:
    import onehabit_sound as OS
    W, H = SIZES[shape]
    OUT.mkdir(parents=True, exist_ok=True)
    n = int(round(END * FPS))
    with tempfile.TemporaryDirectory() as tmp:
        cuts = np.linspace(0, n, workers + 1).astype(int)
        jobs = [(W, H, int(a), int(b), Path(tmp) / f"seg{i:02d}.mp4") for i, (a, b) in enumerate(zip(cuts, cuts[1:]))]
        with mp.get_context("spawn").Pool(workers) as pool:
            for i, _ in enumerate(pool.imap(_segment, jobs)):
                print(f"  {shape}: part {i + 1}/{len(jobs)}", flush=True)
        lst = Path(tmp) / "list.txt"
        lst.write_text("".join(f"file '{j[4].as_posix()}'\n" for j in jobs))
        silent = Path(tmp) / "silent.mp4"
        subprocess.run([_ffmpeg(), "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy",
                        str(silent)], check=True)
        dest = OUT / f"stick_demo_{shape}.mp4"
        OS.master(sound(n / FPS), silent, dest)
    return dest


def stills(times: list[float], dest: Path):
    rows = []
    for shape in ("wide", "upright"):
        W, H = SIZES[shape]
        tiles = []
        for t in times:
            img = frame_at(t, W, H)
            img = cv2.resize(img, (W * 360 // H, 360) if shape == "wide" else (W * 640 // H, 640))
            cv2.putText(img, f"{t:.2f}s", (8, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (120, 120, 120), 1, cv2.LINE_AA)
            tiles.append(img)
        rows.append(np.concatenate(tiles, 1))
    width = max(r.shape[1] for r in rows)
    rows = [np.pad(r, ((0, 0), (0, width - r.shape[1]), (0, 0))) for r in rows]
    cv2.imwrite(str(dest), cv2.cvtColor(np.concatenate(rows, 0), cv2.COLOR_RGB2BGR))
    return dest


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", choices=list(SIZES))
    ap.add_argument("--stills", nargs="*", type=float)
    ap.add_argument("--sheet", default=str(OUT / "stills.png"))
    ap.add_argument("--workers", type=int, default=12)
    a = ap.parse_args()
    if a.stills:
        OUT.mkdir(parents=True, exist_ok=True)
        print(stills(a.stills, Path(a.sheet)))
    else:
        for shape in ([a.only] if a.only else list(SIZES)):
            print(render(shape, a.workers))
