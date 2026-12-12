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
  Separate markers on the lower brass gear and on the worm's shaft where
  both can be reached, so the gear slipping on its shaft can be seen. One
  fixed marker on the housing in every close view. Plain paper for dry
  daylight trials; matte waterproof labels for nights (clear tape may
  glint under the spotlight). Nothing loose near the teeth.
- Nothing is dismantled to get a view.
- The Dec motor cover off for the gear tests (it was off for the 4 December
  video). Whether it can stay off at night (dew, light) is the owner's call.

## Software (one new project command, written before first use)

`gearcam.py`, reporting through `activity.job`, every file under
`config.DATA` (`frames/gearcam/DATE/`), the login from `.env` (`REOLINK_*`):

- `gearcam.py preset save NAME` / `goto NAME` / `list`: the camera's own
  presets, one per view (below). Auto-tracking off; zoom and focus left
  alone once a preset is reached, so autofocus does not hunt during a run.
  After a `goto`, a still is kept and
  compared with the reference still for that preset (shift in pixels), so
  a framing that has slipped is said, not assumed.
- `gearcam.py record --minutes N [--light on|off|ir] [--preset NAME]`: the
  RTSP stream with audio to a file (ffmpeg, copy, no re-encode), the
  laptop's start time and the stream's timestamps kept beside it. Lights
  are set and read back at the start and restored and read back at the end,
  also on error or Ctrl-C.
- `gearcam.py track`: OpenCV's ArUco detector, with its subpixel corner
  refinement, on **every** frame of the recording (not one a pulse): each
  marker's angle, centre, timestamp (the stream's own presentation time,
  from ffprobe, not when the frame reached the laptop) and whether it was
  found. Our code only turns corners into angles, unwraps them and lines
  them up; no tracker of our own. Tracker (the physics video-analysis
  tool) checks chosen reversals by hand, independently.
- `gearcam.py sync`: lines that up with `cache/mount-orders.log` and the
  `landmark.py lash` record (`cache/dec-lash/*.json`): one graph a reversal
  of every marker's angle against time, the counts sent and the LED's
  measured move, plus a table and a contact sheet of frames at each pulse.
  Gradual follow, jump, stall and spring-back show as such.
- `gearcam.py calibrate`: the shared clock (below).
- Its `--json` output gets a schema in `schemas/`; it moves nothing on the
  mount and is classed read-only in `policy.py` (the camera's own pan and
  tilt are not the telescope).

Clock: the laptop's clock is the reference (the camera's overlay drifts).
The spotlight is switched in a short-long-short pattern at the start and
again at the end of each recording: the end one measures drift. Where the
main camera can see the light change (spill on the tube or a lit
surface), it is a physical event both cameras record, so the light
switching itself is the reference, not when the command was sent; the
main camera takes short exposures for the pattern. If it cannot see it
from the LED position, `calibrate` does the pattern by day with both
cameras on one diffusely lit wall before the run, the mount then going
to the LED as usual and nothing restarting either camera's stream
between. Motor sound marks each move's start and stop as a second check.
The uncertainty of the alignment is measured and stated with every result,
and the first `calibrate` is a useful test on its own before any marker
is stuck on.

## The views (presets) and what each test answers

Each run is the short test on the LED, `landmark.py lash led --light
--pulses 15 --rounds 2` (the established measurement, unchanged; a full
run only when the evidence calls for one), with `gearcam.py record` started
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
| G7 | `motor-plate` | the motor's mounting plate (if G1 points there) | does the motor or its plate shift under load | plate edge against the housing mark |
| G8 | `clutch` | the Dec axis and clutch (if G1 points there) | movement between the driven parts and the tube | marks either side of the clutch |

Sizes to expect, at the worm (65-tooth wheel inferred, not verified): 299"
is 5.4° of worm, 90" is 1.6°, 22.5" (PHD2's 3 s at 7.5"/s) is 0.41°, 10"
is 0.18°. Worm angle repeatable to about 0.2° would resolve about 11" at
the axis: a screening target, not a known capability.

What the camera can and cannot be expected to show: rotation and a gear
slipping on its shaft (well, once tested); a carrier or block moving by a
large amount; small movement and the worm's axial float only with a close
side-on view (looking at the shaft's end shows rotation, not float);
radial clearance of microns and worm height probably not at all. A marker
off the axis moves as the gear turns: that is taken out before any
movement is read as play. No claim finer than the bench test shows.

Audio on every run: a knock or click at take-up, timed against the pulse.
Read as a guide only (the motor's own sound is in it).

Order: G1 first (it says where to look), then the view it points to, then
the rest only if the answer is not yet clear: not a run for each preset
because it exists. A short test takes about 12 minutes. Several views can
go in one night, the mount untouched between them.

## Light and the LED measurement

The LED is far off (bearing 64.3°, 11.5° up); the spotlight lights the
mount close by. Before the first gear run, a few still LED frames with the
lights off, the spotlight on and infrared only: the LED's position,
brightness and match must stay as good as with the lights off. If they
do, the lighting that gives the sharpest gear video is used; full lash runs
to compare lighting only if the stills show a problem. Some light reaching
the main camera is useful for the clock (above), as long as the LED is
still measured as well.

## Daylight first

The first trials are by day: the 7 December daylight landmark tests on the
fixed light show the lash measurement works by day. In order:

1. The camera close to the gears; its closest usable focus found.
2. The markers on card first, nothing on the mount: each size turned by
   known angles of 1, 2 and 5°, and filmed still to measure the noise.
   About 100 pixels across a marker is the aim; 30 is marginal.
3. The whole-train preset saved and checked by its reference still.
4. A short recording with sound, and `calibrate`.
5. On a dry evening, one short test on the LED with the whole-train view.
6. Its results looked at before choosing any close-up.

## What is not changed

- `landmark.py lash` and its figures (7a in the investigation) stay as
  they are; the video is added beside them, never in place of them.
- These runs only watch: no adjustment of the drive, no motor removal and
  no dismantling for them. The investigation's "Next" list keeps its order
  and each step on it still waits for the owner's go; when one is made,
  the video goes alongside, so it has a video of the train before and
  after.
- The camera's pan, tilt, zoom and lights are device control (classed so
  in `policy.py`), though they never move the telescope. Its password stays
  in `.env` and never appears in logs or the RTSP address written to a log.
- Mount safety: unchanged; the security camera never commands the mount.

## Reviewed (12 December 2026)

The first review's answers are folded in above: views G7 and G8 added as
optional; one fixed view a run; the light pattern at start and end, seen
by both cameras where possible, with sound as a second check; ArUco with
subpixel refinement on every frame, Tracker to check by hand; the bench
test of the markers before anything goes on the mount; the lighting check
cut to still frames; the short test (2 rounds of 15) as the run.
