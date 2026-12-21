"""
Facts, checked by code: whether a quote really is in its source, whether every number said comes from a quote or a
calculation, and whether a calculation gives what it says. Used on each Short before he reads it (tools/make/make_short.py)
and once more at the gate (tools/make/checks.py).

A Short's short.json holds:
  sources  [{"id": "S1", "title", "publisher", "url"}]
  facts    [{"id": "F1", "source": "S1", "quote": the source's own words, "claim": the same in few words (optional)}]
  steps    what the change leads to: [{"id": "C1", "claim", "label", "facts": ["F1"], "follows": ["C1"], "calc": {"formula": "a / b",
           "inputs": {"a": [1674.7, "F1"], "b": [3.6, "constant"]}}}]. The label says how sure it is: established (a source
           says so), calculated (code can redo it), expert (someone's estimate: the line says whose) or speculation (the
           line says could, might or probably)

  problems(short)          everything wrong with them, without the internet
  quote_problems(short)    each quote looked up at its source
"""

import ast
import difflib
import math
import operator
import re
import unicodedata

import research_fetch
import text_clean

LABELS = ("established", "calculated", "expert", "speculation")
ATTRIBUTED = re.compile(r"\b(scientists?|researchers?|experts?|stud(y|ies)|estimates?|estimated|according|suggests?|"
                        r"predicts?|predicted|expects?|expected|projects?|projected|projections?|models?|calculates?|"
                        r"economists?|historians?|doctors?|physicians?|astronomers?|physicists?|biologists?|thinks?|"
                        r"believes?|analysts?|forecasts?)\b", re.I)
ONE = re.compile(r"\b(one|single)\b", re.I)  # ("stops for one second": the change says 1)
SCALED = re.compile(r"\b(thousand|million|billion|trillion)s?\b", re.I)
# What a calculation may use without a source: known constants (by name, or the same value), and in the formula
# itself numbers for its structure and unit conversions.
CONSTANTS = {
    "g": 9.80665, "G": 6.674e-11, "c": 299792458.0, "pi": math.pi, "e": math.e,
    "seconds_per_minute": 60, "minutes_per_hour": 60, "seconds_per_hour": 3600, "hours_per_day": 24,
    "seconds_per_day": 86400, "days_per_week": 7, "days_per_year": 365.25, "weeks_per_year": 52.18,
    "months_per_year": 12, "seconds_per_year": 31557600, "km_per_mile": 1.609344, "kg_per_pound": 0.45359237,
    "m_per_km": 1000, "g_per_kg": 1000, "kmh_per_ms": 3.6, "m_per_foot": 0.3048,
}
LITERALS = (0.5, 1, 2, 3, 3.6, 4, 7, 10, 12, 24, 52, 60, 100, 365, 365.25, 1000, 3600, 86400, 1e6, 1e9, 1e12,
            1.609344, 0.3048)  # (not 0: "x * 0")
FUNCS = {"sqrt": math.sqrt, "cbrt": lambda x: math.copysign(abs(x) ** (1 / 3), x), "log": math.log, "ln": math.log,
         "log10": math.log10, "log2": math.log2, "exp": math.exp, "sin": math.sin, "cos": math.cos, "tan": math.tan,
         "abs": abs, "min": min, "max": max}
OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv,
       ast.Pow: operator.pow}
MATH_SWAPS = str.maketrans({"×": "*", "·": "*", "÷": "/", "−": "-", "–": "-", "^": " ** "})
CHANGE_WORDS = {"twice": 2, "double": 2, "doubled": 2, "half": 0.5, "halved": 0.5, "triple": 3, "tripled": 3,
                "quadruple": 4, "tenfold": 10}
QUOTE_SWAPS = str.maketrans({"‘": "'", "’": "'", "“": '"', "”": '"', "–": "-", "—": "-", " ": " "})
NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")
STEP_NUMBER = re.compile(r"(?<![A-Za-z_])\d[\d,]*(?:\.\d+)?")  # (not the 2 in CO2)
SMALL = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve",
         "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen"]
TENS = {"twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90}
# "one" and "zero" aren't counted: as words they're rarely numbers ("one of the largest")
SPELLED = re.compile(r"\b(" + "|".join(list(TENS) + SMALL[2:]) + r")(?:[- ](" + "|".join(SMALL[1:10]) + r"))?\b")


# --- numbers and quotes ------------------------------------------------------------

def normalize(text: str) -> str:
    """Lowercase words, numbers and %/$ only, without accents, so a quote and its source compare fairly
    (Karṇa and Karna are the same word)."""
    text = unicodedata.normalize("NFKD", (text or "").translate(QUOTE_SWAPS))
    text = re.sub(r"\[\d+\]", "", "".join(ch for ch in text if not unicodedata.combining(ch)).lower())
    return " ".join(re.sub(r"[^\w%$€£]+", " ", text).split())


def numbers_in(text: str, words: bool = True) -> set[str]:
    """The numbers in a text, written the same way: '1,200' and '1200' -> '1200', 'five' -> '5' (spelled
    numbers only with words=True)."""
    out = {norm(raw) for raw in NUMBER.findall(text or "")}
    if not words:
        return out
    for tens_or_small, unit in SPELLED.findall((text or "").lower()):
        value = TENS.get(tens_or_small, SMALL.index(tens_or_small) if tens_or_small in SMALL else 0)
        out.add(str(value + (SMALL.index(unit) if unit else 0)))
    return out


def norm(raw: str) -> str:
    """A number written one way: '1,200' -> '1200', '9.820' -> '9.82'."""
    value = float(raw.replace(",", ""))
    return str(int(value)) if value == int(value) else f"{value:g}"


def quote_found(quote: str, source: str) -> bool:
    """Is the quote really in the source text (both normalized)? Long quotes may differ slightly, but never in a number or
    a "not"."""
    q = normalize(quote)
    if len(q) < 25:
        return False
    if q in source:
        return True
    if len(q) < 60:
        return False
    words = q.split()
    for anchor, from_end in ((" ".join(words[:3]), False), (" ".join(words[-3:]), True)):
        start = source.find(anchor)
        while start != -1:
            window = source[max(0, start + len(anchor) - len(q) - 10):start + len(anchor)] if from_end \
                else source[start:start + len(q) + 10]
            if difflib.SequenceMatcher(None, q, window).ratio() >= 0.9 and _exact(q) <= _exact(_around(source, start, len(anchor), len(q), from_end)):
                return True
            start = source.find(anchor, start + 1)
    return False


def _exact(text: str) -> set[str]:
    """The words of a normalized text that a quote may not change: its numbers and its negations."""
    return {w for w in text.split() if any(ch.isdigit() for ch in w) or w in ("no", "not", "never", "none", "without")}


def _around(source: str, start: int, anchor: int, length: int, from_end: bool) -> str:
    """The stretch of the source a quote was found in, a little wider, so no word at its edges is cut in two."""
    a, b = (start + anchor - length, start + anchor) if from_end else (start, start + length)
    return source[max(0, a - 40):b + 40]


def said_by(fact: dict) -> set[str]:
    """The numbers that may be repeated from a fact: its source's words, and the title of its article."""
    return numbers_in(fact["quote"]) | numbers_in(fact.get("about"), words=False)


def evaluate(formula: str, names: dict[str, float]) -> float:
    """The formula's value, worked out by code: numbers (LITERALS only), the given names, + - * / ^ and FUNCS.
    Raises ValueError saying what's wrong."""
    text = str(formula or "").translate(MATH_SWAPS)
    if not text.strip() or len(text) > 240:
        raise ValueError("it's empty or too long")
    try:
        tree = ast.parse(text, mode="eval")
    except (SyntaxError, ValueError, RecursionError, MemoryError):
        raise ValueError("it isn't arithmetic") from None
    if sum(1 for _ in ast.walk(tree)) > 80:
        raise ValueError("it's too long")

    def ev(node) -> float:
        if isinstance(node, ast.Expression):
            return ev(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
            if node.value not in LITERALS:   # (exactly: "x / 100.00000001 * 100 / 100" got round the rule on 2026-12-20)
                raise ValueError(f"the number {node.value:.12g} must be an input, with its source")
            return float(node.value)
        if isinstance(node, ast.Name):
            if node.id in names:
                return float(names[node.id])
            raise ValueError(f"'{node.id}' isn't one of its inputs")
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
            value = ev(node.operand)
            return -value if isinstance(node.op, ast.USub) else value
        if isinstance(node, ast.BinOp) and type(node.op) in OPS:
            a, b = ev(node.left), ev(node.right)
            if isinstance(node.op, ast.Pow) and (abs(b) > 64 or abs(a) > 1e150):
                raise ValueError("a power is too large")
            return OPS[type(node.op)](a, b)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in FUNCS \
                and not node.keywords and 1 <= len(node.args) <= 4:
            return FUNCS[node.func.id](*[ev(a) for a in node.args])
        raise ValueError("only numbers, its inputs, + - * / ^ and " + ", ".join(FUNCS) + " may be used")

    try:
        value = ev(tree)
    except ZeroDivisionError:
        raise ValueError("it divides by zero") from None
    except (OverflowError, TypeError, RecursionError):
        raise ValueError("it doesn't give a real number") from None
    if isinstance(value, complex) or not math.isfinite(value):
        raise ValueError("it doesn't give a real number")
    return float(value)


def _mantissa(v: float) -> float:
    v = abs(v)
    return v / 10 ** math.floor(math.log10(v)) if v else 0.0


def number_backed(value: float, fact: dict) -> bool:
    """Is the value in the fact's words, as written or in another power of ten ('5.9722' with '10^24 kg')?"""
    if value == 0:
        return "0" in said_by(fact)
    for n in said_by(fact):
        q = float(n)
        if math.isclose(abs(value), q, rel_tol=0.005) or (q and abs(_mantissa(value) - _mantissa(q)) <= 0.0015 * _mantissa(value)):
            return True
    return False


def change_values(change: str) -> list[float]:
    """The numbers a calculation may take from the change itself: as written, as a fraction and as a factor
    ('1%' -> 1, 0.01, 1.01, 0.99), plus words like 'twice'."""
    out = []
    for n in numbers_in(change):
        c = float(n)
        out += [c, c / 100, 1 + c / 100, 1 - c / 100]
    words = (change or "").lower()
    out += [v for w, v in CHANGE_WORDS.items() if re.search(rf"\b{w}\b", words)]
    return out


def _constant_ok(name: str, value: float) -> bool:
    known = CONSTANTS.get(name, CONSTANTS.get(name.lower()))
    if known is not None:
        return math.isclose(value, known, rel_tol=0.001)
    return any(math.isclose(value, v, rel_tol=0.001) for v in CONSTANTS.values())


def _fmt(v: float) -> str:
    if v != v:
        return "nothing"
    return f"{v:,.4g}" if abs(v) < 1e6 else f"{v:.4g}"


def step_numbers(text: str) -> list[str]:
    """The numbers written in a step, as written but without commas ('1,000' -> '1000', '9.820'); 'CO2' has none."""
    return [raw.rstrip(",").replace(",", "") for raw in STEP_NUMBER.findall(text or "")]


def shown_as(n: str, value: float, scaled: bool) -> bool:
    """Is n how a step would write the value: rounded to n's digits or within 2%, the value as a percentage or a
    fraction, or (with 'million' and the like in the words) in thousands, millions..."""
    v = float(n)
    digits = len(n.split(".")[1]) if "." in n else 0
    for target in (abs(value), abs(value) * 100, abs(value) / 100):
        for scale in ((1, 1e3, 1e6, 1e9, 1e12) if scaled else (1,)):
            t = target / scale
            if abs(v - t) <= 0.5 * 10 ** -digits + 1e-12 or (t and abs(v - t) <= 0.02 * abs(t)):
                return True
    return False


def rounded_from(n: str, strings: set[str]) -> bool:
    """Is n one of these numbers rounded as people say it: 1,675 for 1,674.7 (two figures at least)?"""
    digits = len(n.split(".")[1]) if "." in n else 0
    return len(n.replace(".", "").lstrip("0")) >= 2 and any(
        "." in s and len(s.split(".")[1]) > digits and abs(float(s) - float(n)) <= 0.5 * 10 ** -digits + 1e-9
        for s in strings)


def loose_numbers(words: str, strings: set[str], values: list[float]) -> list[str]:
    """The numbers in a step's words that nothing backs: not in its facts, the change or the steps it follows (as
    written or rounded), and not what its calculation gives."""
    scaled = bool(SCALED.search(words))
    return [x for x in dict.fromkeys(step_numbers(words))
            if norm(x) not in strings and not rounded_from(x, strings)
            and not any(shown_as(x, v, scaled) for v in values)]


# --- a Short's facts and steps ----------------------------------------------------------------

def calculate(step: dict, facts: dict[str, dict], steps: dict[str, dict], change: str) -> tuple[float | None, list[str]]:
    """What a step's calculation gives, every input traced: to a fact, to the change itself, to a known constant or to the
    result of an earlier step. (value, what's wrong)."""
    calc, names, wrong = step.get("calc") or {}, {}, []
    for name, given in (calc.get("inputs") or {}).items():
        try:
            value, source = float(given[0]), str(given[1])
        except (TypeError, ValueError, IndexError):
            wrong.append(f"its input {name} must be [number, source]")
            continue
        if source in facts:
            ok = number_backed(value, facts[source])
        elif source in steps:
            earlier, _ = calculate(steps[source], facts, {k: v for k, v in steps.items() if k != source}, change)
            ok = earlier is not None and math.isclose(value, earlier, rel_tol=0.01)
        elif source == "change":
            ok = any(math.isclose(value, v, rel_tol=0.001, abs_tol=1e-12) for v in change_values(change)) or value == 1 and bool(ONE.search(change))
        else:
            ok = source == "constant" and _constant_ok(name, value)
        if not ok:
            wrong.append(f"its input {name} = {value:g} isn't in {source}")
        names[name] = value
    if wrong:
        return None, wrong
    try:
        return evaluate(calc.get("formula"), {**{k: v for k, v in CONSTANTS.items() if len(k) <= 2}, **names}), []
    except ValueError as e:
        return None, [f"its formula ({calc.get('formula')}) can't be worked out: {e}"]


def with_results(short: dict) -> dict:
    """The Short with each fact's claim and each calculation's result filled in, as the script's checks read them."""
    facts = {f["id"]: f for f in short.get("facts") or []}
    steps, titles = {s["id"]: s for s in short.get("steps") or []}, {s["id"]: s["title"] for s in short.get("sources") or []}
    done = []
    for s in short.get("steps") or []:
        value = calculate(s, facts, {k: v for k, v in steps.items() if k != s["id"]}, short.get("change", ""))[0] if s.get("calc") else None
        done.append({**s, **({"calc": {**s["calc"], "result": value}} if value is not None else {})})
    return {**short, "facts": [{**f, "claim": f.get("claim") or f["quote"], "about": titles.get(f["source"], "")} for f in facts.values()], "steps": done}


def problems(short: dict) -> list[str]:
    """What's wrong with the sources, facts and steps, without the internet (empty: nothing)."""
    out, full = [], with_results(short)
    sources, facts, steps = ({x["id"]: x for x in full.get(k) or []} for k in ("sources", "facts", "steps"))
    for kind in ("sources", "facts", "steps"):
        ids = [x["id"] for x in full.get(kind) or []]
        out += [f"{i} is there twice" for i in sorted({i for i in ids if ids.count(i) > 1})]
    out += [f"{s['id']} ({s.get('title')}): its address isn't one a reader can open" for s in sources.values() if not text_clean.linkable(s.get("url") or "")]
    for f in facts.values():
        if f["source"] not in sources:
            out.append(f"{f['id']} has no source")
        if loose := numbers_in(f["claim"], words=False) - said_by(f):
            out.append(f"{f['id']} claims {', '.join(sorted(loose))}, which its quote doesn't say")
    known, change = set(), short.get("change", "")
    for s in steps.values():
        here = f"{s['id']} (\"{s['claim'][:60]}\")"
        if s.get("label") not in LABELS:
            out.append(f"{here}: its label isn't one of {', '.join(LABELS)}")
        if gone := [x for x in [*(s.get("facts") or []), *(s.get("follows") or [])] if x not in facts and x not in known]:
            out.append(f"{here}: {', '.join(gone)} isn't there (or comes later)")
            known.add(s["id"])
            continue
        if s.get("label") in ("established", "expert") and not s.get("facts"):
            out.append(f"{here}: it's {s['label']}, but names no fact")
        if s.get("label") == "calculated" and not s.get("calc"):
            out.append(f"{here}: it's calculated, but has no calculation")
        strings, values = numbers_in(change) | ({"1"} if ONE.search(change) else set()), change_values(change)
        for f in s.get("facts") or []:
            strings |= said_by(facts[f])
        for c in s.get("follows") or []:
            strings |= numbers_in(steps[c]["claim"])
            values += [steps[c]["calc"]["result"]] if (steps[c].get("calc") or {}).get("result") is not None else []
        if s.get("calc"):
            value, wrong = calculate(s, facts, {k: v for k, v in steps.items() if k in known}, change)
            out += [f"{here}: {w}" for w in wrong]
            values += ([value] if value is not None else []) + [float(i[0]) for i in (s["calc"].get("inputs") or {}).values() if i and isinstance(i[0], (int, float))]
        if loose := loose_numbers(s["claim"], strings, values):
            out.append(f"{here}: nothing backs {', '.join(loose)}")
        known.add(s["id"])
    return out


def text_of(source: dict) -> str:
    """What a source says, read now (or from the week's cache)."""
    url = source["url"]
    if found := re.match(r"https://en\.wikipedia\.org/wiki/([^?#]+)", url):
        from urllib.parse import unquote

        page = research_fetch.wiki_page(unquote(found[1]).replace("_", " "))
        return " ".join(f"{heading} {text}" for heading, text in page["sections"]) if page else ""
    page = research_fetch.article(url)
    return f"{page.get('title', '')} {page.get('text', '')}" if page else ""


def quote_problems(short: dict, read=text_of) -> list[str]:
    """The facts whose quote isn't in their source (empty: every quote is there)."""
    out, texts = [], {}
    for s in short.get("sources") or []:
        try:
            texts[s["id"]] = normalize(read(s))
        except Exception as e:
            texts[s["id"]] = ""
            out.append(f"{s['id']} ({s.get('title')}) can't be read now: {str(e)[:120]}")
    for f in short.get("facts") or []:
        if texts.get(f["source"]) and not quote_found(f["quote"], texts[f["source"]]):
            out.append(f"{f['id']}: its quote isn't in {f['source']} (\"{f['quote'][:70]}...\")")
        elif not texts.get(f["source"]) and not any(o.startswith(f["source"]) for o in out):
            out.append(f"{f['source']} has no text to look the quotes up in")
    return out
