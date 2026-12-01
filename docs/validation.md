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
| Calibration | ✅ darks: masters at 4 s and 16 s (gain 1500, offset 80, -5 °C, 20 frames each) and a bad-pixel map, 4 November; the profile says `cooled` and `mono`. ✅ Dawn flats in all seven filters, 21 November, with their flat-darks, so `./instrument.py` no longer blocks the patrols. ❌ No 183M reference, or depth or photometry measured in each band, yet: the patrols' next visits make the references |
| Filter focus offsets | ✅ none needed: hand focused in L to HFR 1.5, all seven filters measured 1.3–1.6 without refocusing ([9 November 2026](nights/2026-11-09/filter-focus.md)); L, R, G, B and Ha, SII, OIII parfocal, and the two sets together. Measured by the motor on 20-21 November, from L: Ha +11 then +0 half-steps, OIII -21, SII +2. ✅ On the sky, 21 November (`./focus.py --auto --prove-sets`, each filter between two L focuses): L, R, G, B confirmed as one set, and SII, Ha, OIII as another |
| Imaging | ✅ M33 in L, 4-5 November: 126 frames of 16 s kept (2016 s), aligned to 0.24 px, best FWHM 4.7 px, the whole galaxy in frame; against the 183C at matched exposure a wider field and a cleaner background, not yet measured (needs flats). M81+M82, M106 and NGC 281 shorter, through cloud. ❌ Colour: each filter's stack sat further off (R 330, G 520, B 1070 px), so the first colour picture covered 41% of the frame; the cause (no re-centre between same-target blocks) fixed, and `colour.py` now refuses filters that share under 75% (`FRAMES_APART`); not yet rerun |
| References, depth, difference images, photometry | ❌ none yet from this camera: no 183C result carries over |

`./instrument.py` reports this from the files at any time, and `./ty
outlook` puts it first.

| What | Where it stands |
|---|---|
| GoTo centred by plate solving | ✅ to about an arcminute, from 10° out |
| Polar alignment | ✅ 3.3° to 0.1° over six rounds (13 October), with the handset's own Dec movement taken out; an earlier 5.2° to 0.2° was wrong for that reason. 17 October, the tripod not moved: 1.0° at the start, 0.5° after three adjustments. Repeatability measured, 1-2 November: five checks with the bolts alone scattered 0.06°, and `--repeat 3` on 2 November gave 0.06-0.11°. Stickered baseline on ralphie-side; the 2 November figures are in [Calibration](calibration.md#polar-alignment-2-november-2026). ⚠️ Why a reading moved between nights is not known |
| Focusing by star measurement | ✅ |
| Motor focuser | ✅ the 150P to HFR 2.47 (15 October), 2.28, then 2.14 (17 October); the gears' slack is large, so it always finishes moving inward. Focus held from one night to the next (HFR 1.86 at the start on 17 October): it measures first now (`--check`). 18 October: the step-by-step hunt failed on noisy readings near focus and once ran five turns in; replaced by a fitted sweep through focus, not yet tried on the sky. 20 October: the motor no longer pushes the drawtube outward with the camera on, even on two coils ([docs/focuser.md](focuser.md)); a stronger or fresh drive is needed. 30 October: it lifted the drawtube outward with the camera on again, over half a turn, on the powered hub; on the laptop's own port it stuck after a tiny amount, so the hub's power is the fix ([docs/focuser.md](focuser.md#30-october-2026-evening-it-lifts-again)); that hub was returned on 1 November, and there is no powered hub on the rig now. 9 November: the 28BYJ-48 is replaced by a NEMA 17 on a TMC2209, not yet commissioned; on the bench it turned one way only. 16 November: the cause was the carrier's 5 V row (CN5), never connected; with the Nano's 5V on it, a BTT TMC2209 turns both ways on the bench, not yet on the focuser ([the bench session](nights/2026-11-09/nema-bench.md#found-16-november-2026-the-carriers-5-v-was-never-connected)); measured on a dial the same day, it runs at 1/64 steps, eight times finer than the firmware assumed; with the firmware changed, 512 half-steps turn 44.6° (45 on paper), the slack is 4 half-steps and it comes back within 0.01° ([bench run](nights/2026-11-09/nema-bench.md#bench-run-16-november-2026-the-btt-driver-runs-at-164-not-18)). 18 November: **commissioned on the telescope** with the 183M train: the motor took the drawtube about 0.4 turn outward and the walk-in reached HFR 1.67 from HFR 10.89, the last move back out lifting it ([the night](nights/2026-11-18/focuser.md)); gear slack and sweep step on the sky still to measure |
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
| Guiding by PHD2 | 🧪 a pretend PHD2 (`simulator.PretendPhd2`) only: a guided run's frames carried GUIDED and GUIDERMS from its guide steps; not yet PHD2 itself |
| Windows | ⚠️ camera frames indoors; no mount driven; no whole night 🧪 |
| Dark and flat frames, gain sweep | 🧪 |
| Discovery pipeline | ⚠️ subtraction, vetting and planted fakes on real M31 stacks; a known nova found again in ZTF archive images; no transient of our own yet (`docs/discovery.md`). M31-P8's recurring false candidates: the search's noise model underestimates one patch's noise 1.3-1.9 times; 2 of 34 candidates over four comparisons were 5 or more against their own surroundings, both on a cloudy 8-frame night ([4 November 2026](nights/2026-11-04/p8-false-candidates.md)) |
| Night replay (planning, Phase 5) | ⚠️ checked against the one night with a kept plan (3-4 November), which it was built on, so not yet independently: each visit's frames within 1-9% and depth within 0.31 mag (worst 1.06), learning only from what was known before; the night's steps start and last within a minute of the record. A step the person times is late under today's runner, which Phase 3 is to fix ([4 November 2026](nights/2026-11-04/replay-check.md#correction-round-after-the-deep-audit-4-november-2026)) |
| Lights, speaker and phone alerts | ✅ cloud and rain alerts changed a Hue light and spoke on a Google speaker (before the watch was turned off on 16 October); the call at 04:59 on 20 October, when a transit run stopped, pulsed the house's lights, spoke and sent the phone message, and woke the person |
| Live stream on Twitch | ✅ on air from 01:20 UTC on 20 October on the WASP-12 b run: 1080p, the title, category and tags set for each target, the presenter and the chat's commands; one 9-minute freeze when old code met new words (restarted). YouTube went on air at 23:05 on 1 November with its title set automatically |
| Guide camera | ⚠️ the GPCAM MT9M034M opens only through libaltaircamlegacy 1.24, by `./guidecam.py`; single frames at 1 to 100 ms (2 November). Its ST4 lead moves the mount all four ways (6 November). Full-size frames at guiding exposures fail, on hubs and on a laptop port alike: bursts then gaps of about 3 s even at 0.1 s, one frame in 13 to 18 s at 2 s. 2 x 2 binned (640 x 480) at USB speed 0 it streams: 149 of 150 2 s frames in 5 minutes, no gap over 2.08 s; with the filter wheel turning on the 183M's hub, 299 of 300 in 10 minutes and 37 of 37 turns (`./guidecam.py wheeltest`); overnight 14,399 of 14,400 in 8 hours, no gap over 2.08 s, no library error; the guider opens it that way since 79a2f2d, not yet run (6 November, [record](nights/2026-11-06/guide-camera.md), [the fault](guide-camera-fault.md)). 19 November: full size fails the same in every mode on a laptop port; a 320 x 240 window at full resolution streams every frame in short runs (39 of 39 at 0.5 s, 10 of 10 at 2 s), wider windows do not (width decides it, not pixel count or position); over 5 minutes at USB speed 0 the 320 x 240 window kept 149 of 150 2 s frames, as binned does; with speed 0 set before the stream starts, windows up to 512 wide stream, 512 x 960 keeping 148 of 150 over 5 minutes ([the fault](guide-camera-fault.md#19-november-2026-a-full-resolution-window-streams)) |
| Autoguiding | ⚠️ guiding and 120 s guided imaging proven, longer subs not yet. Since the mount's service (16 November) **Dec does not follow guide pulses reliably**: 19-20 November a controlled test found it moving one way and not the other, the failing way flipping when the balance changed, the board counting every step ([record](nights/2026-11-19/dec-slack.md)); 20 November, measured on the main camera too: 134" of south pulses moved the tube under 2", twice, and north sticks then jumps 20-50", and west of the meridian neither way moved more than about 17" for 403" of pulses; Dec guided north only held 1.4" RMS for four clear minutes but cannot undo a jump ([record](nights/2026-11-20/dec-one-way.md)); **RA-only guiding** kept round 120 s Ha frames of IC 405 (12 frames, FWHM 5.9-6.1 px, roundness 0.88-0.90, Dec drifting about 2.8"/min uncorrected), so 300 s is not yet possible. 10 November a calibration was kept and the guider held Vega for 10 minutes at RMS 3.45" (scatter about 2.1"), then the first guided main-camera run kept round stars in 120 s Ha frames of the Eastern Veil (FWHM 3.1–3.7", roundness 0.84–0.87) ([record](nights/2026-11-10/guiding.md)). Stages 1 to 5 built on 6 November (star, calibration, loop; the camera's lock, heartbeat and orders; `shoot.py --guide`), 6 (dithering by the guider's lock) and 7 (the sub-length ladder); nothing had guided before 10 November. 8 November: guide scope focused to about 3.1 to 3.5 px through haze, and calibration's west leg moved the star at about the expected rate twice before the star was lost (crowded field, haze); no calibration finished ([record](nights/2026-11-08/guide-focus.md), [spec](autoguiding.md)). 9 November: guide scope truly focused (2.6–3.0 px; the 8 November figures were noise), and calibration ran every leg at the expected rates but was refused at 103° between the axes ([record](nights/2026-11-09/guide-focus.md)) |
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
| 1 | Does "Focus good. Hold" land on the sharpest point, and how long does a turn of the knob take to be heard? | `./focus.py`, noting the HFR when it speaks and the `feedback_s` it prints on each level, then compare the star width (FWHM) of a stack taken there with one taken a touch either side. | Not yet run. |
| 2 | How much Dec drift does the compensation remove? | `./mount.py drift` before, `./mount.py compensate`, `./mount.py drift` after, at three or more hour angles. | First try did not settle; see the results below. One early figure: about -1.4"/s natural drift near M27 with the polar axis roughly 9 degrees out. |
| 3 | Does the quality pass beat the live stack and a plain stack? | `./compare.py` on the same 200 to 300 raw frames stacked three ways: star width, roundness, background noise, faint detail. | Partly: on 200 frames of M27, star width went from 8.4 to 6.9 px and roundness from 0.67 to 0.92 against the first-night stacker. |
| 4 | Does `--exposure auto` pick the exposure that gathers most usable light? | Run the same target at 1, 2, 3 and 4 s; compare accepted integration time and star shape with what auto chose. | It chose 1 s twice, on roundness. Whether 2 s would have given a better picture despite the stretch is untested. |
| 5 | Do four worker processes give the expected speed-up? | `./restack.py SESSION --profile` on 200 to 500 frames, with `--workers 1` and `--workers 4`. | 200 frames: 23.5 minutes before the rewrite, 3.9 minutes with four workers. |
| 6 | Does the polar measurement repeat? | `./polaralign.py --repeat 5` with the bolts left alone. It prints each answer and their scatter. | Run 1-2 November 2026: five checks with the bolts alone scattered 0.06° (1 November); `--repeat 3` on 2 November gave 0.06-0.11°. Five rounds on 6 October gave 5.2°, 1.1°, 0.4°, 0.6°, 0.2°, but the bolts were turned between them. |
| 7 | How quickly is a turn of the focuser heard on the USB 3 lead? | Dropped on 31 October 2026: its one-off command was taken out. `./focus.py` still prints `feedback_s` on each line. | Never run. |
| 8 | How long is the shutter really open? | `./camera_test.py --timing` (cap on, any time), then `./camera_test.py --trail` on a field of bright stars away from the pole. | Run 13 October. Each second asked for added 0.63 s; a 10 s frame's trails showed the shutter open 6.4 s. It changes with the driver's Speed control (1.25, 0.86 and 0.63 s at Speed 0, 1 and 2). `camera.py` now asks for more by the measured share, and a 10 s frame's trails then showed 9.6 s. |
| 9 | Does the sky's drift answer the Dec motor in proportion? | Dropped on 31 October 2026: its one-off command was taken out. | Never run. The three readings of 5 October (below) fit no one explanation. |
| 10 | Is one pointing correction for each side of the meridian enough? | `./mount.py pointing`: plate solves at -4, -3, -2, -1, +1, +2, +3 and +4 hours. | Yes, 17 October 2026: seven plate solves at Dec +40°, four east and three west (the house hides the rest of the west), each within 0.25° of its side's average, twice: before and after home was marked. On 6 October the east side was 5.8° out in Dec and the west 0.2°, from one place each. |
| 11 | Does a stalled mount get caught, with no false alarms on a working one? | Run `./horizon.py --trace` and a `goto --solve` on a working mount and see that neither stops; the verdict of each comparison is in the survey's log. | One real record, by day, and it showed a fault: see 7 October 2026 below. By day on a working mount, 17 October 2026: the skyline survey's 109 looks, each checked, and none stopped it. By night, not yet run. |
| 12 | How true is a panorama's skyline? | Tie a panorama to the compass with two marks (`./panorama.py`), then `./horizon.py --trace` to check it at the bearings where it bends. | Not yet run. |
| 13 | Does the daytime search find Polaris once the axis is close? | `./polaris.py find` on a clear afternoon after a night alignment, the tripod not moved. It looks within 1.6° by itself. | Not yet run. Two searches on 6 October, with the axis several degrees out, found nothing. |
| 14 | Does a whole night work on Windows? | Mount and camera together: GoTo with centring, focus, a run. | Not yet run. |
| 15 | Does `findhome` find the home position, and does marking it hold? | After polar alignment: `./mount.py findhome`, `./mount.py truehome`, mark, restart on the marks, `./mount.py findhome` again. The second should read under 0.1°. | Yes, 17 October 2026. Switched on at home set by eye, `findhome` (Dec +40°, hours -3, -2, -1.5, -1, +0.5, +1, +1.5) found it 10.66° out on the RA axis and 5.12° on the Dec axis, the seven places 0.02° from the fit; `truehome` drove there (after a 10° limit on how far out home may be was taken out: home is where it is), both joints were marked with tape, the handset restarted on the marks, and `findhome` again found home 0.19° and 0.05° out, the places 0.07° from the fit. A little over the 0.1° aim on the RA axis. |
| 16 | Does the handset take its clock from the computer? | `./mount.py settime` with the handset at its main menu, then read its date on its own screen. | Yes, once: 7 October 2026, at the main menu, it read back the computer's time to the second and its sidereal clock came to 0.01° from true. The date on its own screen was not looked at. |
| 17 | Can it predict what a turn of a bolt does? | During polar alignment: measure; turn the left azimuth bolt in exactly half a turn; measure again saying so (`--turned 0.5 0`, or the screen); then another half turn the same way and measure again. | Partly, 17 October 2026, not in exact half turns: a quarter turn moved the axis about 0.2° east (the program learnt 0.72° a turn from it), and the next adjustment, told nothing, moved it 2.9°, about 1.7° a turn if it was the advised one and three quarters. The learnt figure was too small: the advice in turns is not yet to be believed. |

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
  the first ([job 26](agents/owner-jobs.md)).
- ❌ **A Moon video on the 183M** cannot run while the keeper holds the camera
  (job 34). `./ty moon`'s centring also lost the disc.
- ⚠️ **Garbled motor board answers**, three in the evening, one of which erased
  home and the Dec direction. Fixed in code, not yet seen working on a real
  fault; the cause is not settled (job 40).
- ⚠️ **Focus during a run** triggered once and cloud ended it, so it is unproven
  (job 36).

### Free noise-reduction tools, 23 November 2026

✅ **GraXpert 3.0.2 chosen for pictures.** On ten held-out stacks of NGC 2174 and IC 405 at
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
| USB link negotiated at the wrong speed | No: 480 Mbps, the USB 2 maximum (`./doctor.py` now reports it). |
| Readout speed left at its slowest | No: the driver's Speed control is already at 2, the top of its 0-2 range. |
| A frame-rate cap left on | No: FPS Limit is 0, which means none. |
| Sharing the USB bus | The camera, both webcams and the mount lead share the laptop's one USB 2 bus. The external webcam only runs while the mount moves. |
| Sending four times the pixels needed | **Yes, this is it.** See the table below. |
| Trigger and packaging overhead | Driver-sequenced "fast" exposures and native (non-FITS) transfer both timed out on this driver. |

`./camera_test.py --throughput`, 4 October 2026, 1 s exposures, cap on:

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
| 1 | Camera timing | `./camera_test.py --timing` | 3 minutes | Nothing: the cap can be on. Do it at dusk. |
| 2 | Focus on the USB 3 lead | `./focus.py --field` | 10 minutes | A rich field. Turn through focus and back until "Focus good". |
| 3 | Polar repeatability | `./mount.py goto NAME --solve` on a star east of south, then `./polaralign.py --step 12 --repeat 5` | 10 minutes | The bolts left alone throughout. |
| 3a | What a turn of the azimuth bolts does (experiment 17) | Two half turns of one bolt, the same way, a measurement after each: `./polaralign.py --step 12 --turned 0.5 0` | 6 minutes | The bolts centred before the first measurement. |
| 4 | Real exposure from star trails | `./camera_test.py --trail` | 1 minute | Where step 3 left it: bright stars, away from the pole. |
| 5 | The true home, measured | `./mount.py findhome --dry-run`, then `./mount.py findhome` | 3 minutes (161-183 s on 19 November) | Someone watching: the tube swings over the pole once. Read each place's own miss, not only the rms, and look at the frame of any place it left out. |
| 6 | Go there and mark it | `./mount.py truehome --dry-run`; if the readings are sane, `./mount.py truehome`; mark both joints | 5 minutes | A marker. |
| 7 | Restart on the marks | Switch off and on with the marks lined up, ENTER through the handset's screens, `./mount.py settime` | 3 minutes | |
| 8 | The true home, checked | `./mount.py findhome --check` (four places), or `findhome` in full | 2 minutes, or 3 | It should read within a tenth or two of a degree. |
| 9 | Pointing each side, with home right | `./mount.py pointing` | 15 minutes | |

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
| Polaris lay outside the area searched, because the home the search starts from was degrees off the polar axis | `./mount.py findhome` on a clear night says how far home is from the axis. With home marked, a daytime search starts within a fraction of a degree. |
| The focus was out, so the star was spread too thin to stand out of a bright sky | Focus on stars the night before, leave the focuser alone, and search the next day. Or `./focus.py --scene` on something a kilometre off. |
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

There are no automated tests: what works is what has been seen to work, on
the real rig or in the demo against the simulated one.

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
router (192.168.1.x, found by `./newhardware.py --probe wifi`), not its own
network: an EQ3 board, firmware 1.07, 4,576,000 counts per turn.
`./mount.py directions` tipped the saddle 5° and back; seen from behind,
facing north, it turned anticlockwise (west), recorded. A GoTo to Capella
(altitude 69°, hour angle -2 h, east) left the counterweight bar to the west
and the saddle to the east, the right side; `./mount.py home` brought it back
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

Written but not yet tried where they are meant for: `./doctor.py --report`
asks the handset two things it has not been asked before, its firmware
version and the mount's model. Both are in Sky-Watcher's published protocol
and both only read, but they are tested against the simulated handset alone.
`try-demo.cmd` and `install.ps1 -Demo` have not been run on a real Windows
machine; `./install.sh --demo` and `./tour.py` have been, on Ubuntu.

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
pattern (`./camera_test.py --throughput` shows it).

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

Two hours of blue sky and then cloud and rain, with the mount set down on
the marks made on the ground the night before, home set by eye, and the
focuser not touched since the stars.

- **`mount.py nudge`** was written that morning because there was no small
  move among the checked commands. Its first run on the real mount tipped
  the tube 5° and brought it back; the person beside it saw it turn.
- **`mount.py settime`** was run once with the handset at its main menu. The
  handset took the date, time and position, read the time back to the
  second, and its sidereal clock then stood 0.01° from the true one.
- **A third daytime search for Polaris**: 246 looks in 40 minutes, about
  seven seconds each, under clear sky (blue over red about 2.4, exposures of
  13 ms), out to nearly 3° from the home position, ended by cloud over the
  pole. No star. Twenty-one points crossed the threshold, and every one was
  one of three blemishes that sit at the same place in the frame wherever
  the tube points (near pixels 2704, 545; 2675, 1408; and 1930, 1810 of the
  half-size picture); each was thrown out, either for not being there twice
  or because it did not move when the tube was tipped. That was the first
  use of the tipping on the real mount, and it rejected what it should.
  Nothing else in any frame stood out more than 9, and nothing was narrower
  than 24 pixels, where a focused star would be about 5. So either Polaris
  lay outside 3° of where the tube pointed at home, or the focus is out; the
  frames cannot say which. The search spends about a quarter of its looks
  re-testing those three blemishes, which it could learn to leave alone.
### 2 November 2026

- **`horizon.py --trace --daylight` from ralphie-side, 2 November 2026,
  08:39-08:50**, with the Sun just risen in the east-south-east: 38 looks
  over 12 bearings, every one read as sky. After the first, metered high in
  the north, nearly every frame was burnt out (297% of the high sky, the
  ceiling), and burnt out scored as bright, smooth sky; the pictures in
  `horizon/ralphie-side/looks/` show flat glare with nothing to read. The
  skyline it kept was set aside unused
  (`cache/horizon-ralphie-side.not-used-20261102.json`), so the planner still
  has no skyline for this spot. Since then a mostly burnt-out frame is
  "burnt", never sky; each look starts at the high sky's exposure and one
  that burns out is metered again where it points, its brightness compared
  with the high sky's for the same time; one still burnt out at the shortest
  exposure is left out as glare. The rule since: what a survey cannot read
  is never open sky. A bearing it could not measure goes into the skyline
  blocked and marked unmeasured, not filled from its neighbours; a dark
  night look with no stars is tried again 4 times longer, then counted as
  unknown, not cloud; every bearing with an unread look is looked at again
  once the rest is done (cloud drifts, the Sun moves on, a wall stays); and
  a survey with more than a quarter of its looks still unread keeps
  nothing. A survey that fails its last check (back at the first bearing it
  reads differently: the mount slipped or the light changed) or reads too
  little is set aside as `cache/horizon-SPOT.not-used-TIME.json` to look
  into, never in place of the skyline in use. By day the high sky is looked
  at again every 5 minutes, where it was first, since it brightens as the
  Sun climbs. Every skyline point now says what measured it: the telescope,
  an earlier skyline moved by the looks nearby, a corner put between two
  looks, or nothing; a bearing the telescope could not look at keeps an
  earlier skyline's height, marked not rechecked, and with none is blocked.
  How a top in the frame is read was checked with the camera turned to
  eight angles: the right side every time, within 0.15 of a frame (a tenth
  of a degree). The re-referencing by day is not covered by a test (it
  needs the mount); none of this has yet run on the real mount.
- **`horizon.py --trace --daylight`** made three looks, all at bearing 0°,
  72° to 75° up, all read as open sky under cloud, before rain stopped it.
  No skyline was kept.
- **`horizon.py --trace --daylight` from ralphie-side, 2 November 2026,
  15:59-16:32**, the Sun low in the south-west: 102 looks over 24 bearings,
  none burnt out or unread, and the fixes above all worked: no glare read as
  sky, the high sky re-referenced as it dimmed. It kept nothing: its last
  check, back at due north 72° up, read sky (76% of the high sky) where the
  first look had read blocked (17%), and the survey was set aside
  (`cache/horizon-ralphie-side.not-used-20261102-163232.json`). The light
  alone does not explain it: 75° up beside it read the same both times
  relative to the high sky, and 7.5° found a top at 75°. Due north is on the
  meridian, where the mount may come over either side of the pole, and its
  pointing differs between the sides by degrees; which side it took each
  time was not recorded. Since then every look records the mount's axes and
  which side the tube came over, the last check is made at a bearing at
  least 30° off the meridian, and its warning says when the tube changed
  sides. Two bearings, 97.5° and 172.5°, read open to 20° between tops near
  40°; the pictures are plain blurs (by day the garden is far out of focus),
  so a gap and a lit wall look alike. Such a lone opening is now kept in
  doubt with a warning to look that way. A survey cut short now carries on
  the same day from what it had measured. Then the person outside looked:
  the house is due north (the first look, blocked, was right), north-north-east
  and south-south-west are open but not low, and neither due east nor due
  south is open low down. So both lone openings were lit walls read as sky:
  such an opening is now put at the lower of its neighbours' tops, not just
  doubted. The survey was then kept on that word (`./horizon.py --use-aside
  ... --checked "..."`): ralphie-side's first skyline, the house to 75° from
  north to 7.5° and 72-75° at 300-330°, 36-45° from east to south-south-west,
  open from 30-36° in the west-south-west and west. Side-of-pole recording
  not yet run on the real mount.
- **Mount clearance past 6 h, 2 November 2026, about 17:15**, with the
  person beside the mount: `./mount.py point --clearance-test` to 6.0, 6.5,
  7.0 and 7.5 h from the meridian on each side at Dec +40° (32° down to 21°
  up). The camera, its lead and the counterweights stayed clear of the legs
  at every step (the counterweights 22 cm away at the closest, the camera
  level and well clear at 7.5 h), and the way back home was clear. The
  hour-angle limit, 5.75 h before,
  is now 7.5 h.
- **Mount clearance across the range, 17 November 2026, about 21:55**,
  indoors, through the Wi-Fi adapter, with the person beside the mount
  ([the record](nights/2026-11-17/clearance.md)): with the tube moved a few
  centimetres up its rings, straight up, 20° up in the south, east and west,
  Dec +40° at 1.5 h either side (where the tube caught the north leg on 12
  November) and 7.4 h either side, each followed by `home`, all clear of the
  legs and the RA motor, and the link held throughout. Before the tube was
  moved, straight up put the mirror end on a leg and low south put the
  camera on the RA motor.
- **The NEMA 17 focuser on the sky, 18 November 2026, 20:46-20:51 UT**
  ([the record](nights/2026-11-18/focuser.md)): with the 183M, the wheel and
  the corrector on the drawtube, through thin cloud on one bright star near
  Mirfak. Motor moves measured on the star's ring (470, 303, 82, 29, then
  50 px past focus) took it about 0.4 turn outward, lifting the train; the
  walk-in then went from HFR 10.89 to its best 1.71 and ended at 1.67 after
  its move back out, which lifted the drawtube. The far-focus search
  (`--find`) was confused that night by the star leaving the frame and is
  fixed since, untried on the sky; the gear slack and sweep step are still
  to measure.
- **The two low gaps, 16:47-16:53**, from the person's phone photos and
  sky-map screenshots. The **south-west gap**, at bearings 210-228°, is open
  to about 20° (±5°, from a phone photo), where the kept skyline says 54°,
  because the survey avoided the low Sun there. The planner is too cautious
  at those bearings until a morning survey measures them. The **north-east
  gap**, at 40-55° low above the shed, is mostly beyond the mount's
  hour-angle limit: 7.5 h reaches bearing 49° only at about 21° up.
- **The Moon time-lapse, morning, not explained.** Picture 1 at 05:22 was a
  blur; picture 2 at 06:02 was dimmer by about 80 times, with the Moon off
  the frame. The notes said something was in the way at bearings 147-165°,
  48-51° up. The kept skyline puts 36-45° there, so it does **not** explain
  this. Cause unknown.
- **Disk full at 06:12.** An 11.9 GB Moon `.ser` file filled the disk and
  stopped time-lapse pictures 3 to 5. It was moved to `/mnt/storage` with a
  link back, leaving 15 GB free. `storage.py` came from it: it tidies before
  each step, and `schedule.py show` warns when space is short.
- **Dark frames, 15:51:** the 16 s darks at gain 1500 were taken in
  daylight and the first frame read 4094 of 4095: daylight gets past the
  cap on the tube through the open mirror cell. Only 1 s and 4 s darks at
  gain 1500 exist, and the M31 and M33 patrols shoot 16 s
  ([calibration](calibration.md#dark-frames-2-november-2026)).
- **Polar alignment:** `--repeat 3` gave scatter of 0.06-0.11°; the
  tripod moves and the stickered baseline are in
  [calibration](calibration.md#polar-alignment-2-november-2026).
- **A stuck camera, 15:56:** a dark run stopped by killing only its wrapper
  left `calibrate.py` holding the camera; the camera's own lock and a clean
  close came from it ([camera-fault.md](camera-fault.md#the-afternoon-of-2-november-2026)).
- **Guide camera:** the GPCAM MT9M034M opened only through
  libaltaircamlegacy 1.24, by `./guidecam.py`, giving frames of 17, 151 and
  255 at 1, 10 and 100 ms. No guiding then: the guide scope had not
  come (it came on 6 November; see that day below).
- **YouTube** went on air at 23:05 on 1 November with its title set
  automatically.

### 8 November 2026: guide scope focus and calibration tries

Gaps in the cloud ([the record](nights/2026-11-08/guide-focus.md)). Polar
axis 7.9° from the pole, brought to 1.7°. Guide scope focused on stars for
the first time with `./guidecam.py focus` (new that evening), to about 3.1
to 3.5 px HFD binned through haze; the guide camera needs gain 400 % (at
100 % stars were SNR 7 to 18). Calibration: the west leg passed twice
(0.48 and 0.67 px/s, about 0.42 expected), then the star was lost, once
to a crowded field (the Double Cluster) and once to haze; not proven.

### 24 November 2026: the 183M's cooler and its 12 V going in

Indoors ([the record](nights/2026-11-24/cooler-runaway-test.md)). Not reproduced: with the set point 3 °C below a 22 °C room, the 12 V going out and back in mid-cooling, and the cooler started with no 12 V and then the 12 V in, each gave a 2 °C overshoot and control again, no runaway. So the 19 November runaway needs more than the 12 V going in with the cooler on; which of that night's other conditions matters is unknown.

### 24 November 2026: the SV241's USB ports switched from the laptop

Indoors, the cooler off. Proven: each USB port's power switches from the laptop with `uhubctl -e` on each half (`docs/usb-hub.md`); the guide camera (port 1) and the 183M (port 3, with its own hub and the focuser's Nano) each dropped off and came back as new devices, the 183M at 5 Gb/s with a normal frame after, the focuser answering with its kept position unchanged. `./camera_test.py --power-cycle` does the 183M's port. Two faults found and fixed on the way: `usbpower.py` picked the guide camera (same vendor) as "the camera", and without `-e` only the USB 2 half was switched. Not proven: a power cycle with the cooler running, so `power_cycle_on_jam` stays off; the 12 V outputs cannot be switched. The same afternoon the focuser ran from one of the SV241's 12 V outputs on the owner's homemade lead (`./focuser.py test`: out a quarter turn and back, seen to turn).

### 24 November 2026: the 183M's video through the keeper at -5 °C

Indoors, cap on, the camera through the SV241 on the owner's shorter lead. Proven: with the keeper holding the sensor at -5 °C (it read -4.2 to -4.7 °C), three 2,400-frame videos (512 x 512, 10 ms, gain 100) came through the keeper at 87.3, 85.6 and 85.0 frames a second, none dropped, each started by itself as the one before ended (the first runs of `./ty bg --after`), and the keeper then warmed the sensor slowly. With the earlier tries (22 to 23 November: the keeper streaming frames one at a time; the longer lead found to be what stalled long videos), the mono Moon video works under the keeper. Not proven: `./ty moon`'s centring, which lost the Moon on 22 November on its test moves in Dec, the drive that is faulty (job 2).

### 24 November 2026: is -5 °C enough for the 183M?

Indoors, cap on, gain 1500, six 120 s darks against 1 s at each temperature (`./darktest.py`, kept in `cache/darktest/`). First run, +5 to -5 °C: the noise was 7.34 ADU at +5 °C and 6.29 ADU at 0, -1.9 and -5.1 °C, so it had stopped falling by 0 °C. Second run, `--colder`, which allows -10 °C for that run only, with clipped means:

| Sensor | Dark signal | Noise | Hot pixels (>200 ADU) |
|---|---|---|---|
| -5.0 °C | 0.020 ADU/s | 6.71 ADU | 1,613 |
| -7.0 °C | 0.031 ADU/s | 6.66 ADU | 1,387 |
| -9.9 °C | 0.030 ADU/s | 6.60 ADU | 1,051 |

Proven: going from -5 to -10 °C lowers a 120 s dark's noise by 1.6% and leaves the dark signal (about 3 ADU in 120 s) within its own scatter. The hot pixels fall by a third, but the matched darks take them out anyway. Gary's -5 °C stands. The cooler held -10 °C at 46% of its power in a warm room, with no fault. Each run ended with the slow warm-up, and the second held the sensor cold for its 4 hours first.

### 24 November 2026: the guide camera through the SV241 hub

Indoors, no sky ([the record](nights/2026-11-23/guide-camera-driver.md)). Proven: through the hub, the guider's binned 640 x 480 mode and a full-resolution 512 x 960 window each kept 149 of 150 2 s frames over 5 minutes, with no USB error. Full-width frames still fail in every mode tried, and delivery falls off from 544 pixels wide. Not proven: that a window guides better than binned, or that any driver could fix full width.

### 6 November 2026: the guide camera

Indoors, no sky ([the record](nights/2026-11-06/guide-camera.md)). Proven: the GPCAM's ST4 lead moves the mount north, south, east and west, about 7.1"/s (`./guidecam.py pulse`). Failed: the guide camera and the filter wheel together on the unpowered Trust hub; and, with the wheel unplugged, a steady supply of frames: gaps of about 3 s even at 0.1 s and no 2 s frame at all, in video and in software trigger mode (`./guidecam.py probe`). Later that evening: raising `usbfs_memory_mb` to 200 MB and raw mode changed nothing, and the library reported no errors; 2 x 2 binned (640 x 480) at USB speed 0 it sent 149 of 150 2 s frames in 5 minutes, no gap over 2.08 s (`./guidecam.py probe --size 1 --speed 0`). Built, not proven: the guider's first three stages (`./guidecam.py star`, `calibrate`, `guide`), dry runs only. Overnight the guide camera sent 14,399 of 14,400 2 s frames in 8 hours, no gap over 2.08 s, no library error. That night the 183M's 120 s and 300 s darks at -5 °C: dark current at most about 0.002 ADU/s, about 0.3 % of the R sky in the M33 frames, so colder gains nothing for LRGB and at most a few per cent for narrowband ([record](nights/2026-11-06/darks-183m.md)).

### 4 November 2026: the 183M mono rig

First night of the Hypercam 183M PRO TEC, the SX filter wheel and the 0.9x corrector on the 150P ([the record](nights/2026-11-04/183m-first-night.md)). Proven: every frame arrives at every readout speed; the cooler holds 0 °C within 0.4 °C on 13% of its power; the wheel confirms all seven slots; focus reached by hand (HFR 2.0) after the 20 mm tube mod; plate solving at 1.46"/px (675 mm) in 0.2-0.3 s; a three-point polar check in 60 s. Not proven: the motor focuser with this train (it could not move it), the cooler's warm-up after a reopen, imaging runs, calibration and the corners.

### 3 November 2026

- **`horizon.py --trace --daylight` from ralphie-side, 3 November 2026,
  08:45-09:42** ([the record](nights/2026-11-02/skyline-survey.md)): 184
  looks; due south read blocked to 75° in frames 1-5% as bright as the high
  sky, and it replaced the skyline checked by eye the day before. The
  mount's axes show the 180° looks aimed about 30° from the 187.5° ones on
  the same side of the pole: each look's pointing correction (+15.6° and
  -14.3° in Dec, home not set since 20 October) is chosen by the target's
  side of the meridian, not by the side the tube came over. The checked
  skyline is back; a survey can no longer raise one checked by eye, a
  jammed camera is reopened, and the stream stays off air for a survey.
  Every corrected slew (GoTo and the survey) now reads the axes after it
  and, if the tube came over the other side, goes again with that side's
  correction; by day a look whose correction was never plate-solved on its
  side (over 2°), or whose side changed twice, is not made; a bearing
  blocked to the top of the survey is warned about; a replaced skyline is
  kept as `horizon-SPOT.replaced-TIME.json`. Tested in the simulator; not
  yet run on the real mount.

### By day, 7 October 2026 (continued)

- **The movement check's first real record** came from those looks, and it
  was nearly wrong. Going by "stars", it found 60 specks in each of two
  bright frames 3° apart, and 47% of them were in the same place: the
  sensor's and the optics' own marks, not the sky's. At 60% it would have
  called a working mount stuck. So by day the check no longer goes by stars
  at all, and what it makes of the detail is recorded
  (`cache/moved_log.jsonl`, `cache/moved/`) and never stops anything, until
  real frames have shown how to tell dust shadows from a view that has not
  changed. By night it is as it was, and still untried.
- **A lead was knocked out during a move home.** The command died with a
  traceback. It is now a refusal, `MOUNT_NOT_CONNECTED`, that says nothing
  more can be sent, a stop included, and to switch the mount off at the
  mount if a motor is still turning.

### 3 November 2026

- **`horizon.py --trace --daylight` from ralphie-side, 3 November 2026,
  08:45-09:42** ([the record](nights/2026-11-02/skyline-survey.md)): 184
  looks; due south read blocked to 75° in frames 1-5% as bright as the high
  sky, and it replaced the skyline checked by eye the day before. The
  mount's axes show the 180° looks aimed about 30° from the 187.5° ones on
  the same side of the pole: each look's pointing correction (+15.6° and
  -14.3° in Dec, home not set since 20 October) is chosen by the target's
  side of the meridian, not by the side the tube came over. The checked
  skyline is back; a survey can no longer raise one checked by eye, a
  jammed camera is reopened, and the stream stays off air for a survey.
  Every corrected slew (GoTo and the survey) now reads the axes after it
  and, if the tube came over the other side, goes again with that side's
  correction; by day a look whose correction was never plate-solved on its
  side (over 2°), or whose side changed twice, is not made; a bearing
  blocked to the top of the survey is warned about; a replaced skyline is
  kept as `horizon-SPOT.replaced-TIME.json`. Tested in the simulator; not
  yet run on the real mount.

### Night of 13 October 2026

**The polar measurement was wrong, and why.** `polaralign.py` turns the RA
axis to three places and fits the circle the three plate solves lie on. It
took it that only the RA axis turned. The handset does not keep to that: a
GoTo to the Dec it has just reported moved the Dec axis 0.10° with the tube
west of the mount and 0.15° east, about the size of precession since 2000.
The fit is touchy (0.01° on one picture's Dec moves the answer a third of a
degree), so the same axis read 1.2° west and 0.5° low from the east side and
4.8° east and 0.2° high from the west, each repeating to 0.03°. With the Dec
axis's own movement taken out of each picture, the four measurements gave
2.2° to 2.6° east and 2.7° to 3.0° high: one axis, about 3° from the pole.
A drift test that uses none of this (the mount tracking, four plate solves
over six and a half minutes) had said 3.2°.

So every polar figure before this night was out by degrees: the 0.2° of
6 October, and the drift then and on 3 October that the figure could not
explain. `polaralign.py` now reads the Dec axis at each picture and takes its
movement out. With that, six rounds of bolt turning went from 3.3° to 0.1°,
and the picture's drift across the sensor fell from 0.30 pixels a second to
0.07.

What is not done: nothing checks one side of the mount against the other by
itself, and nothing says why the handset moves the Dec axis.

**Longer frames.** With the axis at 0.1°, three frames at each length on M31:
stars 2.8 pixels wide at 2 s, 3.4 at 4 s, 3.7 at 8 s, 4.0 at 12 s and 4.2 at
16 s, as round at 16 s as at 2 s. `shoot.py --exposure auto` still tries
only 1 to 4 seconds and judges widening against the shortest, so it picked
3 s; the run was given 12 s and then 16 s by hand.

**The camera's short exposures** are measured and corrected: row 8 above.

**The mount's altitude bolts**, standing south of it and facing north: the
rear one going in lowers the axis, about 2.2° a turn once it is pushing; the
front one raises it. On this mount the rear bolt stuck part way, after which
the axis was lowered on the bolt and raised by hand.

**A motor on the focuser** (`focuser.py`) found focus from far out by
stepping inward and stopping at the smallest stars, 15 pixels to 2.2. It
would not drive outward reliably and has well over a quarter turn of slack.

**A satellite** crossed the first frame of a run; by hand it was matched to
ONEWEB-0331 (`docs/satellites.md`).

Two warnings were added to `mount.py`: a target behind something noted in
`[horizon]`, and a target within 20 minutes of the meridian, where the
handset chose the other side of the mount from the one predicted.

### Night of 17 October 2026

Clear all night. The setup was run through the Claude Code skills for the
first time (`nightly-setup`, `focus`, `polar-align`): see
`docs/skills-and-agents.md`, "First use".

**The skyline**, by day before dark: the telescope's own survey, 100 looks
over 28 bearings in 34 minutes, one look checked by eye (the hedge at
120°, 39° up, "blocked"). The house closes the west to more than 75°, the
hedge the east and south-east to 39-48°, the low gap is south-south-west
(22° at 195°). The trace kept the skyline and then failed printing its
summary; fixed.

**Focus** held from the night before: HFR 1.86 at the start, better than
the usual 2.38. The motor run went ahead anyway (it had no "measure first"
then), was stopped part way, and left the focuser at HFR 3.52; a full run
took it to 2.14 (+128 half-steps from where it started). `focus.py --check`
and a run that leaves good focus alone came from this.

**Polar alignment**, the tripod not moved since 13 October: 1.0° (1.5°
west, 0.5° low) where it had been 0.1°. Three adjustments of the azimuth
bolts: 0.9°, 0.9° (overshot to the east), 0.4°, 0.5°; the altitude left
0.4° low. Measured from Deneb, as from Vega the second and third pictures
were behind the house.

**Home** was 10.66° out on the RA axis and 5.12° on the Dec axis, set by
eye: the reason the first GoTo of a night misses by about 10°. Marked, and
measured again on the marks: 0.19° and 0.05° (rows 10 and 15 above).

**House lights**, 18 October, at ralphie-side, during the M31 patrol
([the record](nights/2026-10-18/tests.md); `./lighttest.py SESSION --on
HH:MM:SS --off HH:MM:SS` measures it now): the kitchen light raised the sky
7.5%, 18 times the frames' own scatter, with the stars unchanged, and the
cloud check did not catch it; the upstairs bathroom and the utility room
lights made no measurable change.

**Tabby's star**, first night: G 11.655 ± 0.019 over ten batches of ten 4 s
frames; the stack, to G 16.1, is now its reference. Two frames were
rejected for a kitchen light.

**Dithering's cost**: 80 frames of 16 s on M31 dithered every 10 frames
took 57 minutes, where a frame alone takes about 20 s: each dither was a
plate-solved GoTo with a 30 s wait after each slew, 1 to 3 minutes for a
move of an arcminute. A dither is now one GoTo without solving, and the
wait after a slew 10 s. The undithered run of the same field follows, for
the noise-floor comparison.

**The camera hung** during the patrol: on M31-P3 after 11 frames and on
P7 after 4 the 16 s frames stopped arriving ("timed out waiting for the
image") while the short plate-solving frames went on working; P1 got none.
The camera never left USB (the kernel log has no disconnect); the driver,
restarted by `camera.py` once a frame times out, came back by P4. Not
understood: the open "camera hang".

**Stripes**: broad horizontal bands, magenta and green, showed hard in P4's
picture. `camera_test.py --banding` (new) scored them at the fan on and off
and the black level at 0 and 50: 4.1 to 5.5 where 1 is none, no setting
better than the driver's own (fan on, offset 0). Scored on the saved
frames, every run tonight is the same, 4 to 6: the stripes were there all
night, and only show in a sparse field's hard stretch. They survive
stacking, so part is fixed in the sensor: dark frames should take that out
(taken at dawn), and dithering spread the rest (the dithered and plain M31
runs of tonight are the test). The fan and black level are now set from
config.toml every time the camera opens.


**The stripes are row read noise, new in every frame** (`camera_test.py
--stripes`): alike from one frame to the next 0.01 to 0.13, 2.1 to 2.4 ADU
in one frame and a third of that averaged over twelve. Dark frames will not
take them out; more sky signal a frame beats them down. A gain sweep on M33
(`--gain-sweep --gains 900 1500 --exposures 16 32`), stripes against the
sky's grain, 1 being none: gain 900 at 16 s 6.2, 1500 at 16 s 4.8, 900 at
32 s 5.3, 1500 at 32 s 3.2, stars a little less round at 32 s (0.82 against
0.91). A lower gain made them worse, as this sensor's read noise rises
there; a longer frame made them weaker. M33's patrol now takes 32 s frames.

**The camera, later**: the stripes measure 2.0 to 2.4 ADU a frame tonight
against 1.4 to 1.6 on every earlier night (4 to 16 October). Corrected
19 October from the kernel log, which keeps each connection's port and
speed: on 3 and 4 October the camera was linked at USB 2 (480 Mb/s, port
1-5) on the lead it came with, and from 6 October at USB 3 (5000 Mb/s) on a
new 3 m USB 3 lead, on ports 2-4 (13 and 17 October), 2-5 (15 and 18
October) and 2-1 (18 October, indoors). The stripes were 1.4 to 1.6 on
the USB 2 night and the USB 3 nights alike, and 13 and 17 October used the
same port: neither the link speed nor the port made the difference. The
other port (2-5) gave 2.2 on the cold night. The readout speed gave 4.9, 3.6 and 5.6 at Speed 0, 1
and 2, one frame each. `camera_test.py --timing` now finds each second asked
adds 0.48 s, where on 13 October at the same Speed 2 it was 0.63. Through
Altair's own library (SDK 60.31589, no INDI) short exposures arrived (0.1
and 0.5 s) and a 2 s one did not, as under INDI all night: the camera, not
the driver. The last frames' stars were 18 pixels wide, not 5, and the
night the coldest yet (about -1°C, dew margin under 1°). Firmware 1.4.1 of
2017. Not yet known whether cold, damp or a fault.

**Dithering, measured** (the noise-floor question, P0): two M31 runs of 80
frames of 16 s, one dithered every 10 frames and one not, taken one after the
other (not the same frames stacked two ways); restack kept 68 of each. The
5-sigma estimate said 17.50 dithered against 17.27, and on the night that was
written up as dithering going 0.23 mag deeper. Planted stars (`depth.py
--plant`, 10 trials of 400, scatter by redrawing the planted stars) do not
bear it out: half found at G 17.38 ± 0.02 dithered and 17.36 ± 0.02 not, in
the open sky 17.40 ± 0.04 against 17.38 ± 0.03. No difference this test can
see. Stars 6.3" in both, sky 19.0 against 19.2 mag per square arcsecond.
Not yet tried: darks and flats, which this test lacked, and longer stacks,
where a fixed pattern would matter more than in 18 minutes.

**Warm, the camera works** (18 October, indoors, cap on): every
16 and 32 s frame arrived, stripes 1.0 to 1.3 on `camera_test.py
--gain-sweep`'s scale (1 is none), and `--timing` gave 0.63 s per second
asked, as on 13 October (0.48 in the cold). The kernel log of the night
holds no USB error, reset or disconnect. So the fault follows the cold or
the damp (dew margin under 1°, and the fan draws outside air through the
body), not the lead, the port or the software. The camera reports no
temperature of its own. Next: the same capped test outdoors on a cold dry
evening, every ten minutes, beside the temperature and dew point, to find
which one it follows.

Not the motor focuser: its lead (the CH341 serial adapter) left USB at
19:52 by the kernel log, and every frame scored for stripes that night was
taken after it. To rule out coupling on other nights, the same capped
stripes test three ways, 20 frames each, same port and lead: focuser
unplugged, plugged in and idle, and moving.

**A second spot, 18 October.** Louie side, where every night so far was
set up, was chosen for its view of Polaris, and is beside the oil boiler's
flue; on 17 October, the coldest night, the heating ran much of the night.
Warm damp exhaust near the camera fits the fault (long frames failing,
stripes, the timing shifted) as well as the cold does, and the camera
worked indoors next morning. The next nights are set up at Ralphie side,
across the garden, away from the flue and without Polaris, which polar
alignment by plate solving does not need. Each spot keeps its own skyline
and blocked directions (`./ty spot`); Ralphie side's skyline is surveyed
by daylight before its first night. If the camera behaves there on a night
as cold, the flue is the likelier cause.

**Camera stalls, warm camera, 1 m lead**, 21 October 2026 ([the record](nights/2026-10-21/camera-stalls.md)): 1 s frames stopped arriving within a minute or two on a 1 m USB 3 lead at 5000 Mbps with the camera warm, with no USB disconnect; single frames mostly came in their normal time, or in about 43 s.

**Motor focus, walk-in only**, 21 to 22 October 2026 ([the record](nights/2026-10-21/focuser.md)): the motor still turned inward only with the camera on. Set out by hand, the walk-in reached HFR 2.19 (usual 2.28, sharpest 1.58 on 19 October), and each run ended 24 to 64 half-steps past its best.

**A night lost to the focuser**, 23 October 2026 ([the record](nights/2026-10-23/focus-runaway.md)): with focus set a touch out by the person, Claude ran the `--motor` sweep on guessed sizes, blamed the vanishing stars on cloud, stopped it twice, and left the drawtube about an inch from the Sharpie line. Nothing imaged. The sweep is now refused by a hook, and `focus.py` holds every move within 512 half-steps of the start.

**Camera on Windows**, 23 October 2026 ([the record](nights/2026-10-21/windows-camera-test.md)): on the laptop under Windows 11 and WinUSB, 1 s frames arrived 6 of 6, 2 s 0 of 6 and 16 s 0 of 10. That is the same cut-off as on Ubuntu, so the fault is the camera.

**Camera USB 2 against USB 3**, 23 October 2026 ([the record](nights/2026-10-21/camera-stalls.md#usb-2-against-usb-3-on-the-desktop-pc-23-october-0136-to-0151)): on one PC and port, 2 s frames arrived 6 of 6 in USB 2 mode and 0 of 5 in USB 3 mode, on the 3 m and the 1 m lead. The same camera kept long frames at USB 3 until 04:59 on 20 October ([when it started](nights/2026-10-21/camera-stalls.md#when-it-started-0459-on-20-october)). At readout speed 0 it kept 20 of 20 16 s frames at USB 3, where Speed 1 lost 16 s frames and Speed 2 lost 2 s ones ([the speeds](nights/2026-10-21/camera-stalls.md#the-readout-speed-decides-it-23-october-0210-to-0300)).

**Lucky imaging of the Moon**, 24 October 2026 ([the record](lucky-imaging.md#the-first-result-24-october-2026)): `lucky.py` took 300 frames of 20 ms in the camera's video mode at 4.2 frames a second (Speed 0), kept the best 60 and stacked them on 1329 alignment points: no stripes, and rays and small craters much crisper than the deep-sky stack of the same night. `./ty moon` (centring from the picture, the lunar hold, automatic exposure and region, part-by-part frame choice) is tested on made-up frames only.

**Long frames at Speed 2 again, either lead**, 26 October 2026 ([the record](nights/2026-10-26/camera-lead.md)): straight from the laptop's port 2-4 at 5000 Mb/s, cap on, the camera kept 3 of 3 and 8 of 8 16 s frames and 10 of 10 2 s frames at readout speed 2, where both older leads had kept none since 20 October. The old 3 m lead then kept the same 21 of 21 on the same port: the lead was not the cause, and the camera's fault comes and goes. `readout_speed` stays 0.

**Speed 2 after a night outside**, 30 October 2026 ([the record](nights/2026-10-30/camera-speed.md)): at 03:09, after five hours outside at about 11.4 °C, dew point 7.7 °C, 78 % humidity (the forecast for the site), the speed ladder kept 8 of 8 16 s frames at readout speed 2; a mild night, so cold is still untested. Back to `readout_speed = 2` until the fault reappeared, which it did at 10:46 the same morning, indoors and warm: the first 16 s frame lost at speeds 2 and 1 (the test stops a speed at its first loss), 8 of 8 at speed 0. Back to `readout_speed = 0`; cold is not what brings it on. Long frames for guiding the same day: 5 each of 60, 120 and 300 s all arrived at speed 0, and at speed 2 too, about 15 minutes after speed 2 lost a 16 s frame, the camera plugged in throughout; at 14:40 speed 2 kept 8 of 8 16 s frames, so the fault comes and goes, is not about the length of the frame and clears without unplugging. The whole fault in one page: [camera-fault.md](camera-fault.md). **Through a powered USB 3.2 hub**, the same evening: with the 3 m lead from the laptop to the hub the camera dropped off USB within two minutes at speed 0, three times; on two 1 m leads, either way round, speed 0 kept 50 of 50, speed 2 kept 50 of 50, then 720 of 720 16 s frames at speed 2 over 4 h 16 min; but the 3 m lead straight to the laptop kept 720 of 720 too, 22:57 to 03:13, and again 03:13 to 07:29, and once more on 31 October 08:49 to 13:05 with every USB transfer recorded (2,880 speed 2 frames in a row without a loss), so the fault was simply away that night; but on 31 October at 17:28 it came back, and the USB traffic recorded in it showed a 16 s frame sent back after 10.3 s instead of 20.5 s and thrown away as too soon, and that the counts above did not count a frame lost and kept on a second try ([what the recording showed](camera-fault.md#what-the-recording-showed-31-october-2026)); that evening, with light on the sensor, the frames sent too soon held 0.51 (speed 2) and 0.67 (speed 1) of a speed 0 frame's light: the exposures really are cut short ([the light test](camera-fault.md#the-light-test-31-october-2026-evening)); timed against a clock with flashes from the laptop's screen, a 12 s exposure gathered light for 15.4 s at speed 0, 10.4 s at speed 1 and 8.3 s at speed 2 ([the timed light](camera-fault.md#the-timed-light-31-october-2026-evening)); and a flash moved through 8 s exposures showed every speed starting 0.4 to 0.5 s after the request and stopping at 10.7 s (speed 0), 7.3 s (1) and 5.5 s (2): shortened, not moved, speed 2 exactly half of speed 0 ([the scan](camera-fault.md#the-scan-31-october-2026-night)) ([hubs and leads](camera-fault.md#hubs-and-leads-how-to-plug-the-camera-in)).

**The jam cleared from the laptop**, 1 November 2026, evening ([the record](camera-fault.md#the-evening-of-1-november-2026)): speed 2 sent its 16 s frames back after 10.4 s on the hub at laptop port 2-5 and again with the hub moved to the USB-C port, so the laptop's port is not the cause; speed 0 jammed (no frame in 108 s) twice in 20 minutes. Each time, cutting the camera's power at its hub port from the laptop (`./camera_test.py --power-cycle`, uhubctl; off 12 s and 18 s by the kernel log) cleared it, after which speed 0 kept 5 of 5 16 s frames; with `power_cycle_on_jam = true` the camera code made the cut by itself at 19:41 after a frame was lost twice, and speed 0 then kept 20 of 20 16 s frames. Later that evening the hub's USB 3 half dropped off the USB-C port 35 times and left the camera on USB 2, where it sent no frames; the camera went onto the 3 m lead straight into the laptop (every 1 s frame kept at 5000 Mb/s) and the hub is being returned ([the hub's record](usb-hub.md)). The motor focuser turned and the knob did not ([focuser.md](focuser.md#when-the-motor-cannot-lift-the-drawtube)).

**The mineral Moon**, 30 October 2026 ([the record](nights/2026-10-30/mineral-moon.md), [how it is made](lucky-imaging.md#the-mineral-moon-mineralpy)): from three 8-bit videos of the night, `mineral.py` found the picture's orientation from the terminator and the seas (213°; the night's plate solve of M34, allowing for the meridian flip, gives 212.9°), and the check agreed with spacecraft maps: Mare Tranquillitatis bluer than Mare Serenitatis by 2.0 % and than the uplands by 2.3 %, in all three videos and with any one left out. Against Clementine's whole colour map the agreement is weak: rank correlation 0.38 over 2,739 cells of 2° (0.19 with the slope fitted on mapped highlands, so the brighter half stays). `./ty moon --mineral` (16-bit colour videos, the disc moved to the sensor's corners, flats) and `--compare-flats` are tested on made-up frames only.

