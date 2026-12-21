"""
The things the looks can draw by name. Two kinds:

  outlines   the silhouette of a thing from the side, with its inner shapes: what cracks open in Glow World and what
             Pencil to Blueprint draws. About 900 of them, made by --pack from two openly licensed icon sets
             (Phosphor, MIT; Health Icons, CC0) into assets/objects/outlines.json.gz, with their licences beside it.
  solids     a clay model built of simple shapes (boxes, tubes, balls, cones): what stands in Scale Lineup when none of
             its own shapes is right. Claude writes one when it's missing, checks it and keeps it in
             assets/objects/solids/ (the library that grows).

  names()               the outlines there are
  find(name)            the outline closest to a name ("human heart" -> "heart-organ"), or None
  outline(name)         its drawing: {"w": 100, "h": height, "shapes": [[[x, y]...]...], "holes": [...], "body": its whole
                        silhouette, when it's drawn in separate pieces}; y goes up, the ground is 0
  drawing(name)         the same as pencil strokes, for Pencil to Blueprint
  solid(name)           a clay model's parts, or None
  check_solid(parts)    what's wrong with a model's parts (empty: nothing)
  keep_solid(name, ...) adds one to the library

Usage:
    python tools/make/objects.py --find "human brain"
    python tools/make/objects.py --pack PHOSPHOR_PACKAGE HEALTHICONS_PACKAGE     # the two npm packages, unpacked
    python tools/make/objects.py --sheet out.png                                 # every outline on one page
"""

import argparse
import gzip
import json
import math
import re
import sys
import xml.etree.ElementTree as ET
from functools import lru_cache
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # tools/: common.py there finds the rest

from common import ASSETS_DIR  # noqa: E402

FOLDER = ASSETS_DIR / "objects"
OUTLINES = FOLDER / "outlines.json.gz"
SOLIDS = FOLDER / "solids"
TONES = ("clay", "band", "window", "figure")
SHAPES = ("box", "rbox", "cyl", "cone", "sphere", "gable", "capsule", "taper")
MAX_PARTS = 40

# Landmarks everyone knows the size of (metres), and what draws them: a clay model of their own (assets/objects/solids/,
# made by hand) or one of the engine's ready kinds.
LANDMARKS = {"Statue of Liberty": (93, "statue-of-liberty"), "Big Ben": (96, "big-ben"), "Great Pyramid": (139, "pyramid"),
             "Golden Gate tower": (227, "golden-gate-tower"), "Eiffel Tower": (330, "eiffel-tower"), "Empire State": (443, "empire-state"),
             "Burj Khalifa": (828, "burj-khalifa"), "Mount Everest": (8849, "mountain")}

# What people call a thing -> what the library calls it (only where the words don't meet by themselves).
ALSO = {
    "globe": "earth", "planet earth": "earth", "world": "earth",
    "heart": "heart-organ", "human heart": "heart-organ", "nerve": "nerve", "neuron": "nerve", "nerve cell": "nerve", "cell": "cell-nuclei",
    "blood": "blood-drop", "germ": "bacteria", "microbe": "bacteria", "bulb": "lightbulb", "light bulb": "lightbulb", "idea": "lightbulb",
    "sunlight": "sun", "money": "money", "cash": "money", "processor": "chip", "microchip": "chip", "computer chip": "chip",
    "ship": "boat", "law": "scales", "justice": "scales",
    "nuclear": "radioactive", "radiation": "radioactive", "gut": "intestine", "guts": "intestine",
    "muscle": "arm", "pill": "pill", "medicine": "pill", "sleep": "moon", "night": "moon", "memory": "brain", "mind": "brain", "human brain": "brain",
    "ice": "snowflake", "cold": "snowflake", "heat": "fire", "flame": "fire", "energy": "lightning", "electricity": "lightning",
    "power": "lightning", "time": "hourglass", "clock": "clock", "city": "city", "ocean": "waves", "sea": "waves", "wave": "waves",
    "battle": "sword", "king": "crown", "queen": "crown", "signal": "broadcast", "wifi": "wifi-high", "internet": "wifi-high",
    "smartphone": "phone", "computer": "desktop", "ai": "chip", "robot": "robot",
}


# --- the library ----------------------------------------------------------------------

@lru_cache(maxsize=1)
def _library() -> dict:
    with gzip.open(OUTLINES, "rt", encoding="utf-8") as f:
        return json.load(f)


def names() -> list[str]:
    return sorted(_library())


def slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", str(name or "").lower()).strip("-")


def words_in(name: str) -> set[str]:
    words = {w for w in slug(name).split("-") if w and w not in ("a", "an", "the", "of", "human", "your", "my", "old", "big", "small")}
    return words | {w[:-1] for w in words if len(w) > 3 and w.endswith("s") and not w.endswith("ss")}


def find(name: str) -> str | None:
    """The outline a name means: itself, what it's also called, or the closest by its words (None: nothing near)."""
    library, plain = _library(), slug(name)
    if plain in library:
        return plain
    for key in (plain, plain.removeprefix("human-").removeprefix("the-")):
        called = ALSO.get(key.replace("-", " "))
        if called in library:
            return called
        if key in library:
            return key
    want = words_in(name)
    if not want:
        return None
    best, score = None, 0.0
    for key, item in library.items():
        own = words_in(key)
        s = 2.0 * len(want & own) / (len(want) + len(own))  # the words they share
        if s < 0.6:
            tags = [words_in(t) for t in item.get("tags") or []]
            s = max(s, 0.62 if want in tags else 0.0)
        if s > score:
            best, score = key, s
    return best if score >= 0.6 else None


def near(name: str, n: int = 6) -> list[str]:
    """Outlines whose names share letters or words with this one, for "did you mean"."""
    import difflib
    library = names()
    want = words_in(name)
    hits = [k for k in library if want & words_in(k)]
    return list(dict.fromkeys(hits + difflib.get_close_matches(slug(name), library, n, 0.5)))[:n]


def outline(name: str) -> dict | None:
    key = find(name)
    if not key:
        return None
    item = _library()[key]
    return {"name": key, "w": 100, "h": item["h"], "shapes": item["shapes"], "holes": item["holes"],
            **({"body": item["body"]} if item.get("body") else {})}


CORNER = math.radians(34)  # a traced line turning more than this at a point has a corner there


def _strokes(loop: list) -> list[dict]:
    """A closed traced line as the strokes a hand would draw: from corner to corner, straight or curved."""
    n = len(loop)

    def turn(i):
        a, b, c = loop[i - 1], loop[i], loop[(i + 1) % n]
        d = math.atan2(c[1] - b[1], c[0] - b[0]) - math.atan2(b[1] - a[1], b[0] - a[0])
        return abs((d + math.pi) % (2 * math.pi) - math.pi)

    corners = [i for i in range(n) if turn(i) > CORNER]
    if len(corners) < 2:
        return [{"kind": "outline", "pts": loop, "smooth": True, "closed": True}]
    out = []
    for a, b in zip(corners, corners[1:] + [corners[0] + n]):
        pts = [loop[i % n] for i in range(a, b + 1)]
        out.append({"kind": "outline", "pts": pts, **({"smooth": True} if len(pts) > 2 else {})})
    return out


def drawing(name: str) -> dict | None:
    """An outline as Pencil to Blueprint draws it (motion/src/looks/pencil-blueprint/objects.ts Drawing), with its
    height and its width as the sizes that can be given."""
    o = outline(name)
    if not o:
        return None
    h = o["h"]
    strokes = [{"kind": "ground", "pts": [[-8, 0], [108, 0]]}, {"kind": "axis", "pts": [[50, -5], [50, h + 6]]},
               {"kind": "axis", "pts": [[-6, round(h / 2, 1)], [106, round(h / 2, 1)]]}]
    loops = sorted(o["shapes"] + o["holes"], key=lambda p: -_area(p))[:14]
    strokes += [s for loop in loops for s in _strokes(loop)]
    return {"strokes": strokes, "heart": [50, round(h / 2, 1)],
            "dims": {"height": {"type": "v", "from": 0, "to": h, "x": 100}, "width": {"type": "h", "from": 0, "to": 100, "y": 0}}}


def _area(p: list) -> float:
    return abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(p, p[1:] + p[:1]))) / 2


# --- the clay models that are written when they're missing ---------------------------------------

def solid(name: str) -> dict | None:
    path = SOLIDS / f"{slug(name)}.json"
    try:
        return json.loads(path.read_text(encoding="utf-8")) if slug(name) else None
    except (OSError, ValueError):
        return None


def landmark(name: str, height: float) -> str | None:
    """The landmark a thing of a lineup is (its name and its height are a landmark's)."""
    words = words_in(name)
    return next((k for k, (tall, _) in LANDMARKS.items() if words & words_in(k) and abs(height - tall) <= 0.02 * tall), None)


def solids() -> list[str]:
    return sorted(p.stem for p in SOLIDS.glob("*.json"))


def keep_solid(name: str, parts: list[dict], by: str = "") -> dict:
    SOLIDS.mkdir(parents=True, exist_ok=True)
    made = {"name": slug(name), "parts": parts, **({"by": by} if by else {})}
    (SOLIDS / f"{slug(name)}.json").write_text(json.dumps(made, ensure_ascii=False), encoding="utf-8", newline="\n")
    return made


def _numbers(value, n: int) -> list[float] | None:
    if not isinstance(value, (list, tuple)) or len(value) != n:
        return None
    if any(isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) for v in value):
        return None
    return [float(v) for v in value]


def check_solid(parts) -> tuple[list[dict], list[str]]:
    """A model's parts in the shape the engine draws (motion/src/kit/clay.tsx Part, the whole thing one unit high and
    standing on 0), and what's wrong with them."""
    if not isinstance(parts, list) or not parts:
        return [], ["it has no parts"]
    out, problems = [], []
    if len(parts) > MAX_PARTS:
        problems.append(f"it has {len(parts)} parts (at most {MAX_PARTS})")
    for k, p in enumerate(parts[:MAX_PARTS], start=1):
        if not isinstance(p, dict) or p.get("shape") not in SHAPES:
            problems.append(f"part {k} has no known shape ({', '.join(SHAPES)})")
            continue
        size, at, rot = _numbers(p.get("size"), 3), _numbers(p.get("at"), 3), _numbers(p.get("rot") or [0, 0, 0], 3)
        if not size or not at or rot is None:
            problems.append(f"part {k} needs size [a, b, c] and at [x, y, z] in numbers")
            continue
        if size[0] <= 0 or size[1] <= 0 or max(size[0], size[1]) > 3 or max(abs(v) for v in at) > 3:
            problems.append(f"part {k} is out of scale (the whole thing is 1 high)")
            continue
        if p["shape"] in ("cyl", "cone") and size[2] < 3:
            size[2] = 28.0
        out.append({"shape": p["shape"], "size": [round(v, 4) for v in size], "at": [round(v, 4) for v in at],
                    "rot": [round(v, 4) for v in rot], "tone": p.get("tone") if p.get("tone") in TONES else "clay"})
    if out:
        low, high = reach(out)
        if high - low < 0.2 or high > 1.6 or low < -0.3:
            problems.append(f"it reaches from {low:.2f} to {high:.2f}: it must stand on 0 and be 1 high")
    return out, problems


def reach(parts: list[dict]) -> tuple[float, float]:
    """About how low and how high the parts reach (turned parts by their longest side)."""
    lows, highs = [], []
    for p in parts:
        a, b, c = p["size"]
        tall = {"sphere": a * (b or 1), "capsule": b / 2, "gable": b}.get(p["shape"], b / 2)
        if any(abs(r) > 0.2 for r in (p["rot"][0], p["rot"][2])):
            tall = max(tall, a / 2 if p["shape"] in ("box", "rbox", "gable") else a, c / 2 if p["shape"] in ("box", "rbox", "gable") else 0)
        lows.append(p["at"][1] - (0 if p["shape"] == "gable" else tall))
        highs.append(p["at"][1] + tall)
    return min(lows), max(highs)


# --- making the outlines from the icon sets -------------------------------------------------------

SIZE = 1200          # px an icon is drawn at to trace it
EPS = 1.1            # px a traced line may be off
SVG = "{http://www.w3.org/2000/svg}"
TOKEN = re.compile(r"([MmLlHhVvCcSsQqTtAaZz])|(-?(?:\d+\.\d*|\.\d+|\d+)(?:[eE][-+]?\d+)?)")
ARGS = {"M": 2, "L": 2, "H": 1, "V": 1, "C": 6, "S": 4, "Q": 4, "T": 2, "A": 7, "Z": 0}

PHOSPHOR_KINDS = {"nature", "objects", "health & wellness", "maps & travel", "games", "weather", "commerce", "finances", "people"}
PHOSPHOR_NOT = re.compile(
    r"logo|arrow|caret|slash|^(user|users|chat|text|list|file|folder|number|letter|gender|read|sign|dots|chart|trend|"
    r"percent|currency|receipt|invoice|credit|contactless|cardholder|identification|address|article|navigation|hash|equals|"
    r"plus|minus|divide|x|check|wheelchair|toilet|map-pin-|calendar|handshake|arrows|push-pin|bookmark|tag|ticket|funnel|"
    r"sliders|swap|spinner|selection|squares|stack|table|textbox|tray|password|sticker|kanban|picnic|seal|warning|intersect|"
    r"exclude|unite|subtract|circle|square|rectangle|polygon|pentagon|octagon|hexagon|parallelogram|triangle|diamond|"
    r"notches|placeholder|poker|play|smiley|wifi-[lmnx]|cell-|battery-(?!full)|battery.*vertical|thermometer-(?!hot)|"
    r"globe-(?:hemisphere-east|simple|stand|x)|clock-(?!$)|shopping-(?!cart$)|shield-(?!$)|lock-(?:key|laminated|simple)|"
    r"heart-(?!$)|house-(?!$)|road-|train-(?:regional|simple)|bell-|eye-|lightbulb-|device-(?:rotate|tablet-(?:camera|speaker)|mobile-)|"
    r"finn-|lego|bug-(?:droid|beetle)|copy|trademark|virtual-reality|usb$|prohibit|link|path$|scan-|escalator|dice-(?!five)|hourglass-|"
    r"paperclip|star-(?:of|and)|pentagram|spade$|club$|strategy|hand-swipe|hand-(?:deposit|withdraw)|cube-|compass-rose|crown-|"
    r"paper-plane-|megaphone-|umbrella-|tote-|trolley-|suitcase-|handbag-|moped-|paint-brush-|chalkboard-|book-open-|flag-banner|"
    r"drop-|magnet-|ladder-|fire-simple|fish-simple|anchor-simple|bag-simple|plugs-|gps-|television-|coin-|angle$|exam$|swatches|"
    r"call-bell|person-simple-(?:circle|tai|snowboard)|person-arms|sneaker-|ranking|mask-sad|finder)")
PHOSPHOR_ALSO = {"cpu", "robot", "atom", "wifi-high", "broadcast", "desktop", "laptop", "device-mobile", "hard-drives", "camera", "television",
                 "radio", "satellite", "gear", "wrench", "book", "clock", "shield", "lock", "key", "magnet", "flask", "gps", "microscope", "rocket",
                 "rocket-launch", "battery-full", "lightbulb", "eye", "hand", "fingerprint", "microphone", "headphones", "bug", "virus", "envelope",
                 "bomb", "magnifying-glass", "telescope", "graduation-cap", "bank", "newspaper", "trash", "database", "cloud", "circuitry",
                 "memory", "plug", "solar-panel", "wind", "hourglass", "timer", "alarm", "gavel", "scales", "calculator", "printer", "keyboard",
                 "house", "heart", "bell", "coins", "coin", "money", "piggy-bank", "vault", "currency-dollar", "currency-btc"}
PHOSPHOR_NAMES = {"globe-hemisphere-west": "earth", "device-mobile": "phone", "device-tablet": "tablet", "cpu": "chip"}
HEALTH = {
    "body": "antibody arm bacteria bladder blood-cells blood-drop blood-vessel body bone-long bone cell-nuclei colon dna ear enzyme eye foot "
            "gallbladder hair head heart-organ intestine joints kidneys leg liver lungs lymph-nodes mouth nerve neurology nose pancreas skeleton "
            "skull spine spleen stomach thyroid tissue tooth",
    "blood": "blood-bag", "vehicles": "4x4 ambulance basic-motorcycle bike drone helicopter machinery small-plane",
    "places": "church city forest home hospital market-stall mosque temple village",
    "nutrition": "dairy fruits hot-meal vegetables sugar unhealthy-food",
    "zoonoses": "animal-bat animal-chicken animal-cow animal-donkey animal-pig animal-rat animal-snake animal-spider mosquito duck",
    "devices": "microscope syringe stethoscope test-tubes thermometer pulse-oximeter medicine-bottle eyeglasses oxygen-tank ventilator xray",
}
HEALTH_NAMES = {"eye": "eye-organ", "body": "human-body", "home": "hut", "bike": "bike-side"}  # (names Phosphor has too)


def _flat(d: str) -> list[list[tuple[float, float]]]:
    """An SVG path as straight-edged loops."""
    items = [(c, None) if c else (None, float(n)) for c, n in TOKEN.findall(_split_flags(d))]
    loops, cur = [], []
    x = y = sx = sy = 0.0
    px = py = None  # the last control point (for S and T)
    last = cmd = ""
    i = 0

    def curve(pts, n=14):
        for k in range(1, n + 1):
            t = k / n
            ps = list(pts)
            while len(ps) > 1:
                ps = [(a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t) for a, b in zip(ps, ps[1:])]
            cur.append(ps[0])

    while i < len(items):
        if items[i][0]:
            cmd = items[i][0]
            i += 1
        kind, rel = cmd.upper(), cmd.islower()
        need = ARGS[kind]
        a = [items[i + k][1] for k in range(need)]
        i += need
        ox, oy = (x, y) if rel else (0.0, 0.0)
        if kind == "M":
            if len(cur) > 2:
                loops.append(cur)
            x, y = a[0] + ox, a[1] + oy
            sx, sy, cur = x, y, [(x, y)]
            cmd = "l" if rel else "L"
        elif kind == "L":
            x, y = a[0] + ox, a[1] + oy
            cur.append((x, y))
        elif kind == "H":
            x = a[0] + ox
            cur.append((x, y))
        elif kind == "V":
            y = a[0] + oy
            cur.append((x, y))
        elif kind in "CS":
            if kind == "S":
                c1 = (2 * x - px, 2 * y - py) if last in "CS" and px is not None else (x, y)
                a = [c1[0] - ox, c1[1] - oy, *a]
            p = [(x, y)] + [(a[k] + ox, a[k + 1] + oy) for k in (0, 2, 4)]
            curve(p)
            (px, py), (x, y) = p[2], p[3]
        elif kind in "QT":
            if kind == "T":
                c = (2 * x - px, 2 * y - py) if last in "QT" and px is not None else (x, y)
            else:
                c = (a[0] + ox, a[1] + oy)
            end = (a[-2] + ox, a[-1] + oy)
            curve([(x, y), c, end])
            (px, py), (x, y) = c, end
        elif kind == "A":
            end = (a[5] + ox, a[6] + oy)
            cur.extend(_arc((x, y), end, *a[:5]))
            x, y = end
        else:  # Z
            if len(cur) > 2:
                loops.append(cur)
            x, y, cur = sx, sy, [(sx, sy)]
        last = kind
    if len(cur) > 2:
        loops.append(cur)
    return loops


def _split_flags(d: str) -> str:
    """An arc's two flags may be written stuck to the next number ("a8,8,0,0116,0"): set apart."""
    num = r"[-+]?(?:\d+\.\d*|\.\d+|\d+)(?:[eE][-+]?\d+)?"
    one = re.compile(rf"\s*,?\s*({num})\s*,?\s*({num})\s*,?\s*({num})\s*,?\s*([01])\s*,?\s*([01])\s*,?\s*({num})\s*,?\s*({num})")

    def arcs(m):
        body, out, at = m.group(2), [], 0
        while (hit := one.match(body, at)) is not None:
            out.append(" ".join(hit.groups()))
            at = hit.end()
        return m.group(1) + " " + " ".join(out)

    return re.sub(r"([Aa])([^A-DF-Za-df-z]*)", arcs, d)


def _arc(p, q, rx, ry, turn, large, sweep) -> list[tuple[float, float]]:
    """An SVG elliptical arc from p to q, as points."""
    if not rx or not ry or p == q:
        return [q]
    rx, ry, phi = abs(rx), abs(ry), math.radians(turn)
    c, s = math.cos(phi), math.sin(phi)
    dx, dy = (p[0] - q[0]) / 2, (p[1] - q[1]) / 2
    u, v = c * dx + s * dy, -s * dx + c * dy
    over = u * u / (rx * rx) + v * v / (ry * ry)
    if over > 1:
        rx, ry = rx * math.sqrt(over), ry * math.sqrt(over)
    top = rx * rx * ry * ry - rx * rx * v * v - ry * ry * u * u
    k = math.sqrt(max(0.0, top / (rx * rx * v * v + ry * ry * u * u))) * (-1 if bool(large) == bool(sweep) else 1)
    cx1, cy1 = k * rx * v / ry, -k * ry * u / rx
    cx, cy = c * cx1 - s * cy1 + (p[0] + q[0]) / 2, s * cx1 + c * cy1 + (p[1] + q[1]) / 2
    a0 = math.atan2((v - cy1) / ry, (u - cx1) / rx)
    a1 = math.atan2((-v - cy1) / ry, (-u - cx1) / rx)
    sweep_by = a1 - a0
    if sweep and sweep_by < 0:
        sweep_by += 2 * math.pi
    if not sweep and sweep_by > 0:
        sweep_by -= 2 * math.pi
    n = max(3, math.ceil(abs(sweep_by) / 0.2))
    out = []
    for i in range(1, n + 1):
        a = a0 + sweep_by * i / n
        out.append((cx + rx * math.cos(a) * c - ry * math.sin(a) * s, cy + rx * math.cos(a) * s + ry * math.sin(a) * c))
    out[-1] = q
    return out


def trace(svg: Path) -> dict | None:
    """An icon's silhouette and the shapes inside it, in a box 100 wide with y going up from 0."""
    import cv2
    import numpy as np

    root = ET.fromstring(svg.read_text(encoding="utf-8"))
    box = [float(v) for v in (root.get("viewBox") or "0 0 48 48").split()]
    k = SIZE / max(box[2], box[3])
    ink = np.zeros((SIZE, SIZE), np.uint8)

    def draw(loops, rule):
        wind = np.zeros((SIZE, SIZE), np.int16)
        for loop in loops:
            pts = np.round((np.array(loop) - box[:2]) * k * 16).astype(np.int32)
            one = np.zeros((SIZE, SIZE), np.uint8)
            cv2.fillPoly(one, [pts], 1, shift=4)
            area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(loop, loop[1:] + loop[:1]))
            wind += one.astype(np.int16) * (1 if rule == "evenodd" or area > 0 else -1)
        ink[(wind % 2 == 1) if rule == "evenodd" else (wind != 0)] = 255

    def walk(node, rule):
        tag = node.tag.replace(SVG, "")
        if tag in ("defs", "clipPath", "mask", "title"):
            return
        rule = node.get("fill-rule") or rule
        filled = node.get("fill") != "none" or tag == "svg"
        if filled and tag == "path":
            draw(_flat(node.get("d", "")), rule)
        elif filled and tag in ("circle", "ellipse"):
            cx, cy = float(node.get("cx", 0)), float(node.get("cy", 0))
            rx = float(node.get("r") or node.get("rx") or 0)
            ry = float(node.get("r") or node.get("ry") or 0)
            draw([[(cx + rx * math.cos(a / 24 * math.pi), cy + ry * math.sin(a / 24 * math.pi)) for a in range(48)]], rule)
        elif filled and tag == "rect":
            x, y, w, h = (float(node.get(n, 0)) for n in ("x", "y", "width", "height"))
            draw([[(x, y), (x + w, y), (x + w, y + h), (x, y + h)]], rule)
        elif filled and tag == "polygon":
            v = [float(n) for n in re.findall(r"-?[\d.]+", node.get("points", ""))]
            draw([list(zip(v[::2], v[1::2]))], rule)
        for child in node:
            walk(child, rule)

    walk(root, "nonzero")
    found, tree = cv2.findContours(ink, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE)
    if not found:
        return None
    ys, xs = np.nonzero(ink)
    x0, x1, y1 = xs.min(), xs.max(), ys.max()
    s = 100 / max(1, x1 - x0)
    shapes, holes = [], []
    for c, t in zip(found, tree[0]):
        if cv2.contourArea(c) * s * s < 2.5:
            continue
        pts = [[round(float((p[0][0] - x0) * s), 1), round(float((y1 - p[0][1]) * s), 1)] for p in cv2.approxPolyDP(c, EPS, True)]
        if len(pts) > 2:
            (holes if t[3] >= 0 else shapes).append(pts)
    if not shapes:
        return None
    made = {"h": round(float((y1 - ys.min()) * s), 1), "shapes": shapes, "holes": holes}
    if len(shapes) > 1:  # its pieces joined: what can be cut in two
        pad = SIZE // 8
        big = cv2.copyMakeBorder(ink, pad, pad, pad, pad, cv2.BORDER_CONSTANT, value=0)
        joined = cv2.morphologyEx(big, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (SIZE // 11,) * 2))[pad:-pad, pad:-pad]
        whole = [c for c in cv2.findContours(joined, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0] if cv2.contourArea(c) * s * s > 2.5]
        if len(whole) < len(shapes):
            made["body"] = [[[round(float((p[0][0] - x0) * s), 1), round(float((y1 - p[0][1]) * s), 1)]
                             for p in cv2.approxPolyDP(c, EPS * 1.5, True)] for c in whole]
    return made


def pack(phosphor: Path, health: Path) -> dict:
    """Both sets' objects (no logos, arrows or interface signs) traced into the library."""
    out = {}
    meta = re.findall(r'name: "([a-z0-9-]+)",\s*pascal_name: "[^"]*",\s*categories: \[([^\]]*)\].*?tags: \[(.*?)\]',
                      (phosphor / "dist" / "index.mjs").read_text(encoding="utf-8"), re.S)
    kinds = {}
    for k, v in re.findall(r'i\.([A-Z]+) = "([^"]+)"', (phosphor / "dist" / "index.mjs").read_text(encoding="utf-8")[:1400]):
        kinds.setdefault(k, v)  # (the file names its kinds twice: the first set is the one its icons use)
    for name, cats, tags in meta:
        mine = {kinds.get(c) for c in re.findall(r"e\.([A-Z]+)", cats)}
        if name not in PHOSPHOR_ALSO and (not mine & PHOSPHOR_KINDS or "brands" in mine or PHOSPHOR_NOT.search(name)):
            continue
        made = trace(phosphor / "assets" / "fill" / f"{name}-fill.svg")
        if made:
            out[PHOSPHOR_NAMES.get(name, name)] = {**made, "tags": [t for t in re.findall(r'"([^"*]+)"', tags) if len(t) < 20][:8]}
    for folder, wanted in HEALTH.items():
        for name in wanted.split():
            made = trace(health / "public" / "icons" / "svg" / "filled" / folder / f"{name}.svg")
            if made:
                out[HEALTH_NAMES.get(name, name.removeprefix("animal-"))] = {**made, "tags": []}
    FOLDER.mkdir(parents=True, exist_ok=True)
    data = json.dumps(dict(sorted(out.items())), separators=(",", ":")).encode("utf-8")
    with open(OUTLINES, "wb") as f, gzip.GzipFile(fileobj=f, mode="wb", mtime=0, filename="") as z:
        z.write(data)
    for src, name in ((phosphor / "LICENSE", "LICENSE-Phosphor.txt"), (health / "LICENSE", "LICENSE-HealthIcons.txt")):
        (FOLDER / name).write_text(src.read_text(encoding="utf-8"), encoding="utf-8", newline="\n")
    _library.cache_clear()
    return out


def sheet(out: Path, which: list[str] | None = None, cell: int = 92, across: int = 24) -> Path:
    """Every outline on one page, with its name."""
    import cv2
    import numpy as np
    from PIL import Image, ImageDraw

    keys = which or names()
    rows = math.ceil(len(keys) / across)
    img = np.full((rows * (cell + 16), across * cell, 3), 255, np.uint8)
    for i, key in enumerate(keys):
        item = _library()[key]
        s = (cell - 14) / max(100, item["h"])
        ox, oy = (i % across) * cell + 7, (i // across) * (cell + 16) + cell - 7
        for group, color in ((item["shapes"], (150, 60, 190)), (item["holes"], (250, 225, 250))):
            for pts in group:
                cv2.fillPoly(img, [np.array([[ox + x * s, oy - y * s] for x, y in pts], np.int32)], color, cv2.LINE_AA)
    pic = Image.fromarray(img)
    d = ImageDraw.Draw(pic)
    for i, key in enumerate(keys):
        d.text(((i % across) * cell + 3, (i // across) * (cell + 16) + cell - 2), key[:16], fill=(40, 40, 40))
    pic.save(out)
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.strip().splitlines()[0])
    parser.add_argument("--find")
    parser.add_argument("--pack", nargs=2, metavar=("PHOSPHOR", "HEALTHICONS"))
    parser.add_argument("--sheet")
    args = parser.parse_args()
    try:
        if args.pack:
            print(f"Packed {len(pack(Path(args.pack[0]), Path(args.pack[1])))} outlines ({OUTLINES.stat().st_size // 1024} KB)")
        if args.find:
            print(find(args.find) or f"nothing; near: {', '.join(near(args.find)) or 'nothing'}")
        if args.sheet:
            print(f"Wrote {sheet(Path(args.sheet))}")
    except Exception as e:
        print(f"Error: {type(e).__name__}: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
