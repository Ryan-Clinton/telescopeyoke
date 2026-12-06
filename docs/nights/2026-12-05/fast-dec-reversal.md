# Fast Dec reversal: the night of 5-6 December 2026

The owner's goal from 01:00: make the Dec backlash reversal as fast as it
can be made tonight. Raw records beside this file:
`dec-tests-2026-12-06.jsonl` (every pulse: the motor's count and the plate
solve), `dec-crossings.jsonl` (each guider crossing), `dec-30-round2-log.txt`.

## The slack at speed (proven)

`./mount.py dectest --rate R --pulses 30 [--minus-first]` on IC 405, west
of the pier, Dec +35. Engagement by the motor's own count: the first of
three pulses in a row each moving the tube more than half the counted move.

| Time | Rate "/s | Reversal into | Engaged after | Missing solves |
|---|---|---|---|---|
| 01:28 | 30 | minus (plus leg also a reversal) | 529" (plus 436") | 0 |
| 01:32 | 60 | minus (plus 473") | 538" | 2, 7 |
| 01:37 | 60 | plus | 443" | 11 |
| 01:50 | 120 | minus | 542" | 0 |
| 01:54 | 120 | minus (plus 467") | 535" | 0 |
| 01:58 | 120 | minus (plus 470") | 538" | 0 |

- The slack does not change with the speed: into minus 529-542" at 30, 60
  and 120"/s; into plus 436-473".
- Once engaged the tube follows the motor fully (about 33" for 34" counted).
- At 120"/s the slack is about 4.5 s of motor time; at the guide rate
  (7.5"/s) 72 s.
- A first leg in the way the last test ended engages at once (32-33"):
  only a true reversal costs the slack.

## In the guider (not yet proven)

- 02:15-04:30: the guider crossed at 120"/s in each calibration, but never
  had to turn (the drift needed north each time): no reversal timed.
- 04:35-04:55: every fast crossing said "crossed" after 63-194" and the
  ST4 legs after it barely moved the star; calibrations failed or left Dec
  unguided. Switched off (ec0af7d).
- 05:10, `./guidecam.py pulse --seconds 5`: ST4 north turned the Dec axis
  +35.8" (motor plus) west of the pier, south -35.8". The fast move had
  flipped north with the pier side and so turned the motor against the
  guide pulses, into gears already engaged. Fixed: the measured way per side
  (`ST4_NORTH_MOTOR`); the east side not yet measured, so off there
  (7698e8d). Back on at 120"/s.
- 05:15-06:30: cloud. Two reversal tests (guided south only, then north
  again, 60 s frames) each lost their guide star; the guider's reversal with
  the fix is still to be seen on the sky.

## Next clear night

The two reversal tests on a star west of the pier, timed from the request
to steady guiding, then 300 s frames; `./guidecam.py pulse` east of the
pier before the fast crossing is used there. Rollback: `FAST_SLACK_RATE =
None` in guider.py.
