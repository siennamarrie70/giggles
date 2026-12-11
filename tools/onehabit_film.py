"""
A film's shots drawn exactly as the test clips were (2026-11-26 to 12-01; your decision of 2026-12-01: nothing less,
nothing more):
- the place (tools/onehabit_places.py) is drawn once;
- the people move in it (tools/onehabit_actions.py; the character: tools/onehabit_rig.py), each on the contact
  shadow the clips gave people standing or sitting;
- his habit's shadow is with him (tools/onehabit_shadow.py; your decisions of 2026-12-01 and 12-02): the urge clip's
  floating head at his shoulder, only ever right behind him: watching, whispering, its red thread, the standoff at his
  transformation where he denies it (no fighting), burning away;
- the camera frames the big picture, with the clips' vignette, keeping his shadow in it with him;
- the bubbles go over it in the clips' style (cream, a thick ink edge, ink words), crisp at the film's own size and kept
  clear of his marks. The shadow's words are whispers: a black bubble with a red edge.

The film is wide (1920 x 1080), or upright for a Short (1080 x 1920, the same scene framed round him). Its sound is
what happens on screen, nothing else (tools/onehabit_sound.py; your choice, 2026-12-01: basic sounds, no music).

A shot's plan:
    {"place": {"kind", "light", "weather", "lamp", "computer", "calendar"}, "seconds",
     "framing": wide | medium | close, "move": still | push_in | pull_out | pan_left | pan_right,
     "people": [{"who" ("him", someone, or "shadow"), "action" (the shadow's: onehabit_shadow.FORMS), "at" (a mark),
                 "eyes", "marks", "look", "build", "start", "burn_at"}],
     "bubbles": [{"who", "kind": say | think | shout | whisper (the shadow's), "text", "start", "end"}], "clock",
     "crowd" (a crowd behind everyone: onehabit_words.CROWDS),
     "object" (a close-up of an object instead of a place and people: onehabit_closeups),
     "stamp" (a time stamp on the picture: "DAY 1"), "rewind" (s at the shot's end that run back with a glitch),
     "points" (the shot's own clock: [(its second, the scene's second)], for a hit that stops, slow motion, a freeze),
     "standoff" (the dark room's clock: onehabit_words.standoff_times, look_times)}

Usage:
    python tools/onehabit_film.py demo [--upright]      # the demo, into .tmp/onehabit_demo/
"""

import argparse
import json
import math
import subprocess
import sys
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path[:0] = [str(Path(__file__).resolve().parent)]

import onehabit_actions as A  # noqa: E402
import onehabit_closeups as CU  # noqa: E402
import onehabit_fight as D  # noqa: E402
import onehabit_fx as F  # noqa: E402
import onehabit_objects as OB  # noqa: E402
import onehabit_places as PL  # noqa: E402
import onehabit_rig as R  # noqa: E402
import onehabit_shadow as SH  # noqa: E402
import onehabit_words as OW  # noqa: E402

W, H, SS, FPS = F.W, F.H, F.SS, F.FPS
WIDE, UPRIGHT = (1920, 1080), (1080, 1920)
CREAM, INK_RGB = (247, 245, 239, 255), (8, 9, 12, 255)
DARK, RED_EDGE = (11, 12, 15, 255), (214, 38, 34, 255)   # (the shadow's whisper: a black bubble, a red edge)
ZOOM = {"wide": 1.0, "close": 1.80}
CONTACT = {**{k: (1.35, 0.36, 3) for k in ("warehouse", "fast_food", "call_centre", "office", "boss_office", "packing_room", "garage", "food_stall",
                                          "studio", "agency", "weights_gym", "boxing_gym", "track", "penthouse", "hq", "driveway", "house", "yacht",
                                          "restaurant", "viewpoint")}, **{k: (1.35, 0.36, 3) for k in ("classroom", "canteen", "school_yard", "town_street", "bus_stop", "bus", "alley", "stairs", "park",
                                          "rooftop", "bar", "shop", "forecourt", "clinic")}, "living_room": (1.5, 0.40, 3), "den": (1.2, 0.30, 3), "dining": (1.3, 0.30, 3), "front_door": (1.4, 0.38, 3),
           "home_kitchen": (1.4, 0.36, 3), "bathroom": (1.2, 0.30, 3), "bedroom": (1.5, 0.40, 3), "hallway": (1.15, 0.32, 3), "gym": (1.9, 0.40, 4), "inner_room": (1.6, 0.45, 4),
           "street": (1.25, 0.35, 3), "kitchen": (1.55, 0.45, 4)}   # (the clips' contact shadows: its width in head
#                                                    sizes, how dark, how far down)
ROOM = {"hallway": "hall", "inner_room": "inner", "street": "street", "stairs": "hall", "canteen": "hall",
        **{k: "street" for k in ("school_yard", "town_street", "bus_stop", "alley", "park", "rooftop", "forecourt", "food_stall", "track", "driveway", "house", "yacht",
                                      "viewpoint")},
        "warehouse": "hall", "weights_gym": "hall", "boxing_gym": "hall"}   # (the sound's room: else a small room)


# --- the camera -----------------------------------------------------------------------------------------------------------
_VIG: dict = {}


def _vignette(size):
    if size not in _VIG:
        w, h = size
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        d = ((xx - w / 2) / (w / 2)) ** 2 + ((yy - h / 2) / (h / 2)) ** 2
        _VIG[size] = np.repeat((1 - 0.45 * np.clip(d - 0.25, 0, 1.2) / 1.2)[..., None], 3, axis=2)
    return _VIG[size]


def view(cx, cy, zoom, out):
    """The camera's view: its centre in the scene (clamped so it never shows past the scene's edges) and the scene's scale
    on the film's frame."""
    wo, ho = out
    s = max(wo / W, ho / H) * zoom
    hw, hh = wo / (2 * s), ho / (2 * s)
    cx = min(max(cx, hw), W - hw)
    cy = min(max(cy, hh), H - hh)
    return cx, cy, s


def shoot(img, cx, cy, s, out):
    """The big picture through the camera at the film's size, with the clips' vignette (the clips' finish())."""
    wo, ho = out
    k = s / SS
    M = np.float32([[k * SS, 0, wo * SS / 2 - cx * s * SS], [0, k * SS, ho * SS / 2 - cy * s * SS]])
    big = cv2.warpAffine(img, M, (wo * SS, ho * SS), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    small = cv2.resize(big, (wo, ho), interpolation=cv2.INTER_AREA)
    return cv2.multiply(small, _vignette(out), dtype=cv2.CV_8U)


def camera(plan, place, him, t, seconds, out, also=None, others=()):
    """Where the camera looks and how close (the shot's framing and move), round him: (cx, cy, scale). also: where his
    shadow's head is at his shoulder (x, its top), kept in the frame with him whenever both fit. others: where the others'
    heads are: whoever is nearest is framed with him, whenever both fit (never in a close shot, which is his eyes)."""
    u = t / max(seconds, 1e-6)
    framing = plan.get("framing") or "wide"
    upright = out[0] < out[1]
    subject = None
    if him:
        subject = him[2].get("subject") or R.skeleton(him[2]["P"])
        if him[0].get("action") in A.WALKS:   # (a walk is watched from where it ends, not followed; one across the
            h = _mark_head(place, him[1])      # picture is: his thought was read with him out of it, 2026-12-02)
            if him[0]["action"] == "walk_across":
                h = R.V(float(him[2]["P"]["x"]), h[1])
            subject = {"head": h, "pelvis": h + R.V(0.0, 2.95 * place.S), "S": place.S}
    focus = subject["head"][0] if subject else W * 0.5
    if subject and upright:
        focus = subject.get("focus_x", focus)
    across = bool(him) and him[0].get("action") == "walk_across"
    duet = bool(him) and bool(him[1].get("duet"))   # (two people moving together: their own frame)
    if duet:
        focus = him[1]["frame"][0]
    if subject and framing != "close" and others and not across and not duet:   # (him and the nearest other, between them)
        near = min(others, key=lambda h: abs(h[0] - subject["head"][0]))
        half = out[0] / (2 * max(out[0] / W, out[1] / H))
        if upright and abs(near[0] - subject["head"][0]) <= 2 * half - 1.5 * subject["S"]:
            focus = (near[0] + subject["head"][0]) / 2
        elif not upright:
            focus = (near[0] + subject["head"][0]) / 2
    if framing == "wide" or subject is None:
        cx, cy = place.centre if not upright or subject is None else (focus, place.centre[1])
        zoom = 1.0
    elif framing == "close":
        cx, cy = subject["head"][0], subject["head"][1] + 0.30 * subject["S"]
        zoom = ZOOM["close"]
    else:
        m = him[1]
        cx, cy = m.get("frame") or (focus, (subject["head"][1] + subject["pelvis"][1]) / 2)
        if (upright or others or across) and not duet:   # (round him, or the two of them)
            cx = focus
        zoom = m.get("zoom", 1.35)
        if others and not upright and not duet:   # (both in: no closer than their distance allows)
            near = min(others, key=lambda h: abs(h[0] - subject["head"][0]))
            zoom = max(1.0, min(zoom, 0.94 * W / (abs(near[0] - subject["head"][0]) + 3.2 * subject["S"])))
    if upright and framing != "wide":   # (upright: the frame is already close on him; never tighter than this)
        zoom = max(1.0, zoom * (0.72 if framing == "medium" else 0.70))
        if others and framing == "medium":
            zoom = 1.0
    move = plan.get("move") or "still"
    zoom *= {"push_in": 1 + 0.12 * F.ease(u), "pull_out": 1.12 - 0.12 * F.ease(u)}.get(move, 1 + 0.04 * u)
    if move in ("pan_left", "pan_right"):
        cx += (1 if move == "pan_right" else -1) * 90 * (F.ease(u) - 0.5)
    cx, cy, s = view(cx, cy, zoom, out)
    if also is not None and subject is not None:   # (the least move that brings its head in, as far as it goes; him,
        ax, atop, ar = also                        # always)
        hw, hh, S = out[0] / (2 * s), out[1] / (2 * s), subject["S"]
        hx, hy = subject["head"]
        m = 1.15 * ar / S + (0.145 if upright else 0.445)
        near = 0.95 if upright else 1.2
        cx = min(max(cx, ax + m * S - hw), ax - m * S + hw)
        cx = min(max(cx, hx + near * S - hw), hx - near * S + hw)
        cy = max(min(cy, atop - 0.10 * S + hh), hy + 1.3 * S - hh)
        cx, cy, s = view(cx, cy, zoom, out)
    return cx, cy, s


# --- the bubbles (the clips' style) -----------------------------------------------------------------------------------------
@lru_cache(maxsize=8)
def _font(px: int, weight: int = 700):
    f = ImageFont.truetype(str(R.FONT), px)
    try:
        f.set_variation_by_axes([weight])
    except Exception:
        pass
    return f


def _rows(text, font, width):
    words, rows, cur = text.split(), [], []
    for w in words:
        trial = " ".join(cur + [w])
        if cur and font.getlength(trial) > width:
            rows.append(" ".join(cur))
            cur = [w]
        else:
            cur.append(w)
    if cur:
        rows.append(" ".join(cur))
    return rows[:3]


@lru_cache(maxsize=64)
def bubble(kind: str, text: str, px: int, seed: int = 1):
    """A bubble with its words: (RGBA image, its body's half width and half height). Drawn twice the size, shrunk."""
    k = 2
    font = _font(px * k, 800 if kind == "shout" else 700)
    rows = _rows(text, font, px * k * 11)
    tw = max(font.getlength(r) for r in rows)
    lh = px * k * 1.18
    th = lh * len(rows)
    bw, bh = tw / 2 + px * k * 0.85, th / 2 + px * k * 0.62
    if kind == "think":
        bw, bh = bw * 1.16, bh * 1.30
    if kind == "shout":
        bw, bh = bw * 1.25, bh * 1.45
    pad = int(px * k * 1.2)
    Wd, Hd = int(2 * bw + 2 * pad), int(2 * bh + 2 * pad)
    img = Image.new("RGBA", (Wd, Hd), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    cx, cy = Wd / 2, Hd / 2
    edge = int(round(px * k * 0.13))
    rng = np.random.default_rng(seed)
    ink = INK_RGB
    if kind in ("say", "whisper"):
        box = [cx - bw, cy - bh, cx + bw, cy + bh]
        if kind == "whisper":   # (the shadow's: black, its edge red, its words cream)
            d.rounded_rectangle(box, radius=int(bh * 0.9), fill=DARK, outline=RED_EDGE, width=edge)
            ink = CREAM
        else:
            d.rounded_rectangle(box, radius=int(bh * 0.9), fill=CREAM, outline=INK_RGB, width=edge)
    elif kind == "think":   # a cloud: puffs round an oval
        n = max(9, int((bw + bh) / (px * k * 0.55)))
        puffs = []
        for j in range(n):
            a = j / n * 2 * math.pi
            r = px * k * (0.62 + 0.18 * rng.random())
            puffs.append((cx + (bw - r * 0.55) * math.cos(a), cy + (bh - r * 0.55) * math.sin(a), r))
        for x, y, r in puffs:
            d.ellipse([x - r - edge, y - r - edge, x + r + edge, y + r + edge], fill=INK_RGB)
        d.ellipse([cx - bw + edge, cy - bh + edge, cx + bw - edge, cy + bh - edge], fill=INK_RGB)
        for x, y, r in puffs:
            d.ellipse([x - r, y - r, x + r, y + r], fill=CREAM)
        d.ellipse([cx - bw + 2 * edge, cy - bh + 2 * edge, cx + bw - 2 * edge, cy + bh - 2 * edge], fill=CREAM)
    else:   # a shout: spiky
        pts = []
        for j in range(30):
            a = j / 30 * 2 * math.pi
            r = (1.0 if j % 2 == 0 else 0.80) * rng.uniform(0.95, 1.05)
            pts.append((cx + bw * r * math.cos(a), cy + bh * r * math.sin(a)))
        d.polygon(pts, outline=INK_RGB, width=edge * 2)
        d.polygon(pts, fill=CREAM)
    y = cy - th / 2
    for r in rows:
        d.text((cx - font.getlength(r) / 2, y + lh * 0.08), r, font=font, fill=ink)
        y += lh
    small = img.resize((Wd // k, Hd // k), Image.LANCZOS)
    return np.asarray(small), bw / k, bh / k


def _tail(frame, kind, body_c, half, head, r, alpha):
    """The bubble's tail to the speaker: a wedge (speech, a shout, a whisper) or two small puffs (a thought)."""
    bx, by = body_c
    hx, hy = head
    d = np.array([hx - bx, hy - by], float)
    n = d / (np.linalg.norm(d) + 1e-9)
    base = np.array([bx, by]) + n * np.array([half[0], half[1]]) * 0.80
    tip = np.array([hx, hy]) - n * r * 1.15
    img = Image.new("RGBA", (frame.shape[1], frame.shape[0]), (0, 0, 0, 0))
    dr = ImageDraw.Draw(img)
    edge = max(2, int(r * 0.07))
    if kind == "think":
        far = float(np.linalg.norm(tip - base))   # (beside him past a raised hand: the puffs stay by the bubble)
        us = (0.45, 0.75) if abs(n[0]) < 0.9 or far < 1.1 * r else (0.30 * r / far, 0.58 * r / far)
        for u, rr in zip(us, (r * 0.16, r * 0.10)):
            p = base + (tip - base) * u
            dr.ellipse([p[0] - rr - edge, p[1] - rr - edge, p[0] + rr + edge, p[1] + rr + edge], fill=INK_RGB)
            dr.ellipse([p[0] - rr, p[1] - rr, p[0] + rr, p[1] + rr], fill=CREAM)
    else:
        m = np.array([-n[1], n[0]]) * r * 0.22
        tri = [tuple(base + m), tuple(base - m), tuple(base + (tip - base) * 0.85)]
        if kind == "whisper":
            dr.polygon(tri, fill=DARK, outline=RED_EDGE, width=edge)
        else:
            dr.polygon(tri, fill=CREAM, outline=INK_RGB, width=edge)
    _over(frame, np.asarray(img), 0, 0, alpha)


def _over(frame, rgba, x, y, alpha=1.0):
    h, w = rgba.shape[:2]
    x0, y0 = max(0, int(x)), max(0, int(y))
    x1, y1 = min(frame.shape[1], int(x) + w), min(frame.shape[0], int(y) + h)
    if x1 <= x0 or y1 <= y0:
        return
    sub = rgba[y0 - int(y):y1 - int(y), x0 - int(x):x1 - int(x)].astype(np.float32)
    a = sub[..., 3:4] / 255.0 * alpha
    region = frame[y0:y1, x0:x1].astype(np.float32)
    frame[y0:y1, x0:x1] = (region * (1 - a) + sub[..., [2, 1, 0]] * a).astype(np.uint8)


def keep_clear(P) -> dict:
    """Where his marks are round his head, in head sizes: what his bubbles keep clear of (2026-12-01: "No, no, no!" sat on
    his surprise lines). above: how high over his head's centre a bubble starts; sides: the side(s) a mark is up on;
    beside: the side(s) a mark is on level with his head (sweat)."""
    P = {**R.POSE, **(P or {})}
    above, sides, beside = 1.05, set(), set()
    if P["spiral"] > 0.01:
        above = 1.95
    if P["question"] > 0.01:
        sides.add(1)
    if P["surprise"] > 0.01:
        sides.add(P.get("surprise_side", 1) or 1)
    if P["sweat"] > 0.01:
        beside.add(P["sweat_side"])
    if P.get("hair") == "bun" and not P.get("hood_up"):   # (her bubble sat on her bun, 2026-12-02)
        above = max(above, 1.45)
    return {"above": above, "sides": sides, "beside": beside}


def in_the_way(h, S, P) -> list[tuple]:
    """What else of someone's a bubble keeps clear of, whoever says it: the marks over their head and their raised hands,
    as circles [((x, y), radius)] in the scene (2026-12-02: the shadow's whisper sat on his spiral, a thought on his
    dumbbells)."""
    if P is None:
        return []
    P, out = {**R.POSE, **P}, []
    if P["spiral"] > 0.01:
        out.append(((h[0] + 0.08 * S, h[1] - 1.50 * S), 0.50 * S))
    if P["surprise"] > 0.01:
        out.append(((h[0] + (P.get("surprise_side", 1) or 1) * 0.95 * S, h[1] - 1.10 * S), 0.40 * S))
    if P["question"] > 0.01:
        out.append(((h[0] + 0.95 * S, h[1] - 1.10 * S), 0.40 * S))
    if P.get("hair") == "bun" and not P.get("hood_up"):
        out.append(((h[0], h[1] - 1.05 * S), 0.42 * S))
    out += [(c, rr) for c, rr in P.get("held") or ()]   # (the phone held up)
    for a in P.get("arms") or ():
        if a is not None and float(a[1]) < h[1] + 0.4 * S:
            out.append(((float(a[0]), float(a[1])), 0.34 * S))
    return out


def _at(hx, hy, r, bw, bh, way, out):
    """The bubble's centre by its speaker's head for a way (side, above, beside), kept inside the frame."""
    wo, ho = out
    side, above, beside = way
    mx = max(30, int(0.045 * min(wo, ho)))
    if beside == 3:   # (low, beside their chest: when there's no room higher up)
        bx, by = hx + side * (r * 1.30 + bw + 12), hy + r * 1.35 + bh
    elif beside == 4:   # (under their face, on their chest)
        bx, by = hx, hy + r * 1.55 + bh
    elif beside:
        bx, by = hx + side * (r * (1.15 if beside == 1 else 2.15) + bw + 12), hy - r * 0.55
    else:
        bx, by = hx + side * (r * 0.6 + bw * 0.75), hy - r * above - bh * 1.05
    return min(max(bx, bw + mx), wo - bw - mx), min(max(by, bh + mx), ho - bh - mx), bx, by


def _way(hx, hy, r, bw, bh, keep, others, out, clear=()):
    """The way a bubble sits by its speaker's head: (side, above, beside): over it to one side, or beside it when there's
    no room over it. Each way is tried and the one that needs the least pushing to stay in the frame wins, never one on
    the speaker's marks (their surprise lines, spiral, sweat) or over anyone else in the shot (2026-12-01: the shadow's
    whisper sat over his head, as if he said it); away from whoever is close by, else from the frame's edge."""
    costs = _ways_costs(hx, hy, r, bw, bh, keep, others, out, clear)
    return min(costs, key=costs.get)


def _ways_costs(hx, hy, r, bw, bh, keep, others, out, clear=()) -> dict:
    """What each way of sitting by a head costs ({way: cost}); clear: the circles it keeps clear of (in_the_way)."""
    wo, ho = out
    near = [h for h, rr in others if abs(h[0] - hx) < 4 * r]
    lean = (1 if hx >= sum(h[0] for h in near) / len(near) else -1) if near else (-1 if hx > wo * 0.55 else 1)
    costs = {}
    for side in (lean, -lean):
        for above in sorted({keep["above"], max(keep["above"], 1.60), max(keep["above"], 2.10)}):
            for beside in (0, 1, 2, 3, 4):   # (2: past a raised dumbbell; 3, 4: low, when there's no room over them)
                cx, cy, bx, by = _at(hx, hy, r, bw, bh, (side, above, beside), out)
                cost = abs(cx - bx) + abs(cy - by) + (0 if side == lean else 40) + 60 * beside
                cost += 25 * (above - keep["above"])
                if side in keep["sides"] or (beside and side in keep["beside"]):
                    cost += 900
                for (ox, oy), orr in others:   # (anyone else's head under it)
                    nx, ny = min(max(ox, cx - bw), cx + bw), min(max(oy, cy - bh), cy + bh)
                    if (nx - ox) ** 2 + (ny - oy) ** 2 < (orr * 1.15) ** 2:
                        cost += 6000
                nx, ny = min(max(hx, cx - bw), cx + bw), min(max(hy, cy - bh), cy + bh)   # (or its own speaker's)
                if (nx - hx) ** 2 + (ny - hy) ** 2 < (r * 1.03) ** 2:
                    cost += 6000
                for (ox, oy), orr in clear:   # (a mark or a raised hand under it)
                    nx, ny = min(max(ox, cx - bw), cx + bw), min(max(oy, cy - bh), cy + bh)
                    if (nx - ox) ** 2 + (ny - oy) ** 2 < orr ** 2:
                        cost += 400
                costs[(side, above, beside)] = cost
    return costs


def _px(out):
    wo, ho = out
    return int(round(40 * ho / 1080)) if wo >= ho else int(round(52 * wo / 1080))


def _bubble_px(b, out) -> int:
    """A bubble's letters (px): the shadow's whisper as big as its power (b["power"]), never too small to read."""
    px = _px(out)
    if b.get("power") is None:
        return px
    return int(round(px * (0.80 + 0.22 * max(0.0, min(10.0, float(b["power"]))) / 10.0)))


def draw_bubbles(frame, bubbles, heads, t, out, ways=None):
    """The shot's bubbles showing at t, each beside its speaker's head, popping in and fading out; the words never leave
    the frame. ways: each bubble's way (_way), decided once for its whole life (2026-12-01: "No, no, no!" jumped from one
    side of his head to the other when his surprise lines faded); without one, decided from this frame."""
    for k, b in enumerate(bubbles):
        if not (b["start"] <= t < b["end"]) or b["who"] not in heads:
            continue
        (hx, hy), r, keep = heads[b["who"]]
        img, bw, bh = bubble(b["kind"], b["text"], _bubble_px(b, out), seed=k + 3)
        age, left = t - b["start"], b["end"] - t
        pop = F.ease(age / 0.18, "out")
        alpha = min(1.0, age / 0.10) * min(1.0, left / 0.20)
        if b.get("power") is not None:   # (fainter as it weakens)
            alpha *= 0.80 + 0.20 * max(0.0, min(10.0, float(b["power"]))) / 10.0
        way = (ways or {}).get(k) or _way(hx, hy, r, bw, bh, keep,
                                          [(h, rr) for w, (h, rr, _k) in heads.items() if w != b["who"]], out)
        bx, by, _, _ = _at(hx, hy, r, bw, bh, way, out)
        if pop < 0.999:
            s = 0.6 + 0.4 * pop
            img = cv2.resize(img, (max(2, int(img.shape[1] * s)), max(2, int(img.shape[0] * s))),
                             interpolation=cv2.INTER_AREA)
        _tail(frame, b["kind"], (bx, by), (bw, bh), (hx, hy), r, alpha)
        _over(frame, img, bx - img.shape[1] / 2, by - img.shape[0] / 2, alpha)


# --- time stamps (your choice, 2026-12-02: "DAY 1", "8 MONTHS LATER"): cream letters with an ink edge, a yellow line under them ----
STAMP_AT, STAMP_LASTS = 0.15, 2.6      # s into its shot, and how long it stays (a short one: shorter)


@lru_cache(maxsize=16)
def stamp_sprite(text: str, px: int):
    """A stamp's words (RGBA), drawn twice the size, shrunk."""
    k = 2
    font = _font(px * k, 800)
    edge = int(px * k * 0.11)
    w, pad = font.getlength(text), int(px * k * 0.35)
    img = Image.new("RGBA", (int(w + 2 * pad + 2 * edge), int(px * k * 1.75)), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.text((pad, px * k * 0.12), text, font=font, fill=CREAM, stroke_width=edge, stroke_fill=INK_RGB)
    y = px * k * 1.38
    d.rounded_rectangle([pad - edge, y - edge, pad + w * 0.62 + edge, y + px * k * 0.11 + edge], radius=int(px * k * 0.1),
                        fill=INK_RGB)
    d.rounded_rectangle([pad, y, pad + w * 0.62, y + px * k * 0.11], radius=int(px * k * 0.06), fill=(255, 210, 31, 255))
    return np.asarray(img.resize((img.width // k, img.height // k), Image.LANCZOS))


def _stamp_box(text, out):
    """Where a stamp sits (x, y, its size): bottom left; on a phone, upper left (its own buttons cover the bottom)."""
    wo, ho = out
    px = int(0.056 * min(wo, ho)) if wo > ho else int(0.066 * wo)
    spr = stamp_sprite(text, px)
    x = int(0.045 * wo)
    y = int(ho - 0.075 * ho - spr.shape[0]) if wo > ho else int(0.070 * ho)
    return spr, x, y


def draw_stamp(frame, text, t, seconds, out, at=None):
    at = STAMP_AT if at is None else float(at)   # (on the narrator's beat word, when he has one)
    age, end = t - at, min(STAMP_LASTS, seconds - at - 0.15)
    if not 0 <= age < end:
        return
    spr, x, y = _stamp_box(text, out)
    u = F.ease(age / 0.22, "out")
    _over(frame, spr, x - int(0.02 * out[0] * (1 - u)), y, u * min(1.0, (end - age) / 0.25))


def stamp_clear(plan, out) -> list[tuple]:
    """What a bubble keeps clear of where the shot has a stamp, as circles on the film's frame."""
    if not plan.get("stamp"):
        return []
    spr, x, y = _stamp_box(plan["stamp"], out)
    h, w = spr.shape[:2]
    n = max(2, int(math.ceil(w / h)))
    return [((x + w * (j + 0.5) / n, y + h / 2), 0.6 * h) for j in range(n)]


# --- the shadow, with him ----------------------------------------------------------------------------------------------------
def _shadow_start(person) -> float:
    """When it arrives in the shot (s); below 0: it's there from the cut (it was in the shot before)."""
    return float(person.get("start", 0.3))


def _also(shadow, place, him, t, state, upright):
    """Where his shadow's head is, as if it were all there (so the camera doesn't move as it comes or goes): for the
    camera to keep it in the frame with him (not once it falls behind him on the run)."""
    form = (shadow or {}).get("action")
    if not him or form not in SH.FORMS or form in ("left_behind", "denied"):
        return None
    g = _posed({**shadow, "start": -9.0}, place, him, t, state, upright)
    return (float(g["c"][0]), float(g["c"][1] - 1.2 * g["r"]), float(g["r"])) if g else None


def _posed(shadow, place, him, t, state, upright):
    """His shadow's head at t (onehabit_shadow.posed), at his head wherever his action puts it, over the shoulder nobody
    stands beside."""
    return SH.posed(shadow.get("action"), {**shadow, "side": state.get("shadow_side", 1)}, place, him[2]["P"], t, state,
                    upright, A.head_of(him[2]))   # (on the shot's own time: what it does is timed to the words)


def _others(acts, place):
    """Where the heads of everyone but him are, about (their marks)."""
    return [_mark_head(place, m) for p, m, a in acts if p.get("who") != "him"]


def _thread(cv, form, place, got, t, state):
    """The shadow's part over him: its red thread round his wrist (and its snapping when he pulls free)."""
    S = place.S
    if place.habit_at is None or form not in ("pull", "resisted"):
        return
    wrist = got["hands"][1]
    if state.get("pull", 0.0) > 0.01:
        SH.thread(cv, place.habit_at, wrist, t, state["pull"], S)
    if form == "resisted" and state.get("snap_t") is not None:
        SH.snapped(cv, place.habit_at, wrist, t - state["snap_t"], S)


# --- a shot -----------------------------------------------------------------------------------------------------------------
_PLACES: dict = {}
_STANDOFFS: dict = {}


def place_of(spec: dict):
    key = repr(sorted((spec or {}).items()))
    if key not in _PLACES:
        if len(_PLACES) > 3:
            _PLACES.clear()
        _PLACES[key] = PL.build(spec)
    return _PLACES[key]


def standoff_of(place, upright, points=None, look=False):
    key = (id(place), upright, tuple(points or ()), look)
    if key not in _STANDOFFS:
        if len(_STANDOFFS) > 4:
            _STANDOFFS.clear()
        _STANDOFFS[key] = (SH.Look if look else SH.Standoff)(place, upright, points)
    return _STANDOFFS[key]


_DUETS: dict = {}


def scene_clock(plan, t: float) -> float:
    """The scene's own second t seconds into the shot (its points: a hit that stops, slow motion, a freeze)."""
    points = plan.get("points")
    return float(OW.clock_at([tuple(p) for p in points], t)) if points else t


def duet_of(plan, place, out):
    """The two people of the shot who move together (a fight, a shove), or None."""
    people = plan.get("people") or []
    if not any(p.get("action") in D.FIGHT + D.SHOVE for p in people):
        return None
    key = (id(place), out, json.dumps([people, plan.get("points"), plan.get("duet_x")], sort_keys=True, default=str))
    if key not in _DUETS:
        if len(_DUETS) > 8:
            _DUETS.clear()
        _DUETS[key] = D.of(plan, place, out)
    return _DUETS[key]


def _is_look(plan) -> bool:
    """The Look: he turns and looks his shadow in the eye for the first time (onehabit_shadow.Look)."""
    return any(p.get("action") in ("look", "looks") for p in plan.get("people") or [])


def _is_standoff(plan) -> bool:
    """A shot in the dark room: The Look, or (the stories of 2026-12-01) his transformation, where he denies his shadow
    (onehabit_shadow.Standoff)."""
    return _is_look(plan) or any(p.get("action") in ("denied", "denies") for p in plan.get("people") or [])


CROWD = (("maroon", "short"), ("mustard", "long"), ("purple", "none"), ("forest", "ponytail"), ("navy", "short"), ("orange", "curly"), ("grey", "none"),
         ("rose", "bun"), ("olive", "short"), ("blue", "long"))


def crowd(cv, plan, place, t, out):
    """A crowd behind everyone, smaller (plan["crowd"]: onehabit_words.CROWDS): watching, laughing, cheering, shocked, filming."""
    kind = plan.get("crowd")
    if not kind or place.kind == "inner_room" or getattr(place, "TOP", None):
        return
    m = next((m for m in place.marks.values() if m.get("kind") == "stand"), None)
    if not m:
        return
    S, y = 0.66 * place.S, m["y"] - 0.62 * place.S
    n = 9
    for k in range(n):
        colour, hair = CROWD[(k * 3 + int(plan.get("seed") or 0)) % len(CROWD)]
        x = W * (0.06 + 0.88 * k / (n - 1)) + 18 * math.sin(k * 2.7)
        u = t * 2 * math.pi * (1.5 + 0.25 * (k % 3)) + k
        hop = abs(math.sin(u)) * (0.16 if kind == "cheer" else 0.05 if kind == "laugh" else 0.0)
        P = dict(x=x, y=y - hop * S, S=S, seed=20 + k, lw=5.0, rim=place.rim_at(x), turn=0.35 if x < W / 2 else -0.35, head_turn=0.45 if x < W / 2 else -0.45,
                 breathe=math.sin(t * 1.7 + k), expr={"laugh": "happy", "cheer": "happy", "gasp": "surprised"}.get(kind, "normal"),
                 blink=F.blinks(t, [0.7 + 0.31 * k, 3.1 + 0.2 * k]), **R.dressed({"top": "hoodie" if k % 3 else "sweater", "colour": colour, "hair": hair,
                                                                                "hair_colour": ("black", "brown", "auburn")[k % 3]}))
        sh, f = R.skeleton(P)["sh"], 1 if x < W / 2 else -1
        if kind == "cheer":
            P["arms"], P["hands"] = [sh[i] + R.V((-0.5, 0.5)[i], -1.45 - hop) * S for i in (0, 1)], ("curl", "curl")
        elif kind == "gasp":
            P["arms"] = [None, R.skeleton(P)["head"] + R.V(0.1 * f, 0.62) * S]
            P["hands"] = ("mitten", "fingers")
        elif kind == "film":
            near = 1 if f > 0 else 0
            arms = [None, None]
            arms[near] = sh[near] + R.V(f * 0.95, -0.25) * S
            P["arms"] = arms
        elif kind == "laugh" and k % 2:
            near = 1 if f > 0 else 0
            arms, hands = [None, None], ["mitten", "mitten"]
            arms[near], hands[near] = sh[near] + R.V(f * 1.35, 0.15) * S, "point"
            P["arms"], P["hands"] = arms, tuple(hands)
        F.contact_shadow(cv, x, y + 3, 1.2 * S, 0.28)
        info = R.draw_character(cv, P)
        if kind == "film":
            OB.phone(cv, info["hands"][1 if f > 0 else 0] + R.V(0.05 * f, -0.12) * S, S, 0.0, 0.0)


def _standoff(plan, place, upright):
    points = plan.get("standoff")
    return standoff_of(place, upright, [tuple(p) for p in points] if points else None, _is_look(plan))


def _mark_head(place, mark):
    """About where the head of someone at a mark is (who the others face and point at)."""
    up = {"desk": 2.95, "bed_edge": 4.73, "bed": 0.0, "run": 5.25, "seat": 4.73, "table": 2.95}.get(mark.get("kind"), 5.25)
    return R.V(mark["x"], mark["y"] - up * mark.get("S", place.S))


def _staged(marks, people, place, out):
    """Where everyone stands: their marks; in an upright frame (narrow) whoever stands with him stands closer, so they're
    in it together (as the fight clip's two did, 2026-12-01)."""
    if out[0] >= out[1] or len(people) < 2:
        return marks
    hi = next((k for k, p in enumerate(people) if p.get("who") == "him"), 0)
    gap = (3.1 if len(people) == 2 and place.kind != "desk_room" else 2.55) * place.S
    marks = [dict(m) for m in marks]
    for sign in (-1, 1):   # (each side of him, from the nearest)
        side = sorted((k for k in range(len(marks)) if k != hi and (marks[k]["x"] - marks[hi]["x"]) * sign > 0),
                      key=lambda k: abs(marks[k]["x"] - marks[hi]["x"]))
        at = marks[hi]["x"]
        for k in side:
            at = at + sign * min(abs(marks[k]["x"] - at), gap)
            marks[k]["x"] = at
    return marks


def _acts(plan, place, now, seconds, out):
    """Everyone but the shadow, doing their actions at `now` s into the shot: [(person, mark, result)] and what the place
    shows. Each faces the nearest other person (ctx "f", "other_head"); alone, towards the frame's middle. (The actions run
    on the scene's own clock: scene_clock.)"""
    t, seconds = scene_clock(plan, now), scene_clock(plan, seconds)
    duet = duet_of(plan, place, out)
    state = {"clock": plan["clock"], "clock_given": True} if plan.get("clock") else {}
    if plan.get("streak") is not None:
        state["streak"] = plan["streak"]
    if place.kind != "bed":
        state.setdefault("clock", {"dawn": "6:00", "day": "10:30"}.get(place.light, "1:20"))
    people = [p for p in plan.get("people") or [] if p.get("who") != "shadow"]
    shadow = next((p for p in plan.get("people") or [] if p.get("who") == "shadow"), None)
    marks = _staged([place.marks.get(p.get("at")) or next(iter(place.marks.values())) for p in people], people, place, out)
    if duet:
        marks = [duet.mark(p["who"], t) if p.get("who") in duet.who else m for p, m in zip(people, marks)]
    heads = [_mark_head(place, m) for m in marks]
    hi = next((k for k, p in enumerate(people) if p.get("who") == "him"), None)
    if hi is not None:   # (the shadow behind him: never between him and someone on his right)
        right = any(0 < heads[k][0] - heads[hi][0] < 4.4 * place.S for k in range(len(people)) if k != hi)
        left = any(0 < heads[hi][0] - heads[k][0] < 4.4 * place.S for k in range(len(people)) if k != hi)
        goes = A.way_of(people[hi].get("action"), marks[hi], people[hi].get("dir"))   # (on his way: behind him)
        state["shadow_side"] = -1 if right and not left else 1 if left or not goes else -goes
    acts = []
    for k, person in enumerate(people):
        mark = marks[k]
        others = sorted((j for j in range(len(people)) if j != k), key=lambda j: abs(heads[j][0] - heads[k][0]))
        f, other = (1 if mark["x"] < W * 0.5 else -1), None
        if others:
            other = heads[others[0]]
            f = 1 if other[0] >= heads[k][0] else -1
        ctx = {"place": place, "mark": mark, "eyes": person.get("eyes"), "marks": person.get("marks") or [],
               "seed": 1 + 3 * k + 11 * int(plan.get("seed") or 0), "still": plan.get("still"),
               "look": R.dressed(person.get("look")) if person.get("who") != "him" else {},
               "fit": person.get("build") == "fit", "upright": out[0] < out[1], "f": f, "other_head": other,
               "clock": plan.get("clock"), "refuse_at": person.get("refuse_at"),
               "words_end": max([b["end"] for b in plan.get("bubbles") or []], default=0.0),
               "shadow": shadow.get("action") if shadow and person.get("who") == "him" else None,
               "shadow_before": bool(shadow) and _shadow_start(shadow) < 0, "t": now, "thing": person.get("thing"),
               "how": person.get("how"), "words": person.get("words")}
        if duet and person.get("who") in duet.who:
            a = duet.perform(person["who"], t, seconds, ctx)
        else:
            a = A.perform(person.get("action") or "", t, seconds, ctx)
        state.update(a["state"])
        acts.append((person, mark, a))
    return acts, state


def _him(acts):
    return next(((p, m, a) for p, m, a in acts if p.get("who") == "him"), acts[0] if acts else None)


def _scroll0(plan, place, him, seconds, state):
    """Where he started (the street's scroll at the shot's start): the shadow left behind stays behind from there."""
    shadow = next((p for p in plan.get("people") or [] if p.get("who") == "shadow"), None)
    if shadow and shadow.get("action") == "left_behind" and him:
        state["scroll0"] = A.perform(him[0].get("action") or "", 0.0, seconds,
                                     {"place": place, "mark": him[1]})["state"].get("scroll", 0.0)
    return shadow


def _scene_heads(plan, place, t, out, clear=None):
    """Everyone's head at t on the film's frame, nothing drawn: {who: ((x, y), radius, their pose or None)}; clear: a list
    given what else a bubble keeps clear of (in_the_way)."""
    seconds = float(plan.get("seconds", 5.0))
    upright = out[0] < out[1]
    if _is_standoff(plan):
        so = _standoff(plan, place, upright)
        cx, cy, s = view(*so.at(t, place.centre), so.zoom(t), out)
        found = so.heads(t)
    else:
        acts, state = _acts(plan, place, t, seconds, out)
        him = _him(acts)
        shadow = _scroll0(plan, place, him, seconds, state)
        cx, cy, s = camera(plan, place, him, t, seconds, out, _also(shadow, place, him, t, state, upright),
                           _others(acts, place))
        found = {p.get("who", "him"): (A.head_of(a), a["P"]["S"], a["P"]) for p, m, a in acts}
        g = _posed(shadow, place, him, t, state, upright) if shadow and him else None
        if g and g["dis"] < 0.7 and not (g["since"] is not None and g["since"] > SH.BURN + SH.EYES_LAST):
            found["shadow"] = (g["c"], max(g["r"], 0.55 * place.S), None)
    def there(p):
        return (p[0] - cx) * s + out[0] / 2, (p[1] - cy) * s + out[1] / 2

    if clear is not None:
        clear += [(there(c), rr * s) for h, r, P in found.values() for c, rr in in_the_way(h, r, P)]
    return {w: (there(h), r * s, P) for w, (h, r, P) in found.items()}


_WAYS: dict = {}


def _ways(plan, place, t, out) -> dict:
    """Each bubble showing at t: the way it sits by its speaker's head (_way), decided once for its whole life, from
    where everyone is when it appears and every mark its speaker shows while it's up."""
    ways = {}
    base = json.dumps([plan.get("place"), plan.get("people"), plan.get("seconds"), plan.get("framing"), plan.get("move"),
                       plan.get("clock"), plan.get("standoff"), plan.get("points"), plan.get("stamp")], sort_keys=True,
                      default=str)
    for k, b in enumerate(plan.get("bubbles") or []):
        if not (b["start"] <= t < b["end"]):
            continue
        key = (base, k, b["who"], b["kind"], b["text"], b["start"], b["end"], out)
        if key not in _WAYS:
            if len(_WAYS) > 512:
                _WAYS.clear()
            found, way = [], None
            for tt in np.linspace(b["start"] + 0.02, b["end"] - 0.02, 6):   # (and anyone who comes while it's up: his
                clear = stamp_clear(plan, out)                              # shadow rising behind him, 12-02)
                there = _scene_heads(plan, place, float(tt), out, clear)
                if b["who"] in there:
                    found.append((there, clear))
            if found:
                keep, others, clear = None, [], []
                for there, c in found:
                    k2 = keep_clear(there[b["who"]][2])
                    keep = k2 if keep is None else {"above": max(keep["above"], k2["above"]),
                                                    "sides": keep["sides"] | k2["sides"],
                                                    "beside": keep["beside"] | k2["beside"]}
                    others += [(h, rr) for w, (h, rr, _P) in there.items() if w != b["who"]]
                    clear += c
                _img, bw, bh = bubble(b["kind"], b["text"], _bubble_px(b, out), seed=k + 3)
                total: dict = {}
                for there, _c in found:   # (wherever he is while it's up: he may be walking, 12-02)
                    (hx, hy), r, _P = there[b["who"]]
                    for w, c in _ways_costs(hx, hy, r, bw, bh, keep, others, out, clear).items():
                        total.setdefault(w, []).append(c)
                most = max(len(c) for c in total.values())
                way = min((w for w in total if len(total[w]) == most), key=lambda w: sum(total[w]))
            _WAYS[key] = way
        if _WAYS[key]:
            ways[k] = _WAYS[key]
    return ways


def _standoff_frame(plan, place, t, out, cam=None):
    so = _standoff(plan, place, out[0] < out[1])
    st = so.state(t)
    cv = R.Canvas(W, H, SS, place.bg, 1.0)
    place.back(cv, so.scene_t(t), st)
    info = so.draw(cv, t)
    cx, cy, s = cam or view(*so.at(t, place.centre), info["zoom"], out)
    dx, dy = info["shake"]
    img = shoot(cv.img, cx - dx * out[0] / 1920 / s, cy - dy * out[0] / 1920 / s, s, out)
    hush = so.hush(t)
    if hush > 0.01:   # (the picture closing in on the two of them)
        img = cv2.multiply(img, 1 - 0.9 * hush * (1 - _vignette(out)), dtype=cv2.CV_8U)
    if plan.get("stamp"):
        draw_stamp(img, plan["stamp"], t, float(plan.get("seconds", 5.0)), out, plan.get("stamp_at"))
    if plan.get("bubbles"):
        heads = {w: (((h[0] - cx) * s + out[0] / 2, (h[1] - cy) * s + out[1] / 2), S_ * s,
                     keep_clear(info["hero"] if w == "him" else None))
                 for w, (h, S_) in info["heads"].items()}
        draw_bubbles(img, plan["bubbles"], heads, t, out, _ways(plan, place, t, out))
    return img


def _object_frame(plan, t, out, cam=None):
    """A close-up of an object, alone (onehabit_closeups): the camera eases in a little."""
    seconds = float(plan.get("seconds", 3.0))
    zoom = (1.0 + 0.05 * t / max(seconds, 1e-6)) * (1.04 if out[0] < out[1] else 1.0)
    cx, cy, s = cam or view(W / 2, H / 2, zoom, out)
    img = shoot(CU.close(plan["object"], t, seconds), cx, cy, s, out)
    if plan.get("stamp"):
        draw_stamp(img, plan["stamp"], t, seconds, out, plan.get("stamp_at"))
    return img


def glitch(img, t, amount=1.0):
    """The rewind's picture (the cold open's jump): its slices torn sideways, its colours parted, scan lines, a bar of noise
    rolling up."""
    h, w = img.shape[:2]
    rng = np.random.default_rng(int(t * 30) * 31 + 7)
    out = img.copy()
    y = 0
    while y < h:
        band = int(rng.uniform(0.02, 0.12) * h)
        if rng.random() < 0.55:
            out[y:y + band] = np.roll(out[y:y + band], int(rng.uniform(-1, 1) * 0.06 * w * amount), axis=1)
        y += max(6, band)
    dx = int(0.006 * w * amount) + 1
    out[..., 2] = np.roll(out[..., 2], dx, axis=1)
    out[..., 0] = np.roll(out[..., 0], -dx, axis=1)
    out[::4] = (out[::4] * 0.72).astype(np.uint8)
    bar = int(((1.0 - (t * 1.9) % 1.0)) * h)
    b0, b1 = max(0, bar - int(0.05 * h)), min(h, bar + int(0.05 * h))
    if b1 > b0:
        noise = rng.integers(0, 90, (b1 - b0, w, 1), dtype=np.uint8)
        out[b0:b1] = cv2.add(out[b0:b1], np.repeat(noise, 3, axis=2))
    return out


def _rewound(plan, t):
    """(when the rewind starts, the scene's second to draw there) when t is in the shot's rewind, else None."""
    back = float(plan.get("rewind") or 0.0)
    seconds = float(plan.get("seconds", 5.0))
    if not back or t < seconds - back:
        return None
    u = (t - (seconds - back)) / back
    return max(0.0, (seconds - back) * (1.0 - u ** 1.35))


def him_at(plan: dict, t: float, out=WIDE):
    """Where his head is in the scene t seconds in, and its size: ((x, y), radius)."""
    place = place_of(plan["place"])
    if _is_standoff(plan):
        c, r, _P = _standoff(plan, place, out[0] < out[1]).heads(t)["him"]
        return (float(c[0]), float(c[1])), float(r)
    acts, _state = _acts(plan, place, t, float(plan.get("seconds", 5.0)), out)
    him = _him(acts)
    c = A.head_of(him[2])
    return (float(c[0]), float(c[1])), float(him[2]["P"]["S"])


# --- the hook (your choice of 2026-12-09, "The Shadow first") ----------------------------------------------------------------
HOOK_DARK = 0.975                     # how far the dark takes the picture down (its eyes are drawn again over it)
HOOK_FLICKER = ((0.07, 0.14, 0.8),)   # the light catching: (s after it comes on, until, how dark again)
HOOK_PUNCH = 0.07                     # the camera's jump closer as the light comes on (settling to under half of it)
HOOK_SHAKE, SHOUT_SHAKE = 18.0, 10.0  # its shake (px at 1920 wide) as the light comes on, and as he shouts
HOOK_CUT_IN = 1.18                    # at his first line the camera cuts in this much closer (a jump cut: a new beat)


def hook_dark(plan: dict, t: float) -> float:
    """How dark the hook's picture is at t: 1 (only the Shadow's eyes) until its light comes on, then 0, flickering as
    it catches."""
    light = plan.get("hook")
    if not light:
        return 0.0
    since = t - float(light)
    if since < 0:
        return 1.0
    return next((d for a, b, d in HOOK_FLICKER if a <= since < b), 0.0)


def hook_punch(plan: dict, t: float) -> float:
    """How much closer the hook's camera is at t: a jump as the light comes on, settling; cut in at his first line."""
    since = t - float(plan.get("hook") or 0.0)
    z = 1.0 + HOOK_PUNCH * F.kv(since, [(0.0, 0.0), (0.06, 1.0, "out"), (0.6, 0.4)]) if since >= 0 else 1.0
    his = hook_cut_at(plan)
    return z * HOOK_CUT_IN if his is not None and t >= his else z


def hook_cut_at(plan: dict) -> float | None:
    """When the hook's camera cuts in on him: as his first line comes, after the light (None: he says nothing)."""
    return next((float(b["start"]) for b in plan.get("bubbles") or () if b.get("who") == "him"
                 and float(b["start"]) > float(plan.get("hook") or 0.0)), None)


def hook_shake(plan: dict, t: float) -> float:
    """The hook's shake at t (px at 1920 wide): as the light comes on, and as he shouts."""
    light, out = float(plan.get("hook") or 0.0), 0.0
    if t >= light:
        out += HOOK_SHAKE * math.exp(-(t - light) / 0.2)
    for b in plan.get("bubbles") or ():
        if b.get("who") == "him" and b.get("kind") == "shout" and t >= float(b["start"]):
            out += SHOUT_SHAKE * math.exp(-(t - float(b["start"])) / 0.15)
    return out


def _hook_dark(cv, plan, shadow, place, him, t, now, state, upright):
    """The hook's dark: the picture all but black, the Shadow's red eyes opening over it at his shoulder, its red rim
    faint (darkness, never grey: your rule of 24 November)."""
    d = hook_dark(plan, t)
    if d <= 0.0:
        return
    cv.img = (cv.img.astype(np.float32) * (1.0 - HOOK_DARK * d)).astype(np.uint8)
    if not shadow or not him:
        return
    g = _posed({**shadow, "start": -1.0}, place, him, t, state, upright)
    if g:
        eyes = 0.50 * F.kv(t, [(0.0, 0.25), (0.3, 1.0, "out")])
        SH.head_power(cv, g["c"], g["r"], 0.30 * d, eyes, g.get("power", 10.0), now,
                      eyes_alpha=d * F.kv(t, [(0.0, 0.6), (0.12, 1.0)]))


# --- the narrator's captions (your choice, 2026-12-09: bubbles for the characters, live captions for him) ---------------------
# His words low in the picture while he says them, a short phrase at a time (tools/subtitles.split), each word lighting up in
# the stamps' yellow as he says it (his reading's word times: tools/story_film.said_of). He never speaks while a bubble is up
# (the timeline's turns), so they never share the screen. Wide: above the time stamp's corner; upright: about 70% down, clear
# of the buttons Shorts and Reels lay over the bottom and the right.
GOLD = (255, 210, 31)
CAP_LEAD, CAP_HOLD = 0.08, 0.15   # s a phrase comes before its first word, and the last stays after his last word


def _cap_size(out):
    """His captions' letters (px), the most width of a phrase, and where its middle sits (x, y)."""
    wo, ho = out
    if wo >= ho:
        return int(round(0.046 * ho)), 0.62 * wo, (0.5 * wo, 0.775 * ho)
    return int(round(0.066 * wo)), 0.78 * wo, (0.46 * wo, 0.70 * ho)


@lru_cache(maxsize=64)
def caption_cues(text: str, out) -> tuple:
    """A line cut into the phrases shown in turn (each fits one row)."""
    import subtitles

    px, width, _ = _cap_size(out)
    font = _font(px * 2, 800)
    return tuple(subtitles.split(text, lambda s: font.getlength(s) + px * 0.5 <= width * 2))


@lru_cache(maxsize=256)
def caption_sprite(cue: str, px: int, lit: int):
    """A phrase in the clips' type (cream, a thick ink edge), its word `lit` (-1: none) in yellow; RGBA, drawn twice the size."""
    k = 2
    font = _font(px * k, 800)
    edge = int(round(px * k * 0.13))
    words = cue.split()
    space = font.getlength(" ") + edge * 1.4   # (the ink edges would close the gaps)
    w = sum(font.getlength(x) for x in words) + space * (len(words) - 1)
    img = Image.new("RGBA", (int(w + 4 * edge), int(px * k * 1.45 + 2 * edge)), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    x = 2 * edge
    for j, word in enumerate(words):
        d.text((x, edge + px * k * 0.08), word, font=font, fill=GOLD if j == lit else CREAM, stroke_width=edge,
               stroke_fill=INK_RGB)
        x += font.getlength(word) + space
    return np.asarray(img.resize((img.width // k, img.height // k), Image.LANCZOS))


def draw_captions(img, voice: dict, t: float, out) -> None:
    """The narrator's phrase being said at t, its word being said in yellow."""
    import subtitles

    words, start, end = voice.get("words") or [], float(voice["at"]), float(voice["end"]) + CAP_HOLD
    if not words or not start - 0.01 <= t < end:
        return
    cues = caption_cues(voice["text"], tuple(out))
    spans = subtitles.timed(list(cues), start, end, [w for w in words])
    first = 0
    for cue, (on, off) in zip(cues, spans):
        n = len(cue.split())
        if on <= t < off:
            lit = max((j for j in range(n) if words[first + j] - 0.03 <= t), default=-1)
            px, _, (mx, my) = _cap_size(out)
            spr = caption_sprite(cue, px, lit)
            alpha = min(1.0, (t - on) / CAP_LEAD) * min(1.0, (end - t) / 0.12 if off >= end - 1e-3 else 1.0)
            _over(img, spr, mx - spr.shape[1] / 2, my - spr.shape[0] / 2, alpha)
            return
        first += n


def frame(plan: dict, t: float, out=WIDE, cam=None) -> np.ndarray:
    """The shot's frame t seconds in, at the film's size (BGR), with the narrator's captions. cam: (cx, cy, scale) instead
    of the shot's own camera (the thumbnail's)."""
    img = _frame(plan, t, out, cam)
    if plan.get("voice") and not plan.get("still"):
        draw_captions(img, plan["voice"], t, out)
    return img


def _frame(plan: dict, t: float, out=WIDE, cam=None) -> np.ndarray:
    back = _rewound(plan, t)
    if back is not None:   # (the cold open running back: its moments backwards, without its words)
        return glitch(frame({**plan, "rewind": 0, "bubbles": [], "stamp": "", "voice": None}, back, out, cam), t)
    if plan.get("object"):
        return _object_frame(plan, t, out, cam)
    place = place_of(plan["place"])
    seconds = float(plan.get("seconds", 5.0))
    if _is_standoff(plan):
        return _standoff_frame(plan, place, t, out, cam)
    acts, state = _acts(plan, place, t, seconds, out)
    him = _him(acts)
    shadow = _scroll0(plan, place, him, seconds, state)
    upright = out[0] < out[1]
    cx, cy, s = cam or camera(plan, place, him, t, seconds, out, _also(shadow, place, him, t, state, upright),
                              _others(acts, place))
    cv = R.Canvas(W, H, SS, place.bg, 1.0)
    now = scene_clock(plan, t)
    place.back(cv, now, state)
    crowd(cv, plan, place, now, out)
    heads, last = {}, None
    g = _posed(shadow, place, him, t, state, upright) if shadow and him else None
    if g:   # (behind him: drawn first; in the glass when it's his reflection's)
        glass = place.mirror if him[1].get("kind") == "mirror" else None
        before = cv.img.copy() if glass else None
        got_s, last = SH.draw(cv, g, now, place.S)
        if glass:
            A.inside(cv, before, glass)
        if got_s:
            heads["shadow"] = (got_s[0], max(got_s[1], 0.55 * place.S), keep_clear(None))   # (small, its bubble keeps clear)
    got_him, infos = None, []
    order = sorted(acts, key=lambda q: (not q[1].get("behind"), q[1].get("y", 0.0)))   # (the farther first)
    counter = getattr(place, "front_piece", None) if getattr(place, "TOP", None) else None
    for k, (person, mark, a) in enumerate(order):
        if counter and k and order[k - 1][1].get("behind") and not mark.get("behind"):   # (the counter over whoever stands behind it)
            counter(cv, -20, W + 20)
        for extra in a.get("before") or ():
            extra(cv)
        if a.get("contact"):
            F.contact_shadow(cv, *a["contact"])
        elif mark.get("kind") in ("stand", "bed_edge", "seat") and place.kind in CONTACT:
            rx, al, dy = CONTACT[place.kind]
            F.contact_shadow(cv, a["P"].get("x", mark["x"]), mark["y"] + dy, rx * a["P"]["S"], al)
        between = place.between(a["between"], state, now) if a.get("between") else a.get("between_fn")
        got = a["draw"](cv) if a.get("draw") else R.draw_character(cv, a["P"], between=between)
        for extra in a.get("after") or ():   # (sweat flicked off, a shine, steam, a tear falling)
            extra(cv)
        heads[person.get("who", "him")] = (got["head"], a["P"]["S"], keep_clear(a["P"]))
        infos.append((a, got))
        if person is him[0]:
            got_him = got
    if counter and order and order[-1][1].get("behind"):
        counter(cv, -20, W + 20)
    if place.kind == "desk_room" and not any(a.get("between") for _p, _m, a in acts):   # (nobody at the desk: it's drawn
        place.between("desk", state, now)(cv)                                           # over whoever stands behind it)
    glaring = [(a, got) for a, got in infos if a.get("glare")]
    if len(glaring) == 2:
        _glare(cv, glaring, t)
    if shadow and got_him:
        _thread(cv, shadow.get("action"), place, got_him, t, state)
    if last:
        last(cv)
    place.front(cv, now, state)
    if plan.get("hook"):   # (the hook: the dark, only its eyes, until the light snaps on; then the camera jumps)
        _hook_dark(cv, plan, shadow, place, him, t, now, state, upright)
        if cam is None:
            s *= hook_punch(plan, t)
        state["shake"] = state.get("shake", 0.0) + hook_shake(plan, t)
    shake = state.get("shake", 0.0) * out[0] / 1920
    if shake > 0.01:
        cx, cy = cx - shake * math.sin(t * 91) / s, cy - shake * math.cos(t * 77) / s
    img = shoot(cv.img, cx, cy, s, out)
    if state.get("red_edge", 0.0) > 0.01:
        img = _red_edges(img, state["red_edge"], out)
    if state.get("dip", 0.0) > 0.01:   # (hours jumping: the clips' dip)
        img = (img.astype(np.float32) * (1 - 0.40 * state["dip"])).astype(np.uint8)
    if plan.get("stamp"):
        draw_stamp(img, plan["stamp"], t, seconds, out, plan.get("stamp_at"))
    if plan.get("bubbles"):
        heads_out = {w: (((h[0] - cx) * s + out[0] / 2, (h[1] - cy) * s + out[1] / 2), S_ * s, keep)
                     for w, (h, S_, keep) in heads.items()}
        draw_bubbles(img, plan["bubbles"], heads_out, t, out, _ways(plan, place, t, out))
    return img


def _glare(cv, glaring, t):
    """The glare between two furious people's eyes (the test clip_argue's), flickering."""
    (a0, g0), (a1, g1) = sorted(glaring, key=lambda q: q[1]["head"][0])
    if len(g0["eyes"]) < 2 or len(g1["eyes"]) < 2:
        return
    S = a0["P"]["S"]
    a, b = np.asarray(g0["eyes"][1], float), np.asarray(g1["eyes"][0], float)
    rng = np.random.default_rng(int(t * 15))
    d = b - a
    n = np.array([-d[1], d[0]]) / (np.linalg.norm(d) + 1e-9)
    pts = [a + d * u + n * rng.uniform(-0.10, 0.10) * S * (0 < u < 1) for u in np.linspace(0, 1, 8)]
    al = min(1.0, max(0.0, (t - 0.35) / 0.1)) * (0.75 + 0.25 * rng.random())
    for wd, col, k in ((13, F.YELLOW, 0.30), (5.5, F.YELLOW, 1.0), (2.2, R.WHITE, 1.0)):
        if al > 0.01:
            cv.stroke(pts, col, wd, alpha=k * al, wobble=0.0)


_EDGES: dict = {}


def _red_edges(img, a, out):
    """Anger's red creeping in from the frame's edges (the test clip_anger's), at the film's size."""
    if out not in _EDGES:
        w, h = out
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        d = ((xx - w / 2) / (w / 2)) ** 2 + ((yy - h / 2) / (h / 2)) ** 2
        _EDGES[out] = np.clip((d - 0.35) / 0.9, 0, 1)[..., None]
    m = _EDGES[out] * a
    return (img.astype(np.float32) * (1 - 0.6 * m) + np.array(R.hexc("#B0141E"), np.float32) * 0.6 * m).astype(np.uint8)


def sounds_of(plan: dict, out=WIDE) -> list[tuple]:
    """The shot's sounds: [(t, kind, x in the scene, dur or None)]: what everyone does, the shadow arriving and
    whispering, the bubbles popping in."""
    if plan.get("object"):
        return [(at, kind, W * 0.5, None) for at, kind in CU.sounds(plan["object"], float(plan.get("seconds", 3.0)))]
    place = place_of(plan["place"])
    seconds = float(plan.get("seconds", 5.0))
    events = []
    shadow = next((p for p in plan.get("people") or [] if p.get("who") == "shadow"), None)
    points = [tuple(p) for p in plan.get("points") or []]
    if _is_standoff(plan):
        so = _standoff(plan, place, out[0] < out[1])
        events += [(t, k, x, None) for t, k, x in so.sounds(seconds)]
        xs = {"him": so.x0, "shadow": so.x0}
    else:
        acts, state = _acts(plan, place, 0.0, seconds, out)
        for person, mark, a in acts:
            for e in a.get("sounds") or ():
                kind, at, x = e[0], float(e[1]), float(e[2])
                events.append((OW.time_of(points, at) if points else at, kind, x, e[3] if len(e) > 3 else None))
        if plan.get("crowd") in ("laugh", "cheer", "gasp"):
            events.append((0.25, {"laugh": "laugh", "cheer": "cheer", "gasp": "murmur"}[plan["crowd"]], W * 0.5, None))
        if points:   # (slow motion: his heart, over the silence)
            for (t0, a0), (t1, a1) in zip(points, points[1:]):
                if t1 - t0 > 0.5 and 0.05 < (a1 - a0) / (t1 - t0) < 0.6:
                    events += [(t0 + 0.10 + 0.55 * j, "heart", xs0, None) for xs0 in (W * 0.5,)
                               for j in range(int((t1 - t0) / 0.55))]
        him = _him(acts)
        xs = {p.get("who", "him"): A.head_of(a)[0] for p, m, a in acts}
        form = (shadow or {}).get("action")
        if him and form in SH.FORMS:
            g0 = _posed({**shadow, "start": -1.0}, place, him, 0.0, state, out[0] < out[1])
            sx = float(g0["c"][0]) if g0 else xs.get("him", W * 0.5)
            xs["shadow"] = sx
            start = _shadow_start(shadow)
            powered = shadow.get("power") is not None
            if start >= 0:
                events.append((start, "arrives" if powered else "rumble", sx, None))
            if powered:
                p = shadow["power"]   # (changing: it swells, or a piece breaks off; its ending)
                p0, p1 = (p, p) if np.isscalar(p) else (p[0], p[1])
                turn = shadow.get("turn_at")
                if form == "feeds" and turn is not None and p1 > p0:
                    events.append((float(turn), "swell", sx, None))
                if form == "refused" and turn is not None:
                    events.append((float(turn), "breaks", sx, None))
                if form == "last" and shadow.get("end_at") is not None:
                    at = float(shadow["end_at"])
                    for kind, late in {"ash": (("burn", 0.0),), "glass": (("shatter", 0.34),), "speck": (("blink", 0.0),),
                                       "sunlight": (("shine", 0.0), ("burn", 0.2)), "walked_through": (("whoosh_big", 0.0),),
                                       "mirror": (("whoosh", 0.0), ("shatter", 0.85))}.get(shadow.get("ending"), (("burn", 0.0),)):
                        events.append((at + late, kind, sx, None))
            if form == "left_behind":
                events.append((start + 0.6, "burn", sx, None))
            if form == "resisted":   # (it burning away once he refuses it)
                at = state["snap_t"] + 0.5 if state.get("snap_t") is not None else shadow.get("burn_at")
                if at is not None:
                    events.append((float(at), "burn", sx, None))
    if plan.get("hook"):   # (in the dark only its arrival and its whisper: the room comes on with the light, snapping on)
        light = float(plan["hook"])
        events = [e if e[0] >= light or e[1] in ("arrives", "whisper") else (light, *e[1:]) for e in events]
        events.append((light, "lights", W * 0.5, None))
    if plan.get("rewind"):
        at = seconds - float(plan["rewind"])
        events = [e for e in events if e[0] < at] + [(at, "rewind", W * 0.5, float(plan["rewind"]))]
    for b in plan.get("bubbles") or ():
        events.append((float(b["start"]), "whisper" if b.get("kind") == "whisper" else "pop", xs.get(b["who"], W * 0.5),
                       None))
    return [e for e in events if 0 <= e[0] < seconds]


# --- the film -----------------------------------------------------------------------------------------------------------------
def render(plans: list[dict], path: Path, out=WIDE, sheet_every: float = 0.0) -> Path:
    """Shots one after another into a film with its sound, a contact sheet of their moments (two a shot, or one every
    sheet_every seconds) and the sound's events (path.with_suffix(".sound.json"))."""
    import onehabit_sound as SND
    path.parent.mkdir(parents=True, exist_ok=True)
    picture = path.with_name(path.stem + "_picture.mp4")
    enc = subprocess.Popen([F.ffmpeg(), "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s",
                            f"{out[0]}x{out[1]}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "medium",
                            "-crf", "18", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(picture)],
                           stdin=subprocess.PIPE)
    sheet, events, start = [], [], 0.0
    for plan in plans:
        n = int(round(float(plan.get("seconds", 5.0)) * FPS))
        if sheet_every:
            picks = {int(round(x * FPS)) for x in np.arange(sheet_every / 2, n / FPS, sheet_every)}
        else:
            picks = {int(n * 0.30), int(n * 0.75)}
        for f in range(n):
            img = frame(plan, f / FPS, out)
            enc.stdin.write(img.tobytes())
            if f in picks:
                small = cv2.resize(img, (out[0] // 3, out[1] // 3), interpolation=cv2.INTER_AREA)
                cv2.putText(small, f"{start + f / FPS:5.1f}s", (8, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255),
                            1, cv2.LINE_AA)
                sheet.append(small)
        room = ROOM.get(plan["place"].get("kind"), "room")
        spread = 0.75 if out[0] >= out[1] else 0.35
        for at, kind, x, dur in sounds_of(plan, out):
            pan = float(np.clip((x - W / 2) / (W / 2) * spread, -0.85, 0.85))
            events.append((start + at, kind, pan, dur, room))
        start += n / FPS
    enc.stdin.close()
    enc.wait()
    samples = SND.mix(events, start)
    SND.master(samples, picture, path)
    picture.unlink(missing_ok=True)
    path.with_suffix(".sound.json").write_text(json.dumps(events, indent=0), encoding="utf-8")
    cols = 4 if out[0] >= out[1] else 6
    while len(sheet) % cols:
        sheet.append(np.zeros_like(sheet[0]))
    grid = np.vstack([np.hstack(sheet[i:i + cols]) for i in range(0, len(sheet), cols)])
    cv2.imwrite(str(path.with_suffix(".jpg")), grid, [cv2.IMWRITE_JPEG_QUALITY, 86])
    sound_sheet(samples, events, start, path.with_suffix(".sound.png"))
    print(SND.loudness(path))
    return path


def sound_sheet(samples, events, seconds, dest):
    """The sound's waveform (left above, right below) with a line at each second and a mark at every sound: a check of
    the timing by eye."""
    import onehabit_sound as SND
    Wd, Hw = 1920, 420
    img = np.full((Hw, Wd, 3), 18, np.uint8)
    for ch, y0 in ((0, Hw * 0.30), (1, Hw * 0.75)):
        x = samples[:, ch]
        per = max(1.0, x.size / Wd)
        for px in range(Wd):
            a = x[int(px * per):int((px + 1) * per)]
            if a.size:
                hgt = min(1.0, float(np.abs(a).max()) * 1.6) * Hw * 0.20
                cv2.line(img, (px, int(y0 - hgt)), (px, int(y0 + hgt)), (200, 180, 90), 1)
    for s in range(int(seconds) + 1):
        X = int(s / seconds * (Wd - 1))
        cv2.line(img, (X, 0), (X, Hw), (55, 55, 55), 1)
        if s % 5 == 0:
            cv2.putText(img, f"{s}s", (X + 3, 14), cv2.FONT_HERSHEY_SIMPLEX, 0.42, (160, 160, 160), 1, cv2.LINE_AA)
    for k, (at, kind, pan, dur, room) in enumerate(events):
        X = int(at / seconds * (Wd - 1))
        cv2.line(img, (X, 20), (X, Hw), (60, 60, 230), 1)
        cv2.putText(img, kind, (X + 2, 30 + 12 * (k % 6)), cv2.FONT_HERSHEY_SIMPLEX, 0.36, (120, 120, 250), 1,
                    cv2.LINE_AA)
    cv2.imwrite(str(dest), img)
    return SND


# --- the demo (2026-12-01: the shadow, sound, the fixes; 2026-12-02: the floating head, only behind him, his refusal) ----
DESK = {"kind": "desk_room", "light": "night", "computer": True, "calendar": True}
DEMO = [
    # the old life: working at 2:47; its head at his shoulder, watching
    {"place": DESK, "seconds": 5.0, "framing": "wide", "move": "push_in", "clock": "2:47",
     "people": [{"who": "him", "action": "typing", "eyes": "tired"}, {"who": "shadow", "action": "watch", "start": 1.2}],
     "bubbles": [{"who": "him", "kind": "think", "text": "Just five more minutes.", "start": 0.8, "end": 3.4}]},
    # its head at his shoulder whispers; its thread drags his hand to the phone
    {"place": DESK, "seconds": 6.0, "framing": "medium", "move": "push_in", "clock": "2:48",
     "people": [{"who": "him", "action": "pulled"}, {"who": "shadow", "action": "pull", "start": 0.0}],
     "bubbles": [{"who": "shadow", "kind": "whisper", "text": "Just one more video.", "start": 0.5, "end": 2.9},
                 {"who": "him", "kind": "think", "text": "No... I have work.", "start": 3.2, "end": 5.6}]},
    # he gives in: his streak vanishes; it's pleased
    {"place": DESK, "seconds": 5.0, "framing": "wide", "move": "push_in", "clock": "2:49",
     "people": [{"who": "him", "action": "gives_in"}, {"who": "shadow", "action": "grin", "start": -1.0}],
     "bubbles": [{"who": "shadow", "kind": "whisper", "text": "Good. You deserve it.", "start": 2.2, "end": 4.6}]},
    # hours gone
    {"place": DESK, "seconds": 4.0, "framing": "medium", "move": "still", "clock": "4:58",
     "people": [{"who": "him", "action": "shocked"}],
     "bubbles": [{"who": "him", "kind": "shout", "text": "No, no, no!", "start": 1.0, "end": 3.6}]},
    # in bed, crying; its head at his shoulder, watching
    {"place": {"kind": "bedroom", "light": "night", "weather": "rain", "lamp": False}, "seconds": 5.0,
     "framing": "wide", "move": "still",
     "people": [{"who": "him", "action": "crying", "at": "bed_edge"}, {"who": "shadow", "action": "watch", "start": 0.8}],
     "bubbles": [{"who": "him", "kind": "think", "text": "Why can't I stop?", "start": 1.2, "end": 4.4}]},
    # the morning: he decides
    {"place": {"kind": "bedroom", "light": "dawn", "lamp": False}, "seconds": 4.0, "framing": "medium",
     "move": "still", "people": [{"who": "him", "action": "wipe_tears", "at": "bed_edge"}],
     "bubbles": [{"who": "him", "kind": "think", "text": "Tomorrow, I start again.", "start": 1.4, "end": 3.8}]},
    # his transformation: its head at his shoulder; he denies it and steps forward, leaving it behind (no fighting)
    {"place": {"kind": "inner_room"}, "seconds": 9.5, "framing": "wide",
     "people": [{"who": "him", "action": "denies"}, {"who": "shadow", "action": "denied"}],
     "bubbles": [{"who": "shadow", "kind": "whisper", "text": "Come on. Just once.", "start": 0.45, "end": 1.95},
                 {"who": "him", "kind": "say", "text": "No.", "start": 2.0, "end": 2.95},
                 {"who": "shadow", "kind": "whisper", "text": "You always come back.", "start": 3.1, "end": 4.55},
                 {"who": "him", "kind": "shout", "text": "Enough!", "start": 4.9, "end": 6.2}]},
    # the final test: it whispers again; he pulls free, looks it in the eye, turns the phone down; it burns away
    {"place": DESK, "seconds": 6.5, "framing": "medium", "move": "push_in", "clock": "11:40",
     "people": [{"who": "him", "action": "resists"}, {"who": "shadow", "action": "resisted", "start": 0.0}],
     "bubbles": [{"who": "shadow", "kind": "whisper", "text": "Just one more video.", "start": 0.2, "end": 2.45},
                 {"who": "him", "kind": "say", "text": "Not today.", "start": 2.8, "end": 4.9}]},
    # he runs on; it floats back behind him and burns away
    {"place": {"kind": "street", "light": "dawn"}, "seconds": 6.0, "framing": "wide", "move": "still",
     "people": [{"who": "him", "action": "run", "at": "run"}, {"who": "shadow", "action": "left_behind", "start": 0.0}]},
]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.strip().splitlines()[0])
    ap.add_argument("what", choices=("demo",))
    ap.add_argument("--upright", action="store_true")
    ap.add_argument("--every", type=float, default=0.0, help="a contact-sheet frame every this many seconds")
    args = ap.parse_args()
    out = UPRIGHT if args.upright else WIDE
    path = Path(__file__).resolve().parents[1] / ".tmp" / "onehabit_demo" / ("demo_short.mp4" if args.upright else
                                                                             "demo.mp4")
    print(render(DEMO, path, out, sheet_every=args.every))
    return 0


if __name__ == "__main__":
    sys.exit(main())
