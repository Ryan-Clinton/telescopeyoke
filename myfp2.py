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
    ./myfp2.py repeat           ten moves out and back, the camera's view against the first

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

# A bench range clear of both stops: the count is synced to START where the
# drawtube stands and moves are held inside 0..MAX_STEP by the firmware, about
# 1.6 turns of the knob either way (12,800 a turn). The stops are not looked for.
START, MAX_STEP = 20000, 40000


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


def keep_and_forget_position():
    """Our kept count is ours alone: once myFP2 has turned the motor it says
    nothing of where the drawtube is, now or after ./focuser.py flash. Kept
    beside the build for the record, then forgotten, so nothing reads a
    stale place (re-found by a star focus or a landmark sharpen)."""
    import records
    kept = focuser.position()
    if kept:
        records.write(here() / "position-before-myfp2.json", dict(kept, kept_at=time.time()))
        print(f"our count was {kept.get('position')} ({kept.get('zero')}); kept in "
              f"{here() / 'position-before-myfp2.json'} and forgotten")
    focuser.forget_position()


def flash(port=None):
    sketch = build()
    port = focuser.find_port(port)
    keep_and_forget_position()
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
    """Opening the port restarts the Nano, and its count is saved 10 s after a
    move ends: never within 10 s of one. Once INDI holds the port, ask INDI."""
    link = Link(port)
    try:
        for name, number in (("firmware", 3), ("position", 0), ("moving", 1), ("step mode", 29),
                             ("speed", 43), ("step delay us", 55), ("coil power", 11), ("reverse", 13),
                             ("backlash in", 74), ("backlash out", 76), ("max step", 8)):
            print(f"{name}: {link.ask(number)}")
    finally:
        link.close()


def setup(port=None):
    """It is myFP2; then our speed, coil power off between moves (as ours), no
    backlash of its own (one layer of it: Ekos's), the bench range, and its
    EEPROM saved now rather than in 10 s. Every setting read back."""
    link = Link(port)
    try:
        try:
            name = link.ask(4)          # "DRV8825_M_MT_F_BT\r\n338"; ours answers nothing to it
        except RuntimeError:
            name = ""
        if "DRV8825" not in name or "338" not in name:
            sys.exit(f"The Nano does not answer as myFocuserPro2 338's DRV8825 build ({name!r}): nothing sent")
        name = " ".join(name.split())
        if link.ask(1) != "0":
            sys.exit("It is moving: nothing sent")
        link.tell(7, MAX_STEP)
        link.tell(31, START)
        link.tell(30, STEP_MODE)
        link.tell(15, SPEED_FAST)
        link.tell(56, STEP_DELAY_US)
        link.tell(12, 0)
        link.tell(73, 0)
        link.tell(75, 0)
        link.tell(48)
        want = {"step mode": (29, STEP_MODE), "speed": (43, SPEED_FAST), "step delay us": (55, STEP_DELAY_US),
                "coil power": (11, 0), "backlash in": (74, 0), "backlash out": (76, 0),
                "max step": (8, MAX_STEP), "position": (0, START)}
        got = {k: link.ask(n) for k, (n, _) in want.items()}
    finally:
        link.close()
    print(f"{name}: " + ", ".join(f"{k} {v}" for k, v in got.items()))
    wrong = [k for k, (_, v) in want.items() if got[k] != str(v)]
    if wrong:
        sys.exit(f"It did not take: {', '.join(wrong)}")


def go(link, place, sleep=time.sleep):
    link.tell(5, place)
    while link.ask(1) != "0":
        sleep(0.5)
    return int(link.ask(0))


def difference(a, b):
    """How far apart two views are: the RMS of their difference over the
    middle half, each smoothed and scaled to its own mean, so noise and a
    light that drifts count for little."""
    import numpy as np
    from scipy import ndimage

    def norm(f):
        h, w = f.shape
        f = ndimage.uniform_filter(np.asarray(f, float)[h // 4:3 * h // 4, w // 4:3 * w // 4], 8)
        return f / f.mean()
    return float(np.sqrt(np.mean((norm(a) - norm(b)) ** 2)))


def exposure_for(frame_of):
    """The shortest of a few that puts the bright end of the view past a quarter full."""
    import numpy as np
    for seconds in (0.0005, 0.002, 0.01, 0.05, 0.2, 1.0):
        top = float(np.percentile(frame_of(seconds), 99))
        if top > 0.25 * 65535:
            break
    return seconds, top


def repeat(port=None, times=10, away=3200, probes=(50, 200), say=print):
    """Whether it comes back to the same place: the camera's view at the
    start, then the view after each move `away` out and back, against views
    a known `probes` count off, which set what one count looks like. Every
    place is approached the same way (from out). Kept as it goes in
    cache/myfp2/repeat-TIME.json."""
    import activity
    import camera
    import records
    out = here() / f"repeat-{time.strftime('%Y%m%d-%H%M%S')}.json"
    result = {"start": None, "away": away, "probes": {}, "returns": [], "still": None}
    steps = 1 + 2 * len(probes) + times
    link = Link(port)
    try:
        start = result["start"] = int(link.ask(0))
        with camera.Camera(gain=100) as cam, activity.job("myfp2 repeat", steps=[f"step {i + 1}" for i in range(steps)]) as job:
            def view(seconds=None):
                return cam.frame(seconds or result["exposure_s"])[0]
            result["exposure_s"], top = exposure_for(view)
            say(f"exposure {result['exposure_s']} s (99th percentile {top:.0f})")
            ref = view()
            result["still"] = difference(ref, view())
            say(f"step 1 of {steps}: the same place twice, not moved: {result['still']:.5f}")
            job.step(1, "still")
            k = 1
            for n in probes:
                for sign in (1, -1):
                    k += 1
                    go(link, start + sign * n + away)
                    at = go(link, start + sign * n)
                    d = difference(ref, view())
                    result["probes"][str(sign * n)] = {"at": at, "difference": d}
                    say(f"step {k} of {steps}: {sign * n:+d} counts off (at {at}): {d:.5f}")
                    records.write(out, result)
                    job.step(k, f"probe {sign * n:+d}")
            for r in range(times):
                k += 1
                go(link, start + away)
                at = go(link, start)
                d = difference(ref, view())
                result["returns"].append({"at": at, "difference": d})
                say(f"step {k} of {steps}: return {r + 1} of {times} (at {at}): {d:.5f}")
                records.write(out, result)
                job.step(k, f"return {r + 1}")
    finally:
        link.close()
    small = min(v["difference"] for key, v in result["probes"].items() if abs(int(key)) == min(probes))
    worst = max(r["difference"] for r in result["returns"])
    result["verdict"] = (f"worst return {worst:.5f} against {small:.5f} for {min(probes)} counts off "
                         f"and {result['still']:.5f} not moved")
    records.write(out, result)
    say(result["verdict"] + f"; kept in {out}")
    return result


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=("build", "flash", "setup", "status", "repeat"))
    ap.add_argument("--port")
    args = ap.parse_args()
    if args.command == "build":
        build()
    elif args.command == "flash":
        flash(args.port)
    elif args.command == "setup":
        setup(args.port)
    elif args.command == "repeat":
        repeat(args.port)
    else:
        status(args.port)


if __name__ == "__main__":
    main()
