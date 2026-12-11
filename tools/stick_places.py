"""The stick films' places and props (2026-12-11): glowing outlines on black, like the user's storyboard (the desk, the
rock, the summit, the hill). Each place knows its floor (ground(x)), where someone can sit or lie, and what it draws
behind him (back) and in front of him (front: a desk over his legs). Props are drawn at a point: a floor prop stands on
it, a wall prop hangs centred on it, a hand prop is held there.

Stage units: his standing height 1.0, the ground y = 0, y up. Lines are drawn with stick_draw's Frame."""
from __future__ import annotations

import math

import numpy as np

import stick_draw as D
import stick_rig as R

LW = 0.0055        # a prop's line width (the demo's desk and books)
PV = 0.75          # a prop's brightness
A = R.ANKLE_UP


def _box(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def outline(fr: D.Frame, pts, value: float = PV, width: float = LW, closed: bool = True, solid: bool = True,
            color=D.SOFTWHITE):
    """A glowing outline; solid: black inside (it hides the light behind it)."""
    if solid and closed:
        fr.hide(pts)
    fr.line(pts, width, color, value, closed)


def _circle(c, r, n=40, a0=0.0, a1=2 * math.pi):
    th = np.linspace(a0, a1, n)
    return np.stack([c[0] + r * np.cos(th), c[1] + r * np.sin(th)], 1)


# --- props -----------------------------------------------------------------------------------------------------------
def phone(fr, at, t=0.0, value=1.0, angle=0.0, glow=1.0, dots=0):
    """A phone at `at` (its middle), its screen glowing; dots: red notification dots popping out."""
    w, h = 0.045, 0.08
    r = math.radians(angle)
    rot = lambda v: (at[0] + v[0] * math.cos(r) - v[1] * math.sin(r), at[1] + v[0] * math.sin(r) + v[1] * math.cos(r))
    pts = [rot(v) for v in ((-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2))]
    fr.fill(pts, (0.62, 0.78, 1.0), 0.55 * glow * value)
    fr.line(pts, 0.004, D.WHITE, value, closed=True)
    fr.soft(at, 0.10, 0.10, (0.55, 0.72, 1.0), 0.28 * glow * value)
    for i in range(dots):
        fr.disc(rot((w / 2, h / 2 - 0.004 - i * 0.022)), 0.010, D.RED, value)


def laptop(fr, at, value=PV, face=-1, glow=1.0):
    """An open laptop on a desk at `at` (the middle of its base), its lid at the far side from whoever faces it (face:
    which way that person looks), the screen's cool light falling toward them."""
    x, y = at
    outline(fr, [(x - 0.13, y), (x + 0.13, y), (x + 0.13, y + 0.012), (x - 0.13, y + 0.012)], value)
    hinge = (x + face * 0.12, y + 0.012)
    top = (hinge[0] + face * 0.02, y + 0.20)
    fr.line([hinge, top], 0.009, D.WHITE, value)
    fr.soft(((hinge[0] + top[0]) / 2 - face * 0.06, (hinge[1] + top[1]) / 2), 0.14, 0.12, (0.6, 0.75, 1.0),
            0.22 * glow)


def books(fr, at, n=3, value=PV, seed=12):
    x, y = at
    rng = np.random.default_rng(seed)
    for i in range(n):
        w, h, dx = rng.uniform(0.25, 0.31), rng.uniform(0.042, 0.055), rng.uniform(-0.018, 0.018)
        pts = _box(x + dx - w / 2, y, x + dx + w / 2, y + h)
        outline(fr, pts, value)
        for k in (0.35, 0.65):
            fr.line([(x + dx - w / 2 + 0.02, y + h * k), (x + dx + w / 2 - 0.035, y + h * k)], 0.0025, D.WHITE,
                    value * 0.4)
        y += h + 0.004
    return y


def notebook(fr, at, value=PV, lines=0.0):
    x, y = at
    paper = [(x - 0.155, y + 0.006), (x + 0.155, y + 0.006), (x + 0.18, y + 0.055), (x - 0.13, y + 0.055)]
    fr.line(paper, 0.004, D.WHITE, value * 1.1, closed=True)
    done = int(lines)
    for i in range(min(4, done + 1)):
        frac = 1.0 if i < done else lines - done
        if frac <= 0:
            break
        yy = y + 0.016 + i * 0.008
        x0 = x - 0.12 + i * 0.006
        xs = np.linspace(x0, x0 + 0.25 * frac, max(2, int(30 * frac)))
        fr.line(np.stack([xs, yy + 0.0025 * np.sin(xs * 160)], 1), 0.0022, D.WHITE, 0.5 * value)


def lamp(fr, at, on=1.0, value=PV, reach=(-0.72, 0.18), y_to=None):
    """The demo's desk lamp: base at `at`, its warm cone down onto the desk (reach: where the cone lands, x0..x1)."""
    bx, by = at
    base = (bx, by + 0.035)
    elbow, head = (bx - 0.08, by + 0.40), (bx + 0.17, by + 0.54)
    axis = np.array([0.45, -0.89])
    axis /= np.hypot(*axis)
    rot = lambda v, a: np.array([v[0] * math.cos(a) - v[1] * math.sin(a), v[0] * math.sin(a) + v[1] * math.cos(a)])
    L = 0.17
    e1, e2 = np.asarray(head) + rot(axis, 0.5) * L, np.asarray(head) + rot(axis, -0.5) * L
    mouth = (e1 + e2) / 2
    floor = by + 0.02 if y_to is None else y_to
    if on > 0:
        D.cone(fr, mouth, (reach[0], floor), (reach[1], floor), D.WARM, 0.42 * on, soft=0.05)
        fr.soft(((reach[0] + reach[1]) / 2, floor + 0.03), 0.5, 0.06, D.WARM, 0.32 * on)
        fr.soft(tuple(mouth), 0.16, 0.16, D.WARM, 0.45 * on)
    shade = np.concatenate([[head], [e1], [mouth + (e1 - mouth) * 0.5 + axis * 0.012], [mouth + axis * 0.02],
                            [mouth + (e2 - mouth) * 0.5 + axis * 0.012], [e2]])
    outline(fr, shade, 0.85 * value / PV * PV, color=D.WHITE)
    fr.line([base, elbow, head], 0.0065, D.WHITE, 0.85 * value)
    th = np.linspace(0, 2 * math.pi, 30)
    fr.line(np.stack([base[0] + 0.085 * np.cos(th), base[1] - 0.025 + 0.018 * np.sin(th)], 1), 0.005, D.WHITE,
            0.8 * value)
    if on > 0:
        fr.disc(tuple(mouth + axis * 0.008), 0.024, D.WARM, on)


def cup(fr, at, t=0.0, value=PV):
    x, y = at
    outline(fr, [(x - 0.035, y), (x + 0.035, y), (x + 0.04, y + 0.08), (x - 0.04, y + 0.08)], value)
    fr.line(_circle((x + 0.05, y + 0.045), 0.022, 16, -1.4, 1.4), 0.004, D.SOFTWHITE, value)
    for i in range(2):   # (steam)
        s = np.linspace(0, 1, 16)
        xs = x - 0.012 + i * 0.024 + 0.012 * np.sin(s * 6 + t * 2.4 + i)
        fr.line(np.stack([xs, y + 0.10 + s * 0.10], 1), 0.003, D.SOFTWHITE, 0.35 * value)


def candle(fr, at, t=0.0, value=PV):
    x, y = at
    outline(fr, _box(x - 0.02, y, x + 0.02, y + 0.10), value)
    f = 1 + 0.12 * math.sin(t * 13) + 0.06 * math.sin(t * 29)
    flame = _circle((x, y + 0.125), 0.014, 20)
    flame[:, 1] += np.maximum(0, flame[:, 1] - (y + 0.125)) * 1.6 * f
    fr.fill(flame, D.WARM, 1.0)
    fr.soft((x, y + 0.13), 0.12, 0.12, D.WARM, 0.35 * f)


def alarm_clock(fr, at, t=0.0, value=PV, ringing=0.0):
    x, y = at
    jit = 0.008 * ringing * math.sin(t * 90)
    c = (x + jit, y + 0.07)
    fr.hide(_circle(c, 0.06, 30))
    fr.line(_circle(c, 0.06, 30), 0.005, D.WHITE, value, closed=True)
    fr.line([c, (c[0], c[1] + 0.04)], 0.004, D.WHITE, value)
    fr.line([c, (c[0] + 0.03, c[1])], 0.004, D.WHITE, value)
    for s in (-1, 1):
        fr.line(_circle((c[0] + s * 0.045, c[1] + 0.055), 0.022, 12, 0, math.pi), 0.005, D.WHITE, value)
        fr.line([(c[0] + s * 0.03, c[1] - 0.05), (c[0] + s * 0.05, y)], 0.004, D.WHITE, value)
    if ringing > 0:
        for s in (-1, 1):
            for k in range(2):
                r = 0.09 + k * 0.035
                fr.line(_circle(c, r, 8, math.pi / 2 - s * 0.9 - 0.25, math.pi / 2 - s * 0.9 + 0.25), 0.004, D.WHITE,
                        ringing * (0.8 - 0.3 * k) * (0.5 + 0.5 * math.sin(t * 20 + k)))


def wall_clock(fr, at, t=0.0, value=PV, speed=1.0):
    c = at
    fr.hide(_circle(c, 0.11, 40))
    fr.line(_circle(c, 0.11, 40), 0.005, D.WHITE, value, closed=True)
    for k in range(12):
        a = k * math.pi / 6
        fr.line([(c[0] + 0.085 * math.cos(a), c[1] + 0.085 * math.sin(a)),
                 (c[0] + 0.10 * math.cos(a), c[1] + 0.10 * math.sin(a))], 0.003, D.WHITE, value * 0.7)
    am = math.pi / 2 - t * speed * 2 * math.pi / 3.0
    ah = math.pi / 2 - t * speed * 2 * math.pi / 36.0
    fr.line([c, (c[0] + 0.08 * math.cos(am), c[1] + 0.08 * math.sin(am))], 0.004, D.WHITE, value)
    fr.line([c, (c[0] + 0.05 * math.cos(ah), c[1] + 0.05 * math.sin(ah))], 0.006, D.WHITE, value)


def calendar(fr, at, value=PV, crossed=0):
    x, y = at
    outline(fr, _box(x - 0.16, y - 0.14, x + 0.16, y + 0.14), value)
    fr.line([(x - 0.16, y + 0.09), (x + 0.16, y + 0.09)], 0.004, D.WHITE, value)
    for i in range(28):
        cx, cy = x - 0.13 + (i % 7) * 0.043, y + 0.06 - (i // 7) * 0.048
        fr.line(_box(cx - 0.012, cy - 0.014, cx + 0.012, cy + 0.014), 0.002, D.SOFTWHITE, value * 0.35, closed=True)
        if i < crossed:
            fr.line([(cx - 0.014, cy - 0.016), (cx + 0.014, cy + 0.016)], 0.004, D.RED, 0.9)
            fr.line([(cx - 0.014, cy + 0.016), (cx + 0.014, cy - 0.016)], 0.004, D.RED, 0.9)


def window(fr, at, value=PV, moon=True, w=0.46, h=0.52):
    x, y = at
    outline(fr, _box(x - w / 2, y - h / 2, x + w / 2, y + h / 2), value, solid=False)
    fr.line([(x, y - h / 2), (x, y + h / 2)], 0.004, D.SOFTWHITE, value * 0.8)
    fr.line([(x - w / 2, y), (x + w / 2, y)], 0.004, D.SOFTWHITE, value * 0.8)
    fr.line([(x - w / 2 - 0.03, y - h / 2), (x + w / 2 + 0.03, y - h / 2)], 0.006, D.SOFTWHITE, value)
    if moon:
        mc = (x + w * 0.22, y + h * 0.22)
        fr.soft(mc, 0.16, 0.16, (0.7, 0.8, 1.0), 0.18)
        fr.fill(_circle(mc, 0.05, 30), D.WHITE, 0.85)
        fr.fill(_circle((mc[0] + 0.022, mc[1] + 0.012), 0.045, 30), (0.0, 0.0, 0.0), 0.0)
        fr.hide(_circle((mc[0] + 0.024, mc[1] + 0.014), 0.044, 30))


def door(fr, at, value=PV, light=1.0, w=0.40, h=0.98, open_=0.0):
    x, y = at
    frame = _box(x - w / 2, y, x + w / 2, y + h)
    if light > 0:
        fr.soft((x, y + 0.01), w * 0.8, 0.03, D.WARM, 0.55 * light)
        fr.line([(x - w / 2 + 0.02, y + 0.004), (x + w / 2 - 0.02, y + 0.004)], 0.006, D.WARM, light)
    outline(fr, frame, value)
    if open_ > 0:   # (light pouring through a gap)
        gx = x + w / 2 - open_ * w
        fr.fill(_box(gx, y, x + w / 2, y + h), D.WARM, 0.9 * light)
        fr.soft((x + w / 2, y + h / 2), 0.4 * open_ + 0.1, h * 0.6, D.WARM, 0.5 * light)
    fr.disc((x + w / 2 - 0.06, y + h * 0.48), 0.014, D.WHITE, value)


def big_mirror(fr, at, value=PV, w=0.48, h=1.32):
    x, y = at
    fr.wash((0, 0, 0), 0)
    outline(fr, _box(x - w / 2, y, x + w / 2, y + h), value * 1.1)
    for k in (0.25, 0.55):   # (glints)
        fr.line([(x - w / 2 + 0.05 + k * 0.1, y + h * (0.9 - k)), (x - w / 2 + 0.12 + k * 0.1, y + h * (0.98 - k))],
                0.003, D.WHITE, 0.3)


def bed(fr, at, value=PV, length=1.05, top=0.22, pillow=-1):
    """A bed from the side: its frame from x to x + length, mattress top at `top`, pillow at its pillow end."""
    x0, y = at
    x1 = x0 + length
    outline(fr, _box(x0, y + 0.06, x1, top), value)
    head_x = x0 if pillow < 0 else x1
    fr.line([(head_x, y), (head_x, top + 0.26)], 0.007, D.SOFTWHITE, value)
    foot_x = x1 if pillow < 0 else x0
    fr.line([(foot_x, y), (foot_x, top + 0.08)], 0.007, D.SOFTWHITE, value)
    px = head_x - pillow * 0.13
    pil = _circle((px, top + 0.035), 0.1, 30)
    pil[:, 1] = top + 0.035 + (pil[:, 1] - top - 0.035) * 0.38
    outline(fr, pil, value * 0.9)
    return (x0, x1, top, pillow)


def blanket(fr, at, value=PV, length=1.05, top=0.22, pillow=-1, over=0.62):
    """The blanket over whoever lies in the bed (drawn in front of him)."""
    x0, y = at
    x1 = x0 + length
    a, b = (x1 - length * over, x1) if pillow < 0 else (x0, x0 + length * over)
    pts = [(a, top + 0.005), (a + 0.04, top + 0.075), (b - 0.02, top + 0.07), (b + 0.01, top + 0.005)]
    fr.cover(np.concatenate([pts, [(b + 0.01, top - 0.05), (a, top - 0.05)]]))
    fr.line(pts, 0.005, D.SOFTWHITE, value)
    fr.line([(a, top - 0.05), (a, top + 0.005)], 0.004, D.SOFTWHITE, value * 0.6)


def chair(fr, at, value=PV, face=1, seat=0.22):
    x, y = at
    back = x - face * 0.10
    fr.line([(back, y), (back, seat + 0.42)], 0.006, D.SOFTWHITE, value)
    fr.line([(back, seat), (x + face * 0.12, seat)], 0.007, D.SOFTWHITE, value)
    fr.line([(x + face * 0.11, seat), (x + face * 0.11, y)], 0.006, D.SOFTWHITE, value)


def desk(fr, at, value=PV, x0=-1.02, x1=0.82, top=0.28):
    """The demo's desk (front: drawn over whoever sits behind it)."""
    back = top + 0.065
    tp = [(x0, top), (x1, top), (x1 + 0.05, back), (x0 + 0.05, back)]
    front = [(x0, at[1] - 0.4), (x1, at[1] - 0.4), (x1, top), (x0, top)]
    fr.cover(np.concatenate([front, tp[1:3], tp[3:]]))
    fr.line(tp, LW, D.WHITE, value, closed=True)
    fr.line([(x0, top), (x0, at[1] - 0.4)], LW, D.WHITE, value * 0.8)
    fr.line([(x1, top), (x1, at[1] - 0.4)], LW, D.WHITE, value * 0.8)
    fr.line([(x0 + 0.06, top - 0.06), (x1 - 0.06, top - 0.06)], 0.003, D.WHITE, value * 0.33)


def bench(fr, at, value=PV, seat=0.22, face=1):
    x, y = at
    fr.line([(x - 0.30, seat), (x + 0.30, seat)], 0.008, D.SOFTWHITE, value)
    for s in (-0.24, 0.24):
        fr.line([(x + s, seat), (x + s, y)], 0.006, D.SOFTWHITE, value)
    bx = x - face * 0.30
    fr.line([(bx, seat), (bx - face * 0.04, seat + 0.32)], 0.006, D.SOFTWHITE, value)
    fr.line([(x - 0.30, seat + 0.24), (x + 0.30, seat + 0.24)], 0.006, D.SOFTWHITE, value * 0.8)


def tree(fr, at, value=PV * 0.8, seed=3, size=1.0):
    x, y = at
    rng = np.random.default_rng(seed)

    def branch(p, a, L, w, depth):
        q = (p[0] + L * math.sin(a), p[1] + L * math.cos(a))
        fr.line([p, q], w, D.SOFTWHITE, value)
        if depth > 0:
            for s in (-1, 1):
                branch(q, a + s * rng.uniform(0.3, 0.6), L * rng.uniform(0.6, 0.75), w * 0.7, depth - 1)
    branch((x, y), 0.03, 0.75 * size, 0.012 * size, 4)


def lamppost(fr, at, value=PV, on=1.0, h=1.75):
    x, y = at
    fr.line([(x, y), (x, y + h)], 0.008, D.SOFTWHITE, value)
    fr.line([(x, y + h), (x - 0.16, y + h + 0.03)], 0.007, D.SOFTWHITE, value)
    head = (x - 0.20, y + h - 0.01)
    outline(fr, [(head[0] - 0.07, head[1]), (head[0] + 0.07, head[1]), (head[0] + 0.04, head[1] + 0.05),
                 (head[0] - 0.04, head[1] + 0.05)], value)
    if on > 0:
        D.cone(fr, (head[0], head[1] - 0.01), (head[0] - 0.75, y), (head[0] + 0.75, y), (0.95, 0.86, 0.66), 0.34 * on,
               soft=0.06)
        fr.soft((head[0], y + 0.01), 0.65, 0.05, (0.95, 0.86, 0.66), 0.25 * on)
        fr.disc((head[0], head[1] - 0.008), 0.02, D.WARM, on)


def skyline(fr, at, t=0.0, value=0.45, seed=21, width=7.0, base=-0.7, tall=1.6):
    x, y = at
    rng = np.random.default_rng(seed)
    bx = x - width / 2
    while bx < x + width / 2:
        w = rng.uniform(0.25, 0.6)
        h = rng.uniform(0.4, tall)
        pts = _box(bx, base, bx + w, base + h)
        outline(fr, pts, value)
        for i in range(int(w / 0.08)):
            for j in range(int(h / 0.11)):
                if rng.random() < 0.22:
                    wx, wy = bx + 0.04 + i * 0.08, base + 0.06 + j * 0.11
                    blink = 1.0 if rng.random() > 0.05 else 0.5 + 0.5 * math.sin(t * 2 + i)
                    fr.fill(_box(wx, wy, wx + 0.03, wy + 0.045), D.WARM, 0.55 * blink)
        bx += w + rng.uniform(0.0, 0.08)


def moon(fr, at, r=0.12):
    fr.soft(at, r * 3.2, r * 3.2, (0.6, 0.72, 1.0), 0.12)
    fr.fill(_circle(at, r, 40), D.WHITE, 0.9)
    fr.hide(_circle((at[0] + r * 0.45, at[1] + r * 0.25), r * 0.88, 40))


def rack(fr, at, value=PV):
    x, y = at
    for s in (-0.25, 0.25):
        fr.line([(x + s, y), (x + s, y + 1.05)], 0.007, D.SOFTWHITE, value)
    for k in (0.35, 0.75):
        fr.line([(x - 0.25, y + k), (x + 0.25, y + k)], 0.005, D.SOFTWHITE, value * 0.8)
        for j in range(3):
            c = (x - 0.15 + j * 0.15, y + k + 0.07)
            outline(fr, _circle(c, 0.06 - j * 0.008, 24), value)


def barbell(fr, at, value=PV, lift=0.0):
    x, y = at
    yy = y + 0.10 + lift
    fr.line([(x - 0.45, yy), (x + 0.45, yy)], 0.008, D.SOFTWHITE, value)
    for s in (-1, 1):
        for k, r in enumerate((0.10, 0.085)):
            outline(fr, [(x + s * (0.30 + k * 0.035), yy - r), (x + s * (0.33 + k * 0.035), yy - r),
                         (x + s * (0.33 + k * 0.035), yy + r), (x + s * (0.30 + k * 0.035), yy + r)], value)


def dumbbell(fr, at, value=0.9, angle=0.0):
    x, y = at
    r = math.radians(angle)
    d = np.array([math.cos(r), math.sin(r)])
    n = np.array([-d[1], d[0]])
    c = np.array([x, y])
    fr.line([c - d * 0.07, c + d * 0.07], 0.008, D.WHITE, value)
    for s in (-1, 1):
        p = c + d * s * 0.08
        outline(fr, [p - n * 0.04 - d * 0.015, p - n * 0.04 + d * 0.015, p + n * 0.04 + d * 0.015,
                     p + n * 0.04 - d * 0.015], value, color=D.WHITE)


def chain(fr, a, b, t=0.0, value=0.95, sag=0.05, links=9):
    """A chain between two points (his hands), hanging a little."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    for i in range(links):
        u0, u1 = i / links, (i + 1) / links
        p0 = a + (b - a) * u0 + np.array([0, -sag * 4 * u0 * (1 - u0)])
        p1 = a + (b - a) * u1 + np.array([0, -sag * 4 * u1 * (1 - u1)])
        c = (p0 + p1) / 2
        d = p1 - p0
        L = float(np.hypot(*d))
        ang = math.atan2(d[1], d[0])
        th = np.linspace(0, 2 * math.pi, 18)
        ry = 0.016 if i % 2 == 0 else 0.006
        pts = np.stack([L * 0.62 * np.cos(th), ry * np.sin(th)], 1)
        rot = np.array([[math.cos(ang), -math.sin(ang)], [math.sin(ang), math.cos(ang)]])
        fr.line(c + pts @ rot.T, 0.0042, D.WHITE, value, closed=True)


def book(fr, a, b, value=0.95, open_=1.0):
    """An open book held between his two hands."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    c = (a + b) / 2 + np.array([0.0, 0.03])
    w = 0.09
    pts = [c + (-w, -0.02), c + (0, -0.035), c + (w, -0.02), c + (w, 0.07), c + (0, 0.055), c + (-w, 0.07)]
    outline(fr, pts, value, color=D.WHITE)
    fr.line([c + (0, -0.035), c + (0, 0.055)], 0.003, D.WHITE, value * 0.7)


def bag(fr, at, value=PV):
    """A backpack: rounded body, a flap, a pocket and the strap up to his shoulder (at: the strap's top)."""
    x, y = at
    th = np.linspace(0, math.pi, 10)
    top = np.stack([x + 0.08 * np.cos(th), y - 0.03 + 0.05 * np.sin(th)], 1)
    body = np.concatenate([[(x + 0.08, y - 0.17)], top, [(x - 0.08, y - 0.17)]])
    fr.hide(body)
    outline(fr, body, value)
    fr.line([(x - 0.08, y - 0.05), (x - 0.02, y - 0.09), (x + 0.04, y - 0.09), (x + 0.08, y - 0.05)], LW * 0.8,
            D.SOFTWHITE, value * 0.8)
    outline(fr, _box(x - 0.04, y - 0.155, x + 0.04, y - 0.11), value * 0.7)
    fr.line([(x, y + 0.02), (x + 0.02, y + 0.09)], LW, D.SOFTWHITE, value)


def trophy(fr, at, value=0.9, shine=1.0):
    x, y = at
    cupp = [(x - 0.09, y + 0.30), (x + 0.09, y + 0.30), (x + 0.06, y + 0.17), (x + 0.015, y + 0.14),
            (x - 0.015, y + 0.14), (x - 0.06, y + 0.17)]
    fr.soft((x, y + 0.22), 0.22, 0.22, D.GOLD, 0.35 * shine)
    outline(fr, cupp, value, color=D.GOLD)
    fr.line([(x, y + 0.14), (x, y + 0.05)], 0.006, D.GOLD, value)
    outline(fr, _box(x - 0.07, y, x + 0.07, y + 0.05), value, color=D.GOLD)
    for s in (-1, 1):
        fr.line(_circle((x + s * 0.09, y + 0.25), 0.035, 12, math.pi / 2 - s * math.pi / 2,
                        math.pi / 2 + s * math.pi / 2 * 0.2), 0.005, D.GOLD, value)


def flag(fr, at, t=0.0, value=0.9):
    x, y = at
    fr.line([(x, y), (x, y + 0.9)], 0.006, D.SOFTWHITE, value)
    s = np.linspace(0, 1, 20)
    wave = 0.025 * np.sin(s * 7 - t * 5) * s
    top = np.stack([x + s * 0.32, y + 0.9 + wave], 1)
    bot = np.stack([x + s * 0.32, y + 0.68 + wave * 1.2], 1)[::-1]
    pts = np.concatenate([top, bot])
    fr.fill(pts, D.GOLD, 0.55)
    fr.line(pts, 0.004, D.GOLD, value, closed=True)


def finish_tape(fr, at, t=0.0, value=0.9, broken=0.0):
    x, y = at
    for s in (-1, 1):
        fr.line([(x + s * 0.0, y), (x + s * 0.0, y)], 0.006, D.SOFTWHITE, value)
    fr.line([(x, y), (x, y + 0.6)], 0.006, D.SOFTWHITE, value * 0.6)
    if broken <= 0:
        fr.line([(x - 0.6, y + 0.45), (x + 0.6, y + 0.45)], 0.006, D.GOLD, value)
    else:
        for s in (-1, 1):
            e = (x + s * (0.15 + 0.4 * broken), y + 0.45 - 0.25 * broken)
            fr.line([(x + s * 0.6, y + 0.45), e], 0.006, D.GOLD, value)


def wall(fr, at, value=PV, h=1.2, w=0.30):
    x, y = at
    outline(fr, _box(x - w / 2, y, x + w / 2, y + h), value)
    for j in range(int(h / 0.1)):
        yy = y + 0.1 * (j + 1)
        fr.line([(x - w / 2, yy), (x + w / 2, yy)], 0.003, D.SOFTWHITE, value * 0.45)
        off = 0.0 if j % 2 else 0.075
        for xx in np.arange(x - w / 2 + 0.075 + off, x + w / 2, 0.15):
            fr.line([(xx, yy - 0.1), (xx, yy)], 0.003, D.SOFTWHITE, value * 0.45)


def spotlight(fr, at, on=1.0, spread=0.55, top=3.2):
    x, y = at
    D.cone(fr, (x, y + top), (x - spread, y), (x + spread, y), (0.95, 0.92, 0.85), 0.30 * on, soft=0.06)
    fr.soft((x, y + 0.01), spread * 1.1, 0.06, (0.95, 0.92, 0.85), 0.35 * on)


def crowd(fr, at, t=0.0, value=0.42, n=14, width=4.0, seed=5):
    x, y = at
    rng = np.random.default_rng(seed)
    for row in range(2):
        for i in range(n):
            cx = x - width / 2 + (i + 0.5 * row) * width / n + rng.uniform(-0.04, 0.04)
            cy = y - row * 0.16 + 0.01 * math.sin(t * 1.3 + i)
            head = _circle((cx, cy + 0.12), 0.075, 24)
            shoulders = _circle((cx, cy - 0.06), 0.15, 24, 0, math.pi)
            fr.hide(np.concatenate([shoulders, [(cx - 0.15, cy - 0.3), (cx + 0.15, cy - 0.3)]]))
            fr.hide(head)
            fr.line(head, 0.004, D.SOFTWHITE, value * (1 - 0.3 * row), closed=True)
            fr.line(shoulders, 0.004, D.SOFTWHITE, value * (1 - 0.3 * row))


PROPS = {"phone": phone, "laptop": laptop, "books": books, "notebook": notebook, "lamp": lamp, "cup": cup,
         "candle": candle, "alarm_clock": alarm_clock, "wall_clock": wall_clock, "calendar": calendar, "window": window,
         "door": door, "big_mirror": big_mirror, "bed": bed, "chair": chair, "desk": desk, "bench": bench, "tree": tree,
         "lamppost": lamppost, "skyline": skyline, "rack": rack, "barbell": barbell, "dumbbell": dumbbell,
         "trophy": trophy, "flag": flag, "finish_tape": finish_tape, "wall": wall, "spotlight": spotlight,
         "crowd": crowd, "bag": bag}
TIMED = {"phone", "cup", "candle", "alarm_clock", "wall_clock", "skyline", "flag", "finish_tape", "crowd"}


def draw_prop(fr: D.Frame, name: str, at, t: float = 0.0, **kw):
    fn = PROPS.get(name)
    if fn is None:
        return
    if name in TIMED:
        kw.setdefault("t", t)
    fn(fr, at, **kw)


def held(fr: D.Frame, prop: str, hand: str, pose: dict, t: float, face: int = 1, value: float = 1.0):
    """A prop in his hands: hand "arm1"/"arm2" (one hand) or "both" (between them)."""
    j = R.body(pose)
    h1, h2 = j["arm1"][2], j["arm2"][2]
    if prop == "phone":
        at = (h1 + h2) / 2 + np.array([0.0, 0.03]) if hand == "both" else j[hand][2] + np.array([0.0, 0.03])
        phone(fr, tuple(at), t, value, angle=-face * 18)
    elif prop == "book":
        book(fr, h1, h2, value)
    elif prop == "chain":
        chain(fr, h1, h2, t, value, sag=max(0.0, 0.08 - 0.15 * abs(float(h2[0] - h1[0])) + 0.04))
    elif prop == "dumbbell":
        hand_p = j[hand if hand != "both" else "arm2"]
        fa = hand_p[2] - hand_p[1]
        ang = math.degrees(math.atan2(fa[1], fa[0])) + 90
        dumbbell(fr, tuple(hand_p[2]), value, ang)
    elif prop == "bag":
        bag(fr, tuple(j["shoulder"] + np.array([-face * 0.07, -0.12])), value)


# --- places ----------------------------------------------------------------------------------------------------------
class Place:
    """A place: its floor, where people can be, what it draws. spot: where he stands by default; spots: other places
    to put people (x); seat (x, height, face); bed (x0, x1, top, pillow side); desk (stick_moves.DESK's anchors);
    target: a door's or mirror's x (what push or mirror_look go to); area: the stage box worth showing (x0, y0, x1, y1);
    split: something is drawn over his body but under his arms (the desk)."""
    name = "void"
    spot = 0.0
    seat = None
    bed = None
    desk = None
    target = None
    area = (-1.6, -0.15, 1.6, 1.45)
    split = False
    outdoor = False
    floor_glow = True          # (the void-like glowing floor line under whoever stands there)
    sky = None                 # (a faint wash colour: night sky so black shapes stand out)
    props = ()                 # (prop, (x, y), kw) drawn behind him

    def ground(self, x: float) -> float:
        return 0.0

    def back(self, fr: D.Frame, t: float, st: dict):
        if self.sky is not None:
            fr.wash(self.sky, 0.06, top=1.0, bottom=0.2)
        for name, at, kw in self.props:
            draw_prop(fr, name, at, t, **kw)

    def front(self, fr: D.Frame, t: float, st: dict):
        pass

    def over(self, fr: D.Frame, t: float, st: dict):
        """After everyone is drawn (lamp heads, the blanket)."""


class Void(Place):
    name = "void"


class Bedroom(Place):
    name = "bedroom"
    spot = -0.75
    BED = (-0.05, 1.05, 0.22, 1)     # (x0, length, top, pillow side +1: the pillow at the right end)
    bed = (-0.05, 1.0, 0.22, 1)
    seat = (0.02, 0.22, -1)
    area = (-1.55, -0.15, 1.45, 1.45)
    floor_glow = False

    def back(self, fr, t, st):
        fr.wash((0.35, 0.42, 0.65), 0.035, top=1.0, bottom=0.3)
        fr.line([(-3, 0.0), (3, 0.0)], 0.004, D.SOFTWHITE, 0.35)
        window(fr, (-0.85, 0.98))
        fr.soft((-0.85, 0.3), 0.5, 0.5, (0.55, 0.68, 1.0), 0.05)
        x0, ln, top, pil = self.BED
        bed(fr, (x0, 0.0), length=ln, top=top, pillow=pil)
        fr.line(_box(1.15, 0.0, 1.45, 0.34), LW, D.SOFTWHITE, PV, closed=True)
        alarm_clock(fr, (1.30, 0.34), t, ringing=st.get("ringing", 0.0))

    def over(self, fr, t, st):
        if st.get("in_bed"):
            x0, ln, top, pil = self.BED
            blanket(fr, (x0, 0.0), length=ln, top=top, pillow=pil)


class Desk(Place):
    name = "desk"
    spot = 0.17
    desk = dict(seat=(0.17, 0.30), face=-1, paper=(-0.235, 0.0, 0.296), keys=(-0.12, 0.30), top=0.28)
    area = (-1.10, -0.10, 1.00, 1.20)
    split = True
    floor_glow = False

    def back(self, fr, t, st):
        on = st.get("lamp", 1.0)
        fr.wash(D.WARM, 0.025 * on, top=0.4, bottom=1.0)
        lamp(fr, (-0.80, 0.28), on=0.0)   # (its light only: the lamp itself is drawn over everything)
        D.cone(fr, (-0.66, 0.69), (-0.72, 0.30), (0.18, 0.30), D.WARM, 0.42 * on, soft=0.05)
        fr.soft((-0.28, 0.33), 0.5, 0.06, D.WARM, 0.32 * on)
        fr.soft((-0.66, 0.69), 0.16, 0.16, D.WARM, 0.45 * on)

    def front(self, fr, t, st):
        desk(fr, (0.0, 0.0), value=0.75 * (0.55 + 0.45 * st.get("lamp", 1.0)))

    def over(self, fr, t, st):
        on = st.get("lamp", 1.0)
        v = 0.55 + 0.45 * on
        notebook(fr, (-0.11, 0.28), 0.85 * v, lines=st.get("lines", 0.0))
        books(fr, (0.56, 0.288), n=st.get("books", 3), value=0.8 * v)
        if st.get("laptop"):
            laptop(fr, (-0.15, 0.285), 0.85 * v)
        lamp(fr, (-0.80, 0.28), on=on, value=0.85 * v)


class Street(Place):
    name = "street"
    spot = -0.2
    area = (-1.7, -0.2, 1.7, 1.9)
    outdoor = True
    floor_glow = False
    sky = (0.45, 0.52, 0.72)

    def back(self, fr, t, st):
        super().back(fr, t, st)
        skyline(fr, (0.0, 0.0), t, value=0.22, seed=4, base=0.05, tall=1.3, width=8.0)
        fr.hide(_box(-4, -2, 4, 0.04))
        fr.line([(-4, 0.04), (4, 0.04)], 0.004, D.SOFTWHITE, 0.45)
        fr.line([(-4, 0.0), (4, 0.0)], 0.005, D.SOFTWHITE, 0.6)
        lamppost(fr, (0.95, 0.0), on=st.get("light", 1.0))


class City(Place):
    name = "city"
    spot = -0.3
    area = (-1.7, -0.6, 1.7, 1.75)
    outdoor = True
    floor_glow = False
    sky = (0.4, 0.48, 0.75)

    def ground(self, x):
        return 0.0

    def back(self, fr, t, st):
        super().back(fr, t, st)
        moon(fr, (1.15, 1.45), 0.10)
        skyline(fr, (0.0, 0.0), t, value=0.4, seed=21, base=-1.6, tall=2.2, width=9.0)
        fr.cover(_box(-4, -2, 1.25, 0.0))   # (the roof he stands on: the city behind it is hidden)
        fr.line([(-4, 0.0), (1.25, 0.0), (1.25, -2.0)], 0.006, D.SOFTWHITE, 0.75)
        fr.line([(-4, -0.06), (1.19, -0.06)], 0.003, D.SOFTWHITE, 0.35)


class Park(Place):
    name = "park"
    spot = -0.3
    seat = (0.60, 0.22, 1)
    area = (-1.7, -0.15, 1.7, 1.9)
    outdoor = True
    floor_glow = False
    sky = (0.42, 0.5, 0.72)

    def back(self, fr, t, st):
        super().back(fr, t, st)
        moon(fr, (-0.9, 1.6), 0.08)
        fr.line([(-4, 0.0), (4, 0.0)], 0.005, D.SOFTWHITE, 0.55)
        tree(fr, (-1.25, 0.0), seed=3)
        lamppost(fr, (1.55, 0.0), on=st.get("light", 1.0))
        bench(fr, (0.62, 0.0), face=1)


class Slope(Place):
    name = "slope"
    spot = -1.7
    area = (-2.2, -0.2, 2.2, 2.0)
    outdoor = True
    floor_glow = False
    sky = (0.55, 0.60, 0.72)
    FROM, RISE = -1.1, 0.52

    def __init__(self):
        rng = np.random.default_rng(31)
        xs = np.arange(-4.0, 6.0001, 0.045)
        y = np.where(xs < self.FROM, 0.0, self.RISE * (xs - self.FROM))
        y += np.where(xs < self.FROM, 0.0, rng.uniform(-0.010, 0.010, len(xs)))
        steps = np.cumsum(np.where((xs > self.FROM) & (rng.random(len(xs)) < 0.18), rng.uniform(-0.03, 0.03, len(xs)),
                                   0))
        y += np.clip(steps - np.convolve(steps, np.ones(9) / 9, mode="same"), -0.03, 0.03)
        self.rock = np.stack([xs, y], 1)

    def ground(self, x):
        return float(np.interp(x, self.rock[:, 0], self.rock[:, 1]))

    def back(self, fr, t, st):
        fr.wash(self.sky, 0.075, top=1.0, bottom=0.25)
        fr.hide(np.concatenate([self.rock, [(6.0, -3.0), (-4.0, -3.0)]]))

    def over(self, fr, t, st):
        fr.line(self.rock, LW, D.SOFTWHITE, 0.8)
        rng = np.random.default_rng(5)
        for x in np.arange(-0.9, 5.0, 0.33):
            top = self.ground(x)
            a = np.array([x, top - 0.03])
            fr.line([a, a + (-0.04, -0.08), a + (0.01, -0.16), a + (-0.06, -0.24 - rng.uniform(0, 0.12))], 0.004,
                    D.SOFTWHITE, 0.26)
            if rng.random() < 0.5:
                b = a + (rng.uniform(0.05, 0.12), -rng.uniform(0.1, 0.25))
                fr.line([b, b + (0.07, -0.03), b + (0.12, 0.01)], 0.0035, D.SOFTWHITE, 0.2)


class Summit(Place):
    name = "summit"
    spot = 0.0
    area = (-1.6, -0.7, 1.6, 1.4)
    outdoor = True
    floor_glow = False
    PEAK = np.array([(-4.0, -3.0), (-2.3, -1.5), (-1.6, -1.02), (-1.32, -0.92), (-1.0, -0.66), (-0.76, -0.55),
                     (-0.5, -0.33), (-0.33, -0.15), (-0.2, -0.05), (-0.13, 0.0), (0.13, 0.0), (0.21, -0.05),
                     (0.37, -0.21), (0.6, -0.37), (0.82, -0.45), (1.08, -0.68), (1.5, -0.93), (2.35, -1.5), (4.0, -3.0)])

    def ground(self, x):
        return float(np.interp(x, self.PEAK[:, 0], self.PEAK[:, 1]))

    def back(self, fr, t, st):
        glow = st.get("glow", 1.0)
        D.rays(fr, (0.0, 0.12), t, value=glow, reach=5.0, spin=2.5, core=0.55)
        fr.soft((0.0, 0.1), 0.5, 0.35, D.GOLD, 0.30 * glow)
        fr.hide(self.PEAK)
        xs = self.PEAK[1:-1]
        for a, b in zip(xs, xs[1:]):
            fr.line([a, b], 0.006, D.GOLD, 0.95 * math.exp(-abs((a[0] + b[0]) / 2) / 1.3))


class Hill(Place):
    name = "hill"
    spot = 0.0
    area = (-1.7, -0.6, 1.7, 1.45)
    outdoor = True
    floor_glow = False

    def ground(self, x):
        return -0.55 * (x / 1.9) ** 2

    def back(self, fr, t, st):
        fr.wash((0.30, 0.38, 0.62), 0.05, top=1.0, bottom=0.15)
        rng = np.random.default_rng(17)
        for i in range(40):
            x, y = rng.uniform(-2.2, 2.2), rng.uniform(0.6, 2.2)
            fr.disc((x, y), 0.004 * rng.uniform(0.6, 1.3), D.WHITE,
                    rng.uniform(0.15, 0.5) * (0.6 + 0.4 * math.sin(t * rng.uniform(1, 3) + i)))
        drift = 0.02 * t
        for x, y, w, v in ((-1.45, 0.16, 0.95, 0.36), (1.5, 0.02, 0.8, 0.32), (-0.55, 0.52, 0.5, 0.16)):
            cloud(fr, x + drift * (1 if x < 0 else -0.7), y, w, v)
        xs = np.linspace(-4.0, 4.0, 120)
        hill = np.stack([xs, [self.ground(x) for x in xs]], 1)
        fr.hide(np.concatenate([hill, [(4.0, -3.0), (-4.0, -3.0)]]))
        for a, b in zip(hill, hill[1:]):
            fr.line([a, b], 0.005, D.SOFTWHITE, 0.7 * math.exp(-abs(a[0]) / 1.4))


def cloud(fr, x, y, w, value):
    bumps = [(0.16, 0.10), (0.36, 0.15), (0.6, 0.12), (0.82, 0.08)]
    pts = []
    for (u, r) in bumps:
        cx = x - w / 2 + w * u
        th = np.linspace(math.pi, 0, 14)
        pts += list(zip(cx + r * w * 0.9 * np.cos(th), y + r * w * 0.75 * np.sin(th)))
    fr.line(pts, 0.004, D.SOFTWHITE, value)
    fr.line([(x - w / 2 + 0.03, y), (x + w / 2 - 0.02, y)], 0.004, D.SOFTWHITE, value * 0.8)


class Gym(Place):
    name = "gym"
    spot = 0.0
    seat = (0.95, 0.20, -1)
    area = (-1.6, -0.15, 1.6, 1.45)
    floor_glow = False

    def back(self, fr, t, st):
        fr.line([(-4, 0.0), (4, 0.0)], 0.005, D.SOFTWHITE, 0.5)
        rack(fr, (-1.15, 0.0))
        fr.line([(0.70, 0.20), (1.25, 0.20)], 0.009, D.SOFTWHITE, PV)
        for s in (0.78, 1.17):
            fr.line([(s, 0.20), (s, 0.0)], 0.006, D.SOFTWHITE, PV)
        fr.soft((0.0, 1.6), 1.2, 0.4, (0.8, 0.85, 1.0), 0.06)


class Stairs(Place):
    name = "stairs"
    spot = -1.0
    area = (-1.5, -0.2, 2.2, 2.2)
    floor_glow = False
    sky = (0.4, 0.45, 0.65)
    START, STEP_W, STEP_H = -0.7, 0.26, 0.13

    def ground(self, x):
        if x < self.START:
            return 0.0
        return (int((x - self.START) / self.STEP_W) + 1) * self.STEP_H

    def back(self, fr, t, st):
        fr.wash(self.sky, 0.05, top=1.0, bottom=0.2)
        pts = [(-4.0, 0.0), (self.START, 0.0)]
        x, y = self.START, 0.0
        for _ in range(26):
            y += self.STEP_H
            pts += [(x, y), (x + self.STEP_W, y)]
            x += self.STEP_W
        self.edge = np.array(pts)
        fr.hide(np.concatenate([self.edge, [(x, -3.0), (-4.0, -3.0)]]))

    def over(self, fr, t, st):
        e = getattr(self, "edge", None)
        if e is not None:
            for a, b in zip(e, e[1:]):
                v = 0.8 * math.exp(-max(0.0, a[0] - 1.5) / 1.2)
                fr.line([a, b], LW, D.SOFTWHITE, v)


class Corridor(Place):
    name = "corridor"
    spot = -0.6
    target = 0.95
    area = (-1.6, -0.15, 1.7, 1.45)
    floor_glow = False

    def back(self, fr, t, st):
        vp = (0.0, 0.62)
        for (x, y) in ((-3.0, -0.6), (3.0, -0.6), (-3.0, 2.2), (3.0, 2.2)):
            fr.line([(x, y), (vp[0] + (x - vp[0]) * 0.18, vp[1] + (y - vp[1]) * 0.18)], 0.004, D.SOFTWHITE, 0.3)
        far = [(vp[0] + (x - vp[0]) * 0.18, vp[1] + (y - vp[1]) * 0.18) for x, y in
               ((-3.0, -0.6), (3.0, -0.6), (3.0, 2.2), (-3.0, 2.2))]
        fr.line(far, 0.004, D.SOFTWHITE, 0.35, closed=True)
        fr.line([(-4, 0.0), (4, 0.0)], 0.005, D.SOFTWHITE, 0.55)
        door(fr, (1.2, 0.0), light=st.get("light", 1.0), open_=st.get("open", 0.0))


class Mirror(Place):
    name = "mirror"
    spot = 0.25
    target = 0.85
    area = (-1.3, -0.15, 1.5, 1.5)
    floor_glow = False
    GLASS = (0.85, 0.05, 0.52, 1.32)   # (x middle, bottom, width, height)

    def back(self, fr, t, st):
        fr.line([(-4, 0.0), (4, 0.0)], 0.005, D.SOFTWHITE, 0.5)
        x, y, w, h = self.GLASS
        fr.soft((x, y + h / 2), w, h * 0.7, (0.6, 0.7, 0.9), 0.06)
        big_mirror(fr, (x, y), w=w, h=h)


class Path(Place):
    name = "path"
    spot = -0.6
    area = (-1.7, -0.25, 1.7, 1.55)
    outdoor = True
    floor_glow = False
    sky = (0.55, 0.5, 0.55)

    def back(self, fr, t, st):
        fr.wash(self.sky, 0.05, top=1.0, bottom=0.2)
        sun = (0.9, 0.42)
        fr.soft(sun, 0.7, 0.35, D.WARM, 0.25 * st.get("sun", 1.0))
        fr.fill(_circle(sun, 0.13, 40), D.WARM, 0.75 * st.get("sun", 1.0))
        hills = np.array([(-4, 0.42), (-2.4, 0.55), (-1.5, 0.44), (-0.4, 0.6), (0.6, 0.46), (1.8, 0.58), (4, 0.42)])
        xs = np.linspace(-4, 4, 80)
        ys = np.interp(xs, hills[:, 0], hills[:, 1])
        ridge = np.stack([xs, ys], 1)
        fr.cover(np.concatenate([ridge, [(4, -3), (-4, -3)]]))   # (the sun sets behind the hills)
        fr.line(ridge, 0.004, D.SOFTWHITE, 0.35)
        fr.line([(-4, 0.0), (4, 0.0)], 0.006, D.SOFTWHITE, 0.7)
        for x in np.arange(-4, 4, 0.5):   # (the road's dashes going by)
            off = (-t * 0.0) % 0.5
            fr.line([(x + off, -0.08), (x + off + 0.22, -0.08)], 0.005, D.SOFTWHITE, 0.4)


class Stage(Place):
    name = "stage"
    spot = 0.0
    area = (-1.5, -0.75, 1.5, 1.45)
    floor_glow = False

    def back(self, fr, t, st):
        spotlight(fr, (self.spot_x(st), 0.0), on=st.get("light", 1.0))
        fr.line([(-4, 0.0), (4, 0.0)], 0.006, D.SOFTWHITE, 0.6)
        fr.line([(-4, -0.08), (4, -0.08)], 0.003, D.SOFTWHITE, 0.3)

    def spot_x(self, st):
        return st.get("him_x", 0.0)

    def over(self, fr, t, st):
        crowd(fr, (0.0, -0.42), t)


PLACES = {c.name: c for c in (Void, Bedroom, Desk, Street, City, Park, Slope, Summit, Hill, Gym, Stairs, Corridor,
                              Mirror, Path, Stage)}


def place(name: str) -> Place:
    return PLACES.get(name, Void)()
