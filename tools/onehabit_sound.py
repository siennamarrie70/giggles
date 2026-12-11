"""
The films' sound: what happens on screen makes a sound, at its moment and where it happens (panned left or right); since
2026-12-02 (your choice: music) with music under it in parts, and silence where it's meant.

It's built the way the bullied test clip's sound was (.tmp/character_test/onehabit_sound.py, 2026-12-01):
- every recording's own hiss is taken out (CLEAN) and gated to silence between its parts (gate);
- each sound is brought to the system's standard level for a single sound (tools/film_sound.py: its loudest tenth of a
  second at SPOT_RMS, its sharpest peaks rounded off), so a gain means the same for every sound;
- what happens indoors gets a short room;
- the mix is set to film_sound.LUFS_TARGET, with true peaks under film_sound.TRUE_PEAK.

Recordings come from assets/sfx (CC0, listed with their makers in assets/sfx/sfx.yaml). Made here, with nothing to
download or credit: a bubble's pop (film_sound's), the Shadow's whisper, its arrival (a reversed inhale over a low hum: your
script writer's prompt), its eyes faltering, a piece of it breaking, its endings, its thread's whine and snapping, its embers
crackling, The Look's ringing silence, the cold open's rewind, a phone picked up, water thrown on a face, a sale's chime,
the computer's error.

The music (score()): dark in the Pit, driving in the Grind, warm in the New Life, each part a track of assets/music (Kevin
MacLeod, CC BY 4.0, credited in the description), gone at The Look and before the last blow.

    events: [(at s, kind (KINDS), pan -1..1, dur s or None, room (ROOMS))]
    mix(events, seconds, parts) -> stereo float32 samples (SR); parts: the music's (score())
    master(samples, video, dest) -> the film with its sound
"""

import json
import math
import subprocess
import tempfile
from functools import lru_cache
from pathlib import Path

import numpy as np

import film_sound as FS

SR = FS.SAMPLE_RATE
SFX = FS.SFX_DIR
CLEAN = "afftdn=nr=24:nf=-50:tn=1"   # (each recording's own hiss and room noise taken out: your word, 2026-12-01)
GATE_DB = -44.0                     # what's left under this (dBFS, after levelling) fades to silence between sounds
VERB_DB = -13.0                     # the room's level under the sounds sent to it
ROOMS = {"room": (0.45, 0.010), "hall": (0.85, 0.010), "inner": (1.40, 0.024), "street": (0.22, 0.004)}

# kind -> where it comes from (a recording's tag in assets/sfx, or made here), its gain (dB, at the standard level), and:
# cut (s into the recording), loop (to fill its dur), speed (a random range: each one a little different), align (line
# its hit up with the moment), verb (how much of it goes to the room)
KINDS = {
    "keys": dict(tag="keyboard_typing", gain=-11, loop=True, verb=0.10),   # (-21 was all but silent: 2026-12-01)
    "buzz": dict(tag="phone_buzz", gain=-12, cut=(0.0, 0.9), verb=0.10),
    "heart": dict(tag="heartbeat", gain=-8),
    "thud": dict(tag="body_thud", gain=-13, verb=0.20, align=True),
    "sob": dict(tag="sniffle", cut=(2.65, 3.55), gain=-9, speed=(0.97, 1.03), verb=0.20),
    "sniffle": dict(tag="sniffle", cut=(3.80, 4.30), gain=-12, verb=0.20),
    "step": dict(tag="footstep", gain=-13, speed=(0.95, 1.05), verb=0.30, align=True),
    "run_step": dict(tag="footstep", gain=-12, speed=(1.05, 1.15), verb=0.05, align=True),
    "pop": dict(made="pop", gain=-22),
    "whisper": dict(made="whisper", gain=-13, verb=0.40),
    "rumble": dict(made="rumble", gain=-8, verb=0.30),
    "thread": dict(made="whine", gain=-25, loop=True),
    "snap": dict(made="snap", gain=-9, verb=0.20),
    "phone_down": dict(tag="phone_set_down", gain=-13, verb=0.20, align=True),
    "grab": dict(made="grab", gain=-15),
    "burn": dict(made="crackle", gain=-11, verb=0.40),
    "alarm": dict(tag="alarm_clock", gain=-12, cut=(3.25, 5.5), verb=0.10),
    "slap": dict(tag="body_hit", gain=-15, verb=0.10, align=True),
    "tick": dict(tag="switch_click", gain=-14, verb=0.10, align=True),
    "rustle": dict(tag="body_slide", gain=-15, verb=0.10),
    "error": dict(made="error", gain=-17, verb=0.05),
    "slam": dict(tag="body_thud", gain=-5, verb=0.25, align=True),
    "spill": dict(tag="tray_drop", gain=-10, verb=0.20, align=True),
    "laugh": dict(tags=("laugh_group", "laugh_guy", "laugh_guy2", "laugh_mock"), gain=-13, verb=0.30),
    "whoosh": dict(tag="whoosh", gain=-9, verb=0.20),
    "whoosh_big": dict(tag="whoosh_big", gain=-10, verb=0.30),
    # (2026-12-02: the Shadow's power, The Look, the rewind, fights between people)
    "arrives": dict(made="inhale", gain=-9, verb=0.35),
    "swell": dict(made="swell", gain=-6, verb=0.35),
    "breaks": dict(made="break", gain=-9, verb=0.30),
    "falter": dict(made="falter", gain=-13, verb=0.20),
    "ring": dict(made="ring", gain=-19),
    "shatter": dict(made="shatter", gain=-7, verb=0.35),
    "blink": dict(made="blink", gain=-12, verb=0.40),
    "shine": dict(made="shine", gain=-13, verb=0.40),
    "rewind": dict(made="rewind", gain=-10),
    "lights": dict(made="lights", gain=-6, verb=0.30),   # (the hook's light snapping on: 2026-12-09)
    "block": dict(tag="body_hit", gain=-14, speed=(1.10, 1.22), verb=0.15, align=True),
    "punch": dict(tags=("punch_a", "punch_b"), gain=-9, speed=(0.95, 1.05), verb=0.20, align=True),
    "punch_big": dict(tag="punch_b", gain=-5, speed=(0.80, 0.88), verb=0.30, align=True),
    "locker": dict(tag="locker_hit", gain=-6, verb=0.30, align=True),
    "splash": dict(made="splash", gain=-13, verb=0.25),
    # (the whole menu's: CC0 recordings since 2026-12-09, each in assets/sfx/sfx.yaml; the rest made here)
    "gulp": dict(tag="gulp", gain=-15, speed=(0.95, 1.05), verb=0.05),
    "can_open": dict(tag="can_open", cut=(0.0, 0.9), gain=-11, verb=0.15, align=True),
    "flick": dict(tag="lighter_flick", gain=-11, speed=(0.95, 1.05), verb=0.15, align=True),
    "exhale": dict(tag="exhale", gain=-17, speed=(0.94, 1.06), verb=0.15),
    "crunch": dict(tag="chip_crunch", gain=-15, speed=(0.9, 1.15), verb=0.05, align=True),
    "cough": dict(tag="cough_man", gain=-12, speed=(0.95, 1.05), verb=0.25),
    "gasp": dict(tag="gasp", gain=-13, speed=(0.95, 1.08), verb=0.25),
    "shower": dict(tag="shower_run", gain=-12, loop=True, verb=0.20),
    "pour": dict(tag="pour_water", cut=(0.3, 1.45), gain=-12, loop=True, verb=0.15),
    "marker": dict(tag="marker", cut=(0.0, 0.45), gain=-15, speed=(0.9, 1.15), verb=0.10),   # (a stroke)
    "writing": dict(tag="marker", gain=-8, loop=True, verb=0.10),    # (writing on, its length: an even scratch under one squeak)
    "rip": dict(tag="paper_rip", gain=-10, verb=0.10, align=True),
    "keys_jingle": dict(tag="keys_jingle", gain=-13, verb=0.15),
    "clank": dict(tag="weights_down", gain=-10, speed=(0.95, 1.08), verb=0.25, align=True),
    "coin": dict(tag="coins_jar", cut=(0.0, 1.0), gain=-13, verb=0.20, align=True),
    "chime": dict(made="chime", gain=-13, verb=0.25),
    "clap": dict(tag="hand_clap", gain=-15, speed=(0.95, 1.08), verb=0.25, align=True),
    "cheer": dict(tag="crowd_cheer", gain=-12, verb=0.30),
    "murmur": dict(tag="crowd_murmur", cut=(3.0, 4.4), gain=-19, verb=0.20),
    "sizzle": dict(tag="sizzle_pan", gain=-18, loop=True, verb=0.05),
    "page": dict(tag="page_turn", gain=-14, verb=0.08, align=True),
    "engine": dict(tag="engine_idle", gain=-18, loop=True),
    "slam_lid": dict(tag="book_drop_a", gain=-9, verb=0.20, align=True),
}
MUSIC_GAIN = {"dark": -8.5, "driving": -6.5, "warm": -8.0}   # dB, over film_sound.MUSIC_RMS
MUSIC_FADE = 1.2                # s a part comes in and goes out over (crossing the next)
# The narrator (your choice, 2026-12-09): his voice cleaned (film_sound.VOICE_EQ, VOICE_DYNAMICS: low cut, a gentle
# compressor) in the middle, the music and the room's sounds dipping under him (film_sound._ducking)
DUCK_MUSIC = -9.0               # dB the music dips while he speaks
DUCK_SOUNDS = -4.0              # dB the room's sounds dip while he speaks
VOICE_PAN = 0.7071              # his voice in both channels (the middle: as loud as a sound panned there)
QUIET_IN, QUIET_OUT = 0.10, 0.9 # s the music takes to be gone at a silence, and to come back after it


# --- recordings --------------------------------------------------------------------------------------------------------------
def gate(s):
    """A soft gate: where the sound's level (10 ms RMS, held 40 ms, smoothed) drops under GATE_DB it fades out, so the
    quiet hiss between and after its parts goes silent while the sound itself is untouched."""
    w = max(1, int(0.010 * SR))
    nb = int(np.ceil(s.size / w))
    p = np.pad(s.astype(np.float64), (0, nb * w - s.size))
    rms = np.sqrt(np.mean(p.reshape(nb, w) ** 2, axis=1))
    h = 4
    held = np.lib.stride_tricks.sliding_window_view(np.pad(rms, (h, h), mode="edge"), 2 * h + 1).max(axis=1)
    g = np.repeat(np.clip(held / 10 ** (GATE_DB / 20), 0, 1) ** 2, w)[:s.size]
    sm = max(1, int(0.015 * SR))
    return np.convolve(g, np.ones(sm) / sm, "same").astype(np.float32)


def spot(s):
    """A single sound at the standard level (its loudest tenth of a second at SPOT_RMS, peaks under SPOT_PEAK_MAX), its
    sharpest peaks rounded off, the hiss between its parts gated away."""
    w = SR // 10
    p = np.pad(s, (0, (-s.size) % w)) if s.size >= w else np.pad(s, (0, w - s.size))
    loudest = float(np.sqrt(np.mean(p.reshape(-1, w) ** 2, axis=1)).max())
    peak = float(np.abs(s).max()) if s.size else 0.0
    if loudest > 1e-7:
        s = s * min(FS.SPOT_RMS / loudest, FS.SPOT_PEAK_MAX / max(peak, 1e-9))
    s = FS.SPOT_CLIP * np.tanh(s / FS.SPOT_CLIP)
    return (s * gate(s)).astype(np.float32)


@lru_cache(maxsize=64)
def recording(tag: str) -> np.ndarray:
    """A recording from assets/sfx, cleaned (its hiss taken out), 48 kHz mono, not yet levelled."""
    files = [p for p in SFX.glob(f"{tag}.*") if p.suffix.lower() in (".mp3", ".wav", ".ogg", ".flac", ".m4a")]
    if not files:
        print(f"  (no recording for {tag!r}: silent)")
        return np.zeros(1, np.float32)
    raw = subprocess.run([FS.ffmpeg_exe(), "-v", "error", "-i", str(files[0]), "-af", CLEAN, "-f", "f32le", "-ac", "1",
                          "-ar", str(SR), "-"], capture_output=True, check=True, timeout=120).stdout
    return np.frombuffer(raw, np.float32).copy()


def cut(x, a=0.0, b=None, fin=0.004, fout=0.03):
    s = x[int(a * SR): None if b is None else int(b * SR)].copy()
    fi, fo = min(s.size // 2, int(fin * SR)), min(s.size // 2, int(fout * SR))
    if fi:
        s[:fi] *= np.linspace(0, 1, fi, dtype=np.float32)
    if fo:
        s[-fo:] *= np.linspace(1, 0, fo, dtype=np.float32)
    return s


def onset(s):
    """Seconds into a sound where it hits (its first sample over 30% of its peak): lined up with the moment."""
    k = np.flatnonzero(np.abs(s) > 0.3 * np.abs(s).max()) if s.size else np.array([])
    return k[0] / SR if k.size else 0.0


def speed(s, f):
    """Played f times faster (higher and shorter): another one from the same recording."""
    if abs(f - 1) < 1e-3:
        return s
    return np.interp(np.arange(0, s.size - 1, f), np.arange(s.size), s).astype(np.float32)


# --- made here ---------------------------------------------------------------------------------------------------------------
def _band(x, lo, hi):
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(x.size, 1 / SR)
    X[(f < lo) | (f > hi)] = 0
    return np.fft.irfft(X, x.size)


def _noise(n, seed):
    return np.random.default_rng(seed).normal(0, 1, n)


@lru_cache(maxsize=32)
def made(name: str) -> np.ndarray:
    """A sound made here (no recording to fetch or credit)."""
    if name == "pop":
        return FS._made("bubble_pop")
    if name == "whisper":    # the shadow's whisper: breath through teeth, three soft syllables and a hiss (no words)
        n = int(0.95 * SR)
        t = np.arange(n) / SR
        env = sum(a * np.exp(-((t - c) / 0.075) ** 2) for c, a in ((0.14, 0.8), (0.38, 1.0), (0.62, 0.7)))
        env += 0.55 * np.exp(-((t - 0.82) / 0.09) ** 2)
        hiss = _band(_noise(n, 11), 1800, 7500) * (1 + 0.3 * np.sin(2 * np.pi * 5 * t))
        breath = _band(_noise(n, 12), 350, 1200) * 0.35
        x = (hiss + breath) * env
    elif name == "rumble":   # it arriving: a low swell under everything
        n = int(1.7 * SR)
        t = np.arange(n) / SR
        env = np.sin(np.pi * np.clip(t / 1.7, 0, 1)) ** 2
        x = (np.sin(2 * np.pi * (46 - 6 * t / 1.7) * t) + 0.5 * np.sin(2 * np.pi * 92 * t) +
             0.6 * _band(_noise(n, 13), 20, 220)) * env
    elif name == "whine":    # the red thread: thin and taut, a slow wobble in it
        n = int(1.0 * SR)
        t = np.arange(n) / SR
        f = 1760 + 12 * np.sin(2 * np.pi * 6 * t)
        x = np.sin(2 * np.pi * np.cumsum(f) / SR) + 0.2 * np.sin(2 * np.pi * np.cumsum(2 * f) / SR)
        x = x * 0.5 + 0.05 * _band(_noise(n, 14), 1500, 4000)
    elif name == "snap":     # the thread breaking: a twang, a click, a whip of air
        n = int(0.40 * SR)
        t = np.arange(n) / SR
        f = 300 + 600 * np.exp(-t / 0.03)
        x = (np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.07) + _noise(n, 15) * np.exp(-t / 0.003) * 0.6 +
             _band(_noise(n, 16), 800, 5000) * np.exp(-t / 0.08) * 0.25)
    elif name == "crackle":  # it burning away: a low whoomp, then embers crackling, thinning out
        n = int(1.8 * SR)
        t = np.arange(n) / SR
        rng = np.random.default_rng(17)
        x = np.sin(2 * np.pi * 58 * t) * np.exp(-t / 0.25) * 0.9
        x += _band(_noise(n, 18), 300, 3000) * np.exp(-t / 0.6) * 0.25 * np.clip(t / 0.08, 0, 1)
        clicks = np.zeros(n)
        for _ in range(110):
            c = rng.uniform(0, 1.6) ** 1.6
            i = int(c * SR)
            if i < n - 200:
                clicks[i:i + 160] += rng.uniform(0.3, 1.0) * np.exp(-np.arange(160) / 25) * np.exp(-c / 0.9)
        x += _band(clicks * _noise(n, 19), 1500, 9000) * 0.9
    elif name == "error":    # the computer's error: two short low notes
        n = int(0.30 * SR)
        t = np.arange(n) / SR
        x = (np.sin(2 * np.pi * 330 * t) * (t < 0.13) + np.sin(2 * np.pi * 247 * t) * (t >= 0.13)) * np.exp(-((t % 0.13) / 0.12))
        x = np.tanh(1.5 * x) * np.clip(t / 0.004, 0, 1)
    elif name == "inhale":   # it arriving: a breath in, played backwards, over a low hum (the prompt's entrance sound)
        n = int(1.6 * SR)
        t = np.arange(n) / SR
        up = np.clip(t / 1.25, 0, 1) ** 2.6 * np.where(t < 1.27, 1.0, np.exp(-(t - 1.27) / 0.05))
        breath = _band(_noise(n, 31), 400, 4200) * (0.75 + 0.25 * np.sin(2 * np.pi * 9 * t)) * up
        hum = (np.sin(2 * np.pi * 47 * t) + 0.45 * np.sin(2 * np.pi * 94 * t)) * np.sin(np.pi * np.clip(t / 1.6, 0, 1)) ** 1.2
        x = 0.8 * breath + 0.75 * hum
    elif name == "swell":    # it swelling back to ten: a low rise that lands
        n = int(2.0 * SR)
        t = np.arange(n) / SR
        f = 38 + 34 * np.clip(t / 1.1, 0, 1) ** 2
        env = np.clip(t / 1.05, 0, 1) ** 1.6 * np.where(t < 1.1, 1.0, np.exp(-(t - 1.1) / 0.30))
        x = (np.sin(2 * np.pi * np.cumsum(f) / SR) + 0.4 * np.sin(4 * np.pi * np.cumsum(f) / SR)) * env
        x += _band(_noise(n, 32), 60, 400) * 0.5 * env
        hit = np.exp(-np.maximum(0, t - 1.1) / 0.16) * (t >= 1.1)
        x += np.sin(2 * np.pi * 52 * t) * hit * 1.1 + _band(_noise(n, 33), 40, 900) * hit * 0.35
    elif name == "break":    # a piece of it breaking off: a dry crack, then grains falling
        n = int(0.9 * SR)
        t = np.arange(n) / SR
        rng = np.random.default_rng(34)
        x = _band(_noise(n, 35), 700, 6500) * np.exp(-t / 0.018) * 1.2 + np.sin(2 * np.pi * 150 * t) * np.exp(-t / 0.05) * 0.6
        for _ in range(60):
            c = 0.04 + rng.uniform(0, 0.75) ** 1.4
            i = int(c * SR)
            if i < n - 120:
                x[i:i + 90] += rng.uniform(0.1, 0.45) * np.exp(-np.arange(90) / 14) * np.exp(-c / 0.35) * rng.normal(0, 1, 90)
        x = _band(x, 90, 9000)
    elif name == "falter":   # its eyes faltering: a signal dropping out
        n = int(0.70 * SR)
        t = np.arange(n) / SR
        on = np.zeros(n)
        for a, b in ((0.0, 0.10), (0.14, 0.19), (0.26, 0.40), (0.47, 0.50)):
            on[int(a * SR):int(b * SR)] = 1.0
        on = np.convolve(on, np.ones(60) / 60, "same")
        saw = 2 * ((t * 118) % 1.0) - 1
        x = _band(saw, 90, 3200) * on * np.exp(-t / 0.5) + _band(_noise(n, 36), 2500, 8000) * on * 0.18
    elif name == "ring":     # The Look: the ringing after everything stops
        n = int(4.2 * SR)
        t = np.arange(n) / SR
        env = np.clip(t / 0.12, 0, 1) * np.clip((4.2 - t) / 2.2, 0, 1)
        x = (np.sin(2 * np.pi * 3150 * t) + 0.6 * np.sin(2 * np.pi * 3162 * t) + 0.25 * np.sin(2 * np.pi * 6290 * t)) * env
    elif name == "shatter":  # it shattering like glass
        n = int(1.7 * SR)
        t = np.arange(n) / SR
        rng = np.random.default_rng(37)
        x = _band(_noise(n, 38), 2500, 12000) * np.exp(-t / 0.05) * 1.1
        for _ in range(70):
            c, f, d = rng.uniform(0, 0.9) ** 1.8, rng.uniform(1800, 8500), rng.uniform(0.03, 0.16)
            i = int(c * SR)
            m = min(n - i, int(0.6 * SR))
            x[i:i + m] += rng.uniform(0.1, 0.5) * np.exp(-c / 0.4) * np.sin(2 * np.pi * f * t[:m]) * np.exp(-t[:m] / d)
        x += np.sin(2 * np.pi * 90 * t) * np.exp(-t / 0.10) * 0.5
    elif name == "blink":    # a speck blinking out
        n = int(0.9 * SR)
        t = np.arange(n) / SR
        f = 900 * np.exp(-t / 0.30) + 60
        x = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.clip(t / 0.01, 0, 1) * np.exp(-np.maximum(0, t - 0.35) / 0.12)
        for c in (0.62, 0.80):
            i = int(c * SR)
            x[i:i + 900] += 0.5 * np.sin(2 * np.pi * 2300 * t[:900]) * np.exp(-t[:900] / 0.006)
    elif name == "shine":    # sunlight burning it away: a warm shimmer
        n = int(2.2 * SR)
        t = np.arange(n) / SR
        env = np.clip(t / 0.5, 0, 1) * np.clip((2.2 - t) / 1.2, 0, 1)
        x = sum(a * np.sin(2 * np.pi * f * t + p) * (0.7 + 0.3 * np.sin(2 * np.pi * v * t)) for a, f, p, v in (
            (0.5, 523, 0, 3.1), (0.5, 659, 1, 2.3), (0.4, 784, 2, 4.0), (0.25, 1568, 3, 5.2), (0.2, 2093, 4, 6.1))) * env
        x += _band(_noise(n, 39), 4000, 10000) * 0.06 * env
    elif name == "rewind":   # the cold open running back: tape whirring backwards, a chirp at each end
        n = int(1.3 * SR)
        t = np.arange(n) / SR
        f = 500 + 1900 * np.clip(t / 1.3, 0, 1) ** 1.5
        wob = 1 + 0.06 * np.sin(2 * np.pi * 27 * t)
        x = np.sin(2 * np.pi * np.cumsum(f * wob) / SR) * (0.5 + 0.5 * np.sign(np.sin(2 * np.pi * 19 * t))) * 0.5
        x += _band(_noise(n, 40), 900, 6000) * (0.4 + 0.35 * np.sin(2 * np.pi * 14 * t)) * 0.6
        x *= np.clip(t / 0.04, 0, 1) * np.clip((1.3 - t) / 0.05, 0, 1)
    elif name == "splash":   # water thrown on a face
        n = int(0.7 * SR)
        t = np.arange(n) / SR
        rng = np.random.default_rng(41)
        x = _band(_noise(n, 42), 500, 7000) * np.exp(-t / 0.09) * np.clip(t / 0.01, 0, 1)
        for _ in range(30):
            c = rng.uniform(0.05, 0.6)
            i = int(c * SR)
            m = min(n - i, 1600)
            f0 = rng.uniform(700, 2400)
            x[i:i + m] += rng.uniform(0.05, 0.22) * np.sin(2 * np.pi * (f0 + 900 * t[:m] / 0.03) * t[:m]) * np.exp(-t[:m] / 0.012)
    elif name == "chime":    # a sale's chime
        n = int(1.2 * SR)
        t = np.arange(n) / SR
        x = sum(a * np.sin(2 * np.pi * f * t) * np.exp(-t / d) for f, d, a in ((1046, 0.35, 1.0), (2093, 0.20, 0.4)))
        k = int(0.12 * SR)
        x[k:] += (np.sin(2 * np.pi * 1568 * t) * np.exp(-t / 0.35))[:n - k]
    elif name == "grab":     # a phone snatched up off the desk: two small plastic ticks
        n = int(0.14 * SR)
        t = np.arange(n) / SR
        x = _band(_noise(n, 23), 2000, 6000) * (np.exp(-t / 0.008) + 0.5 * np.exp(-np.maximum(0, t - 0.05) / 0.006) *
                                                (t >= 0.05))
    elif name == "lights":   # the hook's light snapping on: a switch's clack, a low hit, a strip light's buzz catching
        n = int(0.9 * SR)
        t = np.arange(n) / SR
        clack = _band(_noise(n, 35), 1500, 6000) * np.exp(-t / 0.012)
        hit = np.sin(2 * np.pi * 50 * t) * np.exp(-t / 0.22) + 0.6 * _band(_noise(n, 36), 40, 600) * np.exp(-t / 0.06)
        buzz = np.sign(np.sin(2 * np.pi * 100 * t)) * np.exp(-t / 0.35) * (0.6 + 0.4 * (np.sin(2 * np.pi * 14 * t) > 0))
        x = 0.9 * clack + 1.1 * hit + 0.12 * _band(buzz, 100, 3000)
    else:
        return np.zeros(1, np.float32)
    x = np.asarray(x, np.float64)
    return (x / max(float(np.abs(x).max()), 1e-9) * 0.5).astype(np.float32)


@lru_cache(maxsize=64)
def _base(kind: str, pick: int = 0) -> np.ndarray:
    """A kind's sound at the standard level (pick: which of its recordings, when it has several)."""
    spec = KINDS[kind]
    s = made(spec["made"]) if "made" in spec else recording(spec["tags"][pick % len(spec["tags"])] if "tags" in spec
                                                            else spec["tag"])
    if spec.get("cut"):
        s = cut(s, *spec["cut"])
    return spot(s)


# --- the room ------------------------------------------------------------------------------------------------------------------
@lru_cache(maxsize=16)
def room_ir(room: str, seed: int) -> np.ndarray:
    """A room's echo (the test clip's: a few early reflections, then noise dying away over rt seconds)."""
    rt, pre = ROOMS.get(room, ROOMS["room"])
    n = int((rt + pre) * SR)
    r = np.random.default_rng(seed)
    t = np.arange(n) / SR
    ir = np.convolve(r.normal(0, 1, n), np.ones(3) / 3, "same") * np.exp(-6.91 * t / rt)
    if room == "inner":   # (darker: its highs gone)
        ir = _band(ir, 20, 3500)
    ir[:int(pre * SR)] = 0
    for d, g in ((0.006, 0.7), (0.011, 0.5), (0.019, 0.4), (0.029, 0.3), (0.043, 0.22)):
        if int(d * SR) < n:
            ir[int(d * SR)] += g * 3
    return (ir / np.sqrt(np.sum(ir ** 2))).astype(np.float32)


def _conv(x, h):
    size = 1 << int(np.ceil(np.log2(x.size + h.size)))
    return np.fft.irfft(np.fft.rfft(x, size) * np.fft.rfft(h, size), size)[:x.size].astype(np.float32)


# --- the music (your choice, 2026-12-02) -----------------------------------------------------------------------------------------
@lru_cache(maxsize=6)
def _music(file: str) -> np.ndarray:
    """A track (assets/music/<file>) as 48 kHz stereo float32, its loud passages brought to film_sound.MUSIC_RMS."""
    raw = subprocess.run([FS.ffmpeg_exe(), "-v", "error", "-i", str(FS.MUSIC_DIR / file), "-f", "f32le", "-ac", "2", "-ar",
                          str(SR), "-"], capture_output=True, check=True, timeout=300).stdout
    x = np.frombuffer(raw, np.float32).reshape(-1, 2).copy()
    return x * (FS.MUSIC_RMS / max(_loud(x), 1e-5))


def _loud(x: np.ndarray) -> float:
    """How loud a stretch of music's louder half is (RMS)."""
    w = SR // 10
    mono = x.mean(axis=1)
    rms = np.sqrt(np.mean(mono[:mono.size // w * w].reshape(-1, w) ** 2, axis=1)) if mono.size >= w else np.zeros(1)
    loud = rms[rms >= np.percentile(rms, 50)]
    return float(np.sqrt(np.mean(loud ** 2))) if loud.size else 0.0


def _up_to_level(x: np.ndarray) -> int:
    """Where a stretch of music first comes near its level (half its louder half's RMS, in its first 12 s), in samples."""
    w = SR // 20
    head = x[:min(len(x), 12 * SR)].mean(axis=1)
    if head.size < w:
        return 0
    rms = np.sqrt(np.mean(head[:head.size // w * w].reshape(-1, w) ** 2, axis=1))
    up = np.flatnonzero(rms >= 0.5 * _loud(x[:30 * SR]))
    return int(up[0] * w) if up.size else 0


def score(parts: list[dict], silences: list[tuple], seconds: float) -> np.ndarray:
    """The music under a film: each part {"file" (a track of assets/music), "mood" (MUSIC_GAIN), "start", "end" (s of the
    film), "from" (s into the track), "gain" (dB more), "rise" (dB it climbs over the part), "hard" (in at once, not
    fading)}, fading into the next; gone in
    the silences [(from, to)]: at once, and back slowly. (n, 2) float32."""
    n = int(seconds * SR)
    out = np.zeros((n, 2), np.float32)
    for p in parts:
        a = max(0.0, float(p["start"]) - (0.0 if p.get("hard") else MUSIC_FADE / 2))
        b = min(seconds, float(p["end"]) + MUSIC_FADE / 2)
        i, m = int(a * SR), int((b - a) * SR)
        if m < SR // 2:
            continue
        x = _music(p["file"])[int(float(p.get("from") or 0.0) * SR):]
        if p.get("hard"):   # (in at once: never on a track's own quiet lead-in)
            x = x[_up_to_level(x):]
        while len(x) < m:   # (a track shorter than its part: again from its start)
            x = np.concatenate([x, _music(p["file"])])
        x = x[:m] * (FS.MUSIC_RMS / max(_loud(x[:m]), 1e-5))   # (this stretch of it: a track's quiet passage isn't lost)
        fade = min(m // 2, int(MUSIC_FADE * SR))
        ramp = np.linspace(0, 1, fade, dtype=np.float32)[:, None] ** 1.5
        if p.get("hard"):   # (in at once: the hook's light coming on)
            k = min(fade, int(0.02 * SR))
            x[:k] *= np.linspace(0, 1, k, dtype=np.float32)[:, None]
        else:
            x[:fade] *= ramp
        x[-fade:] *= ramp[::-1]
        g = MUSIC_GAIN.get(p.get("mood"), -5.0) + float(p.get("gain") or 0.0) + float(p.get("rise") or 0.0) * np.linspace(
            -0.5, 0.5, m, dtype=np.float32)
        out[i:i + m] += x * (10 ** (g / 20)).astype(np.float32)[:, None] if np.ndim(g) else x * 10 ** (g / 20)
    gate_ = np.ones(n, np.float32)
    t = np.arange(n, dtype=np.float32) / SR
    for a, b in silences:
        gate_ *= 1 - np.clip((t - float(a)) / QUIET_IN, 0, 1) * np.clip((float(b) + QUIET_OUT - t) / QUIET_OUT, 0, 1)
    return out * gate_[:, None]


# --- the mix -------------------------------------------------------------------------------------------------------------------
def mix(events, seconds: float, seed: int = 1, music: np.ndarray | None = None,
        voice: list[dict] | None = None) -> np.ndarray:
    """Every event's sound at its moment, panned, some of it into its room, over the music (score()), and the narrator's
    lines (voice: [{"wav", "at"}]) over both, which dip under him; (n, 2) float32, `seconds` long."""
    n = int(seconds * SR)
    L, Rt = np.zeros(n + SR, np.float32), np.zeros(n + SR, np.float32)
    sends: dict = {}
    rng = np.random.default_rng(seed)
    for at, kind, pan, dur, room in sorted(events, key=lambda e: e[0]):
        spec = KINDS.get(kind)
        if not spec:
            continue
        s = _base(kind, int(rng.integers(0, 8)) if "tags" in spec else 0)
        if s.size < 2:
            continue
        if dur and spec.get("loop"):
            s = FS._fit(s, float(dur))
            ramp = min(s.size // 3, int(0.08 * SR))
            s[:ramp] *= np.linspace(0, 1, ramp, dtype=np.float32)
        elif dur and s.size > int(dur * SR):
            s = cut(s, 0.0, float(dur), fout=0.06)
        if spec.get("speed"):
            s = speed(s, float(rng.uniform(*spec["speed"])))
        at = float(at) - (onset(s) if spec.get("align") else 0.0)
        i = max(0, int(at * SR))
        if i >= n:
            continue
        s = s[:n + SR - i] * 10 ** ((spec["gain"] + float(rng.uniform(-0.8, 0.8))) / 20)
        a = (float(np.clip(pan, -0.85, 0.85)) + 1) * math.pi / 4
        L[i:i + s.size] += s * math.cos(a)
        Rt[i:i + s.size] += s * math.sin(a)
        if spec.get("verb"):
            send = sends.setdefault(room or "room", np.zeros(n + SR, np.float32))
            send[i:i + s.size] += s * spec["verb"]
    for room, send in sends.items():   # (two different tails, left and right: a room, not a point)
        L += _conv(send, room_ir(room, 21)) * 10 ** (VERB_DB / 20)
        Rt += _conv(send, room_ir(room, 22)) * 10 ** (VERB_DB / 20)
    out = np.stack([L[:n], Rt[:n]], 1)
    dry = wet = None
    if voice:
        dry, wet = FS.voice_track(voice, n)
        out *= FS._ducking(dry, DUCK_SOUNDS)[:, None]
    if music is not None:
        m = min(n, len(music))
        out[:m] += music[:m] * (FS._ducking(dry, DUCK_MUSIC)[:m, None] if dry is not None else 1.0)
    if dry is not None:
        out += ((dry + wet) * VOICE_PAN)[:, None]
    fade = min(n, int(0.8 * SR))   # (the film ends softly)
    out[n - fade:] *= np.linspace(1, 0, fade, dtype=np.float32)[:, None]
    return out


def _measure(ff, src, chain) -> float:
    """The integrated loudness (LUFS) of the mix through the filter chain, as ffmpeg's loudnorm hears it."""
    probe = subprocess.run([ff, "-hide_banner", *src, "-af", f"{chain},loudnorm=print_format=json" if chain else
                            "loudnorm=print_format=json", "-f", "null", "-"], capture_output=True, text=True,
                           timeout=600).stderr
    try:
        value = float(json.loads(probe[probe.rfind("{"):probe.rfind("}") + 1])["input_i"])
    except (ValueError, KeyError):
        return FS.LUFS_TARGET
    return value if math.isfinite(value) else FS.LUFS_TARGET


def master(samples: np.ndarray, video: Path, dest: Path) -> Path:
    """The sound under the picture: a gain to the target loudness, a limiter for the true peaks, AAC; the picture copied
    as it is. The gain is set from the mix, then corrected by what's left after the limiter (it shaves the loudest
    moments, and the first demo came out 1.2 LU under the target, 2026-12-01). The limiter works at four times the rate
    and the finished sound's true peak is measured: the first Short's alarm came out of the AAC at +1.8 dB, 3.3 over the
    limit, so it's limited lower and encoded again until it fits (2026-12-02)."""
    ff = FS.ffmpeg_exe()

    def chain(g, under=1.0):
        limit = 10 ** ((FS.TRUE_PEAK - under) / 20)
        return (f"volume={g:.2f}dB,aresample={4 * SR},alimiter=limit={limit:.4f}:attack=5:release=80:level=false,"
                f"aresample={SR}")

    with tempfile.TemporaryDirectory() as tmp:
        raw = Path(tmp) / "mix.f32"
        samples.astype(np.float32).tofile(raw)
        src = ["-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", str(raw)]
        gain = max(-20.0, min(14.0, FS.LUFS_TARGET - _measure(ff, src, "")))
        under, sound = 1.0, Path(tmp) / "sound.m4a"
        for _ in range(8):   # (a little lower each time: how far the AAC goes over isn't in step with the limit)
            for _again in range(3):
                miss = FS.LUFS_TARGET - _measure(ff, src, chain(gain, under))
                if abs(miss) < 0.15:
                    break
                gain = max(-20.0, min(20.0, gain + max(-3.0, min(3.0, miss))))
            subprocess.run([ff, "-y", "-v", "error", *src, "-af", chain(gain, under), "-c:a", "aac", "-b:a", "192k",
                            str(sound)], check=True, timeout=600)
            over = peak(sound) - FS.TRUE_PEAK
            if over <= 0.0:
                break
            under += min(0.6, over + 0.1)
        subprocess.run([ff, "-y", "-v", "error", "-i", str(video), "-i", str(sound), "-map", "0:v", "-map", "1:a", "-c",
                        "copy", "-shortest", "-movflags", "+faststart", str(dest)], check=True, timeout=600)
    return dest


def peak(path: Path) -> float:
    """A finished sound's true peak (dBTP), as ffmpeg's ebur128 measures it."""
    meas = subprocess.run([FS.ffmpeg_exe(), "-hide_banner", "-nostats", "-i", str(path), "-af", "ebur128=peak=true", "-f",
                           "null", "-"], capture_output=True, text=True, timeout=600).stderr
    found = meas[meas.rfind("True peak:"):].split("Peak:")
    try:
        return float(found[1].split()[0])
    except (IndexError, ValueError):
        return FS.TRUE_PEAK


def loudness(path: Path) -> str:
    """The finished film's loudness and true peak, as ffmpeg's ebur128 measures them (a check)."""
    meas = subprocess.run([FS.ffmpeg_exe(), "-hide_banner", "-i", str(path), "-af", "ebur128=peak=true", "-f", "null",
                           "-"], capture_output=True, text=True, timeout=600).stderr
    return " ".join(meas[meas.rfind("Summary:"):].split())[:300]
