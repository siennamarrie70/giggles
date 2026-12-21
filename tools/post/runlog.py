"""
The log of what the cloud does: each piece of the Publisher's and the Analyst's work is a run under their name (the
dashboard's Activity page reads these).
"""

import sys
import time

import db
from common import redact


def log(message: str) -> None:
    print(f"  {redact(message)}", file=sys.stderr, flush=True)


def act(who: str, what: str, work, *args, progress=log, **kwargs) -> dict:
    """Runs one piece of work, logged as a run of who did it: what it did, how long it
    took, and the error if it failed (which is raised again for the caller)."""
    run_id = db.start_run(who)
    started = time.monotonic()
    try:
        result = work(*args, progress=progress, **kwargs)
    except Exception as e:
        _note(run_id, False, {"what": what, "error": redact(e)})
        raise
    _note(run_id, True, {**(result or {}), "what": what, "seconds": round(time.monotonic() - started, 1)})
    return result


def _note(run_id: int, ok: bool, detail: dict) -> None:
    """How the work went, in the runs table. If the database is away just then, the work still counts: a Short that's up
    isn't one that failed."""
    try:
        db.finish_run(run_id, ok, detail)
    except Exception as e:
        log(f"How it went couldn't be noted ({type(e).__name__})")
