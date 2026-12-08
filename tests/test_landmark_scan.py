"""landmark.scan's spacing comes from the camera's field (8 December 2026:
2° steps with a 0.75 x 1.1° frame left gaps the LED could sit in)."""
import math

import numpy as np

import config
import landmark


def test_steps_leave_no_gap():
    cam = config.hardware()["camera"]
    short = min(cam["width"], cam["height"]) / 2 * landmark.scale()
    for dec in (0.0, 39.0, 60.0):
        ra, de = landmark.scan_steps(dec)
        assert de < short                                   # overlap in Dec
        assert math.isclose(ra * math.cos(math.radians(dec)), de, rel_tol=0.01)   # same sky on RA


class Scope:
    def __init__(self):
        self.ra, self.dec = 10.0, 39.0

    def axes(self):
        return self.ra, self.dec

    def tracking(self, on):
        pass

    def pulse(self, axis, rate, seconds, most=None):
        d = rate * seconds / 3600
        if axis == landmark.mount.RA:
            self.ra += d
        else:
            self.dec += d


class Cam:
    def frame(self, exposure):
        return np.full((40, 60), 400, np.uint16), None


def test_scan_uses_field_steps(monkeypatch, tmp_path):
    monkeypatch.setattr(landmark, "LOOKS", tmp_path / "looks")
    monkeypatch.setattr(landmark, "SHEET", tmp_path / "web" / "sheet.jpg")
    monkeypatch.setattr(landmark.time, "sleep", lambda s: None)
    import camera
    monkeypatch.setattr(camera, "luminance", lambda m: m.astype(float))
    lines = []
    got = landmark.scan(Scope(), Cam(), cols=3, rows=3, say=lines.append)
    ra, de = landmark.scan_steps(39.0)
    offs = sorted({(lk["ra_off"], lk["dec_off"]) for lk in got["looks"]})
    assert (round(-ra, 2), round(-de, 2)) in offs and (round(ra, 2), round(de, 2)) in offs
    assert "no gaps" in lines[0]
    lines.clear()
    landmark.scan(Scope(), Cam(), cols=2, rows=2, step=2.0, say=lines.append)
    assert "GAPS" in lines[0]
