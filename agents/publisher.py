"""
Agent 6, Publisher: puts each case on YouTube in its posting slot (YouTube only: no Instagram, your choice of
2026-12-30).

It takes the oldest case that's ready: approved, or never needing approval (with cases.approval off
in the settings, as now, it approves news and politics itself: auto_approve), and not held by the
Reviewer. Its video must have passed the Reviewer (Agent 5): without a reviewed video, the Animator
makes it and the Reviewer reviews it first, fixes included (agents/reviewer.py, reviewed()). If
Gemini's voice is out, the case goes back to the queue untouched and waits for it (no other voice
reads him). A video the Reviewer turns down after the fixes is never posted as it is: the slot goes to the
next case, and it's made again by itself until it passes (agents/reviewer.py hold()), then takes a slot.

YouTube: uploaded as private with the slot as its publish time, so YouTube makes it public on the
minute; a slot only minutes away, or already passed, goes up public at once. Category Education, "not
made for kids", no synthetic-media label (a drawn host, real footage, real photos and charts aren't
realistic synthetic footage). Then its thumbnail: the Animator's wide one (16:9), which YouTube
shows in YouTube Studio, search on computers, shared links and embeds (verified channels only). The
Shorts tab and feed show a frame YouTube picks from the video: custom Shorts covers are only for
YouTube Partner Program channels (since 2026-07-24), set in YouTube Studio on a computer, not
through the API.

Beside each Short the Schedule page shows where it stands on YouTube (platforms()) with your buttons: Open,
Post now (public at once; its slot stays its own), Stop, Delete (public or not).

The description is put together here, so its credits always match the final video: the Writer's
summary, the sources the script's facts came from, the photos, stock clips and archive films it shows
(stock clips are marked as illustrative; NASA is credited without suggesting it endorses anything),
part 1's link for a follow-up, the music's credit line, and the hashtags, of which any the Analyst's
numbers show doing clearly worse than usual are dropped. Once a Short is up, its clips count as used,
so no later case shows them again. On a failed upload the case goes back to the queue for one more
try (its reviewed video kept), then counts as failed. Until it goes public you can still delete it in
YouTube Studio: that's the veto.

Usage:
    python tools/jobs.py publish        # Agent 6 uploads the oldest ready case into the next open slot
"""

from datetime import datetime, timedelta, timezone

import db
import kept
import notify
import short_render
import slots
import text_clean
import youtube_upload
from agents import animator, reviewer
from agents.base import act, log, playbook
from common import TMP_DIR, load_config

GO_LIVE_MARGIN = timedelta(minutes=3)  # closer than this to its slot, a Short is uploaded as public right away
MAX_SOURCES = 6
MAX_HASHTAGS = 30                      # (more and YouTube ignores them all)
WEAK_HASHTAG = 0.7                     # a hashtag this far below the channel's usual views is dropped
STUDIO_GRACE = timedelta(minutes=5)    # still private this long after its time: made private in YouTube Studio


def choose() -> dict | None:
    """The case that takes the next slot: the oldest one ready to go up."""
    return db.next_planned()


def approve(video_id: int, by: str = "you") -> dict:
    """The OK for a case that waits for it (news and politics): yours from the Studio, or the Publisher's own."""
    row = db.get_video(video_id)
    if not row or row["status"] != "planned" or row["plan"].get("approval") != "waiting":
        raise ValueError(f"Short #{video_id} isn't waiting for approval")
    db.update_video(video_id, plan={**row["plan"], "approval": "approved", "approved_at": db.now_iso(), "approved_by": by})
    return {"video_id": video_id, "approved": True}


def auto_approve(progress=log) -> list[int]:
    """The Publisher approves, by itself, every waiting case whose reason to wait is switched off in the settings
    (cases.approval: false for news and for politics means no case waits for anyone). Runs with every check."""
    approval = load_config()["cases"].get("approval") or {}
    approved = []
    for v in db.planned_videos():
        brief = v["plan"].get("brief") or {}
        if v["plan"].get("approval") != "waiting":
            continue
        still = ((brief.get("category") == "trending" and approval.get("trending", True))
                 or (brief.get("political") and approval.get("politics", True)))
        if not still:
            approve(v["id"], by="publisher")
            approved.append(v["id"])
            progress(f"The Publisher approved case #{v['id']} itself")
    return approved


def shown(plan: dict) -> dict[str, list[dict]]:
    """The pack's photos, stock clips and archive films that the script puts on screen, in order."""
    pack, lines = plan.get("research") or {}, (plan.get("script") or {}).get("lines") or []
    names = [v for line in lines for v in line.get("visuals") or []]
    if not names:  # v4 cases: one visual per line
        names = [line["visual"] for line in lines if line.get("visual")]
    out = {}
    for kind, key in (("photo", "images"), ("footage", "footage"), ("archive", "archive")):
        ids = list(dict.fromkeys(n.split(":", 1)[1] for n in names if n.startswith(f"{kind}:")))
        by_id = {x["id"]: x for x in pack.get(key) or []}
        out[kind] = [by_id[i] for i in ids if i in by_id]
    return out


def credits(plan: dict) -> dict:
    """The sources behind the facts the script uses, and the photos, clips and films it shows."""
    pack, lines = plan.get("research") or {}, (plan.get("script") or {}).get("lines") or []
    used_facts = {f for line in lines for f in line.get("facts") or []}
    by_fact = {f["id"]: f["source"] for f in pack.get("facts") or []}
    cited = {by_fact[f] for f in used_facts if f in by_fact}
    sources = [s for s in pack.get("sources") or [] if s["id"] in cited][:MAX_SOURCES]
    on_screen = shown(plan)
    return {"sources": sources, "photos": on_screen["photo"], "footage": on_screen["footage"],
            "archive": on_screen["archive"]}


def hashtags(tags: list[str]) -> list[str]:
    """The Writer's hashtags without any the playbook shows doing clearly worse than usual (never the channel's own
    base hashtags, and always at least two)."""
    lifts = (playbook().get("weights") or {}).get("hashtag") or {}
    base = set(load_config()["metadata"]["base_hashtags"])
    kept = [t for t in tags if t in base or lifts.get(t.lower(), 1.0) > WEAK_HASHTAG]
    return kept if len(kept) >= 2 else tags


def _named(text: str) -> str:
    """A name from a web page or a photo's details, as shown: no web addresses, no < or >, at most 120 characters."""
    return text_clean.no_brackets(text_clean.no_links(text))[:120]


def _source(s: dict) -> str:
    """A "Sources:" line; its address only if it's an ordinary page (text_clean.linkable)."""
    title, publisher = _named(s["title"]), _named(s.get("publisher") or "")
    link = s["url"] if text_clean.linkable(s["url"]) else ""
    if publisher and publisher != title:
        return f"- {publisher}: {title} {link}".rstrip()
    return f"- {title}: {link}" if link else f"- {title}"


def description(meta: dict, plan: dict, links: bool = True) -> str:
    """The description, credits included; without links, the sources are named but not linked."""
    parts = [meta.get("description") or ""]
    found = credits(plan)
    if found["sources"] and links:
        parts.append("Sources:\n" + "\n".join(_source(s) for s in found["sources"]))
    elif found["sources"]:
        parts.append("Sources: " + "; ".join(dict.fromkeys(_named(s.get("publisher") or s["title"])
                                                           for s in found["sources"])))
    if found["photos"]:
        parts.append("Photos (Wikimedia Commons):\n" + "\n".join(
            f"- {_named(p['title'])} by {_named(p['author'])}, {p['licence']}"
            + (f": {p['page']}" if text_clean.linkable(p["page"]) else "") for p in found["photos"]))
    if found["archive"]:
        parts.append("Archive footage:\n" + "\n".join(f"- {c['credit']}" for c in found["archive"]))
    if found["footage"]:
        parts.append("Stock footage (illustrative):\n" + "\n".join(f"- {c['credit']}" for c in found["footage"]))
    earlier = (plan.get("brief") or {}).get("follow_up_of")
    if earlier and links and (row := db.get_video(earlier)) and row.get("youtube_id"):
        parts.append(f"Part 1: https://youtube.com/shorts/{row['youtube_id']}")
    credit = short_render.music_credit(plan.get("music"))
    if credit:
        parts.append(credit)
    if meta.get("hashtags"):
        parts.append(" ".join(hashtags(meta["hashtags"])[:MAX_HASHTAGS]))
    return "\n\n".join(p.strip() for p in parts if p and p.strip())


def upload(row: dict, slot: datetime, sched: dict, progress=log) -> dict:
    """Uploads a case already claimed for `slot`, once its video has passed the Reviewer (made and reviewed now if
    needed). A case the Reviewer turns down gives the slot back, for the next case, and is made again by itself later
    (agents/reviewer.py hold()); nothing of it goes to YouTube meanwhile."""
    cfg = load_config()
    out = animator.preview_path(row["id"])
    when = slots.clock(slot, sched)
    _fetch_kept(row, progress)
    try:
        row = reviewer.reviewed(row, progress=progress, now=True)
        if not reviewer.passed(row["plan"]):
            db.update_video(row["id"], status="planned", slot=None, claimed_at=None)
            return {"skipped": f"the Reviewer turned case #{row['id']} down (it's made again by itself); the {when} "
                               "slot goes to the next case", "video_id": row["id"], "held": True}
        plan = row["plan"]
        meta = plan["metadata"]
        db.update_video(row["id"], claimed_at=db.now_iso())  # still alive: making and reviewing can take a while
        live_now = slot - datetime.now(timezone.utc) <= GO_LIVE_MARGIN
        there = youtube_upload.mine(meta["title"], row["created_at"]) if row["attempts"] else None  # (an earlier try
        if there:                                                                                   # may have got there)
            done = youtube_upload.publish_now(there) if live_now else youtube_upload.reschedule(there, slots.iso(slot))
            if done.get("gone"):
                there = None
            else:
                progress(f"YouTube has Short #{row['id']} already (an earlier try was cut off after sending it)")
                live_now = live_now or bool(done.get("public"))
                result = {"id": there, "url": f"https://youtube.com/shorts/{there}",
                          "studio_url": f"https://studio.youtube.com/video/{there}/edit"}
        if not there:
            progress("Uploading to YouTube, public right away" if live_now
                     else f"Uploading to YouTube, scheduled for {when}")
            result = youtube_upload.run(out, meta["title"], description(meta, plan), meta["tags"],
                                        publish_at=None if live_now else slots.iso(slot), public=live_now,
                                        category_id=cfg["metadata"]["category_id"], language=cfg["metadata"]["language"],
                                        synthetic_media=False)
    except (animator.Resting, youtube_upload.UploadLimit):  # not the case's fault: it waits for Gemini's voice,
        db.update_video(row["id"], status="planned", slot=None, claimed_at=None)  # Cloudflare's drawing or YouTube's
        raise                                                                     # daily upload limit, no try counted
    except Exception as e:
        attempts = row["attempts"] + 1
        status = "planned" if attempts < 2 else "failed"
        db.update_video(row["id"], status=status, attempts=attempts, error=str(e)[:500], slot=None, claimed_at=None)
        outcome = "it goes back to the queue for another try" if status == "planned" else "gave up after 2 tries"
        raise RuntimeError(f"Short #{row['id']} for {when} not uploaded ({outcome}): {e}") from e

    publish_at = slots.iso(datetime.now(timezone.utc)) if live_now else slots.iso(slot)
    db.update_video(row["id"], status="scheduled", youtube_id=result["id"], publish_at=publish_at, error=None)
    plan = {**plan, "youtube_thumbnail": _thumbnail(result["id"], row["id"], progress)}
    on_screen = shown(plan)
    db.mark_clips_used([c["key"] for c in on_screen["footage"] + on_screen["archive"] if c.get("key")])
    for clip in on_screen["footage"] + on_screen["archive"]:  # 50-150 MB a case; fetched again if ever needed
        (TMP_DIR / clip["file"]).unlink(missing_ok=True)
    animator.forget(row["id"])
    out.unlink(missing_ok=True)  # (YouTube has it now)
    db.update_video(row["id"], plan=plan)
    if live_now:
        notify.run(f"\U0001F3AC New case is live (the {when} slot):\n{meta['title']}\n{result['url']}")
    else:
        notify.run(f"\U0001F3AC New case goes live at {when}:\n{meta['title']}\n"
                   f"Watch, edit or delete it before then: {result['studio_url']}")
    return {"video_id": row["id"], "youtube_id": result["id"], "slot": slots.iso(slot), "publish_at": publish_at,
            "live_now": live_now, "title": meta["title"], "thumbnail": plan["youtube_thumbnail"].get("set")}


def kept_files(video_id: int) -> list:
    """A Short's files a cloud run keeps when it ends before the Short is uploaded: (name, file) for kept.keep_files."""
    return [(p.name, p) for p in (animator.preview_path(video_id), *animator.thumb_paths(video_id))]


def _fetch_kept(row: dict, progress=log) -> None:
    """In the cloud, a Short made and reviewed by an earlier run that ended before YouTube took it (its daily upload
    limit) is fetched from that run, with its thumbnails, so it isn't made again (another reading of his voice, more
    drawings). If it can't be, it's made again as before."""
    kept_by = row["plan"].get("kept_video") or {}
    out = animator.preview_path(row["id"])
    if (out.exists() or not kept_by.get("run") or not kept.in_cloud()
            or kept_by.get("render") != (row["plan"].get("render") or {}).get("id")):
        return
    try:
        kept.fetch(row["id"], kept_by["run"], out)
    except Exception as e:
        progress(f"Short #{row['id']}'s video kept by run {kept_by['run']} couldn't be fetched ({str(e)[:150]}): it's "
                 "made again")
        return
    for name, file in kept_files(row["id"])[1:]:
        try:
            kept.fetch_file(kept_by["run"], name, file)
        except Exception:  # (without its thumbnail, YouTube shows a frame it picks)
            pass
    progress(f"Short #{row['id']}'s video, made by run {kept_by['run']} before YouTube's upload limit, fetched from it")


def _thumbnail(youtube_id: str, video_id: int, progress=log) -> dict:
    """The Animator's thumbnail on the YouTube video, if YouTube takes it (never fails the upload). The wide one:
    YouTube puts a Short's custom thumbnail in its 16:9 places, where the tall cover came out small between blurred
    copies of itself (2026-10-27); the tall one is only used if there's no wide one."""
    cover, wide = animator.thumb_paths(video_id)
    image = wide if wide.exists() else cover
    if not image.exists():
        return {"set": False, "why": "no thumbnail was made"}
    try:
        done = youtube_upload.set_thumbnail(youtube_id, image)
    except Exception as e:
        done = {"set": False, "why": str(e)[:200]}
    if not done["set"]:
        progress(f"YouTube kept its own thumbnail ({done.get('why', '')[:120]})")
    return {**done, "image": "wide" if image == wide else "cover", "at": db.now_iso()}


def resend_thumbnail(video_id: int, progress=log) -> dict:
    """Puts a case's thumbnail on its YouTube video again (e.g. the wide one on a Short that got the tall one)."""
    row = db.get_video(video_id)
    if not row or not row["youtube_id"]:
        raise ValueError(f"Short #{video_id} isn't on YouTube")
    done = _thumbnail(row["youtube_id"], video_id, progress)
    db.update_video(video_id, plan={**db.get_video(video_id)["plan"], "youtube_thumbnail": done})
    return done


def platforms(row: dict, live: dict | None = None) -> dict:
    """Where a Short stands on YouTube, and which of your buttons work there now (the Schedule page; the dashboard's
    actions check the same). `live`: what YouTube said just now about the videos it was
    asked about (youtube_upload.statuses; None for one it doesn't have any more), to notice changes made in Studio."""
    now = db.now_iso()
    yid, status = row["youtube_id"], row["status"]
    public = status == "scheduled" and bool(row["publish_at"]) and row["publish_at"] <= now
    yt = {"state": "public" if public else status, "at": row["publish_at"], "url": None, "processing": False}
    if live is not None and yid in live and status == "scheduled":
        seen = live[yid]
        if not seen:
            yt["state"] = "gone"  # deleted in YouTube Studio
        elif seen["upload"] in ("rejected", "failed"):
            yt.update(state="rejected", why=seen.get("why"))
        elif seen["privacy"] == "public":
            yt["state"] = "public"  # (published early in YouTube Studio, if its time hasn't come)
        elif (public and row["publish_at"] < db.now_iso(-STUDIO_GRACE)) or (not public and not seen.get("publish_at")):
            yt.update(state="hidden", privacy=seen["privacy"])  # made private, or its publish time taken away, in Studio
        yt["processing"] = bool(seen) and seen["upload"] == "uploaded"
    there = bool(yid) and yt["state"] not in ("gone", "deleted")
    early = status == "scheduled" and not public
    if there:
        yt["url"] = (f"https://youtube.com/shorts/{yid}" if yt["state"] == "public"
                     else f"https://studio.youtube.com/video/{yid}/edit")
    yt["can"] = {"open": there, "now": early and there and yt["state"] not in ("public", "rejected"),
                 "stop": early and there, "delete": status == "scheduled" and bool(yid)}

    return {"youtube": yt}


def run(row: dict, slot: datetime, sched: dict, progress=log) -> dict:
    return act("publisher", f"Upload Short #{row['id']}", upload, row, slot, sched, progress=progress)
