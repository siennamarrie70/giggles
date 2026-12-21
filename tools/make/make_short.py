"""
Claude's kit for making a Short, one folder each (.tmp/shorts/<name>), step by step. Claude writes two files in it; every
step makes the next one from them and says what's wrong.

  short.json   what it is: {"question", "change", "family", "look", "safety", "sources", "facts", "steps" (tools/make/facts.py),
               "twist": "C8", "series": measured data a chart shows, "lines": [{"section", "text", "direction", "from": ["F1", "C2"]}]
               (tools/make/script.py), "mood": one of assets/music/tracks.yaml, "title", "description", "hashtags", "tags"}
  plan.json    what's on screen when (tools/make/shots.py)

  script   checks the facts, the quotes and the words; how long he'll talk           (free: nothing is read yet)
  voice    he reads it, every word timed (voice.wav, voice.json); prints the words. A reading with a fault in it is read
           once more. --again: another reading; --shape: the same one shaped again (no reading used)
  plan     what's wrong with plan.json, before anything is drawn
  stills   pictures of its shots to look at (stills/<shot>.jpg)
  draw     every shot (shots/); only what changed is drawn again
  edit     short.mp4 with its sound and music, its texts, its covers and Instagram's copy
  look     the finished video's shots at their moments (look/<shot>.jpg); after looking at them:
           --fine all (or some: --fine b01 b02), --wrong b03 "the label covers the ship"
  check    the gate (tools/make/checks.py); a Short that passes is ready for the shelf: post.json (tools/post/shelf.py store)
  status   how far each Short is

Usage:
    python tools/make/make_short.py voice .tmp/shorts/earth-second
    python tools/make/make_short.py stills .tmp/shorts/earth-second b03 b04 --at stop rest 0.5
    python tools/make/make_short.py look .tmp/shorts/earth-second --fine all
"""

import argparse
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # tools/: common.py there finds the rest

import common  # noqa: E402
import checks  # noqa: E402
import cover  # noqa: E402
import db  # noqa: E402
import edit  # noqa: E402
import facts  # noqa: E402
import instagram  # noqa: E402
import narration  # noqa: E402
import script  # noqa: E402
import shelf  # noqa: E402
import shots  # noqa: E402
import text_clean  # noqa: E402
import timeline  # noqa: E402

TALK = edit.LONGEST - timeline.TAIL / timeline.FPS - 0.05   # seconds he may talk: the last second holds still
READINGS = 2                                  # of one script at a time, at most (each model reads 10 a day)
SLOWER = "a little slower, every word clear"  # added to a rushed line's direction when it's read again
MAX_SOURCES, MAX_HASHTAGS = 6, 5
SHEET = 430                                   # how wide a picture is on a sheet


class NotReady(RuntimeError):
    """An earlier step has to be done first, or something in the files is wrong."""


def read(folder: Path, name: str) -> dict:
    try:
        return json.loads((folder / f"{name}.json").read_text(encoding="utf-8"))
    except OSError:
        needs = {"voice": "voice", "drawn": "draw", "timed": "draw", "edit": "edit"}.get(name)
        raise NotReady(f"{folder.name}: there's no {name}.json" + (f" (first: make_short.py {needs})" if needs else ""))
    except ValueError as e:
        raise NotReady(f"{folder.name}: {name}.json isn't readable: {e}")


def write(folder: Path, name: str, what: dict) -> None:
    part = folder / f"{name}.new"
    part.write_text(json.dumps(what, ensure_ascii=False, indent=1), encoding="utf-8")
    part.replace(folder / f"{name}.json")


def _stop(problems: list[str], what: str) -> None:
    if problems:
        raise NotReady(f"{what}:\n" + "\n".join(f"  - {p}" for p in problems))


# --- the script and the voice ----------------------------------------------------------------------------

def do_script(folder: Path, quotes: bool = True) -> dict:
    short = read(folder, "short")
    wrong = facts.problems(short)
    full = facts.with_results(short)
    wrong += script.problems(full)
    if quotes:
        wrong += checks.quotes(folder, short)
    lines = script.lines_of(short)
    print(f"{len(lines)} lines, {sum(script.spoken_words(x['text']) for x in lines)} spoken words, about {script.estimate_seconds(lines):.0f} s (at most {script.MAX_VOICE:.0f})")
    for s in full["steps"]:
        if (s.get("calc") or {}).get("result") is not None:
            print(f"  {s['id']}: {s['calc']['formula']} = {s['calc']['result']:.6g}")
    _stop(wrong, "The script isn't right yet")
    print("The facts and the script are right")
    return short


def _faults(reading: dict, lines: list[dict]) -> list[str]:
    out = checks.voice(Path(reading["wav"]), reading, lines)
    out += [f"line {k + 1} is rushed" for k in reading["rushed"]]
    return out + ([f"he talks {reading['seconds']:.1f} s (at most {TALK:.1f})"] if reading["seconds"] > TALK + 0.05 else [])


def do_voice(folder: Path, shape: bool = False) -> dict:
    """His reading; the better one when the first has a fault in it."""
    short = do_script(folder)
    lines, wav = script.to_read(script.lines_of(short)), folder / "voice.wav"
    texts = [line["text"] for line in lines]
    best, wrong = None, []
    if shape:
        best = narration.finish(wav.with_suffix(".raw.wav").read_bytes(), lines, wav, narration.his_voice(), longest=TALK)
        best["model"], wrong = read(folder, "voice").get("model"), _faults(best, lines)
    else:
        asked = lines
        for attempt in range(READINGS):
            if best and not sum(narration.left_today().values()):
                break
            try:
                made = narration.narrate(asked, folder / f"voice-{attempt + 1}.wav", longest=TALK)
            except narration.VoiceUnavailable as e:
                if not best:
                    raise
                print(f"No second reading now ({str(e)[:160]}); the first one is kept")
                break
            bad = _faults(made, lines)
            if best is None or len(bad) < len(wrong):
                best, wrong = made, bad
            if not bad:
                break
            print("This reading: " + "; ".join(bad))
            asked = [{**line, "direction": f"{line['direction']}, {SLOWER}".strip(", ")} if k in made["rushed"] else line for k, line in enumerate(lines)]
        for end in (".wav", ".raw.wav"):
            Path(best["wav"]).with_suffix(end).replace(wav.with_suffix(end))
        for old in folder.glob("voice-?.*wav"):
            old.unlink()
    write(folder, "voice", {**best, "wav": str(wav.resolve()), "said": texts})
    words = timeline.words_of(best)
    for k, line in enumerate(best["lines"]):
        print(f"{line['start']:6.2f} {k + 1:2} " + " ".join(f"{w['i']}:{w['text']}" for w in words if w["line"] == k))
    print(f"{best['seconds']:.1f} s, match {best['match']}, {sum(narration.left_today().values())} readings left today")
    _stop(wrong, "The reading isn't right yet (--again reads it once more)")
    return best


# --- the picture --------------------------------------------------------------------------------------------

def _shots(folder: Path) -> tuple[dict, dict, list[dict], list[dict]]:
    """The plan's shots with their words found, and as the engine takes them."""
    short, reading = read(folder, "short"), read(folder, "voice")
    if reading["said"] != [x["text"] for x in script.lines_of(short)]:
        raise NotReady(f"{folder.name}: the script changed after he read it (first: make_short.py voice)")
    words = timeline.words_of(reading)
    found = shots.filled(shots.resolve(read(folder, "plan"), words, short["look"]), short.get("series") or [])
    return short, reading, found, shots.timed(found, words, float(reading["seconds"]), short.get("captions", True))


def do_plan(folder: Path) -> list[dict]:
    _, reading, found, ready = _shots(folder)
    words = timeline.words_of(reading)
    for s, r in zip(found, ready):
        print(f"{r['start'] / 30:6.2f}-{r['end'] / 30:5.2f} {s['id']} {s['look']} {s['slots'].get('scene', '')}: " + ", ".join(
            f"{beat} on \"{words[i]['text']}\" ({r['props']['beats'][beat]})" for beat, i in sorted(s["beats"].items(), key=lambda x: x[1])))
    _stop(shots.problems(ready), "The plan isn't right yet")
    print(f"The plan holds: {len(ready)} shots, {ready[-1]['end'] / 30:.1f} s")
    return ready


def _frames(shot: dict, at: list[str], log: dict) -> list[int]:
    """Frames of a shot by name: a moment ("stop": a little after it fires), "rest", a share (0.5) or a frame (f12)."""
    n, out = shot["props"]["frames"], []
    for a in at:
        if a in shot["props"]["beats"]:
            out.append(shot["props"]["beats"][a] + 9)
        elif a == "rest":
            out.append(int(log.get("restAt") or n - 1))
        elif a[0] == "f" and a[1:].isdigit():
            out.append(int(a[1:]))
        else:
            out.append(round(float(a) * (n - 1)))
    return sorted({min(max(f, 0), n - 1) for f in out})


def _sheet(pictures: list[Path], out: Path, width: int = SHEET) -> Path:
    from PIL import Image

    out.parent.mkdir(exist_ok=True)
    sheet = Image.new("RGB", (len(pictures) * (width + 6) - 6, round(width * 16 / 9)), "#888")
    for k, p in enumerate(pictures):
        with Image.open(p) as image:
            sheet.paste(image.convert("RGB").resize((width, sheet.height), Image.LANCZOS), (k * (width + 6), 0))
    sheet.save(out, quality=88)
    return out


def do_stills(folder: Path, only: list[str], at: list[str]) -> list[Path]:
    _, _, _, ready = _shots(folder)
    ready = [s for s in ready if not only or s["id"] in only]
    logs = {} if "rest" not in at else shots.motion.plans(ready, progress=lambda m: None)
    wanted = [(s, f, folder / "stills" / f"{s['id']}-{f}.png") for s in ready for f in _frames(s, at, logs.get(s["id"], {}))]
    shots.stills(wanted, progress=lambda m: None)
    out = []
    for s in ready:
        mine = [p for t, _, p in wanted if t["id"] == s["id"]]
        out.append(_sheet(mine, folder / "stills" / f"{s['id']}.jpg", 1080 if len(mine) == 1 else SHEET))
        print(f"{out[-1]}: frames {', '.join(p.stem.split('-')[-1] for p in mine)}")
        for p in mine:
            p.unlink()
    return out


def do_draw(folder: Path) -> dict:
    do_plan(folder)
    _, _, found, ready = _shots(folder)
    drawn = shots.draw(ready, folder / "shots")
    write(folder, "drawn", {**drawn, "of": checks.stamp(folder, *checks.DRAWN_FROM)})
    write(folder, "timed", {"shots": found})
    _stop([f"shot {s['id']}: {p}" for s in drawn["shots"] for p in s["problems"]], "The engine found")
    return drawn


# --- the whole Short -------------------------------------------------------------------------------------------

def _named(text: str) -> str:
    return text_clean.no_brackets(text_clean.no_links(text or ""))[:120]


def texts(short: dict, credit: str | None) -> dict:
    """YouTube's description and Instagram's caption: the words, the sources behind what he says, the music, the hashtags."""
    lines = script.lines_of(short)
    steps = {s["id"]: s for s in short.get("steps") or []}
    used = {f for line in lines for f in line["facts"]} | {f for line in lines for c in line["steps"] for f in steps[c].get("facts") or []}
    cited = {f["source"] for f in short.get("facts") or [] if f["id"] in used}
    sources = [s for s in short.get("sources") or [] if s["id"] in cited][:MAX_SOURCES]
    listed = [f"- {_named(s.get('publisher'))}: {_named(s['title'])}" + (f" {s['url']}" if text_clean.linkable(s["url"]) else "") for s in sources]
    names = "; ".join(dict.fromkeys(_named(s.get("publisher") or s["title"]) for s in sources))
    tags = " ".join(text_clean.hashtags(short.get("hashtags") or [], [], MAX_HASHTAGS))
    words = " ".join((short.get("description") or "").split())
    return {"description": "\n\n".join(p for p in (words, "Sources:\n" + "\n".join(listed) if listed else "", credit, tags) if p),
            "caption": "\n\n".join(p for p in (short["title"], words, f"Sources: {names}" if names else "", credit, tags) if p)}


def _cover_at(plan: dict, drawn: dict) -> tuple[float, dict]:
    """The moment the covers show (seconds), and its shot's log: the plan's "cover", else where the first shot comes to rest."""
    want = plan.get("cover") or {}
    shot = next((s for s in drawn["shots"] if s["id"] == want.get("shot")), drawn["shots"][0])
    log = json.loads(Path(shot["plan"]).read_text(encoding="utf-8"))
    frame = _frames({"props": {"frames": shot["end"] - shot["start"], "beats": log.get("beats") or {}}}, [str(want.get("at", "rest"))], log)[0]
    return round((shot["start"] + frame) / 30, 3), log


def do_edit(folder: Path) -> dict:
    short, reading, drawn = read(folder, "short"), read(folder, "voice"), read(folder, "drawn")
    plan = read(folder, "plan")
    try:
        music = read(folder, "edit").get("music")  # (put together again: the same track)
    except NotReady:
        music = None
    video = folder / shelf.FILES["video"]
    made = edit.assemble(short, plan, drawn, reading, video, short.get("music") or music)
    at, log = _cover_at(plan, drawn)
    cover.frame(video, at, folder / shelf.FILES["cover"])
    cover.wide(folder / shelf.FILES["cover"], short["question"], log.get("palette") or [], folder / shelf.FILES["wide"])
    instagram.reel_copy(video, folder / shelf.FILES["reel"])
    write(folder, "edit", {**made, **texts(short, made["credit"]), "cover_at": at, "of": checks.stamp(folder, *checks.MADE_FROM)})
    print(f"{video}: {made['seconds']} s, music {made['music']}, {len(made['sounds'])} effects")
    return made


def do_look(folder: Path, fine: list[str], wrong: list[str] | None) -> None:
    """The finished video's own pictures, a sheet for each shot; or what Claude saw in them."""
    video, drawn = folder / shelf.FILES["video"], read(folder, "drawn")
    sha, ids = shelf.sha256(video), [s["id"] for s in drawn["shots"]]
    kept = folder / "looked.json"
    seen = json.loads(kept.read_text(encoding="utf-8")) if kept.exists() else {}
    if fine or wrong:
        if seen.get("sha256") != sha:
            raise NotReady("the video changed since its sheets were made (first: make_short.py look)")
        if wrong:
            seen["wrong"] = {**(seen.get("wrong") or {}), wrong[0]: " ".join(wrong[1:]) or "wrong"}
        seen["fine"] = sorted({*(seen.get("fine") or []), *(ids if fine == ["all"] else fine)} - set(seen.get("wrong") or {}))
        write(folder, "looked", seen)
        print(f"{len(seen['fine'])} of {len(ids)} shots are fine" + "".join(f"\n  - {k}: {v}" for k, v in (seen.get("wrong") or {}).items()))
        return
    def sheet(s: dict) -> str:
        log, n = json.loads(Path(s["plan"]).read_text(encoding="utf-8")), s["end"] - s["start"]
        at = _frames({"props": {"frames": n, "beats": log.get("beats") or {}}}, ["f1", *(log.get("beats") or {}), "rest", f"f{n - 1}"], log)
        pictures = [cover.frame(video, (s["start"] + f) / 30 - 0.01, folder / f"look-{s['id']}-{f}.jpg") for f in at]
        made = _sheet(pictures, folder / "look" / f"{s['id']}.jpg", 340)
        for p in pictures:
            p.unlink()
        return f"{made}: frames {', '.join(map(str, at))}"

    with ThreadPoolExecutor(4) as pool:
        print("\n".join(pool.map(sheet, drawn["shots"])))
    write(folder, "looked", {"sha256": sha, "fine": [], "wrong": {}})


def do_check(folder: Path, online: bool = True) -> dict:
    """The gate; a Short that passes gets its post.json."""
    short, made, reading = read(folder, "short"), read(folder, "edit"), read(folder, "voice")
    result = checks.gate(folder, online)
    said = [f"{part}: {p}" for part, them in result["problems"].items() for p in them]
    write(folder, "post", {
        "question": short["question"], "look": short["look"], "family": short.get("family"), "title": short["title"],
        "description": made["description"], "caption": made["caption"], "tags": text_clean.tags(short.get("tags") or []),
        "lines": [line["text"] for line in script.lines_of(short)], "music": made["music"], "cover_at": made["cover_at"],
        "made": {"at": db.now_iso(), "voice": reading.get("model"), "shots": len(read(folder, "drawn")["shots"]), **result["measured"]},
        "checks": {"passed": result["passed"], "sha256": result["sha256"], "reel_sha256": result["reel_sha256"], "problems": said, "at": db.now_iso()}})
    print(f"{folder.name}: " + (f"passed. {result['measured']}" if result["passed"] else "NOT passed:\n" + "\n".join(f"  - {p}" for p in said)))
    return result


def do_status(folders: list[Path]) -> None:
    for folder in folders or sorted(p for p in (common.TMP_DIR / "shorts").glob("*") if p.is_dir()):
        have = [n for n in ("short", "voice", "plan", "drawn", "edit", "looked", "post") if (folder / f"{n}.json").exists()]
        passed = "post" in have and (read(folder, "post").get("checks") or {}).get("passed")
        print(f"{folder.name:24} {'ready for the shelf' if passed else 'has ' + ', '.join(have) if have else 'empty'}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.strip().splitlines()[0])
    parser.add_argument("what", choices=("script", "voice", "plan", "stills", "draw", "edit", "look", "check", "status"))
    parser.add_argument("folder", nargs="?", type=Path)
    parser.add_argument("only", nargs="*", help="stills: these shots")
    parser.add_argument("--at", nargs="+", default=["0.02", "0.35", "0.65", "rest"], help="stills: moments, rest, shares or frames (f12)")
    parser.add_argument("--again", action="store_true", help="voice: another reading")
    parser.add_argument("--shape", action="store_true", help="voice: shape the reading there is again")
    parser.add_argument("--fine", nargs="+", default=[], help="look: these shots are right (or all)")
    parser.add_argument("--wrong", nargs="+", help="look: a shot and what's wrong with it")
    args = parser.parse_args()
    try:
        if args.what == "status":
            do_status([args.folder] if args.folder else [])
            return 0
        if not args.folder or not args.folder.is_dir():
            parser.error("which Short? (its folder)")
        folder = args.folder.resolve()
        if args.what == "voice":
            if (folder / "voice.json").exists() and not (args.again or args.shape):
                raise NotReady("he has read it already (--again: another reading, --shape: the same one shaped again)")
            do_voice(folder, args.shape)
        elif args.what == "stills":
            do_stills(folder, args.only, args.at)
        elif args.what == "look":
            do_look(folder, args.fine, args.wrong)
        elif args.what == "check":
            return 0 if do_check(folder)["passed"] else 1
        else:
            {"script": do_script, "plan": do_plan, "draw": do_draw, "edit": do_edit}[args.what](folder)
        return 0
    except (NotReady, shots.PlanError, narration.VoiceUnavailable, edit.EditError, shots.motion.MotionError) as e:
        print(f"Error: {common.redact(e)}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
