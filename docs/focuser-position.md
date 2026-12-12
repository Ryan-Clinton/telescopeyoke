# The focuser's count and the drawtube's real place

12 December 2026. Why the kept count and the drawtube disagreed, from the kept
focus log (`183m/cache/focus-log.jsonl`) and sweeps (`cache/dec-lash/*-sharpen.json`).
Minus is out on this rig. The motor has no encoder: the count is steps ordered.

## Established

- On 12 December the drawtube was against its fully out stop (the owner, at the
  telescope) after the motor had been ordered on outward. The picture did not
  change from -24,127 to -27,127: 3,000 ordered steps, no movement.
- No code knew of the stop, and the sweep's default was 3,000 either side.

## Star focus by the count, and the sweeps

| When | Star focus | Between |
|---|---|---|
| 20 Nov 19:59 | +190 | |
| 21 Nov 04:56 | +682 | one night, no landmark sweeps |
| 22 Nov 19:52 | +2,110 | no landmark sweeps |
| 28 Nov 18:47 | +3,721 | no landmark sweeps |
| 1 Dec 23:16 | +6,526 | no landmark sweeps |
| 5 Dec 21:39 | +1,693 | hand-ordered moves on 3 December |
| 12 Dec 17:09 | -11,735 | eleven landmark sweeps, 6 to 9 December, as far out as -19,997 |

## What follows

- **6 to 12 December, -13,400: probably the stop.** With stars at +1,693 the
  stop was near -10,600 (if it is 30 mm past star focus); sweeps on 8 and 9
  December were ordered to -13,197, -14,097, -15,697 and -19,997. Steps ordered
  outward against a stop push the count negative, which is the way it went.
  Inferred from the records, not seen at the time.
- **20 November to 1 December, +6,300: not this.** The first landmark sweep was
  on 6 December, and the outward stop moves the count the other way. Cause
  unknown: steps lost inside the travel, the inner end, or work on the camera
  train. So the focuser is not cleared of a fault of its own.
- **Tonight, about 4,000: not settled.** 8,192 in from the LED's kept focus
  landed near star focus (HFR 3.5, 70 from best), but 8,192 back out did not
  return to the LED's focus. Steps lost on the way out, or on the sweeps.

## Not known, and how to measure it (daylight, about ten minutes, a ruler)

1. Drawtube out, in mm, at the fully out stop.
2. `./focuser.py move 2048` (in), the mm again; four times. Gives half-steps per
   mm (by eye so far: 2,048 is about 5 mm) and whether each move is equal.
3. The same four back out, stopping 200 short of the stop. The same mm at the
   same count means no steps are lost inside the travel; a difference is the
   focuser's own.
4. The next star focus gives its distance from the stop in counts, so the
   travel left either side.

## Focusing on a scene since then

`./landmark.py sharpen NAME` goes 100 half-steps either side, follows the
improvement, and refines by 25. Flat at 100, it tries 200 and 400, then stops
and says nothing is measurable. Each look is arrived at from 500 further out:
in the 18:39 sweep one count read 33.5 going out and 42.7 coming in, and about
500 counts separated the two passes (one sweep; a change in the light is not
ruled out). First use, 12 December 18:52 on the LED from the stop: eight looks
within 100 half-steps, sharper all the way out, ending at the limit (-23,800).
Corrected 18:55: the score and the 500 take-up both kept it short of the LED's focus, which is within 500 of the stop;
the owner had also moved the drawtube in by hand before that limit was set. Frames: telescopeyoke-logs, `focus-2026-12-12/small-step`.
