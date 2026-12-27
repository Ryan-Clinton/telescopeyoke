# The schedule on 26 December 2026: what went wrong

Asked for by the owner at 21:11. Read from the session's full transcript, the schedule's own file and the runners' logs, up to
21:12. Times are UT.

**The cost.** The telescope was handed over at 19:41. By 21:12, 91 minutes later, it had kept 49 frames of 16 s on Tabby's Star
(13 minutes) and 6 of 120 s on the Flaming Star (12 minutes). Guiding faults caused most of the stops
([guiding](guiding.md)); the faults below added to them, and made the schedule hard to follow. The runner was started five times.

## Choices the agent got wrong

| When | What it did | What it should have done |
|---|---|---|
| 15:56 | Built the schedule round another session's guess of 19:30, with fixed times. The owner had to ask why, and to say to stop guessing. | A schedule that starts whenever the telescope is free. Rebuilt that way at 16:02, with finish-by times. |
| 20:07 | Asked to put the nebula with wrong-gain light first, queued the Pacman (about 2 h of old light) and the Monkey Head. | The Flaming Star: about 10 h, nearly all at the wrong gain. Queued at 20:17, after the owner objected twice. |
| 20:12 | With Tabby at 9 frames of 34, went to the Pacman. The owner had said "after tabby". | Finish Tabby first: 16 s frames did not need guiding. Queued at 20:16. |
| 20:17 | Queued the rest of Tabby unguided, and left it so after the guide camera was working again. | Guided as soon as guiding was back. Changed at 20:20, when the owner asked. |
| 20:17 | Put Ha and SII in one step. | A step each. Split at 20:47; the schedule has refused combined steps since. |

## Mistakes in working the schedule

- **Stopping a step to restart it (20:01).** The runner counts a stopped step as failed and tries it again by itself. The agent had
  also queued "Tabby's Star, again", so there were two.
- **The M31 patrol lost (20:02).** During the 30 s wait before that retry the runner went on to M31. It had 8 minutes, needed 11
  for a panel, and was left out. It was put back at 20:03, then dropped for the nebula.
- **Two Pacmans (20:16).** Deferring the running step queued a copy, and the original, ending with an error, was queued for a retry
  as well. Clearing both took until 20:18. One attempt was refused, as it was run in the background.
- **Stopping the runner did not stop the imaging (21:03).** The run and PHD2 went on for over a minute and needed a second stop. The step
  stayed "running" on the page until the next runner started, at 20:41-20:47 and again at 21:05-21:06.
- **Editing the schedule's file by hand (16:03)**, to change two end times. There was no command for it; it went through the file's
  lock and did no harm.
- **The plan page left behind.** It was published at 20:23 and still showed Ha and SII as one 300-minute block. The reminders that it
  was out of date were not acted on.

## Faults in the schedule's own code

| Fault | Effect tonight | Fix |
|---|---|---|
| Before its first step the runner read every old frame on the storage disk to work out setup times | Over 2 minutes, 19:48-19:51 | Fixed at 19:51 |
| `skip` looks for something to fill the gap each time: 21 s, measured | Seven skips took over 2 minutes (20:07-20:09), while Tabby was failing unseen | Fixed 27 December: a skip searches for nothing and says itself; 0.4 s in the demo |
| A stopped or deferred step is treated as failed and tried again | Duplicate Tabby, duplicate Pacman | Fixed 27 December: a step stopped (`./ty jobs --stop`, `next`, `defer`) is closed as stopped, never tried again |
| A retry goes to the next step during its 30 s wait | M31 lost | Fixed 27 December: the step waiting for its retry goes first, unless one with a fixed start is due |
| A retry starts the step's full time again: Ha was given 150 minutes three times | Each fault pushes SII later | Fixed 27 December: a retry, or a deferred step, is for the minutes and frames still to do; all its tries are stacked together |
| Three tries at the same fault, with nothing changed between them | Tabby 20:08, the Flaming Star 20:40 and 21:02: started again on a stalled guide camera | Fixed 27 December: when PHD2 says the guide camera stalled, its driver alone is restarted before guiding is asked for again, twice a run at most |
| Stopping the runner leaves its step running | Above | Fixed 27 December: the stop goes on to the step, which closes its run and guider; it is marked at once |
| Steps are listed in queue order, finished ones where they were put | The page shows 20:21, 20:17, 20:40, 20:13, 20:08 in a row, with 16 skipped lines | Fixed 27 December: what ran by time, then the one running, then the queue; those left out in one line |
| "Schedule out of step" is raised for the objective's own steps whenever one is renamed | Four false alarms, each answered by hand | Fixed 27 December: an objective with no tags is known by the objects it names; a tag of two words now matches |

The fixes are tested by `tests/test_schedule_retries.py`, `test_guide_camera_restart.py` and `test_objective_names.py`. The stop,
the skip and the order were also run in the demo, and the driver's restart on a real INDI server with a pretend camera hung
(15 s, the other driver untouched). None has run on a real night yet.

## What was not a schedule fault

PHD2's failed Dec calibration (19:51-20:00) and the guide camera's stalls (20:06, 20:37, 21:00). The runner twice held a step for a
minute because the main camera was 0.6 °C from its target (20:20 and 20:33), as it is meant to.

## How the agent works it from here

1. More than one change goes in as one `replan`, with the old and new queue compared before it is said to be done.
2. The step running is ended with `next` or `defer`, never by stopping its job, and no copy is added beside it.
3. The owner's words are checked against the queue before it goes in: which target, in what order, how much old light.
4. After every change: the schedule is read back, and the plan page is published again.
