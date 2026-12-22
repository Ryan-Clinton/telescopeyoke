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
| 14 Dec 19:31 | -17,058 | LED focusing on 12 December, left at -25,300: 8,242 from star focus |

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
2. `./ty focuser move 2048` (in), the mm again; four times. Gives half-steps per
   mm (by eye so far: 2,048 is about 5 mm) and whether each move is equal.
3. The same four back out, stopping 200 short of the stop. The same mm at the
   same count means no steps are lost inside the travel; a difference is the
   focuser's own.
4. The next star focus gives its distance from the stop in counts, so the
   travel left either side.

## Focusing on a scene or a light since then

`./ty landmark sharpen NAME` (`landmark.nudge`): a small move, a look, on while
it improves, then quarter steps; 100 half-steps a move on a scene, 50 on a
light. A light is judged by its own width on an exposure that does not burn it
out. No move is added to take up slack: the way back to the best is by what is
seen. It never widens the search by itself, and unchanged looks only end that
way: they are not taken as the stop, since slack, a slip or a stalled motor
looks the same.

The evening's first version was slow and wrong: it moved 500 out and 500 in
before every look (about 18,600 half-steps ordered for a change of 600) and
used the scene's sharpness, which scored the LED in focus below the LED as a
ring. Frames: telescopeyoke-logs, `focus-2026-12-12/small-step`.

| Run on the LED, 12 December | Looks | Time | Width of the LED |
|---|---|---|---|
| 18:55, first version | 18 | 96 s | not measured on one exposure |
| 19:01, this version | 9 | 9 s | 31.8 px to 25.7 px |

The width fell 31.8, 28.3, 25.7, then stayed within 0.3 px for the next 100
ordered half-steps. That sudden halt looks more like the drawtube not moving
than a best focus, which would level off gradually. Not established: nobody
was at the drawtube.
