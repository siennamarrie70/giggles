"""
A storyboard's shots (agents/storyboard.py) as the films' plans (tools/onehabit_film.py): each shot's place with its
light, him and the others at their spots doing their actions, or an object alone; his shadow at his shoulder in its form and
with its power, when it recoils and ends; the bubbles at their times (tools/story_film.py), the red clock's time, the time
stamps, the rewind, and the narrator's line with the moment its beat word carries (beat_target: your choice of 2026-12-09,
the narrator back, in sync). Plain data: nothing is drawn here.

    plan(story, k, time) -> the plan of shot k (0 = the first); time: its timeline entry ({"seconds", "bubbles"})
    best_moment(plan)    -> its strongest second (a scene's still, the thumbnail)
"""

import onehabit_words as W

BURN = 1.8             # s: how long the shadow takes to burn away (onehabit_shadow's BURN and its eyes' last glow)
REFUSED_LEAST = 1.2    # s into a shot he can refuse it at the soonest
RECOILS = 1.3          # s its recoil and the piece breaking off need to be seen
ENDS = 1.7             # ...and its end at the Last Whisper
REWIND = 0.95          # s at the end of the cold open that run back
GOOD = ("results", "payoff", "new_life")   # (the parts of his new life)


def place_of(story: dict, pid: str) -> dict:
    return next((p for p in story.get("places") or [] if p.get("id") == pid), {"id": pid, "kind": "bedroom"})


def spec_of(place: dict, shot: dict) -> dict:
    """A place's spec for the engine, in this shot's light and weather (only those the place has)."""
    kind = place.get("kind") if place.get("kind") in W.PLACES else "bedroom"
    known = W.PLACES[kind]
    light = next((x for x in (shot.get("light"), place.get("light")) if x in known["lights"]), known["lights"][0])
    weather = next((x for x in (shot.get("weather"), place.get("weather")) if x in known["weather"]), "clear")
    spec = {"kind": kind, "light": light, "weather": weather}
    good = shot.get("stage") in GOOD   # (his new life: the mirror whole again, the room tidy)
    for extra in known["extras"]:
        if place.get(extra) and not (good and extra in ("cracked", "mess")):
            spec[extra] = True
    if kind == "bedroom" and place.get("lamp") is False:
        spec["lamp"] = False
    return spec


def is_denial(shot: dict) -> bool:
    """His transformation's shot in the stories of 2026-12-01: he denies his shadow (onehabit_shadow.Standoff)."""
    return shot.get("role") == "denied"


def is_look(shot: dict) -> bool:
    """The Look: he looks his shadow in the eye for the first time (onehabit_shadow.Look)."""
    return shot.get("role") == "look"


def is_fight(shot: dict) -> bool:
    """Two people fighting (onehabit_fight)."""
    return bool(W.own_clock(shot)) and not is_denial(shot) and not is_look(shot)


def shortest(shot: dict) -> float:
    """The least seconds a shot needs for what happens in it (its actions, its shadow recoiling or ending)."""
    back = REWIND if shot.get("rewind") else 0.0
    own = W.own_clock(shot)
    if own:
        return own[2] + back
    if shot.get("object"):
        return 1.8 + 0.25 * len(str(shot["object"].get("text") or "").replace("|", " ").split()) + back
    need = 0.0
    for p in [shot.get("him") or {}] + list(shot.get("others") or []):
        act = W.ACTIONS.get(p.get("action"))
        if act:
            need = max(need, act[3])
    bubbles, form = shot.get("bubbles") or [], shot.get("form")
    if bubbles:   # (its words come when what he does allows, and are read)
        need = max(need, W.first_words_at(shot, 0.5) + sum(W.read_seconds(b.get("text") or "") for b in bubbles) + 0.8)
        if (shot.get("him") or {}).get("action") == "walk_out":   # (he leaves once they're read)
            need += 1.4
    if form in ("resisted", "left_behind"):
        need = max(need, REFUSED_LEAST + BURN + 0.6)
        if (shot.get("him") or {}).get("action") == "resists":   # (it whispers, he pulls free, the phone down, it burns)
            its = [b for b in bubbles if b.get("who") == "shadow"]
            need = max(need, 0.5 + sum(W.read_seconds(b.get("text") or "") for b in its) + 3.2)
    if form == "appears":
        need = max(need, W.APPEARS_AT + 2.6)
    if form == "feeds" and (shot.get("power") or [0, 0])[1] > (shot.get("power") or [0, 0])[0]:
        need = max(need, W.SWELLS_AT + 2.2)
    if form in ("refused", "last"):   # (he answers it, or its whisper is read: then it recoils, or ends)
        after = RECOILS if form == "refused" else ENDS + 0.6
        if not bubbles:
            need = max(need, REFUSED_LEAST + after)
        elif bubbles[-1].get("who") == "shadow":
            need += after
        else:
            need += max(0.0, after - 0.8)
        if (shot.get("him") or {}).get("action") == "resists":
            its = [b for b in bubbles if b.get("who") == "shadow"]
            need = max(need, 0.5 + sum(W.read_seconds(b.get("text") or "") for b in its) + 3.2)
    if shot.get("hook"):   # (the dark, then the light on him)
        need = max(need, W.HOOK_LIGHT + 1.2)
    return need + back


def _burn_at(shot: dict, seconds: float, bubbles: list[dict]) -> float:
    """When his shadow starts burning away: as he answers it (his first words after its whisper), in time to be gone."""
    his = next((b["start"] for b in bubbles if b.get("who") == "him"), None)
    at = his + 0.4 if his is not None else 0.5 * seconds
    return round(max(REFUSED_LEAST, min(at, seconds - BURN - 0.3)), 3)


def streak(shots: list[dict], k: int) -> int:
    """How many days are crossed off on his calendar in shot k: six at first; none once he's given in, coming back a
    little with every try; six again after his denial."""
    if any(s.get("role") == "denied" for s in shots[:k]) or shots[k].get("stage") in ("results", "payoff", "new_life"):
        return 6
    last = next((j for j in range(k - 1, -1, -1) if (shots[j].get("him") or {}).get("action") == "gives_in"), None)
    return 6 if last is None else min(5, (k - last - 1) // 2)


def _turn_at(form: str, seconds: float, bubbles: list[dict]) -> float:
    """When it recoils (refused, or at its end): as he answers it, else once its whisper has been read."""
    its = [b for b in bubbles if b.get("who") == "shadow"]
    his = next((b["start"] for b in bubbles if b.get("who") == "him" and (not its or b["start"] > its[0]["start"])), None)
    at = his + 0.35 if his is not None else its[-1]["end"] + 0.1 if its else 0.4 * seconds
    return round(max(REFUSED_LEAST, min(at, seconds - (RECOILS if form == "refused" else ENDS + 0.4))), 3)


def _start(shots: list[dict], k: int) -> float:
    """When the Shadow comes in shot k (s): -1 when it's there from the start (it was in the shot before), 0 at once."""
    shot, form = shots[k], shots[k]["form"]
    before = shots[k - 1] if k else None
    there = bool(before and before.get("form") in ("watch", "whisper", "pull", "grin", "feeds", "appears", "refused")
                 and before.get("place") == shot.get("place") and shot.get("enter") != "fade" and not before.get("object"))
    if shot.get("hook"):   # (the hook: its eyes open in the dark as the film starts)
        return 0.0
    return -1.0 if form in ("grin", "feeds", "refused", "ignored", "last") or \
        (there and form in ("watch", "whisper", "pull")) else 0.0 if form in ("pull", "resisted", "left_behind") else \
        W.APPEARS_AT if form == "appears" else 0.3


# --- the narrator's beat (2026-12-09): the word of his line the shot's own moment lands on --------------------------------------
SHADOW_IN = {"appears": 1.9}   # s from its coming to its first words (onehabit_words.first_words_at: APPEARS_AT + 1.9)
SHADOW_IN_LEAST = W.SHADOW_LEAD - 0.3


def beat_seen(shot: dict, target: str | None) -> float:
    """How long a shot must go on after its beat word for the moment it carries to be seen."""
    return {"stamp": 1.2, "shadow": 1.0, "burn": BURN + 0.3,
            "turn": RECOILS if shot.get("form") == "refused" else ENDS + 0.4}.get(target, 0.0)


def shadow_in(shot: dict) -> float:
    """How long after the Shadow comes out of the dark its first words can come."""
    return SHADOW_IN.get(shot.get("form"), SHADOW_IN_LEAST)


def beat_target(shots: list[dict], k: int) -> str | None:
    """What of shot k lands on its narrator's beat word: "stamp" (its time stamp pops in), "shadow" (it comes out of the
    dark), "turn" (it recoils, a piece breaking off at his refusal, or ends at the Last Whisper) or "burn" (it burns away);
    None when the shot has none of them (or beats of its own: the hook, The Look, his denial, a fight)."""
    shot = shots[k]
    if shot.get("hook") or is_look(shot) or is_denial(shot) or is_fight(shot):
        return None
    if shot.get("stamp"):
        return "stamp"
    form = shot.get("form")
    if shot.get("object") or not shot.get("him") or form not in W.SHADOW_FORMS:
        return None
    if form in ("appears", "watch", "whisper") and _start(shots, k) > 0:
        return "shadow"
    if form in ("refused", "last") and shot.get("power") is not None:
        return "turn"
    if form == "resisted" and (shot.get("him") or {}).get("action") != "resists":
        return "burn"
    return None


def answered(shot: dict, target: str | None) -> bool:
    """Does the shot's own talk carry its moment (his refusal's words, its last whisper): then that's when it comes, not on
    the narrator's beat word."""
    who = ("him", "shadow") if target == "turn" else ("him",) if target == "burn" else ()
    return any(b.get("who") in who for b in shot.get("bubbles") or [])


def _on_beat(out: dict, shots: list[dict], k: int, voice: dict) -> None:
    """The shot's moment moved onto his beat word, where it can be: a recoil or a burn only when nothing said in the shot
    carries it (his "No." does: it stays on his words), never so late it can't be seen."""
    beat = voice.get("beat_at")
    if beat is None:
        return
    target, seconds = beat_target(shots, k), float(out["seconds"])
    shadow = next((p for p in out["people"] if p.get("who") == "shadow"), None)
    if target == "stamp":
        out["stamp_at"] = round(max(0.0, min(beat - 0.05, seconds - 1.2)), 3)
    elif target == "shadow" and shadow:
        its = [b["start"] for b in out["bubbles"] if b.get("who") == "shadow"]
        if not its or beat + shadow_in(shots[k]) <= its[0] + 0.05:
            shadow["start"] = round(max(0.0, beat - (0.0 if shadow["action"] == "appears" else 0.1)), 3)
    elif target == "turn" and shadow and shadow.get("turn_at") is not None:
        form = shadow["action"]
        if not answered(shots[k], "turn") and REFUSED_LEAST <= beat <= seconds - beat_seen(shots[k], "turn") + 1e-6:
            shadow["turn_at"] = round(beat, 3)
            if form == "last":
                shadow["end_at"] = round(min(beat + 0.6, seconds - ENDS + 0.3), 3)
    elif target == "burn" and shadow and shadow.get("burn_at") is not None:
        if not answered(shots[k], "burn") and REFUSED_LEAST <= beat <= seconds - beat_seen(shots[k], "burn") + 1e-6:
            shadow["burn_at"] = round(beat, 3)


def _shadow(shots: list[dict], k: int, seconds: float, bubbles: list[dict]) -> dict:
    """The Shadow in shot k: its form, its power through it, when it comes, recoils, swells or ends."""
    shot, form = shots[k], shots[k]["form"]
    out = {"who": "shadow", "action": form, "start": _start(shots, k)}
    if form == "resisted" and (shot.get("him") or {}).get("action") != "resists":
        out["burn_at"] = _burn_at(shot, seconds, bubbles)
    if shot.get("power") is None or form in ("grin", "resisted", "left_behind"):   # (a story of 2026-12-01)
        return out
    p0, p1 = (float(p) for p in shot["power"])
    out["power"] = [p0, p1 if form in ("feeds", "refused", "last") else p0]
    if form == "feeds" and p1 > p0:
        out["turn_at"] = W.SWELLS_AT
    if form in ("refused", "last"):
        out["turn_at"] = _turn_at(form, seconds, bubbles)
    if form == "last":
        out["end_at"] = round(min(out["turn_at"] + 0.6, seconds - ENDS + 0.3), 3)
        out["ending"] = shot.get("ending") if shot.get("ending") in W.ENDINGS else "ash"
    return out


def plan(story: dict, k: int, time: dict) -> dict:
    """Shot k's plan for tools/onehabit_film.py, at its timeline's length and bubble times."""
    shots = story["shots"]
    shot = shots[k]
    out = _plan(story, k, time)
    for b in out["bubbles"]:   # (its whisper as big as its power)
        if b.get("who") == "shadow" and shot.get("power"):
            b["power"] = float(shot["power"][1 if shot.get("form") == "feeds" else 0])
    if shot.get("stamp"):
        out["stamp"] = shot["stamp"]
    if shot.get("rewind"):
        out["rewind"] = REWIND
    if shot.get("hook"):   # (the hook: the dark and its eyes until the light comes on)
        out["hook"] = W.HOOK_LIGHT
    if shot.get("crowd") and not out.get("object"):
        out["crowd"] = shot["crowd"]
    voice = time.get("voice")
    if voice:   # (the narrator's line: its words' times in the shot, for his captions; its beat carries the shot's moment)
        at = float(voice["at"])
        out["voice"] = {"text": voice["text"], "at": at, "end": round(at + float(voice["end"]), 3),
                        "words": [round(at + float(w), 3) for w in voice["words"]]}
        _on_beat(out, shots, k, voice)
    return out


def _plan(story: dict, k: int, time: dict) -> dict:
    shots = story["shots"]
    shot = shots[k]
    seconds = float(time["seconds"])
    bubbles = [dict(b) for b in time.get("bubbles") or []]
    if is_look(shot):
        return {"place": {"kind": W.STANDOFF_PLACE}, "seconds": seconds, "framing": "wide", "move": "still",
                "people": [{"who": "him", "action": "looks"},
                           {"who": "shadow", "action": "look", "power": [float(p) for p in shot.get("power") or (10, 10)]}],
                "bubbles": bubbles, "standoff": W.own_clock(shot)[1], "seed": k}
    if shot.get("object"):
        return {"place": spec_of(place_of(story, shot.get("place")), shot), "object": dict(shot["object"]), "seconds": seconds,
                "framing": "close", "move": "still", "people": [], "bubbles": [], "seed": k}
    if is_denial(shot):
        return {"place": {"kind": W.STANDOFF_PLACE}, "seconds": seconds, "framing": "wide", "move": "still",
                "people": [{"who": "him", "action": "denies"}, {"who": "shadow", "action": "denied"}],
                "bubbles": bubbles, "standoff": W.standoff_times(shot.get("bubbles") or [])[1]}
    place = place_of(story, shot.get("place"))
    cast = {c["id"]: c for c in story.get("cast") or []}
    people = []
    him = shot.get("him")
    if him:
        person = {"who": "him", "action": him.get("action") or "stand_idle", "at": him.get("at"),
                  "eyes": him.get("eyes") or "", "marks": list(him.get("marks") or [])}
        if him.get("fit"):
            person["build"] = "fit"
        for x in ("thing", "how", "words"):
            if him.get(x):
                person[x] = him[x]
        if person["action"] == "resists":   # (he pulls free once its whisper has been read, then answers it)
            its = [b for b in bubbles if b.get("who") == "shadow"]
            read = its[-1]["end"] - 0.15 if its else 2.4
            person["refuse_at"] = round(max(1.1, min(read, seconds - 3.0)), 3)
        people.append(person)
    for o in shot.get("others") or []:
        people.append({"who": o["who"], "action": o.get("action") or "stand_idle", "at": o.get("at"),
                       "eyes": o.get("eyes") or "", "marks": list(o.get("marks") or []),
                       "look": (cast.get(o["who"]) or {}).get("look") or {},
                       **({"thing": o["thing"]} if o.get("thing") else {})})
    if him and shot.get("form") in W.SHADOW_FORMS:
        people.append(_shadow(shots, k, seconds, bubbles))
    out = {"place": spec_of(place, shot), "seconds": seconds, "framing": shot.get("framing") or "wide",
           "move": shot.get("move") or "still", "people": people, "bubbles": bubbles, "seed": k}
    if is_fight(shot):
        out["points"] = W.own_clock(shot)[1]
    if out["place"].get("calendar"):
        out["streak"] = streak(shots, k)
    clock = W.clock_words(shot.get("clock"))
    if clock and W.PLACES[out["place"]["kind"]]["clock"]:
        out["clock"] = clock
    return out


def best_moment(plan_: dict) -> float:
    """The strongest second of a shot: its first bubble read in, him arrived when he walks in, the rage's slam, his
    refusal; the hook's, once its light is on."""
    at = _best(plan_)
    if plan_.get("hook"):
        at = max(at, min(float(plan_["seconds"]) - 0.2, float(plan_["hook"]) + 0.6))
    return at


def _best(plan_: dict) -> float:
    seconds = float(plan_["seconds"])
    bubbles = plan_.get("bubbles") or []
    if plan_.get("object"):
        return 0.75 * seconds
    if any(p.get("action") == "looks" for p in plan_["people"]):   # (The Look: its eyes falter)
        return min(seconds - 0.3, W.time_of(plan_["standoff"], 4.3))
    if plan_.get("standoff"):   # (his last words, as he steps forward)
        return min(seconds - 0.3, (bubbles[-1]["start"] + 0.5) if bubbles else 0.6 * seconds)
    if plan_.get("points"):   # (a fight: the blow landing)
        part = next((p["action"] for p in plan_["people"] if p.get("action") in W.FIGHTS), "fight_end")
        return min(seconds - 0.2, W.time_of(plan_["points"], {"fight_swing": 1.6, "fight_trade": 2.95}.get(part, 4.75)))
    him = next((p for p in plan_["people"] if p.get("who") == "him"), {})
    act = him.get("action")
    if act == "rage":
        return min(seconds - 0.2, 1.75)
    if act in ("walk_in",) and not bubbles:
        return min(seconds - 0.2, W.WALK_IN + 0.4)
    if act == "walk_out":
        return 0.25 * seconds
    if act == "oversleeping":
        return min(seconds - 0.2, 3.3)
    at = (bubbles[0]["start"] + 0.6) if bubbles else 0.6 * seconds
    return max(0.3, min(seconds - 0.2, max(at, 0.9)))
