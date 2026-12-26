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
| 20:22:30 | Guiding again |

## Fault 1: a calibration that should not have run, and then failed

- **Why it ran (found, fixed in 08712b0b).** The setting that makes PHD2 reuse its calibration was written outside the
  equipment profile, where PHD2 does not look. It had never worked. The speed-ups made on 21 December were in our own guider,
  removed on 22 December, and were not carried over to PHD2.
- **Why it failed (not known).** Dec hardly answered small pulses. The star was seen throughout, so not cloud. Larger slack,
  or small pulses being held up, both fit. Large Dec moves do arrive: home was within 0.03° at 8 places.

## Fault 2: the guide camera stopped sending pictures

- The camera stayed on USB; its frames stopped. It is the stall this camera has had since November at full resolution.
- PHD2's own reconnections did not clear it. A fresh driver with the USB speed at 0 did. Both changed together, so which one
  mattered is not known. The speed is not kept: a restarted driver goes back to its own setting.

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
- Whether the camera streams for hours at USB speed 0, and then keeping that setting whenever the driver starts.
- A good Dec calibration, with the slack taken up by a north move first ([Dec investigation](../../dec-investigation.md)).
- Why the unguided 2 to 8 s frames on NGC 281 were trailed (roundness 0.27 to 0.42) when Tabby's unguided ones were round.
