# The camera's cold session

The cooled camera's temperature belongs to the **equipment session**, not to the job using the camera. The session
begins when something first needs the camera cold and lasts until it is ended. A job finishing, failing, being stopped
or started again never warms the camera. (20 December 2026, after a darks run stopped to mend its checks warmed the
sensor and cooled it all over again.)

## One owner

`keeper.py` is the only thing that turns the cooler on, changes its set point or warms the sensor. A job that needs the
camera cold asks for it:

    with keeper.session(tec_target=0, offset=50, readout_speed=3):
        ...     # Camera() in here is the keeper's, at these settings

- No keeper running: one is started, as a job of its own that outlives the one that asked.
- Another temperature, offset or readout speed: the keeper goes there at its usual pace, up or down, without warming
  up. The offset and speed go back to config.toml's when the job ends or dies. Two jobs cannot ask for different settings at once.
- A camera opened without a session (a plate solve, a look) borrows the keeper's where there is one. Where there is none
  it does not start the cooler, and turns it off where the camera started it by itself: the 183M does each time it is opened with its
  power on, and a sensor at 21.7 °C read 11.0 after a minute's look (1 January 2027). One already cold is left as it is.

## What ends it

| What | How |
|---|---|
| The session is over | `./ty keeper stop`; `schedule.py end` (the night's end, after the dawn flats); the morning guard, for a night's session only |
| The person asks | `./ty keeper stop --now "they asked"` (plain `stop` is refused while a job needs the camera, or while it is cold and work is owed that needs it cold) |
| Safety | the cooler's own checks (`altair.py`: not obeying, no power, sensor unread), which shut it off; the keeper unable to look after the camera five looks running. A fault is then put right once by itself and the night goes on ([how](agents/commands.md), "After a cooler fault") |

Nothing else. An empty queue is not the end. Neither is a job's end, its failure or its being stopped. Weather is not
either: the night waits cold.

The phone hears "warmed up, safe to switch off" only when the session has ended. A warm-up the session goes on after
(`./ty keeper stop --session-goes-on`, and Ekos's hand-over) is not sent.

## When a warm-up is done

When the cooler has nothing left to do. No air temperature is measured or needed, and none is used: the figure a warm-up
heads for is what the sensor itself read before it was cooled, and a night grown colder than that never comes back to it.
So a warm-up is finished when either is so, and the cooler is then turned off and read back as off:

- the sensor is back where it began. Through INDI the cooler must also be drawing next to nothing there, as a hold begun
  again on a cold camera began cold; else it goes on towards 20 °C;
- the cooler draws nothing with its set point above the sensor, and the sensor has stopped rising (two looks a minute
  apart by `altair.py`, 3 minutes by `indicam.py`). Air below 0 °C, or below the sensor's own target, is the same.

Otherwise (no power reading, the time up, or a step refused) the cooler is turned off, read back as off, and the sensor
watched: a look every 30 s until it has changed by less than 0.3 °C in 2 minutes, for 10 minutes at most. Standing still with
nothing cooling it, it is at the air's temperature, and that is a finished warm-up too. So a camera that does not say its
power is no fault and asks nobody anything; it only takes some minutes longer. Three things are not finished, and are said as
they are: a cooler not seen to be off, a sensor falling or unread with the cooler off, and one still changing when the watch ends.

Every warm-up is bounded: 10 minutes by `altair.py` or 45 by `indicam.py`, then the 10 of the watch where it is needed.
20 °C and the idle cooler are N.I.N.A.'s own rule (`CameraVM.WarmCamera`: it gives up waiting after 2 minutes below 1 % with no
progress, and turns the cooler off). The watch is Ekos's passive warm-up (`camera_warm_passive`: the cooler off, then the sensor
watched for 10 minutes at most), ended by the sensor standing still, where Ekos waits for a temperature it is given.

"Finished" is about the camera alone: its cooler is off and it can be unplugged. It says nothing of dew on cold kit carried into
a warm house.

Both ways of finishing were seen on the real 183M on 1 January 2027, indoors, the colder night pretended ([result](results.md#does-a-cameras-warm-up-know-when-it-is-done-1-january-2027)).

## The exception: INDI and Ekos

For a focus, `ekos.with_camera` hands the camera over cold. KStars's newer driver (2.2.6, `drivers/indi_altaircam_ccd`) is started
beside the keeper, the keeper closes without warming, and INDI connects and holds the target the camera still has
(`indicam.take_cold`). Shown on the real 183M on 20 December 2026 at 16:29 UT (`indicam.py handover`): at most 1.1 °C from its
0 °C target, the cooler drawing throughout, one frame taken, the keeper at its target again at once. Ekos focused on the
sky that way an hour later ([validation](validation.md#20-december-2026-the-183m-handed-to-indi-and-ekos-cold-and-taken-back)). INDI is still not asked to cool from warm: twice in 2026 the sensor plunged as a driver that sets its target second
started the cooler ([measured](validation.md#20-december-2026-the-183ms-cooler-at-a-cold-start-and-after-a-fault)). With any other driver (config.toml's
`indi_driver`, or no Flatpak KStars) the keeper warms the sensor first and cools it after, as before. INDI's own bench trials (`indicam.py`, `ekoscapture.py`) are given the camera with no keeper, and
`indicam.py bench` warms it at its end. `camera_test.py --cooler` tests the whole cycle, warm-up included. On Windows the
keeper cannot run yet (it answers on a Unix socket), so each run there cools and warms for itself, as before.

## Every warm-up trigger found, 20 December 2026

Before the change. "Own" is a job that opened the camera itself because no keeper was running.

| Where | When it warmed or cut the cooler | Now |
|---|---|---|
| `calibrate.py` darks and flats | own: in `finally`, so on success, failure and a stop alike. `--for-flats` and `--for-frames` refused to run with a keeper, so they always owned it | asks for a session |
| `shoot.py` `lent_held`, `in_blocks`, `warm_after_block`, the frame loop | own: at the run's end, however it ended, and after a block that failed | asks for a session; these remain for Windows |
| `darktest.py` | own: in `finally`, when its hold ran out (nobody asked for more) and when another job was queued for the camera. Refused to run with a keeper | asks for a session; the hold is gone |
| `focus.py` `let_go` | own: after each focus command | the cooler is not started |
| Plate solves, looks, the Moon, video, live view | own: the cooler started at opening and cut at closing, with no warm-up | the cooler is not started |
| `keeper.py` | any error in its loop, once, warmed and closed | said and tried again; the fifth running ends it |
| `keeper.py`, told by SIGTERM or `stop` | always | kept: it is the session's end |
| `ekos.with_camera` | always, then cooled again | handed over cold, as above |
| `schedule.py` `release_camera`, from `end()` | the night's end | kept |
| `schedule.py` `guard()` | a morning when nothing had used the telescope for 30 minutes, a daytime session indoors included | a session begun after the kit came in is not the night's, and is left |
| `altair.py` `fail_safe` | a fault | kept, unchanged |
| `altair.py` reopening after a lost frame | closed and opened at once, the target kept | kept |
| `keeper.py release` | closes cold for a program of ours | kept |

Looked for and not found: warming on an empty queue, for weather, or on a change of filter or target while the keeper runs.

## When the session ends

- **The temperature stays where the last job had it** until a job wants another; only the offset and speed go back to
  config.toml's. One below -5 °C (`darktest.py --colder`) is not kept.
- **The morning guard asks the keeper** who is using the camera, whether a job is queued for it and when it was last used (30 minutes),
  besides looking for our programs by name.
- **A stop queued earlier** (after the dawn flats) names the session and the flats it was for. It does nothing if that session is
  over, a job has the camera or is queued for it, or the flats were stopped by hand (unless the kit is being brought in
  that night). The job then fails, so the agent is told; if nothing uses the camera for 30 minutes the morning guard ends the session.
- **The phone is told once, with the camera closed**: not after a cooler's fault, which has its own message, and not "safe" while a job
  queued for the camera will cool it again.
- An unused session by day is said in `./ty jobs` after an hour and never ended by itself.

## What it cost

From the job records (`cache/jobs`, which begin on 27 November 2026). "Lost" is from the order to stop until the sensor
was at its target again, or until the camera was free where no cooling followed.

| When (UT) | Why | Lost |
|---|---|---|
| 2 Dec, 06:09 | the night ended, then taken up again | 19.8 min |
| 2 Dec, about 19:48 | sent home, then "try again" | about 14 min |
| 16 Dec, 16:15 | the keeper stopped only to change its target, -5 to 0 °C | 5.6 min |
| 17 Dec, 23:27 | the camera freed for Ekos in a clear gap of about 18 minutes ([the night](nights/2026-12-17/gap-lost.md)) | 6.0 min |
| 20 Dec, 08:48 | the keeper stopped because the darks would not run beside it | its 2-step warm-up, and cooling again from 23 °C |
| 20 Dec, 10:32 | the darks stopped to mend a check | 8.1 min warming, then cooling again from 23 °C (about 23 min the first time); 5 frames of 180 s |

Before 27 November there are no job records, only notes: on 4 and 5 November each dither or step closed the camera and
cooled it again (about 4 minutes a dither; 14 of one block's 20 minutes). The keeper was written for that.
The 3 December restarts were cooler faults, and the 14 and 16 December daytime ones moved the kit: not counted.

## Frames from a run that stopped

Each dark is kept as it is taken, in the library's `partial/` folder, until its master is made. A run begun again within 24 hours
takes them up, if they are whole (their checksum) and match its own first frame in every setting, size and
temperature; the background check then judges old and new together, by shape and not by level, since this camera's level jumps by 3 to 10
counts between long darks ([measured](image-processing-spec.md)). A dark left out is moved to `rejected/`, kept as evidence and read by no run; so is a whole
set that does not agree. Flats are not taken up: the light on them changes.

## What is shown

`tests/test_camera_session.py` runs the real keeper and the real borrower over the real socket, with a pretend camera: darks back to back, an
imaging run and its blocks, each ending well and badly, a job failed, stopped, refused and killed outright, a stopped darks run taken up, a
change of temperature, a hand-over, the morning guard, a stop queued for another session or behind flats stopped by hand. Each leaves the sensor cold, warmed not once, the phone not told; only the
session's end, or five failed looks running, warms it. 

On the real 183M, indoors, 20 December 2026 (logs `cache/jobs/20261220-*`: session-proof, session-proof-again, keeper, darks-0c-long):

- A darks run with no keeper running started one, which cooled the sensor from 23.4 to 0.2 °C in 23 minutes.
- Stopped by hand after 8 of 20 frames of 5 s: the keeper went on, the sensor at -0.3 °C.
- Begun again 8 seconds after that was seen: no cooling, its 8 frames taken up, one frame left out (the sensor 0.6 °C off target), 20 in
  the master, the sensor at -0.1 °C after it. The next run started at once at that temperature.

- The next run, 20 darks of 180 s and 20 of 300 s over 2 h 41 min, was held at 0 °C throughout, none left out: the level jumps were even
  across the frame to 0.1 counts.
- Ended by `./ty keeper stop`: warmed to 23.3 °C in about 8 minutes, the camera closed, and one message on the phone, "safe to switch off".

Not yet shown there: a change of temperature between jobs, a kill, a damaged frame, a night outside.
