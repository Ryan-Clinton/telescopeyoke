"""Pretend time for the tests (3 December 2026): the pretend mount moves by
a clock that a wait moves forward at once, so a 10° jog or an 8 s stall
deadline costs no real seconds. Only the tests' clock changes: the mount's
code and its timings are the real ones."""
import os as _os
import sys as _sys
import tempfile as _tempfile
from pathlib import Path as _Path

# The tests' own install (22 December 2026: tests had written their plans
# over the real nights' copies in cache/schedules). Set before any of the
# project is imported, as paths are fixed at import: a fresh home with no
# config.toml (so the example's site and equipment, where nothing may move),
# and every kept file under it. The real install is checked unchanged at the
# end (pytest_sessionfinish).
_REAL = _Path(__file__).resolve().parents[1]
_HOME = _Path(_tempfile.mkdtemp(prefix="ty-tests-"))
_os.environ["TY_HOME"] = str(_HOME)
_os.environ["TY_DATA"] = str(_HOME / "data")
# A config.toml of the tests' own: the example's, so its site (where nothing
# may move) and its equipment, never the owner's.
(_HOME / "config.toml").write_text((_Path(__file__).resolve().parents[1] / "config.example.toml")
                                   .read_text(encoding="utf-8"), encoding="utf-8")
_os.environ["JOBS_MACHINE"] = str(_HOME / "machine")     # not the machine's own job reservations
_os.environ.pop("TY_RIG", None)
_os.environ.pop("TY_CAMERA", None)

# The scripts are in scripts/ (22 December 2026): tests import them by name.
_sys.path.insert(0, str(_REAL / "scripts"))
import ekos as _ekos  # noqa: E402

_ekos.USERDB = _HOME / "no-kstars.sqlite"     # a kept skyline goes into KStars: never the person's own from a test

# What a test must never change in the real install.
_GUARDED = ("config.toml", "rigs", "cache", "frames", "web", "calibration", "horizon", "spots", "MOTION_LOCKED")
# Written by the services that run beside the tests (the satellite timer, the
# status page's server, the session's hooks), not by a test: the tests' own
# web/ and cache/ are under their own data folder.
_SKIP_CHANGES = ("cache/jobs/", "cache/sent.jsonl", "cache/agent-log.jsonl", "cache/satellite/",
                 "cache/meteosource_", "cache/weathercentres_", "cache/weather8w_", "cache/improver_", "cache/metobs_",
                 "cache/sky_predictions", "cache/sky_seen", "cache/rig-hook/", "cache/qa/", "cache/cloud_", "cache/rain", "cache/news.seen",
                 "cache/activity", "cache/usb_seen.json", "web/status.json", "web/index.html",
                 "web/pictures.html", "web/clouds.jpg")


def _snapshot():
    seen = {}
    for name in _GUARDED:
        top = _REAL / name
        if top.is_file():
            seen[name] = top.stat().st_mtime_ns
        elif top.is_dir():
            for path in top.rglob("*"):
                rel = str(path.relative_to(_REAL))
                if path.is_file() and not rel.startswith(_SKIP_CHANGES):
                    seen[rel] = path.stat().st_mtime_ns
    return seen


# Files the telescope's own programs keep rewriting while they run (the keeper,
# a polar alignment, the sky camera): seen changing under a test run that could
# not write there at all (28 December 2026). A change to one of these that this
# process did not make is said and does not fail the run.
_LIVE = ("cache/keeper.json", "cache/last_solve.json", "cache/mount-owner.json", "cache/mount_moved.json",
         "cache/moved_log.jsonl", "cache/pointing.json", "cache/polar_stream.json", "cache/skycam-compare/",
         "web/latest.jpg", "web/latest.json")
_WROTE = set()          # what this process itself opened to write, moved or removed in the real install


def _audit(event, args):
    if event == "open":
        path, mode, flags = args
        if not (isinstance(mode, str) and set(mode) & set("wax+") or
                isinstance(flags, int) and flags & (_os.O_WRONLY | _os.O_RDWR | _os.O_CREAT | _os.O_TRUNC)):
            return
        paths = (path,)
    elif event in ("os.rename", "os.link", "os.symlink"):
        paths = args[:2]
    elif event in ("os.remove", "os.truncate", "os.utime"):
        paths = args[:1]
    else:
        return
    for path in paths:
        if isinstance(path, (str, bytes, _os.PathLike)):
            full = _os.path.realpath(_os.fsdecode(path))
            if full.startswith(str(_REAL) + _os.sep):
                _WROTE.add(_os.path.relpath(full, _REAL))


_BEFORE = _snapshot()
_sys.addaudithook(_audit)


def _blame(changed, wrote):
    """(changes that fail the run, changes other programs made): a live file fails it only when this process wrote it."""
    ours = [k for k in changed if k in wrote or not k.startswith(_LIVE)]
    return ours, [k for k in changed if k not in ours]


def pytest_sessionfinish(session, exitstatus):
    after = _snapshot()
    changed = sorted(k for k in set(_BEFORE) | set(after) if _BEFORE.get(k) != after.get(k))
    ours, live = _blame(changed, _WROTE)
    if ours:
        session.exitstatus = 1
        print(f"\nTESTS CHANGED THE REAL INSTALL ({len(ours)} files): " +
              ", ".join(k + (" (this process)" if k in _WROTE else " (not this process: a child of it, or another program)")
                        for k in ours[:20]))
    if live:
        print(f"\nchanged by the telescope's running programs, not by these tests: {', '.join(live[:20])}")

import time

import pytest

import simulator


class PretendTime:
    """A clock that starts at the real time; sleep() moves it on at once,
    and every reading moves it on a millisecond, so a loop that polls
    without sleeping still sees time pass."""

    def __init__(self):
        self.now = time.time()
        self.began = time.monotonic()

    def time(self):
        self.now += 0.001
        return self.now

    def monotonic(self):
        return self.began + (self.time() - self.began_wall)

    def sleep(self, seconds):
        self.now += max(0.0, seconds)


@pytest.fixture
def pretend_time(monkeypatch):
    clock = PretendTime()
    clock.began_wall = clock.now
    monkeypatch.setattr(time, "time", clock.time)
    monkeypatch.setattr(time, "monotonic", clock.monotonic)
    monkeypatch.setattr(time, "sleep", clock.sleep)
    # Each pretend device's clock= default is fixed when the class is read.
    for kind, place in ((simulator.SimulatedBoard, 1), (simulator.SimulatedHandset, 2)):
        defaults = list(kind.__init__.__defaults__)
        defaults[place] = clock.time
        monkeypatch.setattr(kind.__init__, "__defaults__", tuple(defaults))
    return clock


# The sky of the tests (22 December 2026): one night, not the hour the suite
# runs, so a test that aims at M31 or M27 passes at 08:00 as at 01:00. At
# 2026-10-03 20:45 UT both are 56° up from the example site and the Sun is
# below -18°. Astropy's Time.now() starts there and runs on with time.time()
# (the pretend clock where a test has it), so the mount's sidereal time and a
# target's altitude agree.
SKY_START = 1791060300.0          # 2026-10-03 20:45:00 UT
_REAL_START = time.time()


@pytest.fixture(autouse=True)
def fixed_sky(monkeypatch):
    from astropy.time import Time

    import mount
    monkeypatch.setattr(Time, "now", classmethod(
        lambda cls: Time(SKY_START + (time.time() - _REAL_START), format="unix")))
    # No skyline but the one a test gives: the install's own [horizon] notes
    # (the owner's house and tree) are not the tests'.
    monkeypatch.setattr(mount, "behind", lambda *args, **kwargs: None)


# The real install's services: EQMod's INDI server, Ekos's (the focuser and
# the camera), PHD2, the status page and the console. No test talks to one
# (22 December 2026): a connection to these ports on this machine is refused,
# as is opening a real serial port. A test's own server uses another port.
REAL_PORTS = {7624, 7625, 4400, 8080, 8081}


@pytest.fixture(autouse=True)
def no_real_equipment(monkeypatch):
    import socket
    real_connect = socket.socket.connect

    def connect(self, address):
        if isinstance(address, tuple) and len(address) >= 2 and address[1] in REAL_PORTS \
                and str(address[0]) in ("127.0.0.1", "localhost", "::1", "0.0.0.0"):
            raise ConnectionRefusedError(111, f"tests do not talk to the real service on port {address[1]}")
        return real_connect(self, address)
    monkeypatch.setattr(socket.socket, "connect", connect)
    try:
        import serial
    except ImportError:
        return

    def no_port(*args, **kwargs):
        port = kwargs.get("port", args[0] if args else None)
        if port and str(port).startswith(("/dev/tty", "COM")):
            raise serial.SerialException(f"tests do not open the real port {port}")
        return real_serial(*args, **kwargs)
    real_serial = serial.Serial
    monkeypatch.setattr(serial, "Serial", no_port)


@pytest.fixture(autouse=True)
def no_real_processes(monkeypatch):
    """A test sees no running process and signals none it did not start: the
    night's end, the kit-in and the rain guard find processes by name, and a
    test running them stopped the rehearsal's rain watches twice (22 December
    2026; on a night, the owner's own). A test that needs some gives its own
    list (monkeypatch host.processes or host.ours after this)."""
    import os
    import host
    monkeypatch.setattr(host, "processes", lambda: [])
    monkeypatch.setattr(host, "ours", lambda: [])
    mine = os.getpid()
    real_kill = os.kill

    def kill(pid, sig):
        try:
            parent = int(open(f"/proc/{pid}/stat").read().rsplit(")", 1)[1].split()[1])
        except (OSError, ValueError, IndexError):
            parent = None
        if pid != mine and parent != mine and sig != 0:
            raise PermissionError(f"tests do not signal process {pid}, which they did not start")
        return real_kill(pid, sig)
    monkeypatch.setattr(os, "kill", kill)


@pytest.fixture(autouse=True)
def own_pretend_mount(monkeypatch, tmp_path):
    """The demo keeps its pretend mount's axes between commands (simulator.
    handset_state): each test starts with its own, at home."""
    import simulator
    monkeypatch.setattr(simulator, "handset_state", lambda: tmp_path / "demo_handset.json")


@pytest.fixture(autouse=True)
def own_motion_lock(monkeypatch, tmp_path):
    """The motion lock as a file of the test's own: the real one (in the
    checkout, its path fixed in the code) is neither read nor made by a test."""
    import mount
    monkeypatch.setattr(mount, "LOCK_FILE", tmp_path / "MOTION_LOCKED")


@pytest.fixture(autouse=True)
def no_real_keeper(monkeypatch):
    """No test starts the real camera's keeper (keeper.session does, where one can hold the camera)."""
    import keeper
    monkeypatch.setattr(keeper, "supported", lambda: False)
