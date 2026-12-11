"""The stickman library's catalog (2026-12-11): every move, place, prop, effect and shadow action drawn, so the user can
look at the whole library at once: sheets (PNG), a motion reel of every move (MP4) and a page with them all.

    python tools/stick_catalog.py              # everything into .tmp/stick_library (index.html)
    python tools/stick_catalog.py --only moves # one part: moves | places | props | effects | shadows | reel
"""
from __future__ import annotations

import argparse
import html
import multiprocessing as mp
import subprocess
import sys
import tempfile
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import stick_board as B  # noqa: E402
import stick_draw as D  # noqa: E402
import stick_moves as M  # noqa: E402
import stick_places as PL  # noqa: E402
import stick_rig as R  # noqa: E402
import stick_words as SW  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / ".tmp" / "stick_library"
FPS = 30
CELL = (640, 360)
BOX = (-1.35, -0.2, 1.35, 1.45)

# how each move is shown: place, where he starts, how, and others with him
SHOW = {
    "write": dict(place="desk", start=None), "type": dict(place="desk", start=None),
    "sleep": dict(place="bedroom", start=None), "wake_up": dict(place="bedroom", start=None),
    "climb_slope": dict(place="slope", x=-1.75, box=(-2.1, -0.3, 0.9, 1.45)),
    "climb_stairs": dict(place="stairs", x=-1.1, box=(-1.6, -0.2, 1.4, 1.75)),
    "push": dict(place="corridor", x=0.5, target=1.0, box=(-1.0, -0.15, 1.75, 1.35)),
    "mirror_look": dict(place="mirror", x=0.25),
    "head_in_hands": dict(place="park", x=0.6, seat=True), "slump": dict(place="park", x=0.6, seat=True),
    "read": dict(place="park", x=0.6, seat=True), "scroll_phone": dict(place="park", x=0.6, seat=True),
    "sit_down": dict(place="park", x=0.45, seat=True),
    "walk": dict(x=-1.0, to=1.0, box=(-1.6, -0.2, 1.6, 1.45)), "heavy_walk": dict(x=-0.9, to=0.9),
    "run": dict(x=-1.5, to=1.5, box=(-1.9, -0.2, 1.9, 1.6)), "sprint": dict(x=-1.6, to=1.7, box=(-2.0, -0.2, 2.0, 1.6)),
    "get_up": dict(start=R.KNEES, on="knees"), "stand_up": dict(start=R.sit_on(0.0), on="sit_floor"),
    "meditate": dict(start=None), "sit_hug": dict(start=None), "curl_up": dict(start=None),
    "hug": dict(x=-0.3, target=0.2, others=[("hug", 0.2, -1)]),
    "talk": dict(x=-0.35, others=[("talk", 0.4, -1)]), "point": dict(x=-0.35, others=[("step_back", 0.45, -1)]),
    "laugh": dict(x=0.35, others=[("head_down", -0.45, 1)]), "wave": dict(),
}


def move_scene(name: str, span: float | None = None):
    """(place, people, box, span) showing a move."""
    s = SHOW.get(name, {})
    pl = PL.place(s.get("place", "void"))
    lo, nat = SW.MOVES[name]["seconds"]
    span = span or max(3.0, nat * 1.5 + 0.6)
    x = s.get("x", pl.spot if s.get("place") else 0.0)
    start = s.get("start", R.STAND_SIDE)
    pose = M.put(start, x, 1, pl.ground(x)) if start is not None else None
    seat = pl.seat if s.get("seat") else None
    ctx = M.Ctx(0.0, span, x=x, face=1, pose=pose, on=s.get("on", "floor"), ground=pl.ground, seat=seat,
                bed=pl.bed, desk=pl.desk, target=s.get("target"), to=s.get("to"), seed=3)
    people = [{"motion": M.make(name, ctx)}]
    for mv, ox, of in s.get("others", []):
        oc = M.Ctx(0.0, span, x=ox, face=of, pose=M.put(R.STAND_SIDE, ox, of), ground=pl.ground,
                   seed=5)   # (the other stays put: he comes to them)
        people.append({"motion": M.make(mv, oc)})
    box = s.get("box", pl.area if s.get("place") else BOX)
    return pl, people, box, span


def cell(name: str, t: float, size=CELL) -> np.ndarray:
    pl, people, box, span = move_scene(name)
    W, H = size
    img = B.frame(W, H, D.fit(W, H, box, 0.03), pl, t, people)
    return label(img, name)


def label(img: np.ndarray, text: str) -> np.ndarray:
    img = img.copy()
    (w, h), _ = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, 0.62, 1)
    img[8:34, 4:w + 18] //= 4
    cv2.putText(img, text, (10, 26), cv2.FONT_HERSHEY_SIMPLEX, 0.62, (150, 150, 150), 1, cv2.LINE_AA)
    return img


def grid(cells: list, cols: int) -> np.ndarray:
    h, w = cells[0].shape[:2]
    while len(cells) % cols:
        cells.append(np.zeros((h, w, 3), np.uint8))
    rows = [np.concatenate(cells[i:i + cols], 1) for i in range(0, len(cells), cols)]
    out = np.concatenate(rows, 0)
    for r in range(1, len(rows)):
        out[r * h, :] = 55
    for c in range(1, cols):
        out[:, c * w] = 55
    return out


def save(img: np.ndarray, path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(path), cv2.cvtColor(img, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 88])
    return path


STRIP = 5
SMALL = (330, 210)


def _move_strip(name):
    """One move as 5 moments across its time, the first one labelled."""
    pl, people, box, span = move_scene(name)
    lo, nat = SW.MOVES[name]["seconds"]
    end = min(span - 0.05, nat + 0.4)
    W, H = SMALL
    cam = D.fit(W, H, box, 0.03)
    cells = []
    for i, t in enumerate(np.linspace(0.05, end, STRIP)):
        img = B.frame(W, H, cam, pl, float(t), people, seed=i)
        img = label(img, name) if i == 0 else img
        cv2.putText(img, f"{t:.1f}s", (W - 52, H - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (110, 110, 110), 1, cv2.LINE_AA)
        cells.append(img)
    strip = np.concatenate(cells, 1)
    strip[:, ::W][:, 1:] = 40
    return strip


# --- the sheets --------------------------------------------------------------------------------------------------------
def moves_sheet(pool) -> list[Path]:
    out = []
    for group in SW.MOVE_GROUPS:
        names = [n for n, v in SW.MOVES.items() if v["group"] == group]
        out.append(save(grid(list(pool.map(_move_strip, names)), 2), OUT / f"moves_{group}.jpg"))
    return out


PLACE_SHOW = {"void": ("stand", {}), "bedroom": ("sleep", {}), "desk": ("write", {}), "street": ("walk", dict(to=0.6)),
              "city": ("stand_calm", {}), "park": ("slump", dict(seat=True)), "slope": ("climb_slope", {}),
              "summit": ("fist_up", {}), "hill": ("stand_calm", {}), "gym": ("lift", {}),
              "stairs": ("climb_stairs", {}), "corridor": ("push", dict(target=1.0, x=0.5)),
              "mirror": ("mirror_look", {}), "path": ("walk", dict(to=0.4)), "stage": ("tremble", {})}


def _place_cell(name):
    mv, s = PLACE_SHOW[name]
    pl = PL.place(name)
    x = s.get("x", pl.seat[0] if s.get("seat") else pl.spot)
    start = None if mv in ("sleep", "write") else M.put(R.STAND_SIDE, x, 1, pl.ground(x))
    ctx = M.Ctx(0.0, 4.0, x=x, face=1, pose=start, ground=pl.ground, seat=pl.seat if s.get("seat") else None,
                bed=pl.bed, desk=pl.desk, target=s.get("target"), to=s.get("to"), seed=2)
    people = [{"motion": M.make(mv, ctx)}]
    W, H = CELL
    effects = [dict(fx="stars", t0=0.0, t1=9.0)] if name in ("city",) else []
    img = B.frame(W, H, D.fit(W, H, pl.area, 0.02), pl, 2.6, people, effects)
    return label(img, name)


def places_sheet(pool) -> Path:
    return save(grid(list(pool.map(_place_cell, list(SW.PLACES))), 3), OUT / "places.jpg")


TALL = {"big_mirror", "tree", "lamppost", "rack", "wall", "door", "spotlight", "flag", "skyline"}
SMALL_PROPS = {"phone", "dumbbell", "book", "bag", "alarm_clock", "cup", "candle", "wall_clock", "calendar", "chain",
               "notebook", "laptop", "books"}


def _prop_cell(name):
    W, H = 420, 300
    where = SW.PROPS[name]["where"]
    at = {"wall": (0.0, 0.55), "sky": (0.0, 0.0), "hand": (0.0, 0.45), "desk": (0.0, 0.25)}.get(where, (0.0, 0.0))
    if name in TALL:
        box = (-1.3, -0.1, 1.3, 2.3)
    elif name in SMALL_PROPS:
        box = (at[0] - 0.32, at[1] - 0.12, at[0] + 0.32, at[1] + 0.32)
    else:
        box = (-0.75, -0.08, 0.75, 1.0)
    fr = D.Frame(W, H, D.fit(W, H, box, 0.04))
    if where == "desk":
        fr.line([(-0.7, 0.25), (0.7, 0.25)], 0.005, D.SOFTWHITE, 0.4)
    if name == "chain":
        PL.chain(fr, (-0.25, 0.5), (0.25, 0.5))
    elif name == "book":
        PL.book(fr, (-0.08, 0.4), (0.08, 0.4))
    elif name == "skyline":
        PL.skyline(fr, (0.0, 0.0), 1.0, base=0.0, tall=0.9, width=1.6)
    elif name == "crowd":
        PL.crowd(fr, (0.0, 0.25), 1.0, width=1.4, n=6)
    elif name == "bed":
        PL.bed(fr, (-0.5, 0.0), length=1.0)
    elif name == "desk":
        PL.desk(fr, (0.0, 0.0), x0=-0.6, x1=0.55)
    elif name == "phone":
        PL.phone(fr, (0.0, 0.45), 1.0, dots=2)
    elif name == "lamp":
        PL.lamp(fr, (-0.3, 0.25), reach=(-0.35, 0.45))
    else:
        PL.draw_prop(fr, name, at, 1.2)
    return label(fr.finish(), name)


def props_sheet(pool) -> Path:
    return save(grid(list(pool.map(_prop_cell, list(SW.PROPS))), 6), OUT / "props.jpg")


FX_SHOW = {   # effect: (him: move, the effect's point: "head" | "chest" | "feet" | "hands" | (x, y), when to look)
    "scribble": ("sit_hug", "head", 2.0), "coil": ("hand_on_head", "head", 1.5), "question": ("shrug", "head", 1.6),
    "exclaim": ("step_back", "head", 0.6), "zzz": ("slump", "head", 2.2), "sweat": ("tremble", "head", 1.5),
    "sparks": ("lunge", "back_foot", 1.6), "burst": ("punch", (0.55, 0.62), 0.12), "speed_lines": ("run", "chest", 1.0),
    "dust": ("jump", "feet", 0.25), "gold_aura": ("stand_calm", "chest", 1.5), "red_haze": ("tremble", None, 1.5),
    "rays": ("arms_up", (0.0, 0.3), 1.5), "embers": ("stand", (0.5, 0.8), 0.8), "chain_snap": ("stand", "chest", 0.3),
    "notifications": ("scroll_phone", "hands", 1.6), "thrown": ("stand", (0.2, 0.7), 0.35),
    "alarm": ("sleep", None, 1.0), "rain": ("heavy_walk", None, 1.5), "wind": ("stand", None, 1.5),
    "stars": ("stand_calm", None, 1.5), "motes": ("meditate", None, 1.5), "cracks": ("fall_to_knees", "feet", 1.0),
    "pebbles": ("stand", (0.4, 0.5), 0.45), "time_lapse": ("write", None, 0.6), "tally": ("stand", (0.35, 0.95), 1.5),
}


def _fx_cell(name):
    mv, where, look = FX_SHOW[name]
    W, H = 480, 330
    if name == "speed_lines":   # (sprint brings its own: speed lines and dust)
        pl, people, box, span = move_scene("sprint")
        return label(B.frame(W, H, D.fit(W, H, box, 0.03), pl, 1.1, people), name)
    pl = PL.place("bedroom" if name == "alarm" else "desk" if name == "time_lapse" else "void")
    x = -0.25 if name not in ("burst", "thrown") else -0.15
    start = None if mv in ("sleep", "write", "sit_hug", "meditate") else M.put(R.STAND_SIDE, x, 1)
    seat = (x, 0.22, 1) if mv == "slump" else None
    ctx = M.Ctx(0.0, 4.0, x=x, face=1, pose=start, seat=seat, bed=pl.bed, desk=pl.desk, seed=2)
    m = M.make(mv, ctx)
    p = m.pose(look + 1.0)
    at = where if isinstance(where, tuple) else tuple(M.joint(p, where or "chest", 1)) if where else (0.0, 0.0)
    if where == "hands":
        at = tuple(M.joint(p, "hand2", 1))
    effects = [dict(fx=name, t0=1.0, t1=4.0, at=at, face=1)]
    st = {"ringing": 1.0} if name == "alarm" else None
    img = B.frame(W, H, D.fit(W, H, (-1.1, -0.2, 1.1, 1.45), 0.03), pl, look + 1.0, [{"motion": m}], effects, st=st)
    return label(img, name)


def effects_sheet(pool) -> Path:   # flash and shake move the whole frame: they show in the reel (punch, jump)
    return save(grid(list(pool.map(_fx_cell, [n for n in SW.EFFECTS if n in FX_SHOW])), 5), OUT / "effects.jpg")


def _shadow_cell(args):
    action, kind = args
    pl = PL.place("void")
    m = M.make("tremble" if action not in ("recoil", "burn", "shrink") else "stand_calm",
               M.Ctx(0.0, 4.0, x=-0.35, face=1, pose=M.put(R.STAND_SIDE, -0.35, 1)))
    look = {"rise": 1.3, "lunge": 1.6, "recoil": 1.35, "burn": 1.7, "shrink": 3.0, "whisper": 1.9}.get(action, 2.2)
    sh = [dict(kind=kind, action=action, t0=1.0, t1=4.0, home=(0.55, 1.0), size=0.52, seed=7, flip=True,
               new=action == "rise")]
    W, H = 480, 330
    img = B.frame(W, H, D.fit(W, H, (-1.1, -0.2, 1.3, 1.6), 0.03), pl, look, [{"motion": m}], shadows=sh)
    return label(img, f"{action} ({kind})")


def shadows_sheet(pool) -> Path:
    jobs = [(a, "wisp" if a in ("reach", "whisper") else "brute" if a in ("lunge", "recoil") else "head")
            for a in SW.SHADOW_ACTIONS]
    return save(grid(list(pool.map(_shadow_cell, jobs)), 5), OUT / "shadows.jpg")


# --- the motion reel: every move, nine at a time ---------------------------------------------------------------------
PAGE = 9


def _reel_pages() -> list[tuple[list[str], float]]:
    names = list(SW.MOVES)
    pages = []
    for i in range(0, len(names), PAGE):
        page = names[i:i + PAGE]
        span = max(move_scene(n)[3] for n in page)
        pages.append((page, span))
    return pages


def _reel_segment(job):
    page, span, path = job
    cv2.setNumThreads(1)
    scenes = {n: move_scene(n, span) for n in page}
    W, H = CELL
    ff = _ffmpeg()
    proc = subprocess.Popen([ff, "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "1920x1080", "-r",
                             str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt",
                             "yuv420p", str(path)], stdin=subprocess.PIPE)
    for f in range(int(span * FPS)):
        t = f / FPS
        cells = []
        for n in page:
            pl, people, box, _ = scenes[n]
            cells.append(label(B.frame(W, H, D.fit(W, H, box, 0.03), pl, t, people, seed=f), n))
        proc.stdin.write(grid(cells, 3).tobytes())
    proc.stdin.close()
    proc.wait()
    return path


def _ffmpeg() -> str:
    import shutil
    import imageio_ffmpeg
    return shutil.which("ffmpeg") or imageio_ffmpeg.get_ffmpeg_exe()


def reel(pool) -> Path:
    pages = _reel_pages()
    with tempfile.TemporaryDirectory() as tmp:
        jobs = [(p, s, Path(tmp) / f"page{i:02d}.mp4") for i, (p, s) in enumerate(pages)]
        parts = pool.map(_reel_segment, jobs)
        lst = Path(tmp) / "list.txt"
        lst.write_text("".join(f"file '{Path(p).as_posix()}'\n" for p in parts))
        dest = OUT / "moves.mp4"
        subprocess.run([_ffmpeg(), "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy",
                        str(dest)], check=True)
    return dest


# --- the page ----------------------------------------------------------------------------------------------------------
def page() -> Path:
    def table(d: dict, key="says") -> str:
        rows = "".join(f"<tr><td><code>{html.escape(k)}</code></td><td>{html.escape(v[key] if isinstance(v, dict) else v)}"
                       f"</td></tr>" for k, v in d.items())
        return f"<table>{rows}</table>"
    imgs = lambda names: "".join(f'<img src="{n}" alt="{n}">' for n in names if (OUT / n).exists())
    body = f"""<!doctype html><meta charset="utf-8"><title>The stickman library</title>
<style>body{{background:#08080a;color:#ddd;font:15px/1.5 system-ui,sans-serif;max-width:1500px;margin:auto;padding:24px}}
h1,h2{{font-weight:600}} img,video{{width:100%;border:1px solid #222;margin:8px 0}} table{{border-collapse:collapse}}
td{{border-bottom:1px solid #222;padding:4px 12px 4px 0;vertical-align:top}} code{{color:#ffd27a}}</style>
<h1>The stickman library</h1>
<p>Everything the films can show, drawn in code: {len(SW.MOVES)} moves, {len(SW.PLACES)} places, {len(SW.PROPS)} props,
{len(SW.EFFECTS)} effects and {len(SW.SHADOW_ACTIONS)} shadow actions. Agent 3 picks from these for every beat.</p>
<h2>1. Moves in motion</h2><video src="moves.mp4" controls loop muted></video>
<h2>2. Moves</h2>{imgs([f"moves_{g}.jpg" for g in SW.MOVE_GROUPS])}{table(SW.MOVES)}
<h2>3. Places</h2>{imgs(["places.jpg"])}{table(SW.PLACES)}
<h2>4. Props</h2>{imgs(["props.jpg"])}{table(SW.PROPS)}
<h2>5. Effects</h2>{imgs(["effects.jpg"])}{table(SW.EFFECTS)}
<h2>6. The shadows</h2>{imgs(["shadows.jpg"])}{table(SW.SHADOW_ACTIONS, None)}{table(SW.SHADOW_KINDS, None)}
"""
    dest = OUT / "index.html"
    dest.write_text(body, encoding="utf-8")
    return dest


PARTS = {"moves": moves_sheet, "places": places_sheet, "props": props_sheet, "effects": effects_sheet,
         "shadows": shadows_sheet, "reel": reel}

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", choices=list(PARTS))
    ap.add_argument("--workers", type=int, default=12)
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    with mp.get_context("spawn").Pool(a.workers) as pool:
        for name in ([a.only] if a.only else list(PARTS)):
            print(name, PARTS[name](pool), flush=True)
    print(page())
