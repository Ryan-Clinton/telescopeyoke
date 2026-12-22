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


@pytest.fixture(autouse=True)
def no_real_keeper(monkeypatch):
    """No test starts the real camera's keeper (keeper.session does, where one can hold the camera)."""
    import keeper
    monkeypatch.setattr(keeper, "supported", lambda: False)
