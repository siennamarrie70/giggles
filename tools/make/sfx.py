"""
Sound effects: the three CC0 whooshes in assets/sfx (decoded once into .tmp/sfx), and everything else made here in code,
so there's nothing to license. tools/make/edit.py puts one under each moment a look names in
config/looks.yaml (`sound`):

  impact   a deep hit: a big number lands, something is torn apart     thud     a soft, heavy landing
  pop      something springs up                                        ding     a small bell: an answer, an arrival
  click    a card or a part snaps into place                           tick     a small label
  draw     a pen or a route drawing itself                             scan     a scan line passing
  shimmer  letters or lights coming on                                 hum      a low swell: heat, rest
  crack    stone or ice splitting                                      riser    noise that rises into a reveal

sound(kind) gives its samples (48 kHz mono, -1 to 1) and the moment in it (seconds) that belongs on the beat.

Usage:
    python tools/make/sfx.py --out .tmp/sfx   # writes each one as a WAV to listen to
"""

import argparse
import subprocess
import sys
import wave
from functools import lru_cache
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # tools/: common.py there finds the rest

from common import ASSETS_DIR, tmp_path  # noqa: E402

SAMPLE_RATE = 24_000   # v5's
RATE = 48_000          # a what-if Short's
SFX_DIR = ASSETS_DIR / "sfx"
KINDS = ("impact", "thud", "pop", "ding", "click", "tick", "draw", "scan", "shimmer", "hum", "crack", "riser", "whoosh")


@lru_cache(maxsize=2)
def whooshes(rate: int = SAMPLE_RATE) -> tuple:
    import numpy as np

    import media

    out = []
    for src in sorted(SFX_DIR.glob("whoosh*.mp3")):
        dest = tmp_path("sfx", f"{src.stem}{'' if rate == SAMPLE_RATE else f' {rate}'}.wav")
        if not dest.exists():
            subprocess.run([media.ffmpeg_exe(), "-y", "-hide_banner", "-loglevel", "error", "-i", str(src),
                            "-ac", "1", "-ar", str(rate), str(dest)], check=True, timeout=60)
        with wave.open(str(dest), "rb") as w:
            out.append(np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768)
    return tuple(out)


@lru_cache(maxsize=2)
def impact(rate: int = SAMPLE_RATE):
    """A deep cinematic hit: a falling sine thump, a little noise for the attack, a long soft tail."""
    import numpy as np

    n = int(1.4 * rate)
    t = np.arange(n) / rate
    freq = 38 + 52 * np.exp(-t * 9)  # 90 Hz falling to 38 Hz
    body = np.sin(2 * np.pi * np.cumsum(freq) / rate) * np.exp(-t * 3.2)
    rng = np.random.default_rng(7)
    noise = rng.standard_normal(n) * np.exp(-t * 38)
    wide = 6 * rate // SAMPLE_RATE
    noise = np.convolve(noise, np.ones(wide) / wide, mode="same")  # take the hiss off
    sub = np.sin(2 * np.pi * 32 * t) * np.exp(-t * 2.2) * 0.5
    out = body * 0.9 + noise * 0.35 + sub
    return (out / np.abs(out).max() * 0.9).astype(np.float32)


@lru_cache(maxsize=2)
def riser(rate: int = SAMPLE_RATE):
    """Noise that swells and rises in pitch over about a second and a half, cut off at the top."""
    import numpy as np

    if rate != SAMPLE_RATE:  # (the same sound: made at another rate, its noise would be another, all hiss)
        made = riser()
        return np.interp(np.arange(int(1.5 * rate)) / rate, np.arange(len(made)) / SAMPLE_RATE, made).astype(np.float32)
    n = int(1.5 * rate)
    t = np.arange(n) / rate
    rng = np.random.default_rng(11)
    noise = rng.standard_normal(n)
    out = np.zeros(n)
    state, prev = 0.0, 0.0
    for i in range(n):  # a one-pole low-pass that opens up as it rises
        a = 0.02 + 0.5 * (t[i] / t[-1]) ** 2
        state += a * (noise[i] - state)
        out[i] = state - prev * 0.6
        prev = state
    tone = np.sin(2 * np.pi * np.cumsum(220 + 660 * (t / t[-1]) ** 2) / rate) * 0.25
    env = (t / t[-1]) ** 2.2
    out = (out / np.abs(out).max() + tone) * env
    return (out / np.abs(out).max() * 0.8).astype(np.float32)


# --- the small ones -------------------------------------------------------------------------

def _time(seconds: float):
    import numpy as np

    return np.arange(int(seconds * RATE)) / RATE


def _noise(seconds: float, low: float, high: float, seed: int):
    """Noise with only the pitches between low and high Hz, its edges soft."""
    import numpy as np

    n = int(seconds * RATE)
    spectrum = np.fft.rfft(np.random.default_rng(seed).standard_normal(n))
    f = np.fft.rfftfreq(n, 1 / RATE)
    spectrum *= 1 / (1 + (low / np.maximum(f, 1)) ** 4) / (1 + (f / high) ** 4)
    out = np.fft.irfft(spectrum, n)
    return out / np.abs(out).max()


def _sweep(f, t):
    """A sine whose pitch follows f (Hz, one value per sample)."""
    import numpy as np

    return np.sin(2 * np.pi * np.cumsum(f * np.ones_like(t)) / RATE)


def _pop():
    import numpy as np

    t = _time(0.16)
    return _sweep(260 + 620 * (1 - np.exp(-t * 60)), t) * np.exp(-t * 34), 0.0


def _tick():
    import numpy as np

    t = _time(0.06)
    return np.sin(2 * np.pi * 2100 * t) * np.exp(-t * 170) + 0.35 * _noise(0.06, 2500, 7000, 3) * np.exp(-t * 320), 0.0


def _click():
    import numpy as np

    t = _time(0.12)
    late = np.maximum(t - 0.035, 0)
    first = (np.sin(2 * np.pi * 900 * t) + 0.5 * _noise(0.12, 1200, 5000, 5)) * np.exp(-t * 150)
    second = (np.sin(2 * np.pi * 1500 * late) + 0.4 * _noise(0.12, 1800, 6000, 6)) * np.exp(-late * 190) * (t >= 0.035)
    return 0.7 * first + second, 0.035


def _thud():
    import numpy as np

    t = _time(0.5)
    body = _sweep(62 + 88 * np.exp(-t * 26), t) * np.exp(-t * 11)
    return body + 0.4 * _noise(0.5, 120, 900, 9) * np.exp(-t * 45), 0.0


def _ding():
    import numpy as np

    t = _time(1.2)
    parts = ((1174.7, 1.0, 4.2), (2349.3, 0.45, 6.5), (3247.0, 0.22, 9.0), (4700.0, 0.12, 13.0))
    return sum(a * np.sin(2 * np.pi * f * t) * np.exp(-t * d) for f, a, d in parts) * np.minimum(t / 0.002, 1), 0.0


def _draw():
    import numpy as np

    t = _time(0.7)
    strokes = 0.62 + 0.38 * np.abs(np.sin(2 * np.pi * 5.2 * t + 0.4))
    return _noise(0.7, 1500, 5200, 13) * strokes * np.minimum(t / 0.05, 1) * np.minimum((0.7 - t) / 0.25, 1), 0.02


def _scan():
    import numpy as np

    t = _time(0.75)
    tone = _sweep(420 + 900 * (t / 0.75) ** 1.4, t) + 0.35 * _sweep(840 + 1800 * (t / 0.75) ** 1.4, t)
    return tone * (0.75 + 0.25 * np.sin(2 * np.pi * 26 * t)) * np.sin(np.pi * np.minimum(t / 0.75, 1)) ** 1.2, 0.12


def _shimmer():
    import numpy as np

    t = _time(1.1)
    out = np.zeros_like(t)
    for k, f in enumerate((1568.0, 2093.0, 2637.0, 3136.0, 4186.0)):  # a rising chord of small bells
        late = t - 0.07 * k
        out += np.sin(2 * np.pi * f * late) * np.exp(-np.maximum(late, 0) * 5.5) * np.clip(late / 0.006, 0, 1) / (1 + 0.35 * k)
    return out, 0.0


def _hum():
    import numpy as np

    t = _time(1.4)
    tone = np.sin(2 * np.pi * 82.4 * t) + 0.6 * np.sin(2 * np.pi * 123.6 * t) + 0.35 * np.sin(2 * np.pi * 164.8 * t)
    return tone * np.sin(np.pi * t / 1.4) ** 1.5, 0.35


def _crack():
    import numpy as np

    t = _time(0.6)
    out = 0.5 * _sweep(70 + 80 * np.exp(-t * 20), t) * np.exp(-t * 9)
    for at, size, seed in ((0.0, 1.0, 21), (0.045, 0.5, 22), (0.08, 0.75, 23), (0.15, 0.35, 24), (0.21, 0.2, 25)):
        late = t - at
        out += np.where(late >= 0, size * np.roll(_noise(0.6, 500, 6500, seed), int(at * RATE)) * np.exp(-np.maximum(late, 0) * 55), 0)
    return out, 0.0


@lru_cache(maxsize=None)
def sound(kind: str, take: int = 0):
    """A sound's samples at 48 kHz and the moment in it (seconds) that lands on the beat: its loudest moment for a
    whoosh, its end for a riser, its start for most. `take`: which of the whooshes."""
    import numpy as np

    if kind == "whoosh":
        made = whooshes(RATE)[take % len(whooshes(RATE))]
        size = RATE // 50
        level = np.convolve(made ** 2, np.ones(size) / size, mode="same")
        return made, float(np.argmax(level)) / RATE
    if kind == "riser":
        return riser(RATE), len(riser(RATE)) / RATE
    made, at = (impact(RATE).copy(), 0.0) if kind == "impact" else {"pop": _pop, "tick": _tick, "click": _click, "thud": _thud, "ding": _ding, "draw": _draw, "scan": _scan,
                "shimmer": _shimmer, "hum": _hum, "crack": _crack}[kind]()
    tail = min(len(made) // 3, RATE // 20)  # (ends at nothing, so it never clicks)
    made[-tail:] *= np.linspace(1, 0, tail)
    return (made / np.abs(made).max() * 0.9).astype(np.float32), at


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.strip().splitlines()[0])
    parser.add_argument("--out", default=str(tmp_path("sfx", "x").parent))
    args = parser.parse_args()
    import numpy as np

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    for name in KINDS:
        made, at = sound(name)
        with wave.open(str(out / f"{name}.wav"), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(RATE)
            w.writeframes((np.clip(made, -1, 1) * 32767).astype(np.int16).tobytes())
        print(f"Wrote {out / name}.wav ({len(made) / RATE:.2f} s, on the beat at {at:.2f} s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
