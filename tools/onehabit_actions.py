"""
What people do in the films, moved exactly as in the test clips (2026-11-26 to 12-01; your decision of 2026-12-01): the
clips' choreography made into actions any shot can use, at any length. Each keeps the clips' craft: breathing, blinks,
the eyes leading the head, the drawstrings swinging after the body, sobs that pulse, a jolt with its spring.

perform(name, t, seconds, ctx) -> {"P": the pose for onehabit_rig.draw_character, "state": what the place shows because
of it (his phone lit, buzzing), "sounds": [(t, kind, x)]}. ctx: {"place", "mark" (the place's mark), "eyes" (the shot's
expression: onehabit_rig.EXPR), "marks" (MARKS), "seed", "look" (pal and the cast's keys: onehabit_rig.dressed), "f" and
"other_head" (the side the other one is on and where their head is), "alone", "shadow" (its form, when it's with him),
"clock", "fit"}. An answer may also have "draw" (a function drawing him itself: in bed, under his blanket), "subject" (where
his head is then), "between_fn" (what he holds in front of him), "before"/"after" (functions drawn under and over him).

The vocabulary (what each action is, where, who, how long it needs at least) is tools/onehabit_words.py's ACTIONS. What
people do standing with each other is tools/onehabit_people.py.
"""

import math

import numpy as np

import onehabit_fx as F
import onehabit_moves as MV
import onehabit_people as PP
import onehabit_rig as R
import onehabit_words as OW
from onehabit_fx import blinks, kv, pulse, strings_after, track
from onehabit_rig import V, clamp, hexc

ACTIONS = {name: (kinds, what) for name, (kinds, what, _who, _least) in OW.ACTIONS.items()}
ACTIONS["denies"] = (("hero",), "denies his shadow at his transformation (onehabit_shadow.Standoff plays it)")


def _blink_times(seconds: float, seed: int) -> list[float]:
    rng = np.random.default_rng(seed + 7)
    out, at = [], float(rng.uniform(0.6, 1.8))
    while at < seconds:
        out.append(at)
        at += float(rng.uniform(2.6, 4.2))
    return out


def _face(ctx: dict, default: str) -> dict:
    """The shot's expression (else the action's) and its marks as pose keys."""
    expr = ctx.get("eyes") if ctx.get("eyes") in R.EXPR else default
    out = {"expr": expr}
    marks = set(ctx.get("marks") or ())
    if "tears" in marks:
        out["tears"] = 1.0
    if "spiral" in marks:
        out["spiral"] = 1.0
    if "question" in marks:
        out["question"] = 1.0
    if "vein" in marks:
        out["vein"] = 1.0
    if "sweat" in marks:
        out["sweat"] = 1.0
    if "surprise" in marks:
        out["surprise"] = 1.0
    return out


def _base(ctx: dict, t: float, seconds: float, **kw) -> dict:
    place, m = ctx["place"], ctx["mark"]
    seed = int(ctx.get("seed", 1))
    P = dict(x=m["x"], y=m["y"], S=place.S, lw=7.5, seed=seed, rim=place.rim_at(m["x"]),
             build="fit" if ctx.get("fit") else "normal",
             breathe=math.sin(t * 2 * math.pi * 0.27 + seed),
             blink=0.0 if ctx.get("still") else blinks(t, _blink_times(seconds + 1, seed)),   # (a still: eyes open)
             strings=(0.04 * math.sin(t * 2.1 + seed), 0.04 * math.sin(t * 2.1 + seed + 0.8)))
    P.update(ctx.get("look") or {})
    P.update(kw)
    return P


# --- at the desk (the test clip_desk) -------------------------------------------------------------------------------------
def _desk(ctx, t, seconds, name):
    place, m = ctx["place"], ctx["mark"]
    S, cx, top = place.S, m["x"], place.TOP
    pelvis = V(cx, m["y"])
    head0 = pelvis + V(0, -2.95 * S)
    rest = [V(cx - 0.62 * S, top + 0.22 * S), V(cx + 0.62 * S, top + 0.22 * S)]
    folded = [V(cx + 0.55 * S, top + 0.16 * S), V(cx - 0.50 * S, top + 0.24 * S)]
    state = {}
    sounds = []
    P = _base(ctx, t, seconds, ground=False, hands=("mitten", "mitten"))
    P.update(_face(ctx, "normal"))
    u = t / max(seconds, 1e-6)
    if name == "desk_idle":   # the eyes lead, the head follows a little (the clip's look round)
        lx = kv(u, [(0, 0.0), (0.18, 0.0), (0.26, -1.0), (0.42, -1.0), (0.50, 1.0), (0.66, 1.0), (0.74, 0.0)])
        P.update(look=(lx, 0.0), head=(0.07 * lx, 0.0), tilt=0.05 * lx, arms=rest)
    elif name == "typing":   # at his computer (the test clip_anger's, calm: before the errors), eyes on its screen
        kb = [V(cx - 0.70 * S, top + 0.16 * S), V(cx + 0.25 * S, top + 0.17 * S)]
        tap = [V(0, -0.05 * S * max(0.0, math.sin(t * 20 + ph))) for ph in (0.0, 1.9)]
        P.update(head_turn=-0.25, look=(-0.7, 0.2), arms=[kb[0] + tap[0], kb[1] + tap[1]], hands=("mitten", "mitten"))
        state["computer"] = True
        sounds.append(("keys", 0.0, cx, seconds))
    elif name == "thinking":
        reach = kv(t, [(0, 0.0), (0.8, 1.0)])
        hx, hy = kv(t, [(0, 0.0), (0.8, 0.06)]), kv(t, [(0, 0.0), (0.8, 0.22)])
        chin = head0 + V(0.30 * S, 1.30 * S) + V(hx * S, hy * S)
        P.update(head=(hx, hy), tilt=kv(t, [(0, 0.0), (0.9, -0.14)]), slump=0.25 * reach,
                 arms=[rest[0], rest[1] * (1 - reach) + chin * reach], hands=("mitten", "curl" if reach > 0.5 else "mitten"))
        if ctx.get("eyes") not in R.EXPR:
            P["eyes"] = dict(open=0.62, open_l=0.36, slant=0.06, look=(0.55, -0.7), pupils=True)
    elif name == "shocked":   # the phone lights up; the head springs back (the clip's 6.6-8.4 s)
        t0 = min(0.5, seconds * 0.15)
        jolt = kv(t, [(0, 0.0), (t0, 0.0), (t0 + 0.08, -0.16), (t0 + 0.6, -0.10), (t0 + 1.0, 0.0)])
        hd = jolt + F.ring(t, t0 + 0.08, 0.035, 2.6, 5.0)
        rz = kv(t, [(0, 0.0), (t0, 0.0), (t0 + 0.15, 0.75), (t0 + 0.6, 0.35), (t0 + 1.1, 0.0)])
        P.update(head=(0.0, hd), raise_=rz, surprise=kv(t, [(0, 0.0), (t0, 0.0), (t0 + 0.12, 1.0), (t0 + 0.9, 1.0),
                                                              (t0 + 1.4, 0.0)]),
                 arms=rest, hands=("mitten", "mitten"))   # (the clip's hands stay as they are: spread fingers on the
        #                                                    dark desk looked like a skeleton's, 2026-12-01)
        if ctx.get("eyes") not in R.EXPR or ctx.get("eyes") == "surprised":
            P["eyes"] = dict(open=1.0, round=True, pupils=True) if t > t0 else None
        state.update(phone_lit=kv(t, [(0, 0.0), (t0 - 0.1, 0.0), (t0, 1.0)]),
                     phone_buzz=1.0 if t0 - 0.2 <= t < t0 + 0.8 else 0.0)
        sounds += [("buzz", max(0.0, t0 - 0.2), W_PHONE), ("heart", t0 + 0.06, cx)]
    elif name == "stressed":
        P.update(look=(0.0, 0.9), head=(0.0, kv(t, [(0, 0.04), (1.2, 0.12)])), tilt=0.08,
                 slump=kv(t, [(0, 0.05), (1.5, 0.20)]), spiral=kv(t, [(0, 0.0), (0.6, 1.0)]), spiral_t=t, arms=rest)
        if ctx.get("eyes") not in R.EXPR:
            P["eyes"] = dict(open=0.50, slant=-0.15)
    elif name == "collapse":   # forward onto his folded arms (the clip's 9.3-12 s)
        fold = kv(t, [(0, 0.0), (min(0.8, seconds * 0.3), 1.0)])
        P.update(look=(0.0, 0.4), head=(0.10 * fold, 0.95 * fold), tilt=0.20 * fold, slump=0.80 * fold,
                 raise_=-0.35 * fold, arms=[rest[0] * (1 - fold) + folded[0] * fold, rest[1] * (1 - fold) + folded[1] * fold],
                 head_last=fold > 0.6, breathe=math.sin(t * 2 * math.pi * 0.18))
        P["eyes"] = dict(open=kv(t, [(0, 0.50), (1.0, 0.18)]), slant=-0.15)
        sounds.append(("thud", min(0.8, seconds * 0.3), cx))
    P["strings"] = strings_after(t, lambda tt: (0.0, 0.3 * math.sin(tt * 1.7)))
    return {"P": P, "between": "desk", "state": state, "sounds": sounds}


W_PHONE = F.W * 0.63


# --- his anger at the desk (the test clip_anger: an error, again, again; he slams it; then the mess, and regret) ---------
ANGER = ("frustrated", "rage", "regret")
SLAM = 1.55   # s into the rage's shot


def _anger(ctx, t, seconds, name):
    place, m = ctx["place"], ctx["mark"]
    S, cx, top = place.S, m["x"], place.TOP
    kb = [V(cx - 0.70 * S, top + 0.16 * S), V(cx + 0.25 * S, top + 0.17 * S)]
    state = {"computer": True, "anger": True}
    own = ctx.get("eyes") not in R.EXPR
    sounds, after = [], []
    P = _base(ctx, t, seconds, ground=False, head_turn=-0.25, vein_side=1)
    P.update(_face(ctx, "normal"))
    vein = 0.9 + 0.15 * math.sin(t * 16)
    if name == "frustrated":   # typing harder and harder, the error popping up again
        errors = [0.9 + 1.5 * k for k in range(int(seconds / 1.5) + 1)]
        err = max((pulse(t, e, 0.03, 0.35) for e in errors), default=0.0)
        n = sum(1 for e in errors if t >= e)
        hard = 1.0 + 1.5 * min(n, 2)
        tap = [V(0, -0.05 * S * hard * max(0.0, math.sin(t * (14 + 6 * hard) + ph))) for ph in (0.0, 1.9)]
        if own:
            P["eyes"] = (dict(open=0.50, look=(-0.7, 0.2)) if n == 0 else dict(open=0.36, slant=0.30, look=(-0.7, 0.1))
                         if n < 2 else dict(open=0.60, slant=0.85, look=(-0.6, 0.0)))
        P.update(tilt=0.06 * err, raise_=0.45 * min(1.0, n / 2), vein=vein * (n >= 2),
                 breathe=math.sin(t * 2 * math.pi * (0.35 + 0.3 * min(n, 2))) * 0.8, arms=[kb[0] + tap[0], kb[1] + tap[1]],
                 elbows=[(-0.8, 1.0), (0.5, 1.0)], hands=("mitten", "mitten"))
        state.update(error=err, red_edge=0.35 * clamp((n - 1) / 2))
        after.append(_puffs(P, t, [errors[1] + 0.2 + 0.6 * k for k in range(int(seconds / 0.6))] if len(errors) > 1 else [], S))
        sounds += [("keys", 0.0, cx, seconds)] + [("error", e, cx - 1.5 * S) for e in errors if e < seconds]
    elif name == "rage":       # fists up, down on the desk: the mug tips and spills, the papers fly
        raised = kv(t, [(0.9, 0.0), (SLAM - 0.10, 1.0, "out"), (SLAM - 0.05, 1.0), (SLAM, 0.0, "in")])
        hit = pulse(t, SLAM, 0.02, 0.25)
        if own:
            P["eyes"] = dict(open=0.60, slant=0.85, look=(-0.6, 0.0)) if t < 4.2 else dict(open=0.62, look=(0.8, 0.9),
                                                                                       pupils=True)
        sk = R.skeleton(P)
        sh = sk["sh"]
        fists = [sh[0] + V(-0.45 * S, -1.40 * S), sh[1] + V(0.45 * S, -1.40 * S)]
        desk_f = [V(cx - 0.80 * S, top + 0.18 * S), V(cx + 0.65 * S, top + 0.20 * S)]
        arms = []
        for i in (0, 1):
            p = kb[i] + V(0, -0.05 * S * 4 * max(0.0, math.sin(t * 38 + 1.9 * i))) * (t < 0.9)
            u = kv(t, [(0.95, 0.0), (SLAM - 0.10, 1.0, "out")])
            p = kb[i] * (1 - u) + fists[i] * u if u > 0 else p
            if t >= SLAM - 0.05:
                p = fists[i] + (desk_f[i] - fists[i]) * kv(t, [(SLAM - 0.05, 0.0), (SLAM, 1.0, "in")])
            arms.append(p)
        hot = kv(t, [(0, 0.45), (SLAM, 1.0), (3.6, 1.0), (4.6, 0.2)])
        P.update(head=(0.0, -0.05 * pulse(t, SLAM, 0.03, 0.4)), raise_=0.45 * kv(t, [(0, 0.6), (1.0, 1.0), (3.2, 1.0), (4.4, 0.0)])
                 + 0.2 * raised, vein=vein * kv(t, [(0, 1.0), (4.0, 1.0), (4.8, 0.0)]),
                 breathe=math.sin(t * 2 * math.pi * (1.4 if t >= SLAM else 0.7)) * 1.2, arms=arms,
                 elbows=[(-0.8, 1.0), (0.5, 1.0)], hands=("curl", "curl"),
                 strings=strings_after(t, lambda tt: (0.0, 0.6 * kv(tt, [(SLAM - 0.10, 0.0), (SLAM, 1.0, "in"), (SLAM + 0.4, 0.0)]))))
        state.update(hit=hit, since_slam=t - SLAM if t >= SLAM else None, red_edge=0.8 * hot,
                     error=pulse(t, 0.25, 0.03, 0.35),
                     shake=14 * math.exp(-(t - SLAM) * 8) if t >= SLAM else 0.0)
        after.append(_puffs(P, t, [0.15, 0.65, 1.1, SLAM + 0.3, SLAM + 0.8, SLAM + 1.3], S))
        for i, fx in enumerate(desk_f):
            after.append(lambda cv, fx=fx, i=i: F.impact(cv, fx + V(0, 0.05 * S), 0.35 * S, t - SLAM, 7 + i, burst=False))
        sounds += [("keys", 0.0, cx, 0.9), ("error", 0.25, cx - 1.5 * S), ("whoosh", SLAM - 0.35, cx), ("slam", SLAM, cx),
                   ("spill", SLAM + 0.28, cx + 1.5 * S)]
    else:                      # regret: the mess, then his face in his hand
        u = 1.2 + t   # (s since the slam: the spill still spreading)
        facepalm = kv(t, [(1.2, 0.0), (1.8, 1.0)])
        if own:
            P["eyes"] = dict(open=0.62, look=(0.8, 0.9), pupils=True) if t < 0.9 else dict(open=0.36, slant=-0.45, look=(0.6, 0.8))
        sk = R.skeleton(P)
        hd = sk["head"] + V(-0.05 * S, 0.12 * S) * facepalm
        desk_f = [V(cx - 0.80 * S, top + 0.18 * S), V(cx + 0.65 * S, top + 0.20 * S)]
        P.update(head=(-0.05 * facepalm, 0.12 * facepalm), tilt=-0.10 * facepalm, raise_=-0.25 * kv(t, [(0.6, 0.0), (1.6, 1.0)]),
                 slump=0.25 * kv(t, [(0.6, 0.0), (1.4, 1.0)]), breathe=math.sin(t * 2 * math.pi * 0.35) * 0.6,
                 arms=[desk_f[0] * (1 - facepalm) + (hd + V(-0.20 * S, 0.12 * S)) * facepalm, desk_f[1]],
                 elbows=[(-0.8, 1.0), (0.5, 1.0)], hands=("fingers" if facepalm > 0.5 else "curl", "curl"),
                 vein=vein * kv(t, [(0.0, 0.6), (0.6, 0.0)]))
        state.update(since_slam=u, red_edge=0.35 * kv(t, [(0, 1.0), (1.4, 0.0)]))
        after.append(_puffs(P, t, [0.1], S))
    if "strings" not in P:
        P["strings"] = strings_after(t, lambda tt: (0.0, 0.3 * math.sin(tt * 1.7)))
    return {"P": P, "between": "desk", "state": state, "sounds": sounds, "after": after}


def _puffs(P, t, times, S):
    def draw(cv):
        hd = R.skeleton(P)["head"]
        for t0 in times:
            F.puff(cv, hd + V(0.40 * S, -0.95 * S), t - t0, 0.20 * S, 0.9)
    return draw


# --- the urge at his desk (the test clip_urge: the habit's pull, a struggle; given in to, or, after his transformation,
# refused) --------------------------------------------------------------------------------------------------------------------
URGE = ("pulled", "gives_in", "resists")
STRAIN = dict(open=0.16, slant=0.55)


def _urge(ctx, t, seconds, name):
    place, m = ctx["place"], ctx["mark"]
    S, cx, top = place.S, m["x"], place.TOP
    phone_rest = place.habit_at
    rest = [V(cx - 0.62 * S, top + 0.18 * S), V(cx + 0.55 * S, top + 0.20 * S)]
    holdp = V(cx + 0.55 * S, top - 0.55 * S)
    state, sounds = {}, []
    P = _base(ctx, t, seconds, ground=False, mark_col=R.hexc("#C8CDD5"), sweat_side=-1)
    P.update(_face(ctx, "normal"))
    own_eyes = ctx.get("eyes") not in R.EXPR
    r_tgt, l_tgt, hands = rest[1], rest[0], ("mitten", "mitten")
    if name == "pulled":   # the clip's 3.6-6.4 s: its buzz, the thread round his wrist, his hand dragged to the phone,
        u = 3.6 + t        # the other hand gripping it back, shaking (held at its worst for a longer shot)
        ue = min(u, 6.4)
        grab = kv(ue, [(4.1, 0.0), (4.4, 1.0)])
        pull = (0.55 * F.ease((ue - 4.0) / 2.4) + 0.07 * math.sin(2 * math.pi * 1.3 * (u - 4.0))) if u >= 4.0 else 0.0
        shake = math.sin(2 * math.pi * 3.2 * u) if u >= 4.0 else 0.0
        trem = V(0.025 * S * math.sin(u * 47), 0.02 * S * math.cos(u * 39)) * (u >= 4.0)
        if own_eyes:
            P["eyes"] = STRAIN if u >= 4.0 else dict(open=0.55, look=(0.9, 0.6))
        P.update(head=(0.04 * shake, 0.0), tilt=0.05 * shake, raise_=0.30 * kv(u, [(3.8, 0.0), (4.3, 1.0)]),
                 breathe=math.sin(u * 2 * math.pi * 0.7) * 0.7, sweat=1.0, spiral=1.0, spiral_t=u,
                 strings=strings_after(u, lambda tt: (0.04 * (math.sin(2 * math.pi * 3.2 * tt) if 4 <= tt else 0), 0.0)))
        r_tgt = rest[1] + (phone_rest + V(0.0, -0.10 * S) - rest[1]) * pull + trem
        l_tgt = rest[0] * (1 - grab) + (r_tgt + V(-0.30 * S, 0.04 * S)) * grab
        hands = ("curl" if grab > 0.5 else "mitten", "mitten")   # (a fist gripping his wrist: the clip's spread
        buzz = pulse(u, 3.9, 0.02, 0.45)                          # fingers read as a skeleton's on the dark desk)
        state.update(phone="red", phone_buzz=buzz, pull=clamp((u - 4.0) / 0.3), lean_in=kv(u, [(4.0, 0.0), (6.4, 1.0)]),
                     phone_glow=0.25 + 0.55 * min(1.0, buzz) + 0.35 * kv(u, [(4.0, 0.0), (6.4, 1.0)]))
        sounds += [("buzz", 0.28, phone_rest[0]), ("thread", 0.40, phone_rest[0], max(0.5, seconds - 0.4))]
    elif name == "gives_in":   # the clip's 6.45-8.3 s: he snaps it up, holds it, its red light on him, the lamp goes
        u = min(6.45 + t, 8.3)  # out, his streak's crosses vanish one by one
        snap = kv(u, [(6.5, 0.0), (6.75, 1.0, "out")])
        held = kv(u, [(6.9, 0.0), (7.2, 1.0)])
        if own_eyes:
            P["eyes"] = (dict(open=0.36, slant=-0.10, look=(0.8, 0.5), pupils=True) if u >= 7.4 else
                         dict(open=0.62, look=(0.8, 0.6), pupils=True))
        P.update(head=(0.05 * held, 0.0), tilt=0.06 * held, slump=0.15 * kv(u, [(7.3, 0.0), (8.0, 1.0)]),
                 raise_=0.30 * kv(u, [(6.5, 1.0), (6.9, 0.0)]), breathe=math.sin((6.45 + t) * 2 * math.pi * 0.7) * 0.7,
                 sweat=1.0, spiral=kv(u, [(6.4, 1.0), (6.8, 0.0)]), spiral_t=u)
        if held > 0.3:
            P["rim"] = [(R.hexc("#FF4A6A"), math.pi * 0.20, math.pi * 0.80)]
        r_tgt = rest[1] * (1 - snap) + (phone_rest + V(-0.05 * S, -0.10 * S)) * snap
        r_tgt = r_tgt * (1 - held) + (holdp + V(0.02 * S, 0.30 * S)) * held
        hands = ("mitten", "curl" if held > 0.3 or snap > 0.5 else "mitten")
        state.update(phone="held" if held >= 0.5 else "red", phone_glow=0.6, hold_at=holdp,
                     dark=kv(u, [(6.9, 0.0), (7.2, 1.0)]), streak_t=(u - 7.3) if u >= 7.3 else None,
                     grin=kv(u, [(7.3, 0.0), (7.5, 1.0)]))
        sounds += [("grab", 0.18, phone_rest[0]), ("heart", 0.95, cx), ("heart", 1.55, cx)]
    else:   # resists (after his transformation: the urge again, refused): the thread tugs while it whispers (k s: until
        k = ctx.get("refuse_at") or max(1.1, min(2.6, seconds - 3.6))   # its whisper's read), his eyes harden, he pulls
        straining = t < k   # free, looks it in the eye ("Not today."), turns the phone face down, and it burns away
        pull = (0.30 * F.ease(t / 0.8) + 0.05 * math.sin(2 * math.pi * 1.3 * t)) if straining else 0.0
        trem = V(0.025 * S * math.sin(t * 47), 0.02 * S * math.cos(t * 39)) * straining
        shake = math.sin(2 * math.pi * 3.2 * t) if straining else 0.0
        faces = kv(t, [(k + 0.20, 0.0), (k + 0.50, 1.0, "out"), (k + 2.20, 1.0), (k + 2.60, 0.0)])   # (at it, behind him)
        if own_eyes:
            P["eyes"] = (STRAIN if t < k - 0.2 else dict(open=0.50, slant=0.40) if t < k else
                         dict(open=0.46, slant=0.32, look=(0.7 * faces, -0.25 * faces)) if t < k + 2.4 else
                         dict(open=0.56))
        P.update(head=(0.04 * shake, -0.05 * pulse(t, k, 0.03, 0.3)), tilt=0.05 * shake, head_turn=0.45 * faces,
                 raise_=0.30 * kv(t, [(0, 0.0), (0.5, 1.0), (k, 1.0), (k + 0.3, 0.0)]),
                 breathe=math.sin(t * 2 * math.pi * (0.7 if t < k + 0.4 else 0.3)) * 0.7,
                 sweat=kv(t, [(0, 1.0), (k + 1.4, 1.0), (k + 2.1, 0.0)]),
                 spiral=kv(t, [(0, 1.0), (k, 1.0), (k + 0.4, 0.0)]), spiral_t=t)
        if straining:
            r_tgt = rest[1] + (phone_rest + V(0.0, -0.10 * S) - rest[1]) * pull + trem
        else:   # back to him, then over to the phone to turn it face down, then back
            flip = phone_rest + V(-0.05 * S, -0.12 * S)
            at_k = rest[1] + (phone_rest + V(0.0, -0.10 * S) - rest[1]) * 0.30
            r_tgt = track(t, [(k, "tug"), (k + 0.15, "rest", "out"), (k + 0.28, "rest"), (k + 0.52, "flip"),
                              (k + 0.62, "flip"), (k + 0.95, "rest")], {"tug": at_k, "rest": rest[1], "flip": flip})
        hands = ("mitten", "curl" if k + 0.35 <= t < k + 0.65 else "mitten")
        state.update(phone="red" if t < k + 0.55 else "dark",
                     phone_glow=0.45 * (1 - kv(t, [(k + 0.1, 0.0), (k + 0.55, 1.0)])),
                     pull=clamp(t / 0.3) if straining else 0.0, snap_t=k, lean_in=kv(t, [(0, 0.0), (0.8, 0.6)]))
        sounds += [("thread", 0.05, phone_rest[0], k - 0.05), ("snap", k + 0.04, (phone_rest[0] + cx) / 2),
                   ("phone_down", k + 0.56, phone_rest[0])]   # (its burning: the film's, where it stands)
    P.update(arms=[l_tgt, r_tgt], elbows=[(-0.5, 1.0), (0.5, 1.0)], hands=hands)
    return {"P": P, "between": "desk", "state": state, "sounds": sounds}


# --- on the bed's edge (the test clip_cry) -------------------------------------------------------------------------------
def _bed(ctx, t, seconds, name):
    place, m = ctx["place"], ctx["mark"]
    S = place.S
    seed = int(ctx.get("seed", 2))
    rng = np.random.default_rng(seed + 31)
    sobs = []
    at = 0.30
    while at < seconds + 1:
        sobs.append((at, float(rng.uniform(0.6, 1.2))))
        at += float(rng.uniform(0.45, 0.85))
    sob = sum(am * pulse(t, s, 0.07, 0.45) for s, am in sobs) if name in ("crying", "head_in_hands", "wipe_tears") else 0.0
    P = _base(ctx, t, seconds, legs_mode="sit", knees=0.04, seed=2, tear_t=t)
    P.update(_face(ctx, "sad"))
    state = {"phone_lit": ctx.get("phone_lit", 0.0)}
    sounds = []
    if name == "sit_idle":   # (calm: breathing, his eyes leading his head a little, as at the desk)
        u = t / max(seconds, 1e-6)
        lx = kv(u, [(0, 0.0), (0.20, 0.0), (0.30, -0.8), (0.48, -0.8), (0.58, 0.8), (0.74, 0.8), (0.84, 0.0)])
        P.update(_face(ctx, "normal"))
        P.update(look=(lx, 0.0), head=(0.06 * lx, 0.04), tilt=0.04 * lx, slump=0.10, tears=0.0)
        keys0, keys1, hands = [(0, "knee")], [(0, "knee")], ("mitten", "mitten")
    elif name == "sit_sad":
        P.update(head=(0.0, 0.30), tilt=0.05, slump=0.45, raise_=-0.30, look=(0.0, 0.6))
        keys0, keys1, hands = [(0, "lap")], [(0, "lap")], ("mitten", "mitten")
    elif name == "crying":
        P.update(expr="sob" if ctx.get("eyes") not in R.EXPR else P["expr"], tears=(1.0, 1.0),
                 head=(0.0, 0.30 + 0.05 * sob), tilt=0.05, slump=0.45, raise_=-0.30 + 0.55 * sob)
        if ctx.get("eyes") in R.EXPR and P["expr"] not in ("crying", "sob"):
            P["eyes"] = {**R.EXPR[P["expr"]], "wet": 1.0}
        keys0, keys1, hands = [(0, "lap")], [(0, "lap")], ("mitten", "mitten")
        sounds += [("sob", s, m["x"]) for s, am in sobs if s < seconds and am > 0.9]
    elif name == "head_in_hands":
        shake = 0.012 * math.sin(t * 2 * math.pi * 6.5) * kv(t, [(0, 0.0), (0.6, 1.0)])
        P.update(expr="sob", tears=(1.0, 1.0), head=(0.0, kv(t, [(0, 0.30), (0.7, 0.62)]) + 0.05 * sob),
                 tilt=shake * 3, slump=kv(t, [(0, 0.45), (0.7, 0.80)]), raise_=-0.30 + 0.55 * sob + shake * 4)
        keys0, keys1 = [(0, "lap"), (0.65, "face")], [(0, "lap"), (0.75, "face")]
        hands = ("fingers", "fingers") if t > 0.3 else ("mitten", "mitten")
        sounds += [("sob", s, m["x"]) for s, am in sobs if 0.5 < s < seconds and am > 1.0]
    else:   # wipe_tears: the sleeve across the eyes, then a look up
        P.update(expr="crying", tears=(1.0, kv(t, [(0, 1.0), (0.2, 0.0), (0.5, 0.0), (2.4, 1.0)])),
                 head=(0.05, kv(t, [(0, 0.04), (1.2, 0.08), (2.0, 0.14)])), head_turn=kv(t, [(0, 0.32), (1.6, 0.14)]),
                 tilt=0.10, slump=0.25)
        P["eyes"] = dict(open=0.46, open_r=0.10, look=(0.5, -0.1)) if t < 0.55 else dict(look=(0.8, -0.25))
        keys0, keys1 = [(0, "knee")], [(0, "knee"), (0.25, "under"), (0.65, "across"), (1.1, "knee")]
        hands = ("mitten", "curl" if 0.15 <= t < 0.85 else "mitten")
        sounds.append(("sniffle", 0.35, m["x"]))
    sk = R.skeleton(P)
    hd, pel = sk["head"], sk["pelvis"]
    sd = (-1, 1)
    eye = [hd + R.rot(V(sd[i] * 0.36 * S, 0.24 * S), P.get("tilt", 0.0)) for i in (0, 1)]
    tab = [dict(lap=pel + V(sd[i] * 0.16 * S, 0.06 * S), face=eye[i] + V(sd[i] * 0.02 * S, 0.30 * S),
                knee=pel + V(sd[i] * 0.42 * S, 0.12 * S)) for i in (0, 1)]
    tab[1].update(under=eye[1] + V(0.22 * S, 0.06 * S), across=eye[1] + V(0.52 * S, -0.02 * S))
    P.update(arms=[track(t, keys0, tab[0]), track(t, keys1, tab[1])], hands=hands,
             elbows=[(-0.5, 1.0), (1.0, 0.6) if name == "wipe_tears" else (0.5, 1.0)],
             strings=strings_after(t, lambda tt: (0.0, 0.3 * sum(am * pulse(tt, s, 0.07, 0.45) for s, am in sobs))))
    return {"P": P, "between": None, "state": state, "sounds": sounds}


# --- standing -----------------------------------------------------------------------------------------------------------
def _stand(ctx, t, seconds, name):
    u = t / max(seconds, 1e-6)
    lx = kv(u, [(0, 0.0), (0.25, 0.0), (0.33, -0.8), (0.50, -0.8), (0.58, 0.8), (0.74, 0.8), (0.82, 0.0)])
    if ctx.get("other_head") is not None:   # (with someone: turned to them, small nods as they talk)
        f = ctx.get("f", 1)
        nod = 0.05 * max(0.0, math.sin(t * 2 * math.pi * 0.45 + int(ctx.get("seed", 1)))) ** 3
        P = _base(ctx, t, seconds, ground=True, legs_mode="stand", turn=0.40 * f, head_turn=0.50 * f, look=(0.35 * f, 0.0),
                  head=(0.0, nod))
    else:
        P = _base(ctx, t, seconds, ground=True, legs_mode="stand", look=(lx, 0.0), head=(0.06 * lx, 0.0), tilt=0.04 * lx)
    P.update(_face(ctx, "normal"))
    return {"P": P, "between": None, "state": {}, "sounds": []}


# --- walking (the test clip_bullied's stride: planted feet, the pelvis riding between them, arms swinging) -------------
WALKS = ("walk_in", "walk_out", "walk_across")


def way_of(action, mark, dirn=None) -> int:
    """Which way someone goes across the picture in an action: 1 to the right, -1 to the left, 0 not at all."""
    if action in ("stairs_run", "stairs_stuck", "run"):
        return 1
    if action not in WALKS:
        return 0
    near_left = mark["x"] < F.W * 0.5   # (in from the nearer edge; out by the nearer edge)
    return int(dirn or ((1 if near_left else -1) if action != "walk_out" else (-1 if near_left else 1)))


def _walk(ctx, t, seconds, name):
    place, m = ctx["place"], ctx["mark"]
    S, x, ground = place.S, m["x"], m["y"]
    dirn = way_of(name, m, ctx.get("dir"))
    reach = F.W * 0.32
    if name == "walk_in":      # in from the side to the mark, then standing
        walks = [(x - dirn * reach, x, 0.0, max(1.2, min(OW.WALK_IN, seconds * 0.8)), dirn)]
    elif name == "walk_out":   # from the mark out past the frame's edge
        far = F.W * (0.40 if ctx.get("upright") else 0.62)
        start = max(min(0.4, seconds * 0.1), min(float(ctx.get("words_end") or 0.0) - 0.3, seconds - 1.0))   # (once his
        walks = [(x, x + dirn * far, start, max(start + 1.5, min(seconds, start + 3.8)), dirn)]   # words are read, 12-02)
    else:                      # across the whole frame
        far = F.W * (0.30 if ctx.get("words_end") else 0.60)   # (with words: in the picture all the way)
        walks = [(F.W * 0.5 - dirn * far, F.W * 0.5 + dirn * far, 0.0, max(2.0, seconds), dirn)]
    key = (round(x), round(ground), round(S), tuple(walks))
    walker = _WALKERS.get(key) or _WALKERS.setdefault(key, F.Walker(walks[0][0], S, ground, 0.45, walks))
    w = walker.at(t)
    moving = any(a <= t < b for sd, a, b, xa, xb in walker.steps)
    P = _base(ctx, t, seconds, legs_mode="feet", feet=w["feet"], foot_rot=w["foot_rot"], x=w["x"], y=w["y"],
              turn=dirn * (0.45 if moving else 0.25), head_turn=dirn * (0.55 if moving else 0.30))
    P.update(_face(ctx, "normal"))
    sk = R.skeleton(P)
    P["arms"] = walker.swing(t, sk["sh"], dirn) if moving else None
    P["strings"] = strings_after(t, lambda tt: (walker.at(tt)["x"] / S * 0.15, 0.0))
    sounds = [("step", b, xb) for sd, a, b, xa, xb in walker.steps if b <= seconds]
    return {"P": P, "between": None, "state": {}, "sounds": sounds}


_WALKERS: dict = {}


# --- running (the test clip_run: a jog that picks up pace, the street moving past him) ------------------------------------
class _Run:
    """The clip's stride timing: its length in time (a jog, then faster), how far he has gone, where each foot lands."""

    def __init__(self, S):
        self.S = S
        self.grid = np.arange(-1.0, 11.0, 0.001)
        T = np.array([self.T_of(x) for x in self.grid])
        phase = np.cumsum(1.0 / T) * 0.001
        self.phase = phase - float(np.interp(0.0, self.grid, phase))
        self.dist = np.cumsum(1.20 * np.array([self.A_of(x) for x in self.grid]) * S / (F.SUP * T)) * 0.001
        self.contacts = [(self.grid[k], leg) for leg, sh_ in ((0, 0.0), (1, 0.5)) for k in range(1, len(self.grid))
                         if math.floor(self.phase[k] + sh_) > math.floor(self.phase[k - 1] + sh_)]

    @staticmethod
    def T_of(t):
        return kv(t, [(0, 0.74), (4.5, 0.74), (5.6, 0.60)])

    @staticmethod
    def A_of(t):
        return kv(t, [(0, 1.0), (4.5, 1.0), (5.6, 1.15)])

    @staticmethod
    def Ah_of(t):
        return kv(t, [(0, 0.90), (4.5, 0.90), (5.6, 1.12)])

    @staticmethod
    def xoff(t):   # (the camera lags a little when he speeds up, then catches him)
        return 0.045 * F.W * kv(t, [(4.4, 0.0), (5.5, 1.0), (7.6, 0.0)])

    def ph(self, t):
        return float(np.interp(t, self.grid, self.phase))

    def scroll(self, t):
        return float(np.interp(t, self.grid, self.dist)) - self.xoff(t)

    def body(self, t, x_base, ground):
        S, f = self.S, 1.0
        ya = ground - 0.36 * S
        p0 = self.ph(t)
        px, A, Ah = x_base + self.xoff(t), self.A_of(t), self.Ah_of(t)

        def pelvis_y(tt):
            return ya - 1.80 * S - 0.07 * math.cos(2 * math.pi * 2 * (self.ph(tt) - 0.43)) * self.Ah_of(tt) * S

        def lean(tt):
            return kv(tt, [(0, 0.12), (4.5, 0.12), (5.4, 0.20)]) + 0.015 * math.sin(2 * math.pi * 2 * self.ph(tt))

        turn = 1.0 + 0.05 * math.sin(2 * math.pi * p0)
        cb = math.cos(turn * 0.62)
        feet, tilts = [], []
        for side, phx in ((-1, p0), (1, p0 + 0.5)):
            fx, fh = F.foot_path(phx)
            feet.append(V(px + 0.40 * side * cb * S + f * fx * A * S, ya - fh * Ah * S))
            tilts.append(f * kv(phx % 1.0, F.FOOT_TILT))
        fast = kv(t, [(4.5, 0.0), (5.4, 1.0)])
        if 1.3 <= t < 1.45 or 3.9 <= t < 4.05 or 7.2 <= t < 7.35:
            eyes = dict(open=0.06)
        else:
            eyes = dict(open=0.50 - 0.06 * fast, slant=0.12 + 0.26 * fast)
        s0, s1 = strings_after(t, lambda tt: (2.0 * lean(tt), pelvis_y(tt) / S))
        return dict(x=px, y=pelvis_y(t), S=S, seed=1, lw=7.0, legs_mode="feet", feet=feet, foot_rot=tilts,
                    turn=turn, head_turn=1.0, lean=lean(t), raise_=0.10, expr="normal", eyes=eyes,
                    head=(-0.07 * kv(t, [(4.4, 0.0), (4.9, 1.0), (5.7, 0.0)]), 0.45 * (pelvis_y(t - 0.07) - pelvis_y(t)) / S),
                    strings=(s0 + 0.28 * f, s1 + 0.28 * f), sweat=kv(t, [(6.8, 0.0), (7.3, 1.0)]), sweat_side=-1,
                    rim=[(R.WARM, -math.pi * 0.40, math.pi * 0.22), (R.COOL, math.pi * 0.62, math.pi * 1.25)])


_RUNS: dict = {}


def _run(ctx, t, seconds, name):
    place, m = ctx["place"], ctx["mark"]
    S, x_base, ground = place.S, m["x"], m["y"]
    run = _RUNS.get(S) or _RUNS.setdefault(S, _Run(S))
    P = run.body(t, x_base, ground)
    P.update({k: v for k, v in (ctx.get("look") or {}).items()})
    sk = R.skeleton(P)
    sh = sk["sh"]
    aamp = kv(t, [(0, 0.45), (4.5, 0.45), (5.6, 0.60)])
    arms = []
    for i, phx in ((0, run.ph(t) + 0.5), (1, run.ph(t))):   # each arm swings with the other leg
        al = -0.10 + aamp * math.cos(2 * math.pi * (phx - 0.95)) + P["lean"]
        be = 1.75 + 0.15 * math.cos(2 * math.pi * (phx - 0.95))
        el = sh[i] + V(math.sin(al), math.cos(al)) * S
        arms.append(el + V(math.sin(al + be), math.cos(al + be)) * 0.92 * S)
    P.update(arms=arms, elbows=[(-0.5, 1.0), (-0.5, 1.0)], hands=("curl", "curl"))
    s = run.scroll(t)

    def dust_and_breath(cv):
        for tc, leg in run.contacts:                       # a little dust where a foot lands
            age = t - tc
            if 0 <= age < 0.4:
                Pc = run.body(tc, x_base, ground)
                X = Pc["x"] + (0.40 * (-1 if leg == 0 else 1) * math.cos(0.62) + 0.50 * run.A_of(tc)) * S + run.scroll(tc)
                for dx in (-0.18, 0.12):
                    c = V(X - s + dx * S - 0.3 * S * age, ground - 0.05 * S - 0.25 * S * age)
                    r = (0.08 + 0.22 * age) * S
                    cv.fill(R.ell(c[0], c[1], r, r * 0.7, 20), R.hexc("#8A8F9C"), 0.30 * (1 - age / 0.4))
        for tc, leg in run.contacts:                       # his breath in the cold air
            age = t - tc
            if leg == 0 and 0 <= age < 0.45:
                hc = R.skeleton(run.body(tc, x_base, ground))["head"]
                X = hc[0] + 1.08 * S + run.scroll(tc)
                c = V(X - s + 40 * age, hc[1] + 0.40 * S - 30 * age)
                for dx, dy, r in ((0.0, 0.0, 1.0), (0.10, -0.06, 0.7)):
                    rr = (0.07 + 0.22 * age) * S * r
                    cv.fill(R.ell(c[0] + dx * S, c[1] + dy * S, rr, rr * 0.8, 20), R.hexc("#EEF2F6"), 0.50 * (1 - age / 0.45))

    def motion(cv):
        fast = kv(t, [(5.0, 0.0), (5.6, 1.0)])
        if fast > 0:                                        # motion lines behind him, once he speeds up
            for k, yy in enumerate((sk["collar"][1] + 0.5 * S, sk["pelvis"][1] - 0.1 * S, sk["pelvis"][1] + 0.9 * S)):
                age = ((t + k * 0.15) % 0.45) / 0.45
                x0 = P["x"] - (1.35 + 1.1 * age) * S
                cv.stroke([(x0, yy), (x0 - 0.55 * (1 - age) * S, yy)], R.WHITE, 4.0, alpha=0.38 * fast * (1 - age),
                          taper=0.5, wobble=0.0)

    sounds = [("run_step", tc, x_base) for tc, leg in run.contacts if 0 <= tc < seconds]
    return {"P": P, "between": None, "state": {"scroll": s}, "sounds": sounds, "before": [dust_and_breath],
            "after": [motion], "contact": (P["x"] + 0.1 * S, ground + 3, 1.25 * S, 0.35)}


# --- training (the test clip_gym: curls, the press with its dip, the flex) ----------------------------------------------
GYM = ("curls", "press", "flex")


def _gym(ctx, t, seconds, name):
    place = ctx["place"]
    S = place.S
    sd = (-1, 1)
    if name == "curls":   # one arm, then the other, about a second each
        cu = [0.0, 0.0]
        for j in range(int(seconds / 1.1) + 2):
            t0 = 0.35 + j * 1.1
            cu[j % 2] = max(cu[j % 2], kv(t, [(t0, 0.0), (t0 + 0.45, 1.0, "out"), (t0 + 0.62, 1.0), (t0 + 1.08, 0.0)]))
        pa = dp = 0.0
    elif name == "press":   # both over his head, a knee dip before each (anticipation)
        cu = [0.0, 0.0]
        starts = [0.45 + j * 1.05 for j in range(int(seconds / 1.05) + 2)]
        pa = max(kv(t, [(t0, 0.0), (t0 + 0.42, 1.0, "out"), (t0 + 0.58, 1.0), (t0 + 0.98, 0.0)]) for t0 in starts)
        dp = max(kv(t, [(t0 - 0.28, 0.0), (t0 - 0.08, 1.0), (t0 + 0.16, 0.0)]) for t0 in starts)
    else:
        cu, pa, dp = [0.0, 0.0], 0.0, 0.0
    flexing = kv(t, [(0.0, 0.0), (0.55, 1.0)]) if name == "flex" else 0.0
    effort = max(cu[0], cu[1], pa)
    pump = flexing * (0.35 + 0.65 * max(pulse(t, 1.05, 0.08, 0.30), pulse(t, 1.55, 0.08, 0.30)))
    breathe = math.sin(t * 2 * math.pi * 0.55) * 0.9
    P = _base(ctx, t, seconds, sleeves="up", breathe=breathe,
              legs=((0.16 + 0.12 * dp, -0.05 - 0.12 * dp),) * 2, raise_=0.15 * pa - 0.05 * dp + 0.20 * flexing,
              head=(0.0, 0.03 * effort + 0.02 * dp), tilt=0.03 * (cu[1] - cu[0]) + 0.09 * flexing,
              head_turn=0.22 * flexing, rim_arm=(R.WARM, R.COOL), sweat=kv(t, [(0.0, 0.0), (1.2, 1.0)]),
              sweat_side=-1, pump=pump, hands=("dumbbell", "dumbbell") if name != "flex" else ("curl", "curl"),
              strings=strings_after(t, lambda tt: (0.0, 0.5 * dp + 0.25 * pa)))
    face = _face(ctx, "determined")
    if name == "flex":
        face.update(expr="happy", eyes=dict(look=(0.55, -0.35))) if ctx.get("eyes") not in R.EXPR else None
    elif effort > 0.72 and ctx.get("eyes") not in R.EXPR:
        face["expr"] = "effort"
    P.update(face)
    sk = R.skeleton(P)
    sh = sk["sh"]
    E = [sh[i] + V(sd[i] * 0.20 * S, 0.98 * S) for i in (0, 1)]   # the elbow stays put through a curl

    def curl_w(i, a):
        ph = 0.28 + 2.36 * a
        return E[i] + V(sd[i] * math.sin(ph), math.cos(ph)) * 0.92 * S

    if name == "curls":
        arms, prefs = [curl_w(i, cu[i]) for i in (0, 1)], [(sd[i] * 0.2, 1.0) for i in (0, 1)]
    elif name == "press":
        pb = [sh[i] + V(sd[i] * 0.66 * S, -0.25 * S) for i in (0, 1)]
        pt = [sh[i] + V(sd[i] * 0.42 * S, -1.86 * S) for i in (0, 1)]
        arms = [pb[i] + (pt[i] - pb[i]) * pa for i in (0, 1)]
        prefs = [(sd[i] * 1.0, 0.8) for i in (0, 1)]
    else:
        flexw = sh[1] + V(1.05 * S, -0.80 * S) + V(0, 0.06 * S) * pump
        rest = curl_w(1, 0.0)
        arms = [curl_w(0, 0.0), rest + (flexw - rest) * flexing]
        prefs = [(sd[0] * 0.2, 1.0), (1.0, 0.8 - 0.45 * flexing)]
    P.update(arms=arms, elbows=prefs)
    after = []
    if name == "flex" and t > 0.9:   # the shine on his arm
        peak = sh[1] + V(0.55 * S, -0.36 * S)

        def shine(cv, peak=peak):
            for dx, dy, r, ph in ((0.0, 0.0, 0.30, 0.0), (0.32, -0.24, 0.16, 1.7), (-0.22, -0.32, 0.11, 3.1)):
                tw = 0.6 + 0.4 * math.sin((t - 0.9) * 7 + ph)
                F.sparkle(cv, peak + V(dx, dy) * S, r * S * tw * F.ease((t - 0.9) / 0.2), R.WHITE, 0.95)
        after.append(shine)
    for t0 in [1.6 + 2.3 * j for j in range(int(seconds / 2.3) + 1)] if name != "flex" else []:   # sweat flicked off
        age = t - t0
        if 0 <= age < 0.6:
            def drop(cv, age=age):
                p0 = R.skeleton(P)["head"] + V(-0.97 * S, -0.25 * S)
                vel = V(-300, -280)
                p = p0 + vel * age + V(0, 1700) * age * age / 2
                cv.fill(F.drop_shape(p, 0.045 * S, vel + V(0, 1700) * age), R.TEAR, 1 - age / 0.6)
            after.append(drop)
    return {"P": P, "between": None, "state": {}, "sounds": [], "after": after}


# --- lying in his bed (the test clips late night and snooze) --------------------------------------------------------------
BED = ("scrolling", "lying_awake", "asleep", "snoozing", "oversleeping", "hides")


def _bed_lying(ctx, t, seconds, name):
    """Him in his bed, seen from its side: his head on the pillow, his arms out from under the blanket, his phone; drawn
    whole here (his "draw"), the blanket over him."""
    place = ctx["place"]
    S, lw, W, H = place.S, 7.5, F.W, F.H
    head0 = place.head0
    seed = int(ctx.get("seed", 1))
    own = ctx.get("eyes") not in R.EXPR
    state, sounds = {}, []
    sh_near, sh_far = head0 + V(-0.095 * W, 0.138 * H), head0 + V(-0.055 * W, 0.130 * H)
    pc_hold, pc_drop = head0 + V(-0.15 * W, -0.03 * H), head0 + V(-0.21 * W, 0.098 * H)
    P = dict(S=S, lw=lw, seed=3, expr="normal", tilt=-0.30, head_turn=-0.60, blink=blinks(t, _blink_times(seconds + 1, seed)),
             mark_col=hexc("#9AA4B2"), tear_t=t, spiral_t=t)
    P.update(ctx.get("look") or {})
    P.update(_face(ctx, "normal"))
    phone, cover, jolt, arm_out, bright, red = False, 0.0, 0.0, None, 0.0, 0.0
    drop, flick = 0.0, 0.0
    if name in ("scrolling", "lying_awake"):
        rng = np.random.default_rng(seed + 5)
        flicks, at = [], 0.4
        while at < seconds + 1 and name == "scrolling":
            flicks.append(at)
            at += float(rng.uniform(0.35, 0.65))
        flick = sum(pulse(t, tf, 0.04, 0.14) for tf in flicks)
        drop = kv(t, [(0, 0.0), (0.2, 0.0), (0.75, 1.0, "in")]) if name == "lying_awake" else 0.0
        bright = (0.85 + 0.25 * flick + 0.05 * math.sin(t * 23)) * (1 - kv(t, [(0.3, 0.0), (0.65, 1.0)]) * (name == "lying_awake"))
        tempted = ctx.get("shadow") in ("watch", "whisper", "grin")   # (its light turns red as the shadow wins)
        red = (kv(t, [(0.3, 0.0), (2.0, 1.0)]) if not ctx.get("shadow_before") else 1.0) if tempted else 0.0
        if name == "scrolling":
            P.update(tilt=-0.30, head_turn=-0.60)
            if own:
                P["eyes"] = dict(open=0.34, slant=-0.08, pupils=True, look=(-0.95, -0.1))
        else:
            P.update(tilt=-0.30 + 0.10 * drop, head_turn=-0.60 + 0.45 * drop)
            if own:
                P["eyes"] = (dict(open=0.42, slant=-0.45, look=(0.3, -0.7)) if t > 0.8 else
                             dict(open=0.26, slant=-0.15, pupils=True, look=(-0.95, 0.0)))
            P["spiral"] = max(P.get("spiral", 0.0), kv(t, [(1.1, 0.0), (1.7, 1.0)]))
            if "tears" in (ctx.get("marks") or ()):
                P["tears"] = (0.0, kv(t, [(1.6, 0.0), (2.8, 1.0)]))
            sounds.append(("phone_down", 0.72, pc_drop[0]))
        phone = True
        head = head0 + V(-0.05 * S * kv(t, [(0.3, 0.0), (2.5, 1.0)]) * (1 - drop), 0.0)
    else:
        P.update(tilt=-0.28, head_turn=0.2)
        head = head0.copy()
        if name == "asleep":
            if own:
                P["eyes"] = dict(open=0.06, slant=-0.1)
        elif name == "snoozing":   # the alarm, the arm out onto it, asleep; it rings again
            ring = (0.0 <= t < 1.25) or (2.55 <= t < 3.25)
            out = max(kv(t, [(1.0, 0.0), (1.22, 1.0, "out"), (1.32, 1.0), (1.62, 0.0)]),
                      kv(t, [(3.0, 0.0), (3.2, 1.0, "out"), (3.28, 1.0), (3.55, 0.0)]))
            slap = max(pulse(t, 1.22, 0.04, 0.12), pulse(t, 3.20, 0.04, 0.12))
            arm_out = (out, slap)
            if own:
                P["eyes"] = dict(open=0.06, slant=-0.1)
            start = OW.clock_words(ctx.get("clock")) or "6:00"
            state.update(ring=1.0 if ring else 0.0, clock=start if t < 2.55 else OW.clock_plus(start, 10))
            sounds += [("alarm", 0.0, place.clock_at[0], 1.25), ("alarm", 2.55, place.clock_at[0], 0.68),
                       ("slap", 1.22, place.clock_at[0]), ("slap", 3.20, place.clock_at[0])]
        elif name == "oversleeping":   # the clock jumps, the sun crosses the wall; he wakes: too late
            u = 3.6 + t
            end = OW.clock_words(ctx.get("clock")) or "11:40"
            mins = [-320, -235, -130, 0]   # (the clip's 6:20, 7:45, 9:30, 11:40: how long before he wakes each is)
            jumps = [3.8, 4.3, 4.8, 5.4]
            k = sum(1 for j in jumps if u >= j)
            state.update(sun=kv(u, [(3.6, 0.0), (5.6, 1.0)]), clock=OW.clock_plus(end, mins[max(0, k - 1)] if k else -330),
                         dip=max([pulse(u, j, 0.02, 0.10) for j in jumps]))
            toss = kv(u, [(3.9, 0.0), (4.4, 1.0), (5.0, -0.6), (5.6, 0.0)])
            jolt = -0.10 * pulse(u, 6.65, 0.05, 0.35)
            P.update(tilt=-0.28 + 0.18 * toss, surprise=0.9 * pulse(u, 6.65, 0.06, 0.6), surprise_side=1,
                     rim=[(hexc("#FFD9A0"), math.pi * 0.75, math.pi * 1.30)] if state["sun"] > 0.6 else None)
            if own or u < 6.65:
                P["expr"] = "normal"
                P["eyes"] = (dict(open=1.0, round=True, pupils=True, look=(0.8, -0.1)) if 6.65 <= u < 7.6 else
                             dict(open=0.30, slant=-0.25) if u >= 7.6 else
                             dict(open=kv(u, [(6.0, 0.06), (6.6, 0.32)]), look=(0.8, -0.1)) if u >= 6.0 else
                             dict(open=0.06, slant=-0.1))
            sounds += [("tick", j - 3.6, place.clock_at[0]) for j in jumps] + [("heart", 6.75 - 3.6, head0[0])]
        else:   # hides: the blanket up over his head, a sigh from under it
            cover = kv(t, [(0.4, 0.0), (1.2, 1.0, "out")])
            state["sun"] = 1.0
            if own:
                P["eyes"] = dict(open=0.22, slant=-0.25)
            sounds.append(("rustle", 0.35, head0[0]))
    head = head + V(0.0, jolt * S)
    light = tuple(int(a + (b - a) * red) for a, b in zip(hexc("#BFE3F5"), hexc("#FF6A88")))
    if phone and bright > 0.05:
        P["rim"] = [(light, math.pi * 0.70, math.pi * 1.30)]
    ang = -0.12 + drop * 1.57
    pc = pc_hold * (1 - drop) + pc_drop * drop + V(0, -0.04 * S * flick * (1 - drop))
    if phone and drop < 0.5:   # (what a bubble keeps clear of: onehabit_film.in_the_way)
        P["held"] = [((float(pc[0]), float(pc[1])), 0.55 * S)]
    asleep = name in ("asleep", "snoozing") or (name == "oversleeping" and t < 2.4)

    def draw(cv):
        edge = [pc + R.rot(V(0.16 * S, -0.40 * S), ang), pc + R.rot(V(0.16 * S, 0.40 * S), ang)]
        if phone and bright > 0.02:   # the screen's light on the pillow and the wall behind him (his head stays black)
            cv.light([edge[0], edge[1], head + V(1.6 * S, 1.3 * S), head + V(1.6 * S, -1.4 * S)], light, 0.30 * bright, 45)
            cv.glow((edge[0][0] + edge[1][0]) / 2, (edge[0][1] + edge[1][1]) / 2, 0.40 * S, light, 0.30 * bright,
                    ry=0.65 * S)
        R.draw_head(cv, head, S, P, lw)
        if asleep:
            F.zmarks(cv, head + V(-0.4 * S, -0.9 * S), t, S, 0.9)
        hn = dn = None
        kind = "curl" if drop < 0.5 else "mitten"
        if phone:   # his arms, out from under the blanket to the phone
            held = 1 - drop
            near_t = ((pc + V(-0.02 * S, 0.62 * S) + V(0, -0.05 * S * flick)) * held
                      + (head0 + V(-0.18 * W, 0.118 * H)) * drop)
            far_t = (pc + V(0.28 * S, 0.30 * S)) * held + (head0 + V(-0.13 * W, 0.120 * H)) * drop
            F.arm_piece(cv, sh_far, far_t, (0.2, 1.0), 1, kind, S, lw, 7)
            hn, dn = F.arm_piece(cv, sh_near, near_t, (-0.5, 1.0), -1, kind, S, lw, 9)
        if arm_out and arm_out[0] > 0.02:   # the snooze slap: his arm out from under the blanket, onto the clock
            sh = head0 + V(0.05 * W, 0.132 * H)
            under = sh + V(-0.15 * S, 0.70 * S)
            tgt = under * (1 - arm_out[0]) + (place.clock_top + V(-0.05 * S, -0.20 * S + 0.18 * S * arm_out[1])) * arm_out[0]
            F.arm_piece(cv, sh, tgt, (0.2, 1.0), 1, "mitten", S, lw, 7)
        if arm_out:
            for tt in (1.22, 3.20):
                F.impact(cv, place.clock_top + V(0, -0.02 * H), 0.25 * S, t - tt, 3, burst=False)
        place.blanket(cv, cover)
        if phone and bright > 0.02:   # ...and on the blanket under the phone
            cv.light([pc + V(-0.30 * S, 0.45 * S), pc + V(0.30 * S, 0.45 * S), pc + V(1.3 * S, 2.6 * S),
                      pc + V(-1.1 * S, 2.6 * S)], light, 0.16 * bright, 50)
        if phone:   # the phone: its back to us, its screen to him
            cv.part(F.rrect(pc, 0.30 * S, 0.80 * S, 0.06 * S, ang), hexc("#15181E"), 5)
            for k in (0, 1):
                lc = pc + R.rot(V(-0.06 * S, (-0.30 + 0.09 * k) * S), ang)
                cv.part(R.ell(lc[0], lc[1], 0.035 * S, 0.035 * S, 16), hexc("#2A2F38"), 2.5)
            if bright > 0.02:
                cv.stroke(edge, light, 3.0, alpha=min(1.0, bright), wobble=0.0)
            if drop < 0.5 and hn is not None:   # his near hand in front of the phone
                R.hand(cv, hn, dn, S, -1, kind, lw, 39)
        if cover > 0.9:   # a sigh from under it
            F.puff(cv, head0 + V(-0.065 * W, -0.07 * H), t - 1.5, 0.16 * S, 0.8, drift=(-0.6, -1.0))
        R.marks(cv, head, S, P)
        return {"head": head, "hands": [pc, pc], "eyes": []}
    if cover > 0.5:
        P = {**P, "spiral": 0.0, "surprise": 0.0, "sweat": 0.0}
    return {"P": P, "between": None, "state": state, "sounds": sounds, "draw": draw,
            "subject": {"head": head, "pelvis": head + V(-0.10 * W, 0.22 * H), "S": S,
                        "focus_x": (head0[0] - 0.075 * W if phone else (head0[0] + place.clock_at[0]) / 2 - 0.004 * W
                                    if name in ("snoozing", "oversleeping") else head0[0] - 0.02 * W)}}


# --- at the mirror (2026-12-02: the First Appearance, the Final Mirror): his back to us, his face in the glass ------------------
MIRROR = ("at_mirror", "splashes")


def inside(cv, before, rect):
    """Keeps what was drawn since `before` only inside rect (a mirror's glass)."""
    x0, y0, x1, y1 = (int(v * F.SS) for v in rect)
    now = cv.img[y0:y1, x0:x1].copy()
    cv.img[:] = before
    cv.img[y0:y1, x0:x1] = now


def _mirror(ctx, t, seconds, name):
    place, m = ctx["place"], ctx["mark"]
    S = place.S
    tired = not ctx.get("fit")
    look = _face(ctx, "tired" if tired else "normal")
    down = kv(t, [(0.0, 1.0), (0.5, 1.0), (1.3, 0.0)]) if tired else 0.0   # (he lifts his head to the glass)
    wash = 0.0
    if name == "splashes":   # water thrown on his face, three times, then he looks up
        wash = max(kv(t, [(t0, 0.0), (t0 + 0.22, 1.0, "out"), (t0 + 0.40, 1.0), (t0 + 0.62, 0.0)]) for t0 in (0.2, 0.85, 1.5))
        down = kv(t, [(0.0, 0.7), (1.9, 0.9), (2.5, 0.0)])
        if t < 2.2:
            look["expr"], look["eyes"] = "normal", dict(open=0.06)
    sway = 0.02 * math.sin(t * 1.1)
    slump = 0.0 if not tired else 0.22
    lean_on = 0.10 * (0 if not tired else 1)
    blink = 0.0 if ctx.get("still") else blinks(t, _blink_times(seconds + 1, int(ctx.get("seed", 1))))
    Pr = _base(ctx, t, seconds, ground=True, legs_mode="stand", slump=slump, head=(sway, 0.10 * down + 0.04 * wash),
               tilt=-0.02 * down, lean=0.02 * math.sin(t * 0.8), blink=blink, look=(0.0, 0.7 * down),
               rim=[(place.rim[0][0], -math.pi * 0.85, -math.pi * 0.25)])
    Pr.update(look)
    sk = R.skeleton(Pr)
    if wash > 0.01:   # (his hands to his face)
        hd = sk["head"]
        Pr["arms"] = [sk["sh"][i] + (hd + V((-1, 1)[i] * 0.74 * S, 0.52 * S) - sk["sh"][i]) * wash
                      + V((-1, 1)[i] * 0.3 * S, 1.6 * S) * (1 - wash) for i in (0, 1)]
        Pr["hands"] = ("mitten", "mitten")
    else:             # (leaning on the sink)
        Pr["arms"] = [sk["sh"][i] + V((-1, 1)[i] * (0.50 + lean_on) * S, 1.62 * S) for i in (0, 1)]
    Sb = 1.18 * S
    back = {**Pr, "S": Sb, "x": F.W * 0.402, "y": F.H * 0.735 + 5.25 * Sb + 0.10 * Sb * down, "lw": 8.0,
            "head": (-sway, 0.10 * down + 0.04 * wash), "look": (0.0, 0.0), "marks": None,
            "rim": [(place.rim[0][0], -math.pi * 0.80, -math.pi * 0.10)]}
    back["arms"] = None
    water = wash

    def draw(cv):
        before = cv.img.copy()
        info = R.draw_character(cv, Pr)
        if water > 0.3:   # (drops flying off)
            rng = np.random.default_rng(int(t * 15))
            for _ in range(14):
                a, d = rng.uniform(0, 6.283), rng.uniform(0.6, 1.5) * S
                p = info["head"] + V(math.cos(a) * d, 0.3 * S + abs(math.sin(a)) * d * 0.7)
                cv.fill(F.drop_shape(p, 0.035 * S, V(math.cos(a), 1.0)), R.TEAR, 0.85)
        inside(cv, before, place.mirror)
        place.glass(cv, {}, t)
        R.draw_back(cv, back)
        return info
    sounds = [("splash", t0 + 0.2, m["x"]) for t0 in (0.2, 0.85, 1.5)] if name == "splashes" else []
    return {"P": Pr, "between": None, "state": {}, "sounds": sounds, "draw": draw,
            "subject": {"head": sk["head"], "pelvis": sk["pelvis"], "S": S, "focus_x": F.W * 0.522}}


def perform(name: str, t: float, seconds: float, ctx: dict) -> dict:
    """The action at t seconds into the shot (its seconds long), at the context's place and mark."""
    kind = ctx["mark"].get("kind")
    if kind == "seat" and name in ("sit_sad", "crying", "head_in_hands", "wipe_tears"):   # (as on the bed's edge)
        return _bed(ctx, t, seconds, name)
    if name in MV.MOVES and kind in ACTIONS.get(name, ((), ""))[0] or kind in MV.HOMES:
        return MV.perform(name, t, seconds, ctx, _base, _face)
    if kind == "mirror":
        return _mirror(ctx, t, seconds, name if name in MIRROR else "at_mirror")
    if name not in ACTIONS or kind not in ACTIONS[name][0]:
        name = OW.DEFAULT_ACTION.get(kind, "stand_idle")
    if kind == "run":
        return _run(ctx, t, seconds, name)
    if kind == "bed":
        return _bed_lying(ctx, t, seconds, name)
    if kind == "desk":
        return (_urge if name in URGE else _anger if name in ANGER else _desk)(ctx, t, seconds, name)
    if kind == "bed_edge":
        return _bed(ctx, t, seconds, name)
    if name in WALKS:
        return _walk(ctx, t, seconds, name)
    if name in GYM:
        return _gym(ctx, t, seconds, name)
    if name in PP.PEOPLE:
        return PP.perform(name, t, seconds, ctx, _base, _face)
    return _stand(ctx, t, seconds, name)


def head_of(result: dict):
    """Where the person's head is, from perform()'s answer."""
    return result["subject"]["head"] if result.get("subject") else R.skeleton(result["P"])["head"]
