"""
Agent 1, Theme: the next stickman story's topic and concept (the stickman channel, your plan of 2026-12-11).

Two kinds of story, in turn (the other one from the last story's):
  - a BATTLE: him against a habit or a doubt (series.themes "vices"), answered with a virtue ("virtues"), the habit shown
    as red-eyed shadows that tempt him;
  - a LESSON: a mindset or life lesson ("lessons"), lived in a small situation.
A topic isn't used again within series.repeat_after_days. Gemini (one light request) writes the concept: the situation,
the fresh angle, the turn and how it should feel, 40-130 words, for the writer (Agent 2, agents/story.py). Code checks it
(check_concept): its size, the channel's rules (agents/rules.py) and that it isn't a recent concept again; at most TRIES.

Your own brief, typed on the Themes page, goes first: a word or two is the topic the concept is about; more is the
concept itself, word for word.

Usage:
    python -m agents.theme                         # the next concept (nothing saved)
    python -m agents.theme --topic "the phone"     # a concept about one topic
    python -m agents.theme --form long
"""

import argparse
import difflib
import json
import re
import sys
from datetime import timedelta

import db
import llm
import series
from agents.base import act, advice, log, taught
from agents.rules import kids_allowed, rules_broken, stick_rules_broken

TRIES = 3
KINDS = ("battle", "lesson")
CONCEPT_WORDS = (40, 130)
TOPIC_WORDS = (1, 4)
SAME_CONCEPT = 0.5          # this close (difflib's ratio of the words) to a recent concept is the same story again
SCHEMA = {"type": "object", "properties": {
    "topic": {"type": "string", "description": "the story's topic in 1-4 words (it names the video)"},
    "virtue": {"type": "string", "description": "a battle: the virtue that answers the habit (1-3 words); a lesson: empty"},
    "concept": {"type": "string", "description": "the concept, said to the writer, 40-130 words"}},
    "required": ["topic", "virtue", "concept"]}
SYSTEM = """You come up with the next story for a channel of short animated films: a glowing white stickman on pure
black, his words hand-written beside him, no voice. Habits and doubts appear as red-eyed smoky shadows that whisper to
him. The films are watched on phones, mostly by people 16 to 30.

You write a CONCEPT for the channel's scriptwriter: 40 to 130 words, plain words, said to the writer. It says:
- the situation: where he is and what keeps happening (concrete, ordinary, recognisable: his room at 2 AM, the gym
  he never goes back to, the message he never sends);
- the angle: what makes this one fresh and true, the thing the viewer hasn't seen said this way;
- the turn: what changes in him, and how (never luck, never someone saving him);
- how it should feel at the end.
Two kinds, as the message says:
- a BATTLE: him against a habit or a doubt, which tempts him through the shadows; name the virtue he answers it with.
- a LESSON: a mindset or life lesson, lived in a small situation, never lectured (other people can be in it).

It happens in places the films can draw: {places}. Nowhere else.

Make it a story only this channel would tell: specific, not a poster slogan. Never the same situation, angle or turn as
the channel's recent concepts. The channel's rules: nothing explicit (a sexual habit only ever implied), no gore,
weapons, self-harm or suicide, no real people, brands or companies, no named mental illnesses, no medical, money or legal
advice, no religion, no politics, nobody under fifteen shown."""
def system() -> str:
    import stick_words as SW

    return SYSTEM.format(places="; ".join(f"{k}: {v['says']}" for k, v in SW.PLACES.items()))


FORMS = {
    "short": "This is for a Short: 35-55 seconds, 8-12 pictures, 1-3 places. One clear moment of change.",
    "long": "This is for a long film: 3-5 minutes, 40-70 pictures in 4-6 chapters, several places. A journey with "
            "setbacks, told in chapters.",
}


def _plain(text: str) -> str:
    return " ".join(re.sub(r"[^a-z0-9' ]+", " ", str(text).lower()).split())


def recent_stories(days: int = 120) -> list[dict]:
    """The series' stories of the last `days`, newest first (their briefs, titles and what they were about only:
    db.LIGHT). Stories set aside (skipped) are left out."""
    return [v for v in db.recent_videos(days=days, parts=("brief", "metadata.title", "story.title", "story.look",
                                                          "story.kind", "story.topic", "story.shape", "story.end_line",
                                                          "story.beats", "story.logline"))
            if v["format"] == series.STORY and v["plan"].get("brief") and v["status"] not in ("skipped",)]


def _stickman(recent: list[dict]) -> list[dict]:
    return [v for v in recent if (v["plan"].get("brief") or {}).get("kind") in KINDS]


def kind_of(topic: str) -> str:
    """battle or lesson, by the settings' lists (a topic on neither is a battle with that habit)."""
    return "lesson" if _plain(topic) in {_plain(t) for t in series.themes()["lessons"]} else "battle"


def candidates(recent: list[dict], avoid: list[str] | None = None) -> tuple[str, list[str]]:
    """The kind due (the other one from the last stickman story's) and its topics not used lately."""
    themes = series.themes()
    mine = _stickman(recent)
    last = next(((v["plan"].get("brief") or {}).get("kind") for v in mine), None)
    kind = "lesson" if last == "battle" else "battle"
    days = int(series.settings().get("repeat_after_days") or 14)
    cutoff = db.now_iso(-timedelta(days=days))
    used = {_plain((v["plan"].get("brief") or {}).get("topic") or "") for v in mine if v["created_at"] >= cutoff}
    avoid = {_plain(a) for a in avoid or []}
    lists = {"battle": themes["vices"], "lesson": themes["lessons"]}
    for k in (kind, "lesson" if kind == "battle" else "battle"):
        pool = [t for t in lists[k] if _plain(t) not in used and _plain(t) not in avoid]
        if pool:
            return k, pool
    order = [_plain((v["plan"].get("brief") or {}).get("topic") or "") for v in mine]   # (all used: the oldest ones)
    pool = sorted(lists[kind], key=lambda t: -(order.index(_plain(t)) if _plain(t) in order else 10_000))
    return kind, pool[:3] or ["procrastination"]


def _recent_concepts(recent: list[dict]) -> list[str]:
    return [c for c in ((v["plan"].get("brief") or {}).get("concept") for v in _stickman(recent)[:12]) if c]


def check_concept(raw: dict, kind: str, topic: str = "", recent_concepts: list[str] | None = None) -> tuple[dict, list]:
    """({topic, virtue, concept}, problems): the answer as code takes it and what's wrong with it, in words for Gemini.
    `topic`: the owner's (or the one asked for), kept whatever Gemini says."""
    problems = []
    if not topic:
        topic = " ".join(re.sub(r"[^A-Za-z' -]+", " ", str(raw.get("topic") or "")).split()).strip(" -'")
        if not TOPIC_WORDS[0] <= len(topic.split()) <= TOPIC_WORDS[1] or len(topic) > 40:
            problems.append(f"the topic in {TOPIC_WORDS[0]}-{TOPIC_WORDS[1]} words")
    virtue = " ".join(str(raw.get("virtue") or "").split()).strip(" .") if kind == "battle" else ""
    if kind == "battle" and not 1 <= len(virtue.split()) <= 3:
        problems.append("a battle: the virtue that answers the habit, in 1-3 words")
    concept = " ".join(str(raw.get("concept") or "").replace("**", "").split())
    n = len(concept.split())
    if not CONCEPT_WORDS[0] <= n <= CONCEPT_WORDS[1]:
        problems.append(f"the concept has {n} words: write {CONCEPT_WORDS[0]}-{CONCEPT_WORDS[1]}")
    text = f"{topic}. {virtue}. {concept}"
    problems += rules_broken(text, kids=kids_allowed({"topic": topic, "instruction": concept})) + stick_rules_broken(text)
    for other in recent_concepts or []:
        if difflib.SequenceMatcher(None, _plain(concept).split(), _plain(other).split()).ratio() >= SAME_CONCEPT:
            problems.append("that's too close to a recent concept: a new situation, angle and turn")
            break
    return {"topic": topic, "virtue": virtue, "concept": concept}, problems


def write_concept(kind: str, pool: list[str], recent: list[dict], form: str = "short", topic: str = "",
                  avoid: list[str] | None = None, progress=log) -> dict:
    """{topic, virtue, concept}: one light Gemini request, its answer checked (check_concept), at most TRIES times."""
    concepts = _recent_concepts(recent)
    from agents.story import recent_summary
    stories = [recent_summary(v) for v in recent if (v["plan"].get("story") or {}).get("look") == "stickman"][:10]
    complaints, raw = [], {}
    for attempt in range(TRIES):
        if topic:
            ask = f"A {kind.upper()} about {topic.upper()} (the owner's choice).\n"
        else:
            what = "habits and doubts" if kind == "battle" else "lessons"
            ask = (f"A {kind.upper()}. The {what} the channel hasn't used lately: {json.dumps(pool)}. Choose one; topic "
                   "names it.\n"
                   + (f"Not these (they didn't work out today): {json.dumps(avoid)}\n" if avoid else ""))
        if kind == "battle" and not topic:
            ask += f"Virtues it could be answered with: {json.dumps(series.themes()['virtues'])} (or another).\n"
        prompt = (ask + FORMS.get(form, FORMS["short"]) + "\n"
                  + f"The channel's recent stories: {json.dumps(stories, ensure_ascii=False) if stories else 'none yet'}\n"
                  + f"Recent concepts (never repeat one): "
                    f"{json.dumps(concepts[:6], ensure_ascii=False) if concepts else 'none yet'}\n"
                  + (f"What has worked so far: {advice(('theme',))}\n" if advice(("theme",)) else "")
                  + taught("theme")
                  + (f"Your last answer had these problems, fix them: {'; '.join(complaints)}\nYour last answer: "
                     f"{json.dumps(raw, ensure_ascii=False)[:2000]}\n" if complaints else "")
                  + "Write the concept.")
        progress(f"Writing the {kind}'s concept" + (f" (again: {len(complaints)} problems)" if complaints else ""))
        raw = llm.generate_json([prompt], SCHEMA, system(), progress=progress)
        found, complaints = check_concept(raw, kind, topic, concepts)
        if not complaints:
            return found
        progress("Concept rejected: " + "; ".join(complaints))
    raise RuntimeError(f"no usable concept after {TRIES} tries: " + "; ".join(complaints))


def _request() -> dict | None:
    """Your oldest waiting brief from the Themes page, if any."""
    waiting = db.list_topics("waiting", limit=10)
    return waiting[0] if waiting else None


def pick(progress=log, avoid: list[str] | None = None, ready_now: bool = False, topic: str | None = None,
         form: str = "short", kind: str | None = None) -> dict:
    """The next story's brief (not saved: tools/jobs.py saves it with the story). `topic` (and `kind`): a concept about
    that topic instead of the ones due (the command line, tests)."""
    recent = recent_stories()
    request = None if topic else _request()
    if request:
        text = " ".join(str(request["text"]).split())
        if len(text.split()) > 3:   # your brief, word for word
            themes = series.themes()
            found = next((t for t in themes["vices"] + themes["lessons"]
                          if re.search(rf"\b{re.escape(_plain(t))}\b", _plain(text))), "")
            k = kind_of(found) if found else "battle"
            brief = {"mode": "request", "instruction": text, "concept": text, "topic": found, "theme": found,
                     "kind": k, "virtue": "", "direction": "", "why_now": "request", "request_id": request["id"],
                     "form": form}
            progress(f"The story's concept is yours: {text[:120]}")
            return {"brief": brief, "topic": found, "kind": k, "why_now": "request"}
        topic = text   # (a word or two: the topic)
    if topic:
        kind, pool = kind or kind_of(topic), [topic]
    else:
        kind, pool = candidates(recent, avoid)
    found = write_concept(kind, pool, recent, form, topic or "", avoid, progress)
    brief = {"mode": "concept", "instruction": found["concept"], "concept": found["concept"], "topic": found["topic"],
             "theme": found["topic"], "kind": kind, "virtue": found["virtue"], "direction": "",
             "why_now": "request" if request else "rotation", "request_id": request["id"] if request else None,
             "form": form}
    progress(f"The {kind}'s concept ({found['topic']}" + (f" vs {found['virtue']}" if found["virtue"] else "")
             + f"): {found['concept'][:160]}...")
    return {"brief": brief, "topic": found["topic"], "kind": kind, "why_now": brief["why_now"]}


def run(progress=log, avoid: list[str] | None = None, ready_now: bool = False, form: str = "short") -> dict:
    return act("theme", "Choose the story's topic and concept", pick, progress=progress, avoid=avoid,
               ready_now=ready_now, form=form)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.strip().splitlines()[0])
    parser.add_argument("--topic", help="a concept about this topic")
    parser.add_argument("--kind", choices=KINDS)
    parser.add_argument("--form", choices=("long", "short"), default="short")
    args = parser.parse_args()
    try:
        result = pick(topic=args.topic, form=args.form, kind=args.kind)
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1
    print(json.dumps(result["brief"], indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
