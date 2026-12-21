"""
What a Short's script must be, checked by code: its six sections in order, its length, no line that says a number or a
guess its facts don't carry, and none of the stock phrases. tools/make/make_short.py asks before he reads it, tools/make/checks.py
once more at the gate.

Six sections: the question (he asks it at once), the world (how it is now), the change (the instant it happens), the
cascade (consequence after consequence, each bigger), the twist (after a breath of silence) and the closer (back to the
question, or a question for the comments). About 145 spoken words: with the pause and the still last second, under 60
seconds. Each line names the facts (F1) and steps (C3) it tells (tools/make/facts.py).
"""

import re

import text_clean
from facts import ATTRIBUTED, loose_numbers, norm, numbers_in, rounded_from, said_by, shown_as, step_numbers

SECTIONS = ["question", "world", "change", "cascade", "twist", "closer"]
# How fast he says each section (spoken words a second), slowest and fastest: the question with a grin, the cascade
# quicker and quicker, the twist landing. Puck at his own pace reads about 3.1 (the reels of Steps 2, 3 and 6).
PACE = {"question": (2.3, 2.9), "world": (2.5, 3.1), "change": (2.6, 3.2), "cascade": (2.8, 3.5), "twist": (2.4, 3.0),
        "closer": (2.4, 3.0)}
LINE_GAP = 0.24                # seconds between two lines
TWIST_PAUSE = 0.6              # ... and the breath before the twist
QUESTION_PAUSE = 0.45          # ... and after the question, while it sinks in
MAX_VOICE = 58.9               # seconds he may talk: the last second of the 60 holds still
MIN_VOICE = 44.0
MAX_LINE_WORDS = 20            # written words in a line (the prompt asks for 16)
QUESTION_WORDS = 13
CASCADE_STEPS = 3              # consequences it must tell at least
TITLE_CHARS = 70
GUESS = re.compile(r"\b(could|might|may|maybe|perhaps|possibly|probably|likely)\b", re.I)
DANGER = re.compile(r"\b(danger\w*|deadly|fatal|lethal|kills?|killed|killing|never try|don't try|do not try|could die|can die)\b", re.I)
FILLER = re.compile(
    r"\b(buckle up|strap in|mind[- ]blow\w*|mind[- ]bending|little did|game[- ]chang\w*|here'?s the (?:kicker|thing|catch|crazy part)|"
    r"but wait|plot twist|let that sink in|in a world where|picture this|imagine|think about it|spoiler(?: alert)?|"
    r"stay tuned|smash that|subscribe|did you know|in this video|today we|welcome (?:back|to)|hey guys|in conclusion|to sum up|"
    r"the moral|the lesson|changes? everything|nothing will ever be the same|wreaks? havoc|chaos ensues|absolute chaos)\b", re.I)
LISTING = re.compile(r"^\W*(firstly|secondly|thirdly|first of all|number one|number two|reason one|step one)\b", re.I)
NOT_JUST = re.compile(r"\b(?:isn't|aren't|wasn't|won't|not) (?:just|only|merely) .{3,60}?(?:[,;.-]| but ) ?(?:it's|it is|they're|but|you're)", re.I)
STAGE = re.compile(r"[\[(*][^\])*]{0,60}[\])*]")   # stage directions: never read aloud
WHAT_IF = re.compile(r"^\W*what if\b", re.I)
UNITS = {"km/h": 3, "mph": 3, "m/s": 3, "km": 1, "kg": 1, "%": 1, "°c": 2, "°f": 2, "$": 1, "°": 1, "cm": 1, "mm": 1}


# --- how long it takes to say ------------------------------------------------------

def _int_words(n: int) -> int:
    """How many words a whole number is said in (1670, one thousand six hundred seventy: 5)."""
    if n == 0:
        return 1
    words = 0
    for size in (10 ** 12, 10 ** 9, 10 ** 6, 10 ** 3):
        if n >= size:
            words += _int_words(n // size) + 1
            n %= size
    if n >= 100:
        words += 2
        n %= 100
    if n >= 20:
        words += 1 + bool(n % 10)
    elif n:
        words += 1
    return words


def _year_words(n: int) -> int:
    """A year as it's said: 1588, fifteen eighty-eight: 3; 2026, twenty twenty-six: 3; 1900, nineteen hundred: 2."""
    return 1 + (_int_words(n % 100) if n % 100 else 1) + (1 if 0 < n % 100 < 10 else 0)


def spoken_words(text: str) -> int:
    """How many words a line is when it's said, numbers and units spelled out ("1,670 km/h" is eight)."""
    total = 0
    for raw in (text or "").split():
        word = raw.strip("\"'“”‘’.,;:!?()").lower()
        number = re.search(r"\d[\d,]*(?:\.\d+)?", word)
        if not number:
            total += UNITS.get(word) or sum(bool(re.search(r"\w", part)) for part in re.split(r"[-–/]", word))
            continue
        whole, _, rest = number.group(0).replace(",", "").partition(".")
        unit = (word[:number.start()] + " " + word[number.end():]).strip(" -'")
        year = len(whole) == 4 and "," not in number.group(0) and not rest and not unit and 1000 <= int(whole) <= 2100
        total += _year_words(int(whole)) if year else _int_words(int(whole[:15]))
        total += 1 + len(rest) if rest else 0
        total += UNITS.get(unit, 0 if unit in ("", "st", "nd", "rd", "th", "s") else len(re.split(r"[-–/\s]+", unit)))
    return total


def pause_before(lines: list[dict], k: int) -> float:
    """Seconds of quiet before line k."""
    if not k:
        return 0.0
    if lines[k]["section"] == "twist" and lines[k - 1]["section"] != "twist":
        return TWIST_PAUSE
    return QUESTION_PAUSE if lines[k - 1]["section"] == "question" else LINE_GAP


def to_read(lines: list[dict]) -> list[dict]:
    """The script as the host reads it (tools/make/narration.py narrate())."""
    return [{"text": line["text"], "direction": line.get("direction", ""), "pace": PACE[line["section"]],
             "words": spoken_words(line["text"]), "pause": pause_before(lines, k)} for k, line in enumerate(lines)]


def estimate_seconds(lines: list[dict]) -> float:
    """How long he'll talk, at the middle of each section's pace, with the breaths between the lines."""
    talk = sum(spoken_words(line["text"]) / (sum(PACE[line["section"]]) / 2) for line in lines)
    gaps = sum(pause_before(lines, k) for k in range(len(lines)))
    return talk + gaps + 0.3


# --- what a line may say ------------------------------------------------------------

def backing(line: dict, pack: dict) -> tuple[set[str], list[float], list[str]]:
    """What a line's numbers may come from: the numbers of its facts and steps (and of the facts those steps rest on),
    what its steps' calculations give; and the labels of its steps."""
    facts = {f["id"]: f for f in pack.get("facts") or []}
    steps = {s["id"]: s for s in pack.get("steps") or []}
    mine = [steps[c] for c in line.get("steps") or [] if c in steps]
    ids = list(line.get("facts") or []) + [f for s in mine for f in s.get("facts") or []]
    strings = {n for f in ids if f in facts for n in said_by(facts[f])}
    strings |= {n for s in mine for n in numbers_in(s["claim"])}
    strings |= numbers_in(pack.get("question", "")) | numbers_in(pack.get("change", ""))
    values = [float(s["calc"]["result"]) for s in mine if (s.get("calc") or {}).get("result") is not None]
    return strings, values, [s["label"] for s in mine]


def unbacked_numbers(line: dict, pack: dict, before: dict | None = None) -> list[str]:
    """The numbers a line says that neither its own facts and steps nor the line before it back."""
    strings, values, _ = backing(line, pack)
    if before:
        more, worked, _ = backing(before, pack)
        strings, values = strings | more, values + worked
    out = [x for x in loose_numbers(line["text"], strings, values) if not round_number(x, strings, values)]
    digits = {norm(x) for x in step_numbers(line["text"])}
    for n in sorted(numbers_in(line["text"]) - digits):  # ("four times faster": said in words; "one" and "two" are ways
        if float(n) > 2 and n not in strings and not any(shown_as(n, v, False) for v in values):  # of speaking)
            out.append(n)
    return out


def round_number(n: str, strings: set[str], values: list[float]) -> bool:
    """Is n one of these numbers made round to say aloud: 1,700 or 1,670 for 1,674.7, 80 for 82? At least two figures
    long, within 3% and rounder than the number it stands for."""
    v = float(n)
    if "." in n or v < 20 or not n.endswith("0"):
        return rounded_from(n, strings)
    return any(t and abs(v - t) <= 0.03 * t and v != t for t in [float(s) for s in strings] + [abs(x) for x in values])


def line_problems(line: dict, pack: dict, before: dict | None = None) -> list[str]:
    """What's wrong with a line by itself, in words its writer can act on (empty: nothing)."""
    text, section = line["text"], line["section"]
    labels = backing(line, pack)[2]
    out = []
    loose = unbacked_numbers(line, pack, before)
    if loose:
        out.append(f"says {', '.join(loose)}, which none of the facts and steps it names give")
    if len(text.split()) > MAX_LINE_WORDS:
        out.append(f"is {len(text.split())} words long (at most {MAX_LINE_WORDS}): split or cut it")
    if "speculation" in labels and section in ("cascade", "twist") and not GUESS.search(text):
        out.append("tells a guess (a speculation step) as if it were certain: say could, might or probably")
    if "expert" in labels and not (ATTRIBUTED.search(text) or GUESS.search(text)):
        out.append("tells an expert's estimate as a plain fact: say who thinks so, or say could")
    if section in ("world", "cascade", "twist") and not line.get("steps") and not line.get("facts"):
        out.append("names no step or fact it comes from")
    if FILLER.search(text):
        out.append(f"uses a stock phrase ('{FILLER.search(text).group(0)}')")
    if NOT_JUST.search(text):
        out.append("uses the 'not just X, it's Y' figure: say what it is")
    if LISTING.search(text):
        out.append("counts points like a lecture")
    if len(step_numbers(text)) > 2:
        out.append("has more than two numbers")
    return out


def script_problems(lines: list[dict], pack: dict) -> list[str]:
    """What's wrong with the script as a whole (empty: nothing)."""
    out = []
    sections = [line["section"] for line in lines]
    out += [f"there's no {s}" for s in ("question", "change", "cascade", "twist", "closer") if s not in sections]
    order = [SECTIONS.index(s) for s in sections]
    if order != sorted(order):
        out.append("the sections are out of order (question, world, change, cascade, twist, closer)")
    if lines and not WHAT_IF.match(lines[0]["text"]):
        out.append("the first line doesn't start with 'What if'")
    if lines and len(lines[0]["text"].split()) > QUESTION_WORDS:
        out.append(f"the question is longer than {QUESTION_WORDS} words")
    told = {c for line in lines if line["section"] in ("cascade", "twist") for c in line["steps"]}
    if len(told) < CASCADE_STEPS + 1:
        out.append(f"it tells only {len(told)} of the scenario's steps ({CASCADE_STEPS + 1} at least, the twist among them)")
    if pack.get("twist") and not any(pack["twist"] in line["steps"] for line in lines if line["section"] == "twist"):
        out.append(f"the twist doesn't tell step {pack['twist']}")
    if "dangerous" in (pack.get("safety") or []) and not any(DANGER.search(line["text"]) for line in lines):
        out.append("it never says plainly that this is dangerous")
    seconds = estimate_seconds(lines)
    if seconds > MAX_VOICE:
        out.append(f"it's too long: about {seconds:.0f} seconds, {MAX_VOICE:.0f} at most (cut about "
                   f"{round((seconds - MAX_VOICE + 1) * 2.9)} words)")
    if seconds < MIN_VOICE:
        out.append(f"it's too short: about {seconds:.0f} seconds (add about {round((MIN_VOICE + 8 - seconds) * 2.9)} words)")
    starts = [re.sub(r"\W", "", (line["text"].split() or [""])[0].lower()) for line in lines]
    again = next((a for a, b, c in zip(starts, starts[1:], starts[2:]) if a == b == c), None)
    if again:
        out.append(f"three lines in a row start with '{again}'")
    return out


def said(text) -> str:
    """A line as it's read and shown: no stage directions, emoji or dashes, and no space before its punctuation."""
    text = text_clean.screen_text(STAGE.sub("", str(text or "")), 260)
    text = re.sub(r"\s*—\s*", ", ", text)
    return re.sub(r"\s+([,.!?;:])", r"\1", " ".join(text.split()))


def lines_of(short: dict) -> list[dict]:
    """The Short's lines as everything after reads them: numbered, plain words, what each comes from split in facts and
    steps."""
    facts, steps = ({x["id"] for x in short.get(k) or []} for k in ("facts", "steps"))
    return [{"id": f"L{k}", "section": line["section"], "text": said(line["text"]), "direction": " ".join((line.get("direction") or "").split()),
             "facts": [x for x in line.get("from") or [] if x in facts], "steps": [x for x in line.get("from") or [] if x in steps],
             "lost": [x for x in line.get("from") or [] if x not in facts and x not in steps]} for k, line in enumerate(short["lines"], start=1)]


def problems(short: dict) -> list[str]:
    """What's wrong with the script (empty: nothing). `short` as facts.with_results() gives it."""
    out, lines = [], lines_of(short)
    if unknown := [line["section"] for line in lines if line["section"] not in SECTIONS]:
        return [f"there's no section called {', '.join(unknown)}"]
    for k, line in enumerate(lines):
        here = f"line {k + 1} (\"{line['text'][:60]}\")"
        out += [f"{here} {p}" for p in line_problems(line, short, lines[k - 1] if k else None)]
        out += [f"{here} names {', '.join(line['lost'])}, which isn't there"] if line["lost"] else []
    title = short.get("title") or ""
    if not WHAT_IF.match(title) or len(title) > TITLE_CHARS:
        out.append(f"the title must start with 'What if' and have at most {TITLE_CHARS} characters")
    return out + script_problems(lines, short)
