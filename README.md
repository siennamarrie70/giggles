# The Professor's cases: the folder's map

A YouTube Shorts channel that runs itself for $0: three Shorts a day (09:00, 13:00 and 17:00 India time), each a
75-second mystery told by the Professor over drawn scenes and real photos. YouTube only. Seven agents make each
Short in order; GitHub Actions runs them every morning, and a dashboard shows and controls everything.

## How it runs
- **Every morning at 07:00** (06:55 on GitHub's clock) `.github/workflows/morning.yml` makes the day's three Shorts
  one after another (`python tools/jobs.py morning`) and uploads each one, private, timed to go public at its slot.
  Catch-up runs at 11:25 and 15:25 make any Short the morning couldn't.
- **The dashboard** (`.venv/Scripts/python -m uvicorn app:app --port 8000`, then http://localhost:8000, or the
  Vercel site) shows the queue, the agents,
  the numbers and the settings, with a pause switch.
- **The data** is in Neon's free Postgres (`DATABASE_URL` in `.env`); without it, a local file `.tmp/ezzy.db`.

## What's where
| Folder or file | What it is |
|---|---|
| `agents/` | The seven agents, in order: 1 `editor` (picks the case), 2 `researcher` (facts and photos), 3 `writer` (the script), 4 `animator` (voice, drawings, video, thumbnail), 5 `reviewer` (watches every video; only a pass goes on), 6 `publisher` (YouTube), 7 `analyst` (the numbers and what each agent learns). `base` is what they share |
| `tools/` | The scripts the agents call: `jobs` (the morning run and the schedule), `slots` (the timetable), `narration` + `voiceprint` (his voice and the check that it's him), `draw` (Cloudflare's drawings), `doc_render` + `infographics` + `short_render` + `thumbnail` + `sfx` (the video), `host` + `host_prep` + `lipsync` (the Professor on screen), `depth` (photos that move), `footage` + `research_fetch` + `trends_fetch` (outside sources), `llm` (Gemini), `youtube_auth` + `youtube_upload` + `stats_pull` (YouTube), `db` + `db_copy` (the database), `kept` (Shorts kept between cloud runs), `notify` (Telegram), `text_clean`, `common`, `cloud_secrets` (copies keys from `.env` to GitHub) |
| `dashboard/` | The dashboard's page (`index.html`, `app.js`, `app.css`, `login.html`) and its API (`api.py`) |
| `pages/` | The public About and Privacy pages Google asks for |
| `app.py` | Starts the dashboard and the pages (on this laptop, and on Vercel) |
| `config/` | `channel.yaml`: every setting (schedule, case types, look, host, voice); `calendar.yaml`: dates the Editor can tie cases to |
| `assets/` | The Professor's drawings (`host/`), his voice sample (`voices/`), fonts, music, sound effects, the world map |
| `workflows/` | The instructions: `produce_short.md` (how a Short is made and posted), `setup_accounts.md` (the accounts and keys), `weekly_review.md` |
| `.github/workflows/morning.yml` | The cloud's daily run |
| `requirements*.txt` | Python packages: `requirements.txt` for the website, `requirements-worker.txt` (made from `.in`, every file's hash checked) for the run |
| `vercel.json`, `.vercelignore` | The website on Vercel |

## Only on this laptop (never in git)
| | |
|---|---|
| `.env` | Every key and password. Nothing secret is stored anywhere else |
| `credentials.json` | Google's sign-in file for YouTube |
| `.tmp/` | Working files, all disposable: `models/` (speech, depth and lip-sync models, downloaded once), `out/` (finished videos), the voices, research and drawings of each case |
| `.venv/` | Python and the packages |

Earlier versions of the channel are kept as local git branches (`v8-...` to `v17-...`), never pushed.
