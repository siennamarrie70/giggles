"""The dashboard on a pretend database, YouTube, Instagram and GitHub, at http://127.0.0.1:<port>.
Usage: python tests/pretend_dashboard.py 8101 <week|paused|empty|bad> [login]     then press anything: nothing real is touched"""
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

from world import BOX, World, common, db, instagram, os, publisher, shelf, slots, youtube_upload

port, scene = int(sys.argv[1]), sys.argv[2]
COVERS = Path(__file__).parent / "fixtures" / "covers"
for name in ("DASHBOARD_USERNAME", "DASHBOARD_PASSWORD", "CRON_SECRET", "FACEBOOK_APP_ID", "FACEBOOK_APP_SECRET"):
    os.environ.pop(name, None)
os.environ.update(YOUTUBE_CLIENT_ID="x", YOUTUBE_CLIENT_SECRET="x", YOUTUBE_REFRESH_TOKEN="x")
w = World(datetime.now(timezone.utc))
World.take = lambda self, low, high: None
common.utcnow = lambda: datetime.now(timezone.utc)
common.wait = lambda s: None

import cloud_secrets  # noqa: E402
import youtube_auth  # noqa: E402
import app  # noqa: E402
from dashboard import api  # noqa: E402

def _nothing(*a, **k):
    return None


api.set_key = instagram.set_key = instagram.unset_key = youtube_auth.set_key = _nothing  # (never the real .env)
_ig = {k: os.environ[k] for k in ("INSTAGRAM_ACCESS_TOKEN", "INSTAGRAM_USER_ID", "INSTAGRAM_USERNAME")}


def _connect(*a, **k):
    os.environ.update(_ig)
    return {"username": "pretend.channel", "page": "Pretend Page", "long_lived": True, "expires_at": 0}


instagram.connect = _connect
api.CLIENT_FILE = BOX / "credentials.json"
cloud_secrets.copy = lambda names: {"copied": list(names)}
youtube_auth.can_manage = lambda: scene != "bad"
youtube_auth.channel_title = lambda: "Pretend Channel"
youtube_auth.run = lambda timeout_seconds=0: {"channel": "Pretend Channel", "manage": True}
instagram.status = lambda: {"connected": False} if not instagram.is_configured() else {"connected": True, "username": "pretend.channel", "expires_at": 0, "used_today": 1, "daily_limit": 50, "can_delete": True, "error": None}


def statuses(ids):
    out = {}
    rows = {r["youtube_id"]: r for r in db.queue("planned", "making", "scheduled", "held") + db.taken_back() if r["youtube_id"]}
    for i in ids:
        r = rows[i]
        public = r["status"] == "scheduled" and r["publish_at"] and r["publish_at"] <= db.now_iso()
        out[i] = {"privacy": "public" if public else "private", "publish_at": None if public or r["status"] != "scheduled" else r["publish_at"], "upload": "processed", "why": None}
    return out


youtube_upload.statuses = statuses
for name in ("publish_now", "unschedule", "delete"):
    setattr(youtube_upload, name, lambda vid: {"id": vid})
youtube_upload.reschedule = lambda vid, at: {"id": vid}
instagram.delete = lambda media: {"deleted": True}

WEEK = [("Earth stopped spinning for just 1 second", "blue-grid", "space"), ("you could never feel pain", "glow-world", "body"),
        ("the Spanish Armada had won", "red-relief", "history"), ("you fell through a hole in the Earth", "exploded-teardown", "earth"),
        ("the Moon disappeared tonight", "blue-grid", "space"), ("everyone emptied their bank account on the same day", "money-stack", "money"),
        ("the Sun went dark for one day", "deep-time", "space")]
OLD = [("you stopped sleeping", "hologram", "body", 1204, 71), ("Rome had never fallen", "map-route", "history", 3480, 83), ("the oceans froze over", "iceberg", "earth", 912, 64),
       ("your phone never needed charging", "pencil-blueprint", "tech", 1533, 69), ("gravity doubled for a minute", "blue-grid", "space", 5210, 88),
       ("nobody could tell a lie", "hologram", "society", 780, 58), ("you had perfect memory", "hologram", "body", 2210, 74)]
LINES = ["What if Earth stopped spinning, for just one second?", "Right now, at the equator, you're moving at sixteen hundred kilometres an hour. You can't feel it, because everything around you moves too.",
         "Now the ground stops. You don't.", "For that one second, everything that isn't bolted to bedrock keeps going east.",
         "Then the spin comes back. And the sea has not forgotten."]
quiet = lambda m: None  # noqa: E731


def folder(q, look, kind, n):
    f = w.short(n, title=f"What if {q}?", question=f"What if {q}?", look=look, family=kind, lines=[{"text": t} for t in [f"What if {q}?", *LINES[1:]]],
                music="Echoes of Time.mp3", made={"seconds": 57.93, "lufs": -14.2},
                description=f"What if {q}? A question, the facts we have, and what could happen next.\n\nSources: NASA, NOAA.\nMusic: Echoes of Time, Kevin MacLeod (CC BY 4.0)",
                caption=f"What if {q}? \U0001F30D #whatif #science", tags=["what if", "science", kind])
    (f / "cover.jpg").write_bytes((COVERS / f"{look}.jpg").read_bytes())
    post = json.loads((f / "post.json").read_text(encoding="utf-8"))
    post["checks"]["at"] = db.now_iso()
    (f / "post.json").write_text(json.dumps(post), encoding="utf-8")
    return f


def past(n, q, look, kind, days, **reel):
    """A Short posted `days` days ago."""
    f = folder(q, look, kind, 100 + n)
    post = json.loads((f / "post.json").read_text(encoding="utf-8"))
    slot = slots.iso(next(slots.after(common.utcnow() - timedelta(days=days + 1), slots.plan())))
    plan = {"brief": {"question": post["question"], "family": kind}, "look": look, "metadata": {k: post[k] for k in ("title", "description", "caption", "tags")},
            "script": {"lines": post["lines"]}, "music": post["music"], "made": post["made"], "checks": post["checks"],
            "thumbnail": {"small": shelf.small(f / "cover.jpg")}, "shelf": {k: {"name": "x"} for k in shelf.FILES}, "youtube": {"live": slot},
            "instagram": {"status": "posted", "id": f"ig{n}", "url": "https://instagram.com/reel/x/", "posted_at": slot, **reel}}
    vid = db.insert_video("scheduled", db.FORMAT, kind, None, plan, slot=slot)
    db.update_video(vid, youtube_id=f"old{n}", publish_at=slot)
    return vid


for n, (q, look, kind, views, pct) in enumerate(OLD):
    past(n, q, look, kind, len(OLD) - n)
    db.save_stats([{"youtube_id": f"old{n}", "views": views, "likes": views // 21, "comments": views // 160, "avg_view_pct": pct, "avg_view_seconds": 40, "subs_gained": views // 300}],
                  common.utcnow().strftime("%Y-%m-%d"))
db.save_comments([{"comment_id": f"c{i}", "youtube_id": f"old{i % 7}", "text": t, "likes": k, "published_at": db.now_iso(-timedelta(days=i % 4))}
                  for i, (t, k) in enumerate([("ok but what if the Moon just left one night", 41), ("the part where the sea keeps going got me", 18), ("do one about the Sun going out", 12)])])
for job, detail, ok in [("analyst", {"updated": 7, "comments": 3}, True), ("post", {"uploaded": [], "reels": [7], "left": 1, "tell": [{"title": "⏰", "text": "The last one goes up tonight."}]}, True),
                        ("post", {"error": "the database didn't answer for 15 minutes"}, False), ("post", {"uploaded": [8, 9, 10], "reels": [], "left": 5, "tell": []}, True)]:
    db.finish_run(db.start_run(job), ok, detail)

if scene != "empty":
    stored = shelf.store([folder(*x, n) for n, x in enumerate(WEEK)], quiet)
    publisher.hand_over(quiet)
    if scene in ("week", "bad"):
        publisher.took_back(stored[3]["id"], "stopped", "on YouTube")
    if scene == "bad":
        db.update_video(stored[5]["id"], status="failed", error="YouTube refused it: the title has a character it doesn't take")
        db.keep_note("instagram_down", {"since": db.now_iso(-timedelta(hours=5)), "error": "code 190"})
    if scene == "paused":
        db.set_paused(True)
        publisher.hold_all(quiet)

if len(sys.argv) > 3 and sys.argv[3] == "login":
    os.environ.update(DASHBOARD_USERNAME="tester", DASHBOARD_PASSWORD="correct-horse-battery-staple-9")

if __name__ == "__main__":
    import uvicorn
    print("ready", BOX, flush=True)
    uvicorn.run(app.app, host="127.0.0.1", port=port, log_level="warning")
