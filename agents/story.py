"""
Agent 2, Story: the stickman story, written as beats (the stickman channel, your plan of 2026-12-11).

The story's look is your two pictures: a glowing white stickman on pure black, his words hand-written beside him, red-eyed
smoky shadows whispering red words, no voice and no narrator (WRITER: the prompt, mine, as you asked: "You create that
prompt for scriptwriter and use it"). Stories come in two kinds, in turn (agents/theme.py): a BATTLE (him against a habit
or a doubt, its shadows tempting him) and a LESSON (a mindset or life lesson, lived in a small situation).

A story is its beats: each one a picture in plain words (where he is, what he does, the shadows, other people, objects,
effects) and up to three lines written on screen (his own, a shadow's whisper, a caption, someone else's), plus its mood
(the music follows it). Agent 3 (agents/storyboard.py) turns each picture into the library's terms (tools/stick_words.py).
Gemini answers as JSON (schema()); code checks what it can (check_story): the beats and words of the form, each line's
words for its voice, the hook (words on screen in the first second), the last line, the shadows' words, the shape not
repeated, how long the film runs (stick_words.beat_seconds: every line written, then read for 1.2 s + 0.35 s a word),
the chapters of a long story, the title, and the channel's rules (agents/rules.py). Problems go back to Gemini with its
draft, at most TRIES times.

    Short: 8-12 beats, 35-55 s, upright (YouTube Shorts and an Instagram Reel); its own hook title + #shorts
    Long: 40-70 beats in 4-6 chapters, 3-5 min, wide (YouTube); "TOPIC | An animated short film"

Usage:
    python -m agents.story --topic procrastination --form short --out .tmp/stick_story.json
    python -m agents.story --brief "He keeps..." --kind lesson
"""

import argparse
import difflib
import json
import re
import sys

import llm
import series
import stick_words as SW
from agents.base import act, advice, log, taught
from agents.rules import kids_allowed, kids_rule, rules_broken, school_story, stick_rules_broken, under_fifteen

LOOK = "stickman"
TRIES = 3
KINDS = ("battle", "lesson")
FORMS = {   # beats, words in all, chapters (the seconds: series.minutes; the code times every line)
    "short": dict(beats=(8, 12), words=(30, 75), chapters=(0, 0), places=(1, 3), aim="about 45 seconds",
                  frame="an upright phone screen (9:16): keep lines short, they're read on a phone"),
    "long": dict(beats=(40, 70), words=(220, 520), chapters=(4, 6), places=(4, 10), aim="about 4 minutes",
                 frame="a wide screen (16:9)"),
}
LINES_MOST = 3                # lines in a beat
HOOK_WORDS = 8                # the first line, at most
END_WORDS = 10                # the last line (his), at most
PICTURE_WORDS = (4, 60)
TITLE_CHARS = 60
TOPIC_WORDS = (1, 4)
CHAPTER_WORDS = (1, 4)
CHAPTER_BEATS = 4             # beats in a chapter at least
THUMB_WORDS = {"lead": (1, 4), "punch": (1, 3)}
TAGS = (3, 12)
SAME_TITLE = 0.75             # this close to a recent title (difflib) is the same title again
SHADOW_LINES = 2              # a battle's shadows' lines at least
SHAPES = {
    "temptation_turn": "the shadows close in and he nearly gives in; then he turns and answers them",
    "two_paths": "the same moment twice: once he gives in, once he doesn't, and where each one leads",
    "time_jumps": "captions carry it through time (DAY 1, DAY 30, ONE YEAR); small steps adding up",
    "conversation": "him and another person; one thing said changes how he sees it",
    "reversal": "it opens on where he ends up, then goes back to how it began",
    "inner_argument": "only him and his doubts in the dark, arguing, until he answers them",
    "fall_and_rise": "he falls back into it, stays down a while, and gets up",
    "countdown": "a clock or an alarm frames it: the seconds before he chooses",
    "three_things": "three small things he does differently, one by one",
    "mirror": "he faces himself (a mirror, his reflection, his own shadow) and sees what he's become",
}
CLICHES = re.compile(r"\b(sigma|alpha(?: male)?|grindset|hustle\w*|beast mode|king(?:s)?|bro|guys|subscribe|like and share|"
                     r"follow for more)\b|#\w+", re.I)
EMOJI = re.compile("[\U0001F000-\U0001FAFF☀-➿]")


# --- the writer's prompt (mine: your choice of 2026-12-11) -----------------------------------------------------------------
def _library() -> str:
    """What the films can show, in plain words (the library: tools/stick_words.py)."""
    places = "; ".join(f"{k.replace('_', ' ')}: {v['says']}" for k, v in SW.PLACES.items())
    moves = "\n".join(f"  - {title.lower()}: " + ", ".join(v["says"].split(",")[0].split(" (")[0]
                                                          for v in SW.MOVES.values() if v["group"] == g)
                      for g, title in SW.MOVE_GROUPS.items())
    props = ", ".join(k.replace("_", " ") for k in SW.PROPS)
    effects = "; ".join(v["says"] for v in SW.EFFECTS.values())
    shadows = "; ".join(f"{k}: {v}" for k, v in SW.SHADOW_KINDS.items())
    acts = ", ".join(f"{k} ({v})" for k, v in SW.SHADOW_ACTIONS.items())
    return f"""Places: {places}.
What he can do:
{moves}
Objects: {props}.
Effects: {effects}.
The shadows (1 to {SW.SHADOWS_MOST} at once): {shadows}. What they do: {acts}.
Other people: at most {SW.OTHERS_MOST} on screen at once, dimmer stick figures just like him (they talk, point, laugh,
turn away, wave, hug, walk, stand, sit)."""


WRITER = """You write the stories for a channel of short animated films: a glowing white stickman on pure black, drawn
and animated entirely in code, frame by frame. There is no voice and no narrator: every word is hand-written on screen,
stroke by stroke, beside whoever says it. Music and sounds carry the feeling.

WHO WATCHES
People scrolling on their phones, often late at night, mostly 16 to 30, tired of being told what to do. They stop when
they see themselves in the first second. They stay when the story moves. They share it when the last line says what they
felt but couldn't put into words.

TWO KINDS OF STORY (the message says which)
- BATTLE: him against a habit or a doubt. It is shown as red-eyed smoky shadows that rise around him and whisper (red,
  shaking hand-writing). They only ever tempt or doubt, and they sound kind and reasonable, because the most dangerous
  temptations do ("Just one more video...", "You can start Monday."). He feels their pull, struggles, and finds the
  strength to answer them. As he wins, the shadows lose their power: they recoil, shrink, burn into embers. Never a
  cheap win: the turn must be felt.
- LESSON: one mindset or life lesson, lived in a small situation, never lectured. Show the mistake, the moment he sees
  it, and what he does differently. Other people may be in it; shadows may appear as his doubts, or not at all.

BEATS
A story is a list of beats. A beat is ONE picture (where he is, what he does, who or what is with him, what effects
show the feeling) and up to three short lines written on screen. Many beats have no words at all: a picture that speaks
(a slow breath, the phone put face down, the climb, the lamp switched on). Pictures move: he does something in every
beat. The places change only where the story needs it. Make every beat a picture someone could draw from your words.

THE WORDS (each line has a voice)
- him: his own words, first person, said or thought; at most 10 words; plain spoken language, like a real person.
- shadow: a whisper; at most 8 words; to him ("you"); tempting or doubting only. Never about hurting himself, dying,
  being better gone, or anything sexual; never slurs.
- caption: a time or a place, at most 4 words: "DAY 1", "3 AM", "ONE YEAR LATER". Use them for jumps in time.
- other: someone else in the picture, at most 10 words.
- message: a text or a notification arriving on his phone, at most 8 words (the phone is in the picture).
Trailing "..." suits thoughts and whispers; don't put it on every line. Every word earns its place: if a line only
repeats what the picture shows, cut it. Never hashtags, emojis, greetings, "guys", calls to subscribe, quotes of famous
people, or internet clichés (sigma, alpha, grindset, hustle, beast mode, king).

THE HOOK
The first beat's first line is on screen within the first second, so it must stop a scrolling thumb: a confession ("I
wasted another day."), a whisper aimed at the viewer ("You'll start tomorrow, right?"), a question, a hard truth. At
most 8 words. Never a title, a greeting, or the topic's name.

THE END
The last beat is his line, and it's the one people screenshot: at most 10 words, earned by this story and true to it,
not a slogan any video could end on. No shadow speaks in the last beat.

SHAPE
Every story has its own shape. Choose the one that suits this concept, and not the shape of the channel's latest stories:
{shapes}

WHAT CAN BE SHOWN (anything else can't be drawn)
{library}
He has no face: show his feelings with his body (head down, slumped, fists, standing tall, arms up) and with the
effects. Pictures only use these places, moves, objects, effects, shadows and people; say them in plain words.

THE CHANNEL'S RULES, ALWAYS
Nothing explicit: a sexual habit is only ever implied ("the screen he hides at night"), never named. No gore, weapons,
self-harm or suicide. No real people, brands or companies. No named mental illnesses (show the feeling, never a
diagnosis). No medical, money or legal advice (no pills, therapy, doctors, investing, loans, lawyers). No religion and
no politics. Nobody under fifteen is shown. Kind to everyone: the shadows are the enemy, never a group of people.

WHAT ELSE YOU WRITE
- title: a Short's title is its hook on YouTube: what makes someone tap, at most 60 characters, true to the story, no
  hashtags or emojis. A long film's title names it (its topic goes on YouTube by itself).
- topic: the struggle at its heart, 1 to 4 words.
- logline: the story in one sentence.
- description: 1 to 3 sentences for YouTube that make someone want to watch, no hashtags.
- tags: 3 to 12 search words.
- thumbnail: the words on its thumbnail or cover: lead (1-4 words, a question or a hook) and punch (1-3 words, the hit).
- a long film: chapters (4 to 6, each named in 1 to 4 words) and each beat's chapter number."""


def writer() -> str:
    shapes = "\n".join(f"- {k}: {v}" for k, v in SHAPES.items())
    return WRITER.format(shapes=shapes, library=_library())


def seconds(form: str) -> tuple[float, float]:
    """How long a film of this form runs on screen, in seconds (series.minutes)."""
    low, high = series.minutes(form)
    return round(low * 60, 1), round(high * 60, 1)


def recent_summary(v: dict) -> str:
    """A recent stickman story in one line, for the writer's "not like these"."""
    story = v["plan"].get("story") or {}
    beats = story.get("beats") or []
    first = next((ln["text"] for b in beats for ln in b.get("lines") or []), "")
    last = story.get("end_line") or ""
    return (f"\"{story.get('title') or ''}\" ({story.get('kind') or ''}: {story.get('topic') or ''}; shape "
            f"{story.get('shape') or '?'})" + (f", hook \"{first}\"" if first else "") + (f", end \"{last}\"" if last else ""))


def recent_stickman(recent: list[dict]) -> list[dict]:
    return [v for v in recent if (v["plan"].get("story") or {}).get("look") == LOOK]


def message(brief: dict, recent: list[dict] | None = None, form: str = "short") -> str:
    """The writer's message for one story: its kind, topic and concept, its form, the recent stories to be unlike, and
    what has been learned."""
    from agents import theme

    F = FORMS[form]
    low, high = seconds(form)
    recent = recent_stickman(theme.recent_stories() if recent is None else recent)
    kind = brief.get("kind") if brief.get("kind") in KINDS else "battle"
    what = (f"A BATTLE: him against {brief.get('topic') or 'a habit'}"
            + (f", answered with {brief['virtue']}" if brief.get("virtue") else "") if kind == "battle"
            else f"A LESSON: {brief.get('topic') or 'a life lesson'}")
    form_words = (f"A SHORT: {F['beats'][0]}-{F['beats'][1]} beats, {low:g}-{high:g} seconds on screen ({F['aim']}), "
                  f"{F['words'][0]}-{F['words'][1]} words in all, {F['places'][0]}-{F['places'][1]} places, on "
                  f"{F['frame']}." if form == "short" else
                  f"A LONG FILM: {F['beats'][0]}-{F['beats'][1]} beats in {F['chapters'][0]}-{F['chapters'][1]} "
                  f"chapters, {low / 60:g}-{high / 60:g} minutes ({F['aim']}), {F['words'][0]}-{F['words'][1]} words in "
                  f"all, {F['places'][0]}-{F['places'][1]} places, on {F['frame']}.")
    timing = (f"How the film is timed (code does it): each line is written at about {SW.WRITE_PER_CHAR} s a letter, then "
              f"stays {SW.HOLD_LEAST:g} s + {SW.HOLD_PER_WORD:g} s a word to be read; a beat with no words lasts "
              f"{SW.QUIET_BEAT:g} s.")
    shapes = [((v["plan"].get("story") or {}).get("shape")) for v in recent[:3]]
    avoid = "\n".join(f"  - {recent_summary(v)}" for v in recent[:10]) or "  - (nothing yet)"
    return (f"{what}.\n\nTHE CONCEPT:\n{brief.get('concept') or brief.get('instruction') or ''}\n\n{form_words}\n{timing}\n\n"
            f"The channel's latest stories (make this one unlike them: another shape, hook, places and end):\n{avoid}\n"
            + (f"Shapes not to use this time: {', '.join(s for s in shapes if s)}\n" if any(shapes) else "")
            + (f"What has worked so far: {advice(('story',))}\n" if advice(("story",)) else "")
            + taught("story")
            + "\nWrite the story.")


def schema(form: str) -> dict:
    line = {"type": "object", "properties": {
        "voice": {"type": "string", "enum": list(SW.VOICES)},
        "text": {"type": "string", "description": "the words written on screen"}}, "required": ["voice", "text"]}
    beat = {"type": "object", "properties": {
        "picture": {"type": "string", "description": "what we see, in plain words: the place, what he does, the shadows "
                                                     "and what they do, other people, objects, effects"},
        "mood": {"type": "string", "enum": list(SW.MOODS)},
        "lines": {"type": "array", "items": line, "description": f"0 to {LINES_MOST} lines, in the order written"}},
        "required": ["picture", "mood", "lines"]}
    if form == "long":
        beat["properties"]["chapter"] = {"type": "integer", "description": "its chapter's number (1 = the first)"}
        beat["required"].append("chapter")
    props = {
        "title": {"type": "string"}, "topic": {"type": "string"},
        "shape": {"type": "string", "enum": list(SHAPES)},
        "logline": {"type": "string"}, "description": {"type": "string"},
        "tags": {"type": "array", "items": {"type": "string"}},
        "thumbnail": {"type": "object", "properties": {"lead": {"type": "string"}, "punch": {"type": "string"}},
                      "required": ["lead", "punch"]},
        "beats": {"type": "array", "items": beat}}
    need = ["title", "topic", "shape", "logline", "description", "tags", "thumbnail", "beats"]
    if form == "long":
        props["chapters"] = {"type": "array", "items": {"type": "string"}, "description": "the chapters' names"}
        need.append("chapters")
    return {"type": "object", "properties": props, "required": need}


# --- checking it -----------------------------------------------------------------------------------------------------------
def _clean(text) -> str:
    return " ".join(str(text or "").replace("…", "...").replace("’", "'").split()).strip()


def _plain(text: str) -> str:
    return " ".join(re.sub(r"[^a-z0-9' ]+", " ", str(text).lower()).split())


def _words(text: str) -> int:
    return len(_plain(text).split())


def estimate(beats: list[dict]) -> float:
    """How long the film runs on screen (its beats' seconds: stick_words.beat_seconds)."""
    return round(sum(b["seconds"] for b in beats), 1)


def _time(beats: list[dict]) -> None:
    for k, b in enumerate(beats):
        b["seconds"] = SW.beat_seconds([ln["text"] for ln in b["lines"]], first=k == 0, last=k == len(beats) - 1)


def check_story(raw: dict, brief: dict, form: str = "short", recent: list[dict] | None = None) -> tuple[dict, list, list]:
    """(story, problems, notes): the answer as code takes it and what's wrong with it, in words for Gemini. Problems are
    sent back; notes too, but a story with notes only is kept."""
    F = FORMS[form]
    problems, notes = [], []
    kind = brief.get("kind") if brief.get("kind") in KINDS else "battle"
    title = _clean(raw.get("title")).strip("\"'")
    topic = _clean(brief.get("topic") or raw.get("topic")).strip("\"'.")
    shape = raw.get("shape") if raw.get("shape") in SHAPES else ""
    chapters = [_clean(c).strip("\"'.") for c in raw.get("chapters") or []] if form == "long" else []
    beats = []
    for k, rb in enumerate(raw.get("beats") or []):
        where = f"beat {k + 1}"
        picture = _clean(rb.get("picture"))
        mood = rb.get("mood") if rb.get("mood") in SW.MOODS else "quiet"
        lines = []
        for i, ln in enumerate(rb.get("lines") or []):
            voice, text = ln.get("voice"), _clean(ln.get("text")).strip("\"")
            if voice not in SW.VOICES:
                problems.append(f"{where}: line {i + 1}'s voice is one of {', '.join(SW.VOICES)}")
                continue
            if not text:
                continue
            n = _words(text)
            if n > SW.WORDS_MOST[voice]:
                problems.append(f"{where}: \"{text}\" has {n} words; a {voice} line has {SW.WORDS_MOST[voice]} at most")
            if "\n" in str(ln.get("text") or "") or len(text) > 70:
                problems.append(f"{where}: \"{text[:40]}...\" is too long for one line on screen")
            if voice == "shadow" and SW.SHADOW_NEVER.search(text):
                problems.append(f"{where}: a shadow only tempts or doubts, never \"{SW.SHADOW_NEVER.search(text).group(0)}\"")
            if voice == "caption" and re.search(r"[.!?]$", text) and not text.endswith("..."):
                notes.append(f"{where}: a caption is a time or a place, no sentence: \"{text}\"")
            if CLICHES.search(text) or EMOJI.search(text):
                problems.append(f"{where}: \"{text}\": no hashtags, emojis, greetings or internet clichés")
            lines.append({"voice": voice, "text": text})
        if len(lines) > LINES_MOST:
            problems.append(f"{where}: {len(lines)} lines; a beat has {LINES_MOST} at most (split it in two)")
        if not PICTURE_WORDS[0] <= _words(picture) <= PICTURE_WORDS[1]:
            problems.append(f"{where}: its picture in {PICTURE_WORDS[0]}-{PICTURE_WORDS[1]} plain words (now "
                            f"{_words(picture)})")
        if any(ln["voice"] == "shadow" for ln in lines) and not re.search(r"\bshadows?\b", picture, re.I):
            notes.append(f"{where}: a shadow speaks, so the picture shows it (and what it does)")
        if any(ln["voice"] == "message" for ln in lines) and not re.search(r"\bphone\b", picture, re.I):
            notes.append(f"{where}: a message arrives, so his phone is in the picture")
        if any(ln["voice"] == "other" for ln in lines) and not re.search(
                r"\b(man|woman|friend|person|people|someone|another|other|stranger|stick figures?|coach|brother|sister|"
                r"mother|father|mom|dad|boss|teacher|neighbour|neighbor|crowd|he and|they)\b", picture, re.I):
            notes.append(f"{where}: someone else speaks, so the picture shows them")
        chapter = None
        if form == "long":
            try:
                chapter = int(rb.get("chapter"))
            except (TypeError, ValueError):
                chapter = 0
        beats.append({"n": k + 1, "picture": picture, "mood": mood, "lines": lines[:LINES_MOST],
                      **({"chapter": chapter} if form == "long" else {})})
    _time(beats)
    texts = [ln["text"] for b in beats for ln in b["lines"]]
    voices = [ln["voice"] for b in beats for ln in b["lines"]]
    words = sum(_words(t) for t in texts)
    runs = estimate(beats)

    # the story's size
    if not F["beats"][0] <= len(beats) <= F["beats"][1]:
        problems.append(f"{len(beats)} beats: write {F['beats'][0]}-{F['beats'][1]}")
    if not F["words"][0] <= words <= F["words"][1]:
        problems.append(f"{words} words on screen in all: write {F['words'][0]}-{F['words'][1]}")
    low, high = seconds(form)
    if not low <= runs <= high:
        quiet = sum(1 for b in beats if not b["lines"])
        problems.append(f"the film would run {runs:g} s (each line written, then read for {SW.HOLD_LEAST:g} s + "
                        f"{SW.HOLD_PER_WORD:g} s a word; {quiet} beats without words, {SW.QUIET_BEAT:g} s each): it must "
                        f"run {low:g}-{high:g} s, so "
                        + ("add beats or words" if runs < low else "cut beats or words (shorter lines, fewer of them)"))

    # the hook and the end
    if beats:
        first = beats[0]["lines"]
        if not first or all(ln["voice"] == "caption" for ln in first):
            problems.append("beat 1: the hook is a line (his, a shadow's or someone's) on screen in the first second")
        elif _words(first[0]["text"]) > HOOK_WORDS:
            problems.append(f"beat 1: the hook \"{first[0]['text']}\" in {HOOK_WORDS} words at most")
        last = beats[-1]["lines"]
        mine = [ln for ln in last if ln["voice"] == "him"]
        if not mine:
            problems.append("the last beat ends on his line (the one people screenshot)")
        elif _words(mine[-1]["text"]) > END_WORDS:
            problems.append(f"the last line \"{mine[-1]['text']}\" in {END_WORDS} words at most")
        if any(ln["voice"] == "shadow" for ln in last):
            problems.append("no shadow speaks in the last beat")
    end_line = next((ln["text"] for ln in reversed(beats[-1]["lines"]) if ln["voice"] == "him"), "") if beats else ""

    # the kind
    shadow_lines = voices.count("shadow")
    if kind == "battle":
        if shadow_lines < SHADOW_LINES:
            problems.append(f"a battle: the shadows whisper at least {SHADOW_LINES} lines (now {shadow_lines})")
        last_shadow = max((k for k, b in enumerate(beats) for ln in b["lines"] if ln["voice"] == "shadow"), default=-1)
        if last_shadow >= 0 and not any(ln["voice"] == "him" for b in beats[last_shadow + 1:] for ln in b["lines"]):
            problems.append("after the shadows' last whisper he answers them (his line)")

    # the shape, the title and the rest
    if not shape:
        problems.append(f"shape: one of {', '.join(SHAPES)}")
    recent = recent_stickman(recent or [])
    if shape and any((v["plan"].get("story") or {}).get("shape") == shape for v in recent[:2]):
        problems.append(f"the shape {shape} was used by one of the last two stories: choose another")
    if form == "short" and (len(title.split()) < 2 or len(title) > TITLE_CHARS):
        problems.append(f"the title: its hook, 2 words or more and {TITLE_CHARS} characters at most (now {len(title)})")
    if CLICHES.search(title) or EMOJI.search(title):
        problems.append("the title: no hashtags, emojis or clichés")
    for v in recent:
        other = (v["plan"].get("story") or {}).get("title") or ""
        if other and difflib.SequenceMatcher(None, _plain(title), _plain(other)).ratio() >= SAME_TITLE:
            problems.append(f"the title is too close to a recent one (\"{other}\")")
            break
        if end_line and _plain(end_line) == _plain((v["plan"].get("story") or {}).get("end_line") or ""):
            problems.append(f"the last line \"{end_line}\" ended a recent story: this story's own")
            break
    if not TOPIC_WORDS[0] <= len(topic.split()) <= TOPIC_WORDS[1]:
        problems.append(f"topic: {TOPIC_WORDS[0]}-{TOPIC_WORDS[1]} words")
    description = _clean(raw.get("description"))
    if not 8 <= _words(description) <= 80 or "#" in description:
        problems.append("description: 1-3 sentences, no hashtags")
    tags = [t for t in (_clean(t).strip("#").lower() for t in raw.get("tags") or []) if t and len(t) <= 30]
    if len(tags) < TAGS[0]:
        notes.append(f"tags: {TAGS[0]}-{TAGS[1]} search words")
    thumb = {k: _clean((raw.get("thumbnail") or {}).get(k)).strip("\"") for k in THUMB_WORDS}
    for k, (lo, hi) in THUMB_WORDS.items():
        if not lo <= len(thumb[k].split()) <= hi:
            problems.append(f"thumbnail {k}: {lo}-{hi} words")
    if form == "long":
        if not F["chapters"][0] <= len(chapters) <= F["chapters"][1] or any(
                not CHAPTER_WORDS[0] <= len(c.split()) <= CHAPTER_WORDS[1] for c in chapters):
            problems.append(f"chapters: {F['chapters'][0]}-{F['chapters'][1]}, each named in {CHAPTER_WORDS[0]}-"
                            f"{CHAPTER_WORDS[1]} words")
        numbers = [b.get("chapter") or 0 for b in beats]
        if numbers and (numbers[0] != 1 or any(b < a for a, b in zip(numbers, numbers[1:]))
                        or any(n < 1 or n > len(chapters) for n in numbers)
                        or any(b - a > 1 for a, b in zip(numbers, numbers[1:]))):
            problems.append("each beat's chapter: 1 to the number of chapters, in order, starting at 1")
        elif chapters:
            short = [c for c in range(1, len(chapters) + 1) if numbers.count(c) < CHAPTER_BEATS]
            if short:
                problems.append(f"chapters {', '.join(map(str, short))}: {CHAPTER_BEATS} beats each at least")

    # the rules
    everything = ". ".join([title, topic, raw.get("logline") or "", description, " ".join(tags), *thumb.values(),
                            *chapters, *[b["picture"] for b in beats], *texts])
    story_like = {"topic": topic, "instruction": brief.get("concept") or "", "title": title}
    problems += rules_broken(everything, kids=kids_allowed(story_like)) + stick_rules_broken(everything)

    story = {"look": LOOK, "format": "beats", "form": form, "kind": kind, "topic": topic, "theme": topic,
             "virtue": brief.get("virtue") or "", "title": title, "shape": shape, "logline": _clean(raw.get("logline")),
             "description": description, "tags": tags[:TAGS[1]], "thumbnail": thumb, "chapters": chapters,
             "beats": beats, "end_line": end_line, "words": words, "estimate": runs}
    return story, problems, notes


HARD_WORDS = ("explicit", "gore", "brand", "adult", "children", "under fifteen", "mental illness", "advice", "religion",
              "politics", "a shadow only tempts")


def write(brief: dict, progress=log, form: str = "short") -> dict:
    """The story for the brief (Agent 1's concept, or yours) at its form: {"story", "script", "metadata"}. Raises when no
    try keeps the rules or comes near the form."""
    from agents import theme

    form = form if form in FORMS else "short"
    recent = theme.recent_stories()
    base = message(brief, recent, form)
    system = writer()
    best, complaints, raw = None, [], {}
    for attempt in range(TRIES):
        prompt = base
        if complaints:
            prompt += ("\n\nYour last draft is below, with these problems. Write the whole story again with every one "
                       "fixed, keeping what works:\n- " + "\n- ".join(complaints[:30]) + "\nThe draft: "
                       + json.dumps(raw, ensure_ascii=False))
        progress("Writing the story" + (f" (again: {len(complaints)} problems)" if complaints else ""))
        raw = llm.generate_json([prompt], schema(form), system, careful=True, thinking="MEDIUM", timeout_ms=300_000,
                                patient=True, strong=True, progress=progress)
        story, problems, notes = check_story(raw, brief, form, recent)
        complaints = problems + notes
        if best is None or (len(problems), len(notes)) < (len(best[1]), len(best[2])):
            best = (story, problems, notes)
        if not problems:   # (notes alone aren't worth another strong request: Agent 3 sees to them)
            break
        progress("Story problems: " + "; ".join(complaints[:5]))
    story, problems, notes = best
    hard = [p for p in problems if any(w in p for w in HARD_WORDS)]
    if hard or len(problems) > 4 or not story["beats"]:
        raise RuntimeError("the story keeps breaking the rules: " + "; ".join((hard or problems)[:4]))
    if problems or notes:
        progress("Kept with notes: " + "; ".join((problems + notes)[:6]))
    story["notes"] = problems + notes
    progress(f"Story written: \"{story['title']}\" ({story['kind']}: {story['topic']}, {story['shape']}), "
             f"{len(story['beats'])} beats, {story['words']} words, about {clock(story['estimate'])}")
    return {"story": story, "script": {"look": LOOK, "lines": lines_of(story), "seconds": story["estimate"],
                                       "case_title": story["title"]},
            "metadata": metadata(story)}


def clock(seconds: float) -> str:
    return f"{int(seconds) // 60}:{int(seconds) % 60:02d}"


# --- what YouTube shows ----------------------------------------------------------------------------------------------------
LONG_TITLE_END = " | An animated short film"  # a long film's title on YouTube: its topic in capitals, then this (your
#   format, 2026-11-24: "PROCRASTINATION | An animated short film"); a Short keeps its own hook title
HEADLINE_WORDS, HEADLINE_CHARS = 5, 34          # the topic part of a long film's title, at most
WORD_CHARS = 18                                 # (no word on screen or in a title longer than this)


def headline(story: dict) -> str:
    """A long film's topic for its YouTube title, in capitals: the one you set on the dashboard (story["headline"]), else
    its topic ("the phone": "THE PHONE")."""
    words = story.get("headline") or story.get("topic") or re.split(
        r"\s+(?:and|&|vs\.?|versus|or)\s+|[,;:(/]", story.get("theme") or "")[0]
    return " ".join(str(words).split()[:HEADLINE_WORDS]).strip(" .-|").upper()


def youtube_title(story: dict) -> str:
    """The video's title on YouTube: a long film's is its topic in capitals and LONG_TITLE_END; a Short's is its own."""
    top = headline(story) if story.get("form") != "short" else ""
    return f"{top}{LONG_TITLE_END}" if top else story["title"]


def metadata(story: dict) -> dict:
    """The video's title, description (the Publisher adds the chapters and the credits), tags, hashtags and thumbnail
    words."""
    cfg = series.settings()
    theme = story.get("topic") or story.get("theme") or ""
    word = re.sub(r"[^a-z0-9]", "", theme.lower())
    hashtags = list(dict.fromkeys([*(cfg.get("hashtags") or []), f"#{word}" if word else ""]))
    tags = list(dict.fromkeys([theme.lower(), "motivation", "stickman", "animation", "short film", "animated story",
                               "self improvement", *(story.get("tags") or [])]))[:15]
    thumb = story.get("thumbnail") or {}
    return {"title": youtube_title(story), "description": story.get("description") or story.get("logline") or "",
            "tags": [t for t in tags if t], "hashtags": [h for h in hashtags if h],
            "thumbnail_text": " ".join(w for w in (thumb.get("lead", ""), thumb.get("punch", "")) if w) or theme.upper()}


def lines_of(story: dict) -> list[dict]:
    """The film's beats for the plan's script: what each shows, its lines and seconds."""
    return [{"beat": b["n"], "text": b["picture"], "lines": b["lines"], "mood": b["mood"], "seconds": b["seconds"],
             **({"chapter": b["chapter"]} if "chapter" in b else {})} for b in story.get("beats") or []]


# --- your changes from the dashboard ---------------------------------------------------------------------------------------
def apply_edits(plan: dict, edits: dict) -> dict:
    """Your changes to a story from the dashboard: its title (a long film: its topic) and a line's words ({"lines":
    [{"beat" (1 = the first), "line" (1 = its first), "text"}]}). The channel's rules hold. Returns the plan (the caller
    drops the old film and review)."""
    story = json.loads(json.dumps(plan["story"]))
    if story.get("look") != LOOK:
        raise ValueError("This story was made in an older look: its words can't be changed here any more.")
    if "title" in edits and story.get("form") != "short":   # (a long film: you set its topic, LONG_TITLE_END follows)
        top = re.sub(r"\|\s*an animated short film\s*$", "", _clean(edits["title"]), flags=re.I).strip(" \"'|")
        if not top or len(top.split()) > HEADLINE_WORDS or len(top) > HEADLINE_CHARS:
            raise ValueError(f"The title: its topic, 1 to {HEADLINE_WORDS} words and {HEADLINE_CHARS} characters at most "
                             f"(“{LONG_TITLE_END.strip(' |')}” follows it by itself).")
        story["headline"] = top.upper()
    elif "title" in edits:
        title = _clean(edits["title"]).strip(" \"'")
        if len(title.split()) < 2 or len(title) > TITLE_CHARS:
            raise ValueError(f"The title: 2 words or more, {TITLE_CHARS} characters at most.")
        story["title"] = title
    for e in edits.get("lines") or []:
        k, i = int(e["beat"]) - 1, int(e["line"]) - 1
        beats = story["beats"]
        if not 0 <= k < len(beats) or not 0 <= i < len(beats[k]["lines"]):
            raise ValueError(f"There's no line {i + 1} in beat {k + 1}.")
        ln = beats[k]["lines"][i]
        text = _clean(e.get("text")).strip(" \"")
        most = SW.WORDS_MOST[ln["voice"]]
        if not text or _words(text) > most or len(text) > 70 or any(len(w) > WORD_CHARS for w in text.split()):
            raise ValueError(f"Beat {k + 1}, line {i + 1} ({ln['voice']}): 1 to {most} words.")
        if ln["voice"] == "shadow" and SW.SHADOW_NEVER.search(text):
            raise ValueError(f"Beat {k + 1}, line {i + 1}: a shadow only tempts or doubts (never about self-harm, dying "
                             "or anything sexual).")
        ln["text"] = text
    texts = [story["title"], story.get("headline") or ""] + [ln["text"] for b in story["beats"] for ln in b["lines"]]
    problems = rules_broken(". ".join(texts), kids=kids_allowed(story)) + stick_rules_broken(". ".join(texts))
    if problems:
        raise ValueError("The channel's rules: " + "; ".join(problems))
    _time(story["beats"])
    story["estimate"] = estimate(story["beats"])
    story["end_line"] = next((ln["text"] for ln in reversed(story["beats"][-1]["lines"]) if ln["voice"] == "him"),
                             story.get("end_line") or "")
    return {**plan, "brief": plan.get("brief") or {}, "story": story, "edited_at": _now_iso(),
            "script": {**(plan.get("script") or {}), "lines": lines_of(story), "seconds": story["estimate"],
                       "case_title": story["title"]},
            "metadata": {**(plan.get("metadata") or {}), "title": youtube_title(story)}}


def _now_iso() -> str:
    import db

    return db.now_iso()


def run(brief: dict, progress=log, form: str = "short") -> dict:
    what = "a Short's story" if form == "short" else "the long film's story"
    return act("story", f"Write {what}: {(brief.get('concept') or brief.get('instruction') or '')[:80]}", write, brief,
               progress=progress, form=form)


# --- (until Step 4 of the plan removes the older looks' code: what it still reads from here) -----------------------------
STAGES = ["cold_open", "pit", "breaking_point", "decision", "struggle", "grind", "results", "payoff", "new_life"]
STAGE_NAMES = {s: s.replace("_", " ").capitalize() for s in STAGES}
PEOPLE_MOST = 8
_KEPT = (kids_rule, school_story, under_fifteen)
HERO_WORDS = {"him", "he", "hero", "the_hero", "main_character", "protagonist", "the_protagonist", "the_man", "me", "i"}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.strip().splitlines()[0])
    parser.add_argument("--brief", help="the concept, word for word")
    parser.add_argument("--kind", choices=KINDS, help="(with --brief) battle or lesson")
    parser.add_argument("--topic", help="Agent 1 writes a concept about this topic first")
    parser.add_argument("--form", choices=tuple(FORMS), default="short")
    parser.add_argument("--out", help="save the story as JSON here")
    args = parser.parse_args()
    from agents import theme
    try:
        if args.brief:
            text = " ".join(args.brief.split())
            brief = {"mode": "request", "instruction": text, "concept": text, "topic": args.topic or "",
                     "theme": args.topic or "", "kind": args.kind or "battle", "form": args.form}
        else:
            brief = theme.pick(topic=args.topic, form=args.form)["brief"]
        written = write(brief, form=args.form)
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1
    text = json.dumps({"brief": brief, **written}, indent=1, ensure_ascii=False)
    if args.out:
        from pathlib import Path

        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(text, encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
