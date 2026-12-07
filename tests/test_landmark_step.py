"""landmark.step: a move of the upright scene turns into the axes by the measured mapping (7 December 2026)."""
import json

import numpy as np

import landmark


class Scope:
    def __init__(self):
        self.ra, self.dec, self.sent = 30.0, 150.0, []

    def axes(self):
        return self.ra, self.dec

    def seek(self, axis, to):
        self.sent.append((axis, to))


class Cam:
    def frame(self, exposure):
        return np.full((64, 64), 1000.0, np.float32), None


def test_step_follows_the_mapping(monkeypatch, tmp_path):
    per_deg = [[-308.9, 480.2], [-522.3, -328.0]]
    (tmp_path / "cache").mkdir()
    (tmp_path / "web").mkdir()
    (tmp_path / "cache" / "landmark-axes-px.json").write_text(json.dumps({"px_per_deg": per_deg}))
    monkeypatch.setattr(landmark.config, "DATA", tmp_path)
    monkeypatch.setattr(landmark.config, "load", lambda: {"site": {"latitude": 55.0}})
    monkeypatch.setattr(landmark, "saved", lambda name: {"bearing_deg": 310.0, "height_deg": 4.8})
    monkeypatch.setattr(landmark, "name_ok", lambda n: n)
    monkeypatch.setattr(landmark, "look_turn", lambda b, h, lat: 0.0)
    monkeypatch.setattr(landmark, "_page", lambda: "here")
    import camera
    monkeypatch.setattr(camera, "luminance", lambda m: m)
    s = Scope()
    got = landmark.step(s, Cam(), "box", "left", say=lambda line: None)
    # With no turn, left is -x in the camera: the axes' change times the mapping gives it back.
    moved = np.array([got["d_ra"], got["d_dec"]]) @ np.array(per_deg)
    assert moved[0] < -400 and abs(moved[1]) < 2
    assert (tmp_path / "web" / "landmark.jpg").exists()
