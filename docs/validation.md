# Checking it under real sky

[README](../README.md) · [All docs](README.md) · Guides: [First night](first-night.md) · [Setup](setup.md) · [Imaging](imaging.md) · [Calibration](calibration.md) · [Focus](focus.md) · Science: [Discovery](discovery.md) · [Results](results.md) · [Validation](validation.md) · [Data](data.md) · Developers: [Contributing](../CONTRIBUTING.md) · [Agents](agents/README.md)

This page is the one record of what has been proven on real hardware.
The README's "What has been proven", [Results](results.md), the guides and
the home page follow these conclusions; where they differ, this page is
right and they are out of date. A fix committed after a night is not a
proof: a feature that failed on the sky stays failed here until a later
night shows the fix working. The account underneath, night by night, keeps everything that was
tried, including figures later found to be wrong.

## Current conclusions

The table below is the 183C's, as of 2 November 2026, on the author's EQ3
Pro, 150P and Hypercam 183C on Ubuntu. ✅ proven on real equipment, ⚠️
partly, 🧪 simulator only, ❌ tried and not yet working.

### The 183M, from 4 November 2026

The second camera (docs/mono-upgrade.md): the Altair 183M Pro TEC behind the
0.9x coma corrector (675 mm) with the Starlight Xpress wheel. What its first
night established ([the record](nights/2026-11-04/183m-first-night.md)):

| What | Where it stands |
|---|---|
| Recognised and opened | ✅ found on USB by its profile (`AA183MPROTEC`), frames of the full 5440-pixel sensor marked `INSTRUME 183m`; every frame arrived at every readout speed |
| Frame timing | ✅ each second asked adds 1.00 s, 0.43 s overhead (`183m/cache/camera_timing.json`); the shutter's real length is not measured (`--trail`) |
| Cooler | ✅ cap on: ramped at 1 °C a minute and held 0 °C within 0.4 °C on 11-13% of its power, twice. ✅ On the sky, 4-5 November from 23:00 UT: frames at -5 °C all session; the warm-up after a reopen went properly to 7.4 and 7.6 °C. Each reopen of the camera (a dither, a block change, a plate solve) cost 3-8 minutes of re-cooling until the camera was kept open for the whole session (`camera.lend`): then -4.4 °C after a plate-solved re-centre and ready again in about 30 s ([the session](nights/2026-11-04/183m-first-night.md#the-first-imaging-session-4-5-november)) |
| Filter wheel | ✅ all seven slots, every position confirmed, 1.2 s a move |
| Focus | ✅ by hand with the spoken-numbers aid, HFR 2.0 (3.0") on Enif in L. ✅ 18 November 2026: by the NEMA 17 motor focuser, from far out (rings 470 px across) to HFR 1.67 with the walk-in, lifting the drawtube outward ([the night](nights/2026-11-18/focuser.md)); the 28BYJ-48 could not move this train |
| Plate solving | ✅ 1.46"/px on the 2x2 frame, as predicted for 675 mm; 0.2-0.3 s a solve once the median filter was dropped (e9c741e) |
| Polar alignment with it | ✅ from M31 in 12° steps: 4.6° at first, then 1.7° (`cache/polar.json`: 1.68°, three repeats spreading 0.109°), then 1.6°, the third run 60 s end to end |
| Calibration | ✅ darks: masters at 4 s and 16 s (gain 1500, offset 80, -5 °C, 20 frames each) and a bad-pixel map, 4 November; the profile says `cooled` and `mono`. ✅ Dawn flats in all seven filters, 21 November, with their flat-darks, so `./ty instrument` no longer blocks the patrols. ❌ No 183M reference, or depth or photometry measured in each band, yet: the patrols' next visits make the references |
| Filter focus offsets | ✅ none needed: hand focused in L to HFR 1.5, all seven filters measured 1.3–1.6 without refocusing ([9 November 2026](nights/2026-11-09/filter-focus.md)); L, R, G, B and Ha, SII, OIII parfocal, and the two sets together. Measured by the motor on 20-21 November, from L: Ha +11 then +0 half-steps, OIII -21, SII +2. ✅ On the sky, 21 November (`./ty focus --auto --prove-sets`, each filter between two L focuses): L, R, G, B confirmed as one set, and SII, Ha, OIII as another |
| Imaging | ✅ M33 in L, 4-5 November: 126 frames of 16 s kept (2016 s), aligned to 0.24 px, best FWHM 4.7 px, the whole galaxy in frame; against the 183C at matched exposure a wider field and a cleaner background, not yet measured (needs flats). M81+M82, M106 and NGC 281 shorter, through cloud. ❌ Colour: each filter's stack sat further off (R 330, G 520, B 1070 px), so the first colour picture covered 41% of the frame; the cause (no re-centre between same-target blocks) fixed, and `colour.py` now refuses filters that share under 75% (`FRAMES_APART`); not yet rerun |
| References, depth, difference images | ❌ none yet from this camera: no 183C result carries over |
| One star's brightness (`photometry.py`) | ⚠️ Tabby's star in L, five nights: the two judged good differ by 19 mmag, as much as the check stars moved against each other; three marked doubtful by themselves ([20 December 2026](nights/2026-12-20/photometry.md)). The run's end to the results file is tested on made-up frames only. One field: no fade, eclipse or star asked for measured yet |

`./ty instrument` reports this from the files at any time, and `./ty
outlook` puts it first.

| What | Where it stands |
|---|---|
| GoTo centred by plate solving | ✅ to about an arcminute, from 10° out |
| Polar alignment | ✅ 3.3° to 0.1° over six rounds (13 October), with the handset's own Dec movement taken out; an earlier 5.2° to 0.2° was wrong for that reason. 17 October, the tripod not moved: 1.0° at the start, 0.5° after three adjustments. Repeatability measured, 1-2 November: five checks with the bolts alone scattered 0.06°, and `--repeat 3` on 2 November gave 0.06-0.11°. Stickered baseline on ralphie-side; the 2 November figures are in [Calibration](calibration.md#polar-alignment-2-november-2026). ⚠️ Why a reading moved between nights is not known |
| Focusing by star measurement | ✅ |
| Motor focuser | ✅ the 150P to HFR 2.47 (15 October), 2.28, then 2.14 (17 October); the gears' slack is large, so it always finishes moving inward. Focus held from one night to the next (HFR 1.86 at the start on 17 October): it measures first now (`--check`). 18 October: the step-by-step hunt failed on noisy readings near focus and once ran five turns in; replaced by a fitted sweep through focus, not yet tried on the sky. 20 October: the motor no longer pushes the drawtube outward with the camera on, even on two coils ([docs/focuser.md](focuser.md)); a stronger or fresh drive is needed. 30 October: it lifted the drawtube outward with the camera on again, over half a turn, on the powered hub; on the laptop's own port it stuck after a tiny amount, so the hub's power is the fix ([docs/focuser.md](focuser.md#30-october-2026-evening-it-lifts-again)); that hub was returned on 1 November, and there is no powered hub on the rig now. 9 November: the 28BYJ-48 is replaced by a NEMA 17 on a TMC2209, not yet commissioned; on the bench it turned one way only. 16 November: the cause was the carrier's 5 V row (CN5), never connected; with the Nano's 5V on it, a BTT TMC2209 turns both ways on the bench, not yet on the focuser ([the bench session](nights/2026-11-09/nema-bench.md#found-16-november-2026-the-carriers-5-v-was-never-connected)); measured on a dial the same day, it runs at 1/64 steps, eight times finer than the firmware assumed; with the firmware changed, 512 half-steps turn 44.6° (45 on paper), the slack is 4 half-steps and it comes back within 0.01° ([bench run](nights/2026-11-09/nema-bench.md#bench-run-16-november-2026-the-btt-driver-runs-at-164-not-18)). 18 November: **commissioned on the telescope** with the 183M train: the motor took the drawtube about 0.4 turn outward and the walk-in reached HFR 1.67 from HFR 10.89, the last move back out lifting it ([the night](nights/2026-11-18/focuser.md)); gear slack and sweep step on the sky still to measure. **18 December 2026: Ekos focused it** through myFocuserPro2 and INDI, on M45 at 00:41, 14371 counts, HFR 2.14, after the owner's word brought it near; our own focusing engines were then removed and `focus.py --auto` hands the 183M to Ekos and back (not yet run on the sky) ([results](results.md#ekos-focuses-the-150p-through-myfocuserpro2-18-december-2026), [record](development/focuser-myfp2.md)) |
| Click, tone and focus levels | 🧪 |
| Shutter time | ✅ measured and corrected: a 10 s frame was open 6.4 s, now 9.6 s |
| Imaging and stacking | ⚠️ runs of 48 and 207 frames, and M31 runs since; long stacks reach a noise floor; dithering tried once (two M31 runs, 17 October) and made no measurable difference to planted-star depth (17.38 ± 0.02 against 17.36 ± 0.02); darks and flats not yet tested |
| Drift model and Dec correction | ⚠️ an earlier, cruder version only |
| Daytime Polaris | ❌ searched three times, not found; sensor blemishes were told from stars |
| `findhome` and marking home | ✅ 17 October: from 10.66° out by eye to 0.19° on the marks. 19 November, through the Wi-Fi adapter: findhome 0.52°/1.11° out, truehome by the board's own moves, then `findhome --check` 0.03°/0.00° and a full findhome 0.11°/0.04°; then, home set 7.8° and 14.0° out by eye, findhome, truehome and `findhome --check` 0.00°/0.01° ([record](nights/2026-11-19/home-and-solves.md)) |
| Pointing survey | ✅ 17 October: one correction for each side is enough |
| Landmark azimuth | 🧪 |
| Checking the telescope really turned | ⚠️ one real record, and it caught a real fault |
| Skyline | ✅ the telescope's own survey by day, 17 October: 28 bearings, one look checked by eye (the hedge at 120°); the north below the mount's reach and the low south-west near the setting Sun not measured. ralphie-side, 2 November: a daylight skyline kept on the person's eye check (the house to 75° due north, 36-45° from east to south-south-west, open from 30-36° in the west-south-west and west); the south-west gap is probably lower than kept (see 2 November below). ⚠️ panoramas found, not tied to the compass |
| Control without the handset | ⚠️ the Wi-Fi adapter on the home router: Dec direction checked, one GoTo and home (16 November 2026, no tube on) |
| A mount through ASCOM Alpaca | 🧪 ASCOM's own Alpaca simulator (OmniSim 0.4.0, 19 November 2026) only: GoTo both sides of the pier, a stop mid-slew, home, RA and Dec rates; no real mount |
| A camera, filter wheel and focuser through ASCOM Alpaca | 🧪 ASCOM's own Alpaca simulator only (OmniSim 0.4.0, 19 November 2026): frames full and binned, a short imaging run end to end, the wheel by name and number, the focuser out and back; no real device |
| The companion (another observatory's night, read only) | ⚠️ the owner's own frames (5 November 2026, 693 frames: gaps, soft, dimmed and trailed found) and a made-up night with planted faults, each found; an awkward folder (a capped camera's starless frames unassessable, two gains as two setups, one guide step per 300 s frame a guiding gap, a dark, an LZ4 XISF and a broken file each accounted for); published logs of three other observatories read offline (NINA 3.1 and 3.2 nights including sequencer nights, a PHD2 log of the same night, four PHD2 logs of good and bad guiding: [Companion](companion.md#what-has-been-tried)); no third-party night with frames, logs and guiding together, and never live beside anyone else's observatory |
| Guiding by PHD2 | 🧪 PHD2 2.6.14's own simulator (16 December 2026, `./ty phd2 sim`): start with its own calibration, settle, guiding figures, dither, stop for a move; the restart after a move not proven (the simulator's star lost). ⚠️ The GPCAM through INDI (indi_altair_ccd with the legacy-library shim) and PHD2 looping on it, full size, no mount (17 December 2026, `./ty phd2 gpcam`); EQMod read the real mount. ✅ On the sky, 17 to 18 December 2026: PHD2 calibrated and guided through EQMod's pulses on the EQDIR lead (GPCAM full size, binning 1); a guided `shoot.py --guide` run on M45 (00:59 to 01:20, 30 s frames, 11 of 21 kept, the rest cloud) with six PHD2 dithers, each settled; the frames carry the GUIDE* cards. Not yet: guiding RMS from PHD2's own log, longer exposures, a whole night, recovery after a camera stall ([plan](development/phd2-plan.md), [results](results.md)) |
| Windows | ⚠️ camera frames indoors; no mount driven; no whole night 🧪 |
| Dark and flat frames, gain sweep | 🧪 |
| Discovery pipeline | ⚠️ subtraction, vetting and planted fakes on real M31 stacks; a known nova found again in ZTF archive images; no transient of our own yet (`docs/discovery.md`). M31-P8's recurring false candidates: the search's noise model underestimates one patch's noise 1.3-1.9 times; 2 of 34 candidates over four comparisons were 5 or more against their own surroundings, both on a cloudy 8-frame night ([4 November 2026](nights/2026-11-04/p8-false-candidates.md)) |
| Night replay (planning, Phase 5) | ⚠️ checked against the one night with a kept plan (3-4 November), which it was built on, so not yet independently: each visit's frames within 1-9% and depth within 0.31 mag (worst 1.06), learning only from what was known before; the night's steps start and last within a minute of the record. A step the person times is late under today's runner, which Phase 3 is to fix ([4 November 2026](nights/2026-11-04/replay-check.md#correction-round-after-the-deep-audit-4-november-2026)) |
| Lights, speaker and phone alerts | ✅ cloud and rain alerts changed a Hue light and spoke on a Google speaker (before the watch was turned off on 16 October); the call at 04:59 on 20 October, when a transit run stopped, pulsed the house's lights, spoke and sent the phone message, and woke the person |
| Live stream on Twitch | ✅ on air from 01:20 UTC on 20 October on the WASP-12 b run: 1080p, the title, category and tags set for each target, the presenter and the chat's commands; one 9-minute freeze when old code met new words (restarted). YouTube went on air at 23:05 on 1 November with its title set automatically |
| Guide camera | ⚠️ the GPCAM MT9M034M opens only through libaltaircamlegacy 1.24, by `./ty guidecam`; single frames at 1 to 100 ms (2 November). Its ST4 lead moves the mount all four ways (6 November). Full-size frames at guiding exposures fail, on hubs and on a laptop port alike: bursts then gaps of about 3 s even at 0.1 s, one frame in 13 to 18 s at 2 s. 2 x 2 binned (640 x 480) at USB speed 0 it streams: 149 of 150 2 s frames in 5 minutes, no gap over 2.08 s; with the filter wheel turning on the 183M's hub, 299 of 300 in 10 minutes and 37 of 37 turns (`./ty guidecam wheeltest`); overnight 14,399 of 14,400 in 8 hours, no gap over 2.08 s, no library error; the guider opens it that way since 79a2f2d, not yet run (6 November, [record](nights/2026-11-06/guide-camera.md), [the fault](guide-camera-fault.md)). 19 November: full size fails the same in every mode on a laptop port; a 320 x 240 window at full resolution streams every frame in short runs (39 of 39 at 0.5 s, 10 of 10 at 2 s), wider windows do not (width decides it, not pixel count or position); over 5 minutes at USB speed 0 the 320 x 240 window kept 149 of 150 2 s frames, as binned does; with speed 0 set before the stream starts, windows up to 512 wide stream, 512 x 960 keeping 148 of 150 over 5 minutes ([the fault](guide-camera-fault.md#19-november-2026-a-full-resolution-window-streams)) |
| Autoguiding | ⚠️ 1-2 December 2026: 180 s RA-only guided frames round while Dec drift was small, RA 1.22" RMS over 5 hours; north-only Dec guiding, chosen by the guider itself since 2 December, held Dec on one 10-minute test ([record](nights/2026-12-01/guiding.md)). 5 December: the run restarted the guider by itself after two interruptions made by hand, the second through a full calibration, and after a real guide-camera fault ([record](nights/2026-12-05/guider-recovery-test.md)). Before that: guiding and 120 s guided imaging proven, and on 13 November, before the mount's service, 12 guided 300 s Ha and OIII frames of NGC 281 kept (`frames/NGC281/20261113-*`, found by `ty stats` on 5 December): roundness 0.94-0.95 in the first nine, 0.80-0.81 in the last two. Since the mount's service (16 November) **Dec does not follow guide pulses reliably**: 19-20 November a controlled test found it moving one way and not the other, the failing way flipping when the balance changed, the board counting every step ([record](nights/2026-11-19/dec-slack.md)); 20 November, measured on the main camera too: 134" of south pulses moved the tube under 2", twice, and north sticks then jumps 20-50", and west of the meridian neither way moved more than about 17" for 403" of pulses; Dec guided north only held 1.4" RMS for four clear minutes but cannot undo a jump ([record](nights/2026-11-20/dec-one-way.md)); **RA-only guiding** kept round 120 s Ha frames of IC 405 (12 frames, FWHM 5.9-6.1 px, roundness 0.88-0.90, Dec drifting about 2.8"/min uncorrected), so 300 s is not yet possible. 10 November a calibration was kept and the guider held Vega for 10 minutes at RMS 3.45" (scatter about 2.1"), then the first guided main-camera run kept round stars in 120 s Ha frames of the Eastern Veil (FWHM 3.1–3.7", roundness 0.84–0.87) ([record](nights/2026-11-10/guiding.md)). Stages 1 to 5 built on 6 November (star, calibration, loop; the camera's lock, heartbeat and orders; `shoot.py --guide`), 6 (dithering by the guider's lock) and 7 (the sub-length ladder); nothing had guided before 10 November. 8 November: guide scope focused to about 3.1 to 3.5 px through haze, and calibration's west leg moved the star at about the expected rate twice before the star was lost (crowded field, haze); no calibration finished ([record](nights/2026-11-08/guide-focus.md), [spec](autoguiding.md)). 9 November: guide scope truly focused (2.6–3.0 px; the 8 November figures were noise), and calibration ran every leg at the expected rates but was refused at 103° between the axes ([record](nights/2026-11-09/guide-focus.md)) |
| Exoplanet transit photometry | ⚠️ one attempt, WASP-12 b on 20 October: 973 frames, dimming of about the right size seen but not a detection: no baseline after the transit (cloud), and about 14 mmag per 40 s point (`docs/discovery/transit-wasp12b-2026-10-20`) |
| Photometric hold (`shoot.py --hold`) | 🧪 built and reviewed 20 October; not yet run on the real mount |
| The night's end: parked and told | ✅ `schedule.py end` through a real night: 4 November 2026, 05:23 UT, unattended, it parked the mount at home by its axis readouts and sent the phone the night's frames. 🧪 The morning guard has not had to park one: its timer found the run still imaging, then already ended |

Much of the newer work is proven on made-up star fields and a simulated
mount, not yet on real sky. These are the experiments that will settle it.
Results go here as they are obtained; until then each one says "not yet run".
The account of everything tried so far, feature by feature, is at the end:
[What has and has not been proven, in full](#what-has-and-has-not-been-proven-in-full).

| # | Question | How | Result |
|---|---|---|---|
| 1 | Does "Focus good. Hold" land on the sharpest point, and how long does a turn of the knob take to be heard? | `./ty focus`, noting the HFR when it speaks and the `feedback_s` it prints on each level, then compare the star width (FWHM) of a stack taken there with one taken a touch either side. | Not yet run. |
| 2 | How much Dec drift does the compensation remove? | `./ty mount drift` before, `./ty mount compensate`, `./ty mount drift` after, at three or more hour angles. | First try did not settle; see the results below. One early figure: about -1.4"/s natural drift near M27 with the polar axis roughly 9 degrees out. |
| 3 | Does the quality pass beat the live stack and a plain stack? | `./ty compare` on the same 200 to 300 raw frames stacked three ways: star width, roundness, background noise, faint detail. | Partly: on 200 frames of M27, star width went from 8.4 to 6.9 px and roundness from 0.67 to 0.92 against the first-night stacker. |
| 4 | Does `--exposure auto` pick the exposure that gathers most usable light? | Run the same target at 1, 2, 3 and 4 s; compare accepted integration time and star shape with what auto chose. | It chose 1 s twice, on roundness. Whether 2 s would have given a better picture despite the stretch is untested. |
| 5 | Do four worker processes give the expected speed-up? | `./ty restack SESSION --profile` on 200 to 500 frames, with `--workers 1` and `--workers 4`. | 200 frames: 23.5 minutes before the rewrite, 3.9 minutes with four workers. |
| 6 | Does the polar measurement repeat? | `./ty polaralign --repeat 5` with the bolts left alone. It prints each answer and their scatter. | Run 1-2 November 2026: five checks with the bolts alone scattered 0.06° (1 November); `--repeat 3` on 2 November gave 0.06-0.11°. Five rounds on 6 October gave 5.2°, 1.1°, 0.4°, 0.6°, 0.2°, but the bolts were turned between them. |
| 7 | How quickly is a turn of the focuser heard on the USB 3 lead? | Dropped on 31 October 2026: its one-off command was taken out. `./ty focus` still prints `feedback_s` on each line. | Never run. |
| 8 | How long is the shutter really open? | `./ty camera_test --timing` (cap on, any time), then `./ty camera_test --trail` on a field of bright stars away from the pole. | Run 13 October. Each second asked for added 0.63 s; a 10 s frame's trails showed the shutter open 6.4 s. It changes with the driver's Speed control (1.25, 0.86 and 0.63 s at Speed 0, 1 and 2). `camera.py` now asks for more by the measured share, and a 10 s frame's trails then showed 9.6 s. |
| 9 | Does the sky's drift answer the Dec motor in proportion? | Dropped on 31 October 2026: its one-off command was taken out. | Never run. The three readings of 5 October (below) fit no one explanation. |
| 10 | Is one pointing correction for each side of the meridian enough? | `./ty mount pointing`: plate solves at -4, -3, -2, -1, +1, +2, +3 and +4 hours. | Yes, 17 October 2026: seven plate solves at Dec +40°, four east and three west (the house hides the rest of the west), each within 0.25° of its side's average, twice: before and after home was marked. On 6 October the east side was 5.8° out in Dec and the west 0.2°, from one place each. |
| 11 | Does a stalled mount get caught, with no false alarms on a working one? | Run `./ty horizon --trace` and a `goto --solve` on a working mount and see that neither stops; the verdict of each comparison is in the survey's log. | One real record, by day, and it showed a fault: see 7 October 2026 below. By day on a working mount, 17 October 2026: the skyline survey's 109 looks, each checked, and none stopped it. By night, not yet run. |
| 12 | How true is a panorama's skyline? | Tie a panorama to the compass with two marks (`./ty panorama`), then `./ty horizon --trace` to check it at the bearings where it bends. | Not yet run. |
| 13 | Does the daytime search find Polaris once the axis is close? | `./ty polaris find` on a clear afternoon after a night alignment, the tripod not moved. It looks within 1.6° by itself. | Not yet run. Two searches on 6 October, with the axis several degrees out, found nothing. |
| 14 | Does a whole night work on Windows? | Mount and camera together: GoTo with centring, focus, a run. | Not yet run. |
| 15 | Does `findhome` find the home position, and does marking it hold? | After polar alignment: `./ty mount findhome`, `./ty mount truehome`, mark, restart on the marks, `./ty mount findhome` again. The second should read under 0.1°. | Yes, 17 October 2026. Switched on at home set by eye, `findhome` (Dec +40°, hours -3, -2, -1.5, -1, +0.5, +1, +1.5) found it 10.66° out on the RA axis and 5.12° on the Dec axis, the seven places 0.02° from the fit; `truehome` drove there (after a 10° limit on how far out home may be was taken out: home is where it is), both joints were marked with tape, the handset restarted on the marks, and `findhome` again found home 0.19° and 0.05° out, the places 0.07° from the fit. A little over the 0.1° aim on the RA axis. |
| 16 | Does the handset take its clock from the computer? | `./ty mount settime` with the handset at its main menu, then read its date on its own screen. | Yes, once: 7 October 2026, at the main menu, it read back the computer's time to the second and its sidereal clock came to 0.01° from true. The date on its own screen was not looked at. |
| 17 | Can it predict what a turn of a bolt does? | During polar alignment: measure; turn the left azimuth bolt in exactly half a turn; measure again saying so (`--turned 0.5 0`, or the screen); then another half turn the same way and measure again. | Partly, 17 October 2026, not in exact half turns: a quarter turn moved the axis about 0.2° east (the program learnt 0.72° a turn from it), and the next adjustment, told nothing, moved it 2.9°, about 1.7° a turn if it was the advised one and three quarters. The learnt figure was too small: the advice in turns is not yet to be believed. |

### The morning of 6 December 2026: a landmark found and centred unaided

- Proven: `./ty landmark acquire alarm` found the neighbour's alarm box
  (about 23 m, bearing 42.9°, 13.1° up) from its kept picture and centred
  it with no one steering, three runs in a row from 2.2°, 1.8° and 1.2°
  away: 0.1', 0.1' and 0.5' from the kept place, 56-176 s each, each final
  look checked by eye against the kept picture. It measures how each axis
  moves the scene (as a guider calibrates) and moves by that: RA 1990 px a
  degree, Dec 2420, against 1960 and 2450 from the scale.
- Measured: turning back to the kept axis readings, each axis approached
  from 1° below, left it 0.5-2.2' off (pointing repeat); approached from
  0.3° below, 3.6-6.1' off, and an RA step moved the scene a fifth of its
  due: the RA slack is over 0.3°.
- Found wrong and fixed the same morning: the old picture match
  (`shift_between`) said 0 px for views 377 px apart, locked onto the
  camera's own fixed pattern; three "centred" runs before it were false.
  `scene_shift` (normalised correlation of the blurred middle) replaced it
  for this; `check` and `lash` still use the old match.
- Not proven: from further away than 2°, in other light, or with the
  tripod moved. Runs: `cache/landmark-acquire.jsonl`, looks in
  `cache/landmark-acquire/`.

### The night of 5-6 December 2026: the Dec slack crossed at speed

- Proven: the Dec slack is the same at 30, 60 and 120"/s (`./ty mount
  dectest --rate`, a plate solve and the motor's count round every pulse,
  IC 405, west of the pier): reversals into minus engaged after 529-542",
  into plus 436-473"; the tube followed the motor fully once engaged; at
  120"/s the slack is about 4.5 s of motor against 72 s at the guide rate.
- Proven: west of the pier an ST4 north pulse turns the Dec motor plus
  (`./ty guidecam pulse`, 05:10).
- Not proven: the guider turning Dec round with the fast crossing. Its
  first tries had the motor's direction wrong (fixed); cloud from 05:00
  stopped the tests after the fix. The east side's ST4 direction is not
  measured, so the fast crossing is off there.
- Record: [fast Dec reversal](nights/2026-12-05/fast-dec-reversal.md).

### The night of 3 December 2026: the Dec drive, slow moves (cloud, no stars)

- Measured on the mount over Wi-Fi: `max_slew` 0.5 slows steady turns. A
  10° Dec jog out and back took 27 s with it and 13 s without (the motor's
  counts; the owner heard both run cleanly).
- Not working: the same speed sent in a GoTo. The board went at its own
  speed (home: 60° of RA in about 25 s). The demo had been made to obey
  it and passed; that was the simulator's doing, not the mount's
  (reverted in 4cf091b).
- Tried and taken out: gentle GoTos (2° low-speed board GoTos one after
  another, 4cf091b). On the mount each 2° took about 10.5 s and the axes
  went in turn, so a GoTo to NGC 869 from home would have taken about
  9 minutes; and `mount.py stop` did not end it, as the GoTo's own process
  started the next segment. Removed; GoTos are the board's own again.
- The Dec gear slipped on full-speed GoTos (17:45, 18:31, 19:51: counted,
  the tube barely turned, a lot of noise) and once ended a GoTo with a
  crunch (20:00). No plate solve tonight: no stars in any frame, the
  pointing unconfirmed, so cloud and pointing are not told apart.
- After the owner rebuilt the Dec drive (about 21:30): a 10° Dec jog and
  the full-speed GoTo home to NGC 869 (Dec 90° to 57°) ran smoothly by
  the counts, the microphone and the owner's ears, and the webcam showed
  the tube really moved.
- Mount clearance past the 7.5 h limit, the owner watching (23:36-23:50,
  `point --clearance-test`, aiming at a fixed light): east side, 6.9
  to 8.4 h from the meridian, Dec +24° to +37°, bearings 42° to 64° and
  6° to 15° up. "No issues with scope / mount / weights at this level /
  bearing." One side, one Dec range: not yet a reason to widen the 7.5 h
  limit. The owner also sees no issue with it going a few degrees lower
  there if a job needs it (the clearance test reaches 2° up).
- Dec backlash after the rebuild, measured on a fixed light
  18.6 m away under cloud (4 December 00:59-01:09, `landmark.py lash
  --pulses 20`, 60" moves, 2 rounds, every picture matched): about 540"
  on all four legs, the same both ways; after it the tube follows
  57.8-59.4" for each 61" counted. The rebuild did not shrink the backlash
  (460-570" on 1 December). An 8-move run (480" a leg) never got past it.
  Filmed indoors through a 1° Dec jog out and back, two meshing brass gears
  of the Dec train: read again at 30 frames a second (6 December, with
  ChatGPT's own analysis) they lose 2.75-3.55° of the upper gear at each
  start and reversal, about 65-110" at the tube: some of the slack, not
  most ([dec-drive.md](nights/2026-12-03/dec-drive.md)). The same move's
  board orders and counts, set against the video (7 December): the upper
  brass gear follows the motor's counts within about 18" rms and at most
  about 50", through the reversal, so the motor, its pinion and that mesh
  are not where the 450-600" is lost; it is after the lower brass gear
  (worm, wheel, end float), not yet told apart
  ([dec-orders-vs-gears.md](nights/2026-12-07/dec-orders-vs-gears.md)). Where it all stands: [dec-investigation.md](dec-investigation.md).
  The mount's up-down bolts were found slack afterwards (about 1 mm of rock
  at the tube, about the same size): the 540" may include them; to be
  measured again with them tight.
- Dec lost motion after the owner's adjustments, same method (LED on the
  house, 15 moves of 60" each way): 299" mean (287-313") over a full
  240-move run on 10-11 December; on 12-13 December, with shims under the
  worm wheel and the worm block's middle screw set from the loose side
  (turned until play could be felt, then back until it just went),
  229-248" over five reversals (00:36-00:55), mean 240", wrong way 1-8".
  Not kept: the screws were moved after it, and the setting left on the
  mount at 02:05 (all three screws reset by feel) gave 327" on one
  reversal. The smallest turn either side of the 240" setting cost
  60-650". [dec-investigation.md](dec-investigation.md).

### The night of 1-2 December 2026: the first after the tidy-up

The owner set up and focused, then left the run to Claude from 00:10 to
06:00. The first night on the code tidied on 1 December (owner-jobs job 45).
Records: [guiding](nights/2026-12-01/guiding.md),
[the Dec after the service](nights/2026-12-01/dec-after-service.md),
[north-only test](nights/2026-12-02-dec-north-test.md).

- ✅ **The tidied code ran a night**: GoTos by name centred by plate solve,
  the keeper's cooling and two warm-ups, the far focus search (kept a
  place only when the rings shrank 5%), cloud stops with cloud watches and
  automatic restarts, `schedule.py coming-in` ending the night with no
  flats and the warm-up at once (the 29 November fix, first seen). Not
  seen: the stream, a lost frame's probe, the runner.
- ✅ **180 s guided frames, RA only**: NGC 2403 Ha 68 frames kept
  (204 min), IC 405 OIII 7 at 180 s and 2 at 120 s. Round (0.84-0.90)
  while the Dec drift was small; stretched as it grew.
- ✅ **RA guiding**: 1.22" RMS over the night, about 1.1" per NGC 2403
  run, 95% within 2.36", no worse late in a run (from the raw guide
  records). The guide camera's Dec drift agrees with the plate-solved main
  camera within about 12%: no Dec flexure between the scopes.
- ✅ **North-only Dec guiding** after dawn, M101, east of the meridian:
  Dec back to 0.0" from -9" once the slack was taken up (about 3 min),
  2.6" RMS over the last 50 frames. Since 2 December the guider picks it by
  itself when calibration finds Dec answering north only, and calibrates
  again across the pier and each night. ⚠️ Not yet seen west of the
  meridian or through a run.
- ❌ **Every run ended on a guider fault** (eight): Dec, unguided, drifted
  to 15 px about hourly (polar axis about 0.2-0.3° off), and three times
  the dead guider was taken for alive (an unreaped zombie) and the run
  stopped. Fixed 2 December (zombie counted gone; RA-only faults on RA;
  stream stopped before the camera closes; a faulted run still stacks):
  not yet seen on a night.
- ❌ **The stack left out 10 good frames** (00:35 run, 105-173 stars
  against about 300 later): suspected star-count rule; owed.
- ⚠️ **Mount Wi-Fi**: no runaway after the 1 December checks (overrun
  stop, two readings agreeing, bare "=" answers); 1,191 discovery
  broadcasts in six hours and two "no adapter answered" at 07:07.

### The night of 28 November 2026: run by ChatGPT, not Claude

The whole night was run by ChatGPT through OpenAI's Codex CLI, reading
`AGENTS.md`, with none of Claude Code's hooks or skills. The person was
at the telescope for setup. Codex's own approval rules stood in for the
hooks. The code's own protections (limits, motion lock, dry runs,
`may_move`, the keeper's cooling) held as they do with Claude.

- ✅ **Another AI agent can run a night.** Setup, a polar alignment from
  9.9° to 0.6° with true home recorded (8 places, 0.04° scatter), Tabby's
  star (78 of 92 frames kept), IC 405 in SII (68 min) and OIII (90 min),
  NGC 2174 in SII (112 min), parking, and the camera's warm-up. The only
  record is ChatGPT's own session log (`~/.codex/sessions/2026/11/28/`).
- ✅ **North-only Dec guiding on IC 405**, east of the meridian: 2.8″ total
  guide RMS against 5.7″ with RA only, on the first frame of each. One jump
  of about 10″ north came after it (the sticking drive). The drive measured
  23″ north and 32″ south for 213″ asked for.
- ❌ **The picture at the end.** ChatGPT's SHO and later renders of
  418 min on IC 405 were dark, kept a gradient and lost the Hα filaments.
  Processing without Claude is not proven.
- ❌ **Dawn flats queued with rain due before twilight** held the camera's
  warm-up until they were cancelled. Fixed the next day by
  `schedule.py coming-in` (8393873), not yet tried on a night's end.
- ⚠️ **Focus far out** gave up too early. ChatGPT widened the search
  during the night (uncommitted changes to `focus.py`). It reached focus
  only after a hand focus with the spoken aid.

### The night of 22 November 2026

- ✅ **True home on the Wi-Fi link.** With every place reached moving west,
  `findhome` kept 12 of 12 places, 0.05° from its fit, and `truehome` was
  accepted; `findhome --check` then read +0.01° in RA. An earlier run the same
  evening showed why it had refused before: about 0.3° of RA slack.
- ✅ **Narrowband focus offsets.** Third night: Ha +4 and SII +16 half-steps
  from L, both usable by scheduled runs.
- ✅ **The filter wheel, one process at a time.** It changed filter all night
  without the hang of 21 November, when a status read from another process
  coincided with it stopping.
- ✅ **Tabby's star**, second 183M night in L, B, R and G, each within 2 sigma of
  the first ([job 26](agents/owner-jobs.md)). ⚠️ Provisional: measured before the star-core fix of 24 November
  ([which stand](tabby-flagship.md#which-brightness-measurements-stand)).
- ❌ **A Moon video on the 183M** cannot run while the keeper holds the camera
  (job 34). `./ty moon`'s centring also lost the disc.
- ⚠️ **Garbled motor board answers**, three in the evening, one of which erased
  home and the Dec direction. Fixed in code, not yet seen working on a real
  fault; the cause is not settled (job 40).
- ⚠️ **Focus during a run** triggered once and cloud ended it, so it is unproven
  (job 36).

### Free noise-reduction tools, 23 November 2026

✅ **GraXpert 3.0.2 chosen for pictures.** (Measured as stated; since 11 December 2026 pictures use Siril's standard workflow instead, `docs/picture-workflow.md`.) On ten held-out stacks of NGC 2174 and IC 405 at
equal grain it kept 93.0, 88.5 and 84.0% of a faint planted filament (our best model 90.3,
84.1 and 78.0; Cosmic Clarity 91.5, 85.9 and 80.2; Siril NL-Bayes 85.3, 76.0 and 66.9; a blur
98.2, 96.4 and 92.0), and its error against an independent stack was 1.1 to 6.8% below a
blur's. The faintest 5% of measured stars read up to about 21% low in the worst stack, so it
is for pictures only. `colour.py --denoise graxpert` made an SHO picture of NGC 2174 with the
stacks unchanged, and without the tool it made the usual picture and said why. One rig, two
targets. Details: `docs/free-tools-plan.md`, `docs/research/free-tools-2026-11-23/`.

### Our own denoiser, 22 November 2026, retired 23 November 2026


❌ **Not accepted; no picture uses it.** Two small networks trained on this rig's
frames, one with IGAPS Ha nebulae added, judged on 10 sessions of two targets never
trained on (NGC 2174, IC 405). At equal grain they keep 70 to 88% of a faint planted
filament where a blur keeps 92 to 98%, and their error is about 1% lower against the
10% required. With stars protected, star width still moves 6 to 7% in the worst
session. ✅ 35 pairs from 17 sessions pass the measured sensor-pattern and half-stack checks; one session was refused by them.
✅ The camera's level jumps, seen with the cap on, did not change four normal stacks.
Not yet retrained since the survey noise fix and those checks. Two targets are too few to
say how it generalises. Details: `docs/image-processing-spec.md`, section 5.1.

### Narrowband pictures, 21 November 2026

Measured on stacks from this rig, NGC 2174 (Ha, OIII, SII) and NGC 281 (Ha,
OIII, uncalibrated). Two targets, one-off runs. Details:
`docs/image-processing-spec.md`, section 4.1.

- Planted faint glows survive the sky removal at 60 to 150 px sigma (87 to 98%)
  and do not at 350 px or wider (2 to 48%).
- Local contrast follows structure that independent halves agree on (r 0.72 to
  0.97, 3 to 24 px). It still leaves a narrower dark rim beside a hard edge.
- Wavelet noise reduction kept no more faint detail than a plain blur: off by default.

### The software the proofs above ran on

The owner's laptop, Ubuntu, 20 November 2026: Python 3.14.4, numpy 2.3.5,
astropy 7.2.0, scipy 1.16.3, pillow 12.1.1, requests 2.32.5, pyserial 3.5,
jsonschema 4.19.2, sgp4 2.22, astroquery 0.4.11, hidapi 0.15.0, gTTS 2.5.4,
pychromecast 14.0.9; astrometry.net 0.98 and INDI 1.9.9 from Ubuntu's
packages. `pyproject.toml` gives the oldest versions allowed, which have not
all been tried: an older one than these is unproven here.

## Why frames are slow: what has been checked

A 1 s exposure takes about 9 s to arrive and a 2 s one about 14 s. Checked on
the Hypercam 183C over a USB 2 lead:

| Suspect | Finding |
|---|---|
| USB link negotiated at the wrong speed | No: 480 Mbps, the USB 2 maximum (`./ty doctor` now reports it). |
| Readout speed left at its slowest | No: the driver's Speed control is already at 2, the top of its 0-2 range. |
| A frame-rate cap left on | No: FPS Limit is 0, which means none. |
| Sharing the USB bus | The camera, both webcams and the mount lead share the laptop's one USB 2 bus. The external webcam only runs while the mount moves. |
| Sending four times the pixels needed | **Yes, this is it.** See the table below. |
| Trigger and packaging overhead | Driver-sequenced "fast" exposures and native (non-FITS) transfer both timed out on this driver. |

`./ty camera_test --throughput`, 4 October 2026, 1 s exposures, cap on:

| Mode | Seconds per frame | Shutter open |
|---|---|---|
| Full frame 5440 x 3648, readout speed 2 (as used so far) | 9.3 | 11% |
| Readout speed 1 | 12.4 | 8% |
| Readout speed 0 | 18.0 | 6% |
| 2736 x 1824 mode | 2.4 | 41% |
| 1824 x 1216 mode | timed out | |
| Fast exposure, native transfer | timed out | |

The same test on a USB 3 lead, 6 October 2026, indoors, 1 s exposures:

| Mode | Seconds per frame | Shutter open |
|---|---|---|
| Full frame 5440 x 3648, readout speed 2 | 1.54 | 65% |
| Readout speed 1 | 1.84 | 54% |
| Readout speed 0 | 2.41 | 42% |
| Binned 2x2 (2720 x 1824) | 1.12 | 89% |
| 2736 x 1824 and 1824 x 1216 modes | not measured: see below | |
| Fast exposure, native transfer | timed out | |

At 0.1 s exposures a full frame took 1.02 s (3.5 s on USB 2) and a binned
one 0.70 s. So the lead was most of it: about six times the frames at 1 s,
with the full sensor. The two smaller modes' rows cannot be trusted: the
frames came back full size and, at 1 s, faster than the exposure (0.91 s
and 0.77 s), so the test is not selecting the mode or is counting old
frames. That fault in `camera_test.py` is still to be found. The sensor was
in room light and burnt out for the 1 s run, so the colour pattern of the
binned frames is still unjudged. When this was written (6 October) no night had
been run on this lead; every night since has been, on USB 3.

On USB 2, the 2736 x 1824 mode collects nearly four times the light per hour. Not yet
adopted, for two reasons. Whether it keeps the colour pattern could not be
judged with the cap on (the driver still labels it RGGB); that needs one
frame of something coloured. And it halves the detail: after the colour
cells are combined the picture would be 1368 x 912 at 2.6 arcseconds per
pixel. With stars currently about 8 arcseconds wide that loses little, but it
is a real change to the pipeline, the darks and the plate-solve scale. The
2x2 binning rows of the benchmark were taken after the failed mode left the
camera at the smallest size, so they say nothing.

## Daytime frames and a binning trial, 6 October 2026

Taken outdoors on the USB 3 lead with the telescope at the zenith and near
the pole, about two hours before sunset, for `polaris.py`:

- **Exposure:** the sky reached 70% of full scale at 16 ms, gain 300. The
  first frame after opening the camera took 45 s (the exposure being found
  from 2 ms up); each frame after that about 1 s.
- **Colour of clear sky:** raw medians red 1734, green 3584, blue 3353, so
  blue over red 1.93, the same to within 0.05 across the frame. No cloudy
  frame was measured that afternoon (see the next item).
- **Colour of cloud:** at 18:13, with the Sun 4° up and cloud over the pole
  lit from below, `polaris.py check` read blue over red 0.55 at 2 ms and
  called it grey. That is sunset-lit cloud, redder than white; flat grey
  cloud at midday has still not been measured. Six minutes later the cloud
  had gone and the same patch read 1.61 at 19 ms: clear sky is less blue as
  the Sun goes down, so the line between clear and cloud was moved from 1.6
  to 1.2.
- **False stars:** none in blank sky, in single frames or one divided by
  another.
- **The search, 18:22 to 19:06 (sunset 18:50), recorded:** 266 looks in 35
  minutes, 6 to 9 seconds a look, with three frames added up for each. The
  quick aiming left the Dec axis within 0.05° of what was asked and the RA
  axis within 0.5°. Exposure rose from 22 ms to 144 ms as the light went;
  blue over red stayed between 1.55 and 1.86. In blank sky the brightest
  point of a look stood out 3.5 to 6.2 (a star needs 12). One look (194)
  reached 8.8 on a faint smear at the very edge of the frame that no
  neighbouring look showed. The last two looks reached 10.9 and 10.6 on a
  small round point that moved 990 pixels for a 0.366° step of the Dec
  axis, as a star should (1003 expected): a faint star showing at dusk. No
  Polaris within 3.3° of where the mount's axis pointed. A plate solve at
  19:07 failed: the sky still burnt out a 2 s frame.
- **Binning 2x2 over INDI, tried once and not adopted:** setting
  `CCD_BINNING` to 2 on the open camera ended with the connection to the
  INDI server broken (the server was restarted for the next command and the
  camera then worked as before). Whether the binning caused it was not run
  down. With the indoor timings above (0.70 s against 1.02 s a frame at
  short exposures) the gain would be a third of a second a look, and whether
  binned frames keep their colour pattern, which the cloud check needs, is
  still unjudged. `polaris.py` therefore reads full frames and reduces them
  itself.

## First real results, night of 3-4 October 2026

M31 from a back garden, polar axis about 9 degrees out, USB 2 lead.

- **Exposure chosen by the tracking test:** 1 s both times. Roundness was
  0.70-0.72 at 1 s, 0.61-0.68 at 2 s, 0.45-0.53 at 3 s, 0.35 at 4 s. The
  polar alignment, not the camera, set the exposure.
- **Run 1:** 200 frames in 49 minutes, 199 accepted live, 165 stacked by the
  quality pass, 6 re-centres, stars lined up to 0.43 pixel. 165 s of light.
- **Run 2 (open-ended, stopped by cloud):** 75 frames, 46 stacked.
- **Combined:** 207 frames from both runs, 207 s, lined up to 0.36 pixel,
  with darks and bias applied. Dust lanes visible.
- **Field rotation:** the field turned about 4 degrees in an hour because of
  the polar error. The first attempt to combine the runs left out 108 frames
  that would not line up; the alignment now searches for a turn of up to 8
  degrees and only 2 were left out.
- **Drift assist, first real use:** it hunted instead of settling. Measured
  drift -1.31, then +1.06 after setting a creep of -1.00, then -1.29 after
  -0.25. The Dec motor seems to respond about twice as strongly as assumed,
  but three readings do not fit one explanation. Not fixed; needs a
  controlled test (set a creep, measure, repeat) before the logic is changed.
  That test (experiment 9) was dropped; the logic is unchanged.
- **Home after a drift correction:** went the wrong way twice because the
  direction test did not wait for the gears to take up. Fixed.
- **Meridian:** the mount was already on the tube-over-pole side for both
  runs, so the upside-down handling in the combiner was not exercised.

## The next clear night

The measurements that put real figures into `./ty characterise`, in an
order that wastes no setting-up ([why this order](calibration.md)). None has been made yet. About two hours. No new feature is worth more than this night.

| Order | What | Command | Takes | Needs |
|---|---|---|---|---|
| 1 | Camera timing | `./ty camera_test --timing` | 3 minutes | Nothing: the cap can be on. Do it at dusk. |
| 2 | Focus on the USB 3 lead | `./ty focus --field` | 10 minutes | A rich field. Turn through focus and back until "Focus good". |
| 3 | Polar repeatability | `./ty mount goto NAME --solve` on a star east of south, then `./ty polaralign --step 12 --repeat 5` | 10 minutes | The bolts left alone throughout. |
| 3a | What a turn of the azimuth bolts does (experiment 17) | Two half turns of one bolt, the same way, a measurement after each: `./ty polaralign --step 12 --turned 0.5 0` | 6 minutes | The bolts centred before the first measurement. |
| 4 | Real exposure from star trails | `./ty camera_test --trail` | 1 minute | Where step 3 left it: bright stars, away from the pole. |
| 5 | The true home, measured | `./ty mount findhome --dry-run`, then `./ty mount findhome` | 3 minutes (161-183 s on 19 November) | Someone watching: the tube swings over the pole once. Read each place's own miss, not only the rms, and look at the frame of any place it left out. |
| 6 | Go there and mark it | `./ty mount truehome --dry-run`; if the readings are sane, `./ty mount truehome`; mark both joints | 5 minutes | A marker. |
| 7 | Restart on the marks | Switch off and on with the marks lined up, ENTER through the handset's screens, `./ty mount settime` | 3 minutes | |
| 8 | The true home, checked | `./ty mount findhome --check` (four places), or `findhome` in full | 2 minutes, or 3 | It should read within a tenth or two of a degree. |
| 9 | Pointing each side, with home right | `./ty mount pointing` | 15 minutes | |

Movement checking needs no step of its own: steps 3, 5, 8 and 9 are judged by
their plate solves as they run, and each judgement goes into
`cache/moved_log.jsonl`. Afterwards `./ty characterise` should read 8 or 9
of 11, and the results go in the table above.

## Polaris by day: what to isolate before searching again

Three daytime searches have found nothing (two on 6 October 2026, one on
7 October under clear sky, 246 looks to 3°). Another blind search will not
say why. The causes that fit, and what separates them:

| Cause | What settles it |
|---|---|
| Polaris lay outside the area searched, because the home the search starts from was degrees off the polar axis | `./ty mount findhome` on a clear night says how far home is from the axis. With home marked, a daytime search starts within a fraction of a degree. |
| The focus was out, so the star was spread too thin to stand out of a bright sky | Focus on stars the night before, leave the focuser alone, and search the next day. Or `./ty focus --scene` on something a kilometre off. |
| Polaris by day is too faint for this telescope and camera at the settings used | With home and focus known to be right, point straight at it and take frames: either it is there or it is not. Dusk, when it first shows, gives how far below the threshold it sits by day. |
| The exposure and gain do not suit it | The same frames, taken at several settings. |

Nothing more is being added to `polaris.py` until the first two have been
settled by a night with `findhome`.

## What to look for in the movement check's first real records

`moved.py` can stop a command with a refusal, and its thresholds
(`LEAST` 0.5°, `MATCH` 4 pixels, `SHARE` 0.6, `SURE` 12, `PATIENCE` 2) come
from made-up frames. Every judgement is kept in `cache/moved_log.jsonl` with
how far the mount was turned (`expected_deg`), how far the view was seen to
move where that could be measured (`observed_deg`), and the figures behind
the verdict; the two pictures behind every "same view" are in `cache/moved/`.
After the first real survey, look there for:

- **Two blank or cloudy places taken for one.** Expected: no verdict
  (`"verdict": null`), because neither picture has anything to go by. A
  "same" here would be a false stop.
- **A rich star field after a small move.** A move between 0.5° and about
  1° leaves part of the old field in the new frame, shifted. Expected:
  "changed", because the stars are not where they were.
- **Detail that repeats**: a fence, roof tiles, a brick wall. Two different
  parts of it could match. Expected to be rare, and `PATIENCE` asks for two
  matches running; the kept pairs will show whether it happens.
- **Cloud moving over a mount that is stuck.** The detail changes though
  the telescope has not, so the check says "changed" and misses the fault.
  It fails towards carrying on, not towards a false stop.
- **Near the pole**, where a large turn of the RA axis moves the view
  little. The survey judges by the angle between the two directions on the
  sky, not by the axis readings, so a small move there is simply not judged
  (under `LEAST`). `polaralign.py` refuses above Dec 75°.

Where plate solves do the judging (`goto --solve`, `polaralign.py`,
`mount.py pointing`) the comparison is already a quantity: the move asked
against the move seen, with less than a quarter of it counting as stuck.
For pictures it is a quantity only when the two views overlap; two different
views share nothing to measure a shift by.

## Known weaknesses found by the tests

- The focus tracker judges change against the readings' own jitter. With the
  knob turned in steps and a pause after each, the steps themselves used to
  inflate that jitter, and real changes went unannounced. Found by
  `tests/test_night.py`. The jitter is now also judged from the usual step
  between one reading and the next, and the smaller figure believed when the
  two disagree by half. A step at every second frame can still pass for
  jitter; a pause of two frames or more after each turn does not.

## What has been proven, feature by feature

What has been proven, and where. "Real stars" means on the author's EQ3 Pro
and 150P on Ubuntu, at night, with the Hypercam 183C unless the row says
the 183M; "real equipment" means the hardware answered or moved but no star
was involved. Most of it also runs against the simulated rig; the last column says which, and
real archive data (not this rig's) is said as such.

| Feature | Under real stars | On real equipment | Simulated rig |
|---|---|---|---|
| Night report and status page | ✅ | ✅ | ✅ |
| Mount moves through the handset, `sync` | ✅ | ✅ | ✅ |
| GoTo centred by plate solving | ✅ to about an arcminute, from 10° out | ✅ | ✅ |
| Polar alignment from three plate solves | ✅ 3.3° to 0.1° over six rounds; it repeats to 0.06-0.11° (1-2 November 2026) | ✅ | ✅ |
| Finding and marking the true home (`findhome`, `truehome`) | ✅ 17 October 2026: from 10.66° out by eye to 0.19° on the marks | ✅ | ✅ |
| Pointing survey: one correction for each side | ✅ 17 October 2026 | ✅ | ✅ |
| Imaging and stacking | ⚠️ runs of 48 and 207 frames, M31 and M33 runs since; long stacks reach a noise floor | ✅ | ✅ |
| The cooled mono camera (183M) and filter wheel | ✅ 4-5 November 2026: held at -5 °C all session with the camera kept open, all seven filters, plate solves in 0.2-0.3 s, M33 in L. ❌ Colour from L, R, G and B: the first try's filters drifted apart (fixed, not yet rerun); filter focus offsets not measured | ✅ | ✅ |
| Focusing: measuring the stars | ✅ the reading fell from 11 to about 2 as focus was reached; HFR 2.0 by hand on the 183M | ✅ | ✅ |
| Focusing: click, tone and three levels | not yet | not yet | ✅ |
| Motor focuser (`focus.py --auto`, `--find`) | ✅ focused the 150P with the 183C to HFR 2.47 (15 October 2026, a 28BYJ-48); ✅ with the 183M's heavier train to HFR 1.67 on a NEMA 17 and TMC2209 (18 November 2026). The full sweep (`--motor`) waits for the gear slack to be measured | ✅ | ✅ |
| Shutter time corrected (`camera.py`) | ✅ a 10 s frame's trails show 9.6 s open, from 6.4 s | ✅ | ✅ |
| Drift model and Dec correction | ⚠️ an earlier, cruder version only | ⚠️ the same | ✅ |
| Daytime Polaris | ⚠️ searched three times, Polaris not found | ⚠️ the search only | ✅ |
| Skyline from a phone panorama | does not need them | ⚠️ three real panoramas; not yet tied to the compass | ✅ |
| The telescope's own skyline survey | ⚠️ by night, a torch trial only | ✅ by day, 17 October 2026: 28 bearings in 34 minutes; 2 November, a second spot's skyline | ✅ |
| Azimuth from a landmark | not yet | not yet | ✅ |
| Control without the handset (Wi-Fi, EQDIR) | not yet | ⚠️ the Wi-Fi adapter: Dec direction checked, one GoTo and home, no tube on (16 November 2026) | ✅ |
| The application window | not yet | ⚠️ opened on Ubuntu, in the demo only | ✅ |
| Windows | not yet | ⚠️ camera frames indoors; no mount driven | ✅ |
| Checking that the telescope really turned | not yet | ⚠️ by day: one real record, and it caught a real fault; 109 checked looks on a working mount, none stopped wrongly | ✅ |
| Discovery: subtraction, candidates, vetting | ⚠️ on real M31 and M33 stacks, with planted fakes; no find of our own yet | ✅ | ✅ planted fakes |
| Kepler and TESS archive search (`archive.py`, `investigate.py`) | does not need them | ✅ Tabby's star's four known dips found and nothing else (3 November 2026); 16 leads looked into, none unexplained | ✅ |
| Lights, speaker and phone alerts (`alert.py`) | does not need them | ✅ cloud and rain alerts on a real light and speaker; the call that woke the author when a run stopped (20 October 2026) | ✅ |
| Live stream on Twitch and YouTube (`stream.py`) | ✅ Twitch on air 20 October 2026 on the WASP-12 b run; YouTube on air 1 November 2026 | ✅ | ✅ |
| Exoplanet transit photometry | ⚠️ one attempt (WASP-12 b): dimming seen, not a detection | ✅ | ✅ |
| Photometric hold (`shoot.py --hold`) | not yet | not yet | ✅ |
| The night's end: parked and told | not yet | ⚠️ `mount.py home` only | ✅ |
| Several rigs, `--probe` | not yet | not yet | ✅ |
| Dark frames | does not need them | ✅ 183M master darks at -5 °C, 4 November 2026 | ✅ |
| Flat frames, gain sweep | not yet | not yet | ✅ |

Real astronomy that is neither this rig nor the simulator: the discovery search found a known nova again in ZTF's archive images ([results](discovery/results.md)).

**[docs/validation.md](#current-conclusions) is the one
record of what has been proven**: this table follows its "Current
conclusions", and the account under them says, night by night, what was
tried, what it showed, and what is still a guess. Two things from it that
anyone using the software should know: the 183C exposed for less time
than it was asked (about two thirds at 10 s) until `camera.py` learnt to ask
for more, so stacks from before 13 October 2026 overstate their integration;
and on one night the motors stopped while the handset went on reporting every move
as made. A GoTo with centring, a polar measurement and the skyline survey now
check that the view changed, and stop if it did not; a plain GoTo with no
plate solve still takes the handset's word.

Automated tests (`tests/`, back from December 2026 after being taken out on
4 November) cover pieces of the code, not the whole: what works is what has
been seen to work, on the real rig or in the demo against the simulated one.

Known limits:

- The 183C's frames are slow through INDI on a USB 2 lead (about 4 s plus
  five times the exposure); on the USB 3 lead it has used since 6 October
  2026 a 1 s frame takes about 1.5 s. The 183M adds 0.43 s to each frame.
- After a slew the stars streak for up to half a minute while the gears
  settle (rarely: 97% of the time they are steady at once); a plate-solve picture is taken again while its stars are trailed.
- With a rough polar alignment the aim drifts by an arcsecond or more per
  second, which limits exposures to a couple of seconds.
- The handset's GoTo overshoots right next to the pole, so `home` steers by
  the axis readout instead.
- The target ranking in `tonight.py` uses weights chosen by judgement.

## What has and has not been proven, in full

The table above is the short form. This is the account behind it.

Working on real hardware and real stars: the night report and web page,
mount moves through the handset, camera frames, focusing, plate solving,
`goto --solve` (centres a target to a fraction of an arcminute) and `sync`.
The pictures on this page came from an earlier, simpler version of
`shoot.py`.

Rewritten since those pictures, tested on simulated star fields, and being
proven on real sky: the stacking pipeline (frame scoring and rejection,
sub-pixel and rotation alignment, clipped and weighted stacking, saved raw
frames, the quality pass).

Windows: the tests and every `--demo` command pass with nothing plugged in,
and the camera has taken frames there: a Hypercam 183C on Windows 11, read
through Altair's own library (`altair.py`) instead of INDI, set up from
nothing by `camera_setup.py`. That was indoors with no telescope, so no star
has been through that route, and its picture has not been compared with the
INDI route's for which way up it is. The mount has not been driven from
Windows: the handset's lead has been found by name among the COM ports and
nothing more. The plate solver's Windows paths, the DirectShow webcam and the
spoken focusing aid are untried on real equipment. Camera and mount have not
been used together on Windows.

Written but not yet run for real: `calibrate.py` (no dark or flat frames have
been taken yet) and `camera_test.py --gain-sweep`.

Rewritten since they were last used on real hardware, and so far proven only
against the simulator and made-up data: `focus.py` (multi-star HFR, the
three levels, binned frames and the click and tone), `mount.py drift` (line-fitted, with the drift model),
`mount.py compensate` and `shoot.py --assist`. An earlier, cruder
`mount.py drift` did cancel most of the drift on the real mount.

`polaralign.py` was first run on the real mount on 6 October 2026, on a
night of broken cloud. With the full 25° turns its third photograph was of a
house, and then of a tree, so `--step` was added; with 12° turns it gave
5.2°, 1.1°, 0.4°, 0.6° and 0.2° from the pole over five rounds while the
adjusters were turned between them, the first of those agreeing with the
mount's latitude scale. A round takes one to two minutes. Two measurements
with nothing changed have not been compared, so how well it repeats is not
known. It is also offered in the application under Tools, which has not been
tried on the real mount. Its geometry is checked by the tests, and in the
demo it finds the pretend mount's polar error (1.4° east, 0.8° high) through
the real plate-solve path. It checks its three positions against the
altitude and meridian limits, and the motion lock, before anything moves. It
now keeps clear of the directions listed as blocked and goes back to where
it started when a photograph will not solve; both are tested on the
simulated mount and neither has happened on the real one since.

The way `focus.py` measures stars was used on the real telescope on 6 October
2026, before the click and tone were written, and at first misled: far out
of focus it measured forty specks of grain and hot pixels, read 3.2 whatever
was done, and the focuser was turned the wrong way by it. It now measures
only stars within a third of the second brightest, and with that the reading
fell from 11 to about 2 as the focuser was turned and the stars became
points. The user asked for the numbers spoken and nothing else, which is
`--numbers` (the default since 1 November 2026). The plate solver would not take the soft stars at dusk either,
and now tries again on a frame averaged in blocks. Later the same night, with the focuser far out and no
star left to find, it read 2.2 from specks of the sky's grain; a star must
now stand out from the grain by 8 to count, and the rings are measured in
their place. On a field of four or five stars it still jumps about, most of
all between 8 and 20 where rings become stars: `--field`, written that
night and not yet used on the real mount, goes to a richer field first.

The pointing error is now kept for each side of the meridian. With the
polar axis 0.2° from the pole the real mount was 5.8° out in Dec on the east
side and 0.2° on the west, where one figure reversed across the pole had
been assumed; the next two GoTos on the east side landed 5' and 14' out in
Dec. The cause of the difference is not known. Which side a correction
belongs to is the side the tube really came over, read from the Dec axis
after the slew (`Mount.aim`), not the target's side of the meridian: near
the meridian the handset may take either ([3 November 2026](nights/2026-11-02/skyline-survey.md)).

The first imaging run after that alignment (207 frames of M31, cloud ending
it after 41 minutes) showed four faults. The camera exposes for less than it
is asked: frames meant to take 15 s arrived every 11.6 s, and timed alone,
each second asked for added 0.63 s. telescopeyoke and the INDI driver both
pass the time straight on, so the fault is in or below Altair's library
(1.53 of September 2022 here); a like fault is on record for another ToupTek
camera, but it is not confirmed to be the same, and no star-trail test has
been made. Every integration time reported is overstated by about a third
until it is fixed; a run now says so when it sees it. The mount drifted 19
arcminutes in 26 minutes with the polar axis 0.2° out, which that does not
explain; `mount.py drift` was not run. The live run under-read that drift
and re-centred late, and the final picture was framed on the most drifted
frame, with most of the galaxy's glow taken for sky. Those last are fixed
and the picture remade from the same frames; the fixes have not yet been
through a run on the real mount.

Control without the handset, through the SynScan Wi-Fi adapter
(`direct.py`): first moves on a real mount on 16 November 2026, the EQ3 Pro
with no tube on, just after Gary's service. The adapter was on the home
router (192.168.1.x, found by `./ty newhardware --probe wifi`), not its own
network: an EQ3 board, firmware 1.07, 4,576,000 counts per turn.
`./ty mount directions` tipped the saddle 5° and back; seen from behind,
facing north, it turned anticlockwise (west), recorded. A GoTo to Capella
(altitude 69°, hour angle -2 h, east) left the counterweight bar to the west
and the saddle to the east, the right side; `./ty mount home` brought it back
to 0.02°, 89.98°. Not yet proven: pointing on the sky (no tube, no plate
solve), tracking, the west side, a meridian flip, Stop during a slew, or the
EQDIR lead, which is untried.

Written but never used with a real mount or camera: the application
(`app.py`) and its companion page (`console.py`). The server, its refusals,
the plan-then-confirm step and Stop are tested against the simulated mount
and stand-in jobs; the screens have been looked at in demo mode only. The
window itself has been opened on Ubuntu (GTK with WebKit). On Windows the
window (WebView2 through pywebview, or Edge's application mode) and the Start
Menu shortcuts have not been tried on a real machine. How long Stop takes during a real slew, on
Linux and on Windows, has not been measured.

Written but not yet tried where they are meant for: `./ty doctor --report`
asks the handset two things it has not been asked before, its firmware
version and the mount's model. Both are in Sky-Watcher's published protocol
and both only read, but they are tested against the simulated handset alone.
`try-demo.cmd` and `install.ps1 -Demo` have not been run on a real Windows
machine; `./install.sh --demo` and `./ty tour` have been, on Ubuntu.

Written for a second person's equipment and not yet tried on it: rigs have
been run only as tests, never with two real telescopes at once. `--probe`
has never met a real controller: the handset's part and the motor board's
part are each tested against stand-ins, and whether an EQStar answers either
is exactly what it is there to find out. The notice about ASCOM and EQMOD
reads the Windows registry where ASCOM is documented to keep its list, and
has not been run on a computer that has them. The report also now asks the
handset whether it gives a position (it keeps only yes or no, because the
answer would say roughly where the mount is); that too is from the published
protocol and tested on the simulated handset.

Not yet proven on the real sky: `polaris.py`. Its geometry is tested in
three dimensions on the simulated mount with a made-up daytime sky. On the
real mount (6 October 2026) the first version of the search turned as
intended for 23 minutes, out to 1.6° from home, and found nothing: there was
some cloud, the focus had been disturbed and not checked, and no frames were
kept, so there is no telling which it was. That is why the search now asks
for a focus check and can record every look. Daytime frames from the real
camera expose at about 16 ms with the Sun 14° up, take about a second each,
and show no false stars in blank sky. The reordered search then ran on the
real mount from 18:22 to 19:06 the same evening, across sunset: 266 looks in
35 minutes, about 8 seconds each, the tube stopping within 0.05° of where it
was sent, out to 3.3° from home, every look kept. It did not find Polaris,
and nothing stood out further than 8.8 until faint stars began to show at
dusk and it stopped itself. The likeliest reason is that the mount's axis
was more than 3° from the pole (it had been set by a phone compass); that
was not confirmed. Still untried on real hardware: the tipping of the tube
to prove a candidate, the bringing to the middle, `align`, and the watching
while the bolts are turned. Guesses still to be set from real
runs: the level of blue that counts as clear sky (from three frames), the
steps from "poor" to "very good" by the Sun's height, and how far a point
must stand out to count.

Written but never run on the real mount or camera: `landmark.py`. Finding
how far a view has moved is tested on made-up rooftops, and the turning back
on the simulated mount. Daytime frames have never been taken with the real
camera, so its choice of exposure is untried.

`horizon.py --trace --torch` was tried on the real mount on 6 October 2026,
with a torch in the finder's bracket. The idea holds: at 1 s a house wall
read 2186 and a tree 134 against a sky of 51, and the camera's reading, not
where the beam was seen to fall, is what tells them apart (the two do not
point at quite the same spot). The survey itself made 27 looks and was
stopped with nothing kept: from about the fifteenth every look read the same
bright 420 with no stars, up to 75° in the south. The motors had stopped
being driven, with no sound from them, while the handset went on reporting
each move as made, so the telescope sat on one lit tree for half an hour and
every bearing given in that time was wrong; the user, standing beside it,
said so before the readings were believed. Switching the mount off and on
put it right. The cause is not known: a USB lead may have caught, and a
status query sent while the survey was driving the mount garbled a reply at
about that time. The survey now takes a bright frame with stars in it for
thin cloud, and stops when a bright frame with none is too high up to be a
tree. Since then the survey compares each picture with the one before it
(`moved.py`): two running that match, after turns that should have changed
the view, stop it with `MOUNT_NOT_MOVING`. A GoTo with centring stops the
same way when a correction leaves the miss as it was, and so do
`polaralign.py` and `mount.py pointing` when their plate solves come back
the same. That has been tried on made-up star fields and textures only: how
alike two real frames of a lit tree are, and whether anything about the real
sensor makes two different views look alike, is not known. A plain GoTo with
no plate solve still takes the handset's word. No skyline has yet been
measured on the real mount.

`horizon.py --trace --daylight` was first run on the real mount on 17
October 2026, before dusk: 109 looks (9 refused by the mount's limits or the
Sun) over 28 bearings in 34 minutes, the tube steady 2 s after a slew half
the time and 25.7 s at the longest. The person outside saw it looking at the
hedge at 120°, 39° up, when it said "blocked". The house closes the west
(55° at 240° up to more than 75° from 270° to 330°), the hedge the east and
south-east to 39-48°; the low gap is the south-south-west, 22° at 195°. Not
measured: the north and north-east below 48-66°, beyond the mount's hour-angle
limit, and the low south-west, within 40° of the setting Sun. It kept the
skyline and then failed printing its summary, now fixed. The pictures of
every look are in `horizon/looks/`. Before that run, the following, the adding of bearings and the checks
are tested against the simulated mount and made-up skylines. The scores that
tell daytime sky from a wall, the wait for the tube to steady by day and the
reading of a top from where the stars stop are first guesses and have not
seen a real frame; every look keeps its picture in `horizon/looks/` so that
the first real run can be checked. A frame is about two thirds of a degree
tall, so "the top is in this frame" only saves looks when the start is
already close: from a panorama or an earlier survey, not from nothing. The
camera is read at full size: a smaller or binned mode is not used because
nobody has yet recorded which of this camera's modes keeps its colour
pattern (`./ty camera_test --throughput` shows it).

`panorama.py` has found the skyline in three real phone panoramas of one
garden, two of them well and one (taken low, mostly walls and ground) badly;
a pale rendered wall is what it most often takes for sky, which is why the
line can be redrawn. No panorama has yet been tied to the compass with real
marks and compared with what the telescope sees, so how true the bearings
and heights come out is not known. The Horizon screen's drawing and marking
have been run through the console's own interface in the demo but not yet
used with a mouse.

Written on 7 October 2026 to turn the first nights' surprises into
measurements, and none of it yet run on the real mount or camera:
`polaralign.py --repeat`, `camera_test.py --timing` and `--trail`,
`mount.py pointing` and
`ty characterise`. The arithmetic of each is tested on made-up figures and
on the simulated mount. `--trail` reads made-up trails about 4% short. The
trail measure, the movement check and the pointing survey each have
thresholds that are first figures. `mount.py pointing` swings the tube over
the pole once and must be watched the first time. `polaris.py find` now
looks within 1.6° when `polaralign.py` put the axis 0.2° from the pole in
the last fortnight; that assumes the tripod has not been moved, which
nothing checks.

### By day, 7 October 2026

[The account](validation/2026-10.md#by-day-7-october-2026)

### 2 November 2026

[The account](validation/2026-11.md#2-november-2026)

### 8 November 2026: guide scope focus and calibration tries

[The account](validation/2026-11.md#8-november-2026-guide-scope-focus-and-calibration-tries)

### 24 November 2026: the 183M's cooler and its 12 V going in

[The account](validation/2026-11.md#24-november-2026-the-183ms-cooler-and-its-12-v-going-in)

### 24 November 2026: the SV241's USB ports switched from the laptop

[The account](validation/2026-11.md#24-november-2026-the-sv241s-usb-ports-switched-from-the-laptop)

### 24 November 2026: the 183M's video through the keeper at -5 °C

[The account](validation/2026-11.md#24-november-2026-the-183ms-video-through-the-keeper-at--5-c)

### 24 November 2026: is -5 °C enough for the 183M?

[The account](validation/2026-11.md#24-november-2026-is--5-c-enough-for-the-183m)

### 24 November 2026: the guide camera through the SV241 hub

[The account](validation/2026-11.md#24-november-2026-the-guide-camera-through-the-sv241-hub)

### 6 November 2026: the guide camera

[The account](validation/2026-11.md#6-november-2026-the-guide-camera)

### 4 November 2026: the 183M mono rig

[The account](validation/2026-11.md#4-november-2026-the-183m-mono-rig)

### 3 November 2026

[The account](validation/2026-11.md#3-november-2026)

### By day, 7 October 2026 (continued)

[The account](validation/2026-10.md#by-day-7-october-2026-continued)

### 3 November 2026

[The account](validation/2026-11.md#3-november-2026-1)

### Night of 13 October 2026

[The account](validation/2026-10.md#night-of-13-october-2026)

### Night of 17 October 2026

[The account](validation/2026-10.md#night-of-17-october-2026)

### 20 December 2026: the 183M handed to INDI and Ekos cold, and taken back

On the rig, outdoors before dark, 0 °C. `./ty indicam handover`, 16:24 to 16:29 UT: PASSED. The keeper closed with no warm-up, KStars's newer
driver (INDI 2.2.6) connected and was asked for the same target. The sensor went 1.1 °C above it at most in the gap, was within 0.5 °C
7.5 s after connecting, and stayed between -0.2 and 0.1 °C for three minutes with Ekos open. One 2 s frame (median 275). The keeper was at its target
again at once. One run, no focus run in it. Record: `cache/indicam/handover-20261220-160656.json` on the laptop.

**Focused on the sky that way, 17:28 to 17:30 UT**, NGC 869, `./ty focus --auto`: verified at 12283, final HFR 2.29 (our own check after it: 1.73),
from 12700. HFR 7.39 at 13000, down to 2.17 at 12400, 2.78 at 12200; 2 s frames at gain 1500, steps of 100. From the camera let go to the keeper
starting again took 2 minutes. The keeper read 0.0 to -0.1 °C before and -0.1 °C after; the sensor was not recorded during the focus.
A first run, 17:20 to 17:26 from 14371 (18 December's focus), failed: out of focus by about 2,090 counts, no curve to fit, and Ekos's scan for a start
position did not find one. Why focus lay so far in from 18 December's is not known. Records: `cache/ekos/last-focus.json`, and the jobs
`20261220-172050-focus-21b575` and `20261220-172830-focus-8c17c9`, on the laptop.

### 20 December 2026: the 183M's cooler at a cold start, and after a fault

Indoors, 183M, the sensor near 22 °C, 12 V left in throughout. Logs: `cache/jobs/20261220-*` (keeper, darks, coldstart).

| Start | The camera's USB power cut just before | Target before the cooler went on | Furthest below its set point |
|---|---|---|---|
| INDI's driver, 02:13 | no | not read | 7.4 °C (23.8 to 12.5), shut off by the guard |
| ours, cooler on and then a target, 08:43 | yes | not read | 8.6 °C (23.9 to 13.1), back in two minutes |
| the same, 08:49, after a warm-up | no | not read | none |
| ours, target first, 09:31 | yes | held 10 °C, given 0 °C (a false first reading) | none |
| ours, target first, a real reading waited for | yes | held 10 °C, given 22.6 °C | 1.2 °C |
| the same again | yes | held 10 °C, given 21.6 °C | 0.8 °C |

- **Shown:** after its USB power is cut this camera holds a target of 10 °C of its own; three starts in a row with the target
  set before the cooler went on did not plunge.
- **Likely, not shown:** that both plunges were the cooler chasing that 10 °C. The old order was run once after a power cut, not
  three times, and the INDI start was not after one. The 09:31 start was given 0 °C for an instant and was gentle, so a wrong
  target for an instant is not enough by itself: the first target given after the cooler goes on may not be taken.
- **Recovery after a runaway:** the kept fault of 02:13 was cleared with no hands (`./ty keeper start --after-fault`: the USB power
  cut for 8 s), and the sensor then cooled 1 °C a minute and held -5 °C through 40 darks. Once.
- **The two flat-darks** (0.788 s and 3.68 s, 20 frames each, offset 80, -5 °C), taken by day with the telescope in its bag:
  level 80.05 and 80.15, unevenness 0.232 and 0.305 ADU, against 79.5 to 80.1, and 0.234 to 0.239 and 0.305 to 0.311, in
  the kept darks nearest in exposure. No light seen.
