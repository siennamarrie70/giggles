"""
What people do standing, with and to each other, moved as in the test clips (2026-11-26 to 12-01): the argument's (the
test clip_argue: accusing, protesting, furious and glaring, hands thrown up, turned away with arms crossed) and the
hallway's (the test clip_bullied: laughing and pointing, filming, looking at a phone, frightened, books hugged to the
chest, crying on the floor with knees hugged). Each runs at any length and either way round: ctx["f"] is the side the other
one is on (+1: to the screen's right), ctx["other_head"] where their head is.

perform(name, t, seconds, ctx, base, face) -> tools/onehabit_actions.perform's answer (base and face: its own helpers).
"""

import math

import numpy as np

import onehabit_fx as F
import onehabit_rig as R
from onehabit_fx import kv, pulse, strings_after, track, unit
from onehabit_rig import V, hexc

PEOPLE = ("accuse", "protest", "furious", "hands_up", "turned_away", "arms_crossed", "laughing", "filming", "on_phone",
          "scared", "hugs_books", "sits_crying")
SD = (-1, 1)
CROSSED = [(-1.0, 0.55), (1.0, 0.55)]


def _spots(P, f, other, tremble=0.0):
    """Where the hands can be (the clip's arms_for), for each arm, and which arm is nearer the other one."""
    sk = R.skeleton(P)
    S, sh, col = sk["S"], sk["sh"], sk["collar"]
    shake = V(0.0, 0.02 * S * tremble)
    tab = [dict(down=sh[i] + V(SD[i] * 0.22 * S, 1.80 * S), tense=sh[i] + V(SD[i] * 0.42 * S, 1.55 * S) + shake,
                wide=sh[i] + V(SD[i] * 1.20 * S, 0.50 * S), up=sh[i] + V(SD[i] * 0.60 * S, -1.25 * S),
                cross=col + V(-SD[i] * 0.46 * S, 1.02 * S)) for i in (0, 1)]
    near = 1 if f > 0 else 0
    tab[1 - near]["chest"] = col + V(f * 0.10 * S, 0.80 * S)
    aim = unit(other - sh[near])
    tab[near]["aim"] = aim
    tab[near]["reach"] = max(0.75, float(np.linalg.norm(other - sh[near])) / S - 1.72)   # (a finger stops short of a face)
    return sk, tab, near


def _pair(near, near_value, far_value):
    """(left, right) from the nearer arm's and the farther one's."""
    return (far_value, near_value) if near == 1 else (near_value, far_value)


def _other(ctx, f):
    """Where the other one's head is (nobody there: about where it would be)."""
    if ctx.get("other_head") is not None:
        return V(*ctx["other_head"])
    place, m = ctx["place"], ctx["mark"]
    return V(m["x"] + f * 3.6 * place.S, m["y"] - 5.25 * place.S)


def _steam(P, f, t, times, S):
    """The puffs of steam over an angry head (the clip's)."""
    def draw(cv):
        hd = R.skeleton(P)["head"]
        for t0 in times:
            F.puff(cv, hd + V(f * 0.40 * S, -0.95 * S), t - t0, 0.20 * S, 0.9)
    return draw


def _argue(ctx, t, seconds, name, base, face):
    """The argument (the test clip_argue): each beat held for as long as the shot needs it."""
    place, m = ctx["place"], ctx["mark"]
    S, f = place.S, ctx.get("f", 1)
    other = _other(ctx, f)
    own = ctx.get("eyes") in R.EXPR
    after, glare = [], False
    P = base(ctx, t, seconds, ground=True, turn=0.65 * f, head_turn=0.75 * f)
    if name == "accuse":       # (the friend's: a finger jabbed at the other, again and again)
        u = t % 2.6
        pumps = sum(pulse(u, s, 0.06, 0.22) for s in (0.40, 0.85, 1.30)) if t > 0.2 else 0.0
        P.update(x=m["x"] + f * 0.15 * S * kv(t, [(0, 0.0), (0.3, 1.0, "out")]), lean=f * 0.07 * kv(t, [(0, 0.0), (0.3, 1.0)]),
                 tilt=f * 0.06, head=(0.0, 0.03 * pumps), breathe=math.sin(t * 2 * math.pi * 0.5) * 0.8)
        P.update(face(ctx, "angry"))
        P["vein"] = max(P.get("vein", 0.0), 1.0) * (0.9 + 0.12 * math.sin(t * 13 + 1))
        sk, tab, near = _spots(P, f, other)
        tab[near]["point"] = sk["sh"][near] + tab[near]["aim"] * (min(1.62, tab[near]["reach"]) + 0.16 * pumps) * S
        arm_n = track(t, [(0, "tense"), (0.25, "point", "out")], tab[near])
        arms = _pair(near, arm_n, tab[1 - near]["tense"])
        hands = _pair(near, "point" if t > 0.12 else "curl", "curl")
        elbows = [(-0.4, 1.0), (0.4, 1.0)]
    elif name == "protest":    # (the hero's: arms wide, a hand on his chest, a point back; then again)
        u = t % 3.6
        P.update(x=m["x"] + f * 0.25 * S * kv(t, [(0, 0.0), (0.3, 1.0, "out")]), lean=f * 0.05,
                 tilt=f * kv(u, [(0, 0.0), (0.2, 0.08, "out"), (0.6, -0.05), (1.7, 0.0)]),
                 head=(0.0, -0.04 * pulse(u, 0.15, 0.06, 0.3)), breathe=math.sin(t * 2 * math.pi * 0.5) * 0.8)
        P.update(face(ctx, "angry"))
        P["vein"] = max(P.get("vein", 0.0), kv(t, [(0.05, 0.0), (0.2, 1.0, "out")])) * (0.9 + 0.12 * math.sin(t * 14))
        sk, tab, near = _spots(P, f, other)
        tab[near]["point"] = sk["sh"][near] + tab[near]["aim"] * min(1.80, tab[near]["reach"]) * S
        kn = [(0, "tense"), (0.20, "wide", "out"), (0.60, "wide"), (0.80, "tense"), (1.05, "point", "out"), (1.65, "point"),
              (1.90, "tense")]
        kf = [(0, "tense"), (0.20, "wide", "out"), (0.60, "wide"), (0.75, "chest"), (1.05, "chest"), (1.25, "tense")]
        arms = _pair(near, track(u, kn, tab[near]), track(u, kf, tab[1 - near]))
        hands = _pair(near, "fingers" if 0.10 < u < 0.70 else "point" if 0.95 < u < 1.75 else "curl",
                      "fingers" if 0.10 < u < 1.15 else "curl")
        elbows = [(-0.4, 1.0), (0.4, 1.0)]
    elif name == "furious":    # (both, nose to nose: fists trembling, steam, the glare between them)
        close = 0.28 if abs(other[0] - m["x"]) > 3.4 * S else 0.05   # (already close: an upright frame's staging)
        P.update(x=m["x"] + f * close * S * kv(t, [(0, 0.0), (0.3, 1.0, "out")]), lean=f * 0.08 * kv(t, [(0, 0.0), (0.3, 1.0)]),
                 tilt=f * 0.06, raise_=0.35 * kv(t, [(0, 0.0), (0.3, 1.0)]),
                 breathe=math.sin(t * 2 * math.pi * 0.5 + (0 if f > 0 else 1.0)) * 0.8)
        P.update(face(ctx, "furious"))
        P["vein"] = max(P.get("vein", 0.0), 1.0) * (0.9 + 0.12 * math.sin(t * 14 + (0 if f > 0 else 1)))
        sk, tab, near = _spots(P, f, other, tremble=math.sin(t * 55))
        arms, hands, elbows = [tab[0]["tense"], tab[1]["tense"]], ("curl", "curl"), [(-0.4, 1.0), (0.4, 1.0)]
        after.append(_steam(P, f, t, [0.35 + 0.5 * k + (0.0 if f > 0 else 0.2) for k in range(int(seconds / 0.5) + 1)], S))
        glare = True
    elif name == "hands_up":   # (the friend's: both hands thrown up, then down; again)
        u = t % 3.0
        up = kv(u, [(0.1, 0.0), (0.40, 1.0, "out"), (1.0, 1.0), (1.35, 0.0)])
        P.update(lean=-f * 0.03 * up, tilt=f * 0.05 * up, raise_=0.35 * up, breathe=math.sin(t * 2 * math.pi * 0.4) * 0.8)
        P.update(face(ctx, "furious" if not own else "furious"))
        P["vein"] = max(P.get("vein", 0.0), 1.0) * (0.9 + 0.12 * math.sin(t * 13))
        sk, tab, near = _spots(P, f, other)
        ks = [(0, "tense"), (0.10, "tense"), (0.40, "up", "out"), (1.0, "up"), (1.35, "tense")]
        arms = [track(u, ks, tab[0]), track(u, ks, tab[1])]
        hands, elbows = (("fingers", "fingers") if 0.25 < u < 1.25 else ("curl", "curl")), [(-0.4, 1.0), (0.4, 1.0)]
        after.append(_steam(P, f, t, [0.5 + 1.0 * k for k in range(int(seconds) + 1)], S))
    elif name == "turned_away":   # (arms crossed, back to the other, a huff; a glance back, then away again)
        g = t % 5.0
        glance = kv(g, [(2.0, 0.0), (2.25, 1.0), (2.85, 1.0), (3.02, 0.0, "out")])
        P.update(turn=-0.60 * f, head_turn=f * (-0.80 + 0.70 * glance), tilt=-f * 0.05, lean=0.0,
                 breathe=math.sin(t * 2 * math.pi * 0.3) * 0.8, surprise=0.7 * pulse(g, 2.95, 0.06, 0.4), surprise_side=f)
        fc = face(ctx, "annoyed" if glance > 0.5 else "hmph")
        P.update(fc)
        if not own and glance > 0.5:
            P["eyes"] = dict(look=(0.7 * f, 0.0))
        sk, tab, near = _spots(P, f, other)
        arms, hands, elbows = [tab[0]["cross"], tab[1]["cross"]], ("mitten", "mitten"), CROSSED

        def huff(cv, P=P):
            hd = R.skeleton(P)["head"]
            F.puff(cv, hd + V(-f * 1.05 * S, 0.25 * S), t - 0.35, 0.18 * S, 0.8, drift=(-f * 1.0, -0.3))
        after.append(huff)
        P["arm_front"] = (True, True)
    else:   # arms_crossed: facing the other, unmoved (the hallway's)
        nod = 0.05 * math.sin(math.pi * R.clamp((t % 3.2 - 1.1) / 0.30))
        P.update(turn=0.38 * f, head_turn=0.45 * f, head=(0.0, nod), breathe=0.6 * math.sin(t * 2 * math.pi * 0.35))
        P.update(face(ctx, "normal"))
        if not own:
            P["eyes"] = dict(open=0.30, slant=0.42, look=(0.85 * f, 0.15))
        sk, tab, near = _spots(P, f, other)
        arms, hands, elbows = [tab[0]["cross"], tab[1]["cross"]], ("mitten", "mitten"), CROSSED
        P["arm_front"] = (True, True)
    P.update(arms=arms, hands=hands, elbows=elbows, vein_side=f,
             strings=strings_after(t, lambda tt: (0.02 * math.sin(tt * 3.0), 0.0)))
    return {"P": P, "between": None, "state": {}, "sounds": [], "after": after, "glare": glare}


def _laughing(ctx, t, seconds, base, face):
    """Laughing at someone (the test clip_bullied): pointing, then doubled up."""
    place, m = ctx["place"], ctx["mark"]
    S, f = place.S, ctx.get("f", 1)
    other = _other(ctx, f)
    u = t % 2.6
    hard = kv(u, [(1.25, 0.0), (1.42, 1.0), (2.35, 1.0), (2.55, 0.0)])
    hop = abs(math.sin(2 * math.pi * 4.2 * t))
    P = base(ctx, t, seconds, ground=True, turn=0.38 * f, head_turn=0.45 * f, legs=((0.10 + 0.07 * hop, -0.06 - 0.07 * hop),) * 2,
             lean=-f * 0.05 * (1 - hard) + f * 0.13 * hard, head=(0.0, -0.03 + 0.05 * hard),
             tilt=-f * 0.10 * (1 - hard) + f * 0.06 * hard, raise_=0.25 * hop)
    P.update(face(ctx, "happy"))
    sk = R.skeleton(P)
    sh, col = sk["sh"], sk["collar"]
    near = 1 if f > 0 else 0
    pump = sum(pulse(u, s, 0.05, 0.2) for s in (0.15, 0.45, 0.75, 1.05))
    n = dict(point=sh[near] + unit(other + V(0.0, 0.3 * S) - sh[near]) * (1.45 + 0.10 * pump) * S,
             belly=col + V(f * 0.60 * S, 1.36 * S))
    arm_n = track(u, [(0, "point"), (1.20, "point"), (1.36, "belly"), (2.35, "belly"), (2.55, "point", "out")], n)
    P.update(arms=_pair(near, arm_n, col + V(f * 0.25 * S, 1.42 * S)),
             hands=_pair(near, "point" if u < 1.25 or u > 2.45 else "mitten", "mitten"),
             elbows=_pair(near, (f * 0.2, 1.0) if u < 1.28 else (f * 0.6, 1.0), (-f * 0.6, 1.0)),
             arm_front=(True, True) if 1.28 < u < 2.45 else None,
             strings=strings_after(t, lambda tt: (0.0, 0.3 * abs(math.sin(2 * math.pi * 4.2 * tt)))))
    sounds = [("laugh", 0.10, m["x"], max(0.8, min(seconds - 0.2, 2.6)))] if ctx.get("laughs", True) else []
    return {"P": P, "between": None, "state": {}, "sounds": sounds}


def _with_phone(ctx, t, seconds, name, base, face):
    """Filming someone with a phone held up, its red dot blinking; or looking down at it, its light on the face (the test
    clip_bullied's purple one)."""
    place = ctx["place"]
    S, f = place.S, ctx.get("f", 1)
    filming = name == "filming"
    P = base(ctx, t, seconds, ground=True, turn=0.42 * f, head_turn=0.45 * f,
             head=(0.0, 0.0 if filming else 0.06), tilt=0.0 if filming else 0.10 * f,
             breathe=0.6 * math.sin(t * 2 * math.pi * 0.33))
    P.update(face(ctx, "normal"))
    if ctx.get("eyes") not in R.EXPR:
        P["eyes"] = (dict(open=0.34, slant=0.36, look=(0.5 * f, 0.25), pupils=True) if filming else
                     dict(open=0.50, slant=0.10, look=(0.55 * f, 0.85), pupils=True))
    glow = [(hexc("#8FC4E6"), -math.pi * 0.10, math.pi * 0.40)] if f > 0 else [(hexc("#8FC4E6"), math.pi * 0.60, math.pi * 1.10)]
    P["rim"] = list(P.get("rim") or []) + glow
    sk = R.skeleton(P)
    sh, col, hd = sk["sh"], sk["collar"], sk["head"]
    i = 0 if f > 0 else 1   # (the farther arm, reaching across in front of the face)
    tgt = hd + V(f * 1.05 * S, 0.62 * S) if filming else col + V(1.25 * P["turn"] * S, 1.02 * S)
    el = (-f * 0.6, 1.0) if filming else (f * 0.5, 1.0)
    arms, elbows, hands, front = [None, None], [(-0.5, 1.0), (0.5, 1.0)], ["mitten", "mitten"], [None, None]
    arms[i], elbows[i], hands[i], front[i] = tgt, el, "curl", True
    P.update(arms=arms, elbows=elbows, hands=tuple(hands), arm_front=tuple(front))

    if filming:   # (what a bubble keeps clear of: onehabit_film.in_the_way)
        P["held"] = [((float(tgt[0] + f * 0.2 * S), float(tgt[1] - 0.4 * S)), 0.40 * S)]

    def phone(cv):   # (its back to us)
        elbow, wrist = R.ik(sh[i], tgt, 1.0 * S, 0.92 * S, V(*el))
        hc = wrist + unit(wrist - elbow) * 0.27 * S
        ang = 0.08 * f if filming else 0.40 * f
        c = hc + R.rot(V(0.0, -0.26 * S), ang)
        cv.part(F.rrect(c, 0.24 * S, 0.48 * S, 0.05 * S, ang), hexc("#1A1D24"), 4.5)
        lens = c + R.rot(V(-0.04 * S, -0.15 * S), ang)
        cv.fill(R.ell(lens[0], lens[1], 0.040 * S, 0.040 * S, 16), hexc("#39404C"))
        cv.fill(R.ell(lens[0], lens[1], 0.018 * S, 0.018 * S, 12), hexc("#8FB0D2"))
        if filming and (t * 1.6) % 1.0 < 0.62:
            rp = c + V(-0.02 * S, -0.42 * S)
            cv.glow(rp[0], rp[1], 0.22 * S, hexc("#B0140C"), 0.6)
            cv.fill(R.ell(rp[0], rp[1], 0.055 * S, 0.055 * S, 20), hexc("#FF2E2E"))
            cv.stroke(R.ell(rp[0], rp[1], 0.055 * S, 0.055 * S, 20), R.INK, 2.5, closed=True, wobble=0.0)
    return {"P": P, "between": None, "between_fn": phone, "state": {}, "sounds": []}


def _scared(ctx, t, seconds, name, base, face):
    """Frightened: shoulders up, eyes wide, shrinking back from the other; or standing with his books hugged to his
    chest (the test clip_bullied's hero before his books are knocked away)."""
    place = ctx["place"]
    S, f = place.S, ctx.get("f", 1)
    books = name == "hugs_books"
    fear = 0.0 if books else kv(t, [(0, 0.0), (0.5, 1.0)])
    jitter = 0.010 * math.sin(t * 2 * math.pi * 7.0) * fear
    P = base(ctx, t, seconds, ground=True, turn=0.35 * f, head_turn=f * (0.30 + 0.30 * fear), lean=-f * 0.05 * fear,
             slump=0.10 + 0.20 * fear, raise_=0.45 * fear, head=(-f * 0.04 * fear + jitter, 0.06 * fear), tilt=-f * 0.06 * fear,
             breathe=0.5 * math.sin(t * 2 * math.pi * (0.3 + 0.25 * fear)))
    P.update(face(ctx, "normal"))
    if ctx.get("eyes") not in R.EXPR:
        P["eyes"] = (dict(look=(0.35 * f, 0.55)) if books else
                     dict(open=0.66, slant=-0.28, pupils=True, look=(0.9 * f, -0.25)))
    if fear:
        P.update(sweat=max(P.get("sweat", 0.0), fear), sweat_side=-f)
    sk = R.skeleton(P)
    col = sk["collar"]
    bc = col + R.rot(V(f * 0.15 * S, 1.05 * S - 0.06 * S * P["raise_"]), P["lean"])
    if books:
        hold = {-1: bc + V(-f * 0.30 * S, 0.42 * S), 1: bc + V(f * 0.38 * S, -0.36 * S)}   # (far, near)
    else:
        hold = {-1: col + V(-f * 0.34 * S, 0.92 * S), 1: col + V(f * 0.40 * S, 0.80 * S)}
    near = 1 if f > 0 else 0
    P.update(arms=_pair(near, hold[1], hold[-1]), elbows=_pair(near, (f * 0.7, 0.8), (-f * 1.0, 0.5)),
             hands=("mitten", "mitten") if books else ("curl", "curl"), arm_front=(True, True))

    def held_books(cv):
        for k, ((ox, oy), a, bw, bh) in enumerate(F.BOOKS):
            F.book_cover(cv, bc + R.rot(V(f * ox, oy) * S, 0.5 * P["lean"]), bw * S, bh * S, 0.5 * P["lean"] + f * a,
                         F.BOOK_COLS[k])
    return {"P": P, "between": None, "between_fn": held_books if books else None, "state": {}, "sounds": []}


def _sits_crying(ctx, t, seconds, base, face):
    """Sitting on the floor against the wall, his knees drawn up and hugged, crying (the test clip_bullied's end)."""
    place, m = ctx["place"], ctx["mark"]
    S, f, ground = place.S, 1, m["y"]
    ya, hw = ground - 0.36 * S, 0.40 * math.cos(0.35 * 0.62) * S
    rng_sobs = [0.5 + 0.8 * k + 0.25 * math.sin(k * 2.1) for k in range(int(seconds / 0.8) + 2)]
    sob = sum(pulse(t, s, 0.07, 0.45) for s in rng_sobs)
    feet = [V(m["x"] + sd * hw + 1.05 * S, ya + 0.06 * S) for sd in SD]
    P = base(ctx, t, seconds, ground=True, legs_mode="feet", feet=feet, knee_pref=(1.0, -1.0), legs_front=True,
             x=m["x"] - 0.05 * S, y=ground - 0.42 * S, turn=0.45, head_turn=0.35, lean=0.16, slump=0.45, raise_=0.35 * sob,
             head=(0.10, 0.12 + 0.04 * sob), tilt=0.10, tear_t=t)
    P.update(face(ctx, "crying"))
    if ctx.get("eyes") not in R.EXPR:
        P["eyes"] = dict(look=(0.45, 0.55), open=0.34)
        P["tears"] = (1.0, 1.0)
    sk = R.skeleton(P)
    knee, ank = R.ik(sk["pelvis"] + V(-hw, 0.0), feet[0], 1.0 * S, 0.95 * S, V(1.0, -1.0))
    shin = (knee + ank) / 2
    P.update(arms=[shin + V(0.20 * S, 0.0), shin + V(0.10 * S, -0.20 * S)], hands=("mitten", "mitten"),
             elbows=[(-0.2, 1.0), (0.2, 1.0)], strings=strings_after(t, lambda tt: (0.0, 0.2 * sob)))
    sounds = [("sob", s, m["x"]) for k, s in enumerate(rng_sobs) if s < seconds and k % 2 == 0]
    return {"P": P, "between": None, "state": {}, "sounds": sounds,
            "contact": (P["x"] + 0.50 * S, ground + 3, 1.70 * S, 0.32), "f": f}


def perform(name, t, seconds, ctx, base, face):
    if name == "laughing":
        return _laughing(ctx, t, seconds, base, face)
    if name in ("filming", "on_phone"):
        return _with_phone(ctx, t, seconds, name, base, face)
    if name in ("scared", "hugs_books"):
        return _scared(ctx, t, seconds, name, base, face)
    if name == "sits_crying":
        return _sits_crying(ctx, t, seconds, base, face)
    return _argue(ctx, t, seconds, name, base, face)
