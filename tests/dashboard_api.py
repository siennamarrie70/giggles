"""The dashboard's API on the pretend world: every route, the guard, the sign-in, and each button's effect."""
import sys
sys.argv = ["pretend_dashboard.py", "0", "week"]
import pretend_dashboard as d  # noqa: E402,F401  (seeds the pretend week)
from fastapi.testclient import TestClient  # noqa: E402
import json, time, os  # noqa: E401,E402
from dashboard import api  # noqa: E402
from pretend_dashboard import app, db, publisher, youtube_upload  # noqa: E402

LOCAL = {"client": ("127.0.0.1", 5000), "base_url": "http://localhost:8000"}
c = TestClient(app.app, **LOCAL)
H = {"X-Dashboard": "1"}
n = 0
def ok(what, cond, more=""):
    global n
    n += 1
    if not cond:
        print("FAILED:", what, more)
        ok.bad = True
ok.bad = False

# every route answers
for path in ("/", "/ui/app.js", "/ui/app.css", "/api/state", "/api/queue", "/api/results", "/api/activity", "/api/settings", "/api/youtube", "/api/instagram", "/about", "/privacy"):
    r = c.get(path)
    ok(path, r.status_code == 200, r.text[:200])
ok("unknown ui file", c.get("/ui/api.py").status_code == 404)
ok("unknown ui path", c.get("/ui/..%2Fapi.py").status_code == 404)
q = c.get("/api/queue").json()
ok("queue shape", len(q["days"]) == 7 and sum(bool(x["short"]) for x in q["days"]) == 6 and len(q["posted"]) == 7 and len(q["aside"]) == 1, [len(q["days"]), len(q["posted"]), len(q["aside"])])
ok("a Short's sentences", q["days"][0]["short"]["lines"][0].startswith("What if") and len(q["days"][0]["short"]["lines"]) == 5, q["days"][0]["short"]["lines"][:1])
ok("days in order", [x["at"] for x in q["days"]] == sorted(x["at"] for x in q["days"]))
ok("youtube asked", q["youtube"] == {"asked": True, "error": None}, q["youtube"])
st = c.get("/api/state").json()
ok("state", st["waiting"] == 6 and not st["paused"] and st["schedule"] == {"timezone": "Asia/Kolkata", "post_at": "18:00"}, st)
ok("no secret in answers", not any(w in (c.get(p).text) for p in ("/api/state", "/api/settings", "/api/instagram", "/api/youtube") for w in (os.environ["REELS_KEY"], os.environ.get("PROMPTS_KEY") or "none-here-x")))

# the guard
ok("no header", c.post("/api/pause", json={"paused": True}).status_code == 403)
ok("other site", c.post("/api/pause", json={"paused": True}, headers={**H, "Origin": "https://evil.example"}).status_code == 403)
ok("own page", c.post("/api/reels", json={"on": True}, headers={**H, "Origin": "http://localhost:8000", "Sec-Fetch-Site": "same-origin"}).status_code == 200)
ok("other host", TestClient(app.app, client=("127.0.0.1", 5000), base_url="http://evil.example").get("/api/state").status_code in (403, 404, 503))
ok("from the network", TestClient(app.app, client=("192.168.1.9", 5000), base_url="http://localhost:8000").get("/api/state").status_code in (403, 404, 503))
ok("big body", c.post("/api/pause", content=b"{" + b" " * 300_000 + b"}", headers=H).status_code == 422)
ok("not json", c.post("/api/pause", content=b"nope", headers=H).status_code in (400, 422))
for body in ({}, {"paused": "false"}, {"paused": 0}, {"paused": None}):
    db.set_paused(True)
    ok(f"an unclear switch changes nothing: {body}", c.post("/api/pause", json=body, headers=H).status_code == 422 and db.paused())
db.set_paused(False)
ok("... the Reels' too", all(c.post("/api/reels", json=b, headers=H).status_code == 422 for b in ({}, {"on": "true"}, {"on": 1})) and publisher.reels_on())
r = c.get("/api/health"); ok("health needs its key", r.status_code == 401)
for name in ("Content-Security-Policy", "X-Frame-Options", "X-Content-Type-Options"):
    ok(name, name in c.get("/api/state").headers)

# the buttons
days = [x["short"]["id"] for x in q["days"] if x["short"]]
asked = []
for name in ("publish_now", "unschedule", "delete"):
    setattr(youtube_upload, name, (lambda nm: lambda vid: asked.append((nm, vid)) or {"id": vid})(name))
post = lambda path, body: c.post(path, json=body, headers=H)  # noqa: E731
r = post(f"/api/videos/{days[1]}/youtube", {"action": "stop"}); ok("stop", r.status_code == 200 and r.json()["status"] == "stopped" and r.json()["platforms"]["instagram"]["state"] == "cancelled", r.text[:300])
ok("stop again refused", post(f"/api/videos/{days[1]}/youtube", {"action": "stop"}).status_code == 409)
r = post(f"/api/videos/{days[1]}/youtube", {"action": "delete"}); ok("delete a stopped one", r.status_code == 200 and r.json()["status"] == "deleted", r.text[:200])
r = post(f"/api/videos/{days[0]}/youtube", {"action": "now"}); ok("post now", r.status_code == 200 and r.json()["platforms"]["youtube"]["state"] == "public" and r.json()["platforms"]["instagram"]["state"] == "waiting", r.text[:300])
ok("youtube was asked", [a for a, _ in asked] == ["unschedule", "delete", "publish_now"], asked)
r = post(f"/api/videos/{days[2]}/instagram", {"action": "delete"}); ok("take the reel off", r.status_code == 200 and r.json()["platforms"]["instagram"]["state"] == "cancelled" and r.json()["status"] == "scheduled", r.text[:300])
r = post(f"/api/videos/{days[3]}/instagram", {"action": "now"}); ok("reel now starts", r.status_code == 200 and r.json()["kind"] == "reel", r.text[:300])
for _ in range(60):
    t = c.get(f"/api/tasks/{r.json()['id']}").json()
    if t["status"] != "running": break
    time.sleep(0.1)
ok("reel now posted", t["status"] == "done" and t["result"]["instagram"] == "posted" and db.get_video(days[3])["plan"]["instagram"]["status"] == "posted", t)
ok("unknown action", post(f"/api/videos/{days[3]}/youtube", {"action": "sing"}).status_code == 422)
ok("unknown short", post("/api/videos/9999/youtube", {"action": "stop"}).status_code == 404)
ok("no reel at all twice", post(f"/api/videos/{days[2]}/instagram", {"action": "delete"}).status_code == 409)
def denied(vid): raise youtube_upload.NotAllowed("YouTube needs your OK")
youtube_upload.unschedule = denied
r = post(f"/api/videos/{days[4]}/youtube", {"action": "stop"}); ok("needs permission", r.status_code == 403 and r.json()["detail"]["reconnect"] is True and db.get_video(days[4])["status"] == "scheduled", r.text[:200])

# pause and resume, YouTube refusing one of them for a while
def unschedule(vid):
    if vid == db.get_video(days[5])["youtube_id"] and flaky["on"]: raise RuntimeError("backendError")
    return {"id": vid}
flaky = {"on": True}
youtube_upload.unschedule = unschedule
r = post("/api/pause", {"paused": True}).json(); ok("pause", r["paused"] and r["changed"] == 3 and r["failed"] == 1, r)
ok("state paused", c.get("/api/state").json()["paused"] and c.get("/api/state").json()["held"] == 3)
flaky["on"] = False
r = post("/api/pause", {"paused": True}).json(); ok("pause again takes the last", r["changed"] == 1 and r["failed"] == 0, r)
q = c.get("/api/queue").json()
ok("held show paused reels", all(v["platforms"]["youtube"]["state"] == "held" for v in q["aside"] if v["status"] == "held") and {v["platforms"]["instagram"]["state"] for v in q["aside"] if v["status"] == "held"} <= {"held", "cancelled", "posted"}, [v["platforms"]["instagram"]["state"] for v in q["aside"]])
ok("held in order", [v["id"] for v in q["aside"] if v["status"] == "held"] == days[2:], [v["id"] for v in q["aside"]])
r = post("/api/pause", {"paused": False}).json(); ok("resume", not r["paused"] and r["changed"] == 4, r)
q = c.get("/api/queue").json(); ok("new days, same order", [x["short"]["id"] for x in q["days"] if x["short"] and x["short"]["id"] != days[0]] == days[2:], q["days"][0]["at"])
ok("one a day", len({x["at"] for x in q["days"]}) == len(q["days"]))

# reels switch, tasks, connections
ok("reels off", post("/api/reels", {"on": False}).json() == {"on": False} and publisher.reels_on() is False)
ok("reels on", post("/api/reels", {"on": True}).json() == {"on": True} and publisher.reels_on() is True)
LOGIN = {"token": "x" * 60, "app_id": "123456789", "app_secret": "a" * 32}
r = c.delete("/api/instagram", headers=H).json(); ok("disconnect stops the reels, in the cloud too", r["connected"] is False and publisher.reels_switch() is False, r)
r = post("/api/instagram/connect", LOGIN).json(); ok("connecting again puts them back on", r["connected"] and r["on"] is True and publisher.reels_on() is True, r)
post("/api/reels", {"on": False}); c.delete("/api/instagram", headers=H); r = post("/api/instagram/connect", LOGIN).json(); ok("off by you stays off", r["on"] is False, r)
post("/api/reels", {"on": True})
ok("numbers", post("/api/tasks/numbers", {}).status_code == 200)
ok("connect needs a client file", post("/api/tasks/connect", {}).status_code == 409)
ok("a wrong file", c.put("/api/youtube/client", content=b'{"web": {}}', headers=H).status_code == 422)
ok("a too big file", c.put("/api/youtube/client", content=b"x" * 70_000, headers=H).status_code == 422)
ok("a right file", c.put("/api/youtube/client", content=json.dumps({"installed": {"client_id": "a", "client_secret": "b"}}).encode(), headers=H).status_code == 200 and api.CLIENT_FILE.exists() and "week-" in str(api.CLIENT_FILE))
r = post("/api/tasks/connect", {}); ok("connect", r.status_code == 200, r.text[:200])
ok("unknown task", post("/api/tasks/make", {}).status_code == 404)
ok("telegram off", post("/api/notify/test", {}).status_code == 409)

# with a username and password: only after signing in
os.environ.update(DASHBOARD_USERNAME="tester", DASHBOARD_PASSWORD="correct-horse-battery-staple-9")
s = TestClient(app.app, **LOCAL, follow_redirects=False)
ok("closed without signing in", s.get("/api/state").status_code == 401 and s.get("/api/queue").status_code == 401 and s.get("/").status_code in (302, 303, 307), s.get("/").status_code)
ok("wrong password", "e=wrong" in s.post("/login", data={"username": "tester", "password": "nope"}, headers={"Origin": "http://localhost:8000"}).headers.get("location", ""))
r = s.post("/login", data={"username": "tester", "password": "correct-horse-battery-staple-9"}, headers={"Origin": "http://localhost:8000"})
ok("signs in", r.status_code in (302, 303) and s.get("/api/state").status_code == 200, (r.status_code, r.headers.get("location")))
ok("signs out", s.post("/logout", headers=H).status_code == 200 and s.get("/api/state").status_code == 401)

# on Vercel
os.environ.pop("DASHBOARD_USERNAME"); os.environ.pop("DASHBOARD_PASSWORD")
api.ON_VERCEL = True
v = TestClient(app.app, client=("1.2.3.4", 1), base_url="https://x.vercel.app")
ok("Vercel without a password is closed", v.get("/api/state").status_code in (403, 404, 503), v.get("/api/state").status_code)
api.ON_VERCEL = False
print(f"{n} checks,", "SOME FAILED" if ok.bad else "all pass")
sys.exit(ok.bad)
