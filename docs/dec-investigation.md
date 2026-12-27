# The Dec drive's lost motion: where the investigation stands

To run these tests on your own mount: [Testing a mount without clear skies](mount-diagnostics.md).

The one current account. Read it before proposing any Dec work; the dated
night files keep the history, and where they disagree with this page, this
page wins. Keep it up to date as results come in. Where it stands now is "Current
state (13 December 2026)" and the 17 and 26 December sections; the sections before them
are the drive as it was then. Sections 1 to 9 were last revised 8 December
2026; before that 7 December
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
| 8 Dec, ~21:00 | DEC-A01 step 1: worm end plug turned "clockwise a bit" (the owner; tighter or looser not known: the next step the other way tells) | measuring (a01-cw1) | this page, section 9 |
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
| 7 Dec 19:08-21:31 | the balance series on the LED alarm (`landmark lash led --rate 120 --pulse 60 --rounds 2`, 20 moves each way, 16 for the 600 g runs; the owner balanced by hand at 17:30 with the motor off, then a sandbag 25 cm from the Dec axis; first plus leg left out, it starts inside the slack) | balanced: lost 475-479" minus, 501" plus, wrong way 20-33" minus / 6" plus. Front 300 g (0.74 N m): 514-521 / 525, wrong way 35 / 6. Front 600 g (1.47 N m): 507-532 / 533, 46-52 / 3-4. Back 300 g: 553-567 / 548, 20-21 / 4. Back 600 g: 573-578 / 579, 12 / 4.5. Engaged from moves 9-13 throughout; 1:1 after | `cache/dec-lash/`, `cache/jobs/*-{baseline,front300,back300c,back600c,front600b}-*` |
| 7 Dec 20:10-21:18 | the LED's place at the run's start, the motor counts unchanged between runs | 1970 → 2200 → 2607 px across, then off the frame, along the Dec line (about 900" in all); moving 600 g back to front moved it about 750 px (about 1100") with the motors still | the runs' `0000-start.npy` |
| 8 Dec 14:33-15:21 | DEC-A00, the baseline before the adjustment programme: `landmark lash led --rate 120 --pulse 60 --pulses 20 --rounds 6` by day on the render wall beside the LED (the LED unseen by day; kept as landmark `wall`), Wi-Fi adapter's own network; no change to the mount since 7 Dec | lost, round 1 to 6: plus (496), 520, 526, 534, 557, 563"; minus 513, 517, 539, 538, 558, 566": a steady rise of about 12" a round both ways (round 1 plus left out, as section 9 says: it starts inside the slack; mean of the other 11, 539"). Engaged from move 9-12, dead 2-6. Wrong way minus 18 → 28" (rising with it), plus 1-6". Sideways peak (across the Dec line) plus (34), 42, 41, 41, 43, 44"; minus 39, 39, 39, 41, 43, 44": rising too. Return error, each round out and back, -1 to +10". 1:1 once engaged (60-64" a move). 240 of 240 pictures matched | `cache/dec-lash/20261208-152129.json`, `cache/jobs/20261208-143248-baseline-a00b-*` |
| 8 Dec 23:28-9 Dec 00:21 | DEC-A01: the worm end plug turned "a bit" (said clockwise; the owner found on 9 Dec it was anticlockwise, which tightens it) (the owner, about 21:00), then `landmark lash led --rate 120 --pulse 60 --pulses 20 --rounds 6 --light` by night on the LED itself (A00 was the wall beside it by day), home set again 22:42 after the plug | lost, round 1 to 6: plus (36: started engaged, left out), 470, 474, 458, 464, 466"; minus 458, 465, 474, 467, 464, 482". Mean of the 11, 468" against A00's 539": 71" (13%) less. No steady rise round on round (A00 about 12" a round). Engaged from move 9 (minus), 11-12 (plus). Wrong way larger than A00: minus 56-76" (A00 18-28"), plus 14-18" (A00 1-6"). 1:1 once engaged (57-71" a move). 240 of 240 pictures matched. Day wall against night LED: not the same target. The balanced night runs on the LED on 7 December lost 475-501" and 534-544" (run-to-run scatter about 50"), so 468" is at the low edge of that scatter, not clearly beyond it: A02 on the LED by night is the fair comparison | `cache/dec-lash/20261209-002113.json`, `cache/jobs/20261208-232804-a01-cw1m-*` |
| 9 Dec 16:33-17:22 | DEC-A01 step 2: the worm end plug turned again the same way (anticlockwise, tightening; said clockwise at the time), "about the same again" (the owner, afternoon; he had "a moment of doubt"), then `landmark lash led --rate 120 --pulse 60 --pulses 20 --rounds 6 --light` at dusk on the LED itself, now over the direct EQDIR cable (CP2102), not the Wi-Fi adapter; the LED centred and focused by hand first (focus -19997) | lost, round 1 to 6: plus (423, left out), 457, 463, 469, 482, 485"; minus 467, 476, 480, 483, 486, 490". Mean of the 11, 476" against A01's 468": no change (inside the ~50" run-to-run scatter). Rising again round on round, about 4" a leg (A00 rose too; A01 did not). Engaged from move 11-12. **Wrong way much smaller**: minus 19-22" (A01 56-76"), plus 3-4" (A01 14-18"). 1:1 once engaged. 240 of 240 pictures matched. Read: the second turn took out most of the reversal's wrong-way swing, not the lost motion; the lost motion is not the end plug's | `cache/dec-lash/20261209-172251.json`, `cache/jobs/20261209-163319-a02-c048f7` |
| 9 Dec 17:36-18:06 | DEC-A01 step 3: the plug turned the other way (clockwise), which loosened it, "really really loose" by the owner's feel after; the same test, stopped part way | lost about 728-748"; wrong way 45-50"; engaged from move 16-19. Loosening the plug added about 260" of lost motion, so the plug does govern it, against step 2's reading | `cache/dec-lash/` (9 Dec 17:36 run) |
| 9 Dec ~18:10-18:44 | DEC-A01 firm: the plug given "a good tighten" (anticlockwise) by the owner; `lash` 2 rounds of 15 on the LED (plug-q1), then a fast check (600"/s, 300" moves) and guide-speed moves (7.5"/s, 30") | lost 367-381" (best yet); wrong way 0.4-5.6"; engaged from move 8-10. Fast check: 291-295" for each 306" counted, no skipped steps, lost 334-339". Guide speed, engaged: 16-38" a 30" move (mean 27.8", sd 5.6"), no baseline to judge drag by. Parked for rain. To do: the full 240-move test at this setting, untouched repeats, a guide-speed baseline (`docs/agents/owner-jobs.md`) | `cache/dec-lash/` (9 Dec 18:10-18:40 runs) |
| 7 Dec 12:56-13:04 | `landmark.py reversal --target 2 --blind 200 200`, stopped by the owner after 1 of 4 | 412" counted, 87.5" the wrong way after the fast move, 322 s to reach 2"; the blind figure was not taken from the lash run | `20261207-125321-reversal.jsonl` |

Evening of 7 December (21:50-23:50, on the LED; `landmark.py methods`, full
figures in the outside report, https://ryanclinton.uk/astro/2026-12-07-dec-backlash-investigation/
sections 7-9): the same reversal driven continuously, in quick steps and in
paused steps gave a wrong-way swing of 12-21" (0.5 s, then 0.2 s looks),
against 38-45" from `lash`'s stepped test repeated exactly. Continuous
run-ups of 60-1,200" first: the swing falls slightly (17 → 12") then levels,
peaking always at 126" of motor travel; sideways 48-56". Run-up made as
`lash` makes it (`methods --stepped`, 16 x 60" with 5 s pauses): 8-16".
So the run-up is not the difference; the measurement (from the frame
before against one reference look, 2 s against 0.2-0.5 s exposures, the
second picture after each move) is the open question. Kept in
`cache/dec-lash/*-methods.jsonl`; report data and `make_report.py` in
`docs/nights/2026-12-07/dec-report/`.

## 3. Established

- The lost motion is about 450-600", repeatable, the same at 30-120"/s, on
  stars as on daytime targets, and only on a true reversal.
- Once engaged, the tube follows the motor about 1:1.
- Between the motor's counts and the upper brass gear: at most about 50"
  (one move, see limits). Between the two brass gears: about 85-95".
- So several hundred arcseconds (roughly 400" or more) are lost after the
  lower brass gear. The budget mixes separate experiments; it is not one
  simultaneous measurement of the whole train.
- Balance (7 December, LED alarm, section 2): the lost motion is about 480"
  balanced and is never removed by load; load adds up to about 100", more
  with the weight behind. The wrong-way swing going motor-minus follows the
  load's side, 12" (600 g behind) to about 50" (600 g in front); going plus
  it stays 3-6". Balance is not the cause and not the cure. No more weight
  tests.
- Moving the load moves the tube within the slack with the motors still
  (about 1100" for 600 g from back to front): the tube is not held between
  the stops of the slack; it rests where the load puts it.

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

No single suspect leads on the evidence. The balance series (section 3)
favours something that moves with the load's direction: worm end float and
the worm carrier first (a tube pulling one way pushes the worm along its
shaft or rocks its block); checked before any adjustment, one change at a
time.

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

## 8. The next experiments: fault isolation (7 December 2026, 21:45)

The balance investigation ends with the balanced repeat. From here the aim is
where the motion is lost, not more backlash figures; a decision tree, each
branch stopped when a hypothesis is eliminated.

Needing no one (queued that night on the LED):
- DEC-M01 `landmark.py hold --way-dec 1`, then `-1`: loaded the same way from
  the same count, then 0 (control), 60, 120, 240, 360, 480, 720" against it,
  the motor stopped, the light followed 30 s. Does it move after the motor stops?
- DEC-M02 `landmark.py hold --sizes 120,240,360 --loops 3`: out and back inside
  the slack; does the same count give the same place?
- DEC-M07 (pointing-dependent loss): only when a second target is reachable.

Needing the owner, in this order, one change at a time, measured before and after:
- DEC-M03 phone on the gears and worm shaft end, filmed during a lash run.
- DEC-M04 worm shaft end float (dial gauge if one is to hand; else phone close-up
  against a fixed reference).
- DEC-M05 motor off, worm turned by hand, the LED measured: splits upstream from
  worm-wheel-axis.
- DEC-M06 where the play is with power off: housing, shaft, saddle, tube, camera.

Not now: more balance tests, speed repeats, tightening several screws at
once, the motor's insides, new grease, buying the belt parts, software that
hides the fault.

## 9. The adjustment programme (8 December 2026)

From ChatGPT's revised plan of 8 December, checked against this page. It
follows section 8's isolation tests: once DEC-M01/M02 have run, each
adjustable part of the Dec drive is characterised on its own, the owner
making each adjustment and the measuring and deciding done here.

**The order** (labelled DEC-A, apart from section 8's DEC-M):

| Test | Part | What is explored |
|---|---|---|
| DEC-A01 | worm end plug (end float) | progressively tighter, then looser |
| DEC-A02 | worm-to-wheel mesh (middle push screw) | progressively looser and tighter |
| DEC-A03 | worm carrier | seating and its bolts checked and corrected, measured after |
| DEC-A04 | lower brass gear | its securing screw checked; gear-to-shaft movement |
| DEC-A05 | brass idler | gear clearance |
| DEC-A06 | motor mounting | motor gear clearance, if separately adjustable |
| DEC-A07 | Dec axis bearing preload | tighter and looser |

End float first: independently adjustable, not felt since the 3 December
rebuild, and once found too tight (30 November). The idler (A05) sits in a
slot between two meshes: moving it may change both, so A05 and A06 are not
assumed independent until shown to be.

**For each part:** measure the current setting; the owner makes one small
adjustment and says when done; measure; carry on in that direction while it
helps, then try the other way where safe; keep the best safe setting as the
baseline for the next part. No restoring the original between steps, no
fixed count of settings, one part at a time. The carrier and the securing
screws are checked and corrected, never run deliberately loose, and no
bearing is run over-tight.

**How long a test needs to be** (worked out 9 December 2026 from the three full LED/wall runs, A00, A01 and A01 step 2, each 12 legs of 20 moves):
- Wrong-way swing: the same within a few arcseconds every leg of a run (step 2: minus 18.7-21.5", plus 2.8-3.5"), so two rounds settle it.
- Lost motion: the first 3 legs against all 11 were 12" out on average, 23" at worst; the first 5, 8" and 16". Most of that is the figure creeping up within a run (0.7-5.6" a leg), so a short test reads low, and the creep is itself something to measure.
- Engagement came at move 9-12 in every leg: 15 moves a leg would cover it.
- Not yet known: the noise between runs with nothing touched. The 32" spread across these three runs includes two adjustments. Until a set of untouched back-to-back runs measures that noise, a short test cannot be judged against it, and nor can several short runs against one long one.
- Plan: after the plug series, one dry cloudy evening of untouched runs back to back (a take-up move, then 2 rounds of 15 moves, about 12 min each, repeated, with one full run among them). If the untouched short runs agree within the size of change worth finding, the short run becomes the screening test, with the full run kept to confirm a setting. A test that stops itself once its figures have settled is worth building only after that.

**After each adjustment, before measuring:** `landmark.py acquire led --find` (looks out to 8° RA and 3° Dec from the readings, follows the LED's map, measures the axes' mapping there, centres the light and confirms it is the LED before keeping anything; not yet proven on the mount, 8 December 2026). If it fails (it holds what is queued after it, and changes nothing), the troubleshoot skill: `./ty diagnose`, then `landmark.py scan`. LED runs use `lash --light`, which refuses rather than measuring the scene.

**Each setting's measurement:** at least ten valid reversals, five each way,
more if they scatter:

    ./ty landmark lash led --rate 120 --pulse 60 --pulses 20 --rounds 6

12 legs; the first is left out (it starts inside the slack). Balance, start
position, rate, exposure and focus stay the same through a part's series.
From `lash_leg` (7a), per leg and as the spread across legs: lost motion,
wrong-way peak, sideways peak, moves to full engagement, ratio once engaged,
return-position error; the whole curves are kept, not only the figures, and
a chart per part compares the settings. The decision rests on the spread
across reversals, not one leg.

**Baseline drift to allow for.** ChatGPT's recalculation of the 7 December
balanced runs gives means of about 477, 540 and 562" into minus across three
nominally balanced runs (the 477" is in section 2; the other two are its
figures, not yet checked here), and the LED's starting place moved about
900" across the series (section 2). A change smaller than that spread is
not a result: repeat the current setting first when in doubt.

**Its reading of 7 December's two changes** (section 2's figures, with
sideways added from its recalculation, not yet checked here): lost motion
unchanged (about 412 to 406"), wrong-way swing three times larger (27 to
82"), sideways peak down about a third (42 to 28"), engagement sooner
(18-20 to 14-17 moves). The two changes may have acted on different parts
of the fault; DEC-A01 and A02 separate them.

**The baseline (DEC-A00, 8 December, section 2).** The lost motion rose
round by round within one run, about 13" a round, the same both ways
(496 → 563" plus, 513 → 566" minus), with nothing touched. The same rise is in
7 December's balanced runs (477 → 540 → 562"). So the drift is a trend with
use, not scatter: something settles, creeps or warms as the axis is worked
back and forth. Until it is understood, each setting is compared round for
round with the baseline (round 1 with round 1) as well as by its mean, and
the trend itself is a figure to compare: an adjustment that stops it says
where it is, though it would not prove that part alone is at fault. Use and
time rose together in the run, so it cannot yet say whether the rise is
wear-in with reversals, warming, or a part walking and staying put. The rests
between settings answer part of it for nothing: each run's first round,
against the round before the rest, says whether the rise kept or reset (the
adjustment in between confounds it; the rest's length is recorded with each
run). From 8 December `lash` also keeps each move's motion across the Dec line
(`across_arcsec`), each leg's sideways peak and each round's return error.

The owner's part: the adjustment, done safely, and saying it is done. No new
measuring equipment and no new test framework unless the existing commands
cannot take a measurement.

**Compensation, after the adjustments (8 December).** Gary (an EQ3 owner,
the owner's contact) holds that EQ3 backlash differs with every position
of the gears, so fixed or position-mapped compensation will not hold
(a slipped or released clutch loses any map), and taking up a large slack
fast shakes the tube; PEC is the RA worm's error, not this. Agreed for
fixed and mapped compensation: neither is pursued. The adaptive controller
of 7b (each step sized from the camera's own measurements, no gear map) is
not dropped but deferred: it is judged on what is left after the
adjustment programme, which may be far less than 500". Speed as the cause
of the wrong-way swing is not established: on 6 December the swing grew
with the fast move's duration (15-25" at 60"/s), and it tripled after the
7 December mesh change. North-only guiding stays meanwhile, a workaround.
DEC-M07 (does the loss change with where the tube points) gains weight
from his account and stays; after the best settings are found, the axis is
also checked for binding across its range.

### Before the balance series (7 December, earlier)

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

## On the sky, 14 December 2026: north-only guiding after the shims

The first guiding since the work of 7 to 13 December. Setting on the mount: the
one left at 02:02 on 13 December (327" on one reversal), not the 240" one.
M31, west of the pier, Dec +41, 2 s guide frames; guide log
`frames/guide/guide-20261214.jsonl`.

**Result: no improvement in north-only guiding shown.** (First said to the owner
as 1.6" RMS, from the first 4 minutes only; the whole run did not hold it.)

| Run, north-only, first 10 guide frames left out | Length | Dec RMS | Jumps over 12" |
|---|---|---|---|
| 14 Dec 20:12, M31, ST4 wire (516f774f) | 64 min | 19.1" | 3 |
| 5 Dec 21:56 (8ab1d695) | 88 min | 2.2" | 0 |
| 6 Dec 02:19 (54d0bfed) | 108 min | 8.2" | 6, of 12-22" |

Different targets and places on the wheel, so this does not say the work made it
worse either.

**The jumps.** The star itself moved north, within about 4 to 12 s:

| Time (UT) | Jump | North pulses in the 25 s before |
|---|---|---|
| 20:24:05 | 34" | 1.4 s in all (about 10" asked for), two of them after a dither 8 s before |
| 20:43:53 | 21", 31" a frame later | 0.35 s (about 3") |
| 21:05:05 | 36" | 1.3 s (about 10") |

- After each, the star drifted back at about 2.5-3" a minute, 10 to 13 minutes for
  the first two; north-only guiding cannot pull it back. The frames stayed
  round (typically 0.92).
- Dithers do not explain them: eight dithers, one just before a jump; the second
  jump came before its nearest dither.
- `cache/mount-orders.log` has no order by the mount's cable at those times. ST4
  pulses are not in that log; theirs are from the guide log.
- About 20 minutes apart (19.8 and 21.2). Three jumps are too few to call it a period.
- Inferred, not shown: the drive sticks, the small pulses wind it up, and it lets
  go at once. Flexure or a knock is not ruled out. This is a different fault from
  the lost motion on a reversal, which north-only guiding does not cross.

**Dec by the mount's cable (no ST4 wire), two calibrations, RA only both times.**

| | First way ("north") | Other way ("south") |
|---|---|---|
| 20:00-20:06 | 5.8 px of 13 in 15 steps | 1.3"/s, of 7.1 |
| 21:16-21:23 | 3.6 px of 13 in 15 steps | 1.6"/s |
| ST4 wire between them, 20:08-20:12 | 13 steps, 0.76 px/s (7.2"/s): followed | not tried |

- The two paths name the ways oppositely. West of the pier the wire's north turns
  the Dec motor plus (measured 6 December); the cable's north is the sky's, motor
  minus. RA is reversed between them too (178 degrees).
- So the cable's first leg was a reversal from the way the wire had left engaged.
  On 21:20 it sent about 300" in all, about what a reversal loses at this setting:
  likely it never got across. "Slack crossed" was said after 62", too soon. Likely,
  not proven: the test is the cable guiding the motor-plus way (`--dec-one-way
  south` on the cable, west of the pier).
- With Dec sent no pulses (21:23-21:35), it drifted steadily, about 1.3" a minute, with no
  jump in 12 minutes.
- The whole run: 19.3 minutes, RA 1.8" RMS, Dec from 0.3" to 19.6", about 1.0" a
  minute, no 16 s step over 1.5".
- A third cable calibration, 21:43-21:48: "north" (motor minus) followed at last, 15 steps,
  at 4.0"/s of about 7.1, after 26 s of pulses to cross. In line with the first two having run out of
  steps inside the slack. `--dec-one-way south` was asked for and not obeyed: calibration measured north
  only, then sent Dec no pulses. So guiding the motor-plus way on the cable is still untried.
- That run, 21:48-22:02, Dec sent no pulses: 1" to 9", steady, no jump; the star lost and found
  several times (cloud likely). With the run before, about 33 minutes unpulsed with no jump, against three
  in 64 minutes pulsed on the wire. Suggestive; too short to settle it.
- On M33 (Dec +30, west of the pier), 22:05-22:30, calibration over the cable again found neither way
  good enough: north 7.5 and 7.1 px of 13 in 15 steps; south, after its slack was said to be crossed,
  1.2 and 2.0"/s of about 7. So the weak answer is in both directions on the cable, and "it only
  needs the motor-plus way" is less likely than it looked. A third try lost its star.
- M33 guided RA only, Dec unpulsed, for 3.3 and 5.8 minutes (RA 1.7" and 2.0" RMS): no jump. All of
  the night's unpulsed guiding: 43 minutes, no jump over 12".
- The supervisor measured Dec again after each 10 minutes of RA only: about 5 minutes each time, so
  M33 got 8 frames in half an hour.

**Every night's guide log, 10 November to 14 December: the jumps come only when Dec is pulsed.**
Counted the same way in each run of 60 guide frames or more: the median of 4 frames before and after differs
by over 12" inside 40 s, the lock unmoved, first 10 frames left out.

| Dec pulses in the run | Runs | Time | Jumps |
|---|---|---|---|
| None | 39 | 1,402 min (23 h) | 0 |
| North only | 18 | 506 min | 15 |
| South only | 9 | 111 min | 9 |
| Both ways | 2 | 22 min | 9 |

- One way only, the jump is nearly always the way being pushed: all 9 of the south-only runs' were south, 14 of 15 of the
  north-only runs' were north. A knock or flexure would not choose.
- Since the rebuild (5 December on) alone: 11 in about 330 min pulsed, 0 in about 95 min unpulsed. The same way, but fewer hours.
- Not 24 separate pieces of evidence: the 9 south jumps are all in one 16-minute run (10 November, before the
  rebuild), one about every 75 to 100 s, each after about 4 s of pulses in the minute before (about 30" asked for, 13-26" given
  at once). It is not 75 s of sticking: see "Asked for against given" below. The 15 in north-only runs are spread over six runs.
- The two both-ways runs crossed the reversal slack, so their 9 jumps are not counted as sticking.
- When they come, one way only: 19 of 24 within about 6 s of the last pulse, 5 after 12 to 32 s with none. So some
  let go by themselves while the motor is not being pulsed. On 14 December each was larger than the minute's pulses
  before it (about 10" asked for, 14-27" given by the medians), so the push would have to build up over longer.
- Not told apart by this: sticking in the axis bearings, the worm or the mesh, something bending and springing back, or a
  motor that does not turn for small pulses and then does. The last fits a jump 30 s after a pulse least well.
- Limits: the runs were not matched (different targets, places on the wheel, states of the drive), and many unpulsed runs
  were unpulsed because Dec had failed calibration. Unpulsed Dec still drifts, often far more than 14 December's 1" a minute.
- So the likelier fault in one-way guiding is sticking under small pulses, then letting go. The LED tests measured the
  slack on a reversal, in 60" moves: another fault, and one that one-way guiding avoids. Lowering it was never
  shown to stop these jumps. No LED test has yet used small pulses one way with the slack already taken up.

**Asked for against given, from the same logs** (pulse seconds x 7.5"/s, the nominal guide rate; a jump is the median of 3
frames after against 3 before).

10 November 22:20-22:32, the last seven cycles, 72 to 98 s each:
- After a jump, about 45 to 70 s with no pulses, while the star drifted back at 17-20" a minute: the drift, not sticking.
- Then 6 or 7 pulses, one each 4 s frame, 30-32" in all, over about 25 s. The star stopped drifting (worth about 7")
  but did not come back. Then it went 15-28" in one frame, past the middle, and the cycle began again.
- So most of what was asked for came, about 25 s late and at once. The guider went on asking meanwhile, which is
  what made it overshoot.

The north-only runs, since the jump before (or the run's start):

| Run | Asked for before each jump | Jump |
|---|---|---|
| 20 Nov (two runs) | 181", 51", 52" | 11", 26", 43" |
| 28 Nov | 130" | 40" |
| 5 Dec, 20:36 | 352" | 18" |
| 6 Dec | 159", 73", 6", 48", 53", 42" | 20", 22", 13", 20", 14", 28" |
| 14 Dec | 96", 46", 45" | 38", 32", 37" |

(5 December 20:12 went the other way, 78 s into its run: left out.)

- The long totals are mostly pulses that worked: on 5 December 352" went out in 24 minutes and the star held still. So
  Dec often follows small pulses, then at times does not.
- 14 December's second and third: 19 and 20 pulses, about 45" asked for, no return of the star seen, then 32" and 37" at
  once: 70-80% of it.
- 6 December 02:55: 13" after only 6" asked for since the last jump. One case, but delay alone does not explain it: something
  was left stored from before, or something else moved.
- So: delayed and lumped response, shown in the logs; what holds it, not shown.

**Next.**
0. The LED, nothing on the mount changed first. `landmark.py still` for the picture's own noise. Then the slack taken up,
   then one way only in the pulses guiding really sent (1,710 of them: median 0.37 s, 8 in 10 between 0.27 and 0.78 s,
   longest 2.0 s; about 2 to 15"), at guiding's own gaps, a picture after each: asked for against moved, added up. A straight
   line follows; a staircase sticks. A 60" leg the same way beside it. Both ways, and a stretch with no pulses after each.
   The first pattern is 10 November's: 45 s still, then 6 pulses of about 0.7 s, 4 s apart, then still, ten times over; the second
   a 0.37 s pulse about every 10 s. A setting is judged by the motion given against the motion asked for, and how late, not by its slack alone.
   The gear camera filming, to see whether the motor and worm turn while the tube holds. Only then a tighter and a looser mesh.
   `lash` cannot do it as it is: it reverses each round and has no run-up in large moves before small ones.
   Friction's history to hold it against: the main-axis thrust bearing fitted on 30 November came out on 3 December.
1. The cable's Dec guided the motor-plus way: `--dec-one-way south` has to reach calibration first (code).
   And why both ways answer at under a third of the guide rate on the cable when the wire's north gave
   7.2"/s: compare the pulse lengths really sent with those asked for.
2. Every guided run: jumps over 12" counted, with the pulses before each. If they
   come only when Dec is pulsed, sticking is the likelier; if with none, look at
   flexure and the guide scope.
3. The same count at the 240" setting, once it has been found again.

## 17 December 2026: small pulses one way, on the LED

Item 0 of "Next" above, run in part (03:33 to 03:54, over the EQDIR cable, `landmark.py oneway`; the owner had
loosened Dec a little on 16 December, so not the 13 December setting). With nothing moving, the light held
to 1.8" RMS over 50 pictures. Then 30 pulses of 0.37 s, one every 10 s, 78.8" asked for each way:

| Way | 60" moves until it followed | Moved of 78.8" | Biggest step | 60" moves after |
|---|---|---|---|---|
| plus | 4 | 70.6" (90%) | 8.0" | 60.4" mean |
| minus | 13 | 53.6" (68%) | 7.1" | 56.6" mean |

- No jump like the 12 to 38" ones seen while guiding. One run each way: too few to say they have gone.
- Minus had not finished taking up when its pulses began (its last run-up moves gave about 32, 37 and 42" of 60"),
  so its 68% is a take-up still going on as much as a poor answer. `--follow 50` was added to wait for full moves.
- A third run, the 10 November pattern, was stopped at picture 52 in its third cycle: 39.8" moved of 59.6" asked. No result file.
- Still owed: minus again with `--follow 50`, the 10 November pattern both ways, and the gears filmed.
- Records: `cache/dec-lash/20261217-033346-still.json`, `-033355-oneway`, `-034113-oneway`, `-034920-oneway.jsonl`.

## 26 December 2026: PHD2 could not calibrate Dec

On Tabby's Star (Dec +44.7°, 5.7 h west, 37° up), PHD2 through EQMod, north pulses of 750 ms at
7.5"/s (5.6" each), one about every 3 s, 19:56:39 to 19:59:50. It gave up: "DEC Calibration Failed: star did
not move enough" (25 px wanted, 4.77"/px).

| Stage | Pulses | Asked for | The star moved |
|---|---|---|---|
| clearing the slack | 10 | about 56" | under 5", no steady way |
| north, 1 to 25 | 25 | about 141" | 27" |
| north, 26 to 61 | 36 | about 203" | 23" more, almost none from 45 to 55 |
| all of it | 71 | about 400" | about 50" (13%) |

- It never engaged: the last ten pulses gave about 8" of 56". On 18 December the same pulses moved the star
  1.7 to 1.8 px/s in two calibrations (8.2 to 8.5"/s, about right), and 3.2 px/s in the third, after 27 clearing
  pulses. The setting on the mount is not known to be the one of then.
- The star was seen in every one of these frames, so cloud did not stop it.
- Read, not proven: about 400" one way in small pulses without engaging is more than the 237-327" lost on 12-13
  December's reversals, but those were 60" moves at 120"/s. Either the slack is larger now, or small pulses are
  held up as on 14 December (above). Which way Dec last moved before the first pulse was not recorded.
- RA in the same calibration: 0.685 px/s, 49 steps, where 7.5"/s at this Dec should give about 1.1. The star first
  went about 2 px the other way: RA was taking up slack too, so not a Dec fault alone.
- True home the same evening: Dec within 0.03° at 8 places, so large moves do arrive.
- Guided at 20:02 instead on the calibration kept from 18 December (Dec rate 3.2 px/s, so Dec pulses come out about half as
  long as they should). 20:02:40 to 20:05:21: north pulses on most frames, yet Dec fell further behind, from about 2" to
  about 5". From 20:22:30: held about 1" behind, RMS 1.2" (first 200 s). The night's guiding: [record](nights/2026-12-26/guiding.md).
- Next, by the kit and cheap: `landmark.py oneway --follow 50` both ways (owed since 17 December), then a
  calibration with north already taken up by a north GoTo of several arcminutes first.
- Record: `cache/phd2-home/PHD2/PHD2_GuideLog_2026-12-26_195149.txt`.

Later the same night (00:21 to 00:41, IC 405, 2 s guide pictures): Dec held to 0.5 to 1.7" RMS under PHD2, against about 2.5 to 2.9"
between 21:07 and 21:35. Single jumps of more than 8" are still unexplained, and which axis they start on is not established. The frames lost
after that were lost to cloud, not to Dec ([the night's figures](nights/2026-12-26/guiding.md)).

**The jumps, looked at on 27 December 2026** (PHD2's own log, every guiding run of the night):

| Run | Guide pictures | Guide star's SNR | Jumps over 8", RA / Dec | RMS RA / Dec |
|---|---|---|---|---|
| 21:07 | 1273 | 15 | 144 / 10 | 4.2" / 3.1" |
| 21:47 | 965 | 12 | 92 / 9 | 4.0" / 3.2" |
| 00:21 | 845 | 86 | 5 / 2, all in cloud or just after a gap | 2.0" / 1.8" |
| 01:02 | 114 | 80 | 0 | 1.9" / 2.7" |

- Measured: they are nearly all in RA, and nearly all while one faint star was guided on.
- The telescope did not make most of them: the main camera's stars in the same runs are about 4" wide, which leaves at most about 1.7" RMS
  an axis for every cause together. So most of the 4" was in the guide star's measured place. Why more in RA than in Dec is not known.
- Not the whole answer: the runs at 20:50 and 21:02 had as faint a star (SNR 10 to 12) with one jump and none.
- PHD2's multi-star guiding was off, though half a dozen usable stars were in view. `phd2.py` now turns it on.
- The Dec calibration kept from 18 December had Dec 1.8 times too fast (its slack let go in one step, 19.8 to 37.5 px, and was averaged
  in; PHD2 itself had marked it as an issue), so every Dec pulse was about half what it should be. `phd2.py` now puts such a rate right from RA's,
  as both are pulsed at one rate. Dec pulses will be about 1.8 times longer than on the 26th: watch the first run for overshoot.
- In PHD2's own simulator (four 85 s runs, fields of 100 stars): 11 stars used in place of 1, the star lost no more often (15 and 15 times
  against 15 and 21). Too short and too different a sky to say the guiding is better.
- Neither has guided a real star yet. A fresh Dec calibration, with north already taken up, is still wanted.

## Current state (13 December 2026)

Supersedes the 11 December section below where they differ. The rows for
each run are in the shims table further down.

- Shims under the Dec worm wheel (12 December, the owner): two M6 washers,
  1.2 mm each.
- Best setting so far: the worm block's middle screw turned clockwise
  (looser) until play could be felt, then anticlockwise until it just went:
  237-244" over the full run's three reversals, mean 240", and 248" on one
  reversal just before it, wrong way 4-8", engaged at move
  6-7 (00:36-00:55; corrected 22 December, a first leg had been counted). Against 299" without shims and 351" earlier that
  night.
- Coming in from the tight side ("just before the wiggle") gave 366". From
  the loose side gave 240". The way the setting is reached matters.
- Charts and every move of these runs: `docs/nights/2026-12-12/lash-data/`.
- Still a thin line: the smallest turn either way cost 60" or more, or never caught (at least 645-887") (a touch
  tighter 368" and 51" wrong way; a step looser 848-887", never caught).
  The shims lowered the best figure but did not widen the range.
- Left on the mount: all three screws reset by feel at 02:02, giving 327"
  and 25" wrong way on one reversal. So the 240" setting is not the one on
  the mount now.
- The outer bolts move it too. Next, the owner at the mount: the middle
  screw left alone, one outer bolt a fraction tighter and the other looser,
  then the opposite way, a quick test after each, from the 240" setting
  found again first (a suggestion that the block may sit twisted against
  the wheel).
- The January freeze on mechanical changes (below) was set aside by the
  owner, who did this work on 12 December.

## Current state (11 December 2026)

This section is current; everything dated before it is the history it came from, and figures there (450-600" and the like) describe the drive as it was then.

- Lost motion at the setting now on the mount (end plug firm, worm block's outer bolts eased and the push screw holding it, set by feel): 287-313", mean 299" over the 11 reversals of a full 240-move run (first leg left out, as for every run), engaged stably at move 7-8 every leg, drift 3-4" a round, wrong way 0-9", sideways 27-31". Full runs compared with full runs: A00 539", the firm plug's full run on 10 December 355" (328-376"), now 299": 45% and 16% less.
- An earlier setting the same night gave 249-275" in two untouched short tests; it had no full run and the screws were moved after it.
- Legs that never engaged (both bolts eased 855-874"; looser still 711-724"; push screw tightest 706-743") are each a motion deficit at the end of the test, with stable engagement not established: not lost-motion measurements. `landmark.py lash` now says so (`engagement`, `deficit_only`, 11 December 2026).
- The motor counts are the controller's, with no encoder: they cannot show a missed step. Once engaged the tube follows the counts at 0.95-1.01.
- The line the sideways figure is measured from: `lash` fits it through every matched move; the briefing's figures use the moves over 60% of their counts. Recomputed, the sideways peak differs by 0-3.2" on every reversal where both are available; on first legs (not reversals) by up to 10.2".
- Not separated by the worm-block series: mesh clearance, the block's clamping, its alignment, distortion, tooth contact. The block has not been seen to move.
- Still open: worm height and angle against the wheel; the wheel's height since the thrust bearing came out (3 December); wheel eccentricity (every run is at nearly one wheel position); the worm's radial bearing clearance; the axis bearing preload; the second brass gear on its shaft; the two brass gears' 85-95" (4 December, unloaded), which if unchanged is close to a third of the 299".
- For the engineer in January: a gear software firm that read the briefing (14 December 2026) also puts it down
  to too much backlash. Its advice: closing the mesh works only if the gears run true, with a runout of
  perhaps 5 µm. Ours has not been measured, so measure the wheel's and the worm's runout before the mesh is
  set closer. This is advice from a letter, not a finding: they have not seen the mount.
- The end plug was found overtightened ("crunchy") on 30 November, before the rebuild; its limit has not been found since. The next adjustment (below) stops at any sign of binding.
- PHD2's threshold, from its manual (openphdguiding.org/man/Tools.htm, Advanced_settings.htm): backlash compensation is recommended at 3 s of reversal delay or less, uni-directional Dec guiding above that. At 7.5"/s, 3 s is 22.5". 299" is about 40 s at that rate: an angular equivalent, not a delay PHD2 has measured.

## 10 December 2026, night: the worm mesh

| Setting | Lost motion | Wrong way | Engaged | Sideways peak a leg | Record |
|---|---|---|---|---|---|
| Firm end plug, untouched (baseline) | 328-381" | 1-7" | move 8-10 | 34-43" | `cache/dec-lash/20261210-205740.json` and repeat |
| Mesh tightened (outer bolts), about 21:30 | 603-618" | 24-28" | move 12-13 | 59-62" | 21:56 run |
| Then middle push screw tightened (mesh looser), about 22:20 | 460-484" | 6-25" | move 10-12 | 38-64" (62-64" after the first leg) | `cache/dec-lash/20261210-234420.json`, 23:32 |
| Then the left outer bolt loosened "a touch", about 23:55 (nothing else touched) | 597-624" | 9-45" | move 11-13 | 51-57" | `cache/dec-lash/20261211-005032.json`, 00:37 |
| Then the right outer bolt loosened the same, about 01:12 (both eased) | 855-874" (none of the three reversals engaged within 15 moves) | 10" | move 15 or later | n/a | `cache/dec-lash/20261211-013444.json`, 01:21 |
| Then the middle push screw tightened a small turn, both outer bolts left eased, about 01:50 | **249-273"** | 3-6" | move 6-7 | 32-33" | `cache/dec-lash/20261211-021256.json`, 02:00 |
| Untouched repeat of that setting | **253-275"** | 3.5-7" | move 6-7 | 32-33" | `cache/dec-lash/20261211-022846.json`, 02:16 |
| Then both outer bolts eased again and the middle screw tightened again (looser still), about 02:33 | 711-724" (no clean engagement; the minus legs catch at moves 5-7, stall at 8-14, jump at 15, the same both rounds) | 5" | none | n/a | `cache/dec-lash/20261211-025423.json`, 02:42 |
| Then set back by feel (about 03:00): "right on the edge between where the cog feels loose and feels tight", "ever so slightly on the loose side" | **274-287"** | 3.5-7.4" | move 7 | 29-30" | `cache/dec-lash/20261211-031904.json`, 03:06 |
| Then (position lost while adjusting) the middle screw tightened "as tight as feels ok in this position", outer bolts as left, about 03:25 | 706-743" (catches at move 4-6, lets go at 7-15; plus reversal not until move 11) | 0-2" | none | n/a | `cache/dec-lash/20261211-034746.json`, 03:35 |
| Then set back to the middle by the owner, about 03:55 | **277-288"** | 0-8" | move 7-8 | n/a | `cache/dec-lash/20261211-041857.json`, 04:06 |
| Full validation, untouched, 6 rounds of 20 (240 moves) | **287-313" (mean 298", sd 8)** | minus 7.7-9.1", plus 0-2.4" | move 7 (minus), 8 (plus), every leg | 27-31" | `cache/dec-lash/20261211-050902.json`, 04:19-05:09 |

The looser setting took back about half of what the tightening added, but it is still about 100" worse than the baseline. The sideways peak did not come back with it: still at the tightened level. The owner chose not to return to the earlier setting.

Loosening the left outer bolt undid the middle screw's gain: lost motion back to the tightened-mesh level (597-624") and the engaged rate in round 2 fell to 52.6" a move for 60", the first run tonight below 58". The sideways peak (51-57") hardly changed. So the outer bolts are not only a clamp: they set the mesh, or let the block rock under load.

With both outer bolts eased and the middle push screw then tightened a small turn (the owner's idea: the block held by the screw pushing it against the bolt heads, the mesh looser), the lost motion fell to 249-273", the lowest of the whole investigation (the earlier best, the firm end plug before any mesh change, was 328-381"). Wrong way 3-6", engaged from move 6-7, the steady rate 60.4-61.2" for 60" sent, sideways 32-33" (the lowest tonight). Repeated untouched at 02:16: 253-275", wrong way 3.5-7", sideways 32-33": confirmed.

Going looser again (02:33) was much worse: 711-724", and both minus reversals did the same odd thing, catching at moves 5-7, stalling for moves 8-14, then one full jump at move 15. That repeatable catch-then-let-go points at the block giving way once loaded (held too lightly), not ordinary slack. The owner then took it back "a wee touch" (about 03:00): "sitting right on the edge between where the cog feels loose and feels tight to my fingers", set "ever so slightly on the loose side".

## 12 December 2026: the gears filmed during a lash run

Lost 351" (381, 339, 332). By the gears' teeth on film, the upper gear followed the motor
from the first move, about 63" went between the gears, and about 295" after the lower
gear (worm end float, its bearings or carrier, the worm mesh or beyond; not separated). Next film: the worm's
end, side on, its movement along and across measured against the fixed housing: [dec-gears](nights/2026-12-12/dec-gears.md).

### Shims under the worm wheel, the same evening

| Setting | Short of the motor at the end of a leg | Wrong way | Engaged | Record |
|---|---|---|---|---|
| Before the shims, 19:38 | (lost) 332-381" | 0-15" | move 7-9 | `cache/dec-lash/20261212-195104.json` |
| Shims added (number and thickness not yet recorded), screws set by feel, 20:51 | 686-728" | 14-46" | none of three reversals in 15 moves | `cache/dec-lash/20261212-210342.json` |
| Shims in, the middle screw pushed out to just before the wiggle (a lot looser, the owner), 21:38 | (lost) 376, 347, 375" (mean 366") | 40, 9, 52" | moves 8, 9, 8 | `cache/dec-lash/20261212-215124.json` |
| End plug loosened and tightened again by the owner (it was tight; close to where it was), 22:00, one reversal | (lost) 367" | 47" | move 8 | `cache/dec-lash/20261212-220643.json` |
| Middle screw turned anticlockwise by the smallest amount the owner could manage (tightens the mesh), motor off and on again, 22:51, one reversal | (short) 645" | 61" | never | `cache/dec-lash/20261212-225720.json` |
| Middle screw turned looser than the 21:38 setting (the owner), shims and end plug left alone, 23:21, one reversal | (lost) 288" | 10" | move 7 | `cache/dec-lash/20261212-232756.json` |
| The same setting, the full run to confirm it, 23:31 | (lost) 300, 289, 283" (mean 291") | 12, 3, 10" | moves 7, 8, 7 | `cache/dec-lash/20261212-234336.json` |
| One more step looser, middle screw clockwise (the owner), 00:06 | 887, 848, 881" | 19, 2, 10" | never, never, never | `cache/dec-lash/20261213-001834.json` |
| Edged back anticlockwise from felt play until it just went (the owner), 00:36, one reversal | (lost) 248" | 7" | 6 | `cache/dec-lash/20261213-004212.json` |
| The same setting, the full run, 00:43 | (lost) 238, 244, 237" (mean 240") | 7, 4, 8" | moves 6, 7, 6 | `cache/dec-lash/20261213-005520.json` |
| A touch anticlockwise (tighter) from the 240" setting (the owner), 01:08, one reversal | (lost) 368" | 51" | 8 | `cache/dec-lash/20261213-011442.json` |
| Back a touch clockwise (the owner), 01:32, one reversal | (lost) 303" | 22" | 7 | `cache/dec-lash/20261213-013844.json` |
| All three screws reset by feel: as loose as possible without the wiggle (the owner), 02:05, one reversal | (lost) 327" | 25" | 8 | `cache/dec-lash/20261213-021209.json` |

The owner, at the mount: more engaged, stiffer even without tension on the screws, no wiggle with them loose (there
was before), and a smaller difference between stiff and loose. Two things changed at once (the shims and the screws).

## Target (the owner, 11 December 2026)

"target is what PHD2 records as what it can deal with". PHD2 measures Dec backlash as reversal delay in ms of guide pulses; its manual (Tools.htm, Advanced_settings.htm) recommends backlash compensation at 3 s or less and uni-directional Dec guiding above that; its glossary says fix the gear train. At this rig's guide rate (7.5"/s) 3 s is 22.5". (Corrected 11 December: first written from forum posts as "about 2-3 s, not an official figure".) Best so far 253-275" (about 34-37 s). Above about 3 s, PHD2's own answer is one-direction Dec guiding, which is what runs now.

The setting by feel (03:06) gave 274-287", wrong way 3.5-7.4", engaged from move 7, sideways 29-30" (the lowest yet): level with the 02:00 setting (249-275") within about 20", no stall, no creep round on round. Slack this side of the edge is close to the floor these adjustments reach; the last factor of 12 to PHD2's 15-22" is not in the worm block's screws.

03:35, middle screw as tight as felt right with the outer bolts as they were left: 706-743", and the catch-then-let-go of 02:42 again, sharper (caught from move 4, gone by move 9). Both ends of the middle screw's range (02:42 and 03:35) catch then let go, and both middle settings (02:00, 03:06) give 249-287": a window with an edge each side. Why the tight end fails (the block giving way, or the worm binding at a tight spot) is not settled by these runs. Next: back to the middle (the owner, 03:51).

The full validation at the middle setting (04:19-05:09, 240 moves, 240 of 240 matched, all 12 legs including the first): 287-313", mean 298". Every reversal engaged at the same move (7 into minus, 8 into plus), no let-go. Drift: plus 288 to 313 (about 5" a round), minus 287 to 303 (about 3" a round), against A00's about 12" a round. Wrong way into minus 7.7-9.1" (A00 18-28"), into plus 0-2.4". Sideways 27-31" (A00 39-45"). Engaged rate 59.7-61.4" for 60". Against A00 (539" mean, by day on the wall): 45% less. Against the firm plug's full run of 10 December (355" mean): 16% less; the 20% first given was against the 9 December short test, not a like-for-like comparison. With the first leg left out, as for every other run, the mean is 299" (298" was given with it in). The short test at this setting (277-288") read 10-25" under the full run; the earlier 249-275" setting had screw moves after it, so its gap is not run length alone. No further mechanical change tonight (the owner's ChatGPT plan).

## Mechanical setting frozen until January 2027 (12 December 2026)

No adjustment, motor removal or dismantling: the owner decided to keep the present mechanical setting until the precision engineering review in January 2027 ("ive reduced it by half and eliminated the wrong way movement i think it might be leave it with the win ive got and wait", said in a ChatGPT conversation, relayed 12 December 2026). The Dec work until then is fault isolation by watching the gears under load (`docs/gearcam-plan.md`), which changes nothing. The adjustments below stay as a deferred plan, taken up again only when a component has been identified with repeatable evidence of its share, the adjustment's purpose is understood, and the present setting can be kept or recovered.

## Deferred: next adjustments (11 December 2026, agreed then)

Leave the three worm-block screws alone. In order: (1) the end plug a tiny step tighter (wrong way into minus is 7.7-9.1" in the full run against 4-6" in the 9 December short test at the firm plug; short tests at the block setting gave 3-7", so part of the rise is run length), stopping at any sign of binding (rate once engaged under 58" for 60", or a catch-then-let-go); (2) the worm's phase (planned measurement 5 in the briefing); (3) worm height against the wheel; (4) the Dec shaft spacing and the removed thrust bearing; (5) the worm's radial bearing clearance; (6) the spur gears' share.

Worm height against the wheel, item (3), in more detail (12 December 2026; a daylight strip-down on the owner's
go, none planned yet; after the end plug step, so one thing changes at a time):

1. Record and measure the washer and spacer stack before anything comes off. The wheel's height may already have
   changed when the thrust bearing came out on 3 December.
2. Find which way it is off before adding a shim: marker ink on the wheel's teeth, the axis turned
   by hand, and where the worm rubs it off says whether contact is central, high or low.
3. H00: taken apart and put back with nothing added, the three screws set by the same feel, then the standard test:
   what rebuilding alone changes.
4. H01, H02: one measured flat shim, then two, only if the contact mark says up; the three screws set again
   each time, binding felt for over the whole Dec travel by hand first, the axis bearing's preload checked.
5. Short tests of the same length throughout. The good screw settings on 11 December ranged 249 to 288", so a change
   inside about 40" is not a result.
