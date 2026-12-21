"""
What every video shares: a working ffmpeg and the music library.

  ffmpeg_exe()     the ffmpeg that comes with imageio-ffmpeg
  pick_music()     a track from assets/music/ (of its mood, if there is one), or None if there are none
  music_credit()   the credit line a track's licence asks for in the description

Kevin MacLeod's tracks are CC BY 4.0 and in YouTube's Content ID: every Short that uses one must carry its credit
line (tools/make/make_short.py puts it there, tools/make/checks.py looks for it).
"""

import random
from pathlib import Path

import yaml

from common import ASSETS_DIR

MUSIC_DIR = ASSETS_DIR / "music"
MUSIC_EXTS = {".mp3", ".m4a", ".aac", ".wav", ".ogg"}


def ffmpeg_exe() -> str:
    import imageio_ffmpeg  # (here, not at the top: the cloud posts what's finished and doesn't install it)

    return imageio_ffmpeg.get_ffmpeg_exe()


# --- music ----------------------------------------------------------------

def _music_notes() -> dict:
    notes_file = MUSIC_DIR / "tracks.yaml"
    if not notes_file.exists():
        return {}
    with open(notes_file, encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def music_tracks() -> list[Path]:
    return sorted(p for p in MUSIC_DIR.glob("*") if p.suffix.lower() in MUSIC_EXTS) if MUSIC_DIR.exists() else []


def pick_music(mood: str | None = None) -> Path | None:
    """A random track, from the given mood if the library has one."""
    tracks = music_tracks()
    notes = _music_notes()
    matching = [p for p in tracks if mood and (notes.get(p.name) or {}).get("mood") == mood]
    pool = matching or tracks
    return random.choice(pool) if pool else None


def music_credit(name: str | None) -> str | None:
    """The credit line a track's licence asks for (assets/music/tracks.yaml), or None if it needs none."""
    if not name:
        return None
    return (_music_notes().get(name) or {}).get("credit")
