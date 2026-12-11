"""The stickman (2026-12-10, the user's new look): a glowing white stick figure on black, drawn from their own picture: a
big hollow round head, one straight line of a body, both arms from just under the head, round dots of hands, flat oval
feet. In stage units: his standing height is 1.0, the ground is y = 0, y goes up.

A pose is a dict:
    hip (x, y); lean (deg, the body's tilt: + leans toward +x); bend (the back's bow, % of its length: + bows to +x);
    head (deg, tilted from the body's line);
    arm1 / arm2 / leg1 / leg2: {"ang": (upper, lower)} in deg (0 hangs straight down, + swings toward +x), or
        {"to": (x, y)} on the stage, or {"rel": (dx, dy)} from the limb's root; with "bend" +1 / -1 (which side of the
        line the elbow or knee goes: +1 counter-clockwise of it) and, for a foot on its way, "lift" (how high it rises);
    toe1 / toe2: deg the feet point (0 = +x, 180 = -x).
arm1 and leg1 are on the left of the screen when he faces us.

Poses are blended along a Track of keys (time, pose, ease); a hand or foot given by "to" in both of two keys moves in a
straight line between them (a planted foot stays put), anything else turns at its joints."""
from __future__ import annotations

import math

import numpy as np

HEAD_R, NECK_GAP, TORSO, ARM_DROP = 0.158, 0.002, 0.275, 0.026
UPPER_ARM, FOREARM, THIGH, SHIN = 0.155, 0.150, 0.215, 0.215
FOOT_LEN, FOOT_H, HAND_R, STROKE = 0.085, 0.040, 0.019, 0.021
ANKLE_UP = FOOT_H / 2 + 0.003            # an ankle's height over the ground, its foot flat on it
BONES = {"arm1": (UPPER_ARM, FOREARM), "arm2": (UPPER_ARM, FOREARM), "leg1": (THIGH, SHIN), "leg2": (THIGH, SHIN)}
LIMBS = tuple(BONES)
SOFT = 0.8                                # how round an elbow or knee is drawn (0 = two straight lines)


def unit(a: float) -> np.ndarray:
    """An angle (deg: 0 straight down, + toward +x) as a unit vector, y up."""
    r = math.radians(a)
    return np.array([math.sin(r), -math.cos(r)])


def angle(v) -> float:
    return math.degrees(math.atan2(float(v[0]), -float(v[1])))


def ik(root, target, a: float, b: float, bend: int = 1):
    """Two bones from root reaching for target: (joint, end). bend +1 puts the joint counter-clockwise of the line; a
    target out of reach is reached for (the limb straight, pointing at it)."""
    root, target = np.asarray(root, float), np.asarray(target, float)
    d_vec = target - root
    d = float(np.hypot(*d_vec))
    if d < 1e-9:
        d_vec, d = np.array([0.0, -1.0]), 1e-9
    u = d_vec / d
    dc = min(max(d, abs(a - b) + 1e-6), (a + b) * 0.9995)
    al = math.acos(max(-1.0, min(1.0, (a * a + dc * dc - b * b) / (2 * a * dc)))) * (1 if bend >= 0 else -1)
    c, s = math.cos(al), math.sin(al)
    joint = root + np.array([u[0] * c - u[1] * s, u[0] * s + u[1] * c]) * a
    return joint, root + u * dc


def _reach(root, spec: dict, a: float, b: float):
    if "ang" in spec:
        u, f = spec["ang"]
        joint = root + unit(u) * a
        return root, joint, joint + unit(f) * b
    tgt = np.asarray(spec["to"], float) if "to" in spec else root + np.asarray(spec["rel"], float)
    joint, end = ik(root, tgt, a, b, spec.get("bend", 1))
    return root, joint, end


def body(p: dict) -> dict:
    """Every joint of a pose on the stage."""
    hip = np.asarray(p["hip"], float)
    lean = math.radians(float(p.get("lean", 0.0)))
    up = np.array([math.sin(lean), math.cos(lean)])
    neck = hip + up * TORSO
    side = np.array([up[1], -up[0]])
    mid = (hip + neck) / 2 + side * float(p.get("bend", 0.0)) / 100 * TORSO
    tilt = lean + math.radians(float(p.get("head", 0.0)))
    head = neck + np.array([math.sin(tilt), math.cos(tilt)]) * (NECK_GAP + HEAD_R)
    shoulder = neck - up * ARM_DROP
    j = {"hip": hip, "neck": neck, "mid": mid, "head": head, "shoulder": shoulder}
    for limb in LIMBS:
        j[limb] = _reach(shoulder if limb[0] == "a" else hip, p[limb], *BONES[limb])
    for k in ("toe1", "toe2"):
        j[k] = float(p.get(k, 190.0 if k == "toe1" else -10.0))
        j[k + "_len"] = float(p.get(k + "_len", 1.0))
    return j


def _lerp(a, b, w):
    if isinstance(a, (tuple, list, np.ndarray)):
        return tuple(float(x) + (float(y) - float(x)) * w for x, y in zip(a, b))
    return float(a) + (float(b) - float(a)) * w


def _near(a: float, ref: float) -> float:
    """a, turned by whole turns to lie nearest ref."""
    return a + 360.0 * round((ref - a) / 360.0)


def _limb_angles(j: dict, limb: str):
    root, joint, end = j[limb]
    return angle(joint - root), angle(end - joint)


def blend(p: dict, q: dict, w: float, jp: dict | None = None, jq: dict | None = None) -> dict:
    """The pose w of the way from p to q (w may overshoot a little: an ease's bounce)."""
    if w <= 0.0:
        return p
    out = {"hip": _lerp(p["hip"], q["hip"], w)}
    for k in ("lean", "bend", "head"):
        out[k] = _lerp(p.get(k, 0.0), q.get(k, 0.0), w)
    for k in ("toe1", "toe2"):   # (a foot turning round shortens on its way, as if it pointed at us for a moment)
        dflt = 190.0 if k == "toe1" else -10.0
        a, b = math.radians(float(p.get(k, dflt))), math.radians(float(q.get(k, dflt)))
        v = np.array([math.cos(a), math.sin(a)]) * (1 - w) + np.array([math.cos(b), math.sin(b)]) * w
        out[k] = math.degrees(math.atan2(v[1], v[0]))
        out[k + "_len"] = max(0.5, float(np.hypot(*v)))
    for limb in LIMBS:
        sp, sq = p[limb], q[limb]
        kp = "to" if "to" in sp else "rel" if "rel" in sp else "ang"
        kq = "to" if "to" in sq else "rel" if "rel" in sq else "ang"
        bend = sq.get("bend", 1) if w >= 0.5 else sp.get("bend", 1)
        if kp == kq == "to":
            x, y = _lerp(sp["to"], sq["to"], w)
            out[limb] = {"to": (x, y + float(sq.get("lift", 0.0)) * math.sin(math.pi * min(1.0, max(0.0, w)))),
                         "bend": bend}
        elif kp == kq == "rel":
            out[limb] = {"rel": _lerp(sp["rel"], sq["rel"], w), "bend": bend}
        elif kp == kq == "ang":
            out[limb] = {"ang": _lerp(sp["ang"], sq["ang"], w)}
        else:   # (one way to the other: both as angles, each where it is)
            jp = jp or body(p)
            jq = jq or body(q)
            ap, aq = _limb_angles(jp, limb), _limb_angles(jq, limb)
            out[limb] = {"ang": (_lerp(ap[0], _near(aq[0], ap[0]), w), _lerp(ap[1], _near(aq[1], ap[1]), w))}
    return out


EASES = {
    "lin": lambda x: x,
    "io": lambda x: x * x * (3 - 2 * x),
    "io3": lambda x: 4 * x ** 3 if x < 0.5 else 1 - (-2 * x + 2) ** 3 / 2,
    "out": lambda x: 1 - (1 - x) ** 3,
    "in": lambda x: x ** 3,
    "back": lambda x: 1 + 2.70158 * (x - 1) ** 3 + 1.70158 * (x - 1) ** 2,   # (past it a little, and back)
    "snap": lambda x: 1 - (1 - x) ** 5,                                       # (there at once, settling)
}


class Track:
    """Keys (time, pose, ease into it), blended between."""

    def __init__(self, keys: list):
        self.keys = sorted(((float(t), p, e) for t, p, e in keys), key=lambda k: k[0])
        self._bodies: dict = {}

    def _body(self, i: int) -> dict:
        if i not in self._bodies:
            self._bodies[i] = body(self.keys[i][1])
        return self._bodies[i]

    def at(self, t: float) -> dict:
        ks = self.keys
        if t <= ks[0][0]:
            return ks[0][1]
        for i in range(len(ks) - 1):
            t0, t1 = ks[i][0], ks[i + 1][0]
            if t < t1:
                w = EASES[ks[i + 1][2]]((t - t0) / max(1e-6, t1 - t0))
                return blend(ks[i][1], ks[i + 1][1], w, self._body(i), self._body(i + 1))
        return ks[-1][1]


def moved(p: dict, dx: float = 0.0, dy: float = 0.0) -> dict:
    """The pose shifted on the stage (its planted hands and feet with it)."""
    q = dict(p)
    q["hip"] = (p["hip"][0] + dx, p["hip"][1] + dy)
    for limb in LIMBS:
        if "to" in p[limb]:
            q[limb] = dict(p[limb], to=(p[limb]["to"][0] + dx, p[limb]["to"][1] + dy))
    return q


def mirrored(p: dict, about: float = 0.0) -> dict:
    """The pose facing the other way (about x = `about`): angles and bends turned over, sides swapped."""
    q = {"hip": (2 * about - p["hip"][0], p["hip"][1]), "lean": -float(p.get("lean", 0.0)),
         "bend": -float(p.get("bend", 0.0)), "head": -float(p.get("head", 0.0))}
    for a, b in (("arm1", "arm2"), ("leg1", "leg2"), ("arm2", "arm1"), ("leg2", "leg1")):
        s = p[a]
        if "ang" in s:
            q[b] = {"ang": (-s["ang"][0], -s["ang"][1])}
        elif "to" in s:
            q[b] = dict(s, to=(2 * about - s["to"][0], s["to"][1]), bend=-s.get("bend", 1))
        else:
            q[b] = dict(s, rel=(-s["rel"][0], s["rel"][1]), bend=-s.get("bend", 1))
    for a, b in (("toe1", "toe2"), ("toe2", "toe1")):
        q[b] = 180.0 - float(p.get(a, 190.0 if a == "toe1" else -10.0))
    return q


def breathing(p: dict, t: float, depth: float = 1.0, rate: float = 0.28) -> dict:
    """Alive while still: the chest rising and falling (and the head a touch with it)."""
    s = math.sin(2 * math.pi * rate * t)
    q = dict(p)
    q["hip"] = (p["hip"][0], p["hip"][1] + 0.004 * depth * s)
    q["head"] = float(p.get("head", 0.0)) + 1.2 * depth * math.sin(2 * math.pi * rate * t - 0.8)
    q["lean"] = float(p.get("lean", 0.0)) + 0.6 * depth * s
    for limb in ("arm1", "arm2"):
        if "ang" in p[limb]:
            u, f = p[limb]["ang"]
            k = -1 if limb == "arm1" else 1
            q[limb] = {"ang": (u + k * 1.5 * depth * s, f + k * 2.0 * depth * s)}
    return q


def trembling(p: dict, t: float, amount: float = 1.0, seed: int = 0) -> dict:
    """Shaking (fear, strain): small fast moves of the body and arms."""
    if amount <= 0:
        return p
    q = dict(p)
    r = lambda k: math.sin(t * (37.0 + 5.3 * k) + seed * 1.7 + k) * math.sin(t * (23.0 + 2.1 * k) + k * 2.3)
    q["hip"] = (p["hip"][0] + 0.004 * amount * r(1), p["hip"][1] + 0.002 * amount * r(2))
    q["head"] = float(p.get("head", 0.0)) + 2.0 * amount * r(3)
    for i, limb in enumerate(("arm1", "arm2")):
        if "ang" in p[limb]:
            u, f = p[limb]["ang"]
            q[limb] = {"ang": (u + 2.5 * amount * r(4 + i), f + 3.5 * amount * r(6 + i))}
    return q


def rotated(p: dict, deg: float, about=None) -> dict:
    """The whole pose turned clockwise by deg about a point (his hip unless given): to lay a pose down on its side."""
    about = np.asarray(p["hip"] if about is None else about, float)
    r = math.radians(deg)
    turn = lambda v: np.array([v[0] * math.cos(r) + v[1] * math.sin(r), -v[0] * math.sin(r) + v[1] * math.cos(r)])
    q = dict(p)
    q["hip"] = tuple(about + turn(np.asarray(p["hip"], float) - about))
    q["lean"] = float(p.get("lean", 0.0)) + deg
    for limb in LIMBS:
        sp = p[limb]
        if "ang" in sp:
            q[limb] = {"ang": (sp["ang"][0] - deg, sp["ang"][1] - deg)}
        elif "to" in sp:
            q[limb] = dict(sp, to=tuple(about + turn(np.asarray(sp["to"], float) - about)))
        else:
            q[limb] = dict(sp, rel=tuple(turn(np.asarray(sp["rel"], float))))
    for k in ("toe1", "toe2"):
        q[k] = float(p.get(k, 190.0 if k == "toe1" else -10.0)) - deg
    return q


def lowest(p: dict) -> float:
    """The lowest point he reaches in a pose (his head, a foot, a hand, a knee)."""
    f = figure(p)
    ys = [float(np.min(l[:, 1])) for l in f["lines"]] + [float(np.min(x[:, 1])) for x in f["feet"]]
    ys += [float(c[1]) - r for c, r in f["dots"]] + [float(f["head"][0][1]) - HEAD_R]
    return min(ys)


def grounded(p: dict, y: float = 0.0) -> dict:
    """The pose lifted or lowered so its lowest point rests on y."""
    return moved(p, 0.0, y - lowest(p) + STROKE / 2)


# --- how he's drawn ----------------------------------------------------------------------------------------------------------
def curve(a, m, b, soft: float = SOFT, n: int = 18) -> np.ndarray:
    """From a through m to b: one smooth bend through m (a curve through all three), `soft` of the way from two straight
    lines to it."""
    a, m, b = (np.asarray(v, float) for v in (a, m, b))
    t = np.linspace(0, 1, n)[:, None]
    c = 2 * m - (a + b) / 2
    bez = (1 - t) ** 2 * a + 2 * (1 - t) * t * c + t ** 2 * b
    poly = np.where(t < 0.5, a + (m - a) * (t * 2), m + (b - m) * (t * 2 - 1))
    return poly + (bez - poly) * soft


def foot(ankle, toe: float, k: float = 1.0) -> np.ndarray:
    """A flat oval foot from its ankle, pointing `toe` degrees (0 = +x), k of its length (shorter while it turns)."""
    r = math.radians(toe)
    d = np.array([math.cos(r), math.sin(r)])
    n = np.array([-d[1], d[0]])
    L = FOOT_LEN * k
    c = np.asarray(ankle, float) + d * (L * 0.30) + np.array([0.0, -0.003])
    th = np.linspace(0, 2 * math.pi, 30)[:, None]
    return c + np.cos(th) * d * (L / 2) + np.sin(th) * n * (FOOT_H / 2)


def figure(p: dict) -> dict:
    """What a pose is drawn with: "lines" (open polylines), "dots" (hands: centre, radius), "feet" (closed outlines,
    filled), "head" (centre, radius: a ring, black inside), "joints" (body())."""
    j = body(p)
    lines = [curve(j["hip"], j["mid"], j["neck"], soft=1.0, n=10)]
    for limb in LIMBS:
        lines.append(curve(*j[limb]))
    dots = [(j["arm1"][2], HAND_R), (j["arm2"][2], HAND_R)]
    feet = [foot(j["leg1"][2], j["toe1"], j["toe1_len"]), foot(j["leg2"][2], j["toe2"], j["toe2_len"])]
    return {"lines": lines, "dots": dots, "feet": feet, "head": (j["head"], HEAD_R), "joints": j}


# --- poses (his own library; each scene moves and turns them) ----------------------------------------------------------------
def _stand_hip(spread: float) -> float:
    return ANKLE_UP + math.sqrt(((THIGH + SHIN) * 0.9993) ** 2 - spread ** 2)


STAND = {"hip": (0.0, _stand_hip(0.137)), "lean": 0.0, "head": 0.0,
         "arm1": {"ang": (-35.0, -25.0)}, "arm2": {"ang": (35.0, 25.0)},
         "leg1": {"to": (-0.137, ANKLE_UP), "bend": -1}, "leg2": {"to": (0.137, ANKLE_UP), "bend": 1},
         "toe1": 188.0, "toe2": -8.0}
STAND_CALM = {**STAND, "hip": (0.0, _stand_hip(0.115)), "arm1": {"ang": (-24.0, -16.0)}, "arm2": {"ang": (24.0, 16.0)},
              "leg1": {"to": (-0.115, ANKLE_UP), "bend": -1}, "leg2": {"to": (0.115, ANKLE_UP), "bend": 1}}
SCARED = {**STAND, "hip": (0.0, _stand_hip(0.09)), "head": -3.0,
          "arm1": {"ang": (-18.0, 150.0)}, "arm2": {"ang": (18.0, -150.0)},
          "leg1": {"to": (-0.09, ANKLE_UP), "bend": -1}, "leg2": {"to": (0.09, ANKLE_UP), "bend": 1}}
# (facing +x unless named otherwise)
SIT_HUG = {"hip": (0.0, 0.05), "lean": 4.0, "bend": -11.0, "head": 30.0,
           "arm1": {"to": (0.22, 0.20), "bend": -1}, "arm2": {"to": (0.24, 0.18), "bend": -1},
           "leg1": {"to": (0.23, ANKLE_UP), "bend": 1}, "leg2": {"to": (0.255, ANKLE_UP), "bend": 1},
           "toe1": 0.0, "toe2": 0.0}
CROUCH = {"hip": (0.13, 0.25), "lean": 34.0, "bend": -6.0, "head": 6.0,
          "arm1": {"ang": (30.0, 15.0)}, "arm2": {"ang": (48.0, 28.0)},
          "leg1": {"to": (0.20, ANKLE_UP), "bend": 1}, "leg2": {"to": (0.27, ANKLE_UP), "bend": 1},
          "toe1": 0.0, "toe2": 0.0}
HAND_ON_HEAD = {**STAND, "hip": (0.0, _stand_hip(0.12) - 0.01), "lean": 4.0, "head": -10.0, "bend": 3.0,
                "arm1": {"ang": (-22.0, -12.0)}, "arm2": {"rel": (0.16, 0.175), "bend": -1},
                "leg1": {"to": (-0.12, ANKLE_UP), "bend": -1}, "leg2": {"to": (0.12, ANKLE_UP), "bend": 1}}
LUNGE_LEFT = {"hip": (0.04, 0.285), "lean": -34.0, "bend": 4.0, "head": -6.0,
              "arm1": {"ang": (-58.0, -108.0)}, "arm2": {"ang": (52.0, 98.0)},
              "leg1": {"to": (-0.20, ANKLE_UP), "bend": -1}, "leg2": {"to": (0.40, ANKLE_UP + 0.004), "bend": -1},
              "toe1": 180.0, "toe2": 200.0}
WIND_UP = {"hip": (0.02, 0.33), "lean": -8.0, "bend": -4.0, "head": 4.0,
           "arm1": {"ang": (55.0, 125.0)}, "arm2": {"ang": (-55.0, 95.0)},
           "leg1": {"to": (-0.26, ANKLE_UP), "bend": 1}, "leg2": {"to": (0.20, ANKLE_UP), "bend": 1},
           "toe1": 0.0, "toe2": 0.0}
PUNCH = {"hip": (0.06, 0.32), "lean": 20.0, "bend": 3.0, "head": 2.0,
         "arm1": {"ang": (-45.0, 55.0)}, "arm2": {"ang": (96.0, 92.0)},
         "leg1": {"to": (-0.26, ANKLE_UP), "bend": 1}, "leg2": {"to": (0.27, ANKLE_UP), "bend": 1},
         "toe1": 0.0, "toe2": 0.0}
FIST_UP = {**STAND, "hip": (0.0, _stand_hip(0.16)), "head": -6.0,
           "arm1": {"ang": (-28.0, -20.0)}, "arm2": {"ang": (115.0, 160.0)},
           "leg1": {"to": (-0.16, ANKLE_UP), "bend": -1}, "leg2": {"to": (0.16, ANKLE_UP), "bend": 1}}


# --- the library's poses (2026-12-11): side views face +x, front views face us; at x = 0 on flat ground (y = 0) ----------
def _sit_hip(h: float) -> tuple:
    return (-0.03, h + 0.035)


def sit_on(h: float, lean: float = 2.0, feet_x: float = 0.24) -> dict:
    """Sitting upright on a seat `h` high (a chair, a bed's edge, a bench), facing +x, hands on his thighs."""
    hip = _sit_hip(h)
    return {"hip": hip, "lean": lean, "bend": -2.0, "head": 4.0,
            "arm1": {"to": (hip[0] + 0.17, hip[1] + 0.03), "bend": -1}, "arm2": {"to": (hip[0] + 0.20, hip[1] + 0.025),
                                                                                   "bend": -1},
            "leg1": {"to": (feet_x - 0.03, ANKLE_UP), "bend": 1}, "leg2": {"to": (feet_x, ANKLE_UP), "bend": 1},
            "toe1": 0.0, "toe2": 0.0}


def slump_on(h: float) -> dict:
    """Sitting slumped: back bowed, head hanging, arms hanging between his knees."""
    p = sit_on(h, lean=20.0)
    hip = p["hip"]
    return {**p, "bend": -14.0, "head": 34.0, "arm1": {"ang": (14.0, 4.0)}, "arm2": {"ang": (22.0, 10.0)},
            "leg1": {"to": (0.20, ANKLE_UP), "bend": 1}, "leg2": {"to": (0.25, ANKLE_UP), "bend": 1}, "hip": hip}


def head_in_hands_on(h: float) -> dict:
    """Sitting bent over, elbows on his knees, his face in his hands."""
    p = sit_on(h, lean=40.0, feet_x=0.22)
    return {**p, "bend": -6.0, "head": 34.0, "arm1": {"rel": (0.19, -0.045), "bend": -1},
            "arm2": {"rel": (0.215, -0.035), "bend": -1}}


def phone_on(h: float) -> dict:
    """Sitting hunched over his phone, both hands holding it at his chest, head bowed to it."""
    p = sit_on(h, lean=16.0)
    return {**p, "bend": -10.0, "head": 30.0, "arm1": {"rel": (0.15, -0.10), "bend": -1},
            "arm2": {"rel": (0.17, -0.09), "bend": -1}}


def read_on(h: float) -> dict:
    """Sitting holding a book up in both hands, reading."""
    p = sit_on(h, lean=4.0)
    return {**p, "head": 16.0, "arm1": {"rel": (0.17, -0.02), "bend": -1}, "arm2": {"rel": (0.20, 0.0), "bend": -1}}


STAND_SIDE = {"hip": (0.0, _stand_hip(0.055)), "lean": 1.0, "bend": 0.0, "head": 2.0,
              "arm1": {"ang": (-5.0, 3.0)}, "arm2": {"ang": (7.0, 14.0)},
              "leg1": {"to": (-0.055, ANKLE_UP), "bend": 1}, "leg2": {"to": (0.055, ANKLE_UP), "bend": 1},
              "toe1": 0.0, "toe2": 0.0}
HEAD_DOWN = {**STAND_SIDE, "hip": (-0.01, _stand_hip(0.05) - 0.008), "lean": 12.0, "bend": -16.0, "head": 58.0,
             "arm1": {"ang": (3.0, 6.0)}, "arm2": {"ang": (8.0, 12.0)}}
DEEP_IN = {**STAND_CALM, "head": -10.0, "arm1": {"ang": (-30.0, -22.0)}, "arm2": {"ang": (30.0, 22.0)},
           "hip": (0.0, _stand_hip(0.115) + 0.006)}
SHRUG = {**STAND, "hip": (0.0, _stand_hip(0.12)), "head": 8.0,
         "arm1": {"ang": (-28.0, -105.0)}, "arm2": {"ang": (28.0, 105.0)},
         "leg1": {"to": (-0.12, ANKLE_UP), "bend": -1}, "leg2": {"to": (0.12, ANKLE_UP), "bend": 1}}
CROSS_ARMS = {**STAND, "hip": (0.0, _stand_hip(0.14)), "head": -4.0,
              "arm1": {"rel": (0.095, -0.13), "bend": -1}, "arm2": {"rel": (-0.10, -0.115), "bend": 1},
              "leg1": {"to": (-0.14, ANKLE_UP), "bend": -1}, "leg2": {"to": (0.14, ANKLE_UP), "bend": 1}}
ARMS_UP = {**STAND, "hip": (0.0, _stand_hip(0.17)), "head": 0.0,
           "arm1": {"ang": (-136.0, -139.0)}, "arm2": {"ang": (136.0, 139.0)},
           "leg1": {"to": (-0.17, ANKLE_UP), "bend": -1}, "leg2": {"to": (0.17, ANKLE_UP), "bend": 1}}
REACH = {**STAND_SIDE, "hip": (0.0, _stand_hip(0.11)), "lean": 9.0, "head": 0.0,
         "arm1": {"ang": (-12.0, -4.0)}, "arm2": {"ang": (78.0, 86.0)},
         "leg1": {"to": (-0.10, ANKLE_UP), "bend": 1}, "leg2": {"to": (0.13, ANKLE_UP), "bend": 1}}
STEP_BACK = {**STAND_SIDE, "hip": (-0.07, _stand_hip(0.13) - 0.01), "lean": -12.0, "bend": -5.0, "head": -10.0,
             "arm1": {"rel": (0.12, -0.03), "bend": -1}, "arm2": {"rel": (0.16, 0.0), "bend": -1},
             "leg1": {"to": (-0.24, ANKLE_UP), "bend": 1}, "leg2": {"to": (0.03, ANKLE_UP), "bend": 1}}
BLOCK = {**STAND_SIDE, "hip": (0.0, _stand_hip(0.16) - 0.02), "lean": 6.0, "bend": -4.0, "head": 14.0,
         "arm1": {"rel": (0.20, 0.13), "bend": -1}, "arm2": {"rel": (0.22, 0.08), "bend": -1},
         "leg1": {"to": (-0.17, ANKLE_UP), "bend": 1}, "leg2": {"to": (0.15, ANKLE_UP), "bend": 1}}
PUSH = {"hip": (-0.06, 0.37), "lean": 42.0, "bend": 3.0, "head": -18.0,
        "arm1": {"rel": (0.26, 0.07), "bend": -1}, "arm2": {"rel": (0.27, 0.10), "bend": -1},
        "leg1": {"to": (-0.40, ANKLE_UP), "bend": 1}, "leg2": {"to": (0.03, ANKLE_UP), "bend": 1},
        "toe1": -20.0, "toe2": 0.0}
CHAIN_PULL = {**STAND, "hip": (0.0, _stand_hip(0.19) - 0.02), "head": -6.0,
              "arm1": {"ang": (-78.0, -92.0)}, "arm2": {"ang": (78.0, 92.0)},
              "leg1": {"to": (-0.19, ANKLE_UP), "bend": -1}, "leg2": {"to": (0.19, ANKLE_UP), "bend": 1}}
CHAIN_HOLD = {**CHAIN_PULL, "arm1": {"ang": (-40.0, 30.0)}, "arm2": {"ang": (40.0, -30.0)}, "head": 10.0}
THROW_BACK = {**STAND_SIDE, "hip": (-0.03, _stand_hip(0.16)), "lean": -10.0, "head": -4.0,
              "arm1": {"ang": (40.0, 60.0)}, "arm2": {"ang": (-120.0, -160.0)},
              "leg1": {"to": (-0.20, ANKLE_UP), "bend": 1}, "leg2": {"to": (0.12, ANKLE_UP), "bend": 1}}
THROW_OUT = {**STAND_SIDE, "hip": (0.04, _stand_hip(0.17)), "lean": 18.0, "head": 0.0,
             "arm1": {"ang": (-30.0, -20.0)}, "arm2": {"ang": (112.0, 100.0)},
             "leg1": {"to": (-0.18, ANKLE_UP), "bend": 1}, "leg2": {"to": (0.16, ANKLE_UP), "bend": 1}}
KNEEL_ONE = {"hip": (-0.02, 0.245), "lean": 6.0, "bend": -6.0, "head": 24.0,
             "arm1": {"ang": (6.0, 14.0)}, "arm2": {"rel": (0.20, -0.12), "bend": -1},
             "leg1": {"ang": (-12.0, -90.0)}, "leg2": {"to": (0.20, ANKLE_UP), "bend": 1}, "toe1": 180.0, "toe2": 0.0}
KNEES = {"hip": (0.0, 0.245), "lean": 4.0, "bend": -8.0, "head": 30.0,
         "arm1": {"ang": (4.0, 8.0)}, "arm2": {"ang": (10.0, 16.0)},
         "leg1": {"ang": (-2.0, -90.0)}, "leg2": {"ang": (2.0, -90.0)}, "toe1": 180.0, "toe2": 180.0}
ALL_FOURS = {"hip": (-0.02, 0.24), "lean": 62.0, "bend": -10.0, "head": 34.0,
             "arm1": {"to": (0.26, 0.02), "bend": -1}, "arm2": {"to": (0.30, 0.02), "bend": -1},
             "leg1": {"ang": (-4.0, -90.0)}, "leg2": {"ang": (0.0, -90.0)}, "toe1": 180.0, "toe2": 180.0}
LIE_BACK = {"hip": (0.0, 0.045), "lean": -90.0, "bend": 0.0, "head": 0.0,
            "arm1": {"to": (0.04, 0.03), "bend": 1}, "arm2": {"to": (0.08, 0.035), "bend": 1},
            "leg1": {"to": (0.42, ANKLE_UP), "bend": 1}, "leg2": {"to": (0.43, ANKLE_UP + 0.006), "bend": 1},
            "toe1": 80.0, "toe2": 85.0}
PLANK_UP = {"hip": (-0.15, 0.18), "lean": 68.0, "bend": 0.0, "head": 6.0,
            "arm1": {"to": (0.08, 0.02), "bend": -1}, "arm2": {"to": (0.11, 0.02), "bend": -1},
            "leg1": {"to": (-0.56, ANKLE_UP), "bend": 1}, "leg2": {"to": (-0.55, ANKLE_UP + 0.004), "bend": 1},
            "toe1": -70.0, "toe2": -70.0}
PLANK_DOWN = {**PLANK_UP, "hip": (-0.15, 0.135), "lean": 76.0, "head": -4.0}
SQUAT_DOWN = {"hip": (-0.10, 0.25), "lean": 34.0, "bend": -4.0, "head": -16.0,
              "arm1": {"ang": (78.0, 82.0)}, "arm2": {"ang": (84.0, 88.0)},
              "leg1": {"to": (-0.03, ANKLE_UP), "bend": 1}, "leg2": {"to": (0.02, ANKLE_UP), "bend": 1},
              "toe1": 0.0, "toe2": 0.0}
SQUAT_UP = {**STAND_SIDE, "hip": (0.0, _stand_hip(0.025)), "arm1": {"ang": (78.0, 82.0)},
            "arm2": {"ang": (84.0, 88.0)}, "leg1": {"to": (-0.03, ANKLE_UP), "bend": 1},
            "leg2": {"to": (0.02, ANKLE_UP), "bend": 1}}
CURL_DOWN = {**STAND_SIDE, "arm2": {"ang": (4.0, 6.0)}, "arm1": {"ang": (-8.0, -2.0)}}
CURL_UP = {**STAND_SIDE, "lean": -2.0, "arm2": {"ang": (8.0, 150.0)}, "arm1": {"ang": (-8.0, -2.0)}}
MEDITATE = {"hip": (0.0, 0.085), "lean": 0.0, "bend": 0.0, "head": -2.0,
            "arm1": {"to": (-0.20, 0.10), "bend": -1}, "arm2": {"to": (0.20, 0.10), "bend": 1},
            "leg1": {"ang": (-77.0, 90.0)}, "leg2": {"ang": (77.0, -90.0)}, "toe1": 30.0, "toe2": 150.0}
LAUGH = {**STAND, "hip": (0.0, _stand_hip(0.13)), "lean": -4.0, "head": -16.0,
         "arm1": {"ang": (-30.0, -20.0)}, "arm2": {"rel": (-0.05, -0.17), "bend": 1},
         "leg1": {"to": (-0.13, ANKLE_UP), "bend": -1}, "leg2": {"to": (0.13, ANKLE_UP), "bend": 1}}
TALK = {**STAND_SIDE, "hip": (0.0, _stand_hip(0.08)), "head": -2.0,
        "arm1": {"ang": (-6.0, 4.0)}, "arm2": {"ang": (22.0, 85.0)},
        "leg1": {"to": (-0.08, ANKLE_UP), "bend": 1}, "leg2": {"to": (0.08, ANKLE_UP), "bend": 1}}
POINT = {**STAND_SIDE, "hip": (0.0, _stand_hip(0.10)), "lean": 4.0, "head": -4.0,
         "arm1": {"ang": (-8.0, -2.0)}, "arm2": {"ang": (86.0, 90.0)},
         "leg1": {"to": (-0.09, ANKLE_UP), "bend": 1}, "leg2": {"to": (0.11, ANKLE_UP), "bend": 1}}
WAVE = {**STAND, "hip": (0.0, _stand_hip(0.12)), "head": 6.0,
        "arm1": {"ang": (-24.0, -16.0)}, "arm2": {"ang": (108.0, 160.0)},
        "leg1": {"to": (-0.12, ANKLE_UP), "bend": -1}, "leg2": {"to": (0.12, ANKLE_UP), "bend": 1}}
HUG = {**STAND_SIDE, "hip": (0.0, _stand_hip(0.07)), "lean": 2.0, "head": 3.0,
       "arm1": {"rel": (0.33, -0.10), "bend": -1}, "arm2": {"rel": (0.37, -0.06), "bend": -1},
       "leg1": {"to": (-0.07, ANKLE_UP), "bend": 1}, "leg2": {"to": (0.08, ANKLE_UP), "bend": 1}}
PHONE_STAND = {**STAND_SIDE, "lean": 5.0, "bend": -6.0, "head": 32.0,
               "arm1": {"rel": (0.12, -0.11), "bend": -1}, "arm2": {"rel": (0.14, -0.10), "bend": -1}}
CURL = grounded(rotated(SIT_HUG, -88.0))
