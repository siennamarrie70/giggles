"""Offline checks of tools/make/relief.py (Red Relief's maps) and the engine's `assets` (no network, no database, a sandboxed folder)."""
import json, math, os, sys, tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import common  # noqa: F401
for k in list(os.environ):
    if any(w in k for w in ("DATABASE", "GEMINI", "API_KEY", "TOKEN", "SECRET")):
        os.environ.pop(k)
import cv2, numpy as np
import relief, timeline
box = Path(tempfile.mkdtemp(prefix="maps-"))
relief.TMP_DIR = box
asked = []
def tile(z, x, y):
    asked.append((z, x % (1 << z), y))
    yy, xx = np.mgrid[0:256, 0:256].astype(np.float32)
    return 600 + 500 * np.sin(xx / 9) * np.cos(yy / 13)
relief._tile = tile
ok = bad = 0
def check(name, cond, said=""):
    global ok, bad
    if cond: ok += 1
    else: bad += 1; print("FAIL", name, said)
def fails(fn, what):
    try: fn()
    except relief.ReliefError as e: return what in str(e)
    return False

F = box / "relief"
cases = {
    "north": (["Spain"], (40.42, -3.70), (51.51, -0.13)), "south": (["Italy"], (41.89, 12.48), (36.8, 10.18)), "east": (["Germany"], (52.5, 13.4), (55.75, 37.6)), "west": (["Portugal"], (38.7, -9.1), (40.7, -74.0)),
    "southeast": (["Greece"], (40.5, 22.5), (33.3, 44.4)), "date line": (["Fiji"], (-18.1, 178.4), (-13.8, -171.8)), "huge region": (["Russia"], (55.75, 37.6), (50.45, 30.5)), "tiny hop": (["United Kingdom"], (51.5, -0.1), (48.85, 2.35)),
}
for name, (region, start, to) in cases.items():
    before = len(asked)
    m = relief.bake(region, start, to, folder=F)["map"]
    new = asked[before:]
    check(f"{name}: no more tiles than allowed", 0 < len(new) <= relief.MAX_TILES, len(new))
    if name == "date line":
        n, xs = 1 << new[0][0], {x for _, x, _ in new}
        check("the date line: tiles from both its sides", 0 in xs and n - 1 in xs, (n, sorted(xs)))
    (sx, sy), (tx, ty) = m["start"], m["to"]
    lean = abs(math.atan2(tx - sx, abs(ty - sy)))
    check(f"{name}: the way runs within 45 degrees of straight up or down", lean <= relief.TILT + 0.01, lean)
    check(f"{name}: both ends on the stage", abs(sx) <= 2.3 and abs(tx) <= 2.3 and all(-2.4 <= v <= 5.0 for v in (sy, ty)), (m["start"], m["to"]))
    check(f"{name}: the route goes from one to the other", math.dist(m["route"][0][:2], m["start"]) < 0.01 and math.dist(m["route"][-1][:2], m["to"]) < 0.01)
    d = [math.dist(a[:2], b[:2]) for a, b in zip(m["route"], m["route"][1:])]
    check(f"{name}: its steps are even", max(d) < 2.2 * (sum(d) / len(d)), max(d) / (sum(d) / len(d)))
    north = relief.Flat(start); x, y = (float(v) for v in north.there(*to))
    check(f"{name}: north isn't turned over", (ty > sy) == (abs(math.atan2(x, y)) <= math.pi / 2))

m = relief.bake(["South Africa"], (-25.7, 28.2), None, folder=F)
im = cv2.imread(m["assets"][1]); a = cv2.imread(m["assets"][0])
edge = (im[..., 2].astype(int) * 256 + im[..., 1] - 32768) / 64
coast = (a[..., 0].astype(int) - 128) / 8
f = relief.Flat((-25.7, 28.2)); km = m["map"]["km"]; ox, oy = m["map"]["start"]
def px(lat, lon):
    x, y = f.there(lat, lon)
    return int((float(x) / km + ox - relief.X0) * relief.PX), int((relief.Y1 - float(y) / km - oy) * relief.PX)
u, v = px(-29.5, 28.3)   # Lesotho: a hole in South Africa
check("a country inside another isn't coloured with it", edge[v, u] < 0 and coast[v, u] > 0, (edge[v, u], coast[v, u]))
u, v = px(-29.0, 24.0); check("the region is inside its own edge", edge[v, u] > 0)
u, v = px(-38.0, 25.0); check("the sea is sea", coast[v, u] < 0)
check("land borders, not coasts, are dashed", m["map"]["borders"] and all(coast[min(coast.shape[0]-1, max(0, int((relief.Y1 - y) * relief.PX))), min(coast.shape[1]-1, max(0, int((x - relief.X0) * relief.PX)))] > -14 for b in m["map"]["borders"] for x, y in b))
check("no route, no destination", "route" not in m["map"] and "to" not in m["map"])
n = len(asked); again = relief.bake(["South Africa"], (-25.7, 28.2), None, folder=F); check("the same map isn't made twice", again == m and len(asked) == n)
check("the props stay small", len(json.dumps(m["map"])) < 60_000, len(json.dumps(m["map"])))
check("an unknown country is refused", fails(lambda: relief.bake(["Atlantis"], (0, 0), None, folder=F), "Atlantis"))
check("a place that isn't one is refused", fails(lambda: relief.bake(["Spain"], (140, -3), None, folder=F), "latitude"))
check("a route to the same place is refused", fails(lambda: relief.bake(["Spain"], (40.4, -3.7), (40.41, -3.7), folder=F), "same place"))
for w, want in (("UK", "united kingdom"), ("USA", "united states of america"), ("ESP", "spain"), ("england", "united kingdom")):
    i = relief.countries([w]); check(f"{w} is found", want in relief._borders()[0][next(iter(i))])
seen = relief.bake(["Spain"], (40.42, -3.70), (51.51, -0.13), [(43.6, -8.6), (48.9, -5.6), (50.3, -1.2)], folder=F)["map"]["route"]
check("the Armada's way starts on land, crosses the sea, ends on land", seen[0][2] == 1 and seen[-1][2] == 1 and sum(1 for r in seen if not r[2]) > 60)

lat = np.array([10.0, -40.0, 70.0]); lon = np.array([20.0, -100.0, 179.0]); fl = relief.Flat((35.0, 100.0), 0.6)
la, lo = fl.back(*fl.there(lat, lon)); check("there and back is the same place", np.allclose(la, lat, atol=1e-6) and np.allclose((lo - lon + 180) % 360, 180, atol=1e-6), (la, lo))

words = [{"text": w, "start": i * 0.4, "end": i * 0.4 + 0.3} for i, w in enumerate("What if Spain had won the war then".split())]
s = timeline.shots(words, [{"id": "a", "composition": "red-relief", "from": 0, "assets": ["x.png"]}, {"id": "b", "composition": "hologram", "from": 4}], 4.0)
check("a shot carries its baked pictures", s[0]["assets"] == ["x.png"] and s[1]["assets"] == [])
print(f"{ok} passed, {bad} failed")
