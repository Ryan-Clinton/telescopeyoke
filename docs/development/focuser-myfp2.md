# The focuser on myFocuserPro2: what it takes (17 December 2026)

The aim: our motor, driver and Nano run Robert Brown's myFocuserPro2 (myFP2) firmware as
it comes, Ekos drives it through INDI's `indi_myfocuserpro2_focus` (installed with INDI
1.9.9), and our own firmware (`firmware/focuser/focuser.ino`) stays as the way back.
Nothing here has been flashed or wired yet.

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
