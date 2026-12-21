"""
The dashboard: serves the page (index.html, app.css, app.js in this folder) and the
JSON API it calls.

Locally it's at http://localhost:8000 and answers only on this computer (asked by its own name, from its own
address: started on every address by mistake, it still refuses the rest of the network). On Vercel it's
switched off unless DASHBOARD_USERNAME and DASHBOARD_PASSWORD are set, the password 12 characters or more.
With both set (on Vercel, or in .env here too) it opens only after the sign-in page (/login): a browser stays
signed in for 30 days through a signed cookie, a new username or password signs every browser out, and ten
wrong tries from one address and that address is refused for ten minutes.
Nothing is made or posted by itself here: Claude makes the Shorts (tools/make/make_short.py) and the cloud posts them
(tools/post/jobs.py). This shows the queue, the numbers and the connections, with your buttons: Post now, Stop, Delete,
and the posting switch. What takes a while (Google's sign-in page, a Reel) runs in a background thread; the page
asks how it's going.
"""

import asyncio
import functools
import hashlib
import hmac
import ipaddress
import json
import os
import re
import sys
import threading
import time
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from string import Template
from urllib.parse import parse_qs, urlsplit

from dotenv import set_key
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse, Response

import cloud_secrets
import db
import instagram
import jobs
import notify
import shelf
import slots
import youtube_auth
import youtube_upload
import analyst
import publisher
from common import ON_VERCEL, ROOT, env, load_config, redact

UI_DIR = Path(__file__).resolve().parent
UI_FILES = {
    "app.css": (UI_DIR / "app.css", "text/css"),
    "app.js": (UI_DIR / "app.js", "text/javascript"),
}
LOCAL_HOSTS = {"localhost", "127.0.0.1", "[::1]"}
CLIENT_FILE = ROOT / "credentials.json"
MAX_CLIENT_FILE = 64 * 1024     # bytes: a Google OAuth client file is well under 1 KB
SHOWN_BACK = 14                 # days of posted Shorts on the Queue
MIN_PASSWORD = 12                # characters, at least, in the dashboard's password
MIN_STRENGTH = 4                 # zxcvbn's score (0-4) the password needs: 4 = 10^10 guesses or more
SESSION_COOKIE, SESSION_DAYS = "dashboard_session", 30  # a browser stays signed in this long (or until it signs out)
WRONG_TRIES, WRONG_FOR = 10, 600  # wrong sign-ins from one address within WRONG_FOR seconds before it's refused
WRONG_ALL = 30                    # ...and from all addresses together, before sign-in rests here for everyone
MAX_FORM = 8192                   # bytes, at most, in a sign-in form
_wrong: dict[str, list[float]] = {}  # (per server instance: Vercel may run a few, so it's a brake, not a wall;
_wrong_lock = threading.Lock()       # Vercel's firewall rate limit is the wall: workflows/setup_accounts.md step 7)
SIGN_IN_SAYS = {"wrong": ("bad", "Wrong username or password."),
                "wait": ("bad", f"Too many wrong tries from here. Try again in {WRONG_FOR // 60} minutes."),
                "busy": ("bad", f"Sign-in is resting after many wrong tries from around the internet. Try again in "
                                f"{WRONG_FOR // 60} minutes; browsers already signed in still work."),
                "out": ("ok", "You're signed out.")}


def _visitor(request: Request) -> str:
    """Who's asking, for counting wrong sign-ins: on Vercel the address in x-real-ip (Vercel sets it itself, so it
    can't be faked; here a request's own address). An IPv6 address counts with its whole /64, which one home or phone
    gets, so changing the rest of it wins no more tries."""
    who = (request.headers.get("x-real-ip") if ON_VERCEL else None) or (request.client.host if request.client else "?")
    try:
        ip = ipaddress.ip_address(who.strip())
    except ValueError:
        return who[:64]
    if ip.version == 6 and not ip.ipv4_mapped:
        return str(ipaddress.ip_network(f"{ip}/64", strict=False))
    return str(ip.ipv4_mapped if ip.version == 6 else ip)


def _from_here(request: Request) -> bool:
    """Whether the request came from this computer itself."""
    address = request.client.host if request.client else ""
    if address == "testclient":  # (the test suite's)
        return True
    try:
        ip = ipaddress.ip_address(address)
    except ValueError:
        return False
    return (ip.ipv4_mapped or ip).is_loopback if ip.version == 6 else ip.is_loopback


def _login() -> tuple[str, str] | None:
    """The dashboard's username and password (DASHBOARD_USERNAME, DASHBOARD_PASSWORD), when both are set."""
    user, password = (env("DASHBOARD_USERNAME") or "").strip(), env("DASHBOARD_PASSWORD") or ""
    return (user, password) if user and password else None


@functools.lru_cache(maxsize=4)
def _too_easy(user: str, password: str) -> str | None:
    """Why this password is too easy to guess, or None. zxcvbn knows common passwords, words, names, years, dates and
    keyboard patterns, and is told the username and the channel's names, so "Channel@2026" counts as guessable."""
    from zxcvbn import zxcvbn

    channel = load_config().get("channel") or {}
    known = [user, channel.get("name"), env("INSTAGRAM_USERNAME"), env("VERCEL_GIT_REPO_SLUG"),
             env("VERCEL_GIT_REPO_OWNER"), "professor", "dashboard", "control room"]
    result = zxcvbn(password[:100], user_inputs=[str(w) for w in known if w])
    if result["score"] >= MIN_STRENGTH:
        return None
    return (result["feedback"].get("warning") or "it follows a pattern people often use").rstrip(".")


def _open_here(request: Request) -> tuple[str, str] | None:
    """Whether the dashboard answers this request at all, and its login if it has one. Local: this computer only.
    Vercel: only with a login (the whole internet can try it). Only one of the two set, a password under MIN_PASSWORD
    characters, or one too easy to guess (_too_easy), keeps it off."""
    login = _login()
    half_set = not login and bool((env("DASHBOARD_USERNAME") or "").strip() or env("DASHBOARD_PASSWORD"))
    if ON_VERCEL:
        if not (login or half_set):
            raise HTTPException(404)
    elif request.headers.get("host", "").rsplit(":", 1)[0] not in LOCAL_HOSTS or not _from_here(request):
        raise HTTPException(403, "The dashboard only answers on localhost.")
    if half_set:
        raise HTTPException(503, "The dashboard is off: it needs both DASHBOARD_USERNAME and DASHBOARD_PASSWORD.")
    if login and len(login[1]) < MIN_PASSWORD:
        raise HTTPException(503, f"The dashboard is off: its password (DASHBOARD_PASSWORD) needs {MIN_PASSWORD} "
                                 "characters or more.")
    if login and (why := _too_easy(*login)):
        raise HTTPException(503, f"The dashboard is off: its password (DASHBOARD_PASSWORD) is too easy to guess "
                                 f"({why}). Choose a longer one, such as four or five unrelated words.")
    return login


def _same(given: str, wanted: str) -> bool:
    """Equal, compared in constant time over fixed-length digests, so not even the length shows in the timing."""
    return hmac.compare_digest(hashlib.sha256(given.encode()).digest(), hashlib.sha256(wanted.encode()).digest())


@functools.lru_cache(maxsize=4)
def _session_key(user: str, password: str, pepper: str) -> bytes:
    """The key that signs this login's cookies: made slowly from the login (scrypt), then mixed with CRON_SECRET when
    it's set (a secret only the server has), so a stolen cookie can't be used to guess the password. A new username,
    password or CRON_SECRET gives a new key, which signs every browser out."""
    slow = hashlib.scrypt(password.encode(), salt=b"ezzy dashboard|" + user.encode(), n=2 ** 14, r=8, p=1, dklen=32)
    return hmac.new(pepper.encode(), slow, hashlib.sha256).digest() if pepper else slow


def _session(login: tuple[str, str], until: int) -> str:
    """A sign-in cookie's value: when it ends (Unix time), and its signature."""
    key = _session_key(*login, env("CRON_SECRET") or "")
    return f"{until}.{hmac.new(key, str(until).encode(), hashlib.sha256).hexdigest()}"


def _signed_in(request: Request, login: tuple[str, str]) -> bool:
    cookie = request.cookies.get(SESSION_COOKIE, "")
    until = cookie.partition(".")[0]
    return (bool(re.fullmatch(r"[0-9]{1,12}", until)) and time.time() < int(until)
            and hmac.compare_digest(cookie.encode(), _session(login, int(until)).encode()))


def _same_site(request: Request) -> bool:
    """Whether a request was sent from this site's own page (as the browser says, or by the Origin it names)."""
    if site := request.headers.get("sec-fetch-site"):
        return site in ("same-origin", "none")
    origin = request.headers.get("origin")
    return not origin or urlsplit(origin).netloc == request.headers.get("host", "")


def _locked_out(who: str) -> str | None:
    """Why sign-in is refused now: "wait" when this address has had WRONG_TRIES wrong sign-ins within WRONG_FOR, "busy"
    when all addresses together have had WRONG_ALL (sign-in then rests here for everyone; signed-in browsers still
    work). None when it isn't."""
    now = time.time()
    with _wrong_lock:
        if sum(now - t < WRONG_FOR for t in _wrong.get(who, [])) >= WRONG_TRIES:
            return "wait"
        if sum(now - t < WRONG_FOR for times in _wrong.values() for t in times) >= WRONG_ALL:
            return "busy"
    return None


def _wrong_try(who: str) -> None:
    now = time.time()
    with _wrong_lock:
        for key in [k for k, times in _wrong.items() if now - max(times) > WRONG_FOR]:  # (the ones that stopped)
            _wrong.pop(key, None)
        _wrong[who] = [t for t in _wrong.get(who, []) if now - t < WRONG_FOR] + [now]
        count = len(_wrong[who])
    print(f"Dashboard: a wrong username or password from {who} ({count} in {WRONG_FOR // 60} minutes)", flush=True)


def guard(request: Request) -> None:
    """Where the dashboard answers (_open_here) and, with a login, only once signed in: the page itself goes to
    /login, and its calls get a 401 that sends it there. Changes need the page's own header, which a browser won't
    add for another website, and are refused when the browser says they come from one (so other sites can't press
    buttons here)."""
    login = _open_here(request)
    if login and not _signed_in(request, login):
        if request.method == "GET" and request.url.path == "/":
            raise HTTPException(303, headers={"Location": "/login"})
        raise HTTPException(401, {"message": "You're signed out: sign in again.", "signin": True})
    if request.method not in ("GET", "HEAD"):
        if request.headers.get("x-dashboard") != "1":
            raise HTTPException(403, "Missing dashboard header.")
        if not _same_site(request):
            raise HTTPException(403, "Only the dashboard's own page may do this.")


router = APIRouter(dependencies=[Depends(guard)])
sign_in = APIRouter()  # the sign-in page and the page's own files: open before signing in, unlike `router`


@sign_in.get("/login", include_in_schema=False)
def sign_in_page(request: Request, e: str = ""):
    login = _open_here(request)
    if not login or _signed_in(request, login):  # (nothing to sign in to, or signed in already)
        return RedirectResponse("/", 303)
    kind, says = SIGN_IN_SAYS.get(e, ("", ""))
    message = (f'<p class="signin-msg {kind}" role="{"alert" if kind == "bad" else "status"}">{says}</p>'
               if says else "")
    page = Template((UI_DIR / "login.html").read_text(encoding="utf-8")).substitute(message=message, days=SESSION_DAYS)
    return HTMLResponse(page, headers={"Cache-Control": "no-store"})


@sign_in.post("/login", include_in_schema=False)
async def sign_in_form(request: Request):
    """The sign-in form. Right: this browser gets a cookie signed for SESSION_DAYS, readable by this server only and
    sent only over https online. Wrong: back to the page; WRONG_TRIES from one address lock it out for WRONG_FOR, and
    WRONG_ALL from everywhere rest sign-in here for that long. Only the exact username and password open it: both are
    always compared (so a wrong username takes as long as a wrong password), with nothing trimmed but the username's
    outer spaces, and a form that isn't plain UTF-8 or is over MAX_FORM bytes counts for nothing."""
    login = _open_here(request)
    if not login:
        return RedirectResponse("/", 303)
    if not _same_site(request):
        raise HTTPException(403, "Sign in on the dashboard's own page.")
    who = _visitor(request)
    if why := _locked_out(who):
        return RedirectResponse(f"/login?e={why}", 303)
    body = b""
    async for piece in request.stream():  # (read up to MAX_FORM, never the whole of an oversized body)
        body += piece
        if len(body) > MAX_FORM:
            raise HTTPException(413, "The sign-in form is too long.")
    try:
        form = parse_qs(body.decode("utf-8"), max_num_fields=10, errors="strict")
    except (UnicodeDecodeError, ValueError):
        form = {}
    user, password = (form.get("username") or [""])[0].strip(), (form.get("password") or [""])[0]
    right_user, right_password = _same(user, login[0]), _same(password, login[1])
    if not (right_user and right_password):
        _wrong_try(who)
        return RedirectResponse("/login?e=wrong", 303)
    until = int(time.time()) + SESSION_DAYS * 86400
    answer = RedirectResponse("/", 303)
    answer.set_cookie(SESSION_COOKIE, _session(login, until), max_age=SESSION_DAYS * 86400, path="/", httponly=True,
                      secure=ON_VERCEL or request.url.scheme == "https", samesite="lax")
    return answer


@sign_in.post("/logout", include_in_schema=False)
def sign_out(request: Request, response: Response):
    _open_here(request)
    if request.headers.get("x-dashboard") != "1":
        raise HTTPException(403, "Missing dashboard header.")
    response.delete_cookie(SESSION_COOKIE, path="/", httponly=True, secure=ON_VERCEL or request.url.scheme == "https",
                           samesite="lax")
    return {"signed_out": True}


async def _body_upto(request: Request, most: int, too_big: str) -> bytes:
    """The request's body, read piece by piece and refused (422) as soon as it passes `most` bytes: never the whole of
    an oversized one in memory (a body sent in chunks has no length to check first; the security audits of 2026-11)."""
    body = b""
    async for piece in request.stream():
        body += piece
        if len(body) > most:
            raise HTTPException(422, too_big)
    return body


JSON_MOST = 256 * 1024   # bytes: the largest JSON body a page sends is a few kilobytes


async def _json(request: Request) -> dict:
    """The request's JSON object (422 if it isn't one, instead of an error), read only up to JSON_MOST."""
    raw = await _body_upto(request, JSON_MOST, "The request is too big.")
    try:
        body = json.loads(raw or b"{}")
    except ValueError:
        raise HTTPException(422, "The request isn't JSON.") from None
    if not isinstance(body, dict):
        raise HTTPException(422, "The request isn't a JSON object.")
    return body


def _switch(body: dict, name: str) -> bool:
    """A switch's new position: true or false, nothing else (an empty request must never switch posting on)."""
    if not isinstance(body.get(name), bool):
        raise HTTPException(422, f"The request must say {name}: true or false.")
    return body[name]


def _local_only(what: str) -> None:
    if ON_VERCEL:
        raise HTTPException(409, f"{what}: only from the dashboard on your computer.")


# --- background tasks -----------------------------------------------------

_tasks: dict[str, dict] = {}
_tasks_lock = threading.Lock()


def _public(task: dict) -> dict:
    return {k: task[k] for k in ("id", "kind", "label", "status", "steps", "result", "error", "started",
                                 "finished", "video_id")}


def _awake(on: bool) -> None:
    """While a task runs, Windows doesn't put this computer to sleep (it sleeps after 5 idle minutes otherwise).
    Per thread: it ends with the task's thread anyway."""
    if sys.platform == "win32":
        import ctypes

        continuous, system_required = 0x80000000, 0x00000001
        ctypes.windll.kernel32.SetThreadExecutionState(continuous | (system_required if on else 0))


def _start_task(kind: str, label: str, work, video_id: int | None = None) -> dict:
    """`work(progress)` runs in a thread and reports its steps through progress(); one of each kind at a time."""
    with _tasks_lock:
        busy = next((t for t in _tasks.values() if t["status"] == "running" and t["kind"] == kind), None)
        if busy:
            raise HTTPException(409, f"Busy: {busy['label']}. Try again when it finishes.")
        task = {"id": uuid.uuid4().hex[:12], "kind": kind, "label": label, "status": "running", "steps": [],
                "result": None, "error": None, "started": time.time(), "finished": None, "video_id": video_id}
        _tasks[task["id"]] = task
        for old in sorted(_tasks.values(), key=lambda t: t["started"])[:-20]:
            _tasks.pop(old["id"], None)

    def progress(text: str) -> None:
        task["steps"].append({"at": round(time.time() - task["started"], 1), "text": redact(text)})

    def run() -> None:
        _awake(True)
        try:
            task["result"] = work(progress)
            task["status"] = "done"
        except Exception as e:
            task["error"] = redact(e)
            task["status"] = "error"
        finally:
            task["finished"] = time.time()
            _awake(False)

    threading.Thread(target=run, name=f"task-{kind}", daemon=True).start()
    return _public(task)


def _connect_youtube(progress) -> dict:
    progress("A Google sign-in page opened in your browser: pick your channel and allow access.")
    result = youtube_auth.run(timeout_seconds=300)
    _channel_cache.update(at=time.time(), title=result["channel"], error=None)
    try:  # the cloud's run signs in with its own copy of the keys (GitHub's secrets): the new sign-in goes there too
        cloud_secrets.copy(cloud_secrets.YOUTUBE)
        progress("The cloud (GitHub) has the new sign-in too")
    except Exception as e:
        progress(f"Connected here, but the cloud (GitHub) still has the old sign-in: {str(e)[:200]}")
        result["cloud_error"] = str(e)[:300]
    publisher.upload_again()
    progress(f"Connected to {result['channel']}")
    if not result["manage"]:
        progress("Post now, Stop and Delete still can't work: “See, edit, and permanently delete your YouTube videos…” "
                 "was left unticked.")
    return result


@router.post("/api/tasks/{kind}")
def start_task(kind: str):
    if kind == "connect":
        _local_only("Connecting YouTube")
        if not CLIENT_FILE.exists():
            raise HTTPException(409, "Add the OAuth client file first.")
        return _start_task("connect", "Connecting YouTube", _connect_youtube)
    if kind == "numbers":
        if not youtube_auth.is_configured():
            raise HTTPException(409, "Connect YouTube first.")
        if ON_VERCEL:  # (a function there stops with its answer, so it's done before answering: a few seconds)
            result = analyst.run()
            return {"id": uuid.uuid4().hex[:12], "kind": kind, "label": "Reading the numbers", "status": "done", "steps": [],
                    "result": result, "error": None, "started": time.time(), "finished": time.time(), "video_id": None}
        return _start_task("numbers", "Reading the numbers", lambda p: analyst.run(p))
    raise HTTPException(404, "Unknown task.")


@router.get("/api/tasks/{task_id}")
def task_status(task_id: str):
    task = _tasks.get(task_id)
    if not task:
        raise HTTPException(404, "Task not found (the server may have restarted).")
    return _public(task)


# --- the page ---------------------------------------------------------------

@router.get("/", include_in_schema=False)
def page():
    return FileResponse(UI_DIR / "index.html", headers={"Cache-Control": "no-store"})


@sign_in.get("/ui/{name}", include_in_schema=False)
def ui_file(name: str, request: Request):
    _open_here(request)  # (the sign-in page needs the style sheet before signing in; the code is public anyway)
    if name not in UI_FILES:
        raise HTTPException(404)
    path, media_type = UI_FILES[name]
    return FileResponse(path, media_type=media_type, headers={"Cache-Control": "no-store"})


# --- on every page ------------------------------------------------------------

def _can_manage() -> bool:
    """Whether the YouTube sign-in may stop or delete Shorts (False if it can't be checked now)."""
    try:
        return youtube_auth.is_configured() and youtube_auth.can_manage()
    except Exception:
        return False


@router.get("/api/state")
def state():
    """What every page's frame shows: the connections, the switch, how full the queue is, a task in progress."""
    sched, now = slots.plan(), db.now_iso()
    coming = db.queue(*publisher.WAITING, since=now, parts=())
    last = db.last_run("post", ok=None)
    return {
        "channel": load_config()["channel"]["name"],
        "local": not ON_VERCEL,
        "login": _login() is not None,  # (the page then offers Sign out)
        "paused": publisher.paused(),
        "schedule": {"timezone": sched["timezone"], "post_at": sched["post_at"]},
        "waiting": len(coming), "held": len(db.queue("held", parts=())),
        "next": coming[0]["slot"] if coming else None, "until": coming[-1]["slot"] if coming else None,
        "low": len(coming) <= jobs.LOW,
        "services": {
            "youtube": youtube_auth.is_configured(),
            "youtube_manage": _can_manage(),
            "uploads_wait": publisher.uploads_wait() or None,
            "telegram": notify.is_configured(),
            "database": "cloud" if env("DATABASE_URL") or env("POSTGRES_URL") else "local",
            "instagram": {"connected": instagram.is_configured(), "on": publisher.reels_on(),
                          "username": env("INSTAGRAM_USERNAME"), "down": publisher.instagram_down()},
            "cloud": {"at": last["started_at"], "ok": last["ok"]} if last else None,
        },
        # Google's page waiting for you comes first, then a Reel you're posting: the page follows it
        "task": next((_public(t) for t in sorted(_tasks.values(), key=lambda t: (t["kind"] != "connect", t["kind"] != "reel"))
                      if t["status"] == "running"), None),
    }


@router.post("/api/pause")
async def set_pause(request: Request):
    """The posting switch: kept in the database, so it counts in the cloud too (and in .env here). Off takes the waiting
    Shorts off YouTube's schedule at once, on gives them the next free days; what YouTube doesn't take now, the cloud's
    next run tries again."""
    paused = _switch(await _json(request), "paused")
    db.set_paused(paused)
    if not ON_VERCEL:
        os.environ["PAUSED"] = "true" if paused else "false"
        for attempt in (1, 2):   # (.env mirrors the switch; Windows refuses the swap while another program reads it)
            try:
                set_key(str(ROOT / ".env"), "PAUSED", os.environ["PAUSED"])
                break
            except OSError as e:
                if attempt == 2:
                    print(f"The pause switch is saved, but .env couldn't be updated: {e}", flush=True)
                else:
                    await asyncio.sleep(0.3)
    changed = await run_in_threadpool(publisher.hold_all if paused else publisher.give_days)  # (a second or so for each Short)
    _youtube_seen["at"] = 0.0
    return {"paused": publisher.paused(), "changed": len(changed.get("held") or changed.get("given") or []),
            "failed": len(changed["failed"])}


# --- the Queue ------------------------------------------------------------------

@functools.lru_cache(maxsize=1)
def _looks() -> dict[str, str]:
    """Each look's name as you know it."""
    return {key: card.get("name") or key for key, card in (load_config("looks").get("looks") or {}).items()}


def _short_json(row: dict, live: dict | None = None) -> dict:
    """A stored Short as the page shows it."""
    plan = row["plan"]
    meta, made = plan.get("metadata") or {}, plan.get("made") or {}
    return {"id": row["id"], "title": meta.get("title") or f"Short #{row['id']}", "look": _looks().get(plan.get("look"), plan.get("look")),
            "kind": (plan.get("brief") or {}).get("family"), "status": row["status"], "slot": row["slot"], "publish_at": row["publish_at"],
            "stored_at": row["created_at"], "seconds": made.get("seconds"), "music": plan.get("music"), "lufs": made.get("lufs"),
            "description": meta.get("description"), "caption": meta.get("caption"), "tags": meta.get("tags"),
            "lines": [str(line) for line in (plan.get("script") or {}).get("lines") or []],  # (its sentences, as he says them)
            "checked_at": (plan.get("checks") or {}).get("at"), "cover": (plan.get("thumbnail") or {}).get("small"),
            "platforms": publisher.platforms(row, live)}


_youtube_seen = {"at": 0.0, "ids": frozenset(), "found": {}, "error": None}
ASK_YOUTUBE_EVERY = 120  # seconds: how often the Queue asks YouTube about its Shorts (1 unit of 10,000 a day)


def _youtube_now(ids: list[str]) -> dict | None:
    """What YouTube says about these videos (None for one it doesn't have any more), asked at most every
    ASK_YOUTUBE_EVERY seconds; None when it can't be asked."""
    ids = frozenset(i for i in ids if i)
    if not ids or not youtube_auth.is_configured():
        return None
    seen = _youtube_seen
    if time.time() - seen["at"] > ASK_YOUTUBE_EVERY or not ids <= seen["ids"]:
        try:
            seen.update(at=time.time(), ids=ids, found=youtube_upload.statuses(sorted(ids)), error=None)
        except Exception as e:
            seen.update(at=time.time(), ids=ids, found={}, error=redact(e)[:200])
    return None if seen["error"] else {i: seen["found"].get(i) for i in ids}


@router.get("/api/queue")
def queue_page():
    """The next seven days (or up to the last Short's), each with its Short or free; what's held or taken back; and the
    last two weeks' posts. Where each stands on YouTube is asked there, to notice changes made in YouTube Studio."""
    sched, now = slots.plan(), datetime.now(timezone.utc)
    rows = db.queue(*publisher.WAITING, since=slots.iso(now - timedelta(days=SHOWN_BACK)))
    aside = db.queue("held") + db.taken_back(SHOWN_BACK)
    live = _youtube_now([r["youtube_id"] for r in rows + aside if r["status"] != "failed"])
    shorts = {r["id"]: _short_json(r, live) for r in rows}
    coming = [r for r in rows if r["slot"] > slots.iso(now) or r["status"] != "scheduled"]  # (one YouTube still doesn't have is late)
    taken = {slots.day_of(slots.parse(r["slot"]), sched) for r in coming}
    days, last = [{"at": r["slot"], "short": shorts[r["id"]]} for r in coming], max(taken, default=None)
    for n, slot in enumerate(slots.after(now, sched)):
        day = slots.day_of(slot, sched)
        if n >= 7 and (last is None or day > last):
            break
        if day not in taken:
            days.append({"at": slots.iso(slot), "short": None})
    done = [r for r in rows if r not in coming]
    return {"days": sorted(days, key=lambda d: d["at"]), "posted": [shorts[r["id"]] for r in reversed(done)],
            "aside": [_short_json(r, live) for r in aside], "youtube": {"asked": live is not None, "error": _youtube_seen["error"]}}


@router.post("/api/videos/{video_id}/youtube")
async def youtube_action(video_id: int, request: Request):
    """Your YouTube buttons beside a Short. "now" makes it public at once (its Reel still waits for its time); "stop"
    keeps it on YouTube as private, off the schedule; "delete" removes it from YouTube, public or not (or, if YouTube
    doesn't have it yet, takes it out of the queue). Stop and Delete free its day, and its Reel goes too unless it's
    posted already."""
    row = db.get_video(video_id)
    if not row or row["format"] != db.FORMAT:
        raise HTTPException(404, "No such Short.")
    action = (await _json(request)).get("action")
    if action not in ("now", "stop", "delete"):
        raise HTTPException(422, "Unknown action.")
    if not publisher.platforms(row)["youtube"]["can"][action]:
        raise HTTPException(409, "It's being uploaded right now: try again in a minute." if row["status"] == "making" else
                            "It's public already: delete it here, or make it private in YouTube Studio." if row["status"] == "scheduled" else
                            "That can't be done to this Short any more.")
    actions, gone = {"now": youtube_upload.publish_now, "stop": youtube_upload.unschedule, "delete": youtube_upload.delete}, False
    if row["youtube_id"]:
        try:
            gone = bool((await run_in_threadpool(actions[action], row["youtube_id"])).get("gone"))
        except youtube_upload.NotAllowed as e:  # the dashboard offers Google's page for it, then tries again
            raise HTTPException(403, {"message": str(e), "reconnect": True})
        except Exception as e:
            raise HTTPException(502, f"YouTube didn't do it: {e}")
        finally:
            _youtube_seen["at"] = 0.0  # what YouTube said a minute ago is out of date now
    if action == "now" and not gone:
        db.update_video(video_id, status="scheduled", publish_at=db.now_iso(), error=None)
    else:
        publisher.took_back(video_id, "deleted" if action == "delete" or gone else "stopped",
                            "on YouTube" if row["youtube_id"] else "before it went up")
    return _short_json(db.get_video(video_id))


@router.post("/api/videos/{video_id}/instagram")
async def instagram_action(video_id: int, request: Request):
    """Your Instagram buttons beside a Short: "now" posts its Reel at once (even before it's public on YouTube), as a
    task, since the upload and Instagram's processing take a few minutes; "delete" deletes a posted Reel from
    Instagram, or takes one that isn't posted yet off."""
    row = db.get_video(video_id)
    if not row or row["format"] != db.FORMAT:
        raise HTTPException(404, "No such Short.")
    action = (await _json(request)).get("action")
    can = publisher.platforms(row)["instagram"]["can"]
    if action == "now":
        _local_only("Posting to Instagram")
        if not can["now"]:
            raise HTTPException(409, "Its Reel can't be posted now: it's up, going up, or Instagram isn't connected.")
        return _start_task("reel", f"Posting #{video_id} to Instagram", lambda p: publisher.run_instagram(row, p, now=True), video_id)
    if action == "delete":
        if not can["delete"]:
            raise HTTPException(409, "There's no Reel to delete or take off.")
        try:
            publisher.drop_reel(video_id)
        except ValueError as e:
            raise HTTPException(409, str(e))
        except Exception as e:
            raise HTTPException(502, str(e))
        return _short_json(db.get_video(video_id))
    raise HTTPException(422, "Unknown action.")


# --- Results and Activity ---------------------------------------------------------

@router.get("/api/results")
def results():
    """Every posted Short's numbers, and what does better than usual among those at least two days old."""
    found, last = analyst.report(), db.last_run("analyst")
    return {**found, "shorts": [{**r, "look": _looks().get(r["traits"]["look"], r["traits"]["look"])} for r in analyst.rows(min_age=timedelta(0))],
            "judged": len(found["shorts"]), "min_samples": analyst.MIN_SAMPLES, "read_at": last["finished_at"] if last else None,
            "looks": _looks()}


@router.get("/api/activity")
def activity():
    runs = []
    for r in db.recent_runs(60):
        try:
            detail = json.loads(r["detail"]) if r["detail"] else None
        except ValueError:
            detail = {"text": r["detail"]}
        runs.append({"job": r["job"], "started_at": r["started_at"], "finished_at": r["finished_at"],
                     "ok": r["ok"], "detail": detail if isinstance(detail, dict) else {"text": str(detail)} if detail else None})
    return {"runs": [r for r in runs if r["job"] in ("post", "numbers", "publisher", "analyst")][:40],
            "alerts": list(notify.history), "github": _github()}


def _github() -> str | None:
    """This repository's posting runs on GitHub."""
    owner, name = env("VERCEL_GIT_REPO_OWNER"), env("VERCEL_GIT_REPO_SLUG")
    try:
        repo = f"{owner}/{name}" if owner and name else shelf.repo()
    except Exception:
        return None
    return f"https://github.com/{repo}/actions/workflows/{shelf.WORKFLOW}"


# --- Settings ------------------------------------------------------------------------

KEYS = [  # (what it's for, its names in .env, where else it has to be)
    ("Database", ("DATABASE_URL",), "GitHub, Vercel"),
    ("YouTube", ("YOUTUBE_CLIENT_ID", "YOUTUBE_CLIENT_SECRET", "YOUTUBE_REFRESH_TOKEN"), "GitHub, Vercel"),
    ("Instagram", ("INSTAGRAM_ACCESS_TOKEN", "INSTAGRAM_USER_ID"), "GitHub, Vercel"),
    ("The shelf's lock", ("REELS_KEY",), "GitHub"),
    ("Puck's voice (Gemini)", ("GEMINI_API_KEY",), None),
    ("Your looks' descriptions", ("PROMPTS_KEY",), None),
    ("Phone messages (Telegram)", ("TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID"), "GitHub, optional"),
]


@router.get("/api/settings")
def settings():
    sched = slots.plan()
    return {"timezone": sched["timezone"], "post_at": sched["post_at"], "next": slots.iso(next(slots.after(datetime.now(timezone.utc), sched))),
            "reels": publisher.reels_switch(), "instagram": instagram.is_configured(), "telegram": notify.is_configured(), "remind_at": jobs.LOW,
            "keys": [{"what": what, "set": all(env(name) for name in names), "names": list(names), "also": also}
                     for what, names, also in KEYS if not ON_VERCEL or "Vercel" in (also or "")]}


@router.post("/api/reels")
async def set_reels(request: Request):
    """The Reels switch: kept in the database, so the cloud's next run follows it."""
    on = _switch(await _json(request), "on")
    if on and not instagram.is_configured():
        raise HTTPException(409, "Connect Instagram first.")
    publisher.switch_reels(on)
    return {"on": publisher.reels_switch()}


@router.post("/api/notify/test")
def notify_test():
    if not notify.run("\U0001F44B Test message from your channel's control room"):
        raise HTTPException(409, "Telegram isn't set up, or the message didn't go through. "
                                 "Check TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID in .env.")
    return {"sent": True}


# --- the YouTube connection ---------------------------------------------------

_channel_cache = {"at": 0.0, "title": None, "error": None}


@router.get("/api/youtube")
def youtube_status(refresh: bool = False):
    info = {"local": not ON_VERCEL, "client_file": CLIENT_FILE.exists(), "connected": youtube_auth.is_configured(),
            "channel": None, "error": None, "manage": _can_manage()}
    if info["connected"]:
        if refresh or time.time() - _channel_cache["at"] > 600:
            try:
                _channel_cache.update(at=time.time(), title=youtube_auth.channel_title(), error=None)
            except Exception as e:
                _channel_cache.update(at=time.time(), title=None, error=redact(e))
        info["channel"], info["error"] = _channel_cache["title"], _channel_cache["error"]
    return info


@router.put("/api/youtube/client")
async def save_client_file(request: Request):
    _local_only("The OAuth client file")
    try:
        data = json.loads(await _body_upto(request, MAX_CLIENT_FILE, "That file is too big for an OAuth client file."))
    except ValueError:
        raise HTTPException(422, "That file isn't JSON. Download the client's JSON file from Google Cloud.")
    if not isinstance(data, dict):
        raise HTTPException(422, "That isn't a Google OAuth client file.")
    if "web" in data:
        raise HTTPException(422, "This is a 'Web application' client. Create a 'Desktop app' client instead.")
    client = data.get("installed")
    if not isinstance(client, dict) or not client.get("client_id") or not client.get("client_secret"):
        raise HTTPException(422, "That isn't a Google OAuth client file (no client_id / client_secret).")
    CLIENT_FILE.write_text(json.dumps(data), encoding="utf-8")
    return {"ok": True}


# --- the Instagram connection ---------------------------------------------------

@router.get("/api/instagram")
def instagram_status():
    return {**instagram.status(), "on": publisher.reels_switch(), "local": not ON_VERCEL,
            "app": bool(env("FACEBOOK_APP_ID") and env("FACEBOOK_APP_SECRET"))}


@router.post("/api/instagram/connect")
async def instagram_connect(request: Request):
    _local_only("Connecting Instagram")
    body = await _json(request)
    try:
        found = instagram.connect(str(body.get("token") or ""), body.get("app_id"), body.get("app_secret"))
    except Exception as e:
        raise HTTPException(422, f"Couldn't connect: {e}")
    try:  # the cloud's runs read their own copy of the token (GitHub's secrets): the new one goes there too
        cloud = cloud_secrets.copy(cloud_secrets.INSTAGRAM)
    except Exception as e:
        cloud = {"error": str(e)[:300]}
    publisher.reconnected()
    return {**instagram_status(), "page": found.get("page"), "long_lived": found.get("long_lived"), "cloud": cloud}


@router.delete("/api/instagram")
def instagram_disconnect():
    _local_only("Instagram")
    was_on = publisher.reels_switch()
    instagram.disconnect()
    if was_on:  # (the cloud has its own copy of the token: the switch is what stops it there)
        publisher.switch_reels(False, until_connected=True)
    return instagram_status()
