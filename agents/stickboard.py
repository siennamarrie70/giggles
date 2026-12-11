"""Agent 3, Visuals, for the stickman look (2026-12-11): turns each beat's picture (agents/story.py) into the library's
terms (tools/stick_words.py): its place, his move, other people's moves, effects, the shadows and what they do, the
framing, the transition into it and its mood. One Gemini request (strong models); code checks and repairs every shot,
and if Gemini is out each beat is matched to the library from its picture's own words, so a film is always made.

    python -m agents.stickboard story.json [--out boarded.json] [--offline]
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tools"), str(ROOT)]

import llm  # noqa: E402
import stick_words as SW  # noqa: E402
from agents.base import act, log  # noqa: E402

NEEDS = {"write": "desk", "type": "desk", "sleep": "bedroom", "wake_up": "bedroom", "climb_slope": "slope",
         "climb_stairs": "stairs", "push": "corridor", "mirror_look": "mirror"}
SEATS = {"sit": "park", "chair": "desk", "sit_bed": "bedroom", "lie_bed": "bedroom"}   # where a seated move can happen
STILL_SHADOW = ("burn", "shrink", "recoil")   # what a shadow may still do in the last beat

SYSTEM = """You are the storyboard artist of a channel of short animated films: a glowing white stickman on pure black,
red-eyed smoky shadows for his inner voices, hand-written words. Every picture is drawn in code from a fixed library;
you choose from it, beat by beat, so the film is clear, varied and moving.

For each beat you are given its picture (what we see) and its lines. Choose:
- place: where it happens. Stay in one place while the story stays there; change place only when the story moves.
- move: what HE does, the one move that best shows the picture and the feeling.
- others: moves of other people in the picture (0-2), only when the beat needs someone else.
- effects: 0-2 effects that show the feeling (never decoration for its own sake).
- shadows: the shadows in the picture (0-3) with what each does. A beat where a shadow speaks MUST show one (whisper,
  reach, circle...). When he wins, they recoil, shrink or burn. The last beat has none, or one burning away.
- framing: wide (the place, him small), medium (him whole), close (his upper body).
- transition: how the beat comes in: cut (most), dissolve (time passing), dip (a jump in time), flash (the turning point).
  The first beat is always a cut.
- mood: dark, tense, driving, warm or quiet. It sets the music.

Use only the library's names below, exactly as written.

{library}"""


def library() -> str:
    def block(title, table, key="says"):
        return title + ":\n" + "\n".join(f"  {k}: {v[key] if isinstance(v, dict) else v}" for k, v in table.items())

    return "\n\n".join([block("PLACES", SW.PLACES), block("MOVES (his and other people's)", SW.MOVES),
                        block("EFFECTS", SW.EFFECTS), block("SHADOW KINDS", SW.SHADOW_KINDS),
                        block("SHADOW ACTIONS", SW.SHADOW_ACTIONS), block("FRAMINGS", SW.FRAMINGS),
                        block("TRANSITIONS", SW.TRANSITIONS), block("MOODS", SW.MOODS)])


def schema() -> dict:
    s = {"type": "STRING"}
    return {"type": "OBJECT", "required": ["shots"], "properties": {"shots": {"type": "ARRAY", "items": {
        "type": "OBJECT", "required": ["beat", "place", "move", "framing", "transition", "mood"],
        "properties": {"beat": {"type": "INTEGER"}, "place": s, "move": s,
                       "others": {"type": "ARRAY", "items": s}, "effects": {"type": "ARRAY", "items": s},
                       "shadows": {"type": "ARRAY", "items": {"type": "OBJECT", "properties": {"kind": s, "action": s}}},
                       "framing": s, "transition": s, "mood": s}}}}}


def message(story: dict) -> str:
    rows = []
    for k, b in enumerate(story.get("beats") or []):
        lines = "; ".join(f"{x.get('voice')}: \"{x.get('text')}\"" for x in b.get("lines") or []) or "(no words)"
        chap = f" [chapter: {b['chapter']}]" if b.get("chapter") else ""
        rows.append(f"Beat {k + 1}{chap}. Picture: {b.get('picture')}. Mood: {b.get('mood')}. Lines: {lines}")
    return (f"The film: \"{story.get('title')}\" ({story.get('kind')}, {story.get('form')}). Its beats:\n\n"
            + "\n".join(rows) + f"\n\nGive exactly {len(story.get('beats') or [])} shots, one per beat, in order.")


# --- guessing from the picture's words (Gemini out, or a name it got wrong) ----------------------------------------------
def _words(text: str) -> list[str]:
    ws = re.findall(r"[a-z]+", str(text or "").lower())
    return ws + [f"{a}_{b}" for a, b in zip(ws, ws[1:])]


def guess(kind: str, text: str) -> str | None:
    for w in _words(text):
        got = SW.name_of(kind, w)
        if got:
            return got
    return None


# --- the check -----------------------------------------------------------------------------------------------------------
def check(raw: dict | None, story: dict) -> tuple[list[dict], list[str]]:
    """Every beat's shot in the library's terms, repaired where needed; and notes on what was repaired."""
    beats = story.get("beats") or []
    listed = (raw or {}).get("shots") if isinstance(raw, dict) else None
    listed = [s if isinstance(s, dict) else {} for s in listed] if isinstance(listed, list) else []
    got = {}
    for s in listed:
        try:
            got[int(s.get("beat") or 0)] = s
        except (TypeError, ValueError):
            pass
    shots, notes, place = [], [], None
    for k, b in enumerate(beats):
        s = got.get(k + 1) or (listed[k] if k < len(listed) else {})
        pic = b.get("picture") or ""
        voices = {x.get("voice") for x in b.get("lines") or []}
        move = SW.name_of("move", s.get("move")) or guess("move", pic) or ("stand_calm" if k == len(beats) - 1 else "stand")
        if s.get("move") and SW.name_of("move", s.get("move")) is None:
            notes.append(f"beat {k + 1}: move '{s.get('move')}' isn't in the library: {move}")
        p = SW.name_of("place", s.get("place")) or guess("place", pic) or place or "void"
        on = SW.MOVES[move].get("on", "floor")
        need = NEEDS.get(move) or (SEATS.get(on) if on in SEATS and p not in (SEATS[on], "park", "desk", "bedroom")
                                   else None)
        if need and need != p:
            notes.append(f"beat {k + 1}: {move} happens in the {need}, not the {p}")
            p = need
        others = [o for o in (SW.name_of("move", x) for x in s.get("others") or [] if isinstance(x, str)) if o][:SW.OTHERS_MOST]
        if "other" in voices and not others:
            others = ["talk"]
        effects = list(dict.fromkeys(e for e in (SW.name_of("effect", x) for x in s.get("effects") or []
                                                  if isinstance(x, str)) if e))[:2]
        shadows = []
        for sh in [x for x in s.get("shadows") or [] if isinstance(x, dict)][:SW.SHADOWS_MOST]:
            kind = sh.get("kind") if sh.get("kind") in SW.SHADOW_KINDS else "head"
            shadows.append({"kind": kind, "action": SW.name_of("shadow", sh.get("action")) or "whisper"})
        if "shadow" in voices and not shadows:
            shadows = [{"kind": "head", "action": "whisper"}]
            notes.append(f"beat {k + 1}: a shadow speaks, so one is shown")
        if k == len(beats) - 1:
            shadows = [x for x in shadows if x["action"] in STILL_SHADOW][:1]
        mood = s.get("mood") if s.get("mood") in SW.MOODS else (b.get("mood") if b.get("mood") in SW.MOODS else "dark")
        trans = s.get("transition") if s.get("transition") in SW.TRANSITIONS else "cut"
        shots.append({"beat": k + 1, "place": p, "move": move, "others": others, "effects": effects,
                      "shadows": shadows, "framing": s.get("framing") if s.get("framing") in SW.FRAMINGS else "medium",
                      "transition": "cut" if k == 0 else trans, "mood": mood,
                      "act": str(b.get("chapter") or "story"), "plate": f"s{k + 1}"})
        place = p
    return shots, notes


def design(story: dict, progress=log, offline: bool = False) -> dict:
    """The story with its shots (story["shots"], one per beat)."""
    raw = None
    if not offline:
        try:
            raw = llm.generate_json([message(story)], schema(), SYSTEM.replace("{library}", library()), careful=True,
                                    thinking="LOW", timeout_ms=240_000, patient=True, strong=True, progress=progress)
        except Exception as e:   # (Gemini out: the pictures' own words choose)
            progress(f"Agent 3 couldn't reach Gemini ({type(e).__name__}): each beat matched from its picture")
    shots, notes = check(raw, story)
    for n in notes[:8]:
        progress("  " + n)
    return {**story, "shots": shots, "board_notes": notes}


def run(story: dict, progress=log) -> dict:
    return act("storyboard", f"Storyboard \"{(story.get('title') or '')[:60]}\"", design, story, progress=progress)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("story")
    ap.add_argument("--out")
    ap.add_argument("--offline", action="store_true", help="no Gemini: match each beat from its picture")
    a = ap.parse_args()
    data = json.loads(Path(a.story).read_text(encoding="utf-8"))
    story = design(data.get("story", data), print, offline=a.offline)
    text = json.dumps(story, indent=1, ensure_ascii=False)
    Path(a.out).write_text(text, encoding="utf-8") if a.out else print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
