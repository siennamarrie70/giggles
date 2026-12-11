"""
The world's work, business, training and new life (your script writer's prompt, section 10; 2026-12-02), in the clips' style.
Work: a warehouse, a fast-food counter, a call centre, an office, the boss's office, a guard's room. Business: a packing room, a
garage, a food stall, a studio, an agency. Training: the weights gym, a boxing gym, a track. The new life: a penthouse, his own
company's office, a supercar on a drive, inside his car, a fine house, a yacht, a restaurant, a mountain top.
"""

import math

import numpy as np

import onehabit_fx as F
import onehabit_objects as OB
import onehabit_rig as R
import onehabit_sets as ST
from onehabit_rig import INK, WARM, Canvas, V, catmull, ell, hexc
from onehabit_town import Outside, tree
from onehabit_world import World

W, H, SS = F.W, F.H, F.SS


def tubes(cv, xs, col="#F5F8F4", a=0.30):
    for x in xs:
        cv.part([(W * x - 130, 0), (W * x + 130, 0), (W * x + 130, 16), (W * x - 130, 16)], hexc("#F5F8F4"), 3)
        cv.glow(W * x, 16, 280, hexc(col), a, ry=150)


def monitor(cv, x, y, s=1.0, col="#2A6E92", back=False):
    cv.part([(x - 90 * s, y - 120 * s), (x + 90 * s, y - 120 * s), (x + 90 * s, y), (x - 90 * s, y)], hexc("#1B1F26"), 5)
    if not back:
        cv.fill([(x - 78 * s, y - 108 * s), (x + 78 * s, y - 108 * s), (x + 78 * s, y - 12 * s), (x - 78 * s, y - 12 * s)], hexc(col))
    cv.part([(x - 12 * s, y), (x + 12 * s, y), (x + 20 * s, y + 24 * s), (x - 20 * s, y + 24 * s)], hexc("#1B1F26"), 4)


def desk_marks(self, y, xs=(("desk", 0.5), ("left", 0.26), ("right", 0.74))):
    return {n: {"kind": "table", "x": W * x, "y": y, "zoom": 1.32, "frame": (W * x, H * 0.56)} for n, x in xs}


# --- work -----------------------------------------------------------------------------------------------------------------------------
class Warehouse(World):
    """A warehouse: tall shelves of boxes, strip lights, the loading door."""
    kind, look, S = "warehouse", "cold", 94.0
    GROUND = H * 0.93

    def paint(self):
        cv = ST.room(self.p, self.FLOOR)
        rng = np.random.default_rng(8)
        for sx, w_ in ((0.02, 0.30), (0.68, 0.30)):
            for k in range(3):
                y = H * (0.28 + 0.20 * k)
                cv.part([(W * sx, y), (W * (sx + w_), y), (W * (sx + w_), y + 16), (W * sx, y + 16)], hexc("#C46A2C"), 4)
                x = W * sx + 14
                while x < W * (sx + w_) - 90:
                    bw, bh = rng.uniform(70, 120), rng.uniform(70, 130)
                    cv.part([(x, y - bh), (x + bw, y - bh), (x + bw, y), (x, y)], hexc(("#A87C4C", "#8E683E", "#B98C58")[int(rng.integers(0, 3))]), 4)
                    cv.stroke([(x + bw / 2, y - bh), (x + bw / 2, y)], hexc("#C9A36E"), 8, wobble=0.0)
                    x += bw + rng.uniform(2, 18)
            for px in (sx, sx + w_):
                cv.part([(W * px - 8, H * 0.06), (W * px + 8, H * 0.06), (W * px + 8, self.FLOOR + 6), (W * px - 8, self.FLOOR + 6)], hexc("#2F4570"), 4)
        cv.part([(W * 0.39, H * 0.24), (W * 0.61, H * 0.24), (W * 0.61, self.FLOOR), (W * 0.39, self.FLOOR)], hexc("#5E6B76") if self.night else
                hexc("#CFE3F0"), 6)
        if self.night:
            for k in range(8):
                cv.stroke([(W * 0.39, H * (0.29 + 0.06 * k)), (W * 0.61, H * (0.29 + 0.06 * k))], hexc("#49545E"), 4, wobble=0.0)
        else:
            cv.light([(W * 0.39, H * 0.24), (W * 0.61, H * 0.24), (W * 0.72, H), (W * 0.28, H)], hexc("#FFE2B0"), 0.16, 60)
        tubes(cv, (0.2, 0.5, 0.8))
        self.marks = {"centre": self.stand(0.46), "left": self.stand(0.28), "right": self.stand(0.64), "dock": self.stand(0.54, behind=True)}
        return cv.img.copy()


class FastFood(World):
    """A fast-food counter from the customers' side: the menu boards, the fryer's light, the till; him behind it."""
    kind, look, S = "fast_food", "warm", 104.0
    TOP = H * 0.715

    def paint(self):
        cv = ST.room(self.p, self.FLOOR)
        for k in range(3):
            x0 = W * (0.14 + 0.25 * k)
            cv.part([(x0, H * 0.06), (x0 + W * 0.22, H * 0.06), (x0 + W * 0.22, H * 0.25), (x0, H * 0.25)], hexc("#7A1E1E"), 5)
            cv.glow(x0 + W * 0.11, H * 0.155, 280, hexc("#FFB45A"), 0.30, ry=150)
            (OB.burger if k == 0 else OB.pizza if k == 1 else OB.coffee)(cv, (x0 + W * 0.05, H * 0.155), 150)
            for j in range(3):
                cv.stroke([(x0 + W * 0.10, H * (0.10 + 0.045 * j)), (x0 + W * (0.20 - 0.02 * j), H * (0.10 + 0.045 * j))], hexc("#FFD9A0"), 7, wobble=0.0)
        cv.part([(W * 0.74, H * 0.42), (W * 0.94, H * 0.42), (W * 0.94, H * 0.72), (W * 0.74, H * 0.72)], hexc("#8E979C"), 5)
        cv.glow(W * 0.84, H * 0.44, 200, hexc("#F5A623"), 0.5)
        tubes(cv, (0.25, 0.6), "#FFE2B0")
        self.front_piece(cv, -20, W + 20)
        self.marks = {"counter": {"kind": "counter", "x": W * 0.42, "y": H * 0.94, "zoom": 1.25, "frame": (W * 0.46, H * 0.53)},
                      "left": {"kind": "counter", "x": W * 0.20, "y": H * 0.94, "zoom": 1.25}, "customer": self.stand(0.76), "right": self.stand(0.90)}
        return cv.img.copy()

    def front_piece(self, cv, x0, x1):
        ST.counter_front(cv, x0, min(x1, W * 0.66), self.TOP, 50, H + 10, "#A33A2B")
        cv.fill([(max(0, x0), H * 0.86), (min(x1, W * 0.66), H * 0.86), (min(x1, W * 0.66), H * 0.90), (max(0, x0), H * 0.90)], hexc("#E3A52E"))
        tx = W * 0.57
        cv.part([(tx - 72, self.TOP + 26), (tx + 72, self.TOP + 26), (tx + 60, self.TOP - 40), (tx - 60, self.TOP - 40)], hexc("#2A2E35"), 5)
        cv.part([(tx - 48, self.TOP - 88), (tx + 48, self.TOP - 88), (tx + 48, self.TOP - 40), (tx - 48, self.TOP - 40)], hexc("#14181E"), 5)


class CallCentre(World):
    """A call centre: his cubicle facing us with a screen's light, rows of others behind."""
    kind, look, S = "call_centre", "sick", 104.0
    TOP = H * 0.755

    def paint(self):
        cv = ST.room(self.p, self.FLOOR)
        for row, (y, s) in enumerate(((0.40, 0.55), (0.56, 0.75))):
            for k in range(6 - row):
                x = W * (0.10 + (0.16 + 0.04 * row) * k)
                cv.part([(x - 110 * s, H * y - 70 * s), (x + 110 * s, H * y - 70 * s), (x + 110 * s, H * y + 110 * s), (x - 110 * s, H * y + 110 * s)],
                        R.scaled(self.p["dark"], 0.9 + 0.2 * row), 4)
                monitor(cv, x, H * y - 8, 0.55 * s)
                cv.fill(ell(x, H * y - 96 * s, 30 * s, 30 * s, 24), hexc("#0A0B0E"))
        tubes(cv, (0.16, 0.5, 0.84), "#C9E6A0" if self.night else "#FFE2B0")
        self.front_piece(cv, -20, W + 20)
        self.marks = {**desk_marks(self, H * 0.815), "aisle": self.stand(0.09, behind=True)}
        return cv.img.copy()

    def front_piece(self, cv, x0, x1):
        ST.counter_front(cv, x0, x1, self.TOP, 56, H + 10, "#6E7A70")
        for x in (0.14, 0.38, 0.62, 0.86):
            cv.part([(W * x - 9, self.TOP - 150), (W * x + 9, self.TOP - 150), (W * x + 9, H), (W * x - 9, H)], hexc("#4A554C"), 4)


class Office(World):
    """An open office: desks with screens, strip lights, a window."""
    kind, look, S = "office", "cold", 102.0
    TOP = H * 0.75

    def paint(self):
        cv = ST.room(self.p, self.FLOOR)
        ST.window(cv, W * 0.06, H * 0.10, W * 0.30, H * 0.46, self.light, 8, spill=[(W * 0.60, H * 0.98), (W * 0.18, H * 0.98)])
        ST.window(cv, W * 0.70, H * 0.10, W * 0.94, H * 0.46, self.light, 3)
        R.clock(cv, W * 0.465, H * 0.10, 0.07 * H, "5:58" if not self.night else "9:40")
        for k in range(4):
            x = W * (0.16 + 0.23 * k)
            cv.part([(x - 120, H * 0.60), (x + 120, H * 0.60), (x + 130, H * 0.66), (x - 130, H * 0.66)], R.scaled(self.p["dark"], 1.1), 4)
            monitor(cv, x, H * 0.585, 0.62)
        tubes(cv, (0.2, 0.5, 0.8), "#DCE6EE")
        self.front_piece(cv, -20, W + 20)
        self.marks = {**desk_marks(self, H * 0.81, (("desk", 0.5), ("far", 0.76))), "left": self.stand(0.22, behind=True), "right": self.stand(0.90, behind=True)}
        return cv.img.copy()

    def front_piece(self, cv, x0, x1):
        ST.counter_front(cv, max(x0, W * 0.34), x1, self.TOP, 54, H + 10, "#7A6A58")
        OB.notebook(cv, (W * 0.645, self.TOP + 24), 60, 1.4)
        R.mug(cv, W * 0.39, self.TOP + 44, 0.085 * H)


class BossOffice(World):
    """The boss's office: the big desk, the blinds, a plaque, the chair in front."""
    kind, look, S = "boss_office", "warm", 104.0
    TOP = H * 0.715

    def paint(self):
        cv = ST.room(self.p, self.FLOOR, boards=True)
        R.window_blinds(cv, W * 0.36, H * 0.08, W * 0.66, H * 0.48, 7)
        if not self.night:
            for k in range(16):
                y = H * (0.085 + 0.025 * k)
                cv.fill([(W * 0.362, y), (W * 0.658, y), (W * 0.658, y + 12), (W * 0.362, y + 12)], hexc("#FFE2B0"), 0.55)
        ST.picture(cv, W * 0.12, H * 0.14, W * 0.26, H * 0.36, 5)
        ST.shelf(cv, W * 0.74, W * 0.93, H * 0.32, True, 12)
        OB.trophy(cv, (W * 0.90, H * 0.275), 90)
        self.front_piece(cv, -20, W + 20)
        self.marks = {"boss": {"kind": "table", "x": W * 0.5, "y": H * 0.775, "zoom": 1.3, "frame": (W * 0.5, H * 0.54)},
                      "front": self.stand(0.22), "right": self.stand(0.82), "seat": self.stand(0.30)}
        self.marks["seat"] = {"kind": "seat", "x": W * 0.20, "y": self.GROUND, "zoom": 1.3}
        return cv.img.copy()

    def front_piece(self, cv, x0, x1):
        ST.counter_front(cv, max(x0, W * 0.33), min(x1, W * 0.71), self.TOP, 58, H * 0.95, "#4A2E1E")
        cv.part([(W * 0.60, self.TOP - 26), (W * 0.67, self.TOP - 26), (W * 0.675, self.TOP + 10), (W * 0.595, self.TOP + 10)], hexc("#C9B27A"), 4)
        R.mug(cv, W * 0.37, self.TOP + 44, 0.085 * H)


class SecurityRoom(World):
    """A guard's room at night: a wall of monitors, his desk across."""
    kind, look, S = "security_room", "cold", 112.0
    TOP = H * 0.77

    def paint(self):
        cv = Canvas(W, H, SS, R.gradient(W, H, hexc("#161D26"), hexc("#0B0F14"), SS), 1.0)
        rng = np.random.default_rng(6)
        for r in range(3):
            for k in range(6):
                x, y = W * (0.085 + 0.166 * k), H * (0.07 + 0.165 * r)
                cv.part([(x - 138, y), (x + 138, y), (x + 138, y + 148), (x - 138, y + 148)], hexc("#0E1218"), 5)
                cv.fill([(x - 126, y + 10), (x + 126, y + 10), (x + 126, y + 138), (x - 126, y + 138)], hexc("#24404A") if (r + k) % 3 else hexc("#2E4A3E"))
                for _ in range(3):
                    a = rng.uniform(-110, 60)
                    cv.fill([(x + a, y + 138), (x + a + 44, y + 138), (x + a + 44, y + 138 - rng.uniform(30, 90)), (x + a, y + 138 - rng.uniform(30, 90))],
                            hexc("#17303A"))
        cv.glow(W * 0.5, H * 0.35, W * 0.55, hexc("#2C6E82"), 0.35, ry=H * 0.4)
        self.front_piece(cv, -20, W + 20)
        self.rim = [(hexc("#5AA7B8"), -math.pi * 0.95, -math.pi * 0.05)]
        self.marks = {"desk": {"kind": "table", "x": W * 0.5, "y": H * 0.84, "zoom": 1.28, "frame": (W * 0.5, H * 0.57)}, "right": self.stand(0.84, behind=True)}
        return cv.img.copy()

    def front_piece(self, cv, x0, x1):
        ST.counter_front(cv, x0, x1, self.TOP, 60, H + 10, "#2A323C")
        R.mug(cv, W * 0.33, self.TOP + 46, 0.09 * H)
        OB.crisps(cv, (W * 0.67, self.TOP + 14), 96, 1.35)


# --- business -----------------------------------------------------------------------------------------------------------------------------
class PackingRoom(World):
    """A room full of parcels: his packing table, tape, shelves of boxes."""
    kind, look, S = "packing_room", "warm", 104.0
    TOP = H * 0.735

    def paint(self):
        cv = ST.room(self.p, self.FLOOR, boards=True)
        ST.window(cv, W * 0.06, H * 0.10, W * 0.22, H * 0.46, self.light, 5, spill=[(W * 0.50, H * 0.98), (W * 0.16, H * 0.98)])
        rng = np.random.default_rng(3)
        for k in range(3):
            y = H * (0.26 + 0.17 * k)
            cv.part([(W * 0.62, y), (W * 0.97, y), (W * 0.97, y + 14), (W * 0.62, y + 14)], hexc("#3A281A"), 4)
            x = W * 0.635
            while x < W * 0.93:
                bw, bh = rng.uniform(80, 130), rng.uniform(70, 130)
                OB.box(cv, (x + bw / 2, y - bh / 2), 100, 0.0, bw / 100, bh / 100)
                x += bw + 8
        for k, (x, n) in enumerate(((0.30, 3), (0.40, 2))):
            for j in range(n):
                OB.box(cv, (W * x, self.FLOOR - 60 - 112 * j), 130, 0.0, 1.2, 0.86)
        if self.night:
            cv.glow(W * 0.45, 30, 360, hexc("#F5A623"), 0.5, ry=180)
        self.front_piece(cv, -20, W + 20)
        self.marks = {"table": {"kind": "counter", "x": W * 0.48, "y": H * 0.965, "zoom": 1.26, "frame": (W * 0.48, H * 0.53)},
                      "left": self.stand(0.13, behind=True), "right": self.stand(0.88, behind=True)}
        return cv.img.copy()

    def front_piece(self, cv, x0, x1):
        ST.counter_front(cv, max(x0, W * 0.18), min(x1, W * 0.80), self.TOP, 60, H * 0.83, "#8A6A48")
        for fx in (0.22, 0.76):
            cv.part([(W * fx - 12, H * 0.83), (W * fx + 12, H * 0.83), (W * fx + 12, H + 10), (W * fx - 12, H + 10)], hexc("#5A4630"), 4)
        cv.part(ell(W * 0.30, self.TOP + 22, 40, 18, 30), hexc("#C9A36E"), 4)
        cv.part(ell(W * 0.30, self.TOP + 22, 16, 8, 20), hexc("#5A4630"), 3)


class Garage(World):
    """A garage: a car with its bonnet up, the tools on the wall."""
    kind, look, S = "garage", "cold", 100.0

    def paint(self):
        cv = ST.room(self.p, self.FLOOR)
        cv.part([(W * 0.05, H * 0.10), (W * 0.36, H * 0.10), (W * 0.36, H * 0.44), (W * 0.05, H * 0.44)], hexc("#6E4E2C"), 5)
        for k in range(8):
            x = W * (0.075 + 0.036 * k)
            cv.stroke([(x, H * 0.16), (x, H * (0.28 + 0.02 * (k % 3)))], hexc("#A9B1BD"), 10, wobble=0.0)
            cv.part(ell(x, H * (0.30 + 0.02 * (k % 3)), 15, 15, 16), hexc("#C2412F") if k % 2 else hexc("#A9B1BD"), 3)
        for k in range(2):
            x = W * (0.10 + 0.11 * k)
            cv.part(ell(x, self.FLOOR - 40, 58, 58, 40), hexc("#15171C"), 6)
            cv.part(ell(x, self.FLOOR - 40, 24, 24, 30), hexc("#6E7A82"), 4)
        bx, by = W * 0.76, H * 0.70                                                   # the car's front, its bonnet up
        cv.part(catmull([(bx - 250, by + 130), (bx - 262, by - 20), (bx - 190, by - 60), (bx + 190, by - 60), (bx + 262, by - 20), (bx + 250, by + 130)],
                        closed=True, n=6), hexc("#2F4570"), 7)
        cv.part([(bx - 200, by - 60), (bx + 200, by - 60), (bx + 230, by - 290), (bx - 230, by - 290)], hexc("#28395C"), 7)
        cv.part([(bx - 180, by - 64), (bx + 180, by - 64), (bx + 160, by - 26), (bx - 160, by - 26)], hexc("#14181E"), 4)
        for sd in (-1, 1):
            cv.part(ell(bx + sd * 180, by + 30, 42, 34, 30), hexc("#E9E6DC"), 5)
            cv.part([(bx + sd * 200 - 44, by + 120), (bx + sd * 200 + 44, by + 120), (bx + sd * 200 + 40, by + 190), (bx + sd * 200 - 40, by + 190)],
                    hexc("#15171C"), 5)
        for k in range(4):
            cv.stroke([(bx - 110, by + 14 + 18 * k), (bx + 110, by + 14 + 18 * k)], hexc("#A9B1BD"), 5, wobble=0.0)
        tubes(cv, (0.35, 0.70), "#DCE6EE", 0.40)
        self.marks = {"car": self.stand(0.535), "left": self.stand(0.20), "right": self.stand(0.40)}
        return cv.img.copy()


class FoodStall(Outside):
    """A food stall: its awning, the smoking grill, the queue's side."""
    kind, S = "food_stall", 100.0
    TOP = H * 0.715

    def paint(self):
        cv = self.sky(23)
        self.ground(cv, self.tone("#2A2E34", "#6A6058", "#8E8A82"), self.tone("#14171B", "#443E38", "#66625A"))
        for x in (0.14, 0.62):
            cv.part([(W * x - 9, H * 0.22), (W * x + 9, H * 0.22), (W * x + 9, H * 0.92), (W * x - 9, H * 0.92)], hexc("#3A281A"), 4)
        n = 8
        for k in range(n):
            x0, x1 = W * (0.10 + 0.56 * k / n), W * (0.10 + 0.56 * (k + 1) / n)
            cv.part([(x0 + 24, H * 0.12), (x1 + 8, H * 0.12), (x1, H * 0.245), (x0, H * 0.245)], hexc("#C2412F") if k % 2 else hexc("#F2EDE0"), 4)
        for k in range(6):
            x = W * (0.15 + 0.09 * k)
            cv.fill(ell(x, H * 0.275, 11, 13, 14), hexc("#FFD9A0"))
            if self.night:
                cv.glow(x, H * 0.275, 110, hexc("#F5A623"), 0.5)
        self.front_piece(cv, -20, W + 20)
        self.marks = {"grill": {"kind": "counter", "x": W * 0.37, "y": H * 0.945, "zoom": 1.25, "frame": (W * 0.42, H * 0.53)},
                      "customer": self.stand(0.74), "right": self.stand(0.88)}
        return cv.img.copy()

    def front_piece(self, cv, x0, x1):
        ST.counter_front(cv, max(x0, W * 0.12), min(x1, W * 0.64), self.TOP, 54, H * 0.93, "#7A4A2A")
        cv.part([(W * 0.40, self.TOP + 6), (W * 0.56, self.TOP + 6), (W * 0.56, self.TOP + 36), (W * 0.40, self.TOP + 36)], hexc("#15171C"), 4)
        for k in range(5):
            OB.burger(cv, (W * (0.42 + 0.03 * k), self.TOP + 4), 60)

    def back(self, cv, t, state):
        for k in range(5):
            u = ((t * 0.45 + k * 0.2) % 1.0)
            cv.fill(ell(W * 0.48 + 26 * math.sin(k * 2 + t), self.TOP - 40 - 300 * u, 24 + 50 * u, 20 + 40 * u, 24), hexc("#C9CCD2"), 0.30 * (1 - u))


class Studio(World):
    """A home studio: the backdrop, the camera on its tripod, the ring light."""
    kind, look, S = "studio", "cold", 106.0

    def paint(self):
        cv = ST.room(self.p, self.FLOOR)
        cv.part([(W * 0.26, H * 0.05), (W * 0.74, H * 0.05), (W * 0.74, H * 0.90), (W * 0.26, H * 0.90)], hexc("#B5566E") if not self.night else
                hexc("#7A3A52"), 5)
        cv.stroke([(W * 0.24, H * 0.05), (W * 0.76, H * 0.05)], hexc("#2A2E35"), 12, wobble=0.0)
        cv.glow(W * 0.5, H * 0.42, 520, hexc("#FFE2B0"), 0.30)
        rx, ry = W * 0.845, H * 0.34                                                 # the ring light
        cv.stroke([(rx, ry + 90), (rx, H * 0.88)], hexc("#2A2E35"), 9, wobble=0.0)
        for sd in (-1, 1):
            cv.stroke([(rx, H * 0.84), (rx + sd * 70, H * 0.93)], hexc("#2A2E35"), 9, wobble=0.0)
        cv.glow(rx, ry, 300, hexc("#FFF2DA"), 0.55)
        cv.stroke(ell(rx, ry, 92, 92, 60), INK, 36, closed=True, wobble=0.0)
        cv.stroke(ell(rx, ry, 92, 92, 60), hexc("#FFF6E4"), 24, closed=True, wobble=0.0)
        cx, cy = W * 0.145, H * 0.50                                                 # the camera
        for dx in (-70, 0, 70):
            cv.stroke([(cx, cy + 40), (cx + dx, H * 0.93)], hexc("#2A2E35"), 9, wobble=0.0)
        cv.part(F.rrect((cx, cy), 150, 104, 16), hexc("#1B1F26"), 6)
        cv.part(ell(cx + 88, cy + 4, 40, 40, 36), hexc("#2A2E35"), 5)
        cv.part(ell(cx + 96, cy + 4, 24, 24, 30), hexc("#62B6D8"), 4)
        cv.fill(ell(cx - 48, cy - 32, 8, 8, 14), hexc("#F01F27"))
        self.rim = [(hexc("#FFE2B0"), -math.pi * 0.45, math.pi * 0.20)]
        self.marks = {"camera": self.stand(0.48), "right": self.stand(0.64), "seat": {"kind": "seat", "x": W * 0.48, "y": self.GROUND, "zoom": 1.3}}
        return cv.img.copy()


class Agency(World):
    """His team's bright office: a whiteboard, desks with people, plants, light."""
    kind, look, S = "agency", "clean", 102.0
    TOP = H * 0.775

    def paint(self):
        cv = ST.room(self.p, self.FLOOR, boards=True)
        ST.window(cv, W * 0.04, H * 0.07, W * 0.27, H * 0.50, self.light, 4, spill=[(W * 0.54, H * 0.98), (W * 0.18, H * 0.98)])
        cv.part([(W * 0.38, H * 0.08), (W * 0.72, H * 0.08), (W * 0.72, H * 0.44), (W * 0.38, H * 0.44)], hexc("#F7F5EF"), 6)
        pts = [V(W * 0.41 + 560 * k / 8, H * (0.40 - 0.28 * (k / 8) ** 1.6)) for k in range(9)]
        cv.stroke(catmull(pts, n=6), hexc("#3FA34D"), 9, wobble=0.0)
        for k in range(4):
            cv.part([(W * (0.42 + 0.075 * k), H * (0.38 - 0.045 * k)), (W * (0.45 + 0.075 * k), H * (0.38 - 0.045 * k)), (W * (0.45 + 0.075 * k), H * 0.42),
                     (W * (0.42 + 0.075 * k), H * 0.42)], hexc("#3F6FA8"), 3)
        for x in (0.33, 0.92):
            cv.part([(W * x - 34, H * 0.70), (W * x + 34, H * 0.70), (W * x + 26, H * 0.80), (W * x - 26, H * 0.80)], hexc("#C46A2C"), 4)
            for a in (-0.9, -0.45, 0.0, 0.45, 0.9):
                cv.part(catmull([(W * x, H * 0.70), (W * x + 60 * math.sin(a) - 12, H * 0.60), (W * x + 120 * math.sin(a), H * (0.50 + 0.04 * abs(a))),
                                 (W * x + 60 * math.sin(a) + 14, H * 0.61)], closed=True, n=6), hexc("#4E8A4A"), 4)
        tubes(cv, (0.5, 0.8), "#FFE2B0", 0.2)
        self.front_piece(cv, -20, W + 20)
        self.marks = {"lead": self.stand(0.44, behind=True), "desk": {"kind": "table", "x": W * 0.5, "y": H * 0.835, "zoom": 1.3, "frame": (W * 0.5, H * 0.58)},
                      "left": {"kind": "table", "x": W * 0.24, "y": H * 0.835, "zoom": 1.3}, "right": {"kind": "table", "x": W * 0.78, "y": H * 0.835, "zoom": 1.3},
                      "board": self.stand(0.78, behind=True)}
        return cv.img.copy()

    def front_piece(self, cv, x0, x1):
        ST.counter_front(cv, x0, x1, self.TOP, 50, H + 10, "#D8C29E")
        for x in (0.36, 0.64):
            monitor(cv, W * x, self.TOP + 20, 0.62, back=True)


# --- training -------------------------------------------------------------------------------------------------------------------------------
class WeightsGym(World):
    """The gym's weights: a bench, a squat rack, a pull-up bar, mirrors, plates."""
    kind, look, S = "weights_gym", "cold", 100.0
    GROUND = H * 0.925

    def paint(self):
        cv = ST.room(self.p, self.FLOOR)
        ST.window(cv, W * 0.03, H * 0.08, W * 0.19, H * 0.44, self.light, 6, spill=[(W * 0.46, H * 0.98), (W * 0.14, H * 0.98)])
        cv.fill([(0, H * 0.83), (W, H * 0.83), (W, H), (0, H)], R.scaled(self.p["floor1"], 0.8))
        for k in range(2):                                                            # plates on the wall
            for j in range(4):
                x, y = W * (0.83 + 0.045 * j), H * (0.22 + 0.17 * k)
                cv.part(ell(x, y, 56 - 8 * j, 56 - 8 * j, 40), R.PLATE, 5)
                cv.fill(ell(x, y, 12, 12, 20), R.METAL)
        rx0, rx1 = W * 0.60, W * 0.78                                                 # the rack and its pull-up bar
        self.bar_y = H * 0.315
        for x in (rx0, rx1):
            cv.part([(x - 11, H * 0.26), (x + 11, H * 0.26), (x + 11, self.GROUND - 6), (x - 11, self.GROUND - 6)], hexc("#22262E"), 5)
            for k in range(9):
                cv.fill(ell(x, H * (0.32 + 0.055 * k), 4, 4, 10), hexc("#8E979C"))
        cv.stroke([(rx0 - 10, self.bar_y), (rx1 + 10, self.bar_y)], INK, 20, wobble=0.0)
        cv.stroke([(rx0 - 10, self.bar_y), (rx1 + 10, self.bar_y)], R.METAL, 12, wobble=0.0)
        tubes(cv, (0.3, 0.6), "#DCE6EE", 0.30)
        self.rim = [(WARM if self.light == "dawn" else hexc("#62B6D8"), math.pi * 0.62, math.pi * 1.25), (hexc("#DCE6EE"), -math.pi * 0.55, -math.pi * 0.10)]
        cx = (rx0 + rx1) / 2
        self.marks = {"bench": {"kind": "bench", "x": W * 0.33, "y": self.GROUND, "zoom": 1.25, "frame": (W * 0.35, H * 0.60)},
                      "rack": {"kind": "rack", "x": cx, "y": self.GROUND, "zoom": 1.22, "frame": (cx, H * 0.54)},
                      "bar": {"kind": "bar", "x": cx, "y": self.GROUND, "zoom": 1.15, "frame": (cx, H * 0.50)},
                      "floor": {"kind": "floor", "x": W * 0.46, "y": self.GROUND, "zoom": 1.3, "frame": (W * 0.46, H * 0.68)},
                      "stand": self.stand(0.46), "right": self.stand(0.88)}
        self.centre = (W * 0.5, H * 0.53)
        return cv.img.copy()


class BoxingGym(World):
    """A boxing gym: the ropes of a ring, a heavy bag, posters, a bulb."""
    kind, look, S = "boxing_gym", "warm", 100.0
    GROUND = H * 0.925

    def paint(self):
        cv = ST.room(self.p, self.FLOOR, boards=True)
        for k in range(3):
            ST.poster(cv, W * (0.06 + 0.12 * k), H * 0.12, W * (0.14 + 0.12 * k), H * 0.36, ("#7A2E2E", "#2E4E7A", "#6E5A2A")[k], k + 3)
        for y, c in ((0.50, "#C2412F"), (0.59, "#E9E4D6"), (0.68, "#3F6FA8")):
            cv.stroke([(W * 0.02, H * y), (W * 0.46, H * y)], INK, 18, wobble=0.0)
            cv.stroke([(W * 0.02, H * y), (W * 0.46, H * y)], hexc(c), 11, wobble=0.0)
        for x in (0.03, 0.455):
            cv.part([(W * x - 14, H * 0.46), (W * x + 14, H * 0.46), (W * x + 14, H * 0.80), (W * x - 14, H * 0.80)], hexc("#2A2E35"), 5)
        cv.part([(W * 0.0, H * 0.76), (W * 0.48, H * 0.76), (W * 0.48, H * 0.80), (W * 0.0, H * 0.80)], hexc("#8E8A82"), 4)
        self.bag_top = V(W * 0.70, 0.0)
        cv.stroke([(W * 0.56, H * 0.03), (W * 0.84, H * 0.03)], hexc("#22262E"), 18, wobble=0.0)
        cv.glow(W * 0.55, H * 0.02, 420, hexc("#F5A623"), 0.42 if self.night else 0.22, ry=300)
        cv.light([(W * 0.50, 0), (W * 0.62, 0), (W * 0.86, H), (W * 0.30, H)], hexc("#F5A623"), 0.11 if self.night else 0.06, 60)
        self.rim = [(WARM, -math.pi * 0.85, -math.pi * 0.20)]
        self.marks = {"bag": {"kind": "bag", "x": W * 0.58, "y": self.GROUND, "zoom": 1.22, "frame": (W * 0.62, H * 0.55)},
                      "ring_left": self.stand(0.16, behind=True), "ring_right": self.stand(0.34, behind=True),
                      "floor": {"kind": "floor", "x": W * 0.46, "y": self.GROUND, "zoom": 1.3, "frame": (W * 0.46, H * 0.68)}, "stand": self.stand(0.46),
                      "right": self.stand(0.86)}
        return cv.img.copy()

    def back(self, cv, t, state):
        sw = state.get("bag", 0.06 * math.sin(t * 1.4))
        top = V(W * 0.70, H * 0.035)
        c = top + R.rot(V(0, H * 0.47), -sw)
        for a, b in ((top, top + R.rot(V(0, H * 0.20), -sw)),):
            cv.stroke([a, b], INK, 9, wobble=0.0)
        cv.part(F.rrect(c, 158, 500, 46, -sw), hexc("#7A2E2E"), 7)
        for dy in (-120, 60):
            cv.stroke([c + R.rot(V(-77, dy), -sw), c + R.rot(V(77, dy), -sw)], hexc("#5A1E1E"), 7, wobble=0.0)


class Track(Outside):
    """A running track and its stand's steps."""
    kind, S = "track", 98.0
    GROUND = H * 0.875
    x0, y0, step_w, step_h, n = W * 0.60, H * 0.80, 100.0, 46.0, 8

    def paint(self):
        cv = self.sky(29)
        F.vgrad(cv, 0, self.FLOOR - 40, W, self.FLOOR + 10, self.tone("#1B2A20", "#5E6A44", "#7FA35E"), self.tone("#14201A", "#4E5A3C", "#6E9450"), 6)
        F.vgrad(cv, 0, self.FLOOR, W, H, self.tone("#4A2A22", "#A85A3E", "#C26A48"), self.tone("#2E1A15", "#7E4230", "#A0543A"), 12)
        for k in range(5):
            y = H * (0.815 + 0.043 * k)
            cv.stroke([(0, y), (W, y)], hexc("#F2EDE0"), 4 + k, alpha=0.75, wobble=0.0)
        c = self.tone("#39434F", "#7E7468", "#A4AAB0")
        pts = [(self.x0, self.y0)]
        for k in range(self.n):
            x, y = self.x0 + self.step_w * k, self.y0 - self.step_h * (k + 1)
            pts += [(x, y + self.step_h), (x, y)]
        pts += [(W + 20, self.y0 - self.step_h * self.n), (W + 20, self.y0)]
        cv.part(pts, c, 6)
        for k in range(self.n):
            x, y = self.x0 + self.step_w * k, self.y0 - self.step_h * (k + 1)
            cv.part([(x - 6, y), (x + self.step_w, y), (x + self.step_w, y + 12), (x - 6, y + 12)], R.scaled(c, 1.3), 4)
        self.marks = {"run": {"kind": "run", "x": W * 0.40, "y": self.GROUND, "zoom": 1.25}, "stand": self.stand(0.36), "right": self.stand(0.52),
                      "steps": {"kind": "climb", "x": W * 0.72, "y": self.y0, "zoom": 1.2, "frame": (W * 0.70, H * 0.50)}}
        return cv.img.copy()


# --- the new life -----------------------------------------------------------------------------------------------------------------------------
class Penthouse(World):
    """A glass penthouse high above the city: the window wall, a long sofa, marble, gold light."""
    kind, look, S = "penthouse", "clean", 106.0
    FLOOR = H * 0.83

    def paint(self):
        cv = ST.room(self.p, self.FLOOR)
        skies = {"night": ("#0B1424", "#2A3A5C"), "dawn": ("#6A78A8", "#FFC07A"), "day": ("#7FB2DA", "#E4EEF4")}[self.light]
        F.vgrad(cv, 0, 0, W, self.FLOOR - 8, hexc(skies[0]), hexc(skies[1]), 30)
        if self.light == "dawn":
            cv.glow(W * 0.66, H * 0.56, 620, hexc("#FFB45A"), 0.7, ry=340)
            cv.fill(ell(W * 0.66, H * 0.56, 48, 48, 40), hexc("#FFF6E0"))
        F.skyline(cv, 0, H * 0.34, W, self.FLOOR - 8, hexc({"night": "#141C2A", "dawn": "#6A6478", "day": "#8FA3B6"}[self.light]),
                  lit=hexc("#E0B45A") if self.night else None, seed=31, heights=[(k / 14, 0.085, 0.20 + 0.42 * ((k * 37) % 11) / 11) for k in range(14)])
        for k in range(1, 5):
            cv.stroke([(W * 0.2 * k, 0), (W * 0.2 * k, self.FLOOR)], hexc("#1B2028"), 12, wobble=0.0)
        cv.stroke([(0, self.FLOOR - 6), (W, self.FLOOR - 6)], hexc("#1B2028"), 18, wobble=0.0)
        F.vgrad(cv, 0, self.FLOOR, W, H, hexc("#C9BFAE") if not self.night else hexc("#4A4640"), hexc("#8E8474") if not self.night else hexc("#26231F"), 14)
        for k in range(6):
            cv.stroke(catmull([(W * (0.05 + 0.18 * k), self.FLOOR), (W * (0.10 + 0.18 * k), H * 0.91), (W * (0.02 + 0.19 * k), H)], n=6), hexc("#B3A894") if not
                      self.night else hexc("#3A362F"), 4, alpha=0.6)
        if not self.night:
            cv.light([(W * 0.2, 0), (W * 0.9, 0), (W * 0.8, H), (W * 0.1, H)], hexc("#FFC46A"), 0.12, 80)
        else:
            cv.glow(W * 0.12, H * 0.55, 380, hexc("#F5C88A"), 0.35)
        pel = self.GROUND - 1.78 * self.S
        ST.sofa(cv, W * 0.56, W * 0.95, pel + 0.10 * self.S, H * 0.92, hexc("#E6DFD2") if not self.night else hexc("#A59C8C"), 1.45 * self.S)
        self.rim = [(hexc("#FFD9A0"), -math.pi * 0.85, -math.pi * 0.15)]
        self.marks = {"window": {"kind": "window", "x": W * 0.36, "y": H * 0.945, "zoom": 1.2, "frame": (W * 0.42, H * 0.52)},
                      "sofa": {"kind": "seat", "x": W * 0.68, "y": self.GROUND, "zoom": 1.3, "frame": (W * 0.66, H * 0.54)},
                      "sofa_right": {"kind": "seat", "x": W * 0.84, "y": self.GROUND, "zoom": 1.3}, "left": self.stand(0.22), "right": self.stand(0.46)}
        return cv.img.copy()


class HQ(World):
    """His own company's office: glass, a big clean desk, its sign on the wall, gold light."""
    kind, look, S = "hq", "clean", 104.0
    TOP = H * 0.735

    def paint(self):
        cv = ST.room(self.p, self.FLOOR)
        ST.window(cv, W * 0.02, H * 0.05, W * 0.34, H * 0.70, self.light, 12, frame=False, spill=[(W * 0.60, H * 0.98), (W * 0.16, H * 0.98)])
        for x in (0.02, 0.18, 0.34):
            cv.stroke([(W * x, H * 0.05), (W * x, H * 0.70)], hexc("#1B2028"), 10, wobble=0.0)
        cv.part([(W * 0.44, H * 0.10), (W * 0.86, H * 0.10), (W * 0.86, H * 0.34), (W * 0.44, H * 0.34)], hexc("#22303E"), 6)
        cv.glow(W * 0.65, H * 0.22, 420, hexc("#FFC46A"), 0.30, ry=180)
        if self.spec.get("sign"):
            from onehabit_closeups import write

            write(cv, str(self.spec["sign"])[:18].upper(), W * 0.65, H * 0.215, 84, "#F5E7C0", 800, most=W * 0.38)
        else:
            cv.part(catmull([(W * 0.62, H * 0.28), (W * 0.65, H * 0.15), (W * 0.68, H * 0.28)], closed=True, n=6), hexc("#E3C46A"), 5)
        tubes(cv, (0.55, 0.80), "#FFE2B0", 0.2)
        self.front_piece(cv, -20, W + 20)
        self.rim = [(hexc("#FFD9A0"), -math.pi * 0.85, -math.pi * 0.15)]
        self.marks = {"desk": {"kind": "table", "x": W * 0.60, "y": H * 0.795, "zoom": 1.28, "frame": (W * 0.58, H * 0.54)},
                      "window": {"kind": "window", "x": W * 0.20, "y": H * 0.945, "zoom": 1.2, "frame": (W * 0.24, H * 0.52)}, "left": self.stand(0.36),
                      "right": self.stand(0.90)}
        return cv.img.copy()

    def front_piece(self, cv, x0, x1):
        ST.counter_front(cv, max(x0, W * 0.42), min(x1, W * 0.80), self.TOP, 52, H * 0.94, "#E6DFD2")
        cv.part([(W * 0.46, self.TOP + 10), (W * 0.52, self.TOP + 10), (W * 0.525, self.TOP + 38), (W * 0.455, self.TOP + 38)], hexc("#2A2E35"), 4)


def supercar(cv, cx, gy, s=1.0):
    """A matte-black two-seat supercar from its side."""
    def q(x, y):
        return (cx + x * s, gy + y * s)
    body = catmull([q(-430, -40), q(-420, -96), q(-330, -124), q(-170, -150), q(-70, -214), q(70, -222), q(190, -170), q(330, -146), q(420, -112),
                    q(436, -60), q(420, -30), q(-400, -26)], closed=True, n=8)
    cv.part(body, hexc("#15171C"), 8)
    cv.part(catmull([q(-140, -152), q(-62, -202), q(60, -208), q(150, -164), q(10, -150)], closed=True, n=6), hexc("#2E4358"), 5)
    cv.stroke([q(0, -206), q(14, -152)], INK, 6, wobble=0.0)
    cv.stroke(catmull([q(-400, -96), q(-200, -128), q(60, -138), q(400, -112)], n=8), hexc("#4A505A"), 5)
    cv.part([q(150, -120), q(250, -128), q(240, -90), q(160, -86)], hexc("#08090C"), 4)
    cv.fill(catmull([q(-424, -92), q(-372, -112), q(-380, -88)], closed=True, n=5), hexc("#FFF2DA"))
    cv.glow(*q(-420, -96), 120 * s, hexc("#FFE2B0"), 0.5)
    cv.fill([q(408, -108), q(434, -98), q(432, -84), q(404, -92)], hexc("#E0312B"))
    for x in (-270, 270):
        cv.part(ell(*q(x, -34), 70 * s, 70 * s, 48), hexc("#0E1014"), 7)
        cv.part(ell(*q(x, -34), 46 * s, 46 * s, 40), hexc("#3A4048"), 4)
        for a in range(5):
            p = q(x + 40 * math.cos(a * 1.257), -34 + 40 * math.sin(a * 1.257))
            cv.stroke([q(x, -34), p], hexc("#8E979C"), 7 * s, wobble=0.0)


class Driveway(Outside):
    """A matte-black two-seat supercar on the drive before a fine house."""
    kind, S = "driveway", 98.0

    def paint(self):
        cv = self.sky(33, city=False)
        fine_house(self, cv, 0.5, 0.72)
        self.ground(cv, self.tone("#2E323A", "#8A7E6E", "#B4AEA2"), self.tone("#171A1F", "#5E564A", "#8A847A"))
        for x, s in ((0.05, 0.9), (0.95, 1.0)):
            tree(cv, W * x, self.FLOOR + 10, s, self.tone("#16241E", "#4E5E3C", "#5E8A48"))
        cv.fill(ell(W * 0.62, H * 0.905, 470, 34, 60), (0, 0, 0), 0.40)
        supercar(cv, W * 0.62, H * 0.90, 1.0)
        self.marks = {"beside": self.stand(0.30), "left": self.stand(0.16), "right": self.stand(0.47)}
        return cv.img.copy()


def fine_house(self, cv, x, size=1.0):
    wall, dark = self.tone("#39434F", "#C9A67A", "#EDE4D4"), self.tone("#22262E", "#6A4A34", "#8A5A40")
    x0, x1, y0 = W * (x - 0.36 * size), W * (x + 0.36 * size), H * 0.22
    cv.part([(x0, y0), (x1, y0), (x1, self.FLOOR), (x0, self.FLOOR)], wall, 6)
    cv.part([(x0 - 30, y0), (x1 + 30, y0), (x1 - 80, H * 0.09), (x0 + 80, H * 0.09)], dark, 6)
    cx = (x0 + x1) / 2
    for k in (-0.82, -0.46, 0.46, 0.82):
        for y in (0.28, 0.53):
            wx = cx + k * (x1 - x0) / 2
            cv.part([(wx - 46, H * y), (wx + 46, H * y), (wx + 46, H * (y + 0.15)), (wx - 46, H * (y + 0.15))], hexc("#E3B45A") if self.light == "night" else
                    hexc("#BFD8EA"), 5)
            cv.stroke([(wx, H * y), (wx, H * (y + 0.15))], INK, 4, wobble=0.0)
            if self.light == "night":
                cv.glow(wx, H * (y + 0.08), 130, hexc("#F5A623"), 0.25)
    for k in (-1, 1):
        cv.part([(cx + k * 120 - 14, H * 0.44), (cx + k * 120 + 14, H * 0.44), (cx + k * 120 + 14, self.FLOOR), (cx + k * 120 - 14, self.FLOOR)], hexc("#F2EDE0"), 5)
    cv.part([(cx - 160, H * 0.40), (cx + 160, H * 0.40), (cx + 160, H * 0.45), (cx - 160, H * 0.45)], hexc("#F2EDE0"), 5)
    ST.door(cv, cx - 62, cx + 62, H * 0.50, self.FLOOR, hexc("#2F4570"))


class House(Outside):
    """The front of a fine house: its door, its garden."""
    kind, S = "house", 98.0

    def paint(self):
        cv = self.sky(37, city=False)
        fine_house(self, cv, 0.5, 0.90)
        F.vgrad(cv, 0, self.FLOOR, W, H, self.tone("#1B2A20", "#6E7A4A", "#7FA85E"), self.tone("#101A14", "#4A5434", "#557E42"), 12)
        cv.stroke([(0, self.FLOOR), (W, self.FLOOR)], INK, 4, wobble=0.0)
        cv.fill([(W * 0.465, self.FLOOR), (W * 0.535, self.FLOOR), (W * 0.64, H), (W * 0.36, H)], self.tone("#4A4E55", "#B49E80", "#D6CBB4"))
        for x in (0.12, 0.24, 0.76, 0.88):
            cv.part(ell(W * x, self.FLOOR + 2, 70, 46, 30), self.tone("#16241E", "#4E5E3C", "#4E7E3C"), 4)
        for x, s in ((0.03, 1.1), (0.97, 1.2)):
            tree(cv, W * x, self.FLOOR + 16, s, self.tone("#16241E", "#4E5E3C", "#5E8A48"))
        self.marks = {"centre": self.stand(0.44), "left": self.stand(0.26), "right": self.stand(0.62)}
        return cv.img.copy()


class Car(World):
    """Inside his car, seen through the windscreen from the bonnet: him at the wheel, the passenger's seat, the world behind."""
    kind, look, S = "car", "cold", 120.0
    TOP = H * 0.72

    def paint(self):
        cv = Canvas(W, H, SS, R.gradient(W, H, hexc("#22262E"), hexc("#101318"), SS), 1.0)
        self.marks = {"drive": {"kind": "drive", "x": W * 0.63, "y": H * 0.86, "zoom": 1.2, "frame": (W * 0.60, H * 0.55)},
                      "passenger": {"kind": "drive", "x": W * 0.35, "y": H * 0.86, "zoom": 1.2}}
        for x in (0.35, 0.63):
            cv.part(F.rrect((W * x, H * 0.295), 150, 120, 40), hexc("#6A3A2A"), 6)
            for sd in (-1, 1):
                cv.stroke([(W * x + sd * 34, H * 0.34), (W * x + sd * 34, H * 0.40)], hexc("#8E979C"), 9, wobble=0.0)
            cv.part(F.rrect((W * x, H * 0.66), 300, 560, 70), hexc("#7A4430"), 6)
            for sd in (-1, 1):
                cv.stroke(catmull([(W * x + sd * 92, H * 0.43), (W * x + sd * 100, H * 0.62), (W * x + sd * 96, H * 0.88)], n=6),
                          hexc("#5A3022"), 6)
        self.rim = [(hexc("#FFD9A0") if self.light != "night" else hexc("#62B6D8"), -math.pi * 0.45, math.pi * 0.20)]
        self.centre = (W * 0.5, H * 0.52)
        return cv.img.copy()

    def seg(self, mark):
        x = mark["x"]
        driver = x > W * 0.5

        def piece(cv):
            ST.counter_front(cv, x - 260, x + 260, self.TOP, 70, H + 10, "#1B1F26")
            if driver:
                c = V(x, self.TOP + 30)
                cv.stroke(ell(c[0], c[1], 130, 96, 60), INK, 34, closed=True, wobble=0.0)
                cv.stroke(ell(c[0], c[1], 130, 96, 60), hexc("#2A2E35"), 22, closed=True, wobble=0.0)
                cv.part(ell(c[0], c[1] + 6, 46, 34, 30), hexc("#22262E"), 5)
        return piece

    def back(self, cv, t, state):
        sky = {"night": ("#0B1424", "#22324C"), "dawn": ("#6A78A8", "#FFC07A"), "day": ("#8FBDDC", "#E4EEF4")}[self.light]
        for x0, x1 in ((W * 0.04, W * 0.17), (W * 0.45, W * 0.53), (W * 0.83, W * 0.97)):   # the windows, the world going by
            F.vgrad(cv, x0, H * 0.16, x1, H * 0.60, hexc(sky[0]), hexc(sky[1]), 10)
            for k in range(6):
                bx = ((k * 120 + 240 * t * (1 if x0 > W / 2 else -1)) % 720) - 120 + x0
                a, b = max(x0, bx), min(x1, bx + 70)
                if b > a:
                    cv.fill([(a, H * 0.60 - 60 - 30 * (k % 3)), (b, H * 0.60 - 60 - 30 * (k % 3)), (b, H * 0.60), (a, H * 0.60)],
                            hexc("#0A111B") if self.night else hexc("#6E8094"))
            cv.stroke([(x0, H * 0.16), (x1, H * 0.16), (x1, H * 0.60), (x0, H * 0.60)], INK, 6, closed=True, wobble=0.0)

    def front(self, cv, t, state):
        cv.fill([(0, 0), (W, 0), (W, H * 0.10), (0, H * 0.10)], hexc("#0E1014"))
        for x0, x1, x2, x3 in ((0, 70, 150, 0), (W, W - 70, W - 150, W)):
            cv.fill([(x0, 0), (x1, 0), (x2, H), (x3, H)], hexc("#0E1014"))
        cv.part(F.rrect((W * 0.49, H * 0.135), 190, 62, 22), hexc("#22262E"), 5)
        for a, w_ in ((0.30, 0.05), (0.40, 0.02)):   # the windscreen's shine
            cv.fill([(W * a, 0), (W * (a + w_), 0), (W * (a + w_ - 0.20), H), (W * (a - 0.20), H)], hexc("#DCE8EA"), 0.06)
        if self.weather == "rain":
            for k in range(60):
                x, y = W * ((k * 0.137) % 1.0), H * (((k * 0.31) + 0.2 * t) % 1.0)
                cv.fill(ell(x, y, 3.4, 4.6, 10), hexc("#B5C6D8"), 0.6)


class Yacht(Outside):
    """The deck of a yacht: the rail, the sea, the sun."""
    kind, S = "yacht", 100.0
    FLOOR = H * 0.74

    def paint(self):
        cv = self.sky(41, city=False)
        F.vgrad(cv, 0, H * 0.50, W, self.FLOOR, self.tone("#12243A", "#B8764E", "#3F8FB8"), self.tone("#0A1626", "#6A4A58", "#2E6E98"), 14)
        if self.light == "dawn":
            for k in range(10):
                w_ = 300 - 24 * k
                cv.stroke([(W * 0.72 - w_ / 2, H * (0.51 + 0.022 * k)), (W * 0.72 + w_ / 2, H * (0.51 + 0.022 * k))], hexc("#FFD9A0"), 5, alpha=0.6, wobble=0.1)
        F.vgrad(cv, 0, self.FLOOR, W, H, hexc("#B98C58") if not self.night else hexc("#4A3A28"), hexc("#8A6238") if not self.night else hexc("#2E2418"), 12)
        for k in range(14):
            cv.stroke([(W / 2 + (W * k / 13 - W / 2) * 0.6, self.FLOOR), (W / 2 + (W * k / 13 - W / 2) * 1.4, H)], hexc("#6E4C2A"), 3, wobble=0.0)
        for y in (0.60, 0.67):
            cv.stroke([(0, H * y), (W, H * y)], INK, 13, wobble=0.0)
            cv.stroke([(0, H * y), (W, H * y)], hexc("#E9EDEA"), 8, wobble=0.0)
        for k in range(9):
            x = W * 0.125 * k
            cv.part([(x - 6, H * 0.59), (x + 6, H * 0.59), (x + 6, self.FLOOR + 6), (x - 6, self.FLOOR + 6)], hexc("#E9EDEA"), 4)
        pel = self.GROUND - 1.78 * self.S
        ST.sofa(cv, W * 0.60, W * 0.94, pel + 0.10 * self.S, H * 0.93, hexc("#F2EDE0"), 1.2 * self.S)
        self.marks = {"rail": {"kind": "window", "x": W * 0.34, "y": H * 0.925, "zoom": 1.2, "frame": (W * 0.40, H * 0.50)},
                      "lounge": {"kind": "seat", "x": W * 0.74, "y": self.GROUND + 30, "zoom": 1.3, "frame": (W * 0.70, H * 0.54)}, "left": self.stand(0.22),
                      "right": self.stand(0.48)}
        return cv.img.copy()


class Restaurant(World):
    """A fine restaurant: candles, white cloths, the city outside."""
    kind, look, S = "restaurant", "warm", 104.0
    TOP = H * 0.755

    def paint(self):
        cv = ST.room(self.p, self.FLOOR)
        ST.window(cv, W * 0.06, H * 0.06, W * 0.94, H * 0.52, "night", 21, frame=False)
        for k in range(6):
            cv.stroke([(W * (0.06 + 0.176 * k), H * 0.06), (W * (0.06 + 0.176 * k), H * 0.52)], hexc("#1B1512"), 12, wobble=0.0)
        for x in (0.2, 0.5, 0.8):
            cv.stroke([(W * x, 0), (W * x, H * 0.10)], INK, 4, wobble=0.0)
            cv.part(ell(W * x, H * 0.125, 46, 34, 30), hexc("#E8C27A"), 4)
            cv.glow(W * x, H * 0.13, 280, hexc("#F5A623"), 0.38)
        for x in (0.13, 0.87):
            cv.part(catmull([(W * x - 120, H * 0.66), (W * x + 120, H * 0.66), (W * x + 140, H * 0.86), (W * x - 140, H * 0.86)], closed=True, n=5), hexc("#D8CDB8"), 5)
        self.front_piece(cv, -20, W + 20)
        self.rim = [(WARM, -math.pi * 0.85, -math.pi * 0.15)]
        self.marks = {"left": {"kind": "table", "x": W * 0.36, "y": H * 0.815, "zoom": 1.3, "frame": (W * 0.5, H * 0.56)},
                      "right": {"kind": "table", "x": W * 0.64, "y": H * 0.815, "zoom": 1.3}, "waiter": self.stand(0.50, behind=True)}
        return cv.img.copy()

    def front_piece(self, cv, x0, x1):
        ST.counter_front(cv, max(x0, W * 0.20), min(x1, W * 0.80), self.TOP, 70, H + 10, "#E6DFD2")
        cv.part([(W * 0.496, self.TOP - 60), (W * 0.504, self.TOP - 60), (W * 0.504, self.TOP + 24), (W * 0.496, self.TOP + 24)], hexc("#F7F5EF"), 3)
        cv.glow(W * 0.5, self.TOP - 76, 150, hexc("#F5A623"), 0.55)
        cv.fill(ell(W * 0.5, self.TOP - 76, 8, 18, 18), hexc("#FFD21F"))
        for x in (0.36, 0.64):
            cv.part(ell(W * x, self.TOP + 38, 70, 18, 40), hexc("#FFFFFF"), 4)
            cv.part(ell(W * x, self.TOP + 34, 38, 10, 30), hexc("#B0563E"), 3)
            OB.glass(cv, (W * (x + 0.05), self.TOP + 10), 80, 0.0, "#E3C46A")


class Viewpoint(Outside):
    """A mountain top over a valley at sunrise."""
    kind, S = "viewpoint", 100.0
    FLOOR = H * 0.80

    def paint(self):
        cv = self.sky(43, city=False)
        for k, (base, amp, col) in enumerate(((0.56, 0.20, ("#22304A", "#7A6A88", "#8FA8C2")), (0.66, 0.16, ("#1B2840", "#5E5470", "#6E8AA8")),
                                              (0.76, 0.12, ("#141E30", "#443C54", "#4E6E8A")))):
            rng = np.random.default_rng(50 + k)
            pts = [(W * j / 10, H * (base - amp * rng.uniform(0.2, 1.0) * (0.6 + 0.4 * math.sin(j * 1.9 + k)))) for j in range(11)]
            cv.fill([(0, H), *catmull(pts, n=6), (W, H)], hexc({"night": col[0], "dawn": col[1], "day": col[2]}[self.light]))
        cv.part(catmull([(-30, H * 0.86), (W * 0.2, H * 0.82), (W * 0.5, H * 0.79), (W * 0.75, H * 0.83), (W * 0.88, H * 0.90), (W * 0.95, H * 1.04), (-30, H * 1.04)],
                        closed=True, n=8), self.tone("#22262C", "#5E4E44", "#7A6E5E"), 6)
        self.marks = {"edge": {"kind": "window", "x": W * 0.50, "y": H * 0.905, "zoom": 1.2, "frame": (W * 0.5, H * 0.50)}, "stand": self.stand(0.38),
                      "right": self.stand(0.62)}
        return cv.img.copy()


KINDS = {c.kind: c for c in (Warehouse, FastFood, CallCentre, Office, BossOffice, SecurityRoom, PackingRoom, Garage, FoodStall, Studio, Agency, WeightsGym,
                             BoxingGym, Track, Penthouse, HQ, Driveway, Car, House, Yacht, Restaurant, Viewpoint)}
