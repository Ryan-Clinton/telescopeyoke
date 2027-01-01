"""The warm-up ends by what the cooler is doing, not by a temperature read hours before.

1 January 2027: the sensor's temperature before cooling (20 °C, in the house) is never reached again on a
night at 4 °C. Each route (altair.py's own, and INDI's) on a pretend sensor, air and clock.
"""
import threading

import pytest

import altair
import indicam
import keeper

CAM = "Altair 183M"


class Sky:
    """A sensor drawn to the air, held below it by a cooler with a set point. No heater: above the air it draws nothing."""

    def __init__(self, sensor, air, says=True, sticks=False):
        self.sensor, self.air, self.says, self.sticks = sensor, air, says, sticks
        self.t, self.goal, self.ramped, self.held, self.on = 0.0, sensor, True, sensor, True

    def pass_time(self, seconds):
        for _ in range(int(seconds)):
            self.t += 1
            self.held = min(self.goal, self.held + 1 / 60) if self.ramped else self.goal
            top = min(self.air, self.held) if self.on else self.air
            self.sensor += max(-0.05, min(0.05, top - self.sensor))

    def drive(self):
        return 40.0 if self.on and self.held < self.air - 0.1 else 0.0


class Direct(Sky):
    """As the maker's library is asked."""
    HRESULTException = RuntimeError
    ALTAIRCAM_OPTION_TEC = 1

    def put_Temperature(self, tenths):
        self.goal = tenths / 10

    def put_Option(self, option, value):
        self.on = bool(value) or self.sticks

    def get_Option(self, option):
        return int(self.on)


def direct(sky, before):
    sky.ramped = False
    cam = object.__new__(altair.AltairCamera)
    cam.flags, cam.target, cam.level, cam.ambient, cam.disobeying = altair.TEC, sky.sensor, sky.sensor, before, False
    cam.handle = cam.lib = sky
    cam.temperature = lambda: sky.sensor
    cam.tec_power = lambda: (sky.drive() / 10, sky.drive() / 100) if sky.says else None
    off = cam.warm_up(say=lambda _: None, sleep=sky.pass_time, clock=lambda: sky.t, cancel=threading.Event())
    return keeper.warmed_words(off, sky.sensor, before, cam.warm_finished, cam.warm_from, cam.warm_idle or cam.warm_still)


class Indi(Sky):
    """As INDI's driver is asked."""
    pump = Sky.pass_time

    def get(self, device, name, element=None):
        return {"CONNECTION": "On", "CCD_TEMPERATURE": str(self.sensor), "CCD_COOLER_POWER": str(self.drive()) if self.says else None,
                "CCD_COOLER": "On" if self.on == (element == "COOLER_ON") else "Off"}[name]

    def set(self, device, name, **items):
        if name == "CCD_COOLER":
            self.on = self.sticks
        else:
            self.goal = items["CCD_TEMPERATURE_VALUE"]


@pytest.fixture(autouse=True)
def apart(monkeypatch, tmp_path):
    monkeypatch.setattr(indicam, "AIM_FILE", tmp_path / "aim.json")
    monkeypatch.setattr(indicam, "faulted", lambda: None)
    monkeypatch.setattr(indicam, "no_fault", lambda *_: None)


def through_indi(sky, before):
    return indicam.warm(sky, CAM, before, lambda _: None, ramped=True, clock=lambda: sky.t)


@pytest.mark.parametrize("air", [15.0, 4.0, 0.5, -4.0, -8.0])
def test_a_night_grown_colder_is_still_a_finished_warm_up(air):
    """Down to air colder than the sensor was held, where it never rises at all."""
    sky = Direct(-5.0, air)
    assert direct(sky, 20.0).endswith(keeper.SAFE) and not sky.on and sky.t <= altair.WARM_MOST_S
    sky = Indi(-5.0, air)
    got = through_indi(sky, 20.0)
    assert got["reached"] and got["cooler_off"] and sky.t < 2700
    assert sky.sensor == pytest.approx(air, abs=3.1)


def test_a_hold_begun_on_a_cold_camera_is_not_cut_off_cold():
    """Begun again after a crash, where the sensor began is the cold it was held at."""
    sky = Indi(-5.0, 12.0)
    assert through_indi(sky, -5.0)["reached"] and sky.sensor > 11


@pytest.mark.parametrize("air", [25.0, 4.0, -4.0])
def test_with_no_cooler_power_said_it_ends_by_itself(air):
    """The cooler off, then the sensor watched until it stands still: finished, nobody asked anything."""
    sky = Direct(-5.0, air, says=False)
    assert direct(sky, 20.0).endswith(keeper.SAFE)
    assert not sky.on and sky.t <= altair.WARM_MOST_S + altair.STAND_MOST_S
    sky = Indi(-5.0, air, says=False)
    got = through_indi(sky, 20.0)
    assert got["reached"] and got["cooler_off"] and sky.t <= 2700


def test_a_hold_begun_cold_with_no_power_said_is_watched_once_its_cooler_is_off():
    sky = Indi(-5.0, 12.0, says=False)
    assert through_indi(sky, -5.0)["reached"] and sky.sensor > 11


@pytest.mark.parametrize("reads", [lambda t: -t / 30, lambda t: None, lambda t: t / 60])
def test_falling_unread_or_still_rising_with_the_cooler_off_is_not_warm(reads):
    """Falling or unread is a fault's sign; one still rising when the watch ends is not known to be warm."""
    t = [0.0]
    assert not altair.stands_still(lambda: reads(t[0]), lambda _: None, lambda s: t.__setitem__(0, t[0] + s))
    assert t[0] <= altair.STAND_MOST_S + altair.STAND_EVERY_S


def test_a_cooler_that_stays_on_is_never_said_to_be_off():
    assert not direct(Direct(-5.0, 4.0, sticks=True), 20.0).endswith(keeper.SAFE)
    assert not through_indi(Indi(-5.0, 4.0, sticks=True), 20.0)["cooler_off"]
