"""
The rest of the world (your script writer's prompt, section 10; your choice of 2026-12-02: "draw the whole menu"), drawn in
exactly the clips' style, composed at the clips' frame like the clips' own places (tools/onehabit_places.py, which stay as
they are). Each is an onehabit_places.Place; what it adds:

  marks   the kinds of spot: stand, counter (standing behind a counter), seat (sitting, facing us), table (sitting behind a
          table), floor (on the ground), and the special ones (shower, window, climb, bench, rack, bar, bag, drive, run)
  seg()   what stands in front of someone at a mark (the counter, the table), drawn over their body and under their arms

The vocabulary (what each place is, its lights, spots and extras) is tools/onehabit_words.py's.
"""

import math

import numpy as np

import onehabit_fx as F
import onehabit_objects as OB
import onehabit_rig as R
import onehabit_sets as ST
from onehabit_places import Place
from onehabit_rig import COOL, INK, WARM, Canvas, V, catmull, ell, hexc

W, H, SS = F.W, F.H, F.SS


class World(Place):
    """A place of the world: its light's palette, its spots, what's in front of them."""
    S = 108.0
    look = "cold"
    FLOOR = H * 0.80      # where the wall meets the floor
    GROUND = H * 0.955    # where people's feet are
    reach = 1.62          # half of how much of a counter or a table is drawn again in front of someone, in head sizes

    def draw(self):
        self.p = ST.pal(self.look, self.light)
        self.night = self.light == "night"
        self.rim = [(COOL, math.pi * 0.62, math.pi * 1.25)] if self.night else [(hexc("#FFD9A0") if self.light == "dawn" else
                                                                                 COOL, -math.pi * 0.45, math.pi * 0.20)]
        self.centre = (W * 0.5, H * 0.53)
        return self.paint()

    def paint(self) -> np.ndarray:
        raise NotImplementedError

    def front_piece(self, cv, x0, x1):
        """The counter or table between x0 and x1 (the places that have one)."""

    def seg(self, mark: dict):
        """What's in front of someone at a mark, as a function drawing it (over their body, under their arms), or None."""
        if mark.get("kind") not in ("counter", "table") or not getattr(self, "TOP", None):
            return None
        x, r = mark["x"], self.reach * self.S

        def piece(cv):
            before = cv.img.copy()
            self.front_piece(cv, -20, W + 20)
            x0, x1 = int(max(0, (x - r)) * SS), int(min(W, (x + r)) * SS)
            y0 = int((self.TOP - 4) * SS)
            now = cv.img[y0:, x0:x1].copy()
            cv.img[:] = before
            cv.img[y0:, x0:x1] = now
        return piece

    def stand(self, x, zoom=1.28, **kw):
        return {"kind": "stand", "x": W * x, "y": self.GROUND, "zoom": zoom, **kw}


# --- home ---------------------------------------------------------------------------------------------------------------------------
class Shower(World):
    """The shower: wet tiles, the water coming down on him, the glass steamed from his chest down."""
    kind, look, S = "shower", "cold", 138.0

    def paint(self):
        night = self.night
        cv = Canvas(W, H, SS, R.gradient(W, H, hexc("#25343F") if night else hexc("#8FA9B4"), hexc("#16212A") if night else
                                         hexc("#6A8490"), SS), 1.0)
        line = hexc("#1B2832") if night else hexc("#7B96A2")
        for k in range(10):
            cv.stroke([(0, H * 0.11 * k), (W, H * 0.11 * k)], line, 3, wobble=0.0)
        for k in range(17):
            cv.stroke([(W * 0.06 * k, 0), (W * 0.06 * k, H)], line, 3, wobble=0.0)
        if not night:
            cv.light([(W * 0.05, 0), (W * 0.30, 0), (W * 0.75, H), (W * 0.40, H)], hexc("#FFC46A"), 0.14, 60)
        cv.stroke([(W * 0.5, -5), (W * 0.5, H * 0.06)], hexc("#7B848A"), 16, wobble=0.0)
        cv.part(catmull([(W * 0.43, H * 0.125), (W * 0.45, H * 0.07), (W * 0.55, H * 0.07), (W * 0.57, H * 0.125)], closed=True,
                        n=6), hexc("#8E979C"), 5)
        cv.part([(W * 0.83, H * 0.48), (W * 0.91, H * 0.48), (W * 0.91, H * 0.50), (W * 0.83, H * 0.50)], hexc("#8E979C"), 4)
        for x, col in ((0.845, "#E6E1D6"), (0.875, "#3F8FA0")):
            cv.part([(W * x, H * 0.40), (W * (x + 0.02), H * 0.40), (W * (x + 0.02), H * 0.48), (W * x, H * 0.48)], hexc(col), 4)
        rng = np.random.default_rng(5)
        self.drops = [(rng.uniform(0.40, 0.60), rng.uniform(0, 1), rng.uniform(900, 1300), rng.uniform(40, 90)) for _ in range(90)]
        self.marks = {"shower": {"kind": "shower", "x": W * 0.5, "y": H * 0.40 + 5.25 * self.S, "zoom": 1.05,
                                 "frame": (W * 0.5, H * 0.50)}}
        self.centre = (W * 0.5, H * 0.5)
        return cv.img.copy()

    def front(self, cv, t, state):
        for x, y, sp, ln in self.drops:   # the water
            yy = H * 0.12 + ((y * H + sp * t) % (H * 0.92))
            xx = W * (0.5 + (x - 0.5) * (0.7 + 0.5 * yy / H))
            cv.stroke([(xx, yy), (xx - 2, yy + ln)], hexc("#CFE6F2"), 3.0, alpha=0.45, wobble=0.0)
        y = H * 0.655                      # the glass door, steamed from his chest down
        cv.fill([(W * 0.16, y), (W * 0.84, y), (W * 0.84, H), (W * 0.16, H)], hexc("#A9C3CE") if not self.night else
                hexc("#4A6270"), 0.90)
        for k in range(26):
            x = W * (0.17 + 0.026 * k)
            cv.stroke([(x, y + 26 + 60 * ((k * 7) % 5)), (x + 2, y + 120 + 60 * ((k * 7) % 5))], hexc("#CFE0E8"), 3, alpha=0.35,
                      wobble=0.0)
        cv.stroke([(W * 0.16, y), (W * 0.84, y)], hexc("#D6E4EA"), 7, wobble=0.0)
        for x in (0.16, 0.84):
            cv.stroke([(W * x, y), (W * x, H)], hexc("#7B848A"), 10, wobble=0.0)


class LivingRoom(World):
    """His living room: the sofa facing us, the TV's flicker on him, a low table before it (a landfill with "mess", else
    tidy)."""
    kind, look, S = "living_room", "cold", 108.0
    FLOOR = H * 0.78

    def paint(self):
        mess = bool(self.spec.get("mess"))
        cv = ST.room(self.p, self.FLOOR, boards=True)
        ST.window(cv, W * 0.06, H * 0.10, W * 0.24, H * 0.52, self.light, 4, spill=[(W * 0.50, H * 0.98), (W * 0.16, H * 0.98)])
        ST.shelf(cv, W * 0.74, W * 0.94, H * 0.30, not mess, 3)
        if mess:
            ST.clutter(cv, W * 0.76, W * 0.92, H * 0.30, 0.62 * self.S, 8, 4)
            for x, y in ((0.40, 0.20), (0.62, 0.14)):
                cv.fill(ell(W * x, H * y, 46, 30, 24), R.scaled(self.p["top"], 0.8), 0.5)
        else:
            ST.picture(cv, W * 0.42, H * 0.10, W * 0.58, H * 0.28, 4)
        ST.lamp_floor(cv, W * 0.885, H * 0.80, self.night and self.lamp and not mess)
        pel = self.GROUND - 1.78 * self.S
        ST.sofa(cv, W * 0.25, W * 0.75, pel + 0.10 * self.S, H * 0.90, hexc("#4A3A46") if mess else hexc("#3B5566"), 1.75 * self.S)
        if mess:
            ST.litter(cv, [(W * 0.11, H * 0.93), (W * 0.19, H * 0.87), (W * 0.83, H * 0.90), (W * 0.91, H * 0.95),
                           (W * 0.05, H * 0.97)], 0.75 * self.S, 2)
        self.marks = {"sofa": {"kind": "seat", "x": W * 0.5, "y": self.GROUND, "zoom": 1.36, "frame": (W * 0.5, H * 0.55)},
                      "left": {"kind": "seat", "x": W * 0.375, "y": self.GROUND, "zoom": 1.30},
                      "right": {"kind": "seat", "x": W * 0.625, "y": self.GROUND, "zoom": 1.30},
                      "stand": self.stand(0.16), "stand_right": self.stand(0.86),
                      "floor": {"kind": "floor", "x": W * 0.5, "y": self.GROUND, "zoom": 1.3}}
        self.centre = (W * 0.5, H * 0.54)
        return cv.img.copy()

    def back(self, cv, t, state):
        if self.night or state.get("screen", 0.0) > 0:
            ST.screen_light(cv, W * 0.5, H * 0.70, t, a=0.20 if state.get("screen", 0.0) > 0 else 0.10)

    def front(self, cv, t, state):
        if state.get("floor_used"):
            return
        y = H * 0.915
        ST.low_table(cv, W * 0.30, W * 0.70, y, H * 1.0)
        if self.spec.get("mess"):
            ST.clutter(cv, W * 0.32, W * 0.68, y + 14, 0.78 * self.S, 6, 10)
        else:
            OB.book(cv, (W * 0.36, y - 6), 0.5 * self.S, 1.5)
            R.mug(cv, W * 0.62, y + 16, 0.085 * H)


class Den(World):
    """A gaming den in a basement: screens glowing on him from the desk before him, posters, a strip of light, cans."""
    kind, look, S = "den", "cold", 120.0
    TOP = H * 0.775

    def paint(self):
        cv = Canvas(W, H, SS, R.gradient(W, H, hexc("#1B1830"), hexc("#0D0C18"), SS), 1.0)
        for k in range(1, 6):   # brick
            cv.stroke([(0, H * 0.125 * k), (W, H * 0.125 * k)], hexc("#151328"), 4, wobble=0.0)
        for r in range(7):
            for k in range(9):
                x = W * 0.125 * (k + 0.5 * (r % 2))
                cv.stroke([(x, H * 0.125 * r), (x, H * 0.125 * (r + 1))], hexc("#151328"), 4, wobble=0.0)
        cv.stroke([(W * 0.04, H * 0.045), (W * 0.96, H * 0.045)], hexc("#C04AE0"), 8, wobble=0.0)
        cv.glow(W * 0.5, H * 0.05, W * 0.62, hexc("#6A2A8A"), 0.55, ry=H * 0.34)
        ST.poster(cv, W * 0.08, H * 0.13, W * 0.20, H * 0.46, "#7A2E6A", 2)
        ST.poster(cv, W * 0.79, H * 0.12, W * 0.91, H * 0.44, "#2E4E7A", 5)
        ST.shelf(cv, W * 0.24, W * 0.40, H * 0.22, False)
        OB.trophy(cv, (W * 0.29, H * 0.175), 0.9 * self.S)
        OB.can(cv, (W * 0.35, H * 0.185), self.S, 0.0, "#A33A2B")
        chair = [(W * 0.42, H * 0.80), (W * 0.425, H * 0.40), (W * 0.45, H * 0.32), (W * 0.55, H * 0.32), (W * 0.575, H * 0.40),
                 (W * 0.58, H * 0.80)]
        cv.part(catmull(chair, closed=True, n=6), hexc("#20202C"), 6)
        cv.stroke([(W * 0.447, H * 0.42), (W * 0.447, H * 0.75)], hexc("#A33A2B"), 9, wobble=0.0)
        cv.stroke([(W * 0.553, H * 0.42), (W * 0.553, H * 0.75)], hexc("#A33A2B"), 9, wobble=0.0)
        self.front_piece(cv, -20, W + 20)
        self.rim = [(hexc("#5AA7D8"), math.pi * 0.10, math.pi * 0.90), (hexc("#C04AE0"), -math.pi * 0.75, -math.pi * 0.25)]
        self.marks = {"chair": {"kind": "table", "x": W * 0.5, "y": H * 0.855, "zoom": 1.24, "frame": (W * 0.5, H * 0.58)},
                      "left": self.stand(0.17, behind=True), "right": self.stand(0.83, behind=True)}
        self.centre = (W * 0.5, H * 0.55)
        return cv.img.copy()

    def front_piece(self, cv, x0, x1):
        ST.counter_front(cv, x0, x1, self.TOP, 70, H + 10, "#2A2430")
        for sx in (0.215, 0.785):   # the screens' backs, their light on him
            cv.part([(W * (sx - 0.085), H * 0.565), (W * (sx + 0.085), H * 0.565), (W * (sx + 0.085), H * 0.765),
                     (W * (sx - 0.085), H * 0.765)], hexc("#15151C"), 6)
            cv.part([(W * (sx - 0.012), H * 0.765), (W * (sx + 0.012), H * 0.765), (W * (sx + 0.02), H * 0.80),
                     (W * (sx - 0.02), H * 0.80)], hexc("#1B1B24"), 4)
        if self.spec.get("mess"):
            ST.clutter(cv, W * 0.33, W * 0.67, self.TOP + 58, 0.72 * self.S, 11, 6)
        else:
            OB.energy(cv, (W * 0.64, self.TOP + 10), self.S)

    def back(self, cv, t, state):
        ST.screen_light(cv, W * 0.5, H * 0.66, t, "#5AA7D8", 560, 0.22)


class Dining(World):
    """The family's dinner table under its lamp: plates, people behind it facing us."""
    kind, look, S = "dining", "warm", 104.0
    TOP = H * 0.735

    def paint(self):
        cv = ST.room(self.p, self.FLOOR)
        ST.window(cv, W * 0.70, H * 0.12, W * 0.89, H * 0.46, self.light, 6)
        ST.picture(cv, W * 0.10, H * 0.14, W * 0.24, H * 0.34, 2)
        ST.shelf(cv, W * 0.30, W * 0.46, H * 0.20, True, 7)
        x = W * 0.5
        cv.stroke([(x, 0), (x, H * 0.14)], INK, 4, wobble=0.0)
        cv.part([(x - 44, H * 0.14), (x + 44, H * 0.14), (x + 92, H * 0.215), (x - 92, H * 0.215)], hexc("#2A221C"), 5)
        if self.night:
            cv.glow(x, H * 0.23, 220, hexc("#F5A623"), 0.5, ry=90)
            cv.light([(x - 88, H * 0.215), (x + 88, H * 0.215), (W * 0.80, H * 0.99), (W * 0.20, H * 0.99)], hexc("#F5A623"), 0.14, 50)
            self.rim = [(WARM, -math.pi * 0.85, -math.pi * 0.15)]
        self.front_piece(cv, -20, W + 20)
        y = H * 0.79
        self.marks = {"middle": {"kind": "table", "x": W * 0.5, "y": y, "zoom": 1.3, "frame": (W * 0.5, H * 0.55)},
                      "left": {"kind": "table", "x": W * 0.315, "y": y, "zoom": 1.3},
                      "right": {"kind": "table", "x": W * 0.685, "y": y, "zoom": 1.3},
                      "stand": self.stand(0.12, behind=True)}
        self.centre = (W * 0.5, H * 0.52)
        return cv.img.copy()

    def front_piece(self, cv, x0, x1):
        ST.counter_front(cv, max(x0, W * 0.16), min(x1, W * 0.84), self.TOP, 74, H * 0.875, "#6A4A30")
        for fx in (0.20, 0.80):
            cv.part([(W * fx - 14, H * 0.875), (W * fx + 14, H * 0.875), (W * fx + 10, H * 0.99), (W * fx - 10, H * 0.99)],
                    hexc("#3A281A"), 4)
        for px in (0.315, 0.5, 0.685):   # a plate, a fork and a glass before each
            c = (W * px, self.TOP + 40)
            cv.part(ell(c[0], c[1], 70, 18, 40), hexc("#E6E1D6"), 4)
            cv.part(ell(c[0], c[1] - 3, 40, 10, 30), hexc("#B87C34"), 3)
            cv.part(ell(c[0] + 18, c[1] - 6, 16, 6, 18), hexc("#5E9440"), 2)
            OB.glass(cv, (W * (px + 0.055), self.TOP + 18), 0.75 * self.S, 0.0, "#8FB4C8")


class FrontDoor(World):
    """The door of his home from outside: the wall, the step, the mat, a lamp; letters, a notice on it, parcels before it."""
    kind, look, S = "front_door", "warm", 108.0
    FLOOR = H * 0.86
    GROUND = H * 0.955

    def paint(self):
        night = self.night
        wall = (hexc("#232A34"), hexc("#171C23")) if night else (hexc("#B9A488"), hexc("#97836A"))
        cv = Canvas(W, H, SS, R.gradient(W, H, *wall, SS), 1.0)
        line = R.scaled(wall[0], 0.86)
        for k in range(14):                                                       # boards
            cv.stroke([(0, H * 0.066 * k), (W, H * 0.066 * k)], line, 3, wobble=0.0)
        F.vgrad(cv, 0, self.FLOOR, W, H, hexc("#2A2E34") if night else hexc("#7E7668"), hexc("#14171B") if night else
                hexc("#57503F"), 12)
        cv.part([(W * 0.33, self.FLOOR - 4), (W * 0.67, self.FLOOR - 4), (W * 0.70, self.FLOOR + 34), (W * 0.30, self.FLOOR + 34)],
                hexc("#4A4E55") if night else hexc("#A59A88"), 5)                     # the step
        col = hexc("#5A2E2E") if night else hexc("#A33A2B")
        ST.door(cv, W * 0.425, W * 0.575, H * 0.20, self.FLOOR - 4, col)
        cv.part([(W * 0.555, H * 0.52), (W * 0.567, H * 0.52), (W * 0.567, H * 0.545), (W * 0.555, H * 0.545)], hexc("#C9B27A"), 3)
        cv.part([(W * 0.47, H * 0.63), (W * 0.53, H * 0.63), (W * 0.53, H * 0.655), (W * 0.47, H * 0.655)], hexc("#2A221C"), 3)
        cv.part([(W * 0.44, self.FLOOR + 4), (W * 0.56, self.FLOOR + 4), (W * 0.575, self.FLOOR + 26), (W * 0.425, self.FLOOR + 26)],
                hexc("#4A3626"), 4)                                                # the mat
        lx, ly = W * 0.615, H * 0.30                                              # the lamp by the door
        cv.part([(lx - 16, ly - 30), (lx + 16, ly - 30), (lx + 22, ly + 24), (lx - 22, ly + 24)], hexc("#E8C27A") if night else
                hexc("#5A5E66"), 4)
        if night:
            cv.glow(lx, ly, 260, hexc("#F5A623"), 0.5, ry=240)
            cv.light([(lx - 20, ly + 24), (lx + 20, ly + 24), (W * 0.72, H * 0.98), (W * 0.46, H * 0.98)], hexc("#F5A623"), 0.14, 50)
        ST.window(cv, W * 0.10, H * 0.22, W * 0.25, H * 0.55, "night" if night else self.light, 9)
        ST.window(cv, W * 0.76, H * 0.22, W * 0.91, H * 0.55, "night" if night else self.light, 2)
        if self.spec.get("notice"):
            cv.part([(W * 0.47, H * 0.34), (W * 0.53, H * 0.34), (W * 0.53, H * 0.46), (W * 0.47, H * 0.46)], hexc("#E9E4D6"), 4)
            cv.fill([(W * 0.475, H * 0.35), (W * 0.525, H * 0.35), (W * 0.525, H * 0.375), (W * 0.475, H * 0.375)], hexc("#B8231E"))
            for k in range(3):
                cv.stroke([(W * 0.477, H * (0.395 + 0.018 * k)), (W * 0.52, H * (0.395 + 0.018 * k))], hexc("#6A665E"), 3)
        if self.spec.get("parcels"):
            for x, y, w_, h_ in ((0.345, 0.0, 1.5, 1.0), (0.365, -0.085, 1.1, 0.8), (0.635, 0.0, 1.3, 1.1)):
                OB.box(cv, (W * x, self.FLOOR + 8 + H * y - 0.0 * h_), self.S, 0.0, w_, h_)
        self.rim = [(WARM, -math.pi * 0.40, math.pi * 0.20)] if night else [(hexc("#FFD9A0"), -math.pi * 0.85, -math.pi * 0.25)]
        self.marks = {"door": self.stand(0.5), "left": self.stand(0.28), "right": self.stand(0.72)}
        self.centre = (W * 0.5, H * 0.53)
        return cv.img.copy()


class HomeKitchen(World):
    """A kitchen with its sink before him and its fridge: by day, at dawn, at night."""
    kind, look, S = "home_kitchen", "warm", 108.0
    TOP = H * 0.735

    def paint(self):
        cv = ST.room(self.p, self.FLOOR)
        ST.window(cv, W * 0.36, H * 0.10, W * 0.60, H * 0.46, self.light, 5, spill=[(W * 0.70, H * 0.98), (W * 0.36, H * 0.98)])
        for k in range(2):                                                        # cupboards
            x = W * (0.05 + 0.135 * k)
            cv.part([(x, H * 0.06), (x + W * 0.125, H * 0.06), (x + W * 0.125, H * 0.34), (x, H * 0.34)], self.p["dark"], 5)
            cv.stroke([(x + W * 0.10, H * 0.24), (x + W * 0.10, H * 0.30)], hexc("#B09A78"), 4, wobble=0.0)
        fx0, fx1 = W * 0.76, W * 0.92                                             # the fridge
        cv.part([(fx0, H * 0.15), (fx1, H * 0.15), (fx1, H * 0.90), (fx0, H * 0.90)], hexc("#5E6B76") if self.night else
                hexc("#C9D2D8"), 6)
        cv.stroke([(fx0, H * 0.42), (fx1, H * 0.42)], INK, 4, wobble=0.0)
        for y0, y1 in ((0.30, 0.39), (0.46, 0.58)):
            cv.part([(fx0 + 16, H * y0), (fx0 + 28, H * y0), (fx0 + 28, H * y1), (fx0 + 16, H * y1)], hexc("#8E979C"), 3)
        for x, y, c in ((0.83, 0.20, "#B8452E"), (0.87, 0.27, "#E3A52E"), (0.82, 0.32, "#3F8FA0")):
            cv.part([(W * x, H * y), (W * x + 40, H * y), (W * x + 40, H * y + 34), (W * x, H * y + 34)], hexc(c), 2.5)
        if self.night and self.lamp:
            lx = W * 0.48
            cv.part([(lx - 44, 0), (lx + 44, 0), (lx + 66, 34), (lx - 66, 34)], hexc("#2A221C"), 4)
            cv.glow(lx, 40, 260, hexc("#F5A623"), 0.5, ry=120)
            cv.light([(lx - 60, 34), (lx + 60, 34), (W * 0.74, H * 0.99), (W * 0.22, H * 0.99)], hexc("#F5A623"), 0.13, 50)
            self.rim = [(WARM, -math.pi * 0.85, -math.pi * 0.15)]
        self.front_piece(cv, -20, W + 20)
        self.sink = V(W * 0.555, self.TOP + 24)
        self.marks = {"counter": {"kind": "counter", "x": W * 0.48, "y": H * 0.985, "zoom": 1.28, "frame": (W * 0.48, H * 0.52)},
                      "counter_left": {"kind": "counter", "x": W * 0.26, "y": H * 0.985, "zoom": 1.28},
                      "fridge": self.stand(0.70, behind=True), "left": self.stand(0.14, behind=True),
                      "right": self.stand(0.88, behind=True)}
        self.centre = (W * 0.5, H * 0.52)
        return cv.img.copy()

    def front_piece(self, cv, x0, x1):
        ST.counter_front(cv, x0, min(x1, W * 0.735), self.TOP, 52, H + 10, "#5A4636" if self.night else "#B8A48A")
        for k in range(5):
            x = W * (0.02 + 0.145 * k)
            cv.stroke([(x, H * 0.815), (x + W * 0.125, H * 0.815), (x + W * 0.125, H * 1.02), (x, H * 1.02)],
                      hexc("#2E241C") if self.night else hexc("#8E7C64"), 4, closed=True, wobble=0.0)
        sx = W * 0.555                                                            # the sink and its tap
        cv.part(ell(sx, self.TOP + 26, 120, 20, 50), hexc("#8E979C"), 5)
        cv.part(ell(sx, self.TOP + 28, 100, 14, 50), hexc("#3A4248"), 3)
        cv.part(R.tube([(sx + 104, self.TOP + 10), (sx + 104, self.TOP - 66), (sx + 92, self.TOP - 84), (sx + 58, self.TOP - 82),
                        (sx + 50, self.TOP - 60)], [8, 8, 8, 7, 6]), hexc("#8E979C"), 4)
        if self.spec.get("mess"):
            ST.clutter(cv, W * 0.05, W * 0.40, self.TOP + 36, 0.72 * self.S, 4, 8)
        else:
            R.mug(cv, W * 0.10, self.TOP + 36, 0.095 * H)


KINDS = {c.kind: c for c in (Shower, LivingRoom, Den, Dining, FrontDoor, HomeKitchen)}
