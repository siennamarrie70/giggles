"""
Words -> frames: where each shot of a Short starts and ends, the frame each of its beats lands on, and its captions,
from the host's timed reading (tools/make/narration.py: every word's start) and the Short's shot plan (the word each shot
starts on, the word each beat lands on). What comes out is each shot's props for the engine (tools/make/motion.py).

The rules (the plan's shared grammar):
  - a cut falls between two words: the new shot starts CUT_LEAD frames before its first word, so the new picture
    is there as the word begins (a picture a touch ahead of its sound reads as in sync; behind it, as late);
  - a beat lands on its word, BEAT_LEAD frames ahead of it for the same reason;
  - the last shot runs on TAIL frames after the voice ends: the video's final second holds still;
  - captions show 2-4 words at a time, never across a cut, broken where the host pauses or the sentence does.

    words_of(reading)               every word of a timed reading, in order: [{"i", "text", "start", "end", "line"}]
    find(words, text, after=0)      the index of the first word that is `text` (from word `after` on)
    shots(words, plan, voice_end)   the shots' props: [{"id", "composition", "start", "end", "props"}]
"""

import re

FPS = 30
CUT_LEAD = 1     # frames a cut comes before the word it starts on
BEAT_LEAD = 1    # frames a beat comes before its word
TAIL = FPS       # frames after the voice ends: the final hold
CAPTION_WORDS = (2, 4)
PAUSE = 0.35     # seconds of quiet between two words that ends a caption

_EDGE = re.compile(r"^[\"'“‘(\[]+|[\"'”’)\],.;:]+$")


def frame_of(seconds: float) -> int:
    return int(round(seconds * FPS))


def spoken(word: str) -> str:
    """A word as matched: lower case, without its punctuation."""
    return re.sub(r"[^\w%'-]", "", word.lower())


def shown(word: str) -> str:
    """A word as a caption shows it: without quotes and the commas or full stops around it (? and ! stay)."""
    return _EDGE.sub("", word.strip()) or word.strip()


def words_of(reading: dict) -> list[dict]:
    """Every word of a timed reading ({"lines": [{"start", "end", "words": [[seconds, word], ...]}]}), in order. A
    word ends where the next begins; a line's last word, where its line ends."""
    out = []
    for k, line in enumerate(reading.get("lines") or []):
        ws = line.get("words") or []
        for n, (start, text) in enumerate(ws):
            end = ws[n + 1][0] if n + 1 < len(ws) else max(float(line.get("end") or start), float(start))
            out.append({"i": len(out), "text": str(text), "start": float(start), "end": float(end), "line": k})
    return out


def find(words: list[dict], text: str, after: int = 0) -> int:
    """The index of the first word (from word `after` on) that is `text`; ValueError if there's none."""
    want = spoken(text)
    for w in words[after:]:
        if spoken(w["text"]) == want:
            return w["i"]
    raise ValueError(f'"{text}" isn\'t said after word {after}')


def _caption_groups(ws: list[dict]) -> list[list[dict]]:
    """A shot's words in caption groups of 2-4: the grouping that ends the most groups where the host pauses or a
    sentence or clause ends, and the fewest groups of one word (a short sum of costs over all the ways)."""
    lo, hi = CAPTION_WORDS
    n = len(ws)
    if n == 0:
        return []

    def ends_phrase(k: int) -> bool:
        return bool(re.search(r"[,.;:?!]$", ws[k]["text"].strip("\"'”’)"))) or (
            k + 1 < n and ws[k + 1]["start"] - ws[k]["end"] >= PAUSE)

    def cost(a: int, b: int) -> float:  # the group ws[a:b]
        size = b - a
        c = {1: 3.0, 2: 0.4, 3: 0.0, 4: 0.3}.get(size, 9.0)
        if b < n and not ends_phrase(b - 1):
            c += 1.2  # broken mid-phrase
        c += 2.0 * sum(ends_phrase(k) for k in range(a, b - 1))  # a phrase ends inside it
        return c

    best = [0.0] + [float("inf")] * n
    back = [0] * (n + 1)
    for b in range(1, n + 1):
        for size in range(1, hi + 1):
            a = b - size
            if a < 0:
                break
            if size < lo and n >= lo and not (b == n or ends_phrase(b - 1)):
                continue  # a group shorter than 2 only where a phrase ends
            c = best[a] + cost(a, b)
            if c < best[b]:
                best[b], back[b] = c, a
    groups, b = [], n
    while b > 0:
        groups.append(ws[back[b]:b])
        b = back[b]
    return groups[::-1]


def shots(words: list[dict], plan: list[dict], voice_end: float, captions: bool = True) -> list[dict]:
    """Each shot of `plan` ([{"id", "composition", "from": word index, "beats": {name: word index},
    "slots": {...}, "assets": baked pictures its slots name}], in order, the first from word 0) with its frames: [{"id", "composition", "start", "end",
    "assets", "props"}] where start/end are frames of the whole video and props are the engine's ShotProps. Raises
    ValueError on a plan that can't be timed (shots out of order, a beat on a word outside its shot)."""
    if not plan:
        raise ValueError("the shot plan is empty")
    if not words:
        raise ValueError("there are no timed words")
    starts = [int(s["from"]) for s in plan]
    if starts[0] != 0:
        raise ValueError("the first shot must start on the first word")
    if any(b <= a for a, b in zip(starts, starts[1:])) or starts[-1] >= len(words):
        raise ValueError("the shots' first words must go forward, each shot at least one word")
    total = max(frame_of(voice_end), frame_of(words[-1]["end"])) + TAIL
    cuts = [0] + [max(1, frame_of(words[i]["start"]) - CUT_LEAD) for i in starts[1:]] + [total]
    if any(b <= a for a, b in zip(cuts, cuts[1:])):
        raise ValueError("two cuts fall on the same frame")
    out = []
    for k, shot in enumerate(plan):
        a, b = cuts[k], cuts[k + 1]
        first, last_word = starts[k], (starts[k + 1] if k + 1 < len(plan) else len(words))
        ws = words[first:last_word]

        def at(w: dict) -> int:
            return max(0, frame_of(w["start"]) - BEAT_LEAD - a)

        beats = {}
        for name, i in (shot.get("beats") or {}).items():
            i = int(i)
            if not first <= i < last_word:
                raise ValueError(f'shot {shot["id"]}: beat "{name}" is on word {i} ("{words[i]["text"] if 0 <= i < len(words) else "?"}"), '
                                 f"outside the shot (words {first}-{last_word - 1})")
            beats[name] = at(words[i])
        groups = []
        if captions:
            made = _caption_groups(ws)
            for g, group in enumerate(made):
                start = at(group[0])
                end = (at(made[g + 1][0]) - 1) if g + 1 < len(made) else (b - a - 1)
                groups.append({"from": start, "to": max(start, end),
                               "words": [{"text": shown(w["text"]), "frame": at(w)} for w in group]})
        out.append({"id": str(shot["id"]), "composition": shot["composition"], "start": a, "end": b,
                    "assets": list(shot.get("assets") or []),
                    "props": {"id": str(shot["id"]), "frames": b - a, "beats": beats, "captions": groups,
                              "last": k == len(plan) - 1, "slots": shot.get("slots") or {}}})
    return out
