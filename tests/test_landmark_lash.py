"""landmark.lash on a pretend light with a known slack (3 December 2026)."""
import numpy as np

import landmark


class Drive:
    """Dec with `slack` arcseconds of play: the tube follows the motor only
    once the play is taken up after a reversal."""

    def __init__(self, slack):
        self.slack, self.motor, self.tube = slack, 0.0, 0.0

    def tracking(self, on):
        pass

    def dec_creep(self, rate):
        pass

    def axes(self):
        return 0.0, self.motor / 3600

    def pulse(self, axis, rate, seconds, creep=0.0, most=None):
        self.motor += rate * seconds
        self.tube = min(max(self.tube, self.motor - self.slack / 2), self.motor + self.slack / 2)


class Camera:
    """A light seen at an angle, as on a turned camera, moving with the tube."""

    def __init__(self, drive, per_px):
        self.drive, self.per_px = drive, per_px

    def frame(self, exposure):
        shift = self.drive.tube / self.per_px
        y, x = np.mgrid[0:550, 0:650]
        cx, cy = 325 + shift * 0.8, 275 + shift * 0.6
        light = 30000 * np.exp(-((x - cx) ** 2 + (y - cy) ** 2) / 50)
        return np.repeat(np.repeat(light, 2, 0), 2, 1).astype(np.uint16), None


def test_slack_found(monkeypatch, tmp_path):
    # The owner's 183M on the 150P (1.47" a pixel), whichever config.toml is read.
    monkeypatch.setattr(landmark, "scale", lambda: 0.000407436654315252)
    # and its measured pixels a degree along each axis (cache/landmark-axes-px.json, 22 December 2026)
    import numpy as np
    monkeypatch.setattr(landmark, "axes_px", lambda: np.array([[-297.5, 389.0], [496.3, 323.1]]))
    per_px = landmark.scale() * 3600
    drive = Drive(slack=300)
    monkeypatch.setattr(landmark, "luminance", lambda m: m[::2, ::2].astype(float), raising=False)
    import camera
    monkeypatch.setattr(camera, "luminance", lambda m: m[::2, ::2].astype(float))
    monkeypatch.setattr(landmark, "exposed", lambda cam: (cam.frame(0)[0][::2, ::2].astype(float), 0.01, None))
    monkeypatch.setattr(landmark.records, "write", lambda *a, **k: None)
    monkeypatch.setattr(landmark.time, "sleep", lambda s: None)
    monkeypatch.setattr(landmark, "LASH", tmp_path)          # its kept frames, not in the real cache
    found = landmark.lash(drive, Camera(drive, per_px), pulses=7, pulse=60.0, rounds=2, say=lambda line: None)
    minus = [leg for leg in found["legs"] if leg["way"] == "minus"]
    assert all(leg["slack_arcsec"] in (240, 300) for leg in minus)
    assert all(abs(leg["per_move_arcsec"] - 60) < 10 for leg in found["legs"] if leg["per_move_arcsec"])


def test_light_required(monkeypatch):
    """--light refuses before any move when no light is in view (8 December 2026)."""
    import pytest

    import interface
    drive = Drive(slack=300)
    blank = np.full((275, 325), 400.0)
    monkeypatch.setattr(landmark, "exposed", lambda cam: (blank, 2.0, None))
    with pytest.raises(interface.Refusal):
        landmark.lash(drive, None, pulses=7, pulse=60.0, rounds=2, say=lambda line: None, light=True)
    assert drive.motor == 0.0
