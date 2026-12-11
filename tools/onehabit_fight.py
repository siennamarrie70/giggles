"""
A fight between two people, and a shove (your choice of 2026-12-02: fights between people are allowed, never with the
Shadow): the test clip_fight's moves and the test clip_bullied's shove, for any two people in any place where people stand.
Cinematic and stylised, as your script writer's prompt asks (section 11): no weapons, no blood; the tormentor strikes first;
he ends it with the one move he drilled, stops and lowers his hands.

Each is a duet: two people of a shot moving on one clock. onehabit_film._acts asks of(plan, place, out) for it and performs
the two of them with it; everyone else in the shot, the Shadow, the camera and the bubbles work as in any other shot. The
shot's clock (plan["points"]: onehabit_words.fight_times) holds for a hit (the clip's hit-stops), slows down before the last
blow and waits while a bubble is read.
"""

import math

import numpy as np

import onehabit_fx as F
import onehabit_rig as R
import onehabit_words as OW
from onehabit_fx import blinks, impact, kv, motion_lines, pulse, puff, ring, strings_after, track
from onehabit_rig import V, clamp, hexc, skeleton

W, H = F.W, F.H
FIGHT = ("fight_swing", "fight_trade", "fight_end", "fight")
SHOVE = ("shoves", "shoved")
APART = 4.6      # how far apart they stand, in head sizes (the clip's)


def of(plan: dict, place, out):
    """The duet of a shot (a fight, a shove), or None."""
    people = [p for p in plan.get("people") or [] if p.get("who") != "shadow"]
    if len(people) < 2:
        return None
    names = {p.get("action") for p in people}
    if names & set(FIGHT):
        pair = [p for p in people if p.get("action") in FIGHT]
        kind = Fight
    elif {"shoves", "shoved"} <= names:
        pair = [p for p in people if p.get("action") in SHOVE]
        kind = Shove
    else:
        return None
    if len(pair) != 2:
        return None
    return kind(plan, place, out, pair)


class Duet:
    """Two people on one clock. him: the one on the left who wins the fight (or is shoved)."""

    def __init__(self, plan, place, out, pair):
        self.plan, self.place, self.upright = plan, place, out[0] < out[1]
        self.points = [tuple(p) for p in plan.get("points") or []]
        self.him = next((p for p in pair if p.get("who") == "him"), pair[0])
        self.other = next(p for p in pair if p is not self.him)
        self.who = {self.him["who"], self.other["who"]}
        self.S = place.S * (0.76 if self.upright else 1.0)
        m = next((m for m in place.marks.values() if m.get("kind") == "stand" and not m.get("behind")), {"y": H * 0.88})
        self.ground = float(m["y"])
        self.cx = float(plan.get("duet_x") or W * 0.5)
        self.rim = place.rim_at(self.cx)
        self.looks = {p["who"]: (R.dressed(p.get("look")) if p["who"] != "him" else {}) for p in (self.him, self.other)}

    def t_of(self, a):
        """The shot's second when its own clock first reaches a."""
        return OW.time_of(self.points, a) if self.points else a

    def focus(self, a):
        """Where the camera looks (x) at the scene's second a, and how close (the wide film's zoom)."""
        return self.cx, 1.40

    def mark(self, who, a=0.0):
        """Where someone of the two is (the camera and the bubbles)."""
        side = -1 if who == self.him["who"] else 1
        x, zoom = self.focus(a)
        return {"kind": "stand", "x": self.cx + side * APART / 2 * self.S, "y": self.ground - (0 if side < 0 else 1),
                "zoom": zoom, "duet": True, "S": self.S, "frame": (x, self.ground - 3.05 * self.S)}

    def dress(self, P, who):
        P.update(self.looks[who])
        return P


class Fight(Duet):
    """The test clip_fight between two people. Its clock: the bully's jab lands on his block (1.55); his jab (2.10); his
    cross (2.92); the bully's haymaker passes over him (4.12); his uppercut, the move he drilled (4.62); the bully goes down
    (5.20); he stops, lowers his hands (6.3-7.2) and stands."""
    HITS = ((1.55, "block"), (2.10, "jab"), (2.92, "cross"), (4.62, "upper"))
    DOWN = 5.16

    def __init__(self, plan, place, out, pair):
        super().__init__(plan, place, out, pair)
        self.xh0, self.xs0 = self.cx - APART / 2 * self.S, self.cx + APART / 2 * self.S
        grid = np.arange(0, 12.0, 0.002)
        freq = 0.55 + np.array([0.70 * kv(a, [(4.8, 0.0), (5.2, 1.0), (8.0, 1.0), (9.8, 0.2)]) for a in grid[::25]])
        self.grid, self.phase = grid, np.cumsum(np.repeat(freq, 25)[:len(grid)]) * 0.002 * 2 * math.pi

    def focus(self, a):
        """It goes with him as he falls; closer before the last blow."""
        fall = kv(a, [(4.60, 0.0), (5.30, 1.0)])
        close = kv(a, [(4.10, 0.0), (4.60, 1.0), (5.0, 0.4), (6.4, 0.0)])
        return self.cx + (0.60 if self.upright else 0.35) * self.S * fall, 1.40 + 0.20 * close

    # --- him
    def hero(self, a, t=None):
        S, ground = self.S, self.ground
        t = a if t is None else t   # (he breathes and bobs on while the clock waits)
        sway = kv(a, [(3.92, 0.0), (4.14, 1.0, "out"), (4.36, 1.0), (4.50, 0.0, "out")])   # leaning back, out of reach
        stance = 1 - kv(a, [(6.6, 0.0), (7.4, 1.0)])
        bob = 0.035 * math.sin(2 * math.pi * 2.0 * t) * (1 - clamp((a - 4.9) / 0.6))
        x = self.xh0 + S * kv(a, [(0, 0.0), (1.50, 0.0), (1.62, -0.25, "out"), (1.95, -0.15), (2.08, 0.25, "out"),
                                  (2.40, 0.10), (2.60, 0.0), (2.75, -0.10), (2.92, 0.55, "out"), (3.40, 0.35), (3.90, 0.30),
                                  (4.14, -0.05, "out"), (4.40, 0.0), (4.62, 0.55, "out"), (5.20, 0.45)])
        breathe = math.sin(float(np.interp(min(t, 11.9), self.grid, self.phase))) * (0.5 + 0.6 * kv(a, [(4.8, 0.0), (5.3, 1.0),
                                                                                                        (9.6, 0.4)]))
        blocked = pulse(a, 1.55, 0.04, 0.25)
        if 1.55 <= a < 1.75 or 4.05 <= a < 4.25:
            eyes = dict(open=0.22, slant=0.5)
        elif a >= 6.9:
            eyes = dict(open=0.50, look=(0.35, 0.55))    # (looking down at him, calm)
        else:
            eyes = dict(open=0.46, slant=0.32)
        return dict(x=x, y=ground + bob * S, S=S, seed=1, lw=7.0, build="fit",
                    legs=((0.05 + 0.19 * stance + 0.12 * sway, -0.08 * stance - 0.10 * sway),) * 2,
                    turn=kv(a, [(0, 0.70), (2.75, 0.70), (2.92, 0.92, "out"), (3.3, 0.72), (4.4, 0.72),
                                (4.62, 0.90, "out"), (5.2, 0.75), (6.7, 0.70), (7.5, 0.35)]),
                    head_turn=kv(a, [(0, 0.80), (7.0, 0.80), (7.5, 0.62)]),
                    lean=kv(a, [(0, 0.0), (2.6, 0.0), (2.75, -0.06), (2.92, 0.12, "out"), (3.35, 0.02), (3.95, 0.0),
                                (4.14, -0.16, "out"), (4.40, -0.05), (4.62, 0.12, "out"), (5.2, 0.02),
                                (6.5, 0.0)]) - 0.03 * blocked,
                    head=(-0.06 * blocked - 0.10 * sway, 0.0), tilt=-0.04 * blocked - 0.10 * sway, breathe=breathe,
                    raise_=0.25 * kv(a, [(4.4, 0.0), (4.62, 1.0, "out"), (5.2, 0.0)]), eyes=eyes, expr="normal",
                    blink=blinks(a, [0.8, 5.7, 8.05, 9.35]), sweat=kv(a, [(5.2, 0.0), (5.8, 1.0)]), sweat_side=-1,
                    rim=self.rim)

    def hero_arms(self, a, P, sP):
        S = self.S
        sk, so = skeleton(P), skeleton(sP)
        hd, sh, col, shd = sk["head"], sk["sh"], sk["collar"], so["head"]
        table0 = dict(guard=col + V(0.45 * S, 0.12 * S), block=hd + V(0.55 * S, 0.18 * S),
                      rest=sh[0] + V(-0.30 * S, 1.74 * S))
        table1 = dict(guard=col + V(1.55 * S, 0.10 * S), jab=shd + V(-0.80 * S, 0.20 * S), wind=col + V(0.90 * S, 0.20 * S),
                      cross=shd + V(-0.62 * S, 0.05 * S), low=sh[1] + V(0.45 * S, 1.25 * S),
                      upper=shd + V(-0.42 * S, 0.88 * S), follow=sh[1] + V(0.55 * S, -1.75 * S),
                      rest=sh[1] + V(0.30 * S, 1.74 * S))
        k0 = [(0, "guard"), (1.38, "guard"), (1.50, "block", "out"), (1.75, "block"), (1.95, "guard"), (6.0, "guard"),
              (6.9, "rest")]
        k1 = [(0, "guard"), (1.95, "guard"), (2.08, "jab", "out"), (2.25, "guard"), (2.55, "guard"), (2.72, "wind"),
              (2.92, "cross", "out"), (3.15, "cross"), (3.5, "guard"), (4.18, "guard"), (4.36, "low"),
              (4.62, "upper", "out"), (4.75, "upper"), (5.0, "follow"), (5.5, "guard"), (6.0, "guard"), (6.9, "rest")]
        if a >= 4.7:   # (the target has gone down: he follows through where it was)
            table1["upper"] = skeleton(self.bully(4.62))["head"] + V(-0.42 * S, 0.88 * S)
        reach = 0.38 * max(kv(a, [(1.98, 0.0), (2.08, 1.0), (2.25, 0.0)]), kv(a, [(2.75, 0.0), (2.92, 1.0), (3.3, 0.0)]),
                           kv(a, [(4.40, 0.0), (4.62, 1.0), (4.95, 0.0)]))
        hands = ("mitten", "mitten") if a >= 6.6 else ("curl", "curl")
        return [track(a, k0, table0), track(a, k1, table1)], [(-0.3, 1.0), (0.3, 1.0)], (0.0, reach), hands, (k1, table1)

    # --- the one who started it
    def bully(self, a, t=None):
        S, ground = self.S, self.ground
        t = a if t is None else t
        if a >= 4.62:
            return self._down(a, t)
        hurt = 2.92 <= a < 3.40
        x = self.xs0 + S * kv(a, [(0, 0.0), (1.30, 0.0), (1.52, -0.62, "out"), (1.85, -0.30), (2.92, -0.30),
                                  (3.25, 0.80, "out"), (3.55, 0.70), (3.95, -0.95, "in"), (4.62, -0.95)])
        bob = 0.035 * math.sin(2 * math.pi * 2.0 * t + 1.3) * (1 - clamp((a - 3.9) / 0.4))
        if hurt:
            eyes = dict(open=0.12, slant=0.60)
        elif a >= 3.40:
            eyes = dict(open=0.62, slant=0.85)
        else:
            eyes = dict(open=0.46, slant=0.50)
        return dict(x=x, y=ground - 1 + bob * S, S=S, seed=5, lw=7.0, build="fit",
                    legs=((0.24, -0.08),) * 2,
                    turn=kv(a, [(0, -0.70), (3.6, -0.70), (4.10, -0.95, "out"), (4.40, -0.95), (4.62, -0.80)]),
                    head_turn=-0.80,
                    lean=kv(a, [(0, 0.0), (1.30, 0.0), (1.52, -0.08, "out"), (1.80, 0.0), (2.92, 0.0),
                                (3.10, 0.14, "out"), (3.50, 0.02), (3.88, 0.06), (4.15, -0.20, "out"), (4.45, -0.16),
                                (4.62, -0.14)]),
                    head=(0.20 * pulse(a, 2.92, 0.05, 0.40), 0.0), tilt=-0.22 * pulse(a, 2.92, 0.05, 0.5),
                    eyes=eyes, expr="normal", rim=self.rim, breathe=math.sin(t * 2 * math.pi * 0.9) * 0.6,
                    vein=kv(a, [(3.35, 0.0), (3.5, 1.0)]), vein_side=-1)

    def _down(self, a, t):
        """He goes down: off his feet, back, onto the floor; then he stays there, looking up."""
        S, ground = self.S, self.ground
        u = kv(a, [(4.62, 0.0), (self.DOWN, 1.0, "in")])              # 0: standing, 1: sitting on the floor
        hop = kv(a, [(4.62, 0.0), (4.80, -0.45, "out"), (self.DOWN, 0.0, "in")])
        far = 0.0 if self.upright else 0.80   # (upright, the frame is narrow: he lands nearer)
        x = self.xs0 + S * kv(a, [(4.62, -0.95), (self.DOWN, far - 0.15, "lin"), (5.5, far, "out")])
        stand, sit = ground - 2.28 * S, ground - 0.46 * S
        y = stand + (sit - stand) * u + hop * S + ring(a, self.DOWN, 0.08 * S, 2.2, 6.0)
        hw, ya = 0.36 * S, ground - 0.36 * S
        ahead = kv(a, [(4.62, 0.0), (4.95, 0.75), (self.DOWN + 0.1, 1.15, "out")])
        lift = 0.55 * math.sin(math.pi * clamp((a - 4.66) / 0.5))
        feet = [V(x + sd * hw - ahead * S, ya + 0.05 * S * u - lift * S * (1.0 if sd < 0 else 0.7)) for sd in (-1, 1)]
        hurt = a < 5.75
        eyes = dict(open=0.12, slant=0.60) if hurt else dict(open=0.72, slant=-0.34, pupils=True, look=(-0.8, -0.5))
        return dict(x=x, y=y, S=S, seed=5, lw=7.0, build="fit", legs_mode="feet", feet=feet, knee_pref=(-1.0, -1.0),
                    legs_front=u > 0.55, turn=kv(a, [(4.62, -0.80), (5.1, -0.45)]),
                    head_turn=kv(a, [(4.62, -0.80), (5.1, -0.45), (5.7, -0.45), (5.95, -0.70)]),
                    lean=kv(a, [(4.62, -0.14), (4.82, 0.30, "out"), (self.DOWN, 0.34), (5.8, 0.22)]) + ring(a, self.DOWN, 0.06, 1.8, 3.0),
                    head=(0.12 * pulse(a, 4.62, 0.05, 0.5), -0.28 * pulse(a, 4.62, 0.05, 0.5)),
                    tilt=-0.40 * pulse(a, 4.62, 0.06, 0.9) + ring(a, self.DOWN, 0.10, 1.4, 2.0),
                    slump=0.25 * kv(a, [(5.2, 0.0), (6.0, 1.0)]), eyes=eyes, expr="normal", rim=self.rim,
                    breathe=math.sin(t * 2 * math.pi * 0.9) * 0.6, sweat=kv(a, [(5.7, 0.0), (6.1, 1.0)]), sweat_side=1)

    def bully_arms(self, a, sP, P, ref_head):
        S = self.S
        so, sk = skeleton(sP), skeleton(P)
        hd, sh, col, hhd = so["head"], so["sh"], so["collar"], sk["head"]
        if a >= 4.62:
            floor = V(so["pelvis"][0] + 1.05 * S, self.ground - 0.16 * S)
            t0 = dict(guard=col + V(-1.55 * S, 0.10 * S), fling=sh[0] + V(-1.0 * S, -0.9 * S), jaw=hd + V(-0.62 * S, 0.62 * S),
                      floor=V(so["pelvis"][0] - 0.10 * S, self.ground - 0.62 * S))
            t1 = dict(guard=col + V(-0.45 * S, 0.12 * S), fling=sh[1] + V(1.1 * S, -0.8 * S), floor=floor)
            k0 = [(4.62, "guard"), (4.84, "fling", "out"), (self.DOWN, "floor"), (5.75, "floor"), (6.15, "jaw")]
            k1 = [(4.62, "guard"), (4.84, "fling", "out"), (self.DOWN, "floor")]
            return [track(a, k0, t0), track(a, k1, t1)], [(-0.3, 1.0), (1.0, 0.1)], (0.0, 0.0), ("mitten", "fingers"), None
        table1 = dict(guard=col + V(-0.45 * S, 0.12 * S))
        table0 = dict(guard=col + V(-1.55 * S, 0.10 * S), jab=hhd + V(0.78 * S, 0.18 * S),
                      wind=sh[0] + V(0.40 * S, -1.45 * S), mid=ref_head + V(0.45 * S, -0.40 * S),
                      end=sh[0] + V(-1.50 * S, 1.00 * S))
        k1 = [(0, "guard")]
        k0 = [(0, "guard"), (1.38, "guard"), (1.53, "jab", "out"), (1.72, "jab"), (1.92, "guard"), (3.55, "guard"),
              (3.86, "wind"), (3.98, "wind"), (4.12, "mid", "lin"), (4.24, "end", "out"), (4.62, "end")]
        reach = (max(0.35 * kv(a, [(1.40, 0.0), (1.53, 1.0), (1.80, 0.0)]), 0.45 * kv(a, [(3.98, 0.0), (4.12, 1.0),
                                                                                        (4.50, 0.0)])), 0.0)
        prefs = [(-0.3, 1.0) if not 3.6 <= a < 4.3 else (0.2, -1.0), (0.3, 1.0)]
        return [track(a, k0, table0), track(a, k1, table1)], prefs, reach, ("curl", "curl"), (k0, table0)

    def poses(self, a, t=None):
        P, sP = self.hero(a, t), self.bully(a, t)
        ref = skeleton(self.hero(3.8))["head"]
        aim = sP if a < 4.62 else self.bully(4.62 - 1e-4)
        arms, el, rc, hn, hk = self.hero_arms(a, P, aim)
        P.update(arms=arms, elbows=el, reach=rc, hands=hn,
                 strings=strings_after(a, lambda aa: ((self.hero(aa)["x"] - self.xh0) / self.S, 0.0)))
        sarms, sel, src, shn, sk_ = self.bully_arms(a, sP, P, ref)
        sP.update(arms=sarms, elbows=sel, reach=src, hands=shn,
                  strings=strings_after(a, lambda aa: ((self.bully(aa)["x"] - self.xs0) / self.S, 0.0)))
        self.dress(sP, self.other["who"])
        if self.him["who"] != "him":
            self.dress(P, self.him["who"])
        return P, sP, hk, sk_

    @staticmethod
    def _path(a, keys_, table_, back=0.10, n=5):
        return [track(a - back * k / (n - 1), keys_, table_) for k in range(n)][::-1]

    def perform(self, who, a, seconds, ctx):
        S, ground = self.S, self.ground
        t = float(ctx.get("t", a))
        P, sP, hk, sk_ = self.poses(a, t)
        if who != self.him["who"]:
            return {"P": sP, "between": None, "state": {}, "sounds": [],
                    "contact": (sP["x"], ground + 4, 1.6 * S * (1.0 if a < 4.62 else 1.0 + 0.25 * clamp((a - 4.62) / 0.5)), 0.40)}

        def effects(cv):
            k1, t1 = hk
            for lo, hi_ in ((1.98, 2.08), (2.75, 2.94), (4.40, 4.64)):
                if lo <= a <= hi_ + 0.05:
                    motion_lines(cv, self._path(a, k1, t1), S, 0.55)
            if sk_:
                k0s, t0s = sk_
                if 1.38 <= a <= 1.58:
                    motion_lines(cv, self._path(a, k0s, t0s), S, 0.5)
                if 3.98 <= a <= 4.30:
                    motion_lines(cv, self._path(a, k0s, t0s, back=0.16, n=7), S, 0.65)
            for i, (am, kind) in enumerate(self.HITS):
                age = t - self.t_of(am)
                if not 0 <= age <= 0.38:
                    continue
                Pa, sPa, _h, _s = self.poses(am - (1e-3 if kind == "upper" else 0.0))
                sha, ska = skeleton(sPa), skeleton(Pa)
                where = {"block": ska["head"] + V(0.78 * S, 0.18 * S), "jab": sha["head"] + V(-0.80 * S, 0.20 * S),
                         "cross": sha["head"] + V(-0.62 * S, 0.05 * S), "upper": sha["head"] + V(-0.42 * S, 0.88 * S)}[kind]
                impact(cv, where, {"block": 0.30, "jab": 0.28, "cross": 0.55, "upper": 0.75}[kind] * S, age, seed=i + 1,
                       burst=kind in ("cross", "upper"))
            land = t - self.t_of(self.DOWN)
            if 0 <= land < 0.6:
                for sg in (-1, 1):
                    puff(cv, V(sP["x"] + sg * 0.9 * S, ground - 0.1 * S), land, 0.22 * S, 0.6, hexc("#4A4F57"), (sg * 1.0, -0.4))
        shake = sum(A_ * math.exp(-(t - self.t_of(am)) * 9) for (am, _k), A_ in
                    zip(list(self.HITS) + [(self.DOWN, "down")], (6, 4, 16, 24, 10)) if t >= self.t_of(am))
        return {"P": P, "between": None, "state": {"shake": shake if shake > 0.3 else 0.0}, "after": [effects],
                "contact": (P["x"], ground + 4, 1.6 * S, 0.45), "sounds": self.sounds(seconds)}

    def sounds(self, seconds):
        xh, xs = self.xh0, self.xs0
        out = [("whoosh", 1.36, xs), ("block", 1.55, xh), ("whoosh", 1.96, xh), ("punch", 2.10, xs), ("whoosh", 2.78, xh),
               ("punch_big", 2.92, xs), ("whoosh_big", 4.00, xs), ("whoosh", 4.42, xh), ("punch_big", 4.62, xs),
               ("slam", self.DOWN, xs), ("rustle", self.DOWN + 0.10, xs)]
        out += [("step", a, xs) for a in (1.52, 3.25, 3.95)] + [("step", a, xh) for a in (1.62, 2.92, 4.62)]
        a0, a1 = self.points[0][1] if self.points else 0.0, self.points[-1][1] if self.points else seconds
        return [(k, a, x) for k, a, x in out if a0 <= a <= a1]


class Shove(Duet):
    """The test clip_bullied's shove: someone bigger pushes him back against the wall, he hits it, slides down to the floor
    and sits there. Its clock: the push at 0.95; he's down at 2.4."""
    PUSH = 0.95

    def __init__(self, plan, place, out, pair):
        self.hit = next(p for p in pair if p.get("action") == "shoved")
        super().__init__(plan, place, out, pair)
        self.him = self.hit
        self.other = next(p for p in pair if p is not self.hit)
        self.S = min(place.S, 100.0) * (0.84 if self.upright else 1.0)
        self.SL = 1.10 * self.S
        self.xh, self.xl = self.cx - 0.9 * self.S, self.cx + 1.95 * self.S
        self.ya = self.ground - 0.36 * self.S

    def mark(self, who, a=0.0):
        return {"kind": "stand", "x": self.xh if who == self.him["who"] else self.xl, "y": self.ground, "zoom": 1.30,
                "duet": True, "S": self.S, "frame": (self.cx + 0.35 * self.S, self.ground - 3.45 * self.S)}

    def _t(self, a):
        return a + (4.87 - self.PUSH)          # (the clip's own second)

    def hit_pose(self, a):
        t, S = self._t(a), self.S
        hw = 0.40 * math.cos(0.35 * 0.62) * S
        sit = kv(t, [(5.05, 0.0), (6.25, 1.0)])
        fs = kv(t, [(5.15, 0.0), (6.2, 1.0)])
        lean = kv(t, [(0, -0.05), (4.86, -0.05), (4.95, -0.14, "out"), (5.4, -0.03), (6.3, 0.03), (7.2, 0.15)])
        y_st, y_sit = self.ya - 1.90 * S, self.ground - 0.42 * S
        y = y_st + (y_sit - y_st) * sit - 0.05 * S * pulse(t, 4.87, 0.05, 0.30)
        x = self.xh - S * (0.55 * kv(t, [(4.86, 0.0), (4.98, 1.0, "out")])) - 0.05 * S * sit
        feet = [V(self.xh - 0.40 * S * kv(t, [(4.88, 0.0), (5.05, 1.0, "out")]) + sd * hw + 1.05 * S * fs, self.ya + 0.06 * S * fs)
                for sd in (-1, 1)]
        if t < 4.86:
            expr, eyes = "normal", dict(open=0.66, slant=-0.30, pupils=True, look=(0.7, -0.5))
        elif t < 5.35:
            expr, eyes = "hurt", None
        elif t < 6.7:
            expr, eyes = "sad", dict(look=(0.5, 0.6), wet=1.0)
        else:
            expr, eyes = "sad", dict(look=(0.45, 0.7), wet=1.0)
        P = dict(x=x, y=y, S=S, seed=1, lw=7.0, legs_mode="feet", feet=feet, knee_pref=(1.0, -1.0), legs_front=sit > 0.45,
                 turn=kv(t, [(5.1, 0.35), (6.3, 0.45)]), head_turn=kv(t, [(4.5, 0.60), (4.86, 0.60), (5.4, 0.40), (10, 0.35)]),
                 lean=lean, slump=kv(t, [(4.0, 0.30), (4.86, 0.35), (4.95, 0.08), (5.4, 0.30), (6.4, 0.45)]),
                 raise_=kv(t, [(4.0, 0.45), (4.86, 0.45), (4.92, 0.85, "out"), (5.4, 0.15), (6.5, 0.0)]),
                 head=(kv(t, [(4.86, 0.0), (4.93, -0.10, "out"), (5.3, 0.0), (6.6, 0.04)]),
                       kv(t, [(4.86, 0.06), (4.93, -0.06, "out"), (5.3, 0.03), (6.6, 0.08)])),
                 tilt=kv(t, [(4.86, 0.0), (4.93, -0.18, "out"), (5.4, 0.04), (7.4, 0.08)]), expr=expr, eyes=eyes,
                 blink=blinks(t, [4.4, 6.0, 6.9, 8.0]), sweat=kv(t, [(4.9, 0.0), (5.05, 1.0), (5.8, 1.0), (6.0, 0.0)]),
                 sweat_side=-1, surprise=0.8 * pulse(t, 4.89, 0.05, 0.40), surprise_side=1,
                 breathe=0.5 * math.sin(t * 2 * math.pi * 0.55), rim=self.rim,
                 strings=strings_after(t, lambda tt: (2.0 * kv(tt, [(4.86, -0.05), (4.95, -0.14, "out"), (5.4, -0.03)]), 0.0)))
        sk = skeleton(P)
        sh, pel = sk["sh"], sk["pelvis"]
        t0 = dict(down=sh[0] + V(-0.24 * S, 1.72 * S), fling=sh[0] + V(-0.70 * S, 1.05 * S),
                  floor=V(pel[0] - 0.95 * S, self.ground - 0.16 * S))
        t1 = dict(down=sh[1] + V(0.24 * S, 1.72 * S), fling=sh[1] + V(0.50 * S, 1.15 * S),
                  floor=V(pel[0] + 0.45 * S, self.ground - 0.14 * S))
        ks = [(0, "down"), (4.87, "down"), (4.93, "fling", "out"), (5.15, "fling"), (5.7, "floor")]
        hands = "fingers" if 4.87 <= t < 5.5 else "mitten"
        el = None if t < 4.87 else [(-1.0, 0.2), (1.0, 0.2)] if t < 5.4 else [(-1.0, 0.0), (1.0, 0.0)]
        P.update(arms=[track(t, ks, t0), track(t, ks, t1)], hands=(hands, hands), elbows=el)
        if self.hit["who"] != "him":
            self.dress(P, self.hit["who"])
        return P

    def push_pose(self, a, Ph):
        t, S = self._t(a), self.SL
        step = kv(t, [(4.50, 0.0), (4.84, 1.0, "out"), (5.2, 1.0), (5.6, 0.35)])
        push = kv(t, [(4.72, 0.0), (4.84, 1.0), (5.05, 1.0), (5.3, 0.0)])
        if t < 4.6:
            expr, eyes = "normal", dict(open=0.24, slant=0.42, look=(-0.6, 0.6))
        elif t < 5.2:
            expr, eyes = "angry", dict(look=(-0.5, 0.3))
        else:
            expr, eyes = "normal", dict(open=0.32, slant=0.45, look=(-0.6, 0.8), pupils=True)
        P = dict(x=self.xl - 0.55 * S * step, y=self.ground, S=S, seed=7, lw=7.0, build="fit",
                 legs=((0.18 + 0.10 * push, -0.05), (0.18 + 0.18 * push, -0.10 * push)), turn=-0.55,
                 head_turn=-0.70, lean=kv(t, [(4.0, -0.04), (4.55, -0.04), (4.86, -0.21, "out"), (5.15, -0.08), (5.6, -0.02)]),
                 raise_=0.12, expr=expr, eyes=eyes, blink=blinks(t, [4.3, 6.2]), breathe=0.6 * math.sin(t * 2 * math.pi * 0.4 + 1.0),
                 rim=self.rim, reach=(0.35 * push, 0.55 * push))
        sk, skh = skeleton(P), skeleton(Ph)
        sh, col = sk["sh"], sk["collar"]
        t0 = dict(cross=col + V(0.46 * S, 1.02 * S), rest=sh[0] + V(-0.22 * S, 1.76 * S),
                  push=skh["collar"] + V(0.30 * self.S, 0.80 * self.S))
        t1 = dict(cross=col + V(-0.46 * S, 1.02 * S), rest=sh[1] + V(0.22 * S, 1.76 * S),
                  push=skh["collar"] + V(0.62 * self.S, 1.00 * self.S))
        if t >= 4.95:   # (his hands stay where he pushed)
            at = skeleton(self.hit_pose(self.PUSH - 0.02))["collar"]
            t0["push"], t1["push"] = at + V(0.20 * self.S, 0.80 * self.S), at + V(0.52 * self.S, 1.00 * self.S)
        ks = [(0, "cross"), (4.40, "cross"), (4.66, "rest"), (4.84, "push", "out"), (5.05, "push"), (5.45, "rest")]
        hands = "fingers" if 4.74 <= t < 5.2 else "mitten"
        P.update(arms=[track(t, ks, t0), track(t, ks, t1)], hands=(hands, hands),
                 elbows=[(-1.0, 0.55), (1.0, 0.55)] if t < 4.6 else [(0.2, 1.0), (0.2, 1.0)] if t < 5.3 else None,
                 arm_front=(True, True) if t < 4.5 else None)
        return self.dress(P, self.other["who"])

    def perform(self, who, a, seconds, ctx):
        t = float(ctx.get("t", a))
        Ph = self.hit_pose(a)
        if who != self.him["who"]:
            P = self.push_pose(a, Ph)
            return {"P": P, "between": None, "state": {}, "sounds": [], "contact": (P["x"], self.ground + 3, 1.3 * self.SL, 0.35)}

        def effects(cv):
            age = t - self.t_of(self.PUSH + 0.05)
            if 0 <= age <= 0.38:
                impact(cv, skeleton(self.hit_pose(self.PUSH + 0.06))["sh"][0] + V(-0.35 * self.S, 0.4 * self.S), 0.40 * self.S, age,
                       seed=3, burst=False)
        shake = 12 * math.exp(-(t - self.t_of(self.PUSH + 0.05)) * 8) if t >= self.t_of(self.PUSH + 0.05) else 0.0
        return {"P": Ph, "between": None, "state": {"shake": shake if shake > 0.3 else 0.0}, "after": [effects],
                "contact": (Ph["x"], self.ground + 3, 1.3 * self.S, 0.35), "sounds": self.sounds(seconds)}

    def sounds(self, seconds):
        xh, xl = self.xh, self.xl
        out = [("step", 0.75, xl), ("whoosh", self.PUSH - 0.15, xl), ("locker", self.PUSH + 0.05, xh), ("rustle", 1.35, xh),
               ("thud", 2.35, xh)]
        return [(k, a, x) for k, a, x in out]
