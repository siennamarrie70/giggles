"""
The channel: motivation stories drawn in code in your One Habit Away look (your test clips' character and animation,
since 2026-12-01; the silhouettes before): an ordinary man, the habit that's ruining his life shown as a shadow at his
shoulder, the incident that wakes him, the long way back, the shadow denied, who he becomes; told without a narrator
(since 2026-11-19: its people talk in bubbles). Since 2026-11-23 (your plan) in two kinds: Shorts (45-90 seconds since
2026-12-02, your script writer's runtimes), drawn upright, two a night on YouTube Shorts and Instagram Reels for three
nights; then one long story of 3-5 minutes on YouTube (tools/slots.py has the timetable). Seven agents make them:

  1 theme       the story's concept for your script writer (agents/theme.py)
  2 story       the script (your script writer's prompt): its shots and lines are the film's (agents/story.py)
  3 visuals     its storyboard: a picture for every shot (agents/visuals.py, agents/storyboard.py)
  4 animator    times every shot to its bubbles' reading and draws it in code with its sounds (a long story wide with its
                thumbnail, a Short upright) (tools/story_film.py, tools/onehabit_render.py)
  5 reviewer    watches it; a failure is fixed or made again by itself (agents/reviewer.py)
  6 publisher   uploads it into its slot: a Short to YouTube and as a Reel to Instagram, a long story to YouTube
                (agents/publisher.py)
  7 analyst     reads the numbers, watch time first, and teaches the others (agents/analyst.py)

A story's form is plan["form"] ("short" or "long"; a story made before the plan has none: a long one, with the short
version it was made with). Its settings are `series:` in config/channel.yaml (the dashboard's Settings page). The
documentary case-study Shorts that came before were removed on 2026-11-16 (your choice); they're kept only in git (tags
v5-before-motivation and v6-motivation-series). A row in the database is a story when its format is STORY (db.FORMAT).
"""

from common import CONFIG_DIR, load_config

STORY = "story"  # the stories' rows (videos.format)
LOOK = "stickman"  # the look a film is drawn in now (plan["render"]["look"], story["look"]): the glowing stickman (2026-12-11)
                   # clips' character and animation, since 2026-12-01. A story of an earlier look ("silhouette") is never
                   # made or uploaded as a new one (current()); its films and Reels still draw as they were
DEFAULTS = {
    "cycle": {"start": "", "short_days": 6, "shorts_at": ["21:00", "03:00"], "long_at": "21:00"},
    "short_after_hours": 3, "minutes": [3, 5], "short_minutes": [0.75, 1.5], "repeat_after_days": 30,
    "themes": {"vices": ["laziness", "procrastination", "comfort"], "virtues": ["discipline", "focus", "patience"]},
    "category_id": "1", "language": "en", "hashtags": ["#motivation", "#animation", "#shortfilm"],
    "narrator": {"name": "Algieba", "model": "gemini-3.8-flash-lite-tts", "deeper": 0,
                 "style": ("A calm, warm man in his fifties, like a kind mentor telling a story late at night: unhurried, "
                           "gentle and hopeful, with soft natural pauses. Never dramatic, never theatrical, never cheerful.")},
}
_cache: dict = {"mtime": None, "series": {}}


def settings() -> dict:
    """The stories' settings (defaults filled in), read again only when channel.yaml has changed."""
    try:
        mtime = (CONFIG_DIR / "channel.yaml").stat().st_mtime_ns
    except OSError:
        mtime = None
    if mtime is None or _cache["mtime"] != mtime:
        _cache.update(mtime=mtime, series=dict(load_config().get("series") or {}))
    raw = dict(_cache["series"])
    if "short_after_hours" not in raw and "teaser_after_hours" in raw:  # (its name until 2026-11-16)
        raw["short_after_hours"] = raw["teaser_after_hours"]
    raw.pop("teaser_after_hours", None)
    if not (raw.get("cycle") or {}).get("long_at") and raw.get("post_at"):  # (before the plan: one story a night then)
        raw["cycle"] = {**(raw.get("cycle") or {}), "long_at": raw["post_at"]}
    return {**DEFAULTS, **raw, "themes": {**DEFAULTS["themes"], **(raw.get("themes") or {})},
            "cycle": {**DEFAULTS["cycle"], **(raw.get("cycle") or {})},
            "narrator": {**DEFAULTS["narrator"], **(raw.get("narrator") or {})}}


def short_after_hours() -> float:
    """How long after its film a story made before the plan (2026-11-23) has its short version go public (hours)."""
    try:
        return max(0.0, float(settings().get("short_after_hours")))
    except (TypeError, ValueError):
        return float(DEFAULTS["short_after_hours"])


def is_story(row: dict | None) -> bool:
    """Is this database row one of the stories (not a row an earlier version of the channel made)?"""
    return bool(row) and row.get("format") == STORY


def current(row: dict | None) -> bool:
    """Is this a story the agents can make and post now: a story whose shots are drawn in the look (Agent 3's storyboard:
    each in its place and stage; or, before 2026-11-17, each in a ready-made set and a part), and, if its film is made,
    drawn in the look of now? An older row is never uploaded as it is."""
    if not is_story(row):
        return False
    plan = row.get("plan") or {}
    story = plan.get("story") or {}
    shots = story.get("shots") or []
    if story.get("format") == "beats":   # (the stickman look: its beats are written; Agent 3 boards it when it's made)
        if not story.get("beats"):
            return False
    elif not shots or not all(s.get("act") and (s.get("set") or s.get("place")) for s in shots):
        return False
    if (story.get("look") or "silhouette") != LOOK:
        return False
    made = plan.get("render") or {}
    return not made.get("id") or made.get("look") == LOOK


def narrator() -> dict:
    """The narrator's voice settings, as tools/narration.py takes them (name, model, style, deeper)."""
    return dict(settings()["narrator"])


def themes() -> dict[str, list[str]]:
    """The themes Agent 1 picks from: {"vices": [...], "virtues": [...], "lessons": [...]} (lower case, no repeats, none
    empty)."""
    out = {}
    for kind in ("vices", "virtues", "lessons"):
        seen = []
        for t in settings()["themes"].get(kind) or []:
            t = " ".join(str(t).split()).strip().lower()
            if t and t not in seen:
                seen.append(t)
        out[kind] = seen
    return out


def minutes(form: str = "long") -> tuple[float, float]:
    """How long a story of this form runs, in minutes: a long story (series.minutes, 3-5) or a Short
    (series.short_minutes, 0.75-1.5: never 3:00 or more, tools/story_film.py SHORT_STORY_MOST). Your script writer's
    MEDIUM and SHORT since 2026-12-02 (3-4 and 2-3 minutes before)."""
    key, default = ("short_minutes", [0.75, 1.5]) if form == "short" else ("minutes", [3, 5])
    low, high = (list(settings().get(key) or default) + [default[1]])[:2]
    low, high = float(low), float(high)
    return (min(low, high), max(low, high))


FORMS = ("short", "long")


def form_of(row: dict | None) -> str:
    """A story's form: "short" (a Short, upright) or "long" (a long story; every story made before the
    plan of 2026-11-23). A row read in part (db.LIGHT) has it only when "form" was among its parts."""
    found = ((row or {}).get("plan") or {}).get("form")
    return found if found in FORMS else "long"
