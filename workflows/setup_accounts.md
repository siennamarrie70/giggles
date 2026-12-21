# Workflow: One-time account setup

## Objective
Get every free account and key the channel needs, test each one on this computer, then hand the posting to the cloud:
Claude makes the Shorts here once a week (`workflows/weekly_shorts.md`), GitHub Actions posts one a day at 18:00 India
time, Aiven keeps the data, and Vercel shows the dashboard. Everything here is free; no step needs a credit card.

## Required Inputs
- A Google account (for YouTube, Google Cloud and Gemini)
- About 1–2 hours

## Tools
- `tools/post/youtube_auth.py`: one-time YouTube sign-in, writes tokens to `.env`
- `tools/post/instagram.py`: one-time Instagram connection (optional), writes its token and account to `.env`
- `tools/post/cloud_secrets.py`: copies the keys the cloud needs from `.env` to GitHub's secrets, without showing them
- `tools/post/alarm.py`: the cloud's alarm clock (GitHub environments with a wait timer)
- `tools/make/narration.py`, `tools/post/notify.py`: quick checks that a key works

All commands run from the project folder with the venv's Python: `.venv/Scripts/python tools/post/<tool>.py`.

## Steps

### 1. YouTube channel
1. On youtube.com, profile picture → **Create a channel**. Pick the name; update `channel.name` in `config/channel.yaml` to match.

### 2. YouTube API access (Google Cloud, free, no billing)
1. console.cloud.google.com → create a project (e.g. "ezzy-shorts").
2. **APIs & Services → Library** → enable **YouTube Data API v3** and **YouTube Analytics API**.
3. **Google Auth Platform** (called "OAuth consent screen" in older menus):
   - Branding: app name, user support email, developer contact email. **No logo**: uploading one forces Google's
     verification review.
   - Audience: **External**, and add your own Gmail under **Test users**. Stay in **Testing** for now. It works
     immediately, but the sign-in expires every 7 days (Reconnect on the dashboard's Channels page).
   - Later, to make it permanent: Google requires a home page and privacy policy for every app "In production".
     The app serves both: deploy to Vercel (step 8), then in Branding set
     Home page `https://<project>.vercel.app/about`, Privacy policy `https://<project>.vercel.app/privacy`,
     Authorized domain `<project>.vercel.app`, leave Terms of service empty, save, and press **Publish app**.
     The app stays "unverified": don't submit it for verification (not needed for one personal account).
     Then Reconnect once; you'll see "Google hasn't verified this app" → Advanced → Go to … (unsafe).
4. **Clients → Create client → Desktop app** → download the JSON file.
5. In the dashboard (http://localhost:8000 → **Channels**): **Choose the file** (saved as `credentials.json`,
   gitignored), then **Connect YouTube**. In the browser pick the account **and the channel**.
   Google warns the app is unverified because it's your own private app: **Advanced → Go to … (unsafe)** → Allow.
   Without the dashboard: save the file as `credentials.json` and run `.venv/Scripts/python tools/post/youtube_auth.py`.
6. Check: the Channels page shows your channel name (or `.venv/Scripts/python tools/post/youtube_auth.py --check`).
7. Optional, for our own thumbnails: verify the channel by phone at youtube.com/verify. Without it YouTube refuses
   them (the uploads still work; YouTube picks a frame).

### 2a. Instagram Reels (optional, free)
Each Short also goes up as a Reel on your Instagram at the same minute. It uses Instagram's own API ("Instagram API with
Facebook Login"), from an app you own; nothing is shared with anyone else.
1. In Instagram: **Settings → Account type and tools → Switch to professional account** (Creator or Business).
2. Link it to a Facebook Page you manage (create one if needed): the Page's settings → **Linked accounts →
   Instagram**.
3. developers.facebook.com → **My Apps → Create app** → use case **Other** → type **Business**. Add the product
   **Instagram** (API setup with Facebook login). Development mode is enough: it works for accounts that have a role
   on the app, which yours does.
4. **Graph API Explorer** (developers.facebook.com/tools/explorer): pick your app, **User or Page → Get User Access
   Token**, add the permissions `instagram_basic`, `instagram_content_publish`, `pages_show_list`,
   `pages_read_engagement` and `business_management`, plus `instagram_manage_contents` for the Queue page's Delete
   of a posted Reel (2026-10-27; without it posting still works), press **Generate Access Token** and, in Facebook's
   window, tick your Page, your Instagram account and your business. Copy the token. (An empty permission list means the app
   lacks the Instagram use case: developers.facebook.com/apps → the app → Use cases → Manage messaging & content on
   Instagram → API setup with Facebook login. A Page in a Business portfolio isn't found without
   `business_management`: connect() then also looks through the portfolio's Pages, and its error names the Pages the
   token sees and the permissions it lacks. 2026-10-27.)
5. The app's **App ID** and **App secret**: App settings → Basic.
6. In the dashboard: **Channels → Instagram Reels**: paste the token, App ID and App secret → **Connect Instagram**.
   It exchanges the token for a long-lived one, finds the Page your Instagram is linked to and keeps the Page's token
   (it doesn't expire) in `.env` (`INSTAGRAM_ACCESS_TOKEN`, `INSTAGRAM_USER_ID`, `INSTAGRAM_USERNAME`,
   `FACEBOOK_APP_ID`, `FACEBOOK_APP_SECRET`). Without the dashboard:
   `.venv/Scripts/python tools/post/instagram.py --connect <token> --app-id <id> --app-secret <secret>`.
7. Check: the page shows `@yourname` (or `.venv/Scripts/python tools/post/instagram.py --status`). The switch **Instagram Reels**
   on the dashboard's Settings page turns them on and off; it counts in the cloud at once.

### 3. Gemini key (Puck's voice)
1. aistudio.google.com → **Get API key → Create API key** → put it in `.env` as `GEMINI_API_KEY`. It stays on this
   computer: nothing in the cloud needs it. The free tier gives 20 readings a day (10 for each of two voice models),
   renewed at 13:30 India time.
2. Check: `.venv/Scripts/python tools/make/narration.py --text "What if this was a test?"` (one reading).

### 4. The making kit on this computer
1. Python: `.venv/Scripts/pip install -r requirements-make.txt`. The listening model (whisper, ~250 MB) and the voice
   check download themselves into `.tmp/models/` the first time.
2. The animation engine: Node 24, then `npm ci` in `motion/`. It draws with the laptop's graphics chip.
3. Sources need no keys: Wikipedia, PubMed, NASA, the IMF and World Bank data, news feeds
   (`.venv/Scripts/python tools/make/research_fetch.py wiki Moon`).
4. Two locks in `.env`, 32 or more random characters each: `PROMPTS_KEY` (your looks' descriptions) and `REELS_KEY` (the
   Shorts waiting on the shelf; the cloud has the same one). Keep a copy somewhere safe: without them those files can't
   be opened.

### 5. Phone alerts (optional, Telegram)
1. In Telegram, message **@BotFather** → `/newbot` → follow the prompts → copy the token → `TELEGRAM_BOT_TOKEN`.
2. Send any message to your new bot, then open `https://api.telegram.org/bot<TOKEN>/getUpdates` in a browser and copy the `"chat":{"id": …}` number → `TELEGRAM_CHAT_ID`.
3. Check: `.venv/Scripts/python tools/post/notify.py --text "hello"`.

### 6. Music
`assets/music/` has 36 tracks by Kevin MacLeod (incompetech.com, CC BY 4.0), with their mood and credit line in
`assets/music/tracks.yaml`. The credit goes into every description by itself; the gate refuses a Short without it (his
tracks are in YouTube's Content ID). To add your own: put the file there and give it a `mood` (and a `credit` if its
licence asks) in `tracks.yaml`. YouTube Audio Library tracks marked "Attribution not required" are the safest. No popular
songs.

### 7. Cloud: the daily post on GitHub Actions (free for a public repository)
1. **Database (Aiven, free):** aiven.io → create a free PostgreSQL service → copy its connection string into `.env` as
   `DATABASE_URL`. The dashboard here then shows the same data as the cloud. If the service was powered off in Aiven's
   console, power it on there first. (Neon, used before 15 November 2026, is kept as `NEON_DATABASE_URL`: its free
   monthly allowance ran out and locked the data.)
2. **GitHub:** `winget install GitHub.cli`, then `gh auth login` (sign in once in the browser). The repository must be
   public: only then are the runs and the wait timers free. `.env`, `credentials.json`, `token.json`, `.tmp/`, `archive/`
   and `references/` are in `.gitignore`; before a push, neither the files nor the history may hold a key. The run logs
   are public too: GitHub hides the secrets in them, and the Shorts' titles show.
3. **Secrets:** `.venv/Scripts/python tools/post/cloud_secrets.py NAME NAME …` copies them from `.env`. The cloud needs
   `DATABASE_URL`, `REELS_KEY`, `YOUTUBE_CLIENT_ID`, `YOUTUBE_CLIENT_SECRET`, `YOUTUBE_REFRESH_TOKEN`,
   `INSTAGRAM_ACCESS_TOKEN`, `INSTAGRAM_USER_ID`, `INSTAGRAM_USERNAME` and, if you use it, `TELEGRAM_BOT_TOKEN` and
   `TELEGRAM_CHAT_ID`. Nothing else: no Gemini key, no prompt key, no Facebook app secret. Variables tab: `PAUSED` = `false`
   (`true` stops the posting; so does the dashboard's switch).
4. **The alarms:** `.venv/Scripts/python tools/post/alarm.py setup` makes the 25 environments (`wait-now`, `wait-1h` … `wait-24h`)
   whose wait timers wake the posting run before 18:00. `alarm.py test 5 30 90` measures how exact they are.
5. **How it runs** (`.github/workflows/post.yml`): each run, when it's done, sets the alarm for the next posting time.
   GitHub's own timer only adds a few extra runs a day, because it's often hours late (measured in December 2026: 4 hours
   in the typical case).
6. **The YouTube sign-in must not expire:** in Testing it lasts 7 days, and the posting would stop every week. Publish
   the app (step 2.3), which needs the `/about` and `/privacy` pages online: point 7.
7. **Optional, the dashboard online (Vercel, Hobby):** vercel.com → sign up with GitHub → **Add New → Project** →
   import the repository → **Settings → Environment Variables**: `DATABASE_URL` (the same string), the YouTube and
   Instagram keys from `.env`, `DASHBOARD_USERNAME` and `DASHBOARD_PASSWORD` (the sign-in page asks for both: the password 12 characters
   or more and hard to guess, zxcvbn's 4 of 4, or the dashboard stays off and says why; ten wrong tries lock that
   address out for ten minutes, thirty from everywhere rest sign-in for ten; a browser stays signed in for 30 days,
   and a new password signs every browser out; the same two in `.env` make this computer's dashboard ask too) and
   `CRON_SECRET` (32+ random characters, for `/api/health`; it also locks the sign-in cookies) →
   Deploy. It shows the queue from anywhere and its pause switch stops the posting. Vercel installs `requirements.txt`
   alone (the dashboard's few packages); connecting accounts stays with this computer. Every page carries security headers (no framing by other sites,
   scripts only from the app itself, nothing cached, https only, not listed by search engines except `/about` and
   `/privacy`), and a change needs the page's own header, so another site can't press its buttons.
   **Then the firewall (free on Hobby: 3 custom rules, 1 rate limit), project → Firewall → Configure:**
   - Rate limit rule: request path equals `/login` and method equals `POST` → 10 requests per 60 seconds per IP →
     **Deny** (picking 429 may open a Pro upgrade prompt on Hobby, 2026-10). Vercel counts across all its servers,
     which the app's own limit (per server) can't.
   - Optional custom rule, if you only open the dashboard from India: country is not India AND path is not `/about`
     AND path is not `/privacy` → **Deny** (Google must still reach those two). Switch it off when travelling.
   - Settings → Deployment Protection: keep **Vercel Authentication** on (the default), so preview deployments need
     your Vercel sign-in.

## Expected Outputs
- `.env` filled in on this computer, and the keys the cloud needs in the GitHub repository's secrets
- `DATABASE_URL` pointing at Aiven, here, on GitHub and on Vercel
- A green **Post** run on the Actions tab, and the next alarm waiting there ("Post at …")

## Edge Cases & Known Issues
- **Vercel's screens (2026-10):** variables are under Settings → **Environment Variables** ("Environments" is a
  Pro feature: Cancel); type **Secret**, Production; a change needs **Redeploy** ("Use existing Build Cache" is
  fine). In the firewall, the **AND** button adds a second condition.
- **Reconnect on the Channels page opens Google's page in the default browser** (Microsoft Edge on this laptop), not
  necessarily the dashboard's; another click says "Busy" until it's finished or 5 minutes pass.
- **"invalid_grant" errors** mean the YouTube sign-in was revoked or the consent screen was left in Testing. Fix: publish the consent screen and press Reconnect on the Channels page, which also copies the new sign-in to GitHub's secrets. Update `YOUTUBE_REFRESH_TOKEN` on Vercel by hand. The posting run says so in a GitHub issue.
- **Publish app asks for home page / privacy policy links (2026-10-24):** expected; Google requires them for any External app in production. Use the app's own `/about` and `/privacy` pages (above). If Google refuses `<project>.vercel.app` as an authorized domain, the $0 fallback is staying in Testing and reconnecting weekly.
- **Wrong channel**: if your Google account has several channels, re-run `youtube_auth.py` and pick the right one in the browser.
- **Post now, Stop, Delete and Pause need one more permission (2026-10-26):** they need the sign-in to change and delete
  videos (`youtube.force-ssl`). Only you can give it, on Google's page: the first press offers to open it (or the Queue
  page's "Allow it now", or Reconnect on the Channels page), and what you pressed finishes once it's allowed. The new
  sign-in goes to GitHub's secrets by itself; put it on Vercel by hand.
- **Google's page has a box for each permission (granular consent):** an unticked box used to fail the sign-in with
  oauthlib's "Scope has changed from … to …". `youtube_auth.run` now accepts the smaller grant
  (`OAUTHLIB_RELAX_TOKEN_SCOPE`) and checks it. It saves nothing if "Manage your YouTube videos", "View your YouTube
  account" or "View YouTube Analytics reports…" was left unticked, because uploads and the numbers need them. It does
  save without "See, edit, and permanently delete your YouTube videos…", but then Stop and Delete stay off and the
  dashboard says so. A timeout (5 minutes) or Cancel changes nothing either.
- **Instagram "none of the Facebook Pages ... has an Instagram professional account"**: the account is personal, or
  not linked to a Page the token can manage; fix it in Instagram's settings, generate a new token and connect again.
- **Instagram token stops working**: a token connected without the App ID and secret lasts only hours; connect again
  with them (the Page token from a long-lived token doesn't expire unless you change your password or remove the app).
- **Meta blocked the app (2026-10-29):** the Reels were refused with "Any of the pages_read_engagement, ...
  permission(s) must be granted before impersonating a user's page" (code 190), and Meta's token check, asked with
  the app's ID and secret, answered "API access blocked" (code 200). Meanwhile the Reels wait, no try counted, and
  the dashboard and a GitHub issue say so. YouTube isn't affected. To fix it:
  1. developers.facebook.com → **My Apps** → the app (signed in as the Facebook account that made it). The top of its
     dashboard, and the bell (alerts), say why: e.g. a verification to complete, a request for information to
     answer, or a policy finding to appeal. Meta also emails that account. Do what it asks.
  2. If Meta lifts the block, the same token usually works again by itself: the waiting Reels go up at the cloud's next run, with
     nothing to do. If it doesn't (or you make a new app instead: step 2a.3 onwards), make a new token in the Graph
     API Explorer and connect again on the Channels page.
  3. **The cloud has its own copy of the token** (GitHub's secrets). Connecting on the dashboard on this computer
     copies the new values there by itself (`tools/post/cloud_secrets.py`, through the signed-in `gh`, each value on
     standard input); the page says whether it worked. If it didn't: `.venv/Scripts/python tools/post/cloud_secrets.py`.
     The online dashboard can't connect (keys live only in `.env` and GitHub's secrets): connect on this computer.
- **Vercel Hobby is for non-commercial use.** Fine while growing; once the channel earns money, upgrade to Pro or move hosts.
- **A public repository's schedules switch off after 60 days without a commit:** the workflow re-enables itself at every
  timed run. If GitHub still emails a warning, press **Enable** on the Actions tab.
- **An alarm that didn't wait** (its environment is missing) stops with an error instead of starting run after run:
  `tools/post/alarm.py setup` makes the environments again.
- **Gemini free tier**: Google may use free-tier requests to improve its products. Only the scripts Puck reads are sent.
