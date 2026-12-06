# Fast Dec reversal on a consumer equatorial mount (draft)

A working draft, started 6 December 2026, of a possible technical report:
taking up a large Dec backlash at speed, outside the mount's own
controller, with each move checked optically and the result used by
one-way guiding. Nothing here is published; a DOI is the owner's decision
once the guiding results are in.

## Question

Can the Dec reversal of an EQ3 Pro with about 450-570" of lost motion be
taken up in seconds instead of minutes, by moving the Dec motor faster than
the guide rate through the mount's own link and checking engagement on the
sky, without changing the mechanics?

## What others have done (not yet checked by us)

Reported in an outside review on 6 December 2026, each to be read at its
source before any claim is written:

- OnStep/OnStepX: backlash taken up at a configurable rate of 2-50x
  sidereal (`TRACK_BACKLASH_RATE`, default 25x, about 376"/s).
- An OnStep forum thread (September 2020): an EQ3-2 with about 960" of Dec
  backlash, fast take-up suggested, PHD2 left the rest.
- Green Swamp Server: "GoTo Dec Pulse" and backlash compensation for
  Sky-Watcher mounts.
- PHD2: adaptive Dec backlash compensation; for reversal delays over a few
  seconds it suggests one-way guiding or mechanical work.
- SynScan V5: fixed-distance fast backlash compensation, for GoTos only.

So fast take-up is not new. What may be: measured engagement at several
speeds (motor count against plate solves for every pulse), a prediction
kept by direction, side and speed, a blind move only on a confirmed
reversal, optical confirmation after it, and all of it inside unattended
one-way guiding.

## Method

`./mount.py dectest --rate R --pulses 30 [--minus-first]`: from a star
field, two plate solves for the natural Dec drift, then 30 pulses one way
and 30 the other at R, each about 30" (0.25 s at least). Round each pulse:
the Dec axis read from the motor board before and after (counted travel),
and a main-camera plate solve (the tube's travel, drift taken off).
Engagement: the first of three pulses in a row by number, each solved
alone, moving the tube more than half the motor's counted travel that way.
Every reading kept in `cache/dec-tests.jsonl`.

## Results so far (6 December 2026, west of the pier, IC 405, Dec +35)

Raw: `docs/nights/2026-12-05/dec-tests-2026-12-06.jsonl`; the second
30"/s round's first attempt, from its log, in `dec-30-round2-log.txt`.

| Time | Rate "/s | Order | Reversal into | Engaged after, by motor count | Lost, by motor count | Missing solves |
|---|---|---|---|---|---|---|
| 01:18 | 30 | plus, minus | minus | 480" asked (count not yet kept) | 400" asked | 0 |
| 01:28 | 30 | plus, minus | minus | 529" (plus leg, also a reversal: 436") | 447" | 0 |
| 01:32 | 60 | plus, minus | minus | 538" (plus leg: 473") | 402" | 2, 7 |
| 01:37 | 60 | minus, plus | plus | 443" (minus leg, already engaged: 32") | 422" | 11, 0 |

- Doubling the rate from 30 to 60"/s changed the engagement by under 2%.
- Plus takes up about 60-90" sooner than minus.
- A first leg in the way the last test ended engages at once (32"); in the
  other way it is a full reversal. The prediction counts it only then.
- Once engaged the tube follows about 29" for each 31" counted.
- At 60"/s the slack is about 8-9 s of motor time; at the guide rate
  (7.5"/s) it was 64-76 s.
| 01:50 | 120 | plus, minus | minus | 542" | 449" | 0 |
| 01:54 | 120 | plus, minus | minus | 535" (plus leg: 467") | | 0 |
| 01:58 | 120 | plus, minus | minus | 538" (plus leg: 470") | | 0 |

- The slack is the same at 30, 60 and 120"/s: 529-542" into minus,
  436-473" into plus. At 120"/s about 4.5 s of motor.
- In the guider: a first try had the fast move turning the motor against
  the ST4 line (found with `guidecam.py pulse`: ST4 north is motor plus
  west of the pier), fixed; cloud then stopped the reversal tests.
  The full night: `docs/nights/2026-12-05/fast-dec-reversal.md`.

## Still to do

- 300 and 600"/s.
- The ST4 direction east of the pier.
- The guider's fast crossing on (`guider.FAST_SLACK_RATE`), on a real
  calibration and turn, timed from asking to steady guiding, in both
  directions, with the predicted move (three reversals per direction, side
  and rate).
- 300 s frames after it: guiding RMS and star shapes against tonight's
  guide-rate starts.
- Other parts of the sky and the other side of the pier.
- The same after the mount's service in January 2027, for a before and after.
