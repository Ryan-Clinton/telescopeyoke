#!/usr/bin/env python3
"""Ekos's polar alignment with the moves made by us (docs/roadmap.md, "Polar
alignment"): Ekos takes and solves the three pictures and follows the error
live; in its "manual slew" mode it waits to be told each move is done.

None of that is on KStars's D-Bus. It is in the protocol of Ekos's own remote
app (EkosLive), so `Live` is the smallest server KStars will sign in to, on this
computer only.

  ./ty ekospolar sim      the whole of it on KStars's and INDI's simulators: an
                          error given to the simulated mount, then what Ekos
                          says it is, before and as the bolts are "turned"

The simulator runs with a network, a D-Bus and a home folder of its own
(unshare), so neither the real INDI server, Ekos's own settings nor ekoslive.com
can be reached from it. No mount, no camera. The real mount: ekosmount.py.
"""
import argparse
import base64
import contextlib
import ctypes
import hashlib
import json
import math
import os
import shutil
import signal
import socketserver
import struct
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path

import config
import ekos

APP = ekos.APP
PORT = 3000                     # KStars's own "offline server" address
HOME = config.DATA / "cache" / "ekospolar-sim"
INDEXES = range(4108, 4113)     # astrometry.net's, for the simulated 76' field
MOUNT, CAMERA = "Telescope Simulator", "CCD Simulator"
STEP = 30                       # degrees of RA between pictures


# --- the server KStars signs in to ----------------------------------------

def token(days=30):
    """KStars only reads when the token runs out; nothing checks a signature."""
    def part(d):
        return base64.urlsafe_b64encode(json.dumps(d).encode()).rstrip(b"=").decode()
    return f"{part({'alg': 'none'})}.{part({'exp': int(time.time()) + days * 86400})}.x"


def read_frame(stream):
    """One websocket frame: (last, opcode, data), or None at the end."""
    head = stream.read(2)
    if len(head) < 2:
        return None
    size = head[1] & 127
    if size == 126:
        size, = struct.unpack(">H", stream.read(2))
    elif size == 127:
        size, = struct.unpack(">Q", stream.read(8))
    mask = stream.read(4) if head[1] & 128 else b""
    data = stream.read(size)
    op = head[0] & 15
    if mask and op != 2:        # 2 is a picture: not looked at
        data = bytes(b ^ mask[i & 3] for i, b in enumerate(data))
    return bool(head[0] & 128), op, data


def frame(data, op=1):
    size = len(data)
    length = (bytes([size]) if size < 126 else b"\x7e" + struct.pack(">H", size) if size < 65536
              else b"\x7f" + struct.pack(">Q", size))
    return bytes([128 | op]) + length + data


class _Handler(socketserver.StreamRequestHandler):
    def handle(self):
        line, head = self.rfile.readline().decode(), {}
        while (text := self.rfile.readline().decode().strip()):
            key, value = text.split(":", 1)
            head[key.lower()] = value.strip()
        if not line:
            return
        live = self.server.live
        if "sec-websocket-key" not in head:
            self.rfile.read(int(head.get("content-length", 0)))
            body = json.dumps({"success": True, "token": token(), "username": "telescopeyoke"}).encode()
            self.wfile.write(b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nConnection: close\r\n"
                             b"Content-Length: %d\r\n\r\n" % len(body) + body)
            return
        accept = base64.b64encode(hashlib.sha1(
            (head["sec-websocket-key"] + "258EAFA5-E914-47DA-95CA-C5AB0DC85B11").encode()).digest())
        self.wfile.write(b"HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                         b"Sec-WebSocket-Accept: " + accept + b"\r\n\r\n")
        name = line.split()[1].split("?")[0].strip("/").split("/")[0]       # message, media or cloud
        with live.changed:
            live.links.setdefault(name, self.wfile)
            live.changed.notify_all()
        whole = b""
        while (got := read_frame(self.rfile)) and got[1] != 8:
            last, op, data = got
            if op == 9:
                self.wfile.write(frame(data, 10))
            elif op in (0, 1):
                whole += data
                if last:
                    # KStars signs in twice (its online and offline servers are both
                    # this one) and says everything on both: one of them is heard.
                    if live.links.get("message") is self.wfile:
                        live.heard(whole)
                    whole = b""
        with live.changed:
            if live.links.get(name) is self.wfile:
                del live.links[name]


class Live:
    """KStars's link to its remote app, with us at the other end. `said` is every
    message as (type, payload); wait() returns the first that fits."""

    def __init__(self, port=PORT):
        self.links, self.said, self.changed = {}, [], threading.Condition()
        self.server = socketserver.ThreadingTCPServer(("127.0.0.1", port), _Handler, bind_and_activate=False)
        self.server.allow_reuse_address = self.server.daemon_threads = True
        self.server.server_bind()
        self.server.server_activate()
        self.server.live = self
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def heard(self, data):
        try:
            message = json.loads(data)
        except ValueError:
            return
        with self.changed:
            self.said.append((message.get("type"), message.get("payload")))
            self.changed.notify_all()

    def tell(self, kind, **payload):
        self.links["message"].write(frame(json.dumps({"type": kind, "payload": payload}).encode()))

    def wait(self, test, timeout, since=0, what="an answer", meanwhile=None):
        """(index after it, what test returned) for the first message from `since` on that test accepts;
        `meanwhile` is called twice a second until then."""
        end = time.monotonic() + timeout
        with self.changed:
            at = since
            while True:
                while at < len(self.said):
                    if (found := test(*self.said[at])) is not None:
                        return at + 1, found
                    at += 1
                if (left := end - time.monotonic()) <= 0:
                    raise TimeoutError(f"Ekos did not give {what} in {timeout} s")
                if meanwhile:
                    meanwhile()
                self.changed.wait(min(left, 0.5) if meanwhile else left)

    def linked(self, timeout=20):
        with self.changed:
            if not self.changed.wait_for(lambda: "message" in self.links, timeout):
                raise TimeoutError("KStars did not sign in")
        self.tell("set_client_state", state=True)


def polar(*keys):
    """A test for wait(): the new_polar_state message holding all of these, its vector opened out."""
    def test(kind, payload):
        if kind == "new_polar_state":
            payload = {**payload, **payload.get("vector", {})}
            if all(k in payload for k in keys):
                return payload
    return test


def stage(words):
    """A test for wait(): a stage or message with these words."""
    def test(kind, payload):
        if kind == "new_polar_state":
            text = f"{payload.get('stage', '')} {payload.get('message', '')}"
            if words.lower() in text.lower():
                return text.strip()
    return test


def unless_given_up(test, what):
    """`test` for wait(), ended at once with a TimeoutError if Ekos stops its polar alignment."""
    def either(kind, payload):
        if kind == "new_polar_state" and payload.get("stage") == "Idle":
            raise TimeoutError(f"Ekos gave up on {what}")
        return test(kind, payload)
    return either


def measure(live, move, settings, say=print, timeout=180, step=STEP, meanwhile=None):
    """One measurement: three pictures with move(1) and move(2) between them.
    Ekos's error in arcminutes {"az", "alt", "total"} (Ekos's own signs), and where
    to listen from."""
    live.tell("align_set_all_settings", pAHManualSlew=True, pAHRotation=step, **settings)
    at = len(live.said)
    live.tell("polar_start")
    for n in (1, 2):
        at, _ = live.wait(unless_given_up(stage("Please rotate your mount"), f"picture {n}"), timeout, at,
                          f"picture {n} solved", meanwhile)
        say(f"  picture {n} solved; moving")
        move(n)
        live.tell("polar_slew_done")
    at, error = live.wait(unless_given_up(polar("azError", "altError"), "picture 3"), timeout, at,
                          "the third picture solved", meanwhile)
    return at, {"az": error["azError"] * 60, "alt": error["altError"] * 60, "total": error["error"] * 60}


# --- the simulator --------------------------------------------------------

def prepare(site, home=HOME):
    """The simulator's own home: KStars's settings, and the star indexes its solver needs."""
    app = home / ".var/app" / APP
    stars = app / "data/kstars/astrometry"
    for folder in (app / "config", stars):
        folder.mkdir(parents=True, exist_ok=True)
    for n in INDEXES:
        path = stars / f"index-{n}.fits"
        if not path.exists():
            print(f"fetching {path.name} (once)", flush=True)
            part = path.with_suffix(".part")
            with urllib.request.urlopen(f"http://data.astrometry.net/4100/{path.name}", timeout=60) as web:
                with open(part, "wb") as out:
                    shutil.copyfileobj(web, out)
            part.rename(path)
    here = f"http://localhost:{PORT}"
    (app / "config/kstarsrc").write_text(
        "[GUI]\nRunStartupWizard=false\n\n"
        "[indi]\nshowINDIwindowInitially=false\n\n"
        f"[Location]\nCityName=Simulator\nLatitude={site['latitude']}\nLongitude={site['longitude']}\nElevation=0\n\n"
        f"[EkosLive]\nAutoStartEkosLive=false\nEkosLiveUsername=telescopeyoke\nEkosLiveOfflineServer={here}\n"
        f"EkosLiveOnlineServer={here}\n")


SPACES = ("pid", "net", "mnt")
UNSEALED = 97                   # the seal's answer when it is not one: nothing has been started
# Run first inside, as the seal's process 1. Nothing starts unless its processes, network and mounts are apart from those
# named in $1. Then what would still reach outside by its path is put out of sight, for this seal alone: the desktop's
# runtime folder (its D-Bus, systemd and document service), and the USB devices.
INSIDE = """
for space in pid net mnt; do
    case " $1 " in *" $(readlink /proc/self/ns/$space) "*) echo "NOT SEALED ($space): nothing was started" >&2; exit 97;; esac
done
[ $$ = 1 ] || { echo "NOT SEALED (process $$): nothing was started" >&2; exit 97; }
set -e
if [ -d "$XDG_RUNTIME_DIR" ]; then mount -t tmpfs -o mode=700 tmpfs "$XDG_RUNTIME_DIR"; fi
if [ -d /dev/bus/usb ]; then mount -t tmpfs tmpfs /dev/bus/usb; fi
for lead in /dev/ttyUSB* /dev/ttyACM* /dev/hidraw*; do if [ -e "$lead" ]; then mount --bind /dev/null "$lead"; fi; done
ip link set lo up
bus=$2; shift 2
exec dbus-run-session --dbus-daemon="$bus" -- "$@"
"""


def desktop_noise(line):
    """A line of the sealed run's own D-Bus and desktop portals, which find no desktop there: nothing about the telescope."""
    return not line.strip() or line.startswith(("dbus-", "(/usr/libexec/", "(xdg-", "Authorization required"))


def spaces():
    return " ".join(os.readlink(f"/proc/self/ns/{space}") for space in SPACES)


def sealed(argv, script=Path(__file__).resolve(), home=HOME):
    """This command (or `script`) again, where it can reach nothing real: its own network (loopback only), processes,
    mounts, D-Bus and home, no USB device; refused where that cannot be had (UNSEALED). `./ty ekossim seal` tries it.

    Its own processes, as Ekos runs `pkill indiserver` when it starts a profile and finds one: a KStars that was not Flatpak's,
    sealed in all but that, ended the real camera's server twice as it cooled (29 December 2026)."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("XDG_") or k == "XDG_RUNTIME_DIR"}
    env.update(FLATPAK_USER_DIR=str(Path.home() / ".local/share/flatpak"), HOME=str(home), TY_POLAR_SEALED="1")
    # The bus goes with the seal too: a stopped run left its dbus-daemon, and what that had started (28 December 2026).
    bus = home / "bus-daemon"
    home.mkdir(parents=True, exist_ok=True)
    bus.write_text('#!/bin/sh\nexec setpriv --pdeathsig KILL dbus-daemon "$@"\n')
    bus.chmod(0o755)
    if (os.environ.get("TY_SIM_WINDOW") or "--window" in argv) and Path(key := os.environ.get("XAUTHORITY", "")).is_file():
        shutil.copyfile(key, home / "display-key")          # to be shown on the desktop; its own is in the folder put out of sight
        env["XAUTHORITY"] = str(home / "display-key")
    # A job is stopped by a signal to this process alone: PR_SET_PDEATHSIG takes the seal with it, and
    # what is inside sets the same to close its KStars and servers (they outlived every stop until 26 December 2026).
    libc = ctypes.CDLL(None)
    if subprocess.run(["unshare", "-rn", "true"], capture_output=True).returncode:
        print("NOT SEALED: this computer does not let a program make a sandbox of its own, so Ekos's simulators were not started. Ubuntu "
              "refuses it from 23.10 on unless its administrator allows it (kernel.apparmor_restrict_unprivileged_userns).", file=sys.stderr)
        return UNSEALED
    return subprocess.run(["unshare", "-rn", "--pid", "--fork", "--mount-proc", "--kill-child", "sh", "-c", INSIDE, "sh", spaces(), str(bus),
                           sys.executable, str(script), *argv], env=env, preexec_fn=lambda: libc.prctl(1, signal.SIGKILL)).returncode


def keep_log(home, most=10):
    """The last run's kstars.log kept under its own time, the newest `most` of them (26 December
    2026: a second start wiped the record of a night's first run)."""
    log = home / "kstars.log"
    if log.exists():
        log.rename(home / time.strftime("kstars-%Y%m%d-%H%M%S.log", time.localtime(log.stat().st_mtime)))
    for old in sorted(home.glob("kstars-*.log"))[:-most]:
        old.unlink()


def below(pid):
    """[(pid, when it began)] of this process and all it started."""
    parent = {}
    for stat in Path("/proc").glob("[0-9]*/stat"):
        with contextlib.suppress(OSError, IndexError):
            parent[int(stat.parent.name)] = int(stat.read_text().rsplit(")", 1)[1].split()[1])
    found = [pid]
    for one in found:
        found += [child for child, its in parent.items() if its == one]
    return [(one, began) for one in found if (began := ekos.started(one))]


class Kstars:
    """KStars started by `command`, its Ekos on `profile`, signed in to a Live."""

    def __init__(self, command, home, profile, say=print):
        self.live = Live()
        keep_log(home)
        with open(home / "kstars.log", "w") as log:
            self.kstars = subprocess.Popen(command, stdout=log, stderr=log)
        try:
            ekos.open_ekos(self.kstars)
            ekos.ask("Ekos", "setEkosLiveUser", "ty", "ty")
            ekos.ask("Ekos", "setEkosLiveConnected", "true")
            self.live.linked()
            say("  KStars is signed in to our server")
            ekos.connect(profile)
            self.live.wait(polar("enabled"), 60, what="its polar alignment ready")
        except BaseException:
            self.close()
            raise

    def close(self):
        ours = below(self.kstars.pid)   # before the first of them goes: the wrapper's end leaves KStars and its servers
        if self.kstars.poll() is None:  # ours gone, the one on the bus is somebody else's
            ekos.close_ekos()
        with contextlib.suppress(subprocess.TimeoutExpired):
            self.kstars.wait(15)
        for how in (signal.SIGTERM, signal.SIGKILL):
            ours = [(pid, began) for pid, began in ours if ekos.started(pid) == began]
            for pid, _ in ours:
                with contextlib.suppress(ProcessLookupError):
                    os.kill(pid, how)
            if ours:
                time.sleep(3)


class Simulated(Kstars):
    """KStars on its simulators inside the seal."""

    def __init__(self, say=print, home=HOME, command=None):
        import indi
        if os.environ.get("TY_POLAR_SEALED") != "1" or Path(os.environ["HOME"]) != home:
            sys.exit("only inside its own network: ./ty ekospolar sim")
        # Stopped as a job, only the seal round us ends: told of it, whoever made this closes it on the way out
        # (29 December 2026: two stopped runs left their KStars and servers).
        signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
        ctypes.CDLL(None).prctl(1, signal.SIGTERM)
        # No sound: its alerts came out of the laptop at night (29 December 2026).
        super().__init__(command or ["flatpak", "run", "--env=QT_QPA_PLATFORM=offscreen", "--nosocket=pulseaudio", "--nodevice=all",
                                     f"--filesystem={home}", APP],
                         home, "Simulators", say)
        try:
            self.indi = indi.Indi()
            for name in ("MOUNT_MODEL", "EQUATORIAL_EOD_COORD", "ON_COORD_SET"):
                self.indi.wait_for(MOUNT, name, 20)
            self.indi.wait_for(CAMERA, "SIMULATOR_SETTINGS", 20)
        except BaseException:
            self.close()
            raise

    def axis(self, west, low, zero=0.0):
        """The simulated mount's polar error, arcminutes on the sky: west of the pole, below it.

        `zero` is the hour-angle term (base_turn)."""
        self.indi.set(MOUNT, "MOUNT_MODEL", MM_IH=zero, MM_MA=west, MM_ME=low)

    def goto(self, ra_hours, dec):
        self.indi.set(MOUNT, "ON_COORD_SET", TRACK="On")
        self.indi.set(MOUNT, "EQUATORIAL_EOD_COORD", RA=ra_hours % 24, DEC=dec)
        self.indi.wait(lambda: self.indi.props[(MOUNT, "EQUATORIAL_EOD_COORD")]["state"] == "Ok", 120, "the move")


def sky_at(site, sidereal):
    """The same latitude where the sidereal time is this many degrees now: a pretend run has the same stars at any hour. By the site's
    own sky the field went with the hour (28 December 2026): none of 23 pictures failed to solve at RA 0h, dec 50, and 16 of 24 at
    6.4h; and at dec 60 the angle solved for scattered by 0.02 degrees at 16h, for 0.002 at 15.3h."""
    turning = (18.697374558 + 24.06570982441908 * (time.time() / 86400 - 10957.5)) % 24 * 15       # at Greenwich
    return dict(site, longitude=round((sidereal - turning + 180) % 360 - 180, 3))


def base_turn(was, now, latitude):
    """The hour-angle term that goes with the axis moving from `was` to `now` (arcminutes
    west of the pole, on the sky) when the base is turned.

    Turning the base goes round the vertical, which is part round the pole: the tube
    swings in hour angle too. The simulator's MM_MA leaves that out, and a live figure
    followed without it comes out 10-25' wrong (19 December 2026)."""
    return (was - now) * math.tan(math.radians(latitude))


def words(error):
    return f"azimuth {error['az']:+.1f}', altitude {error['alt']:+.1f}', in all {error['total']:.1f}'"


def sim(west, low, say=print):
    import mount
    site = config.example()["site"]
    cos_lat = math.cos(math.radians(site["latitude"]))
    failed = []

    def step(what, ok, detail=""):
        if not ok:
            failed.append(what)
        say(f"  {'ok  ' if ok else 'FAIL'} {what}{': ' + detail if detail else ''}")

    ekos = Simulated(say)
    live = ekos.live
    try:
        ra = (mount.true_sidereal(site) - 10) / 15       # 10° past the meridian, so no step crosses it
        ekos.axis(west, low)
        ekos.goto(ra, 50)
        say(f"  given to the mount: {west:+.1f}' west of the pole on the sky, {low:+.1f}' below it")
        began = time.monotonic()
        at, error = measure(live, lambda n: ekos.goto(ra - n * STEP / 15, 50),
                            {"pAHExposure": 2, "pAHRefreshAlgorithm": "Plate Solve", "kcfg_PAHAutoPACCorrection": False},
                            say)
        say(f"  Ekos, {time.monotonic() - began:.0f} s: {words(error)}")
        # Which way it counts, found here rather than assumed: on the sky, or as a turn of the base.
        for name, scale in (("on the sky", 1), ("a turn of the base", 1 / cos_lat)):
            say(f"       azimuth as {name} would be {abs(west) * scale:.1f}'")
        turn = min((abs(abs(error["az"]) - abs(west) * s), s) for s in (1, 1 / cos_lat))[1]
        sign_az = math.copysign(1, error["az"] * west)
        sign_alt = math.copysign(1, error["alt"] * low)
        step("the size of both errors, within 1'",
             abs(abs(error["az"]) - abs(west) * turn) < 1 and abs(abs(error["alt"]) - abs(low)) < 1,
             f"azimuth is {'a turn of the base' if turn != 1 else 'on the sky'}, "
             f"{'+' if sign_az > 0 else '-'} when the axis is west; altitude {'+' if sign_alt > 0 else '-'} when low")

        live.tell("polar_refresh", value=2)

        def seen(new_west, new_low, label):
            nonlocal at
            ekos.axis(new_west, new_low, base_turn(west, new_west, site["latitude"]))
            at = len(live.said)
            want_az, want_alt = new_west * turn * sign_az, new_low * sign_alt
            last, t = None, time.monotonic()

            def near(kind, payload):
                nonlocal last
                if (got := polar("updatedAZError", "updatedALTError")(kind, payload)) and got["updatedError"] >= 0:
                    last = (got["updatedAZError"] * 60, got["updatedALTError"] * 60)
                    if abs(last[0] - want_az) < 1 and abs(last[1] - want_alt) < 1:
                        return last
            try:
                at, _ = live.wait(near, 60, at)
                ok = True
            except TimeoutError:
                ok = False
            got = f"azimuth {last[0]:+.1f}', altitude {last[1]:+.1f}'" if last else "nothing"
            step(label, ok, f"wanted {want_az:+.1f}', {want_alt:+.1f}'; it says {got} after {time.monotonic() - t:.0f} s")

        seen(west, low, "the live figure before any turn")
        seen(west / 2, low, "azimuth half turned out")
        seen(west / 2, low / 2, "then altitude half turned out")
        seen(-west / 4, 0, "azimuth turned past, altitude right")

        # No stars: cloud, or the cap on.
        stars = ekos.indi.get(CAMERA, "SIMULATOR_SETTINGS", "SIM_LIMITINGMAG")
        ekos.indi.set(CAMERA, "SIMULATOR_SETTINGS", SIM_LIMITINGMAG=0)
        at = len(live.said)
        try:
            at, _ = live.wait(lambda k, p: True if k == "new_polar_state" and p.get("updatedError", 0) < 0 else None,
                              200, at)
            step("no stars is said, as an error of -1", True)
        except TimeoutError as why:
            step("no stars is said, as an error of -1", False, str(why))
        ekos.indi.set(CAMERA, "SIMULATOR_SETTINGS", SIM_LIMITINGMAG=stars)
        seen(-west / 4, 0, "and it picks up when they are back")

        at = len(live.said)
        live.tell("polar_stop")
        try:
            step("stopping it is answered", True, live.wait(stage("idle"), 20, at)[1])
        except TimeoutError as why:
            step("stopping it is answered", False, str(why))
        ekos.goto(ra, 50)
        _, again = measure(live, lambda n: ekos.goto(ra - n * STEP / 15, 50), {"pAHExposure": 2}, say)
        step("a fresh measurement agrees with the live figure, within 1'",
             abs(again["az"] + west / 4 * turn * sign_az) < 1 and abs(again["alt"]) < 1, words(again))
        live.tell("polar_stop")
    finally:
        (HOME / "said.json").write_text(json.dumps([m for m in live.said if m[0] in ("new_polar_state", "new_align_state")],
                                                   indent=1))
        ekos.close()
    say("all as given" if not failed else f"{len(failed)} not as expected: {'; '.join(failed)}")
    return 1 if failed else 0


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=["sim"])
    parser.add_argument("--west", type=float, default=24.0, help="arcminutes on the sky the axis is west of the pole")
    parser.add_argument("--low", type=float, default=15.0, help="arcminutes the axis is below the pole")
    args = parser.parse_args()
    if os.environ.get("TY_POLAR_SEALED") == "1":
        sys.exit(sim(args.west, args.low, lambda text: print(text, flush=True)))
    if not shutil.which("flatpak") or not shutil.which("unshare"):
        sys.exit("It needs KStars's Flatpak and unshare (util-linux)")
    prepare(config.example()["site"])
    sys.exit(sealed(sys.argv[1:]))


if __name__ == "__main__":
    main()
