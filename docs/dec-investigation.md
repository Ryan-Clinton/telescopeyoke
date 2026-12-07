# The Dec drive's lost motion: where the investigation stands

The one current account. Read it before proposing any Dec work; the dated
night files keep the history, and where they disagree with this page, this
page wins. Keep it up to date as results come in. Last revised 7 December
2026, from ChatGPT's consolidated reassessment of the same day, checked
against the repository point by point (where it differed, the record is
followed and the difference noted).

## The fault

Since the 30 November service, every Dec reversal loses about 450-600" of
ordered movement before the tube follows: a dead zone, then progressive
engagement, then about 1:1. Small corrections first swing 5-25" the wrong
way. One-way moves after the slack is taken up are fine. Guiding is north
only meanwhile.

## 1. Physical work already done

| When | What | Result | Record |
|---|---|---|---|
| 19-20 Nov | Dec clutch tightened | the slipping stopped | [dec-slack](nights/2026-11-19/dec-slack.md) |
| 30 Nov | worm cleaned and re-greased; end plug was too tight (crunchy), set just short of tight; no worm end play felt (before the plug was set); clutch degreased; main-axis thrust bearing fitted | turns both ways | [dec-after-service](nights/2026-12-01/dec-after-service.md) |
| 1 Dec | worm block: the Allen screw between its bolts backed off, bolts snugged | "rock solid" by feel; 460-570" lost | same |
| 3 Dec | whole Dec drive stripped and rebuilt "nice and loose but not too loose"; thrust bearing taken out again; motor-to-train backlash nearly removed, a little left | GoTos quiet; 540" lost (4 Dec) | [dec-drive](nights/2026-12-03/dec-drive.md) |
| 3-6 Dec | upper brass gear (idler on a stud in a slot) pushed into mesh each time it was refitted | | same |
| 4 Dec, 02:03 | up-down (latitude) bolts found slack (about 1 mm of rock), tightened | 569" lost after (5 Dec) | same |
| 6 Dec | Dec motor off the mount, shaft turned by hand | 30-60°, unpowered: see 4 | same |
| 7 Dec, ~11:50 | motor off: "wiggle in 2 places"; give between the black gear and the brass (upper) gear taken out; the middle push screw loosened, which lets the outer bolts set the worm deeper in the wheel (a tighter mesh) | to measure (section 8) | owner-rig |
| 4 Dec, 01:43-02:05 | indoor filming, Pixel on USB, Claude driving | recovered 7 Dec | [dec-orders-vs-gears](nights/2026-12-07/dec-orders-vs-gears.md) |

Not to be proposed again as if undone. A repeat must answer a named open
question. Note: the "no end play" check is from 30 November, **before** the
3 December rebuild loosened things; the worm's end play has not been felt
since (ChatGPT's list has it as current: not on record).

## 2. Measurements

| Date | How | Result | Record |
|---|---|---|---|
| 10 Nov | guider calibration | at least 90", the test too short for the whole | dec-slack |
| 20 Nov | small Dec moves | sticking then 20-50" jumps | dec-after-service |
| 1 Dec | `dectest` on stars, east | about 450" ordered without full engagement | same |
| 4 Dec | `landmark.py lash` on a fixed light, 2 rounds | about 540" all four legs; then 58" per 61" | dec-drive, validation.md |
| 4 Dec | indoor video, two brass gears | both turn, start and stop together once engaged | dec-drive |
| 5 Dec 19:29 | `dectest --pulses 60` on a star, bolts tight | 569" of 672" lost on reversal | owner-rig |
| 6 Dec 01:28-01:58 | reversals at 30, 60, 120"/s on IC 405 | 529-542" into minus, 436-473" into plus, at every speed; a leg the same way as the last engages at once | [fast-dec-reversal](nights/2026-12-05/fast-dec-reversal.md) |
| 6 Dec, day | `landmark.py reversal --target 2` | settles within 0.04-3.6"; first swings 5-25" the wrong way; the swing grew with the fast move's time (15-25" at 60"/s) | owner-rig, `cache/dec-lash`, landmark.py |
| 6 Dec | ChatGPT's per-frame analysis of the indoor video | the lower brass gear lags the upper by 2.75-3.55° of the upper at each start and reversal | `nights/2026-12-03/chatgpt-gears/` |
| 7 Dec | that video set against its own logged orders and counts (offset ±0.05 s) | upper brass gear follows the counts within about 18" rms, at most about 50", through the reversal; lower gear 85-95" behind it | dec-orders-vs-gears |
| 7 Dec 12:53 | `landmark.py lash adtbox --rate 120 --pulses 30 --pulse 30`, after the two mesh changes, against 6 Dec 15:22 the same way, both reprocessed by `lash_leg` (counted motion) | lost 399-412" (was 407-419"); engaged after 14-17 moves (was 18-20); dead 5 moves (was 4); wrong way 71-98" (was 22-32"); 1:1 after. The old single figure (270" against 330-390") overstated the change | `cache/dec-lash/20261207-125315.json`, `20261206-152245.json` |
| 7 Dec 12:56-13:04 | `landmark.py reversal --target 2 --blind 200 200`, stopped by the owner after 1 of 4 | 412" counted, 87.5" the wrong way after the fast move, 322 s to reach 2"; the blind figure was not taken from the lash run | `20261207-125321-reversal.jsonl` |

## 3. Established

- The lost motion is about 450-600", repeatable, the same at 30-120"/s, on
  stars as on daytime targets, and only on a true reversal.
- Once engaged, the tube follows the motor about 1:1.
- Between the motor's counts and the upper brass gear: at most about 50"
  (one move, see limits). Between the two brass gears: about 85-95".
- So several hundred arcseconds (roughly 400" or more) are lost after the
  lower brass gear. The budget mixes separate experiments; it is not one
  simultaneous measurement of the whole train.

## 4. Ruled out, weakened, explained

| Hypothesis | Verdict | Evidence, and its limit |
|---|---|---|
| tests too short | ruled out | longer tests reach full engagement |
| wrong motor scaling | unlikely | about 1:1 once engaged |
| the slack set by speed | ruled out | same loss at 30, 60, 120"/s |
| daytime image tracking or near-target parallax | ruled out as the whole | the same on stars |
| loose up-down bolts as the main cause | ruled out as main | 569" with them tight (they may have added some on 4 Dec) |
| the motor, its pinion, or the pinion's mesh as the main cause | weakened, not excluded | 7 Dec sync: one 1° move at home near the pole, at seek speeds, unloaded; not at guide rate, not under the imaging load |
| the brass gears as the whole cause | ruled out for that move | 85-95" of 450-600" |
| the old seek's wrong-way start | explained | ordered by `_seek` (813d118); the gear followed the counts |
| the unpowered shaft's 30-60° proving a faulty motor | not valid | an unpowered stepper turns detent to detent; whether this motor has internal gearing is not established (owner-rig, gear train). The 6 Dec night file's "stiff through its own gearbox" reading is superseded |
| abrupt acceleration as the whole spring-back | weakened | the swing grew when the fast move was slower and longer |

## 5. Remaining suspects (after the lower brass gear)

| Suspect | For | Against | Status |
|---|---|---|---|
| worm end float | small axial play gives large angle; the 3 Dec rebuild was set "loose"; not felt since | none felt on 30 Nov, before the rebuild | open |
| worm-to-wheel mesh | after the measured gears | adjusted 1 and 3 Dec without much change | open |
| worm carrier moving | fits compliance and progressive engagement | the mount feels solid by hand | open |
| lower brass gear on its shaft | not measured | follows steadily once engaged; that it sits on the worm's shaft is itself unverified | open |
| Dec clutch | could give under changing torque | tightened, cleaned; steady once engaged | lower |
| main-axis bearing clearance | movement under load | rebuilt, feels solid | open |
| cable drag, tube flexure | elastic part | cannot make a repeatable 500" dead zone | secondary |

No single suspect leads on the evidence.

## 6. Failed or invalid, not negative results

- 4 Dec 01:57-02:04: the rock test (power on, tube rocked by hand) was never
  recorded (phone locked twice, off USB once): no result either way.
- 4 Dec: the first reading of the indoor video ("no play between the brass
  gears") missed the lag in the fast parts; corrected by ChatGPT's analysis.
- 6-7 Dec: the hold-the-brass-gear test cannot tell a gearbox from a free
  rotor; withdrawn. The arcseconds quoted from rough gear ratios before
  7 Dec (200-450") are superseded by 715:1 overall (151-302").
- 7 Dec: tooth counts from the old video: perspective-limited, not a
  result ([gear-teeth](nights/2026-12-07/gear-teeth.md)). Not needed.

## 7. Not needed now

Another general backlash survey, a motor teardown, more motor research,
tooth counting, another pass over the same indoor video, or a new camera
set-up. The existing baseline (2 and 3 above) is the comparison.

## 7a. Measurement definitions (`landmark.lash_leg`, 7 December 2026)

- dead moves: moves before the picture moved a tenth of a pulse the asked way.
- engaged move: the first of three running, each a count of at least half a
  pulse and a picture move of 80-125% of that count, the asked way.
- lost: counted motion before engagement minus the picture's motion the
  asked way (a wrong-way move adds); unknown (None) if a picture was missed
  there, with the matched-only sum beside it. Residual: the same after
  engagement (about 0 on both days).
- wrong way: the furthest the picture went the wrong way before engaging.
The older single "slack" figure (moves before the first half-due move, times
the pulse) is no longer reported; it understated the loss by 100-150".

## 7b. Software validation status (7 December 2026)

Fixed and tested by arithmetic only (`tests/test_lash_leg.py`): the lash
figures. Changed, not yet tried on the pretend mount: the reversal test's
loading (counted against the motor, no move after a missed look), its stop
rules (3" wrong way, overshoot past twice the target, 6 s flagged), and each
look said and kept as taken (087699d, 8400eeb). Not yet done: the controller
that takes its first move from current measurements and sizes each step by
the error and response (DEC-01, 02, 12), signed crossing in guider.cross
(DEC-05), one prediction for day and night through mount.dec_blind with a
mechanical change retiring the old (DEC-09), and the simulated runs at
540/270/100/20/0" with spring-back, stale predictions and missed pictures.

## 8. The next experiment

7 December 2026, the owner changed two things instead of the worm end
adjuster: the black-to-brass gear mesh (give taken out) and the worm-to-wheel
mesh (the middle push screw loosened: the worm set deeper, a tighter mesh). The nudge after was
"silky smooth". Measured the same day (section 2): the counted loss is
unchanged (about 400"), engagement comes a few moves sooner and the
wrong-way swing is three times larger. The measurements were of the two together: repeat the
6 December daylight tests on the ADT box the same way (`landmark.py lash
adtbox --rate 120 --pulses 30 --pulse 30`, then `landmark.py reversal --times
2 --blind 200 200 --target 2`, focus at -3954) and compare: dead zone, full
engagement, total lost, wrong-way swing, response once engaged. The worm end
adjuster stays the next single change if this one does not settle it. No
purchases (none before Christmas); the belt conversion stays speculative; ANS
Engineering from 5 January 2027 is still there.
