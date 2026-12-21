"""The posting code's awkward moments, one small world each. Usage: posting_faults.py [part/parts | words of a case's name]"""
import json
import sys
import traceback
from datetime import timedelta

import psycopg
import requests

from world import BOX, REAL_UPLOAD, World, analyst, db, instagram, ist, jobs, publisher, shelf, slots, youtube_upload

quiet = lambda m: None  # noqa: E731
START = "2026-12-28 11:00"


def fresh(count=0, start=START):
    w = World(ist(start))
    w.lines = []
    if count:
        shelf.store([w.short(n) for n in range(1, count + 1)], progress=quiet)
    return w


def run(w, wait=100):
    return jobs.run_job("post", wait=wait, progress=lambda m: w.lines.append(m))


def go_to(w, text):
    w.clock.wait((ist(text) - w.clock.now).total_seconds())


def plan(n, part="instagram"):
    return db.get_video(n)["plan"].get(part) or {}


def raises(kind, work, *needles):
    try:
        work()
    except kind as e:
        assert all(n in str(e) for n in needles), f"{e} (expected {needles})"
        return str(e)
    raise AssertionError(f"nothing was raised; expected {kind.__name__} {needles}")


def case_upload_cut_off():
    w = fresh(2)
    w.yt_faults.append((w.clock.now, "cut"))
    raises(SystemExit, lambda: run(w))
    assert db.get_video(1)["status"] == "making" and len(w.videos) == 1
    r = run(w)                                    # straight after: number 1 may still be going up in that run
    assert db.get_video(1)["status"] == "making" and r["uploaded"] == [2], r
    w.clock.wait(1900)
    run(w)
    assert [db.get_video(n)["status"] for n in (1, 2)] == ["scheduled"] * 2 and len(w.videos) == 2 and len(w.uploads) == 2, w.videos


def case_late_upload():
    w = fresh(2)
    go_to(w, "2026-12-28 20:00")                  # two hours late: public at once, that day
    run(w)
    v = next(v for v in w.videos.values() if v["title"].endswith("1?"))
    assert v["public_at"] and slots.day_of(v["public_at"], slots.plan()).day == 28 and len(w.reels) == 1, v
    w = fresh(2)
    go_to(w, "2026-12-29 01:00")                  # seven hours late: the next free day, after number 2's
    run(w)
    assert [db.get_video(n)["slot"] for n in (1, 2)] == [slots.iso(ist("2026-12-30 18:00")), slots.iso(ist("2026-12-29 18:00"))]
    assert not w.reels


def case_meta_blocks():
    w = fresh(3)
    run(w, 0)
    no = instagram.Disconnected("code 190: the app is blocked")
    w.ig_faults = [("prepare", w.clock.now, no)]
    w.ig_refusal = str(no)
    go_to(w, "2026-12-28 17:00")
    r = run(w)
    assert len([t for t in r["tell"] if "Meta refuses" in t["text"]]) == 1 and not w.reels, r
    go_to(w, "2026-12-29 17:00")
    r = run(w)                                    # still refused: told again a day later only, no try counted
    assert not w.reels and publisher.instagram_down() and plan(1)["tries"] == 0 and plan(2)["tries"] == 0
    w.ig_refusal = None
    go_to(w, "2026-12-29 22:00")
    r = run(w)
    assert r["reels"] == [1, 2] and not publisher.instagram_down() and len(w.reels) == 2, r
    assert all(v["public_at"] or v["publish_at"] for v in w.videos.values()), "YouTube isn't touched by it"


def case_reel_never_works():
    w = fresh(1)
    run(w, 0)
    w.ig_faults = [("prepare", w.clock.now, "the file is refused") for _ in range(200)]
    tells = []
    for text in ("2026-12-28 17:00", "2026-12-28 23:00", "2026-12-29 12:00", "2026-12-30 12:00", "2026-12-30 18:30", "2026-12-31 12:00"):
        go_to(w, text)
        tells += run(w)["tell"]
    assert plan(1)["status"] == "failed" and len([t for t in tells if "couldn't be posted in 2 days" in t["text"]]) == 1, (plan(1), tells)
    assert not w.reels and publisher.platforms(db.get_video(1))["instagram"]["can"]["now"]


def case_store_refuses():
    w = fresh(1)
    good = w.short(2)
    bad = w.short(3, checks={"passed": False, "problems": ["a hole of 0.9 s in the voice"]})
    raises(shelf.ShelfError, lambda: shelf.store([good, bad], quiet), "hasn't passed", "0.9 s")
    changed = w.short(4)
    (changed / "short.mp4").write_bytes(b"video changed")
    raises(shelf.ShelfError, lambda: shelf.store([good, changed], quiet), "changed after it was checked")
    changed = w.short(5)
    (changed / "reel.mp4").write_bytes(b"reel changed")
    raises(shelf.ShelfError, lambda: shelf.store([changed], quiet), "Instagram copy changed")
    raises(shelf.ShelfError, lambda: shelf.store([w.short(8, lines=[{"text": "What if?"}])], quiet), "aren't the sentences")
    lost = w.short(6)
    (lost / "wide.jpg").unlink()
    raises(shelf.ShelfError, lambda: shelf.store([lost], quiet), "wide.jpg is missing")
    raises(shelf.ShelfError, lambda: shelf.store([w.short(1)], quiet), "stored already (#1)")
    raises(shelf.ShelfError, lambda: shelf.store([w.short(7), w.short(7)], quiet), "same title")
    raises(shelf.ShelfError, lambda: shelf.store([BOX / "nothing"], quiet), "no post.json")
    assert len(db.queue("planned")) == 1 and len(shelf.names()) == 4, "one that isn't ready stops the lot"


def case_shelf_is_locked():
    w = fresh(1)
    entry = plan(1, "shelf")["video"]
    raw = (w.store_dir / "release" / entry["name"]).read_bytes()
    assert raw.startswith(b"Salted__") and b"video 1" not in raw, "it isn't encrypted"
    out = shelf.get(entry, BOX / "back.mp4")
    assert out.read_bytes() == b"video 1 " * 200
    (w.store_dir / "release" / entry["name"]).write_bytes(raw[:-16] + bytes(16))
    raises(shelf.ShelfError, lambda: shelf.get(entry, BOX / "back2.mp4"))
    other = plan(1, "shelf")["reel"]["name"]
    raises(shelf.ShelfError, lambda: shelf.get({**entry, "name": other}, BOX / "back3.mp4"), "changed")
    raises(shelf.ShelfError, lambda: shelf.get({**entry, "name": "../../x"}, BOX / "back4.mp4"), "not a file of the shelf")
    raises(shelf.ShelfError, lambda: shelf.get({**entry, "name": "0" * 16 + ".bin"}, BOX / "back5.mp4"), "aren't on the shelf any more")
    assert not (BOX / "back2.mp4").exists() and not (BOX / "back3.mp4").exists() and not list(BOX.glob("*.part"))


def case_killed_while_publishing():
    w = fresh(1)
    run(w, 0)
    go_to(w, "2026-12-28 17:30")
    real = w.ig_go

    def die(container):
        real(container)
        raise SystemExit("the machine died")
    instagram.go = die
    raises(SystemExit, lambda: run(w))
    assert plan(1)["status"] == "posting" and len(w.reels) == 1
    instagram.go = real
    db.update_video(1, claimed_at=db.now_iso())    # (a machine that dies gives nothing back)
    r = run(w)
    assert plan(1)["status"] == "posted" and r["reels"] == [1] and len(w.reels) == 1, (r, plan(1))


def case_taken_back_in_studio():
    w = fresh(3)
    run(w, 0)
    yt = {n: db.get_video(n)["youtube_id"] for n in (1, 2, 3)}
    w.videos[yt[1]]["gone"] = True
    w.videos[yt[2]]["publish_at"] = None
    for text in ("2026-12-28 17:00", "2026-12-29 17:00", "2026-12-30 17:00"):
        go_to(w, text)
        run(w)
    assert [db.get_video(n)["status"] for n in (1, 2, 3)] == ["deleted", "stopped", "scheduled"]
    assert [r["caption"][:9] for r in w.reels] == ["Caption 3"], w.reels


def case_youtube_forgets():
    w = fresh(1)
    run(w, 0)
    w.videos[db.get_video(1)["youtube_id"]]["stuck"] = True
    go_to(w, "2026-12-28 17:00")
    run(w)
    v = w.videos[db.get_video(1)["youtube_id"]]
    assert timedelta(minutes=3) <= v["public_at"] - ist("2026-12-28 18:00") < timedelta(minutes=5) and len(w.reels) == 1, v


def case_pause_at_the_last_moment():
    w = fresh(2)
    run(w, 0)
    go_to(w, "2026-12-28 17:20")

    def pause():
        db.set_paused(True)
        publisher.hold_all(quiet)
    w.clock.start(pause, ist("2026-12-28 17:52"))
    r = run(w)
    assert not w.reels and not any(v["public_at"] for v in w.videos.values()) and r.get("paused"), r
    go_to(w, "2026-12-28 18:30")
    db.set_paused(False)
    assert publisher.give_days(quiet)["given"] == [1, 2]
    assert [db.get_video(n)["slot"] for n in (1, 2)] == [slots.iso(ist(f"2026-12-{d} 18:00")) for d in (29, 30)]
    go_to(w, "2026-12-29 17:00")
    run(w)
    assert len(w.reels) == 1 and w.reels[0]["caption"].startswith("Caption 1")


def case_pause_youtube_away():
    w = fresh(2)
    run(w, 0)
    db.set_paused(True)
    real, asked = youtube_upload.unschedule, []

    def away(vid):
        asked.append(vid)
        if len(asked) <= 3:
            raise RuntimeError("YouTube is away")
        return real(vid)
    youtube_upload.unschedule = away
    r = run(w)
    assert len(r["tell"]) == 1 and "didn't take every Short off" in r["tell"][0]["text"], r
    assert [db.get_video(n)["status"] for n in (1, 2)] == ["held", "held"] and not any(v["publish_at"] for v in w.videos.values())


def case_resume_partly_refused():
    """Resume while YouTube takes the new day of only one of two: the cloud's next run gives the other its day too."""
    w = fresh(2)
    run(w)
    db.set_paused(True)
    publisher.hold_all(quiet)
    db.set_paused(False)
    real, first = youtube_upload.reschedule, db.get_video(1)["youtube_id"]

    def flaky(vid, at):
        if vid == first:
            raise RuntimeError("backendError")
        return real(vid, at)
    youtube_upload.reschedule = flaky
    r = publisher.give_days(quiet)
    assert r["failed"] == [1] and r["given"] == [2], r
    assert publisher.platforms(db.get_video(1))["instagram"]["state"] == "held"
    youtube_upload.reschedule = real
    run(w, wait=1)
    rows = [db.get_video(n) for n in (1, 2)]
    assert [r["status"] for r in rows] == ["scheduled"] * 2 and rows[0]["slot"] != rows[1]["slot"], [(r["status"], r["slot"]) for r in rows]
    assert all(w.videos[r["youtube_id"]]["publish_at"] == r["slot"] for r in rows)


def case_reels_switched_off():
    """The Reels switch counts in the cloud at once: YouTube goes on, Instagram gets nothing until it's on again."""
    w = fresh(1)
    publisher.switch_reels(False)
    go_to(w, "2026-12-28 17:00")
    run(w)
    assert not w.reels and next(iter(w.videos.values()))["publish_at"]
    publisher.switch_reels(True)
    go_to(w, "2026-12-28 19:30")
    run(w)
    assert len(w.reels) == 1, w.reels


def case_pause_before_upload():
    w = fresh(3)
    db.set_paused(True)
    run(w)
    assert not w.videos
    go_to(w, "2026-12-30 10:00")
    db.set_paused(False)
    publisher.give_days(quiet)
    run(w, 0)
    assert [db.get_video(n)["slot"] for n in (1, 2, 3)] == [slots.iso(ist(t)) for t in ("2026-12-30 18:00", "2026-12-31 18:00", "2027-01-01 18:00")]


def case_two_change_one_plan():
    w = fresh(1)
    real, seen = db.json.loads, []

    def between(text, *a, **k):
        value = real(text, *a, **k)
        if isinstance(value, dict) and "metadata" in value and not seen:
            seen.append(1)
            db.json.loads = real
            publisher._set(1, "youtube", other="run")   # (another run changes it between our read and our write)
        return value
    db.json.loads = between
    try:
        publisher._set(1, "instagram", mine=1)
    finally:
        db.json.loads = real
    assert seen and plan(1)["mine"] == 1 and plan(1, "youtube") == {"other": "run"}, "one run lost the other's change"
    key = db.take(1, timedelta(minutes=10))
    assert key and not db.take(1, timedelta(minutes=10))
    db.give_back(1, "another's key")
    assert not db.take(1, timedelta(minutes=10))
    db.give_back(1, key)
    assert db.take(1, timedelta(minutes=10))
    w.clock.wait(601)
    assert db.take(1, timedelta(minutes=10)), "a run that was cut off holds it for ever"


def case_rolling_queue():
    w = fresh(3)
    run(w, 0)
    go_to(w, "2026-12-29 12:00")
    more = shelf.store([w.short(n) for n in (4, 5)], quiet)
    assert [m["slot"] for m in more] == [slots.iso(ist(t)) for t in ("2026-12-31 18:00", "2027-01-01 18:00")], more
    w = fresh()
    go_to(w, "2026-12-28 17:20")
    assert shelf.store([w.short(1)], quiet)[0]["slot"] == slots.iso(ist("2026-12-29 18:00")), "forty minutes is too short"
    w.clock.wait(60)
    publisher.took_back(1, "stopped", "by you")
    assert shelf.store([w.short(2)], quiet)[0]["slot"] == slots.iso(ist("2026-12-29 18:00")), "a stopped Short's day is free again"


def case_tidy_and_remind():
    w = fresh(2)
    tells = []
    for text in ("2026-12-28 17:00", "2026-12-29 17:00", "2026-12-30 17:00"):
        go_to(w, text)
        tells += run(w)["tell"]
    assert [t["title"] for t in tells] == [jobs.REMINDER] and "goes up Tue 29 Dec, 18:00" in tells[0]["text"], tells
    go_to(w, "2026-12-31 12:00")
    assert len(shelf.names()) == 8 and "empty" in shelf.show(shelf.status())
    shelf.store([w.short(3)], quiet)
    assert len(shelf.names()) == 8, "number 1 is done with for two days, number 2 isn't yet"
    (w.store_dir / "release" / "0123456789abcdef.bin").write_bytes(b"left over")
    go_to(w, "2027-01-02 12:00")
    shelf.tidy(quiet)
    assert set(shelf.names()) == {f["name"] for f in plan(3, "shelf").values()}
    assert not plan(1, "shelf") and plan(3, "shelf"), "one whose files are gone still says it has them"
    w = fresh(1)
    publisher.took_back(1, "stopped", "by you")
    assert publisher.platforms(db.get_video(1))["instagram"]["can"]["now"], "its files are still there"
    shelf.store([w.short(2)], quiet)
    assert not publisher.platforms(db.get_video(1))["instagram"]["can"]["now"], "Post now without files"


def case_store_cut_off():
    """The internet fails at the third of four: two are stored with their days, the cloud is told, the rest go later."""
    w = fresh()
    real, sent = w.gh, []

    def failing(*args, **k):
        if args[:2] == ("release", "upload"):
            sent.append(args[3])
            if len(sent) > 9:
                return shelf.subprocess.CompletedProcess(args, 1, "", "connection reset")
        return real(*args, **k)
    shelf._gh = failing
    folders = [w.short(n) for n in (1, 2, 3, 4)]
    argv, sys.argv = sys.argv, ["shelf.py", "store", *map(str, folders)]
    try:
        assert shelf.main() == 1
    finally:
        sys.argv = argv
    assert len(db.queue("planned")) == 2 and len(w.runs) == 1, "the cloud must know about the two"
    shelf._gh = real
    more = shelf.store(folders[2:], quiet)
    assert [m["slot"] for m in more] == [slots.iso(ist(t)) for t in ("2026-12-30 18:00", "2026-12-31 18:00")] and len(shelf.names()) == 16


def case_store_while_paused():
    w = fresh(2)
    run(w, 0)
    db.set_paused(True)
    publisher.hold_all(quiet)
    assert shelf.store([w.short(3)], quiet)[0]["slot"] == slots.iso(ist("2026-12-30 18:00")), "a paused Short's day was given away"


def case_two_with_one_day():
    """Two stored Shorts with the same day (it can't happen by itself): both go up, on days of their own."""
    w = fresh(2)
    db.update_video(2, slot=db.get_video(1)["slot"])
    run(w, 0)
    run(w, 0)
    rows = [db.get_video(n) for n in (1, 2)]
    assert [r["status"] for r in rows] == ["scheduled"] * 2 and rows[0]["slot"] != rows[1]["slot"] and len(w.videos) == 2, rows


def case_pause_during_upload():
    """Pause pressed while a Short is on its way to YouTube: nobody could take it off the schedule yet, so this run does."""
    w = fresh(2)
    real = youtube_upload.run

    def slow(*a, **k):
        out = real(*a, **k)
        db.set_paused(True)
        publisher.hold_all(quiet)   # (what the dashboard does at once: it doesn't know this one yet)
        return out
    youtube_upload.run = slow
    run(w, 0)
    assert len(w.videos) == 1 and not any(v["publish_at"] for v in w.videos.values()), w.videos
    assert [db.get_video(n)["status"] for n in (1, 2)] == ["held", "planned"]


def case_youtube_answers_nothing_once():
    """YouTube says it has no such video, once: that isn't a deletion."""
    w = fresh(1)
    run(w, 0)
    real, asked = youtube_upload.statuses, []

    def flaky(ids):
        asked.append(ids)
        return {} if len(asked) % 2 else real(ids)
    youtube_upload.statuses = flaky
    go_to(w, "2026-12-28 17:00")
    run(w)
    assert db.get_video(1)["status"] == "scheduled" and plan(1, "youtube")["live"] and len(w.reels) == 1, (db.get_video(1)["status"], w.reels)


def case_post_now_while_another_posts():
    """Your Post now at the moment the cloud's run publishes the same Reel: once, not twice."""
    w = fresh(1)
    run(w, 0)
    real = instagram.prepare

    def meanwhile(*a, **k):
        out = real(*a, **k)
        publisher._set(1, "instagram", status="posting", container="c-other", posting_at=db.now_iso())
        return out
    instagram.prepare = meanwhile
    r = publisher.run_instagram(db.get_video(1), quiet, now=True)
    assert r["instagram"] == "posting" and not w.reels, (r, w.reels)


def case_run_log_away():
    """The database goes away just after a Short went up: it's up, and not sent again."""
    w = fresh(1)
    real, asked = db.finish_run, []

    def away(*a, **k):
        asked.append(a)
        if len(asked) == 1:
            raise psycopg.OperationalError("gone")
        return real(*a, **k)
    db.finish_run = away
    try:
        r = run(w, 0)
    finally:
        db.finish_run = real
    run(w, 0)
    assert r["uploaded"] == [1] and len(w.uploads) == 1 and db.get_video(1)["status"] == "scheduled", r


def case_upload_interrupted():
    """The real upload code, the connection failing: it goes on from what arrived, and never sends a finished video twice."""
    fresh()
    file = BOX / "up.mp4"
    file.write_bytes(bytes(range(256)) * 4)

    class Answer:
        def __init__(self, status, headers=None, body=None):
            self.status_code, self.headers, self.body, self.text = status, headers or {}, body, json.dumps(body)

        def json(self):
            return self.body
    lost, done = requests.ConnectionError("lost"), Answer(200, body={"id": "yt-1"})
    part, nothing = Answer(308, {"Range": "bytes=0-99"}), Answer(308)
    was = requests.post, requests.put, youtube_upload.time.sleep, youtube_upload.youtube_auth.get_access_token

    def play(*answers):
        left, sent = list(answers), []

        def put(url, data=None, headers=None, timeout=None):
            sent.append((data.read() if data else None, headers))
            answer = left.pop(0)
            if isinstance(answer, Exception):
                raise answer
            return answer
        requests.post, requests.put = (lambda *a, **k: Answer(200, {"Location": "https://up.test/1"})), put
        try:
            return REAL_UPLOAD(file, "t", "d", publish_at="2026-12-28T12:30:00Z")["id"], sent
        except RuntimeError as e:
            return str(e), sent
    youtube_upload.time.sleep, youtube_upload.youtube_auth.get_access_token = (lambda s: None), (lambda: "x")
    try:
        whole = file.read_bytes()
        got, sent = play(done)
        assert got == "yt-1" and [s[0] for s in sent] == [whole]
        got, sent = play(lost, done)                       # (it arrived; only the answer was lost)
        assert got == "yt-1" and [s[0] is not None for s in sent] == [True, False], sent
        got, sent = play(lost, part, done)
        assert got == "yt-1" and sent[2][0] == whole[100:] and sent[2][1]["Content-Range"] == "bytes 100-1023/1024" and sent[2][1]["Content-Length"] == "924", sent
        got, sent = play(lost, lost, nothing, done)        # (the network is still away when it's asked)
        assert got == "yt-1" and sent[3][0] == whole
        got, sent = play(*[lost] * 9)
        assert "after 5 attempts" in got, got
        got, sent = play(Answer(401, body={"error": {"message": "no"}}))
        assert "Upload failed (401)" in got and len(sent) == 1
    finally:
        requests.post, requests.put, youtube_upload.time.sleep, youtube_upload.youtube_auth.get_access_token = was


def case_database_locked_line():
    """The cloud database is only ever spoken to encrypted; Aiven's also has to prove it knows the password."""
    seen, was = [], psycopg.connect
    psycopg.connect = lambda url, **k: seen.append(k)
    try:
        for url in ("postgres://u:p@x-1.b.aivencloud.com:1/d?sslmode=require", "postgres://u:p@ep-1.neon.tech/d", "postgres://u:p@localhost/d"):
            db._open(url)
    finally:
        psycopg.connect = was
    assert [(k.get("sslmode"), k.get("channel_binding")) for k in seen] == [(None, "require"), ("require", None), (None, None)], seen


def case_newest_numbers():
    fresh()
    for day, views in (("2026-12-20", 5), ("2026-12-22", 9), ("2026-12-21", 7)):
        db.save_stats([{"youtube_id": "a", "views": views, "likes": 0, "comments": 0, "avg_view_pct": 1, "avg_view_seconds": 1, "subs_gained": 0}], day)
    db.save_stats([{"youtube_id": "b", "views": 3, "likes": 0, "comments": 0, "avg_view_pct": 1, "avg_view_seconds": 1, "subs_gained": 0}], "2026-12-19")
    assert {k: v["views"] for k, v in db.latest_stats(["a", "b", "c"]).items()} == {"a": 9, "b": 3}


def case_post_now():
    w = fresh(2)
    run(w, 0)
    r = publisher.run_instagram(db.get_video(2), quiet, now=True)
    assert r["instagram"] == "posted" and len(w.reels) == 1
    for text in ("2026-12-28 17:00", "2026-12-29 17:00"):
        go_to(w, text)
        run(w)
    assert len(w.reels) == 2
    w.ig_faults = [("prepare", w.clock.now, "no")]
    shelf.store([w.short(3)], quiet)
    raises(RuntimeError, lambda: publisher.run_instagram(db.get_video(3), quiet, now=True), "Instagram didn't take it")
    assert plan(3)["status"] == "pending" and plan(3)["tries"] == 0


def case_numbers_once_a_day():
    w = fresh(1)
    asked = []
    analyst.pull = lambda progress=None: asked.append(1) or {"updated": 1}
    for text in ("2026-12-28 12:00", "2026-12-28 16:00", "2026-12-29 09:00", "2026-12-29 12:00"):
        go_to(w, text)
        run(w, 0)
    assert len(asked) == 2, asked
    analyst.pull = lambda progress=None: (_ for _ in ()).throw(RuntimeError("the numbers are away"))
    go_to(w, "2026-12-30 12:00")
    r = run(w, 0)
    assert "the numbers are away" in r["tell"][-1]["text"] or r["tell"], r


def case_database_never_answers():
    w = fresh(1)
    w.db_away = [(w.clock.now, w.clock.now + timedelta(days=9))]
    began = w.clock.now
    out = BOX / "output.txt"
    out.write_text("")
    import os
    os.environ["GITHUB_OUTPUT"] = str(out)
    argv, sys.argv = sys.argv, ["jobs.py", "post", "--wait", "100"]
    try:
        assert jobs.main() == 1
    finally:
        sys.argv = argv
        os.environ.pop("GITHUB_OUTPUT")
    assert timedelta(minutes=170) < w.clock.now - began < timedelta(minutes=180)
    assert "2026-12-28T12:30:00Z" in out.read_text(), "the next alarm must be set all the same"


def case_connection_kept_quiet():
    w = fresh(1)
    w.yt_faults = [(w.clock.now, f"refused https://x.test/?access_token={'k' * 60}")]
    run(w, 0)
    text = json.dumps(db.get_video(1)) + " ".join(w.lines)
    assert "kkkkkkkk" not in text or "kkkkkkkk" not in json.dumps(db.get_video(1)), "a token was saved"


def case_alarm_script():
    from posting_week import alarm
    at = "2026-12-28T12:30:00Z"
    for hour in (0.2, 0.9, 1.4, 1.6, 2.5, 7.3, 22.9, 23.4, 24.4):
        now = slots.parse(at) - timedelta(hours=hour)
        wait, set_for = alarm(now, at)
        wake = now + timedelta(hours=0 if wait == "now" else int(wait[:-1]))
        assert set_for == at and (wake == now if hour <= 1.5 else timedelta(minutes=30) <= slots.parse(at) - wake <= timedelta(minutes=90)), (hour, wait)
    now = slots.parse(at) - timedelta(hours=5)
    assert alarm(now, at, pending=[at]) is None
    assert alarm(now, at, pending=["2026-12-29T12:30:00Z"]) == ("4h", at)
    assert alarm(now, at, this=at) == ("24h", "2026-12-29T12:30:00Z"), "an alarm whose run ended early must not ring again at once"
    assert alarm(now, "", this="") == ("4h", at) and alarm(now + timedelta(hours=6), "") == ("22h", "2026-12-29T12:30:00Z")
    assert alarm(now, "x; rm -rf /") == ("4h", at)
    broken = alarm(now, at, waited="5h", created=now - timedelta(minutes=2))
    assert isinstance(broken, str) and "didn't wait" in broken, broken
    assert alarm(now, at, waited="5h", created=now - timedelta(hours=5)) == ("4h", at)
    assert alarm(now, at, waited="now", created=now) == ("4h", at)


if __name__ == "__main__":
    cases = [v for k, v in list(globals().items()) if k.startswith("case_")]
    if len(sys.argv) > 1 and "/" not in sys.argv[1]:
        cases = [c for c in cases if any(word in c.__name__ for word in sys.argv[1:])]
    elif len(sys.argv) > 1:
        part, parts = map(int, sys.argv[1].split("/"))
        cases = cases[part - 1::parts]
    bad = 0
    for case in cases:
        try:
            case()
            print("ok  ", case.__name__[5:].replace("_", " "))
        except BaseException:
            bad += 1
            print("FAIL", case.__name__)
            print("".join(traceback.format_exc().splitlines(keepends=True)[-6:]))
    sys.exit(bool(bad))
