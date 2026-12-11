"""
The film of Agent 2's story (agents/story.py): its moments' shots, their bubbles over the speakers' heads (2026-11-19 to
2026-12-09 with no narrator; since then his lines too, in sync: see "The narrator" below), drawn in code in its look (renderer(): One Habit Away, tools/onehabit_render.py; a story made
before 2026-12-01, the silhouettes, tools/silhouette_render.py), the thumbnail, and a still of every scene. Agent 4
(agents/animator.py) runs it.

Timing (timeline): the bubbles lead. A shot with bubbles starts its first LEAD seconds in; each bubble stays for an average
reader (tools/silhouette_words.read_seconds: a second to find it, then 2.5 words a second, 2.5 s at least), the next one
starting where it was read, the earlier one staying (dimmed) until its reply is read: never more than two at once. The
shot lasts until TAIL after its last bubble is read. There's no title in the picture (your choice, 2026-11-20): the film
begins straight with the story, its first bubble OPENING seconds after the picture fades in; its last shot shows the
closing line after its bubbles, long enough to read it and CLOSING_HOLD more (since 2026-12-02 a story has none: it ends
on its final image, held LAST_HOLD). A shot
without bubbles keeps its planned length; the film is kept inside series.minutes by stretching or shortening those. His
denial of the shadow, The Look and a fight have beats of their own (tools/onehabit_words.py own_clock).

The narrator (your choice, 2026-12-09: back, "a little more enhanced and synced"): a story's shots may carry his line
(shot["narration"]: its words, "before" or "after" the shot's bubbles, a beat word) and his reading of it (shot["voice"]:
tools/narrator.read's, every word's time). He and the bubbles take turns, never both at once; a shot with his line lasts
what his reading needs, the cut landing in his breath (BREATH after his last word: never on a word), and a sentence cut at
its comma runs on into the next shot (FLOW_LEAD, FLOW_BREATH). A beat word carries the shot's own moment (its time stamp,
the Shadow coming out of the dark, a piece breaking off: tools/onehabit_board.beat_target). Before he's read it, his line
is timed at his pace (VOICE_WPS). His captions are drawn by tools/onehabit_film.py, his voice mixed by
tools/onehabit_sound.py (voice_cues).

Sound: a One Habit Away film's is what happens on screen, no music (your choice, 2026-12-01). Music (music_for, the
silhouettes' films): one of the full-length tracks in the music library (assets/music/full/, the dashboard's Music page;
CC BY, incompetech.com, credited in the description), chosen from the story's title: low from the first second, lifting
at his realization (tools/silhouette_render.music_spec).

The short version (make_short): the whole story told again in under a minute for YouTube Shorts and Instagram Reels.
Agent 2 picks 8-12 of the film's shots (in its order, every stage) with shorter bubbles (story["short"]); short_story()
makes that a story of its own, each shot drawn as in the film (its seed) but upright, 1080x1920, framed on him. Timed like
the film (short_timeline: inside SHORT_SECONDS, never SHORT_MOST or more), beginning straight with the story (no title
in the picture), the closing line at its end.

Usage:
    python tools/story_film.py story.json out.mp4      # a storyboarded story (agents/storyboard.py --out) made into a film
"""

import argparse
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

import onehabit_words as OW
import series
import silhouette_words as W

LEAD, TAIL = 0.5, 0.8              # seconds of a shot before its first bubble, and after its last is read
LAST_HOLD = 1.6                    # the last shot of a film without a closing line (since 2026-12-02: it ends on its final
                                   # image) stays this long after what's said in it
OPENING = 1.0                      # the film's first shot: its picture fades in before the first bubble (no title)
CLOSING_HOLD = 2.5                 # the closing line stays this long after it's read
LAST_BREATH = 0.3                  # a shot's last bubble stays this long after it's read
ONE_FADE = 0.15                    # one bubble at a time (One Habit Away): how long it fades after it's read
SILENT_SHORTEST, SILENT_LONGEST = 2.5, 8.0  # a shot without bubbles, when the film's length is fitted

# The short version (Shorts and Reels): under a minute, your choice (2026-11-16)
SHORT_SECONDS = (45.0, 58.0)       # what its timing aims for
SHORT_MOST = 59.5                  # never this long or more (YouTube blocks a Short over a minute that gets a claim)
SHORT_LEAD, SHORT_TAIL = 0.35, 0.5  # a Short's pace: a little less air round each shot's bubbles than the film's
SHORT_OPENING = 0.5                # its first shot: the picture fades in, then the hook's bubble (no title)
SHORT_CLOSING_HOLD = 1.6
SHORT_SILENT = (1.8, 4.5)          # one of its shots without bubbles
SHORT_EVENT_SHORTEST = 2.6         # ...one whose event (a head turn) needs the time to happen
SHORT_COVER_AT = 2.0               # the Reel's cover: a moment of its first shot, the hook's bubble in
SHORT_STORY_MOST = 178.0           # a Short (a story of its own, your plan of 2026-11-23) never runs this long or more:
                                   # YouTube's Shorts are up to 3 minutes (a longer upright video is an ordinary one)
SHORT_STORY_HIGH = 172.0           # ...and its silent shots are fitted to end by this
SHORT_PACE = {"lead": 0.3, "tail": 0.4, "silences": (1.6, 4.0), "opening": 0.4}   # a Short of your script writer's new prompt
#                                    (45-90 s, 15-30 shots): less air round its bubbles
SHORT_OVER = 15.0                  # ...one that would run this much longer than its longest isn't drawn

# The narrator (your choice, 2026-12-09): his lines over their shots, the picture timed by his reading
VOICE_LEAD = 0.25                  # s into a shot before his line (its reading keeps his breath in before his first word)
BREATH = 0.38                      # s after his last word that the shot cuts away: in his breath, never on a word
FLOW_LEAD, FLOW_BREATH = 0.06, 0.12  # ...when his sentence runs on into the next shot (cut at its comma)
TURN = 0.30                        # s from his last word to a bubble coming in (he and the bubbles take turns)
TURN_AFTER = 0.10                  # s from a bubble gone (its fade is in its time) to his line
CUT_LEAD, CUT_TAIL = 0.07, 0.28    # a line's own sound before its first word and after its last (tools/narrator.py LEAD,
                                   # TAIL: the suite keeps them equal)
VOICE_WPS = 2.3                    # his pace, for timing a line before he's read it (narrator.WORDS_PER_SECOND)
SENTENCE_END = re.compile(r"[.!?\u2026][\"\u201d\u2019)\]]*$")
BEAT = re.compile(r"\*([^*\s][^*]*?)\*")   # a beat word in his line: *word*


def onehabit(story: dict) -> bool:
    """Is this story drawn in the One Habit Away look (2026-12-01 to 12-10) or the stickman look (since 2026-12-11),
    not as silhouettes? (Both: sounds of what happens and music, no narrator.)"""
    return story.get("look") in ("onehabit", "stickman")


def renderer(story: dict):
    """The module that draws a story: its look's."""
    if story.get("format") == "beats":
        import stick_render

        return stick_render
    if onehabit(story):
        import onehabit_render

        return onehabit_render
    import silhouette_render

    return silhouette_render


# --- timing ------------------------------------------------------------------------------------------------------------------
def bubble_times(bubbles: list[dict], lead: float, one: bool = False) -> tuple[list[dict], float]:
    """A shot's bubbles with their times in it (seconds from its start): each starts where the one before was read and
    stays until its reply is read (the last, LAST_BREATH after it's read). one: one at a time, as in the clips (each gone
    as the next comes). Returns them and when the last is read."""
    if one:
        out, t = [], lead
        for b in bubbles:
            r = W.read_seconds(b.get("text") or "", b.get("picture") or "")
            out.append({**b, "start": round(t, 3), "end": round(t + r + ONE_FADE, 3)})
            t += r + ONE_FADE
        return out, t
    reads = [W.read_seconds(b.get("text") or "", b.get("picture") or "") for b in bubbles]
    starts, t = [], lead
    for r in reads:
        starts.append(t)
        t += r
    out = []
    for k, b in enumerate(bubbles):
        end = starts[k + 1] + reads[k + 1] if k + 1 < len(bubbles) else starts[k] + reads[k] + LAST_BREATH
        out.append({**b, "start": round(starts[k], 3), "end": round(end, 3)})
    return out, t


def spoken_text(line: dict | None) -> str:
    """The words he says of a narrator line ({"text": "...*word*...", ...}): its beat's marks taken out."""
    return " ".join(str((line or {}).get("text") or "").replace("*", "").split()) if line else ""


def _bare(word: str) -> str:
    return re.sub(r"[^\w']", "", str(word or "").lower().replace("\u2019", "'"))


def beat_index(line: dict | None) -> int | None:
    """Which of a narrator line's words is its beat (the word in *stars*, else its "beat" word), or None."""
    text = str((line or {}).get("text") or "")
    marked = BEAT.search(text)
    words = spoken_text(line).split()
    if marked:
        before = len(spoken_text({"text": text[:marked.start()]}).split())
        return before if before < len(words) else None
    want = _bare((line or {}).get("beat"))
    return next((j for j, w in enumerate(words) if want and _bare(w) == want), None)


def said_of(shot: dict) -> dict | None:
    """A shot's narrator line as the timeline needs it: {"text", "when" ("before"/"after" its bubbles), "beat" (its beat
    word's index), "seconds" (his reading's length), "end" (where his last word ends in it), "words" (each word's start in
    it), "wav"}: from his reading (shot["voice"], tools/narrator.read's) or, not read yet, at his pace. None without one."""
    line = shot.get("narration") or None
    text = spoken_text(line)
    if not text:
        return None
    n = len(text.split())
    voice = shot.get("voice") or {}
    words = None
    if voice.get("seconds"):
        seconds = float(voice["seconds"])
        got = voice.get("words") or []
        if voice.get("from") is not None and len(got) == n:
            words = [max(0.0, float(w[0]) - float(voice["from"])) for w in got]
    else:
        seconds = CUT_LEAD + n / VOICE_WPS + CUT_TAIL
    if words is None:
        words = [CUT_LEAD + (seconds - CUT_LEAD - CUT_TAIL) * j / n for j in range(n)]
    end = max(min(seconds, words[-1] + 0.2), seconds - CUT_TAIL)
    return {"text": text, "when": "after" if line.get("when") == "after" else "before", "beat": beat_index(line),
            "seconds": round(seconds, 3), "end": round(end, 3), "words": [round(w, 3) for w in words],
            "wav": voice.get("wav"), "from": voice.get("from")}


def _flows(story: dict, saids: list) -> set[int]:
    """The shots whose narrator line runs on into the next shot's (a sentence cut at its comma): each the last thing said
    in its shot, the next one's line the first."""
    shots = story["shots"]
    out = set()
    for k in range(len(shots) - 1):
        a, b = saids[k], saids[k + 1]
        if not (a and b) or SENTENCE_END.search(a["text"]) or shots[k + 1].get("hook"):
            continue
        if (a["when"] == "after" or not shots[k].get("bubbles")) and (b["when"] == "before" or not shots[k + 1].get("bubbles")):
            out.add(k)
    return out


def timeline(story: dict, bounds: tuple[float, float] | None = None, lead: float = LEAD, tail: float = TAIL,
             hold: float = CLOSING_HOLD, silences: tuple[float, float] = (SILENT_SHORTEST, SILENT_LONGEST),
             event_shortest: float = 0.0, opening: float = OPENING) -> list[dict]:
    """Each shot's start and length, its bubbles' times in it ("bubbles"), when its first bubble comes ("line_at", in
    the film), its narrator line ("voice": where it starts in the shot, "at", and where its beat word falls, "beat_at";
    "voice_at" in the film) and, the last shot's, when the closing line comes in it ("closing_at"). Fitted inside `bounds`
    (seconds; the film's: series.minutes) by the shots with nothing said in them, each kept between `silences` (and at
    least `event_shortest` when something happens in it, or its own planned "shortest")."""
    import onehabit_board as OB

    closing = story.get("closing_line") or ""
    n = len(story["shots"])
    one = onehabit(story)
    saids = [said_of(s) if one and not OW.own_clock(s) else None for s in story["shots"]]   # (none over a beat of its own)
    flows = _flows(story, saids) if one else set()
    times = []
    for k, shot in enumerate(story["shots"]):
        first, last = k == 0, k == n - 1
        bubbles = shot.get("bubbles") or []
        own_lead = lead + (opening if first else 0.0)
        if one:   # (after what comes first in it: he wakes, slams the desk, walks in...)
            own_lead = OW.first_words_at(shot, own_lead)
        own_clock = OW.own_clock(shot) if one else None   # (his denial, The Look, a fight: their own beats)
        denial = bool(own_clock)
        if denial:
            timed, _points, need = own_clock
            read = max([b["end"] for b in timed] + [own_lead])
        else:
            timed, read = bubble_times(bubbles, own_lead, one=one) if bubbles else ([], own_lead)
            need = read + tail if bubbles else 0.0
        said, voice = saids[k], None
        if said:   # (the narrator: he and the bubbles take turns; the cut lands in his breath)
            breath = FLOW_BREATH if k in flows else BREATH
            if bubbles and (said["when"] == "after" or shot.get("hook")):
                at = read + TURN_AFTER
            else:
                at = FLOW_LEAD if k - 1 in flows else VOICE_LEAD + (opening if first else 0.0)
                if bubbles:   # (they wait for him, and for the Shadow to come out of the dark on his beat word)
                    wait = at + said["end"] + TURN
                    if said["beat"] is not None and OB.beat_target(story["shots"], k) == "shadow":
                        wait = max(wait, at + said["words"][said["beat"]] + OB.shadow_in(shot))
                    timed, read = bubble_times(bubbles, max(own_lead, wait), one=one)
                    need = read + tail
            ends = at + said["end"]
            target = OB.beat_target(story["shots"], k) if said["beat"] is not None else None
            if target and not OB.answered(shot, target):   # (the moment on his beat word has time to be seen)
                need = max(need, at + said["words"][said["beat"]] + OB.beat_seen(shot, target))
            if not bubbles or said["when"] == "after" or shot.get("hook"):
                need = max(need, ends + (LAST_HOLD if last else breath) + (OB.REWIND if shot.get("rewind") else 0.0))
            voice = {**said, "at": round(at, 3)}
        if first:
            need = max(need, opening + 1.0)
        closing_at = None
        if last and closing:
            closing_at = read + LAST_BREATH if bubbles else 0.8
            need = max(need, closing_at + W.read_seconds(closing) + hold)
        elif last and not voice:   # (it ends on its final image)
            need = (read if bubbles else 1.6) + LAST_HOLD
        elif last and bubbles:
            need = max(need, read + LAST_HOLD)
        own = float(shot.get("shortest") or 0.0)
        fixed = bool(bubbles) or first or last or denial or bool(voice)
        floor = max(need, own) if fixed else max(
            silences[0], own, event_shortest if (shot.get("event") or "none") != "none" else 0.0)
        planned = float(shot.get("seconds") or silences[0])
        seconds = floor if fixed and shot.get("stage") else max(planned, floor)   # (a storyboard shot with bubbles or his
        if voice and not bubbles and not last and k - 1 not in flows and seconds > need + 0.01:   # line lasts what they need)
            voice["at"] = round(voice["at"] + seconds - need, 3)   # (a longer action: his line still ends at the cut)
        if voice:
            voice["beat_at"] = (round(voice["at"] + voice["words"][voice["beat"]], 3)
                                if voice["beat"] is not None else None)
        times.append({"planned": planned, "need": need, "floor": floor, "seconds": seconds, "bubbles": timed,
                      "line_seconds": (read - own_lead) if bubbles else None,
                      "first_at": (timed[0]["start"] if timed else own_lead) if bubbles else None,
                      "closing_at": closing_at, "fixed": fixed, "voice": voice})
    low, high = bounds or tuple(m * 60 for m in series.minutes())
    longest = silences[1]
    total = sum(t["seconds"] for t in times)
    free = [t for t in times if not t["fixed"]]
    if total > high and free:  # shorter silent shots, never under their floor
        spare = sum(t["seconds"] - t["floor"] for t in free)
        cut = min(spare, total - high)
        for t in free:
            t["seconds"] -= cut * (t["seconds"] - t["floor"]) / max(spare, 1e-6)
    elif total < low and free:  # longer silent shots, up to the longest
        room = sum(longest - t["seconds"] for t in free if t["seconds"] < longest)
        add = min(room, low - total)
        for t in free:
            if t["seconds"] < longest:
                t["seconds"] += add * (longest - t["seconds"]) / max(room, 1e-6)
    at = 0.0
    for t in times:
        t["seconds"] = round(t["seconds"], 3)
        t["start"] = round(at, 3)
        t["line_at"] = round(at + t.pop("first_at"), 3) if t["first_at"] is not None else None
        t.pop("first_at", None)
        t.pop("fixed", None)
        if t["voice"] is None:
            t.pop("voice")
        else:
            t["voice_at"] = round(at + t["voice"]["at"], 3)
        at += t["seconds"]
    return times


def voice_cues(times: list[dict]) -> list[dict]:
    """Where each of the narrator's lines starts in the film, as read: [{"wav", "at", "seconds", "text"}] (his voice's
    track: tools/onehabit_sound.py). Lines not read yet aren't in it."""
    return [{"wav": t["voice"]["wav"], "at": t["voice_at"], "seconds": t["voice"]["seconds"], "text": t["voice"]["text"]}
            for t in times if t.get("voice") and t["voice"].get("wav")]


def narrated(story: dict) -> bool:
    """Does a story have the narrator's lines (2026-12-09 on)?"""
    return any(spoken_text(s.get("narration")) for s in story.get("shots") or [])


def narration_lines(story: dict) -> list[dict]:
    """His lines in order, for tools/narrator.read: [{"text", "direction", "shot"}] (shot: its index)."""
    import narrator

    return [{"text": spoken_text(s["narration"]), "direction": narrator.voice_direction(s["narration"].get("direction")),
             "shot": k}
            for k, s in enumerate(story.get("shots") or []) if spoken_text(s.get("narration"))]


def voiced(story: dict, spoken: dict) -> dict:
    """The story with his reading on its shots (shot["voice"]: {"wav", "seconds", "words", "from"}): spoken is
    tools/narrator.read's for narration_lines(story), in its order."""
    lines = narration_lines(story)
    shots = [dict(s) for s in story["shots"]]
    for line, got in zip(lines, spoken.get("lines") or []):
        if got:
            shots[line["shot"]]["voice"] = {k: got.get(k) for k in ("wav", "seconds", "words", "from")}
    return {**story, "shots": shots}


def chapters(story: dict, times: list[dict]) -> list[dict]:
    """YouTube chapters: one at each part's first shot ({"at", "name"}); the first at 0:00."""
    out = []
    for shot, t in zip(story["shots"], times):
        if not out or out[-1]["act"] != shot["act"]:
            out.append({"act": shot["act"], "at": 0.0 if not out else t["start"],
                        "name": (story.get("chapters") or {}).get(shot["act"]) or shot["act"].replace("_", " ").title()})
    merged = []  # YouTube wants every chapter at least 10 s long
    for c in out:
        if merged and c["at"] - merged[-1]["at"] < 10:
            continue
        merged.append(c)
    return merged


def clock(seconds: float) -> str:
    s = int(seconds)
    return f"{s // 60}:{s % 60:02d}"


def music_for(story: dict) -> str | None:
    """The story's music (a full-length track of the library: tools/media.py), chosen from its title so a story keeps
    its track when it's made again."""
    import media

    tracks = [media.track_name(p) for p in media.music_tracks()]
    if not tracks:
        return None
    k = int(hashlib.sha1(str(story.get("title") or "").encode("utf-8")).hexdigest()[:8], 16) % len(tracks)
    return tracks[k]


# --- the film ----------------------------------------------------------------------------------------------------------------
def short_bounds() -> tuple[float, float]:
    """A Short's length in seconds (series.short_minutes), its end never past SHORT_STORY_HIGH."""
    low, high = series.minutes("short")
    return low * 60, min(high * 60, SHORT_STORY_HIGH)


def scripted(story: dict) -> bool:
    """A story of your script writer's new prompt (2026-12-02): its shots are the script's own."""
    return story.get("format") == "script"


def film_times(story: dict) -> list[dict]:
    """A film's timeline: a long story's, or a Short's at its own pace and length."""
    if story.get("form") != "short":
        return timeline(story)
    return timeline(story, bounds=short_bounds(), **(SHORT_PACE if scripted(story) else {}))


def make(story: dict, out: Path, progress=print, beds: float = 0.0) -> dict:
    """The film: drawn, its bubbles timed for reading, the place's sounds and the music. A Short (story["form"]: a
    story of its own since 2026-11-23) is drawn upright (1080x1920), without chapters; one whose bubbles take too long
    for its length even with its quiet shots at their shortest is refused before anything is drawn. Returns its timing
    and chapters."""
    upright = story.get("form") == "short"
    times = film_times(story)
    seconds = sum(t["seconds"] for t in times)
    if upright and scripted(story) and seconds > min(SHORT_STORY_MOST, short_bounds()[1] + SHORT_OVER):
        raise RuntimeError(f"the Short would run {seconds:.0f} s: at most {short_bounds()[1]:.0f} s (too many words or "
                           "slow actions)")
    if upright and seconds >= SHORT_STORY_MOST:  # (its quiet shots as short as they go)
        times = timeline(story, bounds=short_bounds(), silences=SHORT_SILENT, event_shortest=SHORT_EVENT_SHORTEST)
        seconds = sum(t["seconds"] for t in times)
        if seconds >= SHORT_STORY_MOST:
            raise RuntimeError(f"the Short would run {seconds:.0f} s: at 3:00 or more YouTube doesn't take it as a Short "
                               "(its bubbles take too long to read)")
    if onehabit(story):   # (the sound is what happens on screen, and for a script's story its music in parts)
        story = {**story, "music": renderer(story).music_of(story, times)[2] or None}
        renderer(story).render(story, times, Path(out), progress=progress, upright=upright)
    else:
        story = {**story, "music": music_for(story)}
        renderer(story).render(story, times, Path(out), progress=progress, beds_db=beds, upright=upright)
    return {"times": times, "seconds": round(sum(t["seconds"] for t in times), 2),
            "chapters": [] if upright else chapters(story, times), "music": story["music"]}


# --- the short version -------------------------------------------------------------------------------------------------------
def short_story(story: dict, short: dict | None = None) -> dict:
    """The short version as a story of its own: the film's shots Agent 2 picked (story["short"], or `short`), each drawn
    as in the film (its seed: "film_shot" says which it is) with the short version's bubbles. Its first shot fades in; a
    light switching off between two of the film's shots isn't between these two, so it's a fade."""
    picked = (short if short is not None else story.get("short") or {}).get("shots") or []
    shots = []
    for j, s in enumerate(picked):
        k = int(s["shot"]) - 1
        if not 0 <= k < len(story["shots"]):
            continue
        base = story["shots"][k]
        enter = "fade" if j == 0 or base.get("enter") == "lights_out" else (base.get("enter") or "cut")
        bubbles = [dict(b) for b in s.get("bubbles") or [] if b.get("kind") in W.BUBBLE_KINDS]
        shots.append({**base, "bubbles": bubbles, "line": "", "enter": enter, "seed": k * 101 + 7, "film_shot": k + 1,
                      "seconds": float(base.get("seconds") or SHORT_SILENT[0]) if not bubbles else 0.0,
                      "shortest": 0.0, **({"label": s["label"]} if s.get("label") else {})})  # (its time caption)
    for s in shots:
        s.pop("line_index", None)
    out = {"title": story.get("title") or "", "theme": story.get("theme"), "closing_line": story.get("closing_line") or "",
           "music": story.get("music"), "music_from": story.get("music_from"), "shots": shots,
           "places": story.get("places") or [], "cast": story.get("cast") or []}
    if story.get("realization") is not None:   # (the music lifts at the first of its shots from his realization on)
        out["realization"] = next((j for j, s in enumerate(shots) if s["film_shot"] - 1 >= int(story["realization"])),
                                  None)
    return out


def short_timeline(short: dict) -> list[dict]:
    """timeline() for the short version (short_story's): tighter, fitted inside SHORT_SECONDS."""
    return timeline(short, bounds=SHORT_SECONDS, lead=SHORT_LEAD, tail=SHORT_TAIL, hold=SHORT_CLOSING_HOLD,
                    silences=SHORT_SILENT, event_shortest=SHORT_EVENT_SHORTEST, opening=SHORT_OPENING)


def make_short(story: dict, out: Path, progress=print, beds: float = 0.0) -> dict:
    """The short version (1080x1920): the film's shots Agent 2 picked, drawn upright with its bubbles, each place's
    sounds and the music. Returns its timing and the film's shots it shows."""
    import silhouette_render

    short = {**short_story(story), "music": music_for(story)}
    if not short["shots"]:
        raise RuntimeError("the story has no short version to make")
    times = short_timeline(short)
    silhouette_render.render(short, times, Path(out), progress=progress, beds_db=beds, upright=True)
    return {"times": times, "seconds": round(sum(t["seconds"] for t in times), 2), "music": short["music"],
            "film_shots": [s["film_shot"] for s in short["shots"]]}


def thumbnail(story: dict, times: list[dict], shot: int, lead: str, punch: str, out: Path) -> Path:
    """The thumbnail (1280x720 JPEG, tools/thumbnail.py): shot `shot` (1 = the first) at its strongest moment, him big,
    the white lead-in and the yellow punch."""
    k = max(0, min(len(times) - 1, int(shot) - 1))
    if story.get("format") == "beats":   # (the stickman look)
        import stick_render

        return stick_render.thumbnail(story, times, k, lead, punch, Path(out))
    if onehabit(story):
        import onehabit_thumb

        return onehabit_thumb.make(story, times, k, lead, punch, Path(out))
    import thumbnail as T

    return T.make(story, k, times[k]["seconds"], lead, punch, Path(out))


def scenes(story: dict, times: list[dict], folder: Path) -> dict[str, str]:
    """A still of every shot ({"s1": path, ...}): the dashboard's scenes, what the Reviewer is shown."""
    if story.get("format") == "beats":   # (the stickman look)
        import stick_render

        return stick_render.stills(story, stick_render.timeline(story), Path(folder))
    got = renderer(story).scene_stills(story, times, Path(folder))
    return {f"s{g['shot']}": g["path"] for g in got}


def cover(film: Path, at: float, out: Path) -> Path:
    """A frame of the film (the dashboard's poster for it)."""
    import media

    subprocess.run([media.ffmpeg_exe(), "-y", "-v", "error", "-ss", f"{at:.2f}", "-i", str(film), "-frames:v", "1",
                    "-q:v", "3", str(out)], check=True, timeout=120)
    return out


def story_key(story: dict) -> str:
    return hashlib.sha1(json.dumps(story, sort_keys=True).encode("utf-8")).hexdigest()[:10]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.strip().splitlines()[0])
    parser.add_argument("story", help="a storyboarded story's JSON (or {\"story\": ...})")
    parser.add_argument("out")
    args = parser.parse_args()
    data = json.loads(Path(args.story).read_text(encoding="utf-8"))
    story = data.get("story") or data
    made = make(story, Path(args.out))
    print(json.dumps({k: v for k, v in made.items() if k != "times"}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
