# Spec: SkyCam, the camera that says when the sky is clearing

[All docs](README.md) · [Weather](weather.md) · [Compared with other software](development/skycam-comparison.md) · [AI-operated night](ai-operated-night.md)

Status: written 28 December 2026. Phases 1 to 4 were built that evening and tested on kept looks and made-up skies; **none has been proven on a night** ("Order of work" says what each still owes). Phase 5 is not built. The pieces for Ekos are written and pass on simulators.

**Parked since 30 December 2026 until the security camera is back from repair: [the handover](development/skycam-handover.md)** says how to take it up again, and what needs no camera.

## Purpose

A clear spell here may last twenty minutes, and the first five go on noticing it and getting ready. The forecasts say when to expect one. SkyCam says it is
happening now, and the observatory decides what to do about it.

1. **Readiness**: see the sky clearing, with the telescope idle, bagged or indoors too, and set off what the person has chosen.
2. **Monitoring**: keep saying what the sky is doing through the night.
3. **Diagnosis**: a second pair of eyes when the pictures go bad: the sky, or the kit?
4. **Recovery**: say when it is worth resuming after cloud.

Stacking stills, matching stars and the map of directions serve those four. Not part of it: any drawing of cloud in KStars; cloud written into KStars's
horizon, which is for things that stay put and is saved to its database; forecasting, which the satellite and radar do; and rain safety, which a camera cannot judge.

## Today, and what is missing

| Job | Before it was built | What was missing |
|---|---|---|
| Readiness | `skycam.py watch` calls `alert.cleared`: lights, Telegram and the phone's alarm, once a clear spell, when the kit is bagged or a room was asked for | Nothing gets the kit itself ready. It acts only on `clear`, never on `clearing` |
| Monitoring | A look every 5 minutes by default. With the map, about 35 s of stills; without it, a star count from two bursts 90 s apart, nearly 3 minutes | Looks a minute apart. On 20 December the view went from clear to cloud between two looks 5 minutes apart |
| One answer | Each look, by map or count, gives one answer and its event in `cache/skycam-answers.jsonl`, which the schedule reads (phase 1; before it, the schedule could not hear a star count) | Its use while waiting and getting ready |
| Diagnosis | `diagnose.py` looks through the camera. `refocus.py` calls fewer than 60% of the starting stars cloud, by the telescope's own frames | Refocusing does not ask the camera |
| Recovery | After cloud, the schedule queues `skywatch.py`, which waits for stars in the telescope's own camera, then the target again | The camera's word is not used, and nothing is made ready while waiting |

## What SkyCam says

It reports the sky and never commands equipment. One record, whichever way the look was made (`schemas/skycam.schema.json`):

- **State**: `clear`, `patchy`, `cloud` or `unknown`.
- **Event**, when it changes: `clearing`, `clear`, `clouding over`, `obscured`, `unknown`.
- **When**: the time of the look, and since when the state has held.
- **How sure**: stars seen out of stars judged, or the count, and which method. No invented percentage.
- **Where**: which saved view it looked through; with the map, each star's direction (`cache/skycam.jsonl`), so a target can be asked about.

Rules:

- `clearing` is the first look that is better than cloud. It may start only what is cheap and easily undone.
- `clear` calls people and starts observing. The call goes on the first clear look, as now; whether two looks would save more false calls than the minute costs is measured in phase 1.
- `clearing` out of `unknown` is not claimed: nothing is known to have changed.
- Three looks missed in a row, too few stars, or the Sun less than 8° down is `unknown`. Unknown is never clear, and never cloud.
- A direction outside the view is `unknown`, whatever the rest of the sky is doing.

## What the observatory does with it

The message and the cooling are settings (`[skycam]` in `config.toml`, or the application's Settings), off until chosen; the lights and alarm are `skycam watch --call ROOM`. Every one goes through the command that does it now, with that command's own checks.

| Event | Actions a person can choose |
|---|---|
| `clearing` | Message the phone; start cooling the camera, by its usual ramp, if the kit is recorded outside and uncovered and a schedule is running with work left |
| `clear` | Flash the lights, sound the phone's alarm; the schedule's wait for stars looks every 10 s instead of every minute for three minutes, so it goes on sooner; the telescope's own stars still decide. The same on `clearing` |
| `clouding over` | Note it beside the run |
| `obscured` | Keep taking frames or wait, as the run was told. **Never park, home or warm the camera for cloud** |
| `unknown` | Nothing: the other evidence is used, as if there were no camera |

The cooling is an example for other people's rigs. On the owner's it stays off: the camera is cooled at the start of the night and warmed at the end (28 December 2026).

The motion lock, limits, dry runs and the rain watch stand as they are. A clear sky permits no move that they refuse. A roof, on a rig that has one, needs its own rain sensor
and interlocks; SkyCam may only say that the sky is clear.

## Three cameras, each with its own question

| Camera | What it answers | Where it is now |
|---|---|---|
| Security camera, optional | Is the sky becoming usable? Works with the telescope idle or indoors | `skycam.py` |
| Main camera | Is this target usable? Stars along the telescope's own line of sight | `skywatch.py` while waiting (8 stars in two frames running), `shoot.py` during a run |
| Guide camera | Can it be followed? | The guider's own reports; `skywatch.py --guide-check` while waiting |

`skywatch.py` stays as it is, and SkyCam copies none of it. The schedule weighs the answers. None of the three is required: without a security camera, the other two do what they do today.

How much proof is needed depends on what is decided:

- **Getting ready** can go on a star count alone. A false start costs a message or some cooling.
- **Resuming** needs the main camera's stars, whatever the security camera says.
- **Blaming cloud for a failure** needs more, since a wrong answer hides a fault and calls nobody. The map's word stands. A star count is of one view with no directions, so it is taken only
  where the satellite does not call the sky clear.

## The sky or the kit?

The camera is asked in three places: before a run refocuses (held up to 20 minutes while the map has cloud over the target, since a focus into cloud fails and stops the run); when a step of the schedule
fails, whatever failed in it; and by `./ty diagnose`, which is run before asking for hands.

| The telescope | The camera, towards the target | Look first at |
|---|---|---|
| Fewer or dimmer stars | Fewer or dimmer too | Cloud or haze: wait, and leave focus and guiding alone |
| Fewer or dimmer stars | Clear | Dew, focus, pointing |
| Wider stars, as many | Clear | Focus, or the seeing, which this camera cannot measure |
| Long stars | Clear | Tracking, guiding, wind |
| Main camera poor, guide star good | Clear | Main camera, its filter or focus |
| Main camera good, guide star lost | Clear | The guide camera, its focus or the guider |
| No stars | Clear | Camera, focus, pointing, something in the way |
| Anything | Unknown, or the target out of view | The telescope's own evidence, as now |

These say where to look first; they are not verdicts. "Towards the target" needs the map. With only a star count the whole view's word is weak evidence, and it never overrules the telescope's frames.

## A look a minute

- **With the map**: 35 s of stills leaves about 25 s to work it out.
- **By count**: each burst is compared with the one two minutes back, instead of a fresh pair every time. That keeps the spacing the count was first proven with, at one burst a look.
- **The cost**: the same camera watches the telescope and feeds the stream, and it cannot do that while it looks at the sky. The watch does not start while the stream
  shows the telescope through it, and stopping it (`./ty jobs --stop skycam`) turns the camera back; its last answer then lapses to nothing within five minutes.

## Other cameras

The engine needs grey pictures and their times. Tied to the Reolink in `skycam.py`: the picture turned upside down (`capture`), the steering (`OnTheSky`), the range of lens lengths
(`find_pointing`), the brightness curve (`clear_signal`), the label's place (`picture`), and one set of file names. Each becomes a property of the camera; a fixed camera skips the steering.

The laptop's webcam is first; the owner has offered to point it up (28 December). Its longest exposure is 0.8 s, so `./ty skycam webcam` first asks whether it sees stars at all: two bursts under a clear dark sky, and what moved between them. It shares a USB controller with the
guide camera, so that burst waits until guiding is idle.

## Order of work

Each phase is used only once it is proven. The cracked lens and the short record limit what may be claimed, not what may be built.

1. **One answer, replayed. Built 28 December 2026.** One record for both methods, the events, and the schedule reading it. The 190 looks kept from 20 to 28 December gave 27 events, none said twice
   running. Only 20 December has the telescope's stars beside a clearing: the camera said `clearing` at 19:43, as the telescope went from 6 stars (19:41) to 25 (19:42). It missed a
   gap of about a minute at 20:15. That is too little to count false calls or minutes gained: **owed**, from nights with both cameras watching, and so is a night with the schedule using it.
   **Every look kept, 20 to 29 December, against the telescope's own stars within two minutes** (30 December; 344 looks, 57 with the telescope looking as well): of 52 looks that said cloud, the telescope had no stars in 49, too few to
   say in 2, and stars in 1 (20 December, 19:23, the known gap seen in another part of the sky). Only 2 looks that said clear had the telescope beside them, both with stars. So its word for cloud holds up; **its word for clear is
   as good as untested**, which is what matters for calling people out.
   **Would a second look before a change help?** (AI Weather's rule, below.) Of 36 changes, 7 were undone at the next look, 2 to 6 minutes on; of the 9 that became `clear`, 3 were. The telescope was not looking at any of those times,
   so whether they were false calls or short gaps is not known. A second look about 20 seconds later is worth building for the new camera, on the change to `clear` only, and measuring with the telescope watching. Not built.
2. **A look a minute. Built.** Owed: a night's watch, for the time between looks and those missed.
3. **Readiness. Built**, tested on made-up events with nothing real switched on. Owed: one real clearing: the time from the first stars to the first good frame, against a night without it.
4. **Diagnosis and recovery. Built.** Owed: replaying runs that cloud spoiled and runs that lost
   focus: no real focus loss may be put down to cloud. All but the quicker wait needs the map calibrated again through the cracked lens.
5. **Another camera**, from the webcam's trial. Under cloud on 28 December at 22:50 it ran as meant: stills of 0.8 s at 640 by 480, open sky in view, no stars, and a level of only 2 in 255,
   so faint stars may be lost to rounding. Owed: the same under a clear sky.
   Tried again under a patchy sky from 23:07 to 23:21: no stars in either two-burst look, nor in ten minutes of stills added along every path stars could take (real order and shuffled order gave the same number of
   bright points). It has no gain control, and more brightness, gamma or contrast showed no more. A third run at 23:46, as the
   security camera counted 11 stars, had none either. That settles nothing: the two cameras look at different parts of the sky, so a gap over one can be cloud over the other. Judged on its
   own pictures only, it shot on from 23:57 to 01:17: in 31 stretches the search found 5,372 bright points, and 5,443 with the same pictures in shuffled order, so no stars. The open sky comes out as one flat level,
   2 of 255, and light too faint to lift it to the next is not recorded at all. **Left there** (the owner, 29 December): the laptop stands with the telescope and cannot be turned to a better part of the sky.
6. **The same for KStars/Ekos and INDI.** Written now, beside the rest, on recorded pictures, simulators and our own kit. Only *offering* it waits: for the owner to have used it, and for their go.

## The pieces for Ekos

Each is a change of its own that is useful alone, off by default, and written to KStars's rules from its first line ([the list](development/offering-to-kstars.md)). They are made in a copy apart from the live
KStars and from the other pieces (`/mnt/storage/kstars-dev/sky`).

1. **A refocus waits while the stars are gone** (branch `refocus-wait-for-stars`; written 28 December 2026, its tests and what is owed: [ekos-sky-test.md](development/ekos-sky-test.md), A4 to A6 and S9). Ekos starts an autofocus that is due whatever the sky does, and one that fails aborts the capture. It
   counts the stars in each picture already and uses them for nothing. With this, a refocus waits while a light frame has fewer than half the stars usual for the same target, filter and exposure, and goes with
   the first frame that has them back, or after 20 minutes without them: frames badly out of focus lose their stars too. A refocus the user asks for never waits. The usual number is the
   best the last hour did (the median of three frames running), so cloud that thickens bit by bit does not become the usual sky; the first version followed it down. On our own kept runs (12,166 frames) that
   finds 1,544 frames without their stars, 12.7%, in 259 spells, 117 of them one frame long; the first version found 840 of these. Of the ones it missed, M33 on 16 October (130 frames) had 16% of its starlight
   left: cloud. Not all are: on Qatar-5 (441 frames, 10 to 21 stars left) the starlight was still 63 to 71%. **These are flagged frames, not a measure of how well cloud is told**, and our own count stops at 300,
   where half of the frames stood. Ekos's own count decides:

   **The threshold on Ekos's own count** (29 December, `24e05be8f`): its star search on 852 kept frames of six runs, against each frame's starlight (the mean brightness of its stars beside the best of the hour;
   under 40% is taken as cloud, over 75% as clear, 237 between are left out, and so are frames the rule had no word on yet).

   | Wait below | Cloud found (of 189) | Clear flagged (of 375) |
   |---|---|---|
   | 30% | 100 (53%) | 16 (4%) |
   | **50%, the default** | **169 (89%)** | **38 (10%)** |
   | 70% | 188 (99%) | 94 (25%) |

   32 of the 38 are Qatar-5, where Ekos counts only about 25 stars in a clear frame; without it 6 of 213 (3%). These are for Ekos's own default, which counts in the middle quarter of the picture. Counting in the
   whole picture is worse at half, 144 of 204 found, as that count stops at 250 and so hides the first losses. The starlight is from our own measurement of the same frames, so this is a check of the
   threshold, not of the sky: that is S9.
2. **Capture that waits for the stars**: a light frame that lost its stars does not count towards the job, so the job goes on until it has the good frames it was asked for. What the source (`34915ba`) says it has to
   deal with: a frame is counted before its stars are (`updateCompletedCaptureCountersAction`, then `updateImageMetadataAction`), and the scheduler counts the files on the disk, so a clouded frame that is
   kept needs a place or a name the scheduler does not count. It must also end: with a limit, after which the job goes on as today.
   **Written and passed on the simulators**, 29 December (branch `capture-needs-stars`, `12efe8b8a`, on top of the first piece, whose star count it uses): the stars are counted before the frame is saved; a frame
   below the same half is kept in a folder `without_stars` beside the others, and does not count for the job or for the scheduler; after 2 hours without stars frames count again. Off by default, and without effect
   with fast exposure, where the driver has been told the number of frames. Its test in Ekos's windows found that KStars makes an empty file to try a name, which the scheduler would have counted; the folder is
   now chosen before that. Both options on together pass too, and so does a job of 8 frames run by the scheduler. These found two faults, put right in the first piece (`3f4b194e5`): after its limit the refocus wait
   forgot the usual number of stars, so clouds that stayed would have counted as clear; and another field under the same target name, or none, was judged by the field before, so its clear frames were refused. The
   count starts afresh now when a frame points more than 0.1 degrees from the one before. Not tried: a real sky.
3. **An outside camera's word**: a reading that says clearing, clear or clouded, which can prepare a scheduler that is idle or waiting. Ekos's scheduler already waits out bad weather and resumes when it is good
   (KStars 07a1f4a), but through a shutdown that parks the mount. What it cannot do is prepare before the weather is good, and wait for cloud without parking.
   **Read in the source on 29 December (`34915ba`), not tried**: only an *alert* shuts down and parks. On a *warning* a running job goes on, and one that is due is not started (`shouldSchedulerSleep`, where the
   shutdown it calls does nothing short of an alert). So cloud given as a warning may already wait without parking, with the second piece repeating the frames the cloud took, and nothing new to write. KStars had no
   test of a warning, so one was written (branch `weather-warning-test`, `1899cf153`). **It passed the same day, on the simulators**: with the weather a warning the Scheduler started nothing for a minute; once it was
   good it brought the observatory up and captured, with the mount not parked; a second warning, for 20 seconds, did not stop the job. So nothing is written for this in KStars now. **A job that falls due in cloud later
   in the night** waits as well (the same test, at `69631171a`): the first job finished during a warning, the second was not started for a minute, the mount stayed unparked, and it captured once the weather was good.
   **INDI's Weather Watcher can give our cloud as a warning that is never an alert**, tried on the driver itself with a file of ours, without Ekos: a line `clouds=N`, N from 0 to 100, with `WEATHER_CLOUDS` critical,
   its range 10 to 100 and its warning part 100%. Below 10 is good, 10 to 100 a warning; above 100 is good again, as its test for cloud is reversed, so nothing above 100 may be written. **It does not know an old
   reading**: with the file gone or empty the last state stands, good included. No writer can cover its own death, so that is the driver's to know (piece 4).
   **Our camera writes the file** (`cache/skycam-weather.txt`, whole at each look, its own time the look's): `clouds=` 0 clear, 50 patchy, 100 cloud, and `unknown=` 0 or 1. Unknown is told as unknown, never as cloud:
   `clouds=-1`, no measurement, and a second critical value (the driver's forecast one, its keyword `unknown`, range 0 to 2, warning part 75%) that gives a warning of its own. Tried on INDI's driver as it is, all four
   states. It holds a job as a warning does, because **Ekos starts jobs when the weather is idle**: only a warning or an alert holds them, so an unknown given as idle would be taken for good.
   **The three together, on the simulators, 30 December** (branch `weather-watcher-try`, with piece 4's driver, our own writer making the file every second, a maximum age of 15 seconds): with `cloud` the first of two jobs waited; on
   `clear` it started; the writer was then stopped with `clear` in its file, and the weather became a warning within a minute, the running job went on to its end and the second waited; the writer came back with `unknown`, as with the
   camera unplugged, and it still waited; on `clear` it started. The mount was never parked. Each wait was watched for a minute.
   What is left of the piece: a real night; and Ekos says the weather is a warning but not that a job waits for it. "Clearing", to prepare early, has no place there and is worth little here, as the camera is cold all night.

4. **A maximum age for a weather reading**, in INDI's Weather Watcher (not KStars). As it is, a reading that stopped coming keeps its last state for ever, good included, whoever writes the file. A new option, off by default:
   with it, a source that cannot be read, lacks a critical value, or was last changed too long ago (the file's own time, or a web page's `Last-Modified`) is a warning, said in the log, until there is a good reading.
   Never an alert, so it parks nothing; an alert already there stays. With it on, the driver does not connect without a reading, as it would then have no state at all and Ekos would take that for good.
   **Written and tried on 29 December** (branch `weather-watcher-max-age`, `a7c7295`, version 2.4 on their master `a08ee54`): seven tests of its own, and with our camera's file, a writer that stopped on `clear` became a
   warning within the age set and good again when it came back, from a file and from a web page. With Ekos on the simulators on the 30th (piece 3). Not with a weather station. For our camera an age of three looks suits, as its answers last that long.

**What NINA's plugins do** (its list of 126, 30 December 2026; the four about cloud read in their source, none run, as NINA is for Windows). The needs are the same, so these are precedents to name when a piece is offered, not claims of novelty:

| Plugin | What it does | Beside ours |
|---|---|---|
| [Star Sentinel](https://github.com/michelegz/nina.plugin.starsentinel) | Stops a sequence after 10 light frames running under 20% of the usual stars (80th percentile, same filter, exposure and field) | Piece 1's star rule; it ends the loop, and does not hold a refocus |
| [QualitySessionMeter](https://github.com/astropuzzo/QualitySessionMeter), [Target Scheduler](https://tcpalmer.github.io/nina-scheduler/post-acquisition/image-grader.html) | Judge each light frame, stars included; a rejected one does not count, so it is taken again | Piece 2 |
| [AI Weather](https://github.com/michelebergo/nina.plugin.aiweather) | A network or all-sky camera's picture judged by an AI model, or offline by brightness and colour; safe or unsafe | Piece 3, and piece 4: an answer older than three checks (at least 10 minutes) is unsafe. Unknown is unsafe too |
| [Clear-O-Meter](https://github.com/palmito9/Nina.ClearOMeter) | Waits and loops on a weather station's sky temperature or cloud figure, and on a forecast | Needs a cloud sensor |

Two of AI Weather's rules came from real false alarms and are worth trying on our kept looks: a change of state needs a second look about 20 seconds later; and the guide star, still at 70% or more of its brightness of the last ten minutes, overrules a camera that says cloud.

INDI's Weather Watcher already reads a cloud figure from a file or the web, so the plain state may need no new driver. It has no place for an event or a direction: that is a question for INDI's developers.
On this rig Ekos's weather control stays off, because it can park on an alert ([Roadmap](roadmap.md)). Nothing is offered or sent without the owner's go, and trials run on simulators, sealed from the live
observatory, its settings, its display and its D-Bus, with crash reports off.
