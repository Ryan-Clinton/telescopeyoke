# Dec after its service: 1 December 2026, for outside review

Nothing here has been resolved. Measured is kept apart from inferred.

## Question

Commanded small Dec moves turn the tube by a tenth to a fifth of what was
commanded, smoothly, both ways. Why, and what is the quickest test that
separates the candidates?

## The rig

Sky-Watcher EQ3 Pro on its own motor board (Wi-Fi adapter, no handset), 150P
Newtonian. Open loop: the board counts steps and cannot say whether the shaft
turned. Readings are main-camera plate solves; per-reading scatter about 1-2".

## What was done to the Dec axis

- 20 November, before: east of the meridian south moved nothing, north stuck
  then jumped 20-50"; west, at most about 17" moved for 403" commanded.
- 30 November: worm cleaned and re-greased (it felt crunchy, the end plug was
  too tight), plug set just short of tight; the owner found no worm end-play
  before that; clutch found covered in grease and cleaned; a thrust bearing
  fitted (taken out again on 3 December: [dec-drive.md](../2026-12-03/dec-drive.md)) (a shim was also available: not recorded whether fitted). The motor
  mounting hole would not line up at first. A 5 degree move each way sounded smooth.
- 1 December, about 21:15: the small Allen screw between the worm block's bolts
  backed off and the bolts snugged; by the owner's feel the tube was then rock
  solid. Dec went 44 degrees home, 5 degrees out and back by the motor counts.

## Pulse tests (`./mount.py dectest`)

Each pulse: fixed rate 7.5"/s for 1.5 s (about 11.2"), a plate solve after it,
drift taken off. All on the east side. The west side was not tested.
Commanded figures are rate times time: **the board's Dec count was not logged
per pulse**, so whether the motor was really ordered 11" is not proven tonight
(on 19 November the board counted 35.7" in 5 s each way, through ST4).

### A: near vertical (altitude 79, NGC 869, Dec +57), before adjustment, 12 each way

Natural drift -0.04"/s (taken off every reading). Dec moved per pulse, arcsec, in order:

- motor plus (12 pulses, about 134" commanded, -2.4" measured): -0.3, -0.8, -2.8, -2.3, -5.4, -2.7, -0.4, +1.6, +3.9, +2.5, +1.6, +2.7
- motor minus (12 pulses, about 134" commanded, +3.2" measured): +2.5, +0.7, +1.2, +0.3, +0.7, +0.8, -0.0, -1.9, +0.2, -0.5, +0.1, -0.9

### B: same place, 40 each way

Natural drift +0.06"/s (taken off every reading). Dec moved per pulse, arcsec, in order:

- motor plus (40 pulses, about 448" commanded, +32.0" measured): +0.3, -0.5, -0.5, -0.2, +0.1, -0.7, -1.0, +1.9, +0.6, +1.6, -0.3, +1.0, -0.2, +0.7, +1.2, +0.0, +1.2, -0.2, +1.7, +0.6, +0.1, +1.8, +0.7, +0.9, +2.0, +0.3, +1.0, +0.6, +1.1, +1.0, +1.1, +1.5, +0.8, +1.0, +2.3, +0.9, +1.1, +2.4, +1.3, +2.8
- motor minus (40 pulses, about 448" commanded, -35.8" measured): +3.7, +0.3, +3.3, +1.8, +1.4, -0.3, +0.2, +0.2, +0.4, -1.3, -0.9, -1.2, -1.5, -1.8, -0.8, -1.7, -1.9, -1.7, -1.6, -1.0, -2.0, +0.6, -2.2, -1.4, -2.2, -2.0, -0.7, -1.7, -1.3, -1.3, -1.5, -2.2, -1.3, -1.5, -2.1, -1.1, -0.1, -3.6, -0.8, -3.0

### C: Capella, altitude about 52, Dec +46, 25 each way

Natural drift +0.22"/s (taken off every reading). Dec moved per pulse, arcsec, in order:

- motor plus (25 pulses, about 280" commanded, +31.1" measured): +1.1, +0.7, +1.1, +0.5, +2.2, +2.5, +0.8, +1.4, +2.3, +0.8, +1.6, +1.0, +1.1, +1.9, +0.6, +1.1, -0.3, +2.3, +0.7, +1.2, +1.2, +1.4, +1.0, +1.6, +1.3
- motor minus (25 pulses, about 280" commanded, -30.7" measured): +4.7, +0.0, +1.6, +0.5, +0.9, -0.5, -1.2, -1.3, -1.2, -0.5, -2.1, -1.7, -2.2, -1.7, -2.4, -2.1, -2.3, -2.9, -2.3, -3.3, -0.2, -3.0, -2.8, -2.6, -2.1

### D: Capella, after the worm mesh screw and block bolts were adjusted by hand and the tube felt rock solid, 15 each way

Natural drift +0.14"/s (taken off every reading). Dec moved per pulse, arcsec, in order:

- motor plus (15 pulses, about 168" commanded, +4.5" measured): +1.0, +0.1, +0.6, -1.6, -0.6, -1.7, -4.0, -0.2, +1.7, +1.8, +1.9, +1.1, +1.1, +1.5, +1.8
- motor minus (15 pulses, about 168" commanded, -7.9" measured): +1.6, +0.6, +0.9, +1.1, +1.5, +0.5, +0.9, -1.3, -1.0, -2.7, -1.4, -1.3, -2.8, -2.0, -2.5

## Larger moves, the same evening

- `findhome`, 8 places at Dec +40 both sides: fits home (-1.89 RA, +1.75 Dec
  degrees) to 0.03 degrees, uncertainty 0.01.
- GoTo after home recorded: Dec off 14', then 0.5', then 0.3' (corrections made).
- 21:07, before the adjustment, corrections at Capella left Dec off -2.5',
  -2.6', -2.3', -0.9': two corrections did almost nothing, then it moved.
- One correction at 21:01 left a 20' error (mostly RA) exactly as it was;
  repeating the GoTo cured it. Cause unknown.
- After the adjustment, first solve from home (44 degrees in Dec): 1.1' in hour
  angle, -0.9' in Dec.

## Not measured

- **Backlash (the slack on a reversal) as a figure.** The tests give a floor:
  about 450" (7.5') commanded in one direction (B) without a full-rate move.
  Nothing has shown the tube ever following a pulse at full rate.
- Small position moves (GoTo mode) there and back. Tried twice: `solve.py` gave
  no answer in 60 s, and the repeat GoTo pair was invalid because the second
  star's GoTo printed nothing.
- Fixed-rate pulses faster than 7.5"/s; the board's counts around a pulse;
  the Dec shaft itself, by eye; west of the meridian.

## Candidates (inferred, none shown)

1. Large lost motion (worm, wheel mesh, worm axial play, spur gears): the
   tube creeps on friction until the slack is gone. Against: rock solid by hand
   after D, with the readings unchanged.
2. The motor or worm not turning properly at guide-rate speed but fine at slew
   speed (torque, mesh after the refit, drag from the bearing or plug).
3. The commanded pulse is smaller than 11" through this path (`Mount.pulse` to
   `DirectHandset`, the board's speed setting, starts and stops in 1.5 s).
   Against: 20 November used the same command and saw 20-50" jumps.
4. Springiness: the axis winds up and creeps back, so the solve a few
   seconds later sees part of each move. The readings per pulse are smooth and symmetric.

## The tests I would do next, cheapest first

1. Log the board's Dec count before and after each pulse (separates 3).
2. The same 11" as a position move, there and back (separates 2 from 1).
3. One long 60-120 s one-way pulse train, then reverse: the full slack.
4. West of the meridian.
5. By daylight: watch the motor gear and worm shaft during a pulse train.
