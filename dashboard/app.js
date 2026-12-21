// The dashboard's page: five views (Queue, Results, Channels, Settings, Activity) drawn from the JSON API in api.py.
// Nothing is made here: Claude makes the Shorts, the cloud posts them, and this shows where they stand.

const $ = (sel, root = document) => root.querySelector(sel);
const $$ = (sel, root = document) => [...root.querySelectorAll(sel)];
const SVG_NS = "http://www.w3.org/2000/svg";

// Where a Short stands on each platform (platforms() in tools/post/publisher.py): its label and colour.
const ON_YOUTUBE = { stored: ["Goes to YouTube next", "run"], uploading: ["Uploading…", "run"], scheduled: ["Scheduled", "run"],
                     public: ["Public", "ok"], held: ["Paused", "warn"], hidden: ["Private in Studio", "warn"],
                     rejected: ["Refused", "bad"], failed: ["Refused", "bad"], gone: ["Deleted in Studio", "bad"],
                     stopped: ["Stopped", "idle"], deleted: ["Deleted", "idle"] };
const ON_INSTAGRAM = { none: ["Not for Instagram", "idle"], waiting: ["Waits for its time", "run"], due: ["Posting soon", "run"],
                       retry: ["Trying again", "warn"], posting: ["Posting…", "run"], held: ["Paused", "warn"], posted: ["Posted", "ok"],
                       failed: ["Didn't post", "bad"], skipped: ["Skipped", "idle"], cancelled: ["Taken off", "idle"],
                       deleted: ["Deleted", "idle"] };
const KINDS = { space: "Space & physics", body: "The human body", history: "History the other way", money: "Money & economy",
                tech: "Technology", earth: "Nature & Earth", society: "Everyday life" };
const TRAITS = [["look", "Look"], ["kind", "Kind of question"], ["opening", "Opening question"], ["length", "Length"]];
const ASK = "make this week's 7 Shorts";
const VIEWS = ["queue", "results", "channels", "settings", "activity"];

const state = { app: null, queue: null, task: null, watching: null };

// ------------------------------------------------------------------ helpers

/** Build DOM safely: text always goes in as text, never as HTML. */
// A link or picture address is used only if it's a web address, one of the dashboard's own, an email or a picture kept
// with a Short: a "javascript:" address would run code here when clicked.
const SAFE_URL = /^(https?:\/\/|\/(?!\/)|#|mailto:|data:image\/)/i;

function h(tag, attrs = {}, ...children) {
  const el = document.createElement(tag);
  for (const [key, value] of Object.entries(attrs || {})) {
    if (value === null || value === undefined || value === false) continue;
    if ((key === "href" || key === "src") && !SAFE_URL.test(String(value).trim())) continue;
    if (key.startsWith("on")) el.addEventListener(key.slice(2), value);
    else if (key === "class") el.className = value;
    else if (key === "style") el.style.cssText = value;
    else if (key === "dataset") Object.assign(el.dataset, value);
    else if (key === "value") el.value = value;
    else el.setAttribute(key, value === true ? "" : value);
  }
  for (const child of children.flat(Infinity)) {
    if (child === null || child === undefined || child === false) continue;
    el.append(child instanceof Node ? child : String(child));
  }
  return el;
}

function icon(id, cls = "") {
  const svg = document.createElementNS(SVG_NS, "svg");
  svg.setAttribute("class", cls);
  svg.setAttribute("aria-hidden", "true");
  const use = document.createElementNS(SVG_NS, "use");
  use.setAttribute("href", `#${id}`);
  svg.append(use);
  return svg;
}

async function api(path, { method = "GET", json, raw } = {}) {
  const init = { method, headers: {} };
  if (method !== "GET") init.headers["X-Dashboard"] = "1";
  if (json !== undefined) {
    init.headers["Content-Type"] = "application/json";
    init.body = JSON.stringify(json);
  }
  if (raw !== undefined) {
    init.headers["Content-Type"] = "application/octet-stream";
    init.body = raw;
  }
  const res = await fetch(path, init);
  const data = (res.headers.get("content-type") || "").includes("json") ? await res.json() : null;
  if (!res.ok) {
    const detail = data && data.detail;
    if (res.status === 401 && detail?.signin) location.assign("/login");  // signed out (30 days, or a new password)
    const error = new Error(Array.isArray(detail) ? detail.map(d => d.msg).join("; ")
                            : detail?.message || detail || `${res.status} ${res.statusText}`);
    error.reconnect = Boolean(detail?.reconnect);  // YouTube needs your OK once on Google's page
    throw error;
  }
  return data;
}

function toast(message, kind = "info", ms = 4500) {
  const el = h("div", { class: `toast ${kind}`, role: kind === "error" ? "alert" : "status" }, message);
  $("#toasts").append(el);
  setTimeout(() => {
    el.classList.add("leaving");
    setTimeout(() => el.remove(), 320);
  }, ms);
}

const plural = (n, word) => `${n} ${word}${n === 1 ? "" : "s"}`;
const cap = s => s ? s[0].toUpperCase() + s.slice(1) : "";
const secs = s => s ? `${Math.round(s)} s` : "–";

/** Every time here is on the channel's clock (India), wherever the browser is. */
const zone = () => state.app?.schedule.timezone;
const shown = (iso, options, tz = zone()) => new Date(iso).toLocaleString("en-GB", { timeZone: tz, ...options });
const clock = (iso, tz) => shown(iso, { hour: "2-digit", minute: "2-digit" }, tz);
const date = iso => shown(iso, { weekday: "short", day: "numeric", month: "short" });
const when = iso => `${dayName(iso)}, ${clock(iso)}`;
const mid = text => text.replace(/^(Today|Tomorrow|Yesterday)/, w => w.toLowerCase());  // (a day in the middle of a sentence)

/** "Today", "Tomorrow", "Yesterday" or "Mon 28 Dec". */
function dayName(iso) {
  const day = t => shown(t, { year: "numeric", month: "2-digit", day: "2-digit" });
  const near = [["Today", 0], ["Tomorrow", 1], ["Yesterday", -1]].find(([, n]) => day(iso) === day(Date.now() + n * 864e5));
  return near ? near[0] : date(iso);
}

/** "in 17 minutes", "in 41 hours", "in 3 days": from two days on, days as the calendar counts them. */
function fromNow(iso) {
  const diff = new Date(iso) - Date.now(), far = Math.abs(diff);
  const say = (n, unit) => new Intl.RelativeTimeFormat("en", { numeric: "auto" }).format(Math.round(n), unit);
  if (far < 3.6e6) return say(diff / 6e4, "minute");
  if (far < 2 * 8.64e7) return say(diff / 3.6e6, "hour");
  const day = t => Date.parse(new Intl.DateTimeFormat("en-CA", { timeZone: zone() }).format(new Date(t)));
  return say((day(iso) - day(Date.now())) / 8.64e7, "day");
}

// ------------------------------------------------------------------ pieces every view uses

function pill(text, tone = "idle") {
  return h("span", { class: "pill", dataset: { tone } }, text);
}

function pageHead({ title, lede, actions = [] }) {
  return h("header", { class: "page-head" },
    h("div", {}, h("h1", {}, title), lede && h("p", { class: "lede" }, lede)),
    actions.length > 0 && h("div", { class: "actions" }, actions));
}

function kpis(items) {
  return h("div", { class: "kpis" }, items.filter(Boolean).map(({ label, value, unit, note, tone }) =>
    h("div", { class: "kpi", dataset: tone ? { tone } : {} },
      h("p", { class: "kpi-label" }, label),
      h("p", { class: `kpi-value${String(value).length > 13 ? " long" : ""}` }, value, unit && h("small", {}, ` ${unit}`)),
      note && h("p", { class: "kpi-note" }, note))));
}

function section({ title, text, actions, body, cls = "" }) {
  return h("section", { class: `section ${cls}`.trim() },
    h("div", { class: "section-head" }, h("div", {}, h("h2", {}, title), text && h("p", {}, text)), actions),
    body);
}

function table(head, rows, cls = "") {
  return h("div", { class: "card table-wrap" },
    h("table", { class: `table ${cls}`.trim() },
      h("thead", {}, h("tr", {}, head.map(c => typeof c === "string" ? h("th", {}, c) : h("th", c[1] || {}, c[0])))),
      h("tbody", {}, rows)));
}

function empty(title, text, ...more) {
  return h("div", { class: "card" }, h("div", { class: "empty" }, h("h3", {}, title), text && h("p", {}, text), more));
}

function banner(tone, title, ...text) {
  return h("div", { class: "callout banner", dataset: { tone } }, h("b", {}, `${title} `), text);
}

/** A button that asks Claude's sentence onto the clipboard. */
function copyAsk() {
  return h("button", { class: "btn btn-sm", type: "button", onclick: async () => {
    try {
      await navigator.clipboard.writeText(ASK);
      toast("Copied. Paste it to Claude Code in the project's folder.", "ok");
    } catch {
      toast(`Type to Claude: ${ASK}`);
    }
  } }, "Copy the request");
}

const outside = (href, text) => h("a", { href, target: "_blank", rel: "noopener" }, text);

// ------------------------------------------------------------------ the frame: connections, switch, task in progress

async function loadState() {
  state.app = await api("/api/state");
  renderFrame();
  if (state.app.task && state.watching !== state.app.task.id) watchTask(state.app.task);
}

function renderFrame() {
  const a = state.app;
  const s = a.services;
  const ig = s.instagram;
  $("#channel-name").textContent = a.channel;
  $("#signout-box").hidden = !a.login;
  document.title = `${a.channel} · Control room`;
  $("#count-queue").textContent = a.waiting || "";

  const rows = [
    ["YouTube", s.youtube ? "ok" : "bad", s.youtube ? "Connected" : "Not connected", "#channels"],
    ["Instagram", ig.down ? "bad" : ig.on ? "ok" : "off",
     ig.down ? "Refused by Meta" : ig.on ? "Reels on" : ig.connected ? "Reels off" : "Not connected", "#channels"],
    ["Cloud", !s.cloud ? "off" : s.cloud.ok === 0 ? "bad" : "ok", s.cloud ? `Ran ${fromNow(s.cloud.at)}` : "No run yet", "#activity"],
    ["Database", "ok", s.database === "cloud" ? "In the cloud" : "This computer", null],
  ];
  $("#services").replaceChildren(...rows.map(([name, tone, text, href]) => h("li", {},
    h(href ? "a" : "span", { href },
      h("span", { class: "inline" }, h("span", { class: "dot", dataset: { tone } }), name), h("small", {}, text)))));

  const on = !a.paused;
  $("#autopost").checked = on;
  $("#autopost-label").textContent = on ? "Posting is on" : "Posting is paused";
  $("#autopost-sub").textContent = on ? `One Short a day at ${a.schedule.post_at}` : "Nothing goes up";
  $("#pause-switch").title = "Off: nothing goes up, here or in the cloud, and YouTube's schedule is emptied. On: the waiting "
                             + "Shorts get the next free days.";
}

async function switchPosting(e) {
  const on = e.target.checked;
  const n = on ? state.app.held : state.app.waiting;
  const ask = on
    ? `Switch posting on?\n\n${n ? `${plural(n, "waiting Short")} ${n === 1 ? "gets" : "get"} the next free ${state.app.schedule.post_at} again, in the same order.` : "The next stored Short goes up at its time."}`
    : `Pause posting?\n\nNothing goes up on YouTube or Instagram until you switch it on again.${n ? ` ${plural(n, "waiting Short")} ${n === 1 ? "stays" : "stay"} on YouTube, private and without a time.` : ""}`;
  if (!confirm(ask)) {
    e.target.checked = !on;
    return;
  }
  e.target.disabled = true;
  try {
    const r = await api("/api/pause", { method: "POST", json: { paused: !on } });
    toast(on ? `Posting is on.${r.changed ? ` ${plural(r.changed, "Short")} got new days.` : ""}` : "Posting is paused.", "ok");
    if (r.failed) toast(`YouTube didn't change ${plural(r.failed, "Short")} just now: the cloud's next run tries again.`, "error", 9000);
  } catch (err) {
    e.target.checked = !on;
    toast(err.message, "error", 9000);
  }
  e.target.disabled = false;
  await refresh();
}

/** The state and the open view again, after something changed. */
async function refresh() {
  await loadState().catch(() => {});
  await loaders[currentView()]().catch(e => toast(e.message, "error", 7000));
}

function watchTask(task, after) {
  state.task = task;
  state.watching = task.id;
  renderTask();
  const done = async () => {
    const finished = state.task;  // (refresh may follow another task that's going)
    state.watching = null;
    if (finished.status === "error") toast(finished.error, "error", 9000);
    else toast(taskSummary(finished), "ok", 6000);
    await refresh();
    after?.(finished);
  };
  const poll = async () => {
    if (state.watching !== task.id) return;
    try {
      state.task = await api(`/api/tasks/${task.id}`);
    } catch (e) {
      state.task = { ...state.task, status: "error", error: e.message };
    }
    renderTask();
    if (state.task.status === "running") setTimeout(poll, 1000);
    else await done();
  };
  if (task.status === "running") setTimeout(poll, 700);
  else done();
}

function taskSummary(t) {
  const r = t.result || {};
  if (t.kind === "reel") return r.instagram === "posted" ? "Its Reel is on Instagram now." : "Done.";
  if (t.kind === "numbers") return typeof r.skipped === "string" ? `Nothing to read: ${r.skipped}.` : `Read the numbers of ${plural(r.updated || 0, "Short")}.`;
  if (t.kind === "connect") return `YouTube connected: ${r.channel}` + (r.manage === false ? ". Post now, Stop and Delete still can't work: that box was left unticked on Google's page." : "");
  return "Done.";
}

function renderTask() {
  const t = state.task;
  const box = $("#task");
  if (!t) return box.replaceChildren();
  const running = t.status === "running";
  const last = t.steps[t.steps.length - 1];
  const steps = h("ol", { class: "task-steps", hidden: true },
    t.steps.map(s => h("li", {}, h("span", { class: "t" }, `${Math.round(s.at)}s`), h("span", {}, s.text))),
    t.error && h("li", {}, h("span", { class: "t" }, "!"), h("span", { class: "err" }, t.error)),
    !t.steps.length && !t.error && h("li", {}, h("span", { class: "t" }, "0s"), h("span", {}, running ? "Starting…" : "Done")));
  box.replaceChildren(
    h("div", { class: "task-chip", dataset: { status: t.status } },
      running ? h("span", { class: "spinner", "aria-hidden": "true" })
              : h("span", { class: "task-mark", "aria-hidden": "true" }, t.status === "done" ? "✓" : "!"),
      h("span", { class: "task-text" },
        h("b", {}, running ? `${t.label}…` : t.status === "done" ? `${t.label}: done` : `${t.label}: didn't work`),
        h("small", {}, t.error || last?.text || (running ? "Starting…" : ""))),
      h("button", { class: "btn btn-sm btn-ghost", type: "button", onclick: () => { steps.hidden = !steps.hidden; } }, "Steps"),
      !running && h("button", { class: "btn btn-sm btn-ghost", type: "button", "aria-label": "Dismiss",
                                onclick: () => { state.task = null; renderTask(); } }, "✕")),
    steps);
}

async function startTask(path, json = {}, after) {
  try {
    watchTask(await api(path, { method: "POST", json }), after);
  } catch (e) {
    toast(e.message, "error", 9000);
  }
}

// ------------------------------------------------------------------ your buttons beside a Short

/** YouTube: "now" (public at once), "stop" (private, off the schedule) or "delete", each asked first. */
async function youtubeAction(v, action, asked = false) {
  const yt = v.platforms.youtube;
  const reel = v.platforms.instagram;
  const there = Boolean(v.platforms.youtube.can.open);
  const due = yt.at && yt.state !== "held" ? ` instead of ${mid(when(yt.at))}` : "";
  const reelNote = reel.state === "posted" ? " Its Reel stays on Instagram (its own Delete removes it there)."
    : ["waiting", "due", "retry", "held", "failed", "skipped"].includes(reel.state) ? " Its Reel won't go on Instagram either." : "";
  const text = {
    now: `Post “${v.title}” on YouTube now?\n\nIt goes public right away${due}.`
         + (reel.state === "waiting" ? ` Its Reel still goes on Instagram ${mid(when(reel.at))}, or press Post now on that side too.` : ""),
    stop: `Stop “${v.title}”?\n\n${there ? "It stays on YouTube as a private video only you can see; you can still publish it in YouTube Studio."
          : "It hasn't gone to YouTube yet, and now it won't."} Its day becomes free.${reelNote}`,
    delete: yt.state === "public"
      ? `Delete “${v.title}” from YouTube?\n\nIt's public: this removes it for good, with its views and comments.${reelNote}`
      : `Delete “${v.title}”?\n\nThis removes it for good${there ? " from YouTube" : ""}, and its day becomes free.${reelNote}`,
  }[action];
  if (!asked && !confirm(text)) return;
  try {
    await api(`/api/videos/${v.id}/youtube`, { method: "POST", json: { action } });
    toast({ now: "Public on YouTube now.", stop: "Stopped: it won't go public by itself.", delete: "Deleted." }[action], "ok");
    await refresh();
  } catch (e) {
    if (e.reconnect && state.app.local) return allowManaging(() => youtubeAction(v, action, true), action);
    toast(e.message, "error", 9000);
  }
}

/** Instagram: "now" posts its Reel at once (a task: a few minutes), "delete" deletes a posted Reel or takes one that
 *  isn't posted yet off. */
async function instagramAction(v, action) {
  const reel = v.platforms.instagram;
  if (action === "now") {
    const early = v.platforms.youtube.state !== "public" ? ", before it's public on YouTube" : "";
    if (confirm(`Post “${v.title}” to Instagram now?\n\nIt goes up as a Reel right away${early}. Getting it there takes a few minutes.`)) {
      startTask(`/api/videos/${v.id}/instagram`, { action });
    }
    return;
  }
  const posted = reel.state === "posted";
  if (!confirm(posted
      ? `Delete the Reel of “${v.title}” from Instagram?\n\nThis removes it for good, with its likes and comments. YouTube isn't affected.`
      : `Take “${v.title}” off Instagram?\n\nIts Reel won't be posted. YouTube isn't affected.`)) return;
  try {
    await api(`/api/videos/${v.id}/instagram`, { method: "POST", json: { action } });
    toast(posted ? "Deleted from Instagram." : "Taken off: it won't be posted on Instagram.", "ok");
    await refresh();
  } catch (e) {
    toast(e.message, "error", 12000);
  }
}

/** Google's page for the one permission Post now, Stop and Delete need; `then` runs once it's given. */
function allowManaging(then, action) {
  const after = action ? ` Then the ${{ now: "Post now", stop: "Stop", delete: "Delete" }[action]} finishes by itself.` : "";
  if (!confirm("YouTube hasn't let this app change or delete your videos yet. It needs your OK once.\n\n"
               + "Press OK and Google's page opens in your browser: pick your channel, tick “See, edit, and permanently "
               + `delete your YouTube videos…” (or Select all) and press Continue.${after}\n\n`
               + "If Google warns that it hasn't verified the app: it's your own app, so continue (Advanced → Go to …).")) return;
  startTask("/api/tasks/connect", {}, t => t.status === "done" && t.result?.manage && then?.());
}

/** What a Short's YouTube or Instagram side says beside its state. */
function sideDetail(p, which) {
  const at = iso => iso ? `${mid(when(iso))} (${fromNow(iso)})` : "";
  if (which === "youtube") {
    return { stored: p.error || `within a few hours, then public ${at(p.at)}`, scheduled: `public ${at(p.at)}`, public: p.at ? `since ${mid(when(p.at))}` : "",
             held: p.error || "private, without a time until you switch posting on", hidden: "made private in YouTube Studio: it won't go public by itself",
             rejected: p.error || "", failed: p.error || "", gone: "deleted in YouTube Studio", stopped: "private: it won't go public by itself" }[p.state] || "";
  }
  return { waiting: `goes up ${at(p.at)}`, due: state.app.paused ? "posting is paused" : "at the cloud's next run",
           retry: `${p.retry_at ? `again ${mid(when(p.retry_at))}` : "again soon"}${p.error ? `: ${p.error}` : ""}`,
           posted: p.posted_at ? `since ${mid(when(p.posted_at))}` : "", held: "gets its Short's new day", failed: p.error || "", skipped: p.error || "", cancelled: p.because || "" }[p.state] || "";
}

/** A Short's side on YouTube or Instagram: where it stands, and the buttons that work there now. */
function side(v, which) {
  const p = v.platforms[which];
  const yt = which === "youtube";
  const [label, tone] = (yt ? ON_YOUTUBE : ON_INSTAGRAM)[p.state] || [cap(p.state), "idle"];
  const detail = sideDetail(p, which);
  const button = (action, text, danger = false) => p.can[action] && h("button", {
    class: `btn btn-xs${danger ? " btn-danger" : ""}`, type: "button", disabled: !yt && action === "now" && !state.app.local,
    title: !yt && action === "now" && !state.app.local ? "From the dashboard on your computer" : null,
    onclick: () => (yt ? youtubeAction : instagramAction)(v, action) }, text);
  const href = yt ? p.url : p.url || p.profile;
  return h("div", { class: "part" },
    h("div", { class: "part-state" }, pill(label, tone), detail && h("small", {}, detail)),
    h("div", { class: "part-actions" },
      p.can.open && h("a", { class: "btn btn-xs", href, target: "_blank", rel: "noopener" }, yt && p.state !== "public" ? "Studio ↗" : "Open ↗"),
      button("now", "Post now"), yt && button("stop", "Stop"), button("delete", "Delete", true)));
}

// ------------------------------------------------------------------ 01 the Queue

async function loadQueue() {
  const fresh = await api("/api/queue");
  state.queue = fresh;
  const id = Number(location.hash.split("/")[1]);
  const everything = [...fresh.days.map(d => d.short).filter(Boolean), ...fresh.posted, ...fresh.aside];
  const one = everything.find(v => v.id === id);
  $("#view-queue").replaceChildren(...(one ? shortPage(one) : queuePage(fresh)));
}

function pausedBanner(a) {
  return a.paused && banner("warn", "Posting is paused.",
    a.held ? `${plural(a.held, "Short")} ${a.held === 1 ? "waits" : "wait"} on YouTube, private and without a time. ` : "",
    "Switch it on above and the waiting Shorts get the next free days, in the same order.");
}

/** What needs you, or explains why something waits. */
function queueBanners(q) {
  const a = state.app;
  const down = a.services.instagram.down;
  return [
    pausedBanner(a),
    a.services.youtube && !a.services.youtube_manage && banner("warn", "Post now, Stop, Delete and Pause need your OK on YouTube once.",
      a.local ? h("button", { class: "btn btn-sm", type: "button", onclick: () => allowManaging() }, "Allow it now")
              : "Allow it from the dashboard on your computer."),
    !a.services.youtube && banner("bad", "YouTube isn't connected.", "Nothing can go up. ", h("a", { href: "#channels" }, "Connect it on the Channels page")),
    a.services.uploads_wait && banner("warn", "YouTube takes no uploads for now.", `It's tried again ${mid(when(a.services.uploads_wait))}. Nothing to do.`),
    down && banner("warn", `Instagram has taken no Reels since ${mid(when(down.since))}.`,
      `Meta refuses the connection (${down.error}). The Reels wait, up to 2 days after their time. developers.facebook.com, My Apps, shows whether Meta blocked your app, and why. `,
      h("a", { href: "#channels" }, "Channels page")),
    q.youtube.error && banner("warn", "YouTube didn't say how they stand just now", `(${q.youtube.error}). It's asked again in 2 minutes.`),
  ].filter(Boolean);
}

/** One day of the strip: its cover, or an empty frame (a paused Short has no day, only its place in the order). */
function dayTile(d) {
  const v = d.short;
  const [label, tone] = v ? ON_YOUTUBE[v.platforms.youtube.state] || ["", "idle"] : ["", "off"];
  const inside = [
    h("span", { class: "day-when" }, d.place ? h("b", {}, `No. ${d.place}`) : [h("b", {}, dayName(d.at)), h("small", {}, clock(d.at))]),
    h("span", { class: "day-cover" }, v?.cover ? h("img", { src: v.cover, alt: "", loading: "lazy" }) : h("span", {}, v ? "No cover" : "Free")),
    h("span", { class: "day-title" }, v ? v.title : "Nothing yet"),
    v && h("span", { class: "day-state" }, h("span", { class: "dot", dataset: { tone } }), label),
  ];
  return h("li", {}, v ? h("a", { class: "day", href: `#queue/${v.id}`, title: v.title }, inside) : h("div", { class: "day day-free" }, inside));
}

const sideHead = (id, name) => [[icon(id, "th-ic"), name], { class: "col-part" }];

/** A Short in a table: its time, its title and where it stands. */
function shortRow(v, at) {
  return h("tr", {},
    h("td", { class: "col-time" }, at ? [h("b", {}, dayName(at)), h("small", { class: "block muted" }, clock(at))] : h("span", { class: "muted" }, "No day")),
    h("td", { class: "title-cell" }, h("a", { href: `#queue/${v.id}` }, h("b", {}, v.title)), h("small", {}, [v.look, KINDS[v.kind]].filter(Boolean).join(" · "))),
    h("td", { class: "col-part", "data-label": "YouTube" }, side(v, "youtube")),
    h("td", { class: "col-part", "data-label": "Instagram" }, side(v, "instagram")));
}

const shortsTable = rows => table([["Day", { class: "col-time" }], "Short", sideHead("ic-youtube", "YouTube"), sideHead("ic-instagram", "Instagram")], rows, "schedule");

function queuePage(q) {
  const a = state.app;
  const waiting = q.days.filter(d => d.short);
  const next = waiting[0];
  const held = q.aside.filter(v => v.status === "held");
  const line = a.paused && held.length ? held : waiting.map(d => d.short);  // (paused: the Shorts keep their order, not their days)
  const aside = line === held ? q.aside.filter(v => v.status !== "held") : q.aside;
  const last = waiting.length ? waiting[waiting.length - 1].at : null;
  return [
    pageHead({ title: "Queue", lede: `One Short a day at ${a.schedule.post_at}, India time, on YouTube and Instagram. Claude makes a week of them when you ask; `
      + "the cloud posts them with this computer off." }),
    ...queueBanners(q),
    kpis([
      { label: "Next post", value: a.paused ? "Paused" : next ? clock(next.at) : "–", tone: a.paused ? "warn" : null,
        note: a.paused ? "until you switch posting on" : next ? `${dayName(next.at)}, ${fromNow(next.at)}` : "nothing is waiting" },
      { label: "Waiting", value: line.length, unit: line.length === 1 ? "Short" : "Shorts", tone: a.low && !a.paused ? "warn" : null,
        note: line === held ? "they keep their order" : last ? `the last one goes up ${mid(dayName(last))}` : "time for the next 7" },
      { label: "Already on YouTube", value: line.filter(v => v.platforms.youtube.can.open).length, unit: line.length ? `of ${line.length}` : "",
        note: line === held ? "private, without a time" : "private until their time" },
      { label: "Posted", value: q.posted.length, note: "in the last two weeks" },
    ]),
    a.low && !a.held && h("div", { class: "callout banner ask" },
      h("span", {}, h("b", {}, waiting.length ? "One Short left. " : "The queue is empty. "), "Open Claude Code in the project's folder and ask: ", h("q", {}, ASK)), copyAsk()),
    line === held ? section({ title: "Paused, in this order", body: h("ol", { class: "days" }, held.map((v, k) => dayTile({ place: k + 1, short: v }))) })
                  : section({ title: "The next days", body: h("ol", { class: "days" }, q.days.map(dayTile)) }),
    line.length > 0 && section({ title: "Where each one stands", text: "The buttons work on each side by itself. Stop and Delete on YouTube free the day and take the Reel off too.",
      body: shortsTable(line === held ? held.map(v => shortRow(v, null)) : waiting.map(d => shortRow(d.short, d.at))) }),
    aside.length > 0 && section({ title: "Without a day", text: `${line === held ? "S" : "Paused, s"}topped by you, or refused by YouTube.`, body: shortsTable(aside.map(v => shortRow(v, null))) }),
    section({ title: "Posted", text: "The last two weeks, newest first.",
      body: q.posted.length ? shortsTable(q.posted.map(v => shortRow(v, v.publish_at || v.slot))) : empty("Nothing posted yet", "Each Short moves here once it's public.") }),
  ].filter(Boolean);
}

/** One Short, whole: its cover, where it stands, its words and texts. */
function shortPage(v) {
  const facts = [["Day", v.slot && !["held", "failed"].includes(v.status) ? when(v.slot) : "None"], ["Look", v.look], ["Kind", KINDS[v.kind]], ["Length", secs(v.seconds)],
                 ["Music", v.music?.replace(/\.\w+$/, "")], ["Checked", v.checked_at && when(v.checked_at)], ["Stored", when(v.stored_at)]];
  const text = (title, body) => body && h("details", { class: "more" }, h("summary", {}, title), h("p", { class: "desc-ro" }, body));
  return [
    h("p", { class: "back" }, h("a", { href: "#queue" }, "← Queue")),
    pageHead({ title: v.title }),
    pausedBanner(state.app),
    h("div", { class: "card detail-body" },
      h("div", { class: "phone" }, v.cover ? h("img", { src: v.cover, alt: `The cover of “${v.title}”` }) : h("div", { class: "phone-blank" }, "No cover")),
      h("div", {},
        h("div", { class: "parts" },
          [["youtube", "YouTube"], ["instagram", "Instagram"]].map(([key, name]) =>
            h("div", {}, h("p", { class: "part-name" }, icon(`ic-${key}`, "th-ic"), name), side(v, key)))),
        h("dl", { class: "dl" }, facts.filter(([, x]) => x).flatMap(([k, x]) => [h("dt", {}, k), h("dd", {}, x)])),
        h("h2", { class: "sub-head" }, "What Puck says"),
        h("ol", { class: "script" }, v.lines.map((line, k) => h("li", {}, h("span", { class: "beat-k" }, k + 1), h("p", { class: "line" }, line)))),
        text("YouTube description", v.description), text("Instagram caption", v.caption), text("Tags", v.tags?.join(", ")))),
  ].filter(Boolean);
}

// ------------------------------------------------------------------ 02 Results

function liftCard(title, by, names) {
  const entries = Object.entries(by || {}).sort((a, b) => b[1].times - a[1].times);
  return h("div", { class: "card card-pad lift" }, h("h3", { class: "sub-head" }, title),
    entries.length ? h("ul", {}, entries.map(([name, x]) =>
      h("li", {}, h("span", { class: "lift-name", title: `${names[name] || cap(name)}: ${plural(x.shorts, "Short")}` }, names[name] || cap(name)),
        h("span", { class: "lift-bar" }, h("span", { class: x.times >= 1 ? "up" : "down", style: `width:${Math.min(Math.abs(x.times - 1), 1) * 50}%` })),
        h("span", { class: "lift-num" }, `${x.times.toFixed(2)}×`))))
      : h("p", { class: "note" }, "Not enough Shorts in any group yet."));
}

async function loadResults() {
  const r = await api("/api/results");
  const rows = r.shorts;
  const total = key => rows.reduce((sum, x) => sum + (x[key] || 0), 0);
  const watched = rows.map(x => x.avg_view_pct).filter(x => x !== null && x !== undefined);
  $("#view-results").replaceChildren(
    pageHead({ title: "Results",
      lede: "YouTube's numbers and the newest comments, read once a day. Claude looks here before choosing the next week's questions and looks.",
      actions: [h("button", { class: "btn btn-primary", type: "button", disabled: !state.app.services.youtube, onclick: () => startTask("/api/tasks/numbers") }, "Read the numbers now")] }),
    kpis([
      { label: "Views", value: total("views").toLocaleString("en"), note: `on ${plural(rows.length, "Short")}` },
      { label: "The usual Short", value: r.usual_views === null ? "–" : Math.round(r.usual_views).toLocaleString("en"), unit: r.usual_views === null ? "" : "views",
        note: "the middle one of those two days old" },
      { label: "Watched", value: watched.length ? Math.round(watched.reduce((a, b) => a + b, 0) / watched.length) : "–", unit: watched.length ? "%" : "",
        note: "of a Short, on average; two days late" },
      { label: "New subscribers", value: total("subs_gained").toLocaleString("en"), note: r.read_at ? `numbers read ${fromNow(r.read_at)}` : "not read yet" },
    ]),
    section({ title: "What does better than usual",
      text: `Each group's middle Short against the channel's. A group counts from ${r.min_samples} Shorts that are two days old (${r.judged} so far).`,
      body: h("div", { class: "lift-grid" }, TRAITS.map(([key, title]) => liftCard(title, r.lifts[key], key === "look" ? r.looks : key === "kind" ? KINDS : {}))) }),
    section({ title: "Every Short", text: "Newest first.",
      body: rows.length
        ? table(["Short", ["Posted", { class: "col-time" }], ...["Views", "Watched", "Likes", "Comments"].map(x => [x, { class: "col-right" }])],
            rows.map(x => h("tr", {},
              h("td", { class: "title-cell" }, outside(`https://youtube.com/shorts/${x.youtube_id}`, h("b", {}, x.title)), h("small", {}, [x.look, KINDS[x.traits.kind]].filter(Boolean).join(" · "))),
              h("td", { class: "col-time small" }, date(x.publish_at)),
              h("td", { class: "col-right" }, x.views.toLocaleString("en")),
              h("td", { class: "col-right" }, x.avg_view_pct === null || x.avg_view_pct === undefined ? "–" : `${Math.round(x.avg_view_pct)}%`),
              h("td", { class: "col-right" }, x.likes.toLocaleString("en")),
              h("td", { class: "col-right" }, x.comments.toLocaleString("en")))))
        : empty("No numbers yet", "They appear the day after the first Short goes up.") }),
    section({ title: "What viewers say", text: "The last two weeks' comments, most liked first. Who wrote them isn't kept.",
      body: r.comments.length
        ? table(["Comment", "On", ["Likes", { class: "col-right" }]], r.comments.map(c => h("tr", {},
            h("td", { class: "log-what" }, c.text), h("td", { class: "small muted" }, c.on || "an older Short"), h("td", { class: "col-right" }, c.likes))))
        : empty("No comments yet") }));
}

// ------------------------------------------------------------------ 03 Channels

function step(n, done, title, ...body) {
  return h("div", { class: "card setup-step", dataset: { done: done ? "1" : "0" } },
    h("span", { class: "setup-num" }, done ? "✓" : n), h("h3", {}, title), pill(done ? "Done" : "To do", done ? "ok" : "idle"),
    h("div", { class: "setup-body" }, body));
}

async function loadChannels(refreshed = false) {
  const [y, ig] = await Promise.all([api(`/api/youtube${refreshed ? "?refresh=1" : ""}`), api("/api/instagram")]);
  const ok = y.connected && !y.error;
  const expires = ig.expires_at === 0 ? "never expires" : ig.expires_at ? `expires ${when(new Date(ig.expires_at * 1000).toISOString())}` : null;
  const open = [youtubeSteps(y, ok), instagramSteps(ig, expires)];
  $("#view-channels").replaceChildren(
    pageHead({ title: "Channels", lede: "Where the Shorts go. Each needs your permission once; your passwords never touch this software.",
      actions: [h("button", { class: "btn", type: "button", onclick: () => loadChannels(true).then(() => toast("Checked.", "ok")).catch(e => toast(e.message, "error")) }, "Check the connections")] }),
    kpis([
      { label: "YouTube", value: ok ? y.channel || "Connected" : "Not connected", tone: ok ? "ok" : "bad", note: ok ? "uploads, numbers and comments work" : y.error || "connect it below" },
      { label: "Post now, Stop, Delete", value: y.manage ? "Allowed" : "Not allowed", tone: y.manage ? "ok" : "warn", note: y.manage ? "and Pause" : "press Reconnect and tick every box" },
      { label: "Instagram", value: ig.connected ? `@${ig.username}` : ig.username ? "Not working" : "Not connected", tone: ig.connected ? "ok" : "bad",
        note: ig.connected ? expires || "connected" : ig.error || "connect it below" },
      ig.connected && { label: "Reels today", value: ig.used_today ?? "–", unit: ig.daily_limit ? `of ${ig.daily_limit}` : "", note: "Instagram's own limit" },
    ]),
    section({ title: "YouTube", body: open[0] }),
    section({ title: "Instagram Reels", text: "Each Short also goes up as a Reel at the same minute. Instagram's own API, free.", body: open[1] }));
}

function youtubeSteps(y, ok) {
  const connecting = state.task?.kind === "connect" && state.task.status === "running";
  const file = h("input", { type: "file", accept: ".json,application/json", hidden: true, onchange: e => e.target.files[0] && saveClientFile(e.target.files[0]) });
  return h("div", { class: "setup" },
    step(1, y.client_file || y.connected, "Create a Google Cloud project (about 10 minutes)",
      h("details", { class: "how" }, h("summary", {}, "How"), h("ol", {},
        h("li", {}, "Open ", outside("https://console.cloud.google.com/projectcreate", "Google Cloud: new project"), " with the Google account that owns your channel. Any name works."),
        h("li", {}, h("b", {}, "APIs & Services → Library"), ": enable ", h("b", {}, "YouTube Data API v3"), " and ", h("b", {}, "YouTube Analytics API"), "."),
        h("li", {}, h("b", {}, "Google Auth Platform → Branding"), ": app name, support email and developer email. Skip the logo (it forces Google's review)."),
        h("li", {}, h("b", {}, "Audience"), ": choose ", h("b", {}, "External"), " and add your own Gmail under ", h("b", {}, "Test users"), ". To make the sign-in permanent, put your site's ",
          h("a", { href: "/about", target: "_blank" }, "/about"), " and ", h("a", { href: "/privacy", target: "_blank" }, "/privacy"), " links into Branding and press ", h("b", {}, "Publish app"), "."),
        h("li", {}, h("b", {}, "Clients → Create client → Desktop app"), ", then download its JSON file.")))),
    step(2, y.client_file || y.connected, "Add the client file",
      h("p", {}, y.client_file ? "Saved on this computer (credentials.json)." : y.local ? y.connected ? "Only needed to connect again: choose the JSON file of your desktop client." : "Choose the JSON file you just downloaded. It stays on this computer." : "It's kept on your computer only."),
      y.local && h("div", { class: "row" }, file, h("button", { class: "btn btn-sm", type: "button", onclick: () => file.click() }, y.client_file ? "Replace it" : "Choose the file"))),
    step(3, ok, "Connect your channel",
      y.error && h("div", { class: "callout", dataset: { tone: "bad" } }, `The saved sign-in didn't work: ${y.error}`),
      h("p", {}, ok ? "Connected. If you connect again, the cloud gets the new sign-in too." : "A Google page opens in your browser: choose your channel and tick every box."),
      y.local ? h("div", { class: "row" }, h("button", { class: `btn btn-sm${ok ? "" : " btn-primary"}`, type: "button", disabled: !y.client_file || connecting,
                    onclick: () => startTask("/api/tasks/connect") }, connecting ? "Waiting for you in the browser…" : y.connected ? "Reconnect" : "Connect YouTube"))
              : h("p", { class: "note" }, "Connect from the dashboard on your computer.")));
}

function instagramSteps(ig, expires) {
  const field = (placeholder, type = "text") => h("input", { class: "input", type, placeholder, autocomplete: "off", "aria-label": placeholder, disabled: !ig.local });
  const token = field("Access token", "password");
  const appId = field("App ID");
  const secret = field("App secret", "password");
  const connect = async () => {
    try {
      const r = await api("/api/instagram/connect", { method: "POST", json: { token: token.value, app_id: appId.value, app_secret: secret.value } });
      toast(`Connected to @${r.username}${r.long_lived ? "" : ". Add the app's ID and secret too, or the token stops working within hours"}.`, r.long_lived ? "ok" : "info", 9000);
      if (r.cloud?.error) toast(`Connected here, but the cloud (GitHub) still has the old token: ${r.cloud.error}. Ask Claude to copy it.`, "error", 15000);
      await refresh();
    } catch (e) {
      toast(e.message, "error", 9000);
    }
  };
  const disconnect = async () => {
    if (!confirm("Disconnect Instagram? No Reels go up until you connect again.")) return;
    try {
      await api("/api/instagram", { method: "DELETE" });
      toast("Disconnected.", "ok");
      await refresh();
    } catch (e) {
      toast(e.message, "error", 7000);
    }
  };
  return h("div", { class: "setup" },
    step(1, ig.connected, "Make your Instagram a professional account, linked to a Facebook Page",
      h("details", { class: "how" }, h("summary", {}, "How"), h("ol", {},
        h("li", {}, "In Instagram: ", h("b", {}, "Settings → Account type and tools → Switch to professional account"), "."),
        h("li", {}, "Link it to a Facebook Page you manage: in the Page's settings, ", h("b", {}, "Linked accounts → Instagram"), ".")))),
    step(2, ig.connected, "Create your own Meta app and an access token (about 10 minutes)",
      h("details", { class: "how" }, h("summary", {}, "How"), h("ol", {},
        h("li", {}, "Open ", outside("https://developers.facebook.com/apps/creation/", "Meta for Developers: create app"), "; choose ", h("b", {}, "Other → Business"), "."),
        h("li", {}, "Add the product ", h("b", {}, "Instagram"), " (API setup with Facebook login). In development mode it works for your own accounts."),
        h("li", {}, "Open the ", outside("https://developers.facebook.com/tools/explorer/", "Graph API Explorer"), ", pick your app, and add the permissions ",
          h("b", {}, "instagram_basic, instagram_content_publish, pages_show_list, pages_read_engagement, business_management, instagram_manage_contents"),
          "; press ", h("b", {}, "Generate Access Token"), " and allow it (tick your Page, your Instagram account and your business)."),
        h("li", {}, "Copy the token, and the app's ", h("b", {}, "App ID"), " and ", h("b", {}, "App secret"), " (App settings → Basic).")))),
    step(3, ig.connected, "Connect",
      h("p", {}, ig.connected ? ["Connected to ", h("b", {}, `@${ig.username}`), expires ? `; the token ${expires}.` : "."] : "Paste the three values. They're kept on this computer and in the cloud's locked secrets."),
      ig.refused && h("div", { class: "callout", dataset: { tone: "warn" } }, h("b", {}, "Meta refuses this connection. "), "If Meta blocked or restricted your app, ",
        outside("https://developers.facebook.com/apps/", "its page"), " says why. Then make a new token (step 2) and connect again. The Reels wait meanwhile."),
      ig.connected && ig.can_delete === false && h("div", { class: "callout", dataset: { tone: "warn" } },
        "Posting works. Delete needs one more permission, instagram_manage_contents: make a new token with it (step 2) and connect again."),
      ig.local ? [h("div", { class: "inline-fields" }, token, appId, secret),
                  h("div", { class: "row" }, h("button", { class: `btn btn-sm${ig.connected ? "" : " btn-primary"}`, type: "button", onclick: connect }, ig.connected ? "Connect again" : "Connect Instagram"),
                    ig.username && h("button", { class: "btn btn-sm btn-ghost btn-danger", type: "button", onclick: disconnect }, "Disconnect"))]
               : h("p", { class: "note" }, "Connect from the dashboard on your computer: keys are never typed into this online page.")));
}

async function saveClientFile(file) {
  try {
    await api("/api/youtube/client", { method: "PUT", raw: await file.text() });
    toast("Client file saved. Now connect your channel.", "ok");
    loadChannels();
  } catch (e) {
    toast(e.message, "error", 8000);
  }
}

// ------------------------------------------------------------------ 04 Settings

async function loadSettings() {
  const s = await api("/api/settings");
  const row = (label, hint, ...body) => h("div", { class: "form-row" }, h("div", {}, h("span", { class: "label" }, label), hint && h("p", { class: "hint" }, hint)), h("div", {}, body));
  const reels = h("input", { type: "checkbox", role: "switch", disabled: !s.instagram, onchange: async e => {
    try {
      const r = await api("/api/reels", { method: "POST", json: { on: e.target.checked } });
      toast(r.on ? "Reels are on: each Short also goes up on Instagram." : "Reels are off: only YouTube gets the Shorts.", "ok");
    } catch (err) {
      toast(err.message, "error", 7000);
    }
    await refresh();
  } });
  reels.checked = s.reels;
  $("#view-settings").replaceChildren(
    pageHead({ title: "Settings", lede: "How the Shorts go up. How they're made (looks, voice, checks) lives with Claude: just say what should be different." }),
    section({ title: "Posting", body: h("div", { class: "card" },
      row("Posting time", "To change it, ask Claude: the cloud's alarm has to change with it.",
        h("p", { class: "big-time" }, s.post_at, h("small", {}, "India, every day")),
        h("div", { class: "chips" }, [["London", "Europe/London"], ["New York", "America/New_York"], ["Los Angeles", "America/Los_Angeles"]].map(([name, tz]) =>
          h("span", { class: "tag" }, `${name} ${clock(s.next, tz)}`)))),
      row("Instagram Reels", "Off: only YouTube gets the Shorts. It counts in the cloud at once.",
        h("label", { class: "switch switch-row" }, reels, h("span", { class: "switch-track", "aria-hidden": "true" }, h("span", { class: "switch-thumb" })),
          h("span", { class: "switch-text" }, h("b", {}, s.reels ? "On" : "Off")))),
      row("Reminder", "An issue on GitHub, assigned to you, so GitHub emails it.", h("p", {}, `When ${s.remind_at === 1 ? "one Short is" : `${s.remind_at} Shorts are`} left, you're told it's time for the next 7.`)),
      row("Messages on your phone", "Optional: a free Telegram bot. Ask Claude to set it up.",
        h("button", { class: "btn btn-sm", type: "button", disabled: !s.telegram, onclick: async () => {
          try {
            await api("/api/notify/test", { method: "POST" });
            toast("Sent. Check Telegram.", "ok");
          } catch (e) {
            toast(e.message, "error", 7000);
          }
        } }, s.telegram ? "Send a test message" : "Not set up"))) }),
    section({ title: "Keys", text: state.app.local ? "Whether each is in .env on this computer. Their values are never shown." : "Whether each is in this website's settings. Their values are never shown.",
      body: table(["For", "Here", "Also needed in"], s.keys.map(k => h("tr", {},
        h("td", { class: "title-cell" }, h("b", {}, k.what), h("small", {}, k.names.join(", "))),
        h("td", {}, k.set ? pill("Set", "ok") : pill("Missing", k.what.includes("Telegram") ? "idle" : "bad")),
        h("td", { class: "small muted" }, k.also || "nowhere else")))) }));
}

// ------------------------------------------------------------------ 05 Activity

const WHO = { post: "Cloud run", numbers: "Numbers", publisher: "Publisher", analyst: "Numbers" };

/** One line about a run, from what it logged. */
function runSummary(r) {
  const d = r.detail || {};
  if (r.ok === null) return r.finished_at ? "Stopped" : "Working…";
  if (d.error) return d.what ? `${d.what}: ${d.error}` : d.error;
  if (r.job === "post") {
    if (d.paused) return "Posting is paused: made sure nothing goes up by itself";
    const did = [d.uploaded?.length && `${plural(d.uploaded.length, "Short")} to YouTube`, d.reels?.length && `${plural(d.reels.length, "Reel")} posted`].filter(Boolean);
    return `${did.join(", ") || "Nothing was due"} · ${plural(d.left ?? 0, "Short")} waiting${d.tell?.length ? ` · told you: ${d.tell[0].text}` : ""}`;
  }
  if (d.youtube_id) return `“${d.title}” ${d.live_now ? "went public on YouTube" : `is on YouTube, public ${mid(when(d.slot))}`}`;
  if (d.instagram) return `${d.title ? `“${d.title}” on Instagram: ` : ""}${(ON_INSTAGRAM[d.instagram] || [d.instagram])[0].toLowerCase()}${d.error ? ` (${d.error})` : ""}`;
  if (typeof d.skipped === "string") return `Nothing to do: ${d.skipped}`;
  if (d.updated !== undefined) return `Read the numbers of ${plural(d.updated, "Short")}${d.comments ? `, ${plural(d.comments, "new comment")}` : ""}`;
  return d.what || d.text || "Done";
}

async function loadActivity() {
  const a = await api("/api/activity");
  const failed = a.runs.filter(r => r.ok === 0);
  const last = a.runs.find(r => r.job === "post");
  $("#view-activity").replaceChildren(
    pageHead({ title: "Activity", lede: "What the cloud did, newest first. It wakes about an hour before each posting time, and a few times a day to catch what was missed.",
      actions: a.github ? [h("a", { class: "btn", href: a.github, target: "_blank", rel: "noopener" }, "Open it on GitHub ↗")] : [] }),
    kpis([
      { label: "Last cloud run", value: last ? fromNow(last.started_at) : "–", tone: last?.ok === 0 ? "bad" : null, note: last ? when(last.started_at) : "none yet" },
      { label: "Failed", value: failed.length, unit: `of ${a.runs.length}`, tone: failed.length ? "bad" : null, note: failed.length ? when(failed[0].started_at) : "nothing went wrong" },
    ]),
    section({ title: "Runs", body: a.runs.length
      ? table([["When", { class: "col-time" }], "Who", "Result", "What happened"], a.runs.map(r => h("tr", {},
          h("td", { class: "col-time small" }, when(r.started_at)),
          h("td", {}, h("span", { class: "tag" }, WHO[r.job] || r.job)),
          h("td", {}, r.ok === null ? pill("Working", "run") : r.ok === 0 ? pill("Failed", "bad") : pill("Done", "ok")),
          h("td", { class: "log-what" }, runSummary(r)))), "runs")
      : empty("Nothing has run yet", "The cloud's runs appear here once Shorts are stored.") }),
    a.alerts.length > 0 && section({ title: "Messages", text: "Since this page's server started.",
      body: table([["When", { class: "col-time" }], "Message"], a.alerts.map(n => h("tr", {}, h("td", { class: "col-time small" }, when(n.at)), h("td", { class: "log-what" }, n.text)))) }) || "");
}

// ------------------------------------------------------------------ moving between the views

const loaders = { queue: loadQueue, results: loadResults, channels: () => loadChannels(), settings: loadSettings, activity: loadActivity };

/** "#queue/12" -> "queue"; older page names land on the page that has their part now. */
function currentView() {
  const view = location.hash.slice(1).split("/")[0];
  const name = { youtube: "channels", instagram: "channels" }[view] || view;
  return VIEWS.includes(name) ? name : "queue";
}

let lastHash = null;
async function route() {
  const view = currentView();
  closeMenu();
  for (const v of VIEWS) $(`#view-${v}`).hidden = v !== view;
  for (const a of $$("#nav a")) {
    const on = a.dataset.view === view;
    a.classList.toggle("active", on);
    if (on) a.setAttribute("aria-current", "page");
    else a.removeAttribute("aria-current");
  }
  if (location.hash !== lastHash) window.scrollTo(0, 0);
  lastHash = location.hash;
  try {
    await loadState();
    await loaders[view]();
  } catch (e) {
    toast(e.message, "error", 7000);
  }
}

function closeMenu() {
  document.body.classList.remove("menu-open");
  $("#scrim").hidden = true;
  $("#menu-btn").setAttribute("aria-expanded", "false");
}

function init() {
  $("#menu-btn").addEventListener("click", () => {
    document.body.classList.add("menu-open");
    $("#scrim").hidden = false;
    $("#menu-btn").setAttribute("aria-expanded", "true");
  });
  $("#scrim").addEventListener("click", closeMenu);
  $("#signout").addEventListener("click", async () => {
    try {
      await api("/logout", { method: "POST" });
      location.assign("/login?e=out");
    } catch (err) {
      toast(err.message, "error");
    }
  });
  $("#autopost").addEventListener("change", switchPosting);

  // Keep the open page current, when it's being looked at and nothing on it is in use.
  setInterval(() => {
    if (document.hidden || state.watching || document.querySelector("main details[open], main input:focus")) return;
    if (["queue", "activity"].includes(currentView())) refresh();
    else loadState().catch(() => {});
  }, 60000);
  window.addEventListener("hashchange", route);
  route();
}

init();
