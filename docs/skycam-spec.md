# Spec: SkyCam, the camera that says when the sky is clearing

[All docs](README.md) · [Weather](weather.md) · [Compared with other software](development/skycam-comparison.md) · [AI-operated night](ai-operated-night.md)

Status: written 28 December 2026. **Nothing here is built** beyond the "today" column below. Building waits for the owner's go.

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

| Job | Today | Missing |
|---|---|---|
| Readiness | `skycam.py watch` calls `alert.cleared`: lights, Telegram and the phone's alarm, once a clear spell, when the kit is bagged or a room was asked for | Nothing gets the kit itself ready. It acts only on `clear`, never on `clearing` |
| Monitoring | A look every 5 minutes by default. With the map, about 35 s of stills; without it, a star count from two bursts 90 s apart, nearly 3 minutes | Looks a minute apart. On 20 December the view went from clear to cloud between two looks 5 minutes apart |
| One answer | The map's looks go to `cache/skycam.jsonl`, the star count's to `cache/skycam-plain.json` | The schedule reads only the first, so while the map is uncalibrated, as now, **it cannot hear the camera at all** |
| Diagnosis | `diagnose.py` looks through the camera. `refocus.py` calls fewer than 60% of the starting stars cloud, by the telescope's own frames | Refocusing does not ask the camera |
| Recovery | After cloud, the schedule queues `skywatch.py`, which waits for stars in the telescope's own camera, then the target again | The camera's word is not used, and nothing is made ready while waiting |

## What SkyCam says

It reports the sky and never commands equipment. One record, whichever way the look was made, with a schema in `schemas/`:

- **State**: `clear`, `patchy`, `cloud` or `unknown`.
- **Event**, when it changes: `clearing`, `clear`, `clouding over`, `obscured`, `unknown`.
- **When**: the time of the look, and since when the state has held.
- **How sure**: stars seen out of stars judged, or the count, and which method. No invented percentage.
- **Where**: the bearings and heights in view; with the map, each star's direction, so a target can be asked about.

Rules:

- `clearing` is the first look that is better than cloud. It may start only what is cheap and easily undone.
- `clear` calls people and starts observing. The call goes on the first clear look, as now; whether two looks would save more false calls than the minute costs is measured in phase 1.
- Three looks missed in a row, too few stars, or the Sun less than 8° down is `unknown`. Unknown is never clear, and never cloud.
- A direction outside the view is `unknown`, whatever the rest of the sky is doing.

## What the observatory does with it

Each action is a setting, off for a new install. Every one goes through the command that does it now, with that command's own checks.

| Event | Actions a person can choose |
|---|---|
| `clearing` | Message the phone; start cooling the camera, by its usual ramp, if the kit is recorded outside and the schedule has work queued |
| `clear` | Flash the lights, sound the phone's alarm; let the schedule go on to its next step |
| `clouding over` | Note it beside the run |
| `obscured` | Keep taking frames or wait, as the run was told. **Never park, home or warm the camera for cloud** |
| `unknown` | Nothing: the other evidence is used, as if there were no camera |

The motion lock, limits, dry runs and the rain watch stand as they are. A clear sky permits no move that they refuse. A roof, on a rig that has one, needs its own rain sensor
and interlocks; SkyCam may only say that the sky is clear.

## The sky or the kit?

The camera is asked before a run refocuses, calls guiding faulty, tries a failed plate solve again or asks for hands.

| The telescope | The camera, towards the target | Look first at |
|---|---|---|
| Fewer or dimmer stars | Fewer or dimmer too | Cloud or haze: wait, and leave focus and guiding alone |
| Fewer or dimmer stars | Clear | Dew, focus, pointing |
| Wider stars, as many | Clear | Focus, or the seeing, which this camera cannot measure |
| Long stars | Clear | Tracking, guiding, wind |
| No stars | Clear | Camera, focus, pointing, something in the way |
| Anything | Unknown, or the target out of view | The telescope's own evidence, as now |

These say where to look first; they are not verdicts. "Towards the target" needs the map. With only a star count the whole view's word is weak evidence, and it never overrules the telescope's frames.

## A look a minute

- **With the map**: 35 s of stills leaves about 25 s to work it out.
- **By count**: compare each burst with the one before it, instead of taking a fresh pair every time. The bursts would be about 60 s apart, not 90, which has to be shown to be enough.
- **The cost**: the same camera watches the telescope and feeds the stream, and it cannot look at the sky while it does. The watch gives it up when asked (`diagnose`, the stream)
  and says `unknown` until it has it back.

## Other cameras

The engine needs grey pictures and their times. Tied to the Reolink in `skycam.py`: the picture turned upside down (`capture`), the steering (`OnTheSky`), the range of lens lengths
(`find_pointing`), the brightness curve (`clear_signal`), the label's place (`picture`), and one set of file names. Each becomes a property of the camera; a fixed camera skips the steering.

The laptop's webcam is first. Its longest exposure is 0.8 s, so one burst under a clear dark sky, looked at offline, comes before any code for it. It shares a USB controller with the
guide camera, so that burst waits until guiding is idle.

## Order of work

Each phase is used only once it is proven. The cracked lens and the short record limit what may be claimed, not what may be built.

1. **One answer, replayed.** One record for both methods, the events, and the schedule reading it. Proven on the kept looks of 20 and 26-27 December: every change of sky gives one event, none
   repeats, and stale or missing looks give `unknown`. Clearings caught, false ones and minutes gained are counted against the telescope's frames and `skywatch.py`.
2. **A look a minute.** Proven by a night's watch: the time between looks, those missed, and the count at 60 s against 90 s on the same bursts.
3. **Readiness.** The settings and actions above. Proven first in the demo with a pretend sky, then on one real clearing: the time from the first stars to the first good frame, against a night without it.
4. **Diagnosis and recovery.** Refocusing, guiding and solving ask the camera; the wait after cloud uses it beside the telescope's own stars. Proven by replaying runs that cloud spoiled and runs that lost
   focus: no real focus loss may be put down to cloud. Needs the map calibrated again through the cracked lens.
5. **Another camera**, from the webcam's one burst.
6. **Offering it to KStars/Ekos and INDI**, once 3 has worked on real nights.

## What could be offered upstream

**A sky-clearing trigger for Ekos**: an event that starts the preparation the astronomer chose. From its source (KStars 07a1f4a), Ekos's scheduler already waits out bad weather and resumes when it is
good. What to establish first is whether it can prepare on `clearing`, before the weather is good, and from idle; only what is missing is proposed.

INDI's Weather Watcher already reads a cloud figure from a file or the web, so the plain state may need no new driver. It has no place for an event or a direction: that is a question for INDI's developers.
On this rig Ekos's weather control stays off, because it can park on an alert ([Roadmap](roadmap.md)). Nothing is offered or sent without the owner's go, and trials run on simulators, sealed from the live
observatory and its settings.
