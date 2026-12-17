#!/usr/bin/env python3
"""The focuser on Robert Brown's myFocuserPro2 firmware, its DRV8825 build, as
published but for two pin numbers: our TMC2209 runs standalone (1/64 from the
carrier's switches, current from its pot) on STEP D9, DIR D10, EN D8, and that
build drives STEP, DIR and EN only (docs/development/focuser-myfp2.md). INDI's
indi_myfocuserpro2_focus then drives it, and Ekos through that.

    ./myfp2.py build            fetch release 338 (checked), set the two pins, compile
    ./myfp2.py flash            load it on the Nano (./focuser.py flash puts ours back)
    ./myfp2.py setup            after flashing: our proven speed, no backlash of its own
    ./myfp2.py status           what it says: position, moving, step mode, speed, delay

The firmware is "All Rights Reserved" (free to use), so it is fetched into
cache/myfp2 and never kept in this repository.
"""
import argparse
import hashlib
import shutil
import subprocess
import sys
import time
import zipfile
from pathlib import Path

import config
import focuser

URL = ("https://sourceforge.net/projects/arduinoascomfocuserpro2diy/files/ARDUINO%20FIRMWARE/"
       "myFP2_Firmware_338.zip/download")
SHA256 = "14019d5b1cc06b1b5a9bbb74426252c4e9b572af6ada10729177a95e04163ef1"
VARIANT = "myFP2_DRV8825_338"
LIBRARIES = ("Bounce2", "OneWire", "TimerOne", "myDallasTemperature", "myEEPROM", "myQueue", "myOLED",
             "NewLiquidCrystal", "myHalfStepper")
PINS = {"DRV8825DIR": 10, "DRV8825STEP": 9}     # ours; theirs are 3 and 4 (ENABLE is 8 in both)
BAUD = 9600

# Our proven speed: 20 ms a half-step of the old count, 6.4 ms a microstep at
# 1/64. Its step mode set to 1 (D5-D7 drive nothing on our carrier) makes the
# timer's period the step delay itself (get_motortimerinterval), and FAST adds
# nothing to it. Its own limits for the delay are 800 to 12000 us; SLOW triples
# it in an int, which overflows above 10922, so SLOW is never used with this.
STEP_MODE, SPEED_FAST, STEP_DELAY_US = 1, 2, 6400


def here():
    return config.ROOT / "cache" / "myfp2"


def cli():
    found = shutil.which("arduino-cli") or shutil.which("arduino-cli", path=str(Path.home() / ".local" / "bin"))
    if not found:
        sys.exit("arduino-cli is not installed: see docs/focuser.md")
    return found


def run(args):
    env = dict(__import__("os").environ, ARDUINO_DIRECTORIES_USER=str(here() / "arduino"))
    return subprocess.run(args, env=env, capture_output=True, text=True)


def fetch():
    zipped = here() / "zip" / "fw338.zip"
    if not zipped.exists():
        zipped.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["curl", "-sSfL", "-o", str(zipped), URL], check=True)
    if hashlib.sha256(zipped.read_bytes()).hexdigest() != SHA256:
        sys.exit(f"{zipped} is not release 338 as checked on 17 December 2026: delete it and fetch again")
    source = here() / "src"
    if not (source / VARIANT).exists():
        with zipfile.ZipFile(zipped) as z:
            z.extractall(source)
    return source


def build():
    """The published build with our two pins, compiled; its folder."""
    source = fetch()
    sketch = here() / "sketch" / VARIANT
    if sketch.exists():
        shutil.rmtree(sketch)
    shutil.copytree(source / VARIANT, sketch)
    boards = sketch / "myBoards.h"
    text = boards.read_text(encoding="latin-1")
    for name, pin in PINS.items():
        lines = [line for line in text.splitlines() if line.startswith(f"#define {name} ")]
        if len(lines) != 1:
            sys.exit(f"{name} is not defined once in {boards}: not the build that was checked")
        text = text.replace(lines[0], f"#define {name} {pin}  // TelescopeYoke: our carrier's wiring")
    boards.write_text(text, encoding="latin-1")
    libraries = here() / "arduino" / "libraries"
    libraries.mkdir(parents=True, exist_ok=True)
    for name in LIBRARIES:
        if not (libraries / name).exists():
            shutil.copytree(source / "Libraries_To_Install" / name, libraries / name)
    done = run([cli(), "compile", "-b", focuser.BOARDS[0], str(sketch)])
    if done.returncode:
        sys.exit(done.stderr[-2000:])
    print(done.stdout.strip().splitlines()[0] if done.stdout.strip() else "compiled")
    return sketch


def flash(port=None):
    sketch = build()
    port = focuser.find_port(port)
    for board in focuser.BOARDS:
        if run([cli(), "upload", "-b", board, "-p", port, str(sketch)]).returncode == 0:
            print(f"myFocuserPro2 loaded on {port} ({board}). Ours goes back with ./focuser.py flash. "
                  "Next: ./myfp2.py setup")
            return
    sys.exit(f"Could not load it on {port} as either kind of Nano.")


class Link:
    """Its serial commands: ":NNvalue#", answered "Tvalue#"."""

    def __init__(self, port=None):
        import serial
        self.serial = serial.Serial(focuser.find_port(port), BAUD, timeout=2)
        time.sleep(2.5)                     # opening the port restarts the Nano
        self.serial.reset_input_buffer()

    def ask(self, number, value=""):
        self.serial.write(f":{number:02d}{value}#".encode())
        reply = self.serial.read_until(b"#").decode(errors="replace")
        if not reply.endswith("#"):
            raise RuntimeError(f"no answer to :{number:02d}{value}#")
        return reply[1:-1]

    def tell(self, number, value=""):
        self.serial.write(f":{number:02d}{value}#".encode())
        time.sleep(0.2)

    def close(self):
        self.serial.close()


def status(port=None):
    link = Link(port)
    try:
        for name, number in (("firmware", 3), ("position", 0), ("moving", 1), ("step mode", 29),
                             ("speed", 43), ("step delay us", 55), ("coil power", 11), ("reverse", 13),
                             ("backlash in", 74), ("backlash out", 76), ("max step", 8)):
            print(f"{name}: {link.ask(number)}")
    finally:
        link.close()


def setup(port=None):
    """Our speed, coil power off between moves (as ours), no backlash of its
    own (one layer of it: Ekos's), then its EEPROM saved now rather than in
    10 s."""
    link = Link(port)
    try:
        link.tell(30, STEP_MODE)
        link.tell(15, SPEED_FAST)
        link.tell(56, STEP_DELAY_US)
        link.tell(12, 0)
        link.tell(73, 0)
        link.tell(75, 0)
        link.tell(48)
        got = {"step mode": link.ask(29), "speed": link.ask(43), "step delay us": link.ask(55),
               "backlash in": link.ask(74), "backlash out": link.ask(76)}
    finally:
        link.close()
    print(", ".join(f"{k} {v}" for k, v in got.items()))
    if got["step delay us"] != str(STEP_DELAY_US) or got["step mode"] != str(STEP_MODE):
        sys.exit("It did not take the settings: see above.")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=("build", "flash", "setup", "status"))
    ap.add_argument("--port")
    args = ap.parse_args()
    if args.command == "build":
        build()
    elif args.command == "flash":
        flash(args.port)
    elif args.command == "setup":
        setup(args.port)
    else:
        status(args.port)


if __name__ == "__main__":
    main()
