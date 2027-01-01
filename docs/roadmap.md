# Roadmap

[README](../README.md) · [All docs](README.md) · [Validation](validation.md)

Next, on the sky (each is in [Validation](validation.md#current-conclusions)
as not yet done):

- A colour picture with the 183M with the drift fix in (its flats were taken
  on 21 November and 21 December 2026), and a measured depth against the 183C.
- A 183M reference in L for M31's and M33's main fields.
- The security camera's skyline checked against stars, and the stretch by the
  house measured by the telescope ([Skyline](skyline.md)).
- Filter focus offsets measured by Ekos and made readable here (nothing reads them
  yet), so the narrowband filters can be used without "focus as is".
- PHD2's guiding understood and improved (RA 6.4" RMS on its first night; 1.3 to 2.2" in the last stretch measured on 26 December), then a whole night of it, then in normal use, tuned with its own tools ([Autoguiding](autoguiding.md)).
- An imaging run refocusing itself through Ekos, the camera cold throughout (a focus between runs did it on 20 December 2026).
- A known nova recovered from this rig's own frames; a transit timed
  against its prediction, with `shoot.py --hold` on the real mount.
- The night's end in its new order (22 December 2026) on a real night.
- The click-and-tone focusing under real stars.
- A phone panorama tied to the compass and checked by the telescope.
- A night with mount and camera together on Windows.

## Handing work to established software

TelescopeYoke decides what to observe, keeps the limits and the records, and
runs the science. The question for each part of ours: building it today, would
we write it? Where the answer is no, it goes to the software made for it, and
our code for it is removed once the replacement has worked on this rig, so two
ways of doing a thing are never kept for good.

**A replacement is tried indoors or on kept frames**, never on a clear night, and only
when no science is waiting for the same kit or the same conditions (the [charter](charter.md),
point 4): what is owed is finished on the setup that works before a trial puts it at risk.
*Switching the night over* waits for the proof named here.

**The order:**
1. *The camera held by INDI all session*, no handover. It holds up most of the rest. The cooler given
   its target before it is switched on is written in INDI's own driver, and passes on a fake camera (29 December 2026,
   [what it is](development/offering-to-indi.md#the-altair-driver-the-cooler)). On the camera that night it was not enough: two starts of three still fell too fast, and the other stuck at -0.9 °C. With the cooler switched on at the sensor's temperature, and INDI's ramp stepping from its last target, it went gently to -5 °C, once. The finished version also stops the cooling the camera
   starts by itself after a power cut: three starts of three were gentle, down to -5 °C and back (29 December). Two hours cold, with Ekos opened and closed half way, came next: every frame arrived, but the first was 0.1 °C outside the limit, so it is not a pass.
   The camera's USB lead, pulled and put back by hand while warm, passed. Then Ekos itself took the pictures for two hours: all 120 arrived, the sensor within 0.4 °C of -5 °C
   at each, though 0.6 °C out at times between and just after them. Not a full pass: the frames did not say their readout speed or set temperature, which darks are matched by ("What the frames say", below). The driver writes both from version 2.14, and the first real frames have them; every frame of a full run is C9's to show.
   Ekos's Scheduler with the camera lost part way passed on 30 December (C9 in [the outstanding tests](development/ekos-sky-test.md)). So did 75 minutes held cold on Ekos, with darks taken and a slow warm-up (C12, the same night; `./ty readiness` was not looked at). Next is a night.
2. *The mount's limits, beside it*: the gaps in the table below, on simulators first. What any mount needs goes to INDI
   or Ekos; what is this observatory's own stays here.
3. *Ekos Capture*, developed on simulators now and not waiting for 1; only switching the night over waits. A pretend night
   (`./ty ekoscapture night`, 29 December 2026) has Ekos slew, solve, focus, guide through PHD2, change filters, dither, refocus and
   take darks, bias and flats; we judge each finished file and ask for as many more as were turned down
   ([what it showed](#ekos-capture-on-simulators)). `shoot.py` runs on Ekos's frames there
   (`backend = "ekos"`). Its guided runs, dithers, filter changes, refocusing and the meridian passed there on 30 December, and [everyone who borrows the camera](#who-borrows-the-camera) was tried. Next, on the real kit: C12 indoors, then S12 in clear gaps ([the outstanding tests](development/ekos-sky-test.md)).
4. *Ekos Scheduler*, for the imaging steps only, developed on simulators beside the rest (`./ty ekosscheduler`, 29 December 2026,
   [what it showed](#ekos-scheduler-on-simulators)). Its command for the real telescope is written (1 January 2027); it waits for 1 to 3 before a real night.
5. *A whole night on it*, an interruption and the night's end included; then our own code for each goes.

**Done, and needed by all five: one way into Ekos** (closed 30 December 2026). Every script asks KStars and Ekos through `ekos.py`, one
command has the real session at a time, and pretend runs are kept off the real kit ([how it works](architecture.md#the-way-into-ekos)).
The code: `64111bc3`, `9d8590b7` and, for the filter wheel, `514075ac`. On the real telescope it has focused once, verified, and been stopped
in mid focus once, both on 29 December ([result](results.md#ekos-focuses-through-its-one-way-in-29-december-2026)). Slewing, polar alignment and true home go through it too, with
[records of their own](development/ekos-sky-test.md); Capture has taken a real night's frames, our own run in charge ([31 December](nights/2026-12-31/ekos-imaging.md)); the Scheduler has run on simulators, and short lists on the real camera indoors.
What the seal round pretend runs does not cover is in [safety](agents/safety.md). Who has each of the five steps: [jobs owed](agents/owner-jobs.md#handing-the-night-to-ekos-who-has-what).

No more is built into `keeper.py`, `altair.py` or `shoot.py`'s exposing than keeping them safe and working until then.

| Part | Goes to | Can be tried now | Switched over when | Then removed |
|---|---|---|---|---|
| Guiding, focus | PHD2, Ekos | both in use; PHD2 guided about 2 h 45 min on 26 December 2026, in stretches | whole nights guided (the focus handover: proven 20 December 2026) | the native guider: gone since 22 December |
| Camera kept cold, exposures | INDI's driver, Ekos the only one to expose | KStars's newer driver (2.2.6) has held the camera cold through Ekos's focuses since 20 December; cooling from warm with it is not tried. INDI 1.9.9 never cooled gently (below). Ekos Capture passed warm | a newer driver cools it gently, the bench check passes and a whole night has run on it | `keeper.py`, the handover in `ekos.py`; `altair.py` last |
| An ordinary filter run | Ekos Capture | on simulators, passed 29 December 2026 ([below](#ekos-capture-on-simulators)); then indoors, with the camera and wheel | guiding, focus and camera above are switched | the exposure, filter, refocus and dither code in `shoot.py`, `filters.py`, `refocus.py`, `sxwheel.py` |
| Polar alignment's measuring | Ekos's Polar Alignment Assistant | on the sky since 26 December 2026, when it and `polaralign.py` differed by 5 to 10'; on 28 December it aligned the mount to 0.5' by its own figure, and `polaralign.py` then read 0.3'/0.3' and 1.5'/0.2' ([result](results.md#focus-and-polar-alignment-by-ear-28-december-2026)): one night, not yet switched over | it has aligned the real mount on two nights, each agreeing with a plate-solved check (28 December was the first) | the three-picture measuring in `polaralign.py` |
| Centring, meridian flips, limits | Ekos and EQMod, if the gaps below close | centring: once on the sky, 26 December 2026 (`ekosmount goto`), a short slew; flips and limits on INDI's simulators | every limit below is shown held | to be settled by the trial |
| Imaging steps of the schedule | Ekos Scheduler, with the measured skyline it already reads; choosing targets, patrols and the science stay ours. Its weather control stays off: on an alert it parks, which the owner has ruled out for rain | on simulators since 29 December 2026 ([below](#ekos-scheduler-on-simulators)) | guiding, camera, limits and Ekos Capture are switched | the imaging steps in `schedule.py`, [part by part](#ekos-scheduler-on-simulators) |
| The Moon held in view during a video | Ekos's stream tracker (KStars 3.8.6, INDI 2.2.6) | needs the newer camera driver | it has held the Moon through one video | the holding in `moon.py` |
| Live stack, previews | Siril on the laptop | on kept frames | it keeps up with a night's frames | the live stack, `process.py` |
| Star brightness | Photutils | `photometry.py`, tried on Tabby's kept nights ([20 December](nights/2026-12-20/photometry.md)); `starwatch.py` still to move onto it | before Tabby's January windows | our aperture sums, `starwatch.py` first |
| Stacks for the science | CCDProc (calibrate, combine), reproject (line up) | on one kept field | the search runs on them, planted stars found as before | `restack.py`, the stacking in `stacking.py` |
| Image subtraction | STDPipe | with the stacks | the same trial | the subtraction in `difference.py` |

**The camera.** Ekos is tried as the only program that exposes: we load a
sequence, read the files it writes and watch INDI's figures, and never ask the
camera for a frame ourselves. INDI's simulated camera showed why (1.9.9, 19
December 2026): a second program's exposure silently replaced the first's, and
one program's disconnect closed the camera for all. Only if something needs a
frame Ekos cannot be asked for is there a case for code of ours. The sensor's
-5 °C floor and slow cooling stay ours: on 19 December the 183M's driver
turned the cooler on by itself as it connected and, with INDI's 1 °C a minute
ramp set, fell 2.7 °C in a minute. On 20 December our own driver did the same: at its
first start after the camera's USB power was cut the sensor went from 23.9 to 13.1 °C within a minute, set to 21.7, and
came back in two; its next start, after a warm-up, was gentle. Both drivers turned the cooler on and only then gave it
a target (ours, `altair.cool`; INDI's, `ToupBase::SetTemperature` through `activateCooler`), and the camera keeps a
target of its own until then. So the plunge no longer counts against INDI by itself. Ours now sets the target first: after a
power cut the camera was found holding 10 °C, and three starts of three were gentle
([measured](validation.md#20-december-2026-the-183ms-cooler-at-a-cold-start-and-after-a-fault)). INDI is judged again with its driver doing the same. The guard's limits stay. The bench check is
in [jobs owed](agents/owner-jobs.md#by-day-with-the-kit-indoors-or-out).

How it ends up: one INDI driver holds each device and is never swapped in the
night; one Ekos session, kept open, is the only program that exposes (capture,
focus, filters); everything else (sky watch, live stack, quality checks, the
stream) reads finished frames. A plate solve or a diagnostic frame is asked of Ekos.
High-speed planets, terrestrial views and mechanical tests may take the camera for
themselves, with nothing else running. While PHD2 runs, the guide camera is its
alone, and its word on the star is what the sky watch uses.

What `keeper.py` and `altair.py` do that must not be lost, each shown through INDI
before they go:
- **The cooler's protection.** On 19 November the sensor was at -8.8 °C with the cooler
  set to +11. A floor on what is *asked* is no floor on what *happens*: something
  small of ours watches the sensor, switches the cooler off, disconnects the camera, checks
  that it obeyed, and keeps the fault (`indicam.Guard`, run by `myfp2.py serve` for as long
  as INDI has the camera). The 1.9.9 driver does not read the sensor during an exposure,
  and says nothing after a failed reading (its source, `ToupBase::TimerHit`): a 180 s frame
  is 3 minutes unwatched, where the native driver reads every 10 s. A newer driver that
  reads through exposures, or frames short enough, is settled before the switch. INDI
  gives no figure for the cooler's power, so a lost 12 V lead can only be seen as warming.
  On 20 December, with a steady sensor and frames back to back, the guard counted 608 s with
  no news while ten frames running read -4.9 °C: the driver seems to send a reading only when
  the figure changes. The guard shuts the cooler at 900 s, so a very steady sensor could look
  like a dead one. Also to be settled before the switch.
- **Cooling from warm.** The driver's 1 °C a minute ramp has failed on every run. On 20 December at
  02:12 the sensor went from 23.8 to 12.5 °C in 22 s with the set point at 19.9 °C; the guard shut
  the cooler, disconnected the camera and kept the fault. An hour-long run the evening before
  overshot to 13.9 °C the same way and then held, so this may be the driver's overshoot, not a
  runaway: 22 s cannot say. The driver's log has one set point sent in that run, 22.9 °C: the 19.9
  never reached the camera, as 1.9.9 drops, saying nothing, a request within 0.25 °C of the reading,
  and our first step asks for the reading. It also turns the cooler on before it sends the set point
  (`ToupBase::SetTemperature`), as the newest source still does when cooling (read again on 27 December 2026, after its change of the 26th,
  [#1454](https://github.com/indilib/indi-3rdparty/pull/1454), which mends a cooler "off" that was not sent).
- **So INDI is never asked to cool the 183M from warm.** `altair.py` and the keeper do that. For a focus Ekos has the
  camera cold, at the target the keeper gave it (`ekos.with_camera`, [shown on the camera](camera-session.md#the-exception-indi-and-ekos)
  on 20 December 2026); an imaging run can refocus itself the same way since that day, not yet triggered on the sky, and the service's watch turns off a cooler
  that no command of ours started. Only `indicam.py bench` cools through INDI, as a test.
- **A newer driver first, before any more code of ours.** KStars's own package has one already
  (`indi_altaircam_ccd`, INDI 2.2.6, Altair's library 60; ours is 1.9.9 with 53). Its source reads the sensor
  during exposures and sends an alert when a reading fails; it still says nothing while the figure has not
  changed. Beside it, on the bench, in this order, stopping at the first that fails, with no cooling steps
  of ours in its place: the cooler's state as it connects; the set point asked and the one it holds; the first minute from
  warm; steady at a temperature part way; steady at -5 °C; readings during exposures; Ekos opened and closed; the USB lead out and in.
- **If it fails too**: INDIGO's own Altair driver is looked at next. Last, the keeper kept as the camera's one owner and shown to
  Ekos as a network camera (an Alpaca camera server of ours, read by INDI's `indi_alpaca_ccd`): new code, so not begun
  while a driver may do. No autofocus of ours comes back.
  The four cases our guard cannot all tell apart today: not read, read and unchanged, read and failed, not heard.
- **The driver's own settings left alone.** As it connects, Ekos has each driver load its
  saved settings. On 20 December that stopped the cooler at -5 °C (+12.1 °C within a minute,
  22 °C in four) and put gain 100, offset 0 in place of the run's. `ekos.py` now sets KStars's
  own "never load device configuration" before every start, and KStars's log no longer shows the
  load. Tried warm only, its cooler already off: not yet shown with the sensor cold. An Ekos focus with the cold camera handed over
  (`ekos.with_camera`) went through the same load.
- **No windows nobody can see.** KStars runs without a screen, and for a Dark frame Ekos asks
  in a window whether the camera has a shutter, and waits for good. Named beforehand in KStars's own list
  (`shutterlessCCDs`, under `[DarkLibrary]`) the camera is not asked about: shown on the simulator, 29 December 2026. So Ekos can take
  the darks once INDI has the camera; until then they stay with `calibrate.py`. `ekos.stop` stops Ekos, asks KStars to quit, then ends the one it started.
- **What the frames say.** Darks are matched by exposure, gain, offset, binning,
  readout speed and set temperature; timing rests on when the exposure began. The bench
  keeps three of INDI's own files. They are compared with the native driver's at
  the same settings (level, noise, scaling of the 12 bits) before any science uses one, and
  a card INDI does not write is never filled in with a guess. Compared on 20 December 2026, one
  60 s frame at gain 800, offset 50 beside the -5 °C master dark: the same shape, way up and
  unscaled 12-bit levels (mean 49.42 against 49.28), hot pixels in the same places. INDI writes
  no offset, readout speed or set temperature. By 29 December (driver 2.13) it writes the offset, still not the other two, and it names the camera and the
  light path its own way (`Altair AA183MPROTEC`, not `183m`; Ekos's own train, not ours), so no master of ours is found for a file straight from Ekos. Science would have taken it for a camera that needs none; since 29 December
  `stacking.require_frames` refuses another program's file from a camera with no profile here.
  `EkosCamera` puts our two names on the frames it takes; the Scheduler's files have nothing put on them. The two missing cards come from
  INDI's Altair driver, which asks the camera itself for both as each frame is written, so they are right after a camera is lost too: version 2.14, passed on the
  fake camera on 29 December, right on two frames of the real one on 30 December, and on all 17 good frames of C9 on version 2.23 ([what it is](development/offering-to-indi.md#two-settings-missing-from-the-frames)). The readout
  speed was not recorded in the two-hour runs of 29 December; since then Ekos sets it with the gain in every job given one (`ekoscapture.sequence`) and the bench checks what the driver says, not yet tried on the camera. Not settled: the whole level sat 3 ADU lower in
  one cold frame of 60 and in two of four warm ones, and whether the native driver does the same
  has not been looked at. Until gain, offset, readout speed, level, read noise (from pairs), dark current
  and hot and row patterns are shown the same at one sensor temperature, science refuses INDI's
  frames on native masters (`stacking.require_frames`); if they differ, INDI gets its own masters.
- **Everyone who borrows the camera**: each is moved to finished frames, to a request, or to time
  of its own ([which](#who-borrows-the-camera)).
- **A stop that stays stopped**: an Ekos sequence suspended for rain must not go on by
  itself; safety stops abort it. On the simulators (`./ty ekoscapture sim`, 20 December
  2026) an aborted sequence stayed stopped, kept no broken frame, and started again took only the
  frames still owed, 0.2 s apart. A sequence of ours never holds a temperature: Ekos would
  set the cooler itself.

`indi.py` grows no further: if something needs more of INDI than it does, PyIndi is
looked at first.

**INDI was updated on 27 December 2026**, to 2.2.6 with EQMod 1.7, tried on simulators and not yet on the kit
([what is owed](agents/owner-jobs.md)). Why: the server, EQMod and the focuser's driver were Ubuntu's 1.9.9, of
November 2022; INDI's newest release is 2.2.6.1 (9 December 2026), and KStars's own package carries 2.2.6. Our EQMod, the
distro's with "set home" added, is version 1.2; the newest is 1.7. Two of the faults mended since are in ours, by its source:
- **An interrupted GoTo starts again by itself at the next connect** (mended in 1.6, 20 December 2026): `Disconnect()` stops the
  motors but leaves the GoTo marked as going.
- **A guide pulse ending during a park can stop Dec short, and the mount still says parked** (mended in 1.7, 25 December 2026).
  Ours asks only whether both motors have stopped, not where they stopped. The night's end stops PHD2 before it parks.

What 1.9.9 was measured
doing, here and in the other pages, is not evidence about 2.2.6.

**KStars's MCP server** (in 3.8.6, off unless switched on) could take over most of what `ekos.py` asks over D-Bus: focus, align,
capture and scheduler. It has nothing for polar alignment or guiding, and its `mount_*` tools would go round
`mount.py`'s limits, so they are disabled by name before it is used. Not taken up (29 December 2026): D-Bus answers for
all of those and for guiding, on 3.6.2 too for focusing, and a second way in would be one more to keep
([the way into Ekos](architecture.md#the-way-into-ekos)).

**Polar alignment** (the owner agreed this, 19 December 2026): replace the
measuring, keep the rest. Ekos takes and solves the three pictures, works out
the error, and follows it live as the bolts turn. TelescopeYoke makes the moves
between the pictures, through `mount.py` and its limits, and keeps what it has
learned: how far each bolt turn moves the axis, the turns made, the rig's
own instructions and the history. KStars 3.8's source has what this needs:
- "Manual slew", in which Ekos never moves the mount and waits to be told the
  move is done (`PolarAlignmentAssistant::rotatePAH`);
- none of it on D-Bus, but all of it in the protocol of Ekos's own remote
  app (EkosLive): `polar_start`, `polar_slew_done`, `polar_refresh`,
  `polar_stop`, and back from it `azError`, `altError`, and
  `updatedAZError`, `updatedALTError` as the bolts turn. KStars can be pointed
  at a server on the same computer for it.

Found on the simulators on 19 December 2026 (`./ty ekospolar sim`, KStars 3.8.6; the mount
given an error, then its bolts "turned"):
- a small server on this computer is enough (about 120 lines, no new package): KStars signs in to it with any name;
- Ekos stops after each picture and waits for `polar_slew_done`; our moves and its view of the mount agreed;
- it was given 24' west and 15' low on the sky, and said azimuth -38.5', altitude -14.3', in 31 seconds.
  Its **azimuth is a turn of the base**, not an angle on the sky (24' on the sky is 38.5' of turn at 51.5° north);
  minus is an axis west of the pole, and a minus altitude is one too low. The two are not swapped in 3.8.6
  (KDE bug 523510, 3.8.2);
- the live figure followed three turns to within 1', each seen in 2 to 6 seconds, and a
  fresh measurement at the end agreed with it (+9.4' against +9.3');
- with no stars it sends an error of -1 and goes on trying; stopped, it says it is idle. One that stops sending
  has to be caught by us, by the time since its last figure.

Altitude came out 0.6 to 0.8' high throughout, about what the air's bending of the pole's light comes to: not settled which of
the two leaves it out.

**On the sky, 26 December 2026**: it ran on the real mount through EQMod, and read 5 to 10' from `polaralign.py` the same night; why, as far as
it is known, and the bolt guide built on it: [The bolt guide and True home](development/bolt-guide.md).

What was asked before that night: whether EQMod on the real mount is as steady between pictures, whether Dec
creep upsets it, and how the figure compares with `polaralign.py`'s on the same night. A fresh measurement always ends the job.

**Into what the bolts have taught.** `polar_bolts.json` keeps how far the axis's compass bearing
(east positive) and height moved for each turn, in degrees. Both are turns of the base, so the sizes
match Ekos's; its units are arcminutes, and its sign, on the simulator, is minus for west and for low, the same way round
as ours. Ekos's figure goes in as arcminutes / 60 with its sign kept, after one real turn has been measured
both ways and agreed, and marked as Ekos's.

Turns are learned from the live figure only once that is known. The measuring is
touchy whoever does it: a Dec shift of 36" in the middle picture reads as 10' of
polar error at 20° steps, so guiding and Dec creep are off while it measures.

**The mount's limits**, ours against what exists. Ours stay until each is shown held.

| Ours (`mount.py`) | Ekos or EQMod |
|---|---|
| 20° least altitude | EQMod's own floor, set and read back by `indimount.py serve`; Ekos Mount's altitude limit |
| The measured skyline | not EQMod's: home is behind the house, and it would stop the mount there (below) |
| 7.5 h from the meridian, either side | not held. Ekos's hour-angle limit, set to 2 h, let a GoTo to 4 h west go and tracked on there, and one to 5 h east (simulator, 29 December 2026): it is about a tube that should have flipped, and has no east side. EQMod has none. **Ours, in INDI's own telescope class (`TELESCOPE_LIMITS`): held for every program, on the simulator and, indoors, on the real mount (1 January 2027)** (below) |
| 40° from the Sun | none, by INDI's and KStars's source (29 December 2026). KStars warns in a window, only when the Sun itself is picked on its map. **The same change of ours holds it, on the simulator and, indoors, on the real mount (1 January 2027)** |
| The lock file; one command at a time; home recorded; pointing in doubt | none, by the same source |
| Tracking on after the program that asked for it has died | INDI's Watchdog driver parks the mount when its client falls silent, and KStars already sends it the heartbeat. To be tried on simulators: it parks past `mount.py`, and must be off before KStars is closed on purpose. It runs beside the INDI server, so it covers a dead laptop only where that server is on another computer ([each setup](development/night-from-a-chat.md#if-the-telescopes-own-computer-dies)) |

Ekos's altitude limit does refuse a GoTo below it (20° asked for, a place 13° up refused, the same simulator run).

**Both are written, in INDI's own telescope class** (30 December 2026), not the hour angle in EQMod as planned here before: every GoTo a client asks for and every position a
driver reports pass through that class, so one piece of code holds for any mount and any program. Past the hour angle a GoTo is refused, either side; tracking stops
at it in the west; a hand slew further out is stopped, except within 10° of the pole, where polar alignment turns the axis. Within the distance from the Sun, while it is up,
a GoTo is refused, and one whose path nears it is aborted, as is a hand slew. Tracking near the Sun is only warned of: stopped, a tube west of the Sun would have it drift in. The way
back is always open, and a park or a search for home is left to end. Both limits are off until set. The code, its tests and what is not shown: [offering to INDI](development/offering-to-indi.md#the-mounts-limits).
`./ty indimount serve` sets 7.5 h and 40° where the driver has them, reads them back and disconnects if they are not kept; with a driver that lacks them it says that only `mount.py` holds them.
**On the real mount since 1 January 2027**: both refused and stopped as they should (C11 of [the outstanding tests](development/ekos-sky-test.md)). The lock file and home in doubt are this observatory's own.

EQMod's horizon limits were tried on its simulator (`./ty indimount sim`, 19
December 2026), asked past `mount.py` as Ekos or PHD2 would: it refused a GoTo
under its floor, and stopped tracking once the tube was outside. It let a
fixed-rate slew from rest run on: its source never marks such a slew as one. `indimount.py
serve` gives EQMod the 20° floor as it starts, reads it back, and disconnects if it is
not kept: a GoTo below it is refused and tracking stops on reaching it, whichever
program asked. Shown on the simulator, not yet on the mount. The measured skyline is
not given to it: the pole, where the tube parks, is behind the house, and EQMod judges
where the tube is as well as where it is going. Its limits on a slew or GoTo under way
stay off, as they would stop the way out from below the floor too.

What that floor is worth, case by case. It is one limit, not the mount's safety, which stays
`mount.py`'s; Ekos is not given the mount to move until the last column is filled.

| Case | With EQMod's floor | Shown |
|---|---|---|
| GoTo to below 20° | refused | simulator |
| Tracking down to 20° | stopped | simulator |
| Fixed-rate (hand) slew past it | not stopped | simulator |
| A GoTo whose path dips below it | not stopped (left off on purpose) | not tried |
| Guide pulses near it | not known | not tried |
| Past the meridian, towards the tripod | no limit in EQMod; INDI's class, with our change: GoTo refused, tracking and a hand slew stopped | simulator |
| Home, behind the house | allowed: 51° up, and the skyline is not given to it | simulator |
| The link lost and found again | our `serve` sets it as it starts; a reconnect by another program is not known | not tried |

So the limits on where the tube goes may move to EQMod, which holds them
whichever program asks. Fixed-rate slews past the floor and the last row would still
need a check of ours first.

**Three kinds of limit, kept apart.** *Observing* (20° up, the skyline): what is worth
pointing at. *The Sun* (40°): always. *The mount's own clearance* (7.5 h from the
meridian): one figure standing in for where the tube, the camera and the leads
meet the tripod, which nothing models. It is to be a simple envelope measured on the
rig ([job 1](agents/owner-jobs.md)), not a 3D model.

**Who may move the mount.** `mount.py`'s claim covers every command of ours. PHD2,
Ekos and any other INDI client do not join it.

| Movement | Asked by | Held by |
|---|---|---|
| GoTo, home, centring, steering | our commands; Ekos's slew and centring behind our checks (`ekosmount goto`) centred one target on the sky on 26 December 2026, a long slew next | the claim, the limits, the lock (checked through the move too) |
| Tracking during a run | `shoot.py` | the hour-angle limit, checked as it runs |
| Tracking with no command running | the mount itself | nothing of ours: EQMod's 20° floor; nothing past the meridian |
| Guide pulses | PHD2 | the run that started it; left guiding after that run dies, nothing |

The middle gap is why EQMod's limits come before more checks of ours. Once EQMod has
carried whole nights, `mount.py` need no longer speak the handset's SynScan commands
to it (`indimount.py` imitates a handset so nothing above it had to change), and that
layer goes.

**Stacking.** New frames are stacked for pictures by Siril (`picture.py
--tonight`). A picture remade from kept data uses the stacks it has, and the
older of those are `restack.py`'s: used as they are, never made again. For the
science: brightness does not need a stack, as Photutils can measure each
calibrated frame; the nova search does, and gets it from CCDProc and reproject.
Nothing then needs `restack.py`.

**The science.** On the same frames Photutils showed, on 8 December, that
`starwatch.py --aperture`'s star widths were 1.5 times too large and that it had
taken noise for a star ([record](nights/2026-12-08/tabby-aperture-check.md)).
M31-P8's false candidates came from our subtraction's noise estimate. Two faults of
ours stay until the replacements take over: the Gaia scale is fitted afresh in each
batch, to whichever stars were measured in it; and a candidate is found by one
subtraction (`difference.py`, matched to the star shapes) and followed by a simpler
one (`forced.py`), so "seen again" by the second is weaker evidence than a second
detection. The order:
- **Photutils first, on Tabby's kept nights**: one fixed set of comparison stars, check
  stars, the sky's and the camera's noise in each error, a time for every point. The
  183M's provisional nights are measured again with it, once.
- **AstroImageJ for a transit**: the WASP-12 b frames through its own workflow
  before another transit is reported. `transits.py` keeps the planning.
- **STDPipe for finding and following**, one subtraction for both.
- **Lightkurve for Kepler and TESS light curves.** `archive.py` joins quarters at their
  edges, which takes out any real step there; its catalogue checks and questions stay.

**What planted stars prove.** `depth.py` and `difference.py` plant into finished
stacks: that shows what the search finds in a stack, not what survives calibration,
cleaning, rejection, lining up and vetting. `depth.py`'s 90% is 90% of the share
found among bright planted stars, not of all planted. Before any claim of what the
programme would catch, stars are planted into one field's raw frames and taken
through everything. Choosing
targets, vetting, planted stars, depth and follow-up stay ours. Old results are
kept, and those a known fault touches are
[marked](tabby-flagship.md#which-brightness-measurements-stand).

**Left as it is.** Cloud movement: EXIM needs a registration, a licence and
local processing, so only if the present forecast proves not good enough. The
schedule, landmark tests and stream are this project's own.

Then:

- Someone other than the author running it. Reports from other SynScan
  mounts come before any new feature.
- Recordings from real nights for this page: a GoTo-and-centre run
  (`--record` and `replay.py` are ready for it) and a focusing session. The
  animation at the top is the demo.
- More of the cameras' quirks moved into `config.toml` as other cameras are tried.

Finished pictures follow Siril's own workflow ([Picture workflow](picture-workflow.md));
no picture processing of our own is planned.

Later, if people ask for them:

- Raspberry Pi or other small computer strapped to the telescope.
- Controls on the web page, behind a login.
- Other people's rigs joining a relay by themselves, from the Welcome screen. A chat asking a real telescope is built and used
  ([how](chat.md)); the public way in, to ask and to operate, is built and closed: a telescope will get its own key with
  `./ty chatlink join`. Next: made ready in every part, then the owner decides when it is opened and submitted to [Claude's and ChatGPT's directories](development/public-directories.md).
- A whole night on a **real** telescope begun from an ordinary chat, no coding agent running ([the design](development/night-from-a-chat.md), agreed 30
  December 2026): built, and done whole from Claude and ChatGPT in a browser on the pretend telescope
  ([31 December](validation.md#31-december-2026-whole-pretend-nights-from-browser-chats)). On a real telescope the code allows it, permitted and armed;
  next are [the first moves](development/night-from-a-chat.md#the-first-moves-on-a-real-telescope), then `./ty nightsetup` under the real sky. Still to build: arming from a button in the application.
- Letting an agent request a move over MCP, carried out only after a person
  approves that exact move (designed in `docs/agents/safety.md`, not built).
- The MCP server moved onto the official MCP Python SDK, once people beyond the author rely on it. Today's hand-written one speaks the protocol directly to avoid a dependency;
  the telescope logic stays in `agent.py` either way.
- The agent scenarios in `evals/` run with a real model in the loop.

Already have an observatory that works? [The companion](companion.md) watches its night from the frames it saves and PHD2, and says what went wrong and why, without touching it.

Not planned: ASCOM's Windows-only COM interface (Alpaca reaches the same drivers: a mount, camera, focuser and filter wheel through Alpaca are built and tried on simulators only, [Mounts](mounts.md), [Hardware](hardware.md)), mobile apps, a React front end, cloud services, Docker images, plugin systems, a sequencing language. Bigger
projects (NINA, KStars/Ekos) do those well; this one stays small, readable,
and aimed at ordinary SynScan gear.

## Setting up someone else's telescope

Wanted: someone with a telescope, a laptop and Claude Code or Codex clones this, says "help me set up TelescopeYoke for my
telescope", and is taken to their first picture. What there is: `./ty onboard` (the steps, how each is known, what was found, what
they want), the `first-night` skill, the Welcome screen where they confirm it, and [the steps every agent follows](../AGENTS.md#setting-up-someones-telescope).
Given cold to a fresh Claude Code in a clean container on 30 December 2026, it reached the demo unaided, and more that evening: kit it cannot drive, an Ekos rig, Codex, one agent taking over from another, and clean Windows with both ([the trials](development/newcomer-trial-2026-12-30.md)).

| Step | Waits for |
|---|---|
| The same indoors with a real telescope and a screen, on a clean computer: an Ekos owner first, whose KStars must be as it was afterwards ([the plan](development/set-up-on-real-kit.md)) | the owner's kit free; for the Ekos owner, a kept system with KStars set up; for Windows, its clean system |
| **Working through N.I.N.A. on Windows**, as through Ekos on Linux: the person keeps their sequence, focus and plugins ([the plan](development/nina.md)) | a N.I.N.A. with simulators on the test computer first |
| Asking about the telescope from an ordinary AI chat ([`./ty chatlink`](chat.md)), offered in the services list and on the Welcome screen | the public relay being opened (a telescope can then get its own key: `./ty chatlink join`). Real Claude and ChatGPT chats have used it since 30 December |
| Someone else's telescope | someone willing; offered to the public only after the two above and the move to Ekos |
| Ekos the one place their equipment is kept: its telescope, camera, filters and skyline used as they stand there, not copied into `config.toml` (today they are read, offered, and a difference is said) | the [move to Ekos](#handing-work-to-established-software) |
| Ekos profiles made or chosen for them, and the checks that still ask for a SynScan handset or Altair's library asking INDI instead | the [move to Ekos](#handing-work-to-established-software): written before, it would be written twice |

## On hold: Learned bolts

The owner, 30 December 2026: the move above is the priority, and Learned bolts (which polar bolt to turn, and how far, learned from the mount)
waits until it is complete, step 5 included. It is written, passes its tests and is not sent. [Its handover](development/learned-bolts-handover.md)
has the code, the results, what is still to do, what the diagrams are to be, and the plan on the mount.

What is not on hold with it, as each stands alone ([where each is](development/offering-to-kstars.md#where-each-piece-stands)): Spoken, which is with KStars for review; Drift; True home; and two
faults of KStars's own, mended and tested, waiting for the owner's word to send (the southern triangle and the correction's timeout).

## Who borrows the camera

From the code, 29 December 2026: every script that opens the imaging camera itself. (`gearcam.py` was listed here by mistake: its camera is the
security camera.)

With `backend = "ekos"` every script that opens `camera.Camera` gets Ekos's finished files with no change of its own, one frame asked for at a
time. Every script here was run so on simulators on 30 December 2026 (`./ty ekosshoot`, parts `others`, `tests` and `darks`), and Ekos was left
idle after each. It has no cooling and no binning of its own. Where the table names something better than one frame at a time, it is still the aim. Our own ways stay until the real camera has shown theirs.

| Script | What it wants a frame for | On Ekos's frames | Better, where Ekos or INDI has it |
|---|---|---|---|
| `shoot.py` | the night's frames | works ([below](#ekos-capture-on-simulators)) | |
| `calibrate.py` | darks, bias, flats | darks taken at the frames' own settings, and the next frames find the master. Bias refused for this camera, as before. Flats through a filter not run through `calibrate.py` itself | `ekoscapture.calibration` takes a set as one sequence |
| `mount.py` (centring, sync), `solve.py` | one frame to solve | works, before and in the middle of a run | Ekos's Align |
| `focus.py`, `refocus.py` | focusing | Ekos's Focus in the KStars already open, the camera not handed over; `--check` works. `focus.py --auto` whole: runs in the demo on Ekos's own simulators | in use |
| `snap.py`, `liveview.py`, `skywatch.py`, `corners.py`, `collimation.py` | a look | works | |
| `planet.py` | short frames in a burst | works, about a second a frame: too slow for a sharp planet | a video, below |
| `camera_test.py` | timing, gain sweep | works. Its tests of the cooler, the offsets and the readout speeds are refused in words | |
| `darktest.py` | darks at several temperatures | refused in words: Ekos gives frames, not the cooler | |
| `lucky.py`, `moon.py` with video | video | refused in words | INDI's own video stream, or Altair's library in time of its own: a real limit, as Ekos records video only as its own job |
| `polaralign.py`, `polaris.py`, `landmark.py`, `horizon.py`, `steer.py` | a look, then a move | they use only `frame`, as those above do; asked near the pole, `polaralign.py` and `polaris.py` refused for reasons of their own and took none. A look of 2 ms by day is under what INDI's pretend camera can do | Ekos's polar alignment, already |
| `readiness.py`, `emergencypark.py`, `schedule.py` | no frame: the sensor's temperature, and the warm-up | they know the camera is held by `./ty indicam night`, and end that hold, which closes Ekos and warms it slowly | |

## Ekos Capture, on simulators

KStars 3.8.6, INDI's simulators and PHD2's own, 29 December 2026. Nothing of ours asks the camera for a picture. The pretend sky and PHD2's pretend
star are not joined, so a dither is shown asked for and settled, not seen in the pictures.

- **Frames turned down are taken again.** Under a pretend cloud three of 13 were turned down by `shoot.py`'s own rule (`stacking.judge`), and
  exactly three more were asked for.
- **Ekos does not count what is on disk** when a sequence is loaded over D-Bus; only its Scheduler does that. We ask for what is owed.
- **Ekos says it is idle for a moment between two jobs** of one sequence: the end is that and no job left.
- **A refocus that falls due under cloud ends the sequence**: Ekos finds no stars, tries three times and aborts. The cure in Ekos is
  [a refocus that waits for the stars](development/ekos-sky-test.md).
- **A stop comes before going on.** Ekos calls a failed refocus and a person's stop both "aborted". It is gone on with only when Capture says a focus
  ended it and Focus, heard, never said it was told to stop; anything else stays stopped. Tried against a caller that always wants to go on:
  Capture's Stop in mid exposure and during a refocus, Focus's own Stop, and our stop all held; a refocus that failed under cloud was gone on with.
  The words are Ekos's English: in another language every end is a stop.
- **The camera gone and back**: after 30 s Ekos went on by itself. After 95 s it had not; asked again twice by us, all the frames came.
- **PHD2 must be named in Ekos's profile** (`guidertype` in `userdb.sqlite`). `setGuiderType` over D-Bus is not saved, and Ekos then pauses PHD2
  for every download, as it does its own guider: 56 pauses and one dither that reached PHD2 in the first whole night, 3 and 14 since. The real
  install's profiles are for focusing and name none: to be set before Ekos images with PHD2 on the telescope.
- **`shoot.py` on Ekos's frames** (`--part shoot`, 29 December), unguided and with no re-centring: eight frames of eight; stopped at Ekos's window it
  ended and started nothing; with the camera gone 30 s Ekos mended itself, and gone 75 s `shoot.py` opened it again, all seven frames taken both times.
  Not shown: dithers and moves in the middle of such a run, a filter change, the real camera.
- **KStars asked to quit during a sequence stayed**, and outlived its run: Ekos is stopped first.

**A night's run by `shoot.py`, 30 December 2026** (`./ty ekosshoot`, `scripts/ekosshoot.py`). Its own code, unchanged for the test, with settings of its own, on a sealed network: Ekos's
frames, INDI's pretend mount, camera and focuser, a pretend wheel, PHD2's own guiding of that mount and ASTAP really solving. Unlike the night above, sky, mount and guider are joined,
so a move is looked for in the pictures. In every part the mount and the focuser are watched, and must not move in an exposure.

- **Guided and dithered:** 10 frames of 10, each covered by guide frames from end to end and begun after settling; three dithers of 14" to 30" in the pictures, none over 0.2" otherwise.
- **Filters in turn, with their focus offsets:** L, Ha, L, as the wheel says; the focuser went by Ha's offset and back.
- **Focused again as the stars widened:** 4.0 pixels to 5.9, Ekos's Focus in the same KStars, 4.0 after; 24 frames of 24.
- **Cloud, stopping, being killed:** three frames turned down and taken again; `./ty run stop` and a stopped job leave Ekos stopped; after a kill the next run ends what was left running and takes its own.
- **Darks matched:** taken through Ekos by `calibrate.py`, found by the next frames by what their headers say.
- **The camera held cold as a night holds it** (`./ty indicam night`): cooled, Ekos opened, 12 frames of 12 with the camera lost after the third and cooled again, then three more within half a degree of
  the target, and warmed. What starts it is new: until now nothing opened, cooled, held and warmed the camera for a whole evening on Ekos.
- **Dithers by a small GoTo, and a plate solve every few frames:** each dither in the pictures (0.5' to 2'), 9 frames of 9; re-centred every three frames.
- **A drift taken back:** the telescope slipped 10' twice; the pictures stood 10' and then 20' off, the run saw 33% of the frame, went back, and the last four were 0.3' from the target.
- **Across the meridian:** 60 guided frames of 60. The first re-centring after it swung the tube over, solved and centred there, and PHD2 calibrated again; the pictures are half a turn round and within 0.3' of the target
  before and after. Ekos's own flip is not used: `shoot.py` has none to hand over, as its GoTo does it. A second run took 40 of 40. In the first, five pictures had the guide chip's exposure in their header (two of 40 in the second), [a fault of INDI's own](development/offering-to-indi.md#a-frame-that-says-anothers-exposure-found-30-december-2026-not-begun) for cameras with a guide chip; all the others say guided.

Found by it, and mended:
- **Frames from the far side of the meridian could be lined up wrongly**, with any camera: nine chance matches of 300 stars passed as a fit, so the picture was not tried the other way up, and a drift of 31% was
  "seen" and put right. Few matches among many stars now have the turned picture tried too (`stacking.line_up`; 289 matched).
- **A camera that fails three exposures** is called "aborted" by Ekos, as a person's stop is, and would have ended the night. It is a camera error now, as with our own capture, and the run goes on or recovers as it does for one.

Not shown: the real camera, wheel, focuser, guider and mount together ([S12](development/ekos-sky-test.md)), a night's length.

## Ekos Scheduler, on simulators

KStars 3.8.6, INDI's simulators and PHD2's own, 29 December 2026 to 1 January 2027, through `ekosscheduler.py`. No real telescope has been driven by it.

**Who does what.** TelescopeYoke decides the targets, their order, how many good frames each is owed and when a target's time is over; it judges
every finished file, watches the sky, puts a better target first and says when to stop. Ekos's Scheduler does the slew, focus, centring, guiding, order,
exposures and waiting. It is given its own files (`.esl`, `.esq`) over D-Bus and told to start or stop; KStars's MCP server offers the same
three orders and no more. Patrols, star watches, focus checks and the sky watch are not imaging steps and stay in `schedule.py`.

**The night's folder is the record.** Ekos counts the frames in it by filter and exposure, so a list loaded again goes on where it was: after a change of plan, cloud, or KStars
or our session starting afresh. A frame turned down raises the number asked for by one.

**What it showed** (4 s frames; a target's slew, focus, centring and guiding took Ekos about a minute):

- **A better target breaks in.** Three frames into the first target a "nova" was put first. It had its three frames, and the first went on from its fourth, before the second.
- **Two filters and their counts, with frames turned down.** Under a pretend cloud 4 frames were turned down and taken again: each target ended with exactly the good frames asked for,
  7 L and 4 R, 4 L, 3 L. Ekos calls a target complete by its own count, so one short of good frames is given back at once, ahead of the lower ones. Under cloud nobody has
  noticed, that is done once and then the others have their turn.
- **Cloud.** On the sky's word the Scheduler and Capture stop, the mount tracking and not parked; after it the target went on to its count, nothing lost.
- **A target for later** was waited for 5½ minutes without parking, its first frame 80 s after its time. Ekos starts nothing else in the ten minutes before one, even where it would fit: up to
  ten minutes lost for each start time given, so a time is given only to what needs one.
- **A camera lost**, disconnected in INDI and connected again by nobody else: two minutes on it was still disconnected, Ekos on the target with no frame coming. With none for a set time (10 minutes and the exposure; 150 s in
  the trial) our watch gives the list again; Ekos then connected the camera as it started and the target went on. A camera really gone from USB is not shown by this (C9).
  **The cause, in KStars's source:** on the loss its Scheduler goes through its startup again, but its INDI step still stands at "ready" from before and does not look, so the startup is over at once and begins
  again, round and round, and no device is asked to connect. The connection-loss code it has is called only when D-Bus fails, and would disconnect every device and stop Ekos.
  **Mended in KStars**, on a branch of its own, not offered yet ([where it stands](development/offering-to-kstars.md#where-each-piece-stands)). With it and our watch left out (`sim --part reconnect`): the camera connected
  again in 3 s and the focuser, lost later, in 4 s, the camera staying connected meanwhile; 7 frames of 7, none twice; stopped as the camera went, nothing was connected or started. KStars 3.8.6 had not
  connected the camera in 120 s, nor had their master of 29 December without the change; with it, 4 s, 3 s and 7 of 7 again. A device that never comes back now ends in KStars's own shutdown, where it only stopped. A camera whose device goes from INDI altogether and comes back, as a cut of its USB power should look (`ekoscold.py sim`), is another matter: 3.8.6 connects that by itself and goes on, and so does the changed one.
- **KStars killed** in mid target: a new KStars and a new session of ours, given only the folder, went on from the 4 good frames it had to the 8 asked for, none lost or taken twice.
- **Stopped in KStars** with our loop still running: the loop ended and did not start it again, nor did a new session or a change of plan. With the stop taken back it went on to its count; then it parked, asked to.
- **PHD2 must be the guider named in KStars's equipment profile**, not only chosen over D-Bus: at each start Ekos takes it from there, over what `kstarsrc` says. With "internal" there it pauses PHD2 for each
  download, as it would its own guider, and one dither of about 37 went to a paused PHD2 and never settled. This rig's own profiles (`TY focus`) say internal: to be changed before Ekos guides a night.
- **Auto star must be on in Ekos's Guide.** In a fresh checkout, a profile's first use sent PHD2 to the middle of the picture as guiding began, and it lost its star: 187 of 207 guide frames, and 165 of 185 on a second
  new profile; in a profile used before, none. The Scheduler asks for Auto star, but Ekos takes that only with its own guider. With it on, from a new clone by the written steps: 0 of 111. The part had passed all the
  same, as Ekos says "guiding" and takes pictures on without a star, and does not dither: it now counts PHD2's lost frames. This rig's profiles have no setting for it, and KStars's default is off.
- **The command for the real telescope** (`./ty ekosscheduler night`, 1 January 2027), tried on a pretend EQMod, INDI's camera and focuser and PHD2 (`sim --part kit`), 15 minutes: 110 good frames of a
  target on both sides of the meridian, where the list was given again half a degree past it and Ekos centred it afresh; then a second target; 114 dithers; the star lost in none of 218 guide frames. Told its floor was above
  the target, it stopped the night and the mount, and Ekos did not start again. That EQMod has none of our limits in it, so the driver's own were not in the trial. What it put right first:
  a position angle of -1 meant "none" in KStars 3.8 and makes a newer one wait for the camera to be turned by hand (now -181); a frame whose header gives another exposure than asked for was never counted, and the list
  was given again without end (now turned down and asked for again); the night's end did not know that a command of Ekos's holds the mount, and gave a step 30 s to stop, where a KStars that will not close takes 20 by itself (now a minute).
- **Slack in RA's gears** (0.35°, as the real mount's), with the driver told nothing of it: PHD2 calibrated while the tube stood still and the motor tracked. It learned RA at three times its rate and the wrong way round, called that
  complete, and drove its star off; and it kept that calibration for the next run. So the driver has to take the slack up (`[mount] ra_slack`, EQMod's own setting), and `phd2.py` now has a kept RA rate that cannot be the mount's calibrated again.
  With the driver told (`sim --part slack`), the same night passed: both sides of the meridian, PHD2 calibrated from nothing, 114 dithers, the star lost in none of 242 guide frames, the slack run through 9 times.
- **The meridian is left to Ekos** (1 January 2027, evening). Until then our command gave the list again half a degree past south, as Ekos's own flip knew nothing of our limits; the driver now holds them, and the command
  refuses to start without. Same pretend night, 0.35° of slack, the driver told of it: Ekos flipped the mount, centred again and had PHD2 guiding 45 s after it stopped for the swing; 110 good frames on both sides, 111 dithers, the star lost in none of 226
  guide frames. On EQMod without our one-line change, told of the slack all the same (`sim --part before`): PHD2 learned RA at three times its rate and the wrong way round before the meridian was reached, one frame was
  taken and the star driven 180 pixels off; stopped there, so that driver's flip was not seen. An earlier go was cut short by the trial's own rule (300 s without a frame, on a busy computer), now 480 s.
- **Not in it**: a real cooler, the measured skyline (left out, as the pretend sky is not ours), a refocus inside a sequence (Capture's trial has it), a night longer than a quarter of an hour.

**A stop is a stop.** `./ty ekosscheduler stop FOLDER`, or the Scheduler stopped in KStars, ends the night's imaging until `clear FOLDER`: the word is kept in the night's
folder, so neither the watch, the end of cloud, a change of plan nor another session starts it again. Ekos says in its log when it ends by itself (the list done, devices it could not
connect); an end it says nothing about is taken as a person's. Capture stopped alone is not a stop: by its source, not tried, the Scheduler takes that as a failed target and tries again.

**Ekos's settings that are not ours**, set in `ekosscheduler.SETTINGS` and in each list:

| Ekos, as it comes | Here |
|---|---|
| parks on a weather alert | off: rain and cloud only warn (the owner, 26 December 2026) |
| closes INDI at the list's end, with the camera cold | off: our night's end warms it first |
| parks when the next target is over 5 minutes off | 24 hours: it waits, tracking. Its settings window allows 100 minutes at most and would write that back if it is opened and saved |
| parks and closes down when the next target is hours off; start and end lists of its own | off |
| forgets PHD2's calibration at a target | off |

**What Ekos lacks for this, and where it belongs**

| Missing | Belongs |
|---|---|
| Changing one target while the list runs: it is stopped, loaded and started, which costs the exposure in hand and a new focus and centring | ours, as it is; only the order to do so is needed |
| A count of frames *and* a finish time: a target has one or the other | ours: `until` is watched here |
| A target completed on frames that are no good | ours: what is good is this observatory's rule |
| A start more than 500 s past drops the target for good | ours: a passed start is written "as soon as possible" |
| Waiting without parking, as a choice of its own rather than a long lead time | KStars, if the lead time proves not enough on the real mount |
| Why a sequence ended: a refocus that failed and a person's stop are both "aborted", told apart here by Ekos's English log | KStars: a reason with Capture's status. Not written yet |
| Polar alignment asked for over D-Bus; it is only in the remote app's protocol | KStars. It no longer waits for the bolt guide, which is [on hold](#on-hold-learned-bolts) until this move is done |
| Connecting a camera again that was lost while the Scheduler runs: it asks INDI to connect devices only as it starts | KStars: written, tried on simulators and passed on the cold camera (C9, 30 December), offered once the owner has tried it and says so; until it is in the KStars we run, our watch for a target with no frame coming, which starts it again |

**Before it runs a real night**: the camera held by INDI all session (order, 1); every mount limit shown held, as Ekos does not pass through
`mount.py` (2); `shoot.py`'s runs through Ekos Capture (3). And one of its own: on a lost device Ekos disconnects INDI's devices and connects them again, which
on a cold camera did not end its cooling with our changed KStars (C9, 30 December, [go 7](development/cooler-plunge.md)); and PHD2 named as the guider in this rig's KStars profile, with Auto star on.

**What of `schedule.py` goes, and when.** Nothing yet: each goes, with its tests and docs, when its line is shown on the real kit.

| Ours | Goes when |
|---|---|
| Starting an imaging step, its wait and its time limit (`prepared`, `backstop`, in `run`, for `shoot.py` only) | one night's imaging steps run by the Scheduler, in order and on time |
| `after_cloud`, `still_to_do` | an imaging target stopped by real cloud goes on to its count |
| `add_blocks` | one target in two or more filters reaches its counts in one list |
| `achieved`, `combine`, for imaging steps | the night's report and its stack are made from the Scheduler's folder |
| `extend`, for imaging steps | a count raised in mid run is taken up |
| `choose_step`, `fill`, `replan`, `defer` | they stay: they choose what to observe. What they give out becomes a list for Ekos |
