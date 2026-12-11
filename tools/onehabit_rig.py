"""
The One Habit Away character (your design, 2026-11-25: prompts/look_onehabit.txt.enc), drawn in code exactly as in the
test clips (2026-11-26 to 12-01, .tmp/character_test; your decision of 2026-12-01: the films are made the same way,
nothing less, nothing more). Him: the circular black head, two white half-lidded eyes, the teal hoodie with white
drawstrings, black trousers, off-white sneakers; thick ink lines of wandering width, flat colours, one cel shade. The
people round him: the same build in other colours (hoodies or other tops, hair, a cap, glasses, a suit's shirt and tie).

Canvas draws at twice the size, then shrinks (smooth edges). draw_character(cv, P) draws a person from a pose (POSE):
the arms reach by two-bone IK, the legs stand, sit or reach for given ankles, the body turns up to 3/4 and leans; the
eyes take an expression (EXPR), and the marks show (tears, a stress spiral, a vein, sweat, surprise lines). The places'
small pieces (a desk, a lamp, a clock, a mug, a phone, books, a window) are drawn the same way.
"""
import math
import sys
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]   # (the project, wherever it is: the laptop or the cloud)
FONT = ROOT / "assets" / "fonts" / "Rubik[wght].ttf"


def hexc(h):
    h = h.lstrip("#")
    return (int(h[4:6], 16), int(h[2:4], 16), int(h[0:2], 16))   # (BGR, for OpenCV)


INK, HEAD, EYE = hexc("#08090C"), hexc("#07080B"), hexc("#F7F5EF")
TEAL, TEAL_D, TEAL_L, TEAL_P = hexc("#08778B"), hexc("#075568"), hexc("#1594A5"), hexc("#076E80")
PANTS, PANTS_L = hexc("#111315"), hexc("#2A2F36")
SHOE, SHOE_D, SOLE = hexc("#F3F0E7"), hexc("#C9C3B6"), hexc("#25272B")
STRING, TIP = hexc("#F5F1E7"), hexc("#8E8A82")
COOL, WARM, MARK, WHITE = hexc("#62B6D8"), hexc("#F0874A"), hexc("#C8CDD5"), hexc("#F7F5EF")
CREAM = hexc("#F5F0E6")
HAND_EDGE = hexc("#2E333B")   # (a hand's outline: it must show over his black head)




# --- drawing -------------------------------------------------------------------------------------------------------------
def V(*a):
    return np.array(a, float)


def rot(v, a):
    c, s = math.cos(a), math.sin(a)
    return np.array([v[0] * c - v[1] * s, v[0] * s + v[1] * c])


def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def ell(cx, cy, rx, ry, n=72, rotation=0.0, a0=0.0, a1=2 * math.pi):
    full = abs(a1 - a0 - 2 * math.pi) < 1e-6
    t = np.linspace(a0, a1, n, endpoint=not full)
    x, y = rx * np.cos(t), ry * np.sin(t)
    c, s = math.cos(rotation), math.sin(rotation)
    return np.stack([cx + x * c - y * s, cy + x * s + y * c], 1)


def catmull(pts, closed=False, n=10):
    P = np.asarray(pts, float)
    P = np.vstack([P[-1:], P, P[:2]]) if closed else np.vstack([P[:1], P, P[-1:]])
    out = []
    for i in range(1, len(P) - 2):
        p0, p1, p2, p3 = P[i - 1], P[i], P[i + 1], P[i + 2]
        for t in np.linspace(0, 1, n, endpoint=False):
            out.append(0.5 * (2 * p1 + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t
                              + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
    if not closed:
        out.append(P[-2])
    return np.array(out)


def tube(path, widths, n=12):
    """A polygon round a path (half widths along it), with round ends."""
    path = np.asarray(path, float)
    path = catmull(path, n=n) if len(path) > 2 else np.linspace(path[0], path[1], n)
    w = np.interp(np.linspace(0, 1, len(path)), np.linspace(0, 1, len(widths)), widths)
    d = np.gradient(path, axis=0)
    d /= np.linalg.norm(d, axis=1, keepdims=True) + 1e-9
    nrm = np.stack([-d[:, 1], d[:, 0]], 1)
    left, right = path + nrm * w[:, None], path - nrm * w[:, None]
    ae, a0 = math.atan2(d[-1, 1], d[-1, 0]), math.atan2(d[0, 1], d[0, 0])
    cap_e = [path[-1] + w[-1] * V(math.cos(a), math.sin(a)) for a in np.linspace(ae + math.pi / 2, ae - math.pi / 2, 11)]
    cap_s = [path[0] + w[0] * V(math.cos(a), math.sin(a)) for a in np.linspace(a0 - math.pi / 2, a0 - 3 * math.pi / 2, 11)]
    return np.vstack([left, cap_e, right[::-1], cap_s])


class Canvas:
    """Drawn at ss times the size, then shrunk: smooth edges. Coordinates are output pixels."""

    def __init__(self, w, h, ss=2, base=None, k=1.0):
        self.w, self.h, self.ss, self.k = w, h, ss, k     # k: line widths' scale (output height / 1080)
        self.img = base.copy() if base is not None else np.zeros((h * ss, w * ss, 3), np.uint8)

    def _p(self, pts):
        return (np.asarray(pts, float) * self.ss * 16).round().astype(np.int32).reshape(-1, 1, 2)

    def _box(self, pts, pad):
        a = np.asarray(pts, float) * self.ss
        x0, y0 = max(0, int(a[:, 0].min() - pad)), max(0, int(a[:, 1].min() - pad))
        x1 = min(self.img.shape[1], int(a[:, 0].max() + pad + 1))
        y1 = min(self.img.shape[0], int(a[:, 1].max() + pad + 1))
        return x0, y0, x1, y1

    def fill(self, pts, col, alpha=1.0):
        if len(pts) < 3:
            return
        if alpha >= 0.999:
            cv2.fillPoly(self.img, [self._p(pts)], col, cv2.LINE_AA, shift=4)
            return
        x0, y0, x1, y1 = self._box(pts, 3)
        if x1 <= x0 or y1 <= y0:
            return
        sub = self.img[y0:y1, x0:x1]
        ov = sub.copy()
        cv2.fillPoly(ov, [self._p(pts) - np.array([[[x0 * 16, y0 * 16]]], np.int32)], col, cv2.LINE_AA, shift=4)
        cv2.addWeighted(ov, alpha, sub, 1 - alpha, 0, dst=sub)

    def stroke(self, pts, col, width, closed=False, wobble=0.10, seed=0, taper=0.0, alpha=1.0):
        """An inked line: drawn piece by piece, its width wandering a little (a hand-drawn edge); round ends."""
        pts = np.asarray(pts, float)
        if closed:
            pts = np.vstack([pts, pts[:1]])
        if len(pts) < 2:
            return
        seg = np.linalg.norm(np.diff(pts, axis=0), axis=1)
        s = np.concatenate([[0], np.cumsum(seg)])
        u = s / max(s[-1], 1e-6)
        ph = np.random.default_rng(seed).uniform(0, 6.283, 2)
        wid = width * self.k * (1 + wobble * (0.6 * np.sin(s / 37.0 + ph[0]) + 0.4 * np.sin(s / 13.0 + ph[1])))
        if taper:
            wid *= np.clip(np.minimum(u, 1 - u) / taper, 0.30, 1.0)
        target, off = self.img, np.array([0, 0])
        if alpha < 0.999:
            x0, y0, x1, y1 = self._box(pts, width * self.k * self.ss * 2 + 4)
            if x1 <= x0 or y1 <= y0:
                return
            target, off = self.img[y0:y1, x0:x1].copy(), np.array([x0, y0])
        P = self._p(pts).reshape(-1, 2) - off * 16
        for i in range(len(P) - 1):
            t = max(1, int(round(wid[i] * self.ss)))
            cv2.line(target, tuple(int(v) for v in P[i]), tuple(int(v) for v in P[i + 1]), col, t, cv2.LINE_AA, shift=4)
        if alpha < 0.999:
            sub = self.img[off[1]:off[1] + target.shape[0], off[0]:off[0] + target.shape[1]]
            cv2.addWeighted(target, alpha, sub, 1 - alpha, 0, dst=sub)

    def part(self, pts, col, lw, seed=0, alpha=1.0):
        """A filled shape with its ink outline."""
        self.fill(pts, col, alpha)
        self.stroke(pts, INK, lw, closed=True, seed=seed)

    def clipped(self, clip, pts, col):
        """pts filled only inside clip."""
        x0, y0, x1, y1 = self._box(clip, 2)
        if x1 <= x0 or y1 <= y0:
            return
        o = np.array([[[x0 * 16, y0 * 16]]], np.int32)
        m = np.zeros((y1 - y0, x1 - x0), np.uint8)
        cv2.fillPoly(m, [self._p(clip) - o], 255, cv2.LINE_AA, shift=4)
        sub = self.img[y0:y1, x0:x1]
        ov = sub.copy()
        cv2.fillPoly(ov, [self._p(pts) - o], col, cv2.LINE_AA, shift=4)
        a = m[..., None].astype(np.float32) / 255.0
        sub[:] = (ov * a + sub * (1 - a)).astype(np.uint8)

    def glow(self, cx, cy, rx, col, strength=0.5, ry=None, power=2.0):
        """Soft light added: an elliptical falloff."""
        ry = ry or rx
        ss = self.ss
        x0, y0 = max(0, int((cx - rx) * ss)), max(0, int((cy - ry) * ss))
        x1, y1 = min(self.img.shape[1], int((cx + rx) * ss)), min(self.img.shape[0], int((cy + ry) * ss))
        if x1 <= x0 or y1 <= y0:
            return
        yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
        d = ((xx / ss - cx) / rx) ** 2 + ((yy / ss - cy) / ry) ** 2
        f = np.clip(1 - d, 0, 1) ** power * strength
        sub = self.img[y0:y1, x0:x1].astype(np.float32)
        sub += f[..., None] * np.array(col, np.float32)
        self.img[y0:y1, x0:x1] = np.clip(sub, 0, 255).astype(np.uint8)

    def light(self, poly, col, strength=0.35, blur=40.0):
        """Light shaped like poly (a lamp's cone, a window's spill), soft-edged, added (only where it reaches: the blur's
        whole kernel round the shape)."""
        sm = 4
        a = np.asarray(poly, float)
        pad = 4 * blur + 2 * sm
        x0 = max(0, int((a[:, 0].min() - pad) // sm)) * sm
        y0 = max(0, int((a[:, 1].min() - pad) // sm)) * sm
        x1 = min(self.w // sm, int((a[:, 0].max() + pad) // sm) + 1) * sm
        y1 = min(self.h // sm, int((a[:, 1].max() + pad) // sm) + 1) * sm
        if x1 <= x0 or y1 <= y0:
            return
        m = np.zeros(((y1 - y0) // sm, (x1 - x0) // sm), np.float32)
        cv2.fillPoly(m, [((a - (x0, y0)) / sm * 16).round().astype(np.int32).reshape(-1, 1, 2)], 1.0, cv2.LINE_AA, 4)
        m = cv2.GaussianBlur(m, (0, 0), blur / sm)
        ss = self.ss
        m = cv2.resize(m, ((x1 - x0) * ss, (y1 - y0) * ss), interpolation=cv2.INTER_LINEAR)
        sub = self.img[y0 * ss:y1 * ss, x0 * ss:x1 * ss]
        f = sub.astype(np.float32) + m[..., None] * strength * np.array(col, np.float32)
        sub[:] = np.clip(f, 0, 255).astype(np.uint8)

    def result(self):
        return cv2.resize(self.img, (self.w, self.h), interpolation=cv2.INTER_AREA)



# --- the character -------------------------------------------------------------------------------------------------------
TEAR, TEAR_HI, VEIN = hexc("#86CDF2"), hexc("#EAF7FF"), hexc("#F01F27")
METAL, PLATE, PLATE_L = hexc("#9AA1AB"), hexc("#2A2E35"), hexc("#4B5360")
SKIN_EDGE, SKIN_LINE, SKIN_SHINE = hexc("#333B47"), hexc("#3C4552"), hexc("#5C6C7E")   # (bare arms: black like his head)
PAL = dict(hood=TEAL, hood_d=TEAL_D, hood_l=TEAL_L, hood_p=TEAL_P, head=HEAD, eye=EYE, pants=PANTS, pants_l=PANTS_L,
           shoe=SHOE, shoe_d=SHOE_D, sole=SOLE, string=STRING, tip=TIP, edge=HAND_EDGE)
DEPTH = 0.62   # (his body's depth over its width: how much a turned body narrows)

EXPR = {   # eyes: openness 0-1, slant (+ inner corners lower: angry; - outer lower: sad), look (x, y), pupils, round,
           # smile (the lower edge pushed up into an arch: happy), wet (tears pooling in them)
    "normal": dict(open=0.56, slant=0.0),
    "thinking": dict(open=0.62, open_l=0.36, slant=0.06, look=(0.55, -0.7), pupils=True),
    "sad": dict(open=0.42, slant=-0.45, look=(0.0, 0.55), y=0.06),
    "surprised": dict(open=1.0, round=True, pupils=True),
    "angry": dict(open=0.50, slant=0.62),
    "tired": dict(open=0.20, slant=-0.12, look=(0.0, 0.35)),
    "confused": dict(open=0.58, open_l=0.36, slant=0.10, y_l=-0.06),
    "stressed": dict(open=0.46, slant=0.40, look=(0.0, 0.25)),
    "determined": dict(open=0.46, slant=0.32),
    "effort": dict(open=0.22, slant=0.55),
    "happy": dict(open=1.0, smile=1.0, y=-0.02),
    "crying": dict(open=0.46, slant=-0.50, y=0.05, wet=1.0),
    "sob": dict(open=0.14, slant=-0.60, y=0.05, wet=1.0),
    "furious": dict(open=0.62, slant=0.85),
    "annoyed": dict(open=0.34, slant=0.22),
    "hurt": dict(open=0.12, slant=0.60),
    "hmph": dict(open=0.07, slant=0.50),
}

POSE = dict(x=0.0, y=0.0, S=100.0, ground=True, lean=0.0, slump=0.0, breathe=0.0, raise_=0.0, head=(0.0, 0.0),
            tilt=0.0, look=(0.0, 0.0), expr="normal", eyes=None, blink=0.0, arms=None, hands=("mitten", "mitten"),
            legs=((0.05, 0.0), (0.05, 0.0)), strings=(0.0, 0.0), head_last=False, spiral=0.0, spiral_t=0.0,
            surprise=0.0, rim=None, lw=7.0, seed=1, question=0.0, mark_col=None,
            # (added for the second set of clips)
            turn=0.0, head_turn=None, build="normal", sleeves="down", legs_mode="stand", knees=0.0, pal=None,
            tears=0.0, tear_t=0.0, vein=0.0, vein_side=1, sweat=0.0, sweat_side=1, arm_front=None, elbows=None,
            reach=(0.0, 0.0), pump=0.0, rim_arm=None, eye_glow=None, feet=None, foot_rot=None,
            # (added for the bullying clip: the way his knees bend, and knees drawn up in front of him on the floor)
            knee_pref=None, legs_front=False,
            # (the films' cast, 2026-12-01: a hoodie's hood and strings, or another top; hair; a cap; glasses;
            # a habit's eyes; the hood up)
            hooded=True, drawstrings=True, hair=None, hair_col=None, cap=None, glasses=False,
            apron=None, dress=False, tie=None, shirt=None, shaped=None, hood_up=False,
            # (your script writer's world, 2026-12-02: a work vest, a backpack, a headscarf, a headset, a moustache)
            vest=None, backpack=None, headscarf=None, headset=False, moustache=None)


def ik(a, target, l1, l2, prefer):
    """Two-bone reach: the elbow on the side `prefer` points to."""
    d = np.asarray(target, float) - a
    L = float(np.linalg.norm(d))
    dirv = d / (L + 1e-9)
    L = clamp(L, abs(l1 - l2) + 1e-3, l1 + l2 - 1e-3)
    ang = math.acos(clamp((l1 * l1 + L * L - l2 * l2) / (2 * l1 * L), -1, 1))
    base = math.atan2(dirv[1], dirv[0])
    cands = [a + l1 * V(math.cos(base + s * ang), math.sin(base + s * ang)) for s in (1, -1)]
    elbow = max(cands, key=lambda e: float(np.dot(e - a, prefer)))
    return elbow, a + dirv * L


def eye_shape(cx, cy, rx, ry, openness, slant, inner, smile=0.0):
    """An eye: an oval whose top is cut by the lid (openness: how much of it shows; slant tilts the lid); smile pushes
    its lower edge up into an arch (a happy eye)."""
    pts = ell(0, 0, rx, ry, 56)
    lid = -ry + (1 - openness) * 2 * ry + slant * ry * (pts[:, 0] / rx) * inner
    pts[:, 1] = np.maximum(pts[:, 1], lid)
    if smile > 0.01:
        half = ry * np.sqrt(np.clip(1 - (pts[:, 0] / rx) ** 2, 0, 1))
        bottom = (1 - smile) * half + smile * (-0.80 * half + 0.52 * ry)
        pts[:, 1] = np.minimum(pts[:, 1], np.maximum(bottom, lid + 0.10 * ry))
    return pts + V(cx, cy)


def skeleton(P):
    """Where his joints are for the pose P: shared by the drawing and by scenes that aim at him (a punch, a pointing
    finger, a tear falling from his chin)."""
    P = {**POSE, **P}
    S, fit = P["S"], P["build"] == "fit"
    sy = 1 - 0.20 * P["slump"]
    if not P["ground"] or P["legs_mode"] == "feet":
        pelvis = V(P["x"], P["y"])                            # (given: his feet are placed separately)
    elif P["legs_mode"] == "sit":
        pelvis = V(P["x"], P["y"]) - V(0, 1.78 * S)          # (y: the floor his feet are on)
    else:
        drop = max(1.0 * math.cos(a) + 0.95 * math.cos(b) for a, b in P["legs"])
        pelvis = V(P["x"], P["y"]) - V(0, (0.35 + drop) * S)  # (bent knees lower him; his feet stay on the floor)
    lean = P["lean"]
    collar = pelvis + rot(V(0, -1.95 * sy * S), lean)
    head = collar + rot(V(0, -1.0 * S), lean) + V(*P["head"]) * S + V(0, -0.02 * P["breathe"] * S)
    th = P["turn"] * 0.62
    sw = (1.10 if fit else 0.86) * math.cos(th) * (1 + 0.012 * P["breathe"])
    v = 0.34 - 0.10 * P["raise_"] * (1 - 0.34 / 0.45)
    sh = [collar + rot(V(side * sw * S, v * sy * S), lean) for side in (-1, 1)]
    return dict(P=P, S=S, fit=fit, sy=sy, pelvis=pelvis, collar=collar, head=head, sh=sh, th=th)


def draw_character(cv, P, between=None):
    """The character, in front view or turned up to about 40 degrees (P["turn"], + to screen right), from the pose P
    (see POSE). Returns where his head, eyes, hands and tears ended up."""
    sk = skeleton(P)
    P, S, fit, sy = sk["P"], sk["S"], sk["fit"], sk["sy"]
    C = {**PAL, **(P["pal"] or {})}
    lw = P["lw"]
    lw_in = lw * 0.52
    pelvis, collar, head_c, sh = sk["pelvis"], sk["collar"], sk["head"], [s.copy() for s in sk["sh"]]
    lean, br, rz, seed = P["lean"], P["breathe"], P["raise_"], P["seed"]
    th = sk["th"]
    cb, sb = math.cos(th), math.sin(th)
    kw = math.sqrt(cb * cb + (DEPTH * sb) ** 2)

    def fitw(v):
        return float(np.interp(v, [0.0, 0.6, 1.7, 2.3], [1.10, 1.13, 0.88, 0.88])) if fit else 1.0

    def W(u, v, mode="outline"):
        """A point on the hoodie: u across (-1..1 its width), v down from the collar. "front" points (the pocket, the
        strings) slide round as he turns; the outline only narrows."""
        if v < 0.45:
            v -= 0.10 * rz * (1 - v / 0.45)
        fw = fitw(v)
        u = u * fw * (1 + 0.012 * br)
        if mode == "front":
            a = 1.07 * fw
            ph = math.asin(clamp(u / a, -1.0, 1.0))
            u = a * (math.sin(ph) * cb + DEPTH * math.cos(ph) * sb)
        else:
            u *= kw
        return collar + rot(V(u * S, v * sy * S), lean)

    far = (1 if th > 0 else 0) if abs(P["turn"]) > 0.12 else None
    af = P["arm_front"] or (None, None)
    behind = [i for i in (0, 1) if af[i] is False or (af[i] is None and i == far)]
    infront = [i for i in (0, 1) if i not in behind]
    order = (1, -1) if th > 0 else (-1, 1)   # (the far leg first)
    hands_at = [None, None]
    dflt = [sh[i] + V((-1, 1)[i] * (0.34 if fit else 0.22) * S, (1.74 if fit else 1.80) * S) for i in (0, 1)]
    targets = [dflt[i] if t is None else np.asarray(t, float) for i, t in enumerate(P["arms"] or [None, None])]
    prefs = P["elbows"] or (None, None)
    for i in (0, 1):   # a punch or a point drives the shoulder after the hand
        if P["reach"][i]:
            dv = targets[i] - sh[i]
            sh[i] = sh[i] + dv / (np.linalg.norm(dv) + 1e-9) * P["reach"][i] * S

    def arm(i):
        side = (-1, 1)[i]
        pref = V(side * 0.8, 1.0) if prefs[i] is None else V(*prefs[i])
        elbow, wrist = ik(sh[i], targets[i], 1.0 * S, 0.92 * S, pref)
        d = (wrist - elbow) / (np.linalg.norm(wrist - elbow) + 1e-9)
        up = (elbow - sh[i]) / (np.linalg.norm(elbow - sh[i]) + 1e-9)
        hands_at[i] = wrist + d * 0.27 * S
        hand(cv, hands_at[i], d, S, side, P["hands"][i], lw, seed + 30 + i, C)
        bare = P["sleeves"] == "up"
        wu = [0.31 * S, 0.27 * S] if fit else [0.27 * S, 0.235 * S]
        wf = [0.28 * S, 0.19 * S] if fit else [0.235 * S, 0.205 * S]
        shapes = [tube([sh[i], elbow], wu), tube([elbow, wrist], wf)]
        flex = clamp((math.acos(clamp(float(np.dot(up, d)), -1.0, 1.0)) - 0.35) / 1.9)
        nu = V(-up[1], up[0])
        if np.dot(nu, d) < 0:
            nu = -nu                           # (the side the forearm folds toward: where the biceps bunches)
        nd = V(-d[1], d[0])
        if np.dot(nd, V(side, 0.0)) < 0:
            nd = -nd                           # (the forearm's outer side)
        L1 = elbow - sh[i]
        ang_u, ang_f = math.atan2(up[1], up[0]), math.atan2(d[1], d[0])
        if fit:   # muscle: the biceps (bigger as the arm bends), the triceps behind it, the forearm's thick top
            g = 1 + 0.20 * P["pump"]
            bc = sh[i] + L1 * 0.60 + nu * (0.08 + 0.12 * flex) * S
            bra, brb = (0.30 + 0.04 * flex) * S * g, (0.21 + 0.16 * flex) * S * g
            tc = sh[i] + L1 * 0.48 - nu * 0.07 * S
            fc = elbow + d * 0.24 * S + nd * 0.02 * S
            shapes += [ell(bc[0], bc[1], bra, brb, 40, ang_u), ell(tc[0], tc[1], 0.30 * S, 0.17 * S, 36, ang_u),
                       ell(fc[0], fc[1], 0.28 * S, 0.20 * S, 36, ang_f)]
        for shp in shapes:   # (outlined together: only their joint outer edge shows)
            cv.stroke(shp, INK, lw * 2, closed=True, seed=seed + 40 + i)
        if bare:
            for shp in shapes:
                cv.stroke(shp, SKIN_EDGE, lw * 0.9, closed=True, wobble=0.04, seed=seed + 42 + i)
        for shp in shapes:
            cv.fill(shp, C["head"] if bare else C["hood"])
        if bare:
            if fit:   # the muscles' lines: the biceps' lower edge, the biceps/triceps split, the forearm's ridge
                p0, p1 = elbow - up * 0.14 * S + nu * 0.08 * S, bc + nu * brb * 0.15 - up * bra * 0.55
                cv.stroke(catmull([p0, (p0 + p1) / 2 + nu * 0.05 * S, p1], n=6), SKIN_LINE, lw_in * 0.8,
                          seed=seed + 46 + i)
                m0, m1 = sh[i] + L1 * 0.30, sh[i] + L1 * 0.62
                cv.stroke(catmull([m0 - nu * 0.02 * S, (m0 + m1) / 2, m1 + nu * 0.01 * S], n=6), SKIN_LINE, lw_in * 0.55,
                          taper=0.4, seed=seed + 47 + i)
                perp = V(-up[1], up[0])
                cen = (1 if np.dot(perp, nu) > 0 else -1) * math.pi / 2
                cv.stroke(ell(bc[0], bc[1], bra * 0.80, brb * 0.80, 18, ang_u, a0=cen - 0.85, a1=cen + 0.85), SKIN_SHINE,
                          lw * 0.40, taper=0.45, wobble=0.04)
            q0, q1 = elbow + d * 0.06 * S + nd * 0.16 * S, elbow + d * 0.62 * S + nd * 0.01 * S
            cv.stroke(catmull([q0, (q0 + q1) / 2 + nd * 0.06 * S, q1], n=6), SKIN_LINE, lw_in * 0.7, seed=seed + 48 + i)
            rim = (P["rim_arm"] or (None, None))[i]
            if rim is not None:   # a lit edge along the arm's outer side
                for a_, b_, w_ in ((sh[i] + L1 * 0.35, elbow, wu[1]), (elbow, wrist, wf[0])):
                    L = float(np.linalg.norm(b_ - a_))
                    dv = (b_ - a_) / (L + 1e-9)
                    no = V(-dv[1], dv[0])
                    if np.dot(no, V(side, -0.3)) < 0:
                        no = -no
                    cv.stroke([a_ + dv * 0.10 * L + no * w_ * 0.82, a_ + dv * 0.90 * L + no * w_ * 0.82], rim, lw * 0.5,
                              taper=0.4, wobble=0.05)
            top, cuff = sh[i] - up * 0.12 * S, sh[i] + L1 * 0.24   # the sleeve, pushed up: a tight roll
            cv.part(tube([top, cuff], [wu[0] * 1.03, wu[0] * 1.06]), C["hood"], lw, seed + 44 + i)
            nn = V(-up[1], up[0])
            for kk in (0.45, 0.80):
                q = top + (cuff - top) * kk
                cv.stroke(catmull([q + nn * wu[0] * 0.85, q + up * 0.04 * S, q - nn * wu[0] * 0.85], n=6), C["hood_d"],
                          lw_in * 0.9, seed=seed + 50 + i)
        else:
            nn = V(-d[1], d[0])
            c0 = wrist - d * 0.10 * S
            cv.stroke([c0 + nn * (wf[1] / S - 0.015) * S, c0 - nn * (wf[1] / S - 0.015) * S], INK, lw_in,
                      seed=seed + 50 + i)
            bend = d - up
            if 0.6 < np.linalg.norm(bend) < 1.45:   # (a bent elbow: a crease on its inner side; none when sharp)
                inner = bend / np.linalg.norm(bend)
                q, tg = elbow + inner * 0.12 * S, V(-inner[1], inner[0])
                cv.stroke(catmull([q - tg * 0.08 * S, q + inner * 0.03 * S, q + tg * 0.08 * S], n=6), C["hood_d"],
                          lw_in * 0.9, seed=seed + 52 + i)

    def leg_marks(knee, ank):
        cv.stroke([knee + V(-0.13 * S, -0.02 * S), knee + V(0.02 * S, 0.05 * S), knee + V(0.12 * S, 0.0)],
                  C["pants_l"], lw_in * 0.8, seed=seed + 5)
        cv.stroke([ank + V(-0.18 * S, -0.16 * S), ank + V(0.0, -0.12 * S), ank + V(0.17 * S, -0.17 * S)],
                  C["pants_l"], lw_in * 0.7, seed=seed + 6)

    # legs and shoes (standing)
    if P["ground"] and P["legs_mode"] == "stand":
        for side in order:
            a, b = P["legs"][0 if side < 0 else 1]
            hip = pelvis + rot(V(0.40 * side * cb * S, 0.0), lean)
            knee = hip + V(side * math.sin(a), math.cos(a)) * 1.0 * S
            ank = knee + V(side * math.sin(b), math.cos(b)) * 0.95 * S
            cv.part(tube([hip, knee, ank], [0.31 * S, 0.29 * S, 0.27 * S]), C["pants"], lw, seed + 3 + side)
            leg_marks(knee, ank)
            shoe(cv, ank, S, side, lw, C, P["turn"])
    def feet_legs():   # legs reaching for given ankle positions (running, walking, sitting); knees bend his way
        fw = 1.0 if P["turn"] >= 0 else -1.0
        kp = V(fw, 0.15) if P["knee_pref"] is None else V(*P["knee_pref"])
        for side in order:
            i = 0 if side < 0 else 1
            hip = pelvis + rot(V(0.40 * side * cb * S, 0.0), lean)
            knee, ank = ik(hip, P["feet"][i], 1.0 * S, 0.95 * S, kp)
            thigh, shin = tube([hip, knee], [0.31 * S, 0.29 * S]), tube([knee, ank], [0.29 * S, 0.27 * S])
            for shp in (thigh, shin):   # (outlined together, like the sleeves)
                cv.stroke(shp, INK, lw * 2, closed=True, seed=seed + 3 + side)
            cv.fill(thigh, C["pants"])
            cv.fill(shin, C["pants"])
            dk = (ank - knee) / (np.linalg.norm(ank - knee) + 1e-9)
            du = (knee - hip) / (np.linalg.norm(knee - hip) + 1e-9)
            bend = dk - du
            if 0.5 < np.linalg.norm(bend) < 1.6:   # (a crease behind a bent knee)
                inner = bend / np.linalg.norm(bend)
                q, tg = knee + inner * 0.13 * S, V(-inner[1], inner[0])
                cv.stroke(catmull([q - tg * 0.09 * S, q + inner * 0.03 * S, q + tg * 0.09 * S], n=6), C["pants_l"],
                          lw_in * 0.8, seed=seed + 5)
            shoe(cv, ank, S, side, lw, C, P["turn"], (P["foot_rot"] or (0.0, 0.0))[i])
    if P["legs_mode"] == "feet" and not P["legs_front"]:
        feet_legs()
    for i in behind:
        arm(i)

    # the hoodie's body
    T = [(-0.42, 0.03), (-0.78, 0.12), (-1.00, 0.30), (-1.07, 0.70), (-1.10, 1.25), (-1.07, 1.75), (-1.02, 2.06),
         (-0.80, 2.14), (0.0, 2.17), (0.80, 2.14), (1.02, 2.06), (1.07, 1.75), (1.10, 1.25), (1.07, 0.70),
         (1.00, 0.30), (0.78, 0.12), (0.42, 0.03), (0.0, 0.12)]
    torso = catmull([W(u, v) for u, v in T], closed=True, n=8)
    cv.fill(torso, C["hood"])
    shade = [(1.00, 0.32), (0.80, 0.58), (0.71, 1.10), (0.73, 1.68), (0.82, 2.12), (1.02, 2.06), (1.07, 1.75),
             (1.10, 1.25), (1.07, 0.70)]
    cv.clipped(torso, catmull([W(u, v) for u, v in shade], closed=True, n=6), C["hood_d"])
    if P["hooded"]:   # (the hoodie's kangaroo pocket)
        pocket = catmull([W(u, v, "front") for u, v in [(-0.56, 1.24), (0.56, 1.24), (0.66, 1.50), (0.74, 1.86),
                                                         (0.0, 1.90), (-0.74, 1.86), (-0.66, 1.50)]], closed=True, n=6)
        cv.fill(pocket, C["hood_p"])
        cv.stroke(pocket, INK, lw_in, closed=True, seed=seed + 11)
    for path, mode in (([(-0.97, 0.95), (-0.86, 1.06), (-0.70, 1.12)], "outline"),
                       ([(0.97, 1.00), (0.86, 1.10), (0.73, 1.15)], "outline"),
                       ([(-0.30, 0.48), (-0.05, 0.55), (0.24, 0.47)], "front"),
                       ([(-0.95, 1.93), (0.0, 1.98), (0.95, 1.93)], "outline")):
        cv.stroke(catmull([W(u, v, mode) for u, v in path], n=8), C["hood_d"] if path[0][1] < 1.5 else INK,
                  lw_in * (0.9 if path[0][1] < 1.5 else 1.0), seed=seed + 13)
    if fit:   # his chest, under the hoodie
        for side in (-1, 1):
            cv.stroke(catmull([W(side * u, v, "front") for u, v in [(0.10, 0.70), (0.36, 0.78), (0.64, 0.66)]], n=8),
                      C["hood_d"], lw_in * 0.85, seed=seed + 14 + side)
    cv.stroke(catmull([W(u, v) for u, v in [(-0.70, 0.15), (-0.92, 0.32), (-1.0, 0.62)]], n=8), C["hood_l"],
              lw_in * 1.1, seed=seed + 15, taper=0.3)
    cv.stroke(torso, INK, lw, closed=True, seed=seed + 17)
    over_top(cv, P, W, S, lw, lw_in, C, seed)

    if P["hooded"]:
        # the hood behind his head (it slides back as he turns), and its opening's shadow
        hs = rot(V(-sb * 0.20 * S, 0.0), lean)
        Hd = [(-0.92, 0.28), (-1.10, -0.05), (-1.12, -0.42), (-0.92, -0.95), (0.0, -1.35), (0.92, -0.95), (1.12, -0.42),
              (1.10, -0.05), (0.92, 0.28), (0.45, 0.22), (0.0, 0.28), (-0.45, 0.22)]
        cv.part(catmull([W(u, v) + hs for u, v in Hd], closed=True, n=8), C["hood"], lw, seed + 19)
        cv.stroke(catmull([W(u, v) + hs for u, v in [(-1.08, -0.35), (-0.98, 0.02), (-0.78, 0.20)]], n=8), C["hood_d"],
                  lw_in, seed=seed + 21)
        cv.stroke(catmull([W(u, v) + hs for u, v in [(1.08, -0.35), (0.98, 0.02), (0.78, 0.20)]], n=8), C["hood_d"],
                  lw_in, seed=seed + 22)
        oc = head_c + V(sb * 0.05 * S, 0.06 * S)
        cv.fill(ell(oc[0], oc[1], 1.07 * S, 1.02 * S, 72), C["hood_d"])

    if P["drawstrings"]:
        # the drawstrings (they swing: P["strings"])
        for side, sw in zip((-1, 1), P["strings"]):
            a0 = W(0.17 * side, 0.10, "front")
            mid, end = a0 + rot(V(0, 0.42 * S), sw * 0.5), a0 + rot(V(0, 0.42 * S), sw * 0.5) + rot(V(0, 0.42 * S), sw)
            path = catmull([a0, mid, end], n=8)
            cv.stroke(path, INK, 3.2 * lw_in, seed=seed + 23)
            cv.stroke(path, C["string"], 1.6 * lw_in, seed=seed + 24, wobble=0.04)
            cv.stroke([end - rot(V(0, 0.10 * S), sw), end], C["tip"], 1.6 * lw_in, wobble=0.0)

    # legs, sitting: his knees come forward over the hoodie's hem, his shins hang to the floor
    if P["ground"] and P["legs_mode"] == "sit":
        for side in order:
            hip = pelvis + V(0.42 * side * cb * S, 0.02 * S)
            knee = hip + V((0.06 + P["knees"]) * side * S, 0.36 * S)
            ank = knee + V(side * 0.03 * S, 1.02 * S)
            cv.part(tube([knee, ank], [0.28 * S, 0.26 * S]), C["pants"], lw, seed + 3 + side)
            cv.stroke([ank + V(-0.18 * S, -0.16 * S), ank + V(0.0, -0.12 * S), ank + V(0.17 * S, -0.17 * S)],
                      C["pants_l"], lw_in * 0.7, seed=seed + 6)
            shoe(cv, ank, S, side, lw, C, P["turn"])
            cv.part(tube([hip, knee], [0.33 * S, 0.34 * S]), C["pants"], lw, seed + 8 + side)
            cv.stroke(catmull([knee + V(-0.17 * S, 0.13 * S), knee + V(0.0, 0.21 * S), knee + V(0.17 * S, 0.13 * S)],
                              n=6), C["pants_l"], lw_in * 0.8, seed=seed + 9)
    if P["legs_mode"] == "feet" and P["legs_front"]:   # (on the floor, knees drawn up in front of his hoodie)
        feet_legs()

    if between:
        between(cv)
    hi = None
    if not P["head_last"]:
        hi = draw_head(cv, head_c, S, P, lw, C)
    for i in infront:
        arm(i)
    if P["head_last"]:
        hi = draw_head(cv, head_c, S, P, lw, C)
    marks(cv, head_c, S, P)
    return dict(head=head_c, collar=collar, pelvis=pelvis, sh=sh, hands=hands_at, S=S, **hi)


def draw_back(cv, P):
    """The character from behind (his back to us, at a mirror or a window): the same build, no face, his hood hanging down
    over his back; hair and a cap as they are. Returns where his head and hands ended up."""
    sk = skeleton(P)
    P, S, fit, sy = sk["P"], sk["S"], sk["fit"], sk["sy"]
    C = {**PAL, **(P["pal"] or {})}
    lw, lean, rz, seed = P["lw"], P["lean"], P["raise_"], P["seed"]
    lw_in = lw * 0.52
    pelvis, collar, head_c, sh = sk["pelvis"], sk["collar"], sk["head"], sk["sh"]

    def fitw(v):
        return float(np.interp(v, [0.0, 0.6, 1.7, 2.3], [1.10, 1.13, 0.88, 0.88])) if fit else 1.0

    def W(u, v):
        if v < 0.45:
            v -= 0.10 * rz * (1 - v / 0.45)
        return collar + rot(V(u * fitw(v) * (1 + 0.012 * P["breathe"]) * S, v * sy * S), lean)

    if P["ground"] and P["legs_mode"] == "stand":
        for side in (-1, 1):
            a, b = P["legs"][0 if side < 0 else 1]
            hip = pelvis + rot(V(0.40 * side * S, 0.0), lean)
            knee = hip + V(side * math.sin(a), math.cos(a)) * 1.0 * S
            ank = knee + V(side * math.sin(b), math.cos(b)) * 0.95 * S
            cv.part(tube([hip, knee, ank], [0.31 * S, 0.29 * S, 0.27 * S]), C["pants"], lw, seed + 3 + side)
            cv.stroke([knee + V(-0.16 * S, 0.02 * S), knee + V(0.0, 0.06 * S), knee + V(0.16 * S, 0.0)], C["pants_l"],
                      lw_in * 0.8, seed=seed + 5)
            heel = catmull([ank + V(x * S, y * S) for x, y in ((-0.26, -0.08), (0.0, -0.12), (0.26, -0.08), (0.30, 0.22),
                                                                (0.0, 0.33), (-0.30, 0.22))], closed=True, n=8)
            cv.fill(heel, C["shoe"])
            cv.clipped(heel, [ank + V(x * S, y * S) for x, y in ((-0.4, 0.20), (0.4, 0.20), (0.4, 0.4), (-0.4, 0.4))], C["sole"])
            cv.stroke(heel, INK, lw, closed=True, seed=7)
    T = [(-0.42, 0.03), (-0.78, 0.12), (-1.00, 0.30), (-1.07, 0.70), (-1.10, 1.25), (-1.07, 1.75), (-1.02, 2.06),
         (-0.80, 2.14), (0.0, 2.17), (0.80, 2.14), (1.02, 2.06), (1.07, 1.75), (1.10, 1.25), (1.07, 0.70),
         (1.00, 0.30), (0.78, 0.12), (0.42, 0.03), (0.0, 0.12)]
    torso = catmull([W(u, v) for u, v in T], closed=True, n=8)
    cv.fill(torso, C["hood"])
    cv.clipped(torso, catmull([W(u, v) for u, v in [(1.00, 0.32), (0.80, 0.58), (0.71, 1.10), (0.73, 1.68), (0.82, 2.12),
                                                    (1.02, 2.06), (1.07, 1.75), (1.10, 1.25), (1.07, 0.70)]], closed=True, n=6),
               C["hood_d"])
    for path in ([(-0.97, 0.95), (-0.86, 1.06), (-0.70, 1.12)], [(0.97, 1.00), (0.86, 1.10), (0.73, 1.15)],
                 [(-0.35, 1.30), (0.0, 1.40), (0.35, 1.30)]):
        cv.stroke(catmull([W(u, v) for u, v in path], n=8), C["hood_d"], lw_in * 0.9, seed=seed + 13)
    cv.stroke(catmull([W(u, v) for u, v in [(-0.95, 1.93), (0.0, 1.98), (0.95, 1.93)]], n=8), INK, lw_in, seed=seed + 14)
    cv.stroke(torso, INK, lw, closed=True, seed=seed + 17)
    targets = [sh[i] + V((-1, 1)[i] * (0.34 if fit else 0.22) * S, (1.74 if fit else 1.80) * S) if t is None
               else np.asarray(t, float) for i, t in enumerate(P["arms"] or [None, None])]
    prefs, hands_at = P["elbows"] or (None, None), [None, None]
    for i in (0, 1):
        side = (-1, 1)[i]
        elbow, wrist = ik(sh[i], targets[i], 1.0 * S, 0.92 * S, V(side * 0.8, 1.0) if prefs[i] is None else V(*prefs[i]))
        d = (wrist - elbow) / (np.linalg.norm(wrist - elbow) + 1e-9)
        hands_at[i] = wrist + d * 0.27 * S
        hand(cv, hands_at[i], d, S, side, P["hands"][i], lw, seed + 30 + i, C)
        wu, wf = ([0.31 * S, 0.27 * S], [0.28 * S, 0.19 * S]) if fit else ([0.27 * S, 0.235 * S], [0.235 * S, 0.205 * S])
        shapes = [tube([sh[i], elbow], wu), tube([elbow, wrist], wf)]
        for shp in shapes:
            cv.stroke(shp, INK, lw * 2, closed=True, seed=seed + 40 + i)
        for shp in shapes:
            cv.fill(shp, C["hood"])
        nn, c0 = V(-d[1], d[0]), wrist - d * 0.10 * S
        cv.stroke([c0 + nn * (wf[1] / S - 0.015) * S, c0 - nn * (wf[1] / S - 0.015) * S], INK, lw_in, seed=seed + 50 + i)
    if not P["hooded"]:   # (a collar)
        cv.part(catmull([W(u, v) for u, v in [(-0.46, 0.14), (-0.40, -0.18), (0.40, -0.18), (0.46, 0.14), (0.0, 0.26)]],
                        closed=True, n=6), C["hood"], lw, seed + 19)
    circle = ell(head_c[0], head_c[1], S, S, 120)
    hair, col = P["hair"], P["hair_col"]
    cv.fill(circle, C["head"])
    for rc, a0, a1 in (P["rim"] or []):
        cv.stroke(ell(head_c[0], head_c[1], S - lw * cv.k * 0.55, S - lw * cv.k * 0.55, 60, a0=a0, a1=a1), rc, lw * 0.42,
                  taper=0.35, wobble=0.05)
    cv.stroke(circle, INK, lw, closed=True, seed=seed + 60, wobble=0.04)
    if hair and col is not None:   # (hair from behind: down over the head)
        low = {"long": 1.75, "bun": 0.45, "ponytail": 0.55}.get(hair, 0.35)
        cv.part(catmull([head_c + V(u * S, v * S) for u, v in [(-1.06, 0.0), (-0.75, -0.80), (0.0, -1.08), (0.75, -0.80),
                                                              (1.06, 0.0), (0.92, low), (0.0, low + 0.10), (-0.92, low)]],
                        closed=True, n=8), col, lw, seed + 80)
        if hair == "bun":
            cv.part(ell(head_c[0], head_c[1] - 0.75 * S, 0.42 * S, 0.36 * S, 40), col, lw, seed + 81)
        elif hair == "ponytail":
            cv.part(tube([head_c + V(0, -0.30 * S), head_c + V(0.08 * S, 0.5 * S), head_c + V(0.0, 1.25 * S)],
                         [0.22 * S, 0.18 * S, 0.08 * S]), col, lw, seed + 82)
    if P["cap"] is not None:
        cv.part(ell(head_c[0], head_c[1] - 0.22 * S, 1.06 * S, 0.88 * S, 60, a0=math.pi, a1=2 * math.pi), P["cap"], lw, seed + 87)
    if P["hooded"]:   # the hood, hanging down at the back of his neck
        hood = catmull([W(u, v) for u, v in [(-0.98, 0.16), (-1.06, -0.16), (-0.90, -0.42), (-0.48, -0.30), (0.0, -0.24),
                                             (0.48, -0.30), (0.90, -0.42), (1.06, -0.16), (0.98, 0.16), (0.66, 0.56),
                                             (0.0, 0.92), (-0.66, 0.56)]], closed=True, n=8)
        cv.part(hood, C["hood"], lw, seed + 19)
        cv.clipped(hood, catmull([W(u, v) for u, v in [(0.30, -0.28), (0.90, -0.42), (1.06, -0.16), (0.98, 0.16), (0.66, 0.56),
                                                       (0.15, 0.84), (0.50, 0.40), (0.62, 0.0)]], closed=True, n=6), C["hood_d"])
        cv.stroke(hood, INK, lw, closed=True, seed=seed + 19)
        cv.stroke(catmull([W(0.0, -0.22), W(0.02, 0.30), W(0.0, 0.88)], n=8), C["hood_d"], lw_in, seed=seed + 21)
        cv.stroke(catmull([W(u, v) for u, v in [(-0.84, -0.28), (-0.40, -0.14), (0.0, -0.10), (0.40, -0.14), (0.84, -0.28)]],
                          n=8), INK, lw_in, seed=seed + 22)
    return dict(head=head_c, collar=collar, pelvis=pelvis, sh=sh, hands=hands_at, S=S, eyes=[], tear_ends=[None, None])


def draw_head(cv, c, S, P, lw, C=None):
    P = {**POSE, **P}
    C = C or {**PAL, **(P["pal"] or {})}
    circle = ell(c[0], c[1], S, S, 120)
    hair_behind(cv, c, S, P, lw, C)
    cv.fill(circle, C["head"])
    for col, a0, a1 in (P["rim"] or []):
        arc = ell(c[0], c[1], S - lw * cv.k * 0.55, S - lw * cv.k * 0.55, 60, a0=a0, a1=a1)
        cv.stroke(arc, col, lw * 0.42, taper=0.35, wobble=0.05)
    cv.stroke(circle, INK, lw, closed=True, seed=P["seed"] + 60, wobble=0.04)
    head_top(cv, c, S, P, lw, C)
    e = {**EXPR.get(P["expr"], EXPR["normal"]), **(P["eyes"] or {})}
    look = V(*(e.get("look") or (0, 0))) + V(*P["look"])
    tilt = P["tilt"]
    th = (P["head_turn"] if P["head_turn"] is not None else P["turn"]) * 0.70
    rnd = e.get("round")
    smile = e.get("smile", 0.0)
    tears = P["tears"] if isinstance(P["tears"], (tuple, list)) else (P["tears"], P["tears"])
    eyes, ends = [], []
    for i, side in enumerate((-1, 1)):
        key = "_l" if side < 0 else "_r"
        op = e.get("open" + key, e["open"]) * (1 - P["blink"])
        rx, ry = (0.15 * S, 0.15 * S) if rnd else (0.19 * S, (0.14 if smile else 0.115) * S)
        ph = math.asin(0.355 * side)
        fs = max(0.28, math.cos(ph + th)) / math.cos(ph)   # (an eye turned away is seen narrower)
        local = (V(math.sin(ph + th) * S, (0.22 + e.get("y", 0) + e.get("y" + key, 0)) * S)
                 + V(look[0] * 0.13, look[1] * 0.07) * S)
        pts = eye_shape(0, 0, rx * fs, ry, max(op, 0.06), e.get("slant", 0.0), -side, smile * (1 - P["blink"]))
        pts = np.array([rot(p + local, tilt) for p in pts]) + c
        centre = rot(local, tilt) + c
        if P["eye_glow"] is not None:
            cv.glow(centre[0], centre[1], 0.50 * S, P["eye_glow"], 0.40, ry=0.30 * S)
        if P["shaped"]:   # (a habit's eyes: hearts, dollars, spirals, flames)
            shaped_eye(cv, centre, S, P["shaped"], side, lw)
            eyes.append(centre)
            ends.append(None)
            continue
        cv.fill(pts, C["eye"])
        if e.get("wet") and op > 0.10:   # tears pooling along the eye's lower edge
            wob = [(local[0] + x * rx * fs, local[1] + ry * (0.10 + 0.10 * math.sin(x * 5.0 + P["tear_t"] * 7)))
                   for x in np.linspace(-1.3, 1.3, 14)]
            pool = wob + [(local[0] + 1.3 * rx * fs, local[1] + 2 * ry), (local[0] - 1.3 * rx * fs, local[1] + 2 * ry)]
            cv.clipped(pts, np.array([rot(V(*p), tilt) for p in pool]) + c, TEAR)
        if e.get("pupils") and op > 0.3:
            pc = rot(local + V(look[0] * 0.07 * S, look[1] * 0.04 * S + (0.0 if rnd else 0.02 * S)), tilt) + c
            cv.clipped(pts, ell(pc[0], pc[1], 0.065 * S * fs, 0.065 * S, 32), C["head"])
        eyes.append(centre)
        amt = tears[i]
        if amt > 0.01:   # a tear stream down his cheek, a drop gathering at its end
            x0 = local[0] + side * 0.06 * S * fs
            y0 = local[1] + ry * 0.55
            xb = x0 + side * 0.05 * S
            yb = math.sqrt(max(0.0, 1 - (xb / S) ** 2)) * S - 0.07 * S
            u = np.linspace(0, amt, max(3, int(16 * amt)))
            path = np.stack([x0 + side * 0.05 * S * u ** 1.5 + 0.010 * S * np.sin(u * 9 + P["tear_t"] * 3),
                             y0 + (yb - y0) * u], 1)
            path = np.array([rot(p, tilt) for p in path]) + c
            cv.stroke(path, TEAR, 0.058 * S, taper=0.22, wobble=0.12, seed=P["seed"] + 70 + i)
            cv.stroke(path + V(-side * 0.010 * S, 0), TEAR_HI, 0.016 * S, taper=0.4, wobble=0.0)
            end = path[-1]
            cv.fill(ell(end[0], end[1] + 0.012 * S, 0.040 * S, 0.046 * S, 20), TEAR)
            ends.append(end)
        else:
            ends.append(None)
    if P["glasses"] and not smile:
        glasses(cv, eyes, S, lw)
    if P["moustache"] is not None:
        m = c + rot(V(math.sin(th) * 0.45 * S, 0.50 * S), tilt)
        for sd in (-1, 1):
            cv.part(catmull([m + V(0, -0.06) * S, m + V(sd * 0.20, -0.05) * S, m + V(sd * 0.40, 0.08) * S, m + V(sd * 0.18, 0.09) * S, m + V(0, 0.04) * S],
                            closed=True, n=5), P["moustache"], lw * 0.5, P["seed"] + 93)
    if P["headset"]:
        cv.stroke(ell(c[0], c[1], 1.05 * S, 1.05 * S, 40, a0=math.pi * 1.05, a1=math.pi * 1.95), hexc("#2A2E35"), 0.10 * S, wobble=0.0)
        for sd in (-1, 1):
            cv.part(ell(c[0] + sd * 1.02 * S, c[1] + 0.06 * S, 0.17 * S, 0.27 * S, 24), hexc("#2A2E35"), lw * 0.6)
    return dict(eyes=eyes, tear_ends=ends)


def hand(cv, c, d, S, side, kind, lw, seed, C=None):
    C = C or PAL
    if kind == "hidden":   # (in a pocket, or out of sight)
        return
    n = V(-d[1], d[0])

    def part(poly, w, s):
        cv.fill(poly, C["head"])
        cv.stroke(poly, C["edge"], w, closed=True, seed=s)

    if kind == "dumbbell":   # a dumbbell across his fist
        ang = math.atan2(n[1], n[0])
        cv.part(tube([c - n * 0.42 * S, c + n * 0.42 * S], [0.04 * S, 0.04 * S]), METAL, lw * 0.5, seed)
        for sgn in (-1, 1):
            pc = c + n * sgn * 0.34 * S
            cv.part(ell(pc[0], pc[1], 0.08 * S, 0.25 * S, 32, ang), PLATE, lw * 0.7, seed + 5 + sgn)
            cv.stroke(ell(pc[0], pc[1], 0.035 * S, 0.17 * S, 24, ang), PLATE_L, lw * 0.3, closed=True, wobble=0.0)
        kind = "curl"
    if kind == "point":      # one finger out, the rest a fist
        part(tube([c + d * 0.05 * S, c + d * 0.43 * S], [0.072 * S, 0.064 * S]), lw * 0.6, seed + 9)
        kind = "curl"
    if kind == "fingers":
        for j, a in enumerate((-0.45, -0.15, 0.15, 0.43)):
            fd = rot(d, a)
            base = c + fd * 0.12 * S
            part(tube([base, base + fd * (0.27 - 0.04 * abs(j - 1.5)) * S], [0.068 * S, 0.06 * S]), lw * 0.6, seed + j)
        thumb = c - n * side * 0.14 * S
        part(tube([thumb, thumb - n * side * 0.12 * S + d * 0.10 * S], [0.07 * S, 0.062 * S]), lw * 0.6, seed + 7)
        part(ell(c[0], c[1], 0.20 * S, 0.18 * S, 40, math.atan2(d[1], d[0])), lw * 0.8, seed + 8)
        return
    rx, ry = (0.20 * S, 0.16 * S) if kind != "curl" else (0.18 * S, 0.17 * S)
    thumb = c + n * (-side) * 0.13 * S - d * 0.02 * S
    part(ell(thumb[0], thumb[1], 0.085 * S, 0.07 * S, 32, math.atan2(d[1], d[0])), lw * 0.7, seed + 2)
    part(ell(c[0], c[1], rx, ry, 48, math.atan2(d[1], d[0])), lw * 0.8, seed + 3)
    if kind == "curl":
        for j in (-1, 1):
            q = c + d * 0.08 * S + n * j * 0.06 * S
            cv.stroke([q - d * 0.05 * S, q + d * 0.02 * S], C["edge"], lw * 0.35, wobble=0.0)


def shoe(cv, a, S, side, lw, C=None, turn=0.0, tilt=0.0):
    C = C or PAL
    o = V(side * 0.06 * S * (1 - min(1.0, abs(turn))), 0.0)   # (toes a little outward; turned, they point his way)
    st = 1 + 0.40 * abs(turn)

    def Q(x, y):   # (tilt: the foot turned about the ankle, toes down or up)
        return a + rot(o + V((x * st + 0.17 * turn) * S, y * S), tilt)

    body = catmull([Q(-0.22, -0.10), Q(0.0, -0.13), Q(0.22, -0.10), Q(0.39, 0.10), Q(0.44, 0.27), Q(0.0, 0.35),
                    Q(-0.44, 0.27), Q(-0.39, 0.10)], closed=True, n=8)
    cv.fill(body, C["shoe"])
    cv.clipped(body, catmull([Q(-0.50, 0.22), Q(0.50, 0.22), Q(0.46, 0.33), Q(0.0, 0.40), Q(-0.46, 0.33)], closed=True,
                             n=6), C["sole"])
    cv.clipped(body, catmull([Q(-0.30, 0.16), Q(0.0, 0.11), Q(0.30, 0.16), Q(0.30, 0.22), Q(-0.30, 0.22)], closed=True,
                             n=6), C["shoe_d"])
    for yy in (-0.05, 0.01, 0.07):
        cv.stroke([Q(-0.10, yy), Q(0.10, yy + 0.01)], INK, lw * 0.32, wobble=0.0)
    cv.stroke(body, INK, lw, closed=True, seed=7)


def marks(cv, c, S, P):
    P = {**POSE, **P}
    if P["spiral"] > 0.01:
        n = 260
        s = np.linspace(0, 1, n)
        t = P["spiral_t"]
        ang = s * 4.3 * 2 * math.pi + t * 5.0
        rad = S * (0.40 - 0.30 * s)
        x = c[0] + 0.08 * S + rad * np.cos(ang) + 0.03 * S * np.sin(s * 11 + t * 3)
        y = c[1] - 1.85 * S + s * 0.62 * S + rad * 0.30 * np.sin(ang)
        pts = np.stack([x, y], 1)
        tail = catmull([pts[-1], pts[-1] + V(0.02 * S, 0.10 * S), pts[-1] + V(-0.03 * S, 0.22 * S)], n=8)
        cv.stroke(np.vstack([pts, tail]), P.get("mark_col") or MARK, 3.2, alpha=P["spiral"], wobble=0.15, seed=3)
    if P["surprise"] > 0.01:
        pop = P["surprise"]
        sd = P.get("surprise_side", 1)
        for a in (-1.15, -0.85, -0.55):
            a = a if sd > 0 else -math.pi - a
            p0 = c + V(math.cos(a), math.sin(a)) * 1.18 * S
            p1 = c + V(math.cos(a), math.sin(a)) * (1.18 + 0.30 * pop) * S
            cv.stroke([p0, p1], P.get("mark_col") or WHITE, 6.0, wobble=0.0, alpha=min(1.0, pop * 1.5))
    if P["question"] > 0.01:
        q = c + V(0.95 * S, -1.25 * S)
        arc = ell(q[0], q[1], 0.16 * S, 0.16 * S, 30, a0=-math.pi, a1=0.6)
        hook = catmull([arc[-1], q + V(0.0, 0.30 * S)], n=4)
        cv.stroke(np.vstack([arc, hook]), INK, 7.0, alpha=P["question"])
        dot = q + V(0, 0.46 * S)
        cv.fill(ell(dot[0], dot[1], 0.05 * S, 0.05 * S, 20), INK, alpha=P["question"])
    if P["vein"] > 0.01:   # the angry vein mark, on his temple
        v, side = P["vein"], P["vein_side"]
        q = c + V(side * 0.52 * S, -0.52 * S)
        r = 0.15 * S * v
        for kq in range(4):
            a = kq * math.pi / 2 + math.pi / 4
            corner = q + V(math.cos(a), math.sin(a)) * r * 1.15
            f = a + math.pi
            cv.stroke(ell(corner[0], corner[1], r * 0.80, r * 0.80, 14, a0=f - 0.80, a1=f + 0.80), VEIN,
                      max(3.0, 0.045 * S * min(1.0, v)), wobble=0.0)
    if P["sweat"] > 0.01:   # a drop of sweat on the side of his head
        sw, side = P["sweat"], P["sweat_side"]
        q = c + V(side * 0.97 * S, -0.22 * S)
        r = 0.085 * S * sw
        drop = np.vstack([[q + V(0, -2.4 * r)], ell(q[0], q[1], r, r * 1.05, 24, a0=-math.pi * 0.18, a1=math.pi * 1.18)])
        cv.fill(drop, TEAR)
        cv.stroke(drop, INK, max(2.5, 0.032 * S), closed=True, wobble=0.0)
        cv.fill(ell(q[0] - 0.35 * r, q[1] - 0.2 * r, 0.22 * r, 0.32 * r, 12), TEAR_HI)



# --- places ---------------------------------------------------------------------------------------------------------------
def gradient(w, h, top, bottom, ss):
    t = np.linspace(0, 1, h * ss, dtype=np.float32)[:, None, None]
    img = np.array(top, np.float32) * (1 - t) + np.array(bottom, np.float32) * t
    return np.broadcast_to(img, (h * ss, w * ss, 3)).astype(np.uint8).copy()


def window_blinds(cv, x0, y0, x1, y1, lw):
    cv.fill([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], hexc("#1E3A55"))
    gap = (y1 - y0) / 16
    for i in range(16):
        yy = y0 + i * gap
        cv.fill([(x0, yy + gap * 0.22), (x1, yy + gap * 0.22), (x1, yy + gap * 0.95), (x0, yy + gap * 0.95)],
                hexc("#0B1016"))
    cv.stroke([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], hexc("#05070A"), 9, closed=True)
    cv.light([(x0, y0), (x1, y0), (x1 + (x1 - x0) * 0.9, y1 + (y1 - y0) * 0.9), (x0 + (x1 - x0) * 0.2, y1 + (y1 - y0) * 0.9)],
             hexc("#3D7FA6"), 0.10, 60)


def window_moon(cv, x0, y0, x1, y1, crescent=False):
    sky = np.linspace(0, 1, 6)
    for i in range(5):
        a, b = y0 + (y1 - y0) * sky[i], y0 + (y1 - y0) * sky[i + 1]
        col = tuple(int(c0 + (c1 - c0) * sky[i]) for c0, c1 in zip(hexc("#0C1A2C"), hexc("#203A5C")))
        cv.fill([(x0, a), (x1, a), (x1, b + 1), (x0, b + 1)], col)
    mx, my, r = x0 + (x1 - x0) * 0.62, y0 + (y1 - y0) * 0.28, (y1 - y0) * 0.085
    cv.glow(mx, my, r * 5, hexc("#3A5577"), 0.5)
    cv.fill(ell(mx, my, r, r, 48), hexc("#E9E6DC"))
    if crescent:
        cv.fill(ell(mx + r * 0.45, my - r * 0.2, r * 0.92, r * 0.92, 48), hexc("#14253C"))
    for i, (bx, bw, bh) in enumerate([(0.0, 0.18, 0.30), (0.17, 0.14, 0.42), (0.30, 0.20, 0.25), (0.52, 0.16, 0.36),
                                      (0.70, 0.30, 0.22)]):
        X0, X1 = x0 + (x1 - x0) * bx, x0 + (x1 - x0) * (bx + bw)
        cv.fill([(X0, y1 - (y1 - y0) * bh), (X1, y1 - (y1 - y0) * bh), (X1, y1), (X0, y1)], hexc("#0A111B"))
        for j in range(4):
            wx, wy = X0 + (X1 - X0) * (0.25 + 0.2 * (j % 2)), y1 - (y1 - y0) * bh * (0.75 - 0.18 * j)
            if (i + j) % 2 == 0:
                cv.fill(ell(wx, wy, 2.5, 3, 8), hexc("#D9B45A"))
    cv.stroke([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], hexc("#05070A"), 10, closed=True)
    cv.stroke([((x0 + x1) / 2, y0), ((x0 + x1) / 2, y1)], hexc("#05070A"), 7)
    cv.fill([(x0 - 14, y1), (x1 + 14, y1), (x1 + 14, y1 + 16), (x0 - 14, y1 + 16)], hexc("#181D25"))
    cv.stroke([(x0 - 14, y1), (x1 + 14, y1), (x1 + 14, y1 + 16), (x0 - 14, y1 + 16)], INK, 5, closed=True)


def desk(cv, x0, x1, top, front, H):
    cv.fill([(x0, top), (x1, top), (x1, front), (x0, front)], hexc("#20242B"))
    cv.fill([(x0, front), (x1, front), (x1, H + 5), (x0, H + 5)], hexc("#111418"))
    cv.stroke([(x0, front), (x1, front)], hexc("#3A414B"), 4, wobble=0.02)
    cv.stroke([(x0, top), (x1, top)], INK, 6)
    cv.stroke([(x0, front + 3), (x1, front + 3)], INK, 6)


def books(cv, x, y, s):
    cols = [hexc("#2B313B"), hexc("#3B2F2B"), hexc("#26343B"), hexc("#332A36")]
    for i, (w, h, dx) in enumerate([(1.0, 0.16, 0.0), (0.92, 0.14, 0.04), (0.96, 0.15, -0.02), (0.88, 0.13, 0.05)]):
        yy = y - (i + 1) * 0.15 * s
        box = [(x + dx * s, yy), (x + (dx + w) * s, yy), (x + (dx + w) * s, yy + h * s), (x + dx * s, yy + h * s)]
        cv.part(box, cols[i], 5)
        cv.stroke([(x + (dx + w) * s - 0.06 * s, yy + 0.03 * s), (x + (dx + w) * s - 0.06 * s, yy + (h - 0.03) * s)],
                  hexc("#B9B2A2"), 3)


def paper_ball(cv, x, y, r, seed):
    rng = np.random.default_rng(seed)
    pts = [(x + r * (0.85 + 0.25 * rng.random()) * math.cos(a), y + r * 0.78 * (0.85 + 0.25 * rng.random()) * math.sin(a))
           for a in np.linspace(0, 2 * math.pi, 11, endpoint=False)]
    poly = catmull(pts, closed=True, n=4)
    cv.part(poly, hexc("#CFCFCB"), 4, seed)
    for _ in range(3):
        a = rng.uniform(0, 6.28)
        cv.stroke([(x + r * 0.5 * math.cos(a), y + r * 0.4 * math.sin(a)), (x, y + r * 0.1)], hexc("#8F8F8A"), 2.4)


def mug(cv, x, y, s):
    body = [(x - 0.17 * s, y - 0.42 * s), (x + 0.17 * s, y - 0.42 * s), (x + 0.15 * s, y), (x - 0.15 * s, y)]
    cv.part(tube([(x + 0.17 * s, y - 0.32 * s), (x + 0.27 * s, y - 0.24 * s), (x + 0.16 * s, y - 0.12 * s)],
                 [0.035 * s] * 3), hexc("#BDB8AE"), 4)
    cv.part(body, hexc("#BDB8AE"), 5)
    cv.part(ell(x, y - 0.42 * s, 0.17 * s, 0.045 * s, 32), hexc("#3A2A22"), 4)


def phone(cv, x, y, s, lit=0.0):
    body = [(x - 0.30 * s, y), (x + 0.26 * s, y - 0.02 * s), (x + 0.34 * s, y + 0.09 * s), (x - 0.22 * s, y + 0.11 * s)]
    cv.part(body, hexc("#14171C"), 5)
    if lit > 0.01:
        scr = [(x - 0.24 * s, y + 0.02 * s), (x + 0.24 * s, y + 0.003 * s), (x + 0.29 * s, y + 0.08 * s),
               (x - 0.18 * s, y + 0.095 * s)]
        cv.fill(scr, hexc("#9FD4EE"), alpha=lit)
        cv.glow(x, y + 0.05 * s, 1.2 * s, hexc("#2C6E92"), 0.55 * lit, ry=0.6 * s)


SEG = {"3": "abgcd", "0": "abcdef", "1": "bc", "2": "abged", "5": "afgcd", "6": "afgedc", "7": "abc",
       "4": "fgbc", "8": "abcdefg", "9": "abcdfg"}


def clock(cv, x, y, s, text="3:00"):
    digits = sum(1 for ch in text if ch != ":")
    bw = max(1.25, 0.24 + 0.29 * digits - 0.09 + 0.10 * text.count(":"))   # (the clips' box, wider for 10:00-12:59)
    box = [(x, y), (x + bw * s, y), (x + bw * s, y + 0.55 * s), (x, y + 0.55 * s)]
    cv.part(box, hexc("#121418"), 5)
    red = hexc("#FF2B2B")
    cv.glow(x + bw / 2 * s, y + 0.27 * s, 0.95 * s * bw / 1.25, hexc("#7A1010"), 0.6, ry=0.45 * s)
    dx = x + 0.12 * s
    w, h, t = 0.20 * s, 0.34 * s, 0.045 * s
    for ch in text:
        if ch == ":":
            for yy in (0.33, 0.66):
                cv.fill(ell(dx + 0.03 * s, y + 0.10 * s + h * yy, t * 0.6, t * 0.6, 12), red)
            dx += 0.10 * s
            continue
        segs = {"a": [(0, 0), (1, 0)], "b": [(1, 0), (1, 0.5)], "c": [(1, 0.5), (1, 1)], "d": [(0, 1), (1, 1)],
                "e": [(0, 0.5), (0, 1)], "f": [(0, 0), (0, 0.5)], "g": [(0, 0.5), (1, 0.5)]}
        for sgm in SEG.get(ch, ""):
            (ax, ay), (bx, by) = segs[sgm]
            cv.stroke([(dx + ax * w, y + 0.10 * s + ay * h), (dx + bx * w, y + 0.10 * s + by * h)], red, t / cv.k,
                      wobble=0.0)
        dx += w + 0.09 * s


def lamp_bulb(x, y, s, facing=1):
    """Where lamp()'s bulb is, nothing drawn (its light can go into a room drawn before the lamp itself)."""
    j1 = V(x + facing * 0.15 * s, y - 0.95 * s)
    return j1 + V(facing * 0.55 * s, -0.10 * s) + V(facing * 0.15 * s, 0.30 * s)


def lamp(cv, x, y, s, facing=1, lit=True):
    cv.part(ell(x, y, 0.32 * s, 0.07 * s, 32), hexc("#1B1E23"), 5)
    j1 = V(x + facing * 0.15 * s, y - 0.95 * s)
    j2 = j1 + V(facing * 0.55 * s, -0.10 * s)
    cv.part(tube([V(x, y), j1], [0.05 * s, 0.05 * s]), hexc("#1B1E23"), 5)
    cv.part(tube([j1, j2], [0.045 * s, 0.045 * s]), hexc("#1B1E23"), 5)
    shade = [j2 + V(-facing * 0.08 * s, -0.10 * s), j2 + V(facing * 0.22 * s, -0.12 * s),
             j2 + V(facing * 0.42 * s, 0.32 * s), j2 + V(-facing * 0.12 * s, 0.28 * s)]
    cv.part(shade, hexc("#22262C"), 6)
    bulb = j2 + V(facing * 0.15 * s, 0.30 * s)
    if lit:   # (switched off: no glow under the shade)
        cv.glow(bulb[0], bulb[1], 0.42 * s, hexc("#F5A623"), 0.55, ry=0.28 * s)
    return bulb


def vignette(img, strength=0.55):
    h, w = img.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    d = ((xx - w / 2) / (w / 2)) ** 2 + ((yy - h / 2) / (h / 2)) ** 2
    f = 1 - strength * np.clip(d - 0.25, 0, 1.2) / 1.2
    return (img.astype(np.float32) * f[..., None]).astype(np.uint8)


# --- the thumbnails ----------------------------------------------------------------------------------------------------
def words(img_bgr, lead, punch, target, seed=3):
    """The channel's own lettering (tools/thumbnail.py, read only) in the spec's colours: white lead, yellow punch,
    the yellow brush underline and the red hook arrow to him."""
    sys.path[:0] = [str(ROOT / "tools"), str(ROOT)]
    import silhouette as SIL
    import thumbnail as TH
    TH.WHITE, TH.YELLOW, TH.RED = SIL.hexc("#F7F5EF"), SIL.hexc("#FFD21F"), SIL.hexc("#F01F27")
    frame = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2RGB).astype(np.float32) / 255.0
    start = TH.draw_words(frame, lead, punch, seed=seed)
    TH.draw_arrow(frame, start, target)
    return cv2.cvtColor((np.clip(frame, 0, 1) * 255).astype(np.uint8), cv2.COLOR_RGB2BGR)



# --- the cast: other tops, hair, a cap, glasses, a habit's eyes ---------------------------------------------------------
def scaled(c, k):
    return tuple(int(max(0, min(255, round(v * k)))) for v in c[:3])


def mixed(a, b, t):
    return tuple(int(round(a[i] * (1 - t) + b[i] * t)) for i in range(3))


PINK, GOLD, FLAME, FLAME_IN, FLAME_CORE = (hexc("#FF4F7E"), hexc("#F5C542"), hexc("#FF7A3D"), hexc("#FFC25A"),
                                           hexc("#FFF0C8"))


def over_top(cv, P, W, S, lw, lw_in, C, seed):
    """What's worn over the top: a suit's shirt and tie (the jacket is the top's colour), an apron, a dress's skirt."""
    if P["shirt"] is not None:
        v = [W(-0.36, 0.0, "front"), W(0.0, 1.00, "front"), W(0.36, 0.0, "front"), W(0.0, -0.06, "front")]
        cv.part(np.array(v), P["shirt"], lw_in, seed + 70)
        if P["tie"] is not None:
            tie = [W(-0.07, 0.10, "front"), W(0.07, 0.10, "front"), W(0.11, 0.78, "front"), W(0.0, 0.94, "front"),
                   W(-0.11, 0.78, "front")]
            cv.part(np.array(tie), P["tie"], lw_in, seed + 71)
        for side in (-1, 1):   # the lapels
            cv.stroke(catmull([W(side * 0.44, 0.02, "front"), W(side * 0.24, 0.55, "front"), W(0.0, 1.0, "front")], n=6),
                      INK, lw_in, seed=seed + 72 + side)
    if P["apron"] is not None:
        bib = [W(-0.40, 0.55, "front"), W(0.40, 0.55, "front"), W(0.50, 1.25, "front"), W(0.62, 2.40, "front"),
               W(-0.62, 2.40, "front"), W(-0.50, 1.25, "front")]
        cv.part(np.array(bib), P["apron"], lw_in * 1.4, seed + 74)
    if P["vest"] is not None:   # a work vest, open down the front, its bright bands
        for side in (-1, 1):
            panel = catmull([W(side * 0.16, 0.10, "front"), W(side * 0.62, 0.12, "front"), W(side * 0.86, 0.60, "front"), W(side * 0.88, 1.90, "front"),
                             W(side * 0.14, 1.94, "front")], closed=True, n=6)
            cv.part(panel, P["vest"], lw_in * 1.4, seed + 76 + side)
            cv.stroke([W(side * 0.18, 1.20, "front"), W(side * 0.86, 1.20, "front")], hexc("#E9F0D0"), 0.10 * S, wobble=0.0)
    if P["backpack"] is not None:   # its straps
        for side in (-1, 1):
            cv.stroke(catmull([W(side * 0.62, 0.06, "front"), W(side * 0.66, 0.60, "front"), W(side * 0.78, 1.20, "front")], n=6), INK, 0.20 * S, wobble=0.0)
            cv.stroke(catmull([W(side * 0.62, 0.06, "front"), W(side * 0.66, 0.60, "front"), W(side * 0.78, 1.20, "front")], n=6), P["backpack"], 0.14 * S,
                      wobble=0.0)
    if P["dress"]:   # the top flares into a skirt to the knee
        cv.part(catmull([W(-1.02, 1.95), W(1.02, 1.95), W(1.32, 3.05), W(0.0, 3.16), W(-1.32, 3.05)], closed=True, n=6),
                C["hood"], lw, seed + 75)


def _head_turn(P):
    return (P["head_turn"] if P["head_turn"] is not None else P["turn"]) * 0.70


def hair_behind(cv, c, S, P, lw, C):
    """Hair behind the head: long hair down past the shoulders, a bun's knot, a ponytail, pigtails."""
    hair, col = P["hair"], P["hair_col"]
    if not hair or col is None or P["hood_up"]:
        return
    th = _head_turn(P)
    if hair == "long":
        pts = [(-1.02, -0.30), (-1.20, 0.70), (-0.98, 1.70), (0.0, 1.84), (0.98, 1.70), (1.20, 0.70), (1.02, -0.30),
               (0.0, -1.08)]
        cv.part(catmull([c + V(u * S, v * S) for u, v in pts], closed=True, n=8), col, lw, P["seed"] + 80)
    elif hair == "bun":
        q = c + V(-math.sin(th) * 0.55 * S, -1.00 * S)
        cv.part(ell(q[0], q[1], 0.42 * S, 0.36 * S, 40), col, lw, P["seed"] + 81)
    elif hair in ("ponytail", "pigtails"):
        for sd in ((-1, 1) if hair == "pigtails" else ((-1 if th > 0 else 1),)):
            root = c + V(sd * 0.90 * S, -0.35 * S)
            tail = tube([root, root + V(sd * 0.40 * S, 0.50 * S), root + V(sd * 0.25 * S, 1.15 * S)],
                        [0.22 * S, 0.16 * S, 0.08 * S])
            cv.part(tail, col, lw, P["seed"] + 82 + sd)


def head_top(cv, c, S, P, lw, C):
    """Over the head: the hood pulled up round the face, hair on top, a cap."""
    th = _head_turn(P)
    if P["hood_up"]:
        outer = ell(c[0] - math.sin(th) * 0.10 * S, c[1] - 0.05 * S, 1.24 * S, 1.21 * S, 96)
        inner = ell(c[0] + math.sin(th) * 0.14 * S, c[1] + 0.10 * S, 0.86 * S, 0.90 * S, 72)
        cv.fill(outer, C["hood"])
        cv.stroke(outer, INK, lw, closed=True, seed=P["seed"] + 84)
        cv.fill(inner, C["head"])
        cv.stroke(inner, C["hood_d"], lw * 0.8, closed=True, seed=P["seed"] + 85)
        return
    if P["headscarf"] is not None:   # round the face, over the hair
        outer = catmull([c + V(u * S, v * S) for u, v in [(-1.14, 0.10), (-1.02, -0.58), (-0.58, -1.02), (0.0, -1.16), (0.58, -1.02), (1.02, -0.58), (1.14, 0.10), (1.0, 0.75),
                                                          (0.62, 1.25), (0.0, 1.38), (-0.62, 1.25), (-1.0, 0.75)]], closed=True, n=8)
        inner = ell(c[0] + math.sin(th) * 0.10 * S, c[1] + 0.12 * S, 0.80 * S, 0.74 * S, 60)
        cv.part(outer, P["headscarf"], lw, P["seed"] + 89)
        cv.fill(inner, C["head"])
        cv.stroke(inner, scaled(P["headscarf"], 0.7), lw * 0.8, closed=True, seed=P["seed"] + 90)
        return
    hair, col = P["hair"], P["hair_col"]
    if hair and col is not None:
        a = np.linspace(math.pi + 0.22, 2 * math.pi - 0.22, 44)
        r = 1.06 * S * (1 + (0.05 * np.sin(a * 14) if hair == "curly" else 0.0))
        top = np.stack([c[0] + math.sin(th) * 0.06 * S + r * np.cos(a), c[1] - 0.04 * S + r * np.sin(a)], 1)
        xs = np.linspace(top[-1][0], top[0][0], 9)
        fringe = np.stack([xs, c[1] - 0.44 * S + 0.07 * S * np.sin(np.linspace(0, 3 * math.pi, 9))], 1)
        cv.part(np.vstack([top, fringe]), col, lw, P["seed"] + 86)
    if P["cap"] is not None:
        dome = ell(c[0], c[1] - 0.32 * S, 1.06 * S, 0.80 * S, 60, a0=math.pi, a1=2 * math.pi)
        cv.part(dome, P["cap"], lw, P["seed"] + 87)
        fwd = 1 if th >= 0 else -1
        b = c + V(fwd * (0.55 + 0.45 * abs(math.sin(th))) * S, -0.30 * S)
        cv.part(ell(b[0], b[1], 0.60 * S, 0.12 * S, 30), scaled(P["cap"], 0.8), lw * 0.8, P["seed"] + 88)


def shaped_eye(cv, c, S, kind, side, lw):
    """A habit's eyes in place of the whites: hearts, dollars, spirals, flames."""
    r = 0.17 * S
    x, y = float(c[0]), float(c[1])
    if kind == "hearts":
        t = np.linspace(0, 2 * math.pi, 48, endpoint=False)
        u = 16 * np.sin(t) ** 3 / 17
        v = -(13 * np.cos(t) - 5 * np.cos(2 * t) - 2 * np.cos(3 * t) - np.cos(4 * t)) / 17
        cv.glow(x, y, 2.4 * r, PINK, 0.35)
        cv.part(np.stack([x + u * r * 1.35, y + (v + 0.10) * r * 1.35], 1), PINK, lw * 0.5, 91)
    elif kind == "dollars":
        cv.glow(x, y, 2.4 * r, GOLD, 0.30)
        curve = catmull([(x + 0.55 * r, y - 0.60 * r), (x, y - 0.80 * r), (x - 0.58 * r, y - 0.45 * r),
                         (x - 0.30 * r, y - 0.06 * r), (x + 0.32 * r, y + 0.10 * r), (x + 0.58 * r, y + 0.48 * r),
                         (x, y + 0.80 * r), (x - 0.58 * r, y + 0.58 * r)], n=8)
        for col, w in ((INK, 13.0), (GOLD, 7.5)):
            cv.stroke(curve, col, w, wobble=0.0)
            cv.stroke([(x, y - 1.15 * r), (x, y + 1.15 * r)], col, w * 0.8, wobble=0.0)
    elif kind == "spirals":
        cv.part(ell(x, y, 1.25 * r, 1.25 * r, 40), EYE, lw * 0.5, 92)
        a = np.linspace(0, 2.6 * 2 * math.pi, 90)
        rad = r * 1.10 * a / a[-1]
        cv.stroke(np.stack([x + side * np.cos(a) * rad, y + np.sin(a) * rad], 1), INK, 4.0, wobble=0.0)
    elif kind == "fire":
        cv.glow(x, y, 2.6 * r, FLAME, 0.40)
        for k, (col, sc) in enumerate(((FLAME, 1.0), (FLAME_IN, 0.62), (FLAME_CORE, 0.30))):
            flame = catmull([(x, y - 1.55 * r * sc), (x + 0.55 * r * sc, y - 0.20 * r * sc),
                             (x + 0.70 * r * sc, y + 0.45 * r * sc), (x, y + 0.85 * r * sc + 0.2 * r * k),
                             (x - 0.70 * r * sc, y + 0.45 * r * sc), (x - 0.55 * r * sc, y - 0.20 * r * sc)],
                            closed=True, n=8)
            cv.fill(flame, col)
            if k == 0:
                cv.stroke(flame, INK, lw * 0.45, closed=True, wobble=0.0)


def glasses(cv, eyes, S, lw):
    for e in eyes:
        cv.stroke(ell(e[0], e[1], 0.27 * S, 0.21 * S, 40), MARK, lw * 0.55, closed=True, wobble=0.03)
    if len(eyes) == 2:
        a, b = np.asarray(eyes[0], float), np.asarray(eyes[1], float)
        u = (b - a) / (np.linalg.norm(b - a) + 1e-9)
        cv.stroke([a + u * 0.27 * S, b - u * 0.27 * S], MARK, lw * 0.45, wobble=0.0)


# --- the cast's looks, by the storyboard's words ----------------------------------------------------------------------
COLOURS = {   # a top's colour by name (the test clips' cast first: brick, mustard, purple, maroon, the shadow's charcoal)
    "teal": "#08778B", "brick": "#A33A2B", "mustard": "#B38A2C", "purple": "#5F4C89", "maroon": "#8E3A3F",
    "charcoal": "#3A3D4A", "navy": "#2F4570", "forest": "#2F6048", "blue": "#3F6FA8", "grey": "#6E707A",
    "cream": "#D8CDB8", "rose": "#B5566E", "plum": "#8E5C78", "orange": "#C46A2C", "olive": "#7A7038",
    "white": "#D9DCE3", "black": "#2A2C33", "pink": "#D07A9A", "brown": "#7A5A40",
}
HAIR_COLOURS = {"black": "#15161A", "brown": "#5A3B2A", "grey": "#A9A3B0", "white": "#DEDAE2", "auburn": "#8A4430",
                "blonde": "#D0B070"}
HAIRS = ("none", "short", "long", "bun", "ponytail", "curly", "pigtails")
TOPS = ("hoodie", "sweater", "suit", "coat")
EXTRAS = ("cap", "glasses", "apron", "dress", "tie", "vest", "backpack", "headscarf", "headset", "moustache")


def tones(base) -> dict:
    """A top's flat colour, its cel shade, its light edge and its pocket's."""
    return dict(hood=base, hood_d=scaled(base, 0.74), hood_l=mixed(base, (255, 255, 255), 0.16), hood_p=scaled(base, 0.92))


def dressed(spec: dict | None) -> dict:
    """A person's look from the storyboard's words ({"top": TOPS, "colour": COLOURS, "hair": HAIRS, "hair_colour":
    HAIR_COLOURS, "extras": EXTRAS}) as the pose keys that draw it. Him (None): his own look, always (your rule: the
    circular black head, the teal hoodie, never anything else)."""
    if not spec:
        return dict(pal=None, hooded=True, drawstrings=True)
    top = spec.get("top") if spec.get("top") in TOPS else "hoodie"
    colour = hexc(COLOURS.get(str(spec.get("colour") or "").lower(), COLOURS["charcoal"]))
    out = dict(pal=tones(colour), hooded=top == "hoodie", drawstrings=top == "hoodie")
    extras = {str(e).lower() for e in spec.get("extras") or []}
    hair = str(spec.get("hair") or "none").lower()
    if hair in HAIRS and hair != "none":
        out.update(hair=hair, hair_col=hexc(HAIR_COLOURS.get(str(spec.get("hair_colour") or "").lower(),
                                                              HAIR_COLOURS["black"])))
    if top == "suit":
        out.update(shirt=EYE, tie=hexc("#7A2E36"))
    elif top == "coat":
        out.update(shirt=EYE)
    if "tie" in extras and top != "suit":
        out.update(shirt=EYE, tie=hexc("#7A2E36"))
    if "cap" in extras:
        out["cap"] = scaled(colour, 0.8)
    if "glasses" in extras:
        out["glasses"] = True
    if "apron" in extras:
        out["apron"] = hexc("#D9D2C8")
    if "dress" in extras:
        out["dress"] = True
    if "vest" in extras:
        out["vest"] = hexc("#E07A2C")
    if "backpack" in extras:
        out["backpack"] = hexc("#2A3A5A")
    if "headscarf" in extras:
        out["headscarf"] = hexc("#C9A23A") if colour != hexc(COLOURS["mustard"]) else hexc("#7A4A8A")
    if "headset" in extras:
        out["headset"] = True
    if "moustache" in extras:
        out["moustache"] = hexc(HAIR_COLOURS.get(str(spec.get("hair_colour") or "").lower(), "#A9A3B0"))
    return out
