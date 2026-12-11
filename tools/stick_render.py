"""The stickman films (2026-12-11): a story's beats (agents/story.py), with the shot Agent 3 chose for each
(agents/stickboard.py), choreographed from the library (stick_moves, stick_places, stick_fx), its words written on by
hand at reading pace (stick_words' timing), drawn in parallel processes, joined, scored by mood and mastered to -17 LUFS
(onehabit_sound).

    timeline(story)        each beat's start, length and its lines' times
    make(story, out)       the film (upright 1080x1920 for a Short, wide 1920x1080 for a long one)
    stills(story, times)   a still of every beat (the dashboard, the Reviewer)
    thumbnail(...)         the long film's thumbnail: him big on the left, the channel's lettering on the right

    python tools/stick_render.py story.json out.mp4 [--upright]   # a storyboarded story drawn (no Gemini)
"""
from __future__ import annotations

import argparse
import json
import multiprocessing as mp
import os
import subprocess
import sys
import tempfile
import textwrap
import zlib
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
from stick_catalog import SHOW  # noqa: E402

FPS = 30
WIDE, UPRIGHT, THUMB = (1920, 1080), (1080, 1920), (1280, 720)
NEEDS = {"write": "desk", "type": "desk", "sleep": "bedroom", "wake_up": "bedroom", "climb_slope": "slope",
         "climb_stairs": "stairs", "push": "corridor", "mirror_look": "mirror"}   # moves that only happen somewhere
COLORS = {"him": D.WHITE, "shadow": D.RED, "caption": D.SOFTWHITE, "other": (0.70, 0.72, 0.76), "message": D.SOFTWHITE}
SCALE = {"caption": 0.72, "message": 0.82, "other": 0.92}
WRAP = {True: 17, False: 22}          # characters on a row of words (upright, wide)
TRACKS = {   # (a track of assets/music and where in it to start)
    "dark": (("parts/Oppressive Gloom.mp3", 28.0), ("parts/Dark Fog.mp3", 0.0), ("parts/Echoes of Time v2.mp3", 80.0)),
    "driving": (("parts/The Escalation.mp3", 176.0), ("parts/Undaunted.mp3", 0.0), ("parts/Unity.mp3", 0.0)),
    "warm": (("full/Inspired.mp3", 62.0), ("full/Airship Serenity.mp3", 0.0), ("full/Ascending the Vale.mp3", 0.0))}
RISE = {"dark": 2.0, "driving": 3.0, "warm": 0.0}
SOUND_OF = {"rustle": "rustle", "sit": "rustle", "scuff": "rustle", "thud": "thud", "whoosh": "whoosh",
            "exhale": "exhale", "swell": "swell", "laugh": "laugh", "page": "page"}
FX_SOUND = {"sparks": "punch", "burst": "whoosh_big", "shake": "thud", "flash": "shine", "chain_snap": "snap",
            "cracks": "breaks", "alarm": "alarm"}
SHADOW_SOUND = {"rise": "rumble", "lunge": "whoosh", "recoil": "whoosh", "burn": "burn", "whisper": "whisper"}
DISSOLVE, DIP, FLASH = 0.45, 0.30, 0.25   # s a transition takes
MOOD_LEAST = 12.0                         # s a stretch of music lasts at least (a Short: its own moods kept)


# --- timing --------------------------------------------------------------------------------------------------------------
def _shots(story: dict) -> list[dict]:
    beats = story.get("beats") or []
    shots = story.get("shots") or []
    return shots if len(shots) == len(beats) else [{} for _ in beats]


def timeline(story: dict) -> list[dict]:
    """Each beat: {"beat", "start", "seconds", "lines": [{"voice", "text", "t0", "t1"}]} (whole frames)."""
    beats, shots = story.get("beats") or [], _shots(story)
    out, f = [], 0
    for k, (b, s) in enumerate(zip(beats, shots)):
        lines = [x for x in b.get("lines") or [] if str(x.get("text") or "").strip()]
        texts = [x["text"] for x in lines]
        least = SW.MOVES.get(s.get("move") or "", {}).get("seconds", (0.0, 0.0))[0]
        sec = SW.beat_seconds(texts, k == 0, k == len(beats) - 1, least)
        n = max(1, int(round(sec * FPS)))
        out.append({"beat": k + 1, "start": round(f / FPS, 3), "seconds": round(n / FPS, 3),
                    "lines": [{"voice": x.get("voice") or "him", "text": x["text"], "t0": a, "t1": w}
                              for x, (a, w, _) in zip(lines, SW.line_times(texts, k == 0))]})
        f += n
    return out


def chapters(story: dict, times: list[dict]) -> list[dict]:
    """YouTube chapters ({"at", "name"}): one where each chapter's first beat starts, each at least 10 s long."""
    out = []
    for b, t in zip(story.get("beats") or [], times):
        name = str(b.get("chapter") or "").strip()
        if name and (not out or out[-1]["name"] != name):
            if out and t["start"] - out[-1]["at"] < 10:
                continue
            out.append({"at": 0.0 if not out else t["start"], "name": name})
    return out if len(out) >= 3 else []


# --- a beat's scene ------------------------------------------------------------------------------------------------------
def _start(move: str, pl, x: float):
    s = SHOW.get(move, {})
    start = s.get("start", R.STAND_SIDE)
    return (None if start is None else M.put(start, x, 1, pl.ground(x))), s.get("on", "floor")


def scene(shot: dict, beat: dict, span: float, prev: dict | None, seed: int) -> dict:
    """The place, the people with their moves (local time 0..span), the shadows and effects of one beat."""
    move = shot.get("move") if shot.get("move") in SW.MOVES else "stand"
    pname = NEEDS.get(move) or (shot.get("place") if shot.get("place") in PL.PLACES else "void")
    pl = PL.place(pname)
    s = SHOW.get(move, {})
    fit = s.get("place") in (None, pname)
    x = s.get("x", pl.spot if s.get("place") else 0.0) if fit else pl.spot
    voices = {ln.get("voice") for ln in beat.get("lines") or []}
    others = [o for o in shot.get("others") or [] if o in SW.MOVES][:SW.OTHERS_MOST]
    if "other" in voices and not others:
        others = ["talk"]
    if s.get("others") and not others:
        others = [o[0] for o in s["others"]]
    if others and pname in ("void", "street", "city", "park", "path") and not s.get("x"):
        x = -0.35
    if pname == "desk" and SW.MOVES[move].get("on") != "chair":   # (on his feet: beside the desk, not on it)
        x = 1.3
    pose, on = _start(move, pl, x)
    if (prev and prev["place"] == pname and prev["on"] == "floor" and on == "floor" and pose is not None
            and move not in ("get_up", "stand_up")):   # (the same place: he goes on from where he was)
        pose, x = prev["pose"], prev["x"]
    seat = pl.seat if (s.get("seat") or SW.MOVES[move].get("on") in ("sit", "chair")) else None
    target = s.get("target", pl.target)
    ox = [0.45, 1.0][:len(others)]
    if move == "hug" and others:
        target = ox[0]
    ctx = M.Ctx(0.0, span, x=x, face=1, pose=pose, on=s.get("on", "floor"), ground=pl.ground, seat=seat, bed=pl.bed,
                desk=pl.desk, target=target, to=s.get("to") if fit else None, seed=seed)
    people = [{"motion": M.make(move, ctx)}]
    for o, px in zip(others, ox):
        oc = M.Ctx(0.0, span, x=px, face=-1, pose=M.put(R.STAND_SIDE, px, -1, pl.ground(px)), ground=pl.ground,
                   seed=seed + 5)
        people.append({"motion": M.make(o, oc)})
    m = people[0]["motion"]
    j0, j1 = R.body(m.pose(0.0)), R.body(m.pose(span))
    hx0, hx1 = float(j0["hip"][0]), float(j1["hip"][0])
    shadows = []
    for i, sh in enumerate((shot.get("shadows") or [])[:SW.SHADOWS_MOST]):
        kind = sh.get("kind") if sh.get("kind") in SW.SHADOW_KINDS else "head"
        action = sh.get("action") if sh.get("action") in SW.SHADOW_ACTIONS else "whisper"
        side = -1 if i % 2 == 0 else 1
        home = (hx0 + side * (0.62 + 0.35 * (i // 2)), 1.0 + 0.12 * (i // 2))
        shadows.append(dict(kind=kind, action=action, t0=0.15, t1=span, home=home,
                            size={"brute": 0.62, "head": 0.52, "wisp": 0.46}[kind], seed=7 + i, flip=side < 0,
                            new=not (prev and prev.get("shadows"))))
    effects = []
    for name in (shot.get("effects") or [])[:2]:
        if name not in SW.EFFECTS or name in ("flash", "shake"):
            continue
        where = SW.EFFECTS[name].get("at")
        p = M.joint(m.pose(span * 0.4), "head" if where == "head" else "chest", m.face)
        at = (float(p[0]), float(p[1]) + (0.22 if where == "head" else 0.0))
        effects.append({"fx": name, "t0": 0.3, "t1": max(0.6, span - 0.2), "at": at, "seed": seed})
    if "flash" in (shot.get("effects") or []):
        effects.append({"fx": "flash", "t0": span * 0.4, "t1": span * 0.4 + 0.3, "amount": 0.35})
    if "shake" in (shot.get("effects") or []):
        effects.append({"fx": "shake", "t0": span * 0.4, "t1": span * 0.4 + 0.4, "amount": 1.0})
    # the camera: the framing around him (and what's with him), headroom for the words
    lo, hi = min(hx0, hx1), max(hx0, hx1)
    framing = shot.get("framing") if shot.get("framing") in SW.FRAMINGS else "medium"
    if framing == "wide" or s.get("box") and fit:
        box = list(s.get("box") or pl.area) if fit else list(pl.area)
    elif framing == "close" and not shadows and not others:
        box = [lo - 0.55, 0.2, hi + 0.55, 1.3]
    else:
        box = [lo - 0.95, -0.2, hi + 0.95, 1.45]
    for sh in shadows:
        box = [min(box[0], sh["home"][0] - 0.5), box[1], max(box[2], sh["home"][0] + 0.5), max(box[3], 1.7)]
    if others:
        box = [box[0], box[1], max(box[2], ox[-1] + 0.5), box[3]]
    return {"place": pname, "pl": pl, "people": people, "shadows": shadows, "effects": effects, "box": box,
            "on": SW.MOVES[move].get("on", "floor"), "pose": m.pose(span), "x": hx1, "span": span,
            "transition": shot.get("transition") if shot.get("transition") in SW.TRANSITIONS else "cut"}


def build(story: dict) -> list[dict]:
    """Every beat's scene, in order (the body carries over inside a place)."""
    out, prev = [], None
    for k, (b, s, t) in enumerate(zip(story.get("beats") or [], _shots(story), timeline(story))):
        sc = scene(s, b, t["seconds"], prev, seed=k * 31 + 3)
        sc.update(start=t["start"], lines=t["lines"])
        if k == 0:
            sc["transition"] = "cut"   # (the hook: no fade from black)
        out.append(sc)
        prev = sc
    return out


# --- a frame -------------------------------------------------------------------------------------------------------------
def camera(sc: dict, t: float, W: int, H: int, tall: bool):
    x0, y0, x1, y1 = sc["box"]
    if tall:   # (the words above him)
        y1 = y0 + (y1 - y0) / 0.62
    else:      # (the words on his right)
        x1 = x0 + (x1 - x0) / 0.62
    u = min(1.0, max(0.0, t / max(sc["span"], 0.1)))
    z = 1.0 - 0.05 * u   # (a slow push-in)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    hw, hh = (x1 - x0) / 2 * z, (y1 - y0) / 2 * z
    return D.fit(W, H, (cx - hw, cy - hh, cx + hw, cy + hh), 0.04)


def words(fr: D.Frame, lines: list[dict], t: float, tall: bool, seed: int = 0):
    """The beat's lines written on: upright, stacked above him (inside Shorts' safe area: x 6-86%, y 10-76%);
    wide, stacked on his right."""
    px0 = B_text_px(fr)
    y = 0.13 * fr.H if tall else 0.16 * fr.H
    cx = (0.46 if tall else 0.71) * fr.W
    for k, ln in enumerate(lines):
        voice = ln["voice"] if ln["voice"] in COLORS else "him"
        px = px0 * SCALE.get(voice, 1.0)
        text = "\n".join(textwrap.wrap(ln["text"], WRAP[tall])) or ln["text"]
        rows = text.count("\n") + 1
        h = rows * px * 1.28
        if t >= ln["t0"]:
            prog = (t - ln["t0"]) / max(1e-3, ln["t1"] - ln["t0"])
            rot, jit = 0.0, (0.0, 0.0)
            if voice == "shadow":   # (the shadows' words never sit still)
                rng = np.random.default_rng(int(t * 12) + k * 97 + seed)
                jit = tuple(rng.normal(0, px * 0.035, 2))
                rot = -4.0 if k % 2 == 0 else 4.0
            D.words(fr, text, (cx, y + h / 2), px, prog, COLORS[voice], 1.0, voice == "him" and k == len(lines) - 1,
                    "center", rot, jit, 0.55 if voice == "message" else 0.0)
        y += h + px * 0.45


def B_text_px(fr: D.Frame) -> float:
    return 0.060 * fr.H if fr.W >= fr.H else 0.064 * fr.W


def _draw(sc: dict, t: float, W: int, H: int, tall: bool, seed: int, with_words: bool = True):
    cam = camera(sc, t, W, H, tall)
    args = (sc["pl"], t, sc["people"], sc["effects"], sc["shadows"])
    fr = D.Frame(W, H, cam)
    try:
        out = B.draw_scene(fr, *args)
    except Exception:   # (an effect that can't be drawn here: the scene without its effects)
        sc["effects"] = []
        fr = D.Frame(W, H, cam)
        out = B.draw_scene(fr, sc["pl"], t, sc["people"], [], sc["shadows"])
    if out["shake"] != (0.0, 0.0):
        fr = D.Frame(W, H, cam, out["shake"])
        out = B.draw_scene(fr, sc["pl"], t, sc["people"], sc["effects"], sc["shadows"])
    if with_words:
        words(fr, sc["lines"], t, tall, seed)
    return fr, out["flash"]


def frame(scenes: list[dict], f: int, W: int, H: int) -> np.ndarray:
    """Frame f of the film (RGB)."""
    tall = H > W
    k = max(i for i, sc in enumerate(scenes) if int(round(sc["start"] * FPS)) <= f)
    sc = scenes[k]
    t = f / FPS - sc["start"]
    fr, flash = _draw(sc, t, W, H, tall, f)
    fade = 1.0
    nxt = scenes[k + 1]["transition"] if k + 1 < len(scenes) else None
    if sc["transition"] == "dip":
        fade = min(fade, t / DIP)
    if nxt == "dip":
        fade = min(fade, (sc["span"] - t) / DIP)
    if sc["transition"] == "flash" and t < FLASH:
        flash = max(flash, 0.85 * (1 - t / FLASH))
    img = fr.finish(bloom=1.0, flash=flash, fade=max(0.0, min(1.0, fade)), seed=f)
    if sc["transition"] == "dissolve" and k > 0 and t < DISSOLVE:   # (the last picture melting into this one)
        pv = scenes[k - 1]
        pfr, pflash = _draw(pv, pv["span"], W, H, tall, f)
        a = (t / DISSOLVE) ** 1.2
        img = cv2.addWeighted(img, a, pfr.finish(bloom=1.0, flash=pflash, seed=f), 1 - a, 0)
    return img


# --- sound ---------------------------------------------------------------------------------------------------------------
def events(scenes: list[dict]) -> list[tuple]:
    """(at, kind, pan, seconds, room) of every sound: his moves, the words being written, the shadows, transitions."""
    ev = []
    for sc in scenes:
        t0 = sc["start"]
        room = "street" if sc["pl"].outdoor else "room"
        for p in sc["people"]:
            m = p["motion"]
            for when, kind, info in m.events:
                if kind == "step":
                    ev.append((t0 + when, "run_step" if info.get("run") else "step", 0.0, 0, room))
                elif kind == "writing":
                    ev.append((t0 + when, "writing", 0.0, 2.0, "room"))
                elif kind == "typing":
                    ev.append((t0 + when, "keys", 0.0, 2.5, "room"))
                elif kind in SOUND_OF:
                    ev.append((t0 + when, SOUND_OF[kind], 0.0, 0, room))
            for f in m.fx:
                if f["fx"] in FX_SOUND:
                    ev.append((t0 + f["t0"], FX_SOUND[f["fx"]], 0.0, 0, room))
        for e in sc["effects"]:
            if e["fx"] in FX_SOUND:
                ev.append((t0 + e["t0"], FX_SOUND[e["fx"]], 0.0, 0, room))
        for sh in sc["shadows"]:
            if sh["new"] and sh["action"] not in ("burn", "shrink"):
                ev.append((t0 + sh["t0"], "rumble", 0.0, 0, "inner"))
                ev.append((t0 + sh["t0"] + 0.5, "blink", 0.0, 0, "inner"))
            if sh["action"] in SHADOW_SOUND and sh["action"] != "whisper":
                ev.append((t0 + sh["t0"] + 0.3, SHADOW_SOUND[sh["action"]], 0.0, 0, "inner"))
        for ln in sc["lines"]:
            if ln["voice"] == "shadow":
                ev.append((t0 + ln["t0"], "whisper", -0.4, 0, "inner"))
            elif ln["voice"] == "message":
                ev.append((t0 + ln["t0"] - 0.1, "buzz", 0.2, 0, "room"))
            else:
                ev.append((t0 + ln["t0"], "writing", 0.0, round(ln["t1"] - ln["t0"], 2), "room"))
        if sc["transition"] == "flash":
            ev += [(t0, "whoosh_big", 0.0, 0, "inner"), (t0 + 0.05, "shine", 0.0, 0, "inner")]
        elif sc["transition"] == "dissolve":
            ev.append((t0, "swell", 0.0, 0, "inner"))
    return [e for e in ev if e[0] >= 0]


def music(story: dict, scenes: list[dict], seconds: float) -> list[dict]:
    """The music's parts: one track per run of beats in the same mood (dark, driving, warm), picked by the title."""
    moods = []
    for b, s in zip(story.get("beats") or [], _shots(story)):
        m = s.get("mood") or b.get("mood") or "dark"
        moods.append(SW.MOOD_MUSIC.get(m, "dark"))
    starts = [sc["start"] for sc in scenes] + [seconds]
    for _ in range(3):   # (a mood lasting under MOOD_LEAST seconds takes the one before it: no track for a moment)
        k = 0
        while k < len(moods):
            j = k
            while j + 1 < len(moods) and moods[j + 1] == moods[k]:
                j += 1
            if k > 0 and starts[j + 1] - starts[k] < (MOOD_LEAST if seconds > 90 else 5.0):
                moods[k:j + 1] = [moods[k - 1]] * (j + 1 - k)
            k = j + 1
    pick = zlib.crc32(str(story.get("title") or "").encode("utf-8"))
    parts, went_on, k = [], {}, 0
    while k < len(scenes):
        j = k
        while j + 1 < len(scenes) and moods[j + 1] == moods[k]:
            j += 1
        mood = moods[k]
        file, start_in = TRACKS[mood][pick % len(TRACKS[mood])]
        a = scenes[k]["start"]
        b = scenes[j + 1]["start"] if j + 1 < len(scenes) else seconds
        parts.append({"file": file, "mood": mood, "start": round(a, 3), "end": round(b, 3),
                      "from": went_on.get(mood, start_in), "rise": RISE[mood], **({"hard": True} if k == 0 else {})})
        went_on[mood] = went_on.get(mood, start_in) + (b - a)
        k = j + 1
    return parts


# --- drawing it ----------------------------------------------------------------------------------------------------------
_CACHE: dict = {}


def _scenes_of(path: str) -> list[dict]:
    if path not in _CACHE:
        _CACHE.clear()
        _CACHE[path] = build(json.loads(Path(path).read_text(encoding="utf-8")))
    return _CACHE[path]


def _segment(job):
    story_path, W, H, f0, f1, out = job
    cv2.setNumThreads(1)
    scenes = _scenes_of(story_path)
    proc = subprocess.Popen([_ffmpeg(), "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                             "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "17",
                             "-pix_fmt", "yuv420p", "-g", str(FPS), str(out)], stdin=subprocess.PIPE)
    for f in range(f0, f1):
        proc.stdin.write(np.ascontiguousarray(frame(scenes, f, W, H)).tobytes())
    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError(f"ffmpeg failed on frames {f0}-{f1}")
    return str(out)


def _ffmpeg() -> str:
    import shutil

    import imageio_ffmpeg
    return shutil.which("ffmpeg") or imageio_ffmpeg.get_ffmpeg_exe()


def workers() -> int:
    return max(1, min(12, (os.cpu_count() or 2)))


def make(story: dict, out: Path, progress=print, upright: bool | None = None) -> dict:
    """The film, drawn, scored and mastered. Returns its timing, chapters, music and the words as written."""
    import onehabit_sound as SND

    upright = story.get("form") == "short" if upright is None else upright
    W, H = UPRIGHT if upright else WIDE
    times = timeline(story)
    seconds = round(sum(t["seconds"] for t in times), 3)
    n = int(round(seconds * FPS))
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        sp = tmp / "story.json"
        sp.write_text(json.dumps(story), encoding="utf-8")
        scenes = build(story)
        parts_n = max(1, min(n // FPS, workers() * 3))
        cuts = np.linspace(0, n, parts_n + 1).astype(int)
        jobs = [(str(sp), W, H, int(a), int(b), tmp / f"seg{i:03d}.mp4") for i, (a, b) in enumerate(zip(cuts, cuts[1:]))
                if b > a]
        progress(f"Drawing the {'Short upright' if upright else 'film'}: {len(times)} beats, {seconds:.0f} s, "
                 f"{workers()} workers")
        with mp.get_context("spawn").Pool(workers()) as pool:
            for i, _ in enumerate(pool.imap(_segment, jobs)):
                if (i + 1) % max(1, len(jobs) // 6) == 0:
                    progress(f"  drawn {i + 1}/{len(jobs)} parts")
        lst = tmp / "list.txt"
        lst.write_text("".join(f"file '{Path(j[5]).as_posix()}'\n" for j in jobs))
        silent = tmp / "silent.mp4"
        subprocess.run([_ffmpeg(), "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy",
                        str(silent)], check=True)
        progress("Mixing the sound")
        parts = music(story, scenes, seconds)
        SND.master(SND.mix(events(scenes), seconds, seed=3, music=SND.score(parts, [], seconds)), silent, out)
    lines = [{"beat": t["beat"], "shot": t["beat"], "voice": ln["voice"], "kind": ln["voice"], "who": ln["voice"], "text": ln["text"],
              "start": round(t["start"] + ln["t0"], 3), "end": round(t["start"] + t["seconds"], 3)}
             for t in times for ln in t["lines"]]
    return {"times": times, "seconds": seconds, "chapters": [] if upright else chapters(story, times),
            "music": list(dict.fromkeys(p["file"] for p in parts)), "lines": lines}


def stills(story: dict, times: list[dict], folder: Path, size=(960, 540)) -> dict[str, str]:
    """A still of every beat, late in it (its words written): {"s1": path, ...}."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    W, H = (size[1], size[0]) if story.get("form") == "short" else size
    scenes, out = build(story), {}
    for k, sc in enumerate(scenes):
        f = int(round((sc["start"] + sc["span"] * 0.8) * FPS))
        img = frame(scenes, f, W, H)
        p = folder / f"scene_{k + 1:02d}.jpg"
        cv2.imwrite(str(p), cv2.cvtColor(img, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 88])
        out[f"s{k + 1}"] = str(p)
    return out


def thumbnail(story: dict, times: list[dict], k: int, lead: str, punch: str, out: Path) -> Path:
    """The long film's thumbnail (1280x720 JPEG): beat k's moment, him big on the left, no words of the film, the
    channel's lettering (white lead, yellow punch) on the darker right."""
    import onehabit_rig as OR
    from PIL import Image

    scenes = build(story)
    k = max(0, min(len(scenes) - 1, int(k)))
    sc = scenes[k]
    t = sc["span"] * 0.6
    head = R.body(sc["people"][0]["motion"].pose(t))["head"]
    hx, hy = float(head[0]), float(head[1])
    W, H = THUMB
    box = (hx - 0.75, hy - 0.95, hx + 1.55, hy + 0.35)
    cam = D.fit(W, H, box, 0.0)
    fr = D.Frame(W, H, cam)
    sc["lines"] = []
    try:
        o = B.draw_scene(fr, sc["pl"], t, sc["people"], sc["effects"], sc["shadows"])
    except Exception:
        fr = D.Frame(W, H, cam)
        o = B.draw_scene(fr, sc["pl"], t, sc["people"], [], sc["shadows"])
    img = fr.finish(bloom=1.2, flash=o["flash"], seed=1)
    xs = np.linspace(0, 1, W, dtype=np.float32)
    img = np.clip(img.astype(np.float32) * (1 - 0.55 * np.clip((xs - 0.5) / 0.25, 0, 1))[None, :, None], 0, 255)
    bgr = cv2.cvtColor(img.astype(np.uint8), cv2.COLOR_RGB2BGR)
    (px, py), (_, ty) = fr.px([(hx, hy), (hx, hy + R.HEAD_R)])
    r = abs(py - ty)
    lead, punch = (lead or "").strip(), (punch or "").strip()
    if not punch:
        lead, punch = "", lead
    bgr = OR.words(bgr, lead, punch, (px + 1.06 * r, py + 0.55 * r), seed=3)
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)).save(out, "JPEG", quality=92)
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("story")
    ap.add_argument("out")
    ap.add_argument("--upright", action="store_true")
    a = ap.parse_args()
    story = json.loads(Path(a.story).read_text(encoding="utf-8"))
    story = story.get("story", story)
    made = make(story, Path(a.out), upright=a.upright or None)
    print(json.dumps({k: made[k] for k in ("seconds", "chapters", "music")}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
