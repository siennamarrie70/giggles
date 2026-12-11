"""A stick film's frames (2026-12-11): a place, the people in it doing their moves (stick_moves), what they hold, the
effects and the shadows, drawn in the right order:

    the place's back -> effects behind -> shadows -> the floor's glow -> people (a desk between their bodies and arms)
    -> what they hold -> the place's front things -> their moves' effects -> effects in front

draw_scene() is the one way a moment is drawn (the catalog, the films)."""
from __future__ import annotations

import numpy as np

import stick_draw as D
import stick_fx as FX
import stick_moves as M
import stick_places as PL
import stick_rig as R

OTHER_VALUE = 0.55        # another person: a dimmer stick figure, so he stands out


def scene_state(pl: PL.Place, people: list, t: float) -> dict:
    """What the place shows now because of what he does (the lamp, the bed's blanket, the alarm, lines written)."""
    st = {}
    if not people:
        return st
    m = people[0]["motion"]
    st["him_x"] = float(R.body(m.pose(t))["hip"][0])
    if m.name in ("sleep", "wake_up"):
        st["in_bed"] = True
    for when, kind, info in m.events:
        if kind == "alarm" and when <= t <= info.get("until", when + 1.3):
            st["ringing"] = 1.0
        if kind == "writing" and t >= when:
            st["lines"] = min(4.99, (t - when) / 1.35)
        if kind == "typing":
            st["laptop"] = True
    return st


def _fx_point(m: M.Motion, f: dict, t: float, pl: PL.Place):
    if "at" in f:
        return f["at"]
    p = m.pose(min(max(t, f["t0"]), f["t1"]))
    return tuple(M.joint(p, f.get("joint", "chest"), m.face))


def draw_scene(fr: D.Frame, pl: PL.Place, t: float, people: list, effects: list = (), shadows: list = (),
               st: dict | None = None) -> dict:
    """One moment. people: [{"motion": Motion, "value": 1.0, "color": WHITE}] (him first); effects: [{"fx", "t0", "t1",
    "at", ...}]; shadows: [{"kind", "action", "t0", "t1", "home", "size", "seed", "flip", "new"}]. Returns the frame's
    finishing numbers (flash, shake)."""
    st = {**scene_state(pl, people, t), **(st or {})}
    pl.back(fr, t, st)
    area = pl.area
    for e in effects:
        if e["fx"] in FX.BEHIND:
            FX.draw(fr, e["fx"], t, e["t0"], e["t1"], e.get("at", (0.0, 0.0)), area=area,
                    **{k: v for k, v in e.items() if k not in ("fx", "t0", "t1", "at")})
    him_head = None
    if people:
        him_head = tuple(R.body(people[0]["motion"].pose(t))["head"])
    for s in shadows:
        prm = FX.shadow_params(s["action"], t, s["t0"], s["t1"], s["home"], s["size"], him_head or (0.0, 0.8),
                               s.get("new", False))
        if t < s["t0"] - 0.01 or (s["action"] == "burn" and t > s["t0"] + 1.6):
            continue
        FX.draw_shadow(fr, s["kind"], t, prm, s.get("seed", 3), s.get("flip", False), s["t0"])
    flashes, shakes = [], []
    for k, person in enumerate(people):
        m = person["motion"]
        p = m.pose(t)
        value = person.get("value", 1.0 if k == 0 else OTHER_VALUE)
        color = person.get("color", D.WHITE)
        if k == 0 and pl.floor_glow:
            j = R.body(p)
            low = min(j["leg1"][2][1], j["leg2"][2][1]) - R.ANKLE_UP
            D.ground(fr, float(j["hip"][0]), spread=0.5, value=0.85, y=min(0.0, low))
        if k == 0 and pl.name == "mirror":
            x, y, w, h = PL.Mirror.GLASS
            D.draw_figure(fr, R.mirrored(p, about=x - w / 2 + 0.04), value=0.42 * value)
        if pl.split and m.on == "chair":
            D.draw_figure(fr, p, color, value, parts=("head", "body", "legs"))
            pl.front(fr, t, st)
            D.draw_figure(fr, p, color, value, parts=("arms",))
        else:
            D.draw_figure(fr, p, color, value, backing=person.get("backing", 0.0))
        for prop, hand in m.held(t):
            PL.held(fr, prop, hand, p, t, m.face, value)
        for f in m.fx:
            if f["fx"] == "flash":
                flashes.append((f["t0"], f.get("amount", 0.2)))
            elif f["fx"] == "shake":
                shakes.append((f["t0"], f.get("amount", 1.0)))
            elif f["t0"] - 0.01 <= t <= f["t1"] + 1.6:
                kw = {k2: v for k2, v in f.items() if k2 not in ("fx", "t0", "t1", "at", "joint")}
                kw.setdefault("face", m.face)
                if f["fx"] == "pebbles":
                    kw["ground"] = pl.ground
                if f["fx"] == "sparks" and t > f["t1"]:
                    continue
                FX.draw(fr, f["fx"], t, f["t0"], f["t1"], _fx_point(m, f, t, pl), **kw)
    if pl.split and not (people and people[0]["motion"].on == "chair"):
        pl.front(fr, t, st)
    pl.over(fr, t, st)
    for e in effects:
        if e["fx"] not in FX.BEHIND:
            if e["fx"] == "flash":
                flashes.append((e["t0"], e.get("amount", 0.3)))
                continue
            if e["fx"] == "shake":
                shakes.append((e["t0"], e.get("amount", 1.0)))
                continue
            kw = {k: v for k, v in e.items() if k not in ("fx", "t0", "t1", "at")}
            if e["fx"] in ("cracks", "pebbles"):
                kw["ground"] = pl.ground
            FX.draw(fr, e["fx"], t, e["t0"], e["t1"], e.get("at", (0.0, 0.0)), **kw)
    return dict(flash=FX.flash(flashes, t), shake=FX.shake(shakes, t, fr.W))


def frame(W: int, H: int, cam, pl: PL.Place, t: float, people: list, effects: list = (), shadows: list = (),
          st: dict | None = None, seed: int = 0, bloom: float = 1.0) -> np.ndarray:
    """A finished frame (RGB). The shake is worked out first (a blow's shake moves the whole picture)."""
    fr0 = D.Frame(W, H, cam)
    out = draw_scene(fr0, pl, t, people, effects, shadows, st)
    if out["shake"] != (0.0, 0.0):
        fr0 = D.Frame(W, H, cam, out["shake"])
        out = draw_scene(fr0, pl, t, people, effects, shadows, st)
    return fr0.finish(bloom=bloom, flash=out["flash"], seed=seed)
