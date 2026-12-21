"""
A Short's shots: from the plan Claude writes (plan.json) and his timed reading to moving pictures.

plan.json: {"shots": [{"id": "b01", "look": "blue-grid" (left out: the Short's own), "scene": which of the look's scenes, when
it has any, "from": the words the shot starts on, "beats": {moment: the word it lands on}, "slots": what the look shows}],
"cover": {"shot", "beat"}}. What each look takes and which moments it has: config/looks.yaml.

Words are named as he says them: "In that first instant". A name is looked for from where the last one was found (a moment's
from its shot's start), "you@2" is the second one from there, a number is the word's own place in the reading.

  resolve(plan, words, look)   every name turned into its word's place; raises PlanError with everything that's wrong
  filled(plan, series)         what the looks draw from put in: outlines (tools/make/objects.py), real maps (tools/make/relief.py), the
                               measured series of a chart
  problems(plan, ...)          what the engine says before anything is drawn: words that don't fit, moves without time
  draw(plan, ...)              every shot's video and log; a shot that hasn't changed isn't drawn again
  stills(plan, ...)            pictures of a shot at chosen frames
"""

import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import edit
import motion
import objects
import research_fetch
import timeline

DRAWN = ("ship", "rocket", "bridge", "tower", "wall")  # what Pencil to Blueprint draws in detail itself
SIDE_BY_SIDE = 2          # renders at the same time, when there's a graphics chip
COLUMN = 0.2              # a lineup's columns: this much of the tallest one's height wide


class PlanError(ValueError):
    """The plan can't be drawn: everything that's wrong with it."""


# --- the plan's words ---------------------------------------------------------------------------------

def place(name, words: list[dict], after: int) -> int | None:
    """The place of the first word of `name` ("solid ground", "you@2", or a number), from word `after` on."""
    if isinstance(name, int) and not isinstance(name, bool):
        return name if 0 <= name < len(words) else None
    text, _, nth = str(name).partition("@")
    want = [timeline.spoken(w) for w in text.split()]
    want, left = [w for w in want if w], int(nth or 1)
    said = [timeline.spoken(w["text"]) for w in words]
    for i in range(max(0, after), len(said) - len(want) + 1):
        if want and said[i:i + len(want)] == want:
            left -= 1
            if not left:
                return i
    return None


def resolve(plan: dict, words: list[dict], look: str) -> list[dict]:
    """The plan's shots with every word's place: [{"id", "look", "composition", "from", "beats", "slots", "assets"}]."""
    out, wrong, at, seen = [], [], 0, set()
    for n, s in enumerate(plan.get("shots") or []):
        sid, mine = str(s.get("id") or f"s{n + 1:02d}"), s.get("look") or look
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,24}", sid) or sid in seen:
            wrong.append(f"shot {n + 1}: its id {sid!r} is used twice, or isn't letters and numbers")
        seen.add(sid)
        card = edit.cards().get(mine)
        if not card:
            wrong.append(f"shot {sid}: there's no look called {mine!r}")
            continue
        first = place(s.get("from", 0) if n else 0, words, at)
        if first is None:
            wrong.append(f"shot {sid}: \"{s.get('from')}\" isn't said after word {at}")
            continue
        beats = {}
        for beat, word in (s.get("beats") or {}).items():
            i = place(word, words, first)
            if i is None:
                wrong.append(f"shot {sid}: \"{word}\" ({beat}) isn't said after word {first}")
            else:
                beats[beat] = i
        slots = {**({"scene": s["scene"]} if s.get("scene") else {}), **(s.get("slots") or {})}
        scenes = card.get("scenes") or {}
        if slots.get("scene") and slots["scene"] not in scenes:
            wrong.append(f"shot {sid}: {mine} has no scene called {slots['scene']!r} in config/looks.yaml (it has {', '.join(scenes) or 'none'})")
        known = scenes.get(slots.get("scene")) if slots.get("scene") else card.get("beats") or {}
        if known is not None:  # (a moment by a wrong name would simply never happen)
            wrong += [f"shot {sid}: {slots.get('scene') or mine} has no moment called {b!r} (it has {', '.join(known)})" for b in beats if b not in known]
        if not slots.get("scene"):
            wrong += [f"shot {sid}: {mine} needs its moment {b!r}" for b, about in known.items() if about.get("need") and b not in (s.get("beats") or {})]
        out.append({"id": sid, "look": mine, "composition": mine, "from": first, "beats": beats, "slots": slots, "assets": list(s.get("assets") or [])})
        at = first + 1
    for s, after in zip(out, out[1:] + [None]):
        until = after["from"] if after else len(words)
        wrong += [f"shot {s['id']}: {beat} is on word {i} (\"{words[i]['text']}\"), after the shot's last word" for beat, i in s["beats"].items() if i >= until]
    if wrong or not out:
        raise PlanError("; ".join(wrong) or "the plan has no shots")
    return out


# --- what each look draws from --------------------------------------------------------------------------

def filled(shots: list[dict], series: list[dict], progress=print) -> list[dict]:
    """The shots with their drawings, maps and data put in. Raises PlanError with what couldn't be found."""
    out, wrong = [], []
    for s in shots:
        slots, assets, bad = _fill(s["look"], s["slots"], series, progress)
        wrong += [f"shot {s['id']}: {b}" for b in bad]
        out.append({**s, "slots": slots, "assets": s["assets"] + assets})
    if wrong:
        raise PlanError("; ".join(wrong))
    return out


def _fill(look: str, slots: dict, series: list[dict], progress) -> tuple[dict, list[str], list[str]]:
    out = dict(slots)
    if look == "glow-world" and slots.get("object") and not slots.get("outline") and slots["object"] not in (edit.cards()[look]["slots"].get("object") or {}).get("own", ["crystal"]):
        out["outline"] = objects.outline(slots["object"])
    elif look == "pencil-blueprint" and slots.get("object") and slots["object"] not in DRAWN:
        out["drawing"] = objects.drawing(slots["object"])
    elif look == "scale-lineup":
        return _lineup(slots)
    elif look == "stat-chart" and "data" in slots:
        made, wrong = chart(slots, series)
        return made, [], wrong
    elif look == "red-relief" and slots.get("region"):
        return relief_map(slots, progress)
    return out, [], []


def _lineup(slots: dict) -> tuple[dict, list[str], list[str]]:
    given, things, wrong = slots.get("objects") or [], [], []
    heights = [float(o.get("height") or 1) for o in given] or [1.0]
    wide = min(COLUMN * max(heights), 1.1 * min(heights))  # columns are all as wide as each other
    for o in given:
        o = dict(o)
        wanted = o.pop("model", None)
        if o.get("kind") == "column":
            w = wide / max(1e-6, float(o.get("height") or 1))
            o |= {"kind": "box", "model": [{"shape": "box", "size": [w, 1, w], "at": [0, 0.5, 0], "rot": [0, 0, 0], "tone": "clay"}]}
        elif isinstance(wanted, list):  # (its parts, built by hand)
            o |= {"kind": "box", "model": wanted}
        elif known := objects.landmark(str(o.get("name")), float(o.get("height") or 0)):  # (it looks like itself, whatever kind was given)
            own = objects.solid(objects.LANDMARKS[known][1])
            o |= {"kind": "box", "model": own["parts"]} if own else {"kind": objects.LANDMARKS[known][1]}
        elif o.get("kind") == "own":
            if made := objects.solid(wanted or ""):
                o |= {"kind": "box", "model": made["parts"]}
            else:
                wrong.append(f"there's no clay model of \"{wanted}\" (assets/objects/solids)")
        things.append(o)
    return {**slots, "objects": things}, [], wrong


def _series(slots: dict, series: list[dict]) -> tuple[dict | None, list]:
    """The measured series a chart shows, and its points in the years asked for."""
    data = slots.get("data") if isinstance(slots.get("data"), dict) else {}
    found = next((s for s in series if str(s["id"]).lower() == str(data.get("series", "")).strip().lower()), None)
    if not found:
        return None, []
    first, last = float(data.get("from", found["points"][0][0])), float(data.get("to", found["points"][-1][0]))
    return found, [p for p in found["points"] if first <= p[0] <= last]


def chart(slots: dict, series: list[dict]) -> tuple[dict, list[str]]:
    """A Stat Chart's details with the real series in them."""
    found, points = _series(slots, series)
    if not found:
        return dict(slots), [f"the chart names no series of the Short's (there are: {', '.join(s['id'] for s in series) or 'none'})"]
    if len(points) < 4:
        return dict(slots), ["the chart shows fewer than 4 points of its series"]
    years = [int(x) if float(x).is_integer() else x for x, _ in points]
    event = dict(slots.get("event") or {})
    want = event.pop("year", None)
    at = min(range(len(years)), key=lambda i: abs(years[i] - want)) if isinstance(want, (int, float)) else 0
    wrong = [] if 0 < at < len(years) - 1 else [f"the chart's event ({want}) must be inside the years it shows ({years[0]}-{years[-1]})"]
    marks = sorted({0, len(years) // 2, len(years) - 1})
    out = {k: v for k, v in slots.items() if k != "data"}
    return out | {"values": [float(v) for _, v in points], "dates": [str(y) for y in years], "event": {**event, "at": at},
                  "ticks": [{"at": i, "text": str(years[i])} for i in marks], "source": f"Source: {found.get('source') or 'the research'}"[:40]}, wrong


def relief_map(slots: dict, progress=print) -> tuple[dict, list[str], list[str]]:
    """A Red Relief shot's real piece of the world: the region, the place it starts from and the way to its end."""
    import relief

    out = {k: v for k, v in slots.items() if k not in ("region", "start", "to_place", "by")}
    try:
        relief.countries(slots["region"])
        start = research_fetch.place(slots.get("start") or "")
        if not start:
            return out, [], [f"there's no place called \"{slots.get('start')}\": name a real city and its country"]
        end, via = None, []
        if slots.get("to"):
            name = slots.get("to_place") or slots["to"]
            end = research_fetch.place(name)
            if not end:
                return out, [], [f"there's no place called \"{name}\": name a real city and its country (to_place)"]
            if slots.get("by") == "sea":
                via = relief.sea_way(start, end)
        progress("Making the map")
        made = relief.bake(slots["region"], start, end, via)
    except relief.ReliefError as e:
        return out, [], [f"the map can't be made: {e}"]
    return {**out, "map": made["map"]}, made["assets"], []


# --- drawing them ------------------------------------------------------------------------------------------

def timed(shots: list[dict], words: list[dict], voice_end: float, captions: bool = True) -> list[dict]:
    """The shots as the engine takes them: their frames, their moments' frames, their captions."""
    try:
        return timeline.shots(words, shots, voice_end, captions)
    except ValueError as e:
        raise PlanError(str(e)) from None


def problems(ready: list[dict]) -> list[str]:
    """What the engine says about the shots, before anything is drawn."""
    found = motion.plans(ready, progress=lambda m: None)
    return [f"shot {s['id']} ({s['composition']}): {p}" for s in ready for p in found[s["id"]].get("problems") or []]


def draw(ready: list[dict], folder: Path, progress=print) -> dict:
    """Every shot drawn into `folder` (those that haven't changed are kept): {"shots": [{"id", "video", "plan", "start",
    "end", "look", "problems", ...}]} in their order."""
    n = SIDE_BY_SIDE if motion.gl_mode() == "angle" else 1
    motion.versions()  # (once, before two renders ask for it at the same time)
    groups = [g for g in (ready[k::n] for k in range(n)) if g]
    with ThreadPoolExecutor(len(groups)) as pool:
        made = {m["id"]: m for part in pool.map(lambda g: motion.render(g, folder, 4 if n > 1 else None, progress), groups) for m in part}
    out = [{**made[s["id"]], "start": s["start"], "end": s["end"], "look": s["composition"],
            **({"scene": s["props"]["slots"]["scene"]} if s["props"]["slots"].get("scene") else {})} for s in ready]
    new = sum(m["made"] for m in out)
    progress(f"{new} of {len(out)} shots drawn" + (f", {len(out) - new} kept from before" if new < len(out) else ""))
    return {"shots": out}


def stills(wanted: list[tuple[dict, int, Path]], progress=print) -> list[Path]:
    """Single frames as PNGs: [(a shot as timed() gives it, the frame in it, where)]."""
    return motion.stills([{"id": f"{n}", "composition": s["composition"], "props": s["props"], "assets": s["assets"], "still": frame, "out": out}
                          for n, (s, frame, out) in enumerate(wanted)], progress)
