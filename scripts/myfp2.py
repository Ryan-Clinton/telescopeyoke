#!/usr/bin/env python3
"""The focuser on Robert Brown's myFocuserPro2 firmware, its DRV8825 build, as
published but for two pin numbers: our TMC2209 runs standalone (1/64 from the
carrier's switches, current from its pot) on STEP D9, DIR D10, EN D8, and that
build drives STEP, DIR and EN only (docs/development/focuser-myfp2.md). INDI's
indi_myfocuserpro2_focus then drives it, and Ekos through that.

    ./ty myfp2 build            fetch release 338 (checked), set the two pins, compile
    ./ty myfp2 flash            load it on the Nano (./ty focuser flash puts ours back)
    ./ty myfp2 setup            after flashing: our proven speed, no backlash of its own
    ./ty myfp2 status           what it says: position, moving, step mode, speed, delay
    ./ty myfp2 serve            INDI's driver for it on its own server (run with ./ty bg)

The firmware is "All Rights Reserved" (free to use), so it is fetched into
cache/myfp2 and never kept in this repository.
"""
import argparse
import hashlib
import os
import shutil
import subprocess
import sys
import time
import zipfile
from pathlib import Path

import config
import focuser
import host

URL = ("https://sourceforge.net/projects/arduinoascomfocuserpro2diy/files/ARDUINO%20FIRMWARE/"
       "myFP2_Firmware_338.zip/download")
SHA256 = "14019d5b1cc06b1b5a9bbb74426252c4e9b572af6ada10729177a95e04163ef1"
VARIANT = "myFP2_DRV8825_338"
LIBRARIES = ("Bounce2", "OneWire", "TimerOne", "myDallasTemperature", "myEEPROM", "myQueue", "myOLED",
             "NewLiquidCrystal", "myHalfStepper")
PINS = {"DRV8825DIR": 10, "DRV8825STEP": 9}     # ours; theirs are 3 and 4 (ENABLE is 8 in both)
BAUD = 9600
PROBE_LINE = "//#define TEMPERATURE_PROBE 1"
NO_PROBE_C = 20.0       # what the firmware says for ever when it found no probe as it started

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
    return config.DATA / "cache" / "myfp2"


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


def has_probe():
    """Whether a DS18B20 is wired to D2 ([focuser] temperature_probe)."""
    return bool(config.hardware().get("focuser", {}).get("temperature_probe"))


def with_probe(text):
    """The firmware's config.h with its DS18B20 option on."""
    if text.splitlines().count(PROBE_LINE) != 1:
        sys.exit("TEMPERATURE_PROBE is not there once in config.h: not the build that was checked")
    return text.replace(PROBE_LINE, PROBE_LINE[2:])


def build():
    """The published build with our two pins, and its temperature probe where
    one is fitted, compiled; its folder."""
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
    if has_probe():
        options = sketch / "config.h"
        options.write_text(with_probe(options.read_text(encoding="latin-1")), encoding="latin-1")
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
    nothing of where the drawtube is, now or after ./ty focuser flash. Kept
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
            print(f"myFocuserPro2 loaded on {port} ({board}). Ours goes back with ./ty focuser flash. "
                  "Next: ./ty myfp2 setup")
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
    move ends: never within 10 s of one. Once INDI holds the port, INDI is asked."""
    try:
        served = IndiFocuser.open()
    except RuntimeError:
        served = None
    if served:
        try:
            print(f"position: {served.count()}\nmoving: {int(served.busy())}")
            print(f"max step: {served.client.get(served.device, 'FOCUS_MAX', 'FOCUS_MAX_VALUE')}")
            print("(from ./ty myfp2 serve, which holds its lead; the firmware's other settings are read with that stopped)")
        finally:
            served.close()
        return
    link = Link(port)
    try:
        for name, number in (("firmware", 3), ("position", 0), ("moving", 1), ("step mode", 29),
                             ("speed", 43), ("step delay us", 55), ("coil power", 11), ("reverse", 13),
                             ("backlash in", 74), ("backlash out", 76), ("max step", 8),
                             ("temperature probe found", 25), ("temperature", 6)):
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


INDI_PORT = 7625          # its own server: camera.py restarts the camera's (7624)
DEVICE = "MyFocuserPro2"


def plugged(path):
    """Which plugging-in of a serial port this is, or None while it is not there: pulled and put back, it is another, name kept or not."""
    try:
        seen = os.stat(path)
        return seen.st_ino, seen.st_ctime_ns
    except OSError:
        return None


class Lead:
    """The Nano's USB lead while the server runs. INDI's driver goes on saying it is connected to a port that has gone: on 1 January
    2027 it left USB for 6 s, came back under another name, and the next run's focus moves did nothing."""
    LOOK_S = 3

    def __init__(self, port, named=None, clock=time.monotonic, find=None):
        self.port, self.named, self.clock = port, named, clock
        self.find = find or (lambda: host.serial_port(config.hardware().get("focuser", {}).get("serial_match", focuser.MATCH)))
        self.mark, self.looked, self.gone, self.count = plugged(port), clock(), False, None

    def look(self, client, say=print):
        """The driver connected again to a lead that went and came back; True when it was."""
        if self.clock() - self.looked < self.LOOK_S:
            return False
        self.looked = self.clock()
        if not self.gone and plugged(self.port) == self.mark:
            self.count = client.get(DEVICE, "ABS_FOCUS_POSITION", "FOCUS_ABSOLUTE_POSITION")
            return False
        if not self.gone:
            self.gone = True
            say(f"the focuser has left USB ({self.port}), last at {self.count}", flush=True)
            client.set(DEVICE, "CONNECTION", DISCONNECT="On")
        port = self.named or self.find()
        if not port or plugged(port) is None:
            return False
        client.set(DEVICE, "DEVICE_PORT", PORT=port)
        client.connect(DEVICE)
        self.port, self.mark, self.gone = port, plugged(port), False
        now = client.get(DEVICE, "ABS_FOCUS_POSITION", "FOCUS_ABSOLUTE_POSITION")
        same = None not in (now, self.count) and float(now) == float(self.count)
        say(f"the focuser is back on {port}, connected again, at {now}"
            + ("" if same else f"; it was at {self.count} before, so check the focus"), flush=True)
        return True


def serve(port=None, camera=False):
    """INDI's myFocuserPro2 driver on its own server, connected to the Nano;
    left running (start it with ./ty bg) and stopped with it. Ekos and
    IndiFocuser use it. With `camera`, the camera's INDI driver too, for Ekos
    (the camera is then INDI's until this stops: nothing else may open it)."""
    import signal

    import ekos
    import indi
    import indicam
    from altair import fault_latched
    fault = fault_latched()
    if camera and fault and not fault.get("cleared_at"):
        print(f"camera: the cooler failed safe ({fault.get('reason')}): its driver is not started", flush=True)
        camera = False
    where = config.hardware().get("focuser", {}).get("indi_port", INDI_PORT)
    serial_port = focuser.find_port(port)
    drivers = ["indi_myfocuserpro2_focus"] + ([ekos.driver_name()] if camera else [])
    # Its FIFO lets ekos.with_camera add the camera's driver and take it away
    # again (indiserver's own way), without restarting the focuser's server.
    fifo = here() / "indi.fifo"
    here().mkdir(parents=True, exist_ok=True)
    if not fifo.exists():
        os.mkfifo(fifo)
    server = subprocess.Popen(["indiserver", "-p", str(where), "-u", str(here() / "indi.sock"),
                               "-f", str(fifo)] + drivers)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))      # so the server below is stopped too
    try:
        time.sleep(2)
        client = indi.Indi(port=where)
        try:
            client.wait_for(DEVICE, "DEVICE_PORT")
            client.set(DEVICE, "DEVICE_PORT", PORT=serial_port)
            client.connect(DEVICE)
            print(f"INDI on port {where}: {', '.join(drivers)}; {DEVICE} at "
                  f"{client.get(DEVICE, 'ABS_FOCUS_POSITION', 'FOCUS_ABSOLUTE_POSITION')}", flush=True)
            # The cooler watched for as long as a camera is on this server,
            # added by ekos.with_camera or here, and whoever is using it.
            guards, failing, lead = {}, 0, Lead(serial_port, port)
            while server.poll() is None:
                try:
                    if client is None:
                        client = indi.Indi(port=where)
                    client.pump(1)
                    indicam.service_watch(client, guards)
                    try:
                        lead.look(client)
                    except indi.IndiError as problem:       # the Nano still starting: the next look tries again
                        lead.gone = True
                        print(f"the focuser did not connect yet: {problem}", flush=True)
                    failing = 0
                except (OSError, indi.IndiError) as problem:
                    failing += 1
                    print(f"the cooler's watch lost INDI ({problem}): asking again", flush=True)
                    if failing >= 5:
                        sys.exit("the cooler cannot be watched: the INDI server is stopped, which closes the camera")
                    if client is not None:
                        client.close()
                    client, guards = None, {}
                    time.sleep(2)
        finally:
            if client is not None:
                client.close()
    finally:
        server.terminate()
        server.wait(10)


def live_position(kept):
    """The kept record with its position from the controller's count now, so
    a move by Ekos or INDI's panel counts too; None (unknown) when INDI or the
    reference is not there. A record forgotten after a failure stays
    forgotten: this is only called when one is kept."""
    settings = config.hardware().get("focuser", {})
    reference = settings.get("indi_reference")
    if not reference:
        return None
    try:
        f = IndiFocuser.open()
    except RuntimeError:
        return None
    try:
        ours, its = reference
        return dict(kept, position=round(ours + (f.count() - its) / f.scale))
    except (TypeError, ValueError):
        return None
    finally:
        f.close()


def move_seconds(steps):
    """How long a move of `steps` half-steps takes at the controller's step
    delay ([focuser] indi_scale counts to a half-step)."""
    scale = abs(float(config.hardware().get("focuser", {}).get("indi_scale") or 1))
    return abs(steps) * scale * STEP_DELAY_US / 1e6


class IndiFocuser:
    """myFocuserPro2 through INDI, answering as focuser.Focuser does: move(n)
    in our half-steps (plus is in on the owner's rig), each `scale` of its
    counts ([focuser] indi_scale, -3.125 there: 12,800 to a turn, its counts
    increasing outward with its reverse on). The controller owns the count;
    ours is worked from it and [focuser] indi_reference = [ours, its], never
    added up here. A move is done only when a fresh count equals the one
    asked for (the 1.9.9 driver reads a failed exchange as "not moving"),
    and a move that fails or times out forgets our position: an unexpected
    restart may have lost it."""

    def __init__(self, client, scale, reference=None, device=DEVICE):
        self.client, self.scale, self.reference, self.device = client, float(scale), reference, device

    @classmethod
    def open(cls, port=None, full=True, ms=None):
        import indi
        settings = config.hardware().get("focuser", {})
        try:
            client = indi.Indi(port=settings.get("indi_port", INDI_PORT))
            device = settings.get("indi_device", DEVICE)
            client.wait_for(device, "ABS_FOCUS_POSITION")
        except (OSError, indi.IndiError) as problem:
            raise RuntimeError(f"no myFocuserPro2 on INDI ({problem}): "
                               "./ty bg myfp2 -- ./ty myfp2 serve") from None
        return cls(client, settings.get("indi_scale", -3.125), settings.get("indi_reference"), device)

    def count(self):
        self.client.pump(0.6)       # the driver asks the Nano every 500 ms
        return int(float(self.client.get(self.device, "ABS_FOCUS_POSITION", "FOCUS_ABSOLUTE_POSITION")))

    def busy(self):
        return (self.client.props.get((self.device, "ABS_FOCUS_POSITION")) or {}).get("state") == "Busy"

    def move(self, steps, clock=time.monotonic):
        n = round(steps * self.scale)
        if not n:
            return
        if abs(n) <= 5:
            # INDI 1.9.9's driver publishes a new count only when it changes by
            # more than 5, so a move this small could never be seen to arrive.
            raise ValueError(f"a move of {n} counts is below what the driver reports (6 or more); nothing moved")
        target = self.count() + n
        top = int(float(self.client.get(self.device, "FOCUS_MAX", "FOCUS_MAX_VALUE") or 0))
        if target < 0 or (top and target > top):
            raise ValueError(f"the focuser's travel is 0 to {top}: a move to {target} is outside it; nothing moved")
        end = clock() + abs(n) * STEP_DELAY_US / 1e6 * 1.5 + 30
        try:
            self.client.set(self.device, "ABS_FOCUS_POSITION", FOCUS_ABSOLUTE_POSITION=target)
            # The count first: it reads what the driver has sent, which busy() only looks at.
            while (self.count(), self.busy()) != (target, False):
                # The driver says nothing of a last change of 5 counts or less, so near the target it is asked outright
                # (1 January 2027: it stood at 4671, had last said 4666, and a filter change was stopped for it).
                if abs(self.count() - target) <= 5:
                    self.client.ask_again(self.device)
                if clock() > end:
                    raise RuntimeError(f"the focuser did not reach {target} in time (at {self.count()})")
        except BaseException:
            # Any failure (a timeout, the link gone, an interrupt): stop it and
            # take the position as unknown until a focus finds it again.
            try:
                self.client.set(self.device, "FOCUS_ABORT_MOTION", ABORT="On")
            except Exception:
                pass
            focuser.forget_position()
            raise
        self.keep()

    def keep(self):
        """Our kept position, from the controller's count and the reference;
        only updated, never made again: once forgotten (a failed move, a reset),
        it stays unknown until a focus or a zero sets it."""
        if not self.reference or not (config.DATA / focuser.POSITION_FILE).exists():
            return
        import records
        ours, its = self.reference
        now = time.time()
        records.write(config.DATA / focuser.POSITION_FILE, {
            "position": round(ours + (self.count() - its) / self.scale),
            "zero": f"myFocuserPro2's count {its} = our {ours}", "zeroed": now, "updated": now})

    def speed(self, ms):
        pass

    def full(self):
        pass

    def temperature(self):
        """The DS18B20's °C, or None: no probe said to be fitted (refocusing
        then goes by the stars' size), or the firmware's own stand-in for one
        it did not find."""
        if not has_probe():
            return None
        self.client.pump(0.6)
        try:
            degrees = float(self.client.get(self.device, "FOCUS_TEMPERATURE", "TEMPERATURE"))
        except (TypeError, ValueError):
            return None
        return None if degrees == NO_PROBE_C or not -40 < degrees < 80 else degrees

    def close(self):
        self.client.close()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=("build", "flash", "setup", "status", "serve"))
    ap.add_argument("--port")
    ap.add_argument("--camera", action="store_true", help="serve: the camera's INDI driver too, for Ekos")
    ap.add_argument("--stay", action="store_true", help="serve: with the kit indoors after a night, so the night's end "
                    "leaves it running (it holds the cooler's watch)")
    args = ap.parse_args()
    if args.command == "build":
        build()
    elif args.command == "flash":
        flash(args.port)
    elif args.command == "setup":
        setup(args.port)
    elif args.command == "serve":
        serve(args.port, args.camera)
    else:
        status(args.port)


if __name__ == "__main__":
    main()
