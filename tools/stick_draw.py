"""The stick films' picture (2026-12-10, the user's new look): black, and light that glows, like their storyboard. A frame
has three layers: the background's light (red haze, the shadows' smoky bodies, gold rays, a lamp's warmth), what is black
in front of it (his hollow head, rocks, a desk), and the glowing lines (him, the words, eyes, sparks), which bloom.

Everything is placed in stage units (his standing height = 1.0, the ground y = 0, y up) and drawn at any frame size:
the camera is (cx, cy, s): the stage point at the frame's middle and pixels per unit."""
from __future__ import annotations

import functools
import math
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

import stick_rig as R

ROOT = Path(__file__).resolve().parent.parent
FONT = ROOT / "assets" / "fonts" / "Kalam-Regular.ttf"          # (OFL: assets/fonts/OFL-Kalam.txt)
FONT_BOLD = ROOT / "assets" / "fonts" / "Kalam-Bold.ttf"
WHITE = (1.0, 1.0, 1.0)
SOFTWHITE = (0.86, 0.88, 0.92)    # the ground's glow and faint outlines
RED = (1.0, 0.13, 0.08)           # the shadows' words and eyes
EMBER = (1.0, 0.62, 0.42)         # an eye's hot middle
GOLD = (1.0, 0.76, 0.36)
GOLDWHITE = (1.0, 0.93, 0.78)
WARM = (1.0, 0.74, 0.40)
HAZE = np.array([0.42, 0.025, 0.018], np.float32)    # the red the shadows give off
BODY = np.array([0.045, 0.004, 0.004], np.float32)   # their smoke
RIM = np.array([0.95, 0.10, 0.06], np.float32)       # their edges, lit
SHIFT = 4
ONE = 1 << SHIFT


def fit(W: int, H: int, box, margin: float = 0.06) -> tuple:
    """The camera showing the stage box (x0, y0, x1, y1) whole, in the middle of a W x H frame."""
    x0, y0, x1, y1 = box
    s = min(W * (1 - 2 * margin) / (x1 - x0), H * (1 - 2 * margin) / (y1 - y0))
    return ((x0 + x1) / 2, (y0 + y1) / 2, s)


class Frame:
    def __init__(self, W: int, H: int, cam: tuple, shake=(0.0, 0.0)):
        self.W, self.H = W, H
        self.cx, self.cy, self.s = cam
        self.dx, self.dy = shake
        self.bg = np.zeros((H, W, 3), np.float32)
        self.occ = np.zeros((H, W), np.uint8)
        self.light: dict = {}

    # --- where things are ---
    def px(self, pts) -> np.ndarray:
        p = np.asarray(pts, np.float64).reshape(-1, 2)
        return np.stack([self.W / 2 + (p[:, 0] - self.cx) * self.s + self.dx,
                         self.H / 2 - (p[:, 1] - self.cy) * self.s + self.dy], 1)

    def u(self, length: float) -> float:
        return float(length) * self.s

    def stage(self, x: float, y: float) -> tuple:
        """A pixel's place on the stage."""
        return ((x - self.W / 2 - self.dx) / self.s + self.cx, -(y - self.H / 2 - self.dy) / self.s + self.cy)

    # --- glowing lines and shapes ---
    def _m(self, color) -> np.ndarray:
        m = self.light.get(color)
        if m is None:
            m = self.light[color] = np.zeros((self.H, self.W), np.uint8)
        return m

    @staticmethod
    def _fx(P) -> np.ndarray:
        return np.round(np.asarray(P) * ONE).astype(np.int32)

    def line_px(self, P, width_px: float, color=WHITE, value=1.0, closed=False):
        if value <= 0.004 or len(P) < 2:
            return
        cv2.polylines(self._m(color), [self._fx(P)], closed, int(min(255, 255 * value)), max(1, int(round(width_px))),
                      cv2.LINE_AA, SHIFT)

    def line(self, pts, width: float, color=WHITE, value=1.0, closed=False):
        self.line_px(self.px(pts), self.u(width), color, value, closed)

    def fill_px(self, P, color=WHITE, value=1.0):
        if value > 0.004 and len(P) >= 3:
            cv2.fillPoly(self._m(color), [self._fx(P)], int(min(255, 255 * value)), cv2.LINE_AA, SHIFT)

    def fill(self, pts, color=WHITE, value=1.0):
        self.fill_px(self.px(pts), color, value)

    def disc(self, c, r: float, color=WHITE, value=1.0):
        n = max(16, min(96, int(self.u(r) * 0.9)))
        th = np.linspace(0, 2 * math.pi, n, endpoint=False)
        self.fill(np.asarray(c, float) + r * np.stack([np.cos(th), np.sin(th)], 1), color, value)

    def hide(self, pts):
        """Black: what's behind it in the background's light is hidden (his head, a rock); lines stay."""
        cv2.fillPoly(self.occ, [self._fx(self.px(pts))], 255, cv2.LINE_AA, SHIFT)

    def shade_line(self, pts, width: float, closed: bool = False):
        """A dark band along a line (under a glowing line on bright light: it keeps him readable)."""
        cv2.polylines(self.occ, [self._fx(self.px(pts))], closed, 255, max(1, int(round(self.u(width)))),
                      cv2.LINE_AA, SHIFT)

    def cover(self, pts):
        """Black in front: everything drawn so far is hidden behind it (a desk in front of his legs)."""
        P = [self._fx(self.px(pts))]
        cv2.fillPoly(self.occ, P, 255, cv2.LINE_AA, SHIFT)
        for m in self.light.values():
            cv2.fillPoly(m, P, 0, cv2.LINE_AA, SHIFT)

    # --- the background's light ---
    def _box(self, cx, cy, rx, ry):
        x0, x1 = max(0, int(cx - rx)), min(self.W, int(cx + rx) + 1)
        y0, y1 = max(0, int(cy - ry)), min(self.H, int(cy + ry) + 1)
        return x0, x1, y0, y1

    def soft(self, c, rx: float, ry: float, color, amount: float):
        """A soft round light (a gaussian, rx and ry its spread)."""
        if amount <= 0.002:
            return
        P = self.px([c])[0]
        sx, sy = max(1.0, self.u(rx)), max(1.0, self.u(ry))
        x0, x1, y0, y1 = self._box(P[0], P[1], 3 * sx, 3 * sy)
        if x1 <= x0 or y1 <= y0:
            return
        gx = np.exp(-0.5 * ((np.arange(x0, x1) - P[0]) / sx) ** 2).astype(np.float32)
        gy = np.exp(-0.5 * ((np.arange(y0, y1) - P[1]) / sy) ** 2).astype(np.float32)
        self.bg[y0:y1, x0:x1] += (gy[:, None] * gx[None, :] * amount)[..., None] * np.asarray(color, np.float32)

    def wash(self, color, amount: float, top: float = 1.0, bottom: float = 1.0):
        """Light over the whole background, `top` and `bottom` of it at the frame's top and bottom."""
        if amount > 0.002:
            ramp = np.linspace(top, bottom, self.H, dtype=np.float32)[:, None, None]
            self.bg += ramp * amount * np.asarray(color, np.float32)

    def add_bg(self, layer: np.ndarray, color, amount: float = 1.0):
        """A (H', W') light map at any smaller size, stretched over the whole frame."""
        if layer.shape[:2] != (self.H, self.W):
            layer = cv2.resize(layer, (self.W, self.H), interpolation=cv2.INTER_LINEAR)
        self.bg += layer[..., None] * (np.asarray(color, np.float32) * amount)

    # --- the finished frame ---
    def _bloom(self, em: np.ndarray) -> np.ndarray:
        w = max(1.5, self.u(R.STROKE))
        W, H = self.W, self.H
        half = cv2.resize(em, (W // 2, H // 2), interpolation=cv2.INTER_AREA)
        quarter = cv2.resize(half, (W // 4, H // 4), interpolation=cv2.INTER_AREA)
        eighth = cv2.resize(quarter, (W // 8, H // 8), interpolation=cv2.INTER_AREA)
        b1 = cv2.GaussianBlur(half, (0, 0), 0.85 * w / 2)
        b2 = cv2.GaussianBlur(quarter, (0, 0), 2.6 * w / 4)
        b3 = cv2.GaussianBlur(eighth, (0, 0), 8.0 * w / 8)
        up = lambda x: cv2.resize(x, (W, H), interpolation=cv2.INTER_LINEAR)
        return up(b1) * 0.70 + up(b2) * 0.50 + up(b3) * 0.34

    def finish(self, bloom: float = 1.0, flash: float = 0.0, fade: float = 1.0, seed: int = 0) -> np.ndarray:
        """The frame: RGB uint8."""
        ch = [np.zeros((self.H, self.W), np.float32) for _ in range(3)]
        for col, m in self.light.items():
            mf = m.astype(np.float32)
            for i in range(3):
                if col[i] > 0:
                    cv2.scaleAdd(mf, float(col[i]) / 255.0, ch[i], dst=ch[i])
        em = cv2.merge(ch)
        keep = 1.0 - self.occ.astype(np.float32) / 255.0
        out = cv2.multiply(self.bg, cv2.merge([keep, keep, keep]))
        out += em
        if bloom > 0:
            out += self._bloom(em) * bloom
        if flash > 0:
            out += flash
        if fade < 1:
            out *= max(0.0, fade)
        out = np.clip(out, 0.0, 1.0) * 255.0
        out += _dither(self.H, self.W, seed % 8)   # (no banding in the glows)
        return np.clip(out, 0, 255).astype(np.uint8)


@functools.lru_cache(maxsize=8)
def _dither(H: int, W: int, k: int) -> np.ndarray:
    return np.random.default_rng(k).random((H, W, 1), np.float32) - 0.5


# --- him ---------------------------------------------------------------------------------------------------------------------
def draw_figure(fr: Frame, pose: dict, color=WHITE, value: float = 1.0, width: float = 1.0,
                parts=("head", "body", "arms", "legs"), backing: float = 0.0):
    """The stickman in a pose: his hollow head (black inside), body, limbs, hands and feet, all glowing (only the
    `parts` named); backing > 0 darkens a band that many strokes wide around him (against bright light)."""
    f = R.figure(pose)
    c, r = f["head"]
    w = R.STROKE * width
    if backing > 0:
        th = np.linspace(0, 2 * math.pi, 96, endpoint=False)
        fr.shade_line(np.asarray(c) + r * np.stack([np.cos(th), np.sin(th)], 1), w * backing, closed=True)
        for pts in f["lines"]:
            fr.shade_line(pts, w * backing)
        for pts in f["feet"]:
            fr.shade_line(pts, w * backing * 0.8, closed=True)
    if "head" in parts:
        th = np.linspace(0, 2 * math.pi, 96, endpoint=False)
        ring = np.asarray(c) + r * np.stack([np.cos(th), np.sin(th)], 1)
        fr.hide(ring)
        fr.line(ring, w, color, value, closed=True)
    body, arms, legs = f["lines"][0], f["lines"][1:3], f["lines"][3:5]
    if "body" in parts:
        fr.line(body, w, color, value)
    if "arms" in parts:
        for pts in arms:
            fr.line(pts, w, color, value)
        for (p, rr) in f["dots"]:
            fr.disc(p, rr * width ** 0.5, color, value)
    if "legs" in parts:
        for pts in legs:
            fr.line(pts, w, color, value)
        for pts in f["feet"]:
            fr.fill(pts, color, value)
    return f


# --- words, the user's hand-written look -------------------------------------------------------------------------------------
@functools.lru_cache(maxsize=32)
def _font(bold: bool, px: int):
    return ImageFont.truetype(str(FONT_BOLD if bold else FONT), px)


@functools.lru_cache(maxsize=96)
def _lines(text: str, px: int, bold: bool, align: str):
    """Each line of a block: (mask, x, y in the block, letter edges), and the block's size."""
    font = _font(bold, px)
    rows = text.split("\n")
    widths = [font.getlength(r) for r in rows]
    full = max(widths)
    lh = px * 1.08
    pad = int(px * 0.45)
    out = []
    for i, row in enumerate(rows):
        w = int(widths[i] + 2 * pad)
        h = int(px * 1.6 + 2 * pad)
        im = Image.new("L", (w, h), 0)
        ImageDraw.Draw(im).text((pad, pad), row, font=font, fill=255)
        x = (full - widths[i]) / 2 if align == "center" else (full - widths[i]) if align == "right" else 0.0
        edges = tuple(pad + font.getlength(row[:k]) for k in range(len(row) + 1))
        out.append((np.asarray(im), x, i * lh, edges))
    return tuple(out), (full, lh * (len(rows) - 1) + px * 1.25)


def text_size(text: str, px: int, bold: bool = False) -> tuple:
    return _lines(text, int(px), bold, "center")[1]


def words(fr: Frame, text: str, center_px, px: float, progress: float = 1.0, color=WHITE, value: float = 1.0,
          bold: bool = False, align: str = "center", rotate: float = 0.0, jitter=(0.0, 0.0), backing: float = 0.0):
    """Hand-written words, centred on a pixel, written on from the left as `progress` goes 0 to 1 (a soft edge
    running along each line in turn). Returns the block's box in pixels (x0, y0, x1, y1)."""
    px = int(round(px))
    rows, (bw, bh) = _lines(text, px, bold, align)
    total = sum(len(r[3]) - 1 for r in rows)
    n = max(0.0, min(1.0, progress)) * total
    pad = int(px * 0.45)
    cw, ch = int(bw + 2 * pad + px), int(bh + 2 * pad + px)
    block = np.zeros((ch, cw), np.float32)
    done = 0
    for mask, x, y, edges in rows:
        k = n - done
        done += len(edges) - 1
        if k <= 0:
            break
        m = mask.astype(np.float32) / 255.0
        if k < len(edges) - 1:
            ki = int(k)
            edge = edges[ki] + (edges[ki + 1] - edges[ki]) * (k - ki)
            cols = np.arange(m.shape[1], dtype=np.float32)
            m = m * np.clip((edge - cols) / (px * 0.30) + 0.5, 0, 1)[None, :]
        oy, ox = int(y + px * 0.5), int(x + px * 0.5)
        hh, ww = min(m.shape[0], ch - oy), min(m.shape[1], cw - ox)
        np.maximum(block[oy:oy + hh, ox:ox + ww], m[:hh, :ww], out=block[oy:oy + hh, ox:ox + ww])
    if rotate:
        M = cv2.getRotationMatrix2D((cw / 2, ch / 2), rotate, 1.0)
        block = cv2.warpAffine(block, M, (cw, ch), flags=cv2.INTER_LINEAR)
    cx, cy = center_px[0] + jitter[0], center_px[1] + jitter[1]
    X0, Y0 = int(round(cx - cw / 2)), int(round(cy - ch / 2 + px * 0.12))
    x0, y0, x1, y1 = max(0, X0), max(0, Y0), min(fr.W, X0 + cw), min(fr.H, Y0 + ch)
    if x1 > x0 and y1 > y0:
        dst = fr._m(color)[y0:y1, x0:x1]
        src = (block[y0 - Y0:y1 - Y0, x0 - X0:x1 - X0] * 255 * value).astype(np.uint8)
        np.maximum(dst, src, out=dst)
        if backing > 0:   # (a dark halo behind the letters, on bright light)
            k = max(3, int(px * 0.22) | 1)
            halo = cv2.GaussianBlur(cv2.dilate(src, np.ones((k, k), np.uint8)), (0, 0), px * 0.08)
            occ = fr.occ[y0:y1, x0:x1]
            np.maximum(occ, (halo.astype(np.float32) * backing).clip(0, 255).astype(np.uint8), out=occ)
    return (cx - bw / 2, cy - bh / 2, cx + bw / 2, cy + bh / 2)


def tail(fr: Frame, a_px, b_px, bend: float = 0.25, progress: float = 1.0, width_px: float = 3.0, color=WHITE,
         value: float = 0.9):
    """The little curved stroke from words toward whoever says them (the storyboard's speech mark)."""
    a, b = np.asarray(a_px, float), np.asarray(b_px, float)
    d = b - a
    c = (a + b) / 2 + np.array([-d[1], d[0]]) * bend
    t = np.linspace(0, max(0.0, min(1.0, progress)), 20)[:, None]
    P = (1 - t) ** 2 * a + 2 * (1 - t) * t * c + t ** 2 * b
    fr.line_px(P, width_px, color, value)


# --- marks: the ground's glow, scribbles over his head, sparks, a blow's burst ----------------------------------------------
def ground(fr: Frame, xc: float, spread: float = 0.55, value: float = 0.85, y: float = 0.0, reach: float = 3.0,
           pool: float = 0.10):
    """The thin glowing floor line fading out to both sides, and a soft pool of light under his feet."""
    xs = np.linspace(xc - reach * spread, xc + reach * spread, 90)
    v = np.exp(-0.5 * ((xs - xc) / spread) ** 2) * value
    P = fr.px(np.stack([xs, np.full_like(xs, y)], 1))
    w = fr.u(0.0042)
    for i in range(len(xs) - 1):
        fr.line_px(P[i:i + 2], w, SOFTWHITE, float((v[i] + v[i + 1]) / 2))
    fr.soft((xc, y + 0.005), spread * 0.65, 0.022, SOFTWHITE, pool)


def _rough(t: float, seed: int, boil: float) -> np.random.Generator:
    return np.random.default_rng(seed * 7919 + int(t * boil))


def scribble(fr: Frame, c, r: float, t: float, seed: int = 1, progress: float = 1.0, value: float = 0.9,
             boil: float = 9.0, tail_to=None):
    """A tangled scribble ball (a mind in a mess), redrawn a little differently 9 times a second like a hand-drawn
    cartoon, with a curly tail down toward his head; drawn on as `progress` goes 0 to 1."""
    base = np.random.default_rng(seed)
    jit = _rough(t, seed, boil)
    n = 420
    th = np.linspace(0, 2 * math.pi * 9.5, n)
    ph = base.uniform(0, 2 * math.pi, 6) + jit.normal(0, 0.12, 6)
    a = 0.62 + 0.38 * np.sin(th * 0.37 + ph[0]) * np.sin(th * 0.11 + ph[1])
    b = 0.55 + 0.40 * np.sin(th * 0.29 + ph[2]) * np.cos(th * 0.07 + ph[3])
    ox = 0.22 * np.sin(th * 0.13 + ph[4])
    oy = 0.18 * np.cos(th * 0.17 + ph[5])
    pts = np.stack([c[0] + r * (a * np.cos(th) + ox), c[1] + r * (b * np.sin(th * 1.07) * 0.82 + oy)], 1)
    pts += jit.normal(0, r * 0.012, pts.shape)
    if tail_to is not None:
        s = np.linspace(0, 1, 60)[:, None]
        start = np.array([c[0] - r * 0.05, c[1] - r * 0.75])
        end = np.asarray(tail_to, float)
        wig = np.sin(s * math.pi * 5.0 + jit.normal(0, 0.15)) * r * 0.22 * (1 - s)
        line = start + (end - start) * s
        line[:, 0] += wig[:, 0]
        pts = np.concatenate([pts, line])
    k = max(2, int(len(pts) * max(0.0, min(1.0, progress))))
    fr.line(pts[:k], 0.0062, WHITE, value)


def coil(fr: Frame, a, b, t: float, loops: int = 7, r: float = 0.035, seed: int = 2, progress: float = 1.0,
         value: float = 0.9, boil: float = 9.0):
    """A tight scribbled coil (frustration) from a to b, boiling like the scribble."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    jit = _rough(t, seed, boil)
    d = b - a
    L = float(np.hypot(*d))
    along = d / L
    perp = np.array([-along[1], along[0]])
    s = np.linspace(0, 1, loops * 26)
    ph = 2 * math.pi * loops * s + jit.normal(0, 0.05)
    rr = r * (0.75 + 0.25 * np.sin(s * 9 + jit.normal(0, 0.3)))
    pts = a + np.outer(s, d) + np.outer(np.cos(ph) * rr * 1.1, along) + np.outer(np.sin(ph) * rr, perp)
    pts += jit.normal(0, r * 0.03, pts.shape)
    k = max(2, int(len(pts) * max(0.0, min(1.0, progress))))
    fr.line(pts[:k], 0.0058, WHITE, value)


def sparks(fr: Frame, origin, t: float, t0: float, t1: float, seed: int = 3, rate: float = 40.0,
           angles=(100.0, 170.0), speed=(1.2, 2.6), life=(0.18, 0.40), gravity: float = 4.0, color=WHITE,
           value: float = 1.0, width: float = 0.006):
    """Sparks thrown from a point between t0 and t1, each a short streak along its path, fading out."""
    if t < t0:
        return
    rng = np.random.default_rng(seed)
    count = int((t1 - t0) * rate)
    for i in range(count):
        a, v, lf = rng.uniform(*angles), rng.uniform(*speed), rng.uniform(*life)
        e = t0 + i / rate + rng.uniform(0, 0.5 / rate)
        age = t - e
        if not 0.0 < age < lf:
            continue
        d = np.array([math.cos(math.radians(a)), math.sin(math.radians(a))]) * v
        pos = lambda q: np.asarray(origin, float) + d * q + np.array([0.0, -0.5 * gravity * q * q])
        p1, p0 = pos(age), pos(max(0.0, age - 0.035))
        fr.line([p0, p1], width, color, value * (1 - age / lf) ** 0.7)


def burst(fr: Frame, c, t: float, t0: float, size: float = 0.25, seed: int = 4, color=WHITE):
    """A blow landing: a white star of sharp spikes and lines, there at once, fading out over half a second."""
    age = t - t0
    if age < 0 or age > 0.65:
        return
    grow = min(1.0, age / 0.06) ** 0.6
    fade = 1.0 - max(0.0, (age - 0.06) / 0.59)
    rng = np.random.default_rng(seed)
    c = np.asarray(c, float)
    for i in range(11):
        a = math.radians(i * 360 / 11 + rng.uniform(-12, 12))
        L = size * rng.uniform(0.55, 1.0) * grow * (1 + 0.35 * (1 - fade))
        d, n = np.array([math.cos(a), math.sin(a)]), np.array([-math.sin(a), math.cos(a)])
        wbase = size * 0.075
        fr.fill([c + n * wbase, c + d * L, c - n * wbase], color, fade)
    for i in range(16):
        a = math.radians(rng.uniform(0, 360))
        d = np.array([math.cos(a), math.sin(a)])
        r0, r1 = size * rng.uniform(0.7, 1.0), size * rng.uniform(1.15, 1.7)
        k = grow * (1 + 0.5 * (1 - fade))
        fr.line([c + d * r0 * k, c + d * r1 * k], 0.0045, color, fade * 0.8)
    fr.disc(c, size * 0.16 * grow, color, fade)
    fr.soft(c, size * 0.9, size * 0.9, WHITE, 0.32 * fade)


def speed_lines(fr: Frame, a, b, t: float, count: int = 5, spread: float = 0.08, seed: int = 5, value: float = 0.6):
    """Motion lines behind something moving from a to b (a punch)."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    d = b - a
    n = np.array([-d[1], d[0]]) / max(1e-6, float(np.hypot(*d)))
    rng = np.random.default_rng(seed + int(t * 24))
    for i in range(count):
        o = n * spread * (i / max(1, count - 1) - 0.5) * 2
        s0, s1 = rng.uniform(0.0, 0.3), rng.uniform(0.55, 0.85)
        fr.line([a + d * s0 + o, a + d * s1 + o], 0.004, WHITE, value * rng.uniform(0.5, 1.0))


def rays(fr: Frame, c, t: float, value: float = 1.0, color=GOLD, n: int = 30, spin: float = 3.0, reach: float = 4.0,
         core: float = 0.9):
    """A burst of light behind him: wedges of gold turning slowly, brightest at the middle."""
    if value <= 0.002:
        return
    k = 4
    w, h = fr.W // k, fr.H // k
    P = fr.px([c])[0] / k
    canvas = np.zeros((h, w), np.float32)
    R_px = fr.u(reach) / k
    rng = np.random.default_rng(11)
    for i in range(n):
        a0 = math.radians(i * 360 / n + t * spin + rng.uniform(-3, 3))
        wd = math.radians(360 / n * rng.uniform(0.25, 0.5))
        pts = np.array([P, P + R_px * np.array([math.cos(a0), math.sin(a0)]),
                        P + R_px * np.array([math.cos(a0 + wd), math.sin(a0 + wd)])])
        cv2.fillPoly(canvas, [np.round(pts * ONE).astype(np.int32)], float(rng.uniform(0.45, 1.0)), cv2.LINE_AA, SHIFT)
    canvas = cv2.GaussianBlur(canvas, (0, 0), 1.2)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    dist = np.hypot(xx - P[0], yy - P[1]) / max(1.0, R_px)
    canvas *= np.exp(-dist * 3.2) * 0.85
    canvas += np.exp(-(dist / 0.16) ** 2) * core
    fr.add_bg(canvas, color, value)


def cone(fr: Frame, apex, a, b, color=WARM, value: float = 1.0, soft: float = 0.04):
    """A lamp's beam: a soft triangle of light from apex spreading to a-b, brightest near the lamp."""
    if value <= 0.002:
        return
    k = 4
    w, h = fr.W // k, fr.H // k
    P = fr.px([apex, a, b]) / k
    canvas = np.zeros((h, w), np.float32)
    cv2.fillPoly(canvas, [np.round(P * ONE).astype(np.int32)], 1.0, cv2.LINE_AA, SHIFT)
    canvas = cv2.GaussianBlur(canvas, (0, 0), max(1.0, fr.u(soft) / k))
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    far = max(1.0, float(np.hypot(*((P[1] + P[2]) / 2 - P[0]))))
    canvas *= np.clip(1.15 - np.hypot(xx - P[0][0], yy - P[0][1]) / far * 0.75, 0, 1)
    fr.add_bg(canvas, color, value)


# --- the shadows: smoky red-black figures with burning eyes ------------------------------------------------------------------
@functools.lru_cache(maxsize=1)
def _noise_fields(size: int = 384):
    rng = np.random.default_rng(7)
    out = []
    for _ in range(3):
        acc = np.zeros((size, size), np.float32)
        for cells, amp in ((6, 1.0), (12, 0.55), (24, 0.3), (48, 0.15)):
            g = rng.standard_normal((cells + 3, cells + 3)).astype(np.float32)
            big = cv2.resize(g, (size * (cells + 3) // cells, size * (cells + 3) // cells), interpolation=cv2.INTER_CUBIC)
            acc += big[:size, :size] * amp
        out.append(acc / acc.std())
    return out


def _patch(field: np.ndarray, w: int, h: int, ox: float, oy: float, scale: float) -> np.ndarray:
    """A w x h piece of a noise field (wrapping), `scale` field cells per pixel, from (ox, oy)."""
    n = field.shape[0]
    xs = (ox + np.arange(w, dtype=np.float32) * scale) % n
    ys = (oy + np.arange(h, dtype=np.float32) * scale) % n
    mx, my = np.meshgrid(xs, ys)
    return cv2.remap(field, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)


SHAPES = {   # (in the shadow's own units: its head is about 0.7 wide; y up from the head's middle)
    "head": dict(head=(0.40, 0.34), spikes=9, spike_len=(0.28, 0.62), spike_arc=(18, 162), body=(1.05, 1.45),
                 arms=(), tendrils=5, eye=(0.16, 0.075), eye_gap=0.17),
    "wisp": dict(head=(0.30, 0.30), spikes=6, spike_len=(0.22, 0.50), spike_arc=(40, 150), body=(0.62, 1.9),
                 arms=((0.42, -0.40, 0.95, 30.0),), tendrils=4, eye=(0.13, 0.062), eye_gap=0.135),
    "brute": dict(head=(0.40, 0.36), spikes=10, spike_len=(0.30, 0.70), spike_arc=(25, 170), body=(1.15, 1.7),
                  arms=((0.80, -0.38, 1.25, 12.0),), tendrils=6, eye=(0.15, 0.072), eye_gap=0.165),
}


def _bez(a, c, b, n=24):
    t = np.linspace(0, 1, n)[:, None]
    return (1 - t) ** 2 * np.asarray(a) + 2 * (1 - t) * t * np.asarray(c) + t ** 2 * np.asarray(b)


def _taper(path: np.ndarray, w0: float, w1: float) -> np.ndarray:
    """A filled shape along a path, w0 wide at its start, w1 at its end."""
    d = np.gradient(path, axis=0)
    d /= np.maximum(1e-9, np.hypot(d[:, 0], d[:, 1]))[:, None]
    n = np.stack([-d[:, 1], d[:, 0]], 1)
    w = np.linspace(w0, w1, len(path))[:, None] / 2
    return np.concatenate([path + n * w, (path - n * w)[::-1]])


def shadow_shape(kind: str, t: float, seed: int, reach: float = 0.0) -> list:
    """A shadow's outline pieces (polygons in its own units) at time t: a head crowned with flame-like spikes, shoulders
    melting into smoke, tendrils, and for some a clawed arm (reach 0..1 stretches it out)."""
    S = SHAPES[kind]
    rng = np.random.default_rng(seed)
    hx, hy = S["head"]
    th = np.linspace(0, 2 * math.pi, 48, endpoint=False)
    pieces = [np.stack([hx * np.cos(th), hy * np.sin(th)], 1)]
    a0, a1 = S["spike_arc"]
    for i in range(S["spikes"]):
        a = math.radians(a0 + (a1 - a0) * (i + 0.5) / S["spikes"] + rng.uniform(-6, 6))
        L = rng.uniform(*S["spike_len"]) * (1 + 0.08 * math.sin(t * 2.1 + i * 1.7))
        sway = math.radians(10 * math.sin(t * 1.4 + i * 0.9 + seed)) + (math.pi / 2 - a) * -0.25
        base = np.array([hx * math.cos(a), hy * math.sin(a)])
        tip_dir = np.array([math.cos(a + sway), math.sin(a + sway) + 0.35])
        tip_dir /= np.hypot(*tip_dir)
        tip = base * 0.9 + tip_dir * L
        n = np.array([-math.sin(a), math.cos(a)]) * rng.uniform(0.07, 0.11)
        bend = (base + tip) / 2 + np.array([math.cos(a + sway * 2), math.sin(a + sway * 2)]) * 0.06
        pieces.append(np.concatenate([_bez(base * 0.8 + n, bend + n * 0.4, tip, 10),
                                      _bez(tip, bend - n * 0.4, base * 0.8 - n, 10)]))
    bw, bh = S["body"]
    sway = 0.05 * math.sin(t * 0.9 + seed)
    ys = np.linspace(0, 1, 16)
    width = bw * (0.62 + 0.38 * np.sin(np.clip(ys * 1.6 + 0.35, 0, math.pi))) * (1 - 0.55 * ys ** 1.5)
    wave = 0.045 * np.sin(ys * 9.0 - t * 2.6 + seed)
    left = np.stack([-width + wave + sway * ys, -hy * 0.55 - ys * (bh - hy * 0.55)], 1)
    right = np.stack([width + wave * 0.8 + sway * ys, -hy * 0.55 - ys * (bh - hy * 0.55)], 1)[::-1]
    pieces.append(np.concatenate([[(-hx * 0.6, -hy * 0.3)], left, right, [(hx * 0.6, -hy * 0.3)]]))
    for i in range(S["tendrils"]):
        x = -bw * 0.8 + bw * 1.6 * (i + 0.5) / S["tendrils"]
        L = rng.uniform(0.35, 0.7)
        wv = 0.12 * math.sin(t * 1.6 + i * 2.0 + seed)
        start = np.array([x, -bh * 0.85])
        end = start + np.array([x * 0.35 + wv, -L])
        mid = (start + end) / 2 + np.array([-wv * 1.5, 0.0])
        pieces.append(_taper(_bez(start, mid, end, 14), 0.20, 0.01))
    for (sx, sy, L, rise) in S["arms"]:
        ext = 0.55 + 0.45 * reach
        wob = 4 * math.sin(t * 1.7 + seed)
        root = np.array([sx, sy])
        ang = math.radians(rise + wob)
        end = root + np.array([math.cos(ang), math.sin(ang)]) * L * ext
        mid = (root + end) / 2 + np.array([0.0, 0.18 * (1 - reach) + 0.08])
        path = _bez(root, mid, end, 20)
        pieces.append(_taper(path, 0.26, 0.10))
        d = (end - path[-3]) / max(1e-6, np.hypot(*(end - path[-3])))
        for k in (-1, 0, 1):   # (claws)
            ca = math.atan2(d[1], d[0]) + k * 0.45 + 0.15 * math.sin(t * 3 + k)
            cd = np.array([math.cos(ca), math.sin(ca)])
            tip = end + cd * 0.24
            hook = end + cd * 0.14 + np.array([-cd[1], cd[0]]) * 0.05 * k
            pieces.append(_taper(_bez(end, hook, tip, 8), 0.07, 0.005))
    return pieces


def shadow(fr: Frame, c, size: float, t: float, seed: int = 1, kind: str = "head", reveal: float = 1.0,
           eyes: float = 1.0, dissolve: float = 0.0, reach: float = 0.0, flip: bool = False, haze: float = 1.0,
           glare: float = 0.0):
    """A shadow at stage point c (its head's middle), `size` stage units per its unit: a dark smoky body rimmed in red,
    the red haze it gives off, its edges flickering upward like flames; eyes (0 shut .. 1 open) burning red. reveal
    fades it in from the dark, dissolve (0..1) eats it away into nothing."""
    if reveal <= 0.003:
        return
    sgn = -1.0 if flip else 1.0
    k = 3   # (drawn at a third of the size: smoke needs no more)
    P = fr.px([c])[0] / k
    unit = fr.u(size) / k
    pieces = shadow_shape(kind, t, seed, reach)
    allp = np.concatenate(pieces)
    lo = allp.min(0) - 1.15
    hi = allp.max(0) + 1.15
    x0 = int(math.floor(P[0] + (min(lo[0] * sgn, hi[0] * sgn)) * unit))
    x1 = int(math.ceil(P[0] + (max(lo[0] * sgn, hi[0] * sgn)) * unit))
    y0 = int(math.floor(P[1] - hi[1] * unit))
    y1 = int(math.ceil(P[1] - lo[1] * unit))
    W2, H2 = fr.W // k, fr.H // k
    cx0, cx1, cy0, cy1 = max(0, x0), min(W2, x1), max(0, y0), min(H2, y1)
    if cx1 - cx0 < 4 or cy1 - cy0 < 4:
        return
    w, h = x1 - x0, y1 - y0
    mask = np.zeros((h, w), np.float32)
    for pc in pieces:
        q = np.stack([P[0] - x0 + pc[:, 0] * sgn * unit, P[1] - y0 - pc[:, 1] * unit], 1)
        cv2.fillPoly(mask, [np.round(q * ONE).astype(np.int32)], 1.0, cv2.LINE_AA, SHIFT)
    fx, fy, ft = _noise_fields()
    scale = 3.2 / max(8.0, unit)
    amp = unit * 0.12
    dx = _patch(fx, w, h, seed * 41.0, t * 22.0 + seed * 13.0, scale) * amp
    dy = _patch(fy, w, h, seed * 29.0, t * 22.0 + seed * 7.0, scale) * amp * 0.7 + amp * 0.35
    gx, gy = np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32))
    mask = cv2.remap(mask, gx + dx, gy + dy, cv2.INTER_LINEAR, borderValue=0)
    alpha = cv2.GaussianBlur(mask, (0, 0), max(0.8, unit * 0.025))
    smoke = 0.55 + 0.45 * _patch(ft, w, h, seed * 17.0, t * 9.0, scale * 1.6)
    below = np.clip((gy - (P[1] - y0 + SHAPES[kind]["body"][1] * 0.45 * unit)) / max(1.0, unit * 0.9), 0, 1)
    alpha *= 1.0 - below ** 1.3 * 0.95
    if dissolve > 0:
        holes = _patch(ft, w, h, seed * 5.0, 3.0, scale * 2.4) * 0.5 + 0.5
        alpha *= np.clip((holes - dissolve * 1.25 + 0.15) / 0.18, 0, 1)
    alpha = np.clip(alpha * reveal, 0, 1)
    sl = (slice(cy0 - y0, cy1 - y0), slice(cx0 - x0, cx1 - x0))
    a = alpha[sl]
    big = lambda m: cv2.resize(m, ((cx1 - cx0) * k, (cy1 - cy0) * k), interpolation=cv2.INTER_LINEAR)
    halo = cv2.GaussianBlur(alpha, (0, 0), max(2.0, unit * 0.35))[sl]
    inner = cv2.GaussianBlur(alpha, (0, 0), max(1.0, unit * 0.04))[sl]
    high = 1.0 - np.clip((gy - (P[1] - y0)) / max(1.0, unit * 1.4), 0, 1) * 0.75
    rim = np.clip(a - inner, 0, 1) * (0.6 + 0.7 * smoke[sl]) * high[sl]
    X0, X1, Y0, Y1 = cx0 * k, cx1 * k, cy0 * k, cy1 * k
    X1, Y1 = min(fr.W, X1), min(fr.H, Y1)
    region = fr.bg[Y0:Y1, X0:X1]
    hh, ww = region.shape[:2]
    A = big(a)[:hh, :ww, None]
    region += big(halo)[:hh, :ww, None] * HAZE * (0.55 * haze)
    region *= 1.0 - A * 0.93
    region += A * BODY * big(smoke[sl])[:hh, :ww, None]
    region += big(rim)[:hh, :ww, None] * RIM * 2.2
    # eyes
    if eyes > 0.01:
        S = SHAPES[kind]
        ew, eh = S["eye"]
        for side in (-1, 1):
            inner_c = np.array([side * S["eye_gap"] * 0.45, -0.035])
            outer_c = np.array([side * (S["eye_gap"] * 0.45 + ew), 0.06])
            mid = (inner_c + outer_c) / 2
            top = _bez(inner_c, mid + np.array([0, eh * 0.35]), outer_c, 10)
            bot = _bez(outer_c, mid - np.array([0, eh * 1.6 * eyes]), inner_c, 12)
            top = top - np.array([0, (1 - eyes) * eh * 0.3])
            shape = np.concatenate([top, bot])
            shape[:, 0] *= sgn
            pts = np.asarray(c) + shape * size
            fr.fill(pts, RED, min(1.0, reveal * 1.2))
            cen = shape.mean(0)
            hot = np.asarray(c) + (cen + (shape - cen) * np.array([0.55, 0.42])) * size
            fr.fill(hot, EMBER, reveal * min(1.0, eyes * 1.4))
            fr.soft(np.asarray(c) + cen * size, size * ew * 0.9, size * eh * 1.3, RED,
                    0.30 * reveal * eyes * (1 + glare))
