"""Nine pretend days of posting, with things going wrong: every Short once, never early, in order."""
import os
import subprocess
import sys
from collections import Counter
from datetime import timedelta

import yaml

from world import BOX, ROOT, World, db, instagram, ist, jobs, notify, publisher, shelf, shown, slots  # noqa: F401

SCRIPT = next(s["run"] for s in yaml.safe_load(open(ROOT / ".github/workflows/post.yml", encoding="utf-8"))["jobs"]["alarm"]["steps"]
              if s["name"] == "Set the next alarm")
FAKES = BOX / "fakes"
FAKES.mkdir()
(FAKES / "date").write_text('''#!/bin/bash
for a in "$@"; do [ "$a" = "-d" ] && exec /usr/bin/date "$@"; done
exec /usr/bin/date -d "@$FAKE_NOW" "$@"
''', newline="\n")
(FAKES / "gh").write_text('''#!/bin/bash
case "$1 $2" in
  "run list") for a in "$@"; do case "$a" in *"Post at "*) t="${a#*Post at }"; t="${t%%\\"*}"; grep -c "^$t$" "$FAKE_PENDING" || true; exit 0;; esac; done; exit 9;;
  "workflow run") shift 3; echo "$@" >> "$FAKE_SET";;
  api\\ *) echo "$FAKE_CREATED";;
  *) echo "not pretended: $*" >&2; exit 1;;
esac
''', newline="\n")

GIT_BASH = r"C:\Program Files\Git\bin\bash.exe"


def alarm(now, next_, this="", waited="", pending=(), created=None):
    """The workflow's own alarm script, with a pretend clock and gh: (wait, at) of the alarm it set, None, or its error."""
    (BOX / "pending").write_text("".join(f"{p}\n" for p in pending), newline="\n")
    (BOX / "set").write_text("")
    env = {**os.environ, "FAKE_NOW": str(int(now.timestamp())), "FAKE_PENDING": (BOX / "pending").as_posix(), "FAKE_SET": (BOX / "set").as_posix(),
           "FAKE_CREATED": slots.iso(created or now), "NEXT": next_, "THIS": this, "WAITED": waited, "POST_AT_UTC": "12:30", "GH_REPO": "a/b",
           "GITHUB_RUN_ID": "1", "FAKES": FAKES.as_posix()}
    done = subprocess.run([GIT_BASH, "-c", 'export PATH="$(cygpath "$FAKES"):$PATH"\n' + SCRIPT], env=env, capture_output=True, text=True, encoding="utf-8")
    if done.returncode:
        return done.stdout.strip() + done.stderr.strip()
    line = (BOX / "set").read_text().split()
    return (line[1].removeprefix("wait="), line[3].removeprefix("at=")) if line else None


def week(verbose=True):
    w = World(ist("2026-12-28 11:00"), seed=7)
    clock, alarms, tells, all_runs = w.clock, [], [], []
    titles = [f"What if number {n}?" for n in range(1, 8)]

    def a_run(kind, this="", waited="", created=None):
        began = clock.now
        try:
            result = jobs.run_job("post", wait=100, progress=lambda m: w.note(f"[{kind}] {m}"))
            tells.extend((clock.now, t) for t in result["tell"])
            nxt = jobs.next_time()
        except Exception as e:
            result, nxt = {"error": str(e)}, ""
            tells.append((clock.now, {"title": "FAILED", "text": str(e)}))
        clock.wait(40)
        set_ = alarm(clock.now, nxt, this, waited, [a for _, a in alarms if a != this], created)
        assert set_ is None or isinstance(set_, tuple), set_
        if set_:
            wait, at = set_
            hours = 0 if wait == "now" else int(wait[:-1])
            wake = clock.now + timedelta(hours=hours, seconds=w.rng.uniform(5, 90))
            if at == slots.iso(ist("2026-12-28 18:00")):
                wake += timedelta(hours=3)                            # day 1: GitHub wakes the alarm three hours late
            alarms.append((wake, at))
            made = clock.now
            clock.start(lambda: (alarms.remove((wake, at)) if False else None, a_run("alarm", at, wait, made), alarms.remove((wake, at))), wake)
        all_runs.append((kind, began, clock.now, result))

    # GitHub's own timer: 2 to 6 runs a day at odd times (none on day 1 between 14:00 and 20:00)
    day = ist("2026-12-28 00:00")
    for d in range(11):
        for _ in range(w.rng.randint(2, 6)):
            at = day + timedelta(days=d, minutes=w.rng.uniform(0, 1440))
            if at > clock.now and not (d == 0 and 14 <= (at - day).total_seconds() / 3600 <= 20):
                clock.start(lambda: a_run("timer"), at)

    def at(text, work):
        clock.start(work, ist(text))

    # Monday 11:00: the seven are stored, and the cloud is told
    w.upload_limit = 4                                                       # YouTube takes only 4 a day at first
    stored = shelf.store([w.short(n) for n in range(1, 8)], progress=lambda m: None)
    shelf.tell_cloud(progress=lambda m: None)
    clock.start(lambda: a_run("start"), clock.now + timedelta(seconds=30))
    w.ig_faults.append(("prepare", ist("2026-12-29 12:00"), "Instagram refused it once"))   # day 2
    at("2026-12-30 12:00", lambda: stop(3))                                                   # day 3: you stop number 3

    def stop(n):
        row = db.get_video(n)
        w.yt_unschedule(row["youtube_id"])
        publisher.took_back(n, "stopped", "by you")
        w.note("you stop number 3")

    def pause():
        db.set_paused(True)
        w.note(f"you press Pause: {publisher.hold_all(lambda m: None)}")

    def resume():
        db.set_paused(False)
        w.note(f"you press Resume: {publisher.give_days(lambda m: None)}")
    at("2026-12-31 10:00", pause)                                                             # day 4
    at("2027-01-02 09:00", resume)                                                            # day 6
    w.ig_faults.append(("go", ist("2027-01-02 17:00"), "lost"))                               # its answer is lost
    w.db_away.append((ist("2027-01-03 17:55"), ist("2027-01-03 18:05")))                      # day 7: the database is away
    at("2027-01-04 17:20", lambda: a_run("timer"))                                            # day 8: two runs at once
    at("2027-01-04 17:20", lambda: a_run("timer"))

    clock.wait((ist("2027-01-07 12:00") - clock.now).total_seconds())
    w._tick()

    # --- what came of it
    rows = {r: db.get_video(r) for r in range(1, 8)}
    by_title = {v["title"]: v for v in w.videos.values()}
    assert len(w.videos) == 7 and set(by_title) == set(titles), "every Short is on YouTube once"
    table = []
    for n in range(1, 8):
        v, reels, slot = by_title[titles[n - 1]], [r for r in w.reels if r["caption"].startswith(f"Caption {n} ")], rows[n]["slot"]
        if n == 3:
            assert rows[3]["status"] == "stopped" and not v["public_at"] and not reels, "a stopped Short goes nowhere"
        else:
            assert len(v["made_public"]) == 1 and len(reels) == 1, (n, v, reels)
            assert v["public_at"] >= slots.parse(slot) and reels[0]["at"] >= slots.parse(slot), f"number {n} was early"
            assert rows[n]["status"] == "scheduled" and publisher._reel(rows[n])["status"] == "posted", rows[n]["plan"]["instagram"]
        table.append((n, stored[n - 1]["slot"], slot, v["public_at"], reels[0]["at"] if reels else None))
    up = [t for t in table if t[3]]
    assert [t[0] for t in sorted(up, key=lambda t: t[3])] == [1, 2, 4, 5, 6, 7] == [t[0] for t in sorted(up, key=lambda t: t[4])], "in order"
    assert len({slots.day_of(t[3], slots.plan()) for t in up}) == 6, "one a day"
    assert not any(slots.iso(ist("2026-12-31 10:00")) < slots.iso(x) < slots.iso(ist("2027-01-02 09:00")) for t in up for x in t[3:5]), "nothing while paused"
    late = {t[0]: ((t[3] - slots.parse(t[2])).total_seconds() / 60, (t[4] - slots.parse(t[2])).total_seconds() / 60) for t in up}
    assert all(yt == 0 for yt, _ in late.values()), late
    assert late[1][1] < 200 and late[2][1] < 0.3 and late[4][1] < 0.3 and late[5][1] < 8 and late[6][1] < 0.3 and late[7][1] < 0.3, late
    reminders = [t for t in tells if t[1]["title"] == jobs.REMINDER]
    limits = [t for t in tells if "no more uploads" in t[1]["text"]]
    others = [t for t in tells if t not in reminders and t not in limits]
    assert len(reminders) == 1 and not limits and not others, tells
    assert reminders[0][0].date() == ist("2027-01-04 18:05").date(), reminders
    left = list((w.store_dir / "release").iterdir())
    assert len(left) == 28, "a week's files stay until the next week is stored"
    assert not any(r["claimed_at"] for r in rows.values())
    if verbose:
        for kind, a, b, r in all_runs:
            print(f"  run {kind:<6} {shown(a)} -> {shown(b)}  {({k: v for k, v in r.items() if v and k in ('uploaded', 'reels', 'paused', 'error')})}")
        for when, m in w.log:
            print("   ", shown(when), m)
        for when, t in tells:
            print("  TOLD", shown(when), t["title"], "|", t["text"])
        print("  phone:", *[f"{shown(a)} {t}" for a, t in w.told], sep="\n    ")
    print(f"{'#':<3}{'its day at first':<20}{'its day in the end':<20}{'YouTube public':<22}{'Instagram':<22}")
    for n, first, slot, yt, ig in table:
        print(f"{n:<3}{slots.shown(first):<20}{slots.shown(slot) if slot else 'stopped':<20}{shown(yt) if yt else '-':<22}{shown(ig) if ig else '-':<22}")
    print("runs:", Counter(k for k, *_ in all_runs))
    return w


if __name__ == "__main__":
    week("-v" in sys.argv)
    print("the pretend week: OK")
