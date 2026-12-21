"""
The Publisher: posts the stored Shorts (tools/post/shelf.py), one a day, each at its day's posting time (its slot), on
YouTube and as an Instagram Reel. tools/post/jobs.py calls it from the cloud (.github/workflows/post.yml).

YouTube gets every stored Short at once (hand_over): private, with its slot as its publish time, so YouTube makes
it public on the minute by itself, whatever happens here. One YouTube didn't take (its daily limit, the sign-in) is
tried again (UPLOAD_WAITS) and goes up public as soon as it can that day; later than LATE after its slot it takes
the next free day instead. A run cut off in the middle of an upload doesn't make a second copy: the next one asks
YouTube for a video with that title first. Category Education, not made for kids, no synthetic-media label (drawn
animation isn't realistic synthetic footage). Its wide cover is set as the thumbnail.

Instagram's API can't take a date, so a run is there at each slot (post_reel): it fetches the Reel's copy from the
shelf, has Instagram process it (prepare: minutes), waits for the slot, looks again whether you stopped the Short
meanwhile, and publishes (go: a second). It goes up once, even with two runs at the same moment (db.take) or a run
or an answer lost half way: its container is noted first, and Instagram is asked whether it was published before
anything is tried again (instagram.went_up). A Short that's deleted or made private on YouTube gets no Reel; one
that YouTube simply doesn't have yet still does. A failed try is tried again (REEL_WAITS), until REEL_DAYS after
the slot.

When Meta refuses the connection itself, not one video (the token, its permissions, the Meta app or the account:
instagram.Disconnected), every Reel waits for it with no try counted, the connection is asked again every
DOWN_RECHECK with one harmless read, and the others follow once it works (_came_back). Seen 2026-10-29.

Pause (hold_all) takes the Shorts still to come off YouTube's schedule: they stay there, private, without a time.
Resume (give_days) gives each the next free day again, in the same order.

trouble() keeps what you should know: each thing once a day at most. The run that found it then fails, so GitHub
emails you (and Telegram tells you, if it's connected).

The dashboard's Queue shows where each Short stands (platforms) with your buttons: Post now, Stop, Delete.
"""

import threading
from datetime import datetime, timedelta

import common
import db
import instagram
import notify
import shelf
import slots
import youtube_auth
import youtube_upload
from common import env, load_config, tmp_path
from runlog import act, log

GO_LIVE_MARGIN = timedelta(minutes=3)  # closer than this to its slot, a Short is uploaded as public right away
LATE = timedelta(hours=5)              # a Short YouTube still doesn't have this long after its slot takes the next free day
UPLOAD_WAITS = (5, 15, 30, 60, 120, 240)  # minutes before the next try of an upload, by try (the last one repeats)
LIMIT_WAIT = timedelta(hours=2)       # YouTube's daily limit is reached: no upload is tried for this long
LIMIT_TELL = timedelta(hours=12)      # ...which you're told only if a Short's time is this close
SIGNIN_WAIT = timedelta(minutes=30)    # YouTube's sign-in doesn't work: the same
UPLOAD_STALE = timedelta(minutes=30)   # "going to YouTube" for longer: that run was cut off
PREPARE = timedelta(minutes=25)        # a Reel is got ready this long before its slot
YOUTUBE_LAG = timedelta(minutes=3)     # YouTube may be this late making a Short public; then it's asked to do it now
REEL_WAITS = (2, 5, 10, 20, 30, 60, 120, 240)  # minutes before the next try of a Reel, by try (the last one repeats)
REEL_DAYS = 2                          # a Reel not posted within this long after its slot is given up
READY_FOR = timedelta(hours=20)        # a Reel got ready is good for this long (Instagram drops it after 24 hours)
POSTING_STALE = timedelta(minutes=10)  # a Reel being published for longer: that run was cut off
DOWN_RECHECK = timedelta(minutes=30)   # while Meta refuses Instagram's connection, it's asked again this often
DOWN_RETELL = timedelta(hours=24)      # ...and you're told again this often
TELL_AGAIN = timedelta(hours=24)       # the same trouble is told once in this long
WAITING = ("planned", "making", "scheduled")  # a Short with a day: stored; going to YouTube; there, or public already
PARTS = ("metadata", "youtube", "instagram", "shelf", "thumbnail.at")  # what this file reads of a Short's plan (not its picture)
ASK_AGAIN = 20                         # seconds: a video YouTube doesn't seem to have is asked for once more after this
_reels = threading.RLock()


def surely(work, *args, **kwargs):
    """What just happened to a Short, saved even if the database is away for a while: saying the same thing twice is
    harmless, forgetting that a Reel went up isn't."""
    for pause in (5, 15, 30, 60, 120, 240, 480, None):
        try:
            return work(*args, **kwargs)
        except Exception as e:
            if pause is None or not db.dropped(e):
                raise
            common.wait(pause)


def _save(video_id: int, **fields) -> None:
    surely(db.update_video, video_id, **fields)


def _set(video_id: int, part: str, **changes) -> dict:
    """Changes one part of a Short's plan ("instagram", "youtube"; None takes a key away); returns that part."""
    def change(plan: dict) -> dict:
        return {**plan, part: {k: v for k, v in {**(plan.get(part) or {}), **changes}.items() if v is not None}}
    return surely(db.change_plan, video_id, change)[part]


def paused() -> bool:
    """The dashboard's Pause switch, or the PAUSED variable (GitHub's and .env's)."""
    return common.is_true("PAUSED") or db.paused()


def _title(row: dict) -> str:
    return (row["plan"].get("metadata") or {}).get("title") or f"#{row['id']}"


def _reel(row: dict) -> dict:
    return row["plan"].get("instagram") or {}


def _minutes(waits: tuple[int, ...], tries: int) -> int:
    return waits[min(max(tries, 1), len(waits)) - 1]


def trouble(key: str, text: str, progress=log) -> str | None:
    """Something you should know: the text, or None if you were told the same within TELL_AGAIN."""
    progress(f"Trouble: {text}")
    told = db.latest_note("told") or {}
    if (told.get(key) or "") > db.now_iso(-TELL_AGAIN):
        return None
    fresh = {k: v for k, v in told.items() if v > db.now_iso(-timedelta(days=7))}
    db.keep_note("told", {**fresh, key: db.now_iso()})
    notify.run(f"⚠️ {text}")
    return text


# --- YouTube -------------------------------------------------------------------------------------------------

def uploads_wait() -> str:
    """Until when no upload is tried, because YouTube refused the last one whatever the video ("" when it's not so)."""
    until = (db.latest_note("uploads_wait") or {}).get("until") or ""
    return until if until > db.now_iso() else ""


def hand_over(progress=log) -> dict:
    """Every stored Short to YouTube, by day: {"uploaded": [...], "trouble": [...]}."""
    now = common.utcnow()
    if uploads_wait():
        return {"uploaded": [], "trouble": []}
    for row in db.release_stale(slots.iso(now - UPLOAD_STALE)):
        progress(f"Short #{row['id']}'s upload was cut off; it's tried again")
    done, troubles = [], []
    for row in db.queue("planned", parts=PARTS):
        slot, last = slots.parse(row["slot"]), row["plan"].get("youtube") or {}
        if paused():
            break
        if (last.get("retry_at") or "") > db.now_iso():
            continue
        if now - slot > LATE:
            slot = next(shelf.free_slots())
            if not db.move(row["id"], row["slot"], slots.iso(slot)):
                continue  # (another run has it)
            progress(f"Short #{row['id']} missed its day; it goes up {slots.shown(slot)}")
        if not db.claim(row["id"], slots.iso(slot)):
            if any(r["slot"] == slots.iso(slot) and r["id"] != row["id"] for r in db.queue("making", "scheduled", since=slots.iso(slot), parts=())):
                other = next(shelf.free_slots())
                if db.move(row["id"], slots.iso(slot), slots.iso(other)):
                    progress(f"Short #{row['id']}'s day was taken; it goes up {slots.shown(other)}")
            continue  # (or another run has it)
        row = db.get_video(row["id"])
        try:
            done.append(act("publisher", f"Short #{row['id']} to YouTube", upload, row, progress=progress))
        except youtube_upload.UploadLimit as e:  # (not its fault, and the rest would be refused too)
            _back(row, e, int(last.get("tries") or 0))
            db.keep_note("uploads_wait", {"until": db.now_iso(LIMIT_WAIT), "why": str(e)[:200]})
            progress(f"YouTube takes no more uploads for now: {e}")
            if slot - common.utcnow() < LIMIT_TELL:
                troubles.append(trouble("limit", f"YouTube takes no more uploads for now, and \"{_title(row)}\" is due "
                                                 f"{slots.shown(slot)}. It's tried again every {LIMIT_WAIT.seconds // 3600} hours. ({e})", progress))
            break
        except Exception as e:
            tries, away = int(last.get("tries") or 0) + 1, isinstance(e, youtube_auth.YouTubeAuthError)
            _back(row, e, tries)
            if away or tries >= 3 or slot - common.utcnow() < timedelta(hours=2):
                troubles.append(trouble("signin" if away else f"upload-{row['id']}",
                                        f"YouTube didn't take \"{_title(row)}\" ({slots.shown(slot)}) yet: {str(e)[:200]}", progress))
            if away:
                db.keep_note("uploads_wait", {"until": db.now_iso(SIGNIN_WAIT), "why": str(e)[:200]})
                break
    if done and paused():  # (Pause was pressed while one was on its way: YouTube has a time for it that nobody took off)
        hold_all(progress)
    return {"uploaded": done, "trouble": [t for t in troubles if t]}


def _back(row: dict, error: Exception, tries: int) -> None:
    """An upload that didn't work: the Short waits, its day kept (unless YouTube has it after all: only the note about
    it failed)."""
    now = db.get_video(row["id"])
    if now["status"] == "making":
        wait = timedelta(minutes=_minutes(UPLOAD_WAITS, tries))
        _set(row["id"], "youtube", tries=tries, retry_at=db.now_iso(wait))
        _save(row["id"], status="planned", claimed_at=None, attempts=now["attempts"] + 1, error=str(error)[:300])


def upload(row: dict, progress=log) -> dict:
    """One Short (claimed for its slot) to YouTube, private until its slot; public at once if that's now or past."""
    video_id, plan, slot = row["id"], row["plan"], slots.parse(row["slot"])
    meta, cfg = plan["metadata"], load_config()["metadata"]
    live = slot - common.utcnow() <= GO_LIVE_MARGIN
    at = db.now_iso() if live else row["slot"]
    youtube_id = youtube_upload.mine(meta["title"]) if row["attempts"] else None
    if youtube_id:
        progress(f"YouTube has Short #{video_id} already (an earlier run was cut off)")
        if live:
            youtube_upload.publish_now(youtube_id)
        else:
            youtube_upload.reschedule(youtube_id, at)
    else:
        file = shelf.get(plan["shelf"]["video"], tmp_path("post", f"{video_id}.mp4"))
        progress(f"Uploading Short #{video_id} to YouTube, " + ("public right away" if live else f"for {slots.shown(slot)}"))
        youtube_id = youtube_upload.run(file, meta["title"], meta["description"], meta["tags"], publish_at=None if live else at,
                                        public=live, category_id=cfg["category_id"], language=cfg["language"],
                                        synthetic_media=False)["id"]
        file.unlink(missing_ok=True)
    _save(video_id, status="scheduled", youtube_id=youtube_id, publish_at=at, claimed_at=None, error=None)
    try:
        wide = shelf.get(plan["shelf"]["wide"], tmp_path("post", f"{video_id}-wide.jpg"))
        image = youtube_upload.set_thumbnail(youtube_id, wide)
        wide.unlink(missing_ok=True)
    except Exception as e:  # (YouTube then shows a frame of its own choice)
        image = {"set": False, "why": str(e)[:200]}
    _set(video_id, "youtube", thumbnail=image, uploaded_at=db.now_iso(), tries=None, retry_at=None)
    return {"video_id": video_id, "youtube_id": youtube_id, "title": meta["title"], "slot": row["slot"], "live_now": live}


def _there(youtube_ids: list[str]) -> dict[str, dict]:
    """How these videos stand on YouTube (youtube_upload.statuses); one it doesn't seem to have is asked for once more:
    it's only gone if YouTube says so twice."""
    found = youtube_upload.statuses(youtube_ids)
    if missing := [i for i in youtube_ids if i not in found]:
        common.wait(ASK_AGAIN)
        found = {**found, **youtube_upload.statuses(missing)}
    return found


def check_live(progress=log) -> list[str]:
    """Whether the Shorts whose time just came are public on YouTube; one YouTube forgot is made public now. One you
    took back in YouTube Studio is noted, and gets no Reel. Returns what you should know."""
    now, troubles = common.utcnow(), []
    rows = [r for r in db.queue("scheduled", since=slots.iso(now - timedelta(hours=26)), parts=PARTS)
            if r["youtube_id"] and r["publish_at"] <= slots.iso(now - YOUTUBE_LAG) and not (r["plan"].get("youtube") or {}).get("live")]
    seen = _there([r["youtube_id"] for r in rows]) if rows else {}
    for row in rows:
        there = seen.get(row["youtube_id"])
        if there and there["upload"] in ("rejected", "failed"):
            why = there.get("why") or there["upload"]
            _save(row["id"], status="failed", error=f"YouTube refused it: {why}")
            troubles.append(trouble(f"rejected-{row['id']}", f"YouTube refused \"{_title(row)}\": {why}", progress))
        elif there and there["privacy"] == "public":
            _set(row["id"], "youtube", live=True)
        elif there and there["publish_at"]:
            progress(f"YouTube is late with Short #{row['id']}: making it public now")
            youtube_upload.publish_now(row["youtube_id"])
            _set(row["id"], "youtube", live=True)
        else:
            took_back(row["id"], "stopped" if there else "deleted", "on YouTube")
            progress(f"Short #{row['id']} was {'made private' if there else 'deleted'} on YouTube")
    return [t for t in troubles if t]


def took_back(video_id: int, status: str, where: str) -> None:
    """A Short you stopped or deleted: off the schedule, its day free, its Reel too unless that's posted."""
    row = db.get_video(video_id)
    was = {"at": db.now_iso(), "slot": row["slot"], "publish_at": row["publish_at"]}
    db.update_video(video_id, status=status, slot=None, publish_at=None)
    _set(video_id, status, **was)
    cancel_reel(video_id, because=f"{status} {where}")


# --- Pause and Resume -------------------------------------------------------------------------------------------

def hold_all(progress=log) -> dict:
    """Pause: every Short YouTube would still make public by itself is taken off its schedule (private, no time).
    {"held": [ids], "failed": [ids]}; one YouTube didn't change is tried again by the next run in the cloud."""
    held, failed = [], []
    for row in db.queue("scheduled", since=db.now_iso(), parts=()):
        if (row["publish_at"] or "") <= db.now_iso():
            continue  # (public already: your Post now)
        try:
            gone = youtube_upload.unschedule(row["youtube_id"]).get("gone")
        except Exception as e:
            progress(f"YouTube didn't take Short #{row['id']} off its schedule: {str(e)[:200]}")
            failed.append(row["id"])
            continue
        if gone:
            took_back(row["id"], "deleted", "on YouTube")
        else:
            db.update_video(row["id"], status="held", publish_at=None)
            held.append(row["id"])
    if held:
        progress(f"{len(held)} Shorts taken off YouTube's schedule until you resume")
    return {"held": held, "failed": failed}


def give_days(progress=log) -> dict:
    """Resume: the held Shorts, and the stored ones YouTube doesn't have yet, take the next free days in their old
    order. {"given": [ids], "failed": [ids]}; one YouTube didn't change is tried again by the next run in the cloud."""
    rows = db.queue("held", "planned", parts=())
    if not any(r["status"] == "held" or r["slot"] < db.now_iso() for r in rows):
        return {"given": [], "failed": []}
    sched, taken = slots.plan(), {r["slot"] for r in db.queue("making", "scheduled", since=db.now_iso(), parts=())}
    free = (s for s in slots.after(common.utcnow() + shelf.FIRST_AHEAD, sched) if slots.iso(s) not in taken)
    given, failed = [], []
    for row in rows:
        slot = slots.iso(next(free))
        if row["status"] == "planned":
            db.move(row["id"], row["slot"], slot)
            continue
        try:
            gone = youtube_upload.reschedule(row["youtube_id"], slot).get("gone")
        except Exception as e:
            progress(f"YouTube didn't take Short #{row['id']}'s new day: {str(e)[:200]}")
            db.update_video(row["id"], slot=slot, error=str(e)[:300])
            failed.append(row["id"])
            continue
        if gone:
            took_back(row["id"], "deleted", "on YouTube")
        else:
            db.update_video(row["id"], status="scheduled", slot=slot, publish_at=slot, error=None)
            given.append(row["id"])
            progress(f"Short #{row['id']}: {slots.shown(slot)}")
    return {"given": given, "failed": failed}


# --- Instagram: the connection -----------------------------------------------------------------------------------

def reels_switch() -> bool:
    """The dashboard's Reels switch, kept in the database so it counts in the cloud at once (until you've touched it:
    instagram.enabled in config/channel.yaml)."""
    note = db.latest_note("reels") or {}
    return bool(note["on"] if "on" in note else (load_config().get("instagram") or {}).get("enabled"))


def switch_reels(on: bool, until_connected: bool = False) -> None:
    """until_connected: off because Instagram was disconnected, so connecting again puts it back on (reconnected)."""
    db.keep_note("reels", {"on": bool(on), "at": db.now_iso(), **({"until_connected": True} if until_connected else {})})


def reels_on() -> bool:
    return reels_switch() and instagram.is_configured()


def instagram_down() -> dict | None:
    """While Meta refuses Instagram's connection (no Reel can go up): since when, why in Meta's words, and when it was
    last asked ("checked"). None while it works."""
    note = db.latest_note("instagram_down") or {}
    return note if note.get("since") else None


def _hold_reels(until: str | None) -> list[int]:
    """Every Reel still to post waits until `until` (None: it's due at its slot) with its tries back to none, and one
    given up only because Meta refused the connection comes back: a refused connection isn't its video's fault."""
    held = []
    for row in db.queue(*WAITING, since=db.now_iso(-timedelta(days=REEL_DAYS)), parts=PARTS):
        reel = _reel(row)
        if reel.get("status") == "pending" or (reel.get("status") == "failed" and instagram.refused_connection(reel.get("error"))):
            _set(row["id"], "instagram", status="pending", tries=0, retry_at=until)
            held.append(row["id"])
    return held


def down_message(down: dict) -> str:
    """What you're told while Meta refuses Instagram's connection."""
    return (f"Instagram has taken no Reels since {slots.shown(down['since'])}: Meta refuses the connection ({down['error']}). "
            f"The Reels wait (up to {REEL_DAYS} days after their slot) and go up by themselves once it works again. To fix it: "
            "developers.facebook.com, My Apps, your app: it shows whether Meta blocked or restricted it, and why. With a new app "
            "or token, connect Instagram again on the dashboard's Channels page (workflows/setup_accounts.md, Instagram).")


def _went_down(error, progress=log) -> dict:
    """Meta refused the connection: recorded (instagram_down), and every Reel waits until it's asked again after
    DOWN_RECHECK."""
    with _reels:
        before = instagram_down()
        down = {**(before or {"since": db.now_iso()}), "error": str(error)[:300], "checked": db.now_iso()}
        db.keep_note("instagram_down", down)
        _hold_reels(db.now_iso(DOWN_RECHECK))
    if not before:
        progress(f"Meta refuses Instagram's connection ({str(error)[:200]}): every Reel waits for it")
    return down


def _tell_down(down: dict) -> str | None:
    """The message, if you haven't been told for DOWN_RETELL (now marked told)."""
    with _reels:
        if (down.get("told") or "") > db.now_iso(-DOWN_RETELL):
            return None
        db.keep_note("instagram_down", {**down, "told": db.now_iso()})
    text = down_message(down)
    notify.run(f"⚠️ {text}")
    return text


def _came_back(progress=log) -> None:
    """A Reel went up while the connection was recorded as refused: it works again, and the Reels that waited are due."""
    with _reels:
        down = instagram_down()
        if not down:
            return
        db.keep_note("instagram_down", {"since": None, "was": down, "back": db.now_iso()})
        _hold_reels(None)
    progress("Instagram takes Reels again")
    notify.run(f"✅ Instagram takes Reels again (refused since {slots.shown(down['since'])}).")


def upload_again() -> None:
    """You connected YouTube again: the Shorts waiting for it are tried at once."""
    db.keep_note("uploads_wait", {"until": ""})


def reconnected() -> None:
    """You connected Instagram again: if its connection was refused, the Reels waiting for it try again at once with
    the new token (not DOWN_RECHECK after the last ask). The Reels that Disconnect switched off are on again."""
    if (db.latest_note("reels") or {}).get("until_connected"):
        switch_reels(True)
    with _reels:
        if down := instagram_down():
            db.keep_note("instagram_down", {**down, "checked": ""})
            _hold_reels(None)


def _still_refused(progress=log) -> dict | None:
    """Whether a Reel must still wait for Instagram's connection: while it's recorded as refused, until DOWN_RECHECK
    after it was last asked; then one harmless read asks again. Still refused: every Reel waits on. The read works (or
    can't tell): this Reel tries for real (None), and once one goes up the others follow (_came_back)."""
    down = instagram_down()
    if not down:
        return None
    if (down.get("checked") or "") > db.now_iso(-DOWN_RECHECK):
        return down
    try:
        why = instagram.check()
    except Exception:  # (Meta unreachable, or another answer)
        return None
    return _went_down(why, progress) if why else None


# --- Instagram: the Reels ------------------------------------------------------------------------------------------

def reels_to_do(until: datetime) -> list[dict]:
    """Shorts whose Reel is still to post and whose slot comes by `until`, by day (one whose publishing was cut off is
    among them)."""
    if not reels_on():
        return []
    since = slots.iso(common.utcnow() - timedelta(days=REEL_DAYS))
    return [r for r in db.queue(*WAITING, since=since, parts=PARTS) if r["slot"] <= slots.iso(until) and _reel(r).get("status") in ("pending", "posting")]


def reel_try_at(row: dict) -> str:
    """When a Reel that failed is tried again ("" if it didn't fail)."""
    return _reel(row).get("retry_at") or ""


def expire_reels(progress=log) -> list[str]:
    """Reels still not posted REEL_DAYS after their slot: given up. Returns what you should know."""
    cutoff, troubles = slots.iso(common.utcnow() - timedelta(days=REEL_DAYS)), []
    for row in db.queue("scheduled", since=slots.iso(common.utcnow() - timedelta(days=30)), parts=PARTS):
        reel = _reel(row)
        if row["slot"] < cutoff and reel.get("status") in ("pending", "posting"):
            _set(row["id"], "instagram", status="failed", posting_at=None, retry_at=None)
            troubles.append(trouble(f"reel-{row['id']}", f"The Reel of \"{_title(row)}\" couldn't be posted in {REEL_DAYS} days: "
                                                         f"{reel.get('error') or 'no run was there'}", progress))
    return [t for t in troubles if t]


def _get_ready(row: dict, progress) -> str:
    """The Reel's container, processed and ready to publish: the one got ready before, or a new one."""
    reel, plan = _reel(row), row["plan"]
    if reel.get("container") and (reel.get("ready_at") or "") > db.now_iso(-READY_FOR):
        return reel["container"]
    copy = shelf.get(plan["shelf"]["reel"], tmp_path("post", f"{row['id']}-reel.mp4"))
    ready = instagram.prepare(copy, plan["metadata"]["caption"], float((plan.get("thumbnail") or {}).get("at") or 0), progress)
    copy.unlink(missing_ok=True)
    _set(row["id"], "instagram", container=ready["container"], ready_at=db.now_iso(),
         link_refused=(ready.get("link_refused") or "")[:300] or None)
    return ready["container"]


def _vetoed(row: dict) -> bool:
    """Whether you took the Short back on YouTube itself (deleted, or made private without a time). One YouTube doesn't
    have yet, or can't be asked about, isn't."""
    if not row["youtube_id"]:
        return False
    try:
        there = _there([row["youtube_id"]]).get(row["youtube_id"])
    except Exception:
        return False
    return not there or (there["privacy"] != "public" and not there["publish_at"])


def post_reel(row: dict, progress=log, now: bool = False) -> dict:
    """A Short's Reel: got ready, then published when its slot comes (`now`: at once, your Post now). Returns what came
    of it: {"instagram": "posted", "pending" (tried again later), "posting" (another run has it), "skipped"...,
    "trouble": what you should know}."""
    video_id, slot = row["id"], slots.parse(row["slot"]) if row["slot"] else common.utcnow()
    result = {"video_id": video_id, "title": _title(row)}
    if not now and (down := _still_refused(progress)):
        return {**result, "instagram": "pending", "trouble": _tell_down(down)}
    try:
        reel = _reel(row)
        if reel.get("status") == "posting":  # (a run, or Instagram's answer, was lost while it was published)
            if (reel.get("posting_at") or "") > db.now_iso(-POSTING_STALE):
                return {**result, "instagram": "posting"}
            if up := instagram.went_up(reel["container"], row["plan"]["metadata"]["caption"]):
                return {**result, **_posted(row, up, progress)}
            _set(video_id, "instagram", status="pending", container=None, ready_at=None, posting_at=None)
            row = db.get_video(video_id)
        container = _get_ready(row, progress)
        if not now and (ahead := (slot - common.utcnow()).total_seconds()) > 0:
            progress(f"The Reel of Short #{video_id} is ready; it goes up {slots.shown(slot)}")
            common.wait(ahead)
        if not (key := db.take(video_id, POSTING_STALE)):
            return {**result, "instagram": "posting"}
        try:
            row = db.get_video(video_id)  # (as it is now: you may have stopped it meanwhile)
            state = _reel(row).get("status")
            if state in ("posted", "posting") or (not now and (state != "pending" or row["status"] not in WAITING)):
                return {**result, "instagram": state or "skipped"}  # ("posting": another run was cut off; Instagram is asked first)
            if not now and (row["slot"] or "") > db.now_iso():
                return {**result, "instagram": "pending"}  # (it was given another day meanwhile)
            if not now and paused():
                return {**result, "instagram": "pending", "paused": True}
            if not now and _vetoed(row):
                _set(video_id, "instagram", status="skipped", error="you took it back on YouTube", retry_at=None)
                return {**result, "instagram": "skipped"}
            _set(video_id, "instagram", status="posting", container=container, posting_at=db.now_iso())
            return {**result, **_posted(row, instagram.go(container), progress)}
        finally:
            surely(db.give_back, video_id, key)
    except Exception as e:
        if db.dropped(e):
            raise
        return {**result, **_not_posted(video_id, e, now, progress)}


def _posted(row: dict, up: dict, progress) -> dict:
    _set(row["id"], "instagram", status="posted", id=up.get("id"), url=up.get("url"), posted_at=db.now_iso(), error=None,
         retry_at=None, posting_at=None, container=None, ready_at=None)
    progress(f"On Instagram now: {_title(row)}")
    notify.run(f"\U0001F4F8 On Instagram now: {_title(row)}" + (f"\n{up['url']}" if up.get("url") else ""))
    _came_back(progress)
    return {"instagram": "posted", "url": up.get("url")}


def _not_posted(video_id: int, error: Exception, now: bool, progress) -> dict:
    """A try that didn't work: tried again later, or your Post now's error. One whose answer was lost while it was being
    published stays "posting", so that Instagram is asked first whether it went up."""
    reel, text = _reel(db.get_video(video_id)), str(error)[:300]
    if reel.get("status") == "posted":  # (only something after it failed)
        return {"instagram": "posted", "url": reel.get("url")}
    if isinstance(error, instagram.Disconnected):
        _set(video_id, "instagram", status="pending", error=text, posting_at=None)
        down = _went_down(error, progress)
        if now:
            raise RuntimeError(f"Meta refuses Instagram's connection ({text}). Connect Instagram again on the Channels page; if "
                               "that doesn't help, developers.facebook.com shows whether Meta blocked your app") from error
        return {"instagram": "pending", "trouble": _tell_down(down)}
    tries = int(reel.get("tries") or 0) + (0 if now else 1)
    wait, lost = _minutes(REEL_WAITS, tries), reel.get("status") == "posting"
    _set(video_id, "instagram", status="posting" if lost else reel.get("status") or "pending", error=text, tries=tries,
         retry_at=db.now_iso(timedelta(minutes=wait)), posting_at=None, link_refused=(getattr(error, "link_refused", None) or "")[:300] or None,
         **({} if lost else {"container": None, "ready_at": None}))
    if now:
        raise RuntimeError(f"Instagram didn't take it: {text}") from error
    progress(f"Instagram didn't take Short #{video_id}'s Reel ({text}); trying again in {wait} minutes")
    return {"instagram": "pending", "error": text}


def cancel_reel(video_id: int, because: str = "you took it off") -> bool:
    """Takes a Reel that isn't posted off the schedule. False if there's none to take off (none, or posted already)."""
    with _reels:
        if _reel(db.get_video(video_id)).get("status") not in ("pending", "failed", "skipped"):
            return False
        _set(video_id, "instagram", status="cancelled", because=because, cancelled_at=db.now_iso(), retry_at=None)
        return True


def drop_reel(video_id: int) -> dict:
    """Your Delete on a Short's Instagram side: a posted Reel is deleted from Instagram; one not posted yet is taken off
    (cancel_reel). ValueError if there's neither; InstagramError if Instagram refuses."""
    reel = _reel(db.get_video(video_id))
    if reel.get("status") == "posted" and reel.get("id"):
        done = instagram.delete(reel["id"])
        _set(video_id, "instagram", status="deleted", deleted_at=db.now_iso())
        return {"video_id": video_id, "instagram": "deleted", **done}
    if cancel_reel(video_id):
        return {"video_id": video_id, "instagram": "cancelled"}
    raise ValueError("There's no Reel to delete or take off.")


# --- the dashboard's Queue ------------------------------------------------------------------------------------------

def platforms(row: dict, live: dict | None = None) -> dict:
    """Where a Short stands on YouTube and on Instagram, and which of your buttons work there now (the dashboard's
    actions check the same). `live`: what YouTube said just now about the videos it was asked about
    (youtube_upload.statuses; None for one it doesn't have any more), to notice changes made in YouTube Studio."""
    now, yid, status = db.now_iso(), row["youtube_id"], row["status"]
    public = status == "scheduled" and bool(row["publish_at"]) and row["publish_at"] <= now
    yt = {"state": "public" if public else {"planned": "stored", "making": "uploading"}.get(status, status),
          "at": row["publish_at"] or row["slot"], "url": None, "error": row["error"] if status in ("planned", "failed", "held") else None}
    if live is not None and yid in live and status == "scheduled":
        seen = live[yid]
        if not seen:
            yt["state"] = "gone"  # (deleted in YouTube Studio)
        elif seen["upload"] in ("rejected", "failed"):
            yt.update(state="rejected", error=seen.get("why"))
        elif seen["privacy"] == "public":
            yt["state"] = "public"
        elif not seen.get("publish_at"):
            yt["state"] = "hidden"  # (made private in YouTube Studio)
    there = bool(yid) and yt["state"] not in ("gone", "deleted")
    if there:
        yt["url"] = f"https://youtube.com/shorts/{yid}" if yt["state"] == "public" else f"https://studio.youtube.com/video/{yid}/edit"
    yt["can"] = {"open": there, "now": there and status in ("scheduled", "held") and yt["state"] not in ("public", "rejected"),
                 "stop": status in ("scheduled", "held", "planned") and yt["state"] != "public",
                 "delete": status in ("scheduled", "held", "planned", "stopped")}
    reel, connected = _reel(row), instagram.is_configured()
    state = reel.get("status") or "none"
    because = reel.get("because")
    if state == "pending" and status == "held":
        state = "held"
    elif state == "pending" and status == "failed":
        state, because = "cancelled", "YouTube refused the Short"
    elif state == "pending":
        state = "waiting" if (row["slot"] or "") > now else "retry" if (reel.get("retry_at") or "") > now else "due"
    username = env("INSTAGRAM_USERNAME")
    ig = {"state": state, "at": row["slot"], "url": reel.get("url"), "error": reel.get("error"), "retry_at": reel.get("retry_at"),
          "posted_at": reel.get("posted_at"), "because": because,
          "profile": f"https://www.instagram.com/{username}/" if username else None,
          "can": {"open": state == "posted" and bool(reel.get("url") or username),
                  "now": connected and bool(row["plan"].get("shelf"))
                  and state in ("waiting", "due", "retry", "held", "failed", "skipped", "cancelled"),
                  "delete": (state == "posted" and connected and bool(reel.get("id")))
                  or state in ("waiting", "due", "retry", "held", "failed", "skipped")}}
    return {"youtube": yt, "instagram": ig}


def run_instagram(row: dict, progress=log, now: bool = False) -> dict:
    return act("publisher", f"Reel for Short #{row['id']}" + (" (Post now)" if now else ""), post_reel, row, progress=progress, now=now)
