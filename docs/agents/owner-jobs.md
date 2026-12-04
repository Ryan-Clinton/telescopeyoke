# The owner's rig: jobs owed

[The owner's rig](owner-rig.md) · [The 19-20 November Dec write-up](../nights/2026-11-19/dec-slack.md)

What is owed on the owner's rig and not yet done, so an agent working
there can pick it up. Read it at the start of a daytime conversation and
before setup; strike a job out (delete it) when it is done, with where its
result is recorded.

## Pictures in progress

Minutes in each filter's best stack on the 183M, as of 2 December 2026:
every session so far restacked together that morning (the 28 November
frames are now in). Brought up to date at each night's end; the plan for a
night reads it.

**Next: moonless hours on OIII** (the owner, 29 November). The Moon rises
later each night; from 5 December it is down all night.

| Target | Ha | OIII | SII | Next |
|---|---|---|---|---|
| IC 405, Flaming Star | 178 | 79 (39 of 56 frames, 28 Nov and 1 Dec) | 100 (50 of 75, 22 and 28 Nov) | OIII first, moonless: 3-4 h (79 min is why the HOO is nearly all red). Then about 1 h of RGB (or B) for the blue reflection nebula round AE Aur, which narrowband cuts out. No more Ha |
| NGC 2174, Monkey Head | 39 | 74 | 130 (65 of 85, 21 and 29 Nov) | Ha, its shortest stack |
| NGC 2403 (LRGB + Ha, the owner, 1 December 2026) | 144 (48 of 83 frames, 1-2 Dec; 10 good ones left out, job 46) | - | - | L, R, G, B moonless; more Ha |

Renders of 2 December, made properly on the desktop (GraXpert, Dark Star;
`docs/development/processing-pipeline-plan.md`): IC 405 HOO is the best yet
(`web/IC405-HOO-desktop-20261202-crop.jpg`, stars white) but needs a firmer
stretch (faint outer Ha barely lifted, teal cast in the sky), and a smeared
band down the right edge passes the coverage test (a code fault). SHO is
green-heavy at this depth: HOO for IC 405 until the OIII catches up.
NGC 2174 SHO refused: the new SII stack frames 450 px from Ha. Colour
pictures are made on the desktop only: `colour.py` now refuses where the
tools are missing. `colour.py` leaves out the 180 s OIII session (another
length).

OIII suffers most from moonlight. A narrowband filter's first use in a
queue still needs the wheel moved and `./focus.py --auto` run in it (job 33).

## By day, the owner's hands at the mount

1. **Tube clearance on the west side near the meridian.** Every failed GoTo
   of 19-20 November 2026 was on the west side within about an hour of the
   meridian with the tube near vertical; the owner thinks the tube catches
   the tripod leg there and lowered the scope. The 17 November check
   (`docs/nights/2026-11-17/clearance.md`) passed east of the pier only.
   20 November, by hand: after the tube was lowered, only one position
   lets the tube's back end touch a leg: tube straight up on the east side
   of the mount, against the leg carrying the SynScan Wi-Fi box. Not yet
   checked whether the limits keep a GoTo out of it.
2. **The Dec drive**: Dec moves one way only, and the failing way flips
   with the balance ([dec-slack.md](../nights/2026-11-19/dec-slack.md)).
   Gary (20 November): he did not work on Dec at the 16 November service,
   and it is probably the gears not meshing right. For Gary: the worm
   mesh first, then grub screws on the worm gear, worm end-play, the
   clutch. A hand-rock test first. 20 November, on the main camera
   (`./mount.py dectest`): south moves nothing at all, north sticks then
   jumps 20-50"; west of the meridian neither way moved more than about 17" for 403"
   ([dec-one-way.md](../nights/2026-11-20/dec-one-way.md)).
   **Since then** (30 November service: worm cleaned, clutch degreased, a
   thrust bearing fitted, the shim not recorded; 1 December: worm-block
   bolts eased, binding gone, one way following at 97%): about 460-570"
   of backlash, after the motor's own gears. North-only Dec guiding copes
   with it (2 December test; the guider now picks it itself). Optional:
   measure the thrust bearing and washers against what they replaced, or
   refit the old washers and remeasure the backlash
   ([dec-after-service.md](../nights/2026-12-01/dec-after-service.md)).
   **3 December: the thrust bearing taken out again** and the backlash
   where the motor's gear meets the worm nearly removed (the owner); the
   same night every full-speed GoTo crunched on Dec, the motor's gear was
   seen slipping, and the RA clutch was found loose
   ([dec-drive.md](../nights/2026-12-03/dec-drive.md)). The measuring
   of the thrust bearing above no longer applies while it is out.
   Polar axis 0.3° off on 2 December (0.4° west, 0.2° low): a better
   alignment shortens the drift before north pulses bite.

3. **The balance**, checked and recorded both ways before the next Dec
   test: on 20 November the 700 g of sand at the back came off and the tube
   was rebalanced (the change not recorded). On 28 November the owner
   reported better balance by eye with the guide scope mounted on top
   toward the rear ([rig notes](owner-rig.md)).
4. **The Dec drive-response test**: tube on a distant landmark, clutch
   tight: a tape flag on the Dec motor shaft or worm end, a chalk line
   across the Dec axis, `./guidecam.py pulse --seconds 5` one way then the
   other while the owner watches, the main camera on the landmark before
   and after (`moved.py`). Then, only if the drive is sound,
   `./guidecam.py dectest --engage` and `--native` back to back.
5. **Restart the altitude adjustment record** in `cache/polar_bolts.json`
   now that the [rear elevation bolt has been replaced](owner-rig.md).
   The old entries disagree with the 13 October notes (rear bolt in
   lowers the axis, front bolt in raises it).
6. **The SV241 power box** (arrived 20 November 2026), tested indoors
   before any night depends on it (`docs/usb-hub.md`, "Bought: the Svbony
   SV241"). Its USB ports switch from the laptop (uhubctl -e, 24
   November), but its 12 V outputs are always on, with no software switching
   (only the Pro has it). From 24 November the 183M's 12 V is on the box
   too, at the owner's choice: it is there from the moment the mount's
   supply goes in, before anything cools, so the safe order holds. What
   must not happen is the 12 V coming back with the cooler running (19
   November 16:31: it ran away to -7.3 °C that way): warm the camera in
   software before switching the supply off, and after a power drop
   mid-night follow job 7. It came with one
   5.5 × 2.1 DC lead, as SVBONY's box list says, only about 10 cm long:
   too short to reach anything. Leads are needed for the mount, the camera
   and the focuser. Two 1.5 m (5 ft) 5.5 × 2.1 male-to-male
   leads (a twin pack), ordered on 20 November, arrived on 24 November, for
   the mount and the camera (24 November: the SV241 is powered from the
   mount's power supply, one new lead between the mount and the SV241); the focuser's (its socket is 5.5 × 2.5) was
   made by the owner on 24 November from two plugs that fit both 2.1 and
   2.5 sockets, wired straight through, and turned the motor out and back
   from the SV241 at the first try. Everything but the camera's 12 V is on
   the SV241 from 24 November.
7. **The 183M after a power cut**: a procedure that brings it back without
   the cooler running away. Gary: if the cooler ran with the 12 V out, warm
   it to ambient in software before the 12 V goes back in, then the normal
   slow ramp. Untried: TEC off, set point re-sent, TEC on, before failing
   safe; check whether one bad temperature reading can trip the runaway
   check (18 November 20:40 looked like one). 24 November, indoors at a
   19 °C set point: the 12 V out and back in with the cooler on, and the
   cooler started with no 12 V then the 12 V in, both recovered with a
   2 °C overshoot, no runaway (`docs/nights/2026-11-24/cooler-runaway-test.md`).
   Still to try: the same nearer -5 °C, cap on, in a cold room. Since 24
   November the fail-safe, on a runaway or a target changed by itself, also
   cuts the camera's USB power at the SV241 for 8 s (not yet seen on a real
   one).
8. **Dew**: the guide scope's USB dew strap fitted when it comes (due
   4 December; from one of the SV241's USB ports; the plain SV241 has no
   dew outputs). The dew shields from
   Gary (20 November) are not a job: they go on each night at setup
   (`owner-rig.md`).
9. **The skyline survey again** (`./horizon.py --trace`): the tube moved up
   its rings on 17 November and was lowered on 20 November.
11. **The guide camera at full resolution**, cap on: an overnight run of
    the 512 x 960 window (`./guidecam.py probe --size 0 --roi 512x960
    --speed 0 --speed-first --exposures 2 --window 28800`), then 480 x 960;
    binned with the speed set first for 5 minutes; a USB trace (usbmon) of
    480 x 240 at speed 4 against speed 0 (`docs/nights/2026-11-19/guide-camera-window.md`).
12. **Python on the desktop** for `./restack.py --on desktop` (astropy,
    scipy, numpy, Pillow, in `~/telescopeyoke/.venv` there).
40. **Slew in and around the place the motor board garbled its answers**,
    to see whether it repeats there. The first two faults of 22 November 2026
    were west of the meridian with the RA axis at about 309°:
    - 17:43 UT, `'03'`, in findhome, leaving +1 h for the east side: the
      mount stopped at RA axis 308.63°, Dec axis 105.59° (RA 18.83 h,
      Dec +74.41°). Read on the old home, which was 1.04° out in RA and
      8.00° in Dec.
    - About 19:00 UT, `'85=101'`, at the GoTo to Tabby for its R frames:
      hour angle +2.58 h, altitude 63°, about RA axis 309°, Dec axis 134°,
      on the true home. The check that followed erased home and the Dec
      direction.
    - 19:57 UT, an empty answer, in findhome --check: stopped at RA axis
      43.78°, Dec axis 40.42°, east of the meridian. So not only near 309°.
      Garbled answers to read-only questions are now asked again, so a
      repeat no longer ends a run: note how often they come.
    - 20:00 UT, the likelier cause: the laptop's Wi-Fi (2.4 GHz, -71 dBm,
      29 Mb/s) was carrying about 8 Mb/s of upload, and pings to the router
      took up to 1.7 s (2 ms at 17:44). The mount's commands share that radio.
      Of the upload the stream was 3.7 Mb/s (already 720p) and remote desktop
      0.9; the other 4 or so is not identified. Moving the router at 20:21
      gave -63 dBm, channel 1 and about 10 ms. Test by day with the stream on
      and off as well as by place.

    By day, with nothing else asking the mount anything: GoTos into and
    through RA axis 300-318°, at Dec axis 105° and 134° and between, from
    both directions, and the same number elsewhere to compare. Three faults
    do not show that the place is the cause.
41. **The guide camera at switch-on.** On 20, 21 and 22 November it timed out
    on laptop port 1-4 (error -110) until replugged; twice it failed as the
    hub came up with it, and it worked with the hub up first. Try it last in
    the plugging order, then on the SV241.

## In code, no hands needed

42. **Loose ends of 24 November** (the job system's day), each the owner's
    word:
    - Delete the 35 `frames/lucky/KeeperVideoTest-*` videos (6.9 GB, cap-on
      tests; the results are in `docs/validation.md`)? Permanent.
    - Reinstall the stream, status page and new-hardware services so they
      run through the job launcher (`./stream.py --install`, `./serve.py
      --install`, `./newhardware.py --watch --install`): restarts the live
      stream. The three timers already do.
    - YouTube's sign-in has expired (refused since 23 November): sign in
      again at the browser before the next streamed night.
    - Restart the laptop: six stuck video encoders (`ffmpeg` in state D,
      the oldest from 14 November) clear only with a reboot.
    - On the PC, in WSL: `git -C ~/common pull && ~/common/claude/install.sh
      && ~/common/claude/install.sh --check`, then restart the sessions: the
      job system (`cj`) and its hooks for the other projects, the Windows
      half not yet run anywhere.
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

16. **The demo drives the real focuser**: on 20 November `TY_DEMO=1
    ./focus.py --auto` opened the real Nano while `--measure-backlash` was
    using it, broke that measurement and lost the focuser's kept position.
    The demo needs a pretend focuser, or to refuse the real one; until
    then, never run the demo's focus while the focuser is in use.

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

43. **Campaign mode, after Gary fixes the Dec drive** (owner's yes, 29
    November 2026, from a ChatGPT chat on selling data on
    AstrophotoMarket): long campaigns kept across nights, each target's
    accepted hours per filter totalled, the planner choosing which to
    advance on time the discovery programmes leave (narrowband such as
    Sh2-173 on moonlit nights; galaxies such as NGC 2403 only once Dec
    guides). Output for sale: linear, calibrated, un-denoised masters
    with the acquisition record. A small trial first; nothing bought for it.

44. **An INDI driver for the early GPCAM** (owner's yes, 1 December 2026),
    to try PHD2 on the laptop and to share: no current Altair or ToupTek
    library opens the camera. A small driver round the legacy library
    `guidecam.py` uses: frames, exposure, gain, ST4. First it works indoors,
    then PHD2 guides with it on a clear night, compared with ours; then a
    small separate project, offered to INDI. Check first whether the library
    may be redistributed (closed, x86 only). PHD2 2.6.14 is in
    `~/.local/opt/phd2` with its own INDI library (run `phd2`; the system
    INDI stays 1.9.9, so the driver is built against that). Not on a night.

## In the next clear gap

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
    opened by the guider beside shoot. The ST4 lead stays plugged in (taped)
    until mount pulses have done a night of round stars.

19. **Collimation** for Gary: 14% off centre, towards the left of the
    frame (20 November).

14. **The guide camera window on a star**: `./guidecam.py star --count 30
    --compare-window`, binned against the full-resolution window, then the
    ST4-pulse comparison before any guider change.
## The filter science: built on 21 November, still to prove on the sky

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
    has not yet been seen to improve focus. The next clear run will: read its `focusing again` and `focus:` lines, check the stars
    after it, and record the result in `docs/validation.md`. Its 1.25 width
    and 1 °C triggers are first estimates.
37. **The Moon's filter advice** (`filters.for_moon`): it changes where the
    Moon doubles the sky, from one moonlit L run. Measure it by band as
    moonlit runs come in.
38. **The Omni 1.25" Barlow**, for another night: on the guide scope
    (`docs/autoguiding.md`) and on the 183C for the Moon and planets
    (`docs/lucky-imaging.md`). Check its marking says 2×, and try focus by
    day first. The owner was thinking of sending it back: keep it until then.

## The simulator (daylight; from 3 December 2026)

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

## Live hardware commands that go quiet (code, daylight)

Check each long-running command that drives the mount or camera for a
measurement said and kept only at the end (AGENTS.md, Conventions, 4 December
2026): `landmark.py lash` is fixed; look at `polaralign.py`, `polaris.py find`,
`mount.py dectest`, `focus.py --auto` and `--find`, `horizon.py`, `moon.py`'s
direction tests, `collimation.py`. Also `keeper.py stop`: its warm-up said nothing for 7 minutes and
left keeper.json at the last cold reading (4 December 2026).
