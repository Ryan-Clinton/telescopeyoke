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
    good = {"EXPTIME": 60.0, "GAIN": 800.0, "OFFSET": 50, "CCD-TEMP": -5.0, "DATE-OBS": "2026-12-19T23:00:00",
            "XBINNING": 1, "READSPD": 0, "SET-TEMP": -5.0}
    rows = [{"took_s": 61, "sensor_c": -5.0, "level": 200, "header": good},
            {"took_s": 80, "sensor_c": -4.9, "level": 201, "header": {**good, "GAIN": 100.0, "OFFSET": None}},
            {"error": "timed out"}]
    said = indicam.judge(rows, 60, 800, 50)
    assert (said["asked"], said["arrived"], said["late"]) == (3, 2, 1)
    assert said["header_gaps"] == ["GAIN says 100.0, not 800", "no OFFSET"]


def test_a_header_is_checked_against_the_sensor_and_the_clock():
    card = {"EXPTIME": 60.0, "GAIN": 800, "OFFSET": 50, "CCD-TEMP": 21.0, "DATE-OBS": "not a time"}
    said = indicam.gaps(card, 60, 800, 50, sensor=-5.0, asked=1797721943.0)
    assert {"CCD-TEMP is not the sensor's temperature", "DATE-OBS cannot be read", "no XBINNING", "no READSPD"} <= set(said)


def test_a_fall_straight_to_the_target_is_no_ramp():
    d = Driver(rate=60.0)           # 5 °C in 5 s
    d.now = d.goal = 0.0
    assert not indicam.go(d, CAM, -5, lambda s: None, lambda t: None, clock=lambda: d.t)


def test_a_sensor_that_stops_short_is_said():
    class Stuck(Driver):
        def pump(self, seconds):
            super().pump(seconds)
            self.now = max(self.now, -0.9)
    d = Stuck(rate=20.0)
    with pytest.raises(interface.Refusal, match="stayed at -0.9"):
        indicam.go(d, CAM, -5, lambda s: None, lambda t: None, clock=lambda: d.t)


def test_a_sensor_colder_than_it_was_told_is_stopped(monkeypatch):
    d, sent, kept = Driver(1.0), [], []
    d.set = lambda device, name, **items: sent.append((name, items))
    monkeypatch.setattr(indicam, "latch_fault", lambda why, kind: kept.append(kind))
    guard = indicam.Guard(d, CAM, clock=lambda: d.t)
    d.aimed, d.now = 11.0, -8.8     # 19 November 2026
    guard()
    d.t += 10
    with pytest.raises(interface.Refusal):
        guard()
    assert sent == [("CCD_COOLER", {"COOLER_OFF": "On"}), ("CONNECTION", {"DISCONNECT": "On"})] and kept == [indicam.RUNAWAY]


def test_a_kept_fault_refuses_the_connection(monkeypatch):
    monkeypatch.setattr(indicam, "fault_latched", lambda: {"reason": "x", "cleared_at": None})
    with pytest.raises(interface.Refusal, match="failed safe"):
        indicam.open_camera()


def test_a_warm_up_that_goes_nowhere_does_not_pass():
    d = Driver(0.0)
    d.now = d.goal = -5.0
    d.get = lambda device, name, element=None: "On" if name == "CONNECTION" else str(d.now)
    d.set = lambda *a, **k: None
    warming = indicam.warm(d, CAM, 20.0, lambda s: None, clock=lambda: d.t)
    assert not warming["reached"]
    assert "the warm-up did not get there" in indicam.verdict({"target_c": -5, "warming": warming, "ramp_held": True,
        "summary": {"asked": 1, "arrived": 1, "late": 0, "sensor_c": [-5, -5], "header_gaps": []}})


def test_the_image_is_the_camera_asked():
    import indi
    client = indi.Indi.__new__(indi.Indi)
    client.blobs, client._send = [], lambda xml: None
    client.set = lambda *a, **k: client.blobs.extend([("Guide", ".fits", b"g"), (CAM, ".fits", b"main")])
    client.pump = lambda s: None
    assert client.expose(CAM, 1.0) == (".fits", b"main")


def test_frames_of_another_program_are_matched_by_what_they_say(monkeypatch):
    import stacking
    assert stacking.matches({"GAIN": 800.0}, {"GAIN": 800}, ("GAIN",))
    assert not stacking.matches({"GAIN": 100}, {"GAIN": 800}, ("GAIN",))
    heads = {"warm": {"INSTRUME": "c", "CCD-TEMP": 21.0}, "cold": {"INSTRUME": "c", "CCD-TEMP": -5.1},
             "ours": {"INSTRUME": "c", "TY_ONTGT": True, "SET-TEMP": -5.0}, "unread": {"INSTRUME": "c"}}
    monkeypatch.setattr(stacking.fits, "getheader", lambda path, ext=0: heads[path])
    monkeypatch.setattr(stacking.config, "hardware", lambda: {"cameras": {"c": {"cooled": True, "tec_target": -5}}})
    assert stacking.on_target(list(heads), say=lambda s: None) == ["cold", "ours"]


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
