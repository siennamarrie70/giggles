# What if…? · one Short a day at 18:00

Seven "What if…?" Shorts are made once a week on a laptop, checked, and stored. The cloud then posts one a day at 18:00
India time, on YouTube and Instagram, with the laptop off.

```
THE LAPTOP, once a week                          THE CLOUD, every day
tools/make  →  tests its own work  →  tools/post/shelf.py  →  tools/post/jobs.py  →  YouTube + Instagram
```

## The folders

| Folder | What's in it |
|---|---|
| `workflows/` | The instructions, in plain words: `weekly_shorts.md` (a week's Shorts) and `setup_accounts.md` (accounts and keys) |
| `tools/make/` | **Making a Short:** facts, script, voice, pictures, sound, edit, and the checks it must pass |
| `tools/post/` | **Storing and posting:** the shelf, the daily run and its alarm, YouTube, Instagram, the numbers, messages |
| `tools/` | What both use: settings (`common.py`), database (`db.py`), posting days (`slots.py`), ffmpeg and music (`media.py`) |
| `motion/` | The animation engine: the 17 looks, in Remotion and three.js |
| `assets/` | Fonts, maps, music, sounds, outlines of objects, the narrator's reference reading |
| `config/` | `channel.yaml` (channel, posting time) and `looks.yaml` (what each look can show) |
| `prompts/` | The looks' descriptions, locked |
| `dashboard/`, `pages/`, `app.py` | The dashboard, the public About and Privacy pages, and the app that serves them |
| `tests/` | Every check of the project, on a pretend YouTube and Instagram |
| `.github/workflows/` | `post.yml`: the cloud's daily run |

Only on the laptop, never in git:

| | |
|---|---|
| `.env`, `credentials.json` | The keys |
| `.tmp/` | Work in progress (`shorts/`: this week's Shorts) and caches that refill themselves |
| `references/looks/` | The example GIFs and descriptions of the 17 looks |
| `archive/` | Older things kept for memory: database copies, old prompts and code. Nothing uses them |

## Everyday commands

| To | Run (`.venv/Scripts/python` + …) |
|---|---|
| Open the dashboard at http://localhost:8000 | `app.py` |
| See what's waiting and which days are free | `tools/post/shelf.py status` |
| Run every check | `tests/run_all.py` |
| Try the dashboard with a pretend week, on http://localhost:8101 | `tests/pretend_dashboard.py 8101 week` |

Three lists of packages: `requirements.txt` (the dashboard), `requirements-post.txt` (the cloud's run) and
`requirements-make.txt` (the laptop: everything). Every version is exact; the cloud's list also has each file's hash,
so a new version there means new hashes (`pip hash`, or PyPI's own page).
