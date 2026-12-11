"""
What people do in the rest of the world (your script writer's prompt, 2026-12-02: the vices, the decision, the body failing,
work, training, people), moved with the clips' craft: breathing, blinks, the eyes leading the head, weight in the body. Each
runs at any length, for him or anyone, on the spots it can happen at: standing, behind a counter or a table, on a seat.

perform(name, t, seconds, ctx, base, face) -> tools/onehabit_actions.perform's answer (base and face: its own helpers).
ctx also has "thing" (what's in their hand: onehabit_words.THINGS), "how" (a training goes badly, hard or strong) and "words"
(what they write on a wall).
"""

import math
from functools import lru_cache

import numpy as np
from PIL import Image, ImageDraw

import onehabit_fx as F
import onehabit_objects as OB
import onehabit_rig as R
from onehabit_fx import kv, pulse, strings_after
from onehabit_rig import V, clamp, hexc

W, H = F.W, F.H
SD = (-1, 1)
SITTING = ("seat", "bed_edge")
HOMES = ("seat", "table", "counter", "floor", "shower", "window", "climb", "bench", "rack", "bar", "bag", "drive")   # (the spots that are this module's, whatever is done there)


# --- where they are ------------------------------------------------------------------------------------------------------------------
def stance(ctx, t, seconds, base, **kw):
    """Someone at their spot: (their pose, what's in front of them as a function or None, where their hands rest)."""
    place, m = ctx["place"], ctx["mark"]
    kind, S = m.get("kind"), place.S
    if kind in SITTING:
        P = base(ctx, t, seconds, legs_mode="sit", knees=0.04, **kw)
    elif kind == "table":
        P = base(ctx, t, seconds, ground=False, **kw)
    else:
        P = base(ctx, t, seconds, ground=True, legs_mode="stand", **kw)
    sk = R.skeleton(P)
    if kind in SITTING:
        rest = [sk["pelvis"] + V(SD[i] * 0.42 * S, 0.12 * S) for i in (0, 1)]
    elif kind in ("table", "counter"):
        top = getattr(place, "TOP", m["y"] - 0.6 * S)
        rest = [V(sk["sh"][i][0] + SD[i] * 0.10 * S, top + 0.18 * S) for i in (0, 1)]
    else:
        rest = [sk["sh"][i] + V(SD[i] * 0.24 * S, 1.78 * S) for i in (0, 1)]
    return P, (place.seg(m) if hasattr(place, "seg") else None), rest


def _mouth(P):
    sk = R.skeleton(P)
    return sk["head"] + R.rot(V(0.0, 0.52 * P["S"]), P.get("tilt", 0.0))


def _answer(P, front=None, after=(), before=(), state=None, sounds=(), **kw):
    return {"P": P, "between": None, "between_fn": front, "after": list(after), "before": list(before), "state": state or {},
            "sounds": list(sounds), **kw}


def _own(ctx) -> bool:
    return ctx.get("eyes") in R.EXPR


def _smoke(p, age, S, seed=0, big=1.0):
    """Smoke breathed out: puffs rising and spreading."""
    def draw(cv):
        rng = np.random.default_rng(seed)
        for k in range(int(9 * big)):
            a, sp, born, sz = rng.uniform(-2.5, -0.6), rng.uniform(0.5, 1.3), rng.uniform(0, 0.7), rng.uniform(0.12, 0.28)
            u = (age - born) / 2.0
            if 0 < u < 1:
                q = p + V(math.cos(a) * sp * u * 1.3, math.sin(a) * sp * u * 1.5) * S * big
                cv.fill(R.ell(q[0], q[1], sz * S * big * (0.5 + 1.5 * u), sz * S * big * (0.4 + 1.2 * u), 22), hexc("#C9CCD2"),
                        0.42 * (1 - u) ** 1.3)
    return draw


# --- the vices -----------------------------------------------------------------------------------------------------------------------
def _drinks(ctx, t, seconds, base, face):
    thing = ctx.get("thing") if ctx.get("thing") in OB.HOLD else "can"
    up = max(kv(t, [(a, 0.0), (a + 0.38, 1.0, "out"), (a + 1.15, 1.0), (a + 1.55, 0.0)]) for a in (0.30, 2.5, 4.7))
    gulp = up * 0.5 * (1 + math.sin(t * 2 * math.pi * 2.6))
    P, front, rest = stance(ctx, t, seconds, base, head=(0.05 * up, -0.10 * up), tilt=-0.16 * up, raise_=0.10 * gulp)
    P.update(face(ctx, "tired"))
    if up > 0.5 and not _own(ctx):
        P["eyes"] = dict(open=0.08)
    S, m = P["S"], _mouth(P)
    hand = rest[1] + (m + V(0.46, 0.20) * S - rest[1]) * up + V(0.10, -0.30) * S * math.sin(math.pi * up) * (1 - up)
    P.update(arms=[rest[0], hand], hands=("mitten", "curl"), elbows=[(-0.6, 1.0), (0.9, 0.7)])
    ang = -0.95 * up

    def prop(cv):
        OB.hold(cv, thing, hand + V(0.02, -0.16) * S + V(-0.16 * up, -0.02 * up) * S, S, ang)
    snd = [("gulp", a + 0.5 + 0.38 * j, P["x"]) for a in (0.30, 2.5, 4.7) for j in range(2)]
    snd += [("can_open", 0.05, P["x"])] if thing in ("can", "energy") else []
    return _answer(P, front, [prop], sounds=snd)


def _smokes(ctx, t, seconds, base, face):
    thing = ctx.get("thing") if ctx.get("thing") in ("cigarette", "cigar") else "cigarette"
    light = kv(t, [(0.10, 0.0), (0.40, 1.0, "out"), (1.15, 1.0), (1.45, 0.0)])       # (the lighter up to it)
    drag = max(kv(t, [(a, 0.0), (a + 0.35, 1.0, "out"), (a + 0.95, 1.0), (a + 1.3, 0.0)]) for a in (0.15, 3.0))
    P, front, rest = stance(ctx, t, seconds, base, head=(0.0, 0.06 * drag), tilt=0.04 * drag, raise_=0.22 * drag,
                            slump=0.15)
    P.update(face(ctx, "tired"))
    S, m = P["S"], _mouth(P)
    at = m + V(0.34, 0.02) * S
    hand = rest[1] + (m + V(0.62, 0.22) * S - rest[1]) * (0.35 + 0.65 * drag)
    left = rest[0] + (m + V(0.30, 0.62) * S - rest[0]) * light
    P.update(arms=[left, hand], hands=("curl", "curl"), elbows=[(-0.7, 1.0), (0.9, 0.8)])
    flick = [0.35, 0.50, 0.65, 0.80]
    lit = 1.0 if 0.80 < t < 1.2 else 0.0
    cig = hand + (at - hand) * (0.85 if drag > 0.5 else 0.35)
    out = [a + 1.35 for a in (0.15, 3.0)]

    def prop(cv):
        OB.hold(cv, thing, cig, S, 0.12) if thing == "cigar" else OB.cigarette(cv, cig, S, 0.12, t, tip=t > 0.85)
        if light > 0.3:
            OB.lighter(cv, left + V(0.10, -0.22) * S, S, 0.0, lit, t)
            for a in flick:
                if 0 <= t - a < 0.06:
                    F.sparkle(cv, left + V(0.10, -0.42) * S, 0.14 * S, hexc("#FFD21F"), 0.9)
    after = [prop] + [_smoke(m + V(0.10, 0.05) * S, t - a, S, 3 + k) for k, a in enumerate(out) if t > a]
    return _answer(P, front, after, sounds=[("flick", a, P["x"]) for a in flick] + [("exhale", a, P["x"]) for a in out])


def _vapes(ctx, t, seconds, base, face):
    up = max(kv(t, [(a, 0.0), (a + 0.35, 1.0, "out"), (a + 0.9, 1.0), (a + 1.3, 0.0)]) for a in (0.20, 3.2))
    P, front, rest = stance(ctx, t, seconds, base, head=(0.0, 0.03 * up), raise_=0.25 * up)
    P.update(face(ctx, "tired"))
    S, m = P["S"], _mouth(P)
    hand = rest[1] + (m + V(0.45, 0.32) * S - rest[1]) * up
    P.update(arms=[rest[0], hand], hands=("mitten", "curl"), elbows=[(-0.6, 1.0), (0.9, 0.8)])
    after = [lambda cv: OB.vape(cv, hand + V(-0.06 * up, -0.22) * S, S, -0.35 * up, t)]
    after += [_smoke(m + V(0.10, 0.0) * S, t - a, S, 9 + k, 2.0) for k, a in enumerate((1.45, 4.45)) if t > a]
    return _answer(P, front, after, sounds=[("exhale", a, P["x"]) for a in (1.45, 4.45)])


def _eats(ctx, t, seconds, base, face):
    thing = ctx.get("thing") if ctx.get("thing") in ("burger", "pizza", "crisps", "apple", "meal") else "burger"
    per = 0.85 if thing in ("burger", "pizza", "crisps") else 1.15
    u = (t % per) / per
    up = kv(u, [(0.0, 0.0), (0.40, 1.0, "out"), (0.62, 1.0), (1.0, 0.0)])
    chew = 0.02 * math.sin(t * 2 * math.pi * 4.2)
    P, front, rest = stance(ctx, t, seconds, base, head=(0.0, 0.08 + chew), slump=0.18 if thing in ("burger", "pizza", "crisps")
                            else 0.0)
    P.update(face(ctx, "tired" if per < 1 else "normal"))
    S, m = P["S"], _mouth(P)
    low = R.skeleton(P)["collar"] + V(0.55, 1.05) * S
    hand = low + (m + V(0.34, 0.26) * S - low) * up
    hold = R.skeleton(P)["collar"] + V(-0.42, 1.15) * S
    P.update(arms=[hold, hand], hands=("mitten", "curl"), elbows=[(-0.8, 0.9), (0.9, 0.8)], arm_front=(True, True))

    def prop(cv):
        if thing == "crisps":
            OB.crisps(cv, hold + V(0.05, -0.05) * S, S, -0.12)
        elif thing == "meal":
            OB.meal(cv, hold + V(0.05, -0.12) * S, S)
        else:
            OB.hold(cv, thing, hand + V(-0.16, -0.16) * S, S, -0.25 * up)
        rng = np.random.default_rng(int(t / per))
        for _ in range(6 if per < 1 else 2):   # (crumbs)
            a = u - 0.45
            if a > 0:
                p = m + V(rng.uniform(-0.3, 0.3), 0.15 + 2.4 * a * a + rng.uniform(0, 0.2)) * S
                cv.fill(R.ell(p[0], p[1], 0.025 * S, 0.02 * S, 8), hexc("#D9A24A"), 0.9)
    snd = [("crunch", k * per + 0.40 * per, P["x"]) for k in range(int(seconds / per) + 1)]
    return _answer(P, front, [prop], sounds=snd)


def _games(ctx, t, seconds, base, face):
    jerk = 0.05 * math.sin(t * 2 * math.pi * 0.7) + 0.03 * pulse(t % 1.9, 0.9, 0.05, 0.3)
    P, front, rest = stance(ctx, t, seconds, base, head=(jerk, 0.10), tilt=0.5 * jerk, slump=0.28, lean=0.02)
    P.update(face(ctx, "stressed"))
    S = P["S"]
    c = R.skeleton(P)["collar"] + V(0.0, 1.10 + 0.02 * math.sin(t * 31)) * S
    P.update(arms=[c + V(-0.44, 0.04) * S, c + V(0.44, 0.04) * S], hands=("curl", "curl"), elbows=[(-0.9, 0.8), (0.9, 0.8)],
             arm_front=(True, True), rim=[(hexc("#5AA7D8"), math.pi * 0.10, math.pi * 0.90)])

    def prop(cv):
        OB.controller(cv, c, 1.1 * S, 0.06 * math.sin(t * 9))
    ks = [("keys", 0.0, P["x"], seconds)]
    return _answer(P, front, [prop], state={"screen": 1.0}, sounds=ks)


def _laptop_lid(cv, c, S, open_, glow):
    """A laptop from behind (its lid towards us), open 1 to shut 0, its light on him."""
    h = 0.95 * S * open_ + 0.05 * S
    lid = [c + V(-0.80, 0) * S, c + V(0.80, 0) * S, c + V(0.76 * S, -h), c + V(-0.76 * S, -h)]
    if glow > 0.02:
        cv.glow(c[0], c[1] - 1.5 * S, 2.1 * S, hexc("#3D8FC0"), 0.42 * glow, ry=1.5 * S)
    cv.part([c + V(-0.88, 0.0) * S, c + V(0.88, 0.0) * S, c + V(0.94, 0.10) * S, c + V(-0.94, 0.10) * S], hexc("#3A4048"), 4)
    cv.part(lid, hexc("#4A525C"), 5)
    p = c + V(0, -0.5 * h)
    cv.fill(R.ell(p[0], p[1], 0.07 * S, 0.07 * S * open_ + 1, 18), hexc("#8E979C"))


def _laptop(ctx, t, seconds, name, base, face):
    slam = name == "slams_laptop"
    shut = kv(t, [(0.75, 0.0), (0.93, 1.0, "in")]) if slam else 0.0
    lean = 1.0 - shut
    after = kv(t, [(1.1, 0.0), (1.9, 1.0)]) if slam else 0.0
    P, front, rest = stance(ctx, t, seconds, base, head=(0.0, 0.10 * lean + 0.30 * after), slump=0.30 * lean + 0.45 * after,
                            raise_=0.10 * lean, tilt=0.02 * math.sin(t * 0.9))
    P.update(face(ctx, "tired" if not slam else "sad" if t > 0.95 else "surprised" if t > 0.55 else "tired"))
    S = P["S"]
    top = getattr(ctx["place"], "TOP", P["y"] - 0.4 * S)
    c = V(P["x"], top + 0.34 * S)
    lid = c + V(0.62, -0.80 * (1 - shut)) * S
    P.update(arms=[rest[0] + V(0.10, 0) * S, lid if slam or (t % 2.6) > 1.3 else rest[1]], hands=("mitten", "mitten"),
             elbows=[(-0.8, 0.9), (0.9, 0.7)], rim=[(hexc("#5AA7D8"), math.pi * 0.10, math.pi * 0.90)] if shut < 0.5 else P["rim"])

    def prop(cv):
        _laptop_lid(cv, c, S, 1 - shut, 1 - shut)
    return _answer(P, front, [prop], state={"screen": 0.0}, sounds=[("slam_lid", 0.92, P["x"])] if slam else [])


def _coughs(ctx, t, seconds, base, face):
    fits = [0.35 + 0.42 * k + (0.5 if k >= 4 else 0.0) for k in range(int(seconds / 0.4) + 1)]
    c = max(pulse(t, a, 0.05, 0.28) for a in fits)
    down = kv(t, [(0.2, 0.0), (0.8, 1.0), (seconds - 0.4, 1.0), (seconds, 0.6)])
    P, front, rest = stance(ctx, t, seconds, base, head=(0.04 * c, 0.18 * down + 0.20 * c), slump=0.30 * down + 0.30 * c,
                            raise_=0.45 * c, lean=0.05 * down, tilt=0.10 * down, sweat=kv(t, [(0.8, 0.0), (1.3, 1.0)]))
    P.update(face(ctx, "hurt"))
    S, m = P["S"], _mouth(P)
    hand = m + V(0.30, 0.30 + 0.10 * c) * S
    P.update(arms=[rest[0], hand], hands=("mitten", "curl"), elbows=[(-0.6, 1.0), (0.9, 0.7)])
    return _answer(P, front, [], sounds=[("cough", a, P["x"]) for a in fits if a < seconds])


def _shivers(ctx, t, seconds, base, face):
    sh = math.sin(t * 2 * math.pi * 11) * 0.012 + math.sin(t * 2 * math.pi * 7.3) * 0.010
    P, front, rest = stance(ctx, t, seconds, base, head=(2 * sh, 0.18), slump=0.45, raise_=0.35 + 8 * sh, tilt=2 * sh, sweat=1.0)
    P.update(face(ctx, "hurt" if (t % 2.4) < 1.0 else "stressed"))
    S, col = P["S"], R.skeleton(P)["collar"]
    P.update(arms=[col + V(0.62, 1.00) * S, col + V(-0.62, 1.12) * S], hands=("mitten", "mitten"),
             elbows=[(-1.0, 0.55), (1.0, 0.55)], arm_front=(True, True))
    return _answer(P, front, [], sounds=[("heart", 0.4 + 0.75 * k, P["x"]) for k in range(int(seconds / 0.75))])


def _empty_wallet(ctx, t, seconds, base, face):
    op = kv(t, [(0.45, 0.0), (0.85, 1.0, "out")])
    P, front, rest = stance(ctx, t, seconds, base, head=(0.0, 0.16), slump=0.20 + 0.15 * op)
    P.update(face(ctx, "sad"))
    S = P["S"]
    c = R.skeleton(P)["collar"] + V(0.0, 1.05) * S
    P.update(arms=[c + V(-0.46, 0.10) * S, c + V(0.46, 0.10) * S], hands=("mitten", "mitten"), elbows=[(-0.9, 0.8), (0.9, 0.8)],
             arm_front=(True, True))

    def prop(cv):
        for sd in SD:
            w = 0.42 * S * (0.35 + 0.65 * op)
            cv.part([c + V(0, -0.24 * S), c + V(sd * w, -0.28 * S), c + V(sd * w, 0.22 * S), c + V(0, 0.26 * S)], hexc("#5A3B2A"), 4)
            cv.fill([c + V(sd * 0.05 * S, -0.18 * S), c + V(sd * w * 0.88, -0.21 * S), c + V(sd * w * 0.88, -0.08 * S),
                     c + V(sd * 0.05 * S, -0.06 * S)], hexc("#2E1E15"))
        if t > 0.95:   # (a single fly comes out)
            u = t - 0.95
            p = c + V(0.25 * math.sin(u * 5) + 0.30 * u, -0.35 * u - 0.2) * S
            cv.fill(R.ell(p[0], p[1], 5, 4, 10), R.INK)
            for sd in SD:
                cv.fill(R.ell(p[0] + sd * 6, p[1] - 5, 6, 3 + 2 * abs(math.sin(t * 60)), 10), hexc("#8E979C"), 0.8)
    return _answer(P, front, [prop], sounds=[("rustle", 0.5, P["x"])])


# --- the decision -----------------------------------------------------------------------------------------------------------------------
def _pours_out(ctx, t, seconds, base, face):
    thing = ctx.get("thing") if ctx.get("thing") in ("bottle", "can", "champagne", "energy", "glass") else "bottle"
    tip = kv(t, [(0.35, 0.0), (0.85, 1.0, "out")])
    place = ctx["place"]
    P, front, rest = stance(ctx, t, seconds, base, head=(0.10 * tip, 0.10), head_turn=0.25 * tip, tilt=0.04)
    P.update(face(ctx, "determined"))
    S = P["S"]
    sink = getattr(place, "sink", None)
    to = (sink + V(0.0, -0.95 * S)) if sink is not None else R.skeleton(P)["sh"][1] + V(0.95, 0.35) * S
    hand = rest[1] + (to - rest[1]) * kv(t, [(0.0, 0.5), (0.40, 1.0)])
    P.update(arms=[rest[0], hand], hands=("mitten", "curl"), elbows=[(-0.6, 1.0), (0.9, 0.6)])
    ang = 2.15 * tip

    def prop(cv):
        OB.hold(cv, thing, hand + V(0.06, -0.10) * S, S, ang)
        if tip > 0.6:
            lip = hand + V(0.06, -0.10) * S + R.rot(V(0, -0.50 * S), ang)
            end = V(lip[0] + 0.02 * S, (sink[1] if sink is not None else lip[1] + 1.4 * S))
            w = 0.07 * S * (1 + 0.15 * math.sin(t * 23))
            cv.fill(R.tube([lip, (lip + end) / 2 + V(0.03 * S * math.sin(t * 9), 0), end], [w * 0.6, w, w * 0.8]),
                    hexc("#C98A34") if thing in ("bottle", "can") else hexc("#E3C46A"), 0.9)
            for k in range(5):
                a = t * 7 + k * 1.3
                q = end + V(0.18 * math.cos(a), -0.10 * abs(math.sin(a * 2))) * S
                cv.fill(R.ell(q[0], q[1], 4, 4, 8), hexc("#E3B45A"), 0.85)
    return _answer(P, front, [prop], sounds=[("pour", 0.8, P["x"], max(0.5, seconds - 0.9))])


def _bins_it(ctx, t, seconds, base, face):
    u = (t % 1.05) / 1.05
    sw = kv(u, [(0.0, 0.0), (0.35, 1.0, "out"), (0.60, 0.15, "in"), (1.0, 0.0)])
    P, front, rest = stance(ctx, t, seconds, base, lean=0.06 * sw, head=(0.06 * sw, 0.14), slump=0.10)
    P.update(face(ctx, "determined"))
    S = P["S"]
    sh = R.skeleton(P)["sh"]
    bag = sh[0] + V(-0.20, 1.55) * S
    out, into = sh[1] + V(1.35, 0.95) * S, bag + V(0.30, -0.45) * S
    hand = into + (out - into) * sw
    P.update(arms=[bag + V(0.0, -0.34) * S, hand], hands=("curl", "fingers"), elbows=[(-0.8, 0.8), (0.9, 0.6)],
             arm_front=(True, True))
    things = ("can", "crisps", "bottle", "burger")

    def prop(cv):
        OB.bag(cv, bag + V(0, 0.10) * S, 1.5 * S)
        if 0.35 < u < 0.75:
            OB.hold(cv, things[int(t / 1.05) % 4], hand + V(0.0, -0.22) * S, 0.9 * S, 6 * (u - 0.35))
    n = int(seconds / 1.05) + 1
    return _answer(P, front, [prop], sounds=[("rustle", 1.05 * k + 0.6, P["x"]) for k in range(n)])


@lru_cache(maxsize=16)
def _marker(text: str, px: int):
    """Big words in thick marker, a little uneven (RGBA)."""
    from onehabit_film import _font

    font = _font(px, 800)
    rows = text.split("\n")
    w = int(max(font.getlength(r) for r in rows)) + px
    img = Image.new("RGBA", (w, int(px * 1.15 * len(rows)) + px // 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    rng = np.random.default_rng(len(text))
    for j, row in enumerate(rows):
        x = px * 0.3
        for ch in row:
            d.text((x, px * 1.1 * j + rng.uniform(-0.04, 0.04) * px), ch, font=font, fill=(16, 17, 20, 255))
            x += font.getlength(ch) + rng.uniform(-0.02, 0.02) * px
    return np.asarray(img)


def _writes_wall(ctx, t, seconds, base, face):
    text = str(ctx.get("words") or "DAY 1").upper()[:24]
    place, m = ctx["place"], ctx["mark"]
    S = place.S
    upright = bool(ctx.get("upright"))
    if " " in text and (len(text) > 8 or upright):   # (two rows)
        k = min((i for i, ch in enumerate(text) if ch == " "), key=lambda i: abs(i - len(text) / 2))
        text = text[:k] + "\n" + text[k + 1:]
    px = 0.95 * S
    if upright:   # (narrow: over his head)
        px = min(px, 500.0 / (0.72 * max(len(r) for r in text.split("\n"))))
    spr = _marker(text, int(px) * F.SS)
    w, h = spr.shape[1] / F.SS, spr.shape[0] / F.SS
    u = clamp((t - 0.4) / max(0.8, seconds - 1.6))
    if upright:
        x0, y0 = m["x"] - w / 2, max(20.0, m["y"] - 6.45 * S - h)
    else:
        x0, y0 = m["x"] + 0.55 * S, m["y"] - 6.6 * S
        win = getattr(place, "window", None)   # (on the wall, never over a window)
        if x0 + w > W - 30 or (win and x0 < win[2] and x0 + w > win[0] and m["x"] - 0.55 * S - w > 20):
            x0 = m["x"] - 0.55 * S - w
    tip = V(x0 + w * u, y0 + h * 0.5 + 0.18 * S * math.sin(t * 19) * (u < 1))
    P = base(ctx, t, seconds, ground=True, legs_mode="stand", lean=0.03 * (1 if x0 > m["x"] else -1))
    P.update(ctx.get("look") or {})
    sh = R.skeleton(P)["sh"]
    side = 1 if x0 > m["x"] or upright else 0
    reach = tip if u < 1 else sh[side] + V(SD[side] * 0.24, 1.78) * S
    d = reach - sh[side]
    reach = sh[side] + d / (np.linalg.norm(d) + 1e-9) * min(np.linalg.norm(d), 1.85 * S)
    arms = [None, None]
    arms[side] = reach
    P.update(arms=arms, elbows=[(-0.8, 0.8), (0.8, 0.8)])

    def wall(cv):
        n = max(1, int(spr.shape[1] * u))
        part = spr[:, :n]
        X, Y = int(x0 * F.SS), int(y0 * F.SS)
        ph, pw = part.shape[:2]
        y_, x_ = max(0, Y), max(0, X)
        roi = cv.img[y_:Y + ph, x_:X + pw]
        a = part[y_ - Y:y_ - Y + roi.shape[0], x_ - X:x_ - X + roi.shape[1], 3:4].astype(np.float32) / 255.0
        roi[:] = (roi.astype(np.float32) * (1 - a) + np.array(hexc("#E9E4D6"), np.float32) * a).astype(np.uint8)

    def draw(cv):
        info = R.draw_back(cv, P)
        if u < 1:
            q = info["hands"][side]
            cv.part(R.tube([q, q + (tip - q) / (np.linalg.norm(tip - q) + 1e-9) * 0.34 * S], [0.07 * S, 0.05 * S]), hexc("#22262E"), 3)
        return info
    return _answer(P, None, [], [wall], sounds=[("writing", 0.5, P["x"], seconds - 2.0)] if seconds > 2.4 else [],
                   draw=draw)


def _tears_up(ctx, t, seconds, base, face):
    rip = kv(t, [(0.85, 0.0), (1.10, 1.0, "out")])
    P, front, rest = stance(ctx, t, seconds, base, head=(0.0, 0.12), raise_=0.10 * rip)
    P.update(face(ctx, "determined"))
    S = P["S"]
    c = R.skeleton(P)["collar"] + V(0.0, 0.95) * S
    gap = 0.62 * rip
    hands_ = [c + V(-0.42 - gap, 0.05) * S, c + V(0.42 + gap, 0.05) * S]
    P.update(arms=hands_, hands=("curl", "curl"), elbows=[(-0.9, 0.7), (0.9, 0.7)], arm_front=(True, True))

    def prop(cv):
        for i, sd in enumerate(SD):
            b = c + V(sd * gap, -0.12 + 0.10 * rip) * S
            edge = [b + V(0.03 * (-1) ** k, -0.34 + 0.10 * k) * S for k in range(8)]
            outer = [b + V(sd * 0.36, 0.36) * S, b + V(sd * 0.36, -0.34) * S]
            cv.part(np.array(edge + outer), hexc("#E6E1D4"), 4)
            for k in range(3):
                cv.stroke([b + V(sd * 0.08, -0.18 + 0.16 * k) * S, b + V(sd * 0.30, -0.18 + 0.16 * k) * S], hexc("#8E8A80"), 3, wobble=0.0)
    return _answer(P, front, [prop], sounds=[("rip", 0.86, P["x"])])


# --- home -------------------------------------------------------------------------------------------------------------------------------
def _shower(ctx, t, seconds, name, base, face):
    hard = kv(t, [(0.0, 0.0), (0.25, 1.0, "out"), (1.6, 0.7), (2.4, 0.0)])     # (gasping, then still)
    gasp = math.sin(t * 2 * math.pi * 3.2) * hard
    P = base(ctx, t, seconds, ground=True, legs_mode="stand", head=(0.02 * gasp, -0.04 * hard + 0.06 * (1 - hard)),
             raise_=0.55 * hard + 0.10 * gasp, tilt=0.04 * gasp, breathe=0.8 * gasp + 0.4 * math.sin(t * 1.7))
    P.update(face(ctx, "surprised" if hard > 0.75 else "effort" if hard > 0.2 else "determined"))
    P.update(pal={**R.PAL, "hood": R.HEAD, "hood_d": hexc("#0D0F13"), "hood_l": hexc("#22272F"), "hood_p": R.HEAD},
             hooded=False, drawstrings=False)
    S = P["S"]
    col = R.skeleton(P)["collar"]
    hug = 1.0 if hard > 0.2 else 0.0
    P.update(arms=[col + V(0.45 * hug - 0.95 * (1 - hug), 0.95 + 0.6 * (1 - hug)) * S,
                   col + V(-0.45 * hug + 0.95 * (1 - hug), 1.05 + 0.5 * (1 - hug)) * S],
             elbows=[(-1.0, 0.5), (1.0, 0.5)], arm_front=(True, True))

    def splash(cv):
        rng = np.random.default_rng(int(t * 24))
        hd = R.skeleton(P)["head"]
        for _ in range(22):
            a = rng.uniform(math.pi * 1.05, math.pi * 1.95)
            r = rng.uniform(1.02, 1.30) * S
            p = hd + V(math.cos(a) * r, math.sin(a) * r * 0.95)
            cv.fill(R.ell(p[0], p[1], 3.2, 3.2, 8), hexc("#DDEDF5"), 0.75)
        for k in range(8):   # (running down his head)
            x = -0.8 + 0.23 * k
            y0 = -math.sqrt(max(0.0, 1 - x * x)) * S
            q = hd + V(x * S, y0 + ((t * 420 + 90 * k) % (1.5 * S)))
            cv.stroke([q, q + V(0, 0.14 * S)], hexc("#BFD8E6"), 3, alpha=0.7, wobble=0.0)
    return _answer(P, None, [splash], sounds=[("shower", 0.0, P["x"], seconds), ("gasp", 0.12, P["x"])])


def _sits(ctx, t, seconds, name, base, face):
    u = t / max(seconds, 1e-6)
    lx = kv(u, [(0, 0.0), (0.22, 0.0), (0.32, -0.7), (0.50, -0.7), (0.60, 0.7), (0.76, 0.7), (0.86, 0.0)])
    proud = name in ("sits_proud",)
    if ctx.get("other_head") is not None:
        f = ctx.get("f", 1)
        P, front, rest = stance(ctx, t, seconds, base, turn=0.16 * f, head_turn=0.42 * f, look=(0.3 * f, 0.0))
    else:
        P, front, rest = stance(ctx, t, seconds, base, look=(0.0 if proud else lx, 0.0), head=(0.0 if proud else 0.05 * lx, 0.02),
                                slump=0.0 if proud else 0.10)
    P.update(face(ctx, "normal"))
    P.update(arms=rest, hands=("mitten", "mitten"), elbows=[(-0.6, 1.0), (0.6, 1.0)],
             strings=strings_after(t, lambda tt: (0.02 * math.sin(tt), 0.0)))
    return _answer(P, front)


def _at_home_spot(ctx, t, seconds, name, base, face):
    kind = ctx["mark"].get("kind")
    if kind == "window":
        return _looks_out(ctx, t, seconds, base, face)
    if kind == "climb":
        return _stairs(ctx, t, seconds, "stairs_stuck", base, face)
    own = {"floor": _floor_sit, "bench": _bench, "rack": _squats, "bar": _bar_hang, "bag": _boxing, "drive": _drives}.get(kind)
    if own:
        return own(ctx, t, seconds, {"bag": "heavy_bag"}.get(kind, name), base, face)
    return _sits(ctx, t, seconds, name, base, face)


# --- the body failing ----------------------------------------------------------------------------------------------------------------------
def _trips(ctx, t, seconds, base, face):
    m, S, f = ctx["mark"], ctx["place"].S, ctx.get("f", 1)
    ground = m["y"]
    u = kv(t, [(0.55, 0.0), (1.10, 1.0, "in")])
    x = m["x"] + f * S * kv(t, [(0.0, -1.3), (0.55, -0.2, "lin"), (1.1, 0.75, "lin"), (1.3, 0.9, "out")])
    stand, low = ground - 2.28 * S, ground - 0.42 * S
    y = stand + (low - stand) * u + 0.06 * S * math.exp(-max(0, t - 1.1) * 6) * math.sin(max(0, t - 1.1) * 22) * (t > 1.1)
    stride = math.sin(t * 2 * math.pi * 1.9) * (1 - u) * (t < 0.6)
    ya = ground - 0.36 * S
    feet = [V(x - f * (0.15 + 1.25 * u) * S + sd * 0.30 * S * (1 - u) + stride * sd * 0.55 * S, ya - 0.28 * S * u * (1 + 0.5 * sd) -
              0.25 * S * max(0, stride * sd)) for sd in SD]
    P = base(ctx, t, seconds, legs_mode="feet", feet=feet, x=x, y=y, turn=0.55 * f, head_turn=0.60 * f, lean=f * 1.28 * u,
             knee_pref=(f * 1.0, 0.4))
    P.update(face(ctx, "surprised" if t < 1.1 else "hurt"))
    sh = R.skeleton(P)["sh"]
    ahead = [V(sh[i][0] + f * (0.9 + 0.3 * i) * S, ground - 0.16 * S) for i in (0, 1)]
    swing = [sh[i] + V(SD[i] * 0.4 + f * 0.5 * stride * SD[i], 1.55) * S for i in (0, 1)]
    P.update(arms=[swing[i] + (ahead[i] - swing[i]) * clamp(u * 1.6) for i in (0, 1)], hands=("fingers", "fingers"))
    after = [lambda cv: [F.puff(cv, V(x + f * 0.8 * S + sd * 60, ground - 8), t - 1.12, 0.20 * S, 0.6, hexc("#8E8A82"), (sd, -0.4)) for sd in SD]]
    return _answer(P, None, after, sounds=[("step", 0.2, x), ("step", 0.5, x), ("slam", 1.10, x)],
                   contact=(x, ground + 4, 1.4 * S, 0.35), state={"shake": 10 * math.exp(-(t - 1.1) * 8) if t > 1.1 else 0.0})


def _gets_up(ctx, t, seconds, base, face):
    m, S, f = ctx["mark"], ctx["place"].S, ctx.get("f", 1)
    ground = m["y"]
    u = kv(t, [(0.3, 0.0), (1.1, 0.35), (1.5, 0.35), (2.3, 1.0)])
    hw, ya = 0.40 * S, ground - 0.36 * S
    y = (ground - 0.42 * S) + ((ya - 1.90 * S) - (ground - 0.42 * S)) * u
    feet = [V(m["x"] + sd * hw + f * 0.75 * S * (1 - u) * (1 if sd > 0 else 0.6), ya) for sd in SD]
    P = base(ctx, t, seconds, legs_mode="feet", feet=feet, x=m["x"], y=y, turn=0.35 * f, head_turn=0.30 * f, lean=f * 0.50 * (1 - u),
             slump=0.35 * (1 - u), knee_pref=(f * 1.0, -0.6), legs_front=u < 0.5)
    P.update(face(ctx, "effort" if t < 2.1 else "determined"))
    sh, pel = R.skeleton(P)["sh"], R.skeleton(P)["pelvis"]
    floor = [V(pel[0] + SD[i] * 0.75 * S + f * 0.25 * S, ground - 0.16 * S) for i in (0, 1)]
    knee = [V(m["x"] + SD[i] * hw + f * 0.4 * S, ya - 0.85 * S) for i in (0, 1)]
    rest = [sh[i] + V(SD[i] * 0.24, 1.76) * S for i in (0, 1)]
    arms = []
    for i in (0, 1):
        a = floor[i] + (knee[i] - floor[i]) * kv(t, [(0.9, 0.0), (1.3, 1.0)])
        arms.append(a + (rest[i] - a) * kv(t, [(1.8, 0.0), (2.3, 1.0)]))
    P.update(arms=arms)
    return _answer(P, None, sounds=[("rustle", 0.35, m["x"]), ("step", 1.5, m["x"])], contact=(m["x"], ground + 4, 1.4 * S, 0.38))


def _spills(ctx, t, seconds, base, face):
    hit = 0.85
    u = kv(t, [(hit - 0.15, 0.0), (hit + 0.10, 1.0, "out")])
    j = pulse(t, hit, 0.05, 0.5)
    P, front, rest = stance(ctx, t, seconds, base, head=(0.0, -0.05 * j + 0.16 * kv(t, [(1.3, 0), (1.8, 1)])), raise_=0.5 * j, lean=-0.06 * j)
    P.update(face(ctx, "normal" if t < hit else "surprised" if t < hit + 0.8 else "sad"))
    S, sk = P["S"], R.skeleton(P)
    c = sk["collar"] + V(0.30, 0.62 + 0.15 * u) * S
    out = sk["sh"][0] + V(-0.95, 0.85) * S
    P.update(arms=[rest[0] + (out - rest[0]) * u, c + V(0.28 + 0.4 * u, 0.10 + 0.2 * u) * S], hands=("fingers" if u > 0.5 else "mitten", "curl"),
             elbows=[(-0.9, 0.6), (0.9, 0.8)], arm_front=(None, True))

    def prop(cv):
        OB.coffee(cv, c + V(0.06 + 0.35 * u, -0.10 + 0.10 * u) * S, S, -1.2 * u)
        if t > hit:
            g = clamp((t - hit) / 0.5)
            stain = R.catmull([sk["collar"] + V(x, 0.55 + y * g) * S for x, y in ((-0.35, 0.1), (0.0, 0.0), (0.38, 0.08), (0.44, 0.9), (0.16, 1.3),
                                                                                (-0.10, 1.05), (-0.40, 0.75))], closed=True, n=6)
            cv.fill(stain, hexc("#4A2E1E"), 0.78)
            rng = np.random.default_rng(4)
            for _ in range(16):
                a, sp = rng.uniform(-2.8, -0.3), rng.uniform(1.0, 3.0)
                age = t - hit
                if age < 0.7:
                    p = c + V(math.cos(a) * sp * age, math.sin(a) * sp * age + 3.2 * age * age) * S
                    cv.fill(R.ell(p[0], p[1], 0.045 * S, 0.045 * S, 10), hexc("#6A4428"), 1 - age / 0.7)
    return _answer(P, front, [prop], sounds=[("splash", hit, P["x"]), ("gasp", hit + 0.15, P["x"])])


def _panting(ctx, t, seconds, base, face):
    b = math.sin(t * 2 * math.pi * 1.25)
    P, front, rest = stance(ctx, t, seconds, base, head=(0.0, 0.34 + 0.04 * b), slump=0.55 + 0.06 * b, raise_=0.25 + 0.20 * b, lean=0.0,
                            sweat=1.0, legs=((0.30, -0.16), (0.30, -0.16)))
    P.update(face(ctx, "hurt" if not _own(ctx) and b > 0.2 else "effort"))
    S, sk = P["S"], R.skeleton(P)
    knees = [sk["pelvis"] + V(SD[i] * 0.62, 0.72) * S for i in (0, 1)]
    P.update(arms=knees, hands=("mitten", "mitten"), elbows=[(-1.0, 0.2), (1.0, 0.2)], arm_front=(True, True))
    m = sk["head"] + V(0.0, 0.62) * S
    after = [_smoke(m, (t + k * 0.8) % 2.4, 0.5 * S, 30 + k, 0.7) for k in range(2)] if getattr(ctx["place"], "light", "") != "day" else []
    n = int(seconds / 0.8) + 1
    return _answer(P, front, after, sounds=[("exhale", 0.4 + 0.8 * k, P["x"]) for k in range(n)])


def _yawns(ctx, t, seconds, base, face):
    y = kv(t, [(0.3, 0.0), (0.9, 1.0), (1.5, 1.0), (2.0, 0.0)])
    P, front, rest = stance(ctx, t, seconds, base, head=(0.0, 0.04 - 0.14 * y), raise_=0.45 * y, tilt=-0.06 * y, slump=0.18)
    P.update(face(ctx, "tired"))
    if 0.5 < t < 1.7 and not _own(ctx):
        P["eyes"] = dict(open=0.06)
    S, m = P["S"], _mouth(P)
    rub = kv(t, [(1.9, 0.0), (2.2, 1.0), (3.2, 1.0), (3.5, 0.0)])
    hand = rest[1] + (m + V(0.16, 0.02) * S - rest[1]) * max(y, 0) + (m + V(0.30 + 0.06 * math.sin(t * 16), -0.28) * S - rest[1]) * rub * (1 - y)
    P.update(arms=[rest[0], hand], hands=("mitten", "fingers" if y > 0.3 else "curl"), elbows=[(-0.6, 1.0), (0.9, 0.6)])

    def mouth(cv):   # (a black gape, only a lit edge on a black face)
        if y > 0.2 and rub < 0.1:
            cv.stroke(R.ell(m[0] - 0.05 * S, m[1] - 0.10 * S, 0.10 * S, 0.16 * S * y, 20), R.HAND_EDGE, 3, closed=True, wobble=0.0)
    return _answer(P, front, [mouth], sounds=[("exhale", 1.2, P["x"])])


def _head_down(ctx, t, seconds, base, face):
    d = kv(t, [(0.0, 0.5), (0.8, 1.0)])
    P, front, rest = stance(ctx, t, seconds, base, head=(0.0, 0.30 * d), slump=0.42 * d, raise_=-0.15 * d, tilt=0.02 * math.sin(t))
    P.update(face(ctx, "sad"))
    P.update(arms=rest, hands=("mitten", "mitten"))
    return _answer(P, front)


# --- the stairs ---------------------------------------------------------------------------------------------------------------------------
def _stairs(ctx, t, seconds, name, base, face):
    place = ctx["place"]
    S = place.S
    fast = name == "stairs_run"
    start = 0.2 if fast else 2.6
    top = place.marks.get("top")   # (a landing to stand on, when the steps have one)
    last = (top["x"] - place.x0) / place.step_w - 0.95 if top else place.n - 1.2
    rate = float(np.clip((last - start) / max(seconds - 1.0, 0.1), 2.2, 3.4)) if fast else 0.0
    if fast and top and t >= (last - start) / rate:   # (up: he stands there, getting his breath)
        up = t - (last - start) / rate
        P, front, rest = stance(dict(ctx, mark=top), t, seconds, base, raise_=0.22 * (0.5 - 0.5 * math.cos(up * 7.5)), turn=0.25, head_turn=0.25)
        P.update(face(ctx, "determined"))
        P.update(arms=rest, hands=("mitten", "mitten"))
        n = int((last - start) * 2)
        return _answer(P, front, sounds=[("run_step", j / (2 * rate), P["x"]) for j in range(n)])
    k = min(start + rate * t, last)                         # (how many steps up he is)
    if not fast:
        k = 2.6 + 0.5 * kv(t, [(0.0, 0.0), (0.7, 1.0, "out")])

    def foot(phase):
        j = math.floor(phase)
        u = phase - j
        e = F.ease(u)
        x = place.x0 + place.step_w * (j + 0.45 + e)
        y = place.y0 - place.step_h * min(j + 1 + e, place.n) - 0.5 * S * math.sin(math.pi * u) * (1 if fast else 0)
        return V(x, y - 0.36 * S)
    feet = [foot(k), foot(k + 0.5)] if fast else [V(place.x0 + place.step_w * (math.floor(k) + 0.45), place.y0 - place.step_h *
            (math.floor(k) + 1) - 0.36 * S), V(place.x0 + place.step_w * (math.floor(k) + 1.45), place.y0 - place.step_h * (math.floor(k) + 2) - 0.36 * S)]
    px = (feet[0][0] + feet[1][0]) / 2
    py = min((feet[0][1] + feet[1][1]) / 2 - 1.72 * S, max(feet[0][1], feet[1][1]) - 1.5 * S)
    b = math.sin(t * 2 * math.pi * 1.25)
    P = base(ctx, t, seconds, legs_mode="feet", feet=feet, x=px, y=py, turn=0.55, head_turn=0.55, lean=0.16 if fast else 0.10,
             knee_pref=(1.0, -0.2), slump=0.0 if fast else 0.40 + 0.05 * b, raise_=0.0 if fast else 0.25 + 0.18 * b,
             head=(0.05, 0.0) if fast else (0.06, 0.22 + 0.04 * b), sweat=0.0 if fast else 1.0)
    P.update(face(ctx, "determined" if fast else "hurt"))
    sh = R.skeleton(P)["sh"]
    if fast:
        sw = math.sin(k * 2 * math.pi)
        P["arms"] = [sh[0] + V(0.55 * sw, 1.15) * S, sh[1] + V(-0.55 * sw, 1.15) * S]
        P["elbows"] = [(-0.9, 0.6), (-0.9, 0.6)]
    else:
        rail = V(px + 0.9 * S, place.y0 - 230 - (px + 0.9 * S - place.x0) * place.step_h / place.step_w)
        P["arms"] = [sh[0] + V(0.0, 1.5) * S, sh[1] + (rail - sh[1]) * min(1.0, 1.85 * S / (np.linalg.norm(rail - sh[1]) + 1e-9))]
    n = int(seconds * rate * 2) if fast else 0
    snd = [("run_step", j / (2 * rate), px) for j in range(n)] if fast else [("exhale", 0.3 + 0.8 * j, px) for j in range(int(seconds / 0.8))]
    return _answer(P, None, sounds=snd, contact=(px, max(feet[0][1], feet[1][1]) + 0.4 * S, 0.9 * S, 0.30))


# --- at a window, his back to us -----------------------------------------------------------------------------------------------------------
def _looks_out(ctx, t, seconds, base, face):
    P = base(ctx, t, seconds, ground=True, legs_mode="stand", breathe=math.sin(t * 1.5))
    P.update(arms=None)

    def draw(cv):
        return R.draw_back(cv, P)
    return _answer(P, None, draw=draw)


# --- people ---------------------------------------------------------------------------------------------------------------------------------
def _to(ctx, P, i, far):
    """A point `far` head sizes from a shoulder towards the other one's chest."""
    S, sh = P["S"], R.skeleton(P)["sh"]
    o = ctx.get("other_head")
    f = ctx.get("f", 1)
    to = (V(*o) + V(0, 1.5 * S)) if o is not None else sh[i] + V(f * 3.0, 0.4) * S
    d = to - sh[i]
    return sh[i] + d / (np.linalg.norm(d) + 1e-9) * min(far * S, np.linalg.norm(d))


def _person(ctx, t, seconds, name, base, face):
    f = ctx.get("f", 1)
    alone = ctx.get("other_head") is None
    near = 1 if f > 0 else 0
    sitting = ctx["mark"].get("kind") in ("seat", "table")
    turn = dict(turn=(0.16 if sitting else 0.45) * f, head_turn=0.50 * f, look=(0.3 * f, 0.0)) if not alone else {}
    P, front, rest = stance(ctx, t, seconds, base, **turn)
    S, sk = P["S"], R.skeleton(P)
    arms, hands, el, after, snd, expr = list(rest), ["mitten", "mitten"], [(-0.6, 1.0), (0.6, 1.0)], [], [], "normal"
    u = kv(t, [(0.15, 0.0), (0.55, 1.0, "out")])
    thing = ctx.get("thing") if ctx.get("thing") in OB.HOLD else None
    if name == "refuses":
        shake = 0.10 * math.sin(t * 2 * math.pi * 1.7) * kv(t, [(0.2, 0), (0.4, 1), (1.6, 1), (1.9, 0)])
        P.update(head=(shake, 0.0), head_turn=(P.get("head_turn") or 0) + shake)
        arms[near] = rest[near] + (_to(ctx, P, near, 1.35) + V(0, -0.45) * S - rest[near]) * u
        hands[near], expr = "fingers", "determined"
    elif name in ("offers", "hands_over"):
        arms[near] = rest[near] + (_to(ctx, P, near, 1.75) - rest[near]) * u
        hands[near], expr = "curl", "happy" if name == "hands_over" else "normal"
        th = thing or ("can" if name == "offers" else "keys")
        after.append(lambda cv: OB.hold(cv, th, arms[near] + V(0.05 * f, -0.22) * S, S, 0.1 * f))
    elif name == "claps":
        c = sk["collar"] + V(0.0, 0.85) * S
        g = 0.10 + 0.34 * abs(math.sin(t * 2 * math.pi * 1.9))
        arms, hands, expr = [c + V(-g - 0.18, 0) * S, c + V(g + 0.18, 0) * S], ["fingers", "fingers"], "happy"
        el = [(-0.9, 0.8), (0.9, 0.8)]
        P["arm_front"] = (True, True)
        snd = [("clap", 0.13 + 0.263 * k, P["x"]) for k in range(int(seconds / 0.263))]
    elif name == "cheers":
        h = abs(math.sin(t * 2 * math.pi * 1.6))
        arms = [sk["sh"][i] + V(SD[i] * 0.55, -1.45 - 0.15 * h) * S for i in (0, 1)]
        hands, expr = ["curl", "curl"], "happy"
        if not sitting:
            P["y"] -= 0.14 * S * h
        snd = [("cheer", 0.1, P["x"])]
    elif name == "gasps":
        j = pulse(t, 0.15, 0.06, 0.6)
        P.update(raise_=0.5 * j + 0.15, head=(-0.05 * f * u, -0.03 * j))
        arms[near] = rest[near] + (_mouth(P) + V(0.12 * f, 0.10) * S - rest[near]) * kv(t, [(0.12, 0), (0.35, 1, "out")])
        hands[near], expr, snd = "fingers", "surprised", [("gasp", 0.12, P["x"])]
        P["surprise"] = 0.9 * j
    elif name == "whispers":
        P.update(lean=0.10 * f * u, head=(0.10 * f * u, 0.02 * math.sin(t * 6)))
        arms[near] = rest[near] + (_mouth(P) + V(0.40 * f, 0.0) * S - rest[near]) * u
        hands[near], expr = "fingers", "annoyed"
        snd = [("murmur", 0.4, P["x"])]
    elif name == "blocks":
        arms = [rest[i] + (sk["sh"][i] + V(SD[i] * 1.55, 0.15) * S - rest[i]) * u for i in (0, 1)]
        hands, expr = ["fingers", "fingers"], "angry"
    elif name == "comforts":
        gap = abs(ctx["other_head"][0] - ctx["mark"]["x"]) if not alone else 0.0
        step = f * max(0.0, gap - 2.5 * S) * kv(t, [(0.0, 0.0), (0.7, 1.0)])
        P["x"] = P["x"] + step
        arms = [r + V(step, 0) for r in arms]
        rest = list(arms)
        arms[near] = rest[near] + (_to(ctx, P, near, 1.85) + V(0, -0.55) * S - rest[near]) * u
        expr = "normal"
        P.update(head=(0.04 * f, 0.04))
    elif name == "toasts":
        arms[near] = rest[near] + (sk["sh"][near] + V(f * 0.85, -0.30) * S - rest[near]) * u
        hands[near], expr = "curl", "happy"
        after.append(lambda cv: OB.hold(cv, thing or "glass", arms[near] + V(0.03 * f, -0.26) * S, S, 0.0))
    elif name == "calls":
        arms[near] = rest[near] + (sk["head"] + V(0.92 * (1 if near else -1), 0.25) * S - rest[near]) * u
        hands[near] = "curl"
        P.update(head=(0.0, 0.03 * max(0.0, math.sin(t * 2.4))))
        after.append(lambda cv: OB.phone(cv, arms[near] + V(-0.06 * (1 if near else -1), -0.16) * S, S, 0.15 * f, 0.0))
    elif name == "cries_table":
        b = pulse(t % 1.1, 0.2, 0.07, 0.45)
        P.update(head=(0.0, 0.42 + 0.04 * b), slump=0.60 + 0.06 * b, raise_=0.3 * b, tears=(1.0, 1.0), tear_t=t)
        sk2 = R.skeleton(P)
        arms = [sk2["head"] + V(SD[i] * 0.40, 0.50) * S for i in (0, 1)]
        hands, expr, el = ["fingers", "fingers"], "sob", [(-0.9, 0.6), (0.9, 0.6)]
        snd = [("sob", 0.3 + 1.1 * k, P["x"]) for k in range(int(seconds / 1.1))]
    P.update(face(ctx, expr))
    P.update(arms=arms, hands=tuple(hands), elbows=el)
    return _answer(P, front, after, sounds=snd)


def _hug(ctx, t, seconds, name, base, face):
    """A hug: both step in and their arms go round each other (both do "hugs")."""
    m, S, f = ctx["mark"], ctx["place"].S, ctx.get("f", 1)
    o = ctx.get("other_head")
    gap = abs(o[0] - m["x"]) if o is not None else 3 * S
    go = kv(t, [(0.25, 0.0), (1.0, 1.0)])
    x = m["x"] + f * go * max(0.0, (gap - 1.55 * S) / 2)
    P = base(ctx, t, seconds, ground=True, legs_mode="stand", x=x, turn=0.60 * f, head_turn=0.60 * f, lean=0.07 * f * go,
             head=(0.06 * f * go, 0.10 * go), slump=0.06 * go)
    P.update(face(ctx, "happy" if not _own(ctx) and t > 1.0 else "sad"))
    sh = R.skeleton(P)["sh"]
    rest = [sh[i] + V(SD[i] * 0.24, 1.76) * S for i in (0, 1)]
    far = [sh[i] + V(f * (1.45 - 0.25 * (i == (0 if f > 0 else 1))), 0.45 + 0.35 * (i == 1)) * S for i in (0, 1)]
    P.update(arms=[rest[i] + (far[i] - rest[i]) * kv(t, [(0.6, 0.0), (1.2, 1.0, "out")]) for i in (0, 1)], elbows=[(0.0, 1.0), (0.0, 1.0)],
             arm_front=(True, True) if f < 0 else (None, True))
    return _answer(P, None, contact=(x, m["y"] + 4, 1.3 * S, 0.36), sounds=[("rustle", 1.0, x)])


def _handshake(ctx, t, seconds, name, base, face):
    m, S, f = ctx["mark"], ctx["place"].S, ctx.get("f", 1)
    o = ctx.get("other_head")
    gap = abs(o[0] - m["x"]) if o is not None else 3 * S
    go = kv(t, [(0.1, 0.0), (0.7, 1.0)])
    x = m["x"] + f * go * max(0.0, (gap - 3.3 * S) / 2)
    P = base(ctx, t, seconds, ground=True, legs_mode="stand", x=x, turn=0.55 * f, head_turn=0.60 * f)
    P.update(face(ctx, "normal"))
    sh = R.skeleton(P)["sh"]
    near = 1 if f > 0 else 0
    pump = 0.10 * math.sin(t * 2 * math.pi * 2.0) * kv(t, [(0.9, 0.0), (1.0, 1.0), (2.0, 1.0), (2.3, 0.2)])
    mid = V(m["x"] + f * gap / 2, sh[near][1] + (0.80 + pump) * S)
    arms = [sh[i] + V(SD[i] * 0.24, 1.76) * S for i in (0, 1)]
    arms[near] = arms[near] + (mid - V(f * 0.22 * S, 0) - arms[near]) * kv(t, [(0.45, 0.0), (0.9, 1.0, "out")])
    P.update(arms=arms, hands=("mitten", "mitten"))
    return _answer(P, None, contact=(x, m["y"] + 4, 1.3 * S, 0.36), sounds=[("slap", 0.9, x)])


def _helps_up(ctx, t, seconds, name, base, face):
    P, front, rest = stance(ctx, t, seconds, base, turn=0.5 * ctx.get("f", 1), head_turn=0.6 * ctx.get("f", 1))
    f, S = ctx.get("f", 1), P["S"]
    near = 1 if f > 0 else 0
    sh = R.skeleton(P)["sh"]
    pull = kv(t, [(0.8, 0.0), (1.8, 1.0)])
    P.update(lean=f * (0.14 - 0.20 * pull), head=(0.05 * f, 0.10 * (1 - pull)))
    P.update(face(ctx, "normal"))
    arms = list(rest)
    arms[near] = sh[near] + V(f * 1.45, 1.35 - 0.75 * pull) * S
    P.update(arms=arms, hands=("mitten", "mitten"))
    return _answer(P, front)


ACTS = {"trips": _trips, "gets_up": _gets_up, "spills": _spills, "panting": _panting, "yawns": _yawns, "head_down": _head_down,
        "looks_out": _looks_out, "drinks": _drinks, "smokes": _smokes, "vapes": _vapes, "eats": _eats, "games": _games, "coughs": _coughs,
        "shivers": _shivers, "empty_wallet": _empty_wallet, "pours_out": _pours_out, "bins_it": _bins_it,
        "writes_wall": _writes_wall, "tears_up": _tears_up}
# --- work and business ------------------------------------------------------------------------------------------------------------------
def _carries(ctx, t, seconds, name, base, face):
    n = 1 if ctx.get("how") == "fails" else 3 if ctx.get("how") == "strong" else 2
    drop = kv(t, [(0.9, 0.0), (1.35, 1.0, "in")]) if name == "drops" else 0.0
    sway = 0.04 * math.sin(t * 2 * math.pi * 0.9) * (1 if n < 3 or name == "drops" else 0.3)
    strain = 0.0 if ctx.get("how") == "strong" else 1.0
    P, front, rest = stance(ctx, t, seconds, base, lean=sway, head=(0.0, -0.04), raise_=0.10 * strain, sweat=strain * (t > 0.5),
                            legs=((0.20, -0.08), (0.20, -0.08)))
    P.update(face(ctx, "surprised" if drop > 0.05 else "effort" if strain else "normal"))
    S, col = P["S"], R.skeleton(P)["collar"]
    c = col + V(0.0, 1.35) * S
    P.update(arms=[c + V(-0.72, 0.30) * S, c + V(0.72, 0.30) * S] if drop < 0.1 else [c + V(-1.0, -0.2) * S, c + V(1.0, -0.2) * S],
             hands=("fingers", "fingers"), elbows=[(-0.9, 0.7), (0.9, 0.7)], arm_front=(True, True))

    def prop(cv):
        for k in range(n):
            q = c + V(0.03 * (-1) ** k, -0.05 - 0.62 * k) * S
            if drop > 0:
                q = q + V(0.5 * (k - 0.6) * drop, (3.3 + 0.62 * k) * drop) * S
            OB.box(cv, q, S, 0.6 * (k - 0.6) * drop, 1.35, 0.62)
    return _answer(P, front, [prop], sounds=[("slam", 1.33, P["x"]), ("gasp", 1.0, P["x"])] if name == "drops" else [("step", 0.3, P["x"])],
                   state={"shake": 8 * math.exp(-(t - 1.35) * 8) if name == "drops" and t > 1.35 else 0.0})


def _serves(ctx, t, seconds, name, base, face):
    u = kv(t, [(0.2, 0.0), (0.8, 1.0, "out")])
    P, front, rest = stance(ctx, t, seconds, base, head=(0.06, 0.04), lean=0.03 * u)
    P.update(face(ctx, "tired"))
    S, col = P["S"], R.skeleton(P)["collar"]
    c = col + V(0.25 + 0.55 * u, 1.05 - 0.10 * u) * S
    P.update(arms=[c + V(-0.55, 0.12) * S, c + V(0.55, 0.12) * S], elbows=[(-0.7, 0.9), (0.9, 0.7)], arm_front=(True, True))
    return _answer(P, front, [lambda cv: OB.tray(cv, c, S)], sounds=[("phone_down", 0.8, P["x"])])


def _mops(ctx, t, seconds, name, base, face):
    s = math.sin(t * 2 * math.pi * 0.75)
    P, front, rest = stance(ctx, t, seconds, base, lean=0.10 + 0.03 * s, head=(0.05, 0.22), slump=0.22, turn=0.25)
    P.update(face(ctx, "tired"))
    S, m = P["S"], ctx["mark"]
    foot = V(m["x"] + (1.25 + 0.55 * s) * S, m["y"] - 0.05 * S)
    top = R.skeleton(P)["collar"] + V(0.15, 0.35) * S
    d = foot - top
    P.update(arms=[top + d * 0.42, top + d * 0.16], hands=("curl", "curl"), elbows=[(-0.7, 0.9), (0.9, 0.6)], arm_front=(True, True))

    def mop(cv):
        cv.stroke([top - d * 0.06, foot], R.INK, 15, wobble=0.0)
        cv.stroke([top - d * 0.06, foot], hexc("#B98C58"), 9, wobble=0.0)
        cv.part(R.catmull([foot + V(x, y) * S for x, y in ((-0.14, -0.14), (0.14, -0.14), (0.42, 0.10), (-0.42, 0.10))], closed=True, n=5), hexc("#C9CCD2"), 4)
    return _answer(P, front, [mop], sounds=[("rustle", 0.2 + 0.67 * k, P["x"]) for k in range(int(seconds / 0.67))])


def _headset(ctx, t, seconds, name, base, face):
    nod = 0.04 * math.sin(t * 2.2)
    P, front, rest = stance(ctx, t, seconds, base, head=(0.0, 0.06 + nod), slump=0.22)
    P.update(face(ctx, "tired"))
    S, hd = P["S"], R.skeleton(P)["head"]
    ty = [0.10 * max(0.0, math.sin(t * 9 + i * 2)) for i in (0, 1)]
    P.update(arms=[rest[i] + V(-SD[i] * 0.30, -ty[i]) * S for i in (0, 1)], hands=("mitten", "mitten"), elbows=[(-0.8, 0.8), (0.8, 0.8)])

    def gear(cv):
        cv.stroke(R.ell(hd[0], hd[1], 1.06 * S, 1.06 * S, 40, a0=math.pi * 1.05, a1=math.pi * 1.95), hexc("#2A2E35"), 0.10 * S, wobble=0.0)
        for sd in SD:
            cv.part(R.ell(hd[0] + sd * 1.02 * S, hd[1] + 0.06 * S, 0.17 * S, 0.27 * S, 24), hexc("#2A2E35"), 4)
        cv.stroke(R.catmull([hd + V(-1.02, 0.20) * S, hd + V(-0.90, 0.66) * S, hd + V(-0.42, 0.74) * S], n=8), hexc("#2A2E35"), 7)
        cv.part(R.ell(hd[0] - 0.40 * S, hd[1] + 0.74 * S, 0.08 * S, 0.06 * S, 16), hexc("#14161B"), 3)
    return _answer(P, front, [gear], sounds=[("keys", 0.0, P["x"], seconds), ("murmur", 0.6, P["x"])])


def _packs(ctx, t, seconds, name, base, face):
    u = (t % 1.7) / 1.7
    tape = kv(u, [(0.10, 0.0), (0.45, 1.0), (0.60, 1.0), (0.75, 0.0)])
    P, front, rest = stance(ctx, t, seconds, base, head=(0.0, 0.14), lean=0.02 * math.sin(t * 3))
    P.update(face(ctx, "determined"))
    S = P["S"]
    c = V(P["x"] if P.get("ground", True) else P["x"], getattr(ctx["place"], "TOP", P["y"]) - 0.36 * S)
    hand = c + V(-0.55 + 1.05 * tape, -0.46) * S
    P.update(arms=[c + V(-0.70, 0.10) * S, hand], hands=("mitten", "curl"), elbows=[(-0.9, 0.7), (0.9, 0.6)], arm_front=(True, True))

    def prop(cv):
        OB.box(cv, c, S, 0.0, 1.55, 0.95)
        cv.stroke([c + V(-0.75, -0.47) * S, hand + V(0, 0.02) * S], hexc("#E6DCC4"), 10, alpha=0.9, wobble=0.0)
        cv.part(R.ell(hand[0] + 0.06 * S, hand[1] - 0.16 * S, 0.17 * S, 0.17 * S, 24), hexc("#C9A36E"), 4)
        for k in range(min(3, int(t / 1.7))):
            OB.box(cv, c + V(1.75, 0.05 - 0.72 * k) * S, S, 0.0, 1.2, 0.70)
    return _answer(P, front, [prop], sounds=[("rip", 1.7 * k + 0.25, P["x"]) for k in range(int(seconds / 1.7) + 1)])


def _repairs(ctx, t, seconds, name, base, face):
    s = math.sin(t * 2 * math.pi * 1.3)
    P, front, rest = stance(ctx, t, seconds, base, lean=0.34, head=(0.06, 0.14), turn=0.55, head_turn=0.60, legs=((0.18, -0.06), (0.18, -0.06)))
    P.update(face(ctx, "determined"))
    S, sh = P["S"], R.skeleton(P)["sh"]
    h1 = sh[1] + V(1.35, 0.70 + 0.10 * s) * S
    P.update(arms=[sh[0] + V(1.2, 0.9) * S, h1], hands=("mitten", "curl"), elbows=[(0.2, 1.0), (0.2, 1.0)])

    def spanner(cv):
        a = h1 + V(0.16, 0.08) * S
        b = a + R.rot(V(0.62 * S, 0), 0.25 + 0.35 * s)
        cv.stroke([a, b], R.INK, 17, wobble=0.0)
        cv.stroke([a, b], hexc("#A9B1BD"), 11, wobble=0.0)
        cv.part(R.ell(b[0], b[1], 0.11 * S, 0.11 * S, 18), hexc("#A9B1BD"), 3)
    return _answer(P, front, [spanner], sounds=[("clank", 0.35 + 0.77 * k, P["x"]) for k in range(int(seconds / 0.77))])


def _polishes(ctx, t, seconds, name, base, face):
    a = t * 2 * math.pi * 0.8
    P, front, rest = stance(ctx, t, seconds, base, lean=0.14, turn=0.45, head_turn=0.50, head=(0.05, 0.10))
    P.update(face(ctx, "normal"))
    S, sh = P["S"], R.skeleton(P)["sh"]
    h1 = sh[1] + V(1.25 + 0.30 * math.cos(a), 0.85 + 0.22 * math.sin(a)) * S
    P.update(arms=[rest[0], h1], hands=("mitten", "fingers"), elbows=[(-0.6, 1.0), (0.4, 1.0)])
    return _answer(P, front, [lambda cv: cv.part(R.ell(h1[0] + 0.15 * S, h1[1] + 0.10 * S, 0.26 * S, 0.16 * S, 20), hexc("#E3A52E"), 4)],
                   sounds=[("rustle", 0.2 + 0.62 * k, P["x"]) for k in range(int(seconds / 0.62))])


def _cooks(ctx, t, seconds, name, base, face):
    flip = kv(t % 1.4, [(0.2, 0.0), (0.5, 1.0, "out"), (0.95, 0.0, "in")])
    P, front, rest = stance(ctx, t, seconds, base, head=(0.06, 0.10))
    P.update(face(ctx, "happy" if ctx.get("how") == "strong" else "determined"))
    S = P["S"]
    top = getattr(ctx["place"], "TOP", P["y"] - 2 * S)
    h1 = V(P["x"] + 0.95 * S, top - (0.20 + 0.25 * flip) * S)
    P.update(arms=[rest[0], h1], hands=("mitten", "curl"), elbows=[(-0.6, 1.0), (0.9, 0.6)], arm_front=(None, True))

    def prop(cv):
        e = h1 + V(0.62, -0.06 - 0.25 * flip) * S
        cv.stroke([h1, e], R.INK, 14, wobble=0.0)
        cv.stroke([h1, e], hexc("#A9B1BD"), 8, wobble=0.0)
        cv.part(R.ell(e[0] + 0.10 * S, e[1], 0.20 * S, 0.05 * S, 20), hexc("#A9B1BD"), 3)
        OB.burger(cv, e + V(0.08, -0.16 - 1.1 * flip) * S, 0.8 * S, 6.28 * flip)
    return _answer(P, front, [prop], sounds=[("sizzle", 0.0, P["x"], seconds)])


def _talks_camera(ctx, t, seconds, name, base, face):
    P, front, rest = stance(ctx, t, seconds, base, head=(0.03 * math.sin(t * 3.1), 0.03 * math.sin(t * 4.3)), tilt=0.04 * math.sin(t * 1.7))
    P.update(face(ctx, "happy" if ctx.get("how") == "strong" else "normal"))
    S, sh = P["S"], R.skeleton(P)["sh"]
    g = [0.5 + 0.5 * math.sin(t * 2.6 + i * 1.8) for i in (0, 1)]
    P.update(arms=[sh[i] + V(SD[i] * (0.65 + 0.15 * g[i]), 1.15 - 0.45 * g[i]) * S for i in (0, 1)], hands=("fingers", "fingers"), elbows=[(-0.8, 0.9), (0.8, 0.9)])
    return _answer(P, front)


def _presents(ctx, t, seconds, name, base, face):
    point = kv(t, [(0.2, 0.0), (0.6, 1.0, "out"), (2.2, 1.0), (2.6, 0.5)])
    P, front, rest = stance(ctx, t, seconds, base, turn=0.30, head_turn=0.20, head=(0.0, 0.03 * math.sin(t * 3)))
    P.update(face(ctx, "normal"))
    S, sh = P["S"], R.skeleton(P)["sh"]
    P.update(arms=[rest[0], rest[1] + (sh[1] + V(1.30, -0.85) * S - rest[1]) * point], hands=("mitten", "point"), elbows=[(-0.6, 1.0), (0.6, 0.8)])
    return _answer(P, front)


def _signs(ctx, t, seconds, name, base, face):
    w = math.sin(t * 13) * (0.4 < t < seconds - 0.4)
    P, front, rest = stance(ctx, t, seconds, base, head=(0.0, 0.18))
    P.update(face(ctx, "normal"))
    S = P["S"]
    top = getattr(ctx["place"], "TOP", P["y"])
    c = V(P["x"] + 0.10 * S, top + 0.22 * S)
    h1 = c + V(-0.25 + 0.22 * min(3.0, t), -0.18 + 0.05 * w) * S
    P.update(arms=[c + V(-0.75, 0.0) * S, h1], hands=("mitten", "curl"), elbows=[(-0.8, 0.8), (0.9, 0.7)], arm_front=(True, True))

    def prop(cv):
        cv.part([c + V(x, y) * S for x, y in ((-0.62, -0.12), (0.66, -0.12), (0.80, 0.22), (-0.76, 0.22))], hexc("#EEE9DC"), 4)
        for k in range(2):
            cv.stroke([c + V(-0.45, 0.0 + 0.09 * k) * S, c + V(0.40 - 0.2 * k, 0.0 + 0.09 * k) * S], hexc("#B4AD9E"), 3, wobble=0.0)
        cv.part(R.tube([h1 + V(0.02, 0.10) * S, h1 + V(0.20, -0.34) * S], [0.035 * S, 0.05 * S]), hexc("#1C3A8A"), 3)
    return _answer(P, front, [prop], sounds=[("marker", 0.5, P["x"]), ("marker", 0.9, P["x"])])


def _throws_down(ctx, t, seconds, name, base, face):
    thr = kv(t, [(0.55, 0.0), (0.80, 1.0, "in")])
    tall = kv(t, [(1.0, 0.0), (1.6, 1.0)])
    P, front, rest = stance(ctx, t, seconds, base, lean=0.05 * thr * (1 - tall), slump=0.20 * (1 - tall), raise_=0.15 * thr * (1 - tall), head=(0.0, 0.12 * (1 - tall)))
    P.update(face(ctx, "angry" if t < 1.1 else "determined"))
    S, sh, m = P["S"], R.skeleton(P)["sh"], ctx["mark"]
    up, down = sh[1] + V(0.75, -0.55) * S, sh[1] + V(0.55, 1.35) * S
    hand = (rest[1] + (up - rest[1]) * kv(t, [(0.1, 0.0), (0.5, 1.0, "out")])) * (1 - thr) + down * thr
    hand = hand + (rest[1] - hand) * tall
    P.update(arms=[rest[0], hand], hands=("curl" if tall < 0.5 else "mitten",) * 2, elbows=[(-0.6, 1.0), (0.9, 0.6)])
    thing = ctx.get("thing") if ctx.get("thing") in ("badge", "keys", "envelope") else "badge"

    def prop(cv):
        if t < 0.72:
            OB.hold(cv, thing, hand + V(0.05, -0.10) * S, S, 0.1)
        else:
            u = clamp((t - 0.72) / 0.28)
            p = V(m["x"] + (0.9 + 0.35 * u) * S, m["y"] - 3.2 * S * (1 - u) - 0.04 * S)
            OB.hold(cv, thing, p, S, 3.0 * u)
    return _answer(P, front, [prop], sounds=[("whoosh", 0.55, P["x"]), ("slap", 1.0, P["x"])])


# --- training (how: fails, strains, strong) ----------------------------------------------------------------------------------------------
def _how(ctx):
    h = ctx.get("how")
    return h if h in ("fails", "strains", "strong") else "strong" if ctx.get("fit") else "strains"


def _push_ups(ctx, t, seconds, name, base, face):
    """Push-ups seen from his side: his body a plank, going down and up; he fails: it folds and his face hits the floor."""
    m, S, how = ctx["mark"], ctx["place"].S * (0.86 if ctx.get("upright") else 1.0), _how(ctx)   # (upright: all of him in)
    per = {"fails": 1.9, "strains": 1.5, "strong": 0.95}[how]
    u = 0.5 - 0.5 * math.cos(2 * math.pi * (t % per) / per)
    fail = kv(t, [(2 * per, 0.0), (2 * per + 0.35, 1.0, "in")]) if how == "fails" else 0.0
    down = max(u * (1 - fail), fail)
    sh_ = 0.0 if how == "strong" else 0.02 * math.sin(t * 46) * (0.4 + 0.6 * u)
    g = m["y"]
    toe = V(m["x"] - 2.55 * S, g - 0.30 * S)
    shy = g - (2.05 - 0.98 * down) * S + sh_ * S
    shp = V(m["x"] + 1.35 * S, shy)
    d = (shp - toe) / (np.linalg.norm(shp - toe) + 1e-9)
    pel = toe + d * 2.05 * S + V(0, -0.28 * S) + V(0, (0.30 * fail + (0.16 if how == "fails" else 0.06 if how == "strains" else 0.0)) * S)
    ang = math.atan2(shp[1] - pel[1], shp[0] - pel[0]) + math.pi / 2
    P = base(ctx, t, seconds, S=S, legs_mode="feet", feet=[toe + V(0, 0.0), toe + V(0.10 * S, 0.02 * S)], foot_rot=[1.1, 1.1], x=pel[0], y=pel[1], lean=ang, turn=0.75,
             head_turn=0.80, head=(0.05, 0.02 + 0.15 * fail), sweat=1.0 if how != "strong" else 0.0, knee_pref=(0.0, 1.0), sleeves="up" if how == "strong" else "down",
             build="fit" if how == "strong" else "normal")
    P.update(face(ctx, "hurt" if fail > 0.5 else "effort" if how != "strong" or u > 0.5 else "determined"))
    hands_ = [V(m["x"] + 1.55 * S, g - 0.14 * S), V(m["x"] + 1.30 * S, g - 0.10 * S)]
    P.update(arms=hands_, hands=("mitten", "mitten"), elbows=[(-1.0, 0.0), (-1.0, 0.0)])
    n = int(seconds / per) + 1
    snd = [("exhale", per * (k + 0.8), m["x"]) for k in range(n)] + ([("slam", 2 * per + 0.33, m["x"])] if how == "fails" else [])
    head = R.skeleton(P)["head"]
    return _answer(P, None, sounds=snd, contact=(m["x"] - 0.4 * S, g + 4, 2.5 * S, 0.36),
                   subject={"head": head, "pelvis": V(m["x"], g - 0.6 * S), "S": S, "focus_x": m["x"] + 0.02 * S})


def _bar_hang(ctx, t, seconds, name, base, face):
    """Pull-ups: hanging from the bar, his back straight; up past it, or stuck."""
    place, m, S, how = ctx["place"], ctx["mark"], ctx["place"].S, _how(ctx)
    per = {"fails": 2.6, "strains": 2.0, "strong": 1.25}[how]
    u = 0.5 - 0.5 * math.cos(2 * math.pi * (t % per) / per)
    top = {"fails": 0.28, "strains": 0.80, "strong": 1.05}[how]
    by = getattr(place, "bar_y", H * 0.14)
    shake = 0.0 if how == "strong" else 0.02 * math.sin(t * 40) * u
    sh_y = by + (1.78 - 1.15 * u * top) * S
    pel_y = sh_y + 1.65 * S
    swing = 0.05 * math.sin(t * 1.6)
    feet = [V(m["x"] + sd * 0.28 * S + swing * S - 0.25 * S, pel_y + (1.55 + 0.1 * sd) * S) for sd in SD]
    P = base(ctx, t, seconds, legs_mode="feet", feet=feet, x=m["x"] + shake * S, y=pel_y, sweat=0.0 if how == "strong" else 1.0, knee_pref=(0.4, 0.4),
             raise_=0.9 - 0.4 * u, head=(0.0, 0.0), build="fit" if how == "strong" else "normal", sleeves="up" if how == "strong" else "down",
             foot_rot=[0.5, 0.5])
    P.update(face(ctx, "effort"))
    P.update(arms=[V(m["x"] + sd * 0.95 * S, by + 0.10 * S) for sd in SD], hands=("curl", "curl"), elbows=[(-1.0, 0.35), (1.0, 0.35)], head_last=False)
    return _answer(P, None, sounds=[("exhale", per * (k + 0.45), m["x"]) for k in range(int(seconds / per) + 1)], contact=(m["x"], m["y"] + 4, 0.9 * S, 0.22),
                   subject={"head": R.skeleton(P)["head"], "pelvis": V(m["x"], pel_y), "S": S})


def _bar(cv, c, S, half, plates, ang=0.0):
    a, b = c + R.rot(V(-half * S, 0), ang), c + R.rot(V(half * S, 0), ang)
    cv.stroke([a, b], R.INK, 15, wobble=0.0)
    cv.stroke([a, b], R.METAL, 9, wobble=0.0)
    for sd, e in ((-1, a), (1, b)):
        for k in range(plates):
            p = e - R.rot(V(sd * (0.10 + 0.17 * k) * S, 0), ang)
            cv.part(R.tube([p + R.rot(V(0, -0.62 * S), ang), p + R.rot(V(0, 0.62 * S), ang)], [0.075 * S] * 2), R.PLATE, 4)


def _squats(ctx, t, seconds, name, base, face):
    m, S, how = ctx["mark"], ctx["place"].S, _how(ctx)
    per = {"fails": 2.4, "strains": 2.1, "strong": 1.5}[how]
    u = 0.5 - 0.5 * math.cos(2 * math.pi * (t % per) / per)
    shake = 0.0 if how == "strong" else 0.015 * math.sin(t * 43) * (0.4 + u)
    bend = 0.62 * u
    P = base(ctx, t, seconds, ground=True, legs_mode="stand", legs=((0.18 + bend, -0.06 - 0.85 * bend), (0.18 + bend, -0.06 - 0.85 * bend)), x=m["x"] + shake * S,
             raise_=0.35, sweat=0.0 if how == "strong" else 1.0, head=(0.0, 0.04 * u), build="fit" if how == "strong" else "normal",
             sleeves="up" if how == "strong" else "down")
    P.update(face(ctx, "effort" if u > 0.35 or how != "strong" else "determined"))
    sk = R.skeleton(P)
    c = sk["collar"] + V(0.0, -0.02) * S
    P.update(arms=[c + V(sd * 1.35, 0.02) * S for sd in SD], hands=("curl", "curl"), elbows=[(-0.4, 1.0), (0.4, 1.0)])
    n = {"fails": 0, "strains": 1, "strong": 3}[how]
    return _answer(P, None, [], [lambda cv: _bar(cv, c + V(0, 0.02) * S, S, 2.35, n, 0.06 * shake * 10)],
                   sounds=[("exhale", per * (k + 0.9), m["x"]) for k in range(int(seconds / per) + 1)] + [("clank", 0.1, m["x"])])


def _bench(ctx, t, seconds, name, base, face):
    """The bench press from the end of the bench: the bar over his chest, his face under it; the bench's pad behind him."""
    m, S, how = ctx["mark"], ctx["place"].S, _how(ctx)
    per = {"fails": 2.6, "strains": 2.1, "strong": 1.5}[how]
    u = 0.5 - 0.5 * math.cos(2 * math.pi * (t % per) / per)
    top = {"fails": 0.30, "strains": 0.85, "strong": 1.0}[how]
    tilt = {"fails": 0.12, "strains": 0.04, "strong": 0.0}[how] * math.sin(t * 2.1)
    shake = 0.0 if how == "strong" else 0.025 * math.sin(t * 44)
    g = m["y"]
    seat = g - 1.02 * S
    P = base(ctx, t, seconds, legs_mode="feet", x=m["x"], y=seat - 0.10 * S, feet=[V(m["x"] + sd * 1.15 * S, g - 0.36 * S) for sd in SD], knee_pref=(0.0, -1.0),
             slump=0.80, head=(0.0, 0.40), raise_=0.2, sweat=0.0 if how == "strong" else 1.0, build="fit" if how == "strong" else "normal",
             sleeves="up" if how == "strong" else "down")
    P.update(face(ctx, "effort"))
    sk = R.skeleton(P)
    c = V(m["x"] + shake * S, sk["head"][1] - (0.55 + 1.15 * u * top) * S)
    P.update(arms=[c + R.rot(V(sd * 1.15 * S, 0.06 * S), tilt) for sd in SD], hands=("curl", "curl"), elbows=[(-1.0, 0.3), (1.0, 0.3)])
    n = {"fails": 0, "strains": 1, "strong": 3}[how]

    def bench(cv):
        cv.part(F.rrect((m["x"], seat + 0.22 * S), 1.9 * S, 0.40 * S, 16), hexc("#22262E"), 6)
        for sd in SD:
            cv.part([(m["x"] + sd * 0.6 * S - 9, seat + 0.4 * S), (m["x"] + sd * 0.6 * S + 9, seat + 0.4 * S), (m["x"] + sd * 0.6 * S + 9, g), (m["x"] + sd * 0.6 * S - 9, g)],
                    hexc("#3A4048"), 4)
            cv.part([(m["x"] + sd * 1.75 * S - 10, sk["head"][1] - 0.5 * S), (m["x"] + sd * 1.75 * S + 10, sk["head"][1] - 0.5 * S), (m["x"] + sd * 1.75 * S + 10, g),
                     (m["x"] + sd * 1.75 * S - 10, g)], hexc("#3A4048"), 4)
    return _answer(P, None, [lambda cv: _bar(cv, c, S, 2.5, n, tilt)], [bench],
                   sounds=[("exhale", per * (k + 0.5), m["x"]) for k in range(int(seconds / per) + 1)] + [("clank", 0.1, m["x"])])


def _boxing(ctx, t, seconds, name, base, face):
    """The heavy bag, or the air: jab, cross, again and again, the one move drilled."""
    m, S, how = ctx["mark"], ctx["place"].S, _how(ctx)
    per = {"fails": 1.5, "strains": 1.15, "strong": 0.85}[how]
    u = t % per
    jab = kv(u, [(0.05, 0.0), (0.14, 1.0, "out"), (0.30, 0.0)])
    cross = kv(u, [(0.34, 0.0), (0.46, 1.0, "out"), (0.66, 0.0)])
    bob = 0.04 * math.sin(t * 2 * math.pi * 2.0)
    P = base(ctx, t, seconds, ground=True, legs_mode="stand", y=m["y"] + bob * S, legs=((0.22, -0.08), (0.22, -0.08)), turn=0.65 + 0.20 * cross, head_turn=0.75,
             lean=0.04 + 0.10 * cross, sweat=1.0 if t > 0.8 else 0.0, build="fit" if how == "strong" else "normal", sleeves="up" if how == "strong" else "down")
    P.update(face(ctx, "determined" if how == "strong" else "effort"))
    sh, col = R.skeleton(P)["sh"], R.skeleton(P)["collar"]
    guard0, guard1 = col + V(0.45, 0.12) * S, col + V(1.25, 0.10) * S
    hit = sh[1] + V(1.75, -0.35) * S
    P.update(arms=[guard0 + (hit + V(0.0, 0.10) * S - guard0) * cross * 0.95, guard1 + (hit - guard1) * jab], hands=("curl", "curl"),
             elbows=[(-0.3, 1.0), (0.3, 1.0)], reach=(0.35 * cross, 0.25 * jab))

    def gloves(cv):
        for i in (0, 1):
            h = R.skeleton(P)["sh"][i] + (P["arms"][i] - R.skeleton(P)["sh"][i])
            cv.part(R.ell(h[0] + 0.20 * S, h[1], 0.30 * S, 0.26 * S, 24), hexc("#C2412F"), 5)
    n = int(seconds / per) + 1
    after = [gloves] if name == "heavy_bag" else []
    if name == "heavy_bag" and how != "fails":
        for a, big in ((0.14, 0.35), (0.46, 0.55)):
            if 0 <= u - a <= 0.30:
                after.append(lambda cv, a=a, big=big: F.impact(cv, hit + V(0.35, 0.05) * S, big * S, u - a, seed=int(t / per) + 1, burst=big > 0.4))
    snd = []
    for k in range(n):
        snd += [("whoosh", per * k + 0.06, m["x"])] + ([("punch", per * k + 0.14, m["x"]), ("punch_big", per * k + 0.46, m["x"])] if name == "heavy_bag" and how != "fails"
                                                       else [("whoosh", per * k + 0.36, m["x"])])
    swing = 0.16 * max(0.0, math.exp(-(u - 0.46) * 3) if u > 0.46 else math.exp(-(u + per - 0.46) * 3)) * (0.3 if how == "fails" else 1)
    return _answer(P, None, after, state={"bag": -swing + 0.05 * math.sin(t * 1.4)}, sounds=snd)


def _skips(ctx, t, seconds, name, base, face):
    m, S = ctx["mark"], ctx["place"].S
    a = t * 2 * math.pi * 1.9
    hop = max(0.0, math.sin(a)) * 0.20
    P = base(ctx, t, seconds, ground=True, legs_mode="stand", y=m["y"] - hop * S, sweat=1.0 if t > 1 else 0.0, legs=((0.10, -0.05), (0.10, -0.05)))
    P.update(face(ctx, "determined"))
    sh = R.skeleton(P)["sh"]
    hs = [sh[i] + V(SD[i] * (0.75 + 0.05 * math.cos(a)), 1.35 + 0.05 * math.sin(a)) * S for i in (0, 1)]
    P.update(arms=hs, hands=("curl", "curl"), elbows=[(-0.8, 0.9), (0.8, 0.9)])
    cy = math.sin(a - 0.4)

    def rope(cv):
        mid = V(m["x"], m["y"] - 3.2 * S + cy * 3.35 * S)
        pts = R.catmull([hs[0], (hs[0] + mid) / 2 + V(-0.7 * S, 0.35 * cy * S), mid, (hs[1] + mid) / 2 + V(0.7 * S, 0.35 * cy * S), hs[1]], n=8)
        cv.stroke(pts, hexc("#E9E4D6"), 5, alpha=0.85, wobble=0.0)
    front_, back_ = ([rope], []) if math.cos(a - 0.4) > 0 else ([], [rope])
    return _answer(P, None, front_, back_, sounds=[("tick", (k + 0.25) / 1.9, m["x"]) for k in range(int(seconds * 1.9))], contact=(m["x"], m["y"] + 4, (1.3 - hop) * S, 0.34))


def _floor_sit(ctx, t, seconds, name, base, face):
    """Cross-legged on the floor, eyes shut, breathing."""
    m, S, g = ctx["mark"], ctx["place"].S, ctx["mark"]["y"]
    b = math.sin(t * 2 * math.pi * 0.22)
    P = base(ctx, t, seconds, legs_mode="feet", x=m["x"], y=g - 0.50 * S, feet=[V(m["x"] + 0.62 * S, g - 0.26 * S), V(m["x"] - 0.62 * S, g - 0.22 * S)],
             knee_pref=(0.0, -0.2), legs_front=True, breathe=1.6 * b, raise_=0.06 * b, foot_rot=[0.6, -0.6], blink=0.0)
    P.update(face(ctx, "normal"))
    if not _own(ctx):
        P["eyes"] = dict(open=0.07)
    kn = [V(m["x"] + sd * 1.25 * S, g - 0.52 * S) for sd in SD]

    def legs(cv):   # (his crossed legs, over the ones the rig would reach)
        for sd in SD:
            hip, knee, foot = V(m["x"] + sd * 0.45 * S, g - 0.52 * S), kn[0 if sd < 0 else 1], V(m["x"] - sd * 0.35 * S, g - 0.20 * S)
            for shp in (R.tube([hip, knee], [0.31 * S, 0.29 * S]), R.tube([knee, foot], [0.29 * S, 0.24 * S])):
                cv.part(shp, R.PANTS, 7)
            R.shoe(cv, foot + V(-sd * 0.12 * S, -0.10 * S), 0.9 * S, -sd, 7)
    P.update(arms=[kn[i] + V(-SD[i] * 0.05, -0.30) * S for i in (0, 1)], hands=("mitten", "mitten"), elbows=[(-0.9, 0.7), (0.9, 0.7)], arm_front=(True, True))
    return _answer(P, legs, sounds=[("exhale", 1.2 + 4.5 * k, m["x"]) for k in range(int(seconds / 4.5) + 1)], contact=(m["x"], g + 4, 1.9 * S, 0.36))


def _reads(ctx, t, seconds, name, base, face):
    P, front, rest = stance(ctx, t, seconds, base, head=(0.02 * math.sin(t * 0.9), 0.14), tilt=0.02 * math.sin(t * 0.6))
    P.update(face(ctx, "normal"))
    if not _own(ctx):
        P["eyes"] = dict(open=0.40, look=(0.5 * math.sin(t * 1.6), 0.6))
    S, col = P["S"], R.skeleton(P)["collar"]
    if name == "journals":
        return _signs(ctx, t, seconds, name, base, face)
    c = col + V(0.0, 1.00) * S
    P.update(arms=[c + V(-0.52, 0.12) * S, c + V(0.52, 0.12) * S], hands=("curl", "curl"), elbows=[(-0.9, 0.8), (0.9, 0.8)], arm_front=(True, True))

    def prop(cv):
        for sd in SD:
            cv.part([c + V(x, y) * S for x, y in ((0, -0.42), (sd * 0.62, -0.48), (sd * 0.62, 0.36), (0, 0.42))], hexc("#2F62A8"), 5)
        cv.stroke([c + V(0, -0.42) * S, c + V(0, 0.42) * S], hexc("#1F4377"), 6, wobble=0.0)
    return _answer(P, front, [prop], sounds=[("page", 1.4 + 2.6 * k, P["x"]) for k in range(int(seconds / 2.6) + 1)])


def _meal_prep(ctx, t, seconds, name, base, face):
    chop = abs(math.sin(t * 2 * math.pi * 2.6))
    P, front, rest = stance(ctx, t, seconds, base, head=(0.0, 0.14))
    P.update(face(ctx, "determined"))
    S = P["S"]
    top = getattr(ctx["place"], "TOP", P["y"] - 2 * S)
    c = V(P["x"] + 0.10 * S, top + 0.10 * S)
    h1 = c + V(0.30, -0.20 - 0.22 * chop) * S
    P.update(arms=[c + V(-0.42, -0.10) * S, h1], hands=("fingers", "curl"), elbows=[(-0.9, 0.7), (0.9, 0.7)], arm_front=(True, True))

    def prop(cv):
        cv.part([c + V(x, y) * S for x, y in ((-0.62, 0.0), (0.62, 0.0), (0.70, 0.18), (-0.70, 0.18))], hexc("#B98C58"), 4)
        for k in range(6):
            cv.fill(R.ell(c[0] + (-0.5 + 0.11 * k) * S, c[1] - 0.04 * S, 0.07 * S, 0.06 * S, 14), hexc(("#5E9440", "#C2412F", "#E3A52E")[k % 3]))
        cv.part([h1 + V(x, y) * S for x, y in ((-0.06, -0.06), (0.42, -0.08), (0.40, 0.10), (-0.06, 0.06))], hexc("#C9CCD2"), 3)
        for k in range(3):
            OB.meal(cv, c + V(1.35 + 0.05 * k, -0.02 - 0.26 * k) * S, 0.9 * S)
    return _answer(P, front, [prop], sounds=[("tick", 0.1 + 0.192 * k, P["x"]) for k in range(int(seconds / 0.192))])


# --- the new life -------------------------------------------------------------------------------------------------------------------------
def _tall(ctx, t, seconds, name, base, face):
    f = ctx.get("f", 1)
    turn = dict(turn=0.30 * f, head_turn=0.42 * f) if ctx.get("other_head") is not None else {}
    P, front, rest = stance(ctx, t, seconds, base, raise_=0.04, head=(0.0, -0.02), **{"build": "fit", **turn})
    P.update(face(ctx, "normal"))
    P.update(arms=rest, hands=("mitten", "mitten"))
    return _answer(P, front)


def _drives(ctx, t, seconds, name, base, face):
    place, m = ctx["place"], ctx["mark"]
    driver = m["x"] > W * 0.5
    sway = 0.02 * math.sin(t * 1.3)
    P = base(ctx, t, seconds, ground=False, lean=sway, head=(0.02 * math.sin(t * 0.9), 0.02))
    P.update(face(ctx, "normal"))
    c = V(m["x"], place.TOP + 30)
    P.update(arms=[c + V(-120, -20 + 30 * sway * 10), c + V(118, -34)] if driver else [V(R.skeleton(P)["sh"][i][0], place.TOP + 20) for i in (0, 1)],
             hands=("curl", "curl"), elbows=[(-0.8, 0.8), (0.8, 0.8)], arm_front=(True, True))
    return _answer(P, place.seg(m), sounds=[("engine", 0.0, P["x"], seconds)] if driver else [])


PERSON = ("refuses", "offers", "hands_over", "claps", "cheers", "gasps", "whispers", "blocks", "comforts", "toasts", "calls", "cries_table")
NAMED = {**{n: _person for n in PERSON}, "hugs": _hug, "handshake": _handshake, "helps_up": _helps_up, "stairs_run": _stairs,
         "stairs_stuck": _stairs, "carries": _carries, "drops": _carries, "serves": _serves, "mops": _mops, "on_headset": _headset, "packs": _packs,
         "repairs": _repairs, "polishes": _polishes, "cooks": _cooks, "films_self": _talks_camera, "presents": _presents, "signs": _signs,
         "throws_down": _throws_down, "push_ups": _push_ups, "pull_ups": _bar_hang, "bench_press": _bench, "squats": _squats, "heavy_bag": _boxing,
         "shadow_boxes": _boxing, "skips": _skips, "meditates": _floor_sit, "reads": _reads, "journals": _reads, "meal_prep": _meal_prep, "stands_tall": _tall,
         "drives": _drives, "glued": _laptop, "slams_laptop": _laptop, "cold_shower": _shower, "sits": _sits, "sits_proud": _sits}
MOVES = tuple(ACTS) + tuple(NAMED)


def perform(name, t, seconds, ctx, base, face):
    if name in ACTS:
        return ACTS[name](ctx, t, seconds, base, face)
    if name in NAMED:
        return NAMED[name](ctx, t, seconds, name, base, face)
    return _at_home_spot(ctx, t, seconds, name, base, face)
