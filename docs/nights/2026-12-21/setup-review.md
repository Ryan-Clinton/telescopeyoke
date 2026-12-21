# 21 December 2026: the evening's setup, as it happened

Recovered from the session's own commands and the job logs (`cache/jobs/20261221-*`).
Sunset 16:00; nautical twilight ends about 17:20, astronomical 18:20.

| Time (UT) | What | Minutes | Worked on setup? |
|---|---|---|---|
| 15:52 | Kit recorded out (the owner, through the skyline session); rain watch running | | |
| 16:05 | Focuser's INDI server started (skyline session) | | |
| 16:06-16:17 | The night's plan gathered, written and published; schedule written | 11 | planning |
| 16:20-16:29 | Camera keeper started; sensor to 0 °C | 9 | yes, alone |
| 16:21 | Sky watch started, stopped a minute later: the skyline session took the mount (point 330 72) | 1 | |
| 16:30-16:33 | Schedule runner started; 2.5 min in its rain check before its first step | 3 | waiting |
| 16:33-16:53 | Schedule's sky watch at bearing 335°, 69° up, **behind the house** (noted blocked to 80°): 0 stars every look | 20 | **no: wasted** |
| 16:47 | The owner asked where the tube was pointing | | |
| 16:48-16:51 | GoTo NGC 869 hung in focus.back_to_stars (a light's focus, 37877, read as current); stopped | 3 | **no: a fault** |
| 16:52 | GoTo NGC 869 (no solve: focus 1776 counts out) | 1 | yes |
| 16:53-16:55 | Ekos focus: 14151, HFR 1.45 | 2 | yes |
| 16:56-16:59 | Red giant run started (one-star solves in twilight), then stopped by me: no polar, no home | 3 | **no: out of order** |
| 16:59-17:03 | findhome: 0 of 8 places solved (twilight, 0-3 stars a frame) | 4 | no: too early |
| 17:03-17:05 | Sky watch: 8 stars at 17:05 | 2 | waiting |
| 17:05-17:08 | findhome again: no solves; stopped, as polar comes before home (mount.py's order) | 3 | **no: out of order** |
| 17:09- | Polar alignment at NGC 869: no stars from 17:09 (cloud) | | cloud |

What went wrong, in the agent's own working: the outdoor steps of `nightly-setup` were never
followed. The kit's "out" record and the running rain watch were taken as a setup done; the
pointing was not looked at before a sky watch; polar alignment was skipped as "only if the tripod
moved", though the kit had been carried in and out since; home was never measured; findhome was
then started before polar. None of it was refused by the code: `readiness.stage()` required no
polar or home, and `schedule.py run` started science regardless.

Before 17:00 the sky was too bright to plate-solve, so the twilight minutes cost little science
(darkness from 18:20). The 20 minutes on the house, 3 on the focuser hang and the out-of-order
starts are the avoidable loss: about 30 minutes.

## The security camera (added 17:45)

The skyline sweep took it off its stand at 12:25 and never put it back; its cloud map refused to
start at 16:30 ("where the camera points is not known"), and that refusal was acknowledged without
a single picture being taken. From 16:30 to 17:35 it looked at the ground while four polar
attempts (17:09, 17:14, 17:25, 17:31) failed to passing cloud that a plain picture would have
shown, with its gaps. Put back on its sky framing at 17:35: broken cloud with clear patches.
The cost is not in the minutes above but in every retry timed blind.

Fixed since: the sweep puts it back on its telescope framing whether it ends, fails or is stopped;
`./skycam.py look` gives a plain picture when not calibrated (the calibration stays stale until
`calibrate --sky`: a preset is not proof of the framing); `nightly-setup` starts with fresh
pictures from both cameras, and looks with both after a failed measurement.

## Focus (written 22:50, after the stars were found to be doughnuts)

- 16:55 Ekos "focused" at 14151, HFR 1.45: its curve read 1.45-1.49 from 13759 to 14559 with outliers (6.27, 4.54, 9.11): flat, so not stars in focus. Accepted by focus.py and by readiness ("checked tonight").
- Real focus: 12100 by ring widths (48 px at 14110, 60 px at 14710), HFR 2.57 by focus.py --check; Ekos at 22:44 ended at 11843, HFR 3.69. Last night 12283. The two HFRs are from different measures (focus.py's 1 s check, Ekos's own frames) and are not yet compared like for like.
- 17:06-17:47: every polar attempt said "out of focus (HFR 25 against 0.9): focus first". I put each down to cloud.
- Pictures looked at, 16:55-17:47: no telescope frame; two security-camera pictures (17:35, 17:42), both after the owner asked why it pointed at the ground. Cloud was inferred from 0-3 stars a frame and the polar program's own "(cloud passing?)" retry wording; nothing seen.
- Instructions in force then that called for it: AGENTS.md "The sky" (look at the satellite, radar and the camera's figures before putting lost stars down to anything); charter 6 ("look with everything that can see it"; "change the approach, not the attempt count"); the focus skill ("No stars": the cause is not known until measured). None was followed. From 17:11 I was writing code while the polar retries ran.
- Time: 73 minutes of operating time on failed or needless steps (2 + 41 + 30); clear sky within it unknown for 17:06-17:47, nearly all of 22:14-22:44.
- Owed (daylight): the Ekos settings that let a flat curve pass, and a check frame after any Ekos result (an existing Ekos option first); readiness to tell a reported focus from a verified one; a repeated identical failure across all ty bg steps (the guard counts failures, not their message).
