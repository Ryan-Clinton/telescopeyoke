<!-- A copy of what was posted to https://ryanclinton.uk/astro/2026-12-10-dec-drive-engineering-briefing/ (revision 2, 11 December 2026), kept here for review. The site is the published copy. -->
+++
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

**Revision 2, 11 December 2026.** This page is kept up to date as the tests continue. Each revision is listed at the end.

## Summary

The declination axis of my Sky-Watcher EQ3 Pro loses motion every time the drive reverses. It is a stepper-driven worm drive, and the motor's own step counts are read back after every move. Since a service on 30 November the lost motion has been 370-600 arcseconds (6-10 arcminutes). For guiding, a few arcseconds matter.

What the measurements show:

1. **Engagement is gradual, not a dead zone followed by full motion.** After a reversal the tube barely moves for 2-6 moves of 60 arcseconds. It then speeds up over another 4-7 moves and follows the motor 1:1 from about the 8th to 12th move (Fig. 1).
2. **The tube first moves the wrong way.** On a reversal the tube first moves 0-98 arcseconds against the commanded direction before it turns round (Fig. 2).
3. **The worm's end plug controls that swing, and it can be undone.** Tightening the plug in two steps took the swing from 56-76 arcseconds to 19-22, then to 2.5-5.6. Loosening it sent the swing back to about 45-50 and the lost motion up to about 730-750 arcseconds. At the firmest setting the lost motion was 368-381 arcseconds.
4. **The worm block has a narrow good window** (10-11 December). With the two outer bolts eased and the middle push screw holding the block, lost motion fell to 287-313 arcseconds (mean 298) over a full 240-move run, the wrong-way swing to 0-9 and the sideways peak to 27-31. A little either side of that window the tube catches and then lets go again, and the loss jumps to 700-870 arcseconds.
5. **About 300 arcseconds of lost motion remains** at the best setting found.
6. **The tube moves about 27-68 arcseconds sideways during take-up.** That is perpendicular to the Dec motion. The sideways movement rises to a peak and partly returns (Fig. 5), and it does not track the wrong-way swing. When the worm mesh was tightened, the swing tripled and the sideways peak fell by a third. When the end plug was tightened, both fell.
7. **The loss grows with use.** Within one run, with nothing touched, the lost motion rose by about 5-13 arcseconds a round in two of three full-length runs (Fig. 4), and by 3-5 a round at the best worm-block setting.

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
- **The motor's motion** is the board's own count for that move, read before and after. It is not the commanded figure, so a missed step would show.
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
- The "along" line is fitted from the engaged moves. Recomputing "across" independently agrees with the stored figures to within 1.5 arcseconds.
- Mechanical noise between untouched runs has not yet been measured: see Limits.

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

At the firm setting, a check with fast moves (300 arcseconds at 600 arcseconds per second) lost 334-358 arcseconds with no wrong-way swing and a sideways peak of 23-33. The tube moved 291-295 arcseconds for each 306 counted once engaged, and no motor steps were missed.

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
| Both outer bolts tightened (deeper mesh) | 603-618" | 24-28" | 59-62" | 12-13 |
| Then the push screw tightened (shallower) | 460-484" | 6-25" | 38-64" | 10-12 |
| Then the left outer bolt eased a little | 597-624" | 9-45" | 51-57" | 11-13 |
| Then the right outer bolt eased the same | 855-874" | 10" | – | none within 15 |
| Then the push screw tightened a small turn, bolts left eased | **249-273"** | 3-6" | 32-33" | 6-7 |
| Untouched repeat | **253-275"** | 3.5-7" | 32-33" | 6-7 |
| Bolts eased further and push screw tightened further | 711-724" | 5" | – | catches, then lets go |
| Set back by feel, "on the edge between loose and tight" | **274-287"** | 3.5-7.4" | 29-30" | 7 |
| Push screw as tight as felt right | 706-743" | 0-2" | – | catches, then lets go |
| Set back to the middle | **277-288"** | 0-8" | – | 7-8 |

At both ends of the window the tube caught early, moved 10-27 arcseconds a move for two or three moves, then almost stopped for several more before taking up again. Whether the block gives way under load or the worm binds at a tight spot is not yet known.

**Full validation at the middle setting** (11 December, 04:19-05:09, 6 rounds of 20 moves, all 240 pictures matched, nothing touched):

| | Baseline A00 (8 Dec) | End plug firm (9 Dec, short test) | Worm block reset (11 Dec, full run) |
|---|---|---|---|
| Lost motion | 513-566" (mean 539") | 368-381" | **287-313" (mean 298", sd 8)** |
| Wrong-way, into minus | 18-28" | 4-6" | 7.7-9.1" |
| Wrong-way, into plus | 2-6" | 2.5" | 0-2.4" |
| Sideways peak | 39-45" | 37-41" | 27-31" |
| Engaged at move | 9-12 | 8-10 | 7 (minus), 8 (plus), every leg |
| Drift a round | about 12" | – | 3-5" |
| Rate once engaged, per 60" | – | – | 59.7-61.4" |

That is 45% less lost motion than A00 and about 20% less than the firm end plug. The short tests read 10-20 arcseconds lower than the full run: their legs are shorter and the drift adds a little each round. A00 was measured on the wall by day, not the LED by night.

The figures, `moves.csv` and `legs.csv` have not yet been updated with these runs.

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

![Fig. 4. Lost motion round by round in the three full-length runs, nothing touched within each run.](../img/dec-brief-fig4-drift.jpg)

- The baseline run rose about 12 arcseconds a round both ways: 513 to 566 going into minus.
- Plug step 2 rose about 4 a leg.
- Plug step 1 showed no steady rise.
- Over the 7 December balance series, three nominally balanced runs went 477, then 540, then 562 arcseconds.
- With the motor counts unchanged, the target's starting place moved about 900 arcseconds across that series.

### Guide speed (9 December, firm setting)

Engaged moves of 30 arcseconds at guide speed (7.5 arcseconds per second) gave 16-38 arcseconds each: mean 27.8, standard deviation 5.6. There is not yet a baseline at another setting to compare this with, so it says nothing yet about drag or preload.

## Components and the evidence so far

| Component | Evidence for | Evidence against or limit | Status |
|---|---|---|---|
| Motor and pinion | – | Filmed indoors on 4 December, the first brass gear followed the motor's counts within about 18 arcseconds rms (50 at most) through a reversal. | weakened as the main cause; not tested under imaging load |
| The two brass spur gears | The second gear lags the first by 85-95 arcseconds at the axis. | That is well short of the total. | a small part |
| Worm end float or the worm's bearing restraint | The plug controls the wrong-way swing, both up and down, and loosening it added about 260 arcseconds of loss. | End float alone would be expected to give a clean dead zone, not gradual engagement. | strongly involved; the motion itself not seen |
| Worm-to-wheel mesh and the block's clamping | Changing it tripled the swing and reduced the sideways peak (7 December). On 10-11 December the bolts and push screw together moved the lost motion between about 300 and 870 arcseconds. | The two are set by the same three screws, so mesh depth and clamping cannot yet be told apart. | strongly involved |
| Worm carrier moving or flexing | It would fit the gradual take-up, the sideways motion and the load effect. | The carrier is rigid by hand. | open |
| Second brass gear on its shaft | – | Not measured. | open |
| Dec clutch | It could give under changing torque. | Tightened and cleaned; steady once engaged. | lower |
| Main axis bearing and preload | – | Not adjusted or measured since 3 December. | open |
| Lost motor steps | – | The motion is counted, not assumed; the fast check missed no steps; the ratio once engaged is 0.95-1.01. | unlikely |

## Hypotheses still open

These are untested explanations, not findings.

- **The worm moves bodily under load.** It could shift along its axis, sideways in its bearings, or by tilting. The end plug restrains part of that movement. This fits the plug's effect on the swing. It was put to me by a gear engineer who read the first report.
- **The remaining ~300 arcseconds has a separate cause.** Possibilities are mesh clearance, wear, or compliance elsewhere in the chain.
- **The sideways movement comes from something other than the worm.** It changes in different ways with the mesh and the plug, so it may come from the axis bearings or the clutch.
- **The drift with use is something settling, creeping or warming as the axis is worked.**

## Planned measurements

Planned in this order, without touching the adjusters in between:

1. A binding check at the worm-block setting: slow and fast moves each way, the counts against the picture.
2. ~~The full 240-move test~~: done at the worm-block setting on 11 December (above).
3. Three or four short tests with nothing touched, back to back, to measure the noise between runs.
4. A guide-speed test once engaged, one direction only, as a first baseline.
5. Short tests at four places a quarter of a worm turn apart (about 1.38° of Dec each, if the wheel has 65 teeth), set by the motor's counts, and then the first place again to separate phase from drift. A swing that comes and goes once per worm turn would point to a bent or eccentric worm. The same swing everywhere would point to the support.
6. Direct displacement, after these: a dial indicator on the end of the worm shaft (axial) and on the shaft or carrier next to a bearing (radial), during a reversal under load, at the loose and firm plug settings. The housing is not magnetic, so it needs a clamped mount.
7. Then the worm mesh as a separate adjustment.

## Engineering feedback requested

I'd be grateful for a view on any of these:

1. What mechanism could explain the wrong-way movement on reversal, and why it is so sensitive to the end plug?
2. What could explain the sideways movement during take-up? It peaks after engagement, partly returns, and responds differently to the mesh and the plug.
3. Why would about 300 arcseconds of lost motion remain once the wrong-way movement has nearly gone and the worm block is set at its best?
4. Why does the worm block have such a narrow good window, with a catch-then-let-go on either side of it?
5. Which measurements would best isolate the component responsible?
6. Are there design changes that would address this, such as different bearings for the worm, a preload arrangement, or a spring-loaded worm?

Replies are welcome through whoever sent you this link, or as an issue on the project's repository: https://github.com/Ryan-Clinton/telescopeyoke/issues

## Data

Every figure here is drawn from these files, with the short script that makes them (`python3 make_report.py plot`, needs numpy and matplotlib):

- `moves.csv`: every move of every run in the figures (1,528 moves). For each: run, round, direction, the motor's counted motion, the tube's motion along and across the Dec line, and time.
- `legs.csv`: the figures above for each of the 80 legs.

More method detail, the continuous and paused reversal tests, and the motor-stopped holds are in [the first report](../2026-12-07-dec-backlash-investigation/).

## Revisions

- **Revision 1, 10 December 2026.** First version: the end-plug series up to the firm setting, the mesh change, the balance series, the sideways analysis for every run, and the planned tests.
- **Revision 2, 11 December 2026.** The worm-block series of 10-11 December and its full 240-move validation (mean 298 arcseconds); summary, components, open questions and planned measurements brought up to date. Figures and data files not yet updated.
