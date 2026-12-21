"""
The edit: the finished Short from its drawn shots (tools/make/shots.py), his reading (tools/make/narration.py) and a track from the
music library.

  the picture   the shots one after another: hard cuts on words, nothing re-encoded (the captions are in the shots)
  the host      in front of everything
  the effects   one under each moment a look names (config/looks.yaml `sound`), laid on the frame where the moment
                really fires; a soft whoosh where a new section of the story begins; a riser up to the breath before the
                twist, silence in it, and a deep hit on the twist's first word
  the music     well under him, a little lower still while he talks, growing through the cascade, gone in the breath
  the whole     -14 LUFS, its true peak under -1 dBTP, 1080x1920 at 30 fps, at most 60 seconds

tools/make/checks.py measures the result.
"""

import json
import re
import subprocess
from functools import lru_cache
from pathlib import Path

import yaml

import motion
import sfx
import media
import timeline
from common import ROOT, load_config

LOOKS = ROOT / "config" / "looks.yaml"

FPS = timeline.FPS
RATE = sfx.RATE
LONGEST = 60.0             # seconds a Short may last
LOUDNESS = -14.0           # LUFS, what YouTube and Instagram play at
PEAK = -1.0                # dBTP, the most the finished video may reach

# How loud each effect is next to the host (dB, its loudest 50 ms against his).
LEVEL = {"impact": -3, "thud": -6, "pop": -10, "ding": -11, "click": -11, "tick": -12, "draw": -16, "scan": -15, "shimmer": -15,
         "hum": -9, "crack": -8, "riser": -13, "whoosh": -13}
APART = 0.09               # seconds: of two effects closer than this, only the louder is heard
MUSIC = -13.0              # LU the music is under him between his words...
DUCK = -6.0                # ... and this much lower still (dB) while he talks
BREATH = 0.3               # a silence this long before the twist is the breath: the music stops in it


class EditError(RuntimeError):
    """The Short couldn't be put together: why."""


# --- sound as numbers -----------------------------------------------------------------------------

def decode(path: Path, channels: int):
    """A sound file's samples at 48 kHz: [samples, channels]."""
    import numpy as np

    run = subprocess.run([media.ffmpeg_exe(), "-hide_banner", "-loglevel", "error", "-i", str(path), "-f", "f32le", "-ac", str(channels),
                          "-ar", str(RATE), "-"], capture_output=True, timeout=120)
    if run.returncode or not run.stdout:
        raise EditError(f"couldn't read {Path(path).name}: {run.stderr.decode('utf-8', 'replace')[-300:]}")
    return np.frombuffer(run.stdout, dtype=np.float32).reshape(-1, channels).copy()


def write_wav(samples, out: Path) -> Path:
    """Samples [n, 2] as a 32-bit WAV (no peak is cut off before the master)."""
    out.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run([media.ffmpeg_exe(), "-y", "-hide_banner", "-loglevel", "error", "-f", "f32le", "-ac", "2", "-ar", str(RATE), "-i", "-",
                    "-c:a", "pcm_f32le", str(out)], input=samples.astype("<f4").tobytes(), check=True, capture_output=True, timeout=120)
    return out


def loudness(path: Path) -> dict:
    """{"lufs", "true_peak"} of a sound or a video (EBU R128)."""
    said = subprocess.run([media.ffmpeg_exe(), "-hide_banner", "-nostats", "-i", str(path), "-vn", "-af", "ebur128=peak=true", "-f", "null", "-"],
                          capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180).stderr
    said = said[said.rfind("Summary:"):]
    whole = re.search(r"I:\s+(-?[\d.]+) LUFS", said)
    peak = re.search(r"True peak:\s+Peak:\s+(-?[\d.]+) dBFS", said)
    if not whole:
        raise EditError(f"couldn't measure how loud {Path(path).name} is")
    return {"lufs": float(whole.group(1)), "true_peak": float(peak.group(1)) if peak else -99.0}


def master(mix: Path, out: Path) -> dict:
    """The mix at -14 LUFS with its true peak under -1 dBTP: a gain, then a limiter (at 4x the rate, so peaks between two
    samples are caught), measured and put right until it's within 0.2 LU."""
    gain, got = LOUDNESS - loudness(mix)["lufs"], {}
    for _ in range(5):
        subprocess.run([media.ffmpeg_exe(), "-y", "-hide_banner", "-loglevel", "error", "-i", str(mix), "-af",
                        f"aresample=192000,volume={gain:.2f}dB,alimiter=limit=0.79:attack=4:release=60:level=false,aresample={RATE}",
                        "-ac", "2", "-c:a", "pcm_s16le", str(out)], check=True, capture_output=True, timeout=180)
        got = loudness(out)
        if abs(got["lufs"] - LOUDNESS) <= 0.2:
            break
        gain += LOUDNESS - got["lufs"]
    return got


def _level(samples) -> float:
    """How loud the loudest 50 ms are (RMS)."""
    import numpy as np

    size = RATE // 20
    mono = samples if samples.ndim == 1 else samples.mean(axis=1)
    if len(mono) < size:
        mono = np.pad(mono, (0, size - len(mono)))
    sums = np.cumsum(np.concatenate([[0.0], mono.astype(np.float64) ** 2]))
    return float(np.sqrt(max((sums[size:] - sums[:-size]).max() / size, 0)))


def _usual_level(voice) -> float:
    """How loud he is when he talks: the 90th percentile of his 50 ms steps."""
    import numpy as np

    size = RATE // 20
    steps = voice[: len(voice) // size * size].reshape(-1, size)
    return float(np.percentile(np.sqrt((steps.astype(np.float64) ** 2).mean(axis=1)), 90)) or 1e-3


def db(x: float) -> float:
    return 10 ** (x / 20)


# --- what sounds when --------------------------------------------------------------------------------

def sections(script: dict, words: list[dict]) -> list[dict]:
    """Where each section of the story begins: [{"section", "word", "start"}] (a reading's lines are the script's)."""
    out = []
    for w in words:
        lines = script["lines"]
        name = lines[w["line"]]["section"] if w["line"] < len(lines) else lines[-1]["section"]
        if not out or out[-1]["section"] != name:
            out.append({"section": name, "word": w["i"], "start": w["start"]})
    return out


def breath(script: dict, words: list[dict]) -> tuple[float, float] | None:
    """The silence before the twist: (from, to) in seconds, or None when there's none to speak of."""
    twist = next((s for s in sections(script, words) if s["section"] == "twist"), None)
    if not twist or not twist["word"]:
        return None
    last = words[twist["word"] - 1]
    quiet = last["end"], twist["start"]
    return quiet if quiet[1] - quiet[0] >= BREATH else None


def moments(shots: list[dict]) -> list[dict]:
    """Every moment of the drawn shots, where the engine says it fires: [{"shot", "look", "scene", "beat", "frame"}]
    (frames of the whole video; scene: which of the look's scenes, when it has any)."""
    out = []
    for s in shots:
        with open(s["plan"], encoding="utf-8") as f:
            made = json.load(f)
        for name, frame in (made.get("beats") or {}).items():
            out.append({"shot": s["id"], "look": s["look"], "scene": s.get("scene"), "beat": name, "frame": s["start"] + int(frame)})
    return out


@lru_cache(maxsize=1)
def cards() -> dict:
    """What each look shows, takes and sounds like (config/looks.yaml)."""
    with open(LOOKS, encoding="utf-8") as f:
        return yaml.safe_load(f)["looks"]


def sound_of(m: dict) -> str | None:
    """The effect that goes with a moment: its look's card says which, scene by scene where the look has scenes."""
    card = cards()[m["look"]]
    if m.get("scene"):
        return (card.get("scenes") or {}).get(m["scene"], {}).get(m["beat"])
    return card["beats"].get(m["beat"], {}).get("sound")


def cues(shots: list[dict], script: dict, words: list[dict]) -> list[dict]:
    """Every effect of the Short: [{"kind", "at": seconds, "gain": dB, "why"}], in order."""
    out = []
    for m in moments(shots):
        kind = sound_of(m)
        if kind:
            out.append({"kind": kind, "at": m["frame"] / FPS, "gain": LEVEL[kind], "why": f"{m['shot']} {m['beat']}"})
    cuts = [s["start"] / FPS for s in shots[1:]]
    quiet = breath(script, words)
    for s in sections(script, words)[1:]:
        cut = min(cuts, key=lambda c: abs(c - s["start"]), default=None)
        if s["section"] == "twist":
            if quiet:
                out.append({"kind": "riser", "at": quiet[0], "gain": LEVEL["riser"], "why": "up to the breath"})
            out.append({"kind": "impact", "at": s["start"], "gain": LEVEL["impact"], "why": "the twist"})
        elif cut is not None and abs(cut - s["start"]) <= 0.3:
            out.append({"kind": "whoosh", "at": cut, "gain": LEVEL["whoosh"] - 3, "why": f"the {s['section']} begins"})
    out.sort(key=lambda c: c["at"])
    kept: list[dict] = []
    for c in out:
        if kept and c["at"] - kept[-1]["at"] < APART and "riser" not in (c["kind"], kept[-1]["kind"]):
            if c["gain"] > kept[-1]["gain"]:
                kept[-1] = c
            continue
        kept.append(c)
    return [{**c, "at": round(c["at"], 3), "take": n % 3} for n, c in enumerate(kept)]


def music_line(script: dict, words: list[dict], total: float, voice_end: float) -> list[tuple[float, float]]:
    """How loud the music is over the Short, in dB about its usual level: [(seconds, dB)]. It grows through the cascade,
    stops for the breath, comes back with the twist and ends with the picture."""
    at = {s["section"]: s["start"] for s in sections(script, words)}
    twist = at.get("twist", at.get("closer", voice_end))
    quiet = breath(script, words)
    line = [(0.0, 0.0), (at.get("cascade", twist * 0.4), 0.0), (max(quiet[0] if quiet else twist, 0.1) - 0.02, 3.0)]
    if quiet:
        line += [(quiet[0] + 0.10, -40.0), (twist - 0.02, -40.0)]
    line += [(twist + 0.03, 3.0), (max(voice_end, twist + 0.1), 1.5), (max(total - 0.7, voice_end + 0.05), 1.5), (total, -40.0)]
    out: list[tuple[float, float]] = []
    for t, level in line:
        if not out or t > out[-1][0]:
            out.append((t, level))
    return out


# --- the mix -------------------------------------------------------------------------------------------

def mix(voice_wav: Path, effects: list[dict], music: Path | None, line: list[tuple[float, float]], total: float, out: Path, volume: float = 1.0) -> Path:
    """The host, the effects and the music together, before the master."""
    import numpy as np

    n = int(round(total * RATE))
    voice = decode(voice_wav, 1)[:, 0]
    voice = np.pad(voice, (0, max(0, n - len(voice))))[:n]
    his, sound = _usual_level(voice), np.repeat(voice[:, None], 2, axis=1).astype(np.float64)
    for c in effects:
        made, beat = sfx.sound(c["kind"], c.get("take", 0))
        made = made * min(his * db(c["gain"]) / max(_level(made), 1e-6), 0.7 / max(float(np.abs(made).max()), 1e-6))
        start = int(round((c["at"] - beat) * RATE))
        made, start = (made[-start:], 0) if start < 0 else (made, start)
        made = made[: max(0, n - start)]
        sound[start:start + len(made)] += made[:, None]
    if music and volume > 0:
        track = decode(music, 2)
        while len(track) < n:
            track = np.concatenate([track, track])
        track = track[:n].astype(np.float64)
        usual = loudness(voice_wav)["lufs"] + MUSIC - loudness(music)["lufs"]
        t = np.arange(n) / RATE
        shape = np.interp(t, [p[0] for p in line], [p[1] for p in line]) + usual
        track *= (10 ** (shape / 20) * _ducked(voice, his) * volume * np.minimum(t / 0.05, 1))[:, None]
        sound += track
    return write_wav(sound, out)


def _ducked(voice, his: float):
    """The music's gain while he talks (down within a tenth of a second, back up over half a second), per sample."""
    import numpy as np

    step = RATE // 200  # 5 ms
    steps = np.abs(voice[: len(voice) // step * step]).reshape(-1, step).max(axis=1)
    low, gain, out = db(DUCK), 1.0, np.empty(len(steps) + 1)
    for k, loud in enumerate(steps > his * 0.12):
        gain += ((low if loud else 1.0) - gain) * (0.12 if loud else 0.012)
        out[k] = gain
    out[-1] = gain
    return np.interp(np.arange(len(voice)), np.arange(len(out)) * step, out)


# --- the finished Short ------------------------------------------------------------------------------------

def timing(shots: list[dict], plan: dict, words: list[dict]) -> list[dict]:
    """Every moment beside the word it was planned on: [{"shot", "beat", "word", "said", "shown", "off"}] (seconds)."""
    planned = {(s["id"], name): i for s in plan["shots"] for name, i in s["beats"].items()}
    out = []
    for m in moments(shots):
        i = planned.get((m["shot"], m["beat"]))
        if i is not None:
            out.append({"shot": m["shot"], "beat": m["beat"], "word": words[i]["text"], "said": round(words[i]["start"], 3),
                        "shown": round(m["frame"] / FPS, 3), "off": round(m["frame"] / FPS - words[i]["start"], 3)})
    return out


def assemble(short: dict, plan: dict, drawn: dict, reading: dict, out: Path, music: str | None = None, progress=print) -> dict:
    """The finished Short at `out`. `short`: its lines and mood. `music`: a track's file name (a Short that's put together
    again keeps its own), or None for one of its mood. Returns {"video", "seconds", "music", "credit", "sounds"}."""
    shots, words = drawn["shots"], timeline.words_of(reading)
    total = shots[-1]["end"] / FPS
    if total > LONGEST + 0.05:
        raise EditError(f"the Short would last {total:.1f} s (at most {LONGEST:.0f}): he has to say less")
    track = next((t for t in media.music_tracks() if t.name == music), None) or media.pick_music(short.get("mood"))
    work = out.parent / "edit"
    work.mkdir(parents=True, exist_ok=True)
    progress("Laying the sound: the host, the effects, the music")
    effects = cues(shots, short, words)
    volume = float((load_config().get("music") or {}).get("volume", 1.0))
    mixed = mix(Path(reading["wav"]), effects, track, music_line(short, words, total, float(reading["seconds"])), total, work / "mix.wav", volume)
    master(mixed, work / "master.wav")
    progress("Joining the shots")
    silent = motion.join([Path(s["video"]) for s in shots], work / "picture.mp4")
    part = work / "short.mp4"
    motion.with_sound(silent, work / "master.wav", part, seconds=total)
    part.replace(out)
    for name in ("mix.wav", "picture.mp4"):  # (big, and made again in seconds)
        (work / name).unlink(missing_ok=True)
    return {"video": str(out), "seconds": round(total, 2), "music": track.name if track else None,
            "credit": media.music_credit(track.name if track else None), "sounds": effects}
