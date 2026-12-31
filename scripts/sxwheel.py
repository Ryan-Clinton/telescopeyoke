#!/usr/bin/env python3
"""The Starlight Xpress USB filter wheel (7 positions), on the camera's hub.

    ./ty sxwheel status         the filter in the light path and the wheel's size
    ./ty sxwheel move Ha        turn to a filter by its name, or by its number:
    ./ty sxwheel move 3         waits until it has arrived (--timeout, seconds)
    ./ty sxwheel timing         how long it takes over each answer, standing and turning (to 4 and to 1)

The names are [filterwheel] filters in config.toml, position 1 first; with
none set the positions go by number. Set them only once someone has looked:
move 1, then see which filter is in the light path, and so on round. When
the light path (train) has the wheel in it, shoot.py asks the wheel where it
is and writes that into each frame (FILTPOS, and FILTER the name): only a
position the wheel has confirmed, never one assumed.

The wheel is a USB HID device, 1278:0920. Its protocol, as INDI's driver
speaks it (indilib/indi-3rdparty, indi-sx/sxwheel.cpp): every command is
two bytes written, and two bytes read back, always (current filter, number
of filters). (0, 0) only asks. (f, 0) turns to filter f one way round;
(f + 0x80, 0) the shorter way, which is used here. While it turns the
current filter reads 0, and the number reads 0 until the wheel has finished
the turn it makes on power-up. Where that ends is not settled: after an 8 s
cut of its USB power it was back on the filter it had left, 4 and then 6, by
its first answer, 2 s after the camera was back (30 December 2026).
"""
import argparse
import struct
import sys
import time
from pathlib import Path

import config

VENDOR, PRODUCT = 0x1278, 0x0920
SHORTER_WAY = 0x80          # added to the filter number: INDI's "bidirectional" move
POLL = 0.25                 # seconds between questions while it turns, as INDI
TIMEOUT = 20.0              # a whole turn of a 7-position wheel takes a few seconds
READ_MS = 500
BUSY_WAIT = TIMEOUT + 5     # how long a command waits for another's turn of the wheel to finish


class WheelError(Exception):
    pass


def names(cfg=None):
    """The filters' names by position, from [filterwheel] filters; "" for a gap."""
    text = (cfg or config.hardware()).get("filterwheel", {}).get("filters", "")
    if config.DEMO and not str(text).strip(", "):
        import pretendkit
        text = pretendkit.FILTERS
    return [name.strip() for name in str(text).split(",")]


def _hid():
    """The hidapi module that opens /dev/hidraw, which the udev rule makes
    readable. Debian's python3-hid ships two: `hidraw` (the hidraw backend)
    and `hid` (libusb, which needs the USB device node itself and failed to
    open the wheel on 4 November 2026 with the rule in place). `hidraw`
    first; `hid` where only it exists (pip's hidapi on other systems)."""
    for name in ("hidraw", "hid"):
        try:
            return __import__(name)
        except ImportError:
            continue
    raise WheelError("The Python hidapi module is missing: python -m pip install hidapi (install.ps1 does it)"
                     if sys.platform == "win32" else
                     "The Python hidapi module is missing: sudo apt-get install python3-hid (./install.sh does it).")


def give_back(devices="/sys/bus/usb/devices", nodes="/dev/bus/usb", ioctl=None, hid=None, sleep=time.sleep):
    """The wheel given back to the kernel, which makes its /dev/hidraw, when it is on USB with no driver on it; whether it was.
    INDI's HID library takes it from the kernel to open it and does not give it back, and INDI ends a driver by killing it: after
    Ekos nothing else could open the wheel until its lead was pulled (30 December 2026). A wheel INDI has open has a driver on it
    (usbfs) and is left alone."""
    if not sys.platform.startswith("linux"):
        return False
    for device in Path(devices).glob("*"):
        try:
            if [int((device / name).read_text(), 16) for name in ("idVendor", "idProduct")] != [VENDOR, PRODUCT]:
                continue
            free = [one for one in device.glob(f"{device.name}:*") if not (one / "driver").exists()]
            node = Path(nodes, *(f"{int((device / name).read_text()):03d}" for name in ("busnum", "devnum")))
            if not free:
                continue
            if ioctl is None:
                from fcntl import ioctl
            with open(node, "r+b", buffering=0) as wheel:
                for one in free:                # struct usbdevfs_ioctl: the interface, USBDEVFS_CONNECT, no data
                    ioctl(wheel, 0xC0105512, struct.pack("iiP", int((one / "bInterfaceNumber").read_text(), 16), 0x5517, 0))
        except (OSError, ValueError):
            continue                            # not a device, gone as we looked, or not ours to open
        for _ in range(20):                     # udev makes the node, and then lets us open it
            if hid is None or hid.enumerate(VENDOR, PRODUCT):
                break
            sleep(0.1)
        sleep(0.3)
        return True
    return False


def _claim(wait=BUSY_WAIT, sleep=time.sleep, clock=time.monotonic):
    """One process at a time on the wheel, held until it is closed. On
    21 November 2026 it stopped answering as it turned to G, just as another
    process asked its status. A status now waits for the turn to finish. The
    system lets go by itself if the process holding it dies."""
    path = config.DATA / "cache" / "sxwheel.lock"
    path.parent.mkdir(parents=True, exist_ok=True)
    claim = open(path, "a+b")
    end = clock() + wait
    while True:
        try:
            if sys.platform == "win32":
                import msvcrt
                claim.seek(0)
                msvcrt.locking(claim.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(claim.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            return claim
        except OSError:
            if clock() > end:
                claim.close()
                raise WheelError(f"another command has been using the filter wheel for over {wait:g} s") from None
            sleep(POLL)


class Numbered:
    """The wheel's device as Windows wants it written to: the report number first, 0 as this wheel has none. Without it the first
    byte of a command was taken for the number: a status still answered, and a move did nothing (31 December 2026)."""
    def __init__(self, device):
        self.device = device

    def write(self, data):
        return self.device.write([0, *data])

    def read(self, size, ms):
        return self.device.read(size, ms)

    def close(self):
        self.device.close()


class Wheel:
    def __init__(self, device, claim=None):
        self.device = device
        self.claim = claim

    @classmethod
    def open(cls, hid=None):
        if config.DEMO:
            import pretendkit
            return cls(pretendkit.WheelDevice(), _claim())
        if config.hardware().get("filterwheel", {}).get("backend") == "alpaca":
            # Another maker's wheel through its ASCOM driver (alpaca.py).
            import alpaca
            try:
                return alpaca.Wheel.open()
            except (Exception, SystemExit) as problem:
                raise WheelError(f"the Alpaca filter wheel: {getattr(problem, 'message', problem)}") from None
        hid = hid or _hid()
        claim = _claim()
        try:
            device = cls._device(hid)
            return cls(Numbered(device) if sys.platform == "win32" else device, claim)
        except BaseException:
            claim.close()
            raise

    @staticmethod
    def _device(hid):
        """The wheel's device, opened, with its hub port tried if it has gone."""
        device = hid.device()
        try:
            device.open(VENDOR, PRODUCT)
        except (OSError, IOError):
            if give_back(hid=hid):
                try:
                    device = hid.device()
                    device.open(VENDOR, PRODUCT)
                    return device
                except (OSError, IOError):
                    pass                        # said below
            # Dropped off USB with the hub it hangs from (15 November 2026):
            # the hub port tried again before saying it is gone.
            import usbguard
            if not hid.enumerate(VENDOR, PRODUCT) and usbguard.recover(
                    "wheel", say=lambda *a, **k: print(*a, file=sys.stderr, **k)).get("wheel") == "recovered":
                device = hid.device()
                device.open(VENDOR, PRODUCT)
                return device
            if hid.enumerate(VENDOR, PRODUCT):
                raise WheelError("The filter wheel is plugged in but may not be opened: its /dev/hidraw is "
                                 "root's alone. ./install.sh adds the udev rule (/etc/udev/rules.d/99-sxwheel.rules); "
                                 "then unplug and replug the camera's lead.")
            raise WheelError("No Starlight Xpress filter wheel found (USB 1278:0920). Is it plugged "
                             "into the camera's hub, and the camera powered?")
        try:
            import usbguard
            usbguard.remember("wheel")
        except Exception:      # noqa: BLE001 - keeping its place never stops the wheel
            pass
        return device

    def close(self):
        try:
            self.device.close()
        except Exception:
            pass
        if self.claim:
            self.claim.close()      # closing it lets the next command have the wheel
            self.claim = None

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    def _say(self, a, b=0):
        """Two bytes out, and the wheel's (current, total) back. Written
        as INDI writes them, with no report number in front (Windows: Numbered)."""
        if self.device.write([a, b]) < 0:
            raise WheelError("the filter wheel would not take a command")
        reply = self.device.read(2, READ_MS)
        if len(reply) < 2:
            raise WheelError("the filter wheel did not answer")
        return int(reply[0]), int(reply[1])

    def status(self):
        """(current filter, number of filters); current 0 while turning."""
        return self._say(0, 0)

    def position(self, wanted, total, known=None):
        """A filter number from a name or a number, checked against the wheel."""
        known = names() if known is None else known
        text = str(wanted).strip()
        if text.isdigit():
            number = int(text)
        else:
            found = [i + 1 for i, name in enumerate(known[:total]) if name and config.filter_name(name) == config.filter_name(text)]
            if not found:
                listed = ", ".join(f"{i + 1} {n}" for i, n in enumerate(known[:total]) if n)
                raise WheelError(f"No filter named {text!r}. The wheel holds: {listed}." if listed else
                                 f"No filter named {text!r}: the positions have no names yet ([filterwheel] "
                                 "filters); move by number, 1 to the wheel's size.")
            number = found[0]
        if not 1 <= number <= total:
            raise WheelError(f"Filter {number} is not on a {total}-position wheel.")
        return number

    def move(self, wanted, timeout=TIMEOUT, sleep=time.sleep, clock=time.monotonic):
        """Turn to a filter and wait until it is there; its number."""
        end = clock() + timeout
        current, total = self.status()
        while not total:                      # still making its power-up turn
            if clock() > end:
                raise WheelError("the filter wheel never said how many filters it has: is it still turning?")
            sleep(POLL)
            current, total = self.status()
        number = self.position(wanted, total)
        if current == number:
            return number
        self._say(number + SHORTER_WAY, 0)
        while True:
            sleep(POLL)
            current, total = self.status()
            if current == number:
                return number
            if clock() > end:
                raise WheelError(f"the filter wheel did not reach filter {number} within {timeout:g} s "
                                 f"(it says {current or 'still turning'})")


def timing(wheel, places=(4, 1), standing=10, clock=time.monotonic, sleep=time.sleep):
    """How long the wheel takes over an answer, and whether each is the answer to the question just asked: anything already waiting
    before a question, or left after its answer, says it is not. [{"asked", "write_ms", "read_ms", "waiting", "left", "answer"}]."""
    rows = []

    def ask(a):
        waiting, began = wheel.device.read(2, 100), clock()
        if wheel.device.write([a, 0]) < 0:
            raise WheelError("the filter wheel would not take a command")
        wrote = clock()
        answer = wheel.device.read(2, 5000)
        rows.append({"asked": a, "write_ms": round((wrote - began) * 1000, 1), "read_ms": round((clock() - wrote) * 1000, 1),
                     "waiting": list(waiting), "answer": list(answer), "left": list(wheel.device.read(2, 100))})
        if len(answer) < 2:
            raise WheelError("the filter wheel did not answer in 5 s")
        return answer
    for _ in range(standing):
        ask(0)
    for place in places:
        ask(place + SHORTER_WAY)
        end = clock() + TIMEOUT
        while ask(0)[0] != place:
            if clock() > end:
                raise WheelError(f"the filter wheel did not reach filter {place}")
            sleep(0.02)
    return rows


def label(number, known=None):
    known = names() if known is None else known
    name = known[number - 1] if 0 < number <= len(known) else ""
    return f"{number} ({name})" if name else str(number)


def confirmed(hid=None, say=None):
    """(position, name) of the filter in the light path as the wheel itself
    has just said it, for a frame's header: FILTPOS the position, FILTER its
    name, or "position N" while the positions have no names. None when there
    is no wheel, no module, or it is turning: then an imaging run keeps no
    frame at all (shoot.in_the_path) rather than one the wheel did not
    confirm. Never raises; `say` hears why there is none."""
    if config.DEMO:
        return None
    try:
        with Wheel.open(hid) as wheel:
            current, total = wheel.status()
            own = list(getattr(wheel, "names", None) or [])     # an Alpaca wheel's driver names its filters
    except Exception as problem:
        if say:
            say(f"the filter wheel did not answer ({problem})")
        return None
    if not current or not total:
        if say:
            say("the filter wheel is turning, or still on its power-up turn")
        return None
    known = names()
    if not any(known):
        known = own             # the same names a move by name used (alpaca.Wheel.position)
    name = known[current - 1] if current <= len(known) else ""
    return current, name or f"position {current}"


def cards(header, found):
    """Write a confirmed (position, name) into a frame's header."""
    if found:
        header["FILTPOS"], header["FILTER"] = found     # plain values: some cameras give a dict
    return header


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("command", choices=["status", "move", "timing"])
    ap.add_argument("filter", nargs="?", help="for move: a filter's name (as in config.toml) or number")
    ap.add_argument("--timeout", type=float, default=TIMEOUT, help="for move: seconds to wait for it to arrive")
    args = ap.parse_args(argv)
    if args.command == "move" and not args.filter:
        ap.error("move needs a filter's name or number")
    try:
        with Wheel.open() as wheel:
            if args.command == "status":
                current, total = wheel.status()
                if not total:
                    print(f"The wheel is still making its power-up turn (it answered {current}, {total}).")
                elif not current:
                    print(f"Turning; a {total}-position wheel.")
                else:
                    print(f"Filter {label(current)} of {total}.")
                return 0
            if args.command == "timing":
                rows = timing(wheel)
                for row in rows:
                    print(row)
                print(f"{len(rows)} answers: the longest write {max(r['write_ms'] for r in rows)} ms, the longest wait for an answer "
                      f"{max(r['read_ms'] for r in rows)} ms; already waiting before a question {sum(bool(r['waiting']) for r in rows)}, "
                      f"left after its answer {sum(bool(r['left']) for r in rows)}")
                return 0
            number = wheel.move(args.filter, timeout=args.timeout)
            print(f"At filter {label(number)}.")
            return 0
    except WheelError as problem:
        print(f"sxwheel: {problem}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
