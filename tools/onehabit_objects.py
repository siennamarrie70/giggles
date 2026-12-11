"""
Things in people's hands, and close-ups of objects with the script's own words and numbers on them (your script writer's
prompt, 2026-12-02), drawn as everything in the clips is: ink lines of wandering width, flat dark colours, one light doing
the mood.

    hold(cv, name, c, S, ang)     a thing (onehabit_words.THINGS) held at c, S the people's size, turned by ang
"""

import math

import numpy as np

import onehabit_fx as F
import onehabit_rig as R
from onehabit_rig import INK, V, catmull, ell, hexc, rot, tube

W, H, SS = F.W, F.H, F.SS
RED, CREAM = hexc("#B8452E"), hexc("#EDE6D3")


def _q(c, ang):
    """Points of a thing given in its own place (px), turned by ang and put at c."""
    def q(x, y):
        return np.asarray(c, float) + rot(V(x, y), ang)
    return q


def _poly(q, pts):
    return [q(x, y) for x, y in pts]


# --- in people's hands -----------------------------------------------------------------------------------------------------------
def can(cv, c, S, ang=0.0, col="#3F6E8F"):
    q, w, h = _q(c, ang), 0.15 * S, 0.40 * S
    cv.part(_poly(q, [(-w, -h * 0.6), (w, -h * 0.6), (w, h * 0.6), (-w, h * 0.6)]), hexc(col), 4)
    cv.fill(_poly(q, [(-w, -h * 0.18), (w, -h * 0.30), (w, h * 0.10), (-w, h * 0.22)]), hexc("#D9DCE3"), 0.85)
    m = q(0, -h * 0.6)
    cv.part(ell(m[0], m[1], w, 0.05 * S, 24, ang), hexc("#A9B1BD"), 3)


def energy(cv, c, S, ang=0.0):
    can(cv, c, S, ang, "#15171C")
    q, h = _q(c, ang), 0.40 * S
    cv.fill(_poly(q, [(0.02 * S, -h * 0.40), (-0.08 * S, 0.02 * S), (0.0, 0.02 * S), (-0.03 * S, h * 0.42), (0.09 * S, -0.04 * S),
                      (0.01 * S, -0.04 * S)]), hexc("#C9F03A"))


def bottle(cv, c, S, ang=0.0, col="#3E5A34", label="#D8CDB8"):
    q = _q(c, ang)
    body = catmull(_poly(q, [(-0.15 * S, 0.34 * S), (-0.15 * S, -0.10 * S), (-0.06 * S, -0.28 * S), (-0.055 * S, -0.48 * S),
                             (0.055 * S, -0.48 * S), (0.06 * S, -0.28 * S), (0.15 * S, -0.10 * S), (0.15 * S, 0.34 * S)]),
                   closed=True, n=6)
    cv.part(body, hexc(col), 4)
    cv.part(_poly(q, [(-0.145 * S, 0.0), (0.145 * S, 0.0), (0.145 * S, 0.20 * S), (-0.145 * S, 0.20 * S)]), hexc(label), 2.5)
    cv.part(_poly(q, [(-0.06 * S, -0.52 * S), (0.06 * S, -0.52 * S), (0.06 * S, -0.44 * S), (-0.06 * S, -0.44 * S)]),
            hexc("#C9B27A"), 2.5)


def champagne(cv, c, S, ang=0.0):
    bottle(cv, c, 1.25 * S, ang, "#1F2E22", "#E3C46A")
    q = _q(c, ang)
    cv.part(_poly(q, [(-0.075 * S, -0.66 * S), (0.075 * S, -0.66 * S), (0.09 * S, -0.34 * S), (-0.09 * S, -0.34 * S)]),
            hexc("#E3C46A"), 3)


def glass(cv, c, S, ang=0.0, col="#B9772C"):
    q = _q(c, ang)
    cv.fill(_poly(q, [(-0.16 * S, -0.20 * S), (0.16 * S, -0.20 * S), (0.12 * S, 0.20 * S), (-0.12 * S, 0.20 * S)]),
            hexc("#9FB4C4"), 0.45)
    cv.fill(_poly(q, [(-0.145 * S, -0.04 * S), (0.145 * S, -0.04 * S), (0.12 * S, 0.19 * S), (-0.12 * S, 0.19 * S)]), hexc(col))
    cv.stroke(_poly(q, [(-0.16 * S, -0.20 * S), (-0.12 * S, 0.20 * S), (0.12 * S, 0.20 * S), (0.16 * S, -0.20 * S)]), INK, 4)


def coffee(cv, c, S, ang=0.0):
    q = _q(c, ang)
    cv.part(_poly(q, [(-0.15 * S, -0.22 * S), (0.15 * S, -0.22 * S), (0.11 * S, 0.24 * S), (-0.11 * S, 0.24 * S)]),
            hexc("#E6E1D6"), 4)
    cv.part(_poly(q, [(-0.14 * S, -0.06 * S), (0.14 * S, -0.06 * S), (0.125 * S, 0.12 * S), (-0.125 * S, 0.12 * S)]),
            hexc("#7A5A40"), 2.5)
    cv.part(_poly(q, [(-0.17 * S, -0.29 * S), (0.17 * S, -0.29 * S), (0.17 * S, -0.21 * S), (-0.17 * S, -0.21 * S)]),
            hexc("#2A2E35"), 3)


def cigarette(cv, c, S, ang=0.0, t=0.0, col="#EDEAE2", tip=True, size=1.0):
    q = _q(c, ang)
    a, b = q(-0.02 * S, 0.0), q(0.34 * S * size, 0.0)
    cv.stroke([a, b], INK, 0.10 * S * size + 5, wobble=0.0)
    cv.stroke([a, b], hexc(col), 0.10 * S * size, wobble=0.0)
    cv.stroke([a, q(0.09 * S, 0.0)], hexc("#B9772C"), 0.10 * S * size, wobble=0.0)
    if tip:
        cv.glow(b[0], b[1], 0.22 * S, hexc("#FF6A2A"), 0.55 + 0.25 * math.sin(t * 9))
        cv.fill(ell(b[0], b[1], 0.045 * S * size, 0.05 * S * size, 12), hexc("#FF7A3D"))


def cigar(cv, c, S, ang=0.0, t=0.0):
    cigarette(cv, c, S, ang, t, "#6B4327", True, 1.7)


def vape(cv, c, S, ang=0.0, t=0.0):
    q = _q(c, ang)
    cv.part(_poly(q, [(-0.08 * S, -0.26 * S), (0.08 * S, -0.26 * S), (0.08 * S, 0.28 * S), (-0.08 * S, 0.28 * S)]), hexc("#5F4C89"), 4)
    cv.part(_poly(q, [(-0.035 * S, -0.40 * S), (0.035 * S, -0.40 * S), (0.05 * S, -0.26 * S), (-0.05 * S, -0.26 * S)]),
            hexc("#15171C"), 3)
    p = q(0, 0.05 * S)
    cv.fill(ell(p[0], p[1], 0.03 * S, 0.03 * S, 10), hexc("#62B6D8"))


def burger(cv, c, S, ang=0.0):
    q = _q(c, ang)
    cv.part(catmull(_poly(q, [(-0.27 * S, 0.02 * S), (-0.24 * S, -0.18 * S), (0.0, -0.27 * S), (0.24 * S, -0.18 * S),
                              (0.27 * S, 0.02 * S)]), closed=True, n=6), hexc("#C58A3E"), 4)
    cv.part(_poly(q, [(-0.29 * S, 0.0), (0.29 * S, 0.0), (0.29 * S, 0.07 * S), (-0.29 * S, 0.07 * S)]), hexc("#7E9A3A"), 2.5)
    cv.part(_poly(q, [(-0.27 * S, 0.06 * S), (0.27 * S, 0.06 * S), (0.27 * S, 0.15 * S), (-0.27 * S, 0.15 * S)]), hexc("#4A2E22"), 2.5)
    cv.part(catmull(_poly(q, [(-0.26 * S, 0.14 * S), (0.26 * S, 0.14 * S), (0.22 * S, 0.26 * S), (-0.22 * S, 0.26 * S)]),
                    closed=True, n=5), hexc("#B87C34"), 4)


def pizza(cv, c, S, ang=0.0):
    q = _q(c, ang)
    cv.part(_poly(q, [(-0.28 * S, -0.16 * S), (0.28 * S, -0.16 * S), (0.0, 0.42 * S)]), hexc("#E3B45A"), 4)
    cv.part(tube(_poly(q, [(-0.28 * S, -0.16 * S), (0.28 * S, -0.16 * S)]), [0.06 * S, 0.06 * S]), hexc("#B87C34"), 3.5)
    for x, y in ((-0.10, -0.02), (0.09, 0.0), (0.0, 0.17)):
        p = q(x * S, y * S)
        cv.part(ell(p[0], p[1], 0.06 * S, 0.055 * S, 14), RED, 2)


def crisps(cv, c, S, ang=0.0):
    q = _q(c, ang)
    cv.part(catmull(_poly(q, [(-0.24 * S, -0.34 * S), (0.24 * S, -0.34 * S), (0.21 * S, 0.0), (0.25 * S, 0.36 * S),
                              (-0.25 * S, 0.36 * S), (-0.21 * S, 0.0)]), closed=True, n=5), hexc("#C2412F"), 4)
    p = q(0, 0.02 * S)
    cv.part(ell(p[0], p[1], 0.13 * S, 0.13 * S, 24), hexc("#E3A52E"), 3)
    cv.stroke(_poly(q, [(-0.22 * S, -0.28 * S), (0.22 * S, -0.28 * S)]), hexc("#8A2B1E"), 3)


def apple(cv, c, S, ang=0.0):
    q = _q(c, ang)
    cv.part(catmull(_poly(q, [(0.0, -0.14 * S), (0.14 * S, -0.18 * S), (0.21 * S, -0.02 * S), (0.12 * S, 0.18 * S), (0.0, 0.15 * S),
                              (-0.12 * S, 0.18 * S), (-0.21 * S, -0.02 * S), (-0.14 * S, -0.18 * S)]), closed=True, n=6),
            hexc("#6FA83A"), 4)
    cv.stroke(_poly(q, [(0.0, -0.14 * S), (0.03 * S, -0.25 * S)]), hexc("#5A3B2A"), 5)


def meal(cv, c, S, ang=0.0):
    q = _q(c, ang)
    cv.part(_poly(q, [(-0.36 * S, -0.14 * S), (0.36 * S, -0.14 * S), (0.31 * S, 0.17 * S), (-0.31 * S, 0.17 * S)]), hexc("#2F3540"), 4)
    for x, col in ((-0.20, "#C89A5A"), (0.0, "#E9E4D6"), (0.20, "#5E9440")):
        p = q(x * S, -0.14 * S)
        cv.part(ell(p[0], p[1], 0.12 * S, 0.09 * S, 18), hexc(col), 2.5)


def phone(cv, c, S, ang=0.0, lit=1.0, red=0.0):
    q = _q(c, ang)
    cv.part(_poly(q, [(-0.15 * S, -0.27 * S), (0.15 * S, -0.27 * S), (0.15 * S, 0.27 * S), (-0.15 * S, 0.27 * S)]), hexc("#14171C"), 4)
    if lit > 0.01:
        scr = R.mixed(hexc("#9FD4EE"), hexc("#FF6A88"), red)
        cv.fill(_poly(q, [(-0.12 * S, -0.23 * S), (0.12 * S, -0.23 * S), (0.12 * S, 0.22 * S), (-0.12 * S, 0.22 * S)]), scr, lit)
        cv.glow(c[0], c[1], 0.8 * S, R.mixed(hexc("#2C6E92"), hexc("#C01828"), red), 0.35 * lit)


def book(cv, c, S, ang=0.0):
    F.book_cover(cv, np.asarray(c, float), 0.62 * S, 0.80 * S, ang, F.BOOK_COLS[1])


def notebook(cv, c, S, ang=0.0):
    q = _q(c, ang)
    cv.part(_poly(q, [(-0.30 * S, -0.36 * S), (0.30 * S, -0.36 * S), (0.30 * S, 0.36 * S), (-0.30 * S, 0.36 * S)]), hexc("#E6E1D4"), 4)
    for k in range(6):
        cv.stroke(_poly(q, [(-0.23 * S, (-0.25 + 0.10 * k) * S), ((0.22 - 0.06 * (k % 3)) * S, (-0.25 + 0.10 * k) * S)]),
                  hexc("#6A665E"), 2.2, wobble=0.0)


def keys(cv, c, S, ang=0.0):
    q = _q(c, ang)
    p = q(0, -0.02 * S)
    cv.stroke(ell(p[0], p[1], 0.11 * S, 0.11 * S, 24), hexc("#C9B27A"), max(5, 0.055 * S), closed=True, wobble=0.0)
    k = max(1.0, S / 110.0)   # (as thick as it is big)
    for a in (-0.35, 0.10):
        b, e = p + rot(V(0, 0.11 * S), a + ang), p + rot(V(0, 0.42 * S), a + ang)
        cv.stroke([b, e], INK, 11 * k, wobble=0.0)
        cv.stroke([b, e], hexc("#D8C27A"), 6.5 * k, wobble=0.0)
        for u in (0.72, 0.90):
            m = b + (e - b) * u
            cv.stroke([m, m + rot(V(0.09 * S, 0), a + ang)], hexc("#D8C27A"), 5 * k, wobble=0.0)


def box(cv, c, S, ang=0.0, w=1.15, h=0.85):
    q = _q(c, ang)
    cv.part(_poly(q, [(-w / 2 * S, -h / 2 * S), (w / 2 * S, -h / 2 * S), (w / 2 * S, h / 2 * S), (-w / 2 * S, h / 2 * S)]),
            hexc("#A87C4C"), 5)
    cv.fill(_poly(q, [(-0.09 * S, -h / 2 * S), (0.09 * S, -h / 2 * S), (0.09 * S, h / 2 * S), (-0.09 * S, h / 2 * S)]),
            hexc("#C9A36E"), 0.9)
    cv.stroke(_poly(q, [(w * 0.16 * S, h * 0.26 * S), (w * 0.38 * S, h * 0.26 * S)]), hexc("#6E4E2C"), 4)


def bag(cv, c, S, ang=0.0):
    q = _q(c, ang)
    cv.part(catmull(_poly(q, [(-0.10 * S, -0.42 * S), (0.10 * S, -0.42 * S), (0.16 * S, -0.22 * S), (0.42 * S, 0.10 * S),
                              (0.36 * S, 0.48 * S), (-0.36 * S, 0.48 * S), (-0.42 * S, 0.10 * S), (-0.16 * S, -0.22 * S)]),
                    closed=True, n=6), hexc("#14161B"), 5)
    cv.stroke(catmull(_poly(q, [(-0.16 * S, -0.20 * S), (0.0, -0.14 * S), (0.16 * S, -0.20 * S)]), n=6), hexc("#3A3F48"), 4)


def money(cv, c, S, ang=0.0):
    for k in (-0.10, 0.0, 0.09):
        q = _q(c, ang + k)
        cv.part(_poly(q, [(-0.30 * S, -0.15 * S), (0.30 * S, -0.15 * S), (0.30 * S, 0.15 * S), (-0.30 * S, 0.15 * S)]),
                hexc("#7FA37A"), 3)
    p = _q(c, ang + 0.09)(0, 0)
    cv.stroke(ell(p[0], p[1], 0.08 * S, 0.08 * S, 18), hexc("#3F6048"), 3, closed=True, wobble=0.0)


def envelope(cv, c, S, ang=0.0):
    q = _q(c, ang)
    cv.part(_poly(q, [(-0.34 * S, -0.22 * S), (0.34 * S, -0.22 * S), (0.34 * S, 0.22 * S), (-0.34 * S, 0.22 * S)]), CREAM, 4)
    cv.stroke(_poly(q, [(-0.34 * S, -0.22 * S), (0.0, 0.05 * S), (0.34 * S, -0.22 * S)]), INK, 3)


def trophy(cv, c, S, ang=0.0):
    q = _q(c, ang)
    gold = hexc("#E3B23A")
    for sd in (-1, 1):
        cv.stroke(catmull(_poly(q, [(sd * 0.22 * S, -0.30 * S), (sd * 0.40 * S, -0.22 * S), (sd * 0.20 * S, -0.02 * S)]), n=6), gold, max(7, 0.075 * S))
    cv.part(catmull(_poly(q, [(-0.26 * S, -0.40 * S), (0.26 * S, -0.40 * S), (0.18 * S, 0.02 * S), (0.05 * S, 0.12 * S),
                              (-0.05 * S, 0.12 * S), (-0.18 * S, 0.02 * S)]), closed=True, n=5), gold, 4)
    cv.part(_poly(q, [(-0.05 * S, 0.10 * S), (0.05 * S, 0.10 * S), (0.05 * S, 0.26 * S), (-0.05 * S, 0.26 * S)]), gold, 3)
    cv.part(_poly(q, [(-0.20 * S, 0.26 * S), (0.20 * S, 0.26 * S), (0.24 * S, 0.42 * S), (-0.24 * S, 0.42 * S)]), hexc("#2A221C"), 4)


def badge(cv, c, S, ang=0.0):
    q = _q(c, ang)
    cv.part(_poly(q, [(-0.24 * S, -0.14 * S), (0.24 * S, -0.14 * S), (0.24 * S, 0.16 * S), (-0.24 * S, 0.16 * S)]), CREAM, 4)
    cv.fill(_poly(q, [(-0.24 * S, -0.14 * S), (0.24 * S, -0.14 * S), (0.24 * S, -0.05 * S), (-0.24 * S, -0.05 * S)]), hexc("#A33A2B"))
    cv.stroke(_poly(q, [(-0.16 * S, 0.05 * S), (0.14 * S, 0.05 * S)]), hexc("#6A665E"), 4)


def tray(cv, c, S, ang=0.0):
    q = _q(c, ang)
    cv.part(_poly(q, [(-0.62 * S, -0.05 * S), (0.62 * S, -0.05 * S), (0.56 * S, 0.10 * S), (-0.56 * S, 0.10 * S)]), hexc("#7A2E2E"), 4)
    burger(cv, q(-0.22 * S, -0.22 * S), 0.8 * S, ang)
    coffee(cv, q(0.28 * S, -0.24 * S), 0.9 * S, ang)


def controller(cv, c, S, ang=0.0):
    q = _q(c, ang)
    cv.part(catmull(_poly(q, [(-0.34 * S, -0.14 * S), (0.34 * S, -0.14 * S), (0.44 * S, 0.20 * S), (0.28 * S, 0.24 * S),
                              (0.14 * S, 0.06 * S), (-0.14 * S, 0.06 * S), (-0.28 * S, 0.24 * S), (-0.44 * S, 0.20 * S)]),
                    closed=True, n=6), hexc("#22262E"), 4)
    for x, col in ((-0.22, "#62B6D8"), (0.22, "#F01F27")):
        p = q(x * S, -0.02 * S)
        cv.fill(ell(p[0], p[1], 0.05 * S, 0.05 * S, 12), hexc(col))


def lighter(cv, c, S, ang=0.0, lit=0.0, t=0.0):
    q = _q(c, ang)
    cv.part(_poly(q, [(-0.07 * S, -0.12 * S), (0.07 * S, -0.12 * S), (0.07 * S, 0.18 * S), (-0.07 * S, 0.18 * S)]), hexc("#C2412F"), 3)
    if lit > 0.05:
        p = q(0, -0.14 * S)
        cv.glow(p[0], p[1] - 0.1 * S, 0.5 * S, hexc("#F5A623"), 0.55 * lit)
        f = catmull([p + V(x * S, y * S * lit) for x, y in ((-0.05, 0.0), (0.0, -0.26 + 0.03 * math.sin(t * 40)), (0.05, 0.0))],
                    closed=True, n=6)
        cv.fill(f, hexc("#FFC25A"))


HOLD = {"can": can, "bottle": bottle, "glass": glass, "champagne": champagne, "energy": energy, "coffee": coffee,
        "cigarette": cigarette, "cigar": cigar, "vape": vape, "burger": burger, "pizza": pizza, "crisps": crisps, "apple": apple,
        "meal": meal, "phone": phone, "book": book, "notebook": notebook, "keys": keys, "box": box, "bag": bag, "money": money,
        "envelope": envelope, "trophy": trophy, "badge": badge, "tray": tray, "controller": controller}


def hold(cv, name, c, S, ang=0.0):
    """A thing (onehabit_words.THINGS) held at c."""
    draw = HOLD.get(name)
    if draw:
        draw(cv, c, S, ang)
