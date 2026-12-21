"""
The gate: nothing is stored for posting before a Short passes all of this (tools/post/shelf.py asks for the passed check of
exactly this file). You don't watch the Shorts first, so it has to catch what a viewer would.

  facts     every quote is in its source, every number said comes from a quote or a calculation code can redo, a guess is
            said as a guess (tools/make/facts.py, tools/make/script.py)
  voice     every word of the script is heard, none twice and none more; no silence that isn't the script's; no click, no
            hole in the middle of a word; it's his voice (tools/make/voiceprint.py)
  sync      every moment within SYNC of its word
  picture   nothing black, nothing standing still that shouldn't, no word outside the safe area or cut off (the engine's
            own log of every text), and every shot looked at by Claude in this very file (`python tools/make/make_short.py look`)
  sound     -14 LUFS (within 1), its true peak under -1 dBTP
  file      at most 60 seconds, 1080x1920, 30 fps; a title, a description with its sources and the music's credit

On 2026-12-20 a Short went out of the edit with a silence of 0.87 s in the middle of a sentence: the words had all been
checked, the silences hadn't.

Usage (tools/make/make_short.py check calls it):
    python tools/make/checks.py .tmp/shorts/earth-second
"""

import argparse
import difflib
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # tools/: common.py there finds the rest

import common  # noqa: E402,F401
import facts  # noqa: E402
import instagram  # noqa: E402
import media  # noqa: E402
import narration  # noqa: E402
import script  # noqa: E402
import shelf  # noqa: E402
import timeline  # noqa: E402
import voiceprint  # noqa: E402

LONGEST, SIZE, FPS = 60.0, (1080, 1920), 30
LOUDNESS, LOUD_BY, PEAK = -14.0, 1.0, -1.0
SYNC = 0.25               # seconds a moment may be from its word
SILENCE = 0.45            # seconds nobody may stay quiet in the middle of a line
PLANNED_BY = 0.15         # ... and how much longer than the script's a pause between two lines may be
CLICK = 20.0              # how far a jump in the sound may stand out from the 5 ms on both sides of it (his own stay under 15)
CLICK_LOUD = 0.05         # ... of those at least this big (full scale: 1)
HOLE = 0.010              # seconds of digital nothing in the middle of a word
DARK = "blackdetect=d=0.1:pic_th=0.998:pix_th=0.10"  # (all of it: a dark look with thin bright lines is not a black picture)
STILL = "freezedetect=n=-60dB:d=2.5"  # nothing at all moves for this long
LAST_HOLD = 1.4           # seconds the end may stand still
SAFE = (60, 120, 1020, 1500)  # x0, y0, x1, y1: what YouTube's and Instagram's own buttons and titles leave free
HEAR_RATE = 16_000
DRAWN_FROM = ("voice.json", "plan.json")                 # what the shots are made from
MADE_FROM = ("short.json", "voice.wav", "drawn.json")     # ... and the finished video


# --- the voice ---------------------------------------------------------------------------------------

def silences(pcm, reading: dict, lines: list[dict]) -> list[str]:
    """The silences that aren't the script's."""
    out, spoken = [], reading["lines"]
    edges = [(a["end"], b["start"], line.get("pause") or narration.LINE_GAP) for a, b, line in zip(spoken, spoken[1:], lines[1:])]
    end = spoken[-1]["end"]
    for a, b in narration.rests(narration._levels(pcm)):
        if a <= 0.02:
            if b > 0.3:
                out.append(f"he starts only after {b:.2f} s")
            continue
        if b >= end - 0.05:
            continue  # (after his last word)
        between = next((gap for x, y, gap in edges if a < y + 0.05 and b > x - 0.05), None)
        limit = max(SILENCE, between + PLANNED_BY) if between else SILENCE
        if b - a > limit:
            out.append(f"{b - a:.2f} s of silence at {a:.1f} s" + (f" (the script's pause there is {between:.2f} s)" if between else ", in the middle of a line"))
    return out


def clicks(samples, rate: int) -> list[float]:
    """Where the sound jumps in a way no voice does (seconds): half a millisecond far over the 5 ms before and after."""
    import numpy as np

    jump, n = np.abs(np.diff(samples, 2)), int(0.0005 * rate)
    peak = jump[:len(jump) // n * n].reshape(-1, n).max(axis=1)
    out = []
    for i in np.nonzero(peak > CLICK_LOUD)[0]:
        if 11 <= i < len(peak) - 12:
            around = max(np.sort(peak[i - 11:i - 1])[-3], np.sort(peak[i + 2:i + 12])[-3])
            if peak[i] > CLICK * (around + 1e-3) and (not out or i * 0.0005 - out[-1] > 0.02):
                out.append(round(float(i) * 0.0005, 2))
    return out


def holes(samples, rate: int) -> list[float]:
    """Where the sound drops to nothing in the middle of a word and comes straight back (seconds)."""
    import numpy as np

    quiet, near = np.abs(samples) < 1.5 / 32768, int(0.012 * rate)
    usual = float(np.percentile(np.abs(samples), 95))
    out = []
    for a, b in narration._runs(quiet):
        if HOLE * rate <= b - a <= 0.12 * rate and a > near and b + near < len(samples):
            sides = np.abs(samples[a - near:a]).max(), np.abs(samples[b:b + near]).max()
            if min(sides) > 0.06 * usual:  # (in his own pauses both sides stay under 0.02)
                out.append(round(a / rate, 2))
    return out


def _tokens(words: str) -> list[str]:
    return narration.tokens(words)


def missed(line: str, heard: str) -> tuple[list[str], list[str]]:
    """The words of a line that weren't heard, and those heard that aren't in it (a word heard as one that looks like it is
    his: whisper spells as it likes)."""
    want, got = _tokens(line), _tokens(heard)
    lost, more = [], []
    for kind, a, b, c, d in difflib.SequenceMatcher(a=want, b=got, autojunk=False).get_opcodes():
        if kind == "equal":
            continue
        x, y = want[a:b], got[c:d]
        if x and y and difflib.SequenceMatcher(None, "".join(x), "".join(y)).ratio() >= 0.5:
            continue
        lost, more = lost + x, more + y
    return lost, more


def _as_16k(data: bytes):
    """A sound's (or a video's) samples as whisper hears them: 16 kHz, mono, -1 to 1."""
    import numpy as np

    return np.frombuffer(narration._ffmpeg_pcm(data, HEAR_RATE), dtype=np.int16).astype(np.float32) / 32768


def words(samples, reading: dict, lines: list[dict]) -> list[str]:
    """The words missing, repeated or added, line by line. `samples`: 16 kHz. A line that seems wrong is heard once more by
    itself, a little wider: only what both hearings miss counts."""
    whole = narration.hear_samples(samples)
    timed, out = reading["lines"], []
    for k, (line, t) in enumerate(zip(lines, timed)):
        before = timed[k - 1]["end"] if k else 0.0
        after = timed[k + 1]["start"] if k + 1 < len(timed) else t["end"] + 1.0
        a, b = (before + t["start"]) / 2, (t["end"] + after) / 2
        first = missed(line["text"], " ".join(w for s, e, w in whole if a <= (s + e) / 2 < b))
        if not any(first):
            continue
        again = missed(line["text"], " ".join(w for _, _, w in narration.hear_samples(samples[int(a * HEAR_RATE):int(b * HEAR_RATE)])))
        lost, more = [w for w in first[0] if w in again[0]], [w for w in first[1] if w in again[1]]
        if lost:
            out.append(f"line {k + 1}: \"{' '.join(lost)}\" isn't heard")
        if more:
            out.append(f"line {k + 1}: \"{' '.join(more)}\" is heard, but isn't in the script")
    return out


def voice(wav: Path, reading: dict, lines: list[dict]) -> list[str]:
    """What's wrong with his reading, before any music. `lines`: script.to_read()."""
    import numpy as np

    data = wav.read_bytes()
    pcm = narration._pcm(data)
    floats = pcm.astype(np.float32) / 32768
    out = silences(pcm, reading, lines)
    out += [f"a click at {t:.2f} s" for t in clicks(floats, narration.SAMPLE_RATE)]
    out += [f"the sound drops out at {t:.2f} s" for t in holes(floats, narration.SAMPLE_RATE)]
    out += words(_as_16k(data), reading, lines)
    his = narration.his_voice(make=False)
    if his and not (like := voiceprint.compare(voiceprint.measure(wav), his))["his"]:
        out.append(f"it doesn't sound like him: {like['why']}")
    return out


# --- the finished video ----------------------------------------------------------------------------------

def probe(video: Path) -> dict:
    """The file in one pass: its size, length, frames, loudness and peak, and where it's black or stands still."""
    said = subprocess.run([media.ffmpeg_exe(), "-hide_banner", "-nostats", "-i", str(video), "-vf", f"{DARK},{STILL}", "-af", "ebur128=peak=true",
                           "-f", "null", "-"], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=600).stderr
    size, fps = re.search(r"Video: .*?, (\d{3,4})x(\d{3,4})", said), re.search(r"([\d.]+) fps", said)
    length, summary = re.search(r"Duration: (\d+):(\d+):([\d.]+)", said), said[said.rfind("Summary:"):]
    loud, peak = re.search(r"I:\s+(-?[\d.]+) LUFS", summary), re.search(r"Peak:\s+(-?[\d.]+|-inf) dBFS", summary)
    seconds = int(length[1]) * 3600 + int(length[2]) * 60 + float(length[3]) if length else 0.0
    starts, ends = re.findall(r"freeze_start: ([\d.]+)", said), re.findall(r"freeze_end: ([\d.]+)", said)
    return {"size": (int(size[1]), int(size[2])) if size else None, "fps": float(fps[1]) if fps else 0.0,
            "colours": (re.search(r"Video: .*?(yuvj?4\d\dp\w*\([^)]*\))", said) or ["", ""])[1], "seconds": round(seconds, 2),
            "lufs": float(loud[1]) if loud else None, "peak": float(peak[1]) if peak and peak[1] != "-inf" else -99.0,
            "sound": bool(re.search(r"Stream #\d+:\d+.*Audio:", said)),
            "dark": [(float(a), float(b)) for a, b in re.findall(r"black_start:([\d.]+) black_end:([\d.]+)", said)],
            "still": [(float(a), float(ends[k]) if k < len(ends) else seconds) for k, a in enumerate(starts)]}


def sound_and_file(found: dict) -> list[str]:
    out = []
    if found["seconds"] > LONGEST + 0.05:
        out.append(f"it lasts {found['seconds']:.1f} s (at most {LONGEST:.0f})")
    if found["size"] != SIZE or abs(found["fps"] - FPS) > 0.05:
        out.append(f"it's {found['size']} at {found['fps']:g} frames a second, not {SIZE[0]}x{SIZE[1]} at {FPS}")
    if not found["colours"].startswith("yuv420p(tv, bt709"):  # (anything else and Instagram shifts the contrast)
        out.append(f"its colours are {found['colours'] or 'unknown'}, not standard HD (yuv420p, tv, bt709)")
    if not found["sound"] or found["lufs"] is None:
        return out + ["it has no sound"]
    if abs(found["lufs"] - LOUDNESS) > LOUD_BY:
        out.append(f"it's at {found['lufs']} LUFS, not {LOUDNESS:.0f}")
    if found["peak"] > PEAK:
        out.append(f"its true peak is {found['peak']} dBTP (at most {PEAK:.0f})")
    return out


def picture(found: dict) -> list[str]:
    out = [f"the picture is black at {a:.1f}-{b:.1f} s" for a, b in found["dark"]]
    for a, b in found["still"]:
        if b < found["seconds"] - 0.1 or b - a > LAST_HOLD + 2.5:
            out.append(f"nothing moves at {a:.1f}-{b:.1f} s")
    return out


def on_screen(shots: list[dict]) -> list[str]:
    """What the engine's own log says about every shot: what it found wrong, and any text outside the safe area."""
    out = []
    for s in shots:
        made = json.loads(Path(s["plan"]).read_text(encoding="utf-8"))
        out += [f"shot {s['id']}: {p}" for p in made.get("problems") or []]
        for t in made.get("texts") or []:
            x0, y0, x1, y1 = t["box"]
            if x0 < SAFE[0] or y0 < SAFE[1] or x1 > SAFE[2] or y1 > SAFE[3]:
                out.append(f"shot {s['id']}: \"{t['text'][:40]}\" sits outside the safe area ({x0:.0f},{y0:.0f} to {x1:.0f},{y1:.0f})")
    return out


def sync(moments: list[dict]) -> list[str]:
    """`moments`: edit.timing()."""
    return [f"shot {m['shot']}: {m['beat']} comes {abs(m['off']):.2f} s {'after' if m['off'] > 0 else 'before'} \"{m['word']}\"" for m in moments
            if abs(m["off"]) > SYNC]


def looked_at(folder: Path, sha: str, shots: list[dict]) -> list[str]:
    """Whether Claude looked at every shot of exactly this file and found nothing wrong."""
    try:
        seen = json.loads((folder / "looked.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return ["nobody has looked at its shots yet (python tools/make/make_short.py look)"]
    if seen.get("sha256") != sha:
        return ["it changed after its shots were looked at: look again"]
    left = [s["id"] for s in shots if s["id"] not in (seen.get("fine") or [])]
    return ([f"shots not looked at: {', '.join(left)}"] if left else []) + [f"shot {k}: {v}" for k, v in (seen.get("wrong") or {}).items()]


def stamp(folder: Path, *names: str) -> str:
    """What these files of a Short hold now, as one number: what was made from them can tell whether they changed since."""
    return hashlib.sha256(b"".join(hashlib.sha256((folder / name).read_bytes()).digest() for name in names)).hexdigest()


def stale(folder: Path, drawn: dict, made: dict) -> list[str]:
    """Whether something changed after what was made from it."""
    out = [] if drawn.get("of") == stamp(folder, *DRAWN_FROM) else ["the plan or the voice changed after the shots were drawn: draw again"]
    return out + ([] if made.get("of") == stamp(folder, *MADE_FROM) else ["something changed after the video was put together: edit again"])


# --- all of it ----------------------------------------------------------------------------------------------

def gate(folder: Path, online: bool = True) -> dict:
    """Everything, for a Short's folder as tools/make/make_short.py leaves it: {"passed", "problems": {part: [...]}, "sha256",
    "reel_sha256", "measured"}. `online`: look the quotes up at their sources too (a passed one is kept with the folder)."""
    import edit

    folder = Path(folder)
    short, reading, drawn, plan, made = (json.loads((folder / f"{name}.json").read_text(encoding="utf-8"))
                                         for name in ("short", "voice", "drawn", "timed", "edit"))
    full = facts.with_results(short)
    lines, video = script.to_read(script.lines_of(short)), folder / shelf.FILES["video"]
    sha, found = shelf.sha256(video), probe(video)
    spoken = timeline.words_of(reading)
    problems = {
        "facts": facts.problems(short) + script.problems(full) + (quotes(folder, short) if online else []),
        "voice": voice(folder / "voice.wav", reading, lines) + _in_the_mix(video, reading, lines),
        "sync": sync(edit.timing(drawn["shots"], plan, spoken)),
        "picture": picture(found) + on_screen(drawn["shots"]) + looked_at(folder, sha, drawn["shots"]),
        "sound": sound_and_file(found),
        "file": stale(folder, drawn, made) + _texts(short, made) + _covers(folder),
    }
    if reading.get("said") != [line["text"] for line in lines]:
        problems["voice"].insert(0, "he read an earlier version of the script")
    return {"passed": not any(problems.values()), "problems": {k: v for k, v in problems.items() if v}, "sha256": sha,
            "reel_sha256": shelf.sha256(folder / shelf.FILES["reel"]),
            "measured": {k: found[k] for k in ("seconds", "lufs", "peak")}}


def quotes(folder: Path, short: dict) -> list[str]:
    """facts.quote_problems(), once for each version of the facts."""
    kept, now = folder / "quotes.json", json.dumps([short.get("sources"), short.get("facts")], sort_keys=True, ensure_ascii=False)
    try:
        if json.loads(kept.read_text(encoding="utf-8")).get("passed") == now:
            return []
    except (OSError, ValueError):
        pass
    problems = facts.quote_problems(short)
    if not problems:
        kept.write_text(json.dumps({"passed": now}, ensure_ascii=False), encoding="utf-8")
    return problems


def _in_the_mix(video: Path, reading: dict, lines: list[dict]) -> list[str]:
    """Whether every line still comes through with the music and the effects."""
    samples = _as_16k(video.read_bytes())
    out = []
    for k, (line, t) in enumerate(zip(lines, reading["lines"])):
        a, b = max(0.0, t["start"] - 0.2), t["end"] + 0.25
        heard = " ".join(w for _, _, w in narration.hear_samples(samples[int(a * HEAR_RATE):int(b * HEAR_RATE)]))
        want, got = _tokens(line["text"]), _tokens(heard)
        clear = difflib.SequenceMatcher(a=want, b=got, autojunk=False).ratio()
        if clear < 0.7:
            out.append(f"line {k + 1} is hard to make out in the mix ({clear:.0%} heard)")
    return out


def _texts(short: dict, made: dict) -> list[str]:
    out = []
    for name, most in (("title", 100), ("description", 4900), ("caption", instagram.CAPTION_CHARS)):
        text = made.get(name) if name != "title" else short.get("title")
        size = len(text.encode("utf-8")) if text and name == "description" else len(text or "")  # (YouTube counts its bytes)
        if not text or size > most:
            out.append(f"its {name} is {'missing' if not text else f'{size} characters long (at most {most})'}")
    if made.get("music") and "Music:" not in (made.get("description") or ""):
        out.append("the music's credit is missing")
    if short.get("facts") and "Sources:" not in (made.get("description") or ""):
        out.append("the description doesn't name its sources")
    if any(re.search(r"casestudy|paws|giggles", str(x), re.I) for x in (made.get("description"), made.get("caption"), short.get("tags"))):
        out.append("an old name or hashtag is in its texts")
    return out


def _covers(folder: Path) -> list[str]:
    from PIL import Image

    out = []
    for kind, size in (("cover", (1080, 1920)), ("wide", (1280, 720))):
        file = folder / shelf.FILES[kind]
        if not file.exists():
            out.append(f"{file.name} is missing")
            continue
        with Image.open(file) as image:
            if image.size != size or file.stat().st_size > 2 * 1024 * 1024:
                out.append(f"{file.name} is {image.size[0]}x{image.size[1]}, {file.stat().st_size // 1024} KB (it must be {size[0]}x{size[1]}, under 2 MB)")
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.strip().splitlines()[0])
    parser.add_argument("folder", type=Path)
    args = parser.parse_args()
    result = gate(args.folder)
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
