# Why the 183M's cooler plunges as it starts

[All docs](../README.md) · [Validation](../validation.md#20-december-2026-the-183ms-cooler-at-a-cold-start-and-after-a-fault) · [Offering to INDI](offering-to-indi.md#the-altair-driver-the-cooler)

30 December 2026, from the records kept since 19 November; nothing was cooled for this page.

**Most likely: the camera's own controller starts again with the power it had when it was switched off.** Switched off cold and started warm, it
cools at the old power, whatever target it is given, and lets that power go only slowly. It is not making for its own 10 °C. **Inferred from
the figures, not yet tested**: `./ty indicam memory` tests it (below). C9 is held until then.

## What the records show

The power is the cooler's own figure, as a share of its most. "First power" is the first one read above nothing after the start.

| Start | How the cooler last stopped | Power then | Between | First power | Furthest below its set point |
|---|---|---|---|---|---|
| 19 Nov 16:43, ours | cut off in a runaway | not read | closed 10 min | not read | about 20 °C, to -8.8 °C |
| 20 Dec 02:13, INDI | lost at -5 °C at 01:06, never warmed slowly | not read | about an hour | not read | 7.4 °C, shut off |
| 20 Dec 08:43, ours | cut off in that plunge | not read | USB power cut | not read | 8.6 °C, back in two minutes |
| 29 Dec 03:54, ours | cut off at -4.8 °C at 03:41 | not read; 38% as it came to -5 °C | USB power cut | 33% | 7.1 °C, stopped by hand |
| 29 Dec 03:59, ours | after that one, a warm-up cut short | 30% | USB power cut, off 2 s | 13% | 3.1 °C |
| 29 Dec 04:02, ours | after that one | 10% | USB power cut, held at 35 °C until idle, off 2 s | 10% | 2.7 °C |
| 29 Dec 07:48, ours | handed over at -0.4 °C | 29.5% | off 30 s, no power cut | 29.5% | 5.4 °C, to 3.4 °C |
| 30 Dec 00:12, INDI | lost at -5.4 °C | 32.8% | off 7 min, no power cut | 31.1% | 10.8 °C, shut off |

Every start after a slow warm-up to near the room was gentle, at 0 to 8% and never more than 2 °C below its set point: 20 Dec 08:49, 09:31, 09:33 and 09:36; 29 Dec
02:30, 04:14, 05:17, 06:20, 08:10 and 12:41. So was 29 Dec 23:42, 3%, after its 12 V had been out. The start of 29 Dec 02:22 (15%, 2.4 °C below) lies between: the
power at the end of the warm-up before it was not kept.

**How fast it lets go.** At 07:48 the power went from 29.5 to 18% in 90 s with the sensor 3 to 5 °C below its set point. A controller that adds up its error fits those 25
readings to 0.04 V (0.05 V for each degree, and 0.002 V for each degree each second); one with no memory fits them to 0.16 V.

## What this rules out, and what it does not

- **The camera's own 10 °C.** Real, and it is what the camera holds each time it is opened, but: the sensor went to 3.4 °C at 07:48 and -8.8 °C on 19 November, well past it; and
  the three starts of 20 December, 09:31 to 09:36, had the same power cut, the same 10 °C and the same commands as 03:54 on the 29th, and were gentle.
- **The target not taken.** At 03:54 the camera read back 20.3 °C as its target, and its power was coming down as it should with the sensor below it.
- **INDI's driver, ours, or the maker's library as the place it is kept.** Both drivers did it, on different versions of the library, and it outlasted the program that had
  the camera. What is kept is kept in the camera.
- **The rest of 30 s, and the USB power cut, as cures.** 07:48 had the rest. 08:43 and 03:54 had the power cut. The gentler starts of 03:59 to 04:09 came each after the last had let some power
  go, which the table of that night did not take into account.
- **Two targets 2 s apart** (INDI's ramp starting afresh, a separate fault of ours) as the cause on 30 December: the power was already up, and stayed up with 21.1 °C asked for.
- **Not ruled out:** that 12 V in while the cooler is on winds it up the same way, which would explain [18 and 19 November](../nights/2026-11-19/cooler.md); that the controller is kept alive by the 12 V when only USB is cut, which would
  explain why pulling both cleared it that night; and a wrong temperature reading, which nothing here measures apart from the camera's own.

## What follows, if it is so

- **A camera lost cold on a real night and started again plunges**, unless it is taken back while still cold. Driver 2.15 gives it its target the moment it is back, and C9 loses it cold
  twice on purpose, so C9 would probably have ended the same way again.
- The cure would be to bring the power down before the cooler is switched off, and, where that could not be done, to start by bringing it down. Not written: the test says first whether it works.
- INDI's ramp starting afresh when asked again (`7f2af4d`) is mended (`ef5eb63`, 30 December; fake camera only), so that C9 runs on [what is to be offered](offering-to-indi.md#a-temperature-asked-for-as-it-connects).

## The test: `./ty indicam memory`

About 25 minutes, indoors, a person there. No frames, nothing moves, never aimed more than 10 °C below the room. The INDI service up with the camera, no keeper. **First its 12 V out for a
minute, by hand**: it was last cut off in a plunge, and 12 V and USB both out is the only thing seen to have cleared that. It comes before the kept fault is cleared, as
`./ty keeper start --after-fault` starts the cooler itself, by our own slow cooling; the keeper is then stopped, which warms the camera.

| Start | If it remembers | If it does not |
|---|---|---|
| 1, as found | near nothing | near nothing |
| 2, a minute off with the power at 10% | about 10%, 2 to 3 °C below its set point | near nothing |
| 3, the power brought down first, then a minute off | near nothing | near nothing |
| 4, a USB power cut with the power at 10% | about 10% if the cut does not clear it | near nothing |

It stops itself 4 °C below a set point, inside our guard's 5 °C, which goes on watching with the service's own. A fault kept refuses it. A stop at start 1 is the end of it that day: the record is kept and nothing is tried again.
Shown on pretend cameras only, with and without the memory (`tests/test_indicam.py`).

## For Altair: a draft, not sent

Sent only on the owner's go, and after the test, which may change it.

> Camera: Hypercam 183M Pro TEC (AA183MPROTEC), firmware 1.4.1.20170111, hardware 1.0, FPGA 1.1, Linux x64, libaltaircam 60.31589.20260531 and 60.33015.20261024.
>
> When the cooler is switched off while cold (`OPTION_TEC` 0, or the camera is disconnected) and switched on again once the sensor has warmed, `OPTION_TEC_VOLTAGE` returns within seconds to about its earlier value and the sensor
> falls far below the target. Example: 2.0 V at -5.4 °C, disconnected, cooler off for seven minutes; switched on with the target 1 °C below the sensor, 1.9 V at once, and the sensor went from about 21 to 10.3 °C in under a minute
> with the target at 21.1 °C. After a slow warm-up to room temperature the same start is gentle. Cutting the USB power for 8 seconds, the 12 V left in, did not prevent it.
>
> 1. Does the camera's temperature controller keep its integral term when `OPTION_TEC` is set to 0, when the camera is closed, and when USB power is lost with 12 V present?
> 2. Is there a supported way to reset it?
> 3. What order of `put_Temperature` and `OPTION_TEC` do you recommend, and is lowering `OPTION_TEC_VOLTAGE_MAX` for the start safe?
> 4. Why is the cooler on, with a target of 10 °C, each time the camera is opened?
> 5. Is there firmware for this camera that changes any of this?

Looked for on 30 December: the library's header says how to set and read the target, the cooler and its voltage, and nothing on this; INDI's issues and a web search gave no report of it.
