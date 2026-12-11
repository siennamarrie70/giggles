"""The stickman's moves (2026-12-11): every move in stick_words.MOVES made into motion for a beat's time, not keyed by
hand. A move starts from wherever he is (the last move's end pose: he never jumps), then gives back:

    keys    his poses over time (stick_rig.Track), feet planted where they stand
    mods    live touches over the keys: breathing, trembling, rocking, looking round, a hand writing
    events  what happens when (a step, a blow landing, a chain snapping): the sound and the effects follow them
    fx      effects the move brings with it (sparks from a back foot, a starburst on a fist, dust on landing)
    holds   a prop in his hands (a phone, a book, a chain, a dumbbell)
    end     where he is after it: x, which way he faces, how he is ("floor", "sit", "lie", ...)

Side-view poses face +x (face = +1); face = -1 turns them round. Stage units: his height 1, the ground y = 0."""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

import stick_rig as R
import stick_words as SW

A = R.ANKLE_UP
UP = ("floor",)                                    # states he can walk away from without getting up
SEATED = ("sit", "sit_floor", "chair", "sit_bed")
LOW = SEATED + ("lie", "lie_bed", "knees", "kneel", "plank")


def flat(x: float) -> float:
    return 0.0


@dataclass
class Ctx:
    """Where a move starts. seat: (x, height, face) of somewhere to sit (none: the ground); bed: (x0, x1, top, pillow
    side -1/+1); desk: the desk's anchors (stick_places); target: x of what he faces or goes for (a shadow, a door,
    someone); to: x a walk ends at."""
    t0: float
    t1: float
    x: float = 0.0
    face: int = 1
    pose: dict | None = None
    on: str = "floor"
    ground: object = flat
    seat: tuple | None = None
    bed: tuple | None = None
    desk: dict | None = None
    target: float | None = None
    to: float | None = None
    seed: int = 0


@dataclass
class Motion:
    name: str
    t0: float
    t1: float
    keys: list = field(default_factory=list)
    mods: list = field(default_factory=list)
    events: list = field(default_factory=list)
    fx: list = field(default_factory=list)
    holds: list = field(default_factory=list)     # (prop, hand: "arm1" | "arm2" | "both", from, until)
    x: float = 0.0
    face: int = 1
    on: str = "floor"
    _track: object = None

    @property
    def track(self) -> R.Track:
        if self._track is None:
            self._track = R.Track(self.keys)
        return self._track

    def pose(self, t: float) -> dict:
        p = self.track.at(t)
        for a, b, kind, kw in self.mods:
            if not a <= t <= b:
                continue
            env = min(1.0, (t - a) / 0.3, (b - t) / 0.3) if kw.get("soft", True) else 1.0
            if kind == "breath":
                p = R.breathing(p, t, kw.get("depth", 1.0) * env, kw.get("rate", 0.3))
            elif kind == "tremble":
                p = R.trembling(p, t, kw.get("amount", 0.7) * env, kw.get("seed", 0))
            elif kind == "rock":
                p = dict(p, lean=p.get("lean", 0.0) + kw["amp"] * env * math.sin(2 * math.pi * (t - a) / kw["period"]))
            elif kind == "fn":
                p = kw["fn"](p, t)
        return p

    @property
    def end(self) -> dict:
        return self.keys[-1][1]

    def held(self, t: float) -> list:
        return [(prop, hand) for prop, hand, a, b in self.holds if a <= t <= b]


# --- putting a pose made at x = 0 (facing +x, flat ground) where he is -------------------------------------------------
def put(p: dict, x: float, face: int = 1, y: float = 0.0) -> dict:
    return R.moved(R.mirrored(p) if face < 0 else p, x, y)


def _start(ctx: Ctx, first: dict, blend: float = 0.35, ease: str = "io") -> tuple[list, float]:
    """The keys into a move's first pose from his pose now (a new scene starts on it at once)."""
    if ctx.pose is None:
        return [(ctx.t0, first, "lin")], ctx.t0
    return [(ctx.t0, ctx.pose, "lin"), (ctx.t0 + blend, first, ease)], ctx.t0 + blend


def _standing(ctx: Ctx) -> tuple[list, float, dict | None]:
    """Keys getting him onto his feet if he's sitting, lying or kneeling (else nothing): (keys, when he's up, pose)."""
    if ctx.pose is None or ctx.on in UP:
        return [], ctx.t0, ctx.pose
    y = ctx.ground(ctx.x)
    mid = put({"hip": (0.06, 0.27), "lean": 30.0, "bend": -6.0, "head": 4.0, "arm1": {"ang": (30.0, 20.0)},
               "arm2": {"ang": (44.0, 30.0)}, "leg1": {"to": (0.04, A), "bend": 1}, "leg2": {"to": (0.12, A), "bend": 1},
               "toe1": 0.0, "toe2": 0.0}, ctx.x, ctx.face, y)
    up = put(R.STAND_SIDE, ctx.x, ctx.face, y)
    keys = [(ctx.t0, ctx.pose, "lin"), (ctx.t0 + 0.5, mid, "io"), (ctx.t0 + 0.95, up, "out")]
    return keys, ctx.t0 + 0.95, up


def _begin(ctx: Ctx, first: dict, blend: float = 0.35, ease: str = "io", stand: bool = True) -> tuple[list, float]:
    """Into a standing move: up first if he's down, then into its first pose."""
    keys, t, now = _standing(ctx) if stand else ([], ctx.t0, ctx.pose)
    if not keys:
        return _start(ctx, first, blend, ease)
    return keys + [(t + blend, first, ease)], t + blend


def _hold(m: Motion, t: float, pose: dict, breath: float = 1.0, rate: float = 0.3):
    """Holding a pose from t to the beat's end, breathing."""
    if t < m.t1:
        m.keys.append((m.t1, pose, "lin"))
        if breath > 0:
            m.mods.append((t, m.t1, "breath", dict(depth=breath, rate=rate)))


def _seat_of(ctx: Ctx) -> tuple[float, float, int]:
    """(x, height, face) of where he sits: the place's seat, else the ground where he is."""
    if ctx.seat is not None:
        return ctx.seat
    return ctx.x, ctx.ground(ctx.x), ctx.face


# --- walking ---------------------------------------------------------------------------------------------------------
GAITS = {   # T (s a step), stride, lean, head, bend, arm swing (deg), elbow (deg), lift (knee), bounce
    "walk": dict(T=0.50, stride=0.29, lean=4.0, head=2.0, bend=0.0, swing=22.0, elbow=14.0, lift=0.07, bounce=0.0),
    "heavy_walk": dict(T=0.78, stride=0.16, lean=12.0, head=40.0, bend=-12.0, swing=7.0, elbow=4.0, lift=0.035,
                       bounce=0.0),
    "run": dict(T=0.30, stride=0.42, lean=19.0, head=-2.0, bend=2.0, swing=48.0, elbow=80.0, lift=0.16, bounce=0.035),
    "sprint": dict(T=0.24, stride=0.52, lean=29.0, head=-6.0, bend=3.0, swing=62.0, elbow=88.0, lift=0.20,
                   bounce=0.045),
    "climb_slope": dict(T=0.78, stride=0.30, lean=30.0, head=-4.0, bend=0.0, swing=26.0, elbow=30.0, lift=0.17,
                        bounce=0.0),
    "climb_stairs": dict(T=0.70, stride=0.26, lean=12.0, head=-2.0, bend=0.0, swing=22.0, elbow=20.0, lift=0.13,
                         bounce=0.0),
}


def _walk(ctx: Ctx, gait: str, m: Motion) -> None:
    g = GAITS[gait]
    d = 1 if (ctx.to is None and ctx.face >= 0) or (ctx.to is not None and ctx.to >= ctx.x) else -1
    gy = ctx.ground
    plant = lambda x: (x, gy(x) + A)
    L = R.THIGH + R.SHIN
    up_keys, t, now = _standing(ctx)
    m.keys += up_keys
    if now is not None and ctx.on not in UP:
        ctx = Ctx(**{**ctx.__dict__, "pose": now, "on": "floor", "t0": t})
    x = ctx.x
    feet = {"leg1": plant(x - d * g["stride"] * 0.25), "leg2": plant(x + d * g["stride"] * 0.25)}
    toe = 0.0 if d > 0 else 180.0

    def arms(front_leg: str, k: float) -> dict:
        """Arms swinging against the legs (k: -1..1 how far the swing is)."""
        arm_f = "arm1" if front_leg == "leg2" else "arm2"
        arm_b = "arm2" if arm_f == "arm1" else "arm1"
        s, e = g["swing"] * k, g["elbow"]
        return {arm_f: {"ang": (d * s, d * (s + e))}, arm_b: {"ang": (-d * s * 0.85, d * (-s * 0.85 + e * 0.6))}}

    def stance(back: str, front: str) -> dict:
        bk, fr_ = feet[back], feet[front]
        hx = (bk[0] + fr_[0]) / 2 + d * 0.02
        hy = min(bk[1] + math.sqrt(max(0.0, (L * 0.965) ** 2 - (hx - bk[0]) ** 2)),
                 fr_[1] + math.sqrt(max(0.0, (L * 0.965) ** 2 - (hx - fr_[0]) ** 2)))
        p = {"hip": (hx, hy), "lean": d * g["lean"], "bend": d * g["bend"], "head": d * g["head"],
             back: {"to": bk, "bend": d}, front: {"to": fr_, "bend": d, "lift": 0.0}, "toe1": toe, "toe2": toe}
        p.update(arms(front, 1.0))
        return p

    def passing(support: str, swing: str, target) -> dict:
        sp = feet[support]
        hy = sp[1] + L * 0.955 + g["bounce"]
        air = g["bounce"] > 0
        sup = {"to": (sp[0] - d * 0.02, sp[1] + (0.03 if air else 0.0)), "bend": d}
        sw_x = sp[0] + d * 0.10
        sw = {"to": (sw_x, max(sp[1], gy(sw_x) + A) + g["lift"]), "bend": d}   # (lifted off the ground under it)
        p = {"hip": (sp[0] + d * 0.02, hy), "lean": d * (g["lean"] - 2), "bend": d * g["bend"],
             "head": d * g["head"], support: sup, swing: sw, "toe1": toe, "toe2": toe}
        p.update(arms(swing, 0.15))
        return p

    first = stance("leg1" if d > 0 else "leg2", "leg2" if d > 0 else "leg1")
    if m.keys:
        m.keys.append((t + 0.35, first, "io"))
        t += 0.35
    else:
        k, t = _start(Ctx(**{**ctx.__dict__, "t0": t}), first)
        m.keys += k
    swing = "leg1" if d > 0 else "leg2"
    T = g["T"]
    while t + T <= m.t1 + 1e-6:
        support = "leg2" if swing == "leg1" else "leg1"
        target = plant(feet[support][0] + d * g["stride"])
        if ctx.to is not None and (target[0] - ctx.to) * d > 0.12:
            break
        mid = passing(support, swing, target)
        feet[swing] = target
        m.keys += [(t + T * 0.5, mid, "io"), (t + T, stance(support, swing), "io")]
        m.events.append((t + T, "step", dict(at=target, heavy=gait == "heavy_walk", run=gait in ("run", "sprint"))))
        if gait == "climb_slope":
            m.fx.append(dict(fx="pebbles", t0=t + T * 0.4, t1=t + T * 0.4 + 1.4, at=target, seed=len(m.events)))
        t += T
        swing = support
    end_x = (feet["leg1"][0] + feet["leg2"][0]) / 2
    stop = put(R.STAND_SIDE, end_x, d, gy(end_x))
    if t < m.t1:
        m.keys.append((min(m.t1, t + 0.4), stop, "io"))
        _hold(m, min(m.t1, t + 0.4), stop, 1.6 if gait in ("run", "sprint", "climb_slope") else 1.0, 0.45)
    if gait == "sprint":
        m.fx.append(dict(fx="speed_lines", t0=m.t0, t1=t, joint="chest"))
        m.fx.append(dict(fx="dust", t0=m.t0, t1=t, joint="feet", every=T))
    m.x, m.face, m.on = end_x, d, "floor"


# --- the moves -------------------------------------------------------------------------------------------------------
def _pose_move(ctx: Ctx, m: Motion, pose: dict, breath=1.0, rate=0.3, blend=0.45, ease="io", stand=True):
    keys, t = _begin(ctx, pose, blend, ease, stand)
    m.keys += keys
    _hold(m, t, pose, breath, rate)
    return t


def make(name: str, ctx: Ctx) -> Motion:
    """The move `name` from ctx.t0 to ctx.t1."""
    name = SW.name_of("move", name) or "stand"
    m = Motion(name, ctx.t0, ctx.t1, x=ctx.x, face=ctx.face, on=SW.MOVES[name].get("on", "floor"))
    x, d, y = ctx.x, ctx.face, ctx.ground(ctx.x)
    P = lambda pose, xx=None, dd=None, yy=None: put(pose, x if xx is None else xx, d if dd is None else dd,
                                                   y if yy is None else yy)
    t0 = ctx.t0
    if name in GAITS:
        _walk(ctx, name, m)
        return m
    if name == "walk" or name == "heavy_walk":   # (in GAITS; kept for clarity)
        _walk(ctx, name, m)
    elif name == "stand":
        _pose_move(ctx, m, P(R.STAND), 1.0, 0.28)
    elif name == "stand_calm":
        _pose_move(ctx, m, P(R.STAND_CALM), 1.3, 0.22)
    elif name == "deep_breath":
        calm, inn = P(R.STAND_CALM), P(R.DEEP_IN)
        keys, t = _begin(ctx, calm, 0.4)
        m.keys += keys + [(t + 1.2, inn, "io"), (t + 2.5, calm, "io")]
        m.events += [(t + 0.1, "inhale", {}), (t + 1.45, "exhale", {})]
        _hold(m, t + 2.5, calm, 1.0, 0.25)
    elif name == "sit_hug":
        p = P(R.SIT_HUG)
        _pose_move(ctx, m, p, 1.0, 0.3, blend=0.8, stand=False)
        m.mods.append((t0, ctx.t1, "rock", dict(amp=2.6, period=2.6)))
        m.events.append((t0 + 0.2, "rustle", {}))
    elif name == "head_down":
        _pose_move(ctx, m, P(R.HEAD_DOWN), 1.6, 0.25, blend=0.7)
    elif name == "hand_on_head":
        _pose_move(ctx, m, P(R.HAND_ON_HEAD), 2.4, 0.55, blend=0.45)
    elif name in ("head_in_hands", "slump", "sit_down", "read", "scroll_phone"):
        sx, sh, sd = _seat_of(ctx)
        if name == "scroll_phone" and ctx.seat is None and ctx.on in UP:
            p = P(R.PHONE_STAND)
            _pose_move(ctx, m, p, 0.7, 0.25, blend=0.5)
            m.on = "floor"
        else:
            build = {"head_in_hands": R.head_in_hands_on, "slump": R.slump_on, "sit_down": R.sit_on,
                     "read": R.read_on, "scroll_phone": R.phone_on}[name]
            p = put(build(sh), sx, sd)
            if ctx.on in SEATED and ctx.pose is not None:
                _pose_move(ctx, m, p, 1.0, 0.3, blend=0.6, stand=False)
            else:
                mid = put({**R.sit_on(sh + 0.12), "lean": 24.0}, sx, sd)
                keys, t = _start(ctx, mid, 0.45)
                m.keys += keys + [(t + 0.45, p, "out")]
                m.events.append((t + 0.4, "sit", {}))
                _hold(m, t + 0.45, p, 1.0, 0.3)
            m.x, m.face, m.on = sx, sd, "sit_floor" if ctx.seat is None else "sit"
        if name == "head_in_hands":
            m.mods.append((t0 + 0.6, ctx.t1, "tremble", dict(amount=0.25, seed=ctx.seed)))
        if name == "read":
            m.holds.append(("book", "both", t0, ctx.t1))
            m.events += [(t, "page", {}) for t in np.arange(t0 + 1.8, ctx.t1 - 0.4, 2.6)]
        if name == "scroll_phone":
            m.holds.append(("phone", "both", t0, ctx.t1))
            m.mods.append((t0, ctx.t1, "fn", dict(fn=_thumb, soft=False)))
            m.events += [(t, "tap", {}) for t in np.arange(t0 + 0.9, ctx.t1 - 0.2, 1.1)]
    elif name == "kneel":
        _pose_move(ctx, m, P(R.KNEEL_ONE), 1.2, 0.3, blend=0.9, ease="io", stand=False)
        m.events.append((t0 + 0.8, "thud", dict(soft=True)))
    elif name == "fall_to_knees":
        keys, t = _start(ctx, P(R.STAND_SIDE), 0.25)
        m.keys += keys + [(t + 0.45, P(R.KNEES), "in"), (t + 1.25, P(R.ALL_FOURS), "io")]
        m.events += [(t + 0.45, "thud", {}), (t + 1.2, "thud", dict(soft=True))]
        m.fx.append(dict(fx="dust", t0=t + 0.45, t1=t + 0.46, joint="knees"))
        _hold(m, t + 1.25, P(R.ALL_FOURS), 2.0, 0.5)
    elif name == "curl_up":
        _pose_move(ctx, m, P(R.CURL), 0.8, 0.25, blend=1.0, stand=False)
        m.mods.append((t0 + 1.0, ctx.t1, "tremble", dict(amount=0.2, seed=ctx.seed)))
    elif name == "tremble":
        _pose_move(ctx, m, P(R.SCARED), 0.0, blend=0.4, ease="out")
        m.mods.append((t0 + 0.2, ctx.t1, "tremble", dict(amount=0.8, seed=ctx.seed)))
    elif name == "look_around":
        p = P(R.STAND)
        _pose_move(ctx, m, p, 1.0, 0.3, blend=0.4)
        m.mods.append((t0, ctx.t1, "fn", dict(fn=_looking(t0), soft=False)))
    elif name == "step_back":
        back = P(R.STEP_BACK, x - d * 0.12)
        keys, t = _begin(ctx, back, 0.42, "out")
        m.keys += keys
        m.events.append((ctx.t0 + 0.1, "scuff", {}))
        _hold(m, t, back, 0.0)
        m.mods.append((t, ctx.t1, "tremble", dict(amount=0.6, seed=ctx.seed)))
        m.x = x - d * 0.12
    elif name == "turn_away":
        front = P(R.STAND)
        away = P(R.HEAD_DOWN, dd=-d)
        keys, t = _begin(ctx, front, 0.35)
        m.keys += keys + [(t + 0.5, away, "io")]
        m.events.append((t, "rustle", {}))
        _hold(m, t + 0.5, away, 1.2, 0.25)
        m.face = -d
    elif name == "reach_out":
        _pose_move(ctx, m, P(R.REACH), 0.8, 0.3, blend=0.65, ease="out")
    elif name == "shrug":
        keys, t = _begin(ctx, P(R.STAND), 0.3)
        m.keys += keys + [(t + 0.3, P(R.SHRUG), "back"), (t + 0.9, P(R.SHRUG), "lin"), (t + 1.3, P(R.STAND), "io")]
        _hold(m, t + 1.3, P(R.STAND), 1.0)
    elif name == "cross_arms":
        _pose_move(ctx, m, P(R.CROSS_ARMS), 0.9, 0.25, blend=0.5)
    elif name == "jump":
        crouch = P({**R.SQUAT_DOWN, "arm1": {"ang": (-40.0, -20.0)}, "arm2": {"ang": (-30.0, -10.0)}})
        air = P({**R.ARMS_UP, "leg1": {"to": (-0.10, 0.12), "bend": -1}, "leg2": {"to": (0.10, 0.12), "bend": 1}},
                yy=y + 0.38)
        land = P(R.SQUAT_DOWN)
        keys, t = _begin(ctx, P(R.STAND_SIDE), 0.25)
        m.keys += keys + [(t + 0.35, crouch, "io"), (t + 0.62, air, "out"), (t + 0.92, land, "in"),
                          (t + 1.35, P(R.STAND_SIDE), "io")]
        m.events += [(t + 0.4, "whoosh", {}), (t + 0.92, "land", dict(at=(x, y)))]
        m.fx.append(dict(fx="dust", t0=t + 0.92, t1=t + 0.93, joint="feet"))
        _hold(m, t + 1.35, P(R.STAND_SIDE), 1.6, 0.5)
    elif name == "lunge":
        lunge = P(R.mirrored(R.LUNGE_LEFT))
        keys, t = _begin(ctx, lunge, 0.45, "back")
        m.keys += keys
        _hold(m, t, lunge, 0.0)
        m.mods.append((t, ctx.t1, "tremble", dict(amount=0.45, seed=ctx.seed + 2)))
        m.events += [(ctx.t0 + 0.05, "whoosh", {})] + [(s, "scrape", {}) for s in np.arange(t, ctx.t1 - 0.3, 1.2)]
        m.fx.append(dict(fx="sparks", t0=t, t1=ctx.t1, joint="back_foot"))
    elif name == "wind_up":
        p = P(R.WIND_UP)
        _pose_move(ctx, m, p, 0.0, blend=0.5)
        m.mods.append((t0 + 0.5, ctx.t1, "tremble", dict(amount=0.35, seed=ctx.seed)))
    elif name == "punch":
        wind, hit = P(R.WIND_UP), P(R.PUNCH)
        keys, t = _begin(ctx, wind, 0.32)
        at = t + 0.24
        m.keys += keys + [(at, hit, "snap"), (at + 0.4, P(R.moved(R.PUNCH, 0.01)), "out"),
                          (at + 1.0, P(R.STAND_CALM), "io")]
        m.events += [(t - 0.05, "whoosh", {}), (at, "hit", {})]
        m.fx += [dict(fx="speed_lines", t0=t, t1=at + 0.05, joint="fist_path"),
                 dict(fx="burst", t0=at, t1=at + 0.65, joint="fist"), dict(fx="flash", t0=at, t1=at + 0.3, amount=0.2),
                 dict(fx="shake", t0=at, t1=at + 0.5, amount=1.0)]
        _hold(m, at + 1.0, P(R.STAND_CALM), 1.4, 0.4)
    elif name == "block":
        p = P(R.BLOCK)
        _pose_move(ctx, m, p, 0.0, blend=0.28, ease="snap")
        m.mods.append((t0 + 0.3, ctx.t1, "tremble", dict(amount=0.5, seed=ctx.seed)))
        m.events.append((t0 + 0.25, "whoosh", {}))
    elif name == "push":
        px = (ctx.target - d * 0.42) if ctx.target is not None else x
        p = P(R.PUSH, px)
        keys, t = _begin(ctx, p, 0.6)
        m.keys += keys
        _hold(m, t, p, 0.0)
        m.mods.append((t, ctx.t1, "tremble", dict(amount=0.6, seed=ctx.seed)))
        m.events += [(t, "strain", {})] + [(s, "scrape", {}) for s in np.arange(t + 0.6, ctx.t1 - 0.3, 1.3)]
        m.x = px
    elif name == "break_chain":
        hold_p, pull = P(R.CHAIN_HOLD), P(R.CHAIN_PULL)
        strain = P(R.blend(R.CHAIN_HOLD, R.CHAIN_PULL, 0.55))
        keys, t = _begin(ctx, hold_p, 0.35)
        snap = t + 1.25
        m.keys += keys + [(snap - 0.05, strain, "io"), (snap + 0.12, pull, "snap")]
        m.mods.append((t + 0.2, snap, "tremble", dict(amount=0.9, seed=ctx.seed, soft=False)))
        m.holds.append(("chain", "both", ctx.t0, snap))
        m.events += [(t + 0.3, "strain", {}), (snap, "snap", {})]
        m.fx += [dict(fx="chain_snap", t0=snap, t1=snap + 1.2, joint="chest"),
                 dict(fx="burst", t0=snap, t1=snap + 0.65, joint="chest", size=0.22),
                 dict(fx="flash", t0=snap, t1=snap + 0.3, amount=0.15)]
        _hold(m, snap + 0.12, pull, 1.6, 0.45)
    elif name == "throw_phone":
        hold_p = P(R.PHONE_STAND)
        keys, t = _begin(ctx, hold_p, 0.3)
        at = t + 0.62
        m.keys += keys + [(t + 0.45, P(R.THROW_BACK), "io"), (at, P(R.THROW_OUT), "snap"),
                          (at + 0.7, P(R.STAND_SIDE), "io")]
        m.holds.append(("phone", "arm2", ctx.t0, at))
        m.events += [(at - 0.05, "whoosh", {}), (at, "throw", {})]
        m.fx.append(dict(fx="thrown", t0=at, t1=at + 1.5, joint="hand2", prop="phone", face=d))
        _hold(m, at + 0.7, P(R.STAND_SIDE), 1.2, 0.4)
    elif name == "fist_up":
        keys, t = _begin(ctx, P(R.STAND), 0.25)
        m.keys += keys + [(t + 0.4, P(R.FIST_UP), "back")]
        m.events.append((t + 0.3, "swell", {}))
        _hold(m, t + 0.4, P(R.FIST_UP), 1.3, 0.35)
    elif name == "arms_up":
        keys, t = _begin(ctx, P(R.STAND), 0.25)
        m.keys += keys + [(t + 0.45, P(R.ARMS_UP), "back")]
        m.events.append((t + 0.3, "swell", {}))
        _hold(m, t + 0.45, P(R.ARMS_UP), 1.4, 0.4)
    elif name == "stand_up":
        keys, t, now = _standing(ctx)
        if not keys:
            keys, t = _start(ctx, P(R.STAND_SIDE), 0.4)
            now = P(R.STAND_SIDE)
        m.keys += keys
        m.events.append((ctx.t0 + 0.2, "rustle", {}))
        _hold(m, t, now, 1.0)
    elif name == "get_up":
        keys, t = _start(ctx, P(R.KNEEL_ONE), 0.7)
        crouch = P({"hip": (0.08, 0.30), "lean": 28.0, "bend": -6.0, "head": 8.0, "arm1": {"ang": (24.0, 12.0)},
                    "arm2": {"rel": (0.16, -0.12), "bend": -1}, "leg1": {"to": (-0.06, A), "bend": 1},
                    "leg2": {"to": (0.20, A), "bend": 1}, "toe1": 0.0, "toe2": 0.0})
        m.keys += keys + [(t + 0.6, crouch, "io"), (t + 1.25, P(R.STAND_SIDE), "io")]
        m.events += [(t + 0.2, "strain", {}), (t + 0.9, "exhale", {})]
        _hold(m, t + 1.25, P(R.STAND_SIDE), 1.8, 0.45)
    elif name in ("write", "type"):
        _desk_move(ctx, m, name)
    elif name in ("sleep", "wake_up"):
        _bed_move(ctx, m, name)
    elif name == "push_ups":
        up, down = P(R.PLANK_UP), P(R.PLANK_DOWN)
        keys, t = _begin(ctx, P(R.ALL_FOURS), 0.6, stand=False)
        m.keys += keys + [(t + 0.45, up, "io")]
        t += 0.45
        while t + 1.1 <= ctx.t1 + 0.05:
            m.keys += [(t + 0.5, down, "io"), (t + 1.1, up, "io")]
            m.events.append((t + 1.0, "exhale", {}))
            t += 1.1
        _hold(m, t, up, 0.0)
    elif name in ("squats", "lift"):
        a, b = (P(R.SQUAT_UP), P(R.SQUAT_DOWN)) if name == "squats" else (P(R.CURL_DOWN), P(R.CURL_UP))
        cycle = 1.4 if name == "squats" else 1.3
        keys, t = _begin(ctx, a, 0.45)
        m.keys += keys
        while t + cycle <= ctx.t1 + 0.05:
            m.keys += [(t + cycle * 0.5, b, "io"), (t + cycle, a, "io")]
            m.events.append((t + cycle * 0.5, "exhale", {}))
            t += cycle
        _hold(m, t, a, 1.2, 0.5)
        if name == "lift":
            m.holds.append(("dumbbell", "arm2", ctx.t0, ctx.t1))
    elif name == "meditate":
        _pose_move(ctx, m, P(R.MEDITATE), 1.6, 0.16, blend=1.0, stand=False)
    elif name == "mirror_look":
        _pose_move(ctx, m, P(R.STAND_SIDE), 0.9, 0.25)
        m.mods.append((t0 + 0.6, ctx.t1, "fn", dict(fn=lambda p, t: dict(p, head=p.get("head", 0) + 4 * math.sin(t * 0.9)),
                                                     soft=False)))
    elif name == "talk":
        _pose_move(ctx, m, P(R.TALK), 0.8, 0.3, blend=0.4)
        m.mods.append((t0, ctx.t1, "fn", dict(fn=_gesturing(d), soft=False)))
    elif name == "point":
        _pose_move(ctx, m, P(R.POINT), 0.8, 0.3, blend=0.4, ease="back")
    elif name == "laugh":
        _pose_move(ctx, m, P(R.LAUGH), 0.0, blend=0.35)
        m.mods.append((t0, ctx.t1, "fn", dict(fn=_laughing, soft=False)))
        m.events.append((t0 + 0.2, "laugh", {}))
    elif name == "wave":
        _pose_move(ctx, m, P(R.WAVE), 0.6, 0.3, blend=0.4)
        m.mods.append((t0 + 0.4, ctx.t1, "fn", dict(fn=_waving(d), soft=False)))
    elif name == "hug":
        hx = (ctx.target - d * 0.38) if ctx.target is not None else x   # (target: the other's x; heads stay apart)
        p = P(R.HUG, hx)
        _pose_move(ctx, m, p, 1.0, 0.3, blend=0.6)
        m.x = hx
    else:
        _pose_move(ctx, m, P(R.STAND), 1.0)
    return m


# --- live touches ----------------------------------------------------------------------------------------------------
def _thumb(p: dict, t: float) -> dict:
    """His thumb scrolling: the right hand flicks up every second or so."""
    k = (t % 1.1) / 1.1
    flick = math.sin(min(1.0, k / 0.25) * math.pi) * 0.012 if k < 0.25 else 0.0
    a = p["arm2"]
    if "rel" in a:
        return dict(p, arm2=dict(a, rel=(a["rel"][0], a["rel"][1] + flick)))
    return p


def _looking(t0: float):
    seq = [(0.0, 0.0), (0.5, -13.0), (1.3, -13.0), (1.7, 12.0), (2.5, 12.0), (2.9, -6.0), (3.6, 4.0)]

    def fn(p: dict, t: float) -> dict:
        u = (t - t0) % 3.8
        for (a, va), (b, vb) in zip(seq, seq[1:]):
            if a <= u < b:
                w = (u - a) / (b - a)
                w = w * w * (3 - 2 * w)
                v = va + (vb - va) * w
                break
        else:
            v = seq[-1][1]
        return dict(p, head=p.get("head", 0.0) + v, lean=p.get("lean", 0.0) + v * 0.12)
    return fn


def _gesturing(d: int):
    def fn(p: dict, t: float) -> dict:
        a = p["arm2"]
        if "ang" not in a:
            return p
        u, f = a["ang"]
        return dict(p, arm2={"ang": (u + d * 10 * math.sin(t * 3.1), f + d * 22 * math.sin(t * 3.1 + 0.6))},
                    head=p.get("head", 0.0) + 3 * math.sin(t * 2.3))
    return fn


def _laughing(p: dict, t: float) -> dict:
    s = math.sin(t * 2 * math.pi * 4.2)
    return dict(p, hip=(p["hip"][0], p["hip"][1] + 0.006 * s), head=p.get("head", 0.0) - 4 * abs(s),
                lean=p.get("lean", 0.0) - 1.5 * s)


def _waving(d: int):
    def fn(p: dict, t: float) -> dict:
        a = p["arm2"]
        if "ang" not in a:
            return p
        u, f = a["ang"]
        return dict(p, arm2={"ang": (u, f + 22 * math.sin(t * 2 * math.pi * 1.6))})
    return fn


# --- the desk and the bed ----------------------------------------------------------------------------------------------
DESK = dict(seat=(0.17, 0.30), face=-1, paper=(-0.235, 0.0, 0.296), keys=(-0.12, 0.30), top=0.28)


def _desk_move(ctx: Ctx, m: Motion, name: str) -> None:
    dk = ctx.desk or DESK
    sx, sy = dk["seat"]
    top = dk["top"]
    sit = {"hip": (sx, sy), "lean": -28.0, "bend": 8.0, "head": -14.0,
           "arm1": {"to": (sx - 0.29, top + 0.04), "bend": 1}, "arm2": {"to": (sx - 0.12, top + 0.035), "bend": 1},
           "leg1": {"to": (sx - 0.29, A), "bend": -1}, "leg2": {"to": (sx - 0.25, A), "bend": -1},
           "toe1": 180.0, "toe2": 180.0}
    if name == "type":
        kx, ky = dk["keys"]
        sit = {**sit, "lean": -18.0, "head": -8.0, "arm1": {"to": (kx - 0.03, ky + 0.012), "bend": 1},
               "arm2": {"to": (kx + 0.05, ky + 0.012), "bend": 1}}
    keys, t = _start(ctx, sit, 0.7)
    m.keys += keys
    _hold(m, t, sit, 0.8, 0.3)
    x0, x1, py = dk["paper"]
    if name == "write":
        def pen(p, tt, t_in=t):
            if tt < t_in:
                return p
            u = ((tt - t_in) % 1.35) / 1.35
            at = (x0 + (x1 - x0) * 0.85 * u + 0.012 * math.sin(2 * math.pi * 5.5 * tt), py + 0.005 * math.sin(16 * tt))
            return dict(p, arm1={"to": at, "bend": 1}, head=p.get("head", 0.0) + 2 * math.sin(2 * math.pi * 0.45 * tt))
        m.mods.append((ctx.t0, ctx.t1, "fn", dict(fn=pen, soft=False)))
        m.events.append((t, "writing", dict(until=ctx.t1)))
    else:
        def tap(p, tt, t_in=t):
            if tt < t_in:
                return p
            out = dict(p)
            for i, limb in enumerate(("arm1", "arm2")):
                a = p[limb]
                if "to" in a:
                    lift = max(0.0, math.sin(tt * 2 * math.pi * 3.2 + i * 2.1)) * 0.012
                    out[limb] = dict(a, to=(a["to"][0], a["to"][1] + lift))
            return out
        m.mods.append((ctx.t0, ctx.t1, "fn", dict(fn=tap, soft=False)))
        m.events.append((t, "typing", dict(until=ctx.t1)))
    m.x, m.face, m.on = sx, -1, "chair"


def _bed_move(ctx: Ctx, m: Motion, name: str) -> None:
    x0, x1, top, pillow = ctx.bed or (-0.55, 0.45, 0.20, -1)
    hx = (x0 + x1) / 2 + 0.06 * -pillow
    lie = R.moved(R.LIE_BACK if pillow < 0 else R.mirrored(R.LIE_BACK), hx, top + 0.005)
    if name == "sleep":
        keys, t = _start(ctx, lie, 0.9)
        m.keys += keys
        _hold(m, t, lie, 1.4, 0.18)
        m.fx.append(dict(fx="zzz", t0=ctx.t0 + 0.3, t1=ctx.t1, joint="head"))
        m.on = "lie_bed"
    else:
        sit = dict(lie, lean=-10.0 * -pillow if pillow < 0 else 10.0, head=8.0 * -pillow,
                   arm1={"rel": (0.03 * -pillow, -0.13), "bend": 1}, arm2={"rel": (0.08 * -pillow, 0.16),
                                                                            "bend": -pillow})
        keys, t = _start(ctx, lie, 0.3)
        ring = t + 0.25
        m.keys += keys + [(ring + 0.5, lie, "lin"), (ring + 1.25, sit, "io")]
        m.events += [(ring, "alarm", dict(until=ring + 1.3)), (ring + 0.6, "rustle", {})]
        m.fx.append(dict(fx="alarm", t0=ring, t1=ring + 1.3))
        m.fx.append(dict(fx="exclaim", t0=ring + 0.5, t1=ring + 1.6, joint="head"))
        _hold(m, ring + 1.25, sit, 1.0, 0.3)
        m.on = "sit_bed"
    m.x = hx


# --- where his parts are (for the effects and held props) ---------------------------------------------------------------
def joint(pose: dict, which: str, face: int = 1):
    """A named point of him in a pose: head, chest, hand1/hand2, fist (the leading hand), feet, back_foot, knees."""
    j = R.body(pose)
    if which == "head":
        return j["head"]
    if which == "chest":
        return (j["neck"] * 0.6 + j["hip"] * 0.4)
    if which in ("hand1", "hand2"):
        return j["arm" + which[-1]][2]
    if which in ("fist", "fist_path"):
        h1, h2 = j["arm1"][2], j["arm2"][2]
        return h2 if (h2[0] - h1[0]) * face >= 0 else h1
    if which == "feet":
        return (j["leg1"][2] + j["leg2"][2]) / 2 - np.array([0.0, A])
    if which == "back_foot":
        f1, f2 = j["leg1"][2], j["leg2"][2]
        return (f1 if (f1[0] - f2[0]) * face < 0 else f2) - np.array([0.0, A * 0.5])
    if which == "knees":
        return (j["leg1"][1] + j["leg2"][1]) / 2
    return j["hip"]
