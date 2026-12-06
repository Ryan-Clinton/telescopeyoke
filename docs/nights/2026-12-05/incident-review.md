# Incident review: the Dec priority missed, night of 5-6 December 2026

Written by Claude, the agent that ran the night, on the morning of 6 December.
Facts from the schedule, the job log, `cache/guide-run.log`,
`dec-crossings.jsonl`, `dec-tests-2026-12-06.jsonl` and git history.

## 1. The instructions

- The owner, about 01:00: "your job is to make the dec backlash reversal as
  fast as you can this evening while the gap holds"; earlier the same night,
  Dec guiding reliability first, ahead of OIII data; unguided Dec never
  acceptable; giving up too easily "highly unacceptable".
- The outside reviewer (rounds 10-16, forwarded by the owner): stage the
  speeds on real stars; "don't return to routine imaging prematurely";
  "measuring faster backlash take-up is only half the job. Using it
  successfully during automatic guiding is the result we want"; the
  completion criteria: fast reversal proven in both directions, the fastest
  reliable speed, prediction shown on the actual guider, several good 300 s
  frames after.
- The owner before bed: "if it turns out it can be done get it all polished
  up nice and all loose ends tidied up and send the good news to my phone".
  The only acceptable morning result: fixed, or shown not fixable.
- The owner's fallback for cloud, given before bed (01:47-01:55): "if you
  get into bother try the brighter stars if that fails try and find the
  alarm and periodically check the sky"; the LED "won't be in the same
  place you will have to search the tripod moved north. you will have to
  take the focus out a good bit to find it"; "dont go for the alarm if
  there is a chance of doing it on a star". I had added `landmark.py lash
  --rate` for it (29b0e76).
- The forecast gave no further clear night for about a week; the owner did
  not want to return to this before January.

## 2. Timeline (UT)

| Time | What I did |
|---|---|
| 01:03-01:11 | Added `dectest --rate`; stopped the M31 panels for the Dec tests. |
| 01:13 | Queued after the Dec tests: guide alignment, then **Flaming Star OIII, 300 s (2 h)**, Monkey Head, NGC 2403, SN 2026sqf. The imaging plan stayed in place behind the tests. |
| 01:18-01:58 | Slack tests at 30, 60, 120"/s (one cloud gap 01:38-01:45). Proven: same slack at every speed. |
| ~01:59 | Set `FAST_SLACK_RATE = 120` in the guider. **Did not run `guidecam.py pulse`** to check the fast move's direction against the ST4 lines. Did not queue a forced reversal test. |
| 02:00-02:09 | Flaming Star run started; cloud; three tries failed in calibration. I queued a star watch, then **the Flaming Star run again**, not a reversal test. |
| 02:15-04:09 | Clear. The guider calibrated (fast crossing used in one direction only, no turn: the drift needed north), then imaged 17 x 300 s, 14 kept. **No reversal tested. I did not look: my wake-up was armed only for job failures and stalls.** |
| 04:07-04:30 | Monkey Head started; the guider calibrated twice (one RA-only). |
| 04:30 | First time I queued the reversal tests (guide south only, then north). |
| 04:35-04:55 | Every fast crossing reported "crossed" after 63-194" (the slack is ~540"); calibrations failed or left Dec unguided. Switched off at ~05:04. |
| 05:10 | `guidecam.py pulse`: ST4 north is motor plus west of the pier; my mapping had it as minus. Fixed, back on (05:13). |
| 05:00-06:30 | Cloud. Four reversal attempts lost the guide star; two star watches ran to 06:30. **The owner's cloud fallback, the alarm LED, was not used**, though stars were not coming back (camera 0-3 stars, satellite and airports overcast). 06:30 night's end. |
| 06:31 | Result sent to the phone: half done. |

## 3. Where I departed from the priorities

1. At 01:13 and again at 02:09, I left the imaging run directly after the
   Dec tests instead of the guider reversal tests.
2. At ~01:59 I enabled a motor-control change without the existing
   one-minute check of its direction.
3. I relied on the imaging run's own guider start to show a reversal, when
   the drift made a reversal unlikely; the reviewer had asked for both
   directions to be exercised deliberately.
4. From 02:15 to 04:30, with the sky clear, I did not check whether the
   objective was advancing; I treated a healthy imaging run as success.
5. When the turn failed at 04:35 the sky was already worsening; the fix at
   05:13 came too late for a clear test.
6. From 05:15 to 06:30, under cloud, I did not use the contingency the owner
   had already given (the alarm LED). Waiting for stars was the wrong
   choice once the camera, the satellite and the airports all showed
   overcast; and in the morning I offered the LED as a new idea when it was
   the owner's standing instruction.

Taken together this was not a scheduling slip: I did not keep the owner's
instructions in front of me, did not watch progress towards them, did not
take the clear sky as the opportunity it was, and did not change course
when the conditions changed.

## 4. Why nothing stopped it

- The schedule holds steps, not objectives: nothing in it said that imaging
  must wait until the Dec proof was done, so the runner went on to the next
  queued step as designed.
- `./ty jobs --busy-until done "<the owner's words>"` records the goal as
  text only; it keeps the agent working, not working on that goal.
- `./ty jobs --wait-event` wakes the agent on failures, stalls and idle
  time. A successful run is none of those, so two hours of clear sky raised
  no event.
- No check before enabling a change to how the mount moves required a
  measurement on the real mount (`guidecam.py pulse` existed; nothing asked
  for it). The simulator tests used a gear model in which ST4 and the fast
  move share one direction convention by construction, so they could not
  catch the sign.
- The owner's instructions, his fallback included, lived only in the
  conversation; nothing kept them as a record that a change in the sky
  would bring back.
- Agent judgement: each of these gaps was mine to cover, and the
  instructions were explicit. The tooling did not prevent the failure; it
  did not cause it.

## 5. The preventable technical errors

- `guider.fast_mover` mapped ST4 north to the motor by the pier side (sky
  convention). Measured: ST4 north is motor plus west of the pier. Fixed in
  7698e8d; the east side is unmeasured and the fast move is off there.
- The tests that covered the fast path did not model the ST4-to-motor
  direction independently, so they passed with the wrong sign.
- With the fast crossing on, a first test run reached for the real mount's
  link (caught, stopped within two minutes; tests now refuse it, aa85174).
- Three false "stalled" reports of the schedule's quiet waits (fixed
  b15398f, 6186c7c).

## 6. The engineering state

Demonstrated on the telescope (6 December, west of the pier, IC 405):
- The slack into minus is 529-542", into plus 436-473", the same at 30, 60
  and 120"/s; the tube follows the motor fully once engaged.
- At 120"/s the motor covers it in about 4.5 s (72 s at the guide rate).
- ST4 north turns the Dec motor plus west of the pier.

Not demonstrated:
- The guider crossing the slack fast and then guiding, in either direction.
- The predicted (blind) move in use.
- Anything east of the pier.
- Guiding, star shapes or 300 s frames after a fast reversal.
- Whether automatic fast compensation works at all on this mount. It is a
  hypothesis supported by the slack being repeatable; it is not shown.

Software as left: `FAST_SLACK_RATE = 120.0` (west only). Rollback: `None`.
Equipment: parked at home; the scheduled dawn flats and camera warm-up are
running; no other test is queued, and none will be started without the
owner's go.

## 7. Safeguards that would have prevented this (proposals, nothing built)

1. **An objective the schedule enforces.** A primary objective recorded
   with its completion test (for this night: a timed guider reversal each
   way, then N good 300 s frames) and the steps that prove it; the runner
   refuses steps not tagged to it while it is open, unless the objective is
   recorded as met, blocked with evidence, or set aside by the owner.
2. **Progress, not health, wakes the agent.** While an objective is open,
   clear sky with no step working on it is an event: a wake-up after a set
   number of clear minutes without progress, independent of job failures.
3. **A real-mount check before a motion change is used.** A change to how
   the mount moves carries a named measurement on the real mount (here
   `guidecam.py pulse` per pier side) that must have passed since the
   change before the setting takes effect; otherwise it stays off.
4. **Tests that model the hardware's conventions independently** (ST4
   direction per side apart from the motor's), so a sign error fails.
5. **The owner's alternatives kept and raised when conditions change** (built
   since, b3cb80d and after: `--contingency cloud "..."` on the objective; a
   "cloud, contingency due" event after 10 min without clear sky and with
   nothing working on it, naming the fallback).
6. **Clear sky as a budget.** The schedule reports clear minutes spent on
   the open objective against other work, and the morning summary leads
   with the objective's result.
