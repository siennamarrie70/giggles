"""The making kit: the plan, the sound, the engine (making_kit.py logic|sound|engine). Nothing live is touched."""
import copy
import json
import os
import sys
import tempfile
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
os.chdir(ROOT)
sys.path[:0] = [str(ROOT / "tools"), str(ROOT)]
import common  # noqa: E402  (loads .env: everything live is removed right after)

for key in list(os.environ):
    if key.endswith("DATABASE_URL") or key.endswith("_KEY") or key.endswith("_TOKEN") or key.endswith("_SECRET"):
        os.environ.pop(key)
SANDBOX = Path(tempfile.mkdtemp(prefix="kit-"))
common.TMP_DIR = SANDBOX

import numpy as np  # noqa: E402

import checks  # noqa: E402
import edit as E  # noqa: E402
import make_short  # noqa: E402
import motion  # noqa: E402
import narration  # noqa: E402
import objects  # noqa: E402
import research_fetch  # noqa: E402
import script as W  # noqa: E402
import sfx  # noqa: E402
import shots  # noqa: E402
import timeline  # noqa: E402

PARTS = set(sys.argv[1:]) or {"logic", "sound", "engine"}
PASS, FAIL = [], []


def check(name, ok, detail=""):
    (PASS if ok else FAIL).append(name)
    if not ok:
        print(f"FAIL {name} {detail}")


def raises(fn, *a, kind=Exception, **k):
    try:
        fn(*a, **k)
    except kind as e:
        return str(e) or type(e).__name__
    return None


quiet = lambda m: None  # noqa: E731
FIX = ROOT / "tests" / "fixtures"
given = json.loads((FIX / "space-script.json").read_text(encoding="utf-8"))
pack, short = given["pack"], given["script"]
reading = json.loads((FIX / "space-reading.json").read_text(encoding="utf-8"))
old = json.loads((FIX / "space-plan.json").read_text(encoding="utf-8"))
words, voice_end = timeline.words_of(reading), float(reading["seconds"])
good = {"shots": [{"id": s["id"], "look": s["composition"], "from": s["from"], "beats": s["beats"], "slots": s["slots"]} for s in old["shots"]]}


def S_fill(look, slots, pack_, progress):
    return shots._fill(look, slots, pack_.get("series") or [], progress)


def logic():
    # --- the script as he reads it
    lines = short["lines"]
    asked = W.to_read(lines)
    check("to_read: a line each, with its pace and pause", len(asked) == len(lines) and all(x["pace"][0] < x["pace"][1] for x in asked))
    twist = next(k for k, x in enumerate(lines) if x["section"] == "twist")
    check("the longest pause is before the twist", asked[twist]["pause"] == max(x["pause"] for x in asked))
    check("the question is followed by a pause", asked[1]["pause"] == W.QUESTION_PAUSE)
    check("a script without its twist is seen", "twist" in " ".join(W.script_problems([x for x in copy.deepcopy(lines) if x["section"] != "twist"], pack)))

    # --- the looks' cards
    cards = E.cards()
    check("17 looks", len(cards) == 17)
    check("every look has the beats its sound table needs", all(b.get("sound") in (None, *sfx.KINDS) for c in cards.values() for b in c["beats"].values()))
    check("every beat's sound has a level", all(b["sound"] in E.LEVEL for c in cards.values() for b in c["beats"].values() if b.get("sound")))

    # --- the plan's words
    saying = [w["text"] for w in words]
    two = " ".join(saying[9:11])
    check("a name is found where it's said", shots.place(two, words, 0) == 9)
    check("... not before where it is looked for", (shots.place(two, words, 10) or 99) > 10)
    again = next(w for w in saying if sum(timeline.spoken(x) == timeline.spoken(w) for x in saying) > 1)
    first = shots.place(again, words, 0)
    check("the second one of a word", shots.place(f"{again}@2", words, 0) > first)
    check("a number is the word's place", shots.place(5, words, 0) == 5 and shots.place(9999, words, 0) is None and shots.place(True, words, 0) is None)
    found = shots.resolve(good, words, "blue-grid")
    check("the good plan is found whole", len(found) == 13 and found[0]["from"] == 0 and all(a["from"] < b["from"] for a, b in zip(found, found[1:])))

    def wrong(change):
        plan = copy.deepcopy(good)
        change(plan["shots"])
        return raises(shots.resolve, plan, words, "blue-grid", kind=shots.PlanError) or ""
    check("an unknown look", "no look called" in wrong(lambda s: s[3].update(look="anime")))
    check("a word he doesn't say", "isn't said" in wrong(lambda s: s[3].update({"from": "xylophone quartet"})))
    check("a moment on a word he doesn't say", "isn't said" in wrong(lambda s: s[3]["beats"].update(flow="xylophone")))
    check("a moment after its shot's last word", "after the shot's last word" in wrong(lambda s: s[0]["beats"].update(crack=good["shots"][1]["from"] + 1)))
    check("two shots with one id", "used twice" in wrong(lambda s: s[1].update(id=s[0]["id"])))
    check("a scene the look hasn't got", "no scene called" in wrong(lambda s: s[2].update(look="blue-grid", scene="castle")))
    check("a scene of a look without any", "no scene called" in wrong(lambda s: s[2].update(look="iceberg", scene="castle")))
    check("no shots at all", raises(shots.resolve, {"shots": []}, words, "blue-grid", kind=shots.PlanError))
    own = {"shots": [{"id": "a", "from": 0, "scene": "slam", "beats": {}, "slots": {}}]}
    check("a shot without a look has the Short's", shots.resolve(own, words, "blue-grid")[0]["composition"] == "blue-grid")
    own["shots"][0]["beats"] = {"stop": 1, "number": 1}
    check("a scene's moments, silent ones too", shots.resolve(own, words, "blue-grid")[0]["beats"] == {"stop": 1, "number": 1})
    own["shots"][0]["beats"] = {"stop": 1, "numbr": 1}
    check("a moment by a wrong name", "no moment called 'numbr'" in (raises(shots.resolve, own, words, "blue-grid", kind=shots.PlanError) or ""))
    check("... in a look without scenes", "no moment called 'flood'" in wrong(lambda s: s[2]["beats"].update(flood=good["shots"][2]["from"])))
    check("a moment its look can't do without", "needs its moment 'flood'" in wrong(lambda s: s[2].update(look="red-relief", beats={})))

    # --- outside material, and a voice that runs out half way
    lol = '<?xml version="1.0"?><!DOCTYPE x [<!ENTITY a "aaaa">]><x>&a;</x>'
    check("XML with entities is refused, in any encoding", all(raises(research_fetch._xml, text, kind=ValueError) for text in (lol.encode(), lol.replace("ENTITY", "entity").encode(), lol.encode("utf-16"), lol.encode("utf-16-be"))))
    check("plain XML is read", research_fetch._xml(b"<rss><item><title>x</title></item></rss>").findtext("item/title") == "x")
    long = {"title": "t", "facts": None}
    check("a description is measured in bytes, as YouTube does", any("description" in x for x in checks._texts(long, {"description": "\u0939" * 2000, "caption": "c"})) and not any("description" in x for x in checks._texts(long, {"description": "h" * 4900, "caption": "c"})))
    voice_runs_out()

    # --- C: what each look draws from ------------------------------------------------------------------------------
    out, assets, wrong = S_fill("scale-lineup", {"objects": [{"name": "Statue of Liberty", "height": 93, "kind": "tower"},
                                                             {"name": "Eiffel Tower", "height": 330, "kind": "tower"}, {"name": "Everest", "height": 8849, "kind": "pyramid"}]}, pack, quiet)
    check("a landmark is drawn as itself", len(out["objects"][0]["model"]) > 10 and len(out["objects"][1]["model"]) > 10 and out["objects"][2]["kind"] == "mountain", out)
    out = S_fill("scale-lineup", {"objects": [{"name": "Tower", "height": 100, "kind": "tower"}]}, pack, quiet)[0]
    check("a plain tower stays a plain tower", out["objects"][0] == {"name": "Tower", "height": 100, "kind": "tower"})
    out = S_fill("scale-lineup", {"objects": [{"name": "a", "height": 10, "kind": "column", "label": "10"}, {"name": "b", "height": 40, "kind": "column", "label": "40"}]}, pack, quiet)[0]
    check("columns are all as wide as each other", abs(out["objects"][0]["model"][0]["size"][0] * 10 - out["objects"][1]["model"][0]["size"][0] * 40) < 1e-6)
    check("every landmark has its model or a ready kind", all(objects.solid(m) or m in ("pyramid", "mountain") for _, m in objects.LANDMARKS.values()))
    check("every kept model is sound", all(not objects.check_solid(objects.solid(n)["parts"])[1] for n in objects.solids()))
    check("an outline for Glow World", S_fill("glow-world", {"object": "earth"}, pack, quiet)[0]["outline"]["shapes"])
    series = {"series": [{"id": "D1", "points": [[2000 + k, 10.0 + k] for k in range(12)], "source": "World Bank"}]}
    chart = {"data": {"series": "D1", "from": 2000, "to": 2011}, "event": {"year": 2005, "title": "x"}}
    out, _, wrong = S_fill("stat-chart", chart, series, quiet)
    check("a chart gets the research's series and its event's place", not wrong and out["values"][5] == 15.0 and out["event"]["at"] == 5)
    check("a chart's event at an end is seen", S_fill("stat-chart", {**chart, "event": {"year": 2011}}, series, quiet)[2])
    check("a chart of no series is seen", S_fill("stat-chart", {**chart, "data": {"series": "D9"}}, series, quiet)[2])

    # --- D: what sounds when -------------------------------------------------------------------------------------------
    drawn = fake_drawn()
    effects = E.cues(drawn["shots"], short, words)
    scenes = E.cards()["blue-grid"]["scenes"]
    check("scenes: every sound is one there is", all(k is None or k in E.LEVEL for sc in scenes.values() for k in sc.values()))
    check("scenes: a scene's moment has its own sound", E.sound_of({"look": "blue-grid", "scene": "slam", "beat": "stop"}) == "impact" and E.sound_of({"look": "blue-grid", "scene": "slam", "beat": "number"}) is None)
    check("scenes: without one, the look's", E.sound_of({"look": "blue-grid", "scene": None, "beat": "flow"}) == "whoosh" and E.sound_of({"look": "blue-grid", "beat": "hot"}) == "hum")
    import re as _re
    world = open("motion/src/looks/blue-grid/World.tsx", encoding="utf-8").read()
    names = set(_re.findall(r"'?([a-z-]+)'?", _re.search(r"SCENES[^=]*= \{([^}]*)\}", world).group(1)))
    check("scenes: the card has the engine's scenes", set(scenes) <= names, str(set(scenes) - names))
    twist_at = next(s["start"] for s in E.sections(short, words) if s["section"] == "twist")
    silence = E.breath(short, words)
    check("the sections start where the script says", [s["section"] for s in E.sections(short, words)] == ["question", "world", "change", "cascade", "twist", "closer"])
    check("there's a breath before the twist", silence and silence[1] == twist_at and silence[1] - silence[0] >= E.BREATH, silence)
    check("a riser ends at the breath, a hit lands on the twist", any(c["kind"] == "riser" and abs(c["at"] - silence[0]) < 0.01 for c in effects)
          and any(c["kind"] == "impact" and abs(c["at"] - twist_at) < 0.01 for c in effects))
    check("nothing but the riser sounds in the breath", not [c for c in effects if silence[0] + 0.05 < c["at"] < silence[1] - 0.05])
    check("no two effects on top of each other", all(b["at"] - a["at"] >= E.APART - 1e-6 or "riser" in (a["kind"], b["kind"]) for a, b in zip(effects, effects[1:])))
    total = drawn["shots"][-1]["end"] / 30
    line = E.music_line(short, words, total, voice_end)
    level = lambda t: float(np.interp(t, [p[0] for p in line], [p[1] for p in line]))  # noqa: E731
    check("the music's line goes forward", all(a[0] < b[0] for a, b in zip(line, line[1:])) and line[0][0] == 0 and line[-1][0] == total)
    check("the music grows, stops for the breath, comes back", level(silence[0] - 0.1) > level(5) and level((silence[0] + silence[1]) / 2 + 0.1) < -35 and level(twist_at + 0.2) > 2)
    flat = copy.deepcopy(short)
    for x in flat["lines"]:
        x["section"] = "cascade" if x["section"] == "twist" else x["section"]
    check("a script without a twist still has a music line", E.music_line(flat, words, total, voice_end)[-1][0] == total)


def voice_runs_out():
    """The first reading has a fault and Gemini gives no second one today: the first is kept (and stopped at, not lost)."""
    folder, asked = SANDBOX / "voice", []
    folder.mkdir()
    (folder / "short.json").write_text(json.dumps(short), encoding="utf-8")
    was = make_short.do_script, narration.narrate, narration.left_today, make_short._faults

    def narrate(lines, out, longest):
        asked.append(out.name)
        if len(asked) > 1:
            raise narration.VoiceUnavailable("503 the model is overloaded")
        out.write_bytes(b"first")
        out.with_suffix(".raw.wav").write_bytes(b"raw")
        return {**reading, "wav": str(out), "rushed": [], "match": 1.0}
    make_short.do_script, narration.narrate, narration.left_today = (lambda f: short), narrate, (lambda: {"a": 5})
    make_short._faults = lambda r, lines: ["a click at 3.1 s"]
    try:
        said = raises(make_short.do_voice, folder, kind=make_short.NotReady) or ""
        check("a second reading that can't be made leaves the first", len(asked) == 2 and "a click" in said and (folder / "voice.wav").read_bytes() == b"first" and (folder / "voice.json").exists(), said)
    finally:
        make_short.do_script, narration.narrate, narration.left_today, make_short._faults = was


def fake_drawn():
    """The good plan's shots as if drawn: every moment on its frame."""
    folder = SANDBOX / "drawn"
    folder.mkdir(exist_ok=True)
    out = []
    for s in shots.timed(shots.resolve(good, words, "blue-grid"), words, voice_end):
        path = folder / f"{s['id']}.plan.json"
        path.write_text(json.dumps({"frames": s["end"] - s["start"], "beats": s["props"]["beats"]}), encoding="utf-8")
        out.append({"id": s["id"], "look": s["composition"], "video": str(folder / f"{s['id']}.mp4"), "plan": str(path), "start": s["start"], "end": s["end"], "problems": []})
    return {"shots": out}


def sound():
    for kind in sfx.KINDS:
        made, at = sfx.sound(kind)
        check(f"sfx {kind}: sound", np.isfinite(made).all() and 0.05 < np.abs(made).max() <= 1.0 and 0 <= at <= len(made) / sfx.RATE)
        check(f"sfx {kind}: ends in silence" if kind != "riser" else "sfx riser: stops short", kind == "riser" or abs(made[-1]) < 0.02, float(made[-1]))
    # a pretend voice: two seconds of tone, one of silence, two of tone; music: steady noise
    rate = E.RATE
    t = np.arange(rate * 5) / rate
    voice = 0.2 * np.sin(2 * np.pi * 220 * t) * ((t < 2) | (t >= 3))
    with wave.open(str(SANDBOX / "voice.wav"), "wb") as f:  # (mono, as his readings are)
        f.setnchannels(1), f.setsampwidth(2), f.setframerate(rate)
        f.writeframes((voice * 32767).astype(np.int16).tobytes())
    hiss = np.random.default_rng(1).standard_normal((rate * 3, 2)).astype(np.float32) * 0.1
    E.write_wav(hiss, SANDBOX / "music.wav")
    line = [(0.0, 0.0), (5.0, 0.0)]
    E.mix(SANDBOX / "voice.wav", [], SANDBOX / "music.wav", line, 5.0, SANDBOX / "m1.wav")
    E.mix(SANDBOX / "voice.wav", [{"kind": "impact", "at": 2.5, "gain": -3}], None, line, 5.0, SANDBOX / "m2.wav")
    m1, m2 = E.decode(SANDBOX / "m1.wav", 2)[:, 0], E.decode(SANDBOX / "m2.wav", 2)[:, 0]
    music = m1 - voice[: len(m1)]
    rms = lambda x: float(np.sqrt((x.astype(np.float64) ** 2).mean()))  # noqa: E731
    under, between = rms(music[rate:rate + rate // 2]), rms(music[int(2.8 * rate):int(2.95 * rate)])
    check("the music is lower while he talks", under < 0.65 * between, (under, between))
    check("the music is well under him", under < 0.15 * rms(voice[:rate]), under)
    check("an effect lands where it's put", rms(m2[int(2.2 * rate):int(2.45 * rate)]) < 0.001 < rms(m2[int(2.5 * rate):int(2.6 * rate)]))
    check("the mix is as long as the Short", len(m1) == 5 * rate and len(m2) == 5 * rate)
    check("the music loops when it's shorter", rms(music[int(4.5 * rate):]) > 0.2 * under)
    got = E.master(SANDBOX / "m1.wav", SANDBOX / "out.wav")
    check("mastered to -14 LUFS, its peak under -1", abs(got["lufs"] + 14) <= 0.3 and got["true_peak"] <= -1, got)
    loud = np.repeat((np.sin(2 * np.pi * 100 * t) * (t % 1 < 0.05) + 0.02 * np.sin(2 * np.pi * 500 * t))[:, None], 2, axis=1).astype(np.float32)
    E.write_wav(loud, SANDBOX / "peaky.wav")
    got = E.master(SANDBOX / "peaky.wav", SANDBOX / "out2.wav")
    check("a peaky mix keeps its peak under -1", got["true_peak"] <= -1, got)
    check("a file that's no sound is refused", raises(E.decode, ROOT / "README.md" if (ROOT / "README.md").exists() else ROOT / "CLAUDE.md", 1, kind=E.EditError))
    long = {"shots": [{"id": "s01", "end": 61 * 30}]}
    check("a Short over a minute isn't put together", "at most 60" in (raises(E.assemble, short, good, long, reading, SANDBOX / "x.mp4", None, quiet, kind=E.EditError) or ""))


def engine():
    from PIL import Image

    made = motion.versions()
    check("each look has a version of its own", len(set(made["looks"].values())) == len(made["looks"]) >= 17)
    check("a shot's key is its look's", motion.shot_key("clay-city", {"a": 1}) != motion.shot_key("iceberg", {"a": 1}) and motion.code_version("clay-city") == made["looks"]["clay-city"])
    # the engine's word about where a label is, against the picture (2026-12-20: the layout was worked out before the typeface came)
    slots = S_fill("scale-lineup", {"objects": [{"name": "Statue of Liberty", "height": 93, "kind": "own"}, {"name": "Eiffel Tower", "height": 330, "kind": "own"},
                                                {"name": "Megatsunami", "height": 524, "kind": "wave"}]}, pack, quiet)[0]
    shot = {"id": "lineup", "composition": "scale-lineup", "props": {"id": "lineup", "frames": 177, "beats": {"o2": 76, "o3": 108}, "captions": [], "last": False, "slots": slots}}
    plans = motion.plans([shot], quiet)
    plan = plans["lineup"]
    check("a lineup of three long names fits", not plan["problems"], plan["problems"])
    picture = Image.open(motion.still("scale-lineup", shot["props"], 170, SANDBOX / "lineup.png", quiet)).convert("L")
    grey = np.asarray(picture, dtype=np.float32)
    for k in (1, 2, 3):
        x0, y0, x1, y1 = next(t["box"] for t in plan["texts"] if t["id"] == f"name-{k}")
        ink = np.where((grey[int(y0) + 4:int(y1) - 4] < 90).any(axis=0))[0]
        near = ink[(ink > x0 - 60) & (ink < x1 + 60)]
        mine = near[(near >= x0 - 12) & (near <= x1 + 12)]
        check(f"label {k} is drawn where the engine says", len(mine) and abs(mine.min() - x0) < 14 and abs(mine.max() - x1) < 14, (x0, x1, mine.min() if len(mine) else None, mine.max() if len(mine) else None))
    berg = {"id": "berg", "composition": "iceberg", "props": {"id": "berg", "frames": 150, "beats": {"l1": 50, "l2": 70, "l3": 90}, "captions": [], "last": False,
                                                                  "slots": {"result": "surface damage x", "layers": ["wind over 1,600 km/h", "flying cars", "oceans on the move"]}}}
    said = motion.plans([berg], quiet)["berg"]
    check("a long label by the iceberg's tip is fitted", not said["problems"], said["problems"])
    found = shots.problems(shots.timed(shots.filled(shots.resolve(good, words, "blue-grid"), pack.get("series") or [], quiet), words, voice_end))
    check("the engine agrees with the good plan", not found, found)


for name, fn in (("logic", logic), ("sound", sound), ("engine", engine)):
    if name in PARTS:
        fn()
print(f"{len(PASS)} passed, {len(FAIL)} failed")
sys.exit(1 if FAIL else 0)
