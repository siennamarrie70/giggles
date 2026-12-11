"""
The shadow: his bad habit, at his shoulder (your decisions of 2026-12-01 and 12-02): the urge clip's floating head (a
black head in the dark, its red eyes and their glow, its red edge), only ever right behind him, so it reads as his own
dark side; the urge clip's red thread from his phone round his wrist; the fight clip's end, falling apart into embers from
the bottom up, its eyes going last.

The story it tells since 2026-12-02 (your script writer's prompt, your answer "your head, with power"): its power goes
from 10 to 0 (onehabit_words.POWER). 10: bigger than his head, crisp, its eyes blazing; 7-4: cracks spreading, pieces of it
gone, flickering like a bad signal; 1-3: fist-sized and fragmented, trailing behind him; it swells back to 10 when he gives
in (the Fall), a piece of it breaks off every time he refuses it. The Look (Look): he turns and looks it dead in the eye for
the first time, in the dark room, and its eyes falter. The Last Whisper: one of six endings (onehabit_words.ENDINGS). Never
a grin, smoke round his neck or anything in front of him: those stay in the script.

(The stories written on 2026-12-01: it tempts him until he denies it (Standoff, no fighting), comes back once more, he
refuses it and it burns away, then it falls behind as he runs on. Their films still draw as they were.)

A shot's plan has it as a person: {"who": "shadow", "action": one of FORMS, "start", "power": [from, to] (none: the look of
before the scale), "turn_at" (s its power changes), "ending", "end_at"}. tools/onehabit_film.py draws it behind him (posed()
and draw()) and gives its words a black bubble with a red edge (a whisper).
"""

import math

import cv2
import numpy as np

import onehabit_fx as F
import onehabit_words as OW
from onehabit_fx import blinks, contact_shadow, impact, kv, pulse, strings_after
from onehabit_rig import COOL, WARM, V, clamp, draw_character, ell, eye_shape, hexc, rot, skeleton

W, H, SS = F.W, F.H, F.SS

FORMS = {
    "watch": "its head at his shoulder, still, its red eyes on him",
    "whisper": "its head at his shoulder, leaning in, whispering to him",
    "pull": "at his shoulder, its red thread from the habit's thing round his wrist, pulling his hand to it",
    "grin": "at his shoulder, its eyes narrowed: pleased, he gave in",
    "resisted": "at his shoulder until he refuses it: then it burns away into embers",
    "denied": "at his shoulder at his transformation: it whispers and looms; he shuts his eyes, says no, straightens and "
              "steps forward, and it burns away behind him (no fighting)",
    "left_behind": "floating back from his shoulder as he runs on, burning away",
    # (your script writer's prompt of 2026-12-02: its power)
    "feeds": "at his shoulder as he gives in: pleased, swelling when its power rises",
    "refused": "at his shoulder until he refuses it: it recoils, a piece of it breaks off, it's smaller",
    "ignored": "small, trailing a little behind his shoulder; he doesn't look",
    "last": "at his shoulder for its last offer, until he refuses it and it's destroyed (its ending)",
    "appears": "in his reflection: its eyes open in the dark behind his shoulder and it settles there",
    "look": "The Look: he turns his head and looks it dead in the eye; its eyes falter",
}
GLOW_RED, EMBER = hexc("#B0140C"), hexc("#FF6A2A")
THREAD_DARK, THREAD = hexc("#8E1A22"), hexc("#FF3B30")
BURN = 1.5          # s: how long it takes to fall apart (the fight clip's 5.3-6.8 s)
EYES_LAST = 0.30    # s: its eyes' glow after the rest of it has gone (the clip's 6.8-7.1 s)
R_HEAD = 0.70       # its head's radius, in his head sizes (the urge clip's)


TURN = {"feeds": 1.3, "refused": 0.45, "last": 0.4}   # s its power takes to change: swelling slowly, broken at once
#                    (the pieces of it: where they're missing from as its power falls, the angle round its head, how wide and
#                    how deep, in its radius; its eyes are never touched)
BITES = ((0.95, 0.34, 0.22), (-0.80, 0.30, 0.24), (1.75, 0.30, 0.18), (-1.70, 0.26, 0.20), (0.15, 0.26, 0.20),
         (-2.60, 0.32, 0.24))   # (first a chunk of its jaw)
BITES_AT = {10: 0, 9: 0, 8: 0, 7: 1, 6: 2, 5: 3, 4: 4, 3: 2, 2: 2, 1: 2, 0: 2}


# --- its pieces ------------------------------------------------------------------------------------------------------------
def shoulder_at(head, S, lean_in=0.0, side=1, r=R_HEAD):
    """Where its head is: up at his shoulder (side +1: to screen right), leaning closer as it wins (the test clip_urge).
    r: how big it is, in his head's sizes (its power): bigger, it looms further out; small, it still clears his head."""
    u = V(0.880, -0.476)
    far = 1.387 + (0.80 * (r - R_HEAD) if r > R_HEAD else -0.10 * (R_HEAD - r))
    return head + V(side * (u[0] * far - 0.15 * lean_in) * S, u[1] * far * S)


head = F.shadow_head   # (the urge clip's: a black head in the dark, its red eyes, its red edge)
_JAG = np.random.default_rng(5).uniform(-1.0, 1.0, 180)
EYE_HOT, EYE_DIM = hexc("#FF4A3D"), hexc("#7A1A1C")


def power_at(person, t):
    """Its power at t ([from, to], changing from turn_at on), or None (a film from before the scale)."""
    p = person.get("power")
    if p is None:
        return None
    p0, p1 = (float(p), float(p)) if np.isscalar(p) else (float(p[0]), float(p[1]))
    at = person.get("turn_at")
    if at is None or p0 == p1 or person.get("action") == "last":   # (its last offer: its ending destroys it)
        return p0
    return float(kv(t, [(float(at), p0), (float(at) + TURN.get(person.get("action"), 0.6), p1, "out")]))


def bites_at(power):
    return BITES_AT[int(max(0, min(10, round(power))))]


def _radius(th, bites, only=None):
    """Its outline's radius (in its own) at the angles th, the first `bites` pieces gone (only: just that one)."""
    rad = np.ones_like(th)
    jag = np.interp((th % (2 * math.pi)) / (2 * math.pi) * (len(_JAG) - 1), np.arange(len(_JAG)), _JAG)
    for k in ([only] if only is not None else range(bites)):
        a, w, d = BITES[k]
        off = np.abs((th - a + math.pi) % (2 * math.pi) - math.pi)
        u = np.clip(1 - off / w, 0, 1)
        rad -= d * np.minimum(1.0, 1.9 * u) * (1.0 + 0.35 * jag) * (u > 0)
    return np.clip(rad, 0.30, 1.0)


def _crack(k, r, reach):
    """A crack's path in its head (its own units, from near its edge inward), the k-th one."""
    rng = np.random.default_rng(40 + k)
    a = -2.4 + 1.07 * k + rng.uniform(-0.2, 0.2)
    p = V(math.cos(a), math.sin(a)) * 0.95
    pts, d = [p], -p / np.linalg.norm(p)
    for _ in range(int(2 + 3 * reach)):
        d = rot(d, rng.uniform(-0.75, 0.75))
        p = p + d * rng.uniform(0.14, 0.24)
        if np.linalg.norm(p - V(0.33, 0.20)) < 0.24 or np.linalg.norm(p - V(-0.33, 0.20)) < 0.24:
            break   # (never over its eyes)
        pts.append(p)
    return np.array(pts) * r


def _unsteady(t, flicker):
    """How it flickers at t (a bad signal): (its opacity, how far its slices slip, in its radius), steady at flicker 0."""
    if flicker <= 0.01:
        return 1.0, 0.0
    rng = np.random.default_rng(int(t * 15) * 7919 + 13)
    a, b = rng.random(), rng.random()
    return (1.0 - 0.45 * rng.random() if a < 0.75 * flicker else 1.0), (0.30 * rng.uniform(0.4, 1.0) if b < 0.8 * flicker
                                                                        else 0.0)


def head_power(cv, c, r, alpha, eyes_open, power, t, faltering=0.0, eyes_alpha=None):
    """Its head at this power: the urge clip's, as big as r, its eyes as bright, cracked, pieces of it gone, flickering.
    faltering: its eyes going out for a moment (The Look). eyes_alpha: its eyes seen on their own (opening in the dark)."""
    _size, hot, cracks, flicker = OW.power_look(power)
    hot *= 1.0 - 0.55 * faltering
    op, slip = _unsteady(t, flicker)
    alpha = alpha * op
    eyes_alpha = alpha if eyes_alpha is None else eyes_alpha * op
    if max(alpha, eyes_alpha) <= 0.01 or r <= 1.0:
        return
    before = cv.img.copy() if slip > 0.01 else None
    bites = bites_at(power)
    k = float(np.clip(r / 70.0, 0.45, 1.3))   # (its lines, as big as it is)
    small = clamp((70.0 - r) / 45.0)          # (small: its eyes take more of it, so they're still seen)
    th = np.linspace(0, 2 * math.pi, 144, endpoint=False)
    rad = _radius(th, bites)
    pts = np.stack([c[0] + r * rad * np.cos(th), c[1] + r * rad * np.sin(th)], 1)
    blaze = 1.0 + 0.35 * max(0.0, power - 8.0) / 2.0   # (at 9-10 its glow fills the dark round it)
    cv.glow(c[0], c[1], 1.5 * r * blaze, hexc("#4A0C14"), 0.45 * alpha * (0.35 + 0.65 * hot) * blaze, ry=1.2 * r * blaze)
    cv.fill(pts, hexc("#050608"), alpha)
    edge = (th < math.pi * 0.15) | (th > math.pi * 1.55)   # (its red edge, where it's still whole)
    run = [p * 0.94 + c * 0.06 for p, e in zip(np.roll(pts, 36, axis=0), np.roll(edge, 36)) if e]
    if len(run) > 2:
        cv.stroke(run, hexc("#8E1A22"), 4.0 * max(k, 0.7), alpha=alpha * (0.45 + 0.55 * hot), taper=0.35, wobble=0.0)
    for j in range(bites):   # (where a piece is gone, its edge still glows)
        a, w, _d = BITES[j]
        arc = np.linspace(a - w * 0.92, a + w * 0.92, 14)
        rr = _radius(arc, bites)
        cv.stroke(np.stack([c[0] + r * rr * np.cos(arc), c[1] + r * rr * np.sin(arc)], 1), EMBER, (2.4 + 1.2 * hot) * k,
                  alpha=0.75 * alpha, taper=0.3, wobble=0.15, seed=j)
    n = int(round(7 * cracks * (1 - 0.55 * small)))
    for j in range(n):
        path = _crack(j, r, cracks) + c
        if len(path) > 1:
            cv.stroke(path, hexc("#B0341C"), 4.2 * k, alpha=0.45 * alpha, taper=0.35, wobble=0.2, seed=j)
            cv.stroke(path, EMBER, 1.9 * k, alpha=0.95 * alpha, taper=0.35, wobble=0.2, seed=j)
    col = tuple(int(a + (b - a) * hot) for a, b in zip(EYE_DIM, EYE_HOT))
    out = 0.0 if faltering > 0.97 else 1.0
    if small > 0.01:
        col = tuple(int(a + (b - a) * 0.75 * small) for a, b in zip(col, EYE_HOT))
    for sd in (-1, 1):
        ex, ey = c[0] + sd * (0.33 + 0.05 * small) * r, c[1] + 0.20 * r
        cv.glow(ex, ey, 0.35 * r * (0.8 + 0.6 * hot + 0.5 * small), hexc("#B0140C"),
                0.6 * eyes_alpha * max(hot, 0.7 * small) * out, ry=0.2 * r * (0.8 + 0.6 * hot + 0.5 * small))
        cv.fill(eye_shape(ex, ey, (0.17 + 0.09 * small) * r, (0.10 + 0.07 * small) * r,
                          max(0.08, eyes_open * (1 - 0.6 * faltering)), 0.6 - 0.9 * small, -sd), col, eyes_alpha)   # (pleading)
    if before is not None:   # (its picture slips sideways in slices)
        _slipped(cv, before, c, r, slip, t)


def _slipped(cv, before, c, r, slip, t):
    """What was drawn round it since `before`, its horizontal slices slipped sideways (a bad signal)."""
    x0, y0 = max(0, int((c[0] - 1.5 * r) * SS)), max(0, int((c[1] - 1.1 * r) * SS))
    x1, y1 = min(W * SS, int((c[0] + 1.5 * r) * SS)), min(H * SS, int((c[1] + 1.1 * r) * SS))
    if x1 - x0 < 8 or y1 - y0 < 8:
        return
    rng = np.random.default_rng(int(t * 15) * 104729 + 3)
    sub, was = cv.img[y0:y1, x0:x1].copy(), before[y0:y1, x0:x1]
    its = np.abs(sub.astype(np.int16) - was.astype(np.int16)).max(axis=2) > 4
    y = 0
    while y < sub.shape[0]:
        h = int(rng.uniform(0.10, 0.30) * r * SS)
        dx = int(rng.uniform(-1, 1) * slip * r * SS) if rng.random() < 0.6 else 0
        if dx:
            band = slice(y, min(y + h, sub.shape[0]))
            m = np.roll(its[band], dx, axis=1)
            px = np.roll(sub[band], dx, axis=1)
            row = was[band].copy()
            row[m] = px[m]
            cv.img[y0:y1, x0:x1][band] = row
        y += max(4, h)


def unit_v(v):
    return v / (np.linalg.norm(v) + 1e-9)


def piece(cv, c, r, k, since, side=1):
    """A piece of it broken off (he refused it), drifting away and crumbling into ash."""
    if not 0 <= since < 1.5 or not 0 <= k < len(BITES):
        return
    a, w, d = BITES[k]
    u = since / 1.5
    w, d = w * 1.35, d * 1.6   # (what it loses looks bigger than the gap it leaves)
    arc = np.linspace(a - w * 0.9, a + w * 0.9, 16)
    inner = 1 - d * np.minimum(1.0, 1.9 * (1 - np.abs(arc - a) / w)) * (1 + 0.3 * np.sin(arc * 23))
    ring = np.concatenate([np.stack([np.cos(arc), np.sin(arc)], 1), (np.stack([np.cos(arc), np.sin(arc)], 1)
                                                                      * inner[:, None])[::-1]])
    mid = V(math.cos(a), math.sin(a)) * (1 - d * 0.4)
    away = unit_v(V(math.cos(a) + 0.4 * side, math.sin(a)))
    move = away * 1.1 * F.ease(u, "out") + V(0.35 * side * u, 0.55 * u * u)
    shape = np.array([rot(p - mid, 1.6 * u) * (1 - 0.55 * u) for p in ring]) + mid + move
    pts = shape * r + c
    cv.fill(pts, hexc("#0A0B0E"), 0.95 * (1 - u) ** 0.7)
    cv.stroke(pts, EMBER, 2.2, closed=True, alpha=0.9 * (1 - u), wobble=0.0)
    rng = np.random.default_rng(60 + k)
    at = (mid + move) * r + c
    for _ in range(34):   # (crumbling: ash and a few sparks)
        born, ang, sp, sz = rng.uniform(0, 0.9), rng.uniform(0, 6.283), rng.uniform(30, 150), rng.uniform(1.5, 4.6)
        age = since - born * 0.8
        if 0 < age < 0.8:
            q = at + V(math.cos(ang), math.sin(ang)) * sp * age + V(0, -40 * age)
            rr = sz * (1 - age / 0.8)
            cv.fill(ell(q[0], q[1], rr, rr, 8), EMBER if sz > 3.0 else hexc("#4A4A50"), 0.9 * (1 - age / 0.8))


# --- its endings (the Last Whisper) ---------------------------------------------------------------------------------------------
END_LASTS = {"ash": 2.1, "glass": 1.5, "speck": 1.5, "sunlight": 2.1, "walked_through": 1.5, "mirror": 1.6}


def _ending(cv, g, t, S):
    """It being destroyed (g["ending"], g["since"] s in): what's left of it drawn, the way it goes as big as his head
    whatever its own size. Returns (its head for a bubble or None, a function to draw over him, or None)."""
    c, r, since, kind, power = g["c"], g["r"], g["since"], g["ending"], g["power"]
    if since > END_LASTS.get(kind, 1.8):
        return None, None
    rng = np.random.default_rng(77)
    R = max(r, 0.62 * S)   # (how far its going reaches)
    if kind == "speck":   # shrinks to a speck and blinks out
        k = kv(since, [(0.0, 1.0), (0.15, 1.12), (0.85, 0.10, "in")])
        if since < 0.85:
            head_power(cv, c, r * k, g["alpha"], g["eyes"], power, t)
        elif since < 1.30 and (since - 0.85) % 0.22 < 0.12:
            cv.glow(c[0], c[1], 0.8 * R, GLOW_RED, 0.9, ry=0.8 * R)
            cv.fill(ell(c[0], c[1], 0.07 * R, 0.07 * R, 14), EYE_HOT)
        for j in range(10):   # (the dark round it drawn in with it)
            a, u = j / 10 * 6.283 + 0.4, clamp(since / 0.85)
            if u < 1:
                p, q = (c + V(math.cos(a), math.sin(a)) * R * x for x in (1.7 * (1 - u) + 0.25, 1.25 * (1 - u) + 0.2))
                cv.stroke([p, q], hexc("#8E1A22"), 3.0, alpha=0.75 * u, taper=0.4, wobble=0.0)
        return ((c, r * k) if since < 0.5 else None), None
    if kind == "glass":   # shatters like glass
        if since < 0.34:
            head_power(cv, c, r, g["alpha"], g["eyes"], power, t)
            for k in range(11):   # (cracks of light run out of it first)
                a = k / 11 * 2 * math.pi + 0.3
                q = c + V(math.cos(a), math.sin(a)) * R * 1.25 * clamp(since / 0.26)
                cv.stroke([c + V(0.05, -0.08) * r, (c + q) / 2 + V(math.sin(k * 3.1), math.cos(k * 2.3)) * 0.10 * R, q],
                          hexc("#FFE6DA"), 2.8, alpha=0.95, wobble=0.1, seed=k)
            return (c, r), None
        u = since - 0.34
        for k in range(26):
            a0 = k / 26 * 2 * math.pi + rng.uniform(-0.12, 0.12)
            a1 = a0 + 2 * math.pi / 26 * rng.uniform(1.0, 2.1)
            ri = rng.uniform(0.0, 0.55)
            tri = np.array([V(math.cos(a0), math.sin(a0)), V(math.cos(a1), math.sin(a1)),
                            V(math.cos((a0 + a1) / 2), math.sin((a0 + a1) / 2)) * ri])
            mid = tri.mean(axis=0)
            v = mid / (np.linalg.norm(mid) + 1e-9) * rng.uniform(2.0, 5.0) + V(0, -1.4)
            spin = rng.uniform(-6, 6)
            at = mid + v * u + V(0, 4.2) * u * u
            fade = clamp(1 - u / 1.10)
            pts = (np.array([rot(p - mid, spin * u) * (1 - 0.25 * u) for p in tri]) + at) * R * 0.8 + c
            cv.fill(pts, hexc("#2A2F38") if k % 3 else hexc("#3A1216"), 0.95 * fade)
            cv.stroke(pts, hexc("#DDE3EA") if k % 3 else EYE_HOT, 2.4, closed=True, alpha=0.9 * fade, wobble=0.0)
        if u < 0.30:
            cv.glow(c[0], c[1], 2.8 * R, hexc("#FFB89A"), 0.55 * (1 - u / 0.30))
        return None, None
    if kind == "walked_through":   # he walks through it: it scatters like smoke
        u = since / END_LASTS[kind]
        if since < 0.35:
            head_power(cv, c, r, g["alpha"] * (1 - since / 0.35), g["eyes"], power, t)
        for k in range(30):
            a, sp, sz = rng.uniform(0, 6.283), rng.uniform(0.3, 1.8), rng.uniform(0.14, 0.40)
            p = c + V(math.cos(a) * rng.uniform(0.1, 0.7), math.sin(a) * rng.uniform(0.1, 0.7)) * R
            p = p + V(math.cos(a) * sp + 0.6 * g.get("side", 1), math.sin(a) * sp * 0.6 - 0.8) * R * F.ease(u, "out")
            cv.fill(ell(p[0], p[1], sz * R * (0.5 + 0.9 * u), sz * R * (0.42 + 0.8 * u), 24), hexc("#3A404A"),
                    0.62 * (1 - u) ** 1.4)
            if k % 6 == 0:
                cv.fill(ell(p[0], p[1], 2.6, 2.6, 8), EMBER, 0.9 * (1 - u))
        return ((c, r) if since < 0.2 else None), None
    if kind == "mirror":   # sucked back into the mirror (tools/onehabit_places.py Bathroom cracks it)
        k = kv(since, [(0.0, 1.0), (0.85, 0.06, "in")])
        if since < 0.85:
            head_power(cv, c + (g.get("sink", c) - c) * F.ease(since / 0.85, "in"), r * k, g["alpha"], g["eyes"], power, t)
        return ((c, r * k) if since < 0.4 else None), None
    # ash and sunlight: it falls apart (the fight clip's end), from the bottom up, or from the lit side
    before = cv.img.copy()
    head_power(cv, c, r, g["alpha"], g["eyes"], power, t)
    dis = clamp(since / BURN)
    box = (c[0] - 1.6 * r, c[1] - 1.6 * r, c[0] + 1.6 * r, c[1] + 1.6 * r)
    if kind == "sunlight":
        side = -g.get("side", 1)   # (the light comes over him from his other side)
        beam = kv(since, [(0.0, 0.0), (0.40, 1.0), (1.5, 1.0), (2.1, 0.0)])
        x0, y0 = c[0] + side * 5.0 * S, c[1] - 4.6 * S
        cv.light([(x0 - 0.5 * S, y0), (x0 + 0.5 * S, y0), (c[0] + 1.0 * R, c[1] + 1.1 * R), (c[0] - 1.0 * R, c[1] + 1.3 * R)],
                 hexc("#FFC870"), 0.42 * beam, 26)
        cv.glow(c[0], c[1], 2.2 * R, hexc("#FFD9A0"), 0.45 * beam)
        burn(cv, before, box, dis, across=side)
        for k in range(26):   # (burning off it in the light)
            a, sp, sz, born = rng.uniform(-2.8, -0.3), rng.uniform(0.6, 2.2), rng.uniform(1.6, 4.4), rng.uniform(0.0, 1.0)
            age = since - 0.15 - born * 1.1
            if 0 < age < 0.8:
                p = c + V(math.cos(a), math.sin(a)) * R * (0.35 + sp * age)
                q = sz * (1 - age / 0.8) * S / 96
                cv.fill(ell(p[0], p[1], q, q, 8), hexc("#FFD9A0") if k % 2 else hexc("#FF9A40"), 0.95 * (1 - age / 0.8))
        for k in range(5):
            F.puff(cv, c + V((k - 2) * 0.30, -0.35) * R, since - 0.28 * k, 0.15 * R, 0.8, hexc("#E8C9A0"))
        return ((c, r) if dis < 0.7 else None), None
    burn(cv, before, box, dis)
    for k in range(120):   # (grey ash, blown aside, a few sparks in it)
        ux, uy, born, sp, sz = (rng.uniform(-0.8, 0.8), rng.uniform(-0.9, 0.9), rng.uniform(0, 0.9), rng.uniform(0.6, 2.4),
                                rng.uniform(2.0, 5.4))
        age = since - (0.10 + 0.75 * born) * BURN * (0.45 + 0.55 * (1 - uy) / 1.8)
        if 0 <= age < 1.15:
            p = c + V(ux * r, uy * r) + V((0.35 + sp) * age, -0.32 * sp * age + 0.12 * math.sin(age * 7 + ux * 9)) * R
            q = sz * (1 - age / 1.15) * S / 96
            cv.fill(ell(p[0], p[1], q, q * 0.75, 8), hexc("#FF7A30") if k % 6 == 0 else hexc("#7C7E86"),
                    0.9 * (1 - age / 1.15))

    def last(cv_):
        eyes_last(cv_, [c + V(sd * 0.33 * r, 0.20 * r) for sd in (-1, 1)], S * 0.5, since)
    return ((c, r) if dis < 0.7 else None), last


def thread(cv, src, wrist, t, a, S):
    """The test clip_urge's red thread from the habit's thing round his wrist, writhing."""
    if a <= 0.01:
        return
    d = wrist - src
    n = F.unit(V(-d[1], d[0]))
    for wd, col, al in ((9, THREAD_DARK, 0.5), (3.5, THREAD, 0.95)):
        pts = [src + d * u + n * 0.12 * S * math.sin(u * 9 - t * 7) * math.sin(u * math.pi) for u in np.linspace(0, 1, 14)]
        cv.stroke(pts, col, wd, alpha=al * a, wobble=0.0)
    cv.stroke(ell(wrist[0], wrist[1] + 0.05 * S, 0.22 * S, 0.10 * S, 24), THREAD, 3.5, closed=True, alpha=0.9 * a,
              wobble=0.0)


def snapped(cv, src, wrist, age, S):
    """The thread breaking (he pulls free): its two ends whip back and fade, a burst where it broke."""
    if not 0 <= age < 0.45:
        return
    a = 1 - age / 0.45
    mid = (src + wrist) / 2
    for end in (src, wrist):
        d = mid - end
        n = F.unit(V(-d[1], d[0]))
        tip = end + d * (1 - F.ease(age / 0.30, "out")) * 0.9
        pts = [end + (tip - end) * u + n * 0.20 * S * math.sin(u * 7 + age * 40) * u for u in np.linspace(0, 1, 10)]
        cv.stroke(pts, THREAD, 3.5, alpha=0.95 * a, wobble=0.0)
    impact(cv, mid, 0.30 * S, age, seed=4, burst=False)


_NZ: list = []


def _noise():
    if not _NZ:   # (the fight clip's: the ragged edge it falls apart along)
        rng = np.random.default_rng(7)
        nz = cv2.GaussianBlur(rng.random((H // 3, W // 3)).astype(np.float32), (0, 0), 1.6)
        nz = cv2.resize(nz, (W * SS, H * SS), interpolation=cv2.INTER_CUBIC)
        _NZ.append((nz - nz.min()) / (nz.max() - nz.min()))
    return _NZ[0]


def burn(cv, before, box, dis, across=0):
    """The test clip_fight's end: what was drawn on the canvas since `before` (the canvas without it) falls apart inside
    box (x0, y0 its top, x1, y1 its bottom), from the bottom up along a ragged edge glowing like embers. dis: 0-1. across:
    from a side instead (-1: from the left, 1: from the right)."""
    if dis <= 0:
        return
    nz = _noise()
    x0, y0, x1, y1 = (int(v * SS) for v in box)
    x0, y0, x1, y1 = max(0, x0), max(0, y0), min(W * SS, x1), min(H * SS, y1)
    if x1 <= x0 or y1 <= y0:
        return
    yy = np.linspace(0, 1, y1 - y0, dtype=np.float32)[:, None]
    if across:
        xx = np.linspace(0, 1, x1 - x0, dtype=np.float32)[None, :]
        yy = xx if across > 0 else 1 - xx
    val = 0.55 * nz[y0:y1, x0:x1] + 0.45 * (1 - yy)
    thr = dis * 1.05
    sub, subA = cv.img[y0:y1, x0:x1], before[y0:y1, x0:x1]
    its = np.abs(sub.astype(np.int16) - subA.astype(np.int16)).max(axis=2) > 6   # (where it is drawn)
    gone = its & (val < thr)
    edge = its & (~gone) & (val < thr + 0.025)
    sub[gone] = subA[gone]
    ember = np.array(EMBER, np.float32)
    sub[edge] = (sub[edge].astype(np.float32) * 0.3 + ember * 0.7).astype(np.uint8)


_EMBERS = [tuple(v) for v in np.random.default_rng(7).uniform(
    [-1.3, 0, -0.05, -60, 120, 2.5], [1.3, 1, 0.05, 60, 260, 5.5], (90, 6))]


def embers(cv, x, bottom, top, S, since, n=90):
    """The sparks rising off it as it falls apart (the fight clip's), `since` s after it started."""
    for ux, vy_, dl, vx, sp, r in _EMBERS[:n]:
        age = since - (vy_ * 0.85 + dl) * BURN
        if 0 <= age < 0.9:
            p = V(x + ux * S, bottom - vy_ * (bottom - top)) + V(vx * age + 10 * math.sin(age * 9 + ux * 5), -sp * age)
            rr = r * (1 - age / 0.9) * S / 96
            cv.fill(ell(p[0], p[1], rr, rr, 8), hexc("#FF7A30"), 0.9 * (1 - age / 0.9))


def eyes_last(cv, eye_pts, S, since):
    """Its eyes go last: their glow stays a moment after the rest of it has gone, drifting up, then out."""
    dis = clamp(since / BURN)
    al = clamp((BURN + EYES_LAST - since) / 0.5) * clamp((dis - 0.6) / 0.2)
    if al <= 0.01:
        return
    for e in eye_pts:
        cv.glow(e[0], e[1] - 0.2 * S * clamp(since - 1.2), 0.5 * S, GLOW_RED, 0.5 * al, ry=0.3 * S)


# --- its head, at his shoulder -------------------------------------------------------------------------------------------------
def posed(form, person, place, him_P, t, state, upright=False, his_head=None):
    """Its head at t as the shot shows it, nothing drawn: {"c" (its centre), "r" (its radius), "alpha", "eyes" (how
    open), "since" (s since it started burning, or None), "dis" (0-1: how far it has burned away)}; None when it isn't
    there yet. his_head: where his head is when his pose doesn't say (in bed, under his blanket). person: {"start" (s it
    fades in; below 0: there from the cut), "burn_at" (s he refuses it, when the shot says)}."""
    if form not in FORMS or form in ("denied", "look"):
        return None
    S = place.S
    start = float(person.get("start", 0.3))
    power = power_at(person, t)
    size = OW.power_look(power)[0] if power is not None else R_HEAD
    if form == "left_behind":   # (floating back from his shoulder as he runs on, burning away)
        ground = getattr(place, "GROUND", him_P["y"] + 2.16 * S)
        drift = (0.15 if upright else 0.35) * (state.get("scroll", 0.0) - state.get("scroll0", 0.0))   # (upright: the
        c = V(him_P["x"] - 1.30 * S - drift, ground - 4.75 * S)                      # frame is narrow: it stays in it)
        since = t - (start + 0.6)
        return {"c": c, "r": R_HEAD * S, "alpha": 0.85 * kv(t, [(0.0, 0.0), (0.3, 1.0)]), "eyes": 0.50, "since": since,
                "dis": clamp(since / BURN)}
    alpha = 0.85 * kv(t, [(start, 0.0), (start + (1.4 if form == "watch" else 0.7), 1.0)])   # (out of the dark)
    if alpha <= 0.01 and form != "appears" or t < start:
        return None
    pleased = state.get("grin", 1.0 if form == "grin" else 0.0) > 0.5 and form in ("grin", "watch")
    since = None
    if form == "resisted":   # (it burns once he's refused it: at the desk as he pulls free, else when the shot says)
        at = state["snap_t"] + 0.5 if state.get("snap_t") is not None else person.get("burn_at")
        since = t - float(at) if at is not None else None
    lean_in = state.get("lean_in", 0.0)
    if form == "whisper" and "lean_in" not in state:   # (leaning in as it whispers)
        lean_in = 0.6 * kv(t, [(max(0.0, start), 0.0), (max(0.0, start) + 0.8, 1.0)])
    hh = his_head if his_head is not None else skeleton(him_P)["head"]
    side = int(person.get("side") or 1)
    c = shoulder_at(hh, S, lean_in, side, size)
    if place.kind == "bed":   # (he lies with his head turned to his phone: it rises over his pillow, so it's seen)
        c = hh + V(1.03 - 0.10 * lean_in, -1.06) * S * (1.0 + 0.55 * max(0.0, size - R_HEAD))
        if upright and power is not None:   # (narrow: over him, so his phone stays in the picture)
            c = hh + V(0.50, -1.25 - 0.80 * max(0.0, size - R_HEAD)) * S
    c = c + V(0.0, 0.015 * S * math.sin(t * 1.7))   # (it hovers)
    out = {"c": c, "r": size * S, "alpha": alpha, "eyes": 0.16 if pleased else 0.50, "since": since, "side": side,
           "dis": clamp(since / BURN) if since is not None else 0.0}
    if power is None:
        return out
    out.update(power=power, alpha=min(1.0, alpha * 1.08))
    turn = person.get("turn_at")
    if form == "appears":   # (in the dark behind his reflection its eyes open, then it comes to his shoulder)
        u = kv(t, [(start + 0.5, 0.0), (start + 2.0, 1.0)])
        out["c"] = out["c"] + V(side * 0.55, -0.30) * S * (1 - u)
        out["r"] = size * S * (0.62 + 0.38 * u)
        out["alpha"] = kv(t, [(start + 0.6, 0.0), (start + 1.6, 0.97)])
        out["eyes_alpha"] = kv(t, [(start, 0.0), (start + 0.18, 1.0)])
        out["eyes"] = 0.50 * kv(t, [(start, 0.1), (start + 0.35, 0.5), (start + 0.75, 1.0, "out")])
    if form == "feeds":
        out["eyes"] = 0.22 if turn is None else 0.50 + 0.30 * pulse(t, float(turn), 0.4, 0.9) - 0.28 * clamp(t - float(turn) - 1.4)
    if form in ("refused", "last") and turn is not None and t >= float(turn):   # (it recoils)
        back = kv(t, [(float(turn), 0.0), (float(turn) + 0.14, 1.0, "out"), (float(turn) + 1.1, 0.35)])
        out["c"] = out["c"] + V(side * 0.34 * back, -0.10 * back) * S
        out["eyes"] = 0.50 + 0.45 * pulse(t, float(turn), 0.06, 0.6)
        if form == "refused":
            out["piece"] = {"k": bites_at(float(person["power"][0])) % len(BITES), "since": t - float(turn)}
    if form == "ignored":   # (trailing behind his shoulder, lower, as small as it is)
        out["c"] = out["c"] + V(side * 0.42, 0.34) * S
    if form == "last" and person.get("end_at") is not None and t >= float(person["end_at"]):
        out.update(since=t - float(person["end_at"]), ending=person.get("ending") if person.get("ending") in OW.ENDINGS
                   else "ash", sink=hh + V(0, 0.4) * S)
        out["dis"] = clamp(out["since"] / 0.6)
    return out


def draw(cv, g, t, S):
    """Its head as posed() put it, falling apart into embers once it burns. Returns ((its centre, radius) for its bubbles,
    or None once it's mostly gone; a function drawing its eyes' last glow, to call once he's drawn, or None)."""
    if g.get("power") is not None:   # (its power: 2026-12-02)
        if g.get("ending"):
            return _ending(cv, g, t, S)
        head_power(cv, g["c"], g["r"], g["alpha"], g["eyes"], g["power"], t, g.get("falter", 0.0), g.get("eyes_alpha"))
        if g.get("piece"):
            piece(cv, g["c"], g["r"], g["piece"]["k"], g["piece"]["since"], g.get("side", 1))
        return (g["c"], g["r"]), None
    c, r, since, dis = g["c"], g["r"], g["since"], g["dis"]
    if since is not None and since > BURN + EYES_LAST:
        return None, None
    before = cv.img.copy()
    head(cv, c, r, g["alpha"], g["eyes"])
    if since is None or since <= 0:
        return (c, r), None
    burn(cv, before, (c[0] - 1.6 * r, c[1] - 1.6 * r, c[0] + 1.6 * r, c[1] + 1.6 * r), dis)
    embers(cv, c[0], c[1] + r, c[1] - r, S * 0.55, since, n=45)

    def last(cv_):
        eyes_last(cv_, [c + V(sd * 0.33 * r, 0.20 * r) for sd in (-1, 1)], S * 0.5, since)
    return ((c, r) if dis < 0.7 else None), last


# --- his transformation: he denies it (your decisions of 2026-12-02: no fighting; it's only ever right behind him) --------
STANDOFF_SECONDS = 9.5
GONE = 5.6   # s: when it starts burning away


class Standoff:
    """In the fight clip's room, at its size (wide: his size 96; upright: 74). Its head comes to his shoulder and
    whispers ("Come on. Just once."); he shuts his eyes and shakes his head ("No."); it grows and looms over his
    shoulder, its glow flaring ("You always come back."), and his shoulders sink under it; he opens his eyes, straightens
    and steps forward ("Enough!"); left behind him, it shrinks, then burns away, its eyes going last; the red drains from
    the room and he breathes out.

    points: its clock (tools/onehabit_words.py standoff_times): it waits while each bubble is read; he goes on breathing."""

    def __init__(self, place, upright=False, points=None):
        self.S = 74.0 if upright else place.S
        self.ground = place.GROUND
        self.x0 = W * 0.5 - 0.45 * self.S
        self.upright = upright
        self.points = points or [(0.0, 0.0), (STANDOFF_SECONDS, STANDOFF_SECONDS)]

    def clock(self, t):
        return OW.clock_at(self.points, t)

    def scene_t(self, t):
        """The room's own time (its dust)."""
        return t

    def hush(self, t):
        """How far the picture has closed in on him (0-1)."""
        return 0.0

    def at(self, t, centre):
        """Where the camera looks."""
        return centre

    def hero(self, a, t=None):
        S = self.S
        t = a if t is None else t
        step = kv(a, [(4.50, 0.0), (4.95, 1.0, "out")])
        away = kv(a, [(1.55, 0.0), (1.95, 1.0, "out"), (4.45, 1.0), (4.80, 0.0, "out")])
        weighed = kv(a, [(2.90, 0.0), (3.70, 1.0), (4.45, 1.0), (4.85, 0.0, "out")])   # (it looming on him)
        calm = kv(a, [(7.40, 0.0), (8.40, 1.0)])
        shake = 0.06 * math.sin((a - 2.0) * 2 * math.pi * 2.6) * kv(a, [(1.95, 0.0), (2.05, 1.0), (2.55, 1.0),
                                                                          (2.75, 0.0)])   # ("No.")
        if a < 1.55:
            eyes_ = dict(open=0.56, slant=-0.12)          # (uneasy)
        elif a < 4.50:
            eyes_ = dict(open=0.08, slant=0.40)           # shut: he won't listen to it
        elif a < 7.60:
            eyes_ = dict(open=0.48, slant=0.34)           # set
        else:
            eyes_ = dict(open=0.56)                       # calm
        return dict(x=self.x0 + 0.90 * S * step, y=self.ground, S=S, seed=1, lw=7.0,
                    legs=((0.20 + 0.06 * step, -0.08 - 0.04 * step),) * 2, turn=0.30, head_turn=0.30 + 0.45 * away,
                    lean=0.10 * kv(a, [(4.50, 0.0), (4.90, 1.0), (5.80, 0.3), (7.50, 0.0)]) - 0.04 * weighed,
                    slump=0.30 * weighed,
                    head=(shake, 0.06 * weighed - 0.04 * kv(a, [(4.60, 0.0), (5.00, 1.0), (7.60, 1.0), (8.20, 0.0)])),
                    tilt=0.06 * away, raise_=0.30 * pulse(a, 4.55, 0.05, 0.5) + 0.20 * pulse(a, 4.95, 0.05, 0.6) -
                    0.12 * calm, breathe=math.sin(t * 2 * math.pi * (0.9 if a < 7.4 else 0.25)) * (1.0 - 0.4 * calm),
                    eyes=eyes_, expr="normal", blink=blinks(a, [0.9, 8.4]),
                    sweat=kv(a, [(3.00, 0.0), (3.60, 1.0), (5.50, 1.0), (6.50, 0.0)]), sweat_side=1,
                    rim=[(COOL, math.pi * 0.62, math.pi * 1.25), (WARM, -math.pi * 0.40, math.pi * 0.10)])

    def hero_pose(self, a, t=None):
        """His pose at a: his fists clenched at his sides while he holds out against it."""
        S = self.S
        P = self.hero(a, t)
        sh = skeleton(P)["sh"]
        fists = 1.60 <= a < 7.90
        tight = V(0.0, -0.10 * S) * kv(a, [(1.60, 0.0), (1.90, 1.0), (7.60, 1.0), (7.90, 0.0)])
        P.update(arms=[sh[0] + V(-0.26 * S, 1.70 * S) + tight, sh[1] + V(0.26 * S, 1.70 * S) + tight],
                 elbows=[(-0.5, 1.0), (0.5, 1.0)], hands=("curl" if fists else "mitten",) * 2,
                 strings=strings_after(a, lambda aa: ((self.hero(aa)["x"] - self.x0) / S, 0.0)))
        return P

    def shadow(self, a, t=None):
        """Its head at a (posed()'s answer): at his shoulder, behind him as he steps forward (where he stood until then)."""
        S = self.S
        t = a if t is None else t
        hh = skeleton(self.hero(min(a, 4.50)))["head"]
        lean_in = kv(a, [(0.45, 0.0), (1.05, 1.0, "out"), (2.60, 1.0), (2.95, 0.0)])
        loom = kv(a, [(2.90, 0.0), (3.70, 1.0, "out")])
        recoil = kv(a, [(5.00, 0.0), (5.45, 1.0, "out")])
        c = shoulder_at(hh, S, lean_in, side=-1) + V(-0.10, -0.45) * S * loom * (1 - recoil) + V(-0.25, -0.10) * S * recoil
        c = c + V(0.0, 0.02 * S * math.sin(t * 1.7))   # (it hovers)
        r = R_HEAD * S * ((1.0 + 0.50 * loom) * (1 - recoil) + 0.80 * recoil)
        eyes = 0.95 if recoil > 0.5 and a < 5.9 else 0.62 if loom > 0.3 and recoil < 0.5 else 0.50
        since = a - GONE
        return {"c": c, "r": r, "alpha": min(1.0, 0.85 * kv(a, [(0.0, 0.0), (0.7, 1.0)]) * (1.0 + 0.15 * loom)),
                "eyes": eyes, "since": since, "dis": clamp(since / BURN)}

    def heads(self, t):
        """Where their heads are at t, nothing drawn: {"him": (centre, size, pose), "shadow": (centre, radius, None)}."""
        a = self.clock(t)
        P, g = self.hero_pose(a, t), self.shadow(a, t)
        out = {"him": (skeleton(P)["head"], self.S, P)}
        if g["dis"] < 0.7:
            out["shadow"] = (g["c"], g["r"], None)
        return out

    def zoom(self, t):
        """The camera easing in as it looms and back once it's gone (gentler upright)."""
        z = kv(self.clock(t), [(0, 1.04), (3.7, 1.10), (5.2, 1.12), (7.5, 1.07), (9.5, 1.04)])
        return 1.0 + (z - 1.0) * 0.3 if self.upright else z

    def state(self, t):
        """What the room shows at t: its red flaring as it looms, draining once it's gone; the glow under him."""
        a = self.clock(t)
        return {"calm": kv(a, [(5.8, 0.0), (7.8, 1.0)]), "flare": kv(a, [(2.9, 0.0), (3.7, 1.0), (5.0, 1.0), (5.5, 0.0)]),
                "hero_x": self.hero(a)["x"], "shadow_x": self.x0 - 1.22 * self.S, "S": self.S}

    def draw(self, cv, t):
        """Him and it at t (the room already drawn): returns their heads, the camera's shake and zoom."""
        S, ground, a = self.S, self.ground, self.clock(t)
        P = self.hero_pose(a, t)
        contact_shadow(cv, P["x"], ground + 4, 1.6 * S, 0.45)
        got, last = draw(cv, self.shadow(a, t), t, S)   # (behind him: first)
        info = draw_character(cv, P)
        if last:
            last(cv)
        shake = 4.0 * math.exp(-(a - 2.95) * 4.0) if a >= 2.95 else 0.0   # (the floor trembling as it looms)
        heads = {"him": (info["head"], S)}
        if got:
            heads["shadow"] = got
        return {"heads": heads, "shake": (shake * math.sin(t * 91), shake * math.cos(t * 77)), "zoom": self.zoom(t),
                "hero": P}

    def sounds(self, seconds):
        """Its sounds at their moments in the shot: (t, kind, x). Nothing lands: it's his refusal, not a fight."""
        x, xs = self.x0, self.x0 - 1.22 * self.S
        out = [(0.10, "rumble", xs), (2.90, "whoosh_big", xs), (2.95, "rumble", xs), (3.40, "heart", x),
               (3.95, "heart", x), (4.55, "step", x + 0.5 * self.S), (5.02, "whoosh", xs), (GONE, "burn", xs)]
        out = [(OW.time_of(self.points, a), k, x_) for a, k, x_ in out]
        hold = [(t0, t1) for (t0, a0), (t1, a1) in zip(self.points, self.points[1:]) if a0 == a1 and a0 > 3.5]
        for t0, t1 in hold:   # (his heart goes on beating while it presses him)
            at = t0 + 0.25
            while at < t1 - 0.2:
                out.append((at, "heart", x))
                at += 0.60
        return [(t, k, x_) for t, k, x_ in out if t < seconds]


# --- The Look (your script writer's prompt, section 5; your answer of 2026-12-02) ---------------------------------------------
class Look(Standoff):
    """In the same dark room: it's at his shoulder at its biggest and says its usual line; everything freezes, the sound
    falls to a ringing silence; for the first time he turns his head and looks it dead in the eye, and its eyes falter.

    points: its clock (onehabit_words.look_times): it waits while the bubble is read."""

    def frozen(self, t):
        """Everything but him and it stops here (the shot's second)."""
        return OW.time_of(self.points, OW.LOOK_FREEZE)

    def scene_t(self, t):
        return min(t, self.frozen(t))

    def hush(self, t):
        return kv(self.clock(t), [(OW.LOOK_FREEZE - 0.1, 0.0), (OW.LOOK_FREEZE + 0.5, 1.0, "out")])

    def hero(self, a, t=None):
        S = self.S
        t = a if t is None else t
        turn = kv(a, [(2.45, 0.0), (3.55, 1.0)])
        set_ = kv(a, [(2.9, 0.0), (3.7, 1.0)])
        still = 1.0 if a < OW.LOOK_FREEZE else 0.15
        if a < 2.5:
            eyes_ = dict(open=0.40, slant=-0.20, look=(0.0, 0.5))          # (worn out, not looking at it)
        elif a < 3.2:
            eyes_ = dict(open=0.50, slant=0.05, look=(-0.6, 0.0), pupils=False)
        else:
            eyes_ = dict(open=0.52, slant=0.36)                             # (dead in the eye)
        return dict(x=self.x0, y=self.ground, S=S, seed=1, lw=7.0, legs=((0.16, -0.06),) * 2, turn=0.22 - 0.12 * turn,
                    head_turn=0.30 - 1.20 * turn, lean=-0.02 * turn, slump=0.34 * (1 - set_),
                    head=(-0.02 * turn, 0.08 * (1 - set_)), tilt=-0.05 * turn, raise_=0.10 * set_,
                    breathe=math.sin(t * 2 * math.pi * 0.5) * still, eyes=eyes_, expr="normal",
                    blink=blinks(a, [0.9, 1.5]) if a < 2.0 else 0.0,
                    rim=[(WARM, math.pi * 0.62, math.pi * 1.25), (COOL, -math.pi * 0.40, math.pi * 0.10)])

    def hero_pose(self, a, t=None):
        S = self.S
        P = self.hero(a, t)
        sh = skeleton(P)["sh"]
        tight = V(0.0, -0.08 * S) * kv(a, [(3.2, 0.0), (3.6, 1.0)])
        P.update(arms=[sh[0] + V(-0.24 * S, 1.72 * S) + tight, sh[1] + V(0.24 * S, 1.72 * S) + tight],
                 elbows=[(-0.5, 1.0), (0.5, 1.0)], hands=("curl" if a >= 3.3 else "mitten",) * 2, strings=(0.0, 0.0))
        return P

    def shadow(self, a, t=None):
        S = self.S
        t = a if t is None else t
        hh = skeleton(self.hero(min(a, 2.4)))["head"]
        lean_in = kv(a, [(0.35, 0.0), (0.95, 1.0, "out"), (2.1, 1.0), (2.6, 0.0)])
        back = kv(a, [(3.85, 0.0), (4.25, 1.0, "out")])
        power = 10.0 - 0.8 * back
        size = OW.power_look(power)[0]
        c = shoulder_at(hh, S, lean_in, -1, size) + V(-0.26, -0.06) * S * back
        c = c + V(0.0, 0.02 * S * math.sin(self.scene_t(t) * 1.7))
        falter = max(pulse(a, 3.85, 0.05, 0.30), 0.9 * pulse(a, 4.25, 0.04, 0.22), pulse(a, 4.65, 0.04, 0.16),
                     0.40 * kv(a, [(4.3, 0.0), (5.0, 1.0)]))
        eyes = 0.50 + 0.45 * pulse(a, 3.80, 0.06, 0.35) - 0.14 * kv(a, [(4.2, 0.0), (4.9, 1.0)])
        return {"c": c, "r": size * S, "alpha": 0.95, "eyes": eyes, "since": None, "dis": 0.0, "power": power,
                "falter": clamp(falter), "side": -1}

    def at(self, t, centre):
        """The camera goes in to the two heads as he turns."""
        u = kv(self.clock(t), [(2.2, 0.0), (3.7, 1.0)])
        head = skeleton(self.hero(2.4))["head"]
        to = V(head[0] - 0.55 * self.S, head[1] - 0.05 * self.S)
        return tuple(V(*centre) + (to - V(*centre)) * u)

    def zoom(self, t):
        z = kv(self.clock(t), [(0, 1.04), (2.0, 1.12), (3.7, 2.05), (5.9, 2.20)])
        return 1.0 + (z - 1.0) * 0.42 if self.upright else z

    def state(self, t):
        a = self.clock(t)
        return {"calm": 0.0, "flare": 0.55 * kv(a, [(0.2, 0.0), (0.9, 1.0), (3.85, 1.0), (4.6, 0.15)]),
                "hero_x": self.x0, "shadow_x": self.x0 - 1.6 * self.S, "S": self.S}

    def draw(self, cv, t):
        S, ground, a = self.S, self.ground, self.clock(t)
        P = self.hero_pose(a, t)
        contact_shadow(cv, P["x"], ground + 4, 1.6 * S, 0.45)
        got, _last = draw(cv, self.shadow(a, t), self.scene_t(t), S)
        info = draw_character(cv, P)
        heads = {"him": (info["head"], S)}
        if got:
            heads["shadow"] = got
        return {"heads": heads, "shake": (0.0, 0.0), "zoom": self.zoom(t), "hero": P}

    def sounds(self, seconds):
        """A low hum, then nothing but the ringing and his heart."""
        x, xs = self.x0, self.x0 - 1.6 * self.S
        out = [(OW.time_of(self.points, a), k, x_) for a, k, x_ in
               ((0.10, "rumble", xs), (OW.LOOK_FREEZE, "ring", x), (2.75, "heart", x), (3.45, "heart", x), (3.85, "falter", xs),
                (4.65, "heart", x))]
        return [(t, k, x_) for t, k, x_ in out if t < seconds]
