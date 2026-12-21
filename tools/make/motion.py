"""
The bridge to the animation engine (motion/: your 17 looks as Remotion compositions, React + three.js). tools/make/shots.py
hands it a Short's shots, each a look with its props (motion/src/kit/shot.ts: its length, its beats on spoken words,
its captions, the look's own inputs); it renders every shot as its own silent video part plus its plan (the beat log:
when each beat fires, where each piece of text sits, the look's colours, the frame it rests from), which tools/make/checks.py
reads. tools/make/edit.py then joins the parts and lays the sound under them.

A shot that was rendered before with the same props and the same engine code isn't rendered again (its key, in
<id>.key, says which), so a fix redraws only the shots it touches. Remotion's advice for WebGL is to split long
renders into parts anyway (memory builds up in one long render).

Where it draws: on this laptop on its graphics chip (Remotion's `angle`); on GitHub's machines, which have none,
in software (`swangle`), more slowly. MOTION_GL in .env overrides it.

  render(shots, folder)          the shots' parts (+ plans); returns each one's paths, frames, seconds, problems
  plans(shots)                   what each shot would do (its beat log and what's wrong with it), nothing drawn
  stills(shots), still(look, ...) single frames as PNGs (for checks)
  join(parts, out)               the parts one after another (no re-encoding: they're made alike)
  with_sound(video, audio, out)  a video with its sound (the picture copied as it is)

Usage:
    python tools/make/motion.py --version           # the engine code's version (what a shot's key is made of)
"""

import argparse
import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import threading
from collections import deque
from functools import lru_cache
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # tools/: common.py there finds the rest

from common import ROOT, env  # noqa: E402
import media  # noqa: E402

MOTION = ROOT / "motion"
RENDER_SCRIPT = MOTION / "scripts" / "render.mjs"
RENDER_TIMEOUT_S = 3 * 60 * 60   # a whole Short's shots, in software, at worst
KEY_RULES = 2                    # goes up when how a shot's key is made changes


class MotionError(RuntimeError):
    """The engine couldn't render: what it said."""


def node_exe() -> str:
    exe = shutil.which("node")
    if not exe:
        raise MotionError("Node.js isn't installed here (the animation engine needs it)")
    return exe


def gl_mode() -> str:
    """How the browser draws 3D: Remotion's `angle` with a graphics chip, `swangle` (software) without one."""
    chosen = (env("MOTION_GL") or "").strip()
    if chosen:
        return chosen
    return "swangle" if platform.system() == "Linux" or os.environ.get("GITHUB_ACTIONS") else "angle"


def _run(args: list[str], progress=print, timeout: int = RENDER_TIMEOUT_S) -> list[dict]:
    """Runs the render script; returns the JSON lines it printed. Raises MotionError if it failed or took longer
    than `timeout` seconds. (Its other output, the browser's included, is read on the same pipe, so a chatty render
    can't fill an unread pipe and stall.)"""
    if not (MOTION / "node_modules").exists():
        raise MotionError("the engine's packages aren't installed (cd motion && npm ci --ignore-scripts)")
    proc = subprocess.Popen([node_exe(), str(RENDER_SCRIPT), *args], cwd=str(MOTION), stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
    too_long = threading.Event()

    def stop():
        too_long.set()
        proc.kill()

    watchdog = threading.Timer(timeout, stop)
    watchdog.start()
    events, other = [], deque(maxlen=30)
    try:
        for line in proc.stdout:
            line = line.strip()
            event = None
            if line.startswith("{"):
                try:
                    event = json.loads(line)
                except ValueError:
                    pass
            if not isinstance(event, dict):
                if line:
                    other.append(line)
                continue
            events.append(event)
            if event.get("event") == "shot":
                progress(f"Animated shot {event['id']} ({event['frames']} frames in {event['seconds']:.0f} s)")
            elif event.get("event") == "bundled":
                progress(f"Prepared the animation engine ({event['seconds']:.0f} s)")
        proc.wait()
    except BaseException:
        proc.kill()
        raise
    finally:
        watchdog.cancel()
    if too_long.is_set():
        raise MotionError(f"the render took longer than {timeout} s and was stopped")
    errors = [e for e in events if e.get("event") == "error"]
    if proc.returncode or errors:
        said = errors[0].get("message", "") if errors else "\n".join(other)
        raise MotionError(str(said).strip()[-2000:] or f"the render script stopped ({proc.returncode})")
    return events


@lru_cache(maxsize=1)
def versions() -> dict:
    """The engine code's version ("version": everything in motion/src, motion/public and the package lock), and each look's
    own ("looks"): what its shots are made of, so changing one look doesn't redraw another's."""
    for event in _run(["--version"], timeout=120):
        if "version" in event:
            return event
    raise MotionError("the render script didn't say its version")


def code_version(look: str | None = None) -> str:
    made = versions()
    return (made.get("looks") or {}).get(look) or made["version"]


def shot_key(composition: str, props: dict) -> str:
    text = json.dumps({"rules": KEY_RULES, "code": code_version(composition), "look": composition, "props": props},
                      sort_keys=True, ensure_ascii=False)
    return hashlib.sha1(text.encode("utf-8")).hexdigest()


def render(shots: list[dict], folder: Path, concurrency: int | None = None, progress=print,
           gl: str | None = None) -> list[dict]:
    """Each shot ({"id", "composition", "props"}, and "assets": pictures baked for it, as tools/make/relief.py's, which its
    props name) rendered into folder/<id>.mp4 with its plan in <id>.plan.json;
    ones already made with the same key are kept. Returns [{"id", "video", "plan", "frames", "seconds", "made",
    "problems"}] in the shots' order. `gl`: how to draw (default: gl_mode())."""
    folder = Path(folder).resolve()  # (the engine runs in its own folder: a short path would mean another place there)
    folder.mkdir(parents=True, exist_ok=True)
    todo, results = [], {}
    for shot in shots:
        sid = str(shot["id"])
        video, plan, keyfile = folder / f"{sid}.mp4", folder / f"{sid}.plan.json", folder / f"{sid}.key"
        key = shot_key(shot["composition"], shot["props"])
        if video.exists() and plan.exists() and keyfile.exists() and keyfile.read_text(encoding="utf-8") == key:
            made = json.loads(plan.read_text(encoding="utf-8"))
            results[sid] = {"id": sid, "video": str(video), "plan": str(plan), "frames": made.get("frames"),
                            "seconds": 0.0, "made": False, "problems": made.get("problems") or []}
            continue
        keyfile.unlink(missing_ok=True)
        todo.append({"id": sid, "composition": shot["composition"], "props": shot["props"], "out": str(video),
                     "plan_out": str(plan), "key": key, "keyfile": str(keyfile), "assets": list(shot.get("assets") or [])})
    if todo:
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as f:
            json.dump({"gl": gl or gl_mode(), "concurrency": concurrency,
                       "assets": sorted({a for t in todo for a in t["assets"]}),
                       "shots": [{k: t[k] for k in ("id", "composition", "props", "out", "plan_out")} for t in todo]}, f)
            job = f.name
        try:
            events = _run([job], progress)
        finally:
            Path(job).unlink(missing_ok=True)
        done = {e["id"]: e for e in events if e.get("event") == "shot"}
        for t in todo:
            e = done.get(t["id"])
            if not e:
                raise MotionError(f"shot {t['id']} wasn't rendered")
            Path(t["keyfile"]).write_text(t["key"], encoding="utf-8")
            results[t["id"]] = {"id": t["id"], "video": t["out"], "plan": t["plan_out"], "frames": e["frames"],
                                "seconds": e["seconds"], "made": True, "problems": e.get("problems") or []}
    return [results[str(s["id"])] for s in shots]


def plans(shots: list[dict], progress=print) -> dict[str, dict]:
    """Each shot's own plan, worked out but not drawn ({id: {"beats", "texts", "restAt", "problems", ...}}): whether its
    words fit, its beats have the time they need and its labels keep clear of each other. A few seconds for a Short."""
    if not shots:
        return {}
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as f:
        json.dump({"gl": gl_mode(), "assets": sorted({a for s in shots for a in s.get("assets") or []}),
                   "shots": [{"id": str(s["id"]), "composition": s["composition"], "props": s["props"], "only": "plan"}
                             for s in shots]}, f)
        job = f.name
    try:
        events = _run([job], progress)
    finally:
        Path(job).unlink(missing_ok=True)
    found = {e["id"]: e.get("plan") or {} for e in events if e.get("event") == "planned"}
    for s in shots:
        if str(s["id"]) not in found:
            raise MotionError(f"shot {s['id']} wasn't planned")
    return found


def stills(shots: list[dict], progress=print) -> list[Path]:
    """Single frames as PNGs: [{"id", "composition", "props", "assets", "still": the frame, "out"}], all in one go."""
    outs = [Path(s["out"]).resolve() for s in shots]
    for out in outs:
        out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as f:
        json.dump({"gl": gl_mode(), "assets": sorted({a for s in shots for a in s.get("assets") or []}),
                   "shots": [{"id": str(s["id"]), "composition": s["composition"], "props": s["props"], "out": str(out), "still": int(s["still"])}
                             for s, out in zip(shots, outs)]}, f)
        job = f.name
    try:
        _run([job], progress)
    finally:
        Path(job).unlink(missing_ok=True)
    return outs


def still(composition: str, props: dict, frame: int, out: Path, progress=print, assets: list[str] = ()) -> Path:
    """One frame of a shot as a PNG."""
    return stills([{"id": Path(out).stem, "composition": composition, "props": props, "assets": assets, "still": frame, "out": out}], progress)[0]


def join(parts: list[Path], out: Path) -> Path:
    """The parts one after another, as they are (all H.264 1080x1920 30 fps, made alike by the engine)."""
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8") as f:
        for p in parts:
            f.write(f"file '{Path(p).resolve().as_posix()}'\n")
        listing = f.name
    try:
        subprocess.run([media.ffmpeg_exe(), "-y", "-hide_banner", "-loglevel", "error", "-f", "concat",
                        "-safe", "0", "-i", listing, "-c", "copy", "-movflags", "+faststart", str(out)],
                       check=True, capture_output=True, timeout=600)
    finally:
        Path(listing).unlink(missing_ok=True)
    return out


def seconds_of(video: Path) -> float:
    """A video's length in seconds (from ffmpeg's report: to the hundredth)."""
    said = subprocess.run([media.ffmpeg_exe(), "-hide_banner", "-i", str(video)], capture_output=True,
                          text=True, encoding="utf-8", errors="replace", timeout=60).stderr
    m = re.search(r"Duration: (\d+):(\d+):([\d.]+)", said)
    if not m:
        raise MotionError(f"couldn't read the length of {video.name}")
    return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))


def with_sound(video: Path, audio: Path, out: Path, seconds: float | None = None) -> Path:
    """The video with `audio` (a finished mix) as its sound; the picture is copied, not re-encoded. The video sets
    the length (`seconds`, or read from it): sound that ends sooner is followed by silence (the final hold), longer
    sound is cut. (Not apad with -shortest: with a copied picture that never ends.)"""
    out.parent.mkdir(parents=True, exist_ok=True)
    length = f"{seconds if seconds is not None else seconds_of(video):.3f}"
    subprocess.run([media.ffmpeg_exe(), "-y", "-hide_banner", "-loglevel", "error", "-i", str(video),
                    "-i", str(audio), "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-af", f"apad=whole_dur={length}",
                    "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2", "-t", length, "-movflags", "+faststart",
                    str(out)], check=True, capture_output=True, timeout=600)
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.strip().splitlines()[0])
    parser.add_argument("--version", action="store_true")
    args = parser.parse_args()
    try:
        if args.version:
            print(code_version(), gl_mode())
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
