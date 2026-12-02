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
- **Why the Dec drift changed sign** (−143" at 02:00 and 03:05, +144" at
  04:40 and 05:25): NGC 2403 crossed the meridian about 03:30 with no flip
  (RA axis 68° at 02:00, 95° at 03:49). Drift from a polar *altitude* error
  goes as sin(hour angle) and changes sign at the meridian; drift from an
  azimuth error does not. So the polar altitude is off. Inferred, from the
  timing; not measured.
- Not done: settling still judges RA and Dec together (it waits only for
  the moments after a dither or relock, when Dec has had no time to drift).
