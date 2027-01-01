# The cooler that gave nothing after a power cut, 31 December 2026

The owner, 1 January 2027: "im thinking there might be a safety cool off period for the camera or needs to be off for a min or 2. note this we can test it
during day sometime", "with the exact conditions to reproduce". **An idea to test, not a finding.**

## The state when the power went

- The 183M (Altair AA183MPROTEC, firmware 1.5.1.20180613) outside, 12 V from the AL-1250 through the SV241 box, which also feeds the mount and the focuser; USB through the same box.
- Our own keeper (`./ty keeper start`, maker's library 60.31589), `backend = "altair"`. Cooler on, 0.3 V (5 %), sensor down to 1.1 °C.
- The keeper had just been told to stop and was in its slow warm-up, the cooler still **on**: sensor 4.7 °C, set point 7.3 °C going to 13.4 °C.
- **All power off at the mains** by accident: USB gone 22:15:48, back 22:17:13, **85 s**.

## What followed (UT, off and on by the kernel's USB log)

| Time | Without power | Cooler afterwards, when asked for cold |
|---|---|---|
| 22:15:48 | everything, 85 s | 0.0 V, 0 % (INDI driver 2.23 and our keeper) |
| 23:30:14 | camera's USB only, 17 s | 0 % |
| 23:39 | its 12 V lead re-seated by hand, time out not known | 0 % |
| 23:43:15 | camera's USB only, 13 s, 12 V in | 0 % |
| 00:04:58 | everything, 52 s | 0.0 V, 0 %; 24 readings at 00:28 still 0.0 V, the TEC light off |
| 00:14:08 | USB only, 2 s | 0 % until 02:35 |
| 02:36:54 | **everything, 3 min 41 s** | 0.0 V for about 40 s, then **0.2 V**, the sensor from 4.3 to 1.0 °C in two minutes |

## What this does not show

Once only. In the last power-down the owner also put back the mount's motor lead, tube and leads were handled, and the cooler had been left off by us since 00:54
(`indicam.py night --uncooled`), nearly two hours, where each earlier try had asked it for cold within minutes. So it may be the minutes without power, the hours without being asked, a lead,
or chance. In 24 November and 29 December's cases the cooler worked as soon as its 12 V was back.

## The test, indoors, by day

Before any lead is touched the cooler is off and read as off, except in step 1, which needs the owner's word: 12 V coming back to a cooler that is on can plunge the sensor.

1. Make the fault: `./ty keeper start` until it gives 0.3 V; `./ty keeper stop`; during the warm-up, mains off for 85 s, then on.
2. `./ty keeper start`, 24 readings at least (the cooler took 40 s to start when it did work). Cooling: not reproduced; once more, then stop there.
3. At 0.0 V: cooler off, everything off at the mains for 1 minute, step 2 again; then 2 minutes; then 4. The first that brings it back is the answer.
4. The fault made again, then left powered with the cooler off for the same 4 minutes: if that brings it back, it is the rest and not the missing power.
5. The fault made again, then only the camera's USB off for 4 minutes, and only its 12 V for 4 minutes: which of the two matters.
   Keep each reading. `NO_POWER_S` is 120 s: stop the keeper before it keeps a fault.
