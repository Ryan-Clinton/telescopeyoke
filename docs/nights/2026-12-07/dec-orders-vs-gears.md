# The indoor Dec filming set against its own motor orders (7 December 2026)

Question: on the indoor filming of 4 December (01:48, mount at home indoors,
Pixel 9 on USB, `mount.py jog dec`), how much ordered Dec movement passed
before each visible gear moved, and where was movement lost?

Evidence (all from that night, none new):
- the Pixel's 4K/30 fps video, `cache/video/dec-gears-20261204.mp4`;
- ChatGPT's per-frame gear angles from it (6 December,
  `docs/nights/2026-12-03/chatgpt-gears/dec-gear-independent-measurements.csv`,
  upper gear and lower gear, 600 frames, 6.5-26.5 s);
- the same move's board orders and 143 Dec count readings with their times
  (`cache/movesound/20261204-014807-jog.json`, readings every 0.08 s, one
  2.1 s gap while the axis stood still).

Method (`sync-orders-video.py`): the upper gear's angle fitted to the Dec
counts as a straight line (a ratio and a zero) at every time offset between
the video's clock and the order log's, 5-9 s in 5 ms steps; the offset with
the least scatter kept.

Results:
- **The clocks line up at 6.895 s** (video minus log). The scatter doubles at
  ±0.05 s and is six times larger at ±0.2 s: the offset is good to about
  ±0.05 s. The phone's file name time (01:48:02.999, phone clock) and its
  clock today (2.7 s ahead of the laptop) give about 7 s independently.
- **The upper brass gear follows the motor counts throughout**, 131.5° of
  gear per degree of Dec axis, scatter 0.65° of gear (about 18" at the axis),
  through the ordered wrong-way start (the counts went +0.115° first, the
  gear with them), both fast and slow parts, and the reversal at 11.5 s.
  At the reversal the gear's departure from the counts is -9" to +20" and
  at most about 50" at any moment of the move.
- So between the board's counts and the upper brass gear (the motor, any
  gearing inside it, the black pinion and its mesh with the upper gear)
  **no more than about 50" is lost** in this move: not the 450-600" being
  looked for. The motor's open-loop counts are what it was ordered; the
  upper gear turning with them is measured.
- The lower brass gear lags the upper by 1.8° at the reversal growing to
  3.1-3.4° (of the upper gear), about 85-95" at the axis, as found on
  6 December.
- The rest of the 450-600" is therefore after the lower brass gear: the
  worm and the wheel, the worm's end float (the thrust bearing was out),
  or the head itself (the up-down bolts were slack at the time, but the
  5 December test had them tight and still lost 569"). Which: not settled;
  none of it is in shot.

Limits: one move, at home, Dec only, unloaded tube near the pole. The upper
gear is the idler the black pinion drives (from the photo and the owner's
description); the pinion itself is out of shot, so a loss between the
motor and the pinion that the pinion's mesh exactly gives back cannot
happen, but the measurement is of the upper gear, not the pinion. The
webcam and microphone recordings of the same move were not used: the
webcam saw no movement (`seen_moving` empty).

Why the order log went unused until now: `movesound.py` kept it beside the
recording, but `dec-drive.md` named only the video, and every later analysis
(6 December, ChatGPT's and this morning's) started from the video. It is now
named in `dec-drive.md`, here, and in `docs/validation.md`.
