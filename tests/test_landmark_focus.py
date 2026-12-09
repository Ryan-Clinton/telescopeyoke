"""The search's focus keeps track of the focuser: a sharp view is left
alone, a sweep that finds nothing better goes back, a stopped sweep goes
back to where it began, and each place's good focus is kept and reused.
A pretend focuser and camera: the picture is sharp near BEST and blurs
with distance from it (9 December 2026)."""
import sys
import types

import numpy as np
import pytest
from scipy.ndimage import gaussian_filter

import camera
import config
import landmark

BEST = -9600
TEXTURE = np.random.default_rng(1).uniform(1000, 3000, (240, 320))


class Rig:
    def __init__(self, at, stop_after=None):
        self.at, self.moves, self.stop_after = at, 0, stop_after

    def module(self):
        rig = self

        class Motor:
            def move(self, steps):
                rig.at += steps                       # counted, as the Nano confirms each move
                rig.moves += 1
                if rig.stop_after is not None and rig.moves == rig.stop_after:
                    rig.stop_after = None
                    raise KeyboardInterrupt

            def close(self):
                pass
        return types.SimpleNamespace(position=lambda: {"position": rig.at},
                                     Focuser=types.SimpleNamespace(open=lambda full=False: Motor()))

    def frame(self, exposure):
        sigma = 0.3 + abs(self.at - BEST) / 400
        return gaussian_filter(TEXTURE, sigma), {}


@pytest.fixture
def rig(tmp_path, monkeypatch):
    def make(at, stop_after=None):
        r = Rig(at, stop_after)
        monkeypatch.setitem(sys.modules, "focuser", r.module())
        monkeypatch.setattr(config, "DATA", tmp_path)
        monkeypatch.setattr(landmark, "LASH", tmp_path / "lash")
        monkeypatch.setattr(landmark, "_show", lambda q, label: None)
        monkeypatch.setattr(camera, "luminance", lambda m: np.asarray(m, float))
        monkeypatch.setattr(landmark, "exposed", lambda cam, start=0.002, longest=2.0:
                            (np.asarray(r.frame(0)[0], float), 0.1, None))
        (tmp_path / "cache").mkdir()
        return r
    return make


def test_sweep_finds_focus(rig):
    r = rig(-6500)
    landmark.sharpen(types.SimpleNamespace(frame=r.frame), span=6000, whole=True, say=lambda s: None)
    assert abs(r.at - BEST) <= 100
    assert r.moves < 30                               # a climb, not the whole span (49 coarse places)


def test_stopped_sweep_goes_back_to_where_it_began(rig):
    r = rig(-6500, stop_after=4)
    with pytest.raises(KeyboardInterrupt):
        landmark.sharpen(types.SimpleNamespace(frame=r.frame), span=6000, whole=True, say=lambda s: None)
    assert r.at == -6500


def test_sweep_that_finds_nothing_better_goes_back(rig):
    r = rig(BEST)
    landmark.sharpen(types.SimpleNamespace(frame=r.frame), span=300, step=100, fine=50, whole=True,
                     say=lambda s: None)
    assert r.at == BEST


def test_good_focus_kept_per_place_and_reused(rig):
    r = rig(BEST)
    landmark.keep_good_focus(80.0, (319.8, 35.6))
    r.at = -15200
    landmark.keep_good_focus(90.0, (321.3, 38.6))
    assert landmark.good_focus_for((319.9, 35.5)) == BEST
    assert landmark.good_focus_for((321.2, 38.5)) == -15200
    r.at = -2000
    cam = types.SimpleNamespace(frame=r.frame)
    assert landmark.focus_to_good(cam, 30.0, (319.8, 35.6), say=lambda s: None)
    assert r.at == BEST


def test_sharp_view_scores_above_blurred(rig):
    r = rig(BEST)
    sharp = landmark.sharpness(landmark.quarter(r.frame(0)[0]), whole=True)
    r.at = BEST + 6000
    blurred = landmark.sharpness(landmark.quarter(r.frame(0)[0]), whole=True)
    assert sharp > landmark.SHARP_ENOUGH > blurred
