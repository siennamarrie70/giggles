"""
Close-ups of objects (onehabit_words.OBJECTS), alone and big, with the script's own words and numbers on them (your script
writer's prompt, 2026-12-02: phones, clocks, calendars, scales, bank apps, notifications...), in the clips' style.

spec: {"kind" (OBJECTS), "show" (a phone's: PHONE), "text" (its words; "|" between a list's rows), "label", "from" (a number it
counts from, to the one in its text), "n" (how many: tally marks, plates, crosses...), "thing" (what's counted or ordered),
"good" (the new life: its light and colours), "cracked"}. Composed in the middle 560 px of the clips' frame, so it fills a
phone's narrow picture too.

    close(spec, t, seconds) -> the picture at the clips' frame, twice the size (BGR)
"""

import math
import re
from functools import lru_cache

import numpy as np
from PIL import Image, ImageDraw, ImageFont

import onehabit_fx as F
import onehabit_objects as OB
import onehabit_rig as R
from onehabit_rig import INK, V, catmull, ell, hexc, rot, tube

W, H, SS = F.W, F.H, F.SS
SD = (-1, 1)
PHONE = ("message", "notification", "balance", "screen_time", "comments", "order", "delete", "invitations", "counter", "calls")
RED, GREEN, PAPER = "#E0312B", "#3FA34D", hexc("#EEE9DC")


@lru_cache(maxsize=256)
def _sprite(text: str, px: int, col: str, weight: int):
    font = ImageFont.truetype(str(R.FONT), px)
    try:
        font.set_variation_by_axes([weight])
    except Exception:
        pass
    img = Image.new("RGBA", (max(2, int(font.getlength(text)) + px // 2), int(px * 1.4)), (0, 0, 0, 0))
    ImageDraw.Draw(img).text((px // 4, int(px * 0.10)), text, font=font, fill=tuple(int(col[i:i + 2], 16) for i in (1, 3, 5)))
    return np.asarray(img)


def write(cv, text, x, y, px, col="#16181C", weight=700, at="c", alpha=1.0, most=None):
    """Words on an object (x, y: their middle, or their left with at "l"), no wider than `most`."""
    text = str(text or "")
    if not text:
        return
    spr = _sprite(text, int(px * SS), col, weight)
    if most and spr.shape[1] / SS > most:
        spr = _sprite(text, max(8, int(px * SS * most * SS / spr.shape[1])), col, weight)
    h, w = spr.shape[:2]
    x0 = int(x * SS - (w / 2 if at == "c" else 0))
    y0 = int(y * SS - h / 2)
    X0, Y0, X1, Y1 = max(0, x0), max(0, y0), min(cv.img.shape[1], x0 + w), min(cv.img.shape[0], y0 + h)
    if X1 <= X0 or Y1 <= Y0:
        return
    part = spr[Y0 - y0:Y1 - y0, X0 - x0:X1 - x0].astype(np.float32)
    a = part[..., 3:4] / 255.0 * alpha
    roi = cv.img[Y0:Y1, X0:X1]
    roi[:] = (roi.astype(np.float32) * (1 - a) + part[..., [2, 1, 0]] * a).astype(np.uint8)


def wrapped(text, most):
    rows, cur = [], ""
    for w in str(text or "").split():
        if cur and len(cur) + 1 + len(w) > most:
            rows.append(cur)
            cur = w
        else:
            cur = f"{cur} {w}".strip()
    return rows + ([cur] if cur else [])


def counted(spec, t, seconds):
    """Its words, the number in them counting from spec["from"] over the shot."""
    text = str(spec.get("text") or "")
    m = re.search(r"\d[\d,]*(?:\.\d+)?", text)
    if spec.get("from") is None or not m:
        return text
    to, u = float(m[0].replace(",", "")), F.ease(R.clamp((t - 0.35) / max(0.6, 0.62 * seconds)), "out")
    v = float(spec["from"]) + (to - float(spec["from"])) * u
    dec = len(m[0].split(".")[1]) if "." in m[0] else 0
    return text[:m.start()] + f"{v:,.{dec}f}" + text[m.end():]


def _surface(spec, base):
    good = bool(spec.get("good"))
    cols = {"wood": ("#C9A67A", "#7E6040") if good else ("#3A2C20", "#1B140E"),
            "wall": ("#D9C9AE", "#A48E6C") if good else ("#27313E", "#12171E"),
            "dark": ("#5E7A94", "#2E4358") if good else ("#1A222D", "#0A0D12"),
            "steel": ("#9AACBC", "#5C7084") if good else ("#3A4552", "#1A2129")}[base]
    cv = R.Canvas(W, H, SS, R.gradient(W, H, hexc(cols[0]), hexc(cols[1]), SS), 1.0)
    if base == "wood":
        for k in range(7):
            y = H * (0.04 + 0.15 * k)
            cv.stroke(catmull([(0, y), (W * 0.3, y + 10), (W * 0.65, y - 8), (W, y + 6)], n=8),
                      hexc("#A98860") if good else hexc("#2A1F16"), 4, wobble=0.0)
    cv.light([(W * 0.40, -20), (W * 0.60, -20), (W * 0.72, H), (W * 0.28, H)], hexc("#FFD9A0") if good else hexc("#3D6E9E"),
             0.20 if good else 0.10, 70)
    return cv


def _thumb(cv, tip, S=150.0):
    """His thumb over a screen, his sleeve below."""
    tip = np.asarray(tip, float)
    base = tip + V(0.95, 1.55) * S
    cv.part(tube([base + V(0.15, 0.25) * S, base + V(0.75, 1.5) * S], [0.62 * S, 0.80 * S]), R.TEAL, 7)
    shp = tube([base + V(0.1, 0.2) * S, tip + V(0.42, 0.72) * S, tip], [0.46 * S, 0.30 * S, 0.20 * S])
    cv.fill(shp, R.HEAD)
    cv.stroke(shp, R.HAND_EDGE, 6, closed=True)


def _o_phone(cv, spec, t, seconds):
    show = spec.get("show") if spec.get("show") in PHONE else "message"
    text, label, good = counted(spec, t, seconds), str(spec.get("label") or ""), bool(spec.get("good"))
    shakes = show in ("message", "notification", "calls", "invitations")
    cx = W / 2 + (math.sin(t * 70) * 5 * max(0.0, 1 - abs((t % 1.9) - 0.35) / 0.3) if shakes else 0.0)
    cy, w, h = H * 0.50, 236.0, 470.0
    cv.glow(cx, cy, 560, hexc("#C98A3A") if good else hexc("#2C6E92"), 0.45, ry=520)
    body = F.rrect((cx, cy), 2 * w, 2 * h, 46)
    cv.part(body, hexc("#0E1014"), 8)
    light = show in ("message", "comments", "invitations", "order")
    cv.fill(F.rrect((cx, cy), 2 * w - 34, 2 * h - 40, 32), hexc("#EEF2F5") if light else hexc("#131820"))
    ink, soft = ("#16181C", "#8A9099") if light else ("#F2F5F7", "#8FA0B0")
    L, T = cx - w + 50, cy - h + 120
    if show == "message":
        write(cv, label, cx, T, 34, ink, 800, most=360)
        rows, y = wrapped(text, 17), T + 70
        bh, pop = 30 + 46 * len(rows), F.ease((t - 0.25) / 0.2, "out")
        if pop > 0:
            cv.part(F.rrect((cx - 6, y + bh / 2), (2 * w - 90) * (0.7 + 0.3 * pop), bh, 26), hexc("#D3D9DE"), 4)
            for k, r in enumerate(rows):
                write(cv, r, L + 10, y + 38 + 46 * k, 36, "#16181C", 600, "l", pop, 370)
    elif show == "notification":
        y = T + 40 - 60 * (1 - F.ease((t - 0.2) / 0.25, "out"))
        cv.part(F.rrect((cx, y + 70), 2 * w - 70, 200, 30), hexc("#2A3340"), 4)
        cv.fill(ell(L + 24, y + 16, 18, 18, 20), hexc("#F5A623") if good else hexc(RED))
        write(cv, label, L + 56, y + 16, 28, "#C9D2DA", 700, "l", 1, 300)
        for k, r in enumerate(wrapped(text, 20)[:3]):
            write(cv, r, L - 2, y + 66 + 42 * k, 33, "#FFFFFF", 700, "l", 1, 380)
    elif show in ("balance", "counter"):
        write(cv, label or ("BALANCE" if show == "balance" else "TOTAL"), cx, cy - 170, 34, soft, 700, most=380)
        write(cv, text, cx, cy - 80, 96, (GREEN if good else RED) if show == "balance" else "#FFD21F" if good else "#FFFFFF", 800,
              most=400)
        u = F.ease(R.clamp((t - 0.3) / max(0.6, 0.6 * seconds)), "out")
        pts = [V(cx - 180 + 45 * k, cy + 250 - (210 * u * (k / 8) ** 1.6 if good else 190 * (1 - (k / 8) ** 0.7)) +
                 10 * math.sin(k * 2.1)) for k in range(9)]
        cv.stroke(catmull(pts, n=6), hexc(GREEN if good else RED), 9, wobble=0.0)
    elif show == "screen_time":
        write(cv, label or "SCREEN TIME", cx, cy - 240, 34, soft, 700, most=380)
        write(cv, text, cx, cy - 160, 88, "#FFFFFF", 800, most=400)
        for k in range(7):
            v = (0.55, 0.62, 0.70, 0.66, 0.84, 0.93, 1.0)[k] if not good else 1.0 - 0.13 * k
            x, g = cx - 180 + 60 * k, F.ease((t - 0.2 - 0.06 * k) / 0.3, "out")
            cv.part([(x - 20, cy + 240 - 270 * v * g), (x + 20, cy + 240 - 270 * v * g), (x + 20, cy + 240), (x - 20, cy + 240)],
                    hexc(GREEN if good else RED), 3)
    elif show == "comments":
        write(cv, label or "Comments", cx, T, 34, ink, 800, most=360)
        for k, r in enumerate([r.strip() for r in str(spec.get("text") or "").split("|") if r.strip()][:4]):
            pop = F.ease((t - 0.25 - 0.45 * k) / 0.2, "out")
            if pop > 0:
                y = T + 90 + 150 * k
                cv.part(ell(L + 16, y, 26, 26, 24), hexc(("#A33A2B", "#5F4C89", "#B38A2C", "#3F6FA8")[k % 4]), 3)
                for j, rr in enumerate(wrapped(r, 17)[:2]):
                    write(cv, rr, L + 56, y - 14 + 38 * j, 32, "#16181C", 600, "l", pop, 320)
    elif show == "order":
        write(cv, label, cx, T, 34, ink, 800, most=360)
        OB.hold(cv, spec.get("thing") if spec.get("thing") in OB.HOLD else "burger", (cx, cy - 60), 480)
        cv.part(F.rrect((cx, cy + 290), 360, 96, 30), hexc("#C2412F"), 5)
        write(cv, text or "ORDER", cx, cy + 288, 42, "#FFFFFF", 800, most=320)
        _thumb(cv, (cx + 70, cy + 285 + 26 * (0.5 + 0.5 * math.sin(t * 2.4))))
    elif show == "delete":
        gone = F.ease((t - 0.45 * seconds) / 0.25, "in")
        for k in range(12):
            x, y, s = cx - 140 + 140 * (k % 3), cy - 250 + 140 * (k // 3), 1.0 if k != 4 else 1 - gone
            if s > 0.03:
                cv.part(F.rrect((x, y), 96 * s, 96 * s, 22 * s, math.sin(t * 22 + k) * 0.05),
                        hexc(("#A33A2B", "#5F4C89", "#B38A2C", "#3F6FA8", RED, "#2F6048", "#C46A2C")[k % 7]), 4)
                cv.part(ell(x - 44 * s, y - 44 * s, 17 * s, 17 * s, 18), hexc("#D9DCE3"), 3)
        write(cv, text, cx, cy + 350, 36, "#FFFFFF", 700, most=380)
        _thumb(cv, (cx + 14 + 60 * gone, cy - 92 + 50 * gone + 5 * math.sin(t * 40) * (1 - gone)))
    elif show == "invitations":
        write(cv, label or "Invitations", cx, T, 34, ink, 800, most=360)
        for k in range(5):
            pop = F.ease((t - 0.2 - 0.22 * k) / 0.2, "out")
            if pop > 0:
                y = T + 100 + 130 * k
                cv.part(F.rrect((cx, y), 380 * (0.8 + 0.2 * pop), 108, 24), hexc("#1B1E24") if k % 2 else hexc("#2A2118"), 4)
                cv.fill(ell(L + 44, y, 24, 24, 24), hexc("#E3C46A"))
                write(cv, text if k == 0 else ("VIP", "Tonight", "Rooftop", "Private")[k - 1], cx + 24, y, 33, "#F5E7C0", 700,
                      most=280)
    else:   # calls
        write(cv, text or "Missed calls", cx, T + 10, 40, "#FF6A5E", 800, most=380)
        for k in range(5):
            y = T + 110 + 110 * k
            cv.stroke([(L + 6, y + 10), (L + 30, y - 12), (L + 30, y + 2)], hexc("#FF6A5E"), 6, wobble=0.0)
            write(cv, label or "Mom", L + 64, y, 36, "#F2F5F7", 700, "l", 1, 300)
    cv.stroke(body, INK, 8, closed=True)
    if spec.get("cracked"):
        rng, at = np.random.default_rng(9), V(cx + 110, cy - 260)
        for k in range(9):
            a, p, pts = k / 9 * 6.283 + rng.uniform(-0.2, 0.2), at, [at]
            for _ in range(4):
                a += rng.uniform(-0.3, 0.3)
                p = p + V(math.cos(a), math.sin(a)) * rng.uniform(40, 110)
                p = V(np.clip(p[0], cx - w + 18, cx + w - 18), np.clip(p[1], cy - h + 20, cy + h - 20))
                pts.append(p)
            cv.stroke(np.array(pts), hexc("#C8D2DA"), 2.6, alpha=0.65, wobble=0.0)


def _o_clock(cv, spec, t, seconds):
    ring = not spec.get("good") and spec.get("rings", True)
    text = str(spec.get("text") or "6:00")
    s = 400 if len(text) < 5 else 340
    R.clock(cv, W / 2 - 0.62 * s * (1 if len(text) < 5 else 1.2) + (4 * math.sin(t * 70) if ring else 0), H * 0.38, s, text)
    if ring:
        F.ringing(cv, V(W / 2, H * 0.48), 270, t)


def _o_calendar(cv, spec, t, seconds):
    x0, y0, x1, y1 = W / 2 - 270, H * 0.12, W / 2 + 270, H * 0.88
    cv.part([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], hexc("#E6E1D4"), 7)
    cv.part([(x0, y0), (x1, y0), (x1, y0 + 130), (x0, y0 + 130)], hexc("#A33A2B"), 6)
    write(cv, spec.get("text"), W / 2, y0 + 62, 60, "#FFFFFF", 800, most=470)
    n = int(spec.get("n") or 12)
    for k in range(30):
        x, y = x0 + 36 + 80 * (k % 6), y0 + 190 + 106 * (k // 6)
        cv.stroke([(x, y - 34), (x + 68, y - 34), (x + 68, y + 48), (x, y + 48)], hexc("#B7AE98"), 3, closed=True, wobble=0.0)
        write(cv, k + 1, x + 18, y - 16, 22, "#8A8478", 600)
        u = 1.0 if k < n - 1 else R.clamp((t - 0.5) / 0.4) if k == n - 1 else 0.0
        if u > 0:
            c = V(x + 36, y + 10)
            cv.stroke([c + V(-24, -24), c + V(-24, -24) + V(48, 48) * min(1, 2 * u)], hexc(RED), 10)
            if u > 0.5:
                cv.stroke([c + V(24, -24), c + V(24, -24) + V(-48, 48) * (2 * u - 1)], hexc(RED), 10)


def _o_scale(cv, spec, t, seconds):
    c, good = V(W / 2, H * 0.56), bool(spec.get("good"))
    cv.part(F.rrect(c, 560, 560, 60), hexc("#D9DEE2") if good else hexc("#8E979C"), 8)
    cv.part(F.rrect(c + V(0, -170), 320, 130, 24), hexc("#10161A"), 6)
    write(cv, counted(spec, t, seconds), c[0], c[1] - 172, 76, "#8FF0B0" if good else "#FF6A5E", 800, most=290)
    for sd in SD:
        cv.part(catmull([c + V(sd * 130 + x, y) for x, y in ((-64, 190), (-70, 20), (-30, -70), (34, -60), (66, 30), (58, 190))],
                        closed=True, n=6), R.SHOE, 7)
        cv.part(tube([c + V(sd * 130, 190), c + V(sd * 134, 420)], [64, 70]), R.PANTS, 7)


def _o_tally(cv, spec, t, seconds):
    n = int(spec.get("n") or 23)
    write(cv, spec.get("text"), W / 2, H * 0.12, 64, "#E9E4D6", 800, most=520)
    rows = max(1, math.ceil(n / 15))
    h = min(150, 720 / rows)
    for k in range(n):
        g, j = k // 5, k % 5
        x, y = W / 2 - 248 + 186 * (g % 3), H * 0.22 + h * (g // 3)
        u = 1.0 if k < n - 1 else R.clamp((t - 0.6) / 0.35)
        if u > 0:
            p, q = (V(x + 32 * j, y), V(x + 32 * j + 4, y + 0.66 * h)) if j < 4 else (V(x - 16, y + 0.54 * h), V(x + 126, y + 0.10 * h))
            cv.stroke([p, p + (q - p) * u], hexc("#E9E4D6"), 11, seed=k)


def _o_notebook(cv, spec, t, seconds):
    x0, y0 = W / 2 - 270, H * 0.08
    cv.part([(x0, y0), (x0 + 540, y0), (x0 + 540, H * 0.94), (x0, H * 0.94)], PAPER, 7)
    for k in range(13):
        cv.stroke([(x0 + 12, y0 + 110 + 62 * k), (x0 + 528, y0 + 110 + 62 * k)], hexc("#B9C9D8"), 2.5, wobble=0.0)
    cv.stroke([(x0 + 70, y0), (x0 + 70, H * 0.94)], hexc("#D98A8A"), 3, wobble=0.0)
    for k, r in enumerate([r.strip() for r in str(spec.get("text") or "").split("|") if r.strip()][:6]):
        y, u = y0 + 150 + 124 * k, R.clamp((t - 0.3 - 0.35 * k) / 0.45)
        write(cv, r.lstrip("+-").strip(), x0 + 140, y, 46, "#1C2A44", 700, "l", min(1, u * 2), 380)
        cv.stroke([(x0 + 88, y - 18), (x0 + 124, y - 18), (x0 + 124, y + 18), (x0 + 88, y + 18)], hexc("#3A3F48"), 5, closed=True,
                  wobble=0.0)
        if r.startswith("+") and u > 0.5:
            cv.stroke([(x0 + 92, y), (x0 + 104, y + 14), (x0 + 134, y - 26)], hexc(GREEN), 10)


def _o_laptop(cv, spec, t, seconds):
    good = bool(spec.get("good"))
    x0, y0, x1, y1 = W / 2 - 280, H * 0.16, W / 2 + 280, H * 0.64
    cv.glow(W / 2, H * 0.40, 560, hexc("#2C6E92"), 0.4)
    cv.part([(x0 - 22, y0 - 22), (x1 + 22, y0 - 22), (x1 + 22, y1 + 22), (x0 - 22, y1 + 22)], hexc("#2A2E35"), 8)
    cv.fill([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], hexc("#0F1720"))
    cv.part([(x0 - 22, y1 + 22), (x1 + 22, y1 + 22), (x1 + 90, H * 0.86), (x0 - 90, H * 0.86)], hexc("#3A4048"), 8)
    for r in range(4):
        cv.stroke([(x0 - 10 - 12 * r, y1 + 46 + 38 * r), (x1 + 10 + 12 * r, y1 + 46 + 38 * r)], hexc("#1B1F25"), 20, wobble=0.0)
    write(cv, spec.get("label"), W / 2, y0 + 48, 38, "#8FA0B0", 700, most=520)
    write(cv, counted(spec, t, seconds), W / 2, y0 + 130, 84, "#8FF0B0" if good else "#FF6A5E", 800, most=520)
    u = F.ease(R.clamp((t - 0.2) / max(0.6, 0.7 * seconds)), "out")
    pts = [V(x0 + 40 + (x1 - x0 - 80) * k / 11, y1 - 40 - 190 * ((k / 11) ** 1.7 if good else 1 - (k / 11) ** 0.8)
             + 12 * math.sin(k * 2.3)) for k in range(12)]
    cv.stroke(catmull(pts[:max(2, int(len(pts) * u))], n=6), hexc(GREEN if good else RED), 10, wobble=0.0)


def _o_barbell(cv, spec, t, seconds):
    n, y = int(spec.get("n") or 2), H * 0.50
    cv.stroke([(-10, y), (W + 10, y)], INK, 34, wobble=0.0)
    cv.stroke([(-10, y), (W + 10, y)], R.METAL, 24, wobble=0.0)
    for k in range(n):
        u = 1.0 if k < n - 1 else F.ease((t - 0.35) / 0.35, "out")
        x, h = W / 2 - 150 + 62 * k + 420 * (1 - u), 300 - 26 * min(k, 5)
        cv.part(F.rrect((x, y), 52, 2 * h, 18), R.PLATE, 8)
        cv.stroke([(x - 10, y - h * 0.8), (x - 10, y + h * 0.8)], R.PLATE_L, 5, wobble=0.0)
    write(cv, spec.get("text"), W / 2, H * 0.12, 72, "#16181C" if spec.get("good") else "#E9E4D6", 800, most=520)


def _o_belt(cv, spec, t, seconds):
    n, y = int(spec.get("n") or 2), H * 0.50
    cv.part([(-10, y - 90), (W + 10, y - 90), (W + 10, y + 90), (-10, y + 90)], hexc("#4A2E1E"), 8)
    for dy in (-66, 66):
        cv.stroke([(-10, y + dy), (W + 10, y + dy)], hexc("#6E4830"), 4, wobble=0.0)
    for k in range(7):
        cv.part(ell(W / 2 - 60 + 78 * k, y, 14, 14, 20), hexc("#1B110B"), 3)
    x = W / 2 - 150 + 78 * (n - 1 + F.ease((t - 0.5) / 0.5, "out"))
    box = [(x - 70, y - 130), (x + 80, y - 130), (x + 80, y + 130), (x - 70, y + 130)]
    cv.stroke(box, INK, 40, closed=True, wobble=0.0)
    cv.stroke(box, hexc("#C9B27A"), 28, closed=True, wobble=0.0)
    cv.stroke([(x - 70, y), (x + 96, y)], hexc("#C9B27A"), 20, wobble=0.0)
    write(cv, spec.get("text"), W / 2, H * 0.16, 64, "#E9E4D6", 800, most=520)


def _o_jar(cv, spec, t, seconds):
    c, rng = V(W / 2, H * 0.54), np.random.default_rng(3)
    u = R.clamp(float(spec.get("n") or 3) / 10) * (0.75 + 0.25 * F.ease((t - 0.4) / 0.8, "out"))
    cv.fill(F.rrect(c, 430, 640, 60), hexc("#9FB4C4"), 0.25)
    top = c[1] + 300 - 580 * u
    for k in range(int(150 * u)):
        cv.part(ell(c[0] + rng.uniform(-185, 185), rng.uniform(top, c[1] + 296), 30, 15, 20, rng.uniform(-0.5, 0.5)),
                hexc("#E3B23A") if k % 4 else hexc("#C9C3B6"), 3)
    for k in range(int(6 * u)):
        OB.money(cv, (c[0] + rng.uniform(-120, 120), top + rng.uniform(10, 120)), 170, rng.uniform(-0.8, 0.8))
    a = t - 0.45
    if 0 <= a < 0.6:
        cv.part(ell(c[0] + 10, c[1] - 420 + 900 * a * a, 30, 24, 20, 6 * a), hexc("#E3B23A"), 4)
    cv.stroke(F.rrect(c, 430, 640, 60), hexc("#C9D6DE"), 10, closed=True, wobble=0.0)
    cv.part(F.rrect(c + V(0, -345), 330, 70, 18), hexc("#8E979C"), 7)
    cv.part(F.rrect(c + V(0, 60), 300, 110, 12), PAPER, 5)
    write(cv, counted(spec, t, seconds) or "SAVINGS", c[0], c[1] + 58, 52, "#16181C", 800, most=270)


def _o_bill(cv, spec, t, seconds):
    good, c = bool(spec.get("good")), V(W / 2, H * 0.52)
    cv.part([c + rot(V(x, y), -0.04) for x, y in ((-260, -400), (260, -400), (260, 400), (-260, 400))], hexc("#EDE8DB"), 7)
    for k in range(6):
        cv.stroke([c + rot(V(-200, -40 + 60 * k), -0.04), c + rot(V(200 - 60 * (k % 3), -40 + 60 * k), -0.04)], hexc("#B4AD9E"), 7,
                  wobble=0.0)
    for k, r in enumerate(wrapped(spec.get("text") or "FINAL NOTICE", 12)[:3]):
        write(cv, r, c[0] - 8, c[1] - 300 + 84 * k, 74, "#16181C" if good else RED, 800, most=470)
    u = F.ease((t - 0.5) / 0.14, "in") if good else 0.0
    if u > 0:   # stamped
        s = 1.5 - 0.5 * u
        cv.stroke(F.rrect(c + V(20, 150), 360 * s, 150 * s, 20, -0.22), hexc(GREEN), 14, closed=True, wobble=0.08)
        write(cv, "PAID", c[0] + 20, c[1] + 148, 104 * s, GREEN, 800, alpha=u)


def _o_fridge(cv, spec, t, seconds):
    good = bool(spec.get("good")) or spec.get("show") == "meals"
    x0, x1 = W / 2 - 290, W / 2 + 290
    cv.part([(x0, 20), (x1, 20), (x1, H - 20), (x0, H - 20)], hexc("#DDE6EA"), 9)
    cv.glow(W / 2, H * 0.45, 620, hexc("#CFE6F2"), 0.40)
    for k in range(4):
        y = 250 + 250 * k
        cv.part([(x0 + 18, y), (x1 - 18, y), (x1 - 18, y + 18), (x0 + 18, y + 18)], hexc("#A9BCC6"), 5)
        for j in range((3 if good else 5) if k < 3 else 0):
            if good:
                for up in (42, 108):
                    OB.meal(cv, (W / 2 - 185 + 185 * j, y - up), 220)
            else:
                (OB.can if (j + k) % 2 else OB.bottle)(cv, (W / 2 - 220 + 110 * j, y - 85), 230)
    op = F.ease((t - 0.1) / 0.5, "out")
    if op < 0.98:
        xd = x0 + (x1 - x0) * op
        cv.part([(xd, 20), (x1, 20), (x1, H - 20), (xd, H - 20)], hexc("#8E9AA2"), 9)
    write(cv, spec.get("text"), W / 2, 70, 46, "#16181C", 800, most=520)


def _o_pile(cv, spec, t, seconds):
    n, thing, rng = int(spec.get("n") or 14), spec.get("thing") if spec.get("thing") in OB.HOLD else "can", np.random.default_rng(6)
    for k in range(min(n, 40)):
        x, y = W / 2 - 235 + 78 * (k % 7) + rng.uniform(-14, 14), H * 0.86 - 120 * (k // 7) + rng.uniform(-12, 12)
        u = F.ease((t - 0.06 * k) / 0.25, "out")
        if u > 0:
            OB.hold(cv, thing, (x, y - 200 * (1 - u)), 235, rng.uniform(-0.5, 0.5))
    write(cv, counted({**spec, "text": spec.get("text") or str(n), "from": spec.get("from", 0)}, t, seconds), W / 2, H * 0.14, 92,
          "#8FF0B0" if spec.get("good") else "#FF6A5E", 800, most=520)


def _o_photo(cv, spec, t, seconds):
    c, good = V(W / 2, H * 0.50), bool(spec.get("good"))
    cv.part([c + rot(V(x, y), 0.03) for x, y in ((-270, -370), (270, -370), (270, 400), (-270, 400))], PAPER, 7)
    F.vgrad(cv, c[0] - 236, c[1] - 336, c[0] + 236, c[1] + 240, hexc("#F3C890") if good else hexc("#5E7A94"),
            hexc("#B98A52") if good else hexc("#2E3F52"), 16)
    before = cv.img.copy()
    R.draw_character(cv, dict(x=c[0], y=c[1] + 620, S=118, seed=3, lw=7.0, build="fit" if good else "normal",
                              slump=0.0 if good else 0.45, expr="normal" if good else "tired", rim=[]))
    x0, y0, x1, y1 = (int(v * SS) for v in (c[0] - 236, c[1] - 336, c[0] + 236, c[1] + 240))
    now = cv.img[y0:y1, x0:x1].copy()
    cv.img[:] = before
    cv.img[y0:y1, x0:x1] = now
    write(cv, spec.get("text"), c[0], c[1] + 315, 50, "#16181C", 700, most=460)


def _o_keys(cv, spec, t, seconds):
    OB.keys(cv, (W / 2, H * 0.36), 900, 0.10 * math.sin(t * 3.2))
    cv.part(F.rrect((W / 2, H * 0.20), 300, 120, 26), hexc("#2A2118") if spec.get("good") else hexc("#A33A2B"), 7)
    write(cv, spec.get("text"), W / 2, H * 0.198, 52, "#F5E7C0", 800, most=270)


def _o_badge(cv, spec, t, seconds):
    c = V(W / 2, H * 0.50)
    cv.part(F.rrect(c, 540, 330, 34), PAPER, 8)
    cv.part(F.rrect(c + V(0, -118), 540, 94, 34), hexc("#2A2118") if spec.get("good") else hexc("#A33A2B"), 7)
    write(cv, spec.get("label") or "HELLO", c[0], c[1] - 120, 48, "#FFFFFF", 800, most=460)
    write(cv, spec.get("text"), c[0], c[1] + 46, 92, "#16181C", 800, most=480)


def _o_sign(cv, spec, t, seconds):
    c, good = V(W / 2, H * 0.46), bool(spec.get("good"))
    cv.part(F.rrect(c, 560, 400, 24), hexc("#1B3A4A") if good else hexc("#E9E4D6"), 9)
    cv.stroke(F.rrect(c, 516, 356, 16), hexc("#E3C46A") if good else hexc(RED), 7, closed=True, wobble=0.0)
    rows = wrapped(spec.get("text"), 13)[:4]
    for k, r in enumerate(rows):
        write(cv, r, c[0], c[1] + 84 * (k - (len(rows) - 1) / 2), 72, "#F5E7C0" if good else "#16181C", 800, most=480)


def _o_contract(cv, spec, t, seconds):
    c = V(W / 2, H * 0.50)
    cv.part([c + V(x, y) for x, y in ((-270, -430), (270, -430), (270, 430), (-270, 430))], PAPER, 7)
    write(cv, spec.get("label") or "CONTRACT", c[0], c[1] - 350, 60, "#16181C", 800, most=480)
    for k, r in enumerate(wrapped(spec.get("text"), 18)[:3]):
        write(cv, r, c[0], c[1] - 250 + 66 * k, 48, "#1C2A44", 700, most=470)
    for k in range(5):
        cv.stroke([c + V(-210, 46 * k), c + V(210 - 50 * (k % 3), 46 * k)], hexc("#B4AD9E"), 6, wobble=0.0)
    cv.stroke([c + V(-210, 350), c + V(210, 350)], hexc("#3A3F48"), 5, wobble=0.0)
    sig = catmull([c + V(x, y) for x, y in ((-180, 330), (-150, 250), (-120, 340), (-80, 270), (-60, 340), (-10, 280), (30, 335),
                                            (80, 290), (110, 340), (180, 310))], n=8)
    u = R.clamp((t - 0.4) / 1.1)
    n = max(2, int(len(sig) * u))
    cv.stroke(sig[:n], hexc("#1C3A8A"), 8)
    if u < 1:
        cv.part(tube([sig[n - 1], sig[n - 1] + V(70, -150)], [8, 18]), hexc("#22262E"), 5)


def _o_wall_words(cv, spec, t, seconds):
    rows = wrapped(str(spec.get("text") or "DAY 1").upper(), 9)[:4]
    px = min(190, 560 / (0.66 * max(len(r) for r in rows)))
    for k, r in enumerate(rows):
        before = cv.img.copy()
        write(cv, r, W / 2, H * 0.48 + px * 1.2 * (k - (len(rows) - 1) / 2), px, "#EDE8DA", 800, most=560)
        x = int((W / 2 - 300 + 600 * R.clamp((t - 0.2 - 0.5 * k) / 0.5)) * SS)
        cv.img[:, x:] = before[:, x:]


def _o_trophy(cv, spec, t, seconds):
    OB.trophy(cv, (W / 2, H * 0.46), 720)
    for k in range(5):
        F.sparkle(cv, V(W / 2 + 240 * math.cos(k * 1.9), H * 0.40 + 240 * math.sin(k * 2.3)),
                  26 * (0.6 + 0.4 * math.sin(t * 6 + k)), R.WHITE, 0.9)
    cv.part(F.rrect((W / 2, H * 0.86), 420, 100, 12), hexc("#C9B27A"), 6)
    write(cv, spec.get("text"), W / 2, H * 0.858, 48, "#2A2118", 800, most=390)


CLOSE = {"phone": (_o_phone, "dark"), "clock": (_o_clock, "dark"), "calendar": (_o_calendar, "wall"), "scale": (_o_scale, "steel"),
         "tally": (_o_tally, "wall"), "notebook": (_o_notebook, "wood"), "laptop": (_o_laptop, "dark"),
         "barbell": (_o_barbell, "steel"), "belt": (_o_belt, "steel"), "jar": (_o_jar, "wood"), "bill": (_o_bill, "wood"),
         "fridge": (_o_fridge, "dark"), "pile": (_o_pile, "wood"), "photo": (_o_photo, "wood"), "keys": (_o_keys, "dark"),
         "badge": (_o_badge, "wood"), "sign": (_o_sign, "wall"), "contract": (_o_contract, "wood"),
         "wall_words": (_o_wall_words, "dark"), "trophy": (_o_trophy, "wall")}
_BASES: dict = {}


def close(spec: dict, t: float, seconds: float) -> np.ndarray:
    draw, base = CLOSE.get(spec.get("kind")) or CLOSE["phone"]
    key = (base, bool(spec.get("good")))
    if key not in _BASES:
        _BASES[key] = _surface(spec, base).img
    cv = R.Canvas(W, H, SS, _BASES[key], 1.0)
    draw(cv, spec, t, seconds)
    return cv.img


def sounds(spec: dict, seconds: float) -> list[tuple]:
    """What moves in it, heard: [(s, kind)]."""
    kind, show, good = spec.get("kind"), spec.get("show"), bool(spec.get("good"))
    if kind == "phone":
        out = {"message": [(0.15, "buzz")], "notification": [(0.15, "buzz")], "calls": [(0.1, "buzz"), (1.6, "buzz")],
               "invitations": [(0.1, "buzz")], "comments": [(0.3, "pop"), (0.75, "pop"), (1.2, "pop")],
               "delete": [(0.45 * seconds, "pop")], "counter": [(0.4, "chime")], "order": [(0.8 * seconds, "tick")],
               "balance": [(0.4, "chime" if good else "error")]}.get(show or "message", [])
    else:
        out = {"clock": [(0.4, "tick")] if good or not spec.get("rings", True) else [(0.0, "alarm")], "calendar": [(0.5, "marker")],
               "tally": [(0.6, "marker")], "wall_words": [(0.3, "marker"), (0.8, "marker")], "barbell": [(0.62, "clank")],
               "belt": [(0.9, "tick")], "jar": [(0.85, "coin")], "contract": [(0.6, "marker"), (1.0, "marker")],
               "bill": [(0.62, "slam")] if good else [(0.2, "rustle")], "fridge": [(0.15, "rustle")], "pile": [(0.1, "can_open")],
               "notebook": [(0.4, "marker")], "keys": [(0.2, "keys_jingle")], "photo": [(0.2, "rustle")],
               "trophy": [(0.1, "shine")], "laptop": [(0.4, "chime" if good else "error")]}.get(kind, [])
    return [(at, k) for at, k in out if at < seconds]
