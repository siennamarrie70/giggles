"""A pretend world for the posting code: its own clock (threads take turns on it), YouTube, Instagram, GitHub's shelf and
its alarms, and a sandbox database. Nothing real is touched."""
import json
import os
import random
import shutil
import subprocess
import sys
import tempfile
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "tools"), str(ROOT)]
os.chdir(ROOT)
import common  # noqa: E402

for name in list(os.environ):
    if any(k in name for k in ("DATABASE_URL", "POSTGRES", "YOUTUBE", "INSTAGRAM", "TELEGRAM", "GEMINI", "PEXELS", "CLOUDFLARE", "PAUSED", "REELS_KEY")):
        os.environ.pop(name)
os.environ.update(REELS_KEY="test-key-" * 5, INSTAGRAM_ACCESS_TOKEN="x", INSTAGRAM_USER_ID="1", INSTAGRAM_USERNAME="pretend")
BOX = Path(tempfile.mkdtemp(prefix="week-"))
common.TMP_DIR = BOX

import psycopg  # noqa: E402
import requests  # noqa: E402

import db  # noqa: E402
import instagram  # noqa: E402
import notify  # noqa: E402
import shelf  # noqa: E402
import slots  # noqa: E402
import youtube_upload  # noqa: E402
import jobs  # noqa: E402,F401
import analyst  # noqa: E402
import publisher  # noqa: E402,F401

assert not os.getenv("DATABASE_URL")
REAL_UPLOAD = youtube_upload.run  # (the pretend world puts its own in its place)


def no_network(*a, **k):
    raise AssertionError(f"the network was asked: {a[:3]}")


requests.sessions.Session.request = no_network


class Clock:
    """Virtual time: only one thread runs at a time; when it waits, the thread with the earliest wake-up goes on."""

    def __init__(self, start: datetime):
        self.now, self.cv, self.waiting, self.turn, self.n = start, threading.Condition(), {}, None, 0

    def utcnow(self):
        return self.now

    def wait(self, seconds):
        me = threading.get_ident()
        with self.cv:
            self.n += 1
            self.waiting[me] = (self.now + timedelta(seconds=max(0, seconds)), self.n)
            self._next()
            while self.turn != me:
                self.cv.wait()

    def _next(self):
        if not self.waiting:
            self.turn = None
        else:
            who = min(self.waiting, key=lambda k: self.waiting[k])
            self.now = max(self.now, self.waiting.pop(who)[0])
            self.turn = who
        self.cv.notify_all()

    def start(self, work, at=None):
        """Runs `work` in a thread of its own from `at` on."""
        def body():
            me = threading.get_ident()
            with self.cv:
                self.n += 1
                self.waiting[me] = (max(self.now, at or self.now), self.n)
                ready.set()
                while self.turn != me:
                    self.cv.wait()
            try:
                work()
            finally:
                with self.cv:
                    self._next()
        ready = threading.Event()
        t = threading.Thread(target=body, daemon=True)
        t.start()
        ready.wait()
        return t


class World:
    def __init__(self, start: datetime, seed=1):
        self.clock, self.rng = Clock(start), random.Random(seed)
        self.videos, self.uploads, self.reels, self.containers = {}, [], [], {}
        self.told, self.issues, self.log, self.runs = [], [], [], []
        self.db_away, self.upload_limit, self.ig_faults, self.yt_faults = [], 100, [], []
        self.store_dir = Path(tempfile.mkdtemp(prefix="github-", dir=BOX))
        (BOX / "ezzy.db").unlink(missing_ok=True)
        db._schema_ready = False
        common.utcnow, common.wait = self.clock.utcnow, self.clock.wait
        self._patch()

    # -- small things
    def note(self, text):
        self.log.append((self.clock.now, text))

    def take(self, low, high):
        self.clock.wait(self.rng.uniform(low, high))

    def _patch(self):
        real_connect = World.__dict__.get("_real_connect") or db.connect
        World._real_connect = staticmethod(real_connect)

        def connect():
            if any(a <= self.clock.now < b for a, b in self.db_away):
                raise psycopg.OperationalError("the database is away")
            return real_connect()
        db.connect = connect
        notify.run = lambda text: self.told.append((self.clock.now, text)) or False
        youtube_upload.run, youtube_upload.mine = self.yt_upload, self.yt_mine
        youtube_upload.statuses, youtube_upload.publish_now = self.yt_statuses, self.yt_publish
        youtube_upload.reschedule, youtube_upload.unschedule = self.yt_reschedule, self.yt_unschedule
        youtube_upload.set_thumbnail = lambda vid, image: self.take(1, 3) or {"set": True}
        instagram.prepare, instagram.go, instagram.went_up = self.ig_prepare, self.ig_go, self.ig_went_up
        instagram.check = lambda: self.ig_refusal
        self.ig_refusal = None
        analyst.pull = lambda progress=None: {"updated": 0}
        shelf._gh = self.gh

    # -- YouTube
    def yt_upload(self, file, title, description, tags, publish_at=None, public=False, category_id=None, language=None, synthetic_media=None):
        assert Path(file).read_bytes().startswith(b"video ") and description and tags and synthetic_media is False
        self.take(20, 60)
        if self.yt_faults and self.yt_faults[0][0] <= self.clock.now:
            fault = self.yt_faults.pop(0)[1]
            if fault == "cut":
                self._new(title, publish_at, public)
                raise SystemExit("the machine died")
            raise RuntimeError(fault)
        if len([t for t in self.uploads if t > self.clock.now - timedelta(hours=24)]) >= self.upload_limit:
            raise youtube_upload.UploadLimit("the channel's daily upload limit")
        return {"id": self._new(title, publish_at, public)}

    def _new(self, title, publish_at, public):
        vid = f"yt{len(self.uploads) + 1:02d}"
        self.uploads.append(self.clock.now)
        self.videos[vid] = {"title": title, "publish_at": publish_at, "public_at": self.clock.now if public else None, "gone": False, "made_public": []}
        if public:
            self.videos[vid]["made_public"].append(self.clock.now)
        return vid

    def _tick(self):
        for v in self.videos.values():  # (YouTube publishes by itself, on the minute)
            if v["publish_at"] and not v["public_at"] and slots.parse(v["publish_at"]) <= self.clock.now and not v.get("stuck"):
                v["public_at"] = slots.parse(v["publish_at"])
                v["made_public"].append(v["public_at"])

    def yt_mine(self, title, last=25):
        self.take(0.5, 1.5)
        return next((k for k, v in self.videos.items() if v["title"] == title and not v["gone"]), None)

    def yt_statuses(self, ids):
        self.take(0.5, 1.5)
        self._tick()
        return {i: {"privacy": "public" if self.videos[i]["public_at"] else "private", "publish_at": None if self.videos[i]["public_at"] else self.videos[i]["publish_at"],
                    "upload": "processed", "why": None} for i in ids if not self.videos[i]["gone"]}

    def yt_publish(self, vid):
        self.take(0.5, 1.5)
        self._tick()
        v = self.videos[vid]
        if not v["public_at"]:
            v.update(public_at=self.clock.now, publish_at=None)
            v["made_public"].append(self.clock.now)
        return {"id": vid}

    def yt_reschedule(self, vid, at):
        self.take(0.5, 1.5)
        self.videos[vid]["publish_at"] = at
        return {"id": vid}

    def yt_unschedule(self, vid):
        self.take(0.5, 1.5)
        self._tick()
        if self.videos[vid]["gone"]:
            return {"gone": True}
        assert not self.videos[vid]["public_at"]
        self.videos[vid]["publish_at"] = None
        return {"id": vid}

    # -- Instagram
    def _ig_fault(self, where):
        for f in self.ig_faults:
            if f[0] == where and f[1] <= self.clock.now:
                self.ig_faults.remove(f)
                return f[2]
        return None

    def ig_prepare(self, copy, caption, cover_at, progress):
        assert Path(copy).read_bytes().startswith(b"reel ") and caption
        self.take(60, 200)
        if fault := self._ig_fault("prepare"):
            raise fault if isinstance(fault, Exception) else instagram.InstagramError(fault)
        key = f"c{len(self.containers) + 1}"
        self.containers[key] = {"caption": caption, "made": self.clock.now, "used": False}
        return {"container": key}

    def ig_go(self, container):
        self.take(1, 3)
        fault = self._ig_fault("go")
        if fault and fault != "lost":
            raise fault if isinstance(fault, Exception) else instagram.InstagramError(fault)
        c = self.containers[container]
        assert not c["used"] and self.clock.now - c["made"] < timedelta(hours=24), "a container used twice or too old"
        c["used"] = True
        self.reels.append({"caption": c["caption"], "at": self.clock.now})
        self.take(0.5, 2)
        if fault == "lost":
            raise requests.ConnectionError("the answer was lost")
        return {"id": f"ig{len(self.reels)}", "url": f"https://instagram.com/reel/{len(self.reels)}/"}

    def ig_went_up(self, container, caption):
        self.take(0.5, 2)
        return {"id": "found", "url": "https://instagram.com/reel/found/"} if self.containers[container]["used"] else None

    # -- GitHub: the shelf's release (a folder)
    def gh(self, *args, timeout=900, here=True):
        ok = lambda out="": subprocess.CompletedProcess(args, 0, out, "")  # noqa: E731
        bad = lambda why: subprocess.CompletedProcess(args, 1, "", why)  # noqa: E731
        there = self.store_dir / "release"
        if args[:2] == ("release", "list"):
            return ok(json.dumps([{"tagName": "shelf"}] if there.exists() else []))
        if args[:2] == ("release", "view"):
            if not there.exists():
                return bad("release not found")
            return ok(json.dumps({"id": 1, "assets": [{"name": f.name, "size": f.stat().st_size} for f in there.iterdir()]}))
        if args[:2] == ("release", "create"):
            there.mkdir()
            return ok()
        if args[:2] == ("release", "upload"):
            shutil.copy(args[3], there)
            return ok()
        if args[:2] == ("release", "download"):
            name, to = args[args.index("-p") + 1], args[args.index("-D") + 1]
            if not (there / name).exists():
                return bad("no assets match")
            self.take(1, 5)
            shutil.copy(there / name, to)
            return ok()
        if args[:2] == ("release", "delete-asset"):
            (there / args[3]).unlink()
            return ok()
        if args[:2] == ("issue", "list"):
            return ok("[]")
        if args[:2] == ("workflow", "run"):
            self.runs.append(self.clock.now)
            return ok()
        return bad(f"not pretended: {args}")

    # -- a Short to store
    def short(self, n, folder=None, **change):
        folder = folder or Path(tempfile.mkdtemp(prefix=f"short-{n}-", dir=BOX))
        for name, what in shelf.FILES.items():
            (folder / what).write_bytes(f"{name} {n} ".encode() * 200)
        post = {"question": f"What if number {n}?", "look": "blue-grid", "family": "space", "title": f"What if number {n}?", "description": f"About {n}",
                "caption": f"Caption {n} #whatif", "tags": ["what if"], "lines": [f"What if number {n}?", "A second sentence."], "music": "x.mp3", "made": {"seconds": 59},
                "cover_at": 1.0, "checks": {"passed": True, "problems": [], "sha256": shelf.sha256(folder / "short.mp4"),
                                            "reel_sha256": shelf.sha256(folder / "reel.mp4")}, **change}
        (folder / "post.json").write_text(json.dumps(post), encoding="utf-8")
        return folder


UTC = timezone.utc


def ist(text: str) -> datetime:
    """ "2026-12-28 18:00" on India's clock."""
    return (datetime.strptime(text, "%Y-%m-%d %H:%M") - timedelta(hours=5, minutes=30)).replace(tzinfo=UTC)


def shown(moment: datetime) -> str:
    return f"{moment + timedelta(hours=5, minutes=30):%a %d %b %H:%M:%S}"
