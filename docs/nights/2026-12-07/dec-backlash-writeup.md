# EQ3 Pro Dec backlash: what one evening's measurements found (7 Dec 2026)

**Setup.** An EQ3 Pro (SynScan, driven over USB), with a 150 mm Newtonian and a mono camera at 1.47"/px. The target was a small fixed light a long way off, so any movement of its image is the mount moving. Every Dec move was commanded by speed and time (mostly 120"/s), and the motor board's counts were read back each time. Movement is measured two ways: along the Dec direction (worked out from fully engaged moves both ways, which lie 180° apart) and across it. RA tracking was off throughout. Earlier the same day the Dec motor was taken off, the worm mesh tightened a little and the balance redone.

"Lost" means motor travel that produced no movement at the tube after a reversal. "Wrong way" means the tube moving *against* the new direction just after a reversal.

## 1. Lost motion and balance

The test: 16 moves of 60" one way, then 16 back, with pictures between, twice. A known weight was strapped 25 cm from the Dec axis, at the front or back of the tube.

| Load | Lost reversing to minus / plus | Wrong way, minus / plus |
|---|---|---|
| Balanced | 475–479 / 501" | 20–33 / 6" |
| Balanced, repeated later | 535–544 / 534" | 40–43 / 4" |
| 300 g front | 514–521 / 525" | 35 / 6" |
| 600 g front | 507–532 / 533" | 46–52 / 3–4" |
| 300 g back | 553–567 / 548" | 20–21 / 4" |
| 600 g back | 573–578 / 579" | 12 / 4.5" |

- **About 500–580" is lost at every load.** Balance changes it by only tens of arcseconds, about the same as the scatter between the two balanced runs (about 50").
- **The wrong-way swing is one-sided:** 12–52" reversing to minus, 3–6" (noise) reversing to plus. It shrinks as the back gets heavier.
- **Moving 600 g from back to front, with the motors stopped, moved the image about 1,100".** That's the play taking up under the weight alone.

## 2. Holding still and repeatability

- **Stopped inside the slack:** nothing moves over 30 s. There's no creep or slow relaxation.
- **Take-up is gradual:** about 465" of a 720" reversal is lost, the same both ways.
- **Out and back inside the slack** (120, 240 and 360"): it returns to within about 1". The slack is repeatable and nothing slips.

## 3. Does the way the motor is driven matter?

Load one way, then reverse 720" in one of three ways: one continuous move, 12 quick steps (0.2 s apart) or 12 paused steps (3 s apart). Each was done twice, starting from each side.

| Reversing to | Continuous | Quick steps | Paused steps |
|---|---|---|---|
| Minus | 15–17" wrong way | 12–15" | 19–20" |
| Plus | about 3" | about 2" | about 3" |

- **The swing is there however the motor is driven.** It isn't a start/stop effect.
- **The steps ended about 40" further than the continuous move.** The motor counts show they overshot by about the same, so that's the motor, not the gears.

## 4. Along against across, by motor travel (reversing to minus, paused steps)

| Motor reversed | Along (+ = wrong way) | Across |
|---|---|---|
| 63" | +13" | 0" |
| 126" | +20" (peak) | −2" |
| 252" | +10" | −12" |
| 378" | −2" | −21" |
| 504" | −35" | −33" |
| 630" | −135" | −45" |
| 756" | −254" | −53" |

- **The wrong-way swing comes first and peaks early. The sideways shift starts after it** and grows steadily through the take-up.
- **The sideways shift reverses on the opposite reversal** and is absent once the drive is fully engaged.
- **The ratio of sideways to along changes through the take-up,** so a fixed camera-angle error can't produce it.

## 5. Does the run-up before the reversal matter?

Continuous run-ups of 60–1,200" past engagement, then a paused-step reversal to minus, two trials each:

| Run-up | Peak wrong way | At motor travel | Most sideways | Engaged by |
|---|---|---|---|---|
| 60" | 17.4, 17.0" | 126" | 51" | 630" |
| 120" | 17.2, 16.3" | 126" | 48–49" | 567" |
| 300" | 13.2, 13.5" | 126" | 50–51" | — |
| 600" | 13.9, 11.0" | 126" | 52–53" | 630" |
| 1,200" | 12.1, 12.7" | 126" | 55–56" | 630" |

"—" means engagement came after the measured range, not that it never came.

- **A longer run-up gives slightly less swing, then it levels off.** It doesn't build up.
- **The peak is always at 126" of motor travel, in all 10 trials.**
- **The sideways shift stays about 50" whatever the run-up.**

## 6. The one that doesn't fit

The test in section 1, repeated exactly, gave 45" and 38" wrong way (the earlier run gave 40–44"). I measured the repeat's frames again with the method from sections 3–5, and it agrees, so the measuring method isn't the cause. The difference is the run-up:
- section 1 steps up to the reversal (moves of 60" with pauses of a few seconds);
- sections 3–5 make the run-up in one continuous move.

A test with the run-up made in steps, everything else as in sections 3–5, is running now. *Result to follow.*

## What it points to (not yet proven)

Facts:
- about 500–580" of repeatable lost motion that doesn't slip and doesn't creep;
- a wrong-way swing on one reversal direction only, peaking at a fixed point early in the take-up;
- a sideways shift of about 50" during take-up only, reversing with direction.

**The worm and its carrier seem the likeliest place, not the teeth alone**, perhaps through worm shaft end float or the block or bearing housing rocking. From a video of the gears taken earlier, the motor and the first spur stage follow the motor counts to within about 50", so the motor and spur gears don't look like where the bulk goes.

Next is a physical check: with the motor reversing, watch the worm shaft's ends and the block against a fixed reference, or a dial gauge. Nothing gets adjusted until it's known which part moves.

Comments welcome, especially from anyone who has seen a sideways shift like this on an EQ3/EQ5 Dec worm.
