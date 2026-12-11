"""
The world's school and town (your script writer's prompt, section 10; 2026-12-02), in the clips' style: a classroom, a canteen,
the school's front, a bus stop, inside a bus, a back alley, a stairwell, a park, a rooftop, a bar, a shop, a petrol station,
a doctor's room, the street by day, at night and in the rain. Each is an onehabit_world.World.
"""

import math

import numpy as np

import onehabit_fx as F
import onehabit_objects as OB
import onehabit_rig as R
import onehabit_sets as ST
from onehabit_rig import COOL, INK, WARM, Canvas, V, catmull, ell, hexc
from onehabit_world import World

W, H, SS = F.W, F.H, F.SS


class Outside(World):
    """Outdoors: the sky at its light, rain when it rains."""
    GROUND = H * 0.90
    FLOOR = H * 0.80
    skies = {"night": ("#0B1424", "#22324C"), "dawn": ("#4A5C8C", "#F2A866"), "day": ("#7FB2DA", "#D6E6EE")}

    def sky(self, seed=5, city=True, base=None):
        top, low = self.skies[self.light]
        if self.weather == "rain":
            top, low = ("#0B1119", "#1E2834") if self.night else ("#4E5E6E", "#8A98A4")
        cv = Canvas(W, H, SS, R.gradient(W, H, hexc(top), hexc(top), SS), 1.0)
        F.vgrad(cv, 0, 0, W, self.FLOOR, hexc(top), hexc(low), 30, 1.2)
        rng = np.random.default_rng(seed)
        if self.night and self.weather != "rain":
            for _ in range(30):
                cv.fill(ell(rng.uniform(0, W), rng.uniform(0, H * 0.35), 1.8, 1.8, 8), hexc("#DDE6F2"), 0.35)
            cv.glow(W * 0.80, H * 0.14, 170, hexc("#3A5577"), 0.5)
            cv.fill(ell(W * 0.80, H * 0.14, 34, 34, 40), hexc("#E9E6DC"))
        elif self.light == "dawn" and self.weather != "rain":
            cv.glow(W * 0.72, H * 0.62, 520, hexc("#F2A866"), 0.6, ry=260)
            cv.fill(ell(W * 0.72, H * 0.60, 40, 40, 40), hexc("#FFF2DA"))
        elif self.weather != "rain":
            for cx, cy, r in ((0.16, 0.14, 60), (0.22, 0.12, 80), (0.28, 0.15, 56), (0.70, 0.22, 64), (0.76, 0.20, 84)):
                cv.fill(ell(W * cx, H * cy, r * 1.5, r * 0.62, 30), hexc("#F2F5F7"), 0.9)
        if city:
            col = {"night": "#131B28", "dawn": "#3D4556", "day": "#8FA3B6"}[self.light]
            F.skyline(cv, 0, H * 0.30, W, base or self.FLOOR, hexc(col), lit=hexc("#C9A25A") if self.night else None, seed=seed,
                      heights=[(0.0, 0.12, 0.40), (0.11, 0.10, 0.55), (0.20, 0.14, 0.35), (0.33, 0.09, 0.50), (0.41, 0.13, 0.30),
                               (0.53, 0.10, 0.46), (0.62, 0.12, 0.34), (0.73, 0.10, 0.58), (0.82, 0.18, 0.40)])
        self.rim = {"night": [(COOL, math.pi * 0.62, math.pi * 1.25)], "dawn": [(hexc("#F2A866"), -math.pi * 0.40, math.pi * 0.22)],
                    "day": [(hexc("#F2F5F7"), -math.pi * 0.85, -math.pi * 0.25)]}[self.light]
        self.drops = [(rng.uniform(0, 1.1), rng.uniform(0, 1), rng.uniform(1300, 1800), rng.uniform(40, 80)) for _ in range(150)]
        return cv

    def tone(self, night, dawn, day):
        return hexc({"night": night, "dawn": dawn, "day": day}[self.light])

    def ground(self, cv, col0, col1, y=None):
        F.vgrad(cv, 0, y or self.FLOOR, W, H, col0, col1, 14)
        cv.stroke([(0, y or self.FLOOR), (W, y or self.FLOOR)], INK, 4, wobble=0.0)

    def front(self, cv, t, state):
        if self.weather != "rain":
            return
        for x, y, sp, ln in self.drops:
            yy = ((y * H + sp * t) % (H + ln)) - ln
            xx = W * x - 0.22 * yy
            cv.stroke([(xx, yy), (xx - 0.20 * ln, yy + ln)], hexc("#B9CCDD"), 2.4, alpha=0.42, wobble=0.0)
        for k in range(16):   # splashes on the ground
            u = (t * 2.2 + k * 0.37) % 1.0
            px, py = W * ((k * 0.137 + 0.05 * int(t * 2.2 + k * 0.37)) % 1.0), self.GROUND + 30 * ((k * 7) % 5) / 5
            cv.stroke(ell(px, py, 14 * u + 3, 4 * u + 1, 16), hexc("#B9CCDD"), 2, closed=True, alpha=0.5 * (1 - u), wobble=0.0)


def lamp_post(cv, x, base, lit):
    cv.part([(x - 7, base), (x + 7, base), (x + 6, base - 420), (x - 6, base - 420)], hexc("#141921"), 4)
    cv.stroke(catmull([(x, base - 418), (x + 26, base - 452), (x + 68, base - 448)], n=6), hexc("#141921"), 10)
    cv.part([(x + 48, base - 452), (x + 100, base - 452), (x + 92, base - 424), (x + 56, base - 424)], hexc("#1E2430"), 4)
    if lit:
        cv.glow(x + 74, base - 420, 150, hexc("#F5A623"), 0.75, ry=100)
        cv.light([(x + 56, base - 424), (x + 92, base - 424), (x + 230, base + 60), (x - 80, base + 60)], hexc("#F5A623"), 0.14, 40)


def tree(cv, x, base, s, col, trunk="#3A281A"):
    cv.part([(x - 12 * s, base), (x + 12 * s, base), (x + 9 * s, base - 220 * s), (x - 9 * s, base - 220 * s)], hexc(trunk), 4)
    for dx, dy, r in ((-70, -250, 86), (66, -255, 80), (0, -320, 100), (-24, -230, 72), (44, -225, 66)):
        cv.part(ell(x + dx * s, base + dy * s, r * s, r * 0.88 * s, 30), col, 4)


# --- school ---------------------------------------------------------------------------------------------------------------------------
class Classroom(World):
    """A classroom from its front: the pupils' desks, the window, the board behind them."""
    kind, look, S = "classroom", "warm", 98.0
    TOP = H * 0.745

    def paint(self):
        cv = ST.room(self.p, self.FLOOR, boards=True)
        cv.part([(W * 0.30, H * 0.09), (W * 0.74, H * 0.09), (W * 0.74, H * 0.43), (W * 0.30, H * 0.43)], hexc("#2E4A3C"), 8)
        cv.stroke([(W * 0.30, H * 0.09), (W * 0.74, H * 0.09), (W * 0.74, H * 0.43), (W * 0.30, H * 0.43)], hexc("#7D5B3D"), 10,
                  closed=True, wobble=0.0)
        for k in range(4):
            cv.stroke(catmull([(W * 0.34, H * (0.16 + 0.065 * k)), (W * 0.45, H * (0.155 + 0.065 * k)),
                               (W * (0.58 + 0.03 * (k % 3)), H * (0.16 + 0.065 * k))], n=6), hexc("#C9D6C9"), 4, alpha=0.6)
        ST.window(cv, W * 0.03, H * 0.10, W * 0.20, H * 0.55, "day", 6, spill=[(W * 0.48, H * 0.98), (W * 0.16, H * 0.98)])
        R.clock(cv, W * 0.83, H * 0.12, 0.07 * H, "10:30")
        ST.door(cv, W * 0.86, W * 0.96, H * 0.24, self.FLOOR, hexc("#7D5B3D"), glass=True)
        self.front_piece(cv, -20, W + 20)
        y = H * 0.80
        self.marks = {"desk": {"kind": "table", "x": W * 0.5, "y": y, "zoom": 1.35, "frame": (W * 0.5, H * 0.56)},
                      "desk_left": {"kind": "table", "x": W * 0.26, "y": y, "zoom": 1.35},
                      "desk_right": {"kind": "table", "x": W * 0.74, "y": y, "zoom": 1.35},
                      "board": {"kind": "stand", "x": W * 0.64, "y": H * 0.93, "zoom": 1.2, "behind": True}}
        self.centre = (W * 0.5, H * 0.52)
        return cv.img.copy()

    def front_piece(self, cv, x0, x1):
        for x in (0.26, 0.5, 0.74):
            a, b = W * (x - 0.10), W * (x + 0.10)
            ST.counter_front(cv, a, b, self.TOP, 46, self.TOP + 84, "#B08A58")
            for fx in (a + 14, b - 14):
                cv.part([(fx - 7, self.TOP + 84), (fx + 7, self.TOP + 84), (fx + 7, H + 10), (fx - 7, H + 10)], hexc("#3A4048"), 4)
        OB.notebook(cv, (W * 0.53, self.TOP + 24), 46, 1.45)


class Canteen(World):
    """A school or work canteen: the long table across, trays, people behind it, the serving hatch."""
    kind, look, S = "canteen", "warm", 100.0
    TOP = H * 0.745

    def paint(self):
        cv = ST.room(self.p, self.FLOOR)
        cv.part([(W * 0.60, H * 0.16), (W * 0.93, H * 0.16), (W * 0.93, H * 0.50), (W * 0.60, H * 0.50)], hexc("#3A4650"), 6)
        cv.glow(W * 0.765, H * 0.30, 320, hexc("#FFE2B0"), 0.30)
        cv.part([(W * 0.59, H * 0.50), (W * 0.94, H * 0.50), (W * 0.94, H * 0.535), (W * 0.59, H * 0.535)], hexc("#A9B1BD"), 5)
        for k in range(4):
            OB.tray(cv, (W * (0.645 + 0.08 * k), H * 0.475), 40)
        ST.window(cv, W * 0.05, H * 0.10, W * 0.22, H * 0.46, "day", 8)
        ST.window(cv, W * 0.27, H * 0.10, W * 0.44, H * 0.46, "day", 3)
        for k in range(3):
            x = W * (0.2 + 0.3 * k)
            cv.part([(x - 120, 0), (x + 120, 0), (x + 120, 18), (x - 120, 18)], hexc("#F5F8F4"), 3)
            cv.glow(x, 20, 240, hexc("#FFE2B0"), 0.22, ry=110)
        self.front_piece(cv, -20, W + 20)
        y = H * 0.80
        self.marks = {"table": {"kind": "table", "x": W * 0.5, "y": y, "zoom": 1.35, "frame": (W * 0.5, H * 0.56)},
                      "left": {"kind": "table", "x": W * 0.27, "y": y, "zoom": 1.35},
                      "right": {"kind": "table", "x": W * 0.73, "y": y, "zoom": 1.35},
                      "stand": self.stand(0.12, behind=True), "stand_right": self.stand(0.88, behind=True)}
        return cv.img.copy()

    def front_piece(self, cv, x0, x1):
        ST.counter_front(cv, x0, x1, self.TOP, 70, H * 0.865, "#8E979C")
        for x in (0.27, 0.5, 0.73):
            cv.part([(W * x - 90, self.TOP + 14), (W * x + 90, self.TOP + 14), (W * x + 104, self.TOP + 58), (W * x - 104, self.TOP + 58)],
                    hexc("#A33A2B"), 4)
            OB.apple(cv, (W * x - 44, self.TOP + 24), 80)
            OB.coffee(cv, (W * x + 52, self.TOP + 16), 80)


class SchoolYard(Outside):
    """Outside the school: its front with its doors and steps, the gate, a yellow bus."""
    kind, S = "school_yard", 96.0

    def paint(self):
        cv = self.sky(4, city=False)
        wall = self.tone("#3A2E2C", "#8A6A58", "#B0765E")
        cv.part([(W * 0.06, H * 0.20), (W * 0.66, H * 0.20), (W * 0.66, self.FLOOR), (W * 0.06, self.FLOOR)], wall, 6)
        cv.part([(W * 0.26, H * 0.10), (W * 0.46, H * 0.10), (W * 0.46, self.FLOOR), (W * 0.26, self.FLOOR)], R.scaled(wall, 1.1), 6)
        cv.part([(W * 0.25, H * 0.10), (W * 0.36, H * 0.02), (W * 0.47, H * 0.10)], R.scaled(wall, 0.8), 6)
        for x in (0.09, 0.17, 0.50, 0.58):
            for y in (0.27, 0.50):
                ST.window(cv, W * x, H * y, W * (x + 0.055), H * (y + 0.15), self.light, int(x * 90))
        ST.door(cv, W * 0.315, W * 0.36, H * 0.50, self.FLOOR, hexc("#3A5566"), True)
        ST.door(cv, W * 0.362, W * 0.407, H * 0.50, self.FLOOR, hexc("#3A5566"), True)
        cv.part([(W * 0.29, self.FLOOR - 10), (W * 0.43, self.FLOOR - 10), (W * 0.45, self.FLOOR + 20), (W * 0.27, self.FLOOR + 20)],
                hexc("#8E8A82"), 4)
        self.ground(cv, self.tone("#262B30", "#6E6658", "#8E8778"), self.tone("#14171A", "#4E483E", "#6E685A"))
        bx0, bx1, by0, by1 = W * 0.70, W * 1.02, H * 0.44, H * 0.82                  # the bus
        cv.part(F.rrect(((bx0 + bx1) / 2, (by0 + by1) / 2), bx1 - bx0, by1 - by0, 30), hexc("#E3A52E") if not self.night else
                hexc("#8A6420"), 7)
        for k in range(4):
            cv.part([(bx0 + 30 + 138 * k, by0 + 44), (bx0 + 140 + 138 * k, by0 + 44), (bx0 + 140 + 138 * k, by0 + 150),
                     (bx0 + 30 + 138 * k, by0 + 150)], hexc("#2A3A4A"), 4)
        cv.stroke([(bx0 + 6, by0 + 210), (bx1, by0 + 210)], INK, 9, wobble=0.0)
        for wx in (bx0 + 130, bx0 + 460):
            cv.part(ell(wx, by1 + 2, 56, 56, 40), hexc("#15171C"), 6)
            cv.part(ell(wx, by1 + 2, 24, 24, 30), hexc("#8E979C"), 4)
        self.marks = {"centre": self.stand(0.40), "left": self.stand(0.22), "right": self.stand(0.58), "far_right": self.stand(0.74),
                      "ground": {"kind": "floor", "x": W * 0.40, "y": self.GROUND, "zoom": 1.3}}
        self.centre = (W * 0.5, H * 0.53)
        return cv.img.copy()


# --- town ------------------------------------------------------------------------------------------------------------------------------
class TownStreet(Outside):
    """A street by day, at night, in the rain: shop fronts, lamps, the pavement, the road."""
    kind, S = "town_street", 100.0
    FLOOR = H * 0.765

    def paint(self):
        cv = self.sky(7)
        rng = np.random.default_rng(11)
        x = -40.0
        cols = ("#4A3A36", "#3A4650", "#54483A", "#3E3A50") if self.night else ("#B0765E", "#8FA0AE", "#C2A67E", "#9A86A0")
        k = 0
        while x < W:
            w_ = rng.uniform(300, 400)
            c = hexc(cols[k % 4])
            cv.part([(x, H * 0.16 + 40 * (k % 2)), (x + w_, H * 0.16 + 40 * (k % 2)), (x + w_, self.FLOOR), (x, self.FLOOR)], c, 5)
            for j in range(2):
                wx = x + w_ * (0.14 + 0.44 * j)
                cv.part([(wx, H * 0.26), (wx + w_ * 0.26, H * 0.26), (wx + w_ * 0.26, H * 0.42), (wx, H * 0.42)],
                        hexc("#D9B45A") if self.night and (j + k) % 2 else hexc("#22303E") if self.night else hexc("#BFD8EA"), 4)
            cv.part([(x + 14, H * 0.52), (x + w_ - 14, H * 0.52), (x + w_ - 14, self.FLOOR), (x + 14, self.FLOOR)], R.scaled(c, 0.6), 5)
            cv.fill([(x + 34, H * 0.57), (x + w_ * 0.64, H * 0.57), (x + w_ * 0.64, self.FLOOR - 24), (x + 34, self.FLOOR - 24)],
                    hexc("#E3B45A") if self.night else hexc("#A9C8DE"))
            if self.night:
                cv.glow(x + w_ * 0.35, H * 0.68, 220, hexc("#F5A623"), 0.22)
            awn = [(x + 6, H * 0.52), (x + w_ - 6, H * 0.52), (x + w_ + 12, H * 0.575), (x - 12, H * 0.575)]
            cv.part(awn, hexc(("#A33A2B", "#2F6048", "#B38A2C", "#3F6FA8")[k % 4]), 4)
            x += w_
            k += 1
        self.ground(cv, self.tone("#3A4150", "#6A6672", "#8E9098"), self.tone("#232A36", "#4A4854", "#6E7078"))
        cv.fill([(0, H * 0.93), (W, H * 0.93), (W, H), (0, H)], self.tone("#14171D", "#2E2E36", "#4A4C54"))
        cv.stroke([(0, H * 0.93), (W, H * 0.93)], INK, 5, wobble=0.0)
        if self.weather == "rain":
            for px, rx in ((0.2, 120), (0.55, 170), (0.83, 110)):
                cv.fill(ell(W * px, H * 0.90, rx, 14, 40), hexc("#8FA8C2"), 0.25)
        for lx in (0.10, 0.60):
            lamp_post(cv, W * lx, self.FLOOR + 18, self.night or self.weather == "rain")
        self.marks = {"stand": self.stand(0.42), "right": self.stand(0.64), "left": self.stand(0.22), "far_right": self.stand(0.82),
                      "run": {"kind": "run", "x": W * 0.40, "y": self.GROUND, "zoom": 1.25}}
        return cv.img.copy()


class BusStop(Outside):
    """A bus stop: its shelter, bench and sign by the road."""
    kind, S = "bus_stop", 102.0

    def paint(self):
        cv = self.sky(9)
        self.ground(cv, self.tone("#333A46", "#6A6672", "#8E9098"), self.tone("#1E242E", "#4A4854", "#6A6C74"))
        x0, x1, y0 = W * 0.24, W * 0.72, H * 0.22
        cv.fill([(x0, y0), (x1, y0), (x1, self.FLOOR + 10), (x0, self.FLOOR + 10)], hexc("#9FB8C4"), 0.28)
        cv.part([(x0 - 24, y0 - 26), (x1 + 24, y0 - 26), (x1 + 24, y0), (x0 - 24, y0)], hexc("#2A323C"), 6)
        for x in (x0, (x0 + x1) / 2, x1):
            cv.part([(x - 8, y0), (x + 8, y0), (x + 8, self.FLOOR + 20), (x - 8, self.FLOOR + 20)], hexc("#2A323C"), 4)
        if self.night:
            cv.glow((x0 + x1) / 2, y0 + 10, 420, hexc("#DCE6EE"), 0.35, ry=200)
        sy = self.GROUND - 1.50 * self.S
        cv.part([(W * 0.32, sy), (W * 0.66, sy), (W * 0.67, sy + 26), (W * 0.31, sy + 26)], hexc("#6E4E2C"), 5)
        for x in (0.35, 0.63):
            cv.part([(W * x - 8, sy + 26), (W * x + 8, sy + 26), (W * x + 8, self.GROUND - 20), (W * x - 8, self.GROUND - 20)],
                    hexc("#2A323C"), 4)
        cv.part([(W * 0.80 - 7, H * 0.20), (W * 0.80 + 7, H * 0.20), (W * 0.80 + 7, self.FLOOR + 24), (W * 0.80 - 7, self.FLOOR + 24)],
                hexc("#2A323C"), 4)
        cv.part(ell(W * 0.80, H * 0.19, 52, 52, 40), hexc("#3F6FA8"), 5)
        cv.part([(W * 0.80 - 26, H * 0.175), (W * 0.80 + 26, H * 0.175), (W * 0.80 + 26, H * 0.205), (W * 0.80 - 26, H * 0.205)],
                hexc("#F2F5F7"), 3)
        self.marks = {"bench": {"kind": "seat", "x": W * 0.49, "y": self.GROUND, "zoom": 1.35, "frame": (W * 0.49, H * 0.56)},
                      "stand": self.stand(0.16), "right": self.stand(0.86), "bench_left": {"kind": "seat", "x": W * 0.37,
                                                                                         "y": self.GROUND, "zoom": 1.35}}
        return cv.img.copy()


class Bus(World):
    """Inside a bus: a row of seats facing us by the windows, the city sliding past, a pole to hold."""
    kind, look, S = "bus", "cold", 106.0
    GROUND = H * 0.985

    def paint(self):
        night = self.night
        wall = hexc("#2A3440") if night else hexc("#7E8EA0")
        cv = Canvas(W, H, SS, R.gradient(W, H, wall, R.scaled(wall, 0.7), SS), 1.0)
        F.vgrad(cv, 0, H * 0.86, W, H, hexc("#1B2028"), hexc("#0F1217"), 8)
        self.wins = [(W * (0.04 + 0.235 * k), H * 0.10, W * (0.255 + 0.235 * k), H * 0.50) for k in range(4)]
        for x0, y0, x1, y1 in self.wins:
            cv.part(F.rrect(((x0 + x1) / 2, (y0 + y1) / 2), x1 - x0 + 22, y1 - y0 + 22, 26), hexc("#171C23"), 5)
        sy = self.GROUND - 1.78 * self.S
        for k in range(3):
            x = W * (0.25 + 0.25 * k)
            cv.part(catmull([(x - 130, sy + 40), (x - 126, sy - 190), (x - 80, sy - 230), (x + 80, sy - 230), (x + 126, sy - 190),
                             (x + 130, sy + 40)], closed=True, n=6), hexc("#2F4570") if night else hexc("#3F6FA8"), 6)
            cv.part([(x - 140, sy - 4), (x + 140, sy - 4), (x + 146, sy + 60), (x - 146, sy + 60)], hexc("#25375A") if night else
                    hexc("#335A8A"), 6)
        cv.part([(0, H * 0.045), (W, H * 0.045), (W, H * 0.062), (0, H * 0.062)], hexc("#C9B27A"), 4)
        self.marks = {"seat": {"kind": "seat", "x": W * 0.5, "y": self.GROUND, "zoom": 1.32, "frame": (W * 0.5, H * 0.55)},
                      "next": {"kind": "seat", "x": W * 0.75, "y": self.GROUND, "zoom": 1.32},
                      "seat_left": {"kind": "seat", "x": W * 0.25, "y": self.GROUND, "zoom": 1.32},
                      "aisle": {"kind": "stand", "x": W * 0.10, "y": self.GROUND, "zoom": 1.2}}
        self.centre = (W * 0.5, H * 0.53)
        return cv.img.copy()

    def back(self, cv, t, state):
        col = {"night": ("#0D1724", "#1C2C42", "#0A111B"), "dawn": ("#6A78A0", "#F3C890", "#4A5468"), "day": ("#8FBDDC", "#DCE7EE", "#7E93A8")}[self.light]
        for x0, y0, x1, y1 in self.wins:
            F.vgrad(cv, x0, y0, x1, y1, hexc(col[0]), hexc(col[1]), 8)
            for k in range(9):
                bx = ((k * 130 - 260 * t) % 1170) - 160 + x0 - 200
                h = 60 + 70 * ((k * 37) % 5) / 5
                a, b = max(x0, bx), min(x1, bx + 96)
                if b > a:
                    cv.fill([(a, y1 - h), (b, y1 - h), (b, y1), (a, y1)], hexc(col[2]))
                    if self.night and (k % 2):
                        cv.fill(ell(np.clip(bx + 40, x0, x1), y1 - h * 0.6, 4, 5, 8), hexc("#E0B45A"))
            if self.weather == "rain":
                for k in range(12):
                    yy = y0 + ((k * 61 + 190 * t) % (y1 - y0))
                    xx = x0 + ((k * 83) % int(x1 - x0))
                    cv.stroke([(xx, yy), (xx - 8, min(y1, yy + 26))], hexc("#B5C6D8"), 2.2, alpha=0.5, wobble=0.0)
            cv.stroke([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], INK, 6, closed=True, wobble=0.0)
        for px in (0.055, 0.945):
            cv.stroke([(W * px, H * 0.05), (W * px, H)], hexc("#C9B27A"), 12, wobble=0.0)


class Alley(Outside):
    """A back alley or loading dock: brick, a steel door, a dumpster."""
    kind, S = "alley", 100.0

    def paint(self):
        night = self.night
        brick, line = (hexc("#2E2624"), hexc("#231C1B")) if night else (hexc("#8A6252"), hexc("#75503F"))
        cv = self.sky(3, city=False)
        cv.fill([(0, 0), (W, 0), (W, self.FLOOR), (0, self.FLOOR)], brick)
        for r in range(18):
            y = H * 0.045 * r
            cv.stroke([(0, y), (W, y)], line, 3, wobble=0.0)
            for k in range(17):
                x = W * 0.0625 * (k + 0.5 * (r % 2))
                cv.stroke([(x, y), (x, y + H * 0.045)], line, 3, wobble=0.0)
        self.ground(cv, self.tone("#2A2C30", "#5E5A54", "#7E7A72"), self.tone("#15171A", "#3E3B36", "#565248"))
        ST.door(cv, W * 0.16, W * 0.255, H * 0.34, self.FLOOR, hexc("#4A5560"))
        lx, ly = W * 0.207, H * 0.26
        cv.part([(lx - 40, ly - 14), (lx + 40, ly - 14), (lx + 26, ly + 16), (lx - 26, ly + 16)], hexc("#2A2E35"), 4)
        if night:
            cv.glow(lx, ly + 16, 260, hexc("#F5A623"), 0.5, ry=190)
            cv.light([(lx - 26, ly + 16), (lx + 26, ly + 16), (W * 0.36, H), (W * 0.06, H)], hexc("#F5A623"), 0.13, 50)
        x0, x1 = W * 0.66, W * 0.92                                                  # the dumpster
        cv.part([(x0, H * 0.56), (x1, H * 0.56), (x1 - 24, self.FLOOR + 40), (x0 + 24, self.FLOOR + 40)], hexc("#2F6048") if not night
                else hexc("#1E3A30"), 7)
        cv.part([(x0 - 16, H * 0.52), (x1 + 16, H * 0.50), (x1 + 16, H * 0.555), (x0 - 16, H * 0.57)], hexc("#22262E"), 6)
        for k in range(4):
            xx = x0 + 60 + 110 * k
            cv.stroke([(xx, H * 0.60), (xx - 6, self.FLOOR + 14)], hexc("#1E4034"), 6, wobble=0.0)
        OB.bag(cv, (W * 0.615, self.FLOOR + 22), 130)
        ST.litter(cv, [(W * 0.44, H * 0.96), (W * 0.55, H * 0.87), (W * 0.10, H * 0.93)], 70, 5)
        self.marks = {"centre": self.stand(0.42), "left": self.stand(0.22), "right": self.stand(0.61), "wall": self.stand(0.80),
                      "ground": {"kind": "floor", "x": W * 0.45, "y": self.GROUND, "zoom": 1.3}}
        return cv.img.copy()


class Stairs(World):
    """A stairwell: a flight going up to the right, a landing."""
    kind, look, S = "stairs", "sick", 92.0
    GROUND = H * 0.94
    x0, y0, step_w, step_h, n = W * 0.24, H * 0.94, 118.0, 44.0, 8

    def paint(self):
        cv = ST.room(self.p, H * 0.94)
        R.window_blinds(cv, W * 0.08, H * 0.12, W * 0.20, H * 0.42, 6) if self.night else ST.window(
            cv, W * 0.08, H * 0.10, W * 0.20, H * 0.42, self.light, 5, spill=[(W * 0.52, H * 0.98), (W * 0.18, H * 0.98)])
        c = self.p["dark"]
        pts = [(self.x0, H + 10)]
        for k in range(self.n):
            x, y = self.x0 + self.step_w * k, self.y0 - self.step_h * (k + 1)
            pts += [(x, y + self.step_h), (x, y)]
        pts += [(W + 20, self.y0 - self.step_h * self.n), (W + 20, H + 10)]
        cv.part(pts, R.scaled(c, 0.9), 6)
        for k in range(self.n):
            x, y = self.x0 + self.step_w * k, self.y0 - self.step_h * (k + 1)
            cv.part([(x - 8, y), (x + self.step_w, y), (x + self.step_w, y + 14), (x - 8, y + 14)], R.scaled(c, 1.35), 4)
        rail = [(self.x0 + 10, self.y0 - 230), (self.x0 + self.step_w * self.n, self.y0 - self.step_h * self.n - 250)]
        cv.stroke(rail, hexc("#8E979C"), 14, wobble=0.0)
        for k in range(5):
            x = self.x0 + self.step_w * (0.3 + 2.1 * k)
            y = self.y0 - 230 - (x - self.x0) * self.step_h / self.step_w
            cv.stroke([(x, y), (x, y + 190)], hexc("#8E979C"), 7, wobble=0.0)
        cv.part([(W * 0.40, 0), (W * 0.58, 0), (W * 0.58, 18), (W * 0.40, 18)], hexc("#F5F8F4"), 3)
        cv.glow(W * 0.49, 20, 320, hexc("#B4C254") if self.night else hexc("#FFE2B0"), 0.35, ry=200)
        self.marks = {"climb": {"kind": "climb", "x": W * 0.44, "y": self.GROUND, "zoom": 1.2, "frame": (W * 0.48, H * 0.50)},
                      "landing": {"kind": "stand", "x": W * 0.12, "y": self.GROUND, "zoom": 1.25},
                      "top": {"kind": "stand", "x": W * 0.82, "y": self.y0 - self.step_h * self.n + 6, "zoom": 1.25}}
        return cv.img.copy()


class Park(Outside):
    """A park: a bench under trees, grass, a path."""
    kind, S = "park", 100.0

    def paint(self):
        cv = self.sky(13)
        leaf = self.tone("#16241E", "#4E5E3C", "#5E8A48")
        F.vgrad(cv, 0, H * 0.66, W, H, self.tone("#16221C", "#5E6A44", "#7FA35E"), self.tone("#0C1410", "#3A4430", "#557A44"), 14)
        for x, s in ((0.06, 1.15), (0.30, 0.8), (0.78, 0.9), (0.95, 1.3)):
            tree(cv, W * x, H * 0.74, s, leaf)
        path = catmull([(W * 0.30, H * 0.80), (W * 0.62, H * 0.82), (W * 1.05, H * 0.88), (W * 1.05, H * 1.02), (W * 0.10, H * 1.02)],
                       closed=True, n=8)
        cv.fill(path, self.tone("#2A2E34", "#A58A68", "#CBB88F"))
        sy = self.GROUND - 1.50 * self.S
        for dy in (-150, -96):
            cv.part([(W * 0.33, sy + dy), (W * 0.67, sy + dy), (W * 0.67, sy + dy + 34), (W * 0.33, sy + dy + 34)], hexc("#6E4E2C"), 4)
        cv.part([(W * 0.32, sy), (W * 0.68, sy), (W * 0.69, sy + 28), (W * 0.31, sy + 28)], hexc("#7E5A34"), 5)
        for x in (0.35, 0.65):
            cv.part([(W * x - 9, sy - 150), (W * x + 9, sy - 150), (W * x + 9, self.GROUND - 10), (W * x - 9, self.GROUND - 10)],
                    hexc("#22262E"), 4)
        if self.night:
            lamp_post(cv, W * 0.20, H * 0.82, True)
        self.marks = {"bench": {"kind": "seat", "x": W * 0.5, "y": self.GROUND, "zoom": 1.35, "frame": (W * 0.5, H * 0.56)},
                      "bench_left": {"kind": "seat", "x": W * 0.40, "y": self.GROUND, "zoom": 1.35},
                      "stand": self.stand(0.20), "right": self.stand(0.82),
                      "grass": {"kind": "floor", "x": W * 0.22, "y": H * 0.93, "zoom": 1.3}}
        return cv.img.copy()


class Rooftop(Outside):
    """A rooftop over the city: the parapet, the lights below."""
    kind, S = "rooftop", 106.0
    FLOOR = H * 0.82

    def paint(self):
        cv = self.sky(17, base=H * 0.80)
        if self.night:
            rng = np.random.default_rng(5)
            for _ in range(120):
                cv.fill(ell(rng.uniform(0, W), rng.uniform(H * 0.46, H * 0.74), 2.6, 2.8, 8), hexc(("#E0B45A", "#9FB4D0")[int(rng.integers(0, 2))]),
                        rng.uniform(0.3, 0.9))
        cv.part([(-10, H * 0.70), (W + 10, H * 0.70), (W + 10, H * 0.82), (-10, H * 0.82)], self.tone("#2A323C", "#6E665C", "#9AA0A6"), 6)
        cv.part([(-10, H * 0.675), (W + 10, H * 0.675), (W + 10, H * 0.71), (-10, H * 0.71)], self.tone("#39434F", "#857C70", "#B4BAC0"), 6)
        self.ground(cv, self.tone("#1E242C", "#55504A", "#7A7E84"), self.tone("#10141A", "#38342F", "#565A60"), H * 0.82)
        cv.part([(W * 0.82, H * 0.46), (W * 0.95, H * 0.46), (W * 0.95, H * 0.82), (W * 0.82, H * 0.82)], self.tone("#2A323C", "#6E665C", "#8E949A"), 6)
        cv.part([(W * 0.06, H * 0.60), (W * 0.15, H * 0.60), (W * 0.15, H * 0.82), (W * 0.06, H * 0.82)], self.tone("#39434F", "#857C70", "#A4AAB0"), 6)
        self.marks = {"edge": {"kind": "window", "x": W * 0.50, "y": H * 0.945, "zoom": 1.25, "frame": (W * 0.5, H * 0.52)},
                      "stand": self.stand(0.36), "right": self.stand(0.64)}
        return cv.img.copy()


# --- rooms in town -----------------------------------------------------------------------------------------------------------------------
class Bar(World):
    """A bar seen from behind its counter: him and others on stools facing us, neon, bottles' glow."""
    kind, look, S = "bar", "warm", 108.0
    TOP = H * 0.755

    def paint(self):
        cv = Canvas(W, H, SS, R.gradient(W, H, hexc("#241A24"), hexc("#120D14"), SS), 1.0)
        for k in range(3):
            y = H * (0.18 + 0.15 * k)
            cv.part([(W * 0.06, y), (W * 0.40, y), (W * 0.40, y + 14), (W * 0.06, y + 14)], hexc("#3A281A"), 4)
            for j in range(8):
                OB.bottle(cv, (W * (0.085 + 0.04 * j), y - 46), 118, 0.0, ("#3E5A34", "#6E3A2A", "#2E4A6A", "#8A6A2A")[(j + k) % 4])
        cv.glow(W * 0.23, H * 0.32, 420, hexc("#8A4A20"), 0.55)
        neon = catmull([(W * 0.60, H * 0.24), (W * 0.66, H * 0.15), (W * 0.72, H * 0.25), (W * 0.78, H * 0.14), (W * 0.84, H * 0.24)], n=10)
        cv.glow(W * 0.72, H * 0.20, 380, hexc("#C02A5A"), 0.50)
        cv.stroke(neon, hexc("#FF4F7E"), 11, wobble=0.0)
        cv.stroke(neon, hexc("#FFD9E4"), 4, wobble=0.0)
        self.front_piece(cv, -20, W + 20)
        self.rim = [(hexc("#FF4F7E"), -math.pi * 0.45, math.pi * 0.15), (WARM, math.pi * 0.62, math.pi * 1.20)]
        y = H * 0.835
        self.marks = {"stool": {"kind": "table", "x": W * 0.5, "y": y, "zoom": 1.3, "frame": (W * 0.5, H * 0.56)},
                      "left": {"kind": "table", "x": W * 0.29, "y": y, "zoom": 1.3},
                      "right": {"kind": "table", "x": W * 0.71, "y": y, "zoom": 1.3}, "back": self.stand(0.90, behind=True)}
        return cv.img.copy()

    def front_piece(self, cv, x0, x1):
        ST.counter_front(cv, x0, x1, self.TOP, 60, H + 10, "#5A3420")
        for x in (0.40, 0.62, 0.80):
            OB.glass(cv, (W * x, self.TOP + 10), 100)


class Shop(World):
    """A small shop: its counter and till, shelves of cans and crisps, the fridge's light."""
    kind, look, S = "shop", "sick", 104.0
    TOP = H * 0.70

    def paint(self):
        cv = ST.room(self.p, self.FLOOR)
        for sx in (0.05, 0.33, 0.61):
            for k in range(3):
                y = H * (0.20 + 0.14 * k)
                cv.part([(W * sx, y), (W * (sx + 0.24), y), (W * (sx + 0.24), y + 14), (W * sx, y + 14)], hexc("#8E979C") if not self.night
                        else hexc("#4A525C"), 4)
                for j in range(6):
                    p = (W * (sx + 0.025 + 0.038 * j), y - 34)
                    (OB.can if k == 0 else OB.crisps if k == 1 else OB.bottle)(cv, p, 92 if k < 2 else 100)
        cv.part([(W * 0.885, H * 0.12), (W * 0.985, H * 0.12), (W * 0.985, H * 0.82), (W * 0.885, H * 0.82)], hexc("#CFE6F2"), 6)
        cv.glow(W * 0.935, H * 0.45, 340, hexc("#9FD4EE"), 0.40)
        for k in range(3):
            x = W * (0.18 + 0.3 * k)
            cv.part([(x - 130, 0), (x + 130, 0), (x + 130, 16), (x - 130, 16)], hexc("#F5F8F4"), 3)
            cv.glow(x, 16, 260, hexc("#C9E6A0") if self.night else hexc("#FFE2B0"), 0.30, ry=140)
        self.front_piece(cv, -20, W + 20)
        self.marks = {"till": {"kind": "counter", "x": W * 0.34, "y": H * 0.93, "zoom": 1.25, "frame": (W * 0.42, H * 0.52)},
                      "customer": self.stand(0.70), "right": self.stand(0.84)}
        return cv.img.copy()

    def front_piece(self, cv, x0, x1):
        ST.counter_front(cv, x0, min(x1, W * 0.56), self.TOP, 54, H + 10, "#6A5A48")
        tx = W * 0.49
        cv.part([(tx - 80, self.TOP + 30), (tx + 80, self.TOP + 30), (tx + 66, self.TOP - 44), (tx - 66, self.TOP - 44)], hexc("#2A2E35"), 5)
        cv.part([(tx - 54, self.TOP - 92), (tx + 54, self.TOP - 92), (tx + 54, self.TOP - 44), (tx - 54, self.TOP - 44)], hexc("#14181E"), 5)
        cv.fill([(tx - 44, self.TOP - 84), (tx + 44, self.TOP - 84), (tx + 44, self.TOP - 54), (tx - 44, self.TOP - 54)], hexc("#3F8F5A"))


class Forecourt(Outside):
    """A petrol station outside: the pumps under the canopy's lights."""
    kind, S = "forecourt", 98.0

    def paint(self):
        cv = self.sky(19)
        self.ground(cv, self.tone("#2A2E34", "#5E5A56", "#8A8C90"), self.tone("#14171B", "#3E3B38", "#5E6064"))
        cv.part([(W * 0.02, H * 0.10), (W * 0.98, H * 0.10), (W * 0.98, H * 0.19), (W * 0.02, H * 0.19)], hexc("#E9EDEA") if not self.night
                else hexc("#9AA4A8"), 6)
        cv.fill([(W * 0.02, H * 0.145), (W * 0.98, H * 0.145), (W * 0.98, H * 0.175), (W * 0.02, H * 0.175)], hexc("#A33A2B"))
        for x in (0.14, 0.86):
            cv.part([(W * x - 18, H * 0.19), (W * x + 18, H * 0.19), (W * x + 18, self.FLOOR + 10), (W * x - 18, self.FLOOR + 10)],
                    hexc("#B4BABF") if not self.night else hexc("#6A7278"), 5)
        for k in range(4):
            x = W * (0.2 + 0.2 * k)
            cv.fill([(x - 60, H * 0.188), (x + 60, H * 0.188), (x + 60, H * 0.196), (x - 60, H * 0.196)], hexc("#FFFFFF"))
            if self.night:
                cv.glow(x, H * 0.20, 240, hexc("#DCE6EE"), 0.40, ry=150)
                cv.light([(x - 60, H * 0.196), (x + 60, H * 0.196), (x + 220, H), (x - 220, H)], hexc("#DCE6EE"), 0.07, 60)
        for x in (0.27, 0.72):
            c = V(W * x, H * 0.66)
            cv.part(F.rrect(c, 150, 300, 18), hexc("#A33A2B"), 6)
            cv.part(F.rrect(c + V(0, -80), 110, 76, 8), hexc("#14181E"), 4)
            cv.stroke([c + V(-38, -80), c + V(38, -80)], hexc("#8FF0B0"), 10, wobble=0.0)
            cv.stroke(catmull([c + V(76, -60), c + V(128, 20), c + V(92, 110)], n=8), INK, 10)
        self.marks = {"pump": self.stand(0.40), "left": self.stand(0.18), "right": self.stand(0.60)}
        return cv.img.copy()


class Clinic(World):
    """A doctor's room: the desk, a chart on the wall, a chair."""
    kind, look, S = "clinic", "clean", 106.0
    GROUND = H * 0.955

    def paint(self):
        cv = ST.room(self.p, self.FLOOR)
        ST.window(cv, W * 0.06, H * 0.12, W * 0.23, H * 0.50, self.light, 6, spill=[(W * 0.48, H * 0.98), (W * 0.16, H * 0.98)])
        cv.part([(W * 0.60, H * 0.10), (W * 0.74, H * 0.10), (W * 0.74, H * 0.48), (W * 0.60, H * 0.48)], hexc("#EEE9DC"), 5)
        c = V(W * 0.67, H * 0.29)
        cv.fill(ell(c[0], c[1] - 120, 26, 28, 24), hexc("#B8656A"))
        cv.fill(catmull([c + V(x, y) for x, y in ((-34, -86), (34, -86), (46, 30), (26, 60), (20, 160), (-20, 160), (-26, 60), (-46, 30))],
                        closed=True, n=6), hexc("#B8656A"))
        for k in range(3):
            cv.stroke([c + V(50, -70 + 70 * k), c + V(96, -80 + 70 * k)], hexc("#6A665E"), 3, wobble=0.0)
        cv.part([(W * 0.80, H * 0.60), (W * 1.02, H * 0.60), (W * 1.02, H * 0.635), (W * 0.80, H * 0.635)], hexc("#8A6A48"), 5)
        cv.part([(W * 0.82, H * 0.635), (W * 1.02, H * 0.635), (W * 1.02, H * 0.90), (W * 0.82, H * 0.90)], hexc("#6E5236"), 5)
        OB.notebook(cv, (W * 0.88, H * 0.57), 80, 0.2)
        sy = self.GROUND - 1.70 * self.S
        cv.part([(W * 0.36, sy - 200), (W * 0.48, sy - 200), (W * 0.48, sy), (W * 0.36, sy)], hexc("#3F8FA0"), 6)
        cv.part([(W * 0.345, sy - 4), (W * 0.495, sy - 4), (W * 0.50, sy + 34), (W * 0.34, sy + 34)], hexc("#347886"), 6)
        for x in (0.355, 0.485):
            cv.part([(W * x - 8, sy + 34), (W * x + 8, sy + 34), (W * x + 8, self.GROUND - 6), (W * x - 8, self.GROUND - 6)], hexc("#8E979C"), 4)
        self.marks = {"seat": {"kind": "seat", "x": W * 0.42, "y": self.GROUND, "zoom": 1.3, "frame": (W * 0.5, H * 0.54)},
                      "doctor": self.stand(0.68), "stand": self.stand(0.20)}
        return cv.img.copy()


KINDS = {c.kind: c for c in (Classroom, Canteen, SchoolYard, TownStreet, BusStop, Bus, Alley, Stairs, Park, Rooftop, Bar, Shop,
                             Forecourt, Clinic)}
