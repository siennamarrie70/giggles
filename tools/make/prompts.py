"""
Your own words, kept word for word, encrypted in prompts/*.enc because this repository is public (your choice,
2026-11-03):
  looks     your 17 animation looks for the "What if...?" Shorts (2026-12-18): each look's description, how it
            moves, what it must never do and how to ask for it, plus your lines that stop it looking AI-made.
            The looks in motion/ are built from it; the public look cards (config/looks.yaml) are in Claude's
            own words. Your example GIFs stay on this laptop only, in references/looks/ (never in git).
The key is PROMPTS_KEY, in .env (this laptop only: nothing in the cloud needs it). It's only ever read into memory,
never written out or logged. (The earlier sealed prompts, One Habit Away's and the film writer's, are in git's history: tag
v12-onehabit-film-writer-tag.)

Encrypted the same way as the shelf's files (tools/post/shelf.py: AES-256 with openssl). Without the key it can't be read:
load() raises NoPromptKey.

  load("looks")         the text
  look("blue grid")     one look's part of it, and your lines for all of them
  seal(name, path)      encrypts a new version (with the key in .env)

Usage:
    python tools/make/prompts.py --seal looks references/looks/descriptions.txt   # after you change it
    python tools/make/prompts.py --check                                  # it can be read (size, never the text)
    python tools/make/prompts.py --look "blue grid"                       # shown on this screen only
"""

import argparse
import hashlib
import os
import re
import subprocess
import sys
from functools import lru_cache
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # tools/: common.py there finds the rest

from common import ROOT, env, program  # noqa: E402
from shelf import CIPHER, MIN_KEY  # noqa: E402

PROMPTS_DIR = ROOT / "prompts"
NAMES = ("looks",)


class NoPromptKey(RuntimeError):
    """PROMPTS_KEY is missing or wrong: what needs the prompt stops and says so."""


def _openssl() -> str:
    exe = program("openssl")
    if not exe:
        raise NoPromptKey("openssl isn't installed here, so the prompts can't be read")
    return exe


def _key() -> dict:
    key = env("PROMPTS_KEY") or ""
    if len(key) < MIN_KEY:
        raise NoPromptKey(f"PROMPTS_KEY isn't set ({MIN_KEY}+ characters, in .env), so the prompts can't be read")
    return {**os.environ, "PROMPTS_KEY": key}


@lru_cache(maxsize=4)
def load(name: str) -> str:
    """The prompt's text, decrypted into memory."""
    if name not in NAMES:
        raise ValueError(f"no prompt called {name!r}")
    path = PROMPTS_DIR / f"{name}.txt.enc"
    if not path.exists():
        raise NoPromptKey(f"{path.name} isn't in the prompts folder")
    done = subprocess.run([_openssl(), "enc", *CIPHER, "-d", "-in", str(path), "-pass", "env:PROMPTS_KEY"], env=_key(),
                          capture_output=True, timeout=60)
    if done.returncode:
        raise NoPromptKey("PROMPTS_KEY doesn't open the prompts (the wrong key?)")
    return done.stdout.decode("utf-8").replace("\r\n", "\n")


def look(name: str) -> str:
    """What you wrote about one look, word for word, then your lines that count for every look."""
    *looks, bonus = re.split(r"(?m)^(?=\d+\.+ |## )", load("looks"))
    want = re.sub(r"[^a-z]+", " ", name.lower()).strip()
    found = [part for part in looks if want in re.sub(r"[^a-z]+", " ", part.partition("\n")[0].lower())]
    if not found:
        raise ValueError(f"no look called {name!r}: " + ", ".join(p.partition("\n")[0].partition(": ")[2] for p in looks if p.strip()))
    return f"{found[0].strip()}\n\n{bonus.strip()}"


def seal(name: str, source: Path) -> Path:
    """Encrypts a prompt into prompts/<name>.txt.enc."""
    if name not in NAMES:
        raise ValueError(f"no prompt called {name!r}")
    PROMPTS_DIR.mkdir(exist_ok=True)
    dest = PROMPTS_DIR / f"{name}.txt.enc"
    subprocess.run([_openssl(), "enc", *CIPHER, "-e", "-in", str(source), "-out", str(dest), "-pass", "env:PROMPTS_KEY"],
                   env=_key(), check=True, capture_output=True, timeout=60)
    load.cache_clear()
    return dest


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.strip().splitlines()[0])
    parser.add_argument("--seal", nargs=2, metavar=("NAME", "FILE"))
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--look", metavar="NAME")
    args = parser.parse_args()
    try:
        if args.look:
            print(look(args.look))
            return 0
        if args.seal:
            print(f"Wrote {seal(args.seal[0], Path(args.seal[1]))}")
        for name in NAMES:
            text = load(name)
            print(f"{name}: {len(text)} characters, sha1 {hashlib.sha1(text.strip().encode('utf-8')).hexdigest()[:12]}")
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
