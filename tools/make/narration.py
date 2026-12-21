"""
The host's voice. One Gemini text-to-speech call (free tier) reads the whole script in the voice and persona of
config/channel.yaml (Puck: an excited young American host), each line with its own direction ("quick, rising").
faster-whisper then hears it back on this computer and gives every word's time, so the cuts, the captions and every
beat in the picture land on his words, and a reading that doesn't match the script is caught (and read again).

The reading is then shaped, line by line (shape()): the silence between two lines is made the script's (a breath
before the twist), and a line said faster or slower than its section should be ("pace", spoken words a second) is
played a little slower or faster, its pitch kept, never by more than LEAST_TEMPO / MOST_TEMPO. Only quiet sound is ever
cut, measured from the sound itself: whisper's times only say where to look (on 2026-11-04 the sound ran up to 0.44 s past
a word's end and began up to 0.21 s before the next word's start, and trusting them cut the ends and starts of words).
The finished reading is heard once more, and those are the times everything else uses.

He keeps one voice, his own: only the models that take his persona and each line's direction read him (TTS_MODELS), the
next one when one fails (each has its own free quota), and one that failed for another reason (network, busy) is asked last
for FAILED_FOR. Every reading is measured against his reference (assets/voices/<voice>.wav, tools/make/voiceprint.py: pitch and
timbre); one that doesn't sound like him isn't used, and the next model reads the script. Puck's readings with the same
persona ran from 147 to 209 Hz (2026-12-20, five readings), so one further than NUDGE_FROM from his reference is brought
nearer, by NUDGE semitones at most.

Each of his models gives DAILY readings a day on the free tier, on Google's day (it renews at midnight Pacific time,
RENEW_TZ): every reading is counted (note voice:used), a model whose readings are used up isn't asked again that day, and
when both are, narrate() raises VoiceUnavailable with the time they renew and the Short waits for it. A used-up model
doesn't say so through the Interactions API: it never answers (both models, a one-line read, 2026-10-27), so one that hangs
is asked once through generate_content, which says so at once (429, "per day").

Measured 2026-10-26: gemini-3.8-flash-tts read 48 words (25 s, untightened) in 14 s; whisper small.en (int8, CPU) heard
those 25 s in 3.7 s and matched the script at 0.94; base.en was slower there and repeated a sentence that wasn't said. PyAV 19
and faster-whisper 1.2.1 disagree on av.open(), so the audio is decoded by our ffmpeg and handed over as samples.

  narrate()  a script's narration: the WAV, its length, and each line's start, end, words and pace

Usage:
    python tools/make/narration.py --text "What if Earth stopped?" --text "Everything keeps moving." --out .tmp/out/n.wav
"""

import argparse
import base64
import difflib
import io
import json
import re
import subprocess
import sys
import threading
import time
import wave
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # tools/: common.py there finds the rest

from common import ASSETS_DIR, env, load_config, tmp_path  # noqa: E402
import db  # noqa: E402
import voiceprint  # noqa: E402

SAMPLE_RATE = 24_000
TTS_MODELS = ("gemini-3.8-flash-tts", "gemini-3.8-flash-lite-tts")  # his voice: both take his persona and directions
DAILY = 10                      # readings a day each gives on the free tier ("generate_content_free_tier_requests,
                                # limit: 10", 2026-10-27)
RENEW_TZ = ZoneInfo("America/Los_Angeles")  # Google's free quotas renew at midnight Pacific time
TTS_TIMEOUT_MS = 120_000
ASK_TIMEOUT_S = 60              # generate_content's one word, asked when a reading hangs
WHISPER_MODEL = "small.en"
WHISPER_REVISION = "d1d751a5f8271d482d14ca55d9e2deeebbae577f"  # pinned (unchanged since 2023-11)
MAX_GAP, KEEP_GAP = 0.34, 0.2   # seconds: pauses longer than MAX_GAP are cut down to KEEP_GAP
LEAD, TAIL = 0.06, 0.25         # silence kept before the first word and after the last
FRAME = 0.01                    # seconds: loudness is measured in steps this long
QUIET_DB = 32                   # this far below the voice's usual level, nobody is speaking
BREATH_DB, BREATH_FOR = 25, 0.14  # a sound in a pause this quiet and this short is a breath: the pause goes on through it
TICK_DB, TICK_FOR = 15, 0.03    # ... and one this short, standing alone (TICK_APART from the word), a tick of his mouth
TICK_APART, TICK_BEFORE = 0.03, 0.15  # seconds of quiet on one side of a tick, and on its other side
PAD = 0.05                      # seconds of a pause left at a word's edge (its last sound dying away, the next one starting)
MIN_MATCH = 0.85                # how closely what's heard must match the script
FAILED_FOR = 30 * 60            # seconds a model that failed is asked last (a busy model tends to stay busy)
LINE_GAP = 0.24                 # seconds between two lines (a line may ask for more: "pause", the breath before it)
LEAST_TEMPO, MOST_TEMPO = 0.87, 1.13  # how much slower or faster a line may be played (a stronger stretch is heard)
PACED_WORDS = 4                 # shorter lines keep their own pace
RUSHED = 1.08                   # a line still this much over its section's fastest pace has to be read again
NUDGE_FROM, NUDGE = 1.5, 2.0    # semitones: a reading further than this from his reference is brought nearer, this much at most
TOKEN = re.compile(r"\d+(?:\.\d+)?|[a-z]+|%")
SAME = {"km": "kilometers", "kilometres": "kilometers", "kilometre": "kilometer", "mph": "miles", "percent": "%", "kph": "kilometers",
        "metres": "meters", "metre": "meter", "ok": "okay"}  # the script's word and whisper's, made one
STYLE = ("A high-energy young American YouTube host: upbeat and excited, a big smile in his voice, clear and punchy, never "
         "shouting; he can't wait to tell you something he just found out.")
VOICE = "Puck"
VOICES = {"Puck": "Upbeat", "Fenrir": "Excitable", "Sadachbia": "Lively", "Achird": "Friendly"}  # Gemini's lively male
# voices, with Gemini's own one-word labels
VOICES_DIR = ASSETS_DIR / "voices"  # his reference reading (<voice>.wav), in the repo so the cloud measures him against the same
SAMPLE_LINES = [  # what a voice's sample says
    {"text": "What if gravity got just one percent stronger?", "direction": "intrigued, a grin in your voice, unhurried"},
    {"text": "Your bathroom scale says seventy kilos today. Tomorrow it says seventy point seven.", "direction": "quick, easy"},
    {"text": "Rockets burn more fuel just to leave the ground, and every step you take gets a little heavier.",
     "direction": "building, a little faster"},
]


class VoiceUnavailable(RuntimeError):
    """None of his voice's models could read the script in his voice now: the case waits. `until`: when they're
    back, if their free readings for today are used up (else None: a failure that passes)."""

    def __init__(self, message: str, until: str | None = None):
        super().__init__(message)
        self.until = until


class _UsedUp(Exception):
    """The model's free readings for today are used up."""


_whisper = None
_whisper_lock = threading.RLock()  # re-entrant: hear() holds it while _model() loads the model


def tokens(text: str) -> list[str]:
    """Words for matching what was said against the script: lower case, numbers and % on their own."""
    return [SAME.get(w, w) for w in TOKEN.findall(text.lower().replace(",", "").replace("’", "'").replace("'", ""))]


# --- reading ------------------------------------------------------------------

def _health_path() -> Path:
    return tmp_path("voices", "models.json")


def _health() -> dict:
    """When each Gemini voice model last answered or failed ({model: {"ok", "at"}})."""
    try:
        return json.loads(_health_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _answered(model: str, ok: bool) -> None:
    health = _health()
    health[model] = {"ok": ok, "at": time.time()}
    _health_path().write_text(json.dumps(health), encoding="utf-8")


def ordered(models) -> list[str]:
    """The models to ask, in order, with any that failed in the last FAILED_FOR moved to the end."""
    health, now = _health(), time.time()
    failing = {m for m, h in health.items() if not h.get("ok") and now - float(h.get("at") or 0) < FAILED_FOR}
    return [m for m in models if m not in failing] + [m for m in models if m in failing]


def gemini_read(lines: list[dict], voice: str, style: str, model: str) -> bytes:
    """The whole script in one request: each line a turn with its own direction. Returns WAV bytes. A request
    that hasn't answered in TTS_TIMEOUT_MS is given up on (the SDK's own timeout only notices silence, and a
    busy service can keep a request open far longer: seen 2026-10-26)."""
    from google import genai
    from google.genai import types

    # attempts=1: no hidden SDK retries (a busy quota would stall for minutes); narrate() decides what's next.
    client = genai.Client(api_key=env("GEMINI_API_KEY", required=True), http_options=types.HttpOptions(
        timeout=TTS_TIMEOUT_MS, retry_options=types.HttpRetryOptions(attempts=1)))
    content = [{"type": "text", "text": line["text"],
                "annotations": [{"type": "speech_metadata",
                                 "style": "; ".join(s for s in (style, line.get("direction")) if s)}]}
               for line in lines]
    answer = {}

    def ask():
        try:
            answer["interaction"] = client.interactions.create(
                model=model, input=[{"type": "user_input", "content": content}], response_format={"type": "audio"},
                generation_config={"speech_config": [{"voice": voice}]})
        except Exception as e:
            answer["error"] = e

    # A daemon thread: a request that never answers is left behind, and doesn't keep the program from ending.
    asking = threading.Thread(target=ask, daemon=True)
    asking.start()
    asking.join(TTS_TIMEOUT_MS / 1000)
    if asking.is_alive():
        raise TimeoutError(f"{model} didn't answer in {TTS_TIMEOUT_MS // 1000} s")
    if "error" in answer:
        raise answer["error"]
    audio = answer["interaction"].output_audio
    data = base64.b64decode(audio.data)
    if data[:4] == b"RIFF":
        return data
    # Bare samples (16-bit mono, 24 kHz unless its type says otherwise; the dropped legacy model sent these): given a
    # WAV header, whisper heard such a reading word for word (2026-10-26); without one, ffmpeg couldn't read it at all.
    rate = re.search(r"rate=(\d+)", str(getattr(audio, "mime_type", None) or ""))
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(int(rate.group(1)) if rate else SAMPLE_RATE)
        w.writeframes(data)
    return buf.getvalue()


# --- his readings for the day ----------------------------------------------------------

def _today() -> str:
    return datetime.now(RENEW_TZ).date().isoformat()


def renews_at() -> str:
    """When the free readings renew (the next midnight, Pacific time), in UTC (2026-10-28T07:00:00Z)."""
    midnight = datetime.combine(datetime.now(RENEW_TZ).date() + timedelta(days=1), datetime.min.time(), RENEW_TZ)
    return midnight.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def used_today() -> dict[str, int]:
    """The readings each model has given today ({model: n}, note voice:used)."""
    note = db.latest_note("voice:used") or {}
    return {m: int(n) for m, n in (note.get("models") or {}).items()} if note.get("day") == _today() else {}


def left_today() -> dict[str, int]:
    """His models' free readings left today ({model: n})."""
    used = used_today()
    return {m: max(0, DAILY - used.get(m, 0)) for m in TTS_MODELS}


def _count(model: str, used_up: bool = False) -> None:
    """One more reading from `model` today (or all of them: it says they're used up)."""
    used = used_today()
    used[model] = DAILY if used_up else used.get(model, 0) + 1
    db.keep_note("voice:used", {"day": _today(), "models": used})


def _per_day(error: Exception) -> bool:
    said = str(error)
    return ("RESOURCE_EXHAUSTED" in said or "429" in said) and ("per day" in said.lower() or "PerDay" in said)


def _used_up(model: str, voice: str, error: Exception) -> bool:
    """Did `model` fail because its free readings for today are used up? A refusal says so ("per day"); a reading
    that hung may mean it too (the Interactions API never answers then), so generate_content is asked for one word,
    which says so at once (2026-10-27). If it reads the word instead, that's one more reading, and the hang passes."""
    if _per_day(error) or not isinstance(error, TimeoutError):
        return _per_day(error)
    from google import genai
    from google.genai import types

    client = genai.Client(api_key=env("GEMINI_API_KEY", required=True), http_options=types.HttpOptions(
        timeout=ASK_TIMEOUT_S * 1000, retry_options=types.HttpRetryOptions(attempts=1)))
    answer = {}

    def ask():
        try:
            client.models.generate_content(model=model, contents="Say: yes.", config=types.GenerateContentConfig(
                response_modalities=["AUDIO"], speech_config=types.SpeechConfig(voice_config=types.VoiceConfig(
                    prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name=voice)))))
            answer["ok"] = True
        except Exception as e:
            answer["error"] = e

    asking = threading.Thread(target=ask, daemon=True)
    asking.start()
    asking.join(ASK_TIMEOUT_S + 5)
    if answer.get("ok"):
        _count(model)
    return "error" in answer and _per_day(answer["error"])


def _ask(lines: list[dict], voice: str, style: str, model: str) -> bytes:
    """One reading from `model`, counted against its day. Raises _UsedUp when its free readings for today are used."""
    if not left_today().get(model):
        raise _UsedUp(model)
    try:
        audio = gemini_read(lines, voice, style, model)
    except Exception as e:
        _answered(model, False)
        if _used_up(model, voice, e):
            _count(model, used_up=True)
            raise _UsedUp(model) from e
        raise
    _answered(model, True)
    _count(model)
    return audio


def his_models(voice_cfg: dict | None = None) -> list[str]:
    """The models that read him, the one in the settings (voice.model) first if it's one of them."""
    chosen = (voice_cfg or {}).get("model")
    return list(dict.fromkeys(([chosen] if chosen in TTS_MODELS else []) + list(TTS_MODELS)))


def his_voice(voice_cfg: dict | None = None, progress=print, make: bool = True) -> dict | None:
    """His voice's measure (tools/make/voiceprint.py), from his reference: the reading kept in assets/voices, or a sample of
    the voice in these settings. Made now if there's none and `make` (one reading); else None."""
    voice_cfg = voice_cfg or load_config().get("voice") or {}
    name, style, deeper = voice_cfg.get("name") or VOICE, voice_cfg.get("style") or STYLE, int(voice_cfg.get("deeper") or 0)
    kept = VOICES_DIR / f"{name}.wav"
    if kept.exists() and not deeper:
        return voiceprint.measure(kept)
    path = sample_path(name, deeper, style)
    if not path.exists():
        if not make:
            return None
        try:
            sample(name, deeper, style, progress)
        except Exception:  # (none left today: the reading is checked against it later, by the Reviewer)
            return None
    return voiceprint.measure(path)


def _pcm(wav_bytes: bytes):
    """16-bit mono samples at SAMPLE_RATE from WAV bytes (resampled by ffmpeg if needed)."""
    import numpy as np

    with wave.open(io.BytesIO(wav_bytes)) as w:
        rate, channels = w.getframerate(), w.getnchannels()
        pcm = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16)
    if rate == SAMPLE_RATE and channels == 1:
        return pcm
    return np.frombuffer(_ffmpeg_pcm(wav_bytes, SAMPLE_RATE), dtype=np.int16)


def _ffmpeg_pcm(wav_bytes: bytes, rate: int) -> bytes:
    import media

    return subprocess.run([media.ffmpeg_exe(), "-v", "error", "-i", "-", "-ac", "1", "-ar", str(rate),
                           "-f", "s16le", "-"], input=wav_bytes, capture_output=True, check=True, timeout=120).stdout


def _wav_bytes(pcm) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SAMPLE_RATE)
        w.writeframes(pcm.astype("int16").tobytes())
    return buf.getvalue()


# --- hearing ------------------------------------------------------------------

def _model():
    global _whisper
    with _whisper_lock:
        if _whisper is None:
            from faster_whisper import WhisperModel

            folder = str(tmp_path("models", "whisper", "x").parent)
            try:  # already downloaded: no need to ask Hugging Face (works offline too)
                _whisper = WhisperModel(WHISPER_MODEL, device="cpu", compute_type="int8", download_root=folder,
                                        local_files_only=True, revision=WHISPER_REVISION)
            except Exception:
                _whisper = WhisperModel(WHISPER_MODEL, device="cpu", compute_type="int8", download_root=folder,
                                        revision=WHISPER_REVISION)
    return _whisper


def hear(wav_bytes: bytes) -> list[tuple[float, float, str]]:
    """Every word heard, with its start and end (seconds). No hint from the script: given the script, whisper
    can skip whole stretches of speech it takes as already said (25 s of a 39-s reading, 2026-10-26)."""
    import numpy as np

    samples = np.frombuffer(_ffmpeg_pcm(wav_bytes, 16_000), dtype=np.int16).astype(np.float32) / 32768.0
    return hear_samples(samples)


def hear_samples(samples, prompt: str | None = None) -> list[tuple[float, float, str]]:
    """hear() for 16 kHz mono samples (floats from -1 to 1), with an optional hint for the spelling."""
    with _whisper_lock:  # one at a time: the model already uses every core
        segments, _ = _model().transcribe(samples, language="en", word_timestamps=True, beam_size=5,
                                          initial_prompt=prompt[-800:] if prompt else None,
                                          condition_on_previous_text=False)
        return [(float(w.start), float(w.end), w.word.strip()) for seg in segments for w in seg.words]


def align(lines: list[dict], heard: list[tuple[float, float, str]]) -> tuple[list[dict], float]:
    """Each script word's time, from the heard word it matches (in between: spread evenly), and how well the
    whole matches (0-1). Returns [{"start", "end", "words": [[seconds, word], ...]}] per line, and the match."""
    script_words = [(k, word) for k, line in enumerate(lines) for word in line["text"].split()]
    s_tok, s_owner = [], []  # script tokens and the script word each belongs to
    for n, (_, word) in enumerate(script_words):
        for tok in tokens(word) or ["_"]:
            s_tok.append(tok)
            s_owner.append(n)
    h_tok, h_time = [], []  # heard tokens and their (start, end)
    for start, end, word in heard:
        for tok in tokens(word):
            h_tok.append(tok)
            h_time.append((start, end))
    matcher = difflib.SequenceMatcher(a=s_tok, b=h_tok, autojunk=False)
    starts, ends = [None] * len(script_words), [None] * len(script_words)
    for a, b, size in matcher.get_matching_blocks():
        for i in range(size):
            n = s_owner[a + i]
            t0, t1 = h_time[b + i]
            starts[n] = t0 if starts[n] is None else min(starts[n], t0)
            ends[n] = t1 if ends[n] is None else max(ends[n], t1)
    total = heard[-1][1] if heard else 0.0
    _fill(starts, 0.0, total)
    _fill(ends, 0.0, total)
    out = []
    for k, line in enumerate(lines):
        idx = [n for n, (owner, _) in enumerate(script_words) if owner == k]
        words = [[round(starts[n], 3), script_words[n][1]] for n in idx]
        out.append({"start": round(starts[idx[0]], 3) if idx else 0.0, "end": round(max(ends[n] for n in idx), 3) if idx else 0.0,
                    "words": words})
    return out, matcher.ratio() if s_tok and h_tok else 0.0


def _fill(values: list, lo: float, hi: float) -> None:
    """Missing times (words not heard as written) spread evenly between their known neighbours."""
    n = len(values)
    i = 0
    while i < n:
        if values[i] is not None:
            i += 1
            continue
        j = i
        while j < n and values[j] is None:
            j += 1
        left = values[i - 1] if i > 0 else lo
        right = values[j] if j < n else hi
        for m in range(i, j):
            values[m] = left + (right - left) * (m - i + 1) / (j - i + 1)
        i = j


# --- pacing -------------------------------------------------------------------

def _levels(pcm):
    """The loudness of each FRAME, in dB against the voice's usual level (its 90th percentile)."""
    import numpy as np

    step = int(FRAME * SAMPLE_RATE)
    n = len(pcm) // step
    if not n:
        return np.zeros(0)
    frames = pcm[:n * step].astype(np.float32).reshape(n, step)
    level = 20 * np.log10(np.sqrt((frames ** 2).mean(axis=1)) + 1.0)
    return level - np.percentile(level, 90)


def _runs(mask) -> list[tuple[int, int]]:
    """Where a yes-no row says yes: [(from, to)]."""
    import numpy as np

    edges = np.diff(np.concatenate([[0], np.asarray(mask).astype(np.int8), [0]]))
    return list(zip(np.where(edges == 1)[0].tolist(), np.where(edges == -1)[0].tolist()))


def _ticks(level) -> list[tuple[int, int]]:
    """The ticks (in FRAMEs): a very short sound with quiet on both sides, long on one."""
    quiet, out = _runs(level < -QUIET_DB), []
    near, far = int(TICK_APART / FRAME), int(TICK_BEFORE / FRAME)
    for (a, b), (c, d) in zip(quiet, quiet[1:]):
        if c - b <= TICK_FOR / FRAME and level[b:c].max() < -TICK_DB and min(b - a, d - c) >= near and max(b - a, d - c) >= far:
            out.append((b, c))
    return out


def rests(level) -> list[tuple[float, float]]:
    """Where nobody speaks (seconds). A breath or a tick in a pause doesn't end it: on 2026-12-20 one pause with a breath in
    it counted as two, half of it was left in the reading, and 0.87 s of nothing was heard in the middle of a sentence."""
    silent = level < -QUIET_DB
    for a, b in _runs(~silent):
        if b - a <= BREATH_FOR / FRAME and level[a:b].max() < -BREATH_DB:
            silent[a:b] = True
    for a, b in _ticks(level):
        silent[a:b] = True
    return [(a * FRAME, b * FRAME) for a, b in _runs(silent)]


def tighten(pcm, keep_gap: float = KEEP_GAP):
    """Long pauses cut down to keep_gap (and the silence before the first and after the last word), ticks made soft: the new
    samples and a function mapping old times to new ones. Measured from the sound alone: whisper's times run up to half a
    second off, and trusting them once cut the ends and starts of words (2026-11-04)."""
    import numpy as np

    total, level, pcm = len(pcm) / SAMPLE_RATE, _levels(pcm), pcm.astype(np.float32)
    for a, b in _ticks(level):
        x, y = int((a - 1) * FRAME * SAMPLE_RATE), int((b + 1) * FRAME * SAMPLE_RATE)
        pcm[max(0, x):y] *= 1 - 0.85 * np.hanning(y - max(0, x))
    cuts = []  # (from, to) in seconds, removed
    for x, y in rests(level):
        y = total if y >= len(level) * FRAME - FRAME else y
        first, last = x <= 0, y >= total
        keep = (0.0, LEAD) if first else (TAIL, 0.0) if last else (keep_gap / 2, keep_gap / 2)
        if y - x > (sum(keep) if first or last else max(MAX_GAP, keep_gap)):
            cuts.append((x + keep[0], y - keep[1]))
    fade = int(0.006 * SAMPLE_RATE)
    kept, at = [], 0
    for a, b in [*cuts, (total, total)]:
        piece = pcm[at:int(a * SAMPLE_RATE)].copy()
        if len(piece) > 2 * fade:  # tiny fades so the joins don't click
            if at:
                piece[:fade] *= np.linspace(0, 1, fade)
            if a < total:
                piece[-fade:] *= np.linspace(1, 0, fade)
        kept.append(piece)
        at = int(b * SAMPLE_RATE)
    out = np.clip(np.concatenate(kept), -32768, 32767).astype(np.int16)

    def moved(t: float) -> float:
        shift = 0.0
        for a, b in cuts:
            if t >= b:
                shift += b - a
            elif t > a:
                shift += t - a
        return max(0.0, t - shift)

    return out, moved


# --- the whole narration ---------------------------------------------------------

def narrate(lines: list[dict], out: Path, voice_cfg: dict | None = None, progress=print, longest: float | None = None) -> dict:
    """The narration of a script's lines into `out` (WAV, 24 kHz mono), in his voice: read by one of his models, shaped
    (shape()) and measured like his reference. A line: {"text", "direction", "pace": (slowest, fastest) in spoken words a
    second, "words": how many it's said in, "pause": the silence before it}. `longest`: how long he may talk at most.
    Returns {"wav", "seconds", "voice", "model", "match", "likeness", "rushed": [line numbers], "lines": [{start, end,
    words, pace, tempo}]}. Raises VoiceUnavailable when none of his models can read it now (with `until` when their free
    readings for today are used up)."""
    voice_cfg = voice_cfg or load_config().get("voice") or {}
    name, style = voice_cfg.get("name") or VOICE, voice_cfg.get("style") or STYLE
    deeper = int(voice_cfg.get("deeper") or 0)
    models = his_models(voice_cfg)
    his = his_voice(voice_cfg, progress, make=any(left_today().values()))
    attempts, used_up = [], set()
    for model in ordered(models):  # each has its own free quota
        try:
            if not left_today().get(model):
                raise _UsedUp(model)
            progress(f"Reading the script in {name}'s voice (Gemini)")
            started = time.monotonic()
            audio = _ask(lines, name, style, model)
            out.parent.mkdir(parents=True, exist_ok=True)
            out.with_suffix(".raw.wav").write_bytes(audio)  # as it came, so it can be shaped again without another reading
            spoken = finish(audio, lines, out, his, deeper, longest)
            spoken.update(voice=name, model=model)
            attempts.append(f"{model}: match {spoken['match']:.2f} ({time.monotonic() - started:.0f} s)")
            if spoken["match"] < MIN_MATCH:
                progress(f"The read didn't match the script ({spoken['match']:.2f}); trying again")
                continue
            if his and not spoken["likeness"]["his"]:
                attempts.append(f"{model}: not his voice ({spoken['likeness']['why']})")
                progress(f"That reading doesn't sound like him ({spoken['likeness']['why']}); trying again")
                continue
            return spoken
        except _UsedUp:
            used_up.add(model)
            attempts.append(f"{model}: today's {DAILY} free readings are used")
            progress(f"{model}'s free readings for today are used up")
        except Exception as e:  # network, a busy model, one that's gone: the next one
            attempts.append(f"{model}: {type(e).__name__}: {str(e)[:160]}")
            progress(f"Gemini's voice failed ({type(e).__name__}); trying the next way")
    raise VoiceUnavailable("; ".join(attempts), renews_at() if used_up >= set(models) else None)


def finish(audio: bytes, lines: list[dict], out: Path, his: dict | None = None, deeper: int = 0,
           longest: float | None = None) -> dict:
    """A reading as it came, made into the Short's: its pauses, its lines' pace, its pitch near his reference's; saved,
    then heard again for every word's time. (Costs no reading: the same sound can be shaped again.)"""
    heard = hear(audio)
    pcm, moved = tighten(_pcm(audio))
    heard = [(moved(a), moved(b), w) for a, b, w in heard]
    timed, match = align(lines, heard)
    if match >= MIN_MATCH:
        pcm, tempos, spans = shape(pcm, timed, lines, longest)
    else:
        tempos, spans = [1.0] * len(lines), []
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(_wav_bytes(lower(pcm, deeper)))
    likeness = voiceprint.compare(voiceprint.measure(out), his) if his else None
    if likeness and likeness["pitch"] and abs(likeness["pitch"]) > NUDGE_FROM:
        down = max(-NUDGE, min(NUDGE, likeness["pitch"]))
        out.write_bytes(_wav_bytes(lower(pcm, deeper + down)))
        likeness = {**voiceprint.compare(voiceprint.measure(out), his), "nudged": round(-down, 2)}
    heard = hear(out.read_bytes())
    timed, match = align(lines, heard)
    settle_edges(timed, spans)
    rushed = []
    for k, (line, t, tempo) in enumerate(zip(lines, timed, tempos)):
        n = line.get("words") or len(line["text"].split())
        t.update(text=line["text"], pace=round(n / max(0.1, t["end"] - t["start"]), 2), tempo=round(tempo, 3))
        if line.get("pace") and n >= PACED_WORDS and t["pace"] > line["pace"][1] * RUSHED:
            rushed.append(k)
    return {"wav": str(out), "seconds": round(len(pcm) / SAMPLE_RATE, 3), "match": round(match, 3), "likeness": likeness,
            "rushed": rushed, "heard": " ".join(w for _, _, w in heard), "lines": timed}


def settle_edges(timed: list[dict], spans: list[tuple[float, float]]) -> None:
    """Each line's first and last moment as shape() put them, where whisper's are near: it hears a word's start up to a
    fifth of a second late or early, and the picture is cut on these."""
    for t, (a, b) in zip(timed, spans):
        if t["words"] and abs(t["start"] - a) <= 0.7:
            t["start"] = t["words"][0][0] = round(a, 3)
            for k in range(1, len(t["words"])):  # (none before the one ahead of it)
                t["words"][k][0] = max(t["words"][k][0], round(t["words"][k - 1][0] + 0.03, 3))
        if abs(t["end"] - b) <= 0.9 and b > t["start"]:
            t["end"] = round(b, 3)


def shape(pcm, timed: list[dict], lines: list[dict], longest: float | None = None):
    """The reading with the script's silences between its lines and each line at its section's pace (pitch kept). Where a
    line ends and the next begins is the longest quiet stretch between their words; with none (he ran on), they stay
    joined. Returns the samples, how fast each line is played (1: as read) and where each one now is (seconds)."""
    import numpy as np

    total, quiet = len(pcm) / SAMPLE_RATE, rests(_levels(pcm))
    edges = [(0.0, 0.0)]  # the silence before each line: (from, to)
    for a, b in zip(timed, timed[1:]):
        last_word = a["words"][-1][0] if a["words"] else a["start"]
        near = [q for q in quiet if q[1] > last_word and q[0] < max(b["start"] + 0.12, last_word + 0.05)]
        edges.append(max(near, key=lambda q: q[1] - q[0]) if near else (b["start"], b["start"]))
    edges.append((total, total))
    spans, tempos = [], []
    for k, line in enumerate(lines):
        a, b = edges[k][1], edges[k + 1][0]
        spans.append((a, max(a, b)))
        n = line.get("words") or len(line["text"].split())
        rate, pace = n / max(0.2, b - a), line.get("pace")
        tempo = 1.0
        if pace and n >= PACED_WORDS:
            tempo = max(LEAST_TEMPO, pace[1] / rate) if rate > pace[1] else min(MOST_TEMPO, pace[0] / rate) if rate < pace[0] else 1.0
        tempos.append(tempo)
    gaps = [0.0] + [float(line.get("pause") or LINE_GAP) if edges[k][1] > edges[k][0] else 0.0
                    for k, line in enumerate(lines) if k]
    if longest:
        def lasts(by):
            return sum((b - a) / min(MOST_TEMPO, t * by) for (a, b), t in zip(spans, tempos)) + sum(gaps)
        by = 1.0
        while lasts(by) > longest and by < 1.2:  # every line a touch quicker, none beyond what isn't heard
            by += 0.005
        tempos = [min(MOST_TEMPO, t * by) for t in tempos]
    pads = [min(PAD, (y - x) / 2) for x, y in edges]  # (how much of the pause stays at the word on each side of it)
    fade = int(0.02 * SAMPLE_RATE)
    out, at, placed = [], 0, []
    for k, ((a, b), tempo) in enumerate(zip(spans, tempos)):
        part = pcm[int((a - pads[k]) * SAMPLE_RATE):int((b + pads[k + 1]) * SAMPLE_RATE)]
        part = stretch(part, tempo).astype(np.float32)
        if len(part) > 2 * fade and gaps[k]:
            part[:fade] *= np.linspace(0, 1, fade)
        if len(part) > 2 * fade and k + 1 < len(lines) and gaps[k + 1]:
            part[-fade:] *= np.linspace(1, 0, fade)
        before = max(0.0, gaps[k] - pads[k] * (1 / tempo + 1 / (tempos[k - 1] if k else tempo)))
        out += [np.zeros(int(before * SAMPLE_RATE), np.float32), part]
        begins = at + len(out[-2])
        at = begins + len(part)
        placed.append((begins / SAMPLE_RATE + pads[k] / tempo, at / SAMPLE_RATE - pads[k + 1] / tempo))
    placed[-1] = (placed[-1][0], max(placed[-1][0] + 0.1, placed[-1][1] - TAIL))  # (the silence kept after his last word)
    return np.clip(np.concatenate(out), -32768, 32767).astype(np.int16), tempos, placed


def lower(pcm, semitones: float):
    """The voice `semitones` lower (below 0: higher), same length and timing (rubberband, formants kept)."""
    import numpy as np

    import media

    if not semitones:
        return pcm
    raw = subprocess.run([media.ffmpeg_exe(), "-v", "error", "-f", "s16le", "-ar", str(SAMPLE_RATE), "-ac", "1",
                          "-i", "-", "-af", f"rubberband=pitch={2 ** (-semitones / 12):.5f}:formant=preserved",
                          "-f", "s16le", "-ar", str(SAMPLE_RATE), "-ac", "1", "-"],
                         input=pcm.astype(np.int16).tobytes(), capture_output=True, check=True, timeout=120).stdout
    shifted = np.frombuffer(raw, dtype=np.int16)
    return np.pad(shifted, (0, max(0, len(pcm) - len(shifted))))[:len(pcm)]


def stretch(pcm, tempo: float):
    """The reading played `tempo` times as fast (below 1: slower), pitch kept (rubberband; "smooth" transients: the
    default "crisp" lowered a steady 150 Hz tone to 146, and whisper heard the smooth one best: 0.94, 2026-10-26)."""
    import numpy as np

    import media

    if abs(tempo - 1) < 0.005 or not len(pcm):
        return pcm
    raw = subprocess.run([media.ffmpeg_exe(), "-v", "error", "-f", "s16le", "-ar", str(SAMPLE_RATE), "-ac", "1",
                          "-i", "-", "-af", f"rubberband=tempo={tempo:.4f}:transients=smooth",
                          "-f", "s16le", "-ar", str(SAMPLE_RATE), "-ac", "1", "-"],
                         input=pcm.astype(np.int16).tobytes(), capture_output=True, check=True, timeout=180).stdout
    return np.frombuffer(raw, dtype=np.int16)


# --- samples for the Host page -----------------------------------------------------

def sample_path(voice: str, deeper: int = 0, style: str = STYLE) -> Path:
    """Where a voice's sample is kept, for these settings (a new style or depth makes a new sample)."""
    import hashlib

    tag = hashlib.sha1((style or STYLE).encode("utf-8")).hexdigest()[:8]
    return tmp_path("voices", "samples", f"{voice}_d{int(deeper)}_{tag}.wav")


def sample(voice: str, deeper: int = 0, style: str = STYLE, progress=print) -> dict:
    """A short sample of a voice in his persona (one free Gemini reading, kept for next time): what you choose his
    voice by."""
    path = sample_path(voice, deeper, style)
    if not path.exists():
        progress(f"Recording a sample of {voice}'s voice")
        last = None
        for model in ordered(TTS_MODELS):
            try:
                audio = _ask(SAMPLE_LINES, voice, style or STYLE, model)
                break
            except Exception as e:  # used up for today, or a busy service: the next model
                last = e
        else:
            if isinstance(last, _UsedUp) and not any(left_today().values()):
                raise RuntimeError("Gemini's free readings for today are used up; a sample can be made after "
                                   f"{renews_at()[11:16]} UTC")
            raise RuntimeError(f"Gemini's voice is unavailable right now ({type(last).__name__}); try again later")
        pcm, _ = tighten(_pcm(audio))
        path.write_bytes(_wav_bytes(lower(pcm, int(deeper))))
    with wave.open(str(path), "rb") as w:
        return {"voice": voice, "deeper": int(deeper), "path": str(path), "seconds": round(w.getnframes() / w.getframerate(), 1)}


def measured() -> dict:
    """The voices' measured pitch and pace (scratch measurements saved next to the samples), if any."""
    path = tmp_path("voices", "samples", "measured.json")
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.strip().splitlines()[0])
    parser.add_argument("--text", action="append", required=True, help="a line (repeat for more)")
    parser.add_argument("--direction", action="append", default=[], help="a voice direction per line, in order")
    parser.add_argument("--out", default=str(tmp_path("out", "narration.wav")))
    args = parser.parse_args()
    lines = [{"text": t, "direction": args.direction[k] if k < len(args.direction) else ""} for k, t in enumerate(args.text)]
    try:
        result = narrate(lines, Path(args.out))
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1
    print(json.dumps({k: v for k, v in result.items() if k != "lines"}, indent=2))
    for line, timed in zip(lines, result["lines"]):
        print(f"{timed['start']:6.2f}-{timed['end']:6.2f}  {line['text']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
