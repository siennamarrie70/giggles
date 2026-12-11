"""The stick films' effects (2026-12-11): every effect in stick_words.EFFECTS, drawn at a point on the stage between its
start and end (t0..t1), fading in and out like the demo's marks. Effects of the whole picture (a flash, a shake) are
not drawn: flash() and shake() give the frame's numbers for them.

    draw(fr, name, t, t0, t1, at, seed=..., **kw)"""
from __future__ import annotations

import math

import numpy as np

import stick_draw as D
import stick_places as PL


def _ease(x: float) -> float:
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


def ramp(t: float, a: float, b: float) -> float:
    return _ease((t - a) / (b - a)) if b > a else float(t >= a)


def life(t: float, t0: float, t1: float, fade_in: float = 0.25, fade_out: float = 0.35) -> float:
    """How visible something is that lives from t0 to t1."""
    if t < t0 or t > t1 + fade_out:
        return 0.0
    return ramp(t, t0, t0 + fade_in) * (1.0 - ramp(t, t1, t1 + fade_out))


def _write(fr, text, at, size, value, color=D.WHITE, rotate=0.0, bold=True):
    """A hand-written mark at a stage point, size in stage units (its letters' height)."""
    P = fr.px([at])[0]
    D.words(fr, text, P, fr.u(size), 1.0, color, value, bold, "center", rotate)


# --- over his head ---------------------------------------------------------------------------------------------------
def scribble(fr, t, t0, t1, at, seed=4, **kw):
    v = 1.0 - ramp(t, t1, t1 + 0.45)
    if v > 0:
        c = (at[0] - 0.02, at[1] + 0.30)
        D.scribble(fr, c, 0.12, t, seed=seed, progress=ramp(t, t0, t0 + 1.4), value=0.9 * v,
                   tail_to=(at[0] + 0.01, at[1] + 0.17))


def coil(fr, t, t0, t1, at, seed=2, face=1, **kw):
    v = 1.0 - ramp(t, t1, t1 + 0.45)
    if v > 0:
        s = -face if face else -1
        D.coil(fr, (at[0] + s * 0.26, at[1] + 0.12), (at[0] + s * 0.03 * -1, at[1] + 0.25), t, loops=6, r=0.035,
               seed=seed, progress=ramp(t, t0, t0 + 0.5), value=0.9 * v)


def question(fr, t, t0, t1, at, seed=6, **kw):
    for i, (dx, dy, s, rot) in enumerate(((0.0, 0.30, 0.13, -8), (-0.17, 0.24, 0.09, 12), (0.17, 0.26, 0.08, -14))):
        a = t0 + i * 0.3
        pop = min(1.0, max(0.0, (t - a) / 0.18))
        v = life(t, a, t1, 0.12, 0.35)
        if v > 0:
            bob = 0.012 * math.sin(t * 3 + i)
            _write(fr, "?", (at[0] + dx, at[1] + dy + bob), s * (0.6 + 0.4 * pop), v, rotate=rot)


def exclaim(fr, t, t0, t1, at, **kw):
    pop = min(1.0, max(0.0, (t - t0) / 0.12))
    v = life(t, t0, t1, 0.05, 0.3)
    if v > 0:
        s = 0.17 * (0.5 + 0.5 * pop + 0.25 * math.exp(-max(0.0, t - t0 - 0.12) * 8))
        _write(fr, "!", (at[0], at[1] + 0.30), s, v)
        for k in (-1, 1):
            fr.line([(at[0] + k * 0.10, at[1] + 0.30), (at[0] + k * 0.15, at[1] + 0.34)], 0.004, D.WHITE, v * 0.8)


def zzz(fr, t, t0, t1, at, face=1, **kw):
    for i in range(3):
        cyc = ((t - t0) / 2.4 + i / 3.0) % 1.0
        if t - t0 < i * 0.8:
            continue
        v = math.sin(cyc * math.pi) * (1.0 - ramp(t, t1, t1 + 0.4))
        x = at[0] + 0.10 + cyc * 0.22 + 0.02 * math.sin(cyc * 6)
        y = at[1] + 0.12 + cyc * 0.42
        _write(fr, "z", (x, y), 0.05 + cyc * 0.07, v * 0.9, rotate=-10)


def sweat(fr, t, t0, t1, at, seed=8, **kw):
    """Sweat drops (teardrops, point up) flicking off both sides of his head."""
    rng = np.random.default_rng(seed)
    for i in range(int((t1 - t0) / 0.28) + 1):
        e = t0 + i * 0.28 + rng.uniform(0, 0.12)
        age = t - e
        if not 0 < age < 0.7 or e > t1:
            continue
        side = 1 if i % 2 else -1
        p = (at[0] + side * (0.17 + 0.22 * age), at[1] + 0.08 + 0.3 * age - 1.3 * age * age)
        r = 0.022
        th = np.linspace(-math.pi / 2, 1.5 * math.pi, 22)
        drop = np.stack([p[0] + r * np.cos(th) * (1 - 0.35 * np.maximum(0, np.sin(th))),
                         p[1] + r * np.sin(th) + 1.4 * r * np.maximum(0, np.sin(th)) ** 3], 1)
        v = 1 - age / 0.7
        fr.fill(drop, (0.75, 0.88, 1.0), 0.35 * v)
        fr.line(drop, 0.0045, (0.75, 0.88, 1.0), 0.95 * v, closed=True)


# --- on him ----------------------------------------------------------------------------------------------------------
def sparks(fr, t, t0, t1, at, seed=9, face=1, **kw):
    a = (8.0, 62.0) if face < 0 else (118.0, 172.0)
    D.sparks(fr, (at[0] - face * 0.03, at[1] + 0.005), t, t0, t1, seed=seed, rate=34, angles=a, speed=(0.7, 1.7),
             life=(0.15, 0.32), gravity=3.0, width=0.0055)


def burst(fr, t, t0, t1, at, seed=4, size=0.30, color=D.WHITE, **kw):
    D.burst(fr, (at[0], at[1]), t, t0, size=size, seed=seed, color=color)


def speed_lines(fr, t, t0, t1, at, face=1, **kw):
    v = life(t, t0, t1, 0.1, 0.2)
    if v > 0:
        a = (at[0] - face * 0.75, at[1])
        b = (at[0] - face * 0.12, at[1])
        D.speed_lines(fr, a, b, t, count=5, spread=0.28, value=0.55 * v)


def dust(fr, t, t0, t1, at, seed=10, every=None, **kw):
    """Puffs of dust at his feet: once at t0 (a landing), or `every` seconds from t0 to t1 (running)."""
    starts = [t0] if not every else list(np.arange(t0, t1, every))
    for k, s in enumerate(starts):
        age = t - s
        if not 0 <= age < 0.7:
            continue
        rng = np.random.default_rng(seed + k)
        v = (1 - age / 0.7) ** 1.5 * 0.7
        for i in range(5):
            side = -1 if i % 2 else 1
            cx = at[0] + side * (0.05 + 0.25 * age * rng.uniform(0.6, 1.2))
            cy = at[1] + 0.02 + 0.08 * age * rng.uniform(0.5, 1.0)
            r = 0.03 + 0.07 * age * rng.uniform(0.7, 1.2)
            fr.line(PL._circle((cx, cy), r, 18, 0.2, math.pi - 0.2), 0.005, D.SOFTWHITE, min(1.0, v * 1.3))


def gold_aura(fr, t, t0, t1, at, **kw):
    v = life(t, t0, t1, 0.6, 0.6)
    if v > 0:
        pulse = 1 + 0.08 * math.sin(t * 2.2)
        fr.soft((at[0], at[1] + 0.05), 0.42 * pulse, 0.62 * pulse, D.GOLD, 0.36 * v)
        fr.soft((at[0], at[1] + 0.05), 0.9, 1.1, D.GOLD, 0.08 * v)


def red_haze(fr, t, t0, t1, at=None, **kw):
    v = life(t, t0, t1, 0.8, 0.8)
    if v > 0:
        fr.wash(D.HAZE, 0.10 * v, top=0.7, bottom=0.25)


def rays(fr, t, t0, t1, at, **kw):
    v = life(t, t0, t1, 0.5, 0.6)
    if v > 0:
        D.rays(fr, (at[0], at[1]), t, value=v * kw.get("amount", 0.8), reach=5.0, spin=2.5, core=0.5)


def embers(fr, t, t0, t1, at, seed=21, **kw):
    D.sparks(fr, (at[0], at[1]), t, t0, t1, seed=seed, rate=30, angles=(0, 360), speed=(0.2, 0.7), life=(0.5, 1.2),
             gravity=-0.5, color=D.RED, value=0.9, width=0.007)


def chain_snap(fr, t, t0, t1, at, seed=12, **kw):
    age = t - t0
    if not 0 <= age < 1.4:
        return
    rng = np.random.default_rng(seed)
    for i in range(8):
        a = rng.uniform(0, 2 * math.pi)
        sp = rng.uniform(0.5, 1.3)
        p = (at[0] + math.cos(a) * sp * age, at[1] + math.sin(a) * sp * age - 1.6 * age * age)
        ang = rng.uniform(0, 6.28) + age * rng.uniform(-12, 12)
        th = np.linspace(0, 2 * math.pi, 14)
        link = np.stack([0.022 * np.cos(th), 0.011 * np.sin(th)], 1)
        rot = np.array([[math.cos(ang), -math.sin(ang)], [math.sin(ang), math.cos(ang)]])
        fr.line(np.asarray(p) + link @ rot.T, 0.004, D.WHITE, 0.95 * (1 - age / 1.4), closed=True)


def notifications(fr, t, t0, t1, at, seed=14, face=1, **kw):
    """Red notification badges popping out of the phone and floating up."""
    rng = np.random.default_rng(seed)
    for i in range(int((t1 - t0) / 0.38) + 1):
        e = t0 + i * 0.38 + rng.uniform(0, 0.15)
        age = t - e
        if not 0 <= age < 1.3 or e > t1:
            continue
        p = (at[0] + face * (0.07 + rng.uniform(0.1, 0.4) * age), at[1] + 0.04 + 0.3 * age)   # (away from his face)
        v = 1 - (age / 1.3) ** 2
        pop = min(1.0, age / 0.08) * (1 + 0.25 * max(0.0, 1 - age / 0.2))
        r = 0.03 * pop
        fr.soft(p, 0.06, 0.06, D.RED, 0.35 * v)
        fr.disc(p, r, D.RED, v)
        fr.line([(p[0], p[1] - r * 0.45), (p[0], p[1] + r * 0.5)], 0.006, D.WHITE, v * min(1.0, age / 0.1))


def thrown(fr, t, t0, t1, at, prop="phone", face=1, **kw):
    age = t - t0
    if not 0 <= age < 1.5:
        return
    p = (at[0] + face * 1.6 * age, at[1] + 0.9 * age - 2.2 * age * age)
    if prop == "phone":
        PL.phone(fr, p, t, 1.0 - age / 1.5, angle=age * 900, glow=max(0.0, 1 - age * 2))


def alarm(fr, t, t0, t1, at=None, **kw):
    """(the bedroom's clock rings itself: stick_places.Bedroom, st["ringing"])"""


# --- the place -------------------------------------------------------------------------------------------------------
def rain(fr, t, t0, t1, at, area=None, seed=31, amount=1.0, **kw):
    v = life(t, t0, t1, 0.6, 0.6) * amount
    if v <= 0:
        return
    x0, y0, x1, y1 = area or (at[0] - 2.5, -0.3, at[0] + 2.5, 2.4)
    rng = np.random.default_rng(seed)
    n = 140
    xs, ph = rng.uniform(x0, x1 + 0.6, n), rng.uniform(0, 1, n)
    speed = 3.2
    for i in range(n):
        y = y1 - ((t * speed / (y1 - y0) + ph[i]) % 1.0) * (y1 - y0)
        x = xs[i] - (y1 - y) * 0.18
        fr.line([(x, y), (x + 0.025, y + 0.13)], 0.0028, (0.7, 0.78, 0.95), 0.45 * v)
    fr.wash((0.45, 0.52, 0.7), 0.03 * v, top=1.0, bottom=0.5)


def wind(fr, t, t0, t1, at, area=None, seed=33, **kw):
    v = life(t, t0, t1, 0.5, 0.5)
    if v <= 0:
        return
    x0, y0, x1, y1 = area or (at[0] - 2.5, 0.0, at[0] + 2.5, 1.8)
    rng = np.random.default_rng(seed)
    for i in range(9):
        y = rng.uniform(y0 + 0.1, y1)
        L = rng.uniform(0.4, 0.9)
        x = x1 + 0.5 - ((t * 1.8 + rng.uniform(0, 5)) % ((x1 - x0) + 1.5))
        s = np.linspace(0, 1, 24)
        pts = np.stack([x + s * L, y + 0.03 * np.sin(s * 7 + t * 4 + i)], 1)
        fr.line(pts, 0.003, D.SOFTWHITE, 0.4 * v * rng.uniform(0.5, 1.0))
        if i % 3 == 0:
            fr.line(PL._circle((x + L, y + 0.04), 0.04, 14, -math.pi / 2, math.pi), 0.003, D.SOFTWHITE, 0.35 * v)


def stars(fr, t, t0, t1, at, area=None, seed=17, **kw):
    v = life(t, t0, t1, 0.8, 0.8)
    if v <= 0:
        return
    x0, y0, x1, y1 = area or (at[0] - 2.5, 0.6, at[0] + 2.5, 2.4)
    rng = np.random.default_rng(seed)
    for i in range(45):
        x, y = rng.uniform(x0, x1), rng.uniform(max(y0, 0.6), y1)
        tw = 0.6 + 0.4 * math.sin(t * rng.uniform(1, 3) + i)
        fr.disc((x, y), 0.004 * rng.uniform(0.6, 1.3), D.WHITE, rng.uniform(0.2, 0.6) * tw * v)


def motes(fr, t, t0, t1, at, area=None, seed=3, color=D.SOFTWHITE, **kw):
    v = life(t, t0, t1, 0.8, 0.8)
    if v <= 0:
        return
    x0, y0, x1, y1 = area or (at[0] - 1.6, at[1] - 0.2, at[0] + 1.6, at[1] + 1.8)
    rng = np.random.default_rng(seed)
    for i in range(26):
        x = rng.uniform(x0, x1) + 0.03 * math.sin(t * 0.7 + i)
        y = y0 + (rng.uniform(0, 1) * (y1 - y0) + 0.05 * t) % (y1 - y0)
        tw = 0.5 + 0.5 * math.sin(t * rng.uniform(1.5, 4.0) + i * 1.3)
        fr.disc((x, y), 0.006 * rng.uniform(0.6, 1.4), color, 0.4 * v * tw * rng.uniform(0.4, 1.0))


def cracks(fr, t, t0, t1, at, seed=41, ground=None, **kw):
    grow = ramp(t, t0, t0 + 0.8)
    v = 1.0 - ramp(t, t1, t1 + 0.5)
    if grow <= 0 or v <= 0:
        return
    rng = np.random.default_rng(seed)
    g = ground or (lambda x: 0.0)
    for side in (-1, 1):
        for k in range(2):
            x, y = at[0], g(at[0])
            pts = [(x, y)]
            L = rng.uniform(0.6, 1.1) * grow
            steps = 9
            for i in range(steps):
                x += side * L / steps
                y = g(x) - abs(rng.normal(0, 0.012)) - k * 0.03 * i / steps
                pts.append((x, y))
            fr.line(pts, 0.004, D.WHITE, 0.85 * v)
            fr.soft(pts[-1], 0.04, 0.02, D.WHITE, 0.0)


def pebbles(fr, t, t0, t1, at, seed=100, ground=None, **kw):
    age = t - t0
    if not 0 < age < 1.5:
        return
    g = ground or (lambda x: -10.0)
    rng = np.random.default_rng(seed)
    for i in range(3):
        vx, vy = rng.uniform(-0.45, -0.12), rng.uniform(0.1, 0.45)
        px_, py_ = at[0] + vx * age, at[1] + 0.02 + vy * age - 0.5 * 3.4 * age * age
        py_ = max(py_, g(px_) + 0.012)
        s = rng.uniform(0.010, 0.022)
        ang = rng.uniform(0, 6.28) + age * rng.uniform(-9, 9)
        th = ang + np.linspace(0, 2 * math.pi, 6, endpoint=False)
        shape = np.stack([px_ + s * np.cos(th) * rng.uniform(0.7, 1.2, 6), py_ + s * np.sin(th)], 1)
        fr.line(shape, 0.0035, D.SOFTWHITE, 0.85 * (1 - ramp(age, 1.1, 1.5)), closed=True)


def time_lapse(fr, t, t0, t1, at, area=None, day=1.6, **kw):
    """The sun and the moon racing over the sky, the sky warming and darkening with them (days going by)."""
    v = life(t, t0, t1, 0.3, 0.4)
    if v <= 0:
        return
    x0, y0, x1, y1 = area or (at[0] - 2.0, 0.0, at[0] + 2.0, 2.0)
    u = ((t - t0) / day) % 1.0
    cx, w, h = (x0 + x1) / 2, (x1 - x0) * 0.55, (y1 - y0) * 0.75
    for k, (col, r) in enumerate(((D.WARM, 0.11), ((0.85, 0.9, 1.0), 0.08))):
        a = math.pi * ((u + k * 0.5) % 1.0)
        if (u + k * 0.5) % 1.0 > 1.0:
            continue
        p = (cx - w * math.cos(a), y0 + 0.2 + h * math.sin(a))
        fr.fill(PL._circle(p, r, 30), col, 0.85 * v)
        fr.soft(p, r * 3, r * 3, col, 0.18 * v)
        if k == 0:
            fr.wash(D.WARM, 0.035 * v * math.sin(a), top=1.0, bottom=0.3)


def tally(fr, t, t0, t1, at, count=12, **kw):
    """Tally marks of days filling up, in fives (drawn at `at`, a stage point)."""
    v = life(t, t0, t1, 0.2, 0.4)
    if v <= 0:
        return
    n = int(min(count, (t - t0) / max(0.05, (t1 - t0) * 0.8) * count + 1))
    x, y = at
    for i in range(n):
        g, k = divmod(i, 5)
        gx = x + g * 0.16
        if k < 4:
            xx = gx + k * 0.028
            fr.line([(xx, y), (xx + 0.006, y + 0.10)], 0.006, D.WHITE, 0.9 * v)
        else:
            fr.line([(gx - 0.02, y + 0.015), (gx + 0.11, y + 0.085)], 0.006, D.WHITE, 0.9 * v)


EFFECTS = {"scribble": scribble, "coil": coil, "question": question, "exclaim": exclaim, "zzz": zzz, "sweat": sweat,
           "sparks": sparks, "burst": burst, "speed_lines": speed_lines, "dust": dust, "gold_aura": gold_aura,
           "red_haze": red_haze, "rays": rays, "embers": embers, "chain_snap": chain_snap,
           "notifications": notifications, "thrown": thrown, "alarm": alarm, "rain": rain, "wind": wind,
           "stars": stars, "motes": motes, "cracks": cracks, "pebbles": pebbles, "time_lapse": time_lapse,
           "tally": tally}
BEHIND = {"red_haze", "rays", "gold_aura", "rain", "stars", "time_lapse", "motes", "wind"}   # (drawn before him)
FRAME = {"flash", "shake"}


def draw(fr, name: str, t: float, t0: float, t1: float, at=(0.0, 0.0), **kw):
    fn = EFFECTS.get(name)
    if fn is not None and t >= t0 - 0.01:
        fn(fr, t, t0, t1, at, **kw)


def flash(entries: list, t: float) -> float:
    """How bright a flash is now: entries (t0, amount)."""
    return sum(a * math.exp(-(t - t0) / 0.07) for t0, a in entries if t >= t0)


def shake(entries: list, t: float, W: int) -> tuple:
    """The frame's shake now (pixels): entries (t0, amount)."""
    hit = sum(a * math.exp(-(t - t0) / 0.13) for t0, a in entries if t >= t0)
    if hit < 0.01:
        return (0.0, 0.0)
    rng = np.random.default_rng(int(t * 60))
    return tuple(rng.normal(0, 18 * hit * (W / 1920), 2))


# --- the shadows' actions ----------------------------------------------------------------------------------------------
def shadow_params(action: str, t: float, t0: float, t1: float, home, size: float, him, new: bool = False) -> dict:
    """What a shadow looks like now doing `action` (stick_words.SHADOW_ACTIONS) from t0 to t1: its point, size and
    stick_draw.shadow's reveal / eyes / dissolve / reach / glare; home is where it hovers, him where he is (his head);
    new: it wasn't there before this beat (it fades in)."""
    hx, hy = home
    toward = 1.0 if him[0] >= hx else -1.0
    u = (t - t0) / max(0.01, t1 - t0)
    reveal = ramp(t, t0, t0 + 0.9) if new or action == "rise" else 1.0
    eyes_at = t0 + (0.75 if (new or action == "rise") else 0.0)
    eyes = min(1.0, max(0.0, (t - eyes_at) / 0.14)) if t >= eyes_at else 0.0
    eyes = 1 + 2.70158 * (eyes - 1) ** 3 + 1.70158 * (eyes - 1) ** 2 if eyes > 0 else 0.0   # (snapping open)
    x, y = hx, hy - (0.25 * (1 - reveal) if (new or action == "rise") else 0.0)
    out = dict(c=(x, y), size=size, reveal=reveal, eyes=eyes, dissolve=0.0, reach=0.0, glare=0.0, embers=False)
    drift = 0.03 * math.sin(t * 0.8 + hx * 3)
    out["c"] = (x + drift, y + 0.02 * math.sin(t * 1.1 + hy))
    if action == "whisper":
        lean = ramp(t, t0, t0 + 0.6)
        out["c"] = (x + toward * 0.16 * lean + drift, y - 0.04 * lean)
        out["glare"] = 1.5 * math.exp(-max(0.0, t - t0 - 0.3) / 0.5) if t >= t0 + 0.3 else 0.0
        out["reach"] = 0.25 + 0.4 * lean
    elif action == "circle":
        a = (t - t0) * 0.9 + (0 if hx < him[0] else math.pi)
        r = abs(hx - him[0]) or 0.8
        out["c"] = (him[0] + r * math.cos(a), hy + 0.12 * math.sin(a * 2))
    elif action == "reach":
        out["reach"] = 0.15 + 0.85 * ramp(t, t0, t1)
        out["c"] = (x + toward * 0.1 * ramp(t, t0, t1), y)
    elif action == "lunge":
        go = ramp(t, t0 + 0.2, t0 + 0.55)
        out["c"] = (x + (him[0] - x) * 0.55 * go, y - 0.1 * go)
        out["reach"] = 0.3 + 0.7 * go
        out["glare"] = 2.0 * go
    elif action == "chase":
        out["c"] = (him[0] - toward * 0.75 + drift, him[1] + 0.35)
        out["reach"] = 0.5 + 0.3 * math.sin(t * 2)
    elif action == "recoil":
        k = 1 + 2.70158 * (min(1.0, u * 3) - 1) ** 3 + 1.70158 * (min(1.0, u * 3) - 1) ** 2
        out["c"] = (x - toward * 0.35 * k, y + 0.04 * k)
        out["eyes"] = eyes * (1 - 0.6 * ramp(t, t0, t0 + 0.3))
        out["glare"] = 2.5 * math.exp(-(t - t0) / 0.25)
    elif action == "shrink":
        out["size"] = size * (1 - 0.72 * ramp(t, t0, t1))
        out["c"] = (x, y - 0.3 * ramp(t, t0, t1))
    elif action == "burn":
        out["dissolve"] = ramp(t, t0 + 0.05, t0 + 1.4)
        out["eyes"] = eyes * (1 - ramp(t, t0, t0 + 0.4))
        out["glare"] = 2.0 * math.exp(-max(0.0, t - t0) / 0.3)
        out["embers"] = True
    return out


def draw_shadow(fr, kind: str, t: float, prm: dict, seed: int = 3, flip: bool = False, t0: float = 0.0):
    """A shadow drawn from shadow_params (and its embers while it burns)."""
    D.shadow(fr, prm["c"], prm["size"], t, seed=seed, kind=kind, reveal=prm["reveal"], eyes=prm["eyes"],
             dissolve=prm["dissolve"] * 0.85, reach=prm["reach"], flip=flip, glare=prm["glare"])
    if prm["embers"]:
        embers(fr, t, t0, t0 + 1.6, (prm["c"][0], prm["c"][1] - 0.05), seed=seed + 20)
