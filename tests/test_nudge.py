"""Focus on a scene refined in small steps, never escalated (12 December 2026)."""
import sys
import types

import pytest
from scipy.ndimage import gaussian_filter

import landmark
from test_landmark_focus import BEST, TEXTURE, Rig, rig  # noqa: F401


def run(r):
    said = []
    out = landmark.nudge(types.SimpleNamespace(frame=r.frame), whole=True, say=said.append, keep=False)
    return out, said


@pytest.mark.parametrize("off", [0, 120, -300, 700, -700])
def test_finds_focus_nearby(rig, off):  # noqa: F811
    r = rig(BEST + off)
    out, _ = run(r)
    assert abs(r.at - BEST) <= 50 and out["confirmed"]
    assert all(abs(x["position"] - (BEST + off)) <= 1000 for x in out["readings"])


def test_flat_stops_and_goes_back(rig, monkeypatch):  # noqa: F811
    r = rig(BEST + 3000)
    monkeypatch.setattr(Rig, "frame", lambda self, e: (gaussian_filter(TEXTURE, 6.0), {}))
    out, said = run(r)
    assert r.at == BEST + 3000 and not out["found"] and any("NOTHING MEASURABLE" in s for s in said)
    assert max(abs(x["position"] - r.at) for x in out["readings"]) <= 400


@pytest.mark.parametrize("begin", [300, -200])      # short of the limit; on the stop itself, past the limit
def test_never_further_out_than_the_limit(rig, monkeypatch, begin):  # noqa: F811
    r = rig(BEST + begin)
    module, places = r.module(), [r.at]
    module.out_limit = lambda: BEST
    made = module.Focuser.open

    def opened(full=False):
        motor = made()
        move = motor.move

        def watched(steps):
            assert steps > 0 or r.at + steps >= BEST
            move(steps)
            places.append(r.at)
        motor.move = watched
        return motor
    module.Focuser.open = opened
    monkeypatch.setitem(sys.modules, "focuser", module)
    run(r)
    assert min(places[1:]) >= BEST and abs(r.at - BEST) <= 50
