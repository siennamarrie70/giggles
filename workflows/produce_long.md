# Produce the day's story (the stickman channel, since 2026-12-11)

## Now: the glowing stickman (your plan of 2026-12-11)
- **What's posted:** 2 Shorts a night (21:00 + 03:00 IST, each also an Instagram Reel) for 6 nights, then 1 long film
  (3-5 min, wide, "TOPIC | An animated short film") on the 7th (`config/channel.yaml` cycle.short_days 6).
- **Agent 1** (`agents/theme.py`): battles (a habit against a virtue) and lessons (`themes.lessons`) in turn; a topic
  comes back after `repeat_after_days` (14); a fresh concept from Gemini (light model), told the drawable places.
- **Agent 2** (`agents/story.py`, my writer prompt): the story as beats (a picture + up to 3 hand-written lines: him
  white, the shadows red, captions, other people, messages). Code checks words, hook, ending, shape, runtime (reading
  rule 1.2 s + 0.35 s a word) and the rules (`agents/rules.py`), sending problems back up to 3 times. Notes alone never
  cost a retry.
- **Agent 3** (`agents/stickboard.py`): one strong Gemini request maps each beat to the library (`tools/stick_words.py`:
  place, move, others, effects, shadows, framing, transition, mood); code repairs every shot (a move that only happens
  somewhere moves the place; a beat where a shadow speaks shows one; the last beat has none). Gemini out: each beat is
  matched from its picture's own words, so a film is always made.
- **Agent 4** (`tools/stick_render.py` via `agents/animator.py`): choreographs, draws in parallel (spawn workers),
  scores by mood (Kevin MacLeod parts, a stretch of music at least 12 s in a long film) and masters to -17 LUFS;
  stills of every beat; a long film's thumbnail (him on the left, the channel's lettering on the right).
  By hand, no Gemini: `python -m agents.stickboard story.json --offline --out b.json` then
  `python tools/stick_render.py b.json out.mp4 [--upright]`.
- **The library catalog:** `python tools/stick_catalog.py` writes `.tmp/stick_library/index.html`.
- Everything below is the earlier looks' procedure, kept for the way back (git tags).

## Before 2026-12-11 (the motivation series)

## Objective
A new motivational story every time: a concept from Gemini shaped like your example, a script by **your own
script-writer prompt** (sealed word for word in `prompts/script_writer.txt.enc`; since 2026-12-02 the **Transformation
Scriptwriter**, the one of 2026-12-01 kept beside it in `.tmp/prompts/script_writer_2026-12-01.txt`), drawn in code in
the **One Habit Away look: exactly your test clips' character and animation** (your decision, 2026-12-01; the silhouettes
before), now over the whole world your prompt's menu names (your answer of 2026-12-02: "draw the whole menu").

**The script's form (your prompt):** a story bible, then nine phases (the cold open, the pit, the breaking point, the
decision, the struggle, the grind, the results, the payoff, the new life) of shots, each with what we see, hear and
feel, its lines spoken on screen, and the Shadow's power in its header. Code turns its shots into the film's word for
word (`story.moments_of`: no second call to rewrite it). It ends on its final picture, with no words. The hero is a man
or a high-school boy (15-18); younger children are spoken of, never shown.

**The shadow (your decisions, 2026-12-01 and 12-02, answer 2 "your head, with power"):** his habit is the approved
floating black head with red eyes, only ever right behind him at his shoulder (elsewhere only in a mirror, behind his
reflection): his own dark side, never another character, never a body.
- Its power runs from 10 to 0 by your prompt's rules: bigger than his head while it rules him, swelling back at his
  Fall, cracked and shrinking to a fist as he wins; a piece breaks off as ash at each refusal; its whispers shrink with it.
- Its First Appearance (its eyes opening in the mirror), **The Look** at the breaking point (everything freezes, the sound
  drops to a ringing silence, he turns and looks it in the eye, its eyes falter), a refusal for every vice, the Last
  Whisper and its end (ash, glass, a speck, into the mirror, sunlight, walked through), the Final Mirror (only him).
- **Nobody ever fights it.** Its words (10 at most) tempt, mock, rage and beg: never self-harm, suicide or anything sexual.
- The grin, the smoke neck, the orbiting and getting in his face stay in the script only (your answer 2).

**No narrator (2026-11-19); music in parts (2026-12-02, your answer 4):** what people say shows in bubbles, held long
enough for an average person to read; under it the sound of what happens on screen and music by the phases, with
silence where it's meant. Also allowed since 2026-12-02: time stamps, fights between people (never with the Shadow),
high-school heroes.

**What goes out (your plan of 2026-11-23, `tools/slots.py`):** two **Shorts** a night for three nights, at 21:00 and
03:00 IST (the 03:00 one after midnight, that same night), each a story of its own told in 45-90 seconds (your prompt's
SHORT), drawn upright, posted as a YouTube Short and, when Instagram is on, as a Reel at the same time; then a night with
one **long story** (3-5 minutes, its MEDIUM) at 21:00, on YouTube only; then round again (`series.cycle` in `config/channel.yaml`: its start date, the
nights of Shorts, the times). Every night before the start date has one long story (the stories made before the plan).
The short version of each film (the whole story in under a minute, 2026-11-16 to 11-23) isn't made any more.
Everything runs on free tiers.

Settings: `series:` in `config/channel.yaml` (Settings page S2.1: the topics, the minutes, the times). Earlier versions
of the channel live only in git (tags `v5-before-motivation`, `v6-motivation-series`). Stories #3 and #4 (the fixed
eight-part arc, before the redirect) are set aside: they stay in the Studio and are never posted. Stories #5-#7 were
narrated; #8 is the first silent one.

## The seven agents
| Agent | What it does | Code |
|---|---|---|
| 1 Theme | Writes the story's **concept** with Gemini, shaped like your example (`prompts/concept_example.txt.enc`: its shape, never its content), from the channel's themes or a stronger struggle, anywhere in the drawn world. Never close to a recent one or your example. Your own brief from the Themes page goes first, word for word. | `agents/theme.py` |
| 2 Story | **The script:** your prompt is the whole system prompt; the message is its own INPUT fields (PREMISE: the concept or your brief word for word; RUNTIME and ASPECT by form; PROTAGONIST; AVOID: recent titles, premises and names), with what the film can show and the Reviewer's lessons under them. `check_script` holds what code can check of your section 15 (nine phases in order, VISUAL/SOUND/FEEL in every shot, 8 s at most a shot, lines of 12 words (the Shadow's 10), the power moving only by your rules, the four Shadow moments, the Fall, Domino Day, Reverse Domino, three twin pairs, your Hard Lines; a high-school hero never with alcohol, smoking, drugs, betting or anything sexual); problems go back with the draft, 3 tries. `moments_of` makes its shots the film's, word for word. | `agents/story.py` |
| 3 Visuals | **The storyboard** (one Gemini call, up to 3): a picture for every script shot from the drawn world's places and actions, the Shadow's form in each, object close-ups with the script's own numbers, the people's looks, the nine chapters, the thumbnail's words, how the Shadow ends, the description. Code gives twin shots the same place and framing. Nothing new is made; what a shot needed that isn't drawn is listed. | `agents/visuals.py`, `agents/storyboard.py` |
| 4 Animator | Times every shot from its bubbles (The Look, fights and the denial on their own clocks) and draws it in code, with its sounds, its music and a still of every scene: a long story wide (1920x1080, 3-5 minutes) with its thumbnail; a Short upright (1080x1920, 45-90 s). | `agents/animator.py`, `tools/story_film.py`, `tools/onehabit_render.py`, `tools/onehabit_thumb.py` |
| 5 Reviewer | Size, length, loudness; the bubbles measured; one Gemini look at up to 24 frames (every new place, The Look, the Last Whisper, every fight, the last picture) against what each should show and your character's description (a bubble misplaced, the shadow anywhere but behind him or in a mirror, anyone fighting it, anything unsuitable). Quiet stretches are the film's own (the music's silences are on purpose). A picture problem goes back to be drawn again with a change; after 2 rounds the story is made again; from the third time Agent 2 writes it again. | `agents/reviewer.py` |
| 6 Publisher | Each video into its slot: a long story as Film & Animation (the storyboard's description, chapters, "Animated in code, frame by frame: no AI pictures, no AI voice") with its thumbnail; a Short with #shorts, no chapters and no thumbnail, and its Reel on Instagram at the same minute (Instagram can't schedule: the Reels workflow posts it within about an hour). | `agents/publisher.py` |
| 7 Analyst | Daily numbers; long videos ranked by watch time; weekly lessons for the other five. A silent film's "voice" group is "none: told in bubbles", so the narrated films and the silent ones can be compared. | `agents/analyst.py` |

The autopilot's run (`python tools/jobs.py morning`) writes, storyboards, makes and uploads the next story
(`jobs.make_story`: brief, script, storyboard). The dashboard's "Make the 21:00 video now" does the same at
once, for the next open slot (with a story of its form). A story written before 2026-11-19 (for the narrator) gets its moments and a new storyboard first, when its film is
made (`animator.animate`).

**When (since 2026-11-19, your choice; counted in videos since 2026-11-23):** about two days of videos are kept
ahead: when a video goes public, the slot four videos after it is due (`slots.opens`, `schedule.ahead: true` and
`schedule.stories_ahead: 4` in `config/channel.yaml`; Settings "Next story" and "Videos ready ahead"), and it's made
with a story of that slot's form (a Short or a long story), so one that gets stuck (Gemini, GitHub) has time before its
slot could go empty. A story is started only when YouTube has room for its upload and only
in **the hours stories are made in** (`jobs.story_window`, your choice of 2026-11-20: from Gemini's free allowance
renewing, midnight in California = 13:30 IST in winter, 12:30 in summer, until midnight IST), so Gemini's stronger
models still have the day's requests (20 each) and write it. Outside them a due story waits for the renewal, unless
waiting would leave its slot empty (`jobs.cant_wait`: less than `STORY_TIME` left); a story already made and passed
uploads at any hour. The loop on this computer makes waiting films only in those hours too, and the dashboard's make
buttons ask before starting a story outside them. When what it waits for is there while the run still has time for the
story (`jobs.quota_ready_at`, `STORY_TIME` 2 h within the run's 5 h 40 min), the run waits for it; otherwise it ends and
a later check starts it. GitHub checks every hour at :35 IST (`.github/workflows/morning.yml`,
the workflow "Autopilot": `python tools/jobs.py due`, with only the dashboard's packages; it ends in about a minute when
there's nothing to do), but **GitHub starts this repo's scheduled runs 50-65 minutes late** (measured 2026-11-18/19 on
both workflows): the check starts a run up to 75 minutes before what it waits for is there (`jobs.DUE_EARLY`), e.g. at 12:35 for the
13:30 renewal. Its verdict is
kept (note `autopilot:check`) and the Schedule page shows it ("Being made", "Waits for free quotas" or "Up next · at
the next check", with the reason); the bar at the top of the dashboard follows a run on GitHub step by step
(`jobs.LiveSteps`, note `run:live`), and the Studio shows its story from the moment its script is written (plan
`draft`). Gemini's text quota can't be counted ahead: if it's out, the run stops and waits. With the switch off, the
morning run makes the day's story from `schedule.make_at` (07:00), as before.

On this computer: `python tools/jobs.py prepare` writes and storyboards a story; `python tools/jobs.py publish --dry-run
--newest` makes and reviews it without uploading. Start the dashboard with `python app.py` (http://localhost:8000): it
never runs work on old code and restarts itself with new code when idle.

## The look and its engine (drawn in code, from your test clips)
- Your character's design and movement, word for word: `prompts/look_onehabit.txt.enc`.
- **The words everything is written in:** `tools/onehabit_words.py` (plain data): the clips' seven places and the
  menu's (home and its vices, school and town, work and business, training, the new life: 50 in all) with their
  lights and spots, 117 actions (where, who, how long each needs), the object close-ups, the eyes and marks, the
  Shadow's roles and forms, what it never says, the bubbles' rules, the own clocks of his denial, The Look and a fight.
  The dashboard's Visuals page lists it all.
- **Drawn by:** `onehabit_rig.py` (the character), `onehabit_fx.py`, `onehabit_places.py` (the clips' places),
  `onehabit_sets.py` (walls, windows, furniture the places share), `onehabit_world.py`, `onehabit_town.py` and
  `onehabit_work.py` (the menu's places), `onehabit_actions.py` (desk, bed, walking, running), `onehabit_moves.py` (the
  menu's actions), `onehabit_people.py` (people together), `onehabit_fight.py` (two people fighting: the bully swings
  first, he ends it and stops), `onehabit_objects.py` and `onehabit_closeups.py` (things and their close-ups),
  `onehabit_shadow.py` (the Shadow's power, The Look, its endings, the mirror), `onehabit_film.py` (camera, bubbles,
  time stamps, slow motion, the rewind, a frame), `onehabit_board.py` (a storyboard's shot as a plan),
  `onehabit_render.py` (the film in parallel, its music), `onehabit_sound.py`, `onehabit_thumb.py`.
- **Not in the films:** young children, weapons, blood, anything sexual shown (an adult's sexual vice is implied only,
  never named), the Shadow anywhere but at his shoulder or in a mirror. A scene set somewhere not drawn is told in the
  nearest place, and the gap is listed.
- Upright, people stand closer and are framed together. A walk is watched, not followed, except one across the whole picture:
  the camera goes with him. He walks out only once his words are read.
- His streak on the wall stays gone once he's given in, comes back with his tries, and is whole after his denial.
- Films and Reels of the silhouette stories still draw as they were (`story["look"]` picks the renderer).

## The storyboard's checks (agents/storyboard.py `check`)
- One picture for every script shot, in order; a missing one goes back, and code fills it meanwhile.
- Every action is one its place can hold, and everyone has a spot; nobody is ever with him in bed. A wrong one goes back
  with what that place can hold; meanwhile the nearest one is drawn. (2026-12-09: a run is drawn in a town street too, and
  gaming sitting on his bed.)
- The Shadow's form fits its role (`onehabit_words.FORMS_OF`); The Look is always the same shot, drawn by code in its dark
  room; its ending fits its place (the mirror only when he's at the mirror; sunlight never at night).
- An object shot is a close-up with the script's own words and numbers (a phone's screen, a clock, tally marks...).
- Twin shots get the same place and framing; a fight stands at its place's first standing spot.
- Whoever has a bubble is in the picture; everyone in the shot is drawn; a high-school story's school never shows
  smoking, vaping or drinking; no two people in one colour.
- Places a few per phase, none with over half the shots; never the same picture more than twice running (six in the
  results and the new life); in the results, the payoff and the new life nothing is cracked or a mess any more.

## The timing (tools/story_film.py `timeline`)
- **The reading rule** (`onehabit_words.read_seconds`): 1 second to find a bubble, then 2.5 words a second; at least
  2.5 seconds (12 words: 5.8 s). A picture alone 2.5 s; with words, 1 s more. Slower than subtitles on purpose: the
  viewer also looks at the picture.
- **One bubble at a time:** each comes when the one before it has been read (and gone), and only once what he does allows it
  (he has woken, slammed the desk, walked in: `onehabit_words.LEADS`).
- **Own clocks** (`onehabit_words.own_clock`): his denial (`standoff_times`), The Look (`look_times`: everything stops
  at 1.9 s, he turns, its eyes falter) and a fight (`fight_times`: the other one's words first, the hits that stop it for a
  moment, slow motion before the last blow, his words once it's over) each wait while their bubbles are read.
- A shot with bubbles lasts 0.5 s before the first, the bubbles, and 0.8 s after the last is read. **No title in the
  picture** (your choice, 2026-11-20): the film begins straight with the story, its first bubble 1 s after the picture
  fades in (`story_film.OPENING`). A story of your script writer's ends on its final picture; an older one's last shot
  shows the closing line after its bubbles, held its reading time and 2.5 s more.
- A time stamp ("DAY 1", "8 MONTHS LATER") at most once a phase, in a corner. Only a flash-forward cold open (the Shadow
  at 2 or less: his new life) runs back with a rewind at its end; at his rock bottom there's nothing to jump back from.
- The film is kept inside `series.minutes` (3-5; a Short 45-90 s) by the shots without bubbles.

## The hook (your choice of 2026-12-09, "The Shadow first")
Why: the first test Short opened weakly. It faded in from black (0.6 s of nothing), its first line came at 0.7 s, then one
still picture held 5.6 s and "rewound" into itself; the Shadow, the channel's own character, came only at 10 s. The first
second decides whether a thumb stops.
- **What it is:** every film opens on the hook. Frame 1 is the dark: only the Shadow's red eyes at his shoulder (its rim
  faint), its reversed inhale and hum, its line in its black bubble at 0.2 s (`onehabit_words.HOOK_WORDS_AT`). At 1.3 s
  (`HOOK_LIGHT`, as the inhale peaks) the light snaps on with a flicker, a hit (`lights`), the room's sounds and the music
  (in at once, past a track's quiet lead-in); the camera jumps closer and shakes. At his own line it cuts in closer.
- **The writer** (`agents/story.py` `message`, `_check_hook`): the cold open's first shot has the Shadow, and its line comes
  first, 6 words at most; the cold open is at his rock bottom (power 9-10), never a flash-forward. That shot's part is
  `hook`; the First Appearance stays in the Pit, out of a reflection, as the sealed prompt has it.
- **The storyboard** marks it (`hook`, framed close, still); the film draws the dark (`onehabit_film._hook_dark`: darkness,
  never grey), the punch and the cut-in; no fade from black before it (`onehabit_render.jobs_for`). Its still, the Reel's
  cover (2.0 s) and the Reviewer's first frame are all taken after its light.

## The sound (your choices: on-screen sounds, 2026-12-01; music in parts, 2026-12-02)
- What happens on screen, at its moment, left or right where it happens (`tools/onehabit_sound.py`): CC0 recordings
  (`assets/sfx/sfx.yaml` lists their makers; 35 added 2026-12-02 to 12-09 for the menu: punches, lockers, laughs, a crowd
  cheering, the shower, eating and drinking, a can, a lighter, weights, coins, an engine...), and made in code: the
  bubbles' pop, the Shadow's whisper and arrival (a reversed inhale over a low hum), its cracking and endings, The Look's
  ringing silence, the cold open's rewind.
- **Music** (`onehabit_render.music_of`, a story of your script writer's only): dark from the start until The Look's
  freeze; silence through the decision; dark again in the struggle (the same track going on); driving through the grind,
  the results and the payoff; gone from the slow motion to a fight's last blow; warm in the new life. Three tracks by
  Kevin MacLeod (CC BY 4.0, `assets/music/tracks.yaml`; the dark and driving ones in `assets/music/parts`), chosen by
  the title, each credited in the description.
- Loudness: -17 LUFS, measured by the Reviewer. The true peak is measured in the finished sound and held under -1.5 dB (the
  alarm came out of the AAC at +1.8 dB; `onehabit_sound.master` encodes again, limited lower, until it fits). Measured
  2026-12-09 on both test scripts: -17.0 and -17.1 LUFS, peaks -1.9 and -2.2 dB, the music fully gone in its silences.

## What gets made when: the line of turns (since 2026-11-24)
- Every video is made for a turn. The turns in posting order (`jobs.line`; the Studio's "The line" and the Schedule
  page show the same) each take the oldest written story of their own form, or one written for them: a Short is only
  ever written for a Short's turn, the long story for the long story's.
- The autopilot starts a turn's story when the turn opens (`slots.opens`: when the video `stories_ahead` turns before
  it goes public). "Write the next Short" (`jobs.prepare`) writes for the first turn with no story at all
  (`jobs.next_to_make`), in its form; with every turn of the next 12 days covered it writes nothing.
- A written story no turn in view needs waits in the Studio's "Later" tab for the next turn of its form.

## The Shorts (since 2026-11-23)
- A Short is a story of your script writer's of its own: its own brief, script (RUNTIME: SHORT, 45-90 seconds, ASPECT
  9:16: your prompt's own scale of scenes and shots) and storyboard (it's told the film is upright).
- Timed to 45-90 s (`story_film.short_bounds`); one whose bubbles would take it more than 15 s past that is refused before
  anything is drawn, and one at 3:00 or more never (YouTube takes it as an ordinary video, not a Short).
- Drawn upright (1080x1920), beginning straight with the story, ending on its final picture. No thumbnail; the Reel's
  cover is 2 s in.
- A Short over a minute that gets a Content ID claim is blocked by YouTube; the music is Kevin MacLeod's (not
  registered for claims), so it should be rare.
- The short version of a film (2026-11-16 to 11-23: the whole story in under a minute, drawn from the film's shots)
  isn't made any more; its code stays for going back (`story.write_short`, `animator.make_short`).
- Everything whole inside the upright frame (2026-11-24, #33: a bubble ran 283 px off the side, bodies were cut, the
  closing line lay over him). Framing made for a wide frame left "room before him", which put his head a third of the
  way in and cut off his back. So in an upright frame:
  - a medium or close shot centres whoever it shows, their whole figure across (head, body, arms:
    `silhouette_board.sights` "figure");
  - a closer framing that still cuts a body by the side is framed wider;
  - a bubble is kept inside the frame on every frame (one following a moving head stops, whole, at the edge;
    `silhouette_bubbles._within`) and keeps off the shot's label;
  - the notification cards stay whole;
  - the closing line goes where nobody is (`silhouette_render.closing_place`; a soft dark band behind it when it
    can't).

  The wide film is unchanged: every shot of #15 and #16 frames exactly as before. To check a Short, measure every shot
  as the film draws it (bubbles past the edge, bodies cut by the side, the closing line over someone) before trusting
  a contact sheet: a still taken in mid-shot hides a bubble that drifted.

## A long story's title and thumbnail (2026-11-24)
- **Title** (yours): its topic in capitals, then " | An animated short film", e.g. "PROCRASTINATION | An animated
  short film" (`story.youtube_title`).
  - The topic comes from the brief.
  - When the brief left the topic to the script writer, it's the first part of the central theme ("Harsh Gossip and
    Kindness": "HARSH GOSSIP").
  - In the Studio, a long story's title box sets the topic part.
  - A Short keeps its own title.
- **Thumbnail**, from your reference "ARE YOU BURNT OUT?". The left changes with the video: him in the chosen shot
  doing what he does there; where he sits in the film he sits here too, at a desk at its glowing screen. The right is
  always written the same way:
  - the white lead-in on one line;
  - the yellow punch big on two lines;
  - every line ending at the same right edge;
  - a brush stroke under the last line, rising;
  - the red arrow hooking from that line down to him.

  The storyboard writes the words to fit: lead 1-3 words (18 letters at most), punch 1-3 words (16 at most). A longer
  line is drawn smaller, never laid out differently.

## Agent 3, Visuals (since 2026-12-01: the storyboard only)
`jobs.make_story` hands each written script to `agents/visuals.py`, which designs its storyboard. It makes nothing new any
more (your words: "nothing less, nothing more"). The silhouettes it made before stay in the database for the films drawn
with them (`tools/visual_recipes.py`).

## Free limits (7 videos every 4 nights: about 1.75 stories a day)
| | Per story | Free a day |
|---|---|---|
| Gemini text | brief 1, script 1-3, storyboard 1-3, look 1 (since 2026-12-02 no moments call: code takes the script's shots) | the careful models' share is small (see below): on a busy day a lighter model writes |
| Gemini voice | none (no narrator since 2026-11-19) | |
| Drawing | none: everything is drawn in code | |
| YouTube uploads | 1 (a Short, or a long story) | ~10 per 24 h |

Learned 2026-11-17: Gemini's careful models (`gemini-3.6-flash`, `gemini-3.5-flash`), which the writer, the moments and
the storyboard ask first, answered "429 quota" after about one storyboard each, because the script tests of the evening
before fell in the same Gemini day (it renews at 13:30 IST). Then the lighter models answer, and their storyboards are
weaker (half a film in one room, fewer people). Don't spend the careful models' share on tests before a real run;
`llm.passed_over` and the storyboard's log say which model answered and why the others didn't.

Learned 2026-11-17 afternoon: right after the day renewed, `gemini-3.6-flash` and `gemini-3.5-flash` answered "503
high demand" for minutes, Flash-Lite answered instead, and drew story #6 entirely in the old ready-made sets. Now the
storyboard and the moments ask `llm.STRONG_MODELS` (3.6-flash, 3.5-flash, then 3.8-flash) first and wait 1, 2 and 3
minutes for them while they're only busy (`generate_json(strong=True)`); Flash-Lite answers only when they can't today.
A model that says its free requests for the day are used up (429 with a "PerDay" quota; Google says when they renew)
isn't asked again until then, in that run.

Learned 2026-11-20: a story started from the dashboard at 02:18 IST sat for half an hour on "Gemini's stronger models
are busy": 3.6-flash (and 3.5-flash, which shares its allowance) had used up its 20 free requests for the day, and
3.8-flash was answering a one-word request in 42 s, so the long requests timed out and were waited for again and again.
Hence the hours stories are made in (above).

Learned 2026-11-21: inside those hours it happened again (the first silent run in the cloud): 3.6-flash ran past the
storyboard's 5-minute limit (504 "Deadline expired"), and each such model was asked twice, then waited for (60/120/180 s)
and asked again, over an hour for one storyboard. Now (`tools/llm.py`, `slow`) a model past the time limit (504, or our
own timeout) isn't asked again for that request, nor waited for: the next model answers at once. Busy ones (429 for the
minute, 503 overloaded) are still waited for, as before.

Learned 2026-11-19: films #5-#7 passed the Reviewer (#5 got 10/10) with heads cut off by the frame, hands knotted into
blobs, hair as loose discs, his head grey under a lamp and giant tree blobs over the sky. Gemini's look doesn't catch
framing reliably: the framing is now measured in code before a shot is drawn (above), and the hair, the hug, the
clasped hands, the bowed and lying poses, the lamp's cone and the trees were redrawn.

Learned 2026-12-02: an offline suite wrote real stories by accident. Its stand-in story was of the old look, so the
autopilot found none to post and asked Gemini for a new one. Every suite now drops the Gemini key before it starts. The
storyboard that came out showed two gaps, both closed: the shadow could belittle him ("You aren't smart enough."), and a
long story could be written too short (2:41; the moments are now held to the film's minutes).

Learned 2026-12-02, from the first rendered films: still sheets miss what only happens in a film. A thought was read with him
already out of the picture, a whisper sat on his spiral, a bubble on a bun and on raised dumbbells, the closing line on his
head. Bubbles now keep clear of all of these (`onehabit_film.in_the_way`) wherever he is while they're up, and the closing
line goes over everyone's heads or beside them (`onehabit_render.closing_place`). Use the project's Python (`.venv`): the
system one has no OpenCV.

Learned 2026-12-09, from the storyboards of the two hand-written test scripts (offline, no Gemini): the check caught every
action a place can't hold and drew the nearest; two were real gaps and are drawn now (a run down a town street, gaming on
his bed's edge). A sheet showed a towel rail behind his head reading as a hat (moved down), the Shadow ahead of him on a
run (it trails him now), and a mirror ending where he wasn't at the mirror (ash instead). Check a new place or action on a
sheet of every shot, wide and upright, before trusting it.

Learned 2026-12-09, from the first real scripts (one long, one Short; 5 requests, all answered by gemini-3.6-flash right
after 13:30 IST, when the stronger models' allowance renews):
- **Length:** the long one ran 5:09. Its shots' own seconds already added up to 5:31. "Fewer lines or shots" got the same
  length back twice, so the complaint now says how many seconds and about how many quiet shots to cut.
- **Refusals:** the Short has no SHADOW SCORE shots, so it had no refusal at all, and a SHADOW SCORE straight after THE FALL
  counted as one. A refusal is now also THE RISE, a TRIGGER GAUNTLET, or his answer to the Shadow's words. Each one breaks
  off 0.5-2 of its power. After The Look, a scene never starts stronger than the last one ended (only THE FALL raises it).
- **Missing phases:** the Short left the Shadow out of the Results and the Payoff (allowed in a Short, as a note). Code
  puts it at his shoulder there, small and silent.
- **Names:** both used the name "Elena": AVOID now names a recent story's people, not only its hero.
- **Places:** shots often happen somewhere other than their scene's heading. The storyboard places each shot by what it
  shows, never by the heading.
- **Schema too big:** with the whole menu, Gemini refused the storyboard's answer schema before answering ("400 ... too
  much branching for serving", every model). A list over 12 values (actions, places, objects, things, colours, eyes) is
  now a plain name from the menu in the prompt, checked by code as before (storyboard.ENUM_MOST; the board suite checks
  it). The offline suites can't see this. After changing a schema, test it with one tiny Flash-Lite request (its free
  allowance is much bigger).

## When something fails
- Every Gemini model busy (overloaded, the minute's quota, timing out): the writer, the storyboard and the Reviewer's
  look wait 1 minute and ask again, then 2 (`llm.generate_json(patient=True)`); all of them out of the day's quota: the
  run waits (`jobs._must_wait`). The storyboard first waits up to 6 minutes for the stronger models (above).
- The script or the storyboard keep a problem after 3 tries: code's repairs are kept and the story goes on, unless it
  breaks a hard rule (your Hard Lines, nothing explicit, no gore, a high-school hero's rules): then another brief is
  written (3 tries).
- The Reviewer turns it down after 2 rounds: it's made again by itself; from the third time Agent 2 writes it again.
- A Short whose bubbles would take it more than 15 s past 90 s is refused before it's drawn: its making fails and the slot
  takes another story.
- **Gemini down** (no model could answer: overloaded, 503/504, or out of its free requests, 429; the dashboard says
  "Waiting for Gemini"): not the story's fault (`llm.down`). The brief is kept and written first at the next try
  (`jobs.keep_brief`: no new brief is asked for while Gemini is down), a finished story goes back to the queue with no
  try counted, and a run that keeps meeting it stops as a wait; the hourly check tries again. Learned the evening of
  2026-11-23: Gemini was overloaded for hours, 16 new briefs were made and thrown away (using up the stronger models'
  20 free requests for the day) and finished story #16 was given up. Their requests come back at 13:30 IST.
- A bubble's words can be changed in the dashboard (Stories page, "Edit the words") before the film is made; the film
  is then made again with them.

## Known weak spots (2026-11-19)
- On this laptop on battery, Windows throttles drawing hard: plug it in before making a film here.
- The films happen in the drawn world's 50 places: a script's other places are told in the nearest, and the gap
  is listed. A run is drawn on the spot over a still street or track (the background doesn't scroll).
- Faces are eyes only, so poses, the marks and the bubbles carry the acting.

## Going back to the narrator
The narrator's code stays (`tools/narrator.py`, `tools/narration.py`, `tools/voiceprint.py`, his sample in
`assets/voices/`; the Reviewer still listens to a narrated film). The settings he was read with (Algieba on
`gemini-3.8-flash-lite-tts`, 2.3 words a second, directions kept low, a too-high reading brought down) and the
lessons of 2026-11-18 (story #7 stuck on one line) are in git history: this file before 2026-11-19.
