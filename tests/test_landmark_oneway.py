"""landmark.oneway on a pretend light and Dec drive (15 December 2026): Dec
pulsed one way in guiding's own small pulses, asked for against moved."""
import numpy as np
import pytest

import interface
import landmark
from test_landmark_lash import Camera


class Drive:
    """Dec turned one way only, with `slack` arcseconds to take up first and
    then a tube that sticks until the motor is `stick` arcseconds ahead of
    it, when it jumps to the motor (0: it follows smoothly)."""

    def __init__(self, slack=200.0, stick=0.0):
        self.slack, self.stick, self.motor, self.tube = slack, stick, 0.0, 0.0

    def tracking(self, on):
        pass

    def dec_creep(self, rate):
        pass

    def axes(self):
        return 0.0, self.motor / 3600

    def pulse(self, axis, rate, seconds, creep=0.0, most=None):
        self.motor += rate * seconds
        engaged = self.motor - self.slack
        if engaged - self.tube > self.stick:
            self.tube = engaged


@pytest.fixture
def pretend(monkeypatch, tmp_path):
    import camera
    monkeypatch.setattr(camera, "luminance", lambda m: m[::2, ::2].astype(float))
    monkeypatch.setattr(landmark, "exposed", lambda cam: (cam.frame(0)[0][::2, ::2].astype(float), 0.01, None))
    monkeypatch.setattr(landmark, "axes_px", lambda: np.array([[0.6, -0.8], [0.8, 0.6]]))
    monkeypatch.setattr(landmark.records, "write", lambda *a, **k: None)
    monkeypatch.setattr(landmark.time, "sleep", lambda s: None)
    monkeypatch.setattr(landmark, "LASH", tmp_path)


def run(drive, cycles=3, leg=2):
    per_px = landmark.scale() * 3600
    return landmark.oneway(drive, Camera(drive, per_px), 1, "nov10", cycles, leg, say=lambda line: None)


def test_schedule():
    ev = landmark.oneway_schedule("nov10", 10)
    pulses = [e for e in ev if e[0] == "pulse"]
    assert len(pulses) == 60 and pulses[0][1] == 45.0 and pulses[1][1] - pulses[0][1] == 4.0
    assert all(e[2] == 0.7 for e in pulses)
    steady = [e for e in landmark.oneway_schedule("steady", 30) if e[0] == "pulse"]
    assert len(steady) == 30 and steady[1][1] - steady[0][1] == 10.0 and steady[0][2] == 0.37


def test_smooth_drive_gives_what_was_asked(pretend):
    found = run(Drive(stick=0.0))
    s = found["summary"]
    assert abs(s["given_share"] - 1) < 0.1
    assert s["steps_over_3_pulses"] == 0
    assert all(abs(c["on_time_arcsec"] - c["asked_arcsec"]) < 3 for c in s["cycles"])
    assert abs(found["leg_mean_arcsec"] - 60) < 5


def test_sticking_drive_is_a_staircase(pretend):
    found = run(Drive(stick=40.0))
    s = found["summary"]
    assert s["steps_over_3_pulses"] >= 1
    assert abs(s["biggest_step_arcsec"]) > 20
    assert any(c["on_time_arcsec"] < c["asked_arcsec"] - 10 for c in s["cycles"])


def test_no_light_moves_nothing(monkeypatch):
    drive = Drive()
    monkeypatch.setattr(landmark, "exposed", lambda cam: (np.full((275, 325), 400.0), 2.0, None))
    with pytest.raises(interface.Refusal):
        landmark.oneway(drive, None, say=lambda line: None)
    assert drive.motor == 0.0
