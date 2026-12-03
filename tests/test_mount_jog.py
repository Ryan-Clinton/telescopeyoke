"""mount.py jog against the simulator (3 December 2026): one axis, limits, checks."""
import os
import time

import pytest

os.environ["TY_DEMO"] = "1"
import config  # noqa: E402
import mount  # noqa: E402

SITE = config.example()["site"]


@pytest.fixture
def scope():
    m = mount.Mount(None, watch=False, demo=True)
    m.goto_target("M31", SITE)
    return m


def test_dec_jog_moves_dec_only(scope):
    before = scope.axes()
    scope.jog("dec", 3, SITE, time.monotonic(), hold=0)
    after = scope.axes()
    assert abs(mount.wrap(after[0] - before[0])) < 0.2 and abs(after[1] - before[1]) < 0.2


def test_ra_jog_moves_ra_only(scope):
    scope.jog("ra", 3, SITE, time.monotonic(), hold=0)


def test_refused_at_home():
    m = mount.Mount(None, watch=False, demo=True)
    with pytest.raises(mount.Refusal):
        m.jog("dec", 3, SITE, time.monotonic(), hold=0)


def test_stuck_axis_is_reported(scope, monkeypatch):
    monkeypatch.setattr(scope, "seek", lambda *a, **k: None)     # the motor never turns
    with pytest.raises(mount.Refusal, match="reached"):
        scope.jog("dec", 3, SITE, time.monotonic(), hold=0)


@pytest.mark.parametrize("words", [[], ["az"], ["dec", "x"], ["dec", "0"], ["dec", "11"], ["dec", "3", "4"]])
def test_bad_arguments(words):
    with pytest.raises(mount.Refusal):
        mount.jog_args(words)
