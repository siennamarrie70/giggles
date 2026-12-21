"""
The cloud's alarm clock: GitHub environments whose wait timer holds a run for exactly so many hours. The posting
workflow (.github/workflows/post.yml) sets one alarm per posting time with them, by itself; this makes the timers, once,
and measures them.

  setup    the environments wait-now and wait-1h ... wait-24h (again is harmless)
  status   the alarms set now, and the last ones
  test     alarms of so many minutes, on environments of their own: started now, then `status` shows how late each woke
           (their runs are ordinary posting runs)

Usage:
    python tools/post/alarm.py setup
    python tools/post/alarm.py test 5 30 90
    python tools/post/alarm.py status
"""

import argparse
import json
import re
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # tools/: common.py there finds the rest

import common  # noqa: E402
import shelf  # noqa: E402
import slots  # noqa: E402

HOURS = range(1, 25)


def _timer(name: str, minutes: int) -> None:
    """An environment that holds a run for `minutes` before its job starts (0: not at all)."""
    shelf.again(f"Making the timer {name}", "api", "-X", "PUT", f"repos/{shelf.repo()}/environments/{name}", "-F",
                f"wait_timer={minutes}", here=False)


def setup(progress=print) -> None:
    _timer("wait-now", 0)
    for hours in HOURS:
        _timer(f"wait-{hours}h", hours * 60)
    progress(f"{len(HOURS) + 1} timers are ready")


def test(minutes: list[int], progress=print) -> None:
    for m in minutes:
        _timer(f"wait-{m}m", m)
        shelf.again("Starting a test alarm", "workflow", "run", shelf.WORKFLOW, "-f", f"wait={m}m")
        progress(f"An alarm of {m} minutes is set")


def status(limit: int = 15) -> list[dict]:
    """The last alarms, newest first: when each was set, how long it should wait, when it woke, and how late that was."""
    listed = json.loads(shelf.again("Reading the runs", "run", "list", "--workflow", shelf.WORKFLOW, "--event", "workflow_dispatch",
                                    "--limit", str(limit), "--json", "databaseId,displayTitle,status,conclusion,createdAt"))
    rows = []
    for run in listed:
        jobs = json.loads(shelf.again("Reading a run", "api", f"repos/{shelf.repo()}/actions/runs/{int(run['databaseId'])}/jobs", here=False))
        first = next((j for j in jobs["jobs"] if j["name"] == "post"), {})
        woke = first.get("started_at") if first.get("status") not in ("waiting", "queued", "pending") else None
        held = json.loads(shelf.again("Reading an alarm", "api", f"repos/{shelf.repo()}/actions/runs/{int(run['databaseId'])}/pending_deployments",
                                      here=False)) if run["status"] == "waiting" else []
        rows.append({"id": run["databaseId"], "for": run["displayTitle"], "set": run["createdAt"], "state": run["conclusion"] or run["status"],
                     "woke": woke, "timer": held[0]["wait_timer"] if held else None})
    return rows


def show(rows: list[dict]) -> str:
    def ago(a: str, b: str) -> float:
        return (datetime.fromisoformat(b) - datetime.fromisoformat(a)).total_seconds() / 60
    lines = []
    for r in rows:
        name = re.sub(r"\d{4}-\S+Z", lambda m: slots.shown(m[0]), r["for"])
        what = f"woke {slots.shown(r['woke'])}, {ago(r['set'], r['woke']):.1f} min after it was set" if r["woke"] else \
            f"waits {r['timer']} min from then" if r["timer"] else "not started"
        lines.append(f"{name:<28} set {slots.shown(r['set'])}  {what}  ({r['state']})")
    return "\n".join(lines) or "No alarm has been set yet."


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.strip().splitlines()[0])
    parser.add_argument("what", choices=("setup", "status", "test"))
    parser.add_argument("minutes", nargs="*", type=int, help="test: how long each alarm waits")
    args = parser.parse_args()
    try:
        if args.what == "setup":
            setup()
        elif args.what == "test":
            test(args.minutes or parser.error("test needs the minutes of each alarm"))
        else:
            print(show(status()))
        return 0
    except RuntimeError as e:
        print(f"Error: {common.redact(e)}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
