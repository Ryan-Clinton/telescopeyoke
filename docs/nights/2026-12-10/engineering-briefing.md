<!-- A copy of what is posted at https://ryanclinton.uk/astro/2026-12-10-dec-drive-engineering-briefing/ (revision 4, 11 December 2026), kept here for review; the site is the published copy, and git history has the earlier revisions. -->
+++
# Source of https://ryanclinton.uk/astro/2026-12-10-dec-drive-engineering-briefing/, kept here for review. Its links work there, not here.
title = "EQ3 Pro Dec Worm Drive: Engineering Briefing"
kind = "mod"
night = 2026-12-09
summary = "A technical briefing for gear and mechanical engineers on the lost motion in my EQ3 Pro's declination worm drive: about 300 arcseconds lost at every reversal after the worm block was reset on 10-11 December (370-490 before), a wrong-way swing that the worm's end plug turns up and down, and a sideways movement during take-up. The specification, the method, eight figures and the data, kept up to date as the tests go on."
topics = ["hardware", "tracking"]

[[images]]
file = "dec-brief-fig1-engagement.jpg"
alt = "Tube motion against counted motor motion after a reversal, for four end-plug settings"
figure = true

[[images]]
file = "dec-brief-fig2-wrongway.jpg"
alt = "The first 700 arcseconds after reversal, showing the wrong-way swing at each setting"
figure = true

[[images]]
file = "dec-brief-fig3-every-reversal.jpg"
alt = "Lost motion, wrong-way peak and sideways peak for every reversal measured, by run"
figure = true

[[images]]
file = "dec-brief-fig4-drift.jpg"
alt = "Lost motion round by round within three untouched runs"
figure = true

[[images]]
file = "dec-brief-fig5-sideways.jpg"
alt = "Motion across the Dec line during take-up after a reversal"
figure = true

[[images]]
file = "dec-brief-fig6-mesh.jpg"
alt = "Engagement before and after the 7 December mesh change"
figure = true

[[images]]
file = "dec-brief-fig7-block.jpg"
alt = "Engagement after reversal at the best worm-block settings against the catch then let-go either side"
figure = true

[[images]]
file = "dec-service-apart.jpg"
alt = "The Dec axis dismantled: worm carrier, motor, wheel sleeve, shaft and thrust bearing"
figure = true

[[images]]
file = "dec-service-plug.jpg"
alt = "The slotted end plug in the worm carrier, with the worm shaft through it"
figure = true

[[images]]
file = "dec-service-worm.jpg"
alt = "The worm in its carrier with the brass gear on its end"
figure = true

[[images]]
file = "dec-service-locknut.jpg"
alt = "The locknut behind the brass gear on the worm shaft"
figure = true

[[images]]
file = "dec-rebuild-gears.jpg"
alt = "The two brass spur gears of the Dec drive"
figure = true
+++

**Revision 4, 11 December 2026.** This page is kept up to date as the tests continue. Each revision is listed at the end.

## Summary

The declination axis of my Sky-Watcher EQ3 Pro loses motion every time the drive reverses. It is a stepper-driven worm drive, and the motor's own step counts are read back after every move. Since a service on 30 November the lost motion was 370-600 arcseconds (6-10 arcminutes). After the adjustments of 9-11 December it is about 300 arcseconds (5 arcminutes): 299 on average over the latest full run. For guiding, a few arcseconds matter: PHD2, the usual guiding program, recommends its backlash compensation only when the reversal delay is 3 seconds or less, which at this mount's guide rate of 7.5 arcseconds per second is about 22 arcseconds ([PHD2 manual, Tools](https://openphdguiding.org/man/Tools.htm)). 299 arcseconds is about 40 seconds at that rate; that is an angular equivalent, not a reversal delay PHD2 has measured, and lost motion here has differed with move speed.

What the measurements show:

1. **Engagement is gradual, not a dead zone followed by full motion.** After a reversal the tube barely moves for 2-6 moves of 60 arcseconds. It then speeds up over another 4-7 moves and follows the motor 1:1 from about the 8th to 12th move (Fig. 1).
2. **The tube first moves the wrong way.** On a reversal the tube first moves 0-98 arcseconds against the commanded direction before it turns round (Fig. 2).
3. **The worm's end plug controls that swing, and it can be undone.** Tightening the plug in two steps took the swing from 56-76 arcseconds to 19-22, then to 2.5-5.6. Loosening it sent the swing back to about 45-50 and the lost motion up to about 730-750 arcseconds. At the firmest setting the lost motion was 368-381 arcseconds.
4. **The worm block has a narrow good window** (10-11 December). With the two outer bolts eased and the middle push screw holding the block, lost motion fell to 287-313 arcseconds (mean 299 over the 11 reversals) in a full 240-move run, against 328-376 (mean 355) in the full run at the start of that night: 16% less on a like-for-like comparison, and 45% less than the 8 December baseline (539). The wrong-way swing was 0-9 and the sideways peak 27-31. A little either side of that window the tube never engaged within a test leg (Fig. 7): those legs ended 700-870 arcseconds short of the motor's counts: a motion deficit at the end of the test, with stable engagement not established, not a lost-motion measurement.
5. **About 300 arcseconds of lost motion remains** at the best setting validated. An earlier setting the same night gave 249-275 in two untouched short tests; it was not given a full run, and the screws were moved after it, so it may have been a slightly better setting.
6. **The tube moves about 27-68 arcseconds sideways during take-up.** That is perpendicular to the Dec motion. The sideways movement rises to a peak and partly returns (Fig. 5), and it does not track the wrong-way swing. When the worm mesh was tightened, the swing tripled and the sideways peak fell by a third. When the end plug was tightened, both fell.
7. **The loss grows with use.** Within one run, with nothing touched, the lost motion rose by about 5-13 arcseconds a round in two of three full-length runs (Fig. 4), and by 3-4 a round at the best worm-block setting.

These are measurements. The causes suggested below are hypotheses, and none has been confirmed by direct observation of a part moving.

## The mount and its drive

| Item | Value | Status |
|---|---|---|
| Mount | Sky-Watcher EQ3 Pro (SynScan), German equatorial | confirmed |
| Load | 150 mm f/5 Newtonian with cooled camera, filter wheel, motor focuser and guide camera; balanced by hand on 7 December; mass not weighed | confirmed (mass unknown) |
| Drive electronics | Sky-Watcher motor board, driven directly over its serial protocol through an EQDIR (USB-serial) lead from 9 December; earlier through the hand controller or Wi-Fi adapter | confirmed |
| Motor counts per axis revolution | 4,576,000 on both axes, reported by the board | confirmed |
| Overall reduction | 715:1 with a 200-step motor at 32 microsteps (200 × 32 × 715 = 4,576,000) | the board's count is confirmed; the split is from EQMOD's published table for this board |
| Dec worm wheel | 65 teeth | **inferred**, not counted (fits 715 = 65 × 11) |
| Spur stage between motor and worm | about 11:1 over a pinion and two brass gears (one an idler on a stud in a slot) | **inferred** from a video of the gears turning; tooth counts unknown |
| Motor | stepper, make and any internal gearbox unknown | unknown |
| One motor shaft turn | 1,812 arcseconds at the axis, if 715:1 | derived |
| One worm turn | about 19,940 arcseconds (5.54°) at the axis, if 65 teeth | derived, inferred |

**Adjusters on the Dec worm:**

- **The end plug.** A slotted, threaded plug at one end of the worm carrier, behind the brass gear and a locknut. It sets how tightly the worm is held along its axis. On this mount, turned as the owner sees it in place, anticlockwise tightens it. That was established by feel on 9 December, after two turns first recorded as clockwise.
- **The worm block.** Two outer bolts pull the block toward the wheel. A middle push screw between them bears on the housing and pushes the block away. Loosening the push screw lets the bolts set the worm deeper: a tighter mesh.
- **The axis.** The Dec clutch and the main-axis thrust bearing. The thrust bearing was fitted on 30 November and taken out again on 3 December.

I have not identified the bearings the worm runs in. The photographs suggest plain brass bushes at each end of the worm in its carrier, but that is not confirmed.

![The Dec axis dismantled on 30 November: the worm in its white carrier (centre), the motor and its pinion (left), the wheel's sleeve, a needle thrust bearing and the axis shaft](../img/dec-service-apart.jpg)

![The worm in its carrier, with the brass gear on its end](../img/dec-service-worm.jpg)

![The locknut behind the brass gear on the worm shaft](../img/dec-service-locknut.jpg)

![With the gear and locknut off: the slotted end plug, threaded into the carrier, with the worm shaft through it](../img/dec-service-plug.jpg)

![The two brass spur gears between the motor and the worm](../img/dec-rebuild-gears.jpg)

## How it is measured

- **Target.** The camera on the telescope photographs a fixed target: a small LED on a building by night, or the wall beside it by day. Most runs use the LED by night.
- **Scale.** The camera gives 1.467 arcseconds per pixel through a 675 mm optical path.
- **Moves.** The Dec motor is commanded in steps, usually 60 arcseconds at 120 arcseconds per second, with a picture after each step. The 6-7 December mesh runs used 30-arcsecond steps.
- **Registration.** Each picture is registered against the one before by matching image patches. The result is resolved along the Dec line ("along") and across it ("across").
- **The motor's motion** is the board's own count for that move, read before and after. It is the count the controller reports, not the commanded figure, but it is not an independent measurement of the rotor: the stepper has no encoder, so a step the controller issued and the rotor failed to make would not show in the counts. Only the optical result can show it, and that cannot tell the motor from the gears, worm or bearings.
- **A run** is 20 moves one way, then 20 back, repeated for 2 or 6 rounds. One full run is 240 moves and about 50 minutes. The first leg of a run is left out, because it starts somewhere inside the slack.

From each leg:

| Figure | Definition |
|---|---|
| Lost motion | Counted motor motion before engagement, minus the tube's motion over the same moves. |
| Engaged move | The first of three moves in a row that each reach 80-125% of their counts. |
| Dead moves | Moves before the tube first moves a tenth of a step the right way. |
| Wrong-way peak | The furthest the tube goes against the command before engaging. |
| Sideways peak | The furthest the tube goes across the Dec line during the leg. |
| Ratio after engagement | Tube motion divided by counted motion, once engaged. |

**Accuracy:**
- Once engaged, single moves scatter about the counted motion by 3.4-4.4 arcseconds (standard deviation). That includes any real mechanical irregularity.
- All 240 pictures were matched in each of the full runs.
- The "along" line in the figures and data files is the mean direction of the moves over 60% of their counts (engaged moves). The measuring program itself fits its line by singular value decomposition through every matched move, wrong-way and partial moves included. Recomputed both ways, the sideways peak differs by 0-3.2 arcseconds on every reversal where both are available, so the choice of line does not change the reversal results. On the first legs of runs, which are not reversals, it differs by up to 10.2 (the push-screw run of 10 December, 23:44).
- Untouched repeats: two short tests back to back at one setting gave 249-273 and 253-275 arcseconds; the firm setting's full run (328-376) and its short repeat (354-381) agree within the drift within a run.
- **Engagement** is classed for every leg: stable; unstable (engaged, then two moves running under half their counts); none within the leg; or a short leg (under 6 moves, too few to judge). Only stable legs give a lost-motion figure. For an unstable leg the figure is the shortfall before it first engaged, which leaves out what was lost after it let go. For a leg with no engagement it is the motion deficit at the end of the test, with stable engagement not established. Fig. 3 shows all three hollow. The two-move rule is a screen for a large loss of engagement, not a proof of steady engagement: the ratio once engaged and the count of unmatched pictures, both in `legs.csv`, are the checks beside it.

## Results

### Engagement at each end-plug setting

![Fig. 1. Tube motion against counted motor motion after a reversal (round 2 of each run), for the baseline and three end-plug settings. The dotted line is 1:1; the horizontal gap from it at the top is the lost motion.](../img/dec-brief-fig1-engagement.jpg)

![Fig. 2. The first 700 arcseconds after reversal, rounds 2 and 3. The dip below zero is the wrong-way swing, largest going into motor minus.](../img/dec-brief-fig2-wrongway.jpg)

| Setting (date) | Lost motion | Wrong-way, into minus | Wrong-way, into plus | Sideways peak | Engaged at move | Legs |
|---|---|---|---|---|---|---|
| Baseline, A00 (8 Dec, wall by day) | 513-566" (mean 539") | 18-28" | 2-6" | 39-45" | 9-12 | 11 |
| Plug tightened, step 1 (8-9 Dec, night) | 458-482" (mean 468") | 56-76" | 14-18" | 63-68" | 9-12 | 11 |
| Plug tightened, step 2 (9 Dec, dusk) | 457-490" (mean 476") | 19-22" | 3-4" | 39-44" | 11-12 | 11 |
| Plug loosened, step 3 (9 Dec, stopped part way) | about 730-750" | 45-50" | – | not computed | 16-19 | partial |
| Plug firm (9 Dec, short test) | 368-381" | 4-6" | 2.5" | 37-41" | 8-10 | 3 |

All runs use 60-arcsecond moves at 120 arcseconds per second.

At the firm setting, a check with fast moves (300 arcseconds at 600 arcseconds per second) lost 334-358 arcseconds with no wrong-way swing and a sideways peak of 23-33. The tube moved 291-295 arcseconds for each 306 counted once engaged. Its legs are 3 moves long, too few to class engagement, so its figures are a check on speed, not lost-motion measurements on the same footing as the others.

Limits of this series:
- The baseline was measured on a different target (the wall by day, not the LED by night).
- The loosened run was stopped after 4 of 6 rounds, before its results file was written. Its figures come from the run's own log as it went, and its moves are not in the CSV.
- The firm-setting figures come from a short test of 2 rounds of 15 moves. A full run at that setting is the next test.

### Every reversal measured

![Fig. 3. Every reversal in every run since 6 December: lost motion, wrong-way peak and sideways peak. Circles are reversals into motor minus, triangles into plus.](../img/dec-brief-fig3-every-reversal.jpg)

### The mesh change (7 December)

On 7 December, with the motor off, two changes were made together. The give between the motor's pinion and the first brass gear was taken out. The worm's push screw was loosened, which set the worm deeper in the wheel. Measured with 30-arcsecond moves before (6 December) and after:

| | Before | After |
|---|---|---|
| Lost motion | 407-419" | 399-412" |
| Wrong-way peak | 22-32" | 71-98" |
| Sideways peak | 43-48" | 27-31" |
| Engaged at move | 18-20 | 14-17 |

Two changes were made at once, so the effect cannot be divided between them.

![Fig. 6. Engagement before and after the 7 December mesh change, 30-arcsecond moves.](../img/dec-brief-fig6-mesh.jpg)

### The worm block (10-11 December)

The worm block has two outer bolts that pull it toward the wheel and a middle push screw that bears on the housing and pushes it away. Over one night each was changed in turn, with a short test (2 rounds of 15 moves, 60 arcseconds at 120 per second, on the LED) after each change and the end plug left firm throughout:

| Setting, in order | Lost motion | Wrong-way | Sideways peak | Engaged at move |
|---|---|---|---|---|
| End plug firm, untouched (start of night) | 328-381" | 1-7" | 34-43" | 8-10 |
| Both outer bolts tightened (deeper mesh) | 603-608" (a third leg never engaged: a deficit of 618" at the end of the test) | 24-28" | 59-62" | 12-13 |
| Then the push screw tightened (shallower) | 460-484" | 6-25" | 38-64" | 10-12 |
| Then the left outer bolt eased a little | 597-624" | 9-45" | 51-57" | 11-13 |
| Then the right outer bolt eased the same | deficit of 855-874" at the end of the test (never engaged) | 10" | – | none within 15 |
| Then the push screw tightened a small turn, bolts left eased | **249-273"** | 3-6" | 32-33" | 6-7 |
| Untouched repeat | **253-275"** | 3.5-7" | 32-33" | 6-7 |
| Bolts eased further and push screw tightened further | deficit of 711-724" at the end of the test (never engaged) | 5" | – | catches, then lets go |
| Set back by feel, "on the edge between loose and tight" | **274-287"** | 3.5-7.4" | 29-30" | 7 |
| Push screw as tight as felt right | deficit of 706-743" at the end of the test (never engaged) | 0-2" | – | catches, then lets go |
| Set back to the middle | **277-288"** | 0-8" | – | 7-8 |

At both ends of the window, going into motor minus, the tube caught early, moved 10-27 arcseconds a move for two or three moves, then almost stopped for several more before taking up again; going into plus it did not take up until about the 11th move (Fig. 7). Whether the block gives way under load or the worm binds at a tight spot is not yet known.

**Full validation at the middle setting** (11 December, 04:19-05:09, 6 rounds of 20 moves, all 240 pictures matched, nothing touched): every reversal engaged stably, at move 7 going into minus and move 8 into plus; once engaged the tube moved 59.7-61.4 arcseconds for each 60 counted; the wrong-way swing was 7.7-9.1 into minus and 0-2.4 into plus. The comparison with the other full runs:

Every figure here leaves out the first leg of each run, as the method says. (Revision 2 gave 298 with it included; without it the mean is 299.)

| Full runs only, first leg left out | Lost motion | Mean | Engaged at move | Wrong-way | Sideways peak |
|---|---|---|---|---|---|
| A00, 8 Dec (wall by day) | 513-566" | 539" | 9-12 | 2-28" | 39-45" |
| End plug firm, 10 Dec (LED) | 328-376" | 355" | 7-10 | 2-7" | 41-44" |
| Worm block reset, 11 Dec (LED) | 287-313" | 299" | 7-8 | 0-9" | 27-31" |

Against A00 that is 45% less; against the full run at the start of the same night, 16% less. The 9 December short test at the firm plug (368-381) and the earlier best block setting (249-275, short tests) are not full runs. The short test at the final setting (277-288) read 10-25 arcseconds below the full run at the same setting; the gap between the 249-275 setting and the final full run also includes the screw moves made between them.

At guide speed (7.5 arcseconds per second, 60-arcsecond moves) on 10 December, at the firm plug, the single measured reversal lost 418 arcseconds (the first leg, 396, is a take-up, not a reversal), against 328-381 at 120 arcseconds per second the same night. One reversal cannot tell speed from drift.

![Fig. 7. Engagement after a reversal, round 2: the firm-plug full run, the best block setting, the final full run, and the two settings either side that caught and then let go.](../img/dec-brief-fig7-block.jpg)

What the series does not separate: the push screw changes the mesh depth and the force holding the block against the bolts at the same time, so mesh clearance, the block's clamping, its alignment, distortion of the block or housing, and the quality of tooth contact all remain possible explanations of the narrow window. The block has not been seen to move.

### Movement across the Dec line

![Fig. 5. The tube's motion perpendicular to the Dec line during take-up, round 2 of each end-plug run. It rises during engagement, peaks after 600-800 arcseconds of motor motion, and then partly returns.](../img/dec-brief-fig5-sideways.jpg)

The sideways movement:
- reverses sign with the direction of drive;
- peaks after the tube is already following the motor;
- then drifts partly back.

A constant error in the fitted Dec line would give a straight sideways drift, not a hump, so the hump is not that. Its size compares with the other figures as follows:
- At the end-plug settings it went 39-45, then 63-68, then 39-44, then 37-41 arcseconds.
- During the mesh change it went 43-48, then 27-31, while the wrong-way swing tripled.
- At the end-plug settings it rose and fell with the swing, but not in proportion. During the mesh change it went against it.

### Balance and load (7 December)

Known weights were strapped to the tube, 25 cm from the Dec axis, to load the worm either way:

| Load | Lost, into minus | Lost, into plus | Wrong-way, into minus | Wrong-way, into plus | Sideways peak |
|---|---|---|---|---|---|
| Balanced | 475-479" | 501" | 20-33" | 6" | 46-51" |
| 300 g front (0.74 N m) | 514-521" | 525" | 35-36" | 6" | 44-48" |
| 600 g front (1.47 N m) | 507-532" | 533" | 46-52" | 4" | 54-55" |
| 300 g back | 553-567" | 548" | 20-21" | 4" | 51-53" |
| 600 g back | 573-578" | 579" | 12" | 4.5" | 43-44" |
| Balanced again, twice | 535-573" | 534-603" | 38-45" | 4" | 45-53" |

What load changed:
- The swing going into motor minus follows which side the load is on: largest with the load in front, smallest with it behind.
- Load did not remove the lost motion at any setting.
- The two balanced repeats lost 60-100 arcseconds more than the first balanced run, so part of the load series is drift (see below).
- With the motors stopped, moving 600 g from back to front moved the tube about 1,100 arcseconds. The tube is not held between the ends of the slack. It rests where the load puts it.

### Drift with use

![Fig. 4. Lost motion round by round in the five full-length runs, nothing touched within each run.](../img/dec-brief-fig4-drift.jpg)

- The baseline run rose about 12 arcseconds a round both ways: 513 to 566 going into minus.
- Plug step 2 rose about 4 a leg.
- Plug step 1 showed no steady rise.
- The firm-plug full run of 10 December rose about 7 a round going into minus (328 to 364) and 11 into plus (333 to 376); the worm-block full run of 11 December about 3 and 4 (287 to 303, 297 to 313).
- Over the 7 December balance series, three nominally balanced runs went 477, then 540, then 562 arcseconds.
- With the motor counts unchanged, the target's starting place moved about 900 arcseconds across that series.

### Guide speed (9 December, firm setting)

Engaged moves of 30 arcseconds at guide speed (7.5 arcseconds per second) gave 16-38 arcseconds each: mean 27.8, standard deviation 5.6. There is not yet a baseline at another setting to compare this with, so it says nothing yet about drag or preload.

## Components and the evidence so far

| Component | Evidence for | Evidence against or limit | Status |
|---|---|---|---|
| Motor and pinion | – | Filmed indoors on 4 December, the first brass gear followed the motor's counts within about 18 arcseconds rms (50 at most) through a reversal. | weakened as the main cause; not tested under imaging load |
| The two brass spur gears | The second gear lagged the first by 85-95 arcseconds at the axis (4 December, indoors, unloaded). | Not measured since; if unchanged it would be close to a third of the remaining 299. | open; to measure at the current setting |
| Worm end float or the worm's bearing restraint | The plug controls the wrong-way swing, both up and down, and loosening it added about 260 arcseconds of loss. | End float alone would be expected to give a clean dead zone, not gradual engagement. | strongly involved; the motion itself not seen |
| Worm-to-wheel mesh and the block's clamping | Changing it tripled the swing and reduced the sideways peak (7 December). On 10-11 December the bolts and push screw together moved the lost motion between about 300 and 870 arcseconds. | The two are set by the same three screws, so mesh depth and clamping cannot yet be told apart. | strongly involved |
| Worm carrier moving or flexing | It would fit the gradual take-up, the sideways motion and the load effect. | The carrier is rigid by hand. | open |
| Second brass gear on its shaft | – | Not measured. | open |
| Dec clutch | It could give under changing torque. | Tightened and cleaned; steady once engaged. | lower |
| Main axis bearing and preload | – | Not adjusted or measured since 3 December. | open |
| Lost motor steps | – | Not measurable here: the counts are the controller's, the motor has no encoder. Once engaged the tube follows the counts at 0.95-1.01, so there is no evidence of sustained lost movement once engaged, within these limits. | not excluded; no evidence for it |

## Hypotheses still open

These are untested explanations, not findings.

- **The worm moves bodily under load.** It could shift along its axis, sideways in its bearings, or by tilting. The end plug restrains part of that movement. This fits the plug's effect on the swing. It was put to me by a gear engineer who read the first report.
- **The worm sits at the wrong height or angle to the wheel**, so tooth contact is off-centre and the mesh adjustment is compensating for alignment. That would fit the narrow window.
- **The wheel sits at a different height since the thrust bearing was removed** on 3 December.
- **The wheel is eccentric**, so the mesh changes around the wheel. Not tested: every run so far is at nearly the same wheel position.
- **The end plug can be overtightened.** On 30 November, before the rebuild, it was found too tight ("crunchy") and set just short of that. The limit has not been found since the rebuild.
- **The remaining ~300 arcseconds has a separate cause.** Possibilities are mesh clearance, wear, or compliance elsewhere in the chain.
- **The sideways movement comes from something other than the worm.** It changes in different ways with the mesh and the plug, so it may come from the axis bearings or the clutch.
- **The drift with use is something settling, creeping or warming as the axis is worked.**

## Planned measurements

Planned in this order, without touching the adjusters in between:

Agreed with the owner on 11 December: the worm-block screws are left as they are, and the end plug comes first. In order:

1. The end plug, a very small step tighter, stopping at any sign of binding (the rate once engaged falling, or the catch then let-go), mindful that it was found overtightened on 30 November.
2. Short tests at four places a quarter of a worm turn apart (about 1.38° of Dec each, if the wheel has 65 teeth), set by the motor's counts, and then the first place again to separate phase from drift. A swing that comes and goes once per worm turn would point to a bent or eccentric worm, shaft run-out or phase-dependent tooth contact. The same swing everywhere would weaken those, without showing that the support is the cause. One worm turn moves the wheel only one tooth, so this tests the worm, not the wheel.
3. The wheel's position: short tests at several places well apart round the wheel (tens of degrees of Dec), to see whether the lost motion changes round it (eccentricity, or a tight spot).
4. Worm height and angle against the wheel, and the wheel's height since the thrust bearing came out.
5. The worm's radial bearing clearance, and direct displacement: a dial indicator on the end of the worm shaft (axial) and on the shaft or carrier next to a bearing (radial), during a reversal under load. The housing is not magnetic, so it needs a clamped mount.
6. The spur gears at the current setting: the two brass gears filmed through reversals again, to see whether their 85-95 arcseconds remains.
7. Alongside: a binding check (slow and fast moves each way, the counts against the picture), more untouched repeats, and a guide-speed test with several reversals.

Done already: the full 240-move test (11 December), untouched short repeats (11 December, within 4 arcseconds), the worm mesh as a separate adjustment (10-11 December).

## Engineering feedback requested

I'd be grateful for a view on any of these:

1. What mechanism could explain the wrong-way movement on reversal, and why it is so sensitive to the end plug?
2. What could explain the sideways movement during take-up? It peaks after engagement, partly returns, and responds differently to the mesh and the plug.
3. Why would about 300 arcseconds of lost motion remain once the wrong-way movement has nearly gone and the worm block is set at its best?
4. Why does the worm block have such a narrow good window, with a catch-then-let-go on either side of it? Could the worm be sitting at the wrong height or angle to the wheel?
5. Which measurements would best isolate the component responsible?
6. Are there design changes that would address this, such as different bearings for the worm, a preload arrangement, or a spring-loaded worm?

Replies are welcome through whoever sent you this link, or as an issue on the project's repository: https://github.com/Ryan-Clinton/telescopeyoke/issues

## Data

Every figure here is drawn from these files, with the short script that makes them (`python3 make_report.py plot`, needs numpy and matplotlib):

- `moves.csv`: every move of every run in the figures (2,698 moves, 6 December to 11 December). For each: run, round, direction, the motor's counted motion, the tube's motion along and across the Dec line, and time.
- `legs.csv`: the figures above for each of the 150 legs, with `engagement` (stable, unstable, none, short leg), `lost_is_lower_bound`, and the sideways peak on both lines (`sideways_peak_arcsec` on the figures' line, `sideways_peak_stored_arcsec` on the measuring program's).

More method detail, the continuous and paused reversal tests, and the motor-stopped holds are in [the first report](../2026-12-07-dec-backlash-investigation/).

## Revisions

- **Revision 1, 10 December 2026.** First version: the end-plug series up to the firm setting, the mesh change, the balance series, the sideways analysis for every run, and the planned tests.
- **Revision 2, 11 December 2026.** The worm-block series of 10-11 December and its full 240-move validation (mean 298 arcseconds); summary, components, open questions and planned measurements brought up to date. Figures and data files not yet updated.
- **Revision 3, 11 December 2026.** Figures 3 and 4 and both data files now include every run of 10-11 December, and a new Fig. 7 compares stable engagement with the catch then let-go. Corrected: the motor counts are the controller's and cannot show a missed step; the first leg is left out of the full run, as for every other run (mean 299, not 298); the full runs are compared with full runs (539, 355, 299); legs that never engaged are lower bounds, not lost motion; the earlier 249-275 setting is kept apart from the final one; the method states how each line is fitted and how much it matters. Added: the PHD2 threshold from its manual, the guide-speed test, the untouched repeats, more hypotheses (worm height and angle, wheel height, wheel eccentricity, the end plug's overtightening on 30 November), the worm-phase and wheel-position tests kept apart, and the open questions that follow from them.
- **Revision 4, 11 December 2026.** Wording: legs that never engaged are a motion deficit at the end of the test, not a lower bound on lost motion; what an unstable leg's figure measures; the fast check's 3-move legs are a speed check, and the last "no motor steps were missed" removed; the guide-speed test quotes its one reversal (418); the 3.2-arcsecond line difference applies to reversals (first legs up to 10.2); the planned measurements put in the agreed order, end plug first; Fig. 3 shows short legs hollow too. `legs.csv`: `lost_is_lower_bound` renamed `deficit_only`.
