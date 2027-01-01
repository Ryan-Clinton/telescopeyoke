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

- **One real night run from an ordinary browser chat** (needs the kit outside and a clear night): a chat permitted and the telescope armed here, then its
  setup, one or two targets already on the night's plan, and the park, all asked for in the chat; a coding agent only watches. Step by step this worked on 1 January 2027;
  a plan left to run with the chat closed did not ([each test](../validation.md#1-january-2027-the-real-telescope-worked-from-browser-chats)), and waits for the RA slack job below. Record it in
  `docs/validation.md`. First, in any clear half hour: [the short test, with its prompts](../development/chat-sky-test.md).
- **IC 405 (the Flaming Star), gain 800, 120 s, guided** (called off for rain, 27 December 2026): in the stacks, SII 26 of 150 min
  and Ha 76 of 150 min (68 of 26 December, 8 of the 16th). OIII at gain 800: none that can be used
  (17 December's 30 min was aimed 26' east of the nebula, marked `not-for-pictures`), so OIII starts from nothing, moonless.
  The gain-800 picture so far: `./ty picture IC405 --gain 800 --palette SHH --sky 1 --on desktop` (sent to the owner, 27 December). Then flats at gain 800 in Ha and SII, not yet taken.
- **The emergency park's warm-up while KStars has the camera** (needs the camera plugged in, no sky). On 28 December the run was ended by force, so it never gave the camera back, no keeper took it, and no warm-up was started. On 29 December, 17:36, Ekos's focus gave it back after the park and it was warmed, 21 s later. `warm_when_back` still waits only after a park that succeeds, and a run ended by force is not shown. Wanted: the camera taken back and warmed whatever became of the run and the move.
- **`./ty indimount serve --at-home` on the real mount** (needs it powered): after a tube put home by hand with the mount left on,
  the counts set to home without a power cycle. Passed on EQMod's simulator, 27 December 2026.

Ekos first, as everything else needs focus; then the polar alignment (job 48); then PHD2.

### Ekos focusing

- **The focuser's DS18B20 temperature probe** (ordered 29 December 2026, due about 5 January; needs the owner's hands to
  wire it to the Nano's D2, 5V and GND, then a star focus): the code is in, the steps are in
  [the myFocuserPro2 page](../development/focuser-myfp2.md) under "Approved, and ready for the bench".
- From the 21 December false focus ([review](../nights/2026-12-21/setup-review.md#1-the-false-focus-a-b-d)),
  daylight, code: (1) why Ekos's R2 limit (0.8) let that flat curve pass (its log of the 16:55 run is overwritten; the
  next false pass keeps cache/ekos/kstars.log). Done 21 December (f6e1193c, 30bca43b): a check frame after every Ekos
  result refuses doughnuts or no stars, and a soft check overrides readiness's focus.
- The first refocus part way through a run, the camera cold (job 36 below): its `focusing again` and `focus:` lines, the star
  widths before and after, the sensor temperature in the frames either side. On since 20 December 2026; a focus that fails stops the run.
- Why focus was about 2,090 counts further in on 20 December (12283) than on the 18th (14371): not known. Note the count and the
  air temperature at each night's first focus; nothing more until it happens again.
- Donut Buster from a far defocus: with the start scan it did not find focus from 2,090 counts out (20 December 2026). Start near
  focus (the focus skill says how to find which way it lies).
- One filter change by a kept offset after an Ekos focus, the HFR checked after it: `filters.change` ends
  its move outward on this rig (its `-slack` through `indi_scale` -3.125) while Ekos ends inward, so the
  change may be out by the slack. Read from the source, not measured.

### The security camera's cloud map

**SkyCam is parked** (the owner, 30 December 2026) until the camera is back: [the handover](../development/skycam-handover.md) has the order to take it up in.

- **Waiting on the replacement camera**: the old one was returned for repair (the owner, 30 December 2026), so nothing here that uses it can be done until the new one arrives. Then, on the new one: its login and address in `.env`, and its hardware
  addresses where `reolink.py` looks for them; HTTPS, RTSP and ONVIF on; Wi-Fi on 2.4 GHz only (freqPolicy 4); spotlight and infrared off; the memory card in and tested (`./ty seccam card --test`), motion recording on; the saved
  framings made again ("telescope" 4, "sky" 5, "west" 7); then `./ty skycam calibrate --sky` under a clear sky, as the old calibration is the old camera's.
- `skycam.py` against the telescope's own frames: after a night with both going through patchy cloud, compare `cache/skycam.jsonl`
  with the frames' star counts when the target was inside the camera's view (bearing 170-270°, `toward`). Until then it is evidence
  only, with one use: a step of the schedule that failed is put down to cloud on its word, ahead of the satellite (`schedule.lost_to_cloud`); a star
  count's word only where the satellite does not call it clear).
  First, since the fall of 27-28 December cracked its lens: a calibration under a clear sky, and whether it still sees as many stars as before (43 to 58 judged, nearly all seen, on 26-27 December). Seen right by eye: broken cloud (20 December 2026, 17:22) and its view clouding over whole (18:43 to 18:48, 42 of 49 stars to none). Against the telescope the same evening, which looked at another part of the sky: the camera had 7 of 49 stars covered at
  18:43 and all at 18:48, the telescope's frames went at 18:49; stars came back in both at 19:42 to 19:43; a one-minute gap the
  telescope saw at 19:23 was cloud to the camera. One evening, so not yet a figure for how early it warns. With the Moon 85% lit and 55° up (20:54-20:59) it still read clear and patchy right, judging fewer stars (27 against about 50) as the noise rose a fifth and its stars set; with fewer than 8 judged it says unknown. Not yet seen: dew on its window.

- In that same comparison, what the map's directions are worth ([why](../development/skycam-comparison.md)): for each frame with the target in the camera's view, does
  `toward` at the target foretell its stars better than the whole view's word? If so, the schedule can use it for choosing where to look; if not, it keeps the one word.
  Both are in the record already (`cache/skycam.jsonl` keeps every star's direction, the frames their pointing).

- The webcam's trial, `./ty skycam webcam` ([SkyCam spec](../skycam-spec.md), "Other cameras"): needs a clear dark sky and the guide camera idle; the owner points it up when asked (28 December).
- SkyCam phase 1's proof: from nights with the security camera and `skywatch.py` both watching, clearings caught, false ones and minutes gained (`cache/skycam-answers.jsonl` against
  `sky_seen.jsonl`). A watch started before 28 December 22:40 keeps only its count. What phases 2 to 4 owe is in the spec's "Order of work".

### A new transient, from the list to a measurement

- `./ty brokers --follow NAME` has never run on the sky. On the next clear night, follow whichever new transient on `./ty night`'s list
  is up (17 or brighter), 20 minutes: does it find its own place, stack, and give a figure? Then `./ty photometry SESSION` on the same
  frames, since `--follow`'s own figure is approximate and not one to report. Note the minutes from the word to the figure. The defer,
  follow and resume went through in the demo on 22 December 2026 (two minutes from the deferral to the transient's step), and
  `./ty brokers --watch` woke the session there; neither has been through a real night.

### PHD2 guiding

- First clear night after 27 December (needs stars and the real mount): multi-star guiding and the corrected Dec rate, against 26 December's
  figures (jumps over 8", RMS, any Dec overshoot); then a fresh Dec calibration with north taken up by a north GoTo first
  ([why](../dec-investigation.md)). The guide camera's own restart has not yet run on the real kit.
- PHD2 guiding, next clear night. Newest figures: 26 December, RA 1.3 to 2.2" at the 2 s exposure, 3.4 to 4.2" before it
  ([record](../nights/2026-12-26/guiding.md)). What follows is from the first night (17 December's log, `cache/phd2-home/PHD2/PHD2_GuideLog_2026-12-17_233024.txt`): RA was 6.4" RMS over 193 settled frames (4.2" without six early outliers), against 1.22" RMS from the native guider on 1-2 December, at the same 4.77"/px. Dec was 3.6" RMS, with 99 south and 18 north pulses under Dec mode Auto. Before any mechanical change, in this order: (1) PHD2's Guide Assistant, which measures RA periodic error and drift unguided, plus Dec backlash; (2) RA guided with Dec off; (3) Dec one way only (south or north, by the drift the Guide Assistant measures). Separate mechanics from settings, calibration and cloud first.

- PHD2's dithers, compared by its own log: random against spiral, and RA only (Dec is slow to reverse here), each with the
  seconds to settle that `shoot.py` now prints. On 26 December (1 s guide exposures, 2 s from 21:47; PHD2's log): 12 dithers took 11 to 12 s in seven, 27 to 61 s in three
  and 166 s in one (one more was cut off), 6 minutes in all; settling after each of 9 starts took 10 to 23 s, and 107 of 110 frames began settled.
  Each frame's own wait is in its header (`GUIDWAIT`) from 27 December: until then the card was written but not kept.
  Choose by the seconds lost and the pattern left in the stack; no dither code of our own.
- Where a guided run's start goes: `./ty history` has the guider taking about 4 minutes to start (native guider, 59 runs),
  most of its start. Read PHD2's own start the same way after its first whole night.

- Guiding is tuned with PHD2's own Guide Assistant, calibration review and logs, in normal operation.
- The motion lock through EQMod, on the real mount: indoors with the mount powered at home (no sky needed), first chance. The stop and the park passed on 27 December 2026 (C1).

### Setup and calibration

48. **Polar align, then mark the tripod's feet with three washers** glued
   to the slabs, each foot in a washer's hole (the owner, 5 December 2026,
   in place of drilled dents: "i cant re-do holes so im going to go with
   washers"); Evo-Stik Sticks Like Sh*t, applied at +5 °C or more on the
   slab, so on a mild cloudy day, covered overnight. Aligned on
   26 December to 3.9' by `polaralign`, which holds only until the tripod moves; rain has washed the foot stickers away for the third
   time. Straight after the
   alignment, `./ty landmark remember NAME` on a distant fixed light or
   chimney, so the azimuth can be checked by day from then on
   (`./ty landmark check NAME`). Then job 9.

19. **Collimation** for Gary: 14% off centre, towards the left of the
    frame (20 November).

### The bolt guide and True home (from 26 December 2026)

What was tried and found: [the account](../development/bolt-guide.md). Nothing goes to the KStars developers, a forum or a public
repository without the owner's word.

<a id="handing-the-night-to-ekos-who-has-what"></a>**Handing the night to Ekos: who has what** (30 December 2026, when the work of one way into Ekos closed; the steps are
[the roadmap's](../roadmap.md#handing-work-to-established-software)). A session that ends hands its line on.

| Step | Session | Next |
|---|---|---|
| 1. The camera held by INDI all session | "Ekos Capture migration and camera ownership" the driver; "Ekos-sky-test" the runs on the camera | the cooler's cure and C9 passed 30 December, and C12 but for `./ty readiness` looked at while it is held; next a night |
| 2. The mount's limits | "Ekos Capture migration and camera ownership" | written and passed on simulators, both in INDI's own telescope class ([what it does](../development/offering-to-indi.md#the-mounts-limits)); next C11 on the mount, no stars needed |
| 3. Ekos Capture | the same | written, and passed on simulators ([what it showed](../roadmap.md#ekos-capture-on-simulators)); darks through Ekos passed on the cold camera (C12, 30 December); next S12 in clear gaps |
| 4. Ekos Scheduler | "Ekos Scheduler migration" | waits for 1 to 3, then S10, with PHD2 and Auto star set in the rig's KStars profile first. Its [lost-device change for KStars](../development/offering-to-kstars.md#where-each-piece-stands) waits for the owner's own try and their word |
| 5. A whole night on it, then our code for each goes | "Ekos-sky-test" the night; each step's session its own code | waits for 1 to 4 |

**[The outstanding tests](../development/ekos-sky-test.md)**, split by what needs stars and what doesn't, with what each has to show.

True home: [what is left to send it](../development/true-home.md#left-to-send-it-which-is-not-development).
Two small fixes to INDI's EQMod found beside it were sent on 28 December 2026 and merged on the 29th ([1455](https://github.com/indilib/indi-3rdparty/pull/1455), [1456](https://github.com/indilib/indi-3rdparty/pull/1456); [offering to INDI](../development/offering-to-indi.md)). One more, `overlapping-guide-pulses`, is tested on the mount (C4b, C4d); nobody was beside C4d (the owner had offered to be, with the camera, and was told there was no need), so it was repeated at 16:31 with them beside it; they heard both runs. Sent on 29 December ([1460](https://github.com/indilib/indi-3rdparty/pull/1460)): 1458 went in first, on 31 December, so its version is owed a raise to 1.10: ready here, sent on the owner's go. No answer from INDI by 31 December. The one about parking is dropped, as INDI's own core has it. A report about finding home (`find-home-interrupted`) also waits for the owner's go.

**Learned bolts is on hold** (the owner, 30 December 2026) until the move to Ekos is complete, its diagrams and its nights on the mount with it: [the handover](../development/learned-bolts-handover.md).

With the owner: the drafts of the page
and of the emails to the developers (`~/ryanclinton.uk/notes/2026-12-26/`), to read.

### The filter science: built on 21 November, still to prove on the sky

Each result goes in `docs/validation.md` when it has run on real data, and
its job comes off this list.

26. **Tabby's baseline.** 21 November gave the 183M's first night in L
    (11.879 ± 0.011), B (11.832 ± 0.040), R (11.804 ± 0.019) and G
    (11.880 ± 0.014). 22 November gave the second: L 11.849 ± 0.018, B
    11.802 ± 0.013, R 11.858 ± 0.028, G 11.835 ± 0.039, each within 2 sigma
    of the first. Each band needs three nights before a dip or colour
    change can be judged: `./ty starwatch tabby`, then `--colour`.
27. **`./ty starwatch tabby --colour` from start to finish.** On 21 November
    B and R were finished by hand after the fix that takes both bands before
    stacking, so the command as it now stands has only had a dry run.
28. **Tabby's proposed 1.1% transit.** Next windows from 14 and 16 January
    2027. Before them, `./ty starwatch tabby --transit-reach` must say the L
    nights are steady enough. It compares nights; it has not recovered a
    real 21-hour transit in a time series.
29. **The 183M's L references for M31 and M33.** The patrols' first good
    dark visits make them. Dark, Moon-down evenings with both well up:
    28 November 18:20-20:20, 29 November to 22:00, 30 November to 23:30.
50. **Search Andromeda's 16 December frames** (no sky, no hands). Restacked calibrated on 20 December, M31
    (`20261216-211154`) and P3, P4, P6, P7 and P8 of that night. Still to do: try the
    centre as this camera's first reference (`./ty reference M31 --trial`), then search what has one.
30. **Nova follow-up in R and Ha**, `./ty patrol M31-P4 --characterise
    M31-P4-20261018-225844-001,M31-P4-20261018-233620-003`, on a dark night
    after job 29. Not yet run on the sky. Those candidates were last seen at
    G 17.4 and 18.0, too faint under a bright Moon.
31. **The filters compared fairly.** Every filter has a first depth from
    21 November (half of planted stars: B 15.62, G 15.75, R 15.05, Ha 15.32,
    OIII 16.22, SII 15.81), but from different fields, exposures and sky.
    Ranking them needs the same field on the same night.
32. **L or R for transits**: a whole transit in each on shared nights, then
    `./ty precision SESSION --planet NAME` and `--compare FIELD`. One shared
    night is provisional, two wins are firm. `precision.py`'s mono path has
    not yet run on a real 183M transit.
35. **Mineral Moon from B, G and R** (`./ty lucky capture --filter`, stack
    each, `./ty lucky mineral --mono B G R`), and **a supernova's colour**
    (`./ty patrol TARGET --colour-at RA,DEC`): both built, neither run on
    the sky. The owner chose not to run them on 21 November.
36. **Focus during a run** (`refocus.py`, `docs/focus.md`): built 21 November.
    First triggered on 22 November at 20:40 (the focuser 1 °C cooler), when
    cloud took the stars part way and it went back where it started, so it
    has not yet been seen to improve focus. Through Ekos with the camera cold since 20 December, not yet triggered. The next clear run will: read its `focusing again` and `focus:` lines, check the stars
    after it, and record the result in `docs/validation.md`. It triggers at
    1.2 times the width (the owner agreed 20%, 27 December 2026).
37. **The Moon's filter advice** (`filters.for_moon`): it changes where the
    Moon doubles the sky, from one moonlit L run. Measure it by band as
    moonlit runs come in.
38. **The Omni 1.25" Barlow**, for another night: on the guide scope
    (`docs/autoguiding.md`) and on the 183C for the Moon and planets
    (`docs/lucky-imaging.md`). Check its marking says 2×, and try focus by
    day first. The owner was thinking of sending it back: keep it until then.

## By day, with the kit (indoors or out)

- **Does the 183M's cooler need its power off for some minutes after a power cut?** The owner's idea and words: [the exact conditions, and the test](../nights/2026-12-31/cooler-after-power-cut.md).
  Indoors, by day; making the fault again cuts power to a cooler that is on, so it needs the owner's word.

- **EQMod's 20° floor on the real mount**: `./ty indimount serve` now sets it and reads it back (19 December 2026, shown
  on its simulator by `./ty indimount sim`). Then one GoTo below the floor asked of EQMod itself, which must not move.
- **Tabby's watch moved onto `photometry.py`** (no kit needed): the Photutils measurement is written and tried on the five
  kept L nights (`docs/nights/2026-12-20/photometry.md`); `starwatch.py` still records, judges and gates on its own sums.
  Before the windows of 14 and 16 January 2027.
- **Why one star's level moves by about 19 mmag from night to night** (no kit needed at first, the `investigate` skill):
  `docs/nights/2026-12-20/photometry.md`. It matters most for the 0.10 mag eclipse of March 2027, whose nights must agree
  to 0.010. The flat at photometry's gain and the same pointing every night come first.
- **An L flat at gain 400, with its flat-dark**, at the next flats and before the first run of a star asked for (the first
  eclipse is 23 December, the better one 31 December): `./ty calibrate flat --gain 400`. Until then every run at
  photometry's gain is marked doubtful and counts towards no baseline (`./ty askedfor` says so under each star). Once it
  is kept, the runs already taken are measured again (`./ty photometry SESSION`), oldest first.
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

9. **The skyline survey again** (`./ty horizon --trace`): the tripod's legs
   were lowered "by quite a lot" on 20 November (the owner, 4 December
   2026); ralphie-side's skyline was measured on 2-3 November, higher up. After the polar alignment and the dents (job 48): the survey
   reads directions from the mount, so it waits for those.
   The security camera's sweep (`./ty skysweep`, 21 December 2026): the
   Reolink on a tripod between the three washers, about the height of the
   tube's middle; Hugin stitches; the result is set aside, on
   http://laptop:8080/skyline.html, until the owner has looked
   (`./ty skysweep use FILE --checked ...`). Then the telescope checks the
   bearings where the sweep and the November skyline differ, not a whole
   survey. Owed after: the Reolink back on its stand and
   `./ty skycam calibrate --sky` under a clear sky (the sky watch says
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
   science: `./ty horizon --trace --only 290,300,...,30` by stars, about
   30-50 min of dark sky.

- Dec calibration unreliable (PHD2's guide and debug logs, 17-18 December): the same configured guide speed (7.5"/s on both axes, unchanged) gave Dec 8.5"/s at 00:21, 8.2"/s at 00:48 and 15.4"/s at 00:55. The last one, used for the whole M45 run, had 27 backlash-clearing steps before North, and PHD2 itself warned "RA and Dec rates vary by an unexpected amount (often caused by large Dec backlash)". RA varied 6.0-8.5"/s against 7.5 expected. Cloudy-day test on the LED, before the star tests above: identical guide-sized pulses (N, S, E, W, repeated, both after a take-up and after a reversal) sent through the native link and through PHD2/EQMod, the movement measured on the light; this says whether the rates and Dec's response are the mount or the software. RA tracking and periodic error still need stars (the Guide Assistant).

### Dec: small pulses one way, on the LED (15 December 2026 on; before any screw is turned)

The test is "Next", item 0, of `docs/dec-investigation.md`'s 14 December section. Owed first, in code: a one-way run in
`landmark.py` (a run-up in large moves, then guide-sized pulses the same way, the added-up motion asked for and seen, and
a plot), tried on the pretend mount, then on the LED. It comes before more mesh or shim work.

15 December: the code is in, `landmark.py oneway led --way-dec 1` (and `-1`), `--pattern nov10` (about 18 min) or
`steady --cycles 30` (about 12 min), tried on a pretend drive (`tests/test_landmark_oneway.py`: a smooth drive gives
what is asked, a sticking one a staircase). Run on the LED on 17 December: `steady` once each
way, 90% and 68% of what was asked (`docs/dec-investigation.md`, 17 December); minus again with `--follow 50` and `nov10` both ways are owed. Its pulses go by the mount's own link (as guiding
does now); the ST4 wire's pulses are not covered. Owed with those: `still` first, and
the gear camera filming (`gearcam.py record`).

### Short Dec moves through EQMod (needs: the mount powered on the cable with room to move; no sky, no light)

The rig's link has been EQMod since 22 December, and `landmark.py lash` has only run on `eqdir`, `wifi` and `handset`.
In EQMod's simulator (22 December) 60" moves at 120"/s for 0.5 s counted 0 to 94", and fresh reports a few seconds later
said the same, so it was the simulated motion and not a stale reading; 2 s and 8 s moves counted 54 to 63". The
simulated motor may be the cause. On the mount: ten `Mount.pulse` moves each way at 120"/s for 0.5 s and at 30"/s for 2 s,
counts before and after. Within a few arcseconds of 60": run `lash` on the LED through EQMod and compare with `eqdir`.
Uneven: `lash` refuses on that link and says to use `eqdir`. Until then `lash` runs on `eqdir`.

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

Cause not established. `./ty guidecam snap` at 3, 2 and 1 s (19:22 to 19:23) sent no frame within its wait; at 0.5 s it did. About five minutes later `probe` got every 1 s and 2 s frame, full size. The known fault at full size (`docs/guide-camera-fault.md`) is frames that do not arrive, so it may be that, come and gone. It is not simply `snap` at long exposures: that got 8 s on 8 December and 3 s on 12 December. By day: `snap` and `probe` in turn, several times each at 1 and 2 s, and once with `probe` started straight at 1 s as `snap` is.
The frames that came were near black (level about 3 of 255), as this camera's short frames are on clear sky. Its focus is worth a look on a bright star.

### Next daylight (from 6 December 2026's landmark tests)

- Dec spring-back on `faraerial` (~100 m, focus +220): `landmark.py still` first (wind), then `reversal --target 2` both ways; compare with the ADT box (8-16" wrong way at 28 m) to settle parallax against real swing.
- `reversal --control --rest 10`: all 4 (only 1 ran: 0.5-1.9" in 18 s, no reversal).
- Load the slack with guide-rate pulses instead of 60" jumps, then the small corrections.
- Unaided reacquisition of `adtbox` and `faraerial` from 0.5°, 1°, 2° and home: time, centring, failed matches.
- Focus sweep on the aerial; check its distance against Google Earth (the chimney with two Yagis).
- Dec lost motion: the next experiment (the worm end adjuster a little tighter, then the 6 December daylight test repeated) is section 8 of `docs/dec-investigation.md`.

- Keyboard steering (WASD, space stops) with the live picture, asked 7 Dec 2026: either a console screen on the laptop, or from the 8080 page once authentication is designed (owner to choose).

### A telescope set up from nothing, on the test machine

The machine is ready for Ubuntu since 31 December 2026 (PASTIESCOPE; its Windows half, PASTIESCOPE-WIN, not yet): a server's Ubuntu, with no desktop and no screen, put back to a clean system in about 5 minutes,
on the owner's go of that day, which covers the whole plan. [The plan](../development/set-up-on-real-kit.md): an Ekos owner first, then someone who bought it second-hand, then someone experienced. Needs:

1. A second kept system with KStars set up on the kit, for the Ekos owner.
2. The kit moved to it, indoors, when nothing here needs it (the checks of the move to Ekos do), and back after.
3. The owner beside it for the first moves of the focuser and mount.

## Weather checks, as nights come

Nothing to build: the Met Office composite, pySTEPS, IMPROVER and EUMETSAT's Cloud Mask are in use
([weather evaluation](../development/weather-evaluation.md)). Owed is evidence from nights not used to choose the rule:

- The rain watch's warnings against what fell, shower by shower: warned or missed, how far ahead, false
  warnings, and how often it said unknown. The replay's 26 of 26 chose the rule, so it does not count.
- The Cloud Mask against the camera's stars (`./ty clouds --scores`), with its delay each time.
- How long the Cloud Mask's sign-in and the weather environment run untouched.

## Code, no hands needed

- **`schedule.busy()` does not know `ekosmount.py`** (found 28 December 2026, while it held the mount): its list of programs
  (`IMAGING`) lacks it, and the night's end, storage and backups ask it. Have it ask `mount.owner()` first, as
  `bughunt.telescope()` does. Needs: no observing going on, as it changes when a night is ended.

- **The ralphie-side sweep of 21 December has a bad join on the neighbour's house** (bearings about 225 to 283°; seen 27 December 2026):
  its lower window shows twice, about 8° apart in height and 6° in bearing, so the skyline in use may be out by that much there. Settle which
  side is right with a new sweep from that spot: the night frames since cannot, as no target went lower than 5° above the line there.

### Disk management: one job left

The disk keeper (`~/common/storage/`, `diskkeep.py status`) was seen running by itself on both computers on
26 December 2026. Left: the desktop's Linux disk file compacted, which gives C: about 360 GB back (C: had 191 GB free,
going down about 3 GB a day). It stops everything in WSL, so it is done when the desktop is being restarted anyway:
the commands are in that README.

### Faults in what is in use now

- **The recovery after a swing past the meridian, worked out on a pretend mount that has this mount's slack, before any more clear sky goes on it** (1 January 2027, after
  [four tries](../nights/2026-12-31/ekos-imaging.md); by day, no kit). In order:
  1. Read what is known already: "RA lost motion" below (0.3 to 0.4° after **each** RA reversal, 11 December), `owner-rig.md`'s Dec gear train, `docs/validation.md`, the four tries' guide logs.
  2. `simulator.py` has no slack at all: give it RA's (and Dec's) as measured, opened by every reversal, whoever asks for it: GoTo, centring, guiding. List what else of the real mount
     it lacks: a motor lead out, where the counts go on and the tube stays; a home 2° out.
  3. Make tries 1, 2 and 4 fail on it as they did on the sky. Until they do, it is not good enough to test with.
  4. How N.I.N.A., Ekos and EQMod finish a GoTo and settle after a flip (a last approach always in tracking's direction may leave no slack to wait for), then choose.
  5. `until_following` (`fa70b281`) is one candidate, tested on functions only. The whole sequence passes on the pretend mount, home 2° out included, several times over.
  6. Then one run on the sky, to confirm it: pictures after a swing, guided and lined up with those before.
  With it, the same slack taken for a mount that does not turn: `moved.solved` leaves out moves under 0.25°, "lost in the gears' slack", and this mount's is 0.3 to 0.4°. At 04:19 a correction of
  15.2' (0.254°) after the swing from true home moved Dec by 2.1' and RA by 1.7', was called "does not seem to be turning", and the doubt it left refused all the rest of a chat's plan
  (`cache/jobs/20270101-041854-step-M106-L-94c6f1`). The cut-off follows the slack measured, its words stop sending a person out, and a lead really out is still caught: try 3's moves are the test.
  Nor is there a way for a chat to end that doubt when it is a false one: `./ty mount confirm` found the counts right within 0.5° at 04:23 and by design left it standing, as
  only a person who has seen the tube turn may end it. That rule stays; what raised it wrongly is what changes. A GoTo from parked home gets no wait for RA, as a change of side does.
- **Left from the night worked by browser chats** ([1 January 2027](../validation.md#1-january-2027-the-real-telescope-worked-from-browser-chats)), code, by day:
  1. **Focus's age**: the status a chat reads (`agent.py`, `focus.FOCUS_FILE`) gives the hand aid's old file, so Claude was told focus was 24 days old an hour after it was made. Read the focus log.
  2. **Guiding by default from a chat**: Claude did not ask for it, and 4 of 5 frames of M51 trailed. Where the rig has a guider, guide unless told not to.
  3. **How a chat follows a job** (the owner: Claude's way is "not as nice or informative"): `chatlink.HANDS` tells it to say a job has started and read it again when asked. For a job
     of minutes, stay and report; for a night, start it and let go. Then try both chats again.
  4. **A chat that steps in on a plan**: ChatGPT paused it before the schedule's own retry, and the chat was then closed. Say in the instructions that a plan retries by itself, and
     what a paused one needs; consider whether a plan paused and left goes on.
  5. **Code newer than the chat link**: after an update it runs old code beside new (`module 'host' has no attribute 'WEATHER_PY'`, the sky check). It should see that and start again between calls.
  6. **After `permit`, the chat's tools**: say there that ChatGPT needs Refresh tools. The plugin's description in the owner's ChatGPT still says "Cannot move or change anything".
  7. **"Ekos is not open yet"** while the camera settles: a move that wants a picture waits for it, or says how long.
  8. **What a chat reads before starting a plan**: ChatGPT held back over the whole night's NO-GO and the 50 GB long-night figure, for forty pictures. Give both against the plan asked for.
  9. `TY_BITS` is missing from the header of frames taken through Ekos.
  10. **The warm-up ends when the camera stops getting warmer** (`indicam.warm`): it waits for the temperature the cooling began at, less 1°, for up to 45 minutes, and on a night that
      has got colder since that may never come, with the owner standing outside ("so unacceptable"). Done in 12 minutes that night, 0.1° past the mark. The slow rise itself stays.
  Not tried that night: a target 10° up refused, parking asked for in a chat, and a new chat asked "How did it go?" (the last needs no sky).
- **From the night of 31 December 2026** ([the record](../nights/2026-12-31/ekos-imaging.md)), code, daylight: (1) `shoot.py` accepted four pictures far out of
  focus (FWHM 17, usually 6.6): judge a run's first frames against the usual, and say so; (2) the focuser's INDI server kept a dead connection after the focuser
  left USB for 6 s, still saying connected: notice it and connect again; (3) a frame marked not guided with full guide coverage and nothing lost (IC 405, 23:53,
  frame 4): find out why.
- **Coming back from a power cut to the mount, with nobody going out** (the owner, 31 December 2026: "add it to the todo";
  code, no kit at first). At 22:15 that night the power was knocked off with the tube on NGC 869: the board came back
  reading "at home" and `./ty mount status` believed it, so the queued moves would have gone from the wrong place. It
  was put right by hand-run commands: the last axes seen (RA 300.47° at 22:07:17, Dec 122.75°) carried on at the
  tracking rate to 22:15:44 (302.6°), the way back (57.4° and 32.75°) sent as a GoTo from the false home
  (`point 69.693 71.899`), then `./ty indimount serve --at-home`; the next GoTo to NGC 869 had stars in view. Wanted, as one command
  run by itself: (1) the axes, the time and whether it tracks kept on disk every few seconds; (2) a restarted board
  noticed (counts back at the switch-on figures when the last kept ones were not) and every move refused until it is
  settled; (3) the last place given back; (4) that place proved by a plate solve before anything goes on, as someone
  may have moved the tube while it was off, waiting under cloud; (5) the interrupted step or Ekos sequence taken up again;
  (6) the phone told, and the owner asked, only when it cannot be settled. On the pretend mount first. Done when the
  real mount's power is pulled away from home during imaging and it images again untouched, filmed (a video for the channel).
- **What runs before each message** (31 December 2026): log, news, running, rig and briefing were taken off, as two
  hooks ran to their 20 s limit on almost every message while the owner stood outside. Still to do: `jobs.report` reads
  every old job (about 4,500, 20 s), which the command guard and the Stop hook also wait on; old jobs put away or left unread, then
  timed; and the operator's question answered before the next command, as a test.
- **The camera's USB power cycle drops the focuser** (31 December 2026, 21:50): `keeper start --after-fault` switched
  hub ports 2-4 port 3 and 1-4 port 3, the focuser's CH340 went from ttyUSB1 to ttyUSB2, and Ekos's next focus run got
  "Focuser error". Have the focuser's server reconnect after it.
- **INDI 2.2.6 and EQMod 1.8 on the kit**: tried on the mount, the focuser and the guide camera on 27 December 2026 (C1 of [the test plan](../development/ekos-sky-test.md));
  the real session (S8) was closed on 28 December, all passed but the guiding figures. INDI is from its own apt repository `ppa:mutlaqja/ppa`, its packages held (`apt-mark unhold` to update). What was
  replaced is kept in `~/kstars-dev/indi-1.9.9`: its packages, and `old`, which runs a driver built for it. The guide camera's driver (the shim's) and the
  way back to EQMod 1.2 run on that.

- `./ty nightsetup` (30 December 2026: the setup as one resumable command) on the real telescope: needs the kit outside and a clear spell, an agent only watching. Not yet met: Ekos's polar check and True home from it, the focuser, the mount server started by it. Then its row in `setup-times.md`, aiming at about 10 minutes, and its line in `validation.md`. After it, a night with no agent (`docs/development/night-from-a-chat.md`, step 2).
- The laptop restarting in a slew: nothing stops the mount until `./ty nightsetup` or `./ty indimount serve` is started again, and nothing starts either by itself. The motors go on to the end of the move they were given. (The server alone dying was mended on 31 December 2026: `docs/validation.md`.)
- The procedure hook guards only `settime` (guard.py): with the runtime hold in schedule.py it matters less; decide whether to remove the skill-read check or extend it.

- The 00:40 drift on 17 to 18 December: 2.9 px/s, the sidereal rate at Dec +24, with EQMod reporting TRACK_ON. Read the EQMod and PHD2 logs of that minute for why RA tracking was effectively absent; no new diagnostic.
- Guiding performance from PHD2's own guide log and its tools (Guide Assistant, calibration review: Dec calibration varied 1.7 to 3.2 px/s), not our own measurements.
- `./ty phd2 sim` did not pass cleanly on 18 December (a settle timeout on the older code, "guided False" on a 20 s frame on the newer): find why in daylight.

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

### The rest

- Dec slack test, first real use since 13 December: time it (the second look and patches now after the run; the first leg ends once three moves in a row follow, `--full-lead-in` for the old way) and the first centring since the slack is taken up first.

- Reolink E1 Outdoor camera to watch the telescope: set up 12 December 2026 (192.168.1.232 on the house network, model E1 Outdoor, firmware v3.1.0.4366; HTTPS, RTSP and ONVIF on, HTTP only redirects; spotlight off; login in `.env` as REOLINK_*; RTSP main stream h264 2560x1920 checked). Still owed: a project command to point, zoom and capture it, and its picture in `./ty diagnose`. Its feed is on the stream once `[stream] camera_crop` is set (docs/stream-upgrade.md, "Still to do"): back on the network on 17 December (21:52) but on a temporary tripod: the crop is set from a daylight still once it is in its final place.

- `landmark.py acquire led --find` (c5b9a43, 0ab5fe3) not yet tried on the mount: five live reacquisitions from known offsets (the LED's readings backed up and offset, never moved by hand); then `docs/validation.md`.
- `sxwheel.py status` answers (0, 0) since 8 December (on 4 December it gave the position and 7); the wheel spins and the light path is open. It answered rightly on 30 December (4 of 7 and 6 of 7, after USB power cuts: `docs/nights/2026-12-30/wheel-first-answers.json`). If it comes back, find why against that day.
- `landmark.py scan --light` ends "done" when no light was found: make it fail, so nothing queued after it runs on an empty scene.

- Focus investigation of 7 December 2026 (`docs/nights/2026-12-07/focus-investigation.md`), owed:
  - The owner, once: `./ty onboard --confirm motor-focuser`, so plain `./ty focus` refuses on this rig and names `--auto` (their answer; never given for them).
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
    is the withdrawn v2. `./ty reference M31-P8 --trial` (20 November)
    would keep the 18 Oct 21:43 stack: `./ty reference M31-P8 --make`.

21. **M33's 19 October candidate** (G~15.4, both halves, 1.8" from a
    Cepheid VSX gives as never brighter than 18.57): closed as a known
    variable until 20 November, now unexplained by the new rule. Look at
    its stamps before anything else; its kept vetted.json still says the
    old verdict.

22. **The real/bogus model is stale** (trained on uncommitted code):
    `./ty realbogus train`, minutes of computing, not while imaging.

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
  at gain 400, 16 s (Tabby) and the transits' lengths; a bias at each gain. `./ty calibrate dark --exposure ... --gain ...`.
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
- One precision night (clear, four hours unbroken, a bright field): the present camera's photometric floor. The plan is in
  `docs/photometry-limits.md`. It competes with the discovery nights: only when an evening's talk agrees it.
- Tabby at 16 s, gain 400: on its first night check the star and its comparisons stay well under the
  top of the range (no clipped peaks); shorten the frames if not.
- Nothing restacked: the existing stacks keep their own calibration.


Pictures as of 11 December 2026, made by `picture.py` (Siril's standard finish) from the stacks below,
nothing restacked; sent to the owner's phone:

| Picture | State |
|---|---|
| IC 405 SHO (`web/IC405-SHO.jpg`) | Good detail; magenta stars; from the old gain-1500 light. The one to go on is gain 800 (`web/IC405-SHH-g800-sky1.jpg`, 27 December), its background by `sky = "1"` in `aims.toml`, as the usual model cuts dark holes in it |
| NGC 2174 SHO (`web/NGC2174-SHO.jpg`) | Good; even background with RBF; magenta stars |
| NGC 2403 Ha (`web/NGC2403-Ha.jpg`) | Mono, grainy; colour needs L, R, G, B |
| M33 | L with the old colour camera's colour under it, every night (`web/M33-mosaic-LRGB.jpg`, `./ty stitch M33`, 20 December). The 5 December L brightens over its right-hand quarter (30 to 60 ADU a frame, that night only, cause not found): kept in, as its 62 minutes are over half of M33's L; a `not-for-pictures` file in `frames/M33/20261205-214533` takes it out once other nights have an hour more |
| M31 | Every night: the colour over the whole galaxy (`web/M31-mosaic-OSC.jpg`) and with L where there is any (`-LRGB.jpg`). The colour is banded by the old camera and thin at the P1 and P5 end (14 min each), with a gap 78 pixels square between P7 and P8 that no session reached; P1, P2 and P5 have no L yet, so the L picture cuts the galaxy short; `frames/M31/20261019-235336` is two pointings stacked as one (stars matched to 7.1 px), left out until its frames are restacked by pointing |
| NGC 281 HOO (`web/NGC281-HOO.jpg`) | Made 27 December from its stacks |
| M81-M82 | No kept stacks |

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
and `./ty focus --auto` run in it (job 33).

### An ordinary chat working the telescope: what is still to be shown (from 31 December 2026)

- **The keeper getting the camera back by itself after its USB is lost**: its retry was called off on 31 December. Waits for the kept cooler fault to be cleared on the owner's word.
- **On the real telescope**: a chat's first small moves, indoors, about ten minutes, the owner beside it
  ([the steps and what passes](../development/night-from-a-chat.md#the-first-moves-on-a-real-telescope)). Needs the owner there and the mount free. No observing night is given up for it.

### The next film: "Discover TelescopeYoke" (from 31 December 2026)

The two films of nights run from chats are public ([`docs/youtube-videos.md`](../youtube-videos.md)); how they were made is `MAKING-FILMS.md` in
`~/telescopeyoke-logs/film/`. They are on the home page, the chat page, the README and the chat guide
too, at the owner's word. A yes to a later film covers what its words name.

- **Once each film has 100 views** (5 and 1 on their first evening): the figures listed in `film/review/youtube.md` there, written in beside them, and YouTube's
  own title and thumbnail test set up in Studio if the views are enough for it to tell anything.
- **Next, not started**: "Discover TelescopeYoke", 2 to 3 minutes, a chat setting up someone's kit, to be the main film on the home page. The set-up it
  needs was done by a ChatGPT chat with real kit on 31 December ([the record](../validation.md#31-december-2026-a-real-telescope-set-up-from-a-browser-chat)), so nothing holds it up but the owner wanting it. Installing is a separate film. The plan for both is in `MAKING-FILMS.md`.

## Deferred or legacy

### The channel's streams, edited and put up again (under way, 27 December 2026)

The owner's routine, a night at a time, working backwards: "download edit get approval upload delete working files make
long video private". So: fetch the night's streams to `cache/recording/ID/`; make one video of them (`./ty stream edit`,
a split night joined); read any conversation in it for leaks and look at every card; copy the edit, and nothing else, to
the desktop's `D:` for the owner to watch; on their approval upload it, make it public and check it plays; delete the
night's working files from the laptop; make its original streams private, never deleted.
How the edit is made: [streaming.md](../streaming.md#editing-the-recording-afterwards). Streams from before
`cache/stream-log.jsonl` have no log, so they are sorted from the picture with the small scripts in `cache/recording/`
(`look.sh`, `dig.py`, `talk.py`, `unread.py`); its `nights.json` lists 93 of the 97 streams by night (four of 19 November were missed by it, and put away after), 26 nights in all.
Good pictures only: no setting up, focusing, alignment or test screens, and no second run of the same target (the owner
of 1 December's first cut: "a lot of nonsense in that one").
The old streams are all done (27 December 2026): 97 streams over 26 nights, all private; 16 nights have an edit up, and
10 had nothing worth keeping. What is left is each new night's stream, by the same routine, cut from its log
(`cache/stream-log.jsonl`): the first one also shows whether the log, and the stream without its rolling line, work as
meant. `finish.sh` does the steps after approval, `get.sh` fetches and sorts a night, `scrap.sh` puts away one with
nothing in it.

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

### The native guider: retired

Retired on 22 December 2026: PHD2 is the guider (the owner, 17 December: "your job was to move guiding to phd2").
Its jobs here (47 onward) are closed, not owed; their text is in git before b50a0ad0. A fault in guiding is
investigated and fixed in PHD2 (its Guide Assistant, calibration review and logs), never by going back to it.

## Waiting on the owner (asked; not to be asked again)

- **Five raw Moon videos** (30 October and 2 November, about 43 GB, here in `/mnt/storage/telescopeyoke/frames/lucky/` and again on the
  desktop's D:): delete them, with their dead links and backup rows? The owner said on 26 December they need not be kept; the exact five were put to them and not answered.
  Kept whatever they say: the finished pictures, the stacks, and `Moon-20261102-060017.ser`. Then tell common's session what was freed.
- **Siril 1.4.6 on the desktop** is installed (27 December); still owed, no hands needed, on its own and not part of the telescope tests: one existing stack compared with 1.4.5, then `scripts/stitch.py` and `run-picture.sh` pointed at it.
- The finished colour-camera pictures (M31's panels, M81 and M82) have a washed-out sky, 136 of 255 where the filters' is 64: `picture.py` marks them
  rightly since 31 December. Each made again from its own kept stack with `--resume`, on the desktop, no restacking; the joined M31 after them.
- Ubuntu's waiting updates on the laptop, which want a restart: once the builds are through.
- Delete `polaris.py` (daytime Polaris, 1,052 lines, its screens and docs)? Recommended, as Polaris is behind the house from
  ralphie-side. Put to the owner on 19 and 20 December 2026, no answer; it stays, unused, until they say.

## Settled, not to be done

- Custom focusing, weather prediction, guiding algorithms or finished-picture processing (AGENTS.md,
  "Established solutions first").
- Restacking kept data for a change of finish, or comparing processing tools.
- The ST4 cable (the owner, 17 December 2026: `owner-rig.md`).
