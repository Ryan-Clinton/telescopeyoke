# 26 December 2026: what went wrong with guiding

[Dec investigation](../../dec-investigation.md) · [Guide camera fault](../../guide-camera-fault.md) · [Autoguiding](../../autoguiding.md)

Tabby's Star, guided by PHD2 2.6.14 through EQMod with the Altair GPCAM (4.77" a pixel). Times UT. From the session's
full transcript, the schedule's logs and PHD2's own guide and debug logs. Two separate faults, then slow handling of the
second. About 11 minutes of imaging went to the first and 12 to the second.

## What happened

| Time | Event |
|---|---|
| 19:51:49 | PHD2 starts, and calibrates from scratch: it did not load the calibration kept from 18 December |
| 19:54:41 | RA done: 49 steps, against 20 on 18 December |
| 19:59:40 | Dec fails, "star did not move enough": about 400" asked, about 50" moved. Tabby's run ends with no frames |
| 20:02:28 | Restarted with the setting corrected: "Auto-loading calibration data" |
| 20:02:40 | Guiding, 12 s after PHD2 started. 9 frames accepted |
| 20:06:09 | The guide camera has not finished a 1 s exposure in 16 s. PHD2 reconnects it; the same again at 20:06:26 and 20:06:45 |
| 20:07, 20:09 | Tabby's run gives up, is retried by the schedule, and gives up again |
| 20:10 | The agent disconnects the camera to reopen it. Its driver hangs and answers nothing more |
| 20:11 | The schedule stops after its retries, and the phone, light and speaker alert goes out |
| 20:13 | The agent starts a nebula unguided (no usable frames) |
| 20:17:03 | The session that had started the driver ends that one process; indiserver starts it again. EQMod keeps its home |
| 20:18 | USB speed set from 4 to 0: 5 test frames of 5. Tabby runs unguided meanwhile, 6 of 7 accepted |
| 20:22:30 | Guiding again, still at full size: Tabby's 34 frames all kept |
| 20:37 | The camera stalls again, during the first frame of IC 405 |
| 20:46 | The driver changed to open the camera 2 x 2 binned at speed 0 |
| 20:47 | PHD2 drops its saved calibration: the driver and the profile disagree about the pixel. Settings made to agree |
| 20:50:12 | Guiding on 2 x 2 frames, 9.55" a pixel, on the saved calibration with its rates halved to suit |

## Fault 1: a calibration that should not have run, and then failed

- **Why it ran (found, fixed in 08712b0b).** The setting that makes PHD2 reuse its calibration was written outside the
  equipment profile, where PHD2 does not look. It had never worked. The speed-ups made on 21 December were in our own guider,
  removed on 22 December, and were not carried over to PHD2.
- **Why it failed (not known).** Dec hardly answered small pulses. The star was seen throughout, so not cloud. Larger slack,
  or small pulses being held up, both fit. Large Dec moves do arrive: home was within 0.03° at 8 places.

## Fault 2: the guide camera stopped sending pictures

- **It came with the move to PHD2 (the owner pointed this out).** Our own guider read this camera 2 x 2 binned at USB speed 0,
  the settings that cured the November stall. PHD2, through the INDI driver, reads it full size, and the driver was at speed 4:
  the settings that stalled in November. So it is how PHD2 is set up here, not the camera wearing out.
- PHD2's first night shows the same stall: 7 of the same "has not completed" alerts on 18 December, at 00:25 to 00:26 and
  00:36 to 00:37. It was in the log and not acted on.
- Full size was chosen on 17 December because 2 x 2 through INDI gave PHD2 no frame. That was not followed up, nor was speed 0 set.
- PHD2's own reconnections did not clear it. A fresh driver with the USB speed at 0 did, still at full size. Both changed together,
  so which one mattered is not known. It did not last: it stalled again after 15 minutes.

## What the agent did badly

- It did not know the quick start was broken until the owner asked whether it was in use, six minutes into the slow calibration.
- It disconnected a stalled camera through its driver, which hung the driver.
- It went to an unguided nebula instead of getting guiding back first, and put the driver restart that was needed at the end of
  a long message.
- Tabby's 16 s frames do not need guiding (6 of 7 kept without it); they could have gone on at 20:07.
- After guiding came back it left Tabby running unguided until the owner asked.

## How it guides since

| Stretch | RMS RA | RMS Dec | Dec's mean offset | Frames |
|---|---|---|---|---|
| 20:02:40 to 20:05:21 | 1.6" | 1.3" | -2.2", growing to about -5" | 9 of 9 accepted |
| from 20:22:30 (first 200 s) | 1.5" | 1.2" | -1.1", holding | all accepted so far |

In the first stretch north pulses went out on most frames and Dec still slipped further behind. The kept calibration has a Dec
rate about twice what it should be, so each pulse is about half as long as it should be. PHD2 itself flags that calibration
("Last Cal Issue = Rates").

## Still open

- Whether Dec holds over 2-minute frames: the first of IC 405 tonight.
- Whether the camera, streaming at 2 x 2 and speed 0, lasts for hours under PHD2. At 2 x 2 and speed 0 alone it did not: from 20:50
  it guided at about 1.1" on each axis through five 2-minute frames, all kept, and stopped for good at 21:00:20. INDI's driver asked
  for one picture at a time (software trigger); our own guider let the camera stream. The driver's shim streams since 21:05 and
  hands the driver the first whole exposure after each request. That the trigger is the cause is the leading explanation, not proven.
- A good Dec calibration, with the slack taken up by a north move first ([Dec investigation](../../dec-investigation.md)).
- Why the unguided 2 to 8 s frames on NGC 281 were trailed (roundness 0.27 to 0.42) when Tabby's unguided ones were round.

## Rougher since the camera streams (21:07 on)

All figures at the true scale, 9.55" a guide pixel; those given for 20:50-21:00 earlier in the evening were half what they should be.

| Stretch | RA | Dec |
|---|---|---|
| 20:50-21:00, one picture at a time | about 2.3" | about 2.4" |
| 21:07-21:20, streaming | 4.24" | 2.89" |
| 21:20-21:30 | 3.39" | 2.47" |
| 21:32-21:35, RA strength 0.45 instead of 0.7 | 3.75" | 2.64" |

- Measured: pictures come every 1.6 s instead of 2.2 s; RA swings with a period of roughly 10 s; RA pulses are about twice as long.
- The nebula's own stars are only a little worse: width 4.7-5.4 before, 5.0-5.8 since; roundness 0.86-0.89 before, 0.72-0.87 since,
  the last four 0.80-0.86. No frame rejected.
- Ruled out, mostly: pictures exposed before the correction took effect. A correction shows in the very next picture, as before.
- Tried: RA strength 0.45 for three minutes (`./ty phd2 strength ra 0.45`). No better, so back to 0.7.
- Not known: the cause. Next to try, between runs and not during one: a 2 s guide exposure.

**Why the camera needed so much changing tonight.** It did not: the project's own guider already ran it as `docs/guide-camera-fault.md`
found in November, 2 x 2 binned, USB speed 0, streaming 2 s frames. PHD2 reaches it through an INDI driver that started with its own
settings (full size, one picture at a time, 1 s), and those of November were not carried over before its first use. They were put
back one at a time, after each stall. The last, the 2 s exposure, is set by `phd2.py` from the next run that starts PHD2 (SII, about 23:56).

## 00:21 to 01:09, at the 2 s exposure (IC 405, SII)

- PHD2 at 2 s from the start of this run. RMS from 00:21 to 00:41: RA 1.3 to 2.2", Dec 0.5 to 1.7", guide star SNR about 88. Far
  better than the 3.4 to 4.2" in RA of 21:07 to 21:35, but the target stood elsewhere in the sky by then, so the exposure alone is not shown to be the cause.
- Not a complete cure: single jumps of more than 8" have been seen since 21:07, cause unknown.
  Looked at on 27 December: mostly the faint guide star's measured place, not the telescope ([the figures](../../dec-investigation.md)).
- Lost to cloud, not to guiding: from 22:26 before the first bagging; 00:42 to 00:56 (SNR down to 11, star lost, SII frames 11 to 15);
  SNR falling from 84 to 46 at about 01:07, and no guide star found at 01:09 as the run was stopped to park.
- After the long slew at 00:15 the stars trailed for 2 to 3 minutes while the RA slack was taken up.
- Kept: 15 SII frames of 120 s.
