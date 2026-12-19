"""indicam.py's cooling and its reading of the frames, on a pretend driver."""
import pytest

import indicam
import interface

CAM = "Cam"


class Driver:
    """A camera whose sensor falls at `rate` °C a minute, whatever ramp is set."""

    def __init__(self, rate, start=20.0):
        self.rate, self.t, self.now, self.goal, self.aims = rate, 0.0, start, start, []

    def pump(self, seconds):
        self.t += seconds
        self.now = max(self.goal, self.now - self.rate * seconds / 60)

    def get(self, device, name, element=None):
        return str(self.now)

    def set(self, device, name, **items):
        if name == "CCD_TEMP_RAMP":
            self.ramp = items["RAMP_SLOPE"]
            return
        self.goal = items["CCD_TEMPERATURE_VALUE"]
        self.aims.append(self.goal)


def test_the_drivers_ramp_is_used_where_it_holds():
    d = Driver(rate=1.0)
    assert indicam.go(d, CAM, -5, lambda s: None, lambda t: None, clock=lambda: d.t) and d.aims == [-5]


def test_a_ramp_that_does_not_hold_is_stepped():
    d = Driver(rate=20.0)
    assert not indicam.go(d, CAM, -5, lambda s: None, lambda t: None, clock=lambda: d.t)
    steps = d.aims[1:]
    assert max(a - b for a, b in zip(steps, steps[1:])) <= indicam.STEP_C and min(d.aims) == -5
    assert d.t > 10 * 60 and d.ramp == 0       # one of them steers, not both


def test_never_below_the_floor():
    with pytest.raises(interface.Refusal):
        indicam.aim(Driver(1), CAM, -5.5)


def test_the_frames_judged():
    good = {"EXPTIME": 60.0, "GAIN": 800.0, "OFFSET": 50, "CCD-TEMP": -5.0, "DATE-OBS": "x"}
    rows = [{"took_s": 61, "sensor_c": -5.0, "level": 200, "header": good},
            {"took_s": 80, "sensor_c": -4.9, "level": 201, "header": {**good, "GAIN": 100.0, "OFFSET": None}},
            {"error": "timed out"}]
    said = indicam.judge(rows, 60, 800, 50)
    assert (said["asked"], said["arrived"], said["late"]) == (3, 2, 1)
    assert said["header_gaps"] == ["GAIN says 100.0, not 800", "no OFFSET"]


def test_warming_is_stepped_where_the_ramp_did_not_hold():
    class Warming(Driver):
        def pump(self, seconds):
            self.t += seconds
            self.now = self.goal            # follows at once

        def get(self, device, name, element=None):
            return "On" if name == "CONNECTION" else str(self.now)

        def set(self, device, name, **items):
            if name == "CCD_TEMPERATURE":
                super().set(device, name, **items)
            else:
                self.off = items
    d = Warming(rate=1.0, start=-5.0)
    indicam.warm(d, CAM, 20.0, lambda s: None, ramped=False, clock=lambda: d.t)
    assert max(b - a for a, b in zip(d.aims, d.aims[1:])) <= indicam.STEP_C and d.off == {"COOLER_OFF": "On"}
    assert d.t > 20 * 60
