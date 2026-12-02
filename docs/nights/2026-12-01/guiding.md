# Guiding, night of 1–2 December 2026

Our own guider (`guidecam.py` / `guider.py`), RA only: the calibration
found Dec does not follow guide pulses, so Dec was sent none. 180 s frames,
IC 405 OIII then NGC 2403 Ha (Dec +65°), the owner away from 00:10 to 06:00.

## What happened

| Run started | Ended | Frames kept | How it ended |
|---|---|---|---|
| 23:40 IC 405 OIII | 23:46 | 2 (120 s) | ended normally (switched to 180 s) |
| 23:46 IC 405 OIII | 00:25 | 7 | star lost 5 min: cloud (frame 008 rejected, star brightness down 44%) |
| 00:27 NGC 2403 Ha | 02:00 | 23 | star over 15 px from the lock for 5 frames; guider would not end |
| 02:02 | 03:05 | 14 | heartbeat 116 s old; guider would not end |
| 03:05 | 03:49 | 10 | star lost 5 min; last frames stretched (round 0.79, 0.70) |
| 03:50 | 04:40 | 12 | star over 15 px (frames 009–010 rejected for cloud just before); would not end |
| 04:42 | 05:25 | 8 | heartbeat 65 s old; guider would not end |
| 05:25 | 06:08 | 1 | cloud (satellite: cloud over the site); star lost 5 min |

Kept: IC 405 OIII 25 min, NGC 2403 Ha 204 min. Not one run reached its
stack, so nothing was sent to Telegram but the 23:42 stack and the night's end.

## Measured

1. **Dec walks off until the guider faults.** With no Dec correction, the
   guide log shows the Dec error climbing steadily to about 142–145" (15 px)
   while RA stays within ±2" (`cache/guide-run.log`, lines ~21160–21180,
   22000, 23200, 23800). At the drift measured earlier in the night
   (up to −0.04"/s) that takes about an hour, which is how long each
   NGC 2403 run lasted. The sign flipped from −143" to +144" between runs
   (the guider re-locks on a new star each time). This is the
   "star over 15 px from the lock" fault: not cloud, not the mount
   running away. The mount was found on target after every stop.
2. **The guider hangs closing the camera.** After that fault the guider
   process goes to close the camera and stays inside
   `Altaircam_Close` (the traceback ends there). Its heartbeat stops, so
   the next check reads "heartbeat N s old". `terminate()` then sends
   SIGTERM, waits 10 s, sends SIGKILL, waits 10 s, and the process is
   still there: stuck in the USB call, where even SIGKILL waits for the
   kernel. `recover()` takes that as "could not be ended" and the whole
   imaging run stops. By the time the next run started, the process had
   gone and the guide camera opened normally each time.
3. **The "heartbeat old" stops are the same chain**, seen from the other
   end: shoot.py noticed the stale heartbeat before it read the fault.

## Inferred, not settled

- The 03:49 and 06:08 stops (star lost 5 min) look like cloud: frames
  rejected for dimmed stars, and the satellite showed cloud over the site
  at 06:08. The stretched stars before 03:49 may be Dec drift instead.
  Unknown.
- Why `Altaircam_Close` hangs after a fault but not after a normal stop:
  unknown. It may be closing while an exposure is still being read.

## Fixes proposed (none made yet)

1. **Stop Dec walking off.** Either take the measured Dec drift off with
   the creep rate (`mount.py drift` already exists; the guider turns the
   creep off when it starts), or let shoot.py re-centre by plate solve
   every ~40 min and have the guider re-lock, before the star reaches
   15 px.
2. **Wait longer for a stuck guider instead of giving up.** After SIGKILL,
   wait up to a minute or two for the kernel to let go, then start a new
   guider; one stuck close should not end a night's imaging.
3. **Stop the exposure before closing the camera** in `guidecam.py`'s
   close, and put a time limit on the close.
4. **Stack and send when a run ends on a guider fault** (all eight runs
   tonight skipped their stack and Telegram).

## Found on a second look (2 December, morning)

- **The stuck guider was a zombie, not a hung USB call.** The guider's
  traceback goes on past `Altaircam_Close` to a KeyboardInterrupt: SIGTERM
  did end it. It was started by shoot.py and not yet reaped, so
  `/proc/PID/stat` still existed and `terminate()` took it for alive.
  `process_start()` now counts a zombie as gone.
- **The guide camera's stream is now stopped (`Altaircam_Stop`) before it
  is closed**, as altair.py does for the main camera.
- **RA-only guiding faults on RA alone** at 15 px; Dec, which gets no
  pulses, faults only past `DEC_DRIFT_PX` (40 px, about 6'), so the hourly
  Dec drift no longer ends the run. Re-centring before Dec reaches that is
  still owed.
- **A run ended by a fault still stacks** what it kept (the quality pass
  in the background), and the fault is raised as before.
- **Dec creep is not the answer here**: the handset sets creep in
  0.25"/s steps; the drift measured was up to 0.04"/s.
- **Why the Dec drift changed sign** (negative in every run before 03:49,
  positive in every run after): the 03:49 run's GoTo was on the west side
  (hour angle +0.49 h, "a swing over the pole"), a meridian flip, and the
  stack turned the 34 frames after it the right way up. The camera turned
  180° on the sky, so the guider's Dec error changed sign: not a change in
  the physical drift. (An earlier note here put it down to a polar altitude
  error, from a misread axis angle; that was wrong.)
- **Measured from the raw guide records afterwards**: RA RMS 1.22" over the
  night (about 1.1" in most NGC 2403 runs), 95% of RA errors within 2.36",
  RA no worse in the second half of a run than the first; Dec drift
  0.014–0.062"/s, more than the 0.04"/s first reported.
- **Owed**: the main camera's registration shows the field moving about
  60–80 px (0.73"/px, so about 45–60") from first to last frame of a run,
  a third of the guide camera's ~180" of Dec drift. Guide scale (9.55"/px
  from 162 mm), the RA-only calibration's assumed Dec axis, or flexure
  between the two: unknown which.
- **A guider that cannot be ended now says its Linux state** (D: stuck in
  the kernel; Z: dead, unreaped) in the fault, so the zombie finding above
  can be confirmed the next time.
- Not done: settling still judges RA and Dec together (it waits only for
  the moments after a dither or relock, when Dec has had no time to drift).

## The stack's 35 frames left out (from frames/NGC2403/combined-Ha/restack.json)

restack.json records which frames were kept but not why. By their figures:

- 10 from the 05:27 run: 3–11 stars (cloud and dawn). Right to leave out.
- 14 with stretched or soft stars (roundness 0.70–0.82, FWHM 5.0–5.6),
  mostly late in runs after 03:00. Right to leave out.
- 10 from the 00:35 run that look good (roundness 0.87–0.90, FWHM
  4.1–4.6) but have 105–173 stars against about 300 later. Suspected: a
  star-count test against a typical of 300 (find_stars stops at 300), so a
  frame with half the "typical" count is taken for cloud. Not yet checked
  in the code path restack uses. If so, about 30 min of good frames were
  lost from the stack.
- 1 first frame of a run (02:11 frame 1).

restack.json should record each frame's reason; owed, with the
retrospective comparison stacks.

## Main camera against guide camera, measured (2 December, morning)

Every NGC 2403 frame plate-solved (`drift-main-vs-guide.py`, results in
`drift-main-vs-guide.json`; the 05:27 run's cloudy frames did not solve),
a straight line fitted to each run's RA and Dec, against the guide log's
errors over the same minutes:

| Run | Frames | Main camera, sky Dec drift | Guide camera, Dec error drift | Main RA drift |
|---|---|---|---|---|
| 00:35 | 24 | −0.026"/s | −0.030"/s | +0.006"/s |
| 02:11 | 15 | −0.043"/s | −0.048"/s | −0.004"/s |
| 03:08 | 10 | −0.052"/s | −0.060"/s | −0.010"/s |
| 03:54 (after the flip) | 13 | −0.049"/s | +0.054"/s | −0.006"/s |
| 04:44 | 11 | −0.056"/s | +0.062"/s | −0.005"/s |

- **The two cameras agree** to about 12% (the guide camera a little
  higher in every run: its 9.55"/px scale is probably about 10% large).
  The "factor of 3–4" was not real; no flexure between the scopes shows
  in Dec. In RA the main camera creeps 0.004–0.010"/s while the guide
  star is held: a little differential flexure or the guide scale, about
  20–35" an hour.
- **The sky's Dec drift kept one sign all night** and grew from 0.026 to
  0.056"/s as NGC 2403 moved west; the guide error changed sign only at
  the flip. Steady drift that changes with hour angle is polar
  misalignment: 0.05"/s is about 0.2° off the pole (Dec drift ≈ 15"/s ×
  the error in radians), what the polar alignment of 20:18 left.
- **What it does to a frame**: 0.05"/s over 180 s is 9" of trail, about
  6 pixels at the stack's 1.46"/px, against stars about 4.8 px wide. That
  matches the roundness falling from 0.89 (00:35) to 0.84 (04:44) as the
  drift grew.

So the mount's mechanics are not what spoiled the later frames: the polar
alignment is. A better polar alignment (to about 0.05°) would bring the
drift under 0.015"/s, 2–3" a frame.
