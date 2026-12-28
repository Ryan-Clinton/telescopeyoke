# The live stream: running it

What exists and how to run it. Why it looks the way it does, and what is
still to come, is in [stream-look.md](stream-look.md), the design record.

On air since 20 October 2026 on Twitch, from the WASP-12 b transit run
(`docs/validation.md`, "Live stream on Twitch"). On YouTube too, beside
Twitch, since 1 November 2026 at 23:05, once YouTube's Dual stream was
turned off (below): the M31 nova patrol went out on both together. The focus
and polar alignment looks and the focus tones were built on 22 October
2026 and have been seen only in the preview, not yet on air.

## What a viewer sees

A 1080p picture at 30 frames a second, made by `broadcast/streamlook.py` (the stream's other files are beside it) from the
status page's own data:

- the running stack filling most of the screen, with the newest single
  exposure inset and a display stretch so the sky stays dark;
- a side panel: what the object is, in plain words from
  `stream-targets.toml`, the programme (a nova patrol's mosaic of fields, a
  transit's times and, once it is steady, its light curve) and the night's
  figures (frames kept, light collected, star size);
- a presenter (`broadcast/streamstory.py`) that changes the panel's chapter in a loose
  broadcast clock: NOW, SCIENCE, HOW IT WORKS, TONIGHT and COMING UP; a LOOK
  CLOSELY or TELESCOPEYOKE line across the picture now and then; a larger
  explainer every five minutes (stacking, a transit, a nova and how the
  search works); nothing rolls along the bottom, as moving text cannot be
  read once a recording is sped up;
- while the telescope focuses, the focus look: the focus curve as it is
  measured (star size against focuser position, the best so far ringed, the
  usual best as a line, the fitted focus once there is one), one star
  magnified at the start and now, the start, current and best HFR, "usual
  best 2.28 · tonight's best so far 2.19", "position 4 of 9", and the steps
  ticked off (measure, sweep, fit, verify; `--auto` has finding stars, which
  way, coming to focus, to the best, done); with the focus run's tones as the stream's sound;
- while the mount is polar aligned, the polar look: a bullseye with the true
  pole at the centre, the axis at its measured azimuth and altitude errors
  and the target as a square, picture 1, 2 and 3 ticked off, every
  round tonight as a bar (9.6° → 2.5° → 4.2° → 1.8° → 1.2° on 22 October
  2026), the error and the round before, how fast the stars drift,
  the target, and what to do, said as clockwise
  or anticlockwise seen from above (never left or right);
- a card for ten seconds when either ends: "FOCUS COMPLETE 5.07 → 2.19 HFR,
  57% smaller stars", "FOCUS CHECK PASSED", "POLAR ALIGNMENT COMPLETE 9.6° →
  1.2°", or what went wrong in plain words (the curve rejected, focus sent
  back to the start, a picture that could not be plate-solved);
- across the top of the picture for four seconds, what has just changed:
  "MOVING TO THE MOON", "NOW OBSERVING: THE MOON" once it is there,
  "STACKING THE BEST FRAMES" (the director, below);
- a candidate's state without its place: "possible change detected",
  "second look", then the result, or "awaiting private review".

Nothing is made up: every word is curated or measured, and a figure that is
not known is left out.

## The conversation, the telescope's camera and the cloud map

Built 17 December 2026 ([stream-upgrade.md](stream-upgrade.md) has why); tried
on recordings; in use from 17 December 2026 (first on air 20 December), started only when the owner says so that night.

    ./ty stream conversation this     from the observing session: its conversation goes on the stream
    ./ty stream conversation hide     off the screen within a few seconds; `show` brings it back
    ./ty stream conversation off      no session on the stream
    ./ty stream conversation          which session it is

- **On while "Show the conversation" is on in Settings** (`[stream]
  conversation`; on since 17 December 2026, the owner's choice). The `nightly-setup` skill names the observing session; a name
  lasts until the next noon.
- **The conversation** (`broadcast/conversation.py`): what the owner types and
  what Claude says, read from the named session's own file. Never its thinking,
  tool calls, output, code blocks, job notices or another session. Nothing said
  before it was named, or while hidden, is shown. Long messages go up whole, in
  pages cut to fit: a page goes up as soon as it and everything not yet read fit
  together in the smallest place they are drawn, so nothing goes by unread. What
  the owner types goes ahead of the rest of an older long reply. A stream that
  starts again halfway through a night shows the last three messages, not the night. The owner's spelling is tidied by a small model
  (`claude -p --model haiku`, one call a message), and shown as typed if that
  fails; after 4 s it goes up as typed and is mended in place. A message holding a password, key or token is left
  out. Sentences about the stream's own accounts (signing in, YouTube Studio, links to YouTube, Twitch or Google) or
  with an address on the home network are dropped and the rest of the message shown (27 December 2026). `[stream] owner` ("Your name on the stream" in Settings) is the name shown.
- **The sky while waiting for it to clear** (`./ty stream waiting on [--crop
  L,T,R,B]`, `off`; the owner, 26 December 2026): with the kit recorded
  bagged, the security camera's "sky" framing, averaged and brightened,
  beside "Waiting for the sky to clear". The whole picture unless a
  crop is given; nothing in it is hidden. It ends by itself at `./ty kitwatch --out`.
- **The telescope's camera** (`broadcast/scopecam.py`): the Reolink, without
  sound, turned, the part of it `[stream] camera_crop` names (`[0, 0, 1, 1]` is all of it); with no
  crop set it is not read at all. Nothing in it is hidden (the owner, 27 December 2026). It is large while the telescope moves and
  while something moves in its view (someone at it), brightened at
  night, and read only then (and for the setup card). A picture too dark to
  see the telescope in is not shown, and its lights are never touched.
- **Which is large** (`director.main_view`): the camera while the telescope
  slews; the conversation while the two are talking; the camera, then the
  conversation, while setting up; the cloud map while waiting for cloud; else the
  sky. A view stays at least 20 s, but for a slew or parking. Whatever is not large is
  beside it. The 9:16 picture follows the same choice. Focusing and polar alignment
  keep their own looks, with what is said in the side panel while it is read.
- **Beside them**: the radar's rain on the cloud map (`rain.painted`, from
  `rain.py`'s last look), where the target is over the skyline while slewing and
  planning (`broadcast/skyplace.py`), and PHD2's guiding graph when PHD2 is what
  guides (`broadcast/guidefeed.py`, which only listens).
- **Ekos's own log**, as it writes it, over the foot of the picture while it slews, centres or finds home, and for a
  minute after (`broadcast/ekosfeed.py`; the owner, 26 December 2026). Left out: any line with the site's latitude or
  longitude, a height and direction, an address or a file's path, and the coordinates of anything but an ordinary
  catalogue object. Not over the conversation, the focus and polar looks, or the 9:16 picture.
- **Setting up is on air** once the kit is recorded outside (`./ty kitwatch
  --out`), whether or not the clock is set yet, and there is the camera or a
  conversation to show, until a run is imaging; never for a card alone, never in
  test mode, and not once 90 minutes go by with no step and nothing said.

## Running it

    ./ty stream key                once: paste the stream key (kept readable only by you)
    ./ty stream twitch-login       once: let it set the channel's title, category and tags,
                                   and answer in the chat (asks for chat:read and chat:edit)
    ./ty stream watch --tonight    tonight's stream: started as a job on the owner's word
                                   (`./ty bg stream --kind service -- ...`); it ends itself
                                   at the night's end. The owner's choice each night (17 December 2026:
                                   no service from boot any more)
    ./ty stream watch --install    the old way: the watcher as a user service from boot (ty-stream)
    ./ty stream                    what it would do now, and why; sends nothing
    ./ty stream preview            every state at full and phone size, cache/stream-preview/
    ./ty stream scenes             each of the director's scenes, cache/stream-scenes/
    ./ty stream director           what it shows now and why (below)

It is off unless `[stream] enabled` in `config.toml` (the Settings screen),
with `[stream] service` "twitch", "youtube" or "custom", or several of them
(below). The watcher goes on
air when the camera has a picture under two minutes old, whatever takes it
(a run, a Moon video, the live view), while a Moon video is stacked or made
into the mineral Moon, or while the telescope is focusing or being polar
aligned (below). It stays on air between targets when the schedule's next
step is due within 15 minutes, otherwise stops at once when the night is over (the
schedule run out and nothing else happening), and otherwise stops when
nothing new has come for five. **A night is one YouTube video** (the owner, 26 December 2026): with `--tonight` and the
telescope recorded outside, none of those stops it once it is on air; only the night's end does (`schedule.py end`), or
the telescope recorded in. A test or the skyline survey stops the sending and leaves the video open
(`stream.one_video`). For each target it sets the Twitch title, category and tags.

## What is on screen, and why: the director

What the observatory is doing, and so what the stream shows, is decided in
one place, `broadcast/director.py`, and kept in `cache/broadcast.json` every two
seconds. Before 31 October 2026 the stream read status.json, the activity
lines, the newest picture's age, the schedule and the lucky imaging's file
and worked it out afresh in several places. On 30 October the telescope was
filming the Moon while the stream named the last run (M31), said "Tonight
complete" and showed an empty picture.

- **The target** is what the telescope was last aimed at,
  `cache/target.json`: every GoTo writes it (`mount.py`), and so does any
  lucky-imaging video (`lucky.py capture`). The newer of this and a run
  that is imaging names the target. A run's status never names it once the
  telescope has been aimed somewhere else, and its frame counts, star size,
  stack and "coming up" are then left out.
- **A GoTo asked for is not a GoTo done.** The record says how far the aim
  has got, and the stream says only that much:

  | State | Written when | The stream |
  |---|---|---|
  | slewing | the GoTo sets off | MOVING TO THE MOON |
  | centring | it is plate-solving to centre (`--solve`) | CENTRING THE MOON |
  | reached | the mount says it has arrived, and its own reading of where it points is within 2° of the object (shown by the mount) | NOW OBSERVING: THE MOON |
  | centred | a plate solve found the object in the middle, or a Moon video found the disc in its frame (shown by the camera) | NOW OBSERVING: THE MOON |
  | filming | a lucky-imaging video of something no GoTo went to: the person aimed it | NOW OBSERVING |
  | off | the mount reads more than 2° from the object | names no target |
  | failed | the GoTo was refused, timed out or stopped, or still "slewing" 20 min later (its process killed) | names no target |

  A small move about a target already reached (a dither, centring the
  Moon) leaves the record as it is. `./ty stream director` says which state
  it is in and what showed it.
- **The target stays** until something else is aimed at: another GoTo; the
  mount sent home, to the zenith or to a position (`mount.py home`,
  `zenith`, `point` and the surveys clear it as they start); the night's
  end once the mount is parked (`schedule.py end`); or `./ty stream
  director --clear`. A record nothing cleared is dropped after 12 hours, as
  a safety net only.
- **Target, programme and activity are kept apart**: the Moon, lunar lucky
  imaging, capturing; M31-P3, nova patrol, imaging; WASP-12, exoplanet
  transit, imaging; the Moon, mineral Moon, mineral processing.
- **Which picture wins**, highest first:
  1. focusing or polar alignment, which have their own looks;
  2. a fresh frame from the camera (under two minutes old), whatever takes
     it. During an imaging run of the target its stack is the big picture
     with the frame inset, since the stack is made of those frames;
  3. a Moon video being stacked or made into the mineral Moon: its last
     frame, marked ● PROCESSING rather than paused;
  4. the GoTo moving;
  5. the end of the night, when the schedule has run out and nothing above
     it is happening: the stream stops;
  6. the current run's stack after its frames stop (cloud);
  7. nothing.
  The first three put the stream on air by themselves. The schedule never
  outranks the camera.
- **A change is announced** for four seconds in a band across the top of
  the picture, never instead of it: "NOW OBSERVING: THE MOON" for a new
  target; LUCKY IMAGING STARTED, STACKING THE BEST FRAMES, MINERAL COLOUR
  PROCESSING, RESULT READY, CHECKING FOCUS, POLAR ALIGNMENT, IMAGING STARTED
  or MOVING THE TELESCOPE for a new activity.

To see why the stream shows what it shows:

    ./ty stream director           the target, programme, activity, scene and picture, and what was left out
    ./ty stream frame --director   the picture it would send, with that written over it (never sent)
    ./ty stream scenes             every scene drawn from made-up examples, cache/stream-scenes/*.png

For example, during a Moon video after an M31 run, it prints:

    target:     Moon (moon)
    aim:        centred, shown by the camera
    programme:  lunar lucky imaging
    activity:   capturing
    scene:      moon_capture (priority 90, on air)
    image:      latest, newest picture 1 s old
    ignored:    status target M31: the telescope was aimed at Moon after it

## Focusing and polar alignment on air

The stream goes on air for these as it does for imaging, and shows each its
own way. What it shows comes from small files the two commands write as they
go, never from their log:

| File (under `cache/`) | Written by | What it holds |
|---|---|---|
| `focus_stream.json` | `focus.py --check` (`focus.Broadcast`); Ekos's runs (`--auto`, since 18 December 2026) write none | kind, stage, steps, every reading with the focuser's position, start, current, best and usual HFR, the fit, how it ended and why |
| `focus_star_start.png`, `focus_star_now.png` | the same | the brightest star in a small square, at the start and now |
| `polar_stream.json` | `polaralign.py` (`polaralign.tell`) | stage (measuring, adjust, complete, failed), picture n of 3, a recheck or not, every round tonight, the error now and the round before, the drift per axis, the drift limit, the advice |

Focusing by ear (`./ty focus` alone) and Ekos's runs write no stream file
and are not shown. `streamlook.focus_stream_state()` and
`polar_stream_state()` read them. The
stream is on air while a run is going (its process alive and its file
written in the last ten minutes), for 15 minutes after a polar measurement
that asks for an adjustment (a person turning the bolts: `polar_adjust`),
and for the ten-second card when either ends. Any activity line in
`activity.BROADCAST` keeps it on air too. Focus is shown first: polar
alignment needs it, and the two never run at once.

The activity lines name each stage (`activity.PHASES`): `focus_check`,
`focus_sweep`, `focus_walk`, `focus_find`, `focus_fit`, `focus_verify`,
`polar_measure`, `polar_recheck`, with `polar_adjust` from the polar file.
The between-targets checklist still counts every focus stage as "checking
focus" (`activity.step_of`).

Only what the code has is shown. The usual best is `focus.usual_best()`;
tonight's best is this run's and those in `cache/focus_runs.jsonl` from the
last twelve hours. The target is polaralign's: 10' on each axis (docs/calibration.md,
"Good enough"), and the drift shown is the most that error can cause. A rough
measurement is never shown as complete. The polar history starts again
when the last round is more than six hours old. The polar alignment's three
numbers (azimuth, altitude and the total) together hint at the latitude to
a few degrees, as the objects and times already do; nothing more is shown.

### The sound

While a focus run is on air, each new reading is heard as the focus aid's
own sound: a click and a tone, higher the sharper the stars (`focus.pitch`
of the usual best over the reading, so the top note is the usual best or
sharper), or two clicks for a reading with no stars. Between readings, and
for everything else, the sound is silence as before. The tones go to
ffmpeg as raw sound on a pipe of their own, written on their own thread and
paced by the clock, so the pictures never wait on them; a test sends both
through ffmpeg into a file and checks the sound is there. `[stream]
focus_tones = false` (the Settings screen: "Focus tones on the stream")
keeps the old silent track. It takes effect when the stream next starts.

## The broadcast's running order

What goes on air, in order through a night. Since 30 October 2026 no card
takes the place of what the telescope sees, with one exception (waiting for
cloud, below), and the stream stops at once when the night is over.

1. **Setup and calibration.** Focusing and polar alignment, each with its
   own look and its result card for ten seconds; polar alignment gives way
   as soon as the telescope goes on to a target.
2. **Science.** The imaging runs: a nova patrol's mosaic, a transit's light
   curve, a picture building up, and a candidate's follow-up without its
   place. The presenter's explainers (stacking, the search) run through it.
3. **Waiting for cloud.** The one card that is sent: what tonight hopes
   for and the setup steps, in place of a starless picture.

Three more cards are drawn by `./ty stream preview` and kept in the code,
but never sent: the night opens (a minute of the forecast, darkness, Moon
and plan from `agent.night()`, `OPEN_S`), between targets (the checklist of
what comes next), and the night's result (fields, frames kept, panels
searched, sharpest focus, polar alignment from first round to last, open
candidates; a figure not found is left out).

## YouTube and Twitch at once

    [stream]
    enabled = true
    service = ["youtube", "twitch"]     # or "youtube+twitch", which the Settings screen writes

    ./ty stream key youtube        YouTube's key, into ~/.config/telescopeyoke/stream-key-youtube
    ./ty stream key twitch         Twitch's, into stream-key-twitch (optional: see below)
    ./ty stream                    lists each destination and whether it has a key

Each service has its own key file, readable only by you. The plain
`stream-key` (`./ty stream key`) is the key when there is one service, as
before; with several it still counts as the Twitch key when
`stream-key-twitch` is missing, because it held the Twitch key first. It is
never taken as YouTube's.

The picture is encoded once and sent to both through ffmpeg's tee muxer,
each destination with `onfail=ignore`: if one service drops the stream, the
other stays on air, and the dropped one joins again at the watcher's next
start. A service with no key is left out with one line saying so, and the
stream goes to the rest. ffmpeg's own messages reach the log with every key
taken out (its errors print a failing address whole).

Two streams need twice the upload: about 10 Mbit/s at 1080p, and 4 more
with the 9:16 feed. Twitch's bandwidth test is therefore sent at every
stream's bitrate added up (`combined_rate`), so it passes only when the
upload carries them all; a shortfall later still falls behind, and the
sustained-trouble rule below takes both down to 720p together. The Twitch title, category, tags and chat
work as before whenever Twitch is among the destinations. The broadcasts the
stream opens start by themselves and have auto-stop off, so a pause
between steps does not end them; when the stream stops (the night over, or
nothing new for five minutes) it ends any broadcast still on air itself
(`youtube.end_broadcasts`). One left showing live is ended by hand with
`./ty stream youtube-end`, refused while a run is imaging.

**Only the telescope's own capture puts it on air.** A run counts as
imaging from the files the capture writes (its plan, the frame log), never
from what processing writes beside them later (`stacking.last_capture`): on
4 November 2026 a restack of NGC3310 and a search of an old Tabby session
put the stream back on air three times after the night was over.

**A destination that drops off comes back.** ffmpeg says when a tee
destination fails ("Slave muxer #1 failed ..., continuing with 1/2
slaves"); the other stays on air, and after a minute (`REJOIN_S`) the
stream starts again so the lost one rejoins, a few seconds off air for
both, at most six times an hour (`REJOINS_PER_HOUR`) so a service down for
good does not keep breaking the other. An ffmpeg that breaks off is closed,
killed if need be and waited for (`stream.ended`), never left behind.

**Settings take effect without a restart.** Every minute (`KEYS_LOOK_S`)
the watcher reads the services and keys again; if they have changed it
starts again on the new ones.

**YouTube's title and description** are set by the stream as Twitch's
are (`youtube.py`), once this laptop is signed in: the title as the
stream gives it (leading with what is observed, "Exoplanet transit LIVE:
timing TOI-2046 b crossing its star"), a description of tonight's plan
from the schedule, what the observation is for, the kit and hashtags, the
Science & Technology category, tags by mission, and the night's stack as
the thumbnail (refused, and said, until the channel is phone-verified).
Set again whenever the target, programme or the plan's next step changes.
Setting it up, once:

1. In Google Cloud (console.cloud.google.com), a project "TelescopeYoke"
   with the YouTube Data API v3 switched on.
2. An OAuth consent screen (External, the channel's owner as a test user)
   and an OAuth client of the kind "TVs and limited input devices"; its
   JSON downloaded.
3. `./ty stream youtube-login --client FILE`: it gives a code to enter at
   google.com/device, signed in as the channel's owner.

The client and the tokens are kept in `~/.config/telescopeyoke/youtube.json`
(readable only by the person). Until then, or whenever YouTube refuses,
nothing is sent and the broadcast keeps what it had; the stream never waits.

**Keep YouTube's "Dual stream" off** (Studio, Live, Stream settings). On 1
November 2026 it was on: YouTube took the stream ("Stream is healthy",
Excellent, Public) and held the broadcast at "Preparing stream" for
15 minutes, both previews spinning, never going live. Turning it off did
not start it by itself; the stream had to reconnect (the watcher's ffmpeg
stopped, and started again 30 s later), and the broadcast went live within
a minute. The address to watch is `youtube.com/@TelescopeYoke/live`, which
leads to the broadcast whenever the channel is live. A connection to
YouTube's ingest is not the stream being on air: check that address.

**The stream keeps YouTube live itself** (`YouTubeKeeper` in `stream.py`,
`youtube.diagnose`). From 90 s after the stream starts, it asks YouTube
every minute (on its own thread) what stands between the stream and
viewers, and does what that calls for:

| YouTube says | The keeper does |
|---|---|
| live | nothing |
| sign-in refused | sends a google.com/device code to Telegram (every 30 min until approved), then carries on |
| no broadcast open | opens one bound to the stream, then starts the stream again |
| a broadcast waits at "ready" (twice running) | starts the stream again: YouTube only starts a broadcast as a stream begins |
| no stream arriving (twice running) | starts the stream again |
| stuck at "Preparing stream" | tells the person: check Dual stream is off (only they can change it) |

A start again is a few seconds' gap, on Twitch too: at most one in four
minutes and four an hour. Anything still wrong after ten minutes goes to
Telegram once per cause, and YouTube coming back goes there too.
`./ty youtube status` gives the same verdict in one line. A healthy
encoder, or YouTube calling the stream healthy, is not viewers watching:
only a live broadcast is. Every failure from 21 October to 15 November
2026 is in `docs/youtube-stream-problems.md`.

**The sign-in lasts 7 days while the Google app is in "Testing"**
(project `telescopeyoke`, Google Auth Platform, Audience). Publishing it
needs a home page and privacy policy link on its Branding page.

The video is encoded by the laptop's own video hardware (Intel Quick Sync,
through VAAPI). At the start it runs Twitch's bandwidth test; it drops to
720p only on sustained trouble (a minute behind, dropped frames, or three
breaks in ten minutes), never on a blip.

### The voice

TelescopeYoke speaks now and then over the stream's sound (`broadcast/narrator.py`):
a sentence when something happens, never a running commentary. On a target
reached ("I've reached the Moon."), a GoTo setting off, a stage begun
("I'm lining up and combining the sharpest frames now."), a result, and a
decision ("The Moon has drifted 73 pixels in the picture, so I'm
re-centring it before the next burst. The same part of the Moon has to stay
inside the camera's fast region."). With nothing happening, at most every 6
min, the mission and its open question. Never two within 20 s; an event
that comes during those 20 s waits for them to end and is said then, if it
is still under a minute old (`FRESH_S`). A sentence given up on as stalled
is never heard late: only the newest sentence's speech is played.

Every sentence is a template in `stream-targets.toml` (`[voice]`) filled
with the measured state: first person, calm, plain about what is not known.
The speech is made by gTTS (as the house alerts are), on its own thread,
and mixed into the same sound as the focus tones; if it cannot be made (no
network), nothing is said and the pictures never wait, and a sentence
whose speech has not come back in a minute is given up so the next can be
said. `[stream] narration
= false` in config.toml turns it off; it takes effect when the stream next
starts.

## Clips of the big moments

Every moment of the night (a target reached, a stage begun, a result, a
decision, the stream going on air) is kept in `cache/events.jsonl` by the
director. While on air, ffmpeg also writes what it sends into a rolling
ten-minute buffer (`cache/stream-buffer/`, 10 s pieces, overwritten as it
goes). A minute after each moment, `broadcast/clips.py` joins the pieces from 20 s
before it to 60 s after into `clips/DATE-TIME-WORDS.mp4`, without encoding
again. Moments less than a minute apart share a clip, and the newest 40
clips are kept. A clip that cannot be cut is tried on three looks
(`clips.MOST_TRIES`), so a passing failure gets another go, then let go,
never tried at every look; the piece ffmpeg is still writing is never used.
The pieces are chosen by when ffmpeg finished writing each (2 s), with the
clip's minute either side as margin. They are material for highlights, Shorts and a
"previously" at the start of the next night. `[stream] clips = false`
turns it off.

## Editing the recording afterwards

While on air, what is on the picture is logged each time it changes
(`cache/stream-log.jsonl`, `broadcast/cutlist.py`). `./ty stream cuts` (or
`./ty stream cuts 2026-12-28`, the evening's date) reads it as a list for
editing: the security camera with someone at the telescope, or the
telescope moving, at 1x; the conversation, focusing and polar alignment at
4x; quiet imaging at 8x, and faster the longer it goes on (`speeds`: 8x up to
5 minutes, 16x for 10, 32x for 20, 48x for 30, 64x beyond that); waiting for cloud, a setup card with nobody talking
or there, and any time the stream froze, was off or was not reaching YouTube,
cut. A cut at the start or the end is a trim. One of two minutes or more in the
middle has a card for six seconds saying what happened and when ("Cloud watch
was on between 22:49 and 00:05. The skies cleared again at 23:27."), from the
log and the alerts sent, never guessed. A stream with under two minutes of
anything but quiet imaging is said to be not worth putting up. The log holds what
was seen, not the speeds, so the rules (`treatment`, `SPEEDS`, `QUIET_SPEEDS`) can change
afterwards. What should not have been shown is cut out whole, never blurred:
the log keeps the words on the screen, so anything the conversation's filter
stops now is cut by itself, until it had scrolled off; `--without "WORDS"`
cuts any other words, and `--remove 22:31:10-22:33:00` anything else, a
picture included. The clock on the picture is what lines the list up with
YouTube's recording. Nothing is edited or uploaded by it. Kept from the
first stream after 27 December 2026; not yet used on a real one.

Words can be changed instead of cut: `./ty stream overwrite RECORDING "a
name" --with "someone"` (`broadcast/overwrite.py`; without `--with`, they are
taken out). The stream drew the line itself, so it is drawn again without the
words and laid over the old one in every frame that has it, large or in the
side panel: no blur, and nothing shows. The patches are kept in
`RECORDING.patches/` and go on as it is edited; the recording is not changed.
Tried on the stream of 26 December 2026: a username, found in all three
places it was drawn. It looks through the whole recording, about a minute and
a half for three hours. Only the conversation can be changed so, not a
picture or a title.

`./ty stream edit PLAN.json` (`broadcast/recut.py`, whose first lines say what the
plan holds) makes the video: every stretch at its speed, a badge by the clock
saying it, the cards, and the ticker of streams before 27 December 2026 covered. A night that YouTube has in several videos is
joined into one, by a plan that lists theirs.

The finished edit goes up with `./ty youtube upload FILE --details FILE.json`
(title, description, tags, thumbnail), private, and is looked at there before
`./ty youtube privacy ID public`. The full stream is then put away with
`./ty youtube privacy ID private`: hidden, but its views and link are kept, and
it can be shown again. Nothing here deletes a video. Both change the channel, so
they are the owner's word each time.

## A film of a test, with the conversation

Tests of the pieces for KStars and INDI are filmed and put up as edited videos, not streamed (the owner, 27 December 2026).

1. Before the test, the recorder: `./ty bg film --kind service -- ./ty seccam record NAME` (`./ty seccam lights unlock` first). It will not
   start without the camera's sound, keeps the laptop's own sound beside it, films by night vision (the owner finds the spotlight washed
   out) and takes the best picture the Wi-Fi carries. A test with a command of its own (`./ty hometest --film NAME`) does all of this itself.
   Never an ffmpeg of one's own: on 27 December 2026 one was told to leave the sound out.
2. Afterwards `./ty stream film PLAN.json` (`broadcast/filmtalk.py`, whose first lines say what the plan holds). The time at the film's first
   frame is read off the camera's own clock, and everything else goes by the clock: what was said, what the laptop said aloud, the results.
3. The owner talks to the session, and it can be busy: their words are a subtitle of their own at the moment they were sent.
4. Each thing is on the picture once (the owner, 28 December 2026: "the same information is on the screen 3 times"). Where the laptop says
   it, the subtitle is it: no `session`, `log` or `results` in the plan, and the film has the whole width.
5. Waiting is cut. A failure and how it was put right stay in, on a card. The first and last cards name the exact build tested, and the last says
   what is not tested yet. A sound made again afterwards is said to be so.
6. The film as it was taken is kept. The video is put up only on the owner's word, as above. Its address, title and description go in
   [youtube-videos.md](youtube-videos.md).

## The phones' picture (9:16)

`./ty stream frame --vertical` draws the 9:16 picture as
`cache/stream-vertical.jpg`, and `./ty stream scenes` draws each scene that
way too (`NAME-vertical.png`). It is simpler than the main picture: the
camera's picture large, the target, the mission, where it has got, its
open question and the live marker, with no figures or panel.

YouTube's vertical live shows it in the Shorts feed. Once its stream key is
kept (`./ty stream key youtube-vertical`, from YouTube Studio's vertical
live stream), `stream.py watch` sends it alongside the main feed whenever
that is on air. It has its own ffmpeg and its own drawing thread, so it
never holds up the main feed, and it stops with it. If it breaks off, the
main feed carries on and the 9:16 one is started again a minute later.
Its ffmpeg's errors reach the log marked "9:16 feed:", with the key taken
out.

## The chat

`broadcast/streamchat.py` answers a few commands in the Twitch chat, from the same
curated words and measured figures, at most one reply every 3 s and each
command once in 30 s:

    !what  !target  !next  !focus  !polar  !telescope  !camera  !nova  !transit  !help
    !why  !progress  !result  !moon  !candidate  !vote TOPIC

`!focus` says what the focus run is doing (its stage, position, current and
best HFR against the start and the usual best) or how tonight's last one
ended; `!polar` how far tonight's polar alignment has got (picture n of 3,
waiting for an adjustment, the error now, the rounds and where it began, and
the target it aims for). Both read the same files as the picture.

The mission's commands and `!vote` are described in docs/stream-look.md
("Chat"). Viewers can ask the observatory what it is doing and choose what
it explains next; nothing they type can move or change anything, and a
vote for a target is only passed on to the person. It needs the chat permissions, so `./ty stream
twitch-login` must have been run since they were added (20 October 2026).

## When something goes wrong

- It shows the wrong target or the wrong picture: `./ty stream director`
  says what it decided and what it left out and why, and `./ty stream
  frame --director` draws it. A wrong target is usually a GoTo made outside
  the project's commands: `./ty stream director --clear`, or a GoTo through
  `./ty mount goto`, puts it right.
- The picture freezes: the watcher logs a drawing error once and carries
  on; `./ty jobs stream --tail 20` shows it. Restart it after changing
  `stream-targets.toml`'s layout (on 20 October old code met new words and
  froze the picture for nine minutes).
- The stream key or the Twitch sign-in lapses: it says so once, and keeps
  imaging. Neither is ever written to a log.
