"""
Real relief for the Red Relief look (motion/src/looks/red-relief): bakes a piece of the world as the look needs it.
Given the region that floods red, the place the flood starts from and (if the story travels) where its route lands, it
turns the map as little as it can and scales it so the region and the whole way there fit the frame's stage,
and writes two pictures the look reads (heights; distances to the coast and to the region's edge) plus the numbers
that go into the shot's props (the start, the destination, the route with its land and sea parts, the land borders).

Sources, both free and needing no key:
  elevation: the AWS open-data Terrain Tiles (Mapzen/Tilezen "terrarium"; SRTM, GMTED2010, ETOPO1 and others)
  borders:   Natural Earth 1:10m admin-0 countries, public domain (assets/maps/borders10.npz, made by --pack)

  bake(region, start, to=None, via=(), folder=None) -> {"map": props for the look, "assets": [paths]}
  sea_way(start, to) -> the stops a ship passes, round the coasts (for `via`)

Places are (latitude, longitude). Baked maps and tiles are kept in .tmp/cache, so the same map isn't fetched twice.

Usage:
    python tools/make/relief.py --region Spain --start 40.42,-3.70 --to 51.51,-0.13 --via 43.4,-8.4 --via 49.2,-4.5
    python tools/make/relief.py --pack countries.geojson     # Natural Earth's file -> assets/maps/borders10.npz
"""

import argparse
import hashlib
import heapq
import json
import math
import sys
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np
import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # tools/: common.py there finds the rest

from common import ASSETS_DIR, TMP_DIR  # noqa: E402

BORDERS = ASSETS_DIR / "maps" / "borders10.npz"
TILES = "https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x}/{y}.png"
RULES = 4                # goes up when what's baked changes
R = 6371.0               # km
PX = 125                 # pixels a unit of the look's floor (about 7.2 units fill the frame's width)
X0, X1 = -6.4, 6.4       # what's baked, in units: right is +x, away from the camera is +y
Y0, Y1 = -8.0, 14.0
MAX_TILES = 160
TILT = math.pi / 4       # how far from straight up (or down) the way may run
ALIASES = {"usa": "united states of america", "us": "united states of america", "united states": "united states of america",
           "uk": "united kingdom", "great britain": "united kingdom", "england": "united kingdom", "holland": "netherlands",
           "persia": "iran", "czech republic": "czechia", "ivory coast": "côte d'ivoire", "burma": "myanmar"}


class ReliefError(RuntimeError):
    """The map can't be made (an unknown country, or the elevation server didn't answer)."""


# --- borders ------------------------------------------------------------------------------------------------------------

def pack(source: Path, out: Path = BORDERS) -> None:
    """Natural Earth's 1:10m countries as one small file: every ring in thousandths of a degree."""
    names, points, rings = [], [], []
    for f in json.loads(source.read_text(encoding="utf-8"))["features"]:
        p, g = f["properties"], f["geometry"]
        names.append(sorted({str(p[k]).lower() for k in ("NAME", "NAME_LONG", "ADMIN", "ADM0_A3") if p.get(k)}))
        for poly in (g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]):
            for k, ring in enumerate(poly):
                q = np.round(np.asarray(ring, dtype=np.float64)[:, :2] * 1000).astype(np.int32)
                q = q[np.r_[True, np.any(np.diff(q, axis=0) != 0, axis=1)]]
                if len(q) >= 4:
                    rings.append((len(names) - 1, len(q), int(k > 0)))   # 1: a hole in the ring before it
                    points.append(q)
    xy = np.concatenate(points)
    np.savez_compressed(out, steps=np.diff(xy, axis=0, prepend=np.zeros((1, 2), np.int32)), rings=np.asarray(rings, np.int32),
                        names=np.frombuffer(json.dumps(names, ensure_ascii=False).encode("utf-8"), np.uint8),
                        source=np.frombuffer(b"Natural Earth 1:10m admin-0 countries v5.1.2, public domain", np.uint8))


@lru_cache(maxsize=1)
def _borders() -> tuple[list[list[str]], list[tuple[int, np.ndarray, bool]]]:
    with np.load(BORDERS, allow_pickle=False) as z:
        xy = np.cumsum(z["steps"], axis=0) / 1000.0
        names = json.loads(z["names"].tobytes().decode("utf-8"))
        out, at = [], 0
        for country, n, hole in z["rings"]:
            out.append((int(country), xy[at:at + n], bool(hole)))
            at += n
    return names, out


def countries(wanted: list[str]) -> set[int]:
    names, _ = _borders()
    found = set()
    for w in wanted:
        key = ALIASES.get(w.strip().lower(), w.strip().lower())
        hit = [i for i, n in enumerate(names) if key in n]
        if not hit:
            raise ReliefError(f'no country called "{w}" on the map')
        found.update(hit[:1])
    return found


# --- the world laid flat round the start --------------------------------------------------------------------------------

class Flat:
    """Places as km from `centre`, turned by `turn` (azimuthal equidistant: true distances and bearings from it)."""

    def __init__(self, centre: tuple[float, float], turn: float = 0.0):
        self.lat0, self.lon0, self.turn = math.radians(centre[0]), math.radians(centre[1]), turn

    def there(self, lat, lon):
        lat, lon = np.radians(lat), np.radians(lon) - self.lon0
        c = np.arccos(np.clip(math.sin(self.lat0) * np.sin(lat) + math.cos(self.lat0) * np.cos(lat) * np.cos(lon), -1, 1))
        k = np.where(c < 1e-9, 1.0, c / np.maximum(np.sin(c), 1e-9)) * R
        x = k * np.cos(lat) * np.sin(lon)
        y = k * (math.cos(self.lat0) * np.sin(lat) - math.sin(self.lat0) * np.cos(lat) * np.cos(lon))
        a, b = math.cos(self.turn), math.sin(self.turn)
        return x * a - y * b, x * b + y * a

    def back(self, x, y):
        a, b = math.cos(self.turn), math.sin(self.turn)
        x, y = x * a + y * b, -x * b + y * a
        c = np.hypot(x, y) / R
        s = np.where(c < 1e-9, 1.0, np.sin(c) / np.maximum(c, 1e-9)) / R
        lat = np.arcsin(np.clip(np.cos(c) * math.sin(self.lat0) + y * s * math.cos(self.lat0), -1, 1))
        lon = self.lon0 + np.arctan2(x * s, np.cos(c) * math.cos(self.lat0) - y * s * math.sin(self.lat0))
        return np.degrees(lat), np.degrees(lon)


# --- elevation ----------------------------------------------------------------------------------------------------------

def _tile(z: int, x: int, y: int) -> np.ndarray:
    n = 1 << z
    x %= n
    kept = TMP_DIR / "cache" / "terrain" / f"{z}_{x}_{y}.png"
    if not kept.exists():
        for last in (False, False, True):
            try:
                r = requests.get(TILES.format(z=z, x=x, y=y), timeout=20)
                r.raise_for_status()
                if len(r.content) > 2_000_000 or not r.content.startswith(b"\x89PNG"):
                    raise ValueError("not a tile")
                kept.parent.mkdir(parents=True, exist_ok=True)
                part = kept.with_suffix(f".{x}-{y}.part")
                part.write_bytes(r.content)
                part.replace(kept)
                break
            except (requests.RequestException, ValueError) as e:
                if last:
                    raise ReliefError(f"the elevation tiles didn't come ({type(e).__name__})") from e
    im = cv2.imdecode(np.frombuffer(kept.read_bytes(), np.uint8), cv2.IMREAD_COLOR)
    if im is None or im.shape[:2] != (256, 256):
        kept.unlink(missing_ok=True)
        raise ReliefError("an elevation tile was damaged")
    b, g, r = (im[..., k].astype(np.float32) for k in range(3))
    return r * 256 + g + b / 256 - 32768


def elevation(lat: np.ndarray, lon: np.ndarray, lon0: float, km_px: float) -> np.ndarray:
    """Metres above the sea at each point, from the zoom whose pixels match the map's."""
    lat = np.clip(lat, -84.9, 84.9)
    lon = lon0 + (lon - lon0 + 180) % 360 - 180
    mx = (lon + 180) / 360
    my = (1 - np.arcsinh(np.tan(np.radians(lat))) / math.pi) / 2
    mid = math.cos(math.radians(float(np.median(lat))))
    zoom = max(1, min(11, math.ceil(math.log2(40075 * mid / 256 / km_px) - 0.35)))
    while True:
        n = 1 << zoom
        tx0, tx1 = int(math.floor(mx.min() * n)), int(math.floor(mx.max() * n))
        ty0, ty1 = max(0, int(math.floor(my.min() * n))), min(n - 1, int(math.floor(my.max() * n)))
        if (tx1 - tx0 + 1) * (ty1 - ty0 + 1) <= MAX_TILES or zoom == 1:
            break
        zoom -= 1
    cells = [(x, y) for y in range(ty0, ty1 + 1) for x in range(tx0, tx1 + 1)]
    with ThreadPoolExecutor(8) as pool:
        tiles = list(pool.map(lambda c: _tile(zoom, *c), cells))
    sheet = np.zeros(((ty1 - ty0 + 1) * 256, (tx1 - tx0 + 1) * 256), np.float32)
    for (x, y), t in zip(cells, tiles):
        sheet[(y - ty0) * 256:(y - ty0 + 1) * 256, (x - tx0) * 256:(x - tx0 + 1) * 256] = t
    u = ((mx * n - tx0) * 256 - 0.5).astype(np.float32)
    v = ((my * n - ty0) * 256 - 0.5).astype(np.float32)
    return cv2.remap(sheet, u, v, cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)


# --- the way a ship takes -------------------------------------------------------------------------------------------------

STEP = 0.2               # degrees a cell of the sea chart is wide
LAND_COST = 14.0         # how much longer a step over land counts: from an inland city it runs to the nearest fit coast
SHORE_COST = 2.2         # ... and one right by the shore: ships keep off it
CHART_MARGIN = 14.0      # degrees of sea kept round the two ends


def sea_way(start: tuple[float, float], to: tuple[float, float], most: int = 7) -> list[tuple[float, float]]:
    """The stops on the shortest way by sea between two places (latitude, longitude), without the ends: at most `most`,
    none when it's a straight run. (A* on a chart of the land: Natural Earth's countries.)"""
    lon0 = start[1]
    end_lon = lon0 + (to[1] - lon0 + 180) % 360 - 180
    west, east = min(lon0, end_lon) - CHART_MARGIN, max(lon0, end_lon) + CHART_MARGIN
    south, north = max(-78.0, min(start[0], to[0]) - CHART_MARGIN), min(82.0, max(start[0], to[0]) + CHART_MARGIN)
    w, h = round((east - west) / STEP), round((north - south) / STEP)
    land = np.zeros((h, w), np.uint8)
    for shift in (-360, 0, 360):
        for _, ring, hole in _borders()[1]:
            lon = ring[:, 0] + shift
            if hole or lon.max() < west or lon.min() > east:
                continue
            pts = np.column_stack([(lon - west) / STEP, (north - ring[:, 1]) / STEP])
            cv2.fillPoly(land, [np.round(pts * 16).astype(np.int32)], 1, shift=4)
    shore = cv2.dilate(land, np.ones((3, 3), np.uint8))
    cost = np.where(land > 0, LAND_COST, np.where(shore > 0, SHORE_COST, 1.0))
    squeeze = np.cos(np.radians(north - (np.arange(h) + 0.5) * STEP))  # a degree east is shorter far from the equator

    def cell(lat, lon):
        return min(h - 1, max(0, int((north - lat) / STEP))), min(w - 1, max(0, int((lon - west) / STEP)))

    a, b = cell(*start), cell(to[0], end_lon)

    def left(r, c):  # at least this far still (never more than it is)
        return math.hypot(r - b[0], (c - b[1]) * min(squeeze[r], squeeze[b[0]]))

    best, came, queue = {a: 0.0}, {}, [(left(*a), a)]
    while queue:
        _, at = heapq.heappop(queue)
        if at == b:
            break
        for dr in (-1, 0, 1):
            for dc in (-1, 0, 1):
                r, c = at[0] + dr, at[1] + dc
                if (dr or dc) and 0 <= r < h and 0 <= c < w:
                    new = best[at] + math.hypot(dr, dc * squeeze[r]) * (cost[r, c] + cost[at]) / 2
                    if new < best.get((r, c), math.inf) - 1e-9:
                        best[(r, c)], came[(r, c)] = new, at
                        heapq.heappush(queue, (new + left(r, c), (r, c)))
    if b not in came:
        return []
    path = [b]
    while path[-1] != a:
        path.append(came[path[-1]])
    line = np.array([[c * squeeze[r], r] for r, c in path[::-1]], np.float32).reshape(-1, 1, 2)
    places = [(north - (r + 0.5) * STEP, west + (c + 0.5) * STEP) for r, c in path[::-1]]
    for rough in (3, 4, 6, 8, 12, 18, 30):  # fewer stops, the main turns first
        kept = [tuple(p) for p in cv2.approxPolyDP(line, rough, False).reshape(-1, 2)]
        if len(kept) - 2 <= most:
            break
    turns = [places[int(np.argmin(np.hypot(line[:, 0, 0] - x, line[:, 0, 1] - y)))] for x, y in kept[1:-1]]
    return [(round(lat, 2), round((lon + 180) % 360 - 180, 2)) for lat, lon in turns[:most]]


# --- the bake -----------------------------------------------------------------------------------------------------------

def _distance(mask: np.ndarray) -> np.ndarray:
    """Pixels to the mask's edge: positive inside it. Smoothed, so its edges draw clean."""
    inside = cv2.distanceTransform(mask, cv2.DIST_L2, 5)
    outside = cv2.distanceTransform(255 - mask, cv2.DIST_L2, 5)
    return cv2.GaussianBlur(np.where(mask > 0, inside - 0.5, 0.5 - outside).astype(np.float32), (0, 0), 1.1)


def _smooth(points: list[tuple[float, float]], n: int = 170) -> np.ndarray:
    """A curve through the points, its samples evenly spaced."""
    p = np.asarray(points, dtype=np.float64)
    q = np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]])
    out = []
    for i in range(1, len(q) - 2):
        a, b, c, d = q[i - 1], q[i], q[i + 1], q[i + 2]
        t0 = 0.0
        t1, t2, t3 = np.cumsum([max(1e-6, np.hypot(*(v - u))) ** 0.5 for u, v in ((a, b), (b, c), (c, d))])
        for t in np.linspace(t1, t2, 60, endpoint=False):
            a1 = (t1 - t) / (t1 - t0) * a + (t - t0) / (t1 - t0) * b
            a2 = (t2 - t) / (t2 - t1) * b + (t - t1) / (t2 - t1) * c
            a3 = (t3 - t) / (t3 - t2) * c + (t - t2) / (t3 - t2) * d
            b1 = (t2 - t) / (t2 - t0) * a1 + (t - t0) / (t2 - t0) * a2
            b2 = (t3 - t) / (t3 - t1) * a2 + (t - t1) / (t3 - t1) * a3
            out.append((t2 - t) / (t2 - t1) * b1 + (t - t1) / (t2 - t1) * b2)
    out = np.vstack([*out, p[-1]])
    along = np.r_[0, np.cumsum(np.hypot(*np.diff(out, axis=0).T))]
    at = np.linspace(0, along[-1], n)
    return np.column_stack([np.interp(at, along, out[:, 0]), np.interp(at, along, out[:, 1])])


def _land_borders(rings: list[np.ndarray], region: np.ndarray, other: np.ndarray) -> list[list[list[float]]]:
    """Where the region meets other land: its outline there, as lines (in units)."""
    h, w = region.shape
    near = cv2.dilate(other, np.ones((9, 9), np.uint8)) > 0
    out = []
    for ring in rings:
        along = np.r_[0, np.cumsum(np.hypot(*np.diff(ring, axis=0).T))]
        if along[-1] < 30:
            continue
        at = np.arange(0, along[-1], 2.0)
        p = np.column_stack([np.interp(at, along, ring[:, 0]), np.interp(at, along, ring[:, 1])])
        xi, yi = np.round(p[:, 0]).astype(int), np.round(p[:, 1]).astype(int)
        ok = (xi >= 0) & (xi < w) & (yi >= 0) & (yi < h)
        hit = np.zeros(len(p), bool)
        hit[ok] = near[yi[ok], xi[ok]]
        hit = cv2.morphologyEx(hit.astype(np.uint8).reshape(-1, 1), cv2.MORPH_CLOSE, np.ones((9, 1), np.uint8)).ravel() > 0
        run: list[int] = []
        for i in [*range(len(p)), None]:
            if i is not None and hit[i]:
                run.append(i)
                continue
            if len(run) > 14:
                line = p[run].astype(np.float32)
                line = cv2.GaussianBlur(line.reshape(-1, 1, 2), (1, 15), 0, borderType=cv2.BORDER_REPLICATE).reshape(-1, 2)
                line = cv2.approxPolyDP(line.reshape(-1, 1, 2), 0.7, False).reshape(-1, 2)
                out.append([[round(float(x) / PX + X0, 3), round(Y1 - float(y) / PX, 3)] for x, y in line])
            run = []
    return out


def bake(region: list[str], start: tuple[float, float], to: tuple[float, float] | None = None,
         via: list[tuple[float, float]] = (), folder: Path | None = None) -> dict:
    """The map for one shot: {"map": what goes in the look's `map` slot, "assets": the pictures it reads}."""
    for lat, lon in [start, *([to] if to else []), *via]:
        if not (-84 <= lat <= 84 and -180 <= lon <= 180):
            raise ReliefError(f"({lat}, {lon}) isn't a latitude and a longitude")
    folder = folder or TMP_DIR / "cache" / "relief"
    folder.mkdir(parents=True, exist_ok=True)
    key = hashlib.sha1(json.dumps([RULES, sorted(region), start, to, list(via)]).encode()).hexdigest()[:16]
    paths = [folder / f"relief-{key}-{n}.png" for n in ("a", "b")]
    kept = folder / f"relief-{key}.json"
    if kept.exists() and all(p.exists() for p in paths):
        return {"map": json.loads(kept.read_text(encoding="utf-8")), "assets": [str(p) for p in paths]}

    ours = countries(region)
    _, rings = _borders()
    north = Flat(start)
    turn = 0.0
    if to:
        x, y = north.there(*to)
        bearing = math.atan2(float(x), float(y))
        axis = 0.0 if abs(bearing) <= math.pi / 2 else math.copysign(math.pi, bearing)   # the way runs up the frame, or down it
        turn = (bearing - axis) - max(-TILT, min(TILT, bearing - axis))  # north stays up: at most 45 degrees off it
    flat = Flat(start, turn)
    laid = [(c, np.column_stack(flat.there(r[:, 1], r[:, 0])), hole) for c, r, hole in rings]
    mine = [r for c, r, hole in laid if c in ours and not hole]
    home = [r for r in mine if cv2.pointPolygonTest(r.astype(np.float32).reshape(-1, 1, 2), (0.0, 0.0), False) >= 0] or [max(mine, key=lambda r: np.ptp(r[:, 0]) * np.ptp(r[:, 1]))]
    main = max(home, key=lambda r: np.ptp(r[:, 0]) * np.ptp(r[:, 1]))
    wide, tall = float(np.ptp(main[:, 0])), float(np.ptp(main[:, 1]))
    if to:
        tx, ty = (float(v) for v in flat.there(*to))
        far = math.hypot(tx, ty)
        if far < 5:
            raise ReliefError("the route's start and end are the same place")
        unit = max(abs(tx) / 4.4, abs(ty) / 6.2, min(wide / 8.0, far / 3.4))
        ox, oy = -tx / unit / 2, (1.7 if ty > 0 else 1.2) - ty / unit / 2   # the start: both ends round the stage's middle
    else:
        unit = max(wide / 6.2, tall / 6.4)
        ox, oy = -float(main[:, 0].min() + wide / 2) / unit, 0.7 - float(main[:, 1].min() + tall / 2) / unit

    w, h = round((X1 - X0) * PX), round((Y1 - Y0) * PX)
    gx, gy = np.meshgrid((np.arange(w) + 0.5) / PX + X0, Y1 - (np.arange(h) + 0.5) / PX)
    lat, lon = flat.back((gx - ox) * unit, (gy - oy) * unit)
    metres = elevation(lat, lon, start[1], unit / PX)

    def to_px(r):
        return np.column_stack([(r[:, 0] / unit + ox - X0) * PX - 0.5, (Y1 - r[:, 1] / unit - oy) * PX - 0.5])

    land, red = np.zeros((h, w), np.uint8), np.zeros((h, w), np.uint8)
    drawn = []
    for c, r, hole in laid:
        p = to_px(r)
        if p[:, 0].max() < 0 or p[:, 0].min() > w or p[:, 1].max() < 0 or p[:, 1].min() > h or np.ptp(r[:, 0]) > 25000:
            continue
        shape = [np.round(np.clip(p, -60000, 60000) * 16).astype(np.int32)]
        if not hole:
            cv2.fillPoly(land, shape, 255, shift=4)
        if c in ours:
            cv2.fillPoly(red, shape, 0 if hole else 255, shift=4)
            drawn.append(p)
    other = cv2.subtract(land, cv2.dilate(red, np.ones((3, 3), np.uint8)))
    core = (land > 0) & (np.abs(gx) < 4.6) & (gy > -5) & (gy < 8)
    if not core.any():
        raise ReliefError("there's no land where the map looks")
    top = max(450.0, float(np.percentile(metres[core], 99.3)))
    height = np.clip(metres / top, 0, 1.35) ** 0.9
    height[land == 0] = 0
    height = cv2.GaussianBlur(height.astype(np.float32), (0, 0), 0.9)
    body = cv2.GaussianBlur(height, (0, 0), 3.2)   # what the ground itself rises by; the finer heights only shade it

    coast, edge = _distance(land), _distance(red)
    a16 = np.clip(height / 1.5 * 65535, 0, 65535).astype(np.uint16)
    e16 = np.clip(edge * 64 + 32768, 0, 65535).astype(np.uint16)
    c8 = np.clip(coast * 8 + 128, 0, 255).astype(np.uint8)
    b8 = np.clip(body / 1.5 * 255, 0, 255).round().astype(np.uint8)
    cv2.imwrite(str(paths[0]), np.dstack([c8, (a16 & 255).astype(np.uint8), (a16 >> 8).astype(np.uint8)]), [cv2.IMWRITE_PNG_COMPRESSION, 4])
    cv2.imwrite(str(paths[1]), np.dstack([b8, (e16 & 255).astype(np.uint8), (e16 >> 8).astype(np.uint8)]), [cv2.IMWRITE_PNG_COMPRESSION, 4])

    made = {"a": paths[0].name, "b": paths[1].name, "rect": [X0, Y0, X1, Y1], "px": PX, "km": round(unit, 2), "start": [round(ox, 3), round(oy, 3)],
            "reach": round(float(np.percentile(np.hypot(gx - ox, gy - oy)[red > 0], 99.5)) if red.any() else 3.0, 2), "borders": _land_borders(drawn, red, other)}
    if to:
        end = (tx / unit + ox, ty / unit + oy)
        stops = [(ox, oy), *[(float(x) / unit + ox, float(y) / unit + oy) for x, y in (flat.there(*v) for v in via)], end]
        if len(stops) == 2:  # no stops on the way: a gentle bow to the left
            dx, dy = end[0] - ox, end[1] - oy
            stops.insert(1, (ox + dx / 2 - dy * 0.14, oy + dy / 2 + dx * 0.14))
        line = _smooth(stops)
        xi = np.clip(((line[:, 0] - X0) * PX).astype(int), 0, w - 1)
        yi = np.clip(((Y1 - line[:, 1]) * PX).astype(int), 0, h - 1)
        made["to"] = [round(end[0], 3), round(end[1], 3)]
        made["route"] = [[round(float(x), 3), round(float(y), 3), int(coast[j, i] > 0)] for (x, y), i, j in zip(line, xi, yi)]
    kept.write_text(json.dumps(made), encoding="utf-8")
    return {"map": made, "assets": [str(p) for p in paths]}


def _place(text: str) -> tuple[float, float]:
    lat, lon = (float(v) for v in text.split(","))
    return lat, lon


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pack", type=Path)
    ap.add_argument("--region", action="append", default=[])
    ap.add_argument("--start", type=_place)
    ap.add_argument("--to", type=_place)
    ap.add_argument("--via", type=_place, action="append", default=[])
    a = ap.parse_args()
    if a.pack:
        pack(a.pack)
        print(f"{BORDERS.name}: {BORDERS.stat().st_size / 1e6:.1f} MB")
    else:
        made = bake(a.region, a.start, a.to, a.via)
        print(json.dumps({**{k: v for k, v in made["map"].items() if k not in ("route", "borders")}, "borders": [len(b) for b in made["map"]["borders"]], "assets": made["assets"]}))
