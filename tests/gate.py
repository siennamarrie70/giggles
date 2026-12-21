"""The gate on planted faults: every one must be caught, and the good Earth Short must pass.
gate.py <part> (voice1 | voice2 | picture | words | good | glitchy); the parts run side by side."""
import copy
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIX = ROOT / "tests" / "fixtures"
os.chdir(ROOT)
sys.path[:0] = [str(ROOT / "tools"), str(ROOT)]
import common  # noqa: E402,F401  (loads .env: the live database is removed right after)
for k in ("DATABASE_URL", "NEON_DATABASE_URL"):
    os.environ.pop(k, None)
import numpy as np  # noqa: E402
import checks  # noqa: E402
import edit  # noqa: E402
import facts  # noqa: E402
import narration  # noqa: E402
import script  # noqa: E402
import media  # noqa: E402
import timeline  # noqa: E402

GOOD = ROOT / ".tmp/shorts/earth-second"
WORK = Path(tempfile.mkdtemp(prefix="gate-"))
RATE = narration.SAMPLE_RATE
ok = bad = 0


def expect(name, problems, *needles, none=False):
    global ok, bad
    said = " | ".join(problems) if isinstance(problems, list) else json.dumps(problems, ensure_ascii=False)
    right = not problems if none else any(n.lower() in said.lower() for n in needles)
    ok, bad = ok + right, bad + (not right)
    print(f"{'ok  ' if right else 'FAIL'} {name}: {said[:230] or 'nothing wrong'}", flush=True)


def load(folder=GOOD):
    short = json.loads((folder / "short.json").read_text(encoding="utf-8"))
    reading = json.loads((folder / "voice.json").read_text(encoding="utf-8"))
    return short, reading, script.to_read(script.lines_of(short))


def pcm():
    return narration._pcm((GOOD / "voice.wav").read_bytes()).astype(np.float64)


def saved(samples, name):
    out = WORK / f"{name}.wav"
    out.write_bytes(narration._wav_bytes(np.clip(samples, -32768, 32767)))
    return out


def shifted(reading, at, by):
    r = copy.deepcopy(reading)
    for line in r["lines"]:
        line["words"] = [[t + by if t >= at else t, w] for t, w in line["words"]]
        line["start"] += by if line["start"] >= at else 0
        line["end"] += by if line["end"] >= at else 0
    r["seconds"] += by
    return r


def word(reading, i):
    return timeline.words_of(reading)[i]


def voice1():
    _, reading, lines = load()
    n = 1 + max(i for i, line in enumerate(reading["lines"]) if line["end"] < 28.5)  # (the first lines: heard in half the time)
    reading, lines = {**reading, "lines": reading["lines"][:n], "seconds": reading["lines"][n - 1]["end"] + 0.2}, lines[:n]
    x = pcm()[:int(reading["seconds"] * RATE)]
    w = word(reading, 63)                                   # "supersonic", in the middle of line 6
    at = int(w["start"] * RATE)
    gap = saved(np.concatenate([x[:at], np.random.default_rng(1).normal(0, 6, int(0.9 * RATE)), x[at:]]), "hole")
    expect("a silence of 0.9 s in the middle of a line", checks.voice(gap, shifted(reading, w["start"], 0.9), lines), "s of silence at", )
    b = int(w["end"] * RATE)
    cut = saved(np.concatenate([x[:at], x[b:]]), "missing")
    expect('the word "supersonic" cut out', checks.voice(cut, shifted(reading, w["end"], -(w["end"] - w["start"])), lines), "supersonic")
    twice = saved(np.concatenate([x[:b], x[at:b], x[b:]]), "twice")
    expect('the word "supersonic" said twice', checks.voice(twice, shifted(reading, w["end"], w["end"] - w["start"]), lines), '"supersonic" is heard')


def voice2():
    _, reading, lines = load()
    x = pcm()
    spots = [word(reading, i) for i in (14, 52, 81, 118)]
    y = x.copy()
    for s in spots:
        k = int((s["start"] + s["end"]) / 2 * RATE)
        y[k:k + 3] += np.array([0.35, -0.35, 0.2]) * 32768
    found = checks.clicks(y.astype(np.float32) / 32768, RATE)
    hit = sum(any(abs(t - (s["start"] + s["end"]) / 2) < 0.03 for t in found) for s in spots)
    expect(f"4 clicks inside words ({hit} of 4 found)", [f"a click at {t}" for t in found] if hit == 4 else [], "a click")
    y = x.copy()
    w = word(reading, 63)
    k = int(w["start"] * RATE) + int(np.abs(x[int(w["start"] * RATE):int(w["end"] * RATE)]).argmax())  # (where he's loudest in "supersonic")
    y[k:k + int(0.02 * RATE)] = 0
    expect("20 ms of nothing inside a word", [f"drops out at {t}" for t in checks.holes(y.astype(np.float32) / 32768, RATE)], "drops out")
    other = WORK / "another.wav"
    _ff("-i", str(FIX / "another-voice.flac"), str(other))
    his = checks.voiceprint.compare(checks.voiceprint.measure(other), narration.his_voice(make=False))
    expect("another voice (Algieba, the old narrator)", [] if his["his"] else [f"it doesn't sound like him: {his['why']}"], "doesn't sound like him")
    expect("his own reading, untouched", checks.voice(GOOD / "voice.wav", reading, lines), none=True)


def _ff(*args):
    subprocess.run([media.ffmpeg_exe(), "-y", "-v", "error", *args], check=True, capture_output=True, timeout=240)


def picture():
    from concurrent.futures import ThreadPoolExecutor
    good, drawn = GOOD / "short.mp4", json.loads((GOOD / "drawn.json").read_text(encoding="utf-8"))
    fast = ["-c:v", "libx264", "-preset", "ultrafast", "-crf", "30"]
    ways = {
        "black": ["-i", str(good), "-vf", "drawbox=c=black:t=fill:enable='between(t,20,20.2)'", *fast, "-c:a", "copy"],
        "frozen": ["-i", str(good), "-vf", "loop=loop=120:size=1:start=600,setpts=N/30/TB", "-t", "57", *fast, "-c:a", "copy"],
        "long": ["-i", str(good), "-vf", "tpad=stop_mode=clone:stop_duration=6", "-af", "apad=pad_dur=6", "-t", "61", *fast],
        "quiet": ["-i", str(good), "-c:v", "copy", "-af", "volume=-5dB"],
        "loud": ["-i", str(good), "-c:v", "copy", "-af", "volume=3dB"],
        "small": ["-i", str(good), "-vf", "scale=720:1280", *fast, "-c:a", "copy"],
    }
    def made(name):
        out = WORK / f"{name}.mp4"
        _ff(*ways[name], str(out))
        return name, checks.probe(out)
    with ThreadPoolExecutor(3) as pool:
        found = dict(pool.map(made, ways))
    expect("0.2 s of black at 20 s", checks.picture(found["black"]), "black at 20")
    expect("4 s of a still picture", checks.picture(found["frozen"]), "nothing moves")
    expect("61 seconds", checks.sound_and_file(found["long"]), "it lasts 61")
    expect("5 dB too quiet", checks.sound_and_file(found["quiet"]), "LUFS")
    expect("3 dB too loud", checks.sound_and_file(found["loud"]), "LUFS")
    expect("720x1280", checks.sound_and_file(found["small"]), "720")
    shot = copy.deepcopy(drawn["shots"][3])
    log = json.loads(Path(shot["plan"]).read_text(encoding="utf-8"))
    log["texts"] = [*(log.get("texts") or []), {"text": "Too far right", "box": [900, 700, 1064, 760]}]
    shot["plan"] = str(WORK / "outside.json")
    Path(shot["plan"]).write_text(json.dumps(log), encoding="utf-8")
    expect("a label past the safe area", checks.on_screen([shot]), "outside the safe area")
    reading = json.loads((GOOD / "voice.json").read_text(encoding="utf-8"))
    timed = json.loads((GOOD / "timed.json").read_text(encoding="utf-8"))
    first = next(iter(log["beats"]))
    log["beats"][first] += 15
    Path(shot["plan"]).write_text(json.dumps(log), encoding="utf-8")
    expect("a moment half a second late", checks.sync(edit.timing([shot], timed, timeline.words_of(reading))), "s after")


def words():
    short = load()[0]
    def tried(change):
        s = copy.deepcopy(short)
        change(s)
        return facts.problems(s) + script.problems(facts.with_results(s))
    def line(s, k, a, b):
        assert a in s["lines"][k]["text"], (a, s["lines"][k]["text"])
        s["lines"][k]["text"] = s["lines"][k]["text"].replace(a, b)
    expect("a number no source gives (465 becomes 565)", tried(lambda s: line(s, 8, "465", "565")), "565")
    expect("a guess said as a fact (could slam becomes will slam)", tried(lambda s: line(s, 10, "could slam", "will slam")), "guess")
    def calc(s):
        next(x for x in s["steps"] if x["id"] == "C2")["calc"]["inputs"]["olivia_wind"][0] = 208.0
    expect("a sum with a number that isn't its source's", tried(calc), "olivia_wind", "208")
    s = copy.deepcopy(short)
    f = next(x for x in s["facts"] if x["id"] == "F12")
    f["quote"] = f["quote"].replace("408", "508")
    expect("a quote its source doesn't hold", facts.quote_problems(s), "F12")
    f["quote"] = next(x for x in short["facts"] if x["id"] == "F12")["quote"].replace("ever recorded", "not ever recorded")
    expect('a quote with a "not" put in', facts.quote_problems(s), "F12")
    f["quote"] = next(x for x in short["facts"] if x["id"] == "F12")["quote"].replace("passing over", "going over")
    expect("a quote with one plain word different", facts.quote_problems(s), none=True)
    expect("the title without its question", tried(lambda s: s.update(title="Earth stops for one second")), "title")
    expect("a stock phrase", tried(lambda s: line(s, 4, "In that first instant", "Buckle up")), "stock phrase")
    made = json.loads((GOOD / "edit.json").read_text(encoding="utf-8"))
    bare = {**made, "description": made["description"].split("Music:")[0]}
    expect("the music's credit left out", checks._texts(short, bare), "credit")
    expect("the good one's facts, script, quotes and texts", tried(lambda s: None) + facts.quote_problems(short) + checks._texts(short, made), none=True)


def good():
    folder = WORK / "good"
    shutil.copytree(GOOD, folder)
    result = checks.gate(folder)
    expect("the good Earth Short, all of the gate", result["problems"], none=True)
    print("     ", result["measured"], flush=True)
    (folder / "looked.json").unlink()
    expect("... whose shots nobody looked at", checks.looked_at(folder, result["sha256"], json.loads((folder / "drawn.json").read_text(encoding="utf-8"))["shots"]), "looked at")
    s = json.loads((folder / "short.json").read_text(encoding="utf-8"))
    s["description"] += " New."
    (folder / "short.json").write_text(json.dumps(s), encoding="utf-8")
    drawn, made = (json.loads((folder / f"{n}.json").read_text(encoding="utf-8")) for n in ("drawn", "edit"))
    expect("... changed after it was put together", checks.stale(folder, drawn, made), "edit again")


def glitchy():
    """The first Earth Short of 20 December's voice, with the holes the owner heard at the end."""
    wav = WORK / "glitchy.wav"
    _ff("-i", str(FIX / "glitchy-voice.flac"), str(wav))
    _, now, lines = load()
    reading = {**json.loads((FIX / "space-reading.json").read_text(encoding="utf-8")), "said": now["said"]}
    expect("the glitchy Earth Short's voice", checks.voice(wav, reading, lines), "s of silence at")


if __name__ == "__main__":
    try:
        globals()[sys.argv[1]]()
    finally:
        shutil.rmtree(WORK, ignore_errors=True)
    print(f"{ok} right, {bad} wrong")
    sys.exit(bool(bad))
