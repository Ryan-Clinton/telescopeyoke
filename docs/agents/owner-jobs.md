# The owner's rig: jobs owed

[The owner's rig](owner-rig.md) · [The 19-20 November Dec write-up](../nights/2026-11-19/dec-slack.md)

What is owed on the owner's rig and not yet done, so an agent working
there can pick it up. Read it at the start of a daytime conversation and
before setup; strike a job out (delete it) when it is done, with where its
result is recorded.

Each job says what it needs (code, the pretend mount, stars, hands, the owner's word), never just "daytime" or
"later": code is done when it is found, and a code change from a review is made in that review's round, not
listed here. While the Sun is up and jobs sit under "Code, no hands needed", the Stop hook sends the agent back
to them (the owner, 21 December 2026: the guider's changes waited from 11:09 to 16:08 as "daytime work").

In order of use: [the next clear night](#the-next-clear-night), [by day with the kit](#by-day-with-the-kit-indoors-or-out),
[weather](#weather-checks-as-nights-come), [code](#code-no-hands-needed), [pictures](#pictures-in-progress), [deferred](#deferred-or-legacy) and
[settled](#settled-not-to-be-done). Job numbers are kept, as other pages name them.

## The next clear night

Ekos first, as everything else needs focus; then the polar alignment (job 48); then PHD2.

### Ekos focusing

- From the 21 December false focus ([review](../nights/2026-12-21/setup-review.md#1-the-false-focus-a-b-d)),
  daylight, code: (1) the Ekos settings that let a flat curve (HFR 1.45-1.49 over 800 counts) pass as focused, and a check
  frame after every Ekos result, through an existing Ekos option first; (2) readiness to tell a focus Ekos reported from one
  a check frame verified; (3) the job board to stop requeueing when the same failure reason is acked again and again, and ask for a look at
  the frame and the security camera (five polar tries acked as "cloud again"; HFR 25 at 17:06 and 17:31 unread).
- From the same review (code): a session that gives the kit to another writes what it leaves (the mount's pointing, the focuser's
  real position against any cached light focus, both cameras' framing, the services it owns and whether to adopt them); 21 December
  left all four wrong. And `schedule.py`: a step whose job was stopped stays "running" and `skip` refuses it (17:45).
- The first refocus part way through a run, the camera cold (job 36 below): its `focusing again` and `focus:` lines, the star
  widths before and after, the sensor temperature in the frames either side. On since 20 December 2026; a focus that fails stops the run.
- Why focus was about 2,090 counts further in on 20 December (12283) than on the 18th (14371): not known. Note the count and the
  air temperature at each night's first focus; nothing more until it happens again.
- **What PHD2's settling costs**: each guided frame now says the seconds it waited (`GUIDWAIT`) beside whether it had
  settled (`GUIDESET`). After a whole PHD2 night: the waits, dither to settled, frames begun unsettled, and their
  star width and roundness against the settled ones. The one run so far (M45, 18 December, 30 s frames): 19 of 21
  settled, 10 s between frames in the middle, 139 s at most.
- Donut Buster from a far defocus: with the start scan it did not find focus from 2,090 counts out (20 December 2026). Start near
  focus (the focus skill says how to find which way it lies).
- One filter change by a kept offset after an Ekos focus, the HFR checked after it: `filters.change` ends
  its move outward on this rig (its `-slack` through `indi_scale` -3.125) while Ekos ends inward, so the
  change may be out by the slack. Read from the source, not measured.

### The security camera's cloud map

- `skycam.py` against the telescope's own frames: after a night with both going through patchy cloud, compare `cache/skycam.jsonl`
  with the frames' star counts when the target was inside the camera's view (bearing 170-270°, `toward`). Until then it is evidence
  only: it starts, stops and scores nothing. Seen right by eye: broken cloud (20 December 2026, 17:22) and its view clouding over whole (18:43 to 18:48, 42 of 49 stars to none). Against the telescope the same evening, which looked at another part of the sky: the camera had 7 of 49 stars covered at
  18:43 and all at 18:48, the telescope's frames went at 18:49; stars came back in both at 19:42 to 19:43; a one-minute gap the
  telescope saw at 19:23 was cloud to the camera. One evening, so not yet a figure for how early it warns. With the Moon 85% lit and 55° up (20:54-20:59) it still read clear and patchy right, judging fewer stars (27 against about 50) as the noise rose a fifth and its stars set; with fewer than 8 judged it says unknown. Not yet seen: dew on its window.

### PHD2 guiding

- PHD2 guiding, next clear night (from 17 December's log, `cache/phd2-home/PHD2/PHD2_GuideLog_2026-12-17_233024.txt`): RA was 6.4" RMS over 193 settled frames (4.2" without six early outliers), against 1.22" RMS from the native guider on 1-2 December, at the same 4.77"/px. Dec was 3.6" RMS, with 99 south and 18 north pulses under Dec mode Auto. Before any mechanical change, in this order: (1) PHD2's Guide Assistant, which measures RA periodic error and drift unguided, plus Dec backlash; (2) RA guided with Dec off; (3) Dec one way only (south or north, by the drift the Guide Assistant measures). Separate mechanics from settings, calibration and cloud first.

- Dec home out about 3.5° (17 December 2026): the first solve after EQMod's GoTo to M45 was off by +219' in Dec, and polaralign said home was out by at least 3.2° on Dec. The physical home mark, the encoder reference EQMod adopted and the pointing error are not yet told apart. Check with `./mount.py findhome` / `truehome` on the next clear night.

- PHD2's dithers, compared by its own log: random against spiral, and RA only (Dec is slow to reverse here), each with the
  seconds to settle that `shoot.py` now prints. Ours have settled in 8 to 23 s, some hitting the 50 s limit on 14 December.
  Choose by the seconds lost and the pattern left in the stack; no dither code of our own.
- Where a guided run's start goes: `./history.py` has the guider taking about 4 minutes to start (native guider, 59 runs),
  most of its start. Read PHD2's own start the same way after its first whole night.

- Then whole nights guided by PHD2, which is what retires the native guider (below).

### Setup and calibration

48. **Polar align, then mark the tripod's feet with three washers** glued
   to the slabs, each foot in a washer's hole (the owner, 5 December 2026,
   in place of drilled dents: "i cant re-do holes so im going to go with
   washers"); Evo-Stik Sticks Like Sh*t, applied at +5 °C or more on the
   slab, so on a mild cloudy day, covered overnight. The scope is no longer
   polar aligned, and rain has washed the foot stickers away for the third
   time. The first job of the next clear night. Straight after the
   alignment, `./landmark.py remember NAME` on a distant fixed light or
   chimney, so the azimuth can be checked by day from then on
   (`./landmark.py check NAME`). Then job 9.

19. **Collimation** for Gary: 14% off centre, towards the left of the
    frame (20 November).

### The filter science: built on 21 November, still to prove on the sky

Each result goes in `docs/validation.md` when it has run on real data, and
its job comes off this list.

26. **Tabby's baseline.** 21 November gave the 183M's first night in L
    (11.879 ± 0.011), B (11.832 ± 0.040), R (11.804 ± 0.019) and G
    (11.880 ± 0.014). 22 November gave the second: L 11.849 ± 0.018, B
    11.802 ± 0.013, R 11.858 ± 0.028, G 11.835 ± 0.039, each within 2 sigma
    of the first. Each band needs three nights before a dip or colour
    change can be judged: `./starwatch.py tabby`, then `--colour`.
27. **`./starwatch.py tabby --colour` from start to finish.** On 21 November
    B and R were finished by hand after the fix that takes both bands before
    stacking, so the command as it now stands has only had a dry run.
28. **Tabby's proposed 1.1% transit.** Next windows from 14 and 16 January
    2027. Before them, `./starwatch.py tabby --transit-reach` must say the L
    nights are steady enough. It compares nights; it has not recovered a
    real 21-hour transit in a time series.
29. **The 183M's L references for M31 and M33.** The patrols' first good
    dark visits make them. Dark, Moon-down evenings with both well up:
    28 November 18:20-20:20, 29 November to 22:00, 30 November to 23:30.
50. **Search Andromeda's 16 December frames** (no sky, no hands). Restacked calibrated on 20 December, M31
    (`20261216-211154`) and P3, P4, P6, P7 and P8 of that night. Still to do: try the
    centre as this camera's first reference (`./reference.py M31 --trial`), then search what has one.
30. **Nova follow-up in R and Ha**, `./patrol.py M31-P4 --characterise
    M31-P4-20261018-225844-001,M31-P4-20261018-233620-003`, on a dark night
    after job 29. Not yet run on the sky. Those candidates were last seen at
    G 17.4 and 18.0, too faint under a bright Moon.
31. **The filters compared fairly.** Every filter has a first depth from
    21 November (half of planted stars: B 15.62, G 15.75, R 15.05, Ha 15.32,
    OIII 16.22, SII 15.81), but from different fields, exposures and sky.
    Ranking them needs the same field on the same night.
32. **L or R for transits**: a whole transit in each on shared nights, then
    `./precision.py SESSION --planet NAME` and `--compare FIELD`. One shared
    night is provisional, two wins are firm. `precision.py`'s mono path has
    not yet run on a real 183M transit.
35. **Mineral Moon from B, G and R** (`./ty lucky capture --filter`, stack
    each, `./ty lucky mineral --mono B G R`), and **a supernova's colour**
    (`./patrol.py TARGET --colour-at RA,DEC`): both built, neither run on
    the sky. The owner chose not to run them on 21 November.
36. **Focus during a run** (`refocus.py`, `docs/focus.md`): built 21 November.
    First triggered on 22 November at 20:40 (the focuser 1 °C cooler), when
    cloud took the stars part way and it went back where it started, so it
    has not yet been seen to improve focus. Through Ekos with the camera cold since 20 December, not yet triggered. The next clear run will: read its `focusing again` and `focus:` lines, check the stars
    after it, and record the result in `docs/validation.md`. Its 1.25 width
    trigger is a first estimate.
37. **The Moon's filter advice** (`filters.for_moon`): it changes where the
    Moon doubles the sky, from one moonlit L run. Measure it by band as
    moonlit runs come in.
38. **The Omni 1.25" Barlow**, for another night: on the guide scope
    (`docs/autoguiding.md`) and on the 183C for the Moon and planets
    (`docs/lucky-imaging.md`). Check its marking says 2×, and try focus by
    day first. The owner was thinking of sending it back: keep it until then.

## By day, with the kit (indoors or out)

- **The 183M kept by INDI all evening** ([why](../roadmap.md#handing-work-to-established-software)). Indoors, its 12 V and
  USB in, cap on, no keeper: `./myfp2.py serve --camera` as a job, then `./indicam.py bench` (3 hours: the cooling ramp,
  two hours of cold 60 s frames, their headers, Ekos opened and closed half way, the warm-up) and `./indicam.py replug`.
  First run 19 December 2026, stopped: the driver's ramp and our own steps were both steering the cooler, and the sensor
  stuck at -0.9 °C. Run again the same night: 120 of 120 frames, steady at -5.5 to -4.9 °C for the first hour, then NOT PASSED: Ekos's
  visit stopped the cooler (mended in `ekos.py`; [what it was](../roadmap.md#handing-work-to-established-software)), and
  the second hour was warm. The driver's own ramp fell 6 °C in the first minute, so the cooling is by our steps.
  Ekos Capture as the only exposer then PASSED on the camera, warm (`./ekoscapture.py bench`). A short cold run
  after the mend was stopped by the guard as it began to cool (02:13, 20 December: 12.5 °C with 19.9 °C asked), and the
  fault was cleared that morning with no hands. Still owed: KStars's own newer driver on the bench beside ours
  (the roadmap, "A newer driver first", with the order to check it in); if it cools gently, the two
  hours cold with Ekos's visit in it, and `replug`, which needs hands on the USB lead.
- **INDI's cold start, with the target set first** ([why](../validation.md#20-december-2026-the-183ms-cooler-at-a-cold-start-and-after-a-fault)).
  Not needed for a focus since 20 December 2026: the camera is handed over cold (docs/camera-session.md). Wanted only if INDI is to
  cool the camera itself.
  Then KStars's newer driver as it comes, after `./keeper.py reset`: does it set the target before the cooler goes on (its source), and
  is the start gentle? If not, the same with `put_Temperature` before `activateCooler` in `ToupBase::SetTemperature`, three starts after
  a power cut; if it holds, offered to its authors (their tracker: the owner's go).
- **EQMod's 20° floor on the real mount**: `./indimount.py serve` now sets it and reads it back (19 December 2026, shown
  on its simulator by `./indimount.py sim`). Then one GoTo below the floor asked of EQMod itself, which must not move.
- **Ekos's polar alignment on the real mount** (a clear spell with the kit out; done on the simulators on 19 December 2026,
  `./ekospolar.py sim`, findings in the roadmap): `measure` given our own GoTo for its moves and the 183M on INDI, its figure set beside
  `polaralign.py`'s the same night, before either bolt is turned by it.
- **Tabby's watch moved onto `photometry.py`** (no kit needed): the Photutils measurement is written and tried on the five
  kept L nights (`docs/nights/2026-12-20/photometry.md`); `starwatch.py` still records, judges and gates on its own sums.
  Before the windows of 14 and 16 January 2027.
- **Why one star's level moves by about 19 mmag from night to night** (no kit needed at first, the `investigate` skill):
  `docs/nights/2026-12-20/photometry.md`. It matters most for the 0.10 mag eclipse of March 2027, whose nights must agree
  to 0.010. The flat at photometry's gain and the same pointing every night come first.
- **An L flat at gain 400, with its flat-dark**, at the next flats and before the first run of a star asked for (the first
  eclipse is 23 December, the better one 31 December): `./calibrate.py flat --gain 400`. Until then every run at
  photometry's gain is marked doubtful and counts towards no baseline (`./askedfor.py` says so under each star). Once it
  is kept, the runs already taken are measured again (`./photometry.py SESSION`), oldest first.
- **The first run of each star asked for**: the highest counts `photometry.py` prints, for the star and its comparison
  stars, against 3800. Too bright: the exposure in `askedfor.settings_for` is shortened before the next. Its
  `results/ID.json` in `~/common/observing` is committed there and pushed. None measured yet.

1. **Tube clearance on the west side near the meridian.** Every failed GoTo
   of 19-20 November 2026 was on the west side within about an hour of the
   meridian with the tube near vertical; the owner thinks the tube catches
   the tripod leg there and lowered the scope. The 17 November check
   (`docs/nights/2026-11-17/clearance.md`) passed east of the pier only.
   20 November, by hand: after the tube was lowered, only one position
   lets the tube's back end touch a leg: tube straight up on the east side
   of the mount, against the leg carrying the SynScan Wi-Fi box. Not yet
   checked whether the limits keep a GoTo out of it. By day, the owner
   watching, power to hand: bring the tube slowly to that place with the
   camera and leads on, write down both axes' readings where it comes
   within a hand's width, and the same near the meridian on the west side;
   then those readings become the mount's clearance limit, apart from the
   observing ones (`docs/roadmap.md`, "The mount's limits").
2. **The Dec drive**: rebuilt by the owner on 3 December; about 540" of
   backlash both ways on a fixed light (4 December), then the up-down bolts
   found slack and tightened: measure again with `landmark.py lash
   --pulses 20` (`docs/nights/2026-12-03/dec-drive.md`). Still open from
   3 December: the motor's gear slipping on Dec. Where it stands and the
   next experiment: [docs/dec-investigation.md](../dec-investigation.md)
   (7 December: the loss is after the lower brass gear). The mount goes to ANS
   Engineering after 5 January 2027 ([owner-rig](owner-rig.md)).

9. **The skyline survey again** (`./horizon.py --trace`): the tripod's legs
   were lowered "by quite a lot" on 20 November (the owner, 4 December
   2026); ralphie-side's skyline was measured on 2-3 November, higher up. After the polar alignment and the dents (job 48): the survey
   reads directions from the mount, so it waits for those.
   The security camera's sweep (`./skysweep.py`, 21 December 2026): the
   Reolink on a tripod between the three washers, about the height of the
   tube's middle; Hugin stitches; the result is set aside, on
   http://laptop:8080/skyline.html, until the owner has looked
   (`./skysweep.py use FILE --checked ...`). Then the telescope checks the
   bearings where the sweep and the November skyline differ, not a whole
   survey. Owed after: the Reolink back on its stand and
   `./skycam.py calibrate --sky` under a clear sky (the sky watch says
   "not known" until then).
   In use since 21 December 2026 (the owner: the first, level sweep "a
   better guess"; a second sweep with the camera tilted towards the house
   did not line up, the house being about 2 m away). The house stretch,
   about 290° round through north to 35°, uses the tilted sweep's estimate
   (the owner, 21 December: "go with the estimates"): 74° at north, 67° at
   15°, 57° at 30°, 78° on the wall and dish at 315-330°, 90° near 340-350°
   where a cable hid the roof. The telescope cannot settle it by day (the
   roof is 4-5 m off, 10-15 cm of focus beyond the drawtube; 21 December's
   looks were blurs). Owed, on a clear night with time to spare after the
   science: `./horizon.py --trace --only 290,300,...,30` by stars, about
   30-50 min of dark sky.

- Dec calibration unreliable (PHD2's guide and debug logs, 17-18 December): the same configured guide speed (7.5"/s on both axes, unchanged) gave Dec 8.5"/s at 00:21, 8.2"/s at 00:48 and 15.4"/s at 00:55. The last one, used for the whole M45 run, had 27 backlash-clearing steps before North, and PHD2 itself warned "RA and Dec rates vary by an unexpected amount (often caused by large Dec backlash)". RA varied 6.0-8.5"/s against 7.5 expected. Cloudy-day test on the LED, before the star tests above: identical guide-sized pulses (N, S, E, W, repeated, both after a take-up and after a reversal) sent through the native link and through PHD2/EQMod, the movement measured on the light; this says whether the rates and Dec's response are the mount or the software. RA tracking and periodic error still need stars (the Guide Assistant).

### Dec: small pulses one way, on the LED (15 December 2026 on; before any screw is turned)

The test is "Next", item 0, of `docs/dec-investigation.md`'s 14 December section. Owed first, in code: a one-way run in
`landmark.py` (a run-up in large moves, then guide-sized pulses the same way, the added-up motion asked for and seen, and
a plot), tried on the pretend mount, then on the LED. It comes before more mesh or shim work.

15 December: the code is in, `landmark.py oneway led --way-dec 1` (and `-1`), `--pattern nov10` (about 18 min) or
`steady --cycles 30` (about 12 min), tried on a pretend drive (`tests/test_landmark_oneway.py`: a smooth drive gives
what is asked, a sticking one a staircase). Not yet run on the LED. Its pulses go by the mount's own link (as guiding
does now); the ST4 wire's pulses are not covered. Owed on the LED: `still` first, then both ways, both patterns, with
the gear camera filming (`gearcam.py record`).

### Dark patch in the middle of the 183M's frames (14 December 2026)
16 December: Altair's own help article (manuals/altair-help-articles.txt, "dew on the OUTSIDE of my TEC camera optical
window") describes it: in very humid air the cooler outruns the window's built-in warmer and dew forms as a round spot in
the middle. Their fixes: cool less (-5 °C, or 0 °C when very humid) or more slowly, and a gentle dew strap on the camera's
front. The likelier cause, ahead of the drying agent (Altair's articles say nothing of one). This 183M (flags 0x836b24d9)
has no heater the software can set (no ALTAIRCAM_FLAG_HEAT): its window warmer is fixed.


Lost light, not a missing dark: it deepens with the sky's brightness, and M31's stars inside it
fell to 71% of those outside between frames 2 and 44 (20:14 to 21:15). Absent at 19:17 with the
camera warm; still there at 22:46 with the sensor at 9 C. It was plain in M31's finished picture
at 21:20 and not noticed until M33. Moisture near the sensor is likely, not shown; inside or outside
the camera's window is not known. The kit came in to dry at 22:49.
- The cap on, indoors, 23:03: a 20 s frame at the same gain and offset has no patch (the middle 0.5 ADU
  above the ring; 6.0 below it on the sky at 22:46; that frame's sensor was about 19 C, not 9).
- Gone by 23:08, indoors 19 minutes, the sensor at about 22 C: cap off on the lit room, 2 s, the middle
  877.9 and the ring 867.9 ADU (a patch as deep as on M33 would be about 160 below). So it dried or
  cleared; moisture fits. Whether it returns when cooled is not known.
- Owed: the window and the filter looked at with a torch; then, indoors, two hours at -5 C on an even
  light, a frame every 10 minutes, before any cooled imaging.
- M31 of that night (`frames/M31/20261214-201220`): the early frames are the least affected. M33's 8: not for use.
- M33 sat low and left of the middle after "centred": cause not found.

### Guide camera: 1 s and longer frames sometimes do not arrive (14 December 2026)

Cause not established. `./guidecam.py snap` at 3, 2 and 1 s (19:22 to 19:23) sent no frame within its wait; at 0.5 s it did. About five minutes later `probe` got every 1 s and 2 s frame, full size. The known fault at full size (`docs/guide-camera-fault.md`) is frames that do not arrive, so it may be that, come and gone. It is not simply `snap` at long exposures: that got 8 s on 8 December and 3 s on 12 December. By day: `snap` and `probe` in turn, several times each at 1 and 2 s, and once with `probe` started straight at 1 s as `snap` is.
The frames that came were near black (level about 3 of 255), as this camera's short frames are on clear sky. Its focus is worth a look on a bright star.

### Next daylight (from 6 December 2026's landmark tests)

- Dec spring-back on `faraerial` (~100 m, focus +220): `landmark.py still` first (wind), then `reversal --target 2` both ways; compare with the ADT box (8-16" wrong way at 28 m) to settle parallax against real swing.
- `reversal --control --rest 10`: all 4 (only 1 ran: 0.5-1.9" in 18 s, no reversal).
- Load the slack with guide-rate pulses instead of 60" jumps, then the small corrections.
- Unaided reacquisition of `adtbox` and `faraerial` from 0.5°, 1°, 2° and home: time, centring, failed matches.
- Focus sweep on the aerial; check its distance against Google Earth (the chimney with two Yagis).
- Dec lost motion: the next experiment (the worm end adjuster a little tighter, then the 6 December daylight test repeated) is section 8 of `docs/dec-investigation.md`.

- Keyboard steering (WASD, space stops) with the live picture, asked 7 Dec 2026: either a console screen on the laptop, or from the 8080 page once authentication is designed (owner to choose).

## Weather checks, as nights come

Nothing to build: the Met Office composite, pySTEPS, IMPROVER and EUMETSAT's Cloud Mask are in use
([weather evaluation](../development/weather-evaluation.md)). Owed is evidence from nights not used to choose the rule:

- The rain watch's warnings against what fell, shower by shower: warned or missed, how far ahead, false
  warnings, and how often it said unknown. The replay's 26 of 26 chose the rule, so it does not count.
- The Cloud Mask against the camera's stars (`./clouds.py --scores`), with its delay each time.
- How long the Cloud Mask's sign-in and the weather environment run untouched.

## Code, no hands needed

### Faults in what is in use now

- The security camera's calibration after the 21 December sweep: `./skycam.py calibrate --sky` under a clear sky (a plain picture works meanwhile).
- Nightly setup as one resumable command (21 December 2026, `docs/nights/2026-12-21/setup-review.md`): readiness now holds science until polar and home are measured since the kit went out, but the steps are still sequenced by the agent. Build `setup.py` (run by the `nightly-setup` skill): each step's state, times and figures kept per deployment, what invalidates it (tripod moved, home reset), resuming after any session change; tried on the pretend mount with the daytime-skyline handover first. Then a measured row in `setup-times.md` each night, aiming at about 10 minutes.
- The GoTo's focus.back_to_stars hung for 3 minutes on 21 December at 16:48: it took 37877 (cache/light-focus.json, the skyline session's light focus) as current and moved by the old half-step LANDMARK_TO_STARS while the INDI server held the focuser. On myFocuserPro2 it should read the controller's count and leave the bringing-in to Ekos (the focus skill says so).
- The procedure hook guards only `settime` (guard.py): with the runtime hold in schedule.py it matters less; decide whether to remove the skill-read check or extend it.

- The 00:40 drift on 17 to 18 December: 2.9 px/s, the sidereal rate at Dec +24, with EQMod reporting TRACK_ON. Read the EQMod and PHD2 logs of that minute for why RA tracking was effectively absent; no new diagnostic.
- Guiding performance from PHD2's own guide log and its tools (Guide Assistant, calibration review: Dec calibration varied 1.7 to 3.2 px/s), not our own measurements.
- GPCAM stalls at full size through INDI (`docs/guide-camera-fault.md`): INDI and PHD2 settings first (USB speed, subframes).
- Recovery after a camera fault (`Supervisor.recover` reconnects since 7ba969e): unproven until a stall happens during a run.
- `./phd2.py sim` did not pass cleanly on 18 December (a settle timeout on the older code, "guided False" on a 20 s frame on the newer): find why in daylight.
- Making PHD2 through EQMod the normal guiding (`[guider] backend = "phd2"` and `[mount] link = "indi"` are test settings now, put back after the night), then retiring the native guider: after PHD2 has guided whole nights here.

- schedule.py add: a patrol step given fewer minutes than the patrol's own estimate (45 for 47, 85 for 87) is silently skipped at its start (16 December, twice): warn at add time with the minutes it needs.

- Ekos's measured filter offsets have no way into our store: they stay in KStars' own database. Until
  they are read from there, a filter with no usable offset is focused in its own right. No measuring of our own.
- `[focuser] travel` is read by nothing since Ekos focuses: take the setting out of the application.

- `tests/test_steer.py::test_steering_holds_the_mount_against_other_movers` passes alone and fails after the other
  hardware tests (19 December 2026, on fb3d34b too): something earlier leaves the mount held or its owner set.
- The LED and landmark routines refuse until they work in the controller's own counts: the
  LED's focus is about 25,600 counts out from star focus, past the 40,000 bench limit from
  14371; the travel limit is set once a safe range is measured.
- A failed Ekos run is said `not confirmed back` though it is: KStars 3.8.6 has already ended and put the focuser back, so our
  abort gets no `aborted` answer in its 30 s (20 December 2026). Safe, as the place is then taken as unknown; read its end properly in daylight.
- Moves of 5 counts or fewer are refused (INDI 1.9.9's driver never reports them done).
- `tests/test_camera_session.py` once failed at its start with `AuthenticationError: digest sent was rejected` (20 December 2026) and
  not again: cause not found. `test_nightplan`, `test_observing_efficiency` and `test_askedfor` fail or pass by the order the tests run in, and one
  test in `test_motion_held` fails on older code too. The full suite has not been run on the changes of 19 and 20 December: the
  owner's say, in daylight.
- The automatic night end warms the camera even with cold work owed (`./ty jobs`); only an agent's own stop is refused. Changing it has
  been put to the auditor, no answer yet.
- The cold camera session, not yet seen on the real camera: a change of temperature between jobs, a damaged dark left out, the
  warm-up after dawn flats (`docs/camera-session.md`).
- Unrelated, found on 18 December: `tests/test_landmark_map.py::test_blank_and_foreign_looks_placed_nowhere` fails with or without the Ekos work; look at it in daylight.

### The rest

- Dec slack test, first real use since 13 December: time it (the second look and patches now after the run; the first leg ends once three moves in a row follow, `--full-lead-in` for the old way) and the first centring since the slack is taken up first.

- Reolink E1 Outdoor camera to watch the telescope: set up 12 December 2026 (192.168.1.232 on the house network, model E1 Outdoor, firmware v3.1.0.4366; HTTPS, RTSP and ONVIF on, HTTP only redirects; spotlight off; login in `.env` as REOLINK_*; RTSP main stream h264 2560x1920 checked). Still owed: a project command to point, zoom and capture it, and its picture in `./ty diagnose`. Its feed is on the stream once `[stream] camera_crop` is set (docs/stream-upgrade.md, "Still to do"): back on the network on 17 December (21:52) but on a temporary tripod: the crop is set from a daylight still once it is in its final place.

- `landmark.py acquire led --find` (c5b9a43, 0ab5fe3) not yet tried on the mount: five live reacquisitions from known offsets (the LED's readings backed up and offset, never moved by hand); then `docs/validation.md`.
- `sxwheel.py status` answers (0, 0) since 8 December (on 4 December it gave the position and 7); the wheel spins and the light path is open. Find why against a day it worked.
- `landmark.py scan --light` ends "done" when no light was found: make it fail, so nothing queued after it runs on an empty scene.

- `tests/test_landmark_lash.py::test_slack_found` fails (8 December 2026, before and after that day's `across_arcsec` change): the pretend light is refused as 275 px from the frame's edge. Mend in daylight.
- Focus investigation of 7 December 2026 (`docs/nights/2026-12-07/focus-investigation.md`), owed:
  - The owner, once: `./ty onboard --confirm motor-focuser`, so plain `./focus.py` refuses on this rig and names `--auto` (their answer; never given for them).
  - Every frame's FITS header to carry `FOCUSPOS` (the focuser counter) and the focuser's temperature: a focus that moved cannot be traced today.
  - The focuser counter drifted about 900 half-steps in a day (the ADT box: -3954 on 6 Dec, -4854 on 7 Dec): measure it on a fixed target after a known run of outward and inward moves.

- Every long-running telescope command reports each measurement as it is
  taken, through `activity.job` (AGENTS.md "Conventions", 4 December 2026),
  and it shows on the 8080 page: what it is doing, step N of M, the latest
  figures, interim results, time left, failures and delays. 7 December 2026:
  `landmark.py reversal` printed one line per reversal (5 minutes apart) while
  its file had every step. Audit every long-running command against this,
  fix each, and add a test or guard that fails a new one that does not
  (ChatGPT's review; not to interrupt the Dec tests).
- The landmark mosaic (`landmark.stitched`, 4e17f53; ChatGPT's review of
  7 December 2026: implemented, partly regression-tested, not yet proven live).
  Strengthen `tests/test_landmark_stitch.py`: check the looks' geometry (the
  box and window lined up, each feature once), the orientation found without
  a supplied 96° turn, a progressive replay (one look added at a time, as a
  search does), and 6 December's looks too. Then one live search with it.
  Then up/down/left/right moves by the picture (whatever the camera's angle or
  pier side), not by the axes.

42. **Loose ends of 24 November** (the job system's day), each the owner's
    word:
    - `docs/tabby-plan.md` is uncommitted on purpose: the freeze, the post
      and Zenodo wait for the owner. The public copy is needed before 14 January 2027.

45. **The tidy-up of 1 December, what is still unseen**: the night of 1-2
    December ran the rest ([validation](../validation.md)). Not yet seen:
    the stream (`broadcast/` and the scenes), a lost frame's probe, the
    runner's choice of step.

46. **Imaging and guiding from 1-2 December** ([guiding.md](../nights/2026-12-01/guiding.md)):
    - The stack left out 10 good NGC 2403 frames (105-173 stars against
      about 300; `find_stars` stops at 300): check the star-count rule in
      restack's path, and have `restack.json` record each frame's reason.
    - A run restarted on the same target and filter starts its quality
      baseline again: carry it, after trying it on this night's frames.
    - Re-centre during a long run before Dec drift reaches the guider's
      limit (now 40 px RA-only), from the measured drift.
    - Comparison stacks (all frames, the selection, stricter) and star
      shapes measured in the FITS frames, for the exposure length.
    - The mount's address in config so nothing broadcasts to find it
      (1,191 searches in six hours), and nothing reads the mount while a
      run holds it (job 40).
    - North-only Dec guiding chosen automatically (2 December): see it
      both sides of the meridian on a night.
    - From the read-only comparison with PHD2 2.6.14 (1 December):
      (1) settling judges RA and Dec together, so 74% of RA-only frames
      began "not settled" (median 32 s wait); (2) a lost star is looked for
      within 48" of the first lock even after Dec has drifted past it;
      (3) done 2 December (RA-only faults on RA). Once Dec guides both ways:
      (4) RA + Dec pulses are capped at the exposure together, cutting a
      backlash pulse; (5) backlash judged from one frame, no sticking
      check; (6) Dec reverses on three wrong-side frames not in a row;
      (7) one good move taken as the slack cleared. Accuracy: (8) a 121 s
      RA ripple of 1.0-1.3" in most long runs; (9) a 2 s exposure but a
      correction every 4 s; (10) one guide star, PHD2 averages several;
      (11) no brightness check or dark frame. The guide star's size grew
      from about 2.3 to 4.3 px since 20 November: guide scope focus or dew.

13. **Automatic recovery from mount faults**: (done 22 November, not yet seen
    working on a real fault: a garbled answer to a read-only question is asked
    again, and one cannot erase home.) Still owed: a command that leaves the mount stopped
    mid-job restarts tracking or says so; trailed stars all the same way
    reported as "not tracking", never "cloud"; a run that loses the mount
    resumes. In the demo first (`TY_DEMO_BOARD`).

20. **An L reference for M31-P8**: P8 has none in L, and the deepest stack
    is the withdrawn v2. `./reference.py M31-P8 --trial` (20 November)
    would keep the 18 Oct 21:43 stack: `./reference.py M31-P8 --make`.

21. **M33's 19 October candidate** (G~15.4, both halves, 1.8" from a
    Cepheid VSX gives as never brighter than 18.57): closed as a known
    variable until 20 November, now unexplained by the new rule. Look at
    its stamps before anything else; its kept vetted.json still says the
    old verdict.

22. **The real/bogus model is stale** (trained on uncommitted code):
    `./realbogus.py train`, minutes of computing, not while imaging.

### From the night of 10 December 2026 (code, daylight)

- Watched moves to the LED (`landmark.py scan`/`acquire` from home) take 4-8 minutes: timed pulses at a slow rate, 10 s each. The owner: "these slow moves are taking the piss". Make the long leg fast, slow only near the end.
- `scan` with a name did not stop on the light it saw (look 1, brightest 12957, 21:40) and the RA leg once hunted back and forth for 3 minutes (22:13).
- `mount.py stop` when the port is held: `MOUNT_UNREACHABLE` is not in interface.ERRORS, so it crashes.
- The search for the LED after home set by eye: down and left first (owner-rig), built into `acquire --find`.
- Steering: true live video (binning or a region of the sensor) instead of a full frame a second.

- Dec, after the mesh-depth sequence (agreed 10 December 2026): vary only the outer bolts' clamping, middle push screw and end plug left alone, the same 2-round test each time, to tell mesh clearance apart from how the carrier is seated. The bolts must still hold the carrier firmly.

- `scan` stops on "light in view" for things far dimmer than the LED (about 4,340 against the LED's 16,376, 11 December 2026): judge by the LED's known brightness, and stop when the LED really is in view.
- Check whether slew rate 9 is really faster than rate 8 on this mount.

- RA lost motion (found 11 December 2026 by the other session from geom-1211, the LED in every look): after each RA reversal of the scan about 0.3-0.4 deg of RA counts moved the picture almost nothing. RA slack or slipping (the RA clutch was found loose on 3 December). Measure it as Dec is measured: a lash test on RA (landmark.py lash is Dec only now). Map positions from counts carry it.

### From the imaging planner review of 5 December 2026 (code, daylight)

- Exposure chosen from evidence, not by hand: read noise, the measured sky
  background in that filter, past kept frames by exposure, filter and guiding
  mode, and tonight's guiding RMS; the agent then proposes a length with its
  reason.
- An imaging step's success judged by accepted integration (minutes of
  light), not frame count; the schedule's minutes for a step worked out from
  exposure plus measured overheads (`history.py`).
- `ladder.longest_for_now()` reuses a result without checking the filter, the
  guiding mode or a mount change since.
- A dithering policy per kind of step (guided narrowband dithers each frame,
  Dec north-only on this rig).
- No new exposure started that cannot finish before the step's end.
- A future step checked at its own start time (a target behind the house at
  22:00 can be up at 03:00): the dry run now only checks now.

### Live hardware commands that go quiet (code, daylight)

Check each long-running command that drives the mount or camera for a
measurement said and kept only at the end (AGENTS.md, Conventions, 4 December
2026): `landmark.py lash` is fixed; look at `polaralign.py`, `polaris.py find`,
`mount.py dectest`, `horizon.py`, `moon.py`'s
direction tests, `collimation.py`.

### The simulator (daylight; from 3 December 2026)

The jog tests run on a pretend clock (2 min to 3 s), on both the pretend
handset and direct.py's pretend motor board. Still to do:
1. The pretend clock for the `--demo` commands, not only the tests.
2. What the pretend board models against what the real one has been
   measured doing (GoTo speed, ramps, stalls, lost answers, stops); never
   a behaviour the real board has not shown.
3. Every safety check, listed: dry run, simulator and real run, with gaps.
4. A verbose mode: orders, positions, timings.
5. That the demo can never reach real hardware or the real state files.
6. The timings of the rest of the simulator.

## Pictures in progress

**New camera settings from 12 December 2026 (the owner):** pictures at gain 800, offset 50 for the
183M, Altair's own recommendation for the AA183MTEC (`config.toml` `[imaging] gain`, `[cameras.183m]
offset`). Gain 1500 and offset 80 came from the 183C and were never chosen for the 183M. The patrols
are at 800 too (`instrument.PATROL_GAIN`); photometry (Tabby, transits) at about unity gain, 400
(`instrument.PHOTOMETRY_GAIN`, worked from the sensor's figures; AAVSO advises 1-5 e-/ADU), Tabby 16 s
frames in place of 4 s. Ultra Low Noise stays off: Altair's own article advises against it on amateur rigs
(USB load).
None of it tried on the camera yet.
Every master in `calibration/INDEX.md` is at offset 80, so none matches the new frames:
- Darks, cap on, daylight: at gain 800, 120 s (narrowband) and 16 s and 60 s (patrols, broadband);
  at gain 400, 16 s (Tabby) and the transits' lengths; a bias at each gain. `./calibrate.py dark --exposure ... --gain ...`.
- Flats at the next dawn, every filter, at gain 800, with their flat-darks (the end of the night does
  this); and at gain 400 in the filters the photometry uses. `stacking.Calibration` takes a flat at the
  light's own gain first, else the newest for the filter.
- Measure the 183M itself (daytime or cloud, not clear-sky time, not before the Dec work): SharpCap's
  Sensor Analysis (Windows only, so the camera on the desktop PC; SharpCap free from sharpcap.co.uk,
  installed by the owner, its installer asks for Windows' permission). At gains 100, 200, 400 and 800:
  e-/ADU, read noise, full well, dynamic range, where it saturates and how linear. Keep its raw results
  in `docs/results/`; from them set `instrument.PHOTOMETRY_GAIN` (unity) and `starwatch.LINEAR_ADU`
  (3800 now, a guess). SharpCap's developer found his 183M differed from Altair's figures
  (https://forums.sharpcap.co.uk/viewtopic.php?t=674).
- Tabby at 16 s, gain 400: on its first night check the star and its comparisons stay well under the
  top of the range (no clipped peaks); shorten the frames if not.
- Nothing restacked: the existing stacks keep their own calibration.


Pictures as of 11 December 2026, made by `picture.py` (Siril's standard finish) from the stacks below,
nothing restacked; sent to the owner's phone:

| Picture | State |
|---|---|
| IC 405 SHO (`web/IC405-SHO.jpg`) | Good detail; magenta stars; `subsky -rbf` cuts dark holes in the frame-filling nebula (`subsky 1` left brown corners instead) |
| NGC 2174 SHO (`web/NGC2174-SHO.jpg`) | Good; even background with RBF; magenta stars |
| NGC 2403 Ha (`web/NGC2403-Ha.jpg`) | Mono, grainy; colour needs L, R, G, B |
| M33 | L with the old colour camera's colour under it, every night (`web/M33-mosaic-LRGB.jpg`, `./stitch.py M33`, 20 December). The 5 December L brightens over its right-hand quarter (30 to 60 ADU a frame, that night only, cause not found): kept in, as its 62 minutes are over half of M33's L; a `not-for-pictures` file in `frames/M33/20261205-214533` takes it out once other nights have an hour more |
| M31 | Every night: the colour over the whole galaxy (`web/M31-mosaic-OSC.jpg`) and with L where there is any (`-LRGB.jpg`). The colour is banded by the old camera and thin at the P1 and P5 end (14 min each), with a gap 78 pixels square between P7 and P8 that no session reached; P1, P2 and P5 have no L yet, so the L picture cuts the galaxy short; `frames/M31/20261019-235336` is two pointings stacked as one (stars matched to 7.1 px), left out until its frames are restacked by pointing |
| NGC 281, M81-M82 | No kept stacks |

After the next M31 or M33 patrol (no night of its own): the patrol's session should be under `used` in
`web/NAME-mosaic.json`, with nothing run by hand. The job is `stitch-NAME`, queued behind `finish-*`. Not
yet seen on a real patrol (20 December 2026); delete this once it has been.

**How the finish gets better: the Discord thread**
(https://discord.com/channels/794642864218439681/1580949297468276746, IC 405's linear stacks shared on
the owner's Drive). The first reply processed them in Siril alone: background extraction,
Richardson-Lucy, NL-Bayes with the Anscombe VST, GHS; no rmgreen/SCNR, each channel stretched apart; a
linear extraction first. Asked for their exact sequence and settings: `picture.py` stays as it is until
they give it, then their steps are automated as they are, no experiments.

What the reply said about the data, checked against the records:
- Flats: fine. IC 405 (lights 20 Nov-1 Dec) used the dawn flats of 21 Nov (Ha, SII) and 6 Dec (OIII).
  Only the L and R flats lack a flat-dark.
- Collimation: measured by each focus run from its doughnuts; last on 21 Nov, "slightly off: fine for
  deep sky" (`cache/collimation.jsonl`). Read the line at the next focus run.
- OIII is too short: more OIII, moonless (below).
- Banding: the 183M at gain 1500, 120 s subs. The owner asks in the thread what gain and sub length 183M
  owners use for narrowband.

What each picture still wants is `programmes/pictures/aims.toml`, as the owner said it; the minutes are
counted from the frames (`./ty plan`).

OIII suffers most from moonlight. A narrowband filter's first use in a queue still needs the wheel moved
and `./focus.py --auto` run in it (job 33).

## Deferred or legacy

### Deferred until January 2027: Dec, the end plug a tiny step tighter (from 11 December 2026)

Deferred: the owner decided to keep the present mechanical setting until the precision engineering review in January 2027 ("ive reduced it by half and eliminated the wrong way movement i think it might be leave it with the win ive got and wait", said in a ChatGPT conversation, relayed 12 December 2026). The order below is kept as a deferred plan; the Dec work now is watching the gears (`docs/gearcam-plan.md`), changing nothing.

The current state and the agreed order are `docs/dec-investigation.md`
("Current state", "Next"): worm-block screws left alone; the end plug a
tiny step tighter, stopping at any sign of binding (rate once engaged under
58" for 60", or a catch-then-let-go); then worm phase, worm height, shaft
spacing, radial bearing clearance, the spur gears' share. Only on the
owner's go: no mechanical change until he says.
Each test: `landmark.py lash led --rate 120 --pulse 60 --pulses 15 --rounds 2 --light`
(short), `--pulses 20 --rounds 6` (full, about 50 min) to confirm a setting.
After each, update the engineering briefing
(https://ryanclinton.uk/astro/2026-12-10-dec-drive-engineering-briefing/,
now Revision 4): add the run to `RUNS` in `entry-data/.../make_report.py`,
`build` then `plot` (plot on the desktop: matplotlib is not on the laptop),
a dated line under Revisions, copy to `docs/nights/2026-12-10/`.

43. **Campaign mode, after Gary fixes the Dec drive** (owner's yes, 29
    November 2026, from a ChatGPT chat on selling data on
    AstrophotoMarket): long campaigns kept across nights, each target's
    accepted hours per filter totalled, the planner choosing which to
    advance on time the discovery programmes leave (narrowband such as
    Sh2-173 on moonlit nights; galaxies such as NGC 2403 only once Dec
    guides). Output for sale: linear, calibrated, un-denoised masters
    with the acquisition record. A small trial first; nothing bought for it.

### The native guider: only if PHD2 cannot be used

PHD2 is the settled route (`owner-rig.md`); the native guider is the fallback until PHD2 has guided whole
nights. Nothing here is done before that is known to fail.

47. **Guide pulses by the mount's link, no ST4 lead** (owner's ask, 3
    December 2026; built and tried on the demo mount the same day). The ST4
    lead's latch snapped on 2 December and it is one more lead across the
    Dec axis. `./guidecam.py calibrate --pulses mount` then `guide --pulses
    mount` (or `[guider] pulses = "mount"`), against the same with `st4`,
    same target and exposure, one after the other: the calibration's rates
    each way, then 20 minutes each, RMS and the frames' roundness. Before
    it, the Wi-Fi link's delay (2 December: 19 ms typical, 33 ms for 9 in
    10, with the power plug seated; far worse after it worked loose). Watch
    for: pulses made long by a slow link, a Dec creep (`shoot --assist`)
    that each Dec pulse sets to 0, and on the EQDIR lead, the serial port
    opened by the guider beside shoot. The ST4 lead has been removed from the rig (found by the owner, 16 December 2026): guiding is by the mount's link only
    until mount pulses have done a night of round stars.
    14 December 2026, on the mount: RA is guided well over the EQDIR lead (1.8" RMS for 20 minutes), the
    port shared with imaging. Dec is not: both ways too slow in four calibrations. Owed in code before
    the next imaging over it: `--dec-one-way` obeyed by calibration; no Dec re-measure every 10
    minutes when the kept result is "RA only" (it cost M33 most of its half hour); then why Dec answers
    so slowly (`docs/dec-investigation.md`, 14 December). `[guider] pulses` is left at `mount`, the owner's preference.

14. **The guide camera window on a star**: `./guidecam.py star --count 30
    --compare-window`, binned against the full-resolution window, then the
    ST4-pulse comparison before any guider change.

- The slack crossed faster than the guide rate (the mount's own slow-motion
  rates through the handset link): measure on the fixed light first.
- Each slack crossing kept (way, steps, seconds, pointing) so the slack's
  size can be predicted and the crossing timed against it.

- The M31 panels patrol starts one shoot.py per panel, each starting and stopping its own guider, each re-checking (often fully recalibrating, ~6 min) the calibration. Use shoot.py's existing multi-target blocks (`run_blocks`, FILTER@TARGET) and the guider's `before_move`/`after_move`/relock instead of a new mechanism; measure the overhead per panel before and after.
- After a short same-side GoTo: take up Dec slack in the guiding direction (confirmed engagement, not first movement) and reuse the calibration, instead of the full check.
- Relock: reset all controller history (ra_last, dec_dir, dec_waiting, dec_from, unanswered, reversal state), not only the limits.
- `after_move()` relocks when the pier side is unknown: treat unknown as changed.
- Guider start-up, measured on 20 December 2026 (`cache/guide-run.log`): five full calibrations of 5.2-6.0 min each,
  about 2 min of each the Dec slack (21-30 north steps); four were forced by the pier side changing
  (`dec_limited_stale`: a one-way calibration is thrown away whole across the pier, RA included), one by cloud during
  the check (19:44-19:52, March giant). (1) Done 21 December 2026, on the pretend mount only: across the pier RA
  is kept from `reuse()`, checked by 3 west steps and back (`ra_across_pier`, `_ra_kept`), and Dec alone measured;
  to be seen on the sky at the next pier change. (2) Done the same day: a check whose star vanished (no star in the window)
  waits 60 s and checks again, up to 3 times, before calibrating from scratch (`check_through_cloud`).
  (3) Done the same day: `_verify` (both checks) and `south_alone` confirm engagement by `engaged()`, three steps
  running at the rate, as `engage` does. (4) A06, (5) A04 and (6) A09 done the same day: the check's pulse lengths from the target's
  Dec; a drift over 60"/min taken as none and never choosing Dec's way (`DRIFT_MOST`); a rate over twice or under
  half the guide rate refused (`rate_plausible`; kept calibrations 6.8-13.2"/s, 32-41"/s on 16-17 December).
  All six on the pretend mount only, first seen on the sky the night of 21 December. Not wanted: new guiding
  algorithms (PHD2 is the long-term route). Still wanted, in daylight:
  The Dec slack crossing (20 December: stopped at first movement after 62-124", then 88-116 s of guide-rate
  steps): done 21 December 2026 on the pretend mount, fast until a step moves the star at the fast rate
  (`engaged_fast` in `cache/dec-crossings.jsonl`), then the three-step rule; first on the sky that night.
- Photometry's sensitivity: the target side measured 21 December 2026 (`./fadestudy.py`, `cache/fadestudy.json`):
  fades of 0.01-0.60 mag planted over a third of each of the 8 kept runs (Tabby 5 nights, the three 20 December
  SignalSearch stars), at 5 places each. No false calls in any run with nothing planted. 0.01: never found. 0.03:
  found 0-20% (only the clearest runs, check scatter 0.008-0.013). 0.10: 100% in clear bright runs (Tabby 22 and
  28 November, the March giant 198380...), 80% and 20% in Tabby's two doubtful runs, 20% for the red giant 469659...
  and 0% for 192461... (16 s frames, faint, check scatter 0.027-0.033). 0.30 and 0.60: 100% everywhere; depths
  recovered within about 0.01-0.04 mag. So `FADE` (0.03) never decides a call: the error rule (3 or 4.5 times it)
  does, and stays. The March giant's 0.10 eclipse is within reach; the two fainter stars' would not be at 16 s.
  `BEYOND_NOISE` (1.5), measured the same evening on the 8 runs re-measured with their check stars kept per
  frame: no run flagged with nothing planted. A drift across the run in every check star at once (the comparison
  moving) is flagged from 0.05 mag in the clear 4 s runs (0.02 in Tabby's 16 December), not even at 0.10 in the
  faint 16 s ones (192461..., 469659...), whose own noise is 0.03. One check star drifting alone is almost never
  flagged (the median over the stars), which is harmless: checks are not in the comparison, so one varying does
  not move the target. Kept at 1.5. Done: the study is `./fadestudy.py`, its figures `cache/fadestudy.json`.
- The calibration check's RA rate (0.91 against 0.62 px/s on P4): investigate from the logs (the check's east follows west: RA reversal slack?); do not widen the tolerance.
- Measure settle() time against frames accepted before changing it.
- North-only: tell the owner's asked direction apart from one chosen by drift; no restarts when the asked direction cannot correct the error.
- The reused-calibration path's engagement test to match the new calibration's (across RA, one way, 3 in a row).
- Calibrating straight after a pole swing (M31-P3, 19:46 on 16 December): the no-pulse drift read 1.15 px/s (678"/min, normal 0.01-0.06), so every rate was nonsense (west 2.68, north 3.22 px/s, axes 7 degrees apart). Dec was rightly refused, but the RA part (32"/s against 8) was kept and guided for 8 minutes. Wait for the drift to settle before calibrating, and refuse the whole calibration when the no-pulse drift is wild.
  The cause of the 1.15 px/s drift is not established: check from the logs whether the centring move (second solve 19:46:38) had ended, tracking was on after the swing, the right star was followed and the frame times were sound, before any wait is added. Validate the no-pulse drift before both a fresh calibration and a check; keep the last good calibration when a new one is rejected whole; try the pole-swing case (wild drift, tracking off, bad rates) on the pretend mount.

## Waiting on the owner (asked; not to be asked again)

- Delete `polaris.py` (daytime Polaris, 1,052 lines, its screens and docs)? Recommended, as Polaris is behind the house from
  ralphie-side. Put to the owner on 19 and 20 December 2026, no answer; it stays, unused, until they say.
- `./indicam.py replug` needs their hands on the camera's USB lead, at a time that suits them.

## Settled, not to be done

- Custom focusing, weather prediction, guiding algorithms or finished-picture processing (AGENTS.md,
  "Established solutions first").
- Restacking kept data for a change of finish, or comparing processing tools.
- A pretend focuser for `--auto` in the demo (job 16): it refuses there instead (`DEMO_UNSUPPORTED`).
- The ST4 cable (the owner, 17 December 2026: `owner-rig.md`).

## From 21 December 2026, the focuser night (code, daylight)

- `jobs.owned()`: a job whose session has ended (no live Claude process for it) is adoptable without `--force`; ask only when the owner is alive. `--adopt` already does this for a whole session, but nothing points a session at it when a stop is refused.
- `jobs.find()` by name returns the newest job, so `--stop myfp2` hit the failed duplicate ("done: nothing to stop") while the 16:05 server ran on; a service's stop should find the one running.
- A service job's stop must take its children: the 16:05 indiserver outlived its supervisor and held port 7625 against every restart.
- `readiness.check_focus`: counts a focus since noon, not since deployment (polar and home use `deployed()`), and never reads a later `--check` that measured soft: it said "ok, 1.45" all night over HFR 25.
- Night preflight: each service (myfp2, eqmod, keeper, skycam) checked for its owner alive and for answering a move/read, not only for its process.
- askedfor (SignalSearchYoke's request, 21 Dec 23:05): write baseline_nights()'s own verdict into each result (`"baseline": {"counts", "why"}`, schema askedfor#/$defs/result), and plan a baseline visit's minutes from the star's good-frame rate at its exposure (20 Dec: 13.3 and 5.9 good minutes of 18 from 30-40 min).
- findhome's resume (kept places, 21 Dec) was tried on the helper and on the real run; a full run on the pretend mount is still owed (the guard refused a demo findhome after two failures).
