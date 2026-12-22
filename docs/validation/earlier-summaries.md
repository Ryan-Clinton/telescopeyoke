# Earlier summaries of what was proven

[Validation](../validation.md) · [All docs](../README.md)

**History, not the present state.** Until 22 December 2026 the validation page
carried several overlapping summaries, written at different times, which had
come to disagree (landmarks, the night's end, filter offsets, guiding,
focusing). They are kept here word for word. What is proven now is
[Current conclusions](../validation.md#current-conclusions).

## "Current conclusions", as they stood on 21 December 2026

The table below is the 183C's, as of 2 November 2026, on the author's EQ3
Pro, 150P and Hypercam 183C on Ubuntu. ✅ proven on real equipment, ⚠️
partly, 🧪 simulator only, ❌ tried and not yet working.

### The 183M, from 4 November 2026

The second camera (docs/mono-upgrade.md): the Altair 183M Pro TEC behind the
0.9x coma corrector (675 mm) with the Starlight Xpress wheel. What its first
night established ([the record](../nights/2026-11-04/183m-first-night.md)):

| What | Where it stands |
|---|---|
| Recognised and opened | ✅ found on USB by its profile (`AA183MPROTEC`), frames of the full 5440-pixel sensor marked `INSTRUME 183m`; every frame arrived at every readout speed |
| Frame timing | ✅ each second asked adds 1.00 s, 0.43 s overhead (`183m/cache/camera_timing.json`); the shutter's real length is not measured (`--trail`) |
| Cooler | ✅ cap on: ramped at 1 °C a minute and held 0 °C within 0.4 °C on 11-13% of its power, twice. ✅ On the sky, 4-5 November from 23:00 UT: frames at -5 °C all session; the warm-up after a reopen went properly to 7.4 and 7.6 °C. Each reopen of the camera (a dither, a block change, a plate solve) cost 3-8 minutes of re-cooling until the camera was kept open for the whole session (`camera.lend`): then -4.4 °C after a plate-solved re-centre and ready again in about 30 s ([the session](../nights/2026-11-04/183m-first-night.md#the-first-imaging-session-4-5-november)) |
| Filter wheel | ✅ all seven slots, every position confirmed, 1.2 s a move |
| Focus | ✅ by hand with the spoken-numbers aid, HFR 2.0 (3.0") on Enif in L. ✅ 18 November 2026: by the NEMA 17 motor focuser, from far out (rings 470 px across) to HFR 1.67 with the walk-in, lifting the drawtube outward ([the night](../nights/2026-11-18/focuser.md)); the 28BYJ-48 could not move this train |
| Plate solving | ✅ 1.46"/px on the 2x2 frame, as predicted for 675 mm; 0.2-0.3 s a solve once the median filter was dropped (e9c741e) |
| Polar alignment with it | ✅ from M31 in 12° steps: 4.6° at first, then 1.7° (`cache/polar.json`: 1.68°, three repeats spreading 0.109°), then 1.6°, the third run 60 s end to end |
| Calibration | ✅ darks: masters at 4 s and 16 s (gain 1500, offset 80, -5 °C, 20 frames each) and a bad-pixel map, 4 November; the profile says `cooled` and `mono`. ✅ Dawn flats in all seven filters, 21 November, with their flat-darks, so `./ty instrument` no longer blocks the patrols. ❌ No 183M reference, or depth or photometry measured in each band, yet: the patrols' next visits make the references |
| Filter focus offsets | ✅ none needed: hand focused in L to HFR 1.5, all seven filters measured 1.3–1.6 without refocusing ([9 November 2026](../nights/2026-11-09/filter-focus.md)); L, R, G, B and Ha, SII, OIII parfocal, and the two sets together. Measured by the motor on 20-21 November, from L: Ha +11 then +0 half-steps, OIII -21, SII +2. ✅ On the sky, 21 November (`./ty focus --auto --prove-sets`, each filter between two L focuses): L, R, G, B confirmed as one set, and SII, Ha, OIII as another |
| Imaging | ✅ M33 in L, 4-5 November: 126 frames of 16 s kept (2016 s), aligned to 0.24 px, best FWHM 4.7 px, the whole galaxy in frame; against the 183C at matched exposure a wider field and a cleaner background, not yet measured (needs flats). M81+M82, M106 and NGC 281 shorter, through cloud. ❌ Colour: each filter's stack sat further off (R 330, G 520, B 1070 px), so the first colour picture covered 41% of the frame; the cause (no re-centre between same-target blocks) fixed, and `colour.py` now refuses filters that share under 75% (`FRAMES_APART`); not yet rerun |
| References, depth, difference images | ❌ none yet from this camera: no 183C result carries over |
| One star's brightness (`photometry.py`) | ⚠️ Tabby's star in L, five nights: the two judged good differ by 19 mmag, as much as the check stars moved against each other; three marked doubtful by themselves ([20 December 2026](../nights/2026-12-20/photometry.md)). The run's end to the results file is tested on made-up frames only. One field: no fade, eclipse or star asked for measured yet |

`./ty instrument` reports this from the files at any time, and `./ty
outlook` puts it first.

| What | Where it stands |
|---|---|
| GoTo centred by plate solving | ✅ to about an arcminute, from 10° out |
| Polar alignment | ✅ 3.3° to 0.1° over six rounds (13 October), with the handset's own Dec movement taken out; an earlier 5.2° to 0.2° was wrong for that reason. 17 October, the tripod not moved: 1.0° at the start, 0.5° after three adjustments. Repeatability measured, 1-2 November: five checks with the bolts alone scattered 0.06°, and `--repeat 3` on 2 November gave 0.06-0.11°. Stickered baseline on ralphie-side; the 2 November figures are in [Calibration](../calibration.md#polar-alignment-2-november-2026). ⚠️ Why a reading moved between nights is not known |
| Focusing by star measurement | ✅ |
| Motor focuser | ✅ the 150P to HFR 2.47 (15 October), 2.28, then 2.14 (17 October); the gears' slack is large, so it always finishes moving inward. Focus held from one night to the next (HFR 1.86 at the start on 17 October): it measures first now (`--check`). 18 October: the step-by-step hunt failed on noisy readings near focus and once ran five turns in; replaced by a fitted sweep through focus, not yet tried on the sky. 20 October: the motor no longer pushes the drawtube outward with the camera on, even on two coils ([docs/focuser.md](../focuser.md)); a stronger or fresh drive is needed. 30 October: it lifted the drawtube outward with the camera on again, over half a turn, on the powered hub; on the laptop's own port it stuck after a tiny amount, so the hub's power is the fix ([docs/focuser.md](../focuser.md#30-october-2026-evening-it-lifts-again)); that hub was returned on 1 November, and there is no powered hub on the rig now. 9 November: the 28BYJ-48 is replaced by a NEMA 17 on a TMC2209, not yet commissioned; on the bench it turned one way only. 16 November: the cause was the carrier's 5 V row (CN5), never connected; with the Nano's 5V on it, a BTT TMC2209 turns both ways on the bench, not yet on the focuser ([the bench session](../nights/2026-11-09/nema-bench.md#found-16-november-2026-the-carriers-5-v-was-never-connected)); measured on a dial the same day, it runs at 1/64 steps, eight times finer than the firmware assumed; with the firmware changed, 512 half-steps turn 44.6° (45 on paper), the slack is 4 half-steps and it comes back within 0.01° ([bench run](../nights/2026-11-09/nema-bench.md#bench-run-16-november-2026-the-btt-driver-runs-at-164-not-18)). 18 November: **commissioned on the telescope** with the 183M train: the motor took the drawtube about 0.4 turn outward and the walk-in reached HFR 1.67 from HFR 10.89, the last move back out lifting it ([the night](../nights/2026-11-18/focuser.md)); gear slack and sweep step on the sky still to measure. **18 December 2026: Ekos focused it** through myFocuserPro2 and INDI, on M45 at 00:41, 14371 counts, HFR 2.14, after the owner's word brought it near; our own focusing engines were then removed and `focus.py --auto` hands the 183M to Ekos and back (not yet run on the sky) ([results](../results.md#ekos-focuses-the-150p-through-myfocuserpro2-18-december-2026), [record](../development/focuser-myfp2.md)) |
| Click, tone and focus levels | 🧪 |
| Shutter time | ✅ measured and corrected: a 10 s frame was open 6.4 s, now 9.6 s |
| Imaging and stacking | ⚠️ runs of 48 and 207 frames, and M31 runs since; long stacks reach a noise floor; dithering tried once (two M31 runs, 17 October) and made no measurable difference to planted-star depth (17.38 ± 0.02 against 17.36 ± 0.02); darks and flats not yet tested |
| Drift model and Dec correction | ⚠️ an earlier, cruder version only |
| Daytime Polaris | ❌ searched three times, not found; sensor blemishes were told from stars |
| `findhome` and marking home | ✅ 17 October: from 10.66° out by eye to 0.19° on the marks. 19 November, through the Wi-Fi adapter: findhome 0.52°/1.11° out, truehome by the board's own moves, then `findhome --check` 0.03°/0.00° and a full findhome 0.11°/0.04°; then, home set 7.8° and 14.0° out by eye, findhome, truehome and `findhome --check` 0.00°/0.01° ([record](../nights/2026-11-19/home-and-solves.md)) |
| Pointing survey | ✅ 17 October: one correction for each side is enough |
| Landmark azimuth | 🧪 |
| Checking the telescope really turned | ⚠️ one real record, and it caught a real fault |
| Skyline | ✅ the telescope's own survey by day, 17 October: 28 bearings, one look checked by eye (the hedge at 120°); the north below the mount's reach and the low south-west near the setting Sun not measured. ralphie-side, 2 November: a daylight skyline kept on the person's eye check (the house to 75° due north, 36-45° from east to south-south-west, open from 30-36° in the west-south-west and west); the south-west gap is probably lower than kept (see 2 November below). ⚠️ panoramas found, not tied to the compass |
| Control without the handset | ⚠️ the Wi-Fi adapter on the home router: Dec direction checked, one GoTo and home (16 November 2026, no tube on) |
| A mount through ASCOM Alpaca | 🧪 ASCOM's own Alpaca simulator (OmniSim 0.4.0, 19 November 2026) only: GoTo both sides of the pier, a stop mid-slew, home, RA and Dec rates; no real mount |
| A camera, filter wheel and focuser through ASCOM Alpaca | 🧪 ASCOM's own Alpaca simulator only (OmniSim 0.4.0, 19 November 2026): frames full and binned, a short imaging run end to end, the wheel by name and number, the focuser out and back; no real device |
| The companion (another observatory's night, read only) | ⚠️ the owner's own frames (5 November 2026, 693 frames: gaps, soft, dimmed and trailed found) and a made-up night with planted faults, each found; an awkward folder (a capped camera's starless frames unassessable, two gains as two setups, one guide step per 300 s frame a guiding gap, a dark, an LZ4 XISF and a broken file each accounted for); published logs of three other observatories read offline (NINA 3.1 and 3.2 nights including sequencer nights, a PHD2 log of the same night, four PHD2 logs of good and bad guiding: [Companion](../companion.md#what-has-been-tried)); no third-party night with frames, logs and guiding together, and never live beside anyone else's observatory |
| Guiding by PHD2 | 🧪 PHD2 2.6.14's own simulator (16 December 2026, `./ty phd2 sim`): start with its own calibration, settle, guiding figures, dither, stop for a move; the restart after a move not proven (the simulator's star lost). ⚠️ The GPCAM through INDI (indi_altair_ccd with the legacy-library shim) and PHD2 looping on it, full size, no mount (17 December 2026, `./ty phd2 gpcam`); EQMod read the real mount. ✅ On the sky, 17 to 18 December 2026: PHD2 calibrated and guided through EQMod's pulses on the EQDIR lead (GPCAM full size, binning 1); a guided `shoot.py --guide` run on M45 (00:59 to 01:20, 30 s frames, 11 of 21 kept, the rest cloud) with six PHD2 dithers, each settled; the frames carry the GUIDE* cards. Not yet: guiding RMS from PHD2's own log, longer exposures, a whole night, recovery after a camera stall ([plan](../development/phd2-plan.md), [results](../results.md)) |
| Windows | ⚠️ camera frames indoors; no mount driven; no whole night 🧪 |
| Dark and flat frames, gain sweep | 🧪 |
| Discovery pipeline | ⚠️ subtraction, vetting and planted fakes on real M31 stacks; a known nova found again in ZTF archive images; no transient of our own yet (`docs/discovery.md`). M31-P8's recurring false candidates: the search's noise model underestimates one patch's noise 1.3-1.9 times; 2 of 34 candidates over four comparisons were 5 or more against their own surroundings, both on a cloudy 8-frame night ([4 November 2026](../nights/2026-11-04/p8-false-candidates.md)) |
| Night replay (planning, Phase 5) | ⚠️ checked against the one night with a kept plan (3-4 November), which it was built on, so not yet independently: each visit's frames within 1-9% and depth within 0.31 mag (worst 1.06), learning only from what was known before; the night's steps start and last within a minute of the record. A step the person times is late under today's runner, which Phase 3 is to fix ([4 November 2026](../nights/2026-11-04/replay-check.md#correction-round-after-the-deep-audit-4-november-2026)) |
| Lights, speaker and phone alerts | ✅ cloud and rain alerts changed a Hue light and spoke on a Google speaker (before the watch was turned off on 16 October); the call at 04:59 on 20 October, when a transit run stopped, pulsed the house's lights, spoke and sent the phone message, and woke the person |
| Live stream on Twitch | ✅ on air from 01:20 UTC on 20 October on the WASP-12 b run: 1080p, the title, category and tags set for each target, the presenter and the chat's commands; one 9-minute freeze when old code met new words (restarted). YouTube went on air at 23:05 on 1 November with its title set automatically |
| Guide camera | ⚠️ the GPCAM MT9M034M opens only through libaltaircamlegacy 1.24, by `./ty guidecam`; single frames at 1 to 100 ms (2 November). Its ST4 lead moves the mount all four ways (6 November). Full-size frames at guiding exposures fail, on hubs and on a laptop port alike: bursts then gaps of about 3 s even at 0.1 s, one frame in 13 to 18 s at 2 s. 2 x 2 binned (640 x 480) at USB speed 0 it streams: 149 of 150 2 s frames in 5 minutes, no gap over 2.08 s; with the filter wheel turning on the 183M's hub, 299 of 300 in 10 minutes and 37 of 37 turns (`./ty guidecam wheeltest`); overnight 14,399 of 14,400 in 8 hours, no gap over 2.08 s, no library error; the guider opens it that way since 79a2f2d, not yet run (6 November, [record](../nights/2026-11-06/guide-camera.md), [the fault](../guide-camera-fault.md)). 19 November: full size fails the same in every mode on a laptop port; a 320 x 240 window at full resolution streams every frame in short runs (39 of 39 at 0.5 s, 10 of 10 at 2 s), wider windows do not (width decides it, not pixel count or position); over 5 minutes at USB speed 0 the 320 x 240 window kept 149 of 150 2 s frames, as binned does; with speed 0 set before the stream starts, windows up to 512 wide stream, 512 x 960 keeping 148 of 150 over 5 minutes ([the fault](../guide-camera-fault.md#19-november-2026-a-full-resolution-window-streams)) |
| Autoguiding | ⚠️ 1-2 December 2026: 180 s RA-only guided frames round while Dec drift was small, RA 1.22" RMS over 5 hours; north-only Dec guiding, chosen by the guider itself since 2 December, held Dec on one 10-minute test ([record](../nights/2026-12-01/guiding.md)). 5 December: the run restarted the guider by itself after two interruptions made by hand, the second through a full calibration, and after a real guide-camera fault ([record](../nights/2026-12-05/guider-recovery-test.md)). Before that: guiding and 120 s guided imaging proven, and on 13 November, before the mount's service, 12 guided 300 s Ha and OIII frames of NGC 281 kept (`frames/NGC281/20261113-*`, found by `ty stats` on 5 December): roundness 0.94-0.95 in the first nine, 0.80-0.81 in the last two. Since the mount's service (16 November) **Dec does not follow guide pulses reliably**: 19-20 November a controlled test found it moving one way and not the other, the failing way flipping when the balance changed, the board counting every step ([record](../nights/2026-11-19/dec-slack.md)); 20 November, measured on the main camera too: 134" of south pulses moved the tube under 2", twice, and north sticks then jumps 20-50", and west of the meridian neither way moved more than about 17" for 403" of pulses; Dec guided north only held 1.4" RMS for four clear minutes but cannot undo a jump ([record](../nights/2026-11-20/dec-one-way.md)); **RA-only guiding** kept round 120 s Ha frames of IC 405 (12 frames, FWHM 5.9-6.1 px, roundness 0.88-0.90, Dec drifting about 2.8"/min uncorrected), so 300 s is not yet possible. 10 November a calibration was kept and the guider held Vega for 10 minutes at RMS 3.45" (scatter about 2.1"), then the first guided main-camera run kept round stars in 120 s Ha frames of the Eastern Veil (FWHM 3.1–3.7", roundness 0.84–0.87) ([record](../nights/2026-11-10/guiding.md)). Stages 1 to 5 built on 6 November (star, calibration, loop; the camera's lock, heartbeat and orders; `shoot.py --guide`), 6 (dithering by the guider's lock) and 7 (the sub-length ladder); nothing had guided before 10 November. 8 November: guide scope focused to about 3.1 to 3.5 px through haze, and calibration's west leg moved the star at about the expected rate twice before the star was lost (crowded field, haze); no calibration finished ([record](../nights/2026-11-08/guide-focus.md), [spec](../autoguiding.md)). 9 November: guide scope truly focused (2.6–3.0 px; the 8 November figures were noise), and calibration ran every leg at the expected rates but was refused at 103° between the axes ([record](../nights/2026-11-09/guide-focus.md)) |
| Exoplanet transit photometry | ⚠️ one attempt, WASP-12 b on 20 October: 973 frames, dimming of about the right size seen but not a detection: no baseline after the transit (cloud), and about 14 mmag per 40 s point (`docs/discovery/transit-wasp12b-2026-10-20`) |
| Photometric hold (`shoot.py --hold`) | 🧪 built and reviewed 20 October; not yet run on the real mount |
| The night's end: parked and told | ✅ `schedule.py end` through a real night: 4 November 2026, 05:23 UT, unattended, it parked the mount at home by its axis readouts and sent the phone the night's frames. 🧪 The morning guard has not had to park one: its timer found the run still imaging, then already ended |


## The feature table, as it stood on 21 December 2026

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

Real astronomy that is neither this rig nor the simulator: the discovery search found a known nova again in ZTF's archive images ([results](../discovery/results.md)).

**[docs/validation.md](../validation.md#current-conclusions) is the one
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


## "The next clear night", as planned in October 2026

The measurements that put real figures into `./ty characterise`, in an
order that wastes no setting-up ([why this order](../calibration.md)). None has been made yet. About two hours. No new feature is worth more than this night.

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
the meridian the handset may take either ([3 November 2026](../nights/2026-11-02/skyline-survey.md)).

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

