"""
A story made into its film in the One Habit Away look (your test clips' character and animation): its storyboard's shots
(agents/storyboard.py) drawn one by one (tools/onehabit_board.py, tools/onehabit_film.py) in parallel processes, joined,
with the sound of what happens on screen (tools/onehabit_sound.py) and, for a story written by your script writer's
prompt (2026-12-02: "music"), music in parts by its phases (music_of): dark in the Pit, gone from The Look's freeze until
the Struggle, dark again in the Struggle, driving through the Grind and the Payoff, gone just before a fight's last blow,
warm in the New Life. Wide (1920x1080), or upright for a Short (1080x1920, the same scenes framed round him).

The film begins straight with its story (no title in the picture: your choice, 2026-11-20); its last shot ends on the
closing line (the script's final takeaway, none in a story of your script writer's) over the dimmed picture, then fades
out.

    render(story, times, out)            the film (times: tools/story_film.timeline)
    music_of(story, times)               its music's parts, silences and tracks (their credits)
    moment(story, times, k)              one frame of shot k at its strongest moment (RGB, 0-255)
    scene_stills(story, times, folder)   a still of every shot (the dashboard, the Reviewer)

Usage:
    python tools/onehabit_render.py story.json out.mp4 [--upright]
"""

import argparse
import json
import math
import multiprocessing
import os
import subprocess
import sys
import tempfile
import zlib
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

sys.path[:0] = [str(Path(__file__).resolve().parent)]

import onehabit_board as OB  # noqa: E402
import onehabit_words as W  # noqa: E402

FPS = 30
WIDE, UPRIGHT = (1920, 1080), (1080, 1920)
FADE, FADE_FIRST, FADE_LAST = 0.45, 0.6, 0.9      # seconds: time passing, the film's start, its end
CLOSING_PX, CLOSING_PX_UP = 64, 62                # the closing line's letters, at 1080 px
CLOSING_IN = 0.9                                  # s it takes to come in


# --- the closing line -------------------------------------------------------------------------------------------------------------
@lru_cache(maxsize=8)
def closing_sprite(text: str, px: int, width: int) -> np.ndarray:
    """The film's last words (the script's final takeaway): cream, heavy, on a soft dark halo; premultiplied RGBA."""
    import onehabit_film as FM

    words, font = " ".join(str(text).split()).split(), FM._font(px, 800)
    rows, cur = [], []
    for w in words:
        trial = " ".join(cur + [w])
        if cur and font.getlength(trial) > width:
            rows.append(" ".join(cur))
            cur = [w]
        else:
            cur.append(w)
    rows.append(" ".join(cur))
    if len(rows) == 2 and len(words) > 3:   # (two rows, about as long as each other)
        best = min(range(1, len(words)), key=lambda i: abs(font.getlength(" ".join(words[:i]))
                                                            - font.getlength(" ".join(words[i:]))))
        if max(font.getlength(" ".join(words[:best])), font.getlength(" ".join(words[best:]))) <= width:
            rows = [" ".join(words[:best]), " ".join(words[best:])]
    lh = px * 1.28
    pad = int(px * 1.0)
    w = int(max(font.getlength(r) for r in rows)) + 2 * pad
    h = int(lh * len(rows)) + 2 * pad
    mask = Image.new("L", (w, h), 0)
    d = ImageDraw.Draw(mask)
    for i, r in enumerate(rows):
        d.text(((w - font.getlength(r)) / 2, pad + i * lh), r, font=font, fill=255)
    m = np.asarray(mask, np.float32) / 255.0
    halo = np.clip(np.asarray(mask.filter(ImageFilter.GaussianBlur(px * 0.35)), np.float32) / 255.0 * 2.2, 0, 1) * 0.75
    out = np.zeros((h, w, 4), np.float32)
    out[..., :3] = np.array([247, 245, 239], np.float32) * m[..., None]   # (RGB)
    out[..., 3] = halo * (1 - m) + m
    return out


def closing_place(plan: dict, text: str, at: float, size) -> dict | None:
    """Where the closing line goes, clear of everyone's heads while it's up (2026-12-02: it sat on his): over them, a little
    smaller when there's less room; else beside them (a wide film); None: its usual place."""
    import onehabit_film as FM

    w, h = size
    upright, seconds = h > w, float(plan["seconds"])
    place, heads = FM.place_of(plan["place"]), []
    for t in np.linspace(min(at, seconds - 0.05), seconds - 0.05, 5):
        heads += [(x, y, r) for (x, y), r, _P in FM._scene_heads(plan, place, float(t), tuple(size)).values()]
    if not text or not heads:
        return None
    base = (CLOSING_PX_UP if upright else CLOSING_PX) * min(w, h) / 1080
    top = min(y - 1.15 * r for x, y, r in heads)
    for k in (1.0, 0.92, 0.84, 0.76):
        for wide in ((0.82,) if upright else (0.74, 0.86)):
            px = int(round(base * k))
            sh = closing_sprite(text, px, int(w * wide)).shape[0]
            y = min(h * (0.22 if upright else 0.24) - sh / 2, top - 0.02 * h - (sh - px))
            if y + px >= 0.045 * h:   # (its letters begin below the sprite's margin)
                return {"px": px, "width": int(w * wide), "y": int(y)}
    if not upright:
        left, right = min(x - 1.5 * r for x, y, r in heads), max(x + 1.5 * r for x, y, r in heads)
        room, side = max((left, -1), (w - right, 1))
        if room > 0.30 * w:
            px, width = int(round(base * 0.84)), int(room - 0.08 * w)
            sh, sw = closing_sprite(text, px, width).shape[:2]
            mid = (0.04 * w + left) / 2 if side < 0 else (right + 0.96 * w) / 2
            return {"px": px, "width": width, "x": int(mid - sw / 2), "y": int(0.42 * h - sh / 2)}
    return None


def closing(img: np.ndarray, text: str, q: float, place: dict | None = None) -> np.ndarray:
    """The closing line over the film's last shot (BGR), coming in: q 0-1; the picture dims under it."""
    if q <= 0 or not text:
        return img
    h, w = img.shape[:2]
    upright, place = h > w, place or {}
    px = place.get("px") or int(round((CLOSING_PX_UP if upright else CLOSING_PX) * min(w, h) / 1080))
    spr = closing_sprite(text, px, place.get("width") or int(w * (0.82 if upright else 0.74)))
    f = img.astype(np.float32) * (1 - 0.45 * q)
    sh, sw = spr.shape[:2]
    x = place.get("x", (w - sw) // 2)
    y = place.get("y", int(h * (0.22 if upright else 0.24) - sh / 2)) + int(0.015 * h * (1 - q))   # (over his head)
    spr = spr[max(0, -y):]   # (its soft margin may start over the frame's top)
    y, sh = max(0, y), spr.shape[0]
    a = spr[..., 3:4] * q
    region = f[y:y + sh, x:x + sw]
    f[y:y + sh, x:x + sw] = region * (1 - a) + spr[..., [2, 1, 0]] * q
    return np.clip(f, 0, 255).astype(np.uint8)


# --- a shot ------------------------------------------------------------------------------------------------------------------------
def _smooth(u: float) -> float:
    u = max(0.0, min(1.0, u))
    return u * u * (3 - 2 * u)


def shot_frame(job: dict, t: float) -> np.ndarray:
    """A shot's frame t seconds in (BGR), with its fades and, the last one's, the closing line."""
    import onehabit_film as FM

    flags, seconds = job["flags"], job["plan"]["seconds"]
    img = FM.frame(job["plan"], t, tuple(job["size"]))
    if flags.get("closing"):
        img = closing(img, flags["closing"], _smooth((t - flags["closing_at"]) / CLOSING_IN), flags.get("closing_place"))
    k = 1.0
    if flags.get("fade_in"):
        k *= _smooth(t / flags["fade_in"])
    if flags.get("fade_out"):
        k *= _smooth((seconds - t) / flags["fade_out"])
    return (img.astype(np.float32) * k).astype(np.uint8) if k < 0.999 else img


def jobs_for(story: dict, times: list[dict], size, folder: Path) -> list[dict]:
    """Every shot's drawing job: its plan, its fades, its frames."""
    shots, out = story["shots"], []
    for k, t in enumerate(times):
        flags = {}
        if k == 0:
            if not shots[0].get("hook"):   # (the hook opens on its eyes in the dark: no fade)
                flags["fade_in"] = FADE_FIRST
        elif shots[k].get("enter") == "fade":
            flags["fade_in"] = FADE
        if k + 1 < len(shots) and shots[k + 1].get("enter") == "fade":
            flags["fade_out"] = FADE
        if k == len(shots) - 1:
            flags.update(closing=story.get("closing_line") or "", fade_out=FADE_LAST,
                         closing_at=float(t["closing_at"]) if t.get("closing_at") is not None else 0.8)
        plan = OB.plan(story, k, t)
        if flags.get("closing"):
            flags["closing_place"] = closing_place(plan, flags["closing"], flags["closing_at"], size)
        out.append({"k": k, "plan": plan, "flags": flags, "size": list(size),
                    "n": max(1, round(float(t["seconds"]) * FPS)), "out": str(Path(folder) / f"shot_{k:03d}.mp4")})
    return out


def _shot_video(job: dict) -> str:
    import cv2
    import media

    cv2.setNumThreads(1)   # (the processes share the cores: one thread each, or they fight over them)
    w, h = job["size"]
    enc = subprocess.Popen([media.ffmpeg_exe(), "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s",
                            f"{w}x{h}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
                            "-threads", "2", "-pix_fmt", "yuv420p", job["out"]], stdin=subprocess.PIPE)
    for i in range(job["n"]):
        enc.stdin.write(shot_frame(job, i / FPS).tobytes())
    enc.stdin.close()
    if enc.wait():
        raise RuntimeError(f"encoding shot {job['k']} failed")
    return job["out"]


def workers() -> int:
    """Drawing processes: one a core, at most 6 (each holds a place or two at twice the size, a few hundred MB)."""
    return max(1, min(6, os.cpu_count() or 2))


def draw_video(jobs: list[dict], out: Path, progress=print) -> Path:
    """The jobs drawn in parallel, joined without re-encoding (silent)."""
    import media

    done = 0   # (spawn: on Linux a forked worker can freeze on a lock another thread held; 2026-11-21 #10)
    with ProcessPoolExecutor(max_workers=max(1, min(workers(), len(jobs))),
                             mp_context=multiprocessing.get_context("spawn")) as pool:
        for _ in pool.map(_shot_video, jobs):
            done += 1
            if done % 4 == 0 or done == len(jobs):
                progress(f"{done} of {len(jobs)} shots drawn")
    listing = out.parent / (out.stem + "_shots.txt")
    listing.write_text("".join(f"file '{Path(j['out']).as_posix()}'\n" for j in jobs), encoding="utf-8")
    subprocess.run([media.ffmpeg_exe(), "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(listing), "-c",
                    "copy", str(out)], check=True, timeout=600)
    listing.unlink(missing_ok=True)
    return out


# --- the sound -------------------------------------------------------------------------------------------------------------------
def events_of(jobs: list[dict]) -> tuple[list[tuple], float]:
    """Every sound of the film: [(s, kind, pan, dur, room)], and the film's length in seconds."""
    import onehabit_film as FM

    events, start = [], 0.0
    for job in jobs:
        plan, size = job["plan"], tuple(job["size"])
        room = FM.ROOM.get(plan["place"].get("kind"), "room")
        spread = 0.75 if size[0] >= size[1] else 0.35
        for at, kind, x, dur in FM.sounds_of(plan, size):
            pan = float(np.clip((x - FM.W / 2) / (FM.W / 2) * spread, -0.85, 0.85))
            events.append((start + at, kind, pan, dur, room))
        start += job["n"] / FPS
    return events, start


# --- the music (your script writer's prompt, section 8: "the soundscape transforms with him") ---------------------------------
MOOD_OF = {"cold_open": "dark", "pit": "dark", "breaking_point": "dark", "decision": None, "struggle": "dark",
           "grind": "driving", "results": "driving", "payoff": "driving", "new_life": "warm"}
QUIET_AFTER_LOOK = ("breaking_point", "decision")   # (after The Look: no music until the Struggle)
TRACKS = {   # (a track of assets/music and where in it to start: where it's steady, from its loudness)
    "dark": (("parts/Oppressive Gloom.mp3", 28.0), ("parts/Dark Fog.mp3", 0.0), ("parts/Echoes of Time v2.mp3", 80.0)),
    "driving": (("parts/The Escalation.mp3", 176.0), ("parts/Undaunted.mp3", 0.0), ("parts/Unity.mp3", 0.0)),
    "warm": (("full/Inspired.mp3", 62.0), ("full/Airship Serenity.mp3", 0.0), ("full/Ascending the Vale.mp3", 0.0))}
RISE = {"dark": 2.0, "driving": 3.0, "warm": 0.0}   # dB each part climbs over its length
BLOW = W.HIT_STOPS[-1][0]                            # a fight's last blow on its own clock


def starts_of(times: list[dict]) -> list[float]:
    """Each shot's start in the film as drawn (whole frames), and the film's end."""
    out, t = [], 0.0
    for x in times:
        out.append(t)
        t += max(1, round(float(x["seconds"]) * FPS)) / FPS
    return out + [t]


def music_of(story: dict, times: list[dict]) -> tuple[list[dict], list[tuple], list[str]]:
    """The music under a story of your script writer's (story["format"] "script"): its parts (onehabit_sound.score), its
    silences [(from, to)] and the tracks it plays (for their credits). The tracks are chosen by the story's title, so
    films differ; the Struggle's dark part goes on where the Pit's stopped. Others: none (on-screen sounds only)."""
    shots = story.get("shots") or []
    if story.get("format") != "script" or not shots or len(times) != len(shots):
        return [], [], []
    starts = starts_of(times)
    look = next((k for k, s in enumerate(shots) if OB.is_look(s)), None)
    moods = [None if look is not None and k > look and s.get("stage") in QUIET_AFTER_LOOK
             else MOOD_OF.get(s.get("stage"), "dark") for k, s in enumerate(shots)]
    pick = zlib.crc32(str(story.get("title") or (story.get("hero") or {}).get("name") or "").encode("utf-8"))
    parts, silences, went_on, k = [], [], {}, 0
    while k < len(shots):
        mood, j = moods[k], k
        while j + 1 < len(shots) and moods[j + 1] == mood:
            j += 1
        if mood:
            file, start_in = TRACKS[mood][pick % len(TRACKS[mood])]
            a, b = starts[k], starts[j + 1]
            hard = k == 0 and bool(shots[0].get("hook"))   # (the hook: the music comes in with its light)
            if hard:
                a = min(W.HOOK_LIGHT, b - 0.5)
            if look is not None and k <= look <= j:   # (everything stops at The Look's freeze)
                b = min(b, starts[look] + W.time_of(W.own_clock(shots[look])[1], W.LOOK_FREEZE) + 0.4)
            again = mood in went_on
            parts.append({"file": file, "mood": mood, "start": round(a, 3), "end": round(b, 3),
                          "from": went_on.get(mood, start_in), "rise": RISE[mood], **({"gain": -1.0} if again else {}),
                          **({"hard": True} if hard else {})})
            went_on[mood] = went_on.get(mood, start_in) + (b - a)
        k = j + 1
    if look is not None:
        freeze = starts[look] + W.time_of(W.own_clock(shots[look])[1], W.LOOK_FREEZE)
        back = next((p["start"] for p in parts if p["start"] > freeze), starts[-1])
        silences.append((round(freeze, 3), round(max(freeze + 0.5, back - 0.9), 3)))
    for k, s in enumerate(shots):   # (the sound drop before the last blow)
        if OB.is_fight(s) and (s.get("him") or {}).get("action") in ("fight_end", "fight"):
            points = W.own_clock(s)[1]
            silences.append((round(starts[k] + W.time_of(points, W.SLOW_FROM), 3),
                             round(starts[k] + W.time_of(points, BLOW) - 0.05, 3)))
    return parts, silences, list(dict.fromkeys(p["file"] for p in parts))


def voice_of(times: list[dict]) -> list[dict]:
    """The narrator's lines as read, where they start in the film as drawn (whole frames): [{"wav", "at"}]."""
    starts = starts_of(times)
    return [{"wav": t["voice"]["wav"], "at": round(starts[k] + float(t["voice"]["at"]), 4)}
            for k, t in enumerate(times) if (t.get("voice") or {}).get("wav")]


def render(story: dict, times: list[dict], out: Path, progress=print, upright: bool = False) -> Path:
    """The film (H.264 + AAC): its shots with their bubbles and the narrator's captions, timed by `times`
    (tools/story_film.timeline), the sounds of what happens in them, its music (music_of; none for a story from before
    your script writer's prompt) and his voice (voice_of: his lines as read)."""
    import onehabit_sound as SND

    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    size = UPRIGHT if upright else WIDE
    seconds = sum(t["seconds"] for t in times)
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        jobs = jobs_for(story, times, size, tmp)
        progress(f"Drawing {'the Short upright' if upright else 'the film'}: {len(jobs)} shots, {seconds / 60:.1f} minutes")
        video = draw_video(jobs, tmp / "video.mp4", progress)
        progress("Mixing the sound")
        events, length = events_of(jobs)
        parts, silences, _ = music_of(story, times)
        music = SND.score(parts, silences, length) if parts else None
        SND.master(SND.mix(events, length, music=music, voice=voice_of(times) or None), video, out)
    return out


# --- stills ------------------------------------------------------------------------------------------------------------------------
def moment(story: dict, times: list[dict], k: int, at: float | None = None, size=(960, 540), bubbles: bool = True) -> np.ndarray:
    """One frame of shot k at `at` seconds into it (None: its strongest moment), RGB 0-255."""
    import onehabit_film as FM

    plan = OB.plan(story, k, times[k])
    at = OB.best_moment(plan) if at is None else at
    plan["still"] = True
    if not bubbles:
        plan = {**plan, "bubbles": []}
    return FM.frame(plan, at, tuple(size))[..., ::-1]


def scene_stills(story: dict, times: list[dict], folder: Path, size=(960, 540)) -> list[dict]:
    """A still of every shot (the Reviewer's scene check, the dashboard's scenes grid): [{"shot", "path"}]."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    out = []
    for k in range(len(times)):
        path = folder / f"scene_{k + 1:02d}.jpg"
        Image.fromarray(np.ascontiguousarray(moment(story, times, k, size=size))).save(path, "JPEG", quality=85)
        out.append({"shot": k + 1, "path": str(path)})
    return out


def sheet(story: dict, times: list[dict], path: Path, upright: bool = False, every: float = 0.0) -> Path:
    """A contact sheet of the film's shots (one strongest moment each, or one frame every `every` seconds), for checking
    by eye."""
    import cv2

    size = UPRIGHT if upright else WIDE
    scale = 0.14 if upright else 0.22
    tiles, start = [], 0.0
    for job in jobs_for(story, times, size, Path(".")):
        seconds = job["plan"]["seconds"]
        picks = [OB.best_moment(job["plan"])] if not every else [x for x in np.arange(every / 2, seconds, every)]
        for t in picks:
            img = cv2.resize(shot_frame(job, float(t)), (int(size[0] * scale), int(size[1] * scale)),
                             interpolation=cv2.INTER_AREA)
            cv2.putText(img, f"{job['k'] + 1}  {start + t:.1f}s", (6, 16), cv2.FONT_HERSHEY_SIMPLEX, 0.42, (255, 255, 255), 1,
                        cv2.LINE_AA)
            tiles.append(img)
        start += seconds
    cols = 8 if upright else 4
    while len(tiles) % cols:
        tiles.append(np.zeros_like(tiles[0]))
    cv2.imwrite(str(path), np.vstack([np.hstack(tiles[i:i + cols]) for i in range(0, len(tiles), cols)]),
                [cv2.IMWRITE_JPEG_QUALITY, 86])
    return path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.strip().splitlines()[0])
    parser.add_argument("story", help="a storyboarded story's JSON (or {\"story\": ...})")
    parser.add_argument("out")
    parser.add_argument("--upright", action="store_true")
    args = parser.parse_args()
    import story_film

    data = json.loads(Path(args.story).read_text(encoding="utf-8"))
    story = data.get("story") or data
    upright = args.upright or story.get("form") == "short"
    times = story_film.film_times({**story, "form": "short" if upright else story.get("form")})
    render(story, times, Path(args.out), upright=upright)
    print(args.out, round(sum(t["seconds"] for t in times), 1), "s", math.ceil(len(times)), "shots")
    return 0


if __name__ == "__main__":
    sys.exit(main())
