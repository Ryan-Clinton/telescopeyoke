"""Pretend time for the tests (3 December 2026): the pretend mount moves by
a clock that a wait moves forward at once, so a 10° jog or an 8 s stall
deadline costs no real seconds. Only the tests' clock changes: the mount's
code and its timings are the real ones."""
import sys as _sys
from pathlib import Path as _Path

# The scripts are in scripts/ (22 December 2026): tests import them by name.
_sys.path.insert(0, str(_Path(__file__).resolve().parents[1] / "scripts"))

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


@pytest.fixture(autouse=True)
def no_real_keeper(monkeypatch):
    """No test starts the real camera's keeper (keeper.session does, where one can hold the camera)."""
    import keeper
    monkeypatch.setattr(keeper, "supported", lambda: False)
