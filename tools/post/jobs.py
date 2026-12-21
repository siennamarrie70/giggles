"""
The cloud's run (.github/workflows/post.yml): it posts the stored Shorts, one a day, and makes nothing. It comes from
an alarm about an hour before each day's posting time, and also from GitHub's own timer a few times a day, which
catches whatever an alarm missed.

  post      1. every Short still on the shelf goes to YouTube, private, with its day (publisher.hand_over)
            2. the Reels due within --wait minutes: got ready, published at their time (publisher.post_reel)
            3. a few minutes later: is the Short public on YouTube? If not, it's made so (publisher.check_live)
            4. once a day the numbers (tools/post/analyst.py)
            What doesn't work is tried again while the run lasts, then by the next one.
            While posting is paused it only makes sure YouTube publishes nothing by itself.
  numbers   only the numbers

What you should know goes to the workflow as "tell" (it opens an issue on GitHub, which emails you) and to Telegram if
that's connected; "next" is the posting time the next alarm is for.

Usage:
    python tools/post/jobs.py post --wait 100
    python tools/post/jobs.py numbers
"""

import argparse
import json
import os
import secrets
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # tools/: common.py there finds the rest

import common  # noqa: E402
import analyst  # noqa: E402
import db  # noqa: E402
import notify  # noqa: E402
import publisher  # noqa: E402
import slots  # noqa: E402
from runlog import log  # noqa: E402

LINGER = timedelta(minutes=75)         # how much longer than --wait a run stays for something that has to be tried again
LOOK_AGAIN = timedelta(minutes=1)      # at least this long between two rounds
HOLD_AGAIN = timedelta(minutes=5)      # paused, but YouTube didn't take a Short off its schedule: tried again
NUMBERS_EVERY = timedelta(hours=20)
LOW = 1                                # this many Shorts left (or fewer): you're asked for the next ones
REMINDER = "⏰ Time for the next 7 Shorts"
TROUBLE = "⚠️ Posting needs a look"


def _part(what: str, tell: list[dict], progress, work, *args):
    """One part of a run; if it fails, the others still go on (only the database being away stops them all)."""
    try:
        return work(*args)
    except Exception as e:
        if db.dropped(e):
            raise
        _tell(tell, publisher.trouble(f"part: {what}", f"The posting run had a problem {what}: {str(e)[:300]}", progress))
        return None


def _tell(tell: list[dict], *texts: str | None) -> None:
    tell += [{"title": TROUBLE, "text": text} for text in texts if text]


def _round(until: datetime, done: dict, tell: list[dict], progress) -> datetime | None:
    """Everything that can be done now; returns when there's something to do next (None: nothing more by `until`)."""
    if db.queue("held", parts=()):  # (Resume was pressed, and YouTube didn't take every new day then)
        given = _part("giving the paused Shorts their new days", tell, progress, publisher.give_days, progress) or {"failed": []}
        if given["failed"]:
            _tell(tell, publisher.trouble("resume", "Posting is on again, but YouTube didn't take every waiting Short's new day yet; "
                                                    "it's tried again.", progress))
    handed = _part("uploading to YouTube", tell, progress, publisher.hand_over, progress) or {"uploaded": [], "trouble": []}
    done["uploaded"] += [u["video_id"] for u in handed["uploaded"]]
    _tell(tell, *handed["trouble"])
    _tell(tell, *(_part("looking whether YouTube made it public", tell, progress, publisher.check_live, progress) or []))

    now, blocked = db.now_iso(), publisher.uploads_wait()
    due = [max(blocked, (r["plan"].get("youtube") or {}).get("retry_at") or now) for r in db.queue("planned", parts=("youtube",))]
    due += [slots.iso(slots.parse(r["publish_at"]) + publisher.YOUTUBE_LAG)
            for r in db.queue("scheduled", since=db.now_iso(-timedelta(hours=26)), parts=("youtube",))
            if r["publish_at"] <= slots.iso(until) and not (r["plan"].get("youtube") or {}).get("live")]
    for row in publisher.reels_to_do(until):
        start = max(slots.iso(slots.parse(row["slot"]) - publisher.PREPARE), publisher.reel_try_at(row))
        if start > now:
            due.append(start)
            continue
        result = publisher.run_instagram(row, progress)
        _tell(tell, result.get("trouble"))
        if result["instagram"] == "posted":
            done["reels"].append(row["id"])
        return common.utcnow()  # (it may have waited half an hour for its time: everything is looked at again)
    return slots.parse(min(due)) if due else None


def _hold(done: dict, tell: list[dict], progress) -> datetime | None:
    """Paused: nothing may go up by itself."""
    done["paused"] = True
    held = publisher.hold_all(progress)
    if not held["failed"]:
        return None
    _tell(tell, publisher.trouble("hold", "Posting is paused, but YouTube didn't take every Short off its schedule yet; "
                                          "it's tried again.", progress))
    return common.utcnow() + HOLD_AGAIN


def post(wait: float = 100, progress=log) -> dict:
    """One run: see the top of this file. `wait` (minutes): Reels due within it are waited for."""
    until = common.utcnow() + timedelta(minutes=wait)
    end, tell, done = until + LINGER, [], {"uploaded": [], "reels": []}
    while True:
        try:
            db.answers(end - common.utcnow(), progress)
            due = _hold(done, tell, progress) if publisher.paused() else _round(until, done, tell, progress)
        except Exception as e:
            if not db.dropped(e) or common.utcnow() >= end:
                raise
            progress("The database went away in the middle; everything is looked at again")
            due = common.utcnow()
        if due is None or due > end:
            break
        common.wait(max((due - common.utcnow()).total_seconds(), LOOK_AGAIN.total_seconds()))
    if not done.get("paused"):
        _tell(tell, *publisher.expire_reels(progress))
        _part("reading the numbers", tell, progress, numbers, progress)
        tell += remind(progress)
    return {**done, "left": len(coming()), "tell": tell}


def coming() -> list[dict]:
    """The Shorts whose time is still to come."""
    return db.queue("planned", "making", "scheduled", since=db.now_iso(), parts=())


def remind(progress=log) -> list[dict]:
    """When the queue is nearly empty: the message that it's time for the next ones, once for each last Short."""
    left, last = coming(), max((r["slot"] for r in db.queue("planned", "making", "scheduled", parts=())), default=None)
    if not last or len(left) > LOW or db.queue("held", parts=()) or (db.latest_note("reminded") or {}).get("last") == last:
        return []
    db.keep_note("reminded", {"last": last, "at": db.now_iso()})
    text = (f"The last one goes up {slots.shown(last)}." if left else
            f"The last one went up {slots.shown(last)}: nothing is waiting any more.")
    text += " Open Claude Code in the project's folder and ask: make this week's 7 Shorts."
    progress(text)
    notify.run(f"⏰ {text}")
    return [{"title": REMINDER, "text": text}]


def numbers(progress=log) -> dict:
    """The day's numbers, if they weren't read in the last NUMBERS_EVERY."""
    last = db.last_run("analyst")
    if last and last["started_at"] > db.now_iso(-NUMBERS_EVERY):
        return {"skipped": "read already"}
    return analyst.run(progress)


JOBS = {"post": post, "numbers": numbers}


def run_job(name: str, **kwargs) -> dict:
    """Run a job, logged in the runs table (the dashboard's Activity)."""
    started = time.monotonic()
    run_id = db.start_run(name)
    try:
        result = JOBS[name](**kwargs)
    except Exception as e:
        publisher.surely(db.finish_run, run_id, False, {"error": str(e)})
        raise
    result["seconds"] = round(time.monotonic() - started, 1)
    publisher.surely(db.finish_run, run_id, True, result)
    return result


def next_time() -> str:
    """The posting time the next alarm is for."""
    return slots.iso(next(slots.after(common.utcnow() + timedelta(minutes=5), slots.plan())))


def _output(name: str, value: str) -> None:
    """A value for the workflow's next jobs."""
    if path := os.getenv("GITHUB_OUTPUT"):
        mark = secrets.token_hex(8)
        with open(path, "a", encoding="utf-8") as f:
            f.write(f"{name}<<{mark}\n{value}\n{mark}\n")


def main() -> int:
    common.hide_secrets_in_crashes()  # (the run's log is public: a crash's report is cleaned like every other line)
    parser = argparse.ArgumentParser(description=__doc__.strip().splitlines()[0])
    parser.add_argument("job", choices=list(JOBS))
    parser.add_argument("--wait", type=float, default=100, help="post: wait for Reels due within this many minutes")
    args = parser.parse_args()
    try:
        db.answers(timedelta(minutes=args.wait) + LINGER, log)
        result = run_job(args.job, **({"wait": args.wait} if args.job == "post" else {}))
    except Exception as e:
        print(f"Error: {common.redact(e)}", file=sys.stderr)
        return 1
    finally:
        _output("next", next_time())
    if result.get("tell"):
        _output("tell", common.redact(json.dumps(result["tell"])))
    print(common.redact(json.dumps(result, indent=2, ensure_ascii=False, default=str)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
