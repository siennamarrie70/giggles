"""
The films' places, drawn exactly as in the test clips (2026-11-26 to 12-01; your decision of 2026-12-01: the films are
made the same way, nothing less, nothing more): flat dark colours, ink lines, the light doing the mood (a lamp's warm
cone, a window's cool glow, a phone's light). Each is composed at the clips' frame (1920 x 1080, drawn at twice the size)
and the camera frames it, wide or upright (tools/onehabit_film.py).

A place is built from its storyboard words ({"kind": KINDS, "light": LIGHTS, "weather": "clear" | "rain", "lamp": on or
off}) and gives:
  bg            the background, drawn once (an image at twice the size)
  S             the people's size there (a head's radius, px of the 1080 frame)
  marks         where people can be: {name: {"kind": stand | desk | bed_edge | bed | run, "x", "y" (the floor, or the
                seat line), "zoom" (the medium shot's), ...}}
  back(cv, t)   what moves behind the people (rain on the window, a phone's glow)
  between(...)  what's in front of a person's body but under their arms (the desk he works at)
  front(cv, t)  what's in front of everyone
  rim           the light on the heads' edges (cool from a window, warm from a lamp)
  centre        where the wide shot looks
"""

import math

import cv2
import numpy as np

import onehabit_fx as F
import onehabit_rig as R
from onehabit_rig import COOL, INK, WARM, Canvas, V, catmull, ell, hexc

W, H, SS = F.W, F.H, F.SS
LIGHTS = ("night", "dawn", "day", "dusk")


class Place:
    kind = "place"
    S = 118.0

    def __init__(self, spec: dict | None = None, seed: int = 1):
        spec = spec or {}
        self.light = spec.get("light") if spec.get("light") in LIGHTS else "night"
        self.weather = "rain" if spec.get("weather") == "rain" else "clear"
        self.lamp = spec.get("lamp", True) not in (False, "off")
        self.spec = spec
        self.seed = seed
        self.marks: dict = {}
        self.rim = [(COOL, math.pi * 0.62, math.pi * 1.25)]
        self.centre = (W * 0.5, H * 0.55)
        self.habit_at = None    # the habit's thing (his phone): where the shadow's red thread starts (the urge clip)
        self.bg = self.draw()

    def draw(self) -> np.ndarray:
        raise NotImplementedError

    def rim_at(self, x: float) -> list:
        """The light on the edge of a head at x (the same everywhere, unless the place's light is in its middle)."""
        return self.rim

    def back(self, cv, t: float, state: dict) -> None:
        pass

    def between(self, mark: str, state: dict, t: float):
        return None

    def front(self, cv, t: float, state: dict) -> None:
        pass


# --- his desk at home ---------------------------------------------------------------------------------------------------
class DeskRoom(Place):
    """His desk at home, seen from in front of it (the test clip_desk, urge and anger): a dark room, a window with blinds
    behind him, the desk across the frame with its lamp's warm cone, books, a mug, paper balls, his phone, a red clock;
    him behind it, his arms on it."""
    kind = "desk_room"
    S = 140.0
    TOP, FRONT, PELVIS = H * 0.745, H * 0.80, H * 0.84

    def draw(self):
        night = self.light in ("night", "dusk")
        if night:   # the test clip_desk's room at night: the blinds, an empty frame on the wall
            base = Canvas(W, H, SS, R.gradient(W, H, hexc("#151B23"), hexc("#0C0F13"), SS), 1.0)
            base.glow(W * 0.5, H * 0.45, W * 0.40, hexc("#18283A"), 0.55, ry=H * 0.55)
            R.window_blinds(base, W * 0.06, H * 0.08, W * 0.27, H * 0.55, 7)
            if not self.spec.get("calendar"):
                base.stroke([(W * 0.70, H * 0.10), (W * 0.80, H * 0.10), (W * 0.80, H * 0.27), (W * 0.70, H * 0.27)],
                            hexc("#1C232C"), 6, closed=True)
        else:       # the test clip_anger's room by day (at dawn, the test clip_snooze's sky): its window, a shelf with
            base = Canvas(W, H, SS, R.gradient(W, H, hexc("#34404E"), hexc("#232B35"), SS), 1.0)   # books, a picture
            wx0, wy0, wx1, wy1 = W * 0.06, H * 0.08, W * 0.26, H * 0.52
            if self.light == "dawn":
                F.vgrad(base, wx0, wy0, wx1, wy1, hexc("#BFD8EA"), hexc("#F3E2C0"), 16)
                F.skyline(base, wx0, wy0, wx1, wy1, hexc("#8FA0B4"), heights=[(0.0, 0.25, 0.18), (0.25, 0.20, 0.28),
                                                                             (0.48, 0.22, 0.14), (0.72, 0.28, 0.22)])
            else:
                F.vgrad(base, wx0, wy0, wx1, wy1, hexc("#A9C8DE"), hexc("#DCE7EE"), 16)
                for cx_, cy_, r in ((0.30, 0.25, 34), (0.40, 0.22, 26), (0.70, 0.40, 30)):
                    base.fill(ell(wx0 + (wx1 - wx0) * cx_, wy0 + (wy1 - wy0) * cy_, r * 1.6, r, 24), hexc("#F2F5F7"))
            F.window_frame(base, wx0, wy0, wx1, wy1, ymid=wy0 + (wy1 - wy0) * 0.5)
            base.light([(wx0, wy0), (wx1, wy0), (W * 0.62, H * 0.98), (W * 0.20, H * 0.98)], hexc("#CFE3F0"), 0.10, 70)
            base.part([(W * 0.70, H * 0.30), (W * 0.92, H * 0.30), (W * 0.92, H * 0.322), (W * 0.70, H * 0.322)],
                      hexc("#2A221C"), 4)
            R.books(base, W * 0.72, H * 0.30, 0.13 * H)
            base.part([(W * 0.80, H * 0.09), (W * 0.90, H * 0.09), (W * 0.90, H * 0.24), (W * 0.80, H * 0.24)],
                      hexc("#3E4A5A"), 5)
            base.fill([(W * 0.81, H * 0.20), (W * 0.84, H * 0.14), (W * 0.865, H * 0.18), (W * 0.89, H * 0.12),
                       (W * 0.89, H * 0.23), (W * 0.81, H * 0.23)], hexc("#5D6B7E"))
            if "lamp" not in self.spec:   # (by day the lamp is off unless the shot says)
                self.lamp = False
        if self.spec.get("calendar"):   # his streak on the wall (the test clip_urge): seven days, six crossed off
            x0, y0, x1, y1 = self.CAL   # (back() draws the crosses)
            base.part([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], hexc("#8C877D"), 5)
            base.part([(x0, y0), (x1, y0), (x1, y0 + (y1 - y0) * 0.16), (x0, y0 + (y1 - y0) * 0.16)], hexc("#7A2E2E"), 5)
            for k in range(8):
                xx = x0 + (x1 - x0) * (0.06 + 0.88 * k / 7)
                base.stroke([(xx, y0 + (y1 - y0) * 0.24), (xx, y1 - (y1 - y0) * 0.06)], hexc("#5E5A52"), 2.5, wobble=0.0)
            for r in range(3):
                yy = y0 + (y1 - y0) * (0.24 + 0.70 * r / 2)
                base.stroke([(x0 + (x1 - x0) * 0.06, yy), (x1 - (x1 - x0) * 0.06, yy)], hexc("#5E5A52"), 2.5, wobble=0.0)
        self.bulb = R.lamp_bulb(W * self.LAMP_X, self.TOP + 0.01 * H, 0.30 * H, facing=-1)   # (the lamp: between())
        if self.lamp:   # (its warm cone on the desk, as the clips had it from the bulb)
            base.light([tuple(self.bulb + V(-30, 0)), tuple(self.bulb + V(30, 0)), (self.bulb[0] + 6, self.TOP + 0.02 * H),
                        (self.bulb[0] - 378, self.TOP + 0.02 * H)], hexc("#F5A623"), 0.22, 30)
        self.rim = [(COOL, math.pi * 0.62, math.pi * 1.25)] + ([(WARM, -math.pi * 0.40, math.pi * 0.22)] if self.lamp
                                                                else [])
        self.marks = {"desk": {"kind": "desk", "x": W * 0.5, "y": self.PELVIS, "zoom": 1.30, "frame": (W * 0.5, H * 0.60)},
                      "left": {"kind": "stand", "x": W * 0.28, "y": H * 1.01, "zoom": 1.15, "behind": True},   # (someone
                      "right": {"kind": "stand", "x": W * 0.71, "y": H * 1.01, "zoom": 1.15, "behind": True}}  # at his desk)
        self.centre = (W * 0.5, H * 0.60)
        self.habit_at = V(W * 0.63, self.TOP + 0.025 * H)
        self.computer = bool(self.spec.get("computer"))
        return base.img.copy()

    CAL = (W * 0.295, H * 0.17, W * 0.425, H * 0.37)
    LAMP_X = 0.93   # (the clips had it at 0.86: moved along the desk, 2026-12-02, so it stands clear of his shadow)

    def _cell(self, k):
        x0, y0, x1, y1 = self.CAL
        return V(x0 + (x1 - x0) * (0.06 + 0.88 * (k + 0.5) / 7), y0 + (y1 - y0) * (0.24 + 0.70 * 0.5 / 2))

    def back(self, cv, t, state):
        dark = state.get("dark", 0.0)
        if dark > 0.01:   # (the lamp goes out: the test clip_urge)
            cv.img = (cv.img.astype(np.float32) * (1 - 0.50 * dark)).astype(np.uint8)
        if not self.spec.get("calendar"):
            return
        st = state.get("streak_t")   # seconds since his streak started vanishing (the urge clip's 7.4-8.3 s), or none
        x0, y0, x1, y1 = self.CAL
        s = (x1 - x0) * 0.88 / 7 * 0.80
        for k in range(int(state.get("streak", 6))):   # the days crossed off, the seventh circled; gone, one by one, as
            gone = 0.0 if st is None else F.kv(st, [(0.10 + 0.15 * (5 - k), 0.0), (0.22 + 0.15 * (5 - k), 1.0)])
            c = self._cell(k)
            if gone < 1:
                for a_, b_ in ((V(-s, -s), V(s, s)), (V(s, -s), V(-s, s))):
                    cv.stroke([c + a_ * 0.45, c + b_ * 0.45], INK, 5.0, alpha=1 - gone, wobble=0.05)
            if 0 < gone < 1:
                cv.glow(c[0], c[1], 40, hexc("#FF3B30"), 0.8 * math.sin(gone * math.pi))
        ring_a = 1.0 if st is None else 1 - F.kv(st, [(0.0, 0.0), (0.2, 1.0)])
        if ring_a > 0.01:
            c6 = self._cell(6)
            cv.stroke(ell(c6[0], c6[1], (x1 - x0) * 0.88 / 7 * 0.46, (y1 - y0) * 0.70 / 2 * 0.40, 30), hexc("#C0392B"),
                      4.0, closed=True, alpha=ring_a, wobble=0.05)

    def between(self, mark, state, t):
        """The desk and what's on it (its lamp too: in front of his shadow, standing behind him), over his body and under
        his arms."""
        if mark != "desk":
            return None
        S, top, cx = self.S, self.TOP, W * 0.5

        def computer(c):   # the test clip_anger's: the keyboard in front of him, the monitor turned to him (its back)
            jump = -0.12 * S * state.get("hit", 0.0)
            kbp = [(cx - 1.05 * S, top + 0.10 * S + jump), (cx + 0.60 * S, top + 0.10 * S + jump),
                   (cx + 0.68 * S, top + 0.30 * S + jump), (cx - 1.12 * S, top + 0.30 * S + jump)]
            c.part(kbp, hexc("#22262D"), 4)
            for k in range(3):
                yy = top + (0.15 + 0.05 * k) * S + jump
                c.stroke([(cx - 0.98 * S, yy), (cx + 0.55 * S, yy)], hexc("#3A404A"), 2.0, wobble=0.0)
            m = V(cx - 1.75 * S, top - 0.85 * S + 0.6 * jump)
            err = state.get("error", 0.0)
            light = tuple(int(a + (b - a) * err) for a, b in zip(hexc("#CFE6F5"), hexc("#FF3B30")))
            c.part([(m[0] - 0.08 * S, top + 0.02 * S), (m[0] + 0.08 * S, top + 0.02 * S), (m[0] + 0.05 * S, m[1] + 0.4 * S),
                    (m[0] - 0.05 * S, m[1] + 0.4 * S)], hexc("#2A2F37"), 4)
            c.part(ell(m[0], top + 0.04 * S, 0.40 * S, 0.07 * S, 30), hexc("#2A2F37"), 4)
            back = [m + V(-0.95 * S, -0.62 * S), m + V(0.75 * S, -0.50 * S), m + V(0.75 * S, 0.48 * S),
                    m + V(-0.95 * S, 0.60 * S)]
            c.glow(m[0] + 0.85 * S, m[1], 1.0 * S, light, (0.35 + 0.35 * err) * (1 - 0.6 * state.get("dark", 0.0)),
                   ry=0.8 * S)
            c.part(back, hexc("#1C2027"), 5)
            c.stroke([m + V(0.75 * S, -0.50 * S), m + V(0.75 * S, 0.48 * S)], light, 4.0, wobble=0.0)

        def anger_desk(c):   # the test clip_anger's: the error over his screen, the mug that jumps and spills, his papers
            m = V(cx - 1.75 * S, top - 0.85 * S)
            err = state.get("error", 0.0)
            if err > 0.05:
                q = m + V(0.10 * S, -1.05 * S)
                r = 0.22 * S * min(1.0, err * 1.6)
                c.part(ell(q[0], q[1], r, r, 30), hexc("#E53935"), 4)
                for a_, b_ in ((V(-1, -1), V(1, 1)), (V(1, -1), V(-1, 1))):
                    c.stroke([q + a_ * r * 0.42, q + b_ * r * 0.42], R.WHITE, 5.0, wobble=0.0)
            mug0 = V(cx + 1.45 * S, top + 0.20 * S)
            papers = [(V(cx + 2.05 * S, top + 0.14 * S), V(-160, -900), -2.5),
                      (V(cx + 2.10 * S, top + 0.12 * S), V(120, -1100), 3.1),
                      (V(cx + 2.00 * S, top + 0.10 * S), V(-40, -760), 1.6),
                      (V(cx + 2.15 * S, top + 0.13 * S), V(260, -980), -3.6)]
            u = state.get("since_slam")   # (s since he slammed the desk; None: he hasn't)
            if u is None or u < 0:
                F.mug_at(c, mug0, 0.15 * H)
            else:
                hop = -280 * u + 1500 * u * u
                tip = F.kv(u, [(0.0, 0.0), (0.30, 1.0, "in")])
                base = mug0 + V(0.10 * S * tip, min(0.0, hop))
                if u > 0.25:
                    sp = F.kv(u, [(0.25, 0.0), (1.6, 1.0, "out")])
                    c.fill(ell(base[0] + 0.55 * S * sp, base[1] - 0.02 * S, (0.15 + 0.75 * sp) * S,
                               (0.04 + 0.10 * sp) * S, 30), hexc("#3A2418"))
                F.mug_at(c, base, 0.15 * H, 1.57 * tip)
            for k, (p0, v0, spin) in enumerate(papers):
                if u is None or u < 0:
                    F.paper_at(c, p0, 0.55 * S, 0.40 * S, 0.05 * k)
                else:
                    p = p0 + v0 * u + V(0, 1500) * u * u / 2
                    if p[1] < H + 200:
                        F.paper_at(c, p, 0.55 * S, 0.40 * S, 0.05 * k + spin * u)

        def phone(c):
            mode = state.get("phone", "desk")
            pr = self.habit_at
            buzz = state.get("phone_buzz", 0.0)
            jit = math.sin(t * 90) * 3 * min(1.0, buzz) if buzz > 0 else 0.0
            if mode == "held":   # in his hand: its back to us, its red light on him (the urge clip)
                hp = state["hold_at"]
                c.glow(hp[0] - 0.1 * S, hp[1] - 0.2 * S, 0.9 * S, hexc("#B0142A"), 0.30, ry=0.7 * S)
                c.part(F.rrect(hp, 0.34 * S, 0.62 * S, 0.05 * S, 0.08), hexc("#15181E"), 5)
                c.stroke(F.rrect(hp, 0.34 * S, 0.62 * S, 0.05 * S, 0.08)[::3], hexc("#FF6A88"), 2.5, closed=True,
                         alpha=0.8, wobble=0.0)
                return
            R.phone(c, pr[0] + jit, pr[1], 0.15 * H, state.get("phone_lit", 0.0) if mode == "desk" else 0.0)
            if mode == "red":    # face down, its red light leaking round its edges (the urge clip)
                c.glow(pr[0], pr[1] + 0.05 * S, 0.9 * S, hexc("#C01828"), state.get("phone_glow", 0.4), ry=0.35 * S)
            if buzz > 0.3:
                for j in (-1, 1):
                    c.stroke([(pr[0] + j * 0.07 * H, top - 0.005 * H), (pr[0] + j * 0.09 * H, top - 0.03 * H)],
                             R.WHITE, 4.0, wobble=0.0, alpha=min(1.0, buzz))

        def props(c):
            R.desk(c, -10, W + 10, top, self.FRONT, H)
            R.lamp(c, W * self.LAMP_X, top + 0.01 * H, 0.30 * H, facing=-1,
                   lit=self.lamp and state.get("dark", 0.0) < 0.5)
            if self.computer or state.get("computer"):
                computer(c)
            R.books(c, W * 0.12, top + 0.02 * H, 0.16 * H)
            if state.get("anger"):   # (the test clip_anger's desk: no phone, no clock)
                anger_desk(c)
                return
            R.mug(c, W * 0.25, top + 0.035 * H, 0.15 * H)
            R.paper_ball(c, W * 0.33, self.FRONT - 0.012 * H, 0.03 * H, 4)
            R.paper_ball(c, W * 0.70, self.FRONT - 0.008 * H, 0.026 * H, 9)
            phone(c)
            R.clock(c, W * 0.66, top - 0.032 * H, 0.085 * H, state.get("clock", "3:00"))
        return props


# --- his bedroom --------------------------------------------------------------------------------------------------------
class Bedroom(Place):
    """His bedroom (the test clip_cry): a dark room, the window on the right (the city's lights, rain when it rains), the
    bed along the left with its pillow, a nightstand and its lamp, paper balls on the floor, his phone on the bed; him on
    the bed's edge, facing us."""
    kind = "bedroom"
    S = 118.0
    FLOOR = H * 0.935

    def draw(self):
        night = self.light in ("night", "dusk")
        cv0 = Canvas(W, H, SS, R.gradient(W, H, hexc("#18202B") if night else hexc("#3A4658"),
                                          hexc("#0E131A") if night else hexc("#262E39"), SS), 1.0)
        S, floor = self.S, self.FLOOR
        wx0, wy0, wx1, wy1 = W * 0.66, H * 0.09, W * 0.90, H * 0.50
        if night:
            F.vgrad(cv0, wx0, wy0, wx1, wy1, hexc("#0D1724"), hexc("#1C2C42"), 20)
            for gx, gy, col, r in ((0.18, 0.80, "#E0A85A", 60), (0.52, 0.86, "#D98C4A", 46), (0.80, 0.78, "#E8C070", 52),
                                   (0.35, 0.70, "#9FB4D0", 30), (0.66, 0.66, "#E0A85A", 26)):
                cv0.glow(wx0 + (wx1 - wx0) * gx, wy0 + (wy1 - wy0) * gy, r, hexc(col), 0.35)
            F.skyline(cv0, wx0, wy0, wx1, wy1, hexc("#0A111B"), lit=hexc("#C9A25A"), seed=3)
            cv0.light([(wx0, wy0), (wx1, wy0), (W * 0.62, H * 0.98), (W * 0.30, H * 0.98)], hexc("#3D6E9E"), 0.08, 70)
        elif self.light == "dawn":   # the test clip_snooze's morning: a pale sky over the blue-grey city, the room's walls
            F.vgrad(cv0, wx0, wy0, wx1, wy1, hexc("#BFD8EA"), hexc("#F3E2C0"), 16)   # its blue-grey (back(): the sunbeam)
            F.skyline(cv0, wx0, wy0, wx1, wy1, hexc("#8FA0B4"), heights=[(0.0, 0.25, 0.18), (0.25, 0.20, 0.28),
                                                                        (0.48, 0.22, 0.14), (0.72, 0.28, 0.22)])
        else:                        # day (the test clip_anger's window: a light sky, clouds)
            F.vgrad(cv0, wx0, wy0, wx1, wy1, hexc("#A9C8DE"), hexc("#DCE7EE"), 16)
            for cx_, cy_, r in ((0.30, 0.25, 34), (0.40, 0.22, 26), (0.70, 0.40, 30)):
                cv0.fill(ell(wx0 + (wx1 - wx0) * cx_, wy0 + (wy1 - wy0) * cy_, r * 1.6, r, 24), hexc("#F2F5F7"))
            cv0.light([(wx0, wy0), (wx1, wy0), (W * 0.62, H * 0.98), (W * 0.30, H * 0.98)], hexc("#CFE3F0"), 0.10, 70)
        self.window = (wx0, wy0, wx1, wy1)
        fy = H * 0.80
        F.vgrad(cv0, 0, fy, W, H, hexc("#141A22") if night else hexc("#2F3843"),
                hexc("#0B0E13") if night else hexc("#1D242D"), 14)
        cv0.stroke([(0, fy), (W, fy)], INK, 5, wobble=0.0)
        ns = (W * 0.70, W * 0.83)                                            # a nightstand and its lamp
        cv0.part([(ns[0], H * 0.66), (ns[1], H * 0.66), (ns[1], fy + 10), (ns[0], fy + 10)], hexc("#1A2029"), 5)
        cv0.stroke([(ns[0] + 12, H * 0.72), (ns[1] - 12, H * 0.72)], hexc("#2C3542"), 3, wobble=0.0)
        lx = (ns[0] + ns[1]) / 2
        cv0.part([(lx - 8, H * 0.66), (lx + 8, H * 0.66), (lx + 8, H * 0.60), (lx - 8, H * 0.60)], hexc("#20262F"), 4)
        cv0.part([(lx - 42, H * 0.60), (lx + 42, H * 0.60), (lx + 28, H * 0.53), (lx - 28, H * 0.53)],
                 hexc("#E8C27A") if (self.lamp and night) else hexc("#2A3240"), 5)
        if self.lamp and night:
            cv0.glow(lx, H * 0.57, 160, hexc("#F5A623"), 0.35, ry=110)
        pelvis_y = floor - 1.78 * S
        top0, top1 = pelvis_y - 0.62 * S, pelvis_y + 0.05 * S               # the bed: its top, its side, its frame
        bx0, bx1 = W * 0.03, W * 0.665
        cv0.part([(bx0, top0), (bx1, top0), (bx1 + 12, top1), (bx0 - 12, top1)], hexc("#24324A"), 6)
        cv0.part([(bx0 - 12, top1), (bx1 + 12, top1), (bx1 + 12, pelvis_y + 0.75 * S), (bx0 - 12, pelvis_y + 0.75 * S)],
                 hexc("#1B2638"), 6)
        for xx in np.linspace(bx0 + 60, bx1 - 60, 6):
            cv0.stroke(catmull([(xx, top1 + 6), (xx + 18, top1 + 0.35 * S), (xx + 6, pelvis_y + 0.70 * S)], n=6),
                       hexc("#152031"), 3.5)
        cv0.part([(bx0, pelvis_y + 0.75 * S), (bx1, pelvis_y + 0.75 * S), (bx1, floor - 0.05 * S),
                  (bx0, floor - 0.05 * S)], hexc("#121820"), 5)
        pil = catmull([(W * 0.05, top0 + 8), (W * 0.09, top0 - 0.42 * S), (W * 0.19, top0 - 0.46 * S),
                       (W * 0.22, top0 - 0.05 * S), (W * 0.18, top0 + 0.18 * S), (W * 0.07, top0 + 0.20 * S)],
                      closed=True, n=8)
        cv0.part(pil, hexc("#3A4558"), 6)
        for bx, by, r, sd_ in ((W * 0.26, floor - 0.10 * S, 0.17 * S, 4), (W * 0.53, floor - 0.09 * S, 0.15 * S, 9),
                               (W * 0.585, floor - 0.08 * S, 0.12 * S, 2)):
            R.paper_ball(cv0, bx, by, r, sd_)
        self.phone_at = V(W * 0.565, top0 + 0.30 * S)                       # his phone, face up on the bed
        ph = self.phone_at
        cv0.part([ph + V(-0.30 * S, 0), ph + V(0.26 * S, -0.02 * S), ph + V(0.34 * S, 0.09 * S),
                  ph + V(-0.22 * S, 0.11 * S)], hexc("#14171C"), 5)
        self.rim = [(COOL if night else hexc("#FFD9A0"), -math.pi * 0.45, math.pi * 0.20)]
        self.marks = {"bed_edge": {"kind": "bed_edge", "x": W * 0.40, "y": floor, "zoom": 1.45, "frame": (W * 0.41, H * 0.60)},
                      "stand": {"kind": "stand", "x": W * 0.58, "y": floor, "zoom": 1.30},
                      "right": {"kind": "stand", "x": W * 0.86, "y": floor, "zoom": 1.30}}
        self.centre = (W * 0.41, H * 0.56)
        self.habit_at = V(W * 0.565, top0 + 0.30 * S)
        rng = np.random.default_rng(11)
        self.rain = [(rng.uniform(0, 1), rng.uniform(0, 1), rng.uniform(900, 1300), rng.uniform(22, 40)) for _ in range(80)]
        self.trickles = [(rng.uniform(0.04, 0.96), rng.uniform(0, 1), rng.uniform(25, 70)) for _ in range(14)]
        return cv0.img.copy()

    def back(self, cv, t, state):
        x0, y0, x1, y1 = self.window
        if self.light == "dawn":   # the sunbeam on the wall (the test clip_snooze's, from this window, drifting slowly)
            sun = 0.30 + 0.02 * t
            px = W * (0.64 - 0.30 * sun)
            cv.light([(px, H * 0.12), (px - W * 0.10, H * 0.12), (px - W * 0.17, H * 0.70), (px - W * 0.07, H * 0.70)],
                     hexc("#FFB45A"), 0.12 + 0.22 * sun, 24)
        if self.weather == "rain":
            for rx, ry, sp, ln in self.rain:                                  # rain past the window
                yy = y0 + ((ry * (y1 - y0) + sp * t) % (y1 - y0 + ln)) - ln
                xx = x0 + rx * (x1 - x0)
                a0, a1 = V(xx, max(y0, yy)), V(xx - 0.15 * ln, min(y1, yy + ln))
                if a1[1] > a0[1]:
                    cv.stroke([a0, a1], hexc("#8FA8C2"), 2.0, alpha=0.40, wobble=0.0)
            for rx, ry, sp in self.trickles:                                  # and drops running down the glass
                yy = y0 + ((ry * (y1 - y0) + sp * t) % (y1 - y0))
                xx = x0 + rx * (x1 - x0)
                cv.stroke([(xx, max(y0, yy - 26)), (xx, yy)], hexc("#7E93AA"), 2.0, alpha=0.45, wobble=0.0)
                cv.fill(ell(xx, yy, 3.2, 3.8, 10), hexc("#B5C6D8"), 0.7)
        F.window_frame(cv, x0, y0, x1, y1, ymid=y0 + (y1 - y0) * 0.5)
        lit = state.get("phone_lit", 0.0)
        if lit > 0.01:   # his phone's screen on the bed, lit (red as the habit takes over: the test clip_night)
            S, ph = self.S, self.phone_at
            red = state.get("phone_red", 0.0)
            scr_col = tuple(int(a + (b - a) * red) for a, b in zip(hexc("#9FD4EE"), hexc("#FF6A88")))
            glow_col = tuple(int(a + (b - a) * red) for a, b in zip(hexc("#2C6E92"), hexc("#C01828")))
            scr = [ph + V(-0.24 * S, 0.02 * S), ph + V(0.24 * S, 0.003 * S), ph + V(0.29 * S, 0.08 * S),
                   ph + V(-0.18 * S, 0.095 * S)]
            cv.fill(scr, scr_col, lit)
            cv.glow(ph[0], ph[1] + 0.05 * S, 1.3 * S, glow_col, 0.45 * lit, ry=0.7 * S)


# --- in bed, seen from its side (the test clips late night and snooze) -----------------------------------------------------
class Bed(Place):
    """Him lying in his bed, seen from its side. At night (the test clip_late_night): a dark room, the moon over the city in
    the window, his phone's light on him, the red clock on the nightstand. In the morning (the test clip_snooze): the pale
    sky, his to-do list on the wall with nothing ticked, the sunbeam crawling across the wall, the alarm clock. He, his arms
    and the blanket are drawn by what he does there (onehabit_actions, its "draw")."""
    kind = "bed"

    def draw(self):
        night = self.light in ("night", "dusk")
        self.night = night
        self.S = 140.0 if night else 125.0
        if night:
            cv0 = Canvas(W, H, SS, R.gradient(W, H, hexc("#131A25"), hexc("#0A0D12"), SS), 1.0)
            R.window_moon(cv0, W * 0.05, H * 0.08, W * 0.28, H * 0.44, crescent=True)
            cv0.light([(W * 0.05, H * 0.08), (W * 0.28, H * 0.08), (W * 0.58, H * 0.98), (W * 0.12, H * 0.98)],
                      hexc("#28507A"), 0.08, 70)
            cv0.part([(W * 0.830, H * 0.26), (W * 0.880, H * 0.24), (W * 0.880, H * 0.80), (W * 0.830, H * 0.80)],
                     hexc("#1A1F28"), 6)                                                       # the headboard
            cv0.part([(W * 0.890, H * 0.56), (W * 0.985, H * 0.56), (W * 0.985, H * 0.86), (W * 0.890, H * 0.86)],
                     hexc("#171C24"), 6)                                                       # the nightstand
            cv0.stroke([(W * 0.900, H * 0.66), (W * 0.975, H * 0.66)], hexc("#2A323D"), 3, wobble=0.0)
            pillow = catmull([(W * 0.57, H * 0.62), (W * 0.60, H * 0.555), (W * 0.72, H * 0.535), (W * 0.83, H * 0.56),
                              (W * 0.85, H * 0.63), (W * 0.80, H * 0.69), (W * 0.62, H * 0.69)], closed=True, n=8)
            cv0.part(pillow, hexc("#384152"), 7)
            cv0.stroke(catmull([(W * 0.62, H * 0.585), (W * 0.70, H * 0.57), (W * 0.78, H * 0.58)], n=6),
                       hexc("#2C3442"), 4)
            self.head0 = V(W * 0.68, H * 0.53)
            self.clock_at = (W * 0.898, H * 0.56 - 0.07 * H * 0.55)
            self.rim = []
        else:
            cv0 = Canvas(W, H, SS, R.gradient(W, H, hexc("#3A4658"), hexc("#262E39"), SS), 1.0)
            wx0, wy0, wx1, wy1 = W * 0.05, H * 0.08, W * 0.25, H * 0.42
            F.vgrad(cv0, wx0, wy0, wx1, wy1, hexc("#BFD8EA"), hexc("#F3E2C0"), 16)
            F.skyline(cv0, wx0, wy0, wx1, wy1, hexc("#8FA0B4"), heights=[(0.0, 0.25, 0.18), (0.25, 0.20, 0.28),
                                                                        (0.48, 0.22, 0.14), (0.72, 0.28, 0.22)])
            F.window_frame(cv0, wx0, wy0, wx1, wy1, ymid=wy0 + (wy1 - wy0) * 0.5)
            lx0, ly0, lx1, ly1 = W * 0.36, H * 0.12, W * 0.47, H * 0.38          # his to-do list, nothing ticked
            cv0.part([(lx0, ly0), (lx1, ly0), (lx1, ly1), (lx0, ly1)], hexc("#E8E3D6"), 5)
            cv0.fill(ell((lx0 + lx1) / 2, ly0 + 6, 7, 7, 16), hexc("#B8452E"))
            for k in range(5):
                yy = ly0 + (ly1 - ly0) * (0.18 + 0.16 * k)
                cv0.stroke([(lx0 + 18, yy - 9), (lx0 + 36, yy - 9), (lx0 + 36, yy + 9), (lx0 + 18, yy + 9)], INK, 3,
                           closed=True, wobble=0.0)
                cv0.stroke(catmull([(lx0 + 50, yy), (lx0 + 90, yy - 4), (lx0 + 130, yy + 3),
                                    (lx1 - 20 - 25 * (k % 2), yy)], n=6), hexc("#6A665E"), 3.2)
            cv0.part([(W * 0.795, H * 0.28), (W * 0.84, H * 0.26), (W * 0.84, H * 0.80), (W * 0.795, H * 0.80)],
                     hexc("#2A313C"), 6)
            cv0.part([(W * 0.845, H * 0.58), (W * 0.95, H * 0.58), (W * 0.95, H * 0.88), (W * 0.845, H * 0.88)],
                     hexc("#252B35"), 6)
            pillow = catmull([(W * 0.55, H * 0.63), (W * 0.58, H * 0.565), (W * 0.69, H * 0.545), (W * 0.79, H * 0.57),
                              (W * 0.81, H * 0.64), (W * 0.77, H * 0.70), (W * 0.60, H * 0.70)], closed=True, n=8)
            cv0.part(pillow, hexc("#4A5466"), 7)
            self.head0 = V(W * 0.665, H * 0.54)
            self.clock_at = (W * 0.852, H * 0.58 - 0.07 * H * 0.55)
            self.rim = []
        self.marks = {"bed": {"kind": "bed", "x": self.head0[0], "y": self.head0[1], "zoom": 1.18,
                              "frame": (W * 0.60, H * 0.52)}}
        self.centre = (W * 0.5, H * 0.50)
        return cv0.img.copy()

    def back(self, cv, t, state):
        text = state.get("clock") or ("3:00" if self.night else "6:00")
        if not self.night:
            sun = state.get("sun", 0.0)   # the light from the window crawling across the wall
            px = W * (0.27 + 0.33 * sun)
            cv.light([(px, H * 0.12), (px + W * 0.10, H * 0.12), (px + W * 0.17, H * 0.70), (px + W * 0.07, H * 0.70)],
                     hexc("#FFB45A"), 0.12 + 0.22 * sun, 24)
        ring = state.get("ring", 0.0)
        R.clock(cv, self.clock_at[0] + (math.sin(t * 70) * 4 if ring else 0.0), self.clock_at[1], 0.07 * H, text)
        if ring:
            F.ringing(cv, V(self.clock_at[0] + 0.07 * H * 0.62, self.clock_at[1] + 0.02 * H), 0.07 * H, t)

    @property
    def clock_top(self):
        return V(self.clock_at[0] + 0.07 * H * 0.62, self.clock_at[1])

    def blanket(self, cv, cover=0.0):
        """The blanket over him (cover 0-1: pulled up over his head), drawn after him."""
        if self.night:
            pts = [(0.86, 0.70), (0.72, 0.652 - 0.21 * cover), (0.60, 0.640 - 0.18 * cover), (0.46, 0.665 - 0.04 * cover),
                   (0.32, 0.630), (0.18, 0.662), (0.06, 0.648), (-0.03, 0.68), (-0.03, 1.03), (0.86, 1.03)]
            fill, line = hexc("#1D2A3D"), hexc("#2C3D55")
            folds = [[(0.10, 0.80), (0.20, 0.76), (0.30, 0.82)], [(0.40, 0.74), (0.50, 0.71), (0.58, 0.77)],
                     [(0.24, 0.93), (0.40, 0.89), (0.54, 0.95)], [(0.64, 0.80), (0.72, 0.76), (0.80, 0.82)]]
        else:
            pts = [(0.83, 0.70), (0.72, 0.655 - 0.21 * cover), (0.62, 0.640 - 0.18 * cover), (0.50, 0.660 - 0.04 * cover),
                   (0.36, 0.630), (0.22, 0.662), (0.08, 0.648), (-0.03, 0.68), (-0.03, 1.03), (0.83, 1.03)]
            fill, line = hexc("#3E5A7A"), hexc("#2E4664")
            folds = [[(0.10, 0.80), (0.20, 0.76), (0.30, 0.82)], [(0.40, 0.74), (0.50, 0.71), (0.58, 0.77)],
                     [(0.24, 0.93), (0.40, 0.89), (0.54, 0.95)]]
        shape = catmull([(W * x, H * y) for x, y in pts], closed=True, n=10)
        cv.fill(shape, fill)
        for path in folds:
            cv.stroke(catmull([(W * x, H * y) for x, y in path], n=8), line, 4.5)
        cv.stroke(shape, INK, 7.5, closed=True, seed=11)


# --- a kitchen in the evening (the test clip_argue) ---------------------------------------------------------------------------
class Kitchen(Place):
    """A kitchen in the evening (the test clip_argue): cabinets, a counter with mugs and a fruit bowl, the window onto the
    city, the lamp hanging in the middle: two people in its light."""
    kind = "kitchen"
    S = 102.0
    GROUND = H * 0.885

    def draw(self):
        cv0 = Canvas(W, H, SS, R.gradient(W, H, hexc("#2C251F"), hexc("#1B1714"), SS), 1.0)
        for i in range(3):                                                    # cabinets, a counter
            x = W * (0.025 + 0.14 * i)
            cv0.part([(x, H * 0.05), (x + W * 0.13, H * 0.05), (x + W * 0.13, H * 0.29), (x, H * 0.29)],
                     hexc("#30281F"), 5)
            cv0.stroke([(x + W * 0.105, H * 0.21), (x + W * 0.105, H * 0.26)], hexc("#8E7E6A"), 4, wobble=0.0)
        cv0.part([(-10, H * 0.585), (W * 0.47, H * 0.585), (W * 0.47, H * 0.62), (-10, H * 0.62)], hexc("#4A4038"), 5)
        cv0.part([(-10, H * 0.62), (W * 0.46, H * 0.62), (W * 0.46, H * 0.85), (-10, H * 0.85)], hexc("#241E19"), 5)
        for i in range(3):
            x = W * (0.03 + 0.145 * i)
            cv0.stroke([(x, H * 0.64), (x + W * 0.13, H * 0.64), (x + W * 0.13, H * 0.83), (x, H * 0.83)],
                       hexc("#18130F"), 4, closed=True)
            cv0.stroke([(x + W * 0.11, H * 0.67), (x + W * 0.11, H * 0.71)], hexc("#8E7E6A"), 4, wobble=0.0)
        R.mug(cv0, W * 0.10, H * 0.585, 0.12 * H)
        R.mug(cv0, W * 0.16, H * 0.585, 0.11 * H)
        cv0.part(ell(W * 0.32, H * 0.565, 70, 22, 40), hexc("#3A322B"), 5)            # a fruit bowl
        for fx, fc in ((-34, "#B8452E"), (0, "#D8A03A"), (32, "#7E9A3A")):
            cv0.part(ell(W * 0.32 + fx, H * 0.548, 22, 20, 24), hexc(fc), 4)
        wx0, wy0, wx1, wy1 = W * 0.64, H * 0.12, W * 0.86, H * 0.48                 # the window: evening
        F.vgrad(cv0, wx0, wy0, wx1, wy1, hexc("#1A2840"), hexc("#3A4C6A"), 20)
        F.skyline(cv0, wx0, wy0, wx1, wy1, hexc("#141C2A"), lit=hexc("#E0B45A"), seed=5)
        F.window_frame(cv0, wx0, wy0, wx1, wy1, ymid=wy0 + (wy1 - wy0) * 0.5)
        fy = H * 0.85
        F.vgrad(cv0, 0, fy, W, H, hexc("#2A231E"), hexc("#16120F"), 14)
        for k in range(9):
            xx = W * (k / 8)
            cv0.stroke([(W / 2 + (xx - W / 2) * 0.55, fy), (W / 2 + (xx - W / 2) * 1.25, H)], hexc("#1E1915"), 3,
                       wobble=0.0)
        cv0.stroke([(0, fy), (W, fy)], INK, 5, wobble=0.0)
        lx = W * 0.5                                                          # the lamp over them
        cv0.stroke([(lx, 0), (lx, H * 0.12)], INK, 4, wobble=0.0)
        cv0.part([(lx - 38, H * 0.12), (lx + 38, H * 0.12), (lx + 74, H * 0.185), (lx - 74, H * 0.185)],
                 hexc("#1F1B18"), 5)
        cv0.glow(lx, H * 0.20, 170, hexc("#F5A623"), 0.55, ry=70)
        cv0.light([(lx - 70, H * 0.185), (lx + 70, H * 0.185), (W * 0.74, H * 0.99), (W * 0.26, H * 0.99)],
                  hexc("#F5A623"), 0.12, 50)
        self.rim = [(WARM, -math.pi * 0.45, math.pi * 0.15)]
        g = self.GROUND
        self.marks = {"left": {"kind": "stand", "x": W * 0.385, "y": g, "zoom": 1.30},
                      "right": {"kind": "stand", "x": W * 0.615, "y": g, "zoom": 1.30},
                      "far_left": {"kind": "stand", "x": W * 0.16, "y": g, "zoom": 1.30},
                      "far_right": {"kind": "stand", "x": W * 0.84, "y": g, "zoom": 1.30}}
        self.centre = (W * 0.5, H * 0.50)
        return cv0.img.copy()

    def rim_at(self, x):   # (the lamp hangs in the middle: each is lit on the side nearer it)
        return self.rim if x <= W * 0.5 else [(WARM, math.pi * 0.62, math.pi * 1.20)]


# --- a hallway (school, college, an office's corridor) -------------------------------------------------------------------
class Hallway(Place):
    """A hallway with a row of lockers (the test clip_bullied): the ceiling and its lights, the lockers with their vents
    and handles, a door with its window on the right, the polished floor; people standing along it, the nearer ones on
    the lower line."""
    kind = "hallway"
    S = 96.0
    G1, G2 = H * 0.895, H * 0.866          # the near and the far line people stand on

    def draw(self):
        LT, LB, FL = H * 0.165, H * 0.785, H * 0.797
        LOCK, LOCK_L, LOCK_D, VENT = hexc("#4D5E7A"), hexc("#657BA1"), hexc("#3B4961"), hexc("#263144")
        CEIL = hexc("#DCE6EE")
        cv0 = Canvas(W, H, SS, R.gradient(W, H, hexc("#BFB6A0"), hexc("#A89F8A"), SS), 1.0)
        cv0.fill([(0, 0), (W, 0), (W, H * 0.072), (0, H * 0.072)], hexc("#3A3D44"))
        cv0.stroke([(-5, H * 0.072), (W + 5, H * 0.072)], INK, 4, wobble=0.0)
        F.vgrad(cv0, 0, FL, W, H, hexc("#8D8473"), hexc("#5E574B"), 18)
        for k in range(15):
            xx = W * (k / 14)
            cv0.stroke([(W / 2 + (xx - W / 2) * 0.60, FL), (W / 2 + (xx - W / 2) * 1.50, H)], hexc("#7B7364"), 3,
                       wobble=0.0)
        for yy in (0.83, 0.876, 0.94):
            cv0.stroke([(-5, H * yy), (W + 5, H * yy)], hexc("#7B7364"), 2.5, wobble=0.0)
        lk_w = W * 0.0625
        xs = [-0.45 * lk_w + k * lk_w for k in range(14)]
        x_end = xs[-1] + lk_w
        cv0.fill([(0, FL), (x_end, FL), (x_end, FL + 0.06 * H), (0, FL + 0.06 * H)], LOCK, 0.16)   # (their reflection)
        self.handles = []
        for x0_ in xs:
            x1_ = x0_ + lk_w
            body = [(x0_, LT), (x1_, LT), (x1_, LB), (x0_, LB)]
            cv0.fill(body, LOCK)
            cv0.fill([(x0_, LT), (x0_ + 7, LT), (x0_ + 7, LB), (x0_, LB)], LOCK_L)
            cv0.fill([(x1_ - 9, LT), (x1_, LT), (x1_, LB), (x1_ - 9, LB)], LOCK_D)
            for y_top in (LT + 0.045 * H, LB - 0.115 * H):
                for j in range(4):
                    yy = y_top + j * 0.019 * H
                    cv0.part([(x0_ + 0.24 * lk_w, yy), (x1_ - 0.26 * lk_w, yy), (x1_ - 0.26 * lk_w, yy + 0.008 * H),
                              (x0_ + 0.24 * lk_w, yy + 0.008 * H)], VENT, 2)
            hx = x1_ - 0.20 * lk_w
            cv0.part([(hx - 6, H * 0.455), (hx + 6, H * 0.455), (hx + 6, H * 0.535), (hx - 6, H * 0.535)],
                     hexc("#A9B1BD"), 3)
            self.handles.append(hx)
            cv0.part([(x0_ + 0.36 * lk_w, LT + 0.014 * H), (x1_ - 0.38 * lk_w, LT + 0.014 * H),
                      (x1_ - 0.38 * lk_w, LT + 0.030 * H), (x0_ + 0.36 * lk_w, LT + 0.030 * H)], hexc("#CFC8B6"), 2)
            cv0.stroke(body, INK, 4.5, closed=True, wobble=0.0)
        cv0.part([(-10, LT - 0.018 * H), (x_end + 8, LT - 0.018 * H), (x_end + 8, LT), (-10, LT)], hexc("#2E3747"), 4)
        cv0.part([(-10, LB), (W + 10, LB), (W + 10, FL), (-10, FL)], hexc("#2C3038"), 4)              # the baseboard
        dx0, dx1, dy0 = W * 0.885, W * 0.975, H * 0.25                                              # the door
        cv0.part([(dx0 - 16, dy0 - 16), (dx1 + 16, dy0 - 16), (dx1 + 16, LB), (dx0 - 16, LB)], hexc("#3D3127"), 5)
        cv0.part([(dx0, dy0), (dx1, dy0), (dx1, LB), (dx0, LB)], hexc("#7D5B3D"), 5)
        wx0, wx1, wy0, wy1 = dx0 + 0.24 * (dx1 - dx0), dx1 - 0.24 * (dx1 - dx0), dy0 + 0.05 * H, dy0 + 0.21 * H
        F.vgrad(cv0, wx0, wy0, wx1, wy1, hexc("#D3E6EE"), hexc("#8DB2C6"), 10)
        cv0.stroke([(wx0 + 10, wy1 - 14), (wx1 - 12, wy0 + 16)], hexc("#F1F8FB"), 3, wobble=0.0)
        cv0.stroke([(wx0, wy0), (wx1, wy0), (wx1, wy1), (wx0, wy1)], INK, 5, closed=True, wobble=0.0)
        cv0.part(ell(dx0 + 0.13 * (dx1 - dx0), H * 0.53, 11, 11, 20), hexc("#C9B27A"), 3)
        for fx in (0.14, 0.40, 0.66, 0.92):                                                          # the lights
            cv0.light([(W * (fx - 0.07), H * 0.07), (W * (fx + 0.07), H * 0.07), (W * (fx + 0.15), H * 0.80),
                       (W * (fx - 0.15), H * 0.80)], CEIL, 0.10, 70)
            cv0.glow(W * fx, H * 0.075, W * 0.12, CEIL, 0.22, ry=H * 0.10)
            cv0.part([(W * (fx - 0.07), H * 0.038), (W * (fx + 0.07), H * 0.038), (W * (fx + 0.07), H * 0.058),
                      (W * (fx - 0.07), H * 0.058)], hexc("#F5F8F4"), 3)
        self.rim = [(CEIL, -math.pi * 0.85, -math.pi * 0.22)]
        self.marks = {"centre": {"kind": "stand", "x": W * 0.40, "y": self.G1, "zoom": 1.45},
                      "left": {"kind": "stand", "x": W * 0.22, "y": self.G2, "zoom": 1.45},
                      "right": {"kind": "stand", "x": W * 0.58, "y": self.G1, "zoom": 1.45},
                      "far_right": {"kind": "stand", "x": W * 0.74, "y": self.G2, "zoom": 1.45},
                      "lockers": {"kind": "stand", "x": W * 0.40, "y": self.G1, "zoom": 1.45, "wall": True}}
        self.centre = (W * 0.5, H * 0.54)
        return cv0.img.copy()


# --- the gym -----------------------------------------------------------------------------------------------------------
class Gym(Place):
    """The gym at sunrise (the test clip_gym): a window with the sun coming up over the city, the floor and its mat, a
    dumbbell rack with a towel, the red clock at 6:00, a kettlebell, a bottle; him on the mat facing us."""
    kind = "gym"
    S = 112.0
    GROUND = H * 0.885

    def draw(self):
        ground = self.GROUND
        cv0 = Canvas(W, H, SS, R.gradient(W, H, hexc("#33404F"), hexc("#222A34"), SS), 1.0)
        x0, y0, x1, y1 = W * 0.05, H * 0.10, W * 0.27, H * 0.60          # the window
        night = self.light in ("night", "dusk")
        if night:
            F.vgrad(cv0, x0, y0, x1, y1, hexc("#0D1724"), hexc("#1C2C42"), 30, 1.3)
            F.skyline(cv0, x0, y0, x1, y1, hexc("#0A111B"), lit=hexc("#C9A25A"), seed=5)
        else:
            F.vgrad(cv0, x0, y0, x1, y1, hexc("#9CC4DE"), hexc("#F6B676"), 30, 1.3)
            sx, sy = x0 + (x1 - x0) * 0.64, y0 + (y1 - y0) * 0.80
            cv0.glow(sx, sy, 200, hexc("#FFD9A0"), 0.8)
            cv0.fill(ell(sx, sy, 30, 30, 40), hexc("#FFF3DA"))
            F.skyline(cv0, x0, y0, x1, y1, hexc("#3D4556"), heights=[(0.0, 0.20, 0.20), (0.18, 0.16, 0.30),
                                                                    (0.33, 0.22, 0.16), (0.55, 0.15, 0.26),
                                                                    (0.70, 0.30, 0.18)])
        F.window_frame(cv0, x0, y0, x1, y1, ymid=y0 + (y1 - y0) * 0.45)
        cv0.light([(x0, y0), (x1, y0), (W * 0.66, H * 0.97), (W * 0.30, H * 0.97)],
                  hexc("#3D6E9E") if night else hexc("#F5A623"), 0.13, 70)
        fy = H * 0.80                                                        # the floor, a mat
        F.vgrad(cv0, 0, fy, W, H, hexc("#29303B"), hexc("#171B21"), 16)
        cv0.fill([(0, fy - 9), (W, fy - 9), (W, fy), (0, fy)], hexc("#3A4453"))
        cv0.stroke([(0, fy), (W, fy)], INK, 5, wobble=0.0)
        cv0.part([(W * 0.31, H * 0.835), (W * 0.69, H * 0.835), (W * 0.74, H * 0.965), (W * 0.26, H * 0.965)],
                 hexc("#1A2028"), 5)
        cv0.stroke([(W * 0.315, H * 0.85), (W * 0.685, H * 0.85)], hexc("#2A323D"), 3, wobble=0.0)

        def rack_db(x, y, s):   # a dumbbell on the rack: two plates and a handle, side on
            cv0.part(R.tube([(x - 0.30 * s, y), (x + 0.30 * s, y)], [0.05 * s] * 2), R.METAL, 3)
            for sg in (-1, 1):
                px = x + sg * 0.27 * s
                cv0.part(R.tube([(px, y - 0.30 * s), (px, y + 0.30 * s)], [0.085 * s] * 2), R.PLATE, 4)
                cv0.stroke([(px - 0.02 * s, y - 0.20 * s), (px - 0.02 * s, y + 0.20 * s)], R.PLATE_L, 2.5, wobble=0.0)

        rx0, rx1, metal = W * 0.74, W * 0.95, hexc("#1A1F26")              # the rack
        for xx in (rx0, rx1):
            cv0.part([(xx - 9, H * 0.47), (xx + 9, H * 0.47), (xx + 9, H * 0.83), (xx - 9, H * 0.83)], metal, 4)
        for yy, sizes in ((H * 0.575, (0.80, 0.90, 1.0)), (H * 0.725, (1.1, 1.2, 1.3))):
            cv0.part([(rx0 - 14, yy), (rx1 + 14, yy - 4), (rx1 + 14, yy + 10), (rx0 - 14, yy + 14)], metal, 4)
            for j, sz in enumerate(sizes):
                rack_db(rx0 + (rx1 - rx0) * (0.18 + 0.32 * j), yy - 0.32 * 62 * sz, 62 * sz)
        towel = catmull([(rx1 - 22, H * 0.465), (rx1 + 26, H * 0.465), (rx1 + 30, H * 0.56), (rx1 + 18, H * 0.63),
                         (rx1 - 6, H * 0.60), (rx1 - 26, H * 0.62)], closed=True, n=6)
        cv0.part(towel, hexc("#6C7785"), 5)
        cv0.stroke([(rx1 - 4, H * 0.49), (rx1 + 2, H * 0.59)], hexc("#4E5866"), 3)
        R.clock(cv0, W * 0.79, H * 0.17, 0.085 * H, "9:30" if night else "6:00")
        kb = V(W * 0.355, ground - 34)                                       # a kettlebell, a bottle
        cv0.part(R.tube([kb + V(-22, -30), kb + V(0, -56), kb + V(22, -30)], [8, 8, 8]), hexc("#191D23"), 4)
        cv0.part(ell(kb[0], kb[1], 38, 35, 40), hexc("#191D23"), 5)
        cv0.stroke(ell(kb[0], kb[1], 30, 27, 30, a0=-math.pi * 0.95, a1=-math.pi * 0.55), hexc("#55606E"), 4,
                   wobble=0.0)
        bt = V(W * 0.655, ground)
        cv0.part([bt + V(-15, -82), bt + V(15, -82), bt + V(15, 0), bt + V(-15, 0)], hexc("#3F6E8F"), 4)
        cv0.part([bt + V(-9, -96), bt + V(9, -96), bt + V(9, -82), bt + V(-9, -82)], R.WHITE, 3)
        cv0.fill([bt + V(-15, -55), bt + V(15, -55), bt + V(15, -38), bt + V(-15, -38)], hexc("#5D8CAE"))
        self.rim = [(WARM, math.pi * 0.62, math.pi * 1.25), (COOL, -math.pi * 0.40, math.pi * 0.18)]
        self.marks = {"mat": {"kind": "stand", "x": W * 0.50, "y": ground, "zoom": 1.30, "frame": (W * 0.5, H * 0.52)},
                      "left": {"kind": "stand", "x": W * 0.21, "y": ground, "zoom": 1.30},
                      "right": {"kind": "stand", "x": W * 0.79, "y": ground, "zoom": 1.30}}
        self.centre = (W * 0.5, H * 0.52)
        return cv0.img.copy()

    def back(self, cv, t, state):
        if state.get("clock_given"):   # (the shot's own time, over the clip's)
            R.clock(cv, W * 0.79, H * 0.17, 0.085 * H, state["clock"])


# --- his bathroom: the mirror (your script writer's prompt: the First Appearance and the Final Mirror) --------------------------
class Bathroom(Place):
    """His bathroom (2026-12-02): tiles, the sink, the mirror over it and a bare bulb. He stands at it with his back to us, his
    reflection in the glass (an action on the "mirror" mark: onehabit_actions). Night: the bulb's sickly light, the mirror
    cracked ("cracked") or not; dawn and day: the sun through a window on the left."""
    kind = "bathroom"
    S = 112.0
    GROUND = H * 0.985
    mirror = (W * 0.335, H * 0.065, W * 0.715, H * 0.625)      # the glass

    def draw(self):
        night = self.light in ("night", "dusk")
        self.night = night
        top, bottom = (hexc("#2E403C"), hexc("#1A2625")) if night else (hexc("#C3D3D2"), hexc("#8FA6A6"))
        line = hexc("#22312E") if night else hexc("#A5BBBA")
        cv0 = Canvas(W, H, SS, R.gradient(W, H, top, bottom, SS), 1.0)
        for k in range(1, 12):                                                  # the tiles
            y = H * 0.093 * k
            cv0.stroke([(0, y), (W, y)], line, 3, wobble=0.0)
        for r in range(12):
            for k in range(-1, 13):
                x = W * 0.083 * (k + 0.5 * (r % 2))
                cv0.stroke([(x, H * 0.093 * r), (x, H * 0.093 * (r + 1))], line, 3, wobble=0.0)
        if night:
            for x, y, r_, al in ((0.16, 0.50, 60, 0.20), (0.88, 0.20, 44, 0.16), (0.09, 0.83, 70, 0.22)):   # (damp on the wall)
                cv0.fill(ell(W * x, H * y, r_, r_ * 0.7, 30), hexc("#0E1514"), al)
        else:                                                                   # a window on the left, its sun
            x0, y0, x1, y1 = W * 0.045, H * 0.10, W * 0.185, H * 0.50
            F.vgrad(cv0, x0, y0, x1, y1, hexc("#BFD8EA"), hexc("#F8D9A6"), 16)
            F.skyline(cv0, x0, y0, x1, y1, hexc("#8FA0B4"), heights=[(0.0, 0.30, 0.14), (0.35, 0.25, 0.22), (0.70, 0.30, 0.16)])
            F.window_frame(cv0, x0, y0, x1, y1, ymid=y0 + (y1 - y0) * 0.5)
            cv0.light([(x0, y0), (x1, y0), (W * 0.80, H * 0.98), (W * 0.34, H * 0.98)], hexc("#FFC46A"), 0.20, 60)
        mx0, my0, mx1, my1 = self.mirror
        frame = hexc("#1A2023") if night else hexc("#6E7F80")
        cv0.part([(mx0 - 18, my0 - 18), (mx1 + 18, my0 - 18), (mx1 + 18, my1 + 18), (mx0 - 18, my1 + 18)], frame, 6)
        F.vgrad(cv0, mx0, my0, mx1, my1, hexc("#101A1B") if night else hexc("#B4C6C6"), hexc("#0A1011") if night else
                hexc("#8DA3A3"), 24)                                              # what it shows: the wall behind him, a door
        dx0, dx1 = mx0 + (mx1 - mx0) * 0.06, mx0 + (mx1 - mx0) * 0.30
        cv0.fill([(dx0, my0 + 50), (dx1, my0 + 50), (dx1, my1), (dx0, my1)], hexc("#0C1415") if night else hexc("#A58D70"))
        cv0.stroke([(dx0, my1), (dx0, my0 + 50), (dx1, my0 + 50), (dx1, my1)], hexc("#182324") if night else hexc("#7F6A52"), 4,
                   wobble=0.0)
        for k in range(1, 6):
            y = my0 + (my1 - my0) * k / 6
            cv0.stroke([(dx1 + 6, y), (mx1, y)], hexc("#0E1718") if night else hexc("#A5B8B8"), 2.5, wobble=0.0)
        if not night:
            cv0.light([(mx0, my0), (mx0 + 120, my0), (mx1 - 60, my1), (mx0 + 200, my1)], hexc("#FFD9A0"), 0.16, 40)
        bx, by = W * 0.525, H * 0.022                                           # the bare bulb
        cv0.stroke([(bx, -5), (bx, by - 10)], INK, 5, wobble=0.0)
        cv0.part([(bx - 11, by - 14), (bx + 11, by - 14), (bx + 9, by + 2), (bx - 9, by + 2)], hexc("#2A2E30"), 4)
        cv0.part(ell(bx, by + 18, 17, 20, 30), hexc("#E9EFA0") if night else hexc("#C9CDBE"), 4)
        if night:
            cv0.glow(bx, by + 18, 300, hexc("#B4C254"), 0.55, ry=170)
            cv0.light([(bx - 26, by + 20), (bx + 26, by + 20), (W * 0.82, H * 0.99), (W * 0.22, H * 0.99)], hexc("#9FB04A"),
                      0.15, 60)
        sx0, sx1, sy = W * 0.255, W * 0.795, H * 0.712                           # the shelf with the sink
        cv0.part([(sx0, sy), (sx1, sy), (sx1 + 16, sy + 46), (sx0 - 16, sy + 46)], hexc("#3B4644") if night else hexc("#E9EDEA"), 6)
        cv0.part([(sx0 - 16, sy + 46), (sx1 + 16, sy + 46), (sx1 + 10, H + 10), (sx0 - 10, H + 10)],
                 hexc("#222B2A") if night else hexc("#C9D2CF"), 6)
        cv0.part(ell(W * 0.525, sy + 26, W * 0.115, 26, 60), hexc("#59655F") if night else hexc("#F6F8F5"), 5)
        cv0.part(ell(W * 0.525, sy + 28, W * 0.098, 18, 60), hexc("#27302E") if night else hexc("#CBD6D4"), 4)
        fx = W * 0.525                                                           # the tap
        cv0.part(R.tube([(fx, sy + 4), (fx, sy - 40), (fx + 4, sy - 54), (fx + 32, sy - 52), (fx + 40, sy - 34)],
                        [9, 9, 9, 8, 7]), hexc("#8E979C"), 4)
        for sd in (-1, 1):
            cv0.part(ell(fx + sd * 46, sy - 6, 13, 9, 20), hexc("#7B848A"), 4)
        cx, cy = W * 0.705, sy + 8                                               # a cup with a toothbrush
        cv0.part([(cx - 22, cy - 56), (cx + 22, cy - 56), (cx + 17, cy), (cx - 17, cy)], hexc("#8C877D") if night else
                 hexc("#E3A52E"), 4)
        cv0.stroke([(cx - 6, cy - 52), (cx - 24, cy - 112)], hexc("#B5566E"), 7, wobble=0.0)
        cv0.part([(cx - 32, cy - 130), (cx - 18, cy - 134), (cx - 14, cy - 108), (cx - 28, cy - 104)], hexc("#E6E1D6"), 3)
        tx0, tx1 = W * 0.845, W * 0.905                                         # a towel on its rail
        cv0.stroke([(W * 0.825, H * 0.535), (W * 0.925, H * 0.535)], hexc("#7B848A"), 8, wobble=0.0)   # (low: never a hat on him)
        towel = catmull([(tx0, H * 0.533), (tx1, H * 0.533), (tx1 + 5, H * 0.75), (tx1 - 8, H * 0.83), (tx0 + 14, H * 0.815),
                         (tx0 - 4, H * 0.72)], closed=True, n=6)
        cv0.part(towel, hexc("#5A3E42") if night else hexc("#3F8FA0"), 5)
        cv0.stroke([(tx0 + 18, H * 0.56), (tx0 + 24, H * 0.77)], hexc("#432E32") if night else hexc("#2F7482"), 3.5)
        warm = hexc("#C9D46A") if night else hexc("#FFD9A0")
        self.rim = [(warm, -math.pi * 0.85, -math.pi * 0.25)]
        self.marks = {"mirror": {"kind": "mirror", "x": W * 0.535, "y": H * 0.335 + 5.25 * self.S, "zoom": 1.28,
                                 "frame": (W * 0.525, H * 0.475)},
                      "stand": {"kind": "stand", "x": W * 0.86, "y": self.GROUND, "zoom": 1.2}}
        self.centre = (W * 0.5, H * 0.5)
        self.cracks = self._cracks() if self.spec.get("cracked") else []
        return cv0.img.copy()

    def _cracks(self):
        """The mirror's cracks: lines out of where it was hit, broken by rings."""
        mx0, my0, mx1, my1 = self.mirror
        at = V(mx0 + (mx1 - mx0) * 0.23, my0 + (my1 - my0) * 0.24)
        rng = np.random.default_rng(31)
        out = []
        for k in range(10):
            a = k / 10 * 2 * math.pi + rng.uniform(-0.2, 0.2)
            p, pts = at, [at]
            reach = rng.uniform(180, 520)
            for j in range(5):
                a += rng.uniform(-0.22, 0.22)
                p = p + V(math.cos(a), math.sin(a)) * reach / 5
                pts.append(p)
                if not (mx0 < p[0] < mx1 and my0 < p[1] < my1):
                    break
            out.append((np.array([V(np.clip(q[0], mx0, mx1), np.clip(q[1], my0, my1)) for q in pts]), 2.6))
        for rad in (34, 82):
            out.append((np.array([at + V(math.cos(a), math.sin(a)) * rad * rng.uniform(0.8, 1.2)
                                  for a in np.linspace(0, 2 * math.pi, 9)]), 1.8))
        return out

    def glass(self, cv, state, t):
        """What's over his reflection: the glass's shine, its cracks (state["crack"]: how far it has cracked, 0-1)."""
        mx0, my0, mx1, my1 = self.mirror
        for a, w in ((0.60, 0.050), (0.71, 0.022)):
            x = mx0 + (mx1 - mx0) * a
            poly = [(x, my0), (x + (mx1 - mx0) * w, my0), (x + (mx1 - mx0) * (w - 0.26), my1), (x - (mx1 - mx0) * 0.26, my1)]
            cv.fill(poly, hexc("#DCE8EA"), 0.05 if self.night else 0.14)
        crack = state.get("crack", 0.0)
        for pts, w in self.cracks + (self._cracks() if crack > 0 and not self.cracks else []):
            n = len(pts) if self.cracks else max(2, int(len(pts) * min(1.0, crack)))
            cv.stroke(pts[:n], hexc("#05080A"), w * 2.2, alpha=0.7, wobble=0.0)
            cv.stroke(pts[:n] + V(1.2, 1.2), hexc("#B9C6C8"), w, alpha=0.75, wobble=0.0)


# --- where he faces his shadow (the test clip_fight's room) -----------------------------------------------------------------
class InnerRoom(Place):
    """Where he faces his shadow at his transformation and denies it (the test clip_fight's room; no fighting since
    2026-12-02): a dark room split by two lights, his cool blue on the left and its red on the right, dust in the light.
    The red flares as it looms (state["flare"], 0-1) and fades out once it's gone (state["calm"], 0-1); the glow on the
    floor under each of them follows where they stand (state["hero_x"], ["shadow_x"])."""
    kind = "inner_room"
    S = 96.0
    GROUND = H * 0.865

    def _room(self, red):
        cv = Canvas(W, H, SS, R.gradient(W, H, hexc("#111821"), hexc("#0A0D11"), SS), 1.0)
        fy = H * 0.70
        F.vgrad(cv, 0, fy, W, H, hexc("#0E1216"), hexc("#07080A"), 14)
        cv.stroke([(0, fy), (W, fy)], hexc("#1A2129"), 4, wobble=0.0)
        cv.glow(W * 0.26, H * 0.46, W * 0.52, hexc("#0B3D4A"), 0.55 + 0.20 * (1 - red), ry=H * 0.70)
        cv.light([(W * 0.30, 0), (W * 0.36, 0), (W * 0.44, fy), (W * 0.24, fy)], hexc("#2AA7B8"), 0.05, 40)
        if red > 0:
            cv.glow(W * 0.74, H * 0.46, W * 0.52, hexc("#4E0C14"), 0.62 * red, ry=H * 0.70)
            cv.light([(W * 0.64, 0), (W * 0.70, 0), (W * 0.76, fy), (W * 0.56, fy)], hexc("#C0303A"), 0.05 * red, 40)
        return cv.img.copy()

    def draw(self):
        self.bg_red, self.bg_calm = self._room(1.0), self._room(0.0)
        rng = np.random.default_rng(7)
        self.motes = [(rng.uniform(0, W), rng.uniform(0, H * 0.8), rng.uniform(-8, 8), rng.uniform(-14, -4),
                       rng.uniform(1.2, 2.6)) for _ in range(40)]
        self.marks = {"hero": {"kind": "stand", "x": W * 0.385, "y": self.GROUND, "zoom": 1.10},
                      "shadow": {"kind": "stand", "x": W * 0.615, "y": self.GROUND, "zoom": 1.10}}
        self.centre = (W * 0.5, H * 0.53)
        self.rim = [(COOL, math.pi * 0.62, math.pi * 1.25), (WARM, -math.pi * 0.40, math.pi * 0.10)]
        return self.bg_red

    def back(self, cv, t, state):
        calm = state.get("calm", 0.0)
        if calm > 0:
            cv.img = self.bg_calm.copy() if calm >= 1 else cv2.addWeighted(self.bg_red, 1 - calm, self.bg_calm, calm, 0)
        S = state.get("S", self.S)   # (the glow on the floor under each: the clip's W * 0.17 at its size, 96)
        cv.glow(state.get("hero_x", W * 0.385), self.GROUND, 3.4 * S, hexc("#137C8E"), 0.30, ry=H * 0.04)
        if calm < 1:
            cv.glow(state.get("shadow_x", W * 0.615), self.GROUND, 3.4 * S, hexc("#8E1A22"), 0.30 * (1 - calm),
                    ry=H * 0.04)
        flare = state.get("flare", 0.0)
        if flare > 0.01:   # (its red light flaring as it looms over him)
            cv.glow(state.get("shadow_x", W * 0.615), H * 0.46, W * 0.36, hexc("#6A0F1A"), 0.35 * flare * (1 - calm),
                    ry=H * 0.60)
        for mx, my, vx, vy, r in self.motes:   # dust in the light
            p = V((mx + vx * t) % W, (my + vy * t) % (H * 0.8))
            cv.fill(ell(p[0], p[1], r, r, 8), hexc("#9FB8C4"), 0.25)


# --- a street at dawn (the test clip_run) ---------------------------------------------------------------------------------
class Street(Place):
    """A street at dawn (the test clip_run): the sky going from night to the sunrise, the far city, trees and lamps, a
    fence, the pavement, the kerb and the road. What's near moves past faster than what's far as he runs
    (state["scroll"]: how far he has run, px)."""
    kind = "street"
    S = 100.0
    GROUND = H * 0.865

    def draw(self):
        cv0 = Canvas(W, H, SS, R.gradient(W, H, hexc("#16264A"), hexc("#16264A"), SS), 1.0)
        F.vgrad(cv0, 0, 0, W, H * 0.36, hexc("#1C2B50"), hexc("#5A5C8C"), 20)
        F.vgrad(cv0, 0, H * 0.36, W, H * 0.72, hexc("#5A5C8C"), hexc("#F2A866"), 24, 1.3)
        rng = np.random.default_rng(21)
        for _ in range(22):
            sx, sy, r = rng.uniform(0, W), rng.uniform(0, H * 0.22), rng.uniform(1.0, 2.0)
            cv0.fill(ell(sx, sy, r, r, 8), hexc("#DDE6F2"), rng.uniform(0.15, 0.4))
        self.builds, x = [], 0.0
        while x < 2600:
            w_ = rng.uniform(70, 180)
            self.builds.append((x, w_, rng.uniform(0.05, 0.17) * H, [(rng.uniform(0.15, 0.85), rng.uniform(0.1, 0.9))
                                                                     for _ in range(int(rng.integers(0, 5)))]))
            x += w_ + rng.uniform(0, 24)
        self.mids = [(0, "tree", 1.0), (330, "lamp", 1.0), (580, "tree", 0.8), (930, "tree", 1.15), (1260, "lamp", 1.0),
                     (1520, "tree", 0.9)]
        self.marks = {"run": {"kind": "run", "x": W * 0.40, "y": self.GROUND, "zoom": 1.25},
                      "stand": {"kind": "stand", "x": W * 0.42, "y": self.GROUND, "zoom": 1.30},
                      "right": {"kind": "stand", "x": W * 0.64, "y": self.GROUND, "zoom": 1.30}}
        self.centre = (W * 0.5, H * 0.5)
        self.rim = [(WARM, -math.pi * 0.40, math.pi * 0.22), (COOL, math.pi * 0.62, math.pi * 1.25)]
        return cv0.img.copy()

    @staticmethod
    def _tiles(offset, period, width):
        x0 = -(offset % period)
        return [x0 + k * period for k in range(-1, int((W + width) / period) + 3)]

    def back(self, cv, t, state):
        s = state.get("scroll", 0.0)
        sun_y, glow = F.kv(t, [(0, H * 0.60), (10, H * 0.50)]), F.kv(t, [(0, 0.55), (10, 0.90)])
        cv.glow(W * 0.80, sun_y, 560, hexc("#F2A866"), 0.55 * glow, ry=240)
        cv.glow(W * 0.80, sun_y, 170, hexc("#FFE0AA"), glow)
        cv.fill(ell(W * 0.80, sun_y, 34, 34, 40), hexc("#FFF2DA"))
        base_y = H * 0.70
        for x0 in self._tiles(0.10 * s, 2600, 0):                              # the far city
            for bx, bw, bh, wins in self.builds:
                X0 = x0 + bx
                if X0 > W or X0 + bw < 0:
                    continue
                cv.fill([(X0, base_y - bh), (X0 + bw, base_y - bh), (X0 + bw, base_y), (X0, base_y)], hexc("#262F44"))
                for wx, wy in wins:
                    cv.fill(ell(X0 + wx * bw, base_y - bh + wy * bh, 3, 4, 8), hexc("#E2B865"), 0.8)
        cv.fill([(0, base_y), (W, base_y), (W, H * 0.80), (0, H * 0.80)], hexc("#1D2434"))
        lamp_on = F.kv(t, [(0, 0.55), (10, 0.25)])
        for x0 in self._tiles(0.45 * s, 1900, 200):                            # trees and lamps
            for mx, kind, sc in self.mids:
                X = x0 + mx
                if X < -260 or X > W + 260:
                    continue
                if kind == "tree":
                    cv.part([(X - 9 * sc, H * 0.80), (X + 9 * sc, H * 0.80), (X + 7 * sc, H * 0.62), (X - 7 * sc, H * 0.62)],
                            hexc("#151B24"), 4)
                    for dx, dy, r in ((-60, -0.66, 78), (55, -0.67, 72), (0, -0.78, 92), (-20, -0.62, 64), (40, -0.60, 60)):
                        cv.fill(ell(X + dx * sc, H * 0.80 + dy * 0.38 * H * sc - 0.02 * H, r * sc, r * 0.86 * sc, 30),
                                hexc("#1A2630"))
                    cv.stroke(ell(X, H * 0.80 - 0.30 * H * sc, 118 * sc, 100 * sc, 40, a0=-0.9, a1=0.5), hexc("#3A3F4A"),
                              3.5, wobble=0.1)
                else:
                    cv.part([(X - 6, H * 0.80), (X + 6, H * 0.80), (X + 6, H * 0.36), (X - 6, H * 0.36)], hexc("#141921"), 4)
                    cv.stroke(catmull([(X, H * 0.36), (X + 22, H * 0.33), (X + 58, H * 0.335)], n=6), hexc("#141921"), 9)
                    cv.part([(X + 40, H * 0.33), (X + 84, H * 0.33), (X + 76, H * 0.355), (X + 48, H * 0.355)],
                            hexc("#1E2430"), 4)
                    cv.glow(X + 62, H * 0.36, 90, hexc("#F5A623"), lamp_on, ry=60)
        fy0, fy1 = H * 0.735, H * 0.80                                          # the fence along the pavement
        for x0 in self._tiles(0.85 * s, 96, 20):
            cv.part([(x0 - 5, fy0), (x0 + 5, fy0), (x0 + 5, fy1), (x0 - 5, fy1)], hexc("#2B3445"), 3)
        for yy in (fy0 + 10, fy0 + 34):
            cv.stroke([(-10, yy), (W + 10, yy)], hexc("#2B3445"), 6, wobble=0.0)
        cv.fill([(0, H * 0.795), (W, H * 0.795), (W, H * 0.90), (0, H * 0.90)], hexc("#4C5264"))   # the pavement
        cv.stroke([(0, H * 0.797), (W, H * 0.797)], hexc("#5F6679"), 4, wobble=0.0)
        for x0 in self._tiles(1.0 * s, 170, 40):
            cv.stroke([(x0, H * 0.797), (x0 + 30, H * 0.90)], hexc("#3B4152"), 3, wobble=0.0)
        cv.fill([(0, H * 0.90), (W, H * 0.90), (W, H * 0.918), (0, H * 0.918)], hexc("#70768A"))      # the kerb, the road
        cv.fill([(0, H * 0.918), (W, H * 0.918), (W, H), (0, H)], hexc("#20242C"))
        cv.stroke([(0, H * 0.918), (W, H * 0.918)], INK, 4, wobble=0.0)
        for x0 in self._tiles(1.3 * s, 280, 140):
            cv.fill([(x0, H * 0.957), (x0 + 130, H * 0.957), (x0 + 128, H * 0.967), (x0 - 2, H * 0.967)], hexc("#B5AE9E"),
                    0.8)
        cv.glow(W * 0.86, H * 0.84, 820, hexc("#F2A866"), 0.16, ry=200)          # the low sun on the ground


KINDS = {"desk_room": DeskRoom, "bed": Bed, "bedroom": Bedroom, "kitchen": Kitchen, "hallway": Hallway, "gym": Gym,
         "inner_room": InnerRoom, "street": Street, "bathroom": Bathroom}


def build(spec: dict | None, seed: int = 1) -> Place:
    import onehabit_town   # (the rest of the world, 2026-12-02)
    import onehabit_work
    import onehabit_world

    kind = str((spec or {}).get("kind") or "bedroom")
    more = {**onehabit_world.KINDS, **onehabit_town.KINDS, **onehabit_work.KINDS}
    return (KINDS.get(kind) or more.get(kind) or Bedroom)(spec, seed)
