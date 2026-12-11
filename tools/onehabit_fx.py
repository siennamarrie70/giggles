"""
The test clips' machinery (2026-11-26 to 12-01), shared by every film, from onehabit_clips.py verbatim: the timing of a
movement (kv: keys eased from one to the next; track: named positions; pick; pulse: a sob, a flinch; ring: a wobble;
blinks; the drawstrings swinging after the body), the camera's finish (a zoom about a point, the vignette), the effects
(impact bursts, puffs of steam, drops, motion lines, sparkles, contact shadows, gradients), the bubbles' sprites, a
window's frame and a city's skyline, the stride (feet that plant and never skate: Walker), the cast's colours, books and
papers, sleep marks, a ringing phone, the shadow's head, the red edges of rage.
"""
import math
import shutil

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

import onehabit_rig as R
from onehabit_rig import INK, WHITE, V, catmull, clamp, ell, hexc, rot, tube

W, H, SS, FPS = 1920, 1080, 2, 30   # (the clips' frame: every scene is composed at this size; tools/onehabit_film.py
#                                     frames it for the film, wide or upright)
YELLOW = hexc("#FFD21F")


# --- timing ------------------------------------------------------------------------------------------------------------
def ease(u, kind="smooth"):
    u = clamp(u)
    if kind == "out":
        return 1 - (1 - u) ** 3
    if kind == "in":
        return u ** 3
    if kind == "lin":
        return u
    return u * u * (3 - 2 * u)


def kv(t, ks):
    """A number or a point from keys (time, value[, ease]), eased from each key to the next."""
    def val(x):
        return x if np.isscalar(x) else np.asarray(x, float)
    if t <= ks[0][0]:
        return val(ks[0][1])
    for k0, k1 in zip(ks, ks[1:]):
        if t <= k1[0]:
            u = ease((t - k0[0]) / max(k1[0] - k0[0], 1e-6), k1[2] if len(k1) > 2 else "smooth")
            return val(k0[1]) + (val(k1[1]) - val(k0[1])) * u
    return val(ks[-1][1])


def track(t, ks, table):
    """Named positions (this frame's table) eased from one to the next: keys (time, name[, ease])."""
    return kv(t, [(k[0], table[k[1]]) + tuple(k[2:]) for k in ks])


def pick(t, ks):
    """The value of the last key at or before t (no easing): which hand shape, which eyes."""
    out = ks[0][1]
    for k in ks:
        if t >= k[0]:
            out = k[1]
    return out


def pulse(t, t0, rise=0.07, fall=0.40):
    """0 -> 1 -> 0: a quick rise and a slower fall (a sob, a flinch)."""
    if t < t0:
        return 0.0
    u = t - t0
    return ease(u / rise) if u < rise else math.exp(-3.0 * (u - rise) / fall)


def ring(t, t0, amp, freq=2.5, damp=5.0):
    """A damped wobble after a knock."""
    if t < t0:
        return 0.0
    u = t - t0
    return amp * math.exp(-damp * u) * math.sin(2 * math.pi * freq * u)


def blinks(t, times, dur=0.16):
    for bt in times:
        if bt <= t < bt + dur:
            return math.sin((t - bt) / dur * math.pi)
    return 0.0


def strings_after(t, motion):
    """The drawstrings swing after his body (motion(t) -> (x, y) in his size units): a lagged difference, no state."""
    a, b = np.asarray(motion(t), float), np.asarray(motion(t - 0.14), float)
    sw = float(np.clip((b[0] - a[0]) * 1.6 + 0.04 * math.sin(t * 2.1), -0.5, 0.5))
    dy = float(np.clip((b[1] - a[1]) * 1.2, -0.3, 0.3))
    return (sw - dy, sw + dy)


def unit(v):
    v = np.asarray(v, float)
    return v / (np.linalg.norm(v) + 1e-9)


# --- output ------------------------------------------------------------------------------------------------------------
def ffmpeg():
    ff = shutil.which("ffmpeg")
    if not ff:
        import imageio_ffmpeg
        ff = imageio_ffmpeg.get_ffmpeg_exe()
    return ff


_VIG = []


def finish(img, cx, cy, zoom, dx=0.0, dy=0.0):
    """The camera (a zoom about (cx, cy) and a shake) on the big picture, then shrunk and vignetted."""
    if not _VIG:
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        d = ((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2
        _VIG.append((1 - 0.45 * np.clip(d - 0.25, 0, 1.2) / 1.2)[..., None])
    M = cv2.getRotationMatrix2D((cx * SS, cy * SS), 0, zoom)
    M[0, 2] += dx * SS
    M[1, 2] += dy * SS
    big = cv2.warpAffine(img, M, (W * SS, H * SS), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    small = cv2.resize(big, (W, H), interpolation=cv2.INTER_AREA)
    return (small.astype(np.float32) * _VIG[0]).astype(np.uint8)



# --- shared pieces -----------------------------------------------------------------------------------------------------
def vgrad(cv, x0, y0, x1, y1, top, bottom, n=28, power=1.0):
    for i in range(n):
        u0, u1 = i / n, (i + 1) / n
        col = tuple(int(a + (b - a) * (u0 ** power)) for a, b in zip(top, bottom))
        cv.fill([(x0, y0 + (y1 - y0) * u0), (x1, y0 + (y1 - y0) * u0), (x1, y0 + (y1 - y0) * u1 + 1),
                 (x0, y0 + (y1 - y0) * u1 + 1)], col)


def contact_shadow(cv, x, y, rx, alpha=0.45):
    cv.fill(ell(x, y, rx, rx * 0.15, 48), (0, 0, 0), alpha)


def sparkle(cv, p, r, col=WHITE, alpha=1.0):
    pts = [p + V(math.cos(k * math.pi / 4), math.sin(k * math.pi / 4)) * (r if k % 2 == 0 else r * 0.22) for k in range(8)]
    cv.fill(pts, col, alpha)


def impact(cv, p, size, age, seed, burst=True):
    """Where a blow lands (the spec's small impact marks): a burst that pops, holds and fades in about 0.35 s."""
    if age < 0 or age > 0.38:
        return
    grow = ease(age / 0.06, "out")
    fade = 1 - clamp((age - 0.14) / 0.24)
    rng = np.random.default_rng(seed)
    s = size * grow * (1 + 0.35 * age)
    if burst:
        pts = []
        for k in range(22):
            a = k / 22 * 2 * math.pi + rng.uniform(-0.08, 0.08)
            pts.append(p + V(math.cos(a), math.sin(a)) * s * (1.0 if k % 2 == 0 else 0.50) * rng.uniform(0.85, 1.12))
        pts = np.array(pts)
        cv.fill(pts, YELLOW, 0.95 * fade)
        cv.fill(p + (pts - p) * 0.50, WHITE, 0.95 * fade)
        cv.stroke(pts, INK, 4.0, closed=True, alpha=fade, wobble=0.0)
    for k in range(8):
        a = k / 8 * 2 * math.pi + 0.2 + seed
        u = V(math.cos(a), math.sin(a))
        cv.stroke([p + u * s * 1.25, p + u * s * (1.25 + 0.55 * grow)], WHITE, 5.0, alpha=fade, wobble=0.0)


def puff(cv, p, age, size, life=0.9, col=None, drift=(0.0, -1.0)):
    """A puff of steam (anger, a huff), rising and fading."""
    if age < 0 or age > life:
        return
    u = age / life
    col = col or hexc("#E6E1D6")
    for dx, dy, r in ((0.0, 0.0, 1.0), (-0.55, 0.35, 0.75), (0.55, 0.30, 0.8)):
        c = p + V(*drift) * size * 2.2 * ease(u, "out") + V(dx, dy) * size * (0.6 + 0.6 * u)
        cv.fill(ell(c[0], c[1], size * r * (0.55 + 0.65 * u), size * r * (0.50 + 0.60 * u), 28), col,
                0.75 * (1 - u) ** 1.3)


def drop_shape(p, r, vel=(0.0, 1.0)):
    """A drop: round at the front, pointed behind."""
    v = unit(vel)
    ang = math.atan2(v[1], v[0])
    arc = ell(p[0], p[1], r, r, 20, a0=ang - math.pi * 0.62, a1=ang + math.pi * 0.62)
    return np.vstack([[p - v * r * 2.3], arc])


def motion_lines(cv, path, S, alpha=0.6):
    """A few curved lines trailing a fast hand (the spec's motion lines)."""
    path = np.asarray(path, float)
    if len(path) < 2 or np.linalg.norm(path[-1] - path[0]) < 0.25 * S:
        return
    d = unit(path[-1] - path[0])
    n = V(-d[1], d[0])
    for k, off in enumerate((-0.16, 0.0, 0.16)):
        seg = path[:-1] + n * off * S - d * 0.25 * S
        cv.stroke(catmull(seg, n=4) if len(seg) > 2 else seg, WHITE, 4.0 - abs(off) * 8, alpha=alpha, taper=0.5,
                  wobble=0.0)


def bubble_sprite(text, w, h, tail, seed, red=(), spike=0.82):
    """A shouting bubble (spiky, cream, inked) with symbols in it, drawn once; RGBA at SS times its size. (spike nearer 1:
    a softer, wavy edge: laughter)"""
    s = SS * 2   # (drawn twice as big again, then shrunk: smooth edges)
    pad = 120
    Wd, Hd = int((w + 2 * pad) * s), int((h + 2 * pad) * s)
    img = Image.new("RGBA", (Wd, Hd), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    cx, cy = Wd / 2, Hd / 2
    rng = np.random.default_rng(seed)
    pts = []
    for k in range(32):
        a = k / 32 * 2 * math.pi
        r = (1.0 if k % 2 == 0 else spike) * rng.uniform(0.95, 1.05)
        pts.append((cx + w / 2 * s * r * math.cos(a), cy + h / 2 * s * r * math.sin(a)))
    ang = math.atan2(tail[1] / h, tail[0] / w)
    tl = [(cx + 0.78 * w / 2 * s * math.cos(ang + e), cy + 0.78 * h / 2 * s * math.sin(ang + e)) for e in (-0.22, 0.22)]
    tpoly = [tl[0], (cx + tail[0] * s, cy + tail[1] * s), tl[1]]
    ink, cream = (8, 9, 12, 255), (247, 245, 239, 255)
    for poly in (pts, tpoly):
        d.polygon(poly, outline=ink, width=int(5 * s) * 2)
    for poly in (pts, tpoly):
        d.polygon(poly, fill=cream)
    font = ImageFont.truetype(str(R.FONT), int(h * 0.40 * s))
    try:
        font.set_variation_by_axes([800])
    except Exception:
        pass
    gap = 0.03 * h * s
    total = sum(font.getlength(ch) for ch in text) + gap * (len(text) - 1)
    x = cx - total / 2
    for j, ch in enumerate(text):
        col = (240, 31, 39, 255) if j in red else ink
        d.text((x, cy + rng.uniform(-0.07, 0.07) * h * s), ch, font=font, fill=col, anchor="lm")
        x += font.getlength(ch) + gap
    arr = cv2.cvtColor(np.array(img), cv2.COLOR_RGBA2BGRA)
    return cv2.resize(arr, (Wd // 2, Hd // 2), interpolation=cv2.INTER_AREA)


def blit(img, spr, cx, cy, scale=1.0, alpha=1.0, angle=0.0):
    """Lays an RGBA sprite on the big canvas image, centred at (cx, cy) in output pixels."""
    if alpha <= 0.01 or scale <= 0.03:
        return
    h, w = spr.shape[:2]
    ow, oh = int(w * scale * 1.2) + 4, int(h * scale * 1.2) + 4
    M = cv2.getRotationMatrix2D((w / 2, h / 2), angle, scale)
    M[0, 2] += ow / 2 - w / 2
    M[1, 2] += oh / 2 - h / 2
    s2 = cv2.warpAffine(spr, M, (ow, oh), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT,
                        borderValue=(0, 0, 0, 0))
    x0, y0 = int(cx * SS - ow / 2), int(cy * SS - oh / 2)
    X0, Y0, X1, Y1 = max(0, x0), max(0, y0), min(img.shape[1], x0 + ow), min(img.shape[0], y0 + oh)
    if X1 <= X0 or Y1 <= Y0:
        return
    part = s2[Y0 - y0:Y1 - y0, X0 - x0:X1 - x0].astype(np.float32)
    a = part[..., 3:4] / 255.0 * alpha
    roi = img[Y0:Y1, X0:X1]
    roi[:] = (part[..., :3] * a + roi.astype(np.float32) * (1 - a)).astype(np.uint8)


def pop(age, life):
    """A bubble's size and opacity: it pops in with an overshoot and fades at the end of its life."""
    if age < 0 or age > life:
        return 0.0, 0.0
    sc = kv(age, [(0.0, 0.2), (0.12, 1.15, "out"), (0.24, 1.0)])
    return sc, clamp((life - age) / 0.2)


def window_frame(cv, x0, y0, x1, y1, ymid=None):
    cv.stroke([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], hexc("#05070A"), 11, closed=True)
    cv.stroke([((x0 + x1) / 2, y0), ((x0 + x1) / 2, y1)], hexc("#05070A"), 8)
    if ymid:
        cv.stroke([(x0, ymid), (x1, ymid)], hexc("#05070A"), 8)
    cv.part([(x0 - 16, y1), (x1 + 16, y1), (x1 + 16, y1 + 17), (x0 - 16, y1 + 17)], hexc("#1A1F27"), 5)


def skyline(cv, x0, y0, x1, y1, col, lit=None, seed=1, heights=None):
    rng = np.random.default_rng(seed)
    heights = heights or [(0.0, 0.18, 0.30), (0.17, 0.14, 0.42), (0.30, 0.20, 0.25), (0.52, 0.16, 0.36),
                          (0.70, 0.30, 0.22)]
    for bx, bw, bh in heights:
        X0, X1 = x0 + (x1 - x0) * bx, x0 + (x1 - x0) * (bx + bw)
        top = y1 - (y1 - y0) * bh
        cv.fill([(X0, top), (X1, top), (X1, y1), (X0, y1)], col)
        if lit:
            for _ in range(5):
                wx, wy = rng.uniform(X0 + 6, X1 - 6), rng.uniform(top + 8, y1 - 8)
                if rng.random() < 0.6:
                    cv.fill(ell(wx, wy, 2.6, 3.2, 8), lit)


# --- 1. exercising -----------------------------------------------------------------------------------------------------


SHADOW = dict(hood=hexc("#262A31"), hood_d=hexc("#17191E"), hood_l=hexc("#383E48"), hood_p=hexc("#1F2228"),
              head=hexc("#040506"), eye=hexc("#FF4A3D"), pants=hexc("#0B0C0E"), pants_l=hexc("#1D2026"),
              shoe=hexc("#2C3038"), shoe_d=hexc("#1E2127"), sole=hexc("#0E0F12"), string=hexc("#50565F"),
              tip=hexc("#2C3038"), edge=hexc("#5A2026"))




FRIEND = dict(hood=hexc("#8E3A3F"), hood_d=hexc("#682A30"), hood_l=hexc("#AC5257"), hood_p=hexc("#83353B"))




SUP = 0.36   # (the part of each stride a foot is on the ground)
SW_T = np.array([0.36, 0.48, 0.60, 0.72, 0.84, 0.93, 1.00])
SW_P = np.array([(-0.70, 0.00), (-0.84, 0.32), (-0.56, 0.78), (0.02, 0.86), (0.52, 0.55), (0.66, 0.18), (0.50, 0.00)])
SW_M = np.array([(-1.20 / SUP, 0.0)] + [tuple((SW_P[i + 1] - SW_P[i - 1]) / (SW_T[i + 1] - SW_T[i - 1]))
                                         for i in range(1, len(SW_T) - 1)] + [(-1.20 / SUP, 0.0)])
FOOT_TILT = [(0.0, -0.20), (0.10, 0.0), (0.28, 0.05), (0.36, 0.45), (0.50, 0.85), (0.65, 0.55), (0.80, 0.10),
             (0.92, -0.25), (1.0, -0.20)]


def foot_path(ph):
    """Where a running foot is against its hip at phase ph of its stride: (forward, height), in his size units. It is on
    the ground for the first SUP of the stride (sliding back at the ground's speed: planted), then lifts, tucks up
    behind and swings forward to land again."""
    ph = ph % 1.0
    if ph < SUP:
        return np.array([0.50 - 1.20 * ph / SUP, 0.0])
    i = min(len(SW_T) - 2, int(np.searchsorted(SW_T, ph, side="right") - 1))
    dt = SW_T[i + 1] - SW_T[i]
    u = (ph - SW_T[i]) / dt
    h00, h10, h01, h11 = 2 * u ** 3 - 3 * u ** 2 + 1, u ** 3 - 2 * u ** 2 + u, -2 * u ** 3 + 3 * u ** 2, u ** 3 - u ** 2
    p = h00 * SW_P[i] + h10 * dt * SW_M[i] + h01 * SW_P[i + 1] + h11 * dt * SW_M[i + 1]
    return np.array([p[0], max(0.0, p[1])])




def rrect(c, w, h, r, ang=0.0):
    """A rounded rectangle centred at c, turned by ang."""
    pts = []
    for cx_, cy_, a0 in ((w / 2 - r, -h / 2 + r, -math.pi / 2), (w / 2 - r, h / 2 - r, 0.0),
                         (-w / 2 + r, h / 2 - r, math.pi / 2), (-w / 2 + r, -h / 2 + r, math.pi)):
        for a in np.linspace(a0, a0 + math.pi / 2, 6):
            pts.append(V(cx_ + r * math.cos(a), cy_ + r * math.sin(a)))
    return np.array([rot(p, ang) for p in pts]) + np.asarray(c, float)


def arm_piece(cv, sh, target, prefer, side, kind, S, lw, seed):
    """One sleeved arm and its hand, reaching from sh for target (for poses the standing rig doesn't cover)."""
    elbow, wrist = R.ik(sh, target, 1.0 * S, 0.92 * S, V(*prefer))
    d = unit(wrist - elbow)
    hc = wrist + d * 0.27 * S
    R.hand(cv, hc, d, S, side, kind, lw, seed + 30)
    upper, fore = tube([sh, elbow], [0.27 * S, 0.235 * S]), tube([elbow, wrist], [0.235 * S, 0.205 * S])
    for shp in (upper, fore):
        cv.stroke(shp, INK, lw * 2, closed=True, seed=seed + 40)
    cv.fill(upper, R.TEAL)
    cv.fill(fore, R.TEAL)
    nn = V(-d[1], d[0])
    c0 = wrist - d * 0.10 * S
    cv.stroke([c0 + nn * 0.19 * S, c0 - nn * 0.19 * S], INK, lw * 0.52, seed=seed + 50)
    return hc, d




_EDGE = []


def red_edges(frame, a):
    """Anger's red creeping in from the frame's edges."""
    if a <= 0.01:
        return frame
    if not _EDGE:
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        d = ((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2
        _EDGE.append(np.clip((d - 0.35) / 0.9, 0, 1)[..., None])
    m = _EDGE[0] * a
    return (frame.astype(np.float32) * (1 - 0.6 * m) + np.array(hexc("#B0141E"), np.float32) * 0.6 * m).astype(np.uint8)


def zmarks(cv, p, t, S, alpha=1.0):
    """Sleep marks: small z's drifting up and fading."""
    for k in range(3):
        age = ((t + k * 0.6) % 1.8) / 1.8
        c = p + V(0.30 * S * age + 0.12 * S * k, -0.9 * S * age)
        s = (0.07 + 0.07 * age) * S
        cv.stroke([c + V(-s, -s), c + V(s, -s), c + V(-s, s), c + V(s, s)], WHITE, 4.0,
                  alpha=alpha * math.sin(age * math.pi), wobble=0.0)


def ringing(cv, c, s, t, alpha=1.0):
    """An alarm's ringing marks, both sides."""
    for sd in (-1, 1):
        for k in range(3):
            a = (-0.6 + 0.6 * k) if sd > 0 else (math.pi + 0.6 - 0.6 * k)
            u = V(math.cos(a + 0.10 * math.sin(t * 40)), math.sin(a + 0.10 * math.sin(t * 40)))
            cv.stroke([c + u * s * 1.0, c + u * s * 1.4], WHITE, 4.5, alpha=alpha, wobble=0.0)


def mug_at(cv, base, s, ang=0.0):
    """A mug standing on its base point, turned by ang about it."""
    def Q(x, y):
        return base + rot(V(x * s, y * s), ang)
    cv.part(tube([Q(0.17, -0.32), Q(0.27, -0.24), Q(0.16, -0.12)], [0.035 * s] * 3), hexc("#BDB8AE"), 4)
    cv.part([Q(-0.17, -0.42), Q(0.17, -0.42), Q(0.15, 0.0), Q(-0.15, 0.0)], hexc("#BDB8AE"), 5)
    m = Q(0, -0.42)
    cv.part(ell(m[0], m[1], 0.17 * s, 0.045 * s, 32, ang), hexc("#3A2A22"), 4)


def paper_at(cv, c, w, h, ang):
    pts = [c + rot(V(x, y), ang) for x, y in ((-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2))]
    cv.part(pts, hexc("#E6E1D4"), 3.5)
    for k in range(3):
        y = -h / 2 + h * (0.28 + 0.2 * k)
        cv.stroke([c + rot(V(-w * 0.35, y), ang), c + rot(V(w * 0.30, y), ang)], hexc("#9E988A"), 2.0, wobble=0.0)


def shadow_head(cv, c, r, alpha, eyes_open=0.5):
    """The habit, at his shoulder: a black head in the dark, red eyes (as in the fight)."""
    if alpha <= 0.01:
        return
    cv.glow(c[0], c[1], 1.5 * r, hexc("#4A0C14"), 0.45 * alpha, ry=1.2 * r)
    cv.fill(ell(c[0], c[1], r, r, 60), hexc("#050608"), alpha)
    cv.stroke(ell(c[0], c[1], r * 0.94, r * 0.94, 40, a0=-math.pi * 0.45, a1=math.pi * 0.15), hexc("#8E1A22"), 4.0,
              alpha=alpha, taper=0.35, wobble=0.0)
    for sd in (-1, 1):
        e = R.eye_shape(c[0] + sd * 0.33 * r, c[1] + 0.20 * r, 0.17 * r, 0.10 * r, eyes_open, 0.6, -sd)
        cv.glow(c[0] + sd * 0.33 * r, c[1] + 0.20 * r, 0.35 * r, hexc("#B0140C"), 0.6 * alpha, ry=0.2 * r)
        cv.fill(e, hexc("#FF4A3D"), alpha)


# --- 7. the urge: unable to stop it (the habit's pull, a struggle he loses, the streak lost) -----------------------------


LEAD = dict(hood=hexc("#A33A2B"), hood_d=hexc("#7A281D"), hood_l=hexc("#C2543F"), hood_p=hexc("#933425"))   # brick red
MUST = dict(hood=hexc("#B38A2C"), hood_d=hexc("#86661C"), hood_l=hexc("#D0A646"), hood_p=hexc("#A27C25"))   # mustard
PURP = dict(hood=hexc("#5F4C89"), hood_d=hexc("#463867"), hood_l=hexc("#7A66A6"), hood_p=hexc("#56447C"))   # purple
BOOK_COLS = [(hexc("#C2412F"), hexc("#8A2B1E")), (hexc("#2F62A8"), hexc("#1F4377")), (hexc("#E3A52E"), hexc("#A87414"))]
BOOKS = [((-0.14, 0.04), -0.20, 0.78, 1.00), ((0.04, -0.06), 0.04, 0.74, 0.96), ((0.17, 0.10), 0.18, 0.70, 0.88)]
CEIL = hexc("#DCE6EE")


def walk_steps(x0, x1, t0, t1, S, hw, lead, stride=1.35):
    """A walk from standing (pelvis at x0) to standing at x1 between t0 and t1, as steps (foot, lift time, land time,
    from x, to x): a half step to start, full ones, then a half step that brings the feet together."""
    D = x1 - x0
    m = max(1, int(round(abs(D) / (stride * S))))
    s, n = D / m, m + 1
    d = (t1 - t0) / n
    done, out, side = {-1: 0.0, 1: 0.0}, [], lead
    for j in range(1, n + 1):
        goal = min(j, m) * s
        out.append((side, t0 + (j - 1) * d, t0 + (j - 0.12) * d, x0 + done[side] + side * hw, x0 + goal + side * hw))
        done[side] = goal
        side = -side
    return out


class Walker:
    """Someone who stands and walks: each foot stays planted between its steps (it never slides), the pelvis rides
    between the feet (lowest when they are apart), the arms swing against the legs."""

    def __init__(self, x, S, ground, turn, walks, lift=0.20):
        self.S, self.ya, self.x0, self.lift = S, ground - 0.36 * S, x, lift
        self.hw = 0.40 * math.cos(abs(turn) * 0.62) * S
        self.steps = []
        for x0, x1, t0, t1, lead in walks:
            self.steps += walk_steps(x0, x1, t0, t1, S, self.hw, lead)

    def at(self, t):
        S, feet, tilts, moving, dr = self.S, [], [], 0.0, 0.0
        for side in (-1, 1):
            x, h, tl = self.x0 + side * self.hw, 0.0, 0.0
            for sd, a, b, xa, xb in self.steps:
                if sd != side or t < a:
                    continue
                if t >= b:
                    x = xb
                    continue
                u = (t - a) / (b - a)
                x = xa + (xb - xa) * ease(u)
                h = self.lift * S * math.sin(math.pi * u) * min(1.0, abs(xb - xa) / S)
                dr = math.copysign(1.0, xb - xa)
                tl = 0.30 * dr * math.sin(2 * math.pi * u)
                moving = max(moving, math.sin(math.pi * u))
            feet.append(V(x, self.ya - h))
            tilts.append(tl)
        px = (feet[0][0] + feet[1][0]) / 2 + dr * 0.05 * S * moving
        py = self.ya - 1.90 * S
        for i, side in enumerate((-1, 1)):
            dx = feet[i][0] - (px + side * self.hw)
            py = max(py, feet[i][1] - math.sqrt(max(0.0, (1.93 * S) ** 2 - dx * dx)))
        return dict(feet=feet, foot_rot=tilts, x=px, y=py)

    def swing(self, t, sh, dirn, amp=0.34):
        """His hands, swinging against his legs as he walks (dirn: the way he walks)."""
        w, out = self.at(t), []
        for i, side in enumerate((-1, 1)):
            rel = clamp((w["feet"][i][0] - (w["x"] + side * self.hw)) * dirn / (0.7 * self.S), -1.0, 1.0)
            a = -amp * rel
            out.append(sh[i] + V(dirn * math.sin(a) * 1.74 * self.S + side * 0.12 * self.S, math.cos(a) * 1.74 * self.S))
        return out


def book_cover(cv, c, w, h, ang, cols, lw=4.5):
    """A book seen from the front (its cover, its pages' edge showing behind), turned by ang."""
    pages = rrect(c + rot(V(0.07 * w, 0.05 * h), ang), w * 0.96, h * 0.97, 0.04 * min(w, h) + 1, ang)
    cv.part(pages, hexc("#EDE6D3"), lw * 0.9)
    body = rrect(c, w, h, 0.05 * min(w, h) + 1, ang)
    cv.fill(body, cols[0])
    cv.clipped(body, [c + rot(V(x, y), ang) for x, y in ((-w / 2, -h / 2), (-w / 2 + 0.17 * w, -h / 2),
                                                            (-w / 2 + 0.17 * w, h / 2), (-w / 2, h / 2))], cols[1])
    cv.fill([c + rot(V(x, y), ang) for x, y in ((-0.16 * w, -0.30 * h), (0.32 * w, -0.30 * h), (0.32 * w, -0.13 * h),
                                                 (-0.16 * w, -0.13 * h))], hexc("#EFE9DA"), 0.9)
    cv.stroke(body, INK, lw, closed=True, wobble=0.04)


def book_flat(cv, c, w, d, th, skew, cols):
    """A book lying on the floor: its cover seen low (a squashed quad) over its pages' edge."""
    x, y = c
    side = [(x - w / 2, y), (x + w / 2, y), (x + w / 2, y + th), (x - w / 2, y + th)]
    cv.fill(side, hexc("#E9E2D0"))
    cv.stroke([(x - w / 2 + 5, y + th * 0.5), (x + w / 2 - 5, y + th * 0.5)], hexc("#B7AE98"), 2.0, wobble=0.0)
    cv.stroke(side, INK, 4, closed=True, wobble=0.0)
    top = [(x - w / 2 + skew, y - d), (x + w / 2 + skew, y - d), (x + w / 2, y), (x - w / 2, y)]
    cv.fill(top, cols[0])
    cv.fill([top[0], (top[0][0] + 0.17 * w, top[0][1]), (top[3][0] + 0.17 * w, top[3][1]), top[3]], cols[1])
    cv.stroke(top, INK, 4, closed=True, wobble=0.0)


def paper_fly(cv, c, w, h, ang, flip):
    """A lined sheet in the air (flip: how much of its face shows as it turns over)."""
    pts = [c + rot(V(x * flip, y), ang) for x, y in ((-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2))]
    cv.part(pts, hexc("#EEE9DC"), 3.0)
    for k in range(4):
        yy = -h / 2 + h * (0.24 + 0.17 * k)
        cv.stroke([c + rot(V(-w * 0.36 * flip, yy), ang), c + rot(V(w * 0.30 * flip, yy), ang)], hexc("#9FB6CF"), 1.8,
                  wobble=0.0)


def paper_flat(cv, c, w, d, skew):
    x, y = c
    cv.part([(x - w / 2 + skew, y - d), (x + w / 2 + skew, y - d), (x + w / 2, y), (x - w / 2, y)], hexc("#E6E0D2"), 3.0)


