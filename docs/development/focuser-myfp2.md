# The focuser on myFocuserPro2: what it takes (17 December 2026)

The aim: our motor, driver and Nano run Robert Brown's myFocuserPro2 (myFP2) firmware as
it comes, Ekos drives it through INDI's `indi_myfocuserpro2_focus` (installed with INDI
1.9.9), and our own firmware (`firmware/focuser/focuser.ino`) stays as the way back.
Written before it was flashed; it has been on the Nano since 17 December 2026 (below).

## The firmware, as checked

- Release 338 (11 October 2024), `myFP2_Firmware_338.zip` from the project's SourceForge
  "ARDUINO FIRMWARE" folder; its folder `myFP2_TMC2209SG_338` is the TMC2209 build. It is
  "All Rights Reserved" (free to download and use), so it is not copied into this public
  repository: it is fetched into `cache/myfp2/` (ignored by git).
- Compiled unchanged for the Nano (`arduino-cli compile -b arduino:avr:nano`, with its own
  bundled libraries and TMCStepper 0.7.3 from the Arduino library index, in an
  `ARDUINO_DIRECTORIES_USER` of its own under `cache/myfp2/arduino`): 19,508 bytes (63%) of
  program memory, 498 bytes (24%) of RAM. The author's limits are about 83% and 60-70%.
- PC serial: 9600 baud (`SERIALPORTSPEED`). The driver chip is set up over UART at power-up:
  `pdn_disable`, step mode and current from registers (the pot is no longer used),
  `rms_current(TMC2209CURRENT)`, `DRIVER_ADDRESS 0b00`, `R_SENSE 0.11` (BTT's resistors).
- Position, step mode, speed and limits are kept in EEPROM, written 10 s after the last move
  ends (`EEPROMWRITEINTERVAL`), spread over the EEPROM's slots so no one slot wears out; read
  back at start-up, so opening the port (which restarts the Nano) does not lose the count.
  A power cut during a move or in the 10 s after leaves the last saved position, which is
  then wrong; the firmware has no mark for that. Ours does not either: `focuser.py` already
  forgets the position when a move's answer does not come (`forget_position`).
- Home by StallGuard is off unless `HOMEPOSITIONSWITCH` and `USE_STALL_GUARD` are set in
  `config.h`; they stay off (a Crayford slips against its stop, and ours lost its count
  that way on 12 December).
- The author's notes (`myFP2-TRINAMIC-09-4.pdf`, BOARDS PCB/PCB TMC2225_TMC2209): BTT TMC2209
  and TMC2225 modules only; rated "EXPERT": the current and chopper settings come from
  BTT's TMC2209 calculation sheet for the motor, and tuning takes hours. The 12 V must be on
  before the USB is plugged in, and after flashing all power off for 5 s. Plus moves the
  drawtube out; if it moves in, swap the two wires of one coil.

## Wiring: from ours to the author's

The author's diagram for the BTT TMC2209 and a Nano (`TMC2209-Nano-Wiring.png` and `.txt`,
same folder) against ours (`docs/focuser.md`):

| Driver pin | Ours now | myFP2 |
|---|---|---|
| EN | D8 | D8 (no change) |
| STEP | D9 | **D4** |
| DIR | D10 | **D3** |
| PDN_UART | not connected (the carrier's MS3 hole, switch 3 off) | **D10 directly, and D11 through a 1 kΩ resistor** |
| MS1 | carrier switch 1 (off, read low) | **D7** (the firmware does not drive it; with MS2 it sets the UART address, 0 when both are low) |
| MS2 | carrier switch 2 (off, read "not low") | **D6** (as MS1) |
| DIAG | not connected | D12 (only for StallGuard homing, which stays off) |
| CLK | the carrier's SLEEP hole, not grounded | **GND** |
| VDD (VIO) | Nano 5V via the carrier's CN5 | Nano 5V |
| VM, GND | 12 V from the SV241, GND shared with the Nano | the same, plus a **100 µF 35 V capacitor** across VM and GND, close to the driver |
| Motor | A2 A1 B1 B2 via the carrier | the same (swap one coil's pair if plus goes in) |
| Thermistor | A0 and A5 | not read; the DS18B20 goes on D2 with a 4.7 kΩ pull-up, optional (`TEMPERATURE_PROBE`) |

So the carrier board goes: it has no way to bring PDN_UART, MS1, MS2 or CLK to the Nano.
The driver sits on its own header strips (the author's PCB, or stripboard).

What is needed beyond what is here: a 1 kΩ resistor, a 100 µF 35 V capacitor, two 8-way
2.54 mm female headers for the driver, and something to mount them on (the author's PCB,
whose Gerbers are in the same folder, or stripboard). A DS18B20 probe and a 4.7 kΩ resistor
only if the focuser's temperature is wanted. The mini breadboards here are enough for the
bench test, not for outdoors.

## Settings to decide, not code

- `TMC2209CURRENT` (myBoards.cpp): 1000 mA RMS as it comes. Ours runs at about 0.8 A RMS
  (BTT's Vref formula on the pot, `docs/focuser.md`) and has lifted the 183M's train since
  18 November; the 17HS4401 is rated 1.7 A. 800 is the figure that is known to work.
- Step mode: set from the INDI driver (1/64 keeps 12,800 microsteps a turn, as now).
- `DRVFAST` (speed): tuned on the bench, as the author says.

## Our units

myFP2 counts microsteps at its step mode from its own zero (0 to its max step). Our records
count half-steps, 4096 a turn, plus inward, from a zero that drifts (`focuser.py`). At 1/64
one of ours is 3.125 microsteps. Nothing kept is rewritten: what reads a kept position
converts at the boundary (microsteps = half-steps x 3.125, the sign turned, an offset fixed
once by syncing myFP2 at a known place).

## The simpler variant: myFP2's DRV8825 build on our wiring as it is (17 December 2026)

The owner does not want the controller rebuilt. myFP2's STEP/DIR builds drive the motor with
STEP, DIR and ENABLE only, which is how our TMC2209 already runs (standalone, 1/64 set by the
carrier's switches, current by its pot). Checked in `myFP2_DRV8825_338` (same release):

- Pins: DIR D3, STEP D4, ENABLE D8 (low on, as the TMC2209's EN), and M0-M2 on D5-D7 as
  outputs for the DRV8825's step mode. Ours are STEP D9, DIR D10, EN D8. Either two
  `#define`s in its `myBoards.h` (`DRV8825DIR 10`, `DRV8825STEP 9`), or two wires moved on
  the Nano's screw terminals. D5-D7 are not connected on our carrier, so its step-mode
  outputs drive nothing; D9 and D10 are free in that build (IR and the rotary encoder are off).
- Compiled for the Nano: 14,658 bytes (47%), 389 bytes (18%) RAM.
- It counts STEP pulses. With the switches setting 1/64, one count is one of 12,800
  microsteps a turn, whatever step mode the driver reports (the INDI step-mode setting only
  changes D5-D7 and the step timing, `get_motortimerinterval` dividing its delay by it).
- Speed: its step delay over the step mode, so a few hundred microseconds a pulse, against
  ours of 6.4 ms (20 ms a half-step). Faster than the NEMA 17 has been run; the slow speed
  setting and the bench say whether it holds the camera.
- Temperature: a DS18B20 only (`TEMPERATURE_PROBE`); our thermistor would not be read, so the
  focuser's temperature (refocus.py's) is lost until a DS18B20 is fitted.
- Position kept in EEPROM as in the TMC2209 build (written 10 s after a move).

### Against a small INDI driver for our own firmware

Our firmware blocks the serial line during a move, has no stop, and keeps no position: an INDI
driver of ours (C++, against `libindi-dev`, which is installed) would have to keep the count
on the PC and hold Ekos's polls while a move runs, and stop would still not stop. About as
much code as the firmware change it avoids, and all of it ours.

## Approved, and ready for the bench (17 December 2026)

The DRV8825 build with the two pins changed in its `myBoards.h` (no wire moved), our motor
current and 1/64 kept. `./ty myfp2 build` fetches release 338, checks its SHA-256, sets
`DRV8825DIR 10` and `DRV8825STEP 9`, and compiles (47%); `flash` loads it; `setup` sets our
speed and its own backlash off; `status` reads it back. `./ty focuser flash` puts ours back.

- Speed: step mode 1 (its D5-D7 drive nothing here), FAST, step delay 6400 us: the timer's
  period is then 6.4 ms a microstep, our proven 20 ms a half-step. Raised later in steps.
  Never SLOW with a delay over 10922 us (it triples the delay in an `int`).
- The step mode it reports (1) is not the driver's: the carrier's switches set 1/64, so one
  count is 1/12,800 of a turn, 3.125 of our half-steps' counts to one.
- One layer of backlash: its own (commands 73, 75) off; Ekos's.
- Its EEPROM is written 10 s after a move ends; `setup` saves at once (command 48). Nothing
  resets or unplugs it within 10 s of a move.
- The thermistor stays wired and unread: temperature refocusing has no reading, so
  refocus.py's size trigger does the work until a DS18B20 is fitted.
- A DS18B20 (ordered 29 December 2026; the code is ready, not yet tried with a probe): red to 5V,
  black to GND, yellow to D2, 4.7 kΩ between D2 and 5V (on most adapter boards already), the metal
  end taped to the tube. Then `temperature_probe = true` under `[focuser]` in config.toml,
  `./ty myfp2 flash`, `setup`, and `status` says `temperature probe found: 1`. `setup` syncs the
  count to 20000, so a star focus follows. Without a probe found the firmware says 20.0 for ever,
  which is never taken as a reading. The firmware's own temperature compensation stays off.

Before and after: `flash` keeps our kept count beside the build and forgets it, since once
myFP2 has turned the motor it says nothing of where the drawtube is (after `./ty focuser flash`
too: a star focus or a landmark sharpen finds it again). `setup` sends nothing unless the Nano
answers as release 338's DRV8825 build, syncs the count to 20000 where the drawtube stands and
holds moves to 0..40000 (about 1.6 turns either way, clear of both stops, which are not looked
for), and reads every setting back. Opening the port restarts the Nano: `status` never within
10 s of a move, and once INDI holds the port, the position comes from INDI.

The bench (the focuser plugged into this laptop): flash, setup,
then through INDI (`indi_myfocuserpro2_focus` on its own server, as the Ekos trial): a move
each way and which way the drawtube went (the owner's eye, once), stop in the middle of a long
move, sync to a number, the count after a restart after 10 s (kept), and inside 10 s as a failure test (stale, never trusted), and ten
out-and-back moves to the same place against the camera's view of a fixed mark. Only then
`focuser.py` and the kept positions on INDI, our units converted at that boundary.

## On the Nano (17 December 2026, 12:33-13:25, the focuser plugged into this laptop indoors)

- `./ty myfp2 flash`: loaded on the Nano (atmega328old); our count, -16932 (zero set by hand on
  20 November), kept in `cache/myfp2/position-before-myfp2.json` and forgotten.
- `./ty myfp2 setup`: it answered as `DRV8825_M_MT_F_BT 338`; step mode 1, speed 2 (fast),
  6400 us, coil power 0, both backlash 0, max step 40000, position 20000, all read back.
- INDI 1.9.9's `indi_myfocuserpro2_focus` on its own server (port 7699, its own socket),
  9600 baud: connected, position 20000 (kept through the restart that opening the port makes),
  max 40000, its backlash off.
- Direction, from the two firmwares' code: increasing counts are myFP2's "out" and set DIR high
  (`MotorStepClockwise`, `MOVINGOUT 1`); our firmware's plus also set DIR high, and that took
  the drawtube in (seen 3 December). So increasing went in. The first move (20000 to 32800, one
  turn) went in; it came back to 20000, then the driver's reverse was set
  (`FOCUS_REVERSE_MOTION`, kept in its EEPROM): increasing is out from here (seen 17 December).
- Speed: one turn (12,800) in 85 s, 6.6 ms a microstep: our old speed.
- Stop: a move to 26400 stopped by `FOCUS_ABORT_MOTION` 20 s in: it stood at 23112, unchanged
  5 s later, the move idle.
- Restart: opening the port directly (`./ty myfp2 status`) more than 10 s after a move: 21000
  kept, reverse kept. A move to 22000 and the port reopened at once: 22000 kept too, so the
  save came sooner than the 10 s the source suggests, or that open did not restart the Nano;
  not told apart. 12 s after a move back: 20000.
- Not done: the ten out-and-back moves against a fixed mark (the camera was not plugged in);
  `focuser.py` and Ekos on it. The focuser is left on myFP2 at 20000, where the drawtube was.
- An image-comparison repeat test was written and withdrawn the same afternoon: indoors with the
  cap on there is no target for it, and a stepper that is not stalling does not lose steps.
  Whether focus comes back is shown by Ekos's runs on stars, the first clear night.
- The INDI backend (`[focuser] backend = "indi"`, off until the owner's rig moves to it):
  `./ty myfp2 serve` runs the driver on its own server (port 7625; the camera's 7624 is
  restarted by camera.py), and `myfp2.IndiFocuser` answers as `focuser.Focuser`. A move is done
  only when a fresh count equals the one asked for (1.9.9's `isMoving()` reads a failed serial
  exchange as "not moving"); one not reached in time is stopped and our position forgotten,
  since an unexpected restart may have lost it. Our kept position is worked from the
  controller's count, never added up: `[focuser] indi_scale` (-3.125: our plus is in, its
  increasing counts out) and `indi_reference = [-16932, 20000]` (our count at the flash, its
  count synced there, the drawtube unmoved between). Increasing counts with the reverse on
  take the drawtube out: seen by the owner on 17 December (21950 to 34750).
- Whose count is the position: with the INDI backend `focuser.position()` reads the controller's
  count at the time (`myfp2.live_position`), so a move by Ekos or INDI's panel counts; the
  kept file only says the reference still holds. Any failure in a move (timeout, link lost,
  interrupt) stops it and forgets the position. Not covered: a reset the firmware does not
  notice (power lost inside its 10 s save) gives back an older count with nothing to say so;
  the next focus on stars re-finds focus whatever the count says.
- The travel: max step 40000 is the bench range. The light's focus is 8192 of our half-steps
  out from the stars' (`focus.LANDMARK_TO_STARS`), 25,600 counts, so from star focus anywhere
  above 14400 the landmark routine would hit the limit. Star focus is fine inside it; the
  limit is set from where star focus falls on the first clear night, not before.
- Ekos on the real kit (17 December, 13:58, cap on): profile "TY focus" (localhost:7625, the
  Altair driver and MyFocuserPro2, both online; `./ty bg myfp2 --kind service -- ./ty myfp2 serve --camera` runs the server).
  A frame through Focus's `capture()` came from the 183M, focuser read at 19950, HFR -1 (no
  stars). An autofocus with no stars (step 100, travel 3000): four frames without stars,
  "Autofocus failed, moving back to initial focus position 19,950", then it restarted by
  itself, moved out 1000 and in 500, found none and aborted at 20448, not at its start. So
  after a failed Ekos run our side puts the focuser back where the run began, checked on a
  fresh count. Exposure and gain are not on Focus's D-Bus interface (KStars 3.6.2).
- `./ty ekos focus` (17 December, 14:45, cap on): starts KStars on "TY focus" with our settings
  (Linear 1 Pass, 1 s at gain 1500, 200 counts a step, 4 out, backlash 100, travel 3000), runs
  Ekos's autofocus over D-Bus and follows it. With no stars Ekos failed, restarted itself and
  failed again (it thought its start was 20022 by then); the command aborted it and put the
  focuser back at 19950, checked on a fresh count. On a clear night: `./ty ekos focus` with
  the scope on a star field, the cap off.
- 17 December night, on M45 at 23:26: the stars were doughnuts about 350 px across (5 s,
  full frame): star focus "by count" (-16932, put back from the light's focus by the offset,
  not measured since 16 December) was well off, perhaps 2,000-3,000 old half-steps, side
  unknown. Ekos's run as set (out 800, travel 3000) cannot reach that; `./ty ekos focus` now
  takes `--step`, `--out` and `--travel` for a far start (e.g. 1000, 6, 15000). Not run: the
  scope came in before the camera was free. focuser.py through IndiFocuser was tried once
  (`./ty focuser move 1`, 3 counts): the driver took the new position but no fresh count came
  within 30 s, so it reported "did not reach"; a 3-count move may finish before the next
  poll or not report Busy at all: to fix before the backend is used. The focuser is at 19947.
- 17 December 23:36-23:57, on M45 through a broken gap, Ekos's run did not reach focus:
  - At 19947 the 183M saw doughnuts: 5 s at 23:49:28, skywatch's blurred count 5, the brightest
    ring 257 px across (`focus.measure`). Ekos 3.6.2 (SEP and Threshold, 1x1) found no star in
    them: HFR -1, or 1.2-1.5 on noise. Its "focus" at 18979 (23:47) was on noise, the curve flat;
    Ekos's R2 limit (0.8) now fails such a curve.
  - 4x4 binning at 5 s, gain 1500 saturated every pixel (median 4095): removed.
  - The driver kept a copy only of the first frame of each Ekos session (UPLOAD_BOTH set before;
    Ekos resets it), so the rough search through Ekos frames measured stale or no files.
  - Several stops (to restart with new settings) left the focuser where the run stood (21106,
    19306): my stop by job signal does not always reach the return. Put back at 19947 by hand.
  - So: from a defocus this large, Ekos 3.6.2 has no means of its own. What is left to do is
    bring it near focus first (the doughnut's size from frames we keep ourselves), then Ekos.
- **18 December 00:36-00:41, M45: Ekos 3.6.2 focused on the sky.** From 14447 (the owner's eye
  put the drawtube 5 mm too far out: 6,400 counts in from 19947, 2,048 old half-steps to 5 mm),
  2 s frames, 100-count steps, 4 out: HFR 9.17 at 14847 down through 3.81, 2.48, 2.41 (14347)
  and up to 6.19 at 13947, a clean V; Ekos's fit put focus at **14371, HFR 2.14**. In the old
  count that is -15131: star focus "by count" (-16932) was 1,801 half-steps (about 4.4 mm) out.
  Before it, 00:08 from 13547 with 300-count steps: real stars only 13847-14747 (best 2.42 at
  14447), the rest noise (HFR 1.3-1.5) that Ekos took as focus at 12241: 3.6.2's sweep must stay
  near focus. KStars 3.7.6 (snap) is installed but its confinement refuses outside D-Bus calls.
  18 December, 10:15: reinstalled with `--devmode` (its old settings restored from the snap's
  snapshot). D-Bus calls now reach it, but its main window offers no Ekos action (108 actions,
  none for Ekos or INDI, with or without a window drawn), so `/KStars/Ekos` never appears,
  though the binary holds Ekos's focus code and its Donut options. Not yet known why.
  10:30: the snap removed for KDE's own Flatpak (org.kde.kstars, 3.8.6, `flatpak install --user`),
  which KDE recommends for Linux. Its D-Bus is open to outside callers as installed (no
  permission changed). 3.6.2's settings copied in (`~/.var/app/org.kde.kstars/`), the
  profiles there. On the Simulators profile a scripted `start` focused in 12 iterations,
  status 1, HFR 0.58. 3.8's Focus calls name the optical train ("Primary"); `ekos.py` uses the
  Flatpak when installed, 3.6.2 otherwise, and quits KStars over D-Bus (a signal to
  `flatpak run` leaves it running). Not yet tried: the TY focus profile on our 7625 server
  with the real focuser and camera, and Donut Buster on a far defocus.
  11:00: 3.8's newHFR carries two more fields (in focus, the train); the parser takes the
  first two. `ekos.follow` on a live simulator run: complete, 13 points, its last HFR
  (0.71 at 36838) the same as Ekos's getHFR. The 3.8 settings now add Donut Buster and Scan
  for Start Position (after a failed run, 5 points), with Fixed Steps, Hyperbola and HFR,
  which the handbook says both need; Max Travel 6000 (last night's start was 5,576 from
  focus; 12,241-20,022 has been driven). `[focuser] ekos = "system"` in config.toml picks
  3.6.2 with the Flatpak still installed. The whole `focus.py --auto` handover still needs
  the camera and focuser: it is not run on the simulators.

## Ekos the focusing engine (18 December 2026)

`./ty focus --auto` (and so `refocus.py` in an imaging run) is Ekos's autofocus:
`ekos.with_camera` has the keeper warm the 183M and close it, starts the camera's driver on the
focuser's own server through its FIFO, turns its cooler off (`indicam.uncooled`; handed over cold until
20 December 2026), Ekos focuses, and the keeper takes it back and cools it. Only a verified
run (its final HFR measured where it ended) counts; anything else is FOCUS_UNKNOWN
and an imaging run stops (REFOCUS_NEEDED). A verified run goes into
`focus_runs.jsonl` and the focus log with the controller's count as
`indi_position`; `ready_for_stars` then wants the focuser within 1,000 counts of it.
Our own engines (the far search, the sweeps and curve fitting, the backlash and
step measurements, the filter-offset and set-proving runs) were removed: focus.py
2,537 to 1,500 lines, filters.py 622 to 491. Offsets already measured are
still applied by `filters.change`, through INDI ([focuser] backend = "indi").
The LED and landmark work refuses (no star focus in the old counts) until it works
in the controller's counts with a measured safe travel. Not yet proven on the sky:
the hand-over round trip and a refocus during a run.
