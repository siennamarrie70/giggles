"""
Storage: Postgres in the cloud, a SQLite file locally.

DATABASE_URL set -> Postgres. Not set -> .tmp/ezzy.db, for local runs only. On
Vercel a missing DATABASE_URL is an error, since /tmp doesn't survive between runs.
Tables are created automatically on first use, and new columns are added to old tables
(only ever added, so an older version of the app still works on the same database).

  videos    the Shorts: each one's title, texts, script, checks, its files on the shelf, its day (slot) and where it
            stands on YouTube and Instagram. Only rows of FORMAT are the what-if Shorts: older versions' Shorts share
            the database and are left alone (as are the tables only those versions used).
  stats     each posted Short's numbers, by day; comments: what viewers wrote (never who)
  runs      what the cloud's runs did; notes: the pause switch, what you were told, ...

A Short "making" (going to YouTube) or "scheduled" holds its day: a unique index lets only one Short have each.

Usage:
    python tools/db.py recent      # latest videos and job runs
"""

import argparse
import contextvars
import json
import re
import secrets
import sqlite3
import sys
from contextlib import contextmanager
from datetime import timedelta
from urllib.parse import urlsplit

import common
from common import ON_VERCEL, env, redact, tmp_path

SCHEMA = """
CREATE TABLE IF NOT EXISTS videos (
    id {pk},
    created_at TEXT NOT NULL,
    status TEXT NOT NULL,
    format TEXT,
    theme TEXT,
    trend TEXT,
    plan TEXT NOT NULL,
    youtube_id TEXT,
    publish_at TEXT,
    attempts INTEGER NOT NULL DEFAULT 0,
    error TEXT,
    slot TEXT,
    claimed_at TEXT
);
CREATE TABLE IF NOT EXISTS runs (
    id {pk},
    job TEXT NOT NULL,
    started_at TEXT NOT NULL,
    finished_at TEXT,
    ok INTEGER,
    detail TEXT
);
CREATE TABLE IF NOT EXISTS stats (
    youtube_id TEXT NOT NULL,
    taken_on TEXT NOT NULL,
    views INTEGER,
    likes INTEGER,
    comments INTEGER,
    avg_view_pct REAL,
    avg_view_seconds REAL,
    subs_gained INTEGER,
    PRIMARY KEY (youtube_id, taken_on)
);
CREATE TABLE IF NOT EXISTS notes (
    id {pk},
    kind TEXT NOT NULL,
    body TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS comments (
    comment_id TEXT PRIMARY KEY,
    youtube_id TEXT NOT NULL,
    text TEXT NOT NULL,
    likes INTEGER,
    published_at TEXT,
    used_by INTEGER
)
"""
FORMAT = "whatif"  # the "What if...?" Shorts' rows (since 2026-12-18); "doc" rows are v5's documentary cases, "case"
                   # rows v4's cartoon-host cases, other formats earlier versions'
# Columns added after the first release, for databases created before them.
NEW_COLUMNS = {"slot": "TEXT", "claimed_at": "TEXT"}
CONNECT_TIMEOUT = 20  # seconds the cloud database may take to answer a new connection
SLOT_INDEX = ("CREATE UNIQUE INDEX IF NOT EXISTS one_short_per_slot ON videos (slot) "
              "WHERE status IN ('making', 'scheduled')")
VIDEO_FIELDS = {"status", "youtube_id", "publish_at", "attempts", "error", "plan", "slot", "claimed_at", "theme",
                "trend", "format"}
# Lists read many times a day (the dashboard's) take only the parts of each Short's plan they use (`parts`): a whole plan
# is 20-50 KB, and reading every one whole sent out a free database's 5 GB a month in under two weeks (2026-11-10).
# A plan read in part carries LIGHT, and update_video won't save it over the whole one.
LIGHT = "_light"
LIGHT_COLUMNS = "id, created_at, status, format, theme, trend, youtube_id, publish_at, attempts, error, slot, claimed_at"

_schema_ready = False
_held: contextvars.ContextVar[dict | None] = contextvars.ContextVar("held_connection", default=None)


@contextmanager
def held():
    """Within it, the cloud database's connection is shared: the first connect() opens it, the others reuse it, and
    it closes at the end, so nothing stays open. The web app holds one per request (app.py): a
    dashboard page's ~25 reads then cost one connection instead of 25 (each ~0.6 s from India, more from the US). A
    thread started inside doesn't inherit it: a background task opens its own."""
    holder: dict = {}
    token = _held.set(holder)
    try:
        yield
    finally:
        _held.reset(token)
        if holder.get("raw") is not None:
            holder["raw"].close()


def now_iso(delta: timedelta = timedelta()) -> str:
    return (common.utcnow() + delta).strftime("%Y-%m-%dT%H:%M:%SZ")


class _Conn:
    """Same query() call for Postgres and SQLite; SQL is written with %s placeholders. A read whose connection the
    server dropped (2026-11-17: "server closed the connection unexpectedly" broke a dashboard page) is asked once more
    on a new connection (reopen); a change never is, since it may have been made before the answer was lost."""

    def __init__(self, conn, sqlite: bool, reopen=None):
        self.conn, self.sqlite, self.reopen = conn, sqlite, reopen

    def query(self, sql: str, params: tuple = ()) -> list[dict]:
        if self.sqlite:
            sql = sql.replace("%s", "?")
        try:
            cur = self.conn.execute(sql, params)
        except Exception as e:
            if self.reopen is None or not dropped(e) or not READS.match(sql):
                raise
            self.conn = self.reopen()
            cur = self.conn.execute(sql, params)
        return [dict(row) for row in cur.fetchall()] if cur.description else []


READS = re.compile(r"\s*SELECT\b", re.I)


def dropped(error: BaseException) -> bool:
    """Did the cloud database's connection fail (dropped, refused, timed out) rather than the query itself?"""
    try:
        import psycopg
    except ImportError:
        return False
    return isinstance(error, psycopg.OperationalError)


def _open(url: str):
    """A new connection to the cloud database. prepare_threshold=None: pooled connections (Neon's) don't support
    prepared statements. connect_timeout: a database that doesn't answer fails in CONNECT_TIMEOUT seconds instead of
    holding a run. Always encrypted, and with Aiven the server also has to prove that it knows the password on this very
    connection (channel_binding), so nobody in between can pass for it."""
    import psycopg
    from psycopg.rows import dict_row

    host, safe = (urlsplit(url).hostname or "").lower(), {}
    if host not in ("localhost", "127.0.0.1", "::1") and "sslmode=" not in url:
        safe["sslmode"] = "require"
    if host.endswith(".aivencloud.com"):
        safe["channel_binding"] = "require"
    return psycopg.connect(url, autocommit=True, row_factory=dict_row, prepare_threshold=None,
                           connect_timeout=CONNECT_TIMEOUT, **safe)


@contextmanager
def connect():
    global _schema_ready
    url = env("DATABASE_URL") or env("POSTGRES_URL")
    holder = _held.get() if url else None  # (inside held(): the request's shared connection)
    if url:
        raw = holder.get("raw") if holder is not None else None
        if raw is None or raw.closed or raw.broken:
            if raw is not None:
                raw.close()
            raw = _open(url)
            if holder is not None:
                holder["raw"] = raw

        def reopen():   # (the connection dropped: a new one, the request's shared one from now on)
            try:
                conn.conn.close()
            except Exception:
                pass
            fresh = _open(url)
            if holder is not None:
                holder["raw"] = fresh
            return fresh
        conn, pk = _Conn(raw, sqlite=False, reopen=reopen), "BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY"
    else:
        if ON_VERCEL:
            raise RuntimeError("DATABASE_URL is not set in the Vercel project's settings")
        raw = sqlite3.connect(tmp_path("ezzy.db"))
        raw.row_factory = sqlite3.Row
        conn, pk = _Conn(raw, sqlite=True), "INTEGER PRIMARY KEY AUTOINCREMENT"
    try:
        if not _schema_ready:
            for statement in filter(str.strip, SCHEMA.format(pk=pk).split(";")):
                conn.query(statement)
            have = ({r["name"] for r in conn.query("PRAGMA table_info(videos)")} if conn.sqlite else
                    {r["column_name"] for r in conn.query("SELECT column_name FROM information_schema.columns "
                                                          "WHERE table_name = 'videos'")})
            for column, kind in NEW_COLUMNS.items():
                if column not in have:
                    conn.query(f"ALTER TABLE videos ADD COLUMN {column} {kind}")
            conn.query(SLOT_INDEX)
            _schema_ready = True
        yield conn
        if conn.sqlite:
            raw.commit()
    finally:
        if holder is None:  # (a held connection closes when held() ends)
            conn.conn.close()


def _video(row: dict | None) -> dict | None:
    if row:
        row["plan"] = json.loads(row["plan"])
    return row


def _slot_taken(error: Exception) -> bool:
    """The unique slot index refused a row: another run claimed that slot first."""
    return isinstance(error, sqlite3.IntegrityError) or type(error).__name__ == "UniqueViolation"


def _plan_part(sqlite: bool, path: str) -> str:
    """SQL for one part of a case's plan ("brief", "render.id"), as JSON text: the database sends only that part."""
    keys = path.split(".")
    if not all(re.fullmatch(r"[a-z_]+", key) for key in keys):  # (the code's own names, never outside text)
        raise ValueError(f"not a part of a plan: {path!r}")
    if sqlite:
        return "(plan -> '$." + ".".join(keys) + "')"
    return "((plan::jsonb #> '{" + ",".join(keys) + "}')::text)"


def _select(db, parts: tuple[str, ...] | None) -> str:
    """The columns a list reads: everything, or with `parts` a Short's own columns and only those parts of its plan."""
    if parts is None:
        return "*"
    return ", ".join([LIGHT_COLUMNS] + [f"{_plan_part(db.sqlite, path)} AS part{k}" for k, path in enumerate(parts)])


def _read(db, rest: str, params: tuple, parts: tuple[str, ...] | None) -> list[dict]:
    """The Shorts of "SELECT ... FROM videos <rest>", whole or (with `parts`) in part. If the database refuses the SQL
    for the parts (a syntax or data error, SQLSTATE class 42 or 22), they're read whole, as before, rather than stop the
    run; a lost connection or a refusal of the database itself still raises."""
    if parts is not None:
        try:
            return [_case(r, parts) for r in db.query(f"SELECT {_select(db, parts)} FROM videos {rest}", params)]
        except Exception as e:
            if str(getattr(e, "sqlstate", "") or "")[:2] not in ("42", "22"):
                raise
            print(f"Reading Shorts in part was refused ({type(e).__name__}: {str(e)[:160]}); reading them whole")
    return [_video(r) for r in db.query(f"SELECT * FROM videos {rest}", params)]


def _case(row: dict, parts: tuple[str, ...] | None) -> dict:
    """A row as a Short: its whole plan, or (with `parts`) only those parts of it, marked LIGHT."""
    if parts is None:
        return _video(row)
    plan = {LIGHT: True}
    for k, path in enumerate(parts):
        raw = row.pop(f"part{k}", None)
        if raw is None:  # (not in this plan)
            continue
        *above, last = path.split(".")
        node = plan
        for key in above:
            node = node.setdefault(key, {})
        node[last] = json.loads(raw)
    row["plan"] = plan
    return row


# --- videos ---------------------------------------------------------------

def insert_video(status: str, fmt: str, theme: str | None, trend: str | None, plan: dict,
                 slot: str | None = None) -> int | None:
    """New row; with a slot it also claims that slot, and returns None if another run has it."""
    if plan.get(LIGHT):
        raise ValueError("a Short read in part (as a list reads it) can't be saved as a new one")
    try:
        with connect() as db:
            return db.query("INSERT INTO videos (created_at, status, format, theme, trend, plan, slot, claimed_at) "
                            "VALUES (%s, %s, %s, %s, %s, %s, %s, %s) RETURNING id",
                            (now_iso(), status, fmt, theme, trend, json.dumps(plan), slot,
                             now_iso() if status == "making" else None))[0]["id"]
    except Exception as e:
        if slot and _slot_taken(e):
            return None
        raise


def update_video(video_id: int, **fields) -> None:
    unknown = set(fields) - VIDEO_FIELDS
    if unknown:
        raise ValueError(f"unknown video fields: {unknown}")
    if "plan" in fields:  # (secrets never go into the database: an error kept on a Short can quote a web address)
        if (fields["plan"] or {}).get(LIGHT):
            raise ValueError("a Short read in part (as a list reads it) can't be saved over the whole one: read it "
                             "whole with get_video first")
        fields["plan"] = redact(json.dumps(fields["plan"]), addresses=False)
    if fields.get("error"):
        fields["error"] = redact(fields["error"])
    with connect() as db:
        db.query(f"UPDATE videos SET {', '.join(f'{k} = %s' for k in fields)} WHERE id = %s",
                 (*fields.values(), video_id))


def claim(video_id: int, slot: str) -> bool:
    """Marks a planned Short as being made for `slot`. False if it isn't planned any more or
    another run already holds that slot."""
    try:
        with connect() as db:
            rows = db.query("UPDATE videos SET status = 'making', slot = %s, claimed_at = %s "
                            "WHERE id = %s AND status = 'planned' RETURNING id", (slot, now_iso(), video_id))
    except Exception as e:
        if _slot_taken(e):
            return False
        raise
    return bool(rows)


def move(video_id: int, old: str, new: str) -> bool:
    """Gives a stored Short another day, if it still waits for the old one (another run may just have taken it or moved
    it)."""
    with connect() as db:
        return bool(db.query("UPDATE videos SET slot = %s WHERE id = %s AND status = 'planned' AND slot = %s RETURNING id",
                             (new, video_id, old)))


def release_stale(before: str) -> list[dict]:
    """Stored Shorts still marked as going to YouTube since before `before`: that run was cut off, so they wait for the
    next one, their day kept (the Publisher first looks whether YouTube got the video after all)."""
    with connect() as db:
        return db.query("UPDATE videos SET status = 'planned', attempts = attempts + 1, claimed_at = NULL, "
                        "error = 'Interrupted while it was being uploaded' "
                        "WHERE status = 'making' AND claimed_at < %s AND format = %s RETURNING id", (before, FORMAT))


def queue(*statuses: str, since: str = "", parts: tuple[str, ...] | None = None) -> list[dict]:
    """The what-if Shorts in any of these statuses whose day (slot) is at or after `since`, by day (`parts`: only those
    parts of their plans, LIGHT)."""
    marks = ", ".join(["%s"] * len(statuses))
    with connect() as db:
        return _read(db, f"WHERE format = %s AND status IN ({marks}) AND slot >= %s ORDER BY slot, id",
                     (FORMAT, *statuses, since), parts)


def taken_back(days: int = 14, parts: tuple[str, ...] | None = None) -> list[dict]:
    """The Shorts you stopped (private on YouTube, off the schedule) and those YouTube refused, newest first."""
    with connect() as db:
        return _read(db, "WHERE format = %s AND status IN ('stopped', 'failed') AND created_at >= %s ORDER BY id DESC",
                     (FORMAT, now_iso(-timedelta(days=days))), parts)


def change_plan(video_id: int, change) -> dict:
    """`change` (plan -> plan) made on a Short's plan as it is in the database now, and made again if another run
    changed the plan in between, so neither loses the other's part."""
    for _ in range(20):
        with connect() as db:
            rows = db.query("SELECT plan FROM videos WHERE id = %s", (video_id,))
            if not rows:
                raise ValueError(f"there's no video #{video_id}")
            new = change(json.loads(rows[0]["plan"]))
            if db.query("UPDATE videos SET plan = %s WHERE id = %s AND plan = %s RETURNING id",
                        (redact(json.dumps(new), addresses=False), video_id, rows[0]["plan"])):
                return new
    raise RuntimeError(f"video #{video_id} keeps being changed by another run")


def take(video_id: int, stale: timedelta) -> str | None:
    """One run at a time may post a Short's Reel: this one may now if it gets an answer, its key for give_back (`stale`
    later, a run that was cut off counts as gone)."""
    key = f"{now_iso()} {secrets.token_hex(4)}"
    with connect() as db:
        return key if db.query("UPDATE videos SET claimed_at = %s WHERE id = %s AND (claimed_at IS NULL OR claimed_at < %s) "
                               "RETURNING id", (key, video_id, now_iso(-stale))) else None


def give_back(video_id: int, key: str) -> None:
    with connect() as db:
        db.query("UPDATE videos SET claimed_at = NULL WHERE id = %s AND claimed_at = %s", (video_id, key))


def answers(patience: timedelta, progress=print) -> None:
    """Waits for the database to answer, up to `patience` (the free one restarts for its upkeep now and then); then the
    error is raised."""
    until, told = common.utcnow() + patience, False
    while True:
        try:
            with connect() as db:
                db.query("SELECT 1 AS yes")
            return
        except Exception as e:
            if not dropped(e) or common.utcnow() >= until:
                raise
            if not told:
                progress(f"The database doesn't answer; asking every 30 seconds, for up to {patience.total_seconds() / 60:.0f} minutes")
            told = True
            common.wait(30)


def get_video(video_id: int) -> dict | None:
    with connect() as db:
        rows = db.query("SELECT * FROM videos WHERE id = %s", (video_id,))
    return _video(rows[0] if rows else None)


def recent_runs(limit: int = 30) -> list[dict]:
    with connect() as db:
        return db.query("SELECT * FROM runs ORDER BY id DESC LIMIT %s", (limit,))


def published_videos(days: int = 60, parts: tuple[str, ...] | None = None) -> list[dict]:
    """Shorts whose publish time has passed (they're public unless you vetoed them)."""
    with connect() as db:
        return _read(db, "WHERE status = 'scheduled' AND youtube_id IS NOT NULL AND publish_at <= %s AND publish_at >= %s "
                         "ORDER BY publish_at", (now_iso(), now_iso(-timedelta(days=days))), parts)


# --- stats, notes, runs ---------------------------------------------------

def save_stats(rows: list[dict], taken_on: str) -> None:
    with connect() as db:
        for r in rows:
            db.query("INSERT INTO stats (youtube_id, taken_on, views, likes, comments, avg_view_pct, "
                     "avg_view_seconds, subs_gained) VALUES (%s, %s, %s, %s, %s, %s, %s, %s) "
                     "ON CONFLICT (youtube_id, taken_on) DO UPDATE SET views = excluded.views, "
                     "likes = excluded.likes, comments = excluded.comments, avg_view_pct = excluded.avg_view_pct, "
                     "avg_view_seconds = excluded.avg_view_seconds, subs_gained = excluded.subs_gained",
                     (r["youtube_id"], taken_on, r["views"], r["likes"], r["comments"], r["avg_view_pct"],
                      r["avg_view_seconds"], r["subs_gained"]))


def latest_note(kind: str):
    with connect() as db:
        rows = db.query("SELECT body FROM notes WHERE kind = %s ORDER BY id DESC LIMIT 1", (kind,))
    return json.loads(rows[0]["body"]) if rows else None


def keep_note(kind: str, body: dict | list | str) -> None:
    """Like add_note, for notes where only the latest matters: one row, replaced each time."""
    body = redact(json.dumps(body), addresses=False)
    with connect() as db:
        if not db.query("UPDATE notes SET body = %s, created_at = %s WHERE kind = %s RETURNING id",
                        (body, now_iso(), kind)):
            db.query("INSERT INTO notes (kind, body, created_at) VALUES (%s, %s, %s)", (kind, body, now_iso()))


def paused() -> bool:
    """The dashboard's posting switch, kept here so it also counts in the cloud."""
    return bool((latest_note("paused") or {}).get("on"))


def set_paused(on: bool) -> None:
    keep_note("paused", {"on": bool(on), "at": now_iso()})


def latest_stats(youtube_ids: list[str]) -> dict[str, dict]:
    """The newest numbers for each video, with the day they were taken."""
    if not youtube_ids:
        return {}
    marks = ", ".join(["%s"] * len(youtube_ids))
    with connect() as db:
        rows = db.query(f"SELECT * FROM stats AS s WHERE youtube_id IN ({marks}) AND taken_on = "
                        "(SELECT MAX(taken_on) FROM stats WHERE youtube_id = s.youtube_id)", tuple(youtube_ids))
    return {r["youtube_id"]: r for r in rows}


def last_run(job: str, ok: bool | None = True) -> dict | None:
    """The latest run of a job or agent (only successful ones by default)."""
    with connect() as db:
        if ok is None:
            rows = db.query("SELECT * FROM runs WHERE job = %s ORDER BY id DESC LIMIT 1", (job,))
        else:
            rows = db.query("SELECT * FROM runs WHERE job = %s AND ok = %s ORDER BY id DESC LIMIT 1", (job, int(ok)))
    return rows[0] if rows else None


# --- viewers' comments ----------------------------------------------------

def save_comments(rows: list[dict]) -> int:
    """New top-level comments (text and likes only, never who wrote them); returns how many were new."""
    added = 0
    with connect() as db:
        for r in rows:
            if db.query("SELECT 1 FROM comments WHERE comment_id = %s", (r["comment_id"],)):
                db.query("UPDATE comments SET likes = %s WHERE comment_id = %s", (r["likes"], r["comment_id"]))
                continue
            db.query("INSERT INTO comments (comment_id, youtube_id, text, likes, published_at) VALUES (%s, %s, %s, %s, %s)",
                     (r["comment_id"], r["youtube_id"], r["text"], r["likes"], r["published_at"]))
            added += 1
    return added


def recent_comments(days: int = 30, limit: int = 30) -> list[dict]:
    with connect() as db:
        return db.query("SELECT * FROM comments WHERE published_at >= %s ORDER BY likes DESC, published_at DESC LIMIT %s",
                        (now_iso(-timedelta(days=days)), limit))


def start_run(job: str) -> int:
    with connect() as db:
        return db.query("INSERT INTO runs (job, started_at) VALUES (%s, %s) RETURNING id", (job, now_iso()))[0]["id"]


def finish_run(run_id: int, ok: bool, detail: dict) -> None:
    with connect() as db:
        db.query("UPDATE runs SET finished_at = %s, ok = %s, detail = %s WHERE id = %s",
                 (now_iso(), int(ok), redact(json.dumps(detail, default=str))[:4000], run_id))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.strip().splitlines()[0])
    parser.add_argument("command", choices=["recent"])
    parser.parse_args()

    try:
        with connect() as db:
            videos = db.query("SELECT id, created_at, status, format, theme, youtube_id, publish_at, error "
                              "FROM videos ORDER BY id DESC LIMIT 10")
            runs = db.query("SELECT job, started_at, ok, detail FROM runs ORDER BY id DESC LIMIT 10")
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1

    print("Videos:")
    for v in videos:
        print(f"  #{v['id']} {v['status']:<9} {v['format'] or '':<9} {v['theme'] or ''}"
              f"  {v['youtube_id'] or ''} {v['publish_at'] or ''} {v['error'] or ''}")
    print("Runs:")
    for r in runs:
        print(f"  {r['started_at']} {r['job']:<8} {'ok' if r['ok'] else 'FAILED' if r['ok'] == 0 else 'running'}"
              f"  {(r['detail'] or '')[:120]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
