"""Dec pulses at speed for dectest --rate (6 December 2026), on the pretend
mount through the pretend handset and the pretend motor board: the rate
asked for is the one sent, never above the largest allowed, and Dec comes
back to where it was."""
import os

import pytest

os.environ["TY_DEMO"] = "1"
import config  # noqa: E402
import mount  # noqa: E402

SITE = config.example()["site"]
pytestmark = pytest.mark.usefixtures("pretend_time")


@pytest.fixture(params=["handset", "board"])
def scope(request, monkeypatch):
    if request.param == "board":
        monkeypatch.setenv("TY_DEMO_BOARD", "0,90")
    m = mount.Mount(None, watch=False, demo=True)
    m.goto_target("M31", SITE)
    return m


def test_fast_pulses_go_and_come_back(scope):
    before = scope.axes()[1]
    there = scope.pulse(mount.DEC, 120, 0.25, most=120)
    back = scope.pulse(mount.DEC, -120, 0.25, most=120)
    assert there == pytest.approx(30.0) and back == pytest.approx(-30.0)
    assert abs(scope.axes()[1] - before) < 0.05


def test_never_above_the_largest_allowed(scope):
    assert scope.pulse(mount.DEC, 5000, 0.25, most=5000) == pytest.approx(max(mount.SLACK_TEST_RATES) * 0.25)


def test_ordinary_pulses_keep_their_cap(scope):
    assert scope.pulse(mount.DEC, 120, 1.0) == pytest.approx(mount.PULSE_RATE)
