"""
Shared paths and settings for every tool.

Loads .env once, points TMP_DIR somewhere writable (.tmp/ locally, /tmp on Vercel,
where the project folder is read-only) and reads (and edits, comments kept) the YAML files in config/.

redact() hides secrets in text before it's shown, saved, printed or sent: a failed web request's
error names its whole address, and some services take their key in it (Instagram's access_token,
Pixabay's key, Telegram's bot token), so one network error put a token into the dashboard, the
database, a Telegram message and the cloud run's log, which is public on GitHub (found 2026-10-27).
"""

import os
import re
import shutil
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

import yaml
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
TOOLS_DIR = ROOT / "tools"
CONFIG_DIR = ROOT / "config"
ASSETS_DIR = ROOT / "assets"

PROGRAMS = {"gh": (r"C:\Program Files\GitHub CLI\gh.exe",),
            "openssl": (r"C:\Program Files\Git\mingw64\bin\openssl.exe", r"C:\Program Files\Git\usr\bin\openssl.exe")}

ON_VERCEL = bool(os.getenv("VERCEL"))
TMP_DIR = Path(tempfile.gettempdir()) / "ezzy" if ON_VERCEL else ROOT / ".tmp"

# The tools are plain modules in three folders: tools/ (shared), tools/make (making a Short, on the laptop) and tools/post
# (storing and posting them, in the cloud). Whoever imports this file can import them all.
for _folder in (TOOLS_DIR / "make", TOOLS_DIR / "post", TOOLS_DIR):
    if str(_folder) not in sys.path:
        sys.path.insert(0, str(_folder))

load_dotenv(ROOT / ".env")

# Titles and messages contain emoji; don't crash when a Windows console can't show them.
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(errors="replace")


def env(name: str, default: str | None = None, required: bool = False) -> str | None:
    """Read an environment variable, failing with a clear message if it's required."""
    value = os.getenv(name) or default
    if required and not value:
        where = "the Vercel project's Environment Variables" if ON_VERCEL else ".env"
        raise RuntimeError(f"{name} is not set. Add it to {where}.")
    return value


def utcnow() -> datetime:
    """The time now (UTC). The posting code asks only here, as common.utcnow(), so the test suite can play a week in a
    second."""
    return datetime.now(timezone.utc)


def wait(seconds: float) -> None:
    """Sleeps (as common.wait(), for the same reason)."""
    if seconds > 0:
        time.sleep(seconds)


def program(name: str) -> str | None:
    """Where a command-line tool is: on the PATH, or where Windows installs it (VS Code may have an older PATH). None: nowhere."""
    return shutil.which(name) or next((p for p in PROGRAMS.get(name, ()) if Path(p).exists()), None)


def is_true(name: str) -> bool:
    return (os.getenv(name) or "").strip().lower() in {"1", "true", "yes", "on"}


SECRET_NAMES = re.compile(r"KEY|TOKEN|SECRET|PASSWORD|DATABASE_URL|POSTGRES_URL", re.I)
SECRET_PARAMS = re.compile(r"(?i)([?&](?:access_token|input_token|fb_exchange_token|client_secret|refresh_token|key|"
                           r"token|upload_id)=)[^&\s'\"<>]+")
BOT_PATH = re.compile(r"/bot\d+:[A-Za-z0-9_-]+")
_made_secrets: set[str] = set()  # secrets made while running (keep_secret)


def keep_secret(value: str) -> None:
    """A secret made while running, not kept in the environment (YouTube's hourly access token): redact() hides it
    too, and so do GitHub's run logs (public for a public repository)."""
    if value and len(value) >= 8 and value not in _made_secrets:
        _made_secrets.add(value)
        if os.getenv("GITHUB_ACTIONS") == "true":
            print(f"::add-mask::{value}", flush=True)


def _hide_database_parts() -> None:
    """The database address's own parts (its password, user and host) hidden like secrets too: redact() hides the whole
    address, but an error from the database names its host and user without it (2026-11-19 audit)."""
    from urllib.parse import urlsplit

    for name in ("DATABASE_URL", "POSTGRES_URL", "NEON_DATABASE_URL"):
        try:
            parts = urlsplit(os.getenv(name) or "")
            for part in (parts.password, parts.username, parts.hostname):
                keep_secret(part or "")
        except ValueError:  # (not an address: redact() still hides it whole)
            continue


_hide_database_parts()


def redact(text, addresses: bool = True) -> str:
    """The text with every secret hidden: the value of each key, token, secret, password and database address in the
    environment (.env, or GitHub's and Vercel's settings), each secret made while running (keep_secret) and, with
    `addresses`, any token or key in a web address and a Telegram bot's (for one not kept in the environment, like a
    token just made while connecting Instagram)."""
    text = str(text)
    for name, value in os.environ.items():
        if value and len(value) >= 8 and SECRET_NAMES.search(name) and value in text:
            text = text.replace(value, "[hidden]")
    for value in list(_made_secrets):
        if value in text:
            text = text.replace(value, "[hidden]")
    return BOT_PATH.sub("/bot[hidden]", SECRET_PARAMS.sub(r"\1[hidden]", text)) if addresses else text


def hide_secrets_in_crashes() -> None:
    """A crash's report (Python's own, for the program or one of its threads) goes out through redact() too: the cloud
    run's log is public for a public repository, and an error's text can carry a web address with a token in it."""
    import threading
    import traceback

    def report(kind, error, tb):
        sys.stderr.write(redact("".join(traceback.format_exception(kind, error, tb))))
        sys.stderr.flush()

    def thread_report(args):
        if args.exc_type is not SystemExit:
            report(args.exc_type, args.exc_value, args.exc_traceback)

    sys.excepthook = report
    threading.excepthook = thread_report


def load_config(name: str = "channel") -> dict:
    with open(CONFIG_DIR / f"{name}.yaml", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def tmp_path(*parts: str) -> Path:
    """Path inside TMP_DIR, creating parent folders as needed."""
    path = TMP_DIR.joinpath(*parts)
    path.parent.mkdir(parents=True, exist_ok=True)
    return path
