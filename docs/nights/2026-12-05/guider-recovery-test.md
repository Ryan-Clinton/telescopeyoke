# Guider recovery, tested live on M33 (5 December 2026)

The owner's call: tonight's clear sky is for making Dec guiding recover by
itself, M33 second. Code under test: 3b8c63e (a skewed north still guided),
0dcf8bf (one-way Dec not stopped by its correction sum; a restart may
recalibrate), c5f8c94 (a restart each time within 4 an hour; calibrating has
the 15-minute limit, not 5).

## Acceptance (for tonight)

| Criterion | How it is shown | Result |
|---|---|---|
| 60 minutes of Dec guided north-only without a stop | guide log, frames kept | not yet shown |
| Recovery from the Dec slack | north take-up after a dither and after calibration's south steps | after calibration's south steps, passed: north taken up after 3 steps (21:35) and 18 steps (21:54); after a dither, not measured (the 21:28 dither settled in 12 s, its frames kept) |
| Recovery after a controlled interruption | the guider process ended by hand; the run's supervisor restarts it and frames go on | passed, 21:20:58: frames 1-5 after it kept |
| More than one recovery in a run | a second interruption, later | passed, 21:30:15, through a full calibration (frames after it not counted here). The real camera fault at 21:47 was in the next run |
| Real faults still stop | the budget (a fifth restart within an hour), the 15 px error limit, runaways | unit tests; not forced on the sky |
| Evidence | each step below, with times and figures | below |

## Log
- 21:19 M33 restarted on c5f8c94: tonight's 21:11 calibration reused and checked (north answering -0.64,+0.09 px/s), Dec drift 0.157"/s held by 2% of each second north; guiding Dec north-only.
- 21:20:58 interruption 1: guider process ended by hand. The run's supervisor saw its heartbeat 44 s old, restarted it (restart 1 in the last hour), the kept calibration was checked again and it relocked, Dec north-only. Frames 1-5 after it all kept, FWHM 8.0-8.2, round 0.89-0.91. Passed. Note: 44 s to notice, set by the heartbeat limit.
- 21:28 dither of 7": settled in 12 s, frames kept.
- 21:30:15 interruption 2: guider ended again. Seen 16 s later, restarted (restart 2 in the hour: the old rule ended guided imaging here). The kept calibration's check failed (east brought the star back 1.9 px off, limit 1.8), so it calibrated from scratch: RA 0.71/0.67 px/s, Dec slack taken up after 3 north steps, north 7.6"/s, drift 0.114"/s held by 2% north. Guiding Dec north-only again at 21:37:19, about 7 minutes (inside the 15-minute allowance; the old 180 s would have failed it). Passed.
- 21:42 controlled RA-only test: the 21:05 RA-only calibration put back as the kept one (the 21:35 north-only one kept aside as guide-cal-north-20261205-2135.json) and M33 deferred so a run on 18fb1b9 starts from it. Expected: RA guided alone, then after 10 minutes Dec measured again and guided north-only, with no hand on it.
- 21:47 a real fault, not a test: the guide camera sent no frame within 7 s. The run restarted the guider (restart 1 this hour); the RA-only calibration's check did not pass, so it calibrated from scratch: north taken up after 18 steps, north 7.5"/s, drift 0.142"/s held by 2%; guiding Dec north-only at 21:54. Dec came back by this restart, before the 10-minute re-measure was due, so that path (reengage_dec) is still untried on the sky.

- 00:53 South-only Dec on the sky, first time (M31-P3, west, HA about +65 deg): north-only had let Dec run +10" to +40" over panel 4; the next guider start calibrated, found 0.114"/s needing south, crossed the slack south and measured south at 7.5"/s, then guided south only. The whole guider start took about 12 minutes (00:40-00:52), not the crossing alone: the reuse check, then a full calibration (RA legs, north, 13 south steps tried and 20 north to take up again), then the south crossing in 1.5 s steps with a frame after each (about 50 steps, some 3 minutes, before the 5 s steps). The log has no times per line, so the split is from the step counts.
