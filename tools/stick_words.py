"""The stickman library's words (2026-12-11, the user's new look): every move, place, prop, effect and shadow action the
films can show, as plain data. Agent 3 (Visuals) picks from these names, the dashboard lists them, and the drawing code
(stick_moves, stick_places, stick_fx, stick_draw) draws each one. No OpenCV here: the online dashboard reads this file.

Each entry's "says" is what it looks like, in plain words (shown to Gemini and on the dashboard)."""
from __future__ import annotations

import re

LOOK = "stickman"

# --- his moves -------------------------------------------------------------------------------------------------------------
# group: feeling | action | daily | people. seconds: (shortest it can be shown, how long it naturally takes once);
# loop: it goes on for as long as its beat lasts. needs: what the place must have (else the board finds a stand-in).
# holds: a prop he holds while doing it. on: where he is when it ends (floor = standing on the ground).
MOVES = {
    # feelings
    "stand": dict(group="feeling", says="standing still, breathing", seconds=(1.5, 2.0), loop=True, on="floor"),
    "stand_calm": dict(group="feeling", says="standing calm and tall, arms relaxed, slow breaths", seconds=(1.5, 2.5),
                       loop=True, on="floor"),
    "deep_breath": dict(group="feeling", says="a long deep breath in, shoulders rising, then out", seconds=(2.4, 3.2),
                        on="floor"),
    "sit_hug": dict(group="feeling", says="sitting on the ground hugging his knees, rocking a little", seconds=(2.0, 3.0),
                    loop=True, on="sit_floor"),
    "head_down": dict(group="feeling", says="standing with his head hung low, shoulders slumped", seconds=(1.5, 2.5),
                      loop=True, on="floor"),
    "hand_on_head": dict(group="feeling", says="one hand on his head, breathing hard (stress, 'this is hard')",
                         seconds=(1.5, 2.5), loop=True, on="floor"),
    "head_in_hands": dict(group="feeling", says="sitting with his head in both hands, elbows on his knees",
                          seconds=(2.0, 3.0), loop=True, on="sit"),
    "slump": dict(group="feeling", says="sitting slumped, arms hanging, no energy", seconds=(1.5, 2.5), loop=True,
                  on="sit"),
    "kneel": dict(group="feeling", says="down on one knee, head low", seconds=(1.5, 2.5), loop=True, on="kneel"),
    "fall_to_knees": dict(group="feeling", says="dropping to both knees, then his hands on the ground", seconds=(1.6, 2.2),
                          on="knees"),
    "curl_up": dict(group="feeling", says="lying curled up on his side", seconds=(2.0, 3.0), loop=True, on="lie"),
    "tremble": dict(group="feeling", says="standing frozen, shaking with fear, arms pulled in", seconds=(1.5, 2.5),
                    loop=True, on="floor"),
    "look_around": dict(group="feeling", says="turning his head left and right (voices around him, lost)",
                        seconds=(2.0, 3.0), loop=True, on="floor"),
    "step_back": dict(group="feeling", says="stepping back in fear, hands up in front of him", seconds=(1.0, 1.4),
                      on="floor"),
    "turn_away": dict(group="feeling", says="turning his back, head down (shame, giving up, ignoring)", seconds=(1.2, 1.8),
                      on="floor"),
    "reach_out": dict(group="feeling", says="reaching one hand out toward something or someone", seconds=(1.2, 2.0),
                      on="floor"),
    "shrug": dict(group="feeling", says="a shrug, palms up ('whatever', 'I don't know')", seconds=(1.2, 1.6), on="floor"),
    "cross_arms": dict(group="feeling", says="standing with his arms crossed (stubborn, closed)", seconds=(1.5, 2.0),
                       loop=True, on="floor"),
    # actions
    "walk": dict(group="action", says="walking across", seconds=(1.6, 3.0), loop=True, on="floor"),
    "heavy_walk": dict(group="action", says="walking slowly with heavy steps, slumped, head down", seconds=(2.0, 3.5),
                       loop=True, on="floor"),
    "run": dict(group="action", says="running", seconds=(1.4, 2.5), loop=True, on="floor"),
    "sprint": dict(group="action", says="sprinting flat out, speed lines and dust behind him", seconds=(1.2, 2.2),
                   loop=True, on="floor"),
    "jump": dict(group="action", says="crouching and jumping high, landing in a puff of dust", seconds=(1.3, 1.6),
                 on="floor"),
    "climb_slope": dict(group="action", says="climbing a steep rocky slope step by step, pebbles falling",
                        seconds=(2.4, 4.5), loop=True, needs="slope", on="floor"),
    "climb_stairs": dict(group="action", says="climbing stairs one step at a time", seconds=(2.0, 4.0), loop=True,
                         needs="stairs", on="floor"),
    "lunge": dict(group="action", says="driving forward into a low lunge, back foot digging in with sparks",
                  seconds=(1.5, 2.5), loop=True, on="floor"),
    "wind_up": dict(group="action", says="pulling his fist back, ready to strike", seconds=(0.6, 1.0), on="floor"),
    "punch": dict(group="action", says="a hard punch with a white starburst where it lands", seconds=(1.0, 1.4),
                  on="floor"),
    "block": dict(group="action", says="arms up in front of his face, bracing", seconds=(1.0, 1.6), loop=True,
                  on="floor"),
    "push": dict(group="action", says="pushing against a heavy door or wall with all his strength", seconds=(2.0, 3.0),
                 loop=True, needs="door_or_wall", on="floor"),
    "break_chain": dict(group="action", says="pulling his arms apart until the chain between his hands snaps",
                        seconds=(1.8, 2.4), holds="chain", on="floor"),
    "throw_phone": dict(group="action", says="throwing his phone away hard", seconds=(1.2, 1.6), holds="phone",
                        on="floor"),
    "fist_up": dict(group="action", says="one fist raised high (victory, resolve)", seconds=(1.2, 2.0), on="floor"),
    "arms_up": dict(group="action", says="both arms raised high in a V (triumph)", seconds=(1.2, 2.0), on="floor"),
    "stand_up": dict(group="action", says="getting up from sitting or kneeling to standing", seconds=(1.0, 1.4),
                     on="floor"),
    "get_up": dict(group="action", says="pushing himself up off his knees, slowly, to standing", seconds=(1.6, 2.2),
                   on="floor"),
    # daily life
    "write": dict(group="daily", says="sitting at the desk writing in a notebook", seconds=(2.0, 3.0), loop=True,
                  needs="desk", on="chair"),
    "type": dict(group="daily", says="sitting at the desk typing on a laptop", seconds=(2.0, 3.0), loop=True,
                 needs="desk", on="chair"),
    "read": dict(group="daily", says="reading a book held in both hands", seconds=(2.0, 3.0), loop=True, holds="book",
                 on="sit"),
    "scroll_phone": dict(group="daily", says="staring at his glowing phone, thumb scrolling", seconds=(2.0, 3.0),
                         loop=True, holds="phone", on="sit"),
    "sleep": dict(group="daily", says="asleep in bed (zzz)", seconds=(2.0, 3.0), loop=True, needs="bed", on="lie_bed"),
    "wake_up": dict(group="daily", says="the alarm rings and he sits up in bed", seconds=(1.8, 2.4), needs="bed",
                    on="sit_bed"),
    "push_ups": dict(group="daily", says="doing push-ups on the floor", seconds=(2.0, 3.5), loop=True, on="plank"),
    "squats": dict(group="daily", says="doing squats", seconds=(2.0, 3.5), loop=True, on="floor"),
    "lift": dict(group="daily", says="curling a dumbbell", seconds=(2.0, 3.5), loop=True, holds="dumbbell", on="floor"),
    "meditate": dict(group="daily", says="sitting cross-legged, hands on his knees, breathing slowly",
                     seconds=(2.0, 3.0), loop=True, on="sit_floor"),
    "mirror_look": dict(group="daily", says="standing in front of a mirror looking at himself", seconds=(2.0, 3.0),
                        loop=True, needs="mirror", on="floor"),
    "sit_down": dict(group="daily", says="sitting down (on the ground, a bed, a chair or a bench)", seconds=(1.0, 1.4),
                     on="sit"),
    # with other people (anyone may do these; others are dimmer stick figures)
    "talk": dict(group="people", says="talking with his hands", seconds=(1.5, 2.5), loop=True, on="floor"),
    "point": dict(group="people", says="pointing at someone or something", seconds=(1.0, 1.8), on="floor"),
    "laugh": dict(group="people", says="laughing, a hand on the belly, shaking (others laughing at him)",
                  seconds=(1.5, 2.5), loop=True, on="floor"),
    "wave": dict(group="people", says="waving (hello or goodbye)", seconds=(1.2, 2.0), on="floor"),
    "hug": dict(group="people", says="hugging someone (two people)", seconds=(1.6, 2.5), loop=True, needs="partner",
                on="floor"),
}
MOVE_GROUPS = {"feeling": "Feelings", "action": "Actions", "daily": "Daily life", "people": "With others"}

# --- places ------------------------------------------------------------------------------------------------------------------
# props: what's always there. outdoor: rain, wind, stars and clouds fit. seats: where someone can sit.
PLACES = {
    "void": dict(says="nothing but black and a faint glowing floor line (inner moments, the shadows, any feeling)",
                 props=(), outdoor=False, seats=("floor",)),
    "bedroom": dict(says="his room at night: a bed, a window with the moon, a bedside table with an alarm clock",
                    props=("bed", "window", "alarm_clock"), outdoor=False, seats=("bed", "floor")),
    "desk": dict(says="a desk at night under a warm lamp: books, a notebook, a chair", props=("desk", "lamp", "books",
                 "chair"), outdoor=False, seats=("chair",)),
    "street": dict(says="a street at night: a lamppost's cone of light, the curb, far buildings",
                   props=("lamppost",), outdoor=True, seats=("floor",)),
    "city": dict(says="a rooftop's edge over a city at night: a skyline with lit windows, the moon",
                 props=("skyline",), outdoor=True, seats=("floor",)),
    "park": dict(says="a park at night: a bench, a bare tree, a lamppost", props=("bench", "tree", "lamppost"),
                 outdoor=True, seats=("bench", "floor")),
    "slope": dict(says="a steep jagged rock face going up to the right", props=(), outdoor=True, seats=("floor",),
                  feature="slope"),
    "summit": dict(says="the top of a mountain, gold light bursting behind him", props=(), outdoor=True,
                   seats=("floor",)),
    "hill": dict(says="a calm hill under faint stars and drifting clouds", props=(), outdoor=True, seats=("floor",)),
    "gym": dict(says="a gym: a weight rack, a bench, a barbell on the floor", props=("rack", "bench", "barbell"),
                outdoor=False, seats=("bench", "floor")),
    "stairs": dict(says="an endless staircase rising up to the right", props=(), outdoor=False, seats=("floor",),
                   feature="stairs"),
    "corridor": dict(says="a long dark corridor with a closed door, light under it", props=("door",), outdoor=False,
                     seats=("floor",)),
    "mirror": dict(says="a bare room with a tall mirror (his reflection in it)", props=("big_mirror",), outdoor=False,
                   seats=("floor",)),
    "path": dict(says="a road running into the distance toward the horizon", props=(), outdoor=True,
                 seats=("floor",)),
    "stage": dict(says="a stage under a spotlight, rows of heads in the dark below", props=("spotlight", "crowd"),
                  outdoor=False, seats=("floor",)),
}

# --- props: things that can be added to a place, or that he holds -------------------------------------------------------
# where: floor | desk | wall | hand | sky
PROPS = {
    "phone": dict(says="a phone, its screen glowing, red notification dots", where="hand"),
    "laptop": dict(says="an open laptop glowing", where="desk"),
    "books": dict(says="a pile of books", where="desk"),
    "notebook": dict(says="an open notebook", where="desk"),
    "lamp": dict(says="a desk lamp throwing warm light", where="desk"),
    "cup": dict(says="a steaming cup", where="desk"),
    "candle": dict(says="a candle's small flame", where="desk"),
    "alarm_clock": dict(says="an alarm clock (it shakes when it rings)", where="floor"),
    "wall_clock": dict(says="a clock on the wall, its hands turning", where="wall"),
    "calendar": dict(says="a calendar on the wall, days crossed out", where="wall"),
    "window": dict(says="a window with the moon outside", where="wall"),
    "door": dict(says="a closed door, light under it", where="floor"),
    "big_mirror": dict(says="a tall mirror", where="floor"),
    "bed": dict(says="a bed with a pillow and blanket", where="floor"),
    "chair": dict(says="a chair", where="floor"),
    "desk": dict(says="a desk", where="floor"),
    "bench": dict(says="a bench", where="floor"),
    "tree": dict(says="a bare tree", where="floor"),
    "lamppost": dict(says="a lamppost with a cone of light", where="floor"),
    "skyline": dict(says="a city skyline", where="sky"),
    "rack": dict(says="a weight rack", where="floor"),
    "barbell": dict(says="a barbell", where="floor"),
    "dumbbell": dict(says="a dumbbell", where="hand"),
    "chain": dict(says="a chain held between his hands", where="hand"),
    "book": dict(says="a book in his hands", where="hand"),
    "bag": dict(says="a bag over his shoulder", where="hand"),
    "trophy": dict(says="a trophy", where="floor"),
    "flag": dict(says="a flag planted in the ground, waving", where="floor"),
    "finish_tape": dict(says="a finish-line tape", where="floor"),
    "wall": dict(says="a brick wall in his way", where="floor"),
    "spotlight": dict(says="a spotlight from above", where="sky"),
    "crowd": dict(says="rows of heads in the dark", where="floor"),
}

# --- effects -----------------------------------------------------------------------------------------------------------------
# at: head (over his head) | him | hands | place | frame (the whole picture)
EFFECTS = {
    "scribble": dict(says="a tangled scribble over his head (a mind in a mess, confusion)", at="head"),
    "coil": dict(says="a tight scribbled coil beside his head (frustration, strain)", at="head"),
    "question": dict(says="question marks popping over his head (doubt, not knowing)", at="head"),
    "exclaim": dict(says="an exclamation mark over his head (shock, realising)", at="head"),
    "zzz": dict(says="z z z rising (sleep, laziness)", at="head"),
    "sweat": dict(says="drops of sweat flying off him (effort, panic)", at="head"),
    "sparks": dict(says="sparks from his feet or hands (force, effort)", at="him"),
    "burst": dict(says="a white starburst (a blow landing, a breakthrough)", at="him"),
    "speed_lines": dict(says="speed lines behind him (fast movement)", at="him"),
    "dust": dict(says="a puff of dust at his feet (landing, stopping hard)", at="him"),
    "gold_aura": dict(says="a warm gold glow around him (strength, peace, victory)", at="him"),
    "red_haze": dict(says="the dark turns red (danger, temptation, anger)", at="frame"),
    "rays": dict(says="gold rays of light bursting behind him (triumph, hope)", at="frame"),
    "flash": dict(says="a white flash of the whole picture (impact, a decision)", at="frame"),
    "shake": dict(says="the picture shakes (impact, shock)", at="frame"),
    "rain": dict(says="rain falling", at="place"),
    "wind": dict(says="wind lines blowing past", at="place"),
    "stars": dict(says="faint stars twinkling", at="place"),
    "motes": dict(says="specks of light drifting up", at="place"),
    "cracks": dict(says="cracks running across the ground (pressure, breaking)", at="place"),
    "pebbles": dict(says="pebbles falling", at="place"),
    "time_lapse": dict(says="the sun and moon racing across the sky (days passing)", at="place"),
    "tally": dict(says="a tally of days filling up (days of effort)", at="frame"),
    "notifications": dict(says="red notification dots popping out of his phone", at="hands"),
    "chain_snap": dict(says="chain links flying apart", at="hands"),
    "embers": dict(says="red embers drifting up (something burning away)", at="frame"),
}

# --- the shadows (his inner voices: temptation, doubt, fear) -------------------------------------------------------------
SHADOW_KINDS = {
    "head": "a big smoky head crowned with flame-like spikes, red slit eyes",
    "wisp": "a thinner smoky shadow with a reaching clawed arm",
    "brute": "a huge smoky shadow with a heavy clawed arm (the habit at its strongest)",
}
SHADOW_ACTIONS = {
    "rise": "rises out of the dark, its red eyes snapping open",
    "watch": "hovers in the dark behind him, watching",
    "whisper": "leans in close and whispers (its words in red)",
    "circle": "drifts around him",
    "reach": "reaches its claw toward him",
    "lunge": "lunges at him",
    "chase": "follows close behind him as he goes",
    "recoil": "is knocked back",
    "shrink": "shrinks smaller and smaller",
    "burn": "burns away into red embers",
}
SHADOWS_MOST = 3

# --- how a beat is shot --------------------------------------------------------------------------------------------------
FRAMINGS = {"wide": "the whole place, him small in it", "medium": "him whole, close", "close": "his upper body and head"}
TRANSITIONS = {"cut": "a straight cut", "dissolve": "one picture melting into the next (time passing, a new place)",
               "dip": "through black (a jump in time)", "flash": "through a white or gold flash (a turning point)"}
MOODS = {"dark": "struggle, temptation, low (dark music)", "tense": "pressure, fear (dark music)",
         "driving": "fighting back, working hard (driving music)", "warm": "hope, calm, victory (warm music)",
         "quiet": "stillness (soft music)"}
MOOD_MUSIC = {"dark": "dark", "tense": "dark", "driving": "driving", "warm": "warm", "quiet": "warm"}

# --- the words written on screen -----------------------------------------------------------------------------------------
VOICES = {
    "him": "his own words, white hand-writing beside him",
    "shadow": "a shadow's whisper, red shaking hand-writing (only temptation or doubt)",
    "caption": "a short caption about time or place ('DAY 1', '3 MONTHS LATER'), small soft-white writing",
    "other": "someone else's words, grey hand-writing beside them",
    "message": "a message arriving on his phone, in a small glowing box beside the phone (texts, notifications)",
}
WORDS_MOST = {"him": 10, "shadow": 8, "caption": 4, "other": 10, "message": 8}   # words in one line at most
SHADOW_NEVER = re.compile(   # what a shadow never says: anything about hurting himself or ending his life, that he'd be
    # better gone, killing anyone, anything sexual
    r"\b(kill (?:yourself|him|her|them|someone)|killing yourself|suicid\w*|self[- ]harm\w*|cut(?:ting)? yourself|"
    r"hurt(?:ing)? yourself|hang yourself|jump off|overdos\w*|end it(?: all)?|end your life|take your (?:own )?life|"
    r"better off (?:dead|without you)|(?:no one|nobody)(?: would|'d| will|'ll)? (?:even )?(?:miss|notice)\w* you|"
    r"you(?:'re| are) a burden|deserve to (?:die|suffer)|(?:just|go) die|wish you were dead|rape\w*|slut\w*|whore\w*|"
    r"sex\w*|porn\w*|naked|nude)\b", re.I)

# --- how long words take (the writer's estimate and the film's timeline use the same rule) --------------------------------
WRITE_PER_CHAR = 0.045        # seconds a character takes to be hand-written on screen...
WRITE_SECONDS = (0.4, 1.6)    # ...a line at least, at most
HOLD_LEAST, HOLD_PER_WORD = 1.2, 0.35   # a line stays at least this long after it's written, plus this a word (your rule)
LINE_GAP = 0.25               # between one line being written and the next starting
BEAT_LEAD = 0.35              # a beat's picture before its first line starts (the first beat: HOOK_LEAD)
HOOK_LEAD = 0.1               # (the hook: words on screen by 0.8 s)
QUIET_BEAT = 2.4              # a beat with no words
END_HOLD = 1.0                # the last line held this much longer (the film's last image)


def write_seconds(text: str) -> float:
    return round(min(WRITE_SECONDS[1], max(WRITE_SECONDS[0], WRITE_PER_CHAR * len(str(text)))), 2)


def hold_seconds(text: str) -> float:
    return round(HOLD_LEAST + HOLD_PER_WORD * len(str(text).split()), 2)


def line_times(texts: list[str], first: bool = False) -> list[tuple[float, float, float]]:
    """(start writing, written, may go) of each line of a beat, from its start: written one after another."""
    t = HOOK_LEAD if first else BEAT_LEAD
    out = []
    for text in texts:
        w = write_seconds(text)
        out.append((round(t, 2), round(t + w, 2), round(t + w + hold_seconds(text), 2)))
        t += w + LINE_GAP
    return out


def beat_seconds(texts: list[str], first: bool = False, last: bool = False, least: float = 0.0) -> float:
    """How long a beat lasts for its words to be written and read (at least `least`: its move's time)."""
    if not texts:
        return round(max(QUIET_BEAT, least), 2)
    end = max(go for _, _, go in line_times(texts, first))
    return round(max(end + (END_HOLD if last else 0.0), least), 2)


# --- words Gemini may use for the library's names ------------------------------------------------------------------------
ALIASES = {
    "standing": "stand", "idle": "stand", "breathe": "deep_breath", "breathing": "deep_breath", "calm": "stand_calm",
    "sit": "sit_down", "sitting": "slump", "hug_knees": "sit_hug", "hugging_knees": "sit_hug", "sad": "head_down",
    "head_hang": "head_down", "stressed": "hand_on_head", "holding_head": "hand_on_head", "despair": "head_in_hands",
    "kneeling": "kneel", "collapse": "fall_to_knees", "fall": "fall_to_knees", "lie_down": "curl_up", "lying": "curl_up",
    "shake": "tremble", "shaking": "tremble", "scared": "step_back", "afraid": "tremble", "look": "look_around",
    "walk_away": "walk", "walking": "walk", "trudge": "heavy_walk", "running": "run", "dash": "sprint",
    "climb": "climb_slope", "climbing": "climb_slope", "stairs": "climb_stairs", "strike": "punch", "hit": "punch",
    "fight": "punch", "defend": "block", "push_door": "push", "break_free": "break_chain", "throw": "throw_phone",
    "victory": "arms_up", "celebrate": "arms_up", "raise_fist": "fist_up", "rise": "stand_up", "get_up_slowly": "get_up",
    "study": "write", "studying": "write", "work": "type", "working": "type", "typing": "type", "reading": "read",
    "phone": "scroll_phone", "scrolling": "scroll_phone", "sleeping": "sleep", "wake": "wake_up", "alarm": "wake_up",
    "pushups": "push_ups", "workout": "push_ups", "exercise": "squats", "dumbbell": "lift", "lifting": "lift",
    "meditation": "meditate", "mirror": "mirror_look", "speak": "talk", "speaking": "talk", "laughing": "laugh",
    "mock": "laugh", "goodbye": "wave", "embrace": "hug",
    # places
    "room": "bedroom", "bed": "bedroom", "office": "desk", "study_room": "desk", "rooftop": "city", "road": "path",
    "mountain": "summit", "peak": "summit", "rock": "slope", "cliff": "slope", "staircase": "stairs", "hall": "corridor",
    "dark": "void", "nothing": "void", "black": "void", "darkness": "void", "bench": "park", "outside": "street",
}

# --- sizes ---------------------------------------------------------------------------------------------------------------
OTHERS_MOST = 2          # other people on screen at once (dimmer stick figures)


def known(kind: str) -> dict:
    return {"move": MOVES, "place": PLACES, "prop": PROPS, "effect": EFFECTS, "shadow": SHADOW_ACTIONS,
            "framing": FRAMINGS, "transition": TRANSITIONS, "mood": MOODS, "voice": VOICES}[kind]


def name_of(kind: str, word) -> str | None:
    """A library name for Gemini's word (itself, an alias, or a close spelling), or None."""
    w = re.sub(r"[^a-z0-9]+", "_", str(word or "").strip().lower()).strip("_")
    table = known(kind)
    if w in table:
        return w
    a = ALIASES.get(w)
    if a in table:
        return a
    for k in table:   # ("push_ups" for "push_up", "stairs" for "stair")
        if w.rstrip("s") == k.rstrip("s"):
            return k
    return None
