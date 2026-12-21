"""
The shelf: where finished Shorts wait, locked, for their day. They're made on this computer (tools/make/make_short.py)
and posted by the cloud (tools/post/jobs.py), one a day.

It's one GitHub release named "shelf" in this repository: free, up to 2 GB a file. The repository is public, so
every file is encrypted (AES-256, openssl; the key is REELS_KEY, in .env here and in GitHub's secrets) and has a
random name: nobody can watch a Short before its day. Each file's SHA-256 is kept in the database with the
Short's title, description, caption and day, and checked after it's fetched and unlocked.

  store    each Short's folder, in order: its files go up, then it takes the next free posting time in the
           database, then the cloud is told (it hands them all to YouTube within minutes). A Short without a
           passed check of exactly its video (tools/make/checks.py) is refused, and then none of them is stored.
  status   the Shorts still to come, by day
  tidy     takes away the files of Shorts that are done with; store does it by itself, so a week's files stay as a
           backup until the next week is stored

Usage:
    python tools/post/shelf.py store .tmp/shorts/earth-second .tmp/shorts/no-pain ...
    python tools/post/shelf.py status
    python tools/post/shelf.py tidy
"""

import argparse
import base64
import hashlib
import io
import json
import os
import re
import secrets
import subprocess
import sys
from datetime import timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # tools/: common.py there finds the rest

import common  # noqa: E402
from common import ROOT, env, tmp_path  # noqa: E402
import db  # noqa: E402
import slots  # noqa: E402

RELEASE = "shelf"
WORKFLOW = "post.yml"
CIPHER = ["-aes-256-cbc", "-pbkdf2", "-iter", "100000", "-salt"]
MIN_KEY = 32                          # characters in REELS_KEY
NAME = re.compile(r"[0-9a-f]{16}\.bin")
TRIES = 3                             # a download or upload that fails is tried this many times
FILES = {"video": "short.mp4", "reel": "reel.mp4", "cover": "cover.jpg", "wide": "wide.jpg"}  # in a Short's folder
FIRST_AHEAD = timedelta(minutes=45)   # the first Short's time is at least this far off: YouTube and Instagram get it first
KEEP_DONE = timedelta(days=2)         # a Short's files stay at least this long after its day
GONE = "its files aren't on the shelf any more (they're kept until the next week is stored)"


class ShelfError(RuntimeError):
    pass


# --- the locked files ----------------------------------------------------------------------------------

def repo() -> str:
    """owner/name of this repository on GitHub."""
    if name := os.getenv("GITHUB_REPOSITORY"):
        return name
    url = subprocess.run(["git", "remote", "get-url", "origin"], cwd=ROOT, capture_output=True, text=True, timeout=30).stdout
    found = re.search(r"github\.com[:/]([\w.-]+/[\w.-]+?)(?:\.git)?\s*$", url)
    if not found:
        raise ShelfError("this folder has no GitHub repository")
    return found[1]


def _gh(*args: str, timeout: int = 900, here: bool = True) -> subprocess.CompletedProcess:
    """GitHub's own command-line tool: signed in here, and by GH_TOKEN in the cloud. `here`: about this repository
    ("gh api" has it in its address instead)."""
    exe = common.program("gh")
    if not exe:
        raise ShelfError("GitHub's tool (gh) isn't installed on this computer")
    return subprocess.run([exe, *args, *(["-R", repo()] if here else [])], capture_output=True, text=True, encoding="utf-8", errors="replace",
                          timeout=timeout)


def again(what: str, *args: str, here: bool = True) -> str:
    """_gh, tried TRIES times; what it printed."""
    for left in range(TRIES - 1, -1, -1):
        try:
            done = _gh(*args, here=here)
            if done.returncode == 0:
                return done.stdout
            why = done.stderr.strip()[-200:]
        except subprocess.TimeoutExpired:
            why = "it took too long"
        if left:
            common.wait(10)
    raise ShelfError(f"{what}: GitHub didn't do it ({common.redact(why)})")


def _openssl(*args: str) -> None:
    if len(env("REELS_KEY") or "") < MIN_KEY:
        raise ShelfError(f"REELS_KEY isn't set ({MIN_KEY}+ characters, in .env and in GitHub's secrets)")
    exe = common.program("openssl")
    if not exe:
        raise ShelfError("openssl isn't installed here")
    done = subprocess.run([exe, "enc", *CIPHER, *args, "-pass", "env:REELS_KEY"], capture_output=True, text=True, timeout=600)
    if done.returncode:
        raise ShelfError("a file couldn't be locked or unlocked (is REELS_KEY the one it was locked with?)")


def sha256(file: Path) -> str:
    digest = hashlib.sha256()
    with open(file, "rb") as f:
        while block := f.read(1 << 20):
            digest.update(block)
    return digest.hexdigest()


def names() -> dict[str, int]:
    """The files on the shelf now, and their sizes."""
    listed = json.loads(again("Listing the shelf", "release", "view", RELEASE, "--json", "assets"))
    return {a["name"]: int(a.get("size") or 0) for a in listed["assets"]}


def open_shelf() -> None:
    """Makes the release if it isn't there yet."""
    if RELEASE in [r["tagName"] for r in json.loads(again("Looking for the shelf", "release", "list", "--limit", "100", "--json", "tagName"))]:
        return
    again("Making the shelf", "release", "create", RELEASE, "--title", "Shelf", "--latest=false", "--notes",
           "Files waiting for their day. They're encrypted: there's nothing here to watch.")


def put(file: Path) -> dict:
    """A file locked and put on the shelf: {"name", "sha256", "bytes"} (of the file itself, for get)."""
    name = f"{secrets.token_hex(8)}.bin"
    locked = tmp_path("shelf", name)
    try:
        _openssl("-e", "-in", str(file), "-out", str(locked))
        again("Storing a file", "release", "upload", RELEASE, str(locked))
        return {"name": name, "sha256": sha256(file), "bytes": file.stat().st_size}
    finally:
        locked.unlink(missing_ok=True)


def get(entry: dict, out: Path) -> Path:
    """A stored file at `out`: fetched, unlocked, and exactly the one that was stored."""
    if out.exists() and sha256(out) == entry["sha256"]:
        return out
    if not NAME.fullmatch(entry["name"]):
        raise ShelfError(f"not a file of the shelf: {entry['name'][:40]!r}")
    folder = tmp_path("shelf", entry["name"]).parent
    locked, part = folder / entry["name"], out.with_name(out.name + ".part")
    out.parent.mkdir(parents=True, exist_ok=True)
    try:
        try:
            again("Fetching a file", "release", "download", RELEASE, "-p", entry["name"], "-D", str(folder), "--clobber")
        except ShelfError as e:
            raise ShelfError(GONE) if "no assets" in str(e) else e
        _openssl("-d", "-in", str(locked), "-out", str(part))
        if sha256(part) != entry["sha256"]:
            raise ShelfError("a file came back from the shelf changed")
        part.replace(out)
        return out
    finally:
        locked.unlink(missing_ok=True)
        part.unlink(missing_ok=True)


def remove(gone: list[str]) -> None:
    for name in gone:
        if NAME.fullmatch(name):
            again("Taking a file away", "release", "delete-asset", RELEASE, name, "--yes")


# --- storing Shorts --------------------------------------------------------------------------------------

def read(folder: Path) -> dict:
    """A finished Short's post.json (tools/make/make_short.py), if it may be stored; ShelfError says why not."""
    folder = Path(folder)
    try:
        short = json.loads((folder / "post.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise ShelfError(f"{folder.name}: it has no post.json (python tools/make/make_short.py check {folder.as_posix()})")
    missing = [name for name in FILES.values() if not (folder / name).exists()]
    if missing:
        raise ShelfError(f"{folder.name}: {', '.join(missing)} is missing")
    lines = short.get("lines")
    if not lines or not isinstance(lines, list) or not all(isinstance(x, str) and x.strip() for x in lines):
        raise ShelfError(f"{folder.name}: its lines aren't the sentences he says (make it with tools/make/make_short.py check)")
    passed = short.get("checks") or {}
    if passed.get("passed") is not True:
        raise ShelfError(f"{folder.name}: it hasn't passed its checks ({'; '.join(passed.get('problems') or ['never checked'])[:300]})")
    if passed.get("sha256") != sha256(folder / FILES["video"]):
        raise ShelfError(f"{folder.name}: its video changed after it was checked; check it again")
    if passed.get("reel_sha256") != sha256(folder / FILES["reel"]):
        raise ShelfError(f"{folder.name}: its Instagram copy changed after it was checked; check it again")
    return short


def small(cover: Path) -> str | None:
    """The cover as the dashboard shows it: a small picture (about 12 KB) kept with the Short in the database. None if
    this computer can't make it."""
    try:
        from PIL import Image  # (only here: the cloud's run stores nothing and hasn't got it)
        out = io.BytesIO()
        with Image.open(cover) as picture:
            picture.convert("RGB").resize((270, 480), Image.Resampling.LANCZOS).save(out, "WEBP", quality=60, method=6)
    except (ImportError, OSError):
        return None
    return "data:image/webp;base64," + base64.b64encode(out.getvalue()).decode("ascii")


def free_slots(ahead: timedelta = FIRST_AHEAD):
    """The posting times still free, soonest first (a paused Short's old day isn't: it comes before the new ones)."""
    sched, now = slots.plan(), common.utcnow()
    taken = {row["slot"] for row in db.queue("planned", "making", "scheduled", "held", since=slots.iso(now), parts=())}
    return (slot for slot in slots.after(now + ahead, sched) if slots.iso(slot) not in taken)


def store(folders: list[Path], progress=print) -> list[dict]:
    """The Shorts in these folders on the shelf, each with the next free posting time, in this order. All of them are
    looked at first: one that isn't ready stops the lot before anything is stored. If the internet fails in the middle,
    the ShelfError's `stored` says which are: those keep their days, the rest can be stored again by themselves."""
    folders = [Path(f) for f in folders]
    shorts = [read(folder) for folder in folders]
    asked = [" ".join(s["title"].lower().split()) for s in shorts]
    had = {" ".join(((row["plan"].get("metadata") or {}).get("title") or "").lower().split()): row["id"]
           for row in db.queue("planned", "making", "scheduled", "held", parts=("metadata.title",))}
    for title, folder in zip(asked, folders):
        if title in had:
            raise ShelfError(f"{folder.name}: a Short with this title is stored already (#{had[title]})")
        if asked.count(title) > 1:
            raise ShelfError(f"{folder.name}: two Shorts with the same title")
    open_shelf()
    tidy(progress)
    stored, free = [], free_slots()
    for folder, short in zip(folders, shorts):
        progress(f"Storing \"{short['title']}\"")
        try:
            files = {kind: put(folder / name) for kind, name in FILES.items()}
        except ShelfError as e:
            e.stored = stored
            raise
        slot = slots.iso(next(free))
        plan = {"brief": {"question": short["question"], "family": short.get("family")}, "look": short["look"],
                "metadata": {k: short[k] for k in ("title", "description", "caption", "tags")},
                "script": {"lines": short["lines"]}, "music": short.get("music"), "made": short.get("made") or {},
                "thumbnail": {"at": float(short.get("cover_at") or 0), "small": small(folder / FILES["cover"])}, "checks": short["checks"],
                "shelf": files, "instagram": {"status": "pending", "tries": 0}}
        video_id = db.insert_video("planned", db.FORMAT, short.get("family"), None, plan, slot=slot)
        stored.append({"id": video_id, "title": short["title"], "look": short["look"], "slot": slot})
        progress(f"  #{video_id}: {slots.shown(slot)}")
    return stored


def tell_cloud(progress=print) -> None:
    """Starts the cloud's run now: it hands the new Shorts to YouTube and sets the alarm for the next posting time. The
    reminders it sent that it was time for them (issues on GitHub) are closed."""
    again("Starting the cloud's run", "workflow", "run", WORKFLOW)
    progress("The cloud's run is started")
    for issue in json.loads(again("Reading the reminders", "issue", "list", "--state", "open", "--author", "app/github-actions",
                                  "--json", "number,title")):
        if issue["title"].startswith("⏰"):
            again("Closing a reminder", "issue", "close", str(int(issue["number"])))


def done_with(row: dict) -> bool:
    """Nobody needs its files any more: it's off the schedule, or up everywhere it will go, and its day is past."""
    if row["status"] in ("stopped", "deleted", "vetoed", "failed", "discarded"):
        return True
    reel = (row["plan"].get("instagram") or {}).get("status")
    return (row["status"] == "scheduled" and reel not in ("pending", "posting")
            and row["slot"] < slots.iso(common.utcnow() - KEEP_DONE))


def tidy(progress=print) -> list[str]:
    """Takes away what nobody needs: the files of Shorts that are done with, and files no Short knows (a store that was
    cut off)."""
    needed = {f["name"] for row in db.queue("planned", "making", "scheduled", "held", parts=("shelf", "instagram.status")) if not done_with(row)
              for f in (row["plan"].get("shelf") or {}).values()}
    gone = [name for name in names() if name not in needed]
    remove(gone)
    for row in db.queue("scheduled", parts=("shelf",)) + db.taken_back(60, parts=("shelf",)):
        files = {f["name"] for f in (row["plan"].get("shelf") or {}).values()}
        if files and not files & needed:  # (the dashboard then offers no Post now for it)
            db.change_plan(row["id"], lambda plan: {**plan, "shelf": {}})
    if gone:
        progress(f"{len(gone)} files that nobody needs any more taken off the shelf")
    return gone


def status() -> list[dict]:
    """The Shorts still to come, by day."""
    now = slots.iso(common.utcnow())
    return [{"id": row["id"], "slot": row["slot"], "title": (row["plan"].get("metadata") or {}).get("title"),
             "look": row["plan"].get("look"), "status": row["status"], "youtube_id": row["youtube_id"],
             "instagram": (row["plan"].get("instagram") or {}).get("status"), "error": row["error"]}
            for row in db.queue("planned", "making", "scheduled", "held", parts=("metadata.title", "look", "instagram.status"))
            if row["status"] == "held" or row["slot"] >= now or row["status"] in ("planned", "making")]


def show(rows: list[dict]) -> str:
    if not rows:
        return "Nothing is waiting: the shelf is empty."
    where = {"planned": "stored, YouTube gets it next", "making": "going to YouTube now", "scheduled": "on YouTube, waiting for its time",
             "held": "paused"}
    return "\n".join(f"{slots.shown(r['slot'])}  #{r['id']}  {r['title']}  [{r['look']}]  {where.get(r['status'], r['status'])}"
                     + (f"  https://studio.youtube.com/video/{r['youtube_id']}/edit" if r["youtube_id"] else "")
                     + (f"  ({r['error']})" if r["error"] else "") for r in rows)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.strip().splitlines()[0])
    parser.add_argument("what", choices=("store", "status", "tidy"))
    parser.add_argument("folders", nargs="*", help="store: the Shorts' folders, in the order they should go up")
    args = parser.parse_args()
    try:
        if args.what == "store":
            if not args.folders:
                parser.error("store needs the Shorts' folders")
            try:
                store([Path(f) for f in args.folders])
            except ShelfError as e:
                done = getattr(e, "stored", [])
                if done:  # (they're stored, with their days: the cloud has to know)
                    print(f"Only {len(done)} of {len(args.folders)} are stored; store the others again by themselves")
                    tell_cloud()
                raise
            tell_cloud()
        elif args.what == "tidy":
            tidy()
        print(show(status()))
        return 0
    except (ShelfError, RuntimeError) as e:
        print(f"Error: {common.redact(e)}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
