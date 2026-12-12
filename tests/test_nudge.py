"""Focus refined in small steps by what is seen, never escalated (12 December 2026)."""
import sys
import types

import numpy as np
import pytest
from scipy.ndimage import gaussian_filter

import landmark
from test_landmark_focus import BEST, TEXTURE, Rig, rig  # noqa: F401

YY, XX = np.mgrid[0:400, 0:600]


def run(r):
    said = []
    out = landmark.nudge(types.SimpleNamespace(frame=r.frame), whole=True, say=said.append, keep=False)
    return out, said


def ring(real, exposure):
    """A lamp: a dot in focus, a ring with a hole out of it, its light spread over the ring."""
    d = np.hypot(XX - 300, YY - 200)
    outer = 4 + abs(real - BEST) / 40
    lit = (d <= outer) & (d >= 0.35 * (outer - 4))
    return np.clip(250 + lit * exposure * 4e8 / lit.sum(), 0, 65535)


@pytest.mark.parametrize("off", [0, 120, -300, 700, -700])
def test_scene(rig, off):  # noqa: F811
    r = rig(BEST + off)
    out, _ = run(r)
    assert abs(r.at - BEST) <= 60 and out["confirmed"] and out["judged_by"] == "scene"


@pytest.mark.parametrize("off", [0, 150, -300, 600, -600])
def test_light_judged_by_its_width(rig, monkeypatch, off):  # noqa: F811
    r = rig(BEST + off)
    monkeypatch.setattr(Rig, "frame", lambda self, e: (ring(self.at, e), {}))
    monkeypatch.setattr(landmark, "exposed", lambda cam: (ring(r.at, 0.05), 0.05, None))
    out, _ = run(r)
    assert out["judged_by"] == "light" and abs(r.at - BEST) <= 60 and out["confirmed"]


@pytest.mark.parametrize("stop", [0, 150])         # the stop at the focus itself, or short of it
def test_light_focused_beside_the_stop(rig, monkeypatch, stop):  # noqa: F811
    # The count goes on at the stop and the drawtube does not: the end is judged by the light.
    r = rig(BEST + 500)
    real = [r.at]
    module = r.module()
    made = module.Focuser.open

    def opened(full=False):
        motor = made()
        move = motor.move

        def watched(steps):
            move(steps)
            real[0] = max(real[0] + steps, BEST + stop)
        motor.move = watched
        return motor
    module.Focuser.open = opened
    monkeypatch.setitem(sys.modules, "focuser", module)
    monkeypatch.setattr(Rig, "frame", lambda self, e: (ring(real[0], e), {}))
    monkeypatch.setattr(landmark, "exposed", lambda cam: (ring(real[0], 0.05), 0.05, None))
    out, _ = run(r)
    assert real[0] - (BEST + stop) <= 100 and out["confirmed"]
    assert min(x["position"] for x in out["readings"]) >= BEST + stop - 600


def test_flat_stops(rig, monkeypatch):  # noqa: F811
    r = rig(BEST + 3000)
    monkeypatch.setattr(Rig, "frame", lambda self, e: (gaussian_filter(TEXTURE, 6.0), {}))
    out, said = run(r)
    assert abs(r.at - BEST - 3000) <= 400 and not out["found"] and any("NOTHING MEASURABLE" in s for s in said)
    assert max(abs(x["position"] - BEST - 3000) for x in out["readings"]) <= 400


def test_never_past_a_known_stop(rig, monkeypatch):  # noqa: F811
    r = rig(BEST + 300)
    module = r.module()
    module.out_limit = lambda: BEST + 100
    monkeypatch.setitem(sys.modules, "focuser", module)
    out, _ = run(r)
    assert min(x["position"] for x in out["readings"]) >= BEST + 100 and abs(r.at - BEST - 100) <= 60
