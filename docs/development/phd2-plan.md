# Guiding through PHD2: the plan and the first findings

16 December 2026. Why: on the night of 16 December the project's own
guider (`guider.py`, 3,055 lines, with `guidecam.py` 1,124) lost about a
third of the guided time to its own calibration and recovery (calibrating
on a tube still moving after a pole swing, a check that lost its star, a
full recalibration on every mosaic panel, a 10-minute Dec re-measure),
none of it a fault of the mount. Every one of those is a problem PHD2
already solves. AGENTS.md ("Established solutions first") says to use the
established tool and automate it; this is that, for guiding.

The rule taken from it (the auditor, agreed): **integrate before extending,
extend before reinventing.** The native guider stays until PHD2 has guided
whole nights on this rig; the daylight fixes to the native guider
(`docs/agents/owner-jobs.md`, "The native guider: only if PHD2 cannot be used") wait unless PHD2
cannot be made to work.

## What is already here

- PHD2 2.6.14 in `~/.local/opt/phd2` (`phd2` on the path), with its own
  INDI client library.
- `phd2.py`: TelescopeYoke's side, through PHD2's event server (start,
  settle, dither, pause and resume round a GoTo, lost-star restart, the
  guiding figures in each frame's header). `[guider] backend = "phd2"`
  selects it. Tried only against a pretend PHD2 (`simulator.PretendPhd2`),
  never the real one (`docs/autoguiding.md`, "Through PHD2").
- INDI 1.9.9 from the distribution, with `indi_altair_ccd` and
  `indi_eqmod_telescope`.

Two things stand in the way: the guide camera, and the mount's one port.

## 1. The guide camera (Altair GPCAM MT9M034M, USB 16d0:0b2a)

Only an old Altair library opens this variant: `libaltaircamlegacy`
(`vendor/altair-legacy/libaltaircamlegacy.so.1.24.11330`, SDK
24.11330.20180315, from the Open Astro Project, which shipped it in
oaCapture 1.6.0 to restore cameras Altair's later SDKs dropped). The
current library does not list it; INDI's driver uses the current one, so
INDI cannot see the camera (also reported on the INDI forum, 10 April 2019,
for this USB ID; the 0547:b121 variant works). PHD2's own legacy Altair
loader (`cam_altair.cpp`, `LoadLegacy`) is Windows-only.

### Findings (16 December 2026, read-only: no camera or mount touched)

**Symbols.** `indi_altair_ccd` imports 58 `Altaircam_` functions. The
legacy library exports 132 (and the same again as `Toupcam_`). Missing
from it, 5:

| INDI 1.9.9 calls | What the legacy library has | Where INDI uses it |
|---|---|---|
| `StartPushModeV3(h, data_cb_v3, ctx, event_cb, ctx)` | `StartPushMode(h, data_cb, ctx)`: its callback gets a `BITMAPINFOHEADER`, not `AltaircamFrameInfoV2`, and there is no event callback | starting the camera (line 994): every capture goes through it |
| `PullImageV2(h, buf, bits, info)` | `PullImage(h, buf, bits, &w, &h)` | reading a frame (lines 2492, 2507) |
| `PullStillImageV2(h, buf, bits, info)` | `PullStillImage(h, buf, bits, &w, &h)` | still frames (2578, 2593) |
| `AwbOnce`, `AbbOnce` | `AwbOnePush`, `AwbInit` | white and black balance (1535, 1543, 1631): colour cameras only; this one is mono |

**Structures** (headers, kept locally in `manuals/altair-legacy/` (ignored by git): `altaircamlegacy.h`, from
openastroproject/openastro `ext/libaltaircamlegacy`, version 30.13010;
`altaircam-indi-1.9.9.h`, from indi-3rdparty
v1.9.9): `AltaircamModelV2` is field for field the same (name, 64-bit
flag, maxspeed, preview, still, maxfanspeed, ioctrol, xpixsz, ypixsz,
res[16]); the legacy `AltaircamInstV2` is the same layout as
`AltaircamDeviceV2` (two 64-char names and the model pointer);
`ALTAIRCAM_MAX` is 16 in both. Every other function INDI imports has the
same signature in both headers (only argument names differ).

**Caution.** The legacy header found is version 30.13010, the library
here 24.11330: older still. The header declares `PullImageV2`, which this
library does not export, so the header is not an exact match for it. The
layouts above should be confirmed against the library itself (indoors:
one `EnumV2` call, the model struct's bytes read back) before anything is
built on them.

### Two ways to bridge it, compared first

INDI 1.9.9's `indi_toupbase.cpp` has a commented-out
`StartPullModeWithCallback` start just above its `StartPushModeV3` one
(lines 980-1003), and pull-mode frame handling elsewhere (lines 1618,
2734). `guidecam.py` already captures with `StartPullModeWithCallback` on
this camera. So before the shim: (a) the shim, keeping INDI's driver
unmodified; (b) a small patch to that driver putting its own pull mode
back, the capture path already proven on this camera. Whichever is the
smaller reliable change wins. Either way:

- `StartPushModeV3`'s event callback is not ignored: exposure done,
  errors, timeouts and the camera unplugged must still reach INDI.
- No invented sequence numbers or timestamps: frame info carries only
  what the legacy SDK gives, with its validity flags clear for the rest.
- The legacy library stays apart from the 183M's.

### Chosen: the shim, built (16 December 2026, no camera touched)

Compared: a patch to the driver's pull mode would still need
`PullImageV2`, which the legacy library lacks, and a rebuilt INDI driver;
the shim needs neither. The driver already has a whole pull path
(`eventPullCallBack`: `EVENT_IMAGE` then `PullImageV2`) and switches to
`StartPullModeWithCallback` itself after a mode change. So the shim
(`indi/altair-legacy/shim.c`, about 60 lines) makes `StartPushModeV3`
start the legacy pull mode with the driver's own event callback: every
event (image, error, disconnected, timeout) reaches the driver as the
library sends it, frames come through the driver's own pull code, and
the data callback is never called. `PullImageV2`/`PullStillImageV2` give
the width and height the legacy calls return, with flag 0 (no sequence
number or time claimed); `AwbOnce`/`AbbOnce` answer not supported.

`indi/altair-legacy/build.sh` builds it, runs its test against a pretend
legacy library (events passed through, failures kept, nothing invented,
the data callback unused), checks that all 58 calls the system's
`indi_altair_ccd` imports are now provided, and makes
`build/bin/indi_altair_legacy_ccd`: the unmodified driver with the legacy
library and the shim for it alone. Not yet tried on the camera: step 1
(the `EnumV2` layout) and step 4 wait until the guider has let go of it.

### The route (daylight, indoors first)

1. Confirm the `EnumV2` model layout on the real library, indoors, with the
   camera on its own (nothing else holding it).
2. A small shim library (C, about 100 lines) giving the 5 missing calls
   over the legacy ones: `PullImageV2`/`PullStillImageV2` fill
   `AltaircamFrameInfoV2` (width, height; a sequence count; the time) from
   `PullImage`/`PullStillImage`; `StartPushModeV3` starts `StartPushMode`
   with an adapter that turns the `BITMAPINFOHEADER` into a frame info;
   `AwbOnce`/`AbbOnce` return "not supported" (mono).
3. Run the system's unmodified `indi_altair_ccd` against the legacy
   library and the shim, for that driver only (`LD_LIBRARY_PATH` to a
   folder whose `libaltaircam.so.1` is the legacy library, the shim
   preloaded). Never replace the system `libaltaircam.so`: the 183M uses
   it.
4. Indoors: INDI sees the camera, takes frames at set exposures and gains.
   Then PHD2 connects to it through INDI and loops frames.
5. A clear night: PHD2 guides with it, compared with the native guider's
   figures from the same night (RMS each axis, jumps over 12", minutes
   lost to calibration).
6. If it works, it is offered upstream as a small separate project (the
   legacy library's licence checked first: it is closed and x86 only).

If step 1 or 3 shows the gap is not small, the next places to look are
older INDI Altair drivers (a closer match to the 2018 SDK), then a
minimal INDI driver round the code `guidecam.py` already has; a guide
camera INDI already supports is the last resort and a purchase (the
owner's decision).

## 2. The mount's one port (EQDIR USB lead)

One program can hold the serial port. Today TelescopeYoke holds it
(`mount.py`, `direct.py`) for GoTos and pulses. The established
arrangement is INDI's EQMod driver as the one owner of the port, with
PHD2 (pulse guiding) and TelescopeYoke (GoTo and the rest) both its
clients. That also opens other mounts without writing drivers for them.

### What TelescopeYoke's own mount code does that would sit on INDI

To be checked one by one against EQMod's own features before any change
(none of these may be lost; AGENTS.md "Safety invariants"):

- The limits and refusals: 20 degrees altitude, 7.5 h from the meridian,
  40 degrees from the Sun, the example-site refusal, the handset or
  recorded home before any move.
- The motion lock (`MOTION_LOCKED`) and one mover at a time
  (`Mount.may_move`, `MOUNT_IN_USE`).
- The dry run before every move, and stop always allowed.
- Pointing corrections and plate-solve centring (`mount.last_solve()`,
  `solve.py` with ASTAP).
- Home, `sethome`, `truehome`, `findhome`; park.
- The pole swing (meridian flip), and the Dec direction watched by a
  person before the first GoTo without a handset.
- The Dec creep assist (`mount.py drift`, `shoot.py --assist`).

Both TelescopeYoke and PHD2 will be INDI clients, so TelescopeYoke's
refusals no longer stand between every command and the mount by
themselves: what PHD2 can send (pulses only), and what limits EQMod
itself enforces, are worked out before real mount control moves to INDI.

### Read against EQMod's source (16 December 2026, indi-3rdparty v1.9.9; no mount touched)

**Where it plugs in.** `mount.py` never drives the motor board itself for a
GoTo: it speaks the SynScan handset's serial commands, and `direct.py`'s
`DirectHandset` answers them over the board (`K h L e z r T M P`). So the
INDI route is one more answerer, an `IndiHandset` giving the same answers
from EQMod's properties (`r` to `EQUATORIAL_EOD_COORD` with `ON_COORD_SET`
TRACK, `e` from it, `L` from its Busy state, `T` to `TELESCOPE_TRACK_STATE`,
`M` to `TELESCOPE_ABORT_MOTION`, `P` slews to `TELESCOPE_MOTION_NS/WE`).
Every refusal in `mount.py` sits above the handset and stays where it is,
for every command that moves. The commands that reach the board directly
(`directions`, `jog`, `findhome`, the Dec creep's rate) are refused under
INDI until each has its EQMod equivalent: `TRACK_CUSTOM` rates for the
creep, `SLEWSPEEDS` and the motion switches for a jog.

**What EQMod has of ours, and what it does not:**

| TelescopeYoke | EQMod 1.9.9 |
|---|---|
| 20 degrees minimum altitude, the measured skyline | horizon limits (built into the system's driver): an az/alt table checked before a GoTo and, if asked, a stop when tracking or slewing goes below it. Our `cache/horizon.json` with the 20 degree floor can be written as its table: a second check in the driver itself, also against PHD2 |
| 7.5 h from the meridian | none (only `TARGETPIERSIDE`, which can force a side). Ours stays, and needs a watch while tracking, since the driver will not stop at it |
| 40 degrees from the Sun | none: ours stays |
| motion lock, one mover, dry run, example site | none: ours stays, in `mount.py` above the handset |
| backlash | `USEBACKLASHRA/DE`, `BACKLASHRA/DE` (its own) |
| park, home | `Park`/`UnPark` with park encoder positions; it assumes the motors were switched on at home (pole). Our `sethome` maps to its park position: to be worked out on the simulator |
| plate-solve centring | `ON_COORD_SET` SYNC (and its alignment module) |
| pulse guiding | `TELESCOPE_TIMED_GUIDE_NS/WE`, `GUIDE_RATE`, `PULSE_LIMITS` |

**Two things to settle before real mount control moves to INDI:**

1. `indiserver` 1.9.9 listens on every interface (port 7624; it has no
   option to listen on 127.0.0.1 only), and any INDI client on the home
   network could slew the mount, around every refusal of ours. AGENTS.md
   (safety invariant 2) rules that out. A firewall rule keeping 7624 to
   this computer needs root (the owner's), or a newer indiserver.
   Checked 16 December 2026: the installed indiserver, started for a
   moment on a spare port with the CCD simulator, listened on 0.0.0.0.
   Its only loopback setting is compile-time (`SSH_TUNNEL`, binding
   `INADDR_LOOPBACK`); INDI's master branch of that day (a765801) is the
   same, with no runtime option. The firewall's state could not be read
   without root. Preferred, when real mount control moves to INDI: one
   persistent firewall rule (the owner runs it once), not a custom INDI
   build to maintain. Not a blocker for the simulator work.
2. Besides pulses, PHD2's calibration assistant can slew the mount through
   INDI. It is a button a person presses, but the horizon table in the
   driver is then the only limit in its way; worth knowing, not a blocker.

EQMod has its own simulator (`SIMULATION` on), so `IndiHandset` is built
and tried against the real EQMod driver with no mount attached (rule 4
of the safety invariants: the demo first).

**Built and tried on that simulation (16 December 2026):** `indimount.py`
(`IndiHandset`, `link = "indi"` in `mount.py`). `./indimount.py sim` starts
indiserver with EQMod on port 7698, switches simulation on and points its
port nowhere before connecting, and drives it through `mount.Mount`, so
every check of `mount.py`'s runs: the site given and checked, a GoTo 0.2'
from its target after 9 s, tracking on after it, a fixed-rate Dec turn
and its stop, `mount.py`'s stop, park. All passed. The motion review's
points taken: each setting waits for the driver's own answer to it (a late
refusal is seen); a stop with one part refused is a refusal unless the
driver says nothing moves; slewing counts the motion switches too; a
driver left in simulation does not answer as a mount. Still open before
the real mount: the network port; `indi_dec_sign` (on the simulator plus
lowered the Dec reading, east of the meridian); EQMod's park position is
taken as home by mount.py's at-home checks, so it must be set to the pole
home; the slow rates (the Dec creep, `shoot --assist`) are refused, not
mapped; directions, jog and findhome need the board and are unavailable.

**ChatGPT's audit of c1fe326 (partial pass), taken the same night:** the
side of the pier is used only when the driver reports it, never guessed
from the hour angle on a real mount; a missing state or motion property
counts as moving; an INDI stop first tells PHD2 to stop (`stop_capture`
through its own server: its pulses reach EQMod without passing through
`mount.py`); `phd2.py` stops PHD2 and ends a guided run while
`MOTION_LOCKED` is there, checked before each guide start and in each
settle; the simulator uses its own `INDICONFIG` (never the saved EQMod
settings), turns `DEVICE_AUTO_SEARCH` off (INDI's own advice for tests: no
scan of real serial ports), and refuses a port something already answers
on. `mount.Mount(handset=...)` is a demo mount (no hold claimed, no doubt
check), so `sim` checks the refusals that matter to INDI by themselves: a
driver on another site refused a GoTo, a target 15° up refused, one 9 h
from the meridian refused. All passed. The hold and the doubt check are
the same code for every link.

## 4. phd2.py against the real PHD2 (16 December 2026, PHD2's own simulator)

`./phd2.py sim` runs PHD2 2.6.14 in a hidden display as instance 2 (port
4401), with its own home folder (never the person's PHD2 settings) and
PHD2's simulated camera and mount, and drives it through `Supervisor` as
shoot.py does; the Dec creep, which Supervisor turns off on the real mount,
is left alone. Run tonight on the owner's go (the night's 5-second test
rule lifted for it).

Proven against the real PHD2: its server reached, equipment connected,
`guide` with its own calibration and star (45 to 50 s), settled, the
guiding figures from its GuideStep events (19 steps in 20 s, RMS 0.43" and
0.58", coverage 1.0), a dither sized from its pixel scale and settled,
`stop_capture` before a move.

Found and fixed: `stop_capture` returns before PHD2 has stopped (it still
said "Guiding" just after), and its "Guiding stopped" was then read as
the restart's own failure. `before_move` now waits until PHD2 says Stopped
(15 s at most) before the mount slews. The pretend PHD2 stopped at once, so
it never showed this.

Open: guiding again after the move did not settle within 300 s in the last
run. PHD2's simulator also made the test uneven: it chose a hot pixel as
its star (hot pixels now off), its default stars sit at PHD2's 1.5 px HFD
floor and were lost, and 4" seeing was too rough to settle; 2.5" is set.
PHD2's debug log of that run settles it: after the move it guided within
0.4 px, but its simulated star was lost for low HFD every few seconds (116
of 268 frames dropped), each loss restarting PHD2's own 10 s settle, until
its 300 s timeout. The simulator's star, not phd2.py's restart; the restart
itself is to be seen settling on the real guide camera.

## 3. The same question across the project

Replace only where it serves the objective: judge each against what it
is for, how mature the alternative is and what is actually gained. Kept
as TelescopeYoke's own: the discovery programmes, the autonomous
running of the observatory, nova and variable-star monitoring.


Where TelescopeYoke repeats mature astronomy software, each to be named
with why it is kept (to be filled in, daylight):

| TelescopeYoke | Established | Status |
|---|---|---|
| `guider.py`, `guidecam.py` | PHD2 | this plan |
| `mount.py`, `direct.py` (SynScan and motor board protocol) | INDI EQMod, SynScan driver | section 2 |
| `stacking.py`, `restack.py` | Siril | pictures already through Siril (`docs/picture-workflow.md`); what stacking.py still does to be listed |
| `focus.py` (autofocus) | INDI/Ekos focus module, NINA | to review |
| `solve.py` | ASTAP | already uses ASTAP |
| the planner (`tonight.py`) | Stellarium, Telescopius, KStars' scheduler | to review |

## Not tonight

Nothing here changes the night's imaging; no hardware tests while it
runs; no purchases.

## 5. The real GPCAM through INDI, and PHD2 on it (17 December 2026, 02:35-02:42)

The imaging session released the GPCAM (not the mount). `indiserver -p 7625`
ran `indi/altair-legacy/build/bin/indi_altair_legacy_ccd` with its own HOME
under `cache/`.

- The legacy library's EnumV2 through the shim listed one camera, "Altair
  GPCAMMT9M034M" (the 183M on the same bus was not listed and not touched).
  So the layout matches.
- Connected: 1280 x 960, 3.75 µm, 16-bit. Frames came through the shim's
  pull path (event 0x04, PullImageV2): real data, median 203 ADU on a dark
  sky, the same in every frame.
- The first few exposures after connecting took 2 to 19 s for 1 s frames. After
  that, back-to-back 1 s exposures came every 2 s, steadily (debug log: start,
  0x04, image, next start).
- `./phd2.py gpcam` runs PHD2 2.6.14, instance 3, port 4402, its own HOME,
  camera "INDI Camera [Altair GPCAMMT9M034M]", mount None. It connected, looped
  3 frames in 8 s, and kept a frame. Its first run failed only because an
  earlier check of mine had left the driver saving frames to disk rather than
  sending them (UPLOAD_LOCAL); its second because of the slow first frames.

Not yet proven: guiding on stars with it (cloud tonight), the restart after a
GoTo, and the mount through EQMod.

## 6. Before the next clear night: everything that needs no stars (17 December 2026)

The next clear night is for one thing: a guided imaging run end to end,
with PHD2 guiding through INDI. Everything below is done indoors first, so
that night finds no software or setup problem.

| Prerequisite | Indoors? | State |
|---|---|---|
| GPCAM through INDI (shim) | yes | done 17 Dec: frames, PHD2 looping |
| GPCAM's slow first frames after connect | yes | open: `serve` warms it; the 17 Dec frames were full size, where this camera's known fault is (`docs/guide-camera-fault.md`); PHD2's profile now bins 2 x 2 as `guider.py` does. Commissioning checks 2 x 2 streams steadily through INDI |
| EQMod on the real mount (EQDIR CP2102, /dev/ttyUSB0) | yes | done 17 Dec 02:54, reads only: EQ3, controller 0107, 4576000 steps a turn; the step counts left as they were (the board was already set up and there was no park file); it set the board's ST4 guide rate to 0.5x (no ST4 lead on this rig). RA axis 320.49° by both EQMod and `./mount.py status`. Dec: EQMod read -52.01° from its own zero, `mount.py` 37.99°: the two count Dec from different places, so EQMod's Dec, pier side and park are wrong until its home is set to this rig's home |
| Which way EQMod's Dec turns (`indi_dec_sign`) | yes | open: one small move, watched on the LED |
| EQMod park position = this rig's home | yes | open |
| Stop, MOTION_LOCKED, GUIDER_NOT_STOPPED on the real mount | yes | open (code done, 798618f) |
| Shared access: mount.py and PHD2 both through one indiserver (`[mount] link = "indi"`) | yes | open: needs the owner's go to switch the link for the night |
| PHD2's real profile: GPCAM + "INDI Mount [EQMod Mount]", focal length, pixel size | yes | open |
| PHD2 guide pulses reaching the mount (PHD2's manual guide on the LED) | yes | open |
| PHD2 calibration and guiding | no: stars | the night |
| Restart after a GoTo | no: stars | the night |

The procedure for the night is written here once the indoor rows are done.

### The two Dec conventions, from the source and the 02:54 reading (17 December 2026)

Nothing was changed. This section only says what each number means.

- **Raw counts** (the motor board's own, read by both): RA 7886404, Dec 7727447.
- **The board's power-on value** is 0x800000 (8388608) on both axes. TelescopeYoke's
  recorded home is `[8388608, 8388608]` (`cache/direct_mount.json`), adopted
  because the board was switched on at home (`direct.py`, POWER_ON). So for
  TelescopeYoke, counts 0x800000 on Dec are the pole: Dec axis =
  90 + (counts − home) in degrees (`direct.axes`), here 90 − 52.01 = 37.99°.
- **EQMod's zero** for a board already set up by someone else is also
  0x800000 on both axes (`skywatcher.cpp` Init, "already initialized"), but
  EQMod puts the pole a quarter turn from it: its Dec home is
  0x800000 + 4576000/4 = 9532608, and Dec = (counts − zero) in degrees
  (`EncoderToDegrees`), here −52.01°. When EQMod sets up a fresh board itself,
  it writes 9532608 into the Dec counts at home (the "not parked, not
  initialized" branch), so its own convention then holds.
- **RA agrees.** EQMod's hour value is +6 h from (zero − counts), and its RA =
  that + LST; TelescopeYoke's hour angle is the RA axis − 90°, and RA = LST −
  hour angle. Both give LST + 8.63 h here.
- **So the difference is only where each puts the pole in Dec counts, exactly
  a quarter turn.** EQMod's park position is a separate thing: counts it
  slews to and, if it starts up parked, writes into the board. Setting it
  does not move EQMod's zero, which is fixed for an already set-up board.

What follows, for any night through INDI:

1. Started on a board TelescopeYoke has already used, EQMod reads Dec 90° wrong:
   its GoTos, pier side and limits would be wrong. Not usable as it is.
2. Started first on a board just switched on at home, EQMod writes 9532608
   into the Dec counts, and its coordinates are right. But then TelescopeYoke's
   recorded home (8388608) is a quarter turn out in Dec for any later use of
   `direct.py`, and `direct.py` would not notice (it adopts home only when both
   counts read 0x800000). That is a mount-safety hazard to close before any
   INDI night: either `direct.py` refuses counts that EQMod has rewritten, or
   home is re-recorded at the same time.
3. Writing the counts ourselves (the board's own set-position command) to
   EQMod's convention, with TelescopeYoke's home moved to match in the same
   step, is the third way. It changes the counts, so it is not done without a
   worked procedure and the owner's go.

Not checked on the mount: the physical side (that 0x800000 really was the pole
when it was switched on), and EQMod's pier-side naming against TelescopeYoke's.

## 7. Indoor commissioning (superseded 17 December 2026)

The step-by-step indoor procedure that stood here is replaced by what was
done on 17 December (below) and by "What is left before a guided picture"
at the end of this file. Nothing of it is outstanding.

### Listening addresses and the firewall (17 December 2026, 04:55)

- PHD2 2.6.14's server listens on every address (0.0.0.0:4401 seen on its
  simulator), as indiserver 1.9.9 does on 7624.
- The owner turned ufw on, everything else still allowed, with 7624 and
  4400:4402 denied from other machines (ufw accepts loopback first, so this
  laptop's own clients still connect). The phone's page on 8080 still
  loaded after it. A refusal from another machine is not yet tried.
- Every indiserver also binds one local socket name (`@/tmp/indiserver`):
  while KStars/Ekos runs its own server, `indimount.py serve` and `sim`
  cannot start ("Local server: bind: Address already in use"). Close
  KStars before the commissioning.

### Indoor session of 17 December 2026 (14:41 to 14:58), and where it stopped

What the evidence is: EQMod's reported motor counts only. No picture was
taken during the moves and the owner had not been told moves were coming,
so nothing here is a physical confirmation (the board's counts have
disagreed with the tube before: the clutch and slack investigations).

- `serve` after the owner's power cycle: EQMod set the board up from the
  pole home (counts 8388608, 9532608); the GPCAM warm-up gave 6 of 6 frames.
- Commanded Dec 1 deg out and back from home through `mount.py` on the
  INDI link. Reported counts: out (89.0 deg by the readout), then the way
  back failed (EQMod silently refuses a speed change on a running axis)
  and the counts stopped 9225 steps (0.73 deg) the other side of home when
  stopped; after the fixes in 8ef6052 a second try reported out and back to
  1165 steps (0.09 deg) from home. Not seen, not imaged.
- Stopped there, on the owner's word: these were mount-control tests the
  owner had not agreed. The link is back on eqdir and serve stopped;
  direct.py's home stays forgotten until `./mount.py sethome` with the
  owner's word that the tube is at home.
- The automatic unpark added in 8ef6052 is withdrawn: a parked EQMod now
  refuses a fixed-rate turn.

Before any further physical test: a written test programme, agreed by the
owner, limited to what PHD2 guiding needs (below in the round's reply).

### What is left before a guided picture (17 December 2026)

The milestone is one picture guided by PHD2 through EQMod. Nothing below is
a recurring check: on a normal night PHD2 connects, calibrates when needed,
guides, stops for a slew and resumes, and a camera stall shows in its own
frames.

- Software: done offline (EQMod's still check on fresh reports, RA judged
  by its rate against tracking, a failed speed change stops, a parked mount
  refuses a turn; `tests/test_indimount_rate.py`, `./indimount.py sim`).
- The next clear night, as its ordinary setup (the mount is switched on at
  home anyway): `serve`, PHD2 connects to the GPCAM and EQMod, a GoTo to a
  star, PHD2 calibrates and guides, a guided `shoot.py` run with dithers
  and one change of target, park, back to the eqdir link. Movement is
  judged on pictures (plate solves, PHD2's calibration, the security
  camera where a move needs watching), never on counts alone.

The 2 x 2 GPCAM frames through INDI are untried as such; PHD2's guiding is
where they are seen, with no separate test.

The direct link's home has been forgotten since 14:41 on 17 December (serve
forgets it); the next night's switch-on at home and `sethome` put it back.

### Indoor moves watched on the security camera (17 December 2026, 18:46 to 18:59)

The Reolink filmed the whole mount (preset 3, `eqmod-indoor`; the film is
gearcam/eqmod-indoor/). Evidence named by kind.

- EQMod's position report was once a second: a 3 deg Dec jog came back
  1.3 deg past home by the counts. `serve` now sets POLLING_PERIOD 250 ms;
  the same jog then came back to 89.99 deg (counts).
- Dec 5 deg out and back (18:53:14 to 18:53:58): counts 85.0 deg out,
  90.26 back. Physical: the film's frames differ from the one before the
  move more and more as it goes out (mean difference 1.5, 2.8, 5.2, 7.1
  grey levels) and come back to 1.7 after it, against 1.5 between still
  frames: the tube went out and back. The size of the move is not
  measured from the film (a wide, soft view).
- Stop during a Dec jog (18:55:57): counts stopped 0.5 deg out and stayed;
  the film shows a change under its noise's double, so not settled on film.
- Park through `./mount.py home`: counts at the pole home, PARK on; `serve`
  restarted accepted it. A parked EQMod refused a jog until unparked
  (deliberately, with indi_setprop).
- Not done indoors: RA moves (a GoTo from home swings 40 deg or more, and
  the room's clearance is not known from the camera) and the motion lock
  (only the owner removes it once made). Both on the clear night.
- Found: `./ty jobs --stop` on `serve` left indiserver holding the port;
  serve now ends its server on SIGTERM (seen: gone after the stop).

### RA 5 deg on EQMod, indoors (17 December 2026, 19:12 to 19:14; the owner checked the clearance)

- Counts: a GoTo (`point 8.7 54.8 --behind`, hour angle -5.97 h, east,
  the skyline note ignored indoors) tipped Dec to 85.00; `jog ra 5` went
  to +4.98 and back to within 0.01; `home` returned to the pole counts
  and parked; `serve` read back its polling period.
- Film (gearcam/eqmod-ra, 164 s): the room was dark and the camera
  without its infrared, so frames differ from the still one before the
  move by 4.6 to 5.5 grey levels against 3.3 between still frames, and
  3.4 once home: a small change, not settled on film.
- Again lit (19:16 to 19:18, gearcam/eqmod-ra-lit): counts Dec 85.00,
  RA +5.24 out and back, home and parked. Film, mean difference in grey
  levels: still frames 1.1; tipped against before 7.0; RA out against
  tipped 11.0; RA back against tipped 1.9; home against before 1.4. The
  tube is seen to tip, turn in RA, come back, and return home. Physical,
  by film; the sizes are the counts'.

### First guiding on the sky, 17 to 18 December 2026

PHD2 2.6.14 on the GPCAM and EQMod through one indiserver, on M45 in
cloud gaps. What the evidence is: PHD2's own guide log (its star's
positions), not EQMod's counts.

- Pulses through EQMod move the mount: in each calibration the guide star
  moved with the West and North pulses and back with East and South.
  Calibrations: 00:21 (RA 1.404 px/s, Dec 1.776 px/s, axes 2.5 deg from
  square), 00:48 (RA 1.184, Dec 1.711), 00:53 (RA 1.674). RA at 0.5x
  sidereal guide rate is about 6.8"/s at Dec 24, 1.4 px/s at 4.77"/px.
- Guided 00:21:39 to 00:26:27: once pulled in, RA steps 0.1 to 0.4 px and
  Dec 0.1 to 1.4 px, with frames dropped to cloud. Ended by a GPCAM frame
  that took over 16 s; PHD2 disconnected the camera (its documented
  behaviour).
- After a calibration PHD2 guides the star back to its lock from about the
  calibration distance away (25 px, plus Dec backlash clearing): 32 px at
  00:48, pulled in over about 2.5 minutes. That outlasted the 90 s settle
  limit of the guided run's start; the limit is now 300 s.
- Faults found and fixed that night: 2 x 2 binning gave PHD2 no frame
  through INDI (full size works); xvfb-run left PHD2's windows on the
  owner's screen, and closing them ended PHD2 (its own Xvfb now); each
  start reloaded the profile and lost the calibration, and PHD2's
  auto-restore was off (both fixed: the profile is reloaded only when it
  changes, and AutoLoadCalibration is set).
- Not explained: in the 00:40 calibration the star drifted about
  2.9 px/s (about sidereal) the same way in every step while EQMod said
  it was tracking. The next calibration, after a fresh GoTo, did not.
- Not yet: a guided frame on the 183M with dithers.
- Settled before each frame is now PHD2's own get_settling, not our test
  of its last three guide steps (which held frames up to 30 s and then
  took them anyway). The guiding health checks stay: state, fresh steps,
  lost star, motion lock.

### The guided run on M45, 18 December 2026 00:50 to 01:20

- `./shoot.py M45 --guide --exposure 30 --dither 3 --minutes 20 --no-refocus`
  on the 183M (L, gain 800, 0 deg C), PHD2 guiding through EQMod: 21 frames,
  11 accepted, 10 rejected for cloud (stars down 61 to 68%). Six PHD2
  dithers of 6 to 11", each settled by PHD2 (1.3 to 2.4 px). The first
  accepted frame: FWHM 5.8, roundness 0.93, 300 stars.
- The light frames carry GUIDED and GUIDE* cards in extension 1 (the image
  is a compressed HDU after an empty primary); an earlier check read only
  final.fits and wrongly called them missing. The figures are the
  Supervisor's estimates from PHD2's guide steps (light-0001 RMS 2.56",
  -0002 5.01", -0003 16.14" not guided); PHD2's own guide log and its
  analysis tools are the reference for guiding performance.
- Out of EQMod's reported TRACK_ON at 00:40, the star moved about 2.9 px/s
  = 13.8"/s, the sidereal rate at Dec +24 (13.7"/s): effectively no RA
  tracking. Open; the EQMod and PHD2 logs of that minute are where to look.
- The Dec home was about 3.5 deg from the pole when EQMod took over (the
  first solve after its GoTo was off +219' in Dec; polaralign said home is
  out by at least 3.2 deg in Dec). The physical home mark, the encoder
  reference EQMod adopted and the pointing error are still to be told apart
  (the findhome check owed in owner-jobs).
- One mount controller in normal operation: EQMod listens on this laptop's
  port 7624 only to local clients (ufw denies the port from other machines);
  every TelescopeYoke command that moves the mount, `phd2.py guide`
  included, holds it through `mount.claim`. A PHD2 or KStars started by
  hand outside TelescopeYoke is not covered: it is not used in normal
  operation.
