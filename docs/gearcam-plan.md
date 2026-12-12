# Plan: filming the Dec drive with the security camera during lash tests

Status: proposal for review (12 December 2026). Nothing here is built yet.
Context: `docs/dec-investigation.md` ("Current state", "Next"). The owner's
idea (12 December 2026): use the new camera's pan, tilt, zoom, audio and
lighting to film the Dec gears while the main camera measures the alarm LED.

## Why

The lost motion is now 287-313" (mean 299", full run, 11 December). The
main camera on the LED measures what the tube does. It cannot say *where*
in the train the motion is lost. The questions still open in the
investigation are mechanical and visible:

- which part stops turning first on a reversal, and which starts last
  (pinion, upper brass gear, lower brass gear, worm, wheel);
- whether the worm slides along its axis (end float) before it turns the wheel;
- whether the worm block or its carrier rocks under load;
- the two brass gears' share (85-95" unloaded on 4 December: close to a
  third of 299");
- the catch-then-let-go seen at both ends of the push screw's range
  (02:42 and 03:35, 11 December): binding or the block giving way;
- wheel eccentricity (every run so far is at nearly one wheel position).

So far that evidence came from a phone video against motor orders
(`docs/nights/2026-12-07/dec-orders-vs-gears.md`), done once, unloaded,
by hand. A fixed camera with saved positions can repeat it every run,
under load, at night, synchronised.

## The camera (measured 12 December 2026)

Reolink E1 Outdoor, firmware v3.1.0.4366, 192.168.1.232 on the house
network. RTSP main stream h264 2560x1920 with AAC audio; HTTPS API.
Tested from the laptop: pan, tilt, zoom (position 2-22 seen, autofocus
follows), spotlight on and off, still pictures. Found: timed moves do not
return to the same place (2 s out and back missed; zoom came back 2, not
4), so framing must use the camera's saved presets, not timed moves; the
spotlight's first "off" did not take, so every light change is read back.
Close-focus distance and infrared range on small parts: unknown.

## Equipment and placement (the owner's hands)

- The camera on a stand that does **not** move with the mount (a tripod
  leg clamp or a separate stand), so the gears move in the picture and the
  housing is the fixed reference. Close enough that zoom gives the gear
  teeth several pixels each.
- Printed markers on each part to follow (the owner's idea, 12 December
  2026): `docs/gear-markers.pdf`, A4 at 100%, with a 100 mm bar to
  check the print scale. ArUco markers (OpenCV's DICT_4X4_50, ids 0-36, 6 to
  20 mm) on each gear face, the worm's end, the block and one on the
  housing as the fixed zero; OpenCV's own detector gives each marker's
  angle and position in every frame, so no tracking code of our own.
  Angle rings (20, 30, 40 mm, ticks every 5°) for reading by eye. Stuck
  flat on clean faces, clear of the teeth; the biggest that fits each part.
- The Dec motor cover off for the gear tests (it was off for the 4 December
  video). Whether it can stay off at night (dew, light) is the owner's call.

## Software (one new project command, written before first use)

`gearcam.py`, reporting through `activity.job`, every file under
`config.DATA` (`frames/gearcam/DATE/`), the login from `.env` (`REOLINK_*`):

- `gearcam.py preset save NAME` / `goto NAME` / `list`: the camera's own
  presets, one per view (below). After a `goto`, a still is kept and
  compared with the reference still for that preset (shift in pixels), so
  a framing that has slipped is said, not assumed.
- `gearcam.py record --minutes N [--light on|off|ir] [--preset NAME]`: the
  RTSP stream with audio to a file (ffmpeg, copy, no re-encode), the
  laptop's start time and the stream's timestamps kept beside it. Lights
  are set and read back at the start and restored and read back at the end,
  also on error or Ctrl-C.
- `gearcam.py sync`: lines the video up with `cache/mount-orders.log` and
  the `landmark.py lash` record (`cache/dec-lash/*.json`): for each pulse,
  a frame from the video at the order's time, set beside the LED's measured
  move. Output: a contact sheet per reversal and a table (pulse, counts
  sent, LED moved, frame).
- Its `--json` output gets a schema in `schemas/`; it moves nothing on the
  mount and is classed read-only in `policy.py` (the camera's own pan and
  tilt are not the telescope).

Clock: the laptop's clock is the reference (the camera's overlay drifts).
A start check flashes the spotlight once on record and on the laptop's log;
the flash's frame gives the video's offset. This also needs testing against
the main camera seeing the flash, or not.

## The views (presets) and what each test answers

Each run is an ordinary `landmark.py lash --pulses 20` on the LED (the
established measurement, unchanged), with `gearcam.py record` started
before it through `./ty bg` and the preset chosen for that run. One view
a run; the camera does not move during a run.

| # | Preset | Zoom on | Question | Reading from video |
|---|---|---|---|---|
| G1 | `train` | whole Dec drive, motor to housing | which part stops/starts first on reversal | the order the marks stop and start, against pulse number |
| G2 | `pinion` | motor pinion and upper brass gear | slack at the motor's mesh under load (unloaded 4 Dec: within ~50") | marks' angle vs counts sent |
| G3 | `brass` | the two brass gears' mesh | their share of the 299" (85-95" unloaded) | angle lag between the two gears at each reversal |
| G4 | `worm-end` | the worm's end and end plug | end float: does the worm slide before it turns | axial movement of the worm end, in pixels against the housing mark |
| G5 | `block` | worm block and its bolts | does the block rock (the catch-then-let-go) | block edge against the housing mark |
| G6 | `wheel` | wheel rim where visible | when the axis itself starts to move, from the gear side | rim mark vs the LED's measured move |

Audio on every run: a knock or click at take-up, timed against the pulse.
Read as a guide only (the motor's own sound is in it).

Order: G1 first (it says where to look), then the view it points to, then
the rest only if the answer is not yet clear. One run of 20 pulses is about
the length of the short tests (10-15 minutes). Several views can go in one
night, the mount untouched between them.

## Light and the LED measurement

The LED is far off (bearing 64.3°, 11.5° up); the spotlight would light
the mount close by. Risks: the spotlight lighting the tube's front or
getting into the main camera, and its heat or the operator's presence
changing nothing that matters. Before the first gear run: one lash run
with the spotlight on and one with infrared only, both against a run
with the camera off, compared on the LED's figures (lost motion, wrong
way, sideways). Infrared only is the default if the two disagree.

## Daylight first

The first trials are by day: the 7 December daylight landmark tests on the
fixed light show the lash measurement works by day. Placement, focus,
presets, the sync and the flash offset are proven in daylight before a
night run.

## What is not changed

- `landmark.py lash` and its figures (7a in the investigation) stay as
  they are; the video is added beside them, never in place of them.
- No adjustment of the drive is made for these runs; the "Next" list in
  the investigation keeps its order. The video goes alongside whichever
  step is next (the end plug first), so each adjustment has a video of
  the train before and after.
- Mount safety: unchanged; the security camera never commands the mount.

## Open points for the reviewer

1. Are the six views the right ones, or is a view missing (the Dec clutch,
   the motor's mounting plate)?
2. Is a single fixed view a run right, or should the camera step through
   presets within one run (at the cost of losing the reversals in between)?
3. Is the spotlight flash a good enough clock sync, given the RTSP stream's
   own latency of perhaps 0.5-2 s?
4. Do printed ArUco markers of 6-20 mm give a usable angle at this
   camera's resolution and close focus (to be measured by day: a marker
   turned by a known angle), and will paper on the gears survive dew?
5. Established tools first (AGENTS.md): is there existing software for
   reading rotation of a marked gear from video (e.g. a tracker in
   OpenCV or Tracker, the physics video-analysis tool) rather than code of
   our own? The plan assumes yes and uses it.
