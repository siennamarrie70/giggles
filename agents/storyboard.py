"""
Agent 3's first step, the storyboard: from the script's own shots (agents/story.py moments_of: your script writer's prompt of
2026-12-02, each shot's VISUAL, SOUND, FEEL and lines word for word) Gemini chooses the film's pictures from the menu the
films can draw, nothing else (tools/onehabit_words.py; tools/onehabit_film.py draws them):

  - its places: which of the menu's places this story happens in, each with its light;
  - the people round him (the cast), each with their own colours and hair; he is always the same figure;
  - a picture for every shot, in order: its place and light, what he does (what's in his hand, how strong he is by now), who
    else is there and what they do, a crowd behind them; or a close-up of an object with the script's own words and numbers;
    the framing and the camera, the time on the red clock, what the picture shows (the Reviewer checks the drawing against it);
  - nine chapter names, the thumbnail's shot and words (white and yellow), how the Shadow ends (the Last Whisper), the
    description and the tags.

Code does the rest: the shot's bubbles and its speakers, the Shadow's part and power in each shot (agents/story.py
shadow_part: its First Appearance, The Look, a piece off at every refusal, the Last Whisper), his body as it changes, the
twin shots' same framing (and place), the time stamps, the rewind after the cold open.

It gets the script, your character's description word for word (prompts/look_onehabit.txt.enc) and the menu. check() holds
the answer to them: every shot has its picture in order, every action has somewhere it can happen in its place, nobody under
fifteen, a high-school hero's own rules, the channel's rules. Small things code fixes itself; problems go back to Gemini with
its storyboard, at most TRIES times. What a shot needed that the menu doesn't have is listed (story["missing"]): the closest
is drawn.

(The silhouette stories' storyboard, before 2026-12-01, is in git's history; their films still draw as they were.)

Usage:
    python -m agents.storyboard script.json --out boarded.json
"""

import argparse
import difflib
import hashlib
import json
import re
import sys
from pathlib import Path

import llm
import onehabit_board as OB
import onehabit_words as W
from agents import story as story_agent
from agents.base import act, log

TRIES = 3
PLACES = (6, 18)                 # places a long story is designed with
SHORT_PLACES = (3, 10)           # ...a Short
CAST_MOST = story_agent.PEOPLE_MOST
OTHERS_MOST = 2
SHOWS_MOST = 240
PLACE_SHARE = 0.50               # the most of a film's shots one place may hold
FADES_MOST = 12                  # shots that come in through black (time passing)
SAME_MOST = 2                    # shots in a row with the same place, action and framing, at most
OBJECT_SHARE = 0.34              # the most of a film's shots that are objects alone
STAGES = story_agent.STAGES
STAGE_NAMES = story_agent.STAGE_NAMES
HERO = story_agent.HERO_WORDS | {"narrator"}
COMPUTER = ("typing", "frustrated", "rage", "regret")   # (what needs his computer on the desk)
NOT_HIS = ("shoves",)                                   # (he never starts it)
ALIASES = {  # words Gemini may use for the menu's actions
    "idle": "stand_idle", "standing": "stand_idle", "stand": "stand_idle", "talking": "stand_idle", "talk": "stand_idle",
    "listening": "stand_idle", "walking": "walk_in", "walk": "walk_in", "leaving": "walk_out", "entering": "walk_in",
    "sitting": "sits", "sit": "sits", "sad": "sit_sad", "slumped": "sit_sad", "sleeping": "asleep",
    "sleep": "asleep", "phone": "scrolling", "on_the_phone": "on_phone", "texting": "on_phone", "running": "run",
    "jogging": "run", "lifting": "curls", "dumbbells": "curls", "training": "curls", "workout": "press",
    "pointing": "accuse", "arguing": "protest", "shouting": "furious", "angry": "furious", "crossed_arms": "arms_crossed",
    "working": "typing", "computer": "typing", "reading": "reads", "writing": "journals", "journaling": "journals",
    "asleep_desk": "collapse", "shock": "shocked", "stress": "stressed", "facepalm": "regret", "slam": "rage",
    "waking": "oversleeping", "snooze": "snoozing", "hiding": "hides", "tears": "crying", "recording": "filming",
    "laugh": "laughing", "afraid": "scared", "frightened": "scared", "floor": "sits_crying", "drinking": "drinks",
    "smoking": "smokes", "vaping": "vapes", "eating": "eats", "gaming": "games", "coughing": "coughs", "falling": "trips",
    "falls": "trips", "punching": "heavy_bag", "boxing": "heavy_bag", "skipping": "skips", "meditating": "meditates",
    "cooking": "cooks", "serving": "serves", "carrying": "carries", "driving": "drives", "clapping": "claps",
    "cheering": "cheers", "hugging": "hugs", "shaking_hands": "handshake", "mirror": "at_mirror", "shower": "cold_shower",
    "looking_out": "looks_out", "whispering": "whispers", "calling": "calls", "phone_call": "calls"}
LOOKS = (  # (a look for someone the storyboard forgot, or left alike: by the words of their role, else in turn)
    (r"wife|girlfriend|fianc|partner", {"top": "sweater", "colour": "rose", "hair": "long", "hair_colour": "brown"}),
    (r"mother|mom|mum", {"top": "sweater", "colour": "plum", "hair": "bun", "hair_colour": "grey"}),
    (r"father|dad", {"top": "sweater", "colour": "brown", "hair": "short", "hair_colour": "grey", "extras": ["glasses"]}),
    (r"sister", {"top": "hoodie", "colour": "pink", "hair": "ponytail", "hair_colour": "auburn"}),
    (r"brother", {"top": "hoodie", "colour": "blue", "hair": "curly", "hair_colour": "black"}),
    (r"boss|manager|ceo|director|owner", {"top": "suit", "colour": "charcoal", "hair": "short", "hair_colour": "grey"}),
    (r"coach|trainer", {"top": "hoodie", "colour": "navy", "extras": ["cap"]}),
    (r"doctor|nurse", {"top": "coat", "colour": "white", "hair": "short", "hair_colour": "brown", "extras": ["glasses"]}),
    (r"teacher|principal", {"top": "sweater", "colour": "olive", "hair": "bun", "hair_colour": "brown", "extras": ["glasses"]}),
    (r"landlord|neighbou?r", {"top": "sweater", "colour": "olive", "extras": ["cap"]}),
    (r"bully|tormentor", {"top": "hoodie", "colour": "brick", "extras": ["cap"]}),
    (r"friend", {"top": "hoodie", "colour": "maroon"}),
    (r"rival|colleague|co-?worker", {"top": "sweater", "colour": "blue", "hair": "short", "hair_colour": "black"}))
SPARE_COLOURS = ("maroon", "mustard", "purple", "brick", "navy", "forest", "orange", "blue", "olive", "grey")
ENUM_MOST = 12   # values a list in the answer's schema may have; a longer one is a name from the menu (schema())
PHONE_SHOWS = ("message", "notification", "balance", "screen_time", "comments", "order", "delete", "invitations", "counter",
               "calls")   # (onehabit_closeups.PHONE)
OBJECT_ROWS = {"notebook": 6, "phone": 4}      # (the rows a list on it can have, "|" between them)
OBJECT_CHARS = 48                              # ...and letters in all (a list: in each row)


def _clean(text) -> str:
    return " ".join(str(text or "").replace("’", "'").replace("‘", "'").split())


def _word(v) -> str:
    return "_".join(str(v or "").strip().lower().replace("-", " ").replace("'", "").split())


def _id(v, fallback: str = "x") -> str:
    w = re.sub(r"[^a-z0-9_]", "", _word(v))[:24].strip("_")
    return w or fallback


def story_key(story: dict) -> str:
    return hashlib.sha1(str(story.get("title") or "").encode("utf-8")).hexdigest()[:6]


def _places_for(story: dict) -> tuple[int, int]:
    return SHORT_PLACES if story.get("form") == "short" else PLACES


def _crowds(story: dict) -> set[str]:
    """The people of a script who are a group and say nothing (a crowd behind him, never one of the cast)."""
    spoken = {b["who"] for x in story["lines"] for b in x.get("bubbles") or []}
    return {p["id"] for p in story.get("people") or [] if p["id"] not in spoken and W.GROUPS.search(
        f"{p['name'] if p.get('name') else ''} {p['id'].replace('_', ' ')}")}


# --- what Gemini gets --------------------------------------------------------------------------------------------------------
def library(school: bool = False) -> str:
    """The menu in words: everything a storyboard can be made of."""
    out = ["PLACES (kind: what it is; its lights; its spots, each with the kind of spot it is):"]
    for k, p in W.PLACES.items():
        if school and k in W.ADULT_PLACES:
            continue
        extra = "".join(f"; {e}: true or false" for e in p["extras"])
        out.append(f"- {k}: {p['what']}; light: {', '.join(p['lights'])}"
                   + (f"; weather: {', '.join(p['weather'])}" if len(p["weather"]) > 1 else "") + extra
                   + "; spots: " + ", ".join(f"{n} ({what})" for n, what in p["spots"].items())
                   + ("; it shows the red clock" if p["clock"] else ""))
    out += ["", "ACTIONS (what someone does; the kinds of spot it's done at; * = anyone, the others only him):"]
    for a, (kinds, what, who, _least) in W.ACTIONS.items():
        if school and a in W.SCHOOL_NEVER_DO:
            continue
        only = (" (only in a gym)" if a in W.GYM_ONLY else f" (only in: {', '.join(W.FLOOR_PLACES)})" if a == "sits_crying"
                else f" (only in: {', '.join(W.BOOK_PLACES)})" if a == "hugs_books" else "")
        out.append(f"- {a}{'*' if who == 'any' else ''}: {what}; at: {', '.join(kinds)}{only}")
    things = [x for x in W.THINGS if not (school and x in W.SCHOOL_NEVER_HOLD)]
    out += ["", "thing (in their hand, for drinks, smokes, eats, offers, hands_over, pours_out, carries...): " + ", ".join(things),
            "how (his training: " + ", ".join(W.TRAINING) + "): " + ", ".join(W.HOW),
            "words (writes_wall): the words he writes, at most 4",
            "crowd (people behind everyone): " + "; ".join(f"{k} ({v})" for k, v in W.CROWDS.items()),
            "EYES: " + ", ".join(f"{k} ({v})" for k, v in W.EYES.items()) + "; empty: the action's own (mostly).",
            "MARKS (at most 2): " + "; ".join(f"{k} ({v})" for k, v in W.MARKS.items()),
            "framing: " + "; ".join(f"{k} ({v})" for k, v in W.FRAMINGS.items()),
            "move: " + "; ".join(f"{k} ({v})" for k, v in W.MOVES.items()),
            "enter: " + "; ".join(f"{k} ({v})" for k, v in W.ENTER.items()),
            "", "OBJECTS (a close-up of one, alone, instead of a place and people):"]
    out += [f"- {k}: {what}" for k, what in W.OBJECTS.items()]
    out += ["  Its fields: show (a phone's: " + ", ".join(PHONE_SHOWS) + "); text (its words or number, the script's own; a "
            "list's rows with | between them); label (a short word beside it); from (the number it counts from, to the one in "
            "its text); n (how many: tally marks, plates, crossed days, things in a pile, tenths of a jar); thing (what's "
            "counted or ordered); good (true in the good part of the story: its light and colours); cracked (a phone's glass)",
            "", "PEOPLE'S LOOKS: top: " + ", ".join(f"{k} ({v})" for k, v in W.TOPS.items())
            + "; colour: " + ", ".join(W.COLOURS) + "; hair: " + ", ".join(W.HAIRS) + "; hair_colour: "
            + ", ".join(W.HAIR_COLOURS) + "; extras: " + ", ".join(W.EXTRAS)]
    return "\n".join(out)


PARTS = {"appears": "its First Appearance", "tempts": "tempts him", "wins": "he gives in to it", "look": "THE LOOK (code draws it)",
         "refused": "he refuses it", "ignored": "small, ignored", "last": "THE LAST WHISPER",
         "hook": "THE HOOK: it speaks first, at his shoulder in the dark (code draws the dark and the light)"}


def _numbered(story: dict) -> str:
    """The script's shots for Gemini, under their scenes: k. [tag] what we see | camera | sound | who is in it | the Shadow's
    part | its lines."""
    names = {p["id"]: p.get("name") or p["id"] for p in story.get("people") or []}
    crowds, rows, scene = _crowds(story), [], None

    def line(b):
        return f"{b['who']} {'whispers' if b['kind'] == 'whisper' else b['kind'] + 's'} \"{b['text']}\""
    for k, x in enumerate(story["lines"]):
        if x.get("scene") != scene:
            scene = x.get("scene")
            rows.append(f"\nSCENE {scene} ({STAGE_NAMES.get(x.get('stage'), '').lower()}; {x.get('heading') or ''}"
                        + (f"; day {x['day']}" if x.get("day") else "") + f"; light: {x.get('palette') or ''})")
        who = [w for w in x.get("who") or [] if w not in crowds]
        group = [names.get(w, w) for w in x.get("who") or [] if w in crowds]
        role = x.get("role") or ""
        rows.append(f"{k + 1}. [{x.get('tag') or ''}] {x['text']} | camera: {x.get('camera') or ''} | sound: {x.get('sound') or ''}"
                    f" | in it: {', '.join(who) if who else 'nobody (an object or a place)'}"
                    + (f", a crowd ({', '.join(group)})" if group else "")
                    + (f" | the Shadow: {PARTS.get(role, role)}" if role else "")
                    + (f" | twin of {x['twin_of'] + 1}" if x.get("twin_of") is not None else "")
                    + (" | " + "; ".join(line(b) for b in x["bubbles"]) if x.get("bubbles") else ""))
    return "\n".join(rows)


def _people_text(story: dict) -> str:
    crowds = _crowds(story)
    people = [p for p in story.get("people") or [] if p["id"] not in crowds]
    looks = {c["name"]: c["look"] for c in (story.get("bible") or {}).get("cast") or []}
    return ("; ".join(f"{p['id']} ({p['role']}" + (f"; {looks[p['name']]}" if looks.get(p.get("name")) else "") + ")"
                      for p in people) if people else "(none: only him)")


def system(story: dict, recent: list[dict] | None = None) -> str:
    """What Gemini is told: its job, your character's description word for word, the script's shots, the menu, the rules."""
    import prompts

    look = prompts.load("look_onehabit")
    low, high = _places_for(story)
    school = story_agent.school_story(story)
    upright = (" This film is a Short: 45-90 seconds, drawn upright (9:16) for phones: mostly one or two people in a shot, "
               "medium and close framings, never three people." if story.get("form") == "short" else "")
    n = len(story["lines"])
    return f"""You are the storyboard artist of a YouTube channel of animated transformation films.{upright} There's no
narrator: the film shows the story in pictures drawn entirely in code, and what people say appears in bubbles over their heads
(code draws them, from the lines below). The places, the actions, the objects, the eyes and the marks listed below are all the
films can draw, and nothing else exists. The script is fixed: you choose, for every one of its shots, which of them shows it
best.

THE CHARACTER, in the channel owner's own words:
\"\"\"
{look}
\"\"\"

THE HERO ("him"{f": {story['hero']['name']}" if (story.get("hero") or {}).get("name") else ""}) is always the same figure, drawn the same way. The
people round him are the same figure in other colours. Never describe looks in shows: say what they do and where.

THE SHADOW is his habit: a floating black head with red eyes, only ever right behind him at his shoulder (in a mirror: at his
reflection's). Code draws it in every shot that says its part, with its power: never put it in the cast or in an action.
Give the place and what he does for its shots like any other. His First Appearance and the Final Mirror are at the bathroom's
mirror (action at_mirror). THE LOOK is drawn by code in its own dark room: answer it like any other shot. At his desk he can
be pulled by it (action pulled, when it tempts him), give in (gives_in) or resist it (resists, when he refuses it).

THE STORY: "{story['title']}". {story.get('logline') or ''}
Its nine parts, in order: {', '.join(f"{k} ({STAGE_NAMES[k].lower()})" for k in STAGES)}.

THE SCRIPT'S SHOTS, in order (who: him, or someone's id):
{_numbered(story)}

THE PEOPLE (their ids are fixed: the lines name them): {_people_text(story)}

WHAT YOU DESIGN
1. places ({low}-{high}): the ones this story happens in, each one of the menu's kinds (a kind can be used more than once: his
   room before, his room now). id: a short name; name: what it is in a few words; light: its usual light (a shot can change
   it); weather and its extras (computer, calendar, cracked, mess, notice, parcels) where the kind has them. The same location
   in the script is the same place.
2. cast (0-{CAST_MOST}): the people round him, with their ids exactly (above), as the script describes them. Each looks different
   from the others at a glance: another colour (never teal: that's his), other hair.
3. shots: exactly {n}, one for every shot of the script, in order (line: its number):
   - either object: a close-up of one thing alone (a phone's screen, a clock, a scale, a fridge...), when the script's shot is
     of a thing and nobody speaks in it; with the script's own words and numbers on it;
   - or a place and people: place (a place's id), action (what he does; none only when he isn't in the shot), at (his spot, or
     empty), eyes, marks, thing (in his hand), how (his training: fails at first, strains, strong at the end), words (what he
     writes on a wall), others (everyone else in the shot, each with what they do, their spot or empty, eyes, marks, thing),
     crowd (when the script has a crowd or a group there).
   - light, weather: empty for the place's own, or this shot's; clock: the time on the red clock when it's in the place and the
     shot has a time ("2:47"), else empty; framing, move, enter;
   - shows: what the picture shows, in one plain sentence (the reviewer checks the drawing against it);
   - wish: what this shot needed that the menu doesn't have, in a few words, else empty (the closest is drawn).
   How to choose: show exactly what the script's shot says, with the action that's nearest to it. Whoever speaks is in the
   picture. A twin has the framing of the shot it mirrors, in the same place, with the opposite action. Vary the framing from
   shot to shot (wide to show the place, medium for what they do, close for his eyes at the turns), never the same place,
   action and framing more than {SAME_MOST} shots running. enter fade where time passes (at most {FADES_MOST} in the film).
   Nobody can be with him in bed. A fight is always two people, him and one other, both with the same fight_... action (the
   Shadow never fights): fight_swing, then fight_trade, then fight_end, a shot each or fight for all of it in one; a shove is
   the other one's action shoves and his shoved.
4. chapters: nine short names (2-5 words), one for each part in order: the film's YouTube chapters.
5. thumbnail: the shot (its number) that makes a stranger click (him in it, doing what the story is about: a strong
   moment) and its words, always laid out the same way: lead (white, one line: 1-3 short words, 18 letters at most)
   and punch (yellow and big, on two lines: 1-3 words, 16 letters at most): together they make a stranger need to
   know. This story's own words.
6. ending: how the Shadow ends at the Last Whisper, the one that fits this story and its place (mirror: only when he's at the
   bathroom's mirror; sunlight: not at night): {'; '.join(f"{k} ({v})" for k, v in W.ENDINGS.items())}.
7. description: 2-3 sentences for YouTube: what the story is about and its stakes, not its ending; no links or hashtags.
   tags: 6-12 search words.

THE MENU (nothing else exists; use these words exactly)
{library(school)}

ALWAYS: {story_agent.kids_rule(story, short=True)}; {"a high-school hero: no alcohol, smoking, drugs, betting or romance anywhere; " if school else ""}nothing
explicit; no gore, weapons or self-harm; no fighting with the Shadow; no real brands, people or places by name.""" + _learned()


def _learned() -> str:
    """What the Reviewer has taught the storyboard (recurring problems in the films), if anything."""
    try:
        from agents.base import taught

        text = taught("visuals")   # (Agent 3's lessons: its storyboard's)
    except Exception:   # (the database out of reach: the storyboard is made without them)
        return ""
    return ("\n\n" + text) if text else ""


def schema(school: bool = False) -> dict:
    s = {"type": "string"}

    def one_of(values, about=""):
        values = list(values)
        if len(values) > ENUM_MOST:   # (a long list is a name from the menu, which code checks: Gemini refuses a schema
            # with too much branching, "400 ... too much branching for serving", seen 2026-12-09 with the whole menu)
            return {"type": "string", "description": (f"{about}; " if about else "") + "a name from the menu above"}
        return {"type": "string", "enum": values, **({"description": about} if about else {})}
    marks = {"type": "array", "items": one_of(W.MARKS), "description": "at most 2"}
    eyes = one_of([""] + list(W.EYES), "empty: the action's own")
    things = one_of([""] + [x for x in W.THINGS if not (school and x in W.SCHOOL_NEVER_HOLD)])
    actions = [a for a in W.ACTIONS if not (school and a in W.SCHOOL_NEVER_DO)]
    place = {"type": "object", "properties": {
        "id": s, "name": s, "kind": one_of(k for k in W.PLACES if not (school and k in W.ADULT_PLACES)), "light": one_of(W.LIGHTS),
        "weather": one_of(("clear", "rain")), "computer": {"type": "boolean"}, "calendar": {"type": "boolean"},
        "cracked": {"type": "boolean"}, "mess": {"type": "boolean"}, "notice": {"type": "boolean"}, "parcels": {"type": "boolean"}},
        "required": ["id", "name", "kind", "light"]}
    cast = {"type": "object", "properties": {
        "id": s, "role": s, "top": one_of(W.TOPS), "colour": one_of(W.COLOURS), "hair": one_of(W.HAIRS),
        "hair_colour": one_of(W.HAIR_COLOURS), "extras": {"type": "array", "items": one_of(W.EXTRAS)}},
        "required": ["id", "role", "top", "colour", "hair", "hair_colour", "extras"]}
    person = {"type": "object", "properties": {
        "who": {"type": "string", "description": "a cast id"},
        "action": one_of([a for a in actions if W.ACTIONS[a][2] == "any"] + ["fight"]),
        "at": {"type": "string", "description": "a spot of the place, or empty"}, "eyes": eyes, "marks": marks, "thing": things},
        "required": ["who", "action"]}
    thing = {"type": "object", "properties": {
        "kind": one_of(W.OBJECTS), "show": one_of([""] + list(PHONE_SHOWS)), "text": s, "label": s, "from": s,
        "n": {"type": "integer"}, "thing": things, "good": {"type": "boolean"}, "cracked": {"type": "boolean"}},
        "required": ["kind"]}
    shot = {"type": "object", "properties": {
        "line": {"type": "integer", "description": "the shot's number"}, "object": thing,
        "place": {"type": "string", "description": "a place's id"},
        "light": one_of([""] + list(W.LIGHTS), "empty, or this shot's light"),
        "weather": one_of(["", "clear", "rain"]), "clock": {"type": "string", "description": "a time (2:47), or empty"},
        "action": one_of(["none"] + actions + ["fight"]), "at": {"type": "string", "description": "his spot, or empty"},
        "eyes": eyes, "marks": marks, "thing": things, "how": one_of([""] + list(W.HOW)), "words": s,
        "others": {"type": "array", "items": person}, "crowd": one_of([""] + list(W.CROWDS)),
        "framing": one_of(W.FRAMINGS), "move": one_of(W.MOVES), "enter": one_of(W.ENTER), "shows": s, "wish": s},
        "required": ["line", "place", "action", "framing", "move", "enter", "shows"]}
    return {"type": "object", "properties": {
        "places": {"type": "array", "items": place}, "cast": {"type": "array", "items": cast},
        "shots": {"type": "array", "items": shot}, "chapters": {"type": "array", "items": s},
        "thumbnail": {"type": "object", "properties": {"shot": {"type": "integer"}, "lead": s, "punch": s},
                      "required": ["shot", "lead", "punch"]},
        "ending": one_of(W.ENDINGS), "description": s, "tags": {"type": "array", "items": s}},
        "required": ["places", "cast", "shots", "chapters", "thumbnail", "ending", "description", "tags"]}


# --- what code checks -------------------------------------------------------------------------------------------------------
def _action(v, notes: list, missing: list, where: str) -> str:
    """An action in the menu's words: an alias or a near misspelling fixed; one it doesn't have listed as missing."""
    a = _word(v)
    if a in ("", "none", "nobody", "no_one", "absent", "null"):
        return "none"
    if a in W.ACTIONS or a in W.FIGHTS:
        return a
    close = ALIASES.get(a) or next(iter(difflib.get_close_matches(a, list(W.ACTIONS), 1, 0.8)), "")
    if close:
        notes.append(f"{where}: \"{a.replace('_', ' ')}\" is drawn as {close}")
        return close
    missing.append(f"{a.replace('_', ' ')} (an action, {where})")
    return "stand_idle"


def _place(d: dict, pid: str, notes: list, problems: list, school: bool) -> dict:
    kind = _word(d.get("kind"))
    if kind not in W.PLACES:
        close = next(iter(difflib.get_close_matches(kind, list(W.PLACES), 1, 0.6)), "")
        (notes if close else problems).append(f"{pid}: there's no kind of place \"{kind}\"" + (f": drawn as {close}" if close
                                                                                              else ""))
        kind = close or "bedroom"
    if school and kind in W.ADULT_PLACES:
        problems.append(f"{pid}: a high-school hero's story has no {kind}")
        kind = "canteen"
    known = W.PLACES[kind]
    light = d.get("light") if d.get("light") in known["lights"] else known["lights"][0]
    out = {"id": pid, "name": _clean(d.get("name"))[:80] or pid.replace("_", " "), "kind": kind, "light": light,
           "weather": d.get("weather") if d.get("weather") in known["weather"] else "clear"}
    for e in known["extras"]:
        out[e] = bool(d.get(e))
    return out


def _look_for(role: str, taken: set, k: int) -> dict:
    look = next((dict(v) for pattern, v in LOOKS if re.search(pattern, role.lower())), {"top": "hoodie", "colour": ""})
    if not look.get("colour") or look["colour"] in taken:
        look["colour"] = next((c for c in SPARE_COLOURS if c not in taken), SPARE_COLOURS[k % len(SPARE_COLOURS)])
    return look


def _person(c: dict, cid: str, notes: list, problems: list, taken: set) -> dict:
    """One of the cast: their role and look (another colour than everyone else's, never teal)."""
    role = _clean(c.get("role"))[:80] or cid.replace("_", " ")
    if story_agent.under_fifteen(role):
        problems.append(f"{cid} ({role}): nobody under fifteen is shown (a child can be spoken of)")
    look = {"top": c.get("top") if c.get("top") in W.TOPS else "hoodie",
            "colour": c.get("colour") if c.get("colour") in W.COLOURS else "",
            "hair": c.get("hair") if c.get("hair") in W.HAIRS else "none",
            "hair_colour": c.get("hair_colour") if c.get("hair_colour") in W.HAIR_COLOURS else "black",
            "extras": [e for e in dict.fromkeys(_word(x) for x in c.get("extras") or []) if e in W.EXTRAS][:3]}
    if not look["colour"] or look["colour"] in taken:
        fresh = next((x for x in SPARE_COLOURS if x not in taken), None)
        if look["colour"] and fresh:
            notes.append(f"{cid}: {look['colour']} is someone else's colour: {fresh}")
        look["colour"] = fresh or look["colour"] or SPARE_COLOURS[0]
    taken.add(look["colour"])
    words = {"hair": look["hair"], "hair_color": look["hair_colour"], "cloth": look["colour"],
             "extras": ([look["top"]] if look["top"] != "hoodie" else []) + look["extras"]}
    return {"id": cid, "role": role, "look": look, "words": words}


def _people_in_cast(cast: dict, story: dict, problems: list, notes: list, taken: set) -> None:
    """The script's people are all in the cast, by their ids (the bubbles name them): one missing is a problem, and code
    gives them a look meanwhile. (A group that says nothing is a crowd, not one of them.)"""
    crowds = _crowds(story)
    for k, person in enumerate(story.get("people") or []):
        if person["id"] in cast or person["id"] in crowds:
            continue
        problems.append(f"the cast leaves out {person['id']} ({person['role']}): give them a look")
        cast[person["id"]] = _person({"role": person["role"], **_look_for(person["role"], taken, k)}, person["id"], notes,
                                     problems, taken)


def _marks(items) -> list[str]:
    return [m for m in dict.fromkeys(_word(x) for x in items or []) if m in W.MARKS][:2]


def _thing(v, school: bool) -> str:
    v = _word(v)
    if v not in W.THINGS:
        return ""
    return "can" if school and v in W.SCHOOL_NEVER_HOLD else v


def _object(raw, school: bool, where: str, notes: list) -> dict | None:
    """A close-up's spec as onehabit_closeups takes it: its words short enough to read on it."""
    if not isinstance(raw, dict):
        return None
    kind = _word(raw.get("kind"))
    if kind not in W.OBJECTS:
        kind = next(iter(difflib.get_close_matches(kind, list(W.OBJECTS), 1, 0.75)), "")
        if not kind:
            return None
    out = {"kind": kind}
    if kind == "phone":
        out["show"] = raw.get("show") if raw.get("show") in PHONE_SHOWS else "message"
    rows = [r.strip()[:OBJECT_CHARS] for r in _clean(raw.get("text")).split("|") if r.strip()][:OBJECT_ROWS.get(kind, 1)]
    words = OBJECT_WORDS_FOR.get(kind, W.OBJECT_WORDS)
    short = []
    for r in rows:
        if len(r.split()) > words:
            notes.append(f"{where}: \"{r[:30]}...\" is too long for a {kind} ({words} words)")
            r = " ".join(r.split()[:words])
        short.append(r)
    if short:
        out["text"] = "|".join(short)
    label = " ".join(_clean(raw.get("label")).split()[:4])[:24]
    if label:
        out["label"] = label
    number = re.search(r"-?\d[\d,]*(?:\.\d+)?", str(raw.get("from") or ""))
    if number and re.search(r"\d", out.get("text") or ""):
        out["from"] = float(number.group(0).replace(",", ""))
    try:
        n = int(raw.get("n") or 0)
    except (TypeError, ValueError):
        n = 0
    if n > 0:
        out["n"] = min(n, OBJECT_N.get(kind, 60))
    thing = _thing(raw.get("thing"), school)
    if thing:
        out["thing"] = thing
    for k in ("good", "cracked"):
        if raw.get(k):
            out[k] = True
    return out


OBJECT_WORDS_FOR = {"phone": 12, "notebook": 8}
OBJECT_N = {"barbell": 5, "belt": 6, "jar": 10, "calendar": 31, "tally": 120, "pile": 40}


def _blank(story: dict, k: int, place: str, by_id: dict) -> dict:
    """A picture for a shot the storyboard left out (code's repair): where the shot before it was, or the first place its
    people fit in."""
    others = sum(1 for w in story["lines"][k].get("who") or [] if w != "him")

    def fits(pid):
        return len(W.spots_for(by_id[pid]["kind"], "stand_idle")) >= others + (by_id[pid]["kind"] != "desk_room")

    if others and not fits(place):
        place = next((p for p in by_id if fits(p)), place)
    return {"line": k + 1, "place": place, "action": "none", "others": [], "framing": "medium", "move": "still", "enter": "cut",
            "shows": story["lines"][k]["text"]}


def _first_action(kind: str) -> str:
    return W.DEFAULT_ACTION[next(iter(W.PLACES[kind]["spots"].values()))]


def _seat(him: dict | None, others: list[dict], kind: str, where: str, problems: list, notes: list) -> tuple:
    """Puts everyone on a spot of the place for what they do, him first; what can't happen there becomes what can (a
    problem for Gemini). Returns (him, others)."""
    spots, taken = W.PLACES[kind]["spots"], set()
    if him and him["action"] not in W.FIGHTS:
        free = W.spots_for(kind, him["action"])
        if not free:
            can = ", ".join(W.actions_at(kind)[:14])
            problems.append(f"{where}: he can't do {him['action']} in a {kind.replace('_', ' ')} (there: {can}...)")
            him["action"] = next((a for a in ("sits", "stand_idle") if W.spots_for(kind, a)), _first_action(kind))
            free = W.spots_for(kind, him["action"])
        him["at"] = him["at"] if him["at"] in free else free[0]
        taken.add(him["at"])
    elif him:   # (a fight's two stand where it happens)
        him["at"] = next((n for n, what in spots.items() if what == "stand"), next(iter(spots)))
    kept = []
    for o in others:
        if o["action"] in W.FIGHTS:
            o["at"] = him["at"] if him else next(iter(spots))
            kept.append(o)
            continue
        free = [s for s in W.spots_for(kind, o["action"]) if s not in taken]
        for instead in ("sits", "stand_idle"):
            if free or o["action"] == instead:
                break
            free = [s for s in W.spots_for(kind, instead) if s not in taken]
            if free:
                notes.append(f"{where}: {o['who']}: {instead} (nowhere for {o['action']})")
                o["action"] = instead
        if not free:
            problems.append(f"{where}: there's nowhere for {o['who']} in a {kind.replace('_', ' ')}: another place, or leave "
                            "them out of the shot")
            continue
        if o["at"] not in free:   # (beside him: the nearest spot to his right, else to his left)
            order = [s for s in ("right", "left", "far_right", "far_left", "stand") if s in free] + free
            o["at"] = order[0]
        taken.add(o["at"])
        kept.append(o)
    return him, kept


def _shadow_form(shot: dict, where: str, notes: list) -> None:
    """The Shadow's form in a shot from its part in it, and his own move with it (pulled, gives_in and resists belong to its
    parts; a whisper never comes while he runs, walks across or hangs from the bar: it would sit on him)."""
    role, him = shot.get("role") or "", shot.get("him")
    if not him:
        shot["form"] = ""
        return
    for action, roles in (("pulled", ("tempts", "wins", "hook")), ("gives_in", ("wins",)), ("resists", ("refused",))):
        if him["action"] == action and role not in roles:
            put = "pulled" if action == "gives_in" and role == "tempts" else "desk_idle"
            notes.append(f"{where}: {action} isn't what the Shadow's part is here: {put}")
            him["action"] = put
    whispers = any(b["who"] == "shadow" for b in shot["bubbles"])
    if whispers and him["action"] in W.INSTEAD:
        notes.append(f"{where}: it whispers: {W.INSTEAD[him['action']]}, not {him['action']}")
        him["action"] = W.INSTEAD[him["action"]]
    shot["form"] = {"appears": "appears", "wins": "feeds", "refused": "refused", "ignored": "ignored", "last": "last"}.get(
        role, "")
    if role in ("tempts", "hook"):   # (the hook: at his shoulder in the dark, speaking first)
        shot["form"] = "pull" if him["action"] == "pulled" else "whisper" if whispers else "watch"


def _fight(shot: dict, where: str, notes: list, missing: list) -> None:
    """A fight is him and one other, both with the same part of it; a shove is the other's. Alone, it's the nearest thing."""
    him, others = shot["him"], shot["others"]
    fought = [o for o in others if o["action"] in W.FIGHTS + ("shoves",)]
    if him and him["action"] in W.FIGHTS:
        other = (fought or others)[:1]
        if not other:
            notes.append(f"{where}: a fight is two people: he boxes the air")
            him["action"] = "shadow_boxes"
        else:
            other[0]["action"] = him["action"]
            shot["others"] = other
    elif him and him["action"] == "shoved":
        other = (fought or others)[:1]
        if not other:
            notes.append(f"{where}: nobody shoves him: he trips")
            him["action"] = "trips"
        else:
            other[0]["action"] = "shoves"
            shot["others"] = other
    else:
        for o in fought:   # (someone fights, but not him)
            if him and o["action"] == "shoves":
                him["action"] = "shoved"
                shot["others"] = [o]
                break
            notes.append(f"{where}: {o['who']} fights with nobody: furious")
            o["action"] = "furious"
    if him and him["action"] in NOT_HIS:
        him["action"] = "stands_tall"
    pair = W.PAIRED.get((him or {}).get("action"))
    if pair and pair != "shoves" and shot["others"] and shot["others"][0]["action"] != pair:
        shot["others"][0]["action"] = pair


def _same_place(a: str, b: str) -> bool:
    """Two scenes' headings naming the same location ("INT. BATHROOM - 1:30 PM", "INT. THE BATHROOM - SUNRISE")."""
    def words(h):
        h = re.sub(r"\b(?:INT|EXT|I/E)\b\.?/?", " ", str(h or "").upper()).split(" - ")[0].split("—")[0]
        return {w for w in re.findall(r"[A-Z]{3,}", h)} - {"THE", "HIS", "AND", "SAME", "NEW", "OLD"}
    x, y = words(a), words(b)
    return bool(x and y and (x <= y or y <= x))


def _fit(stage: str, k: int, grind: list[int], power: float) -> bool:
    """Is his body strong by this shot? (From halfway through the Grind; in a flash-forward to the new life.)"""
    if stage == "cold_open":
        return power <= 2
    if stage == "grind":
        return k >= grind[len(grind) // 2]
    return stage in ("results", "payoff", "new_life")


def _how(stage: str, k: int, grind: list[int]) -> str:
    if stage == "grind":
        return "strains" if k < grind[len(grind) // 2] else "strong"
    return "strong" if stage in ("results", "payoff", "new_life") else "fails"


def _flash_forward(story: dict, opens: list[int]) -> bool:
    """Is the cold open a glimpse of his new life (the Shadow all but gone)? Only then does it run back at its end: your
    prompt's rewind sells that jump; at his rock bottom there's nothing to jump back from."""
    return any(float((story["lines"][j].get("power") or [10])[0]) <= 2 for j in opens)


REWIND = re.compile(r"\b(rewind\w*|glitch\w*|smash[- ]?cut\w*|vhs|tape|spools? back|runs? back(?:wards?)?|backwards)\b", re.I)


def check(raw: dict, story: dict, recent: list[dict] | None = None) -> tuple[dict, list[str], list[str]]:
    """The storyboard as code can take it ({"places", "cast", "shots", "plates", "realization", "chapters", "thumbnail",
    "ending", "description", "tags", "missing", "hard"}), what's wrong with it (problems: it goes back) and what code changed
    or could be better (notes)."""
    problems, notes, missing = [], [], []
    school = story_agent.school_story(story)
    L = story_agent.limits(story.get("form"))
    crowds = _crowds(story)
    # the places
    places, by_id = [], {}
    for k, d in enumerate(raw.get("places") or []):
        pid = _id(d.get("id") or d.get("name"), f"place_{k + 1}")
        while pid in by_id:
            pid += "_2"
        by_id[pid] = _place(d, pid, notes, problems, school)
        places.append(by_id[pid])
    if not places:
        problems.append("there are no places")
        places = [{"id": "bedroom", "name": "his bedroom", "kind": "bedroom", "light": "night", "weather": "clear"}]
        by_id = {"bedroom": places[0]}
    # the cast
    cast, taken = {}, set()
    for k, c in enumerate(raw.get("cast") or []):
        cid = _id(c.get("id") or c.get("role"), f"person_{k + 1}")
        if cid in HERO or _word(c.get("role")) in HERO or "shadow" in cid or cid in crowds:
            notes.append(f"the cast is the people round him: {cid} left out")
            continue
        while cid in cast:
            cid += "_2"
        cast[cid] = _person(c, cid, notes, problems, taken)
    _people_in_cast(cast, story, problems, notes, taken)
    if len(cast) > CAST_MOST:
        notes.append(f"{len(cast)} people: at most {CAST_MOST}")
    # one picture for every shot of the script, in order
    given, n = {}, len(story["lines"])
    for s in raw.get("shots") or []:
        try:
            num = int(s.get("line") or 0)
        except (TypeError, ValueError):
            num = 0
        if not 1 <= num <= n:
            notes.append(f"there's no shot {num}: that picture left out")
            continue
        if num in given:
            notes.append(f"shot {num} has two pictures: the first is kept")
            continue
        given[num] = s
    lost = [k for k in range(1, n + 1) if k not in given]
    if lost:
        problems.append("these shots have no picture: " + ", ".join(str(k) for k in lost[:20]))
    grind = [k for k, x in enumerate(story["lines"]) if x.get("stage") == "grind"] or [n]
    opens = [k for k, x in enumerate(story["lines"]) if x.get("stage") == "cold_open"]
    shots, prev_place, look_at, fades = [], places[0]["id"], None, 0
    for k, line in enumerate(story["lines"]):
        where = f"shot {k + 1}"
        s = given.get(k + 1) or _blank(story, k, prev_place, by_id)
        role, who, stage = line.get("role") or "", [w for w in line.get("who") or [] if w not in crowds], line["stage"]
        in_crowd = any(w in crowds for w in line.get("who") or [])
        pid = _id(s.get("place"), "")
        if pid not in by_id:
            close = next(iter(difflib.get_close_matches(pid, list(by_id), 1, 0.7)), "")
            if close:
                notes.append(f"{where}: the place \"{pid}\" is {close}")
            elif role != "look" and given.get(k + 1) and not s.get("object"):
                problems.append(f"{where}: there's no place \"{pid}\" (the places are {', '.join(by_id)})")
            pid = close or prev_place
        twin = line.get("twin_of")
        first = shots[twin] if isinstance(twin, int) and 0 <= twin < len(shots) else None
        if first and first["place"] != pid and not first.get("object") and _same_place(
                story["lines"][twin].get("heading"), line.get("heading")):
            notes.append(f"{where}: the twin of shot {twin + 1}: in {first['place']}")
            pid = first["place"]
        kind = by_id[pid]["kind"]
        shot = {"line_index": k, "line": "", "stage": stage, "act": stage, "plate": f"s{k + 1}", "scene": line.get("scene"),
                "place": pid, "role": role, "power": [float(p) for p in line.get("power") or (0, 0)],
                "bubbles": json.loads(json.dumps(line.get("bubbles") or [])),
                "light": s.get("light") if s.get("light") in W.PLACES[kind]["lights"] else "",
                "weather": s.get("weather") if s.get("weather") in W.PLACES[kind]["weather"] else "",
                "clock": W.clock_words(s.get("clock")), "him": None, "others": [], "form": "", "stamp": line.get("stamp") or "",
                "framing": s.get("framing") if s.get("framing") in W.FRAMINGS else "medium",
                "move": s.get("move") if s.get("move") in W.MOVES else "still",
                "enter": s.get("enter") if s.get("enter") in W.ENTER else "cut",
                "shows": _clean(s.get("shows"))[:SHOWS_MOST] or line["text"][:SHOWS_MOST]}
        if first:   # (the same framing: your twin shots)
            shot["framing"], shot["twin_of"] = first["framing"], twin
        if opens and k == opens[-1] and _flash_forward(story, opens) and REWIND.search(" ".join(f"{story['lines'][j]['text']} {story['lines'][j].get('sound')} "
                                                               f"{story['lines'][j].get('tag')} {story['lines'][j].get('camera')}"
                                                               for j in opens)):
            shot["rewind"] = True
        if opens and k == opens[0] and role == "hook":   # (the hook, your choice of 2026-12-09: close on him and its eyes)
            shot.update(hook=True, framing="close", move="still")
        wish = re.sub(r"^(a|an|the|some)\s+", "", _clean(s.get("wish")).strip(" ."), flags=re.I)
        if wish and wish.lower() not in ("none", "nothing", "n/a", "-", "empty", "no"):
            missing.append(f"{wish[:60]} ({where})")
        # The Look (always the same shot: code draws it)
        if role == "look":
            look_at = k if look_at is None else look_at
            shot.update(him={"action": "looks", "at": "", "eyes": "", "marks": []}, framing="wide", move="still", light="",
                        clock="", shows=line["text"][:SHOWS_MOST])
            shot["bubbles"] = [b for b in shot["bubbles"] if b["who"] in ("him", "shadow")]
            shots.append(shot)
            continue
        # a close-up of an object
        obj = _object(s.get("object"), school, where, notes) if not shot["bubbles"] and s.get("object") else None
        if s.get("object") and shot["bubbles"]:
            notes.append(f"{where}: someone speaks in it: them, not an object alone")
        if obj and role in ("", "tempts", "wins", "ignored"):
            shot.update(object=obj, role="", form="", framing="close", move="still")
            if stage in ("results", "payoff", "new_life"):
                obj.setdefault("good", True)
            fades = _entered(shot, k, fades)
            prev_place = pid
            shots.append(shot)
            continue
        if not who and not s.get("object"):   # (a place or a thing with nobody in it: whoever's there, seen)
            who = ["him"]
        action = _action(s.get("action"), notes, missing, where)
        if "him" in who:
            if action == "none":
                action = _first_action(kind)
                if given.get(k + 1):
                    notes.append(f"{where}: he's in this shot: {action}")
            if school and action in W.SCHOOL_NEVER_DO:
                problems.append(f"{where}: a high-school hero's story has no {action}")
                action = "stand_idle"
            shot["him"] = {"action": action, "at": _word(s.get("at")), "eyes": s.get("eyes") if s.get("eyes") in W.EYES
                           else "", "marks": _marks(s.get("marks"))}
            thing = _thing(s.get("thing"), school)
            if thing:
                shot["him"]["thing"] = thing
            if action in W.TRAINING:
                shot["him"]["how"] = s.get("how") if s.get("how") in W.HOW else _how(stage, k, grind)
            words = " ".join(_clean(s.get("words")).split()[:4])[:24]
            if words and action == "writes_wall":
                shot["him"]["words"] = words.upper()
            if _fit(stage, k, grind, shot["power"][0]):
                shot["him"]["fit"] = True
        elif action != "none":
            notes.append(f"{where}: he isn't in this shot: left out of its picture")
        others, seen = [], set()
        for o in s.get("others") or []:
            cid = _id(o.get("who"), "")
            if cid in HERO or not cid or "shadow" in cid or cid in seen or cid in crowds:
                continue
            if cid not in cast:
                cid = next(iter(difflib.get_close_matches(cid, list(cast), 1, 0.75)), "")
                if not cid or cid in seen:
                    problems.append(f"{where}: \"{o.get('who')}\" isn't in the cast")
                    continue
            if cid not in who:
                notes.append(f"{where}: {cid} isn't in this shot: left out of its picture")
                continue
            oa = _action(o.get("action"), notes, missing, where)
            if oa == "none" or (oa not in W.FIGHTS and W.ACTIONS[oa][2] != "any"):
                oa = "stand_idle"
            if school and oa in W.SCHOOL_NEVER_DO:
                oa = "stand_idle"
            seen.add(cid)
            other = {"who": cid, "action": oa, "at": _word(o.get("at")),
                     "eyes": o.get("eyes") if o.get("eyes") in W.EYES else "", "marks": _marks(o.get("marks"))}
            thing = _thing(o.get("thing"), school)
            if thing:
                other["thing"] = thing
            others.append(other)
        for w in who:   # (everyone in the shot is in its picture)
            if w != "him" and w in cast and w not in seen:
                others.append({"who": w, "action": "stand_idle", "at": "", "eyes": "", "marks": []})
                if given.get(k + 1):
                    notes.append(f"{where}: {w} is in this shot, so in its picture (standing)")
        speakers = {b["who"] for b in shot["bubbles"]}
        others.sort(key=lambda o: o["who"] not in speakers)   # (whoever speaks is never the one left out)
        shot["others"] = others[:OTHERS_MOST]
        if len(others) > OTHERS_MOST:
            notes.append(f"{where}: {len(others)} others: {OTHERS_MOST} are drawn")
        _fight(shot, where, notes, missing)
        _shadow_form(shot, where, notes)
        shot["him"], shot["others"] = _seat(shot["him"], shot["others"], kind, where, problems, notes)
        _shadow_form(shot, where, [])   # (again: his action may have changed)
        shot["crowd"] = s.get("crowd") if s.get("crowd") in W.CROWDS else "watch" if in_crowd else ""
        gone = speakers - {"him", "shadow"} - {o["who"] for o in shot["others"]}
        if gone:   # (nobody speaks from outside the picture)
            problems.append(f"{where}: {', '.join(sorted(gone))} speaks, so is in its picture")
            shot["bubbles"] = [b for b in shot["bubbles"] if b["who"] not in gone]
        if not shot["him"] and speakers & {"him", "shadow"}:
            shot["bubbles"] = [b for b in shot["bubbles"] if b["who"] not in ("him", "shadow")]
        if not shot["him"] and not shot["others"]:
            notes.append(f"{where}: nobody is in its picture: him")
            shot["him"] = {"action": _first_action(kind), "at": "", "eyes": "", "marks": []}
            shot["him"], _ = _seat(shot["him"], [], kind, where, [], [])
        if shot["framing"] == "close" and shot["others"]:
            shot["framing"] = "medium"
        if shot.get("hook") and not (shot["him"] and shot["form"]):   # (no Shadow at his shoulder: no dark to open on)
            shot.pop("hook")
        fades = _entered(shot, k, fades)
        prev_place = pid
        shots.append(shot)
    if fades > FADES_MOST:
        notes.append(f"{fades} fades: at most {FADES_MOST} (the rest cut)")
    if not shots:
        return ({"places": places, "cast": list(cast.values()), "shots": [], "plates": [], "realization": 0, "chapters": {},
                 "thumbnail": {}, "ending": "ash", "description": "", "tags": [], "missing": missing, "hard": []},
                problems or ["there are no shots"], notes)
    # how the Shadow ends: the mirror only at the mirror, sunlight only by day
    ending = raw.get("ending") if raw.get("ending") in W.ENDINGS else "ash"
    for s in shots:
        if s["role"] == "last":
            place = by_id[s["place"]]
            if (ending == "mirror" and (s["him"] or {}).get("action") not in ("at_mirror", "splashes")) or \
                    (ending == "sunlight" and (s["light"] or place["light"]) == "night"):
                notes.append(f"the Shadow's end ({ending}) doesn't fit its place: ash")
                ending = "ash"
            s["ending"] = ending
    # his computer stays on the desk it's used at; his streak on the wall it vanishes from
    for p in places:
        mine = [s for s in shots if s["place"] == p["id"] and s["him"]]
        if p["kind"] == "desk_room":
            p["computer"] = bool(p.get("computer")) or any(s["him"]["action"] in COMPUTER for s in mine)
            p["calendar"] = bool(p.get("calendar")) or any(s["him"]["action"] == "gives_in" for s in mine)
    # each shot's length; the same picture again and again
    run, quiet = 1, L["quiet"]
    for k, s in enumerate(shots):
        s["shortest"] = round(OB.shortest(s), 2)
        own = W.own_clock(s)
        if own:
            s["seconds"] = s["shortest"]
        elif s["bubbles"]:
            s["seconds"] = round(max(s["shortest"], story_agent.bubbles_span(s["bubbles"]) + L["lead"] + L["tail"]), 2)
        else:   # (as long as the script says, within reason)
            s["seconds"] = round(max(s["shortest"], quiet[0], min(quiet[1], float(story["lines"][k].get("seconds") or 3.0))), 2)
        before = shots[k - 1] if k else None
        same = bool(before) and not s.get("object") and not before.get("object") and all(
            s.get(x) == before.get(x) for x in ("place", "framing")) and (s["him"] or {}).get("action") == (
            before["him"] or {}).get("action")
        run = run + 1 if same else 1
        if run > SAME_MOST:
            problems.append(f"shot {k + 1}: the same place, action and framing {run} shots running: change one")
    alone = sum(1 for s in shots if s.get("object"))
    if alone > OBJECT_SHARE * len(shots):
        problems.append(f"{alone} of {len(shots)} shots are objects alone: at most a third (show the people)")
    # the places used, how many, how much one of them holds
    seen_in = [s for s in shots if s["role"] != "look" and not s.get("object")]
    used = {s["place"] for s in seen_in}
    for p in [p for p in places if p["id"] not in used]:
        notes.append(f"{p['id']} has no shot: left out")
    places = [p for p in places if p["id"] in used] or places[:1]
    ids = {p["id"] for p in places}
    last_place = places[0]["id"]
    for s in shots:   # (The Look's and the objects': drawn without one)
        if s["place"] in ids:
            last_place = s["place"]
        else:
            s["place"] = last_place
    in_shots = {o["who"] for s in shots for o in s["others"]}
    cast = {c: v for c, v in cast.items() if c in in_shots}
    low, high = _places_for(story)
    if not low <= len(places) <= high:
        (problems if len(places) < low - 2 else notes).append(f"{len(places)} places: {low}-{high}")
    for pid in used:
        share = sum(1 for s in seen_in if s["place"] == pid) / max(1, len(seen_in))
        if share > PLACE_SHARE:
            problems.append(f"{pid} has {share:.0%} of the shots: at most half in one place (his other places)")
    # The Look (the story's turn), the chapters, the thumbnail, the words for YouTube
    rk = look_at if look_at is not None else next((k for k, s in enumerate(shots) if s["stage"] == "decision"), len(shots) // 3)
    chapters = [_clean(c).strip(" .\"'")[:40] for c in raw.get("chapters") or []]
    if len(chapters) != len(STAGES) or not all(1 <= len(c.split()) <= 6 for c in chapters):
        notes.append("chapters: nine short names, one for each part")
    chapters = {stage: (chapters[k] if k < len(chapters) and 1 <= len(chapters[k].split()) <= 6 else STAGE_NAMES[stage])
                for k, stage in enumerate(STAGES)}
    thumb = raw.get("thumbnail") or {}
    lead, punch = _clean(thumb.get("lead")).strip(" .\"'"), _clean(thumb.get("punch")).strip(" .\"'")
    if (not 1 <= len(lead.split()) <= 3 or len(lead) > 18 or not 1 <= len(punch.split()) <= 3 or len(punch) > 16
            or re.search(r"[#@]|[\U0001F300-\U0001FAFF]", lead + punch)):
        problems.append("the thumbnail's words: lead 1-3 words, 18 letters at most (white); punch 1-3 words, 16 letters "
                        "at most (yellow); no hashtags or emoji")
    try:
        tk = int(thumb.get("shot") or 0) - 1
    except (TypeError, ValueError):
        tk = -1
    if not 0 <= tk < len(shots) or not shots[tk]["him"] or shots[tk]["role"] == "look":
        problems.append("the thumbnail's shot: a shot's number with him in it (1 = the first)")
        tk = next((k for k, s in enumerate(shots) if s["form"] and s["him"]), next((k for k, s in enumerate(shots) if s["him"]), 0))
    description = re.sub(r"https?://\S+|#\w+", "", _clean(raw.get("description"))).strip()[:700]
    if len(description.split()) < 8:
        problems.append("the description: 2-3 sentences for YouTube")
    tags = list(dict.fromkeys(_clean(t).lower().strip("#")[:30] for t in raw.get("tags") or [] if _clean(t)))[:15]
    if len(tags) < 5:
        notes.append("tags: 6-12 search words")
    texts = [s["shows"] for s in shots] + [c["role"] for c in cast.values()] + list(chapters.values()) + [
        lead, punch, description, *tags] + [b["text"] for s in shots for b in s["bubbles"]] + [
        f"{(s.get('object') or {}).get('text') or ''} {(s.get('object') or {}).get('label') or ''}" for s in shots] + [
        (s["him"] or {}).get("words") or "" for s in shots]
    hard = story_agent.rules_broken(". ".join(t for t in texts if t), kids=story_agent.kids_allowed(story), school=school)
    hard += [p for p in problems if "under fifteen" in p or "high-school hero's story" in p]
    problems += [h for h in hard if h not in problems]
    board = {"places": places, "cast": list(cast.values()), "shots": shots,
             "plates": plates_of({"places": places, "shots": shots}), "realization": rk, "chapters": chapters,
             "thumbnail": {"shot": tk + 1, "lead": lead, "punch": punch}, "ending": ending, "description": description,
             "tags": tags, "missing": list(dict.fromkeys(missing)), "hard": hard}
    return board, problems, notes


def _entered(shot: dict, k: int, fades: int) -> int:
    """A shot's way in: fades counted, the first and those over FADES_MOST a cut."""
    if shot["enter"] == "fade":
        fades += 1
        if fades > FADES_MOST or k == 0:
            shot["enter"] = "cut"
    return fades


def plates_of(story: dict) -> list[dict]:
    """The story's scenes as the Animator, the Reviewer and the Studio keep them: one per shot ("s1", ...), with what it
    shows."""
    places = {p["id"]: p for p in story.get("places") or []}
    return [{"id": s["plate"], "scene": s.get("shows") or "",
             "him": (f"close-up: {s['object']['kind']}" if s.get("object") else (s.get("him") or {}).get("action") or "none"),
             "light": s.get("light") or (places.get(s.get("place")) or {}).get("light"), "place": s.get("place"),
             "redraws": int(s.get("redraws") or 0)} for s in story["shots"]]


# --- the storyboard -----------------------------------------------------------------------------------------------------------
def design(story: dict, progress=log, recent: list[dict] | None = None, keep_raw: bool = False) -> dict:
    """The story with its storyboard: places, cast, shots, realization, chapters, thumbnail, ending, description, tags,
    missing (what the menu lacked), board_notes (what code changed) and board_model (Gemini's model that drew it up). Raises
    when no try keeps the channel's rules. keep_raw: Gemini's answer kept too ("_raw": for tests)."""
    text = system(story, recent)
    best, complaints, raw = None, [], {}
    for attempt in range(TRIES):
        prompt = f"Storyboard \"{story['title']}\": every one of the script's {len(story['lines'])} shots its picture, in order."
        if complaints:
            prompt += ("\n\nYour last storyboard is below, with these problems. Make it again with every one fixed, "
                       "keeping what works:\n- " + "\n- ".join(complaints[:30])
                       + "\nThe storyboard: " + json.dumps(raw, ensure_ascii=False))
        progress("Designing the storyboard" + (f" (again: {len(complaints)} problems)" if complaints else ""))
        answered = dict(llm.calls)
        raw = llm.generate_json([prompt], schema(story_agent.school_story(story)), text, careful=True, thinking="MEDIUM",
                               timeout_ms=420_000, patient=True, strong=True, progress=progress)
        model = next((m for m, n in llm.calls.items() if n > answered.get(m, 0)), "")
        if llm.passed_over:
            progress(f"Answered by {model}; passed over: " + " | ".join(f[:160] for f in llm.passed_over))
        board, problems, notes = check(raw, story, recent)
        board["board_model"] = model
        if keep_raw:
            board["_raw"] = raw
        if best is None or (len(problems), len(notes)) < (len(best[1]), len(best[2])):
            best = (board, problems, notes)
        if not problems:
            break
        complaints = problems + notes[:10]
        progress("Storyboard problems: " + "; ".join(problems[:5]))
    board, problems, notes = best
    hard = board.pop("hard")
    if hard:
        raise RuntimeError("the storyboard keeps breaking the rules: " + "; ".join(hard[:4]))
    if problems:
        progress("Kept with code's repairs: " + "; ".join(problems[:5]))
    shots = board["shots"]
    progress(f"Storyboard: {len(board['places'])} places, {len(board['cast'])} people, {len(shots)} shots "
             f"({sum(1 for s in shots if s.get('object'))} close-ups), the Shadow in {sum(1 for s in shots if s['role'])}"
             + (f"; missing from the menu: {', '.join(board['missing'][:6])}" if board["missing"] else ""))
    return {**story, **board, "board_notes": problems + notes}


def run(story: dict, progress=log) -> dict:
    """design(), logged as Agent 3's work."""
    def work(story, progress=log):
        done = design(story, progress)
        return {"story": done, "places": len(done["places"]), "shots": len(done["shots"]), "missing": done["missing"]}

    return act("visuals", f"Storyboard: {story.get('title', '')}", work, story, progress=progress)["story"]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.strip().splitlines()[0])
    parser.add_argument("script", help="a story from agents/story.py --out (JSON)")
    parser.add_argument("--out", required=True, help="where the storyboarded story goes (JSON)")
    args = parser.parse_args()
    data = json.loads(Path(args.script).read_text(encoding="utf-8"))
    story = data.get("story") or data
    try:
        done = design(story, keep_raw=True)
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    raw = done.pop("_raw", None)
    Path(args.out).write_text(json.dumps({**data, "story": done} if "story" in data else done, indent=1,
                                         ensure_ascii=False), encoding="utf-8")
    Path(args.out).with_suffix(".gemini.json").write_text(json.dumps(raw, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"{args.out}: {len(done['shots'])} shots, Gemini calls: {dict(llm.calls)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
