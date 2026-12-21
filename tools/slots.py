"""
The posting timetable: one Short a day, at schedule.post_at on schedule.timezone's clock (config/channel.yaml):
18:00 in India. Each day's moment is its "slot", kept everywhere as UTC text (2026-12-28T12:30:00Z).

Usage:
    python tools/slots.py            # the next seven posting times, on the channel's clock and in UTC
"""

import argparse
import re
import sys
from collections.abc import Iterator
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

import common
from common import load_config

ISO = "%Y-%m-%dT%H:%M:%SZ"


def iso(moment: datetime) -> str:
    return moment.astimezone(timezone.utc).strftime(ISO)


def parse(text: str) -> datetime:
    return datetime.strptime(text, ISO).replace(tzinfo=timezone.utc)


def validate(raw: dict) -> dict:
    """The schedule settings checked and normalised; ValueError says what's wrong in plain words."""
    zone = str(raw.get("timezone") or "").strip()
    try:
        ZoneInfo(zone)
    except Exception:
        raise ValueError(f"Time zone: '{zone[:60]}' isn't one. Use a name like Asia/Kolkata or America/New_York.")
    at = str(raw.get("post_at") or "").strip()
    if not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", at):
        raise ValueError("Posting time: a time like 18:00.")
    return {"timezone": zone, "post_at": at}


def plan(cfg: dict | None = None) -> dict:
    """The schedule from channel.yaml, ready for the functions below."""
    s = validate((cfg or load_config())["schedule"])
    return {**s, "tz": ZoneInfo(s["timezone"]), "at": time(*(int(x) for x in s["post_at"].split(":")))}


def day_of(slot: datetime, sched: dict) -> date:
    """The day a moment falls on, on the channel's clock."""
    return slot.astimezone(sched["tz"]).date()


def on(day: date, sched: dict) -> datetime:
    """That day's posting moment, in UTC."""
    return datetime.combine(day, sched["at"], tzinfo=sched["tz"]).astimezone(timezone.utc)


def after(moment: datetime, sched: dict) -> Iterator[datetime]:
    """Every posting moment later than `moment`, one a day, without end."""
    day = day_of(moment, sched)
    while True:
        if (slot := on(day, sched)) > moment:
            yield slot
        day += timedelta(days=1)


def shown(slot: datetime | str, sched: dict | None = None) -> str:
    """A slot as you read it: "Mon 28 Dec, 18:00"."""
    sched = sched or plan()
    return f"{(parse(slot) if isinstance(slot, str) else slot).astimezone(sched['tz']):%a %d %b, %H:%M}"


def main() -> int:
    argparse.ArgumentParser(description=__doc__.strip().splitlines()[0]).parse_args()
    try:
        sched = plan()
    except (KeyError, ValueError) as e:
        print(f"Error: schedule in config/channel.yaml: {e}", file=sys.stderr)
        return 1
    coming = after(common.utcnow(), sched)
    for _ in range(7):
        slot = next(coming)
        print(f"{shown(slot, sched)} ({sched['timezone']})  =  {iso(slot)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
