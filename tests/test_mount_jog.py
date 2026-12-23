"""mount.py jog against the simulator (3 December 2026): one axis, limits, checks."""
import os
import time

import pytest

os.environ["TY_DEMO"] = "1"
import config  # noqa: E402
import mount  # noqa: E402


@pytest.fixture(autouse=True)
def _the_demo(monkeypatch):
    """The demo, set when the test runs: TY_DEMO above counts only if no test
    file before this one imported config (22 December 2026: after
    test_landmark_sweep, these tests read the owner's config.toml)."""
    monkeypatch.setattr(config, "DEMO", True)

SITE = config.example()["site"]
pytestmark = pytest.mark.usefixtures("pretend_time")     # tests/conftest.py: no real waiting


@pytest.fixture(params=["handset", "board"])
def scope(request, monkeypatch, tmp_path):
    """The pretend mount after a GoTo to M31: through the pretend handset,
    and through direct.py on the pretend motor board, the Wi-Fi adapter's
    path that the owner's mount uses (3 December 2026)."""
    # Each pretend mount's own clock: one kept by another test's handset sent
    # the board, whose clock is right, somewhere else (23 December 2026).
    monkeypatch.setattr(mount, "CLOCK_FILE", tmp_path / "clock.json")
    if request.param == "board":
        monkeypatch.setenv("TY_DEMO_BOARD", "0,90")
    m = mount.Mount(None, watch=False, demo=True)
    m.goto_target("M31", SITE)
    return m


def test_dec_jog_from_home_goes_and_comes_back(monkeypatch):
    monkeypatch.setenv("TY_DEMO_BOARD", "0,90")
    m = mount.Mount(None, watch=False, demo=True)
    m.jog("dec", 10, SITE, time.monotonic(), hold=0)
    assert m.at_home() and abs(m.axes()[1] - 90) < 0.2


def test_dec_jog_moves_dec_only(scope):
    before = scope.axes()
    scope.jog("dec", 3, SITE, time.monotonic(), hold=0)
    after = scope.axes()
    assert abs(mount.wrap(after[0] - before[0])) < 0.2 and abs(after[1] - before[1]) < 0.2


def test_ra_jog_moves_ra_only(scope):
    scope.jog("ra", 3, SITE, time.monotonic(), hold=0)


def test_refused_at_home():
    """At home a Dec jog runs as the nudge; an RA jog, and a one-way Dec
    step (which would not come back), are refused there."""
    m = mount.Mount(None, watch=False, demo=True)
    with pytest.raises(mount.Refusal):
        m.jog("ra", 3, SITE, time.monotonic(), hold=0)
    with pytest.raises(mount.Refusal):
        m.jog("dec", 3, SITE, time.monotonic(), hold=0, back=False)


def test_one_way_jog_stays_there(scope):
    before = scope.axes()
    scope.jog("dec", 3, SITE, time.monotonic(), hold=0, back=False)
    assert abs(abs(scope.axes()[1] - before[1]) - 3) < 0.5


def test_stuck_axis_is_reported(scope, monkeypatch):
    monkeypatch.setattr(scope, "seek", lambda *a, **k: None)     # the motor never turns
    with pytest.raises(mount.Refusal, match="reached"):
        scope.jog("dec", 3, SITE, time.monotonic(), hold=0)


@pytest.mark.parametrize("words", [[], ["az"], ["dec", "x"], ["dec", "0"], ["dec", "11"], ["dec", "3", "4"]])
def test_bad_arguments(words):
    with pytest.raises(mount.Refusal):
        mount.jog_args(words)


def test_motor_not_turning_stops_within_seconds(scope, monkeypatch):
    monkeypatch.setattr(scope, "rate", lambda *a, **k: None)      # orders go, nothing turns
    began = time.monotonic()
    with pytest.raises(mount.Refusal, match="did not move"):
        scope.jog("dec", 3, SITE, time.monotonic(), hold=0)
    assert time.monotonic() - began < 15


def test_other_axis_moving_stops_before_going_back(scope, monkeypatch):
    real = scope.axes
    calls = []
    monkeypatch.setattr(scope, "seek", lambda *a, **k: calls.append(a))
    monkeypatch.setattr(scope, "axes", lambda: (real()[0] + 0.5 * bool(calls), real()[1] + 3 * bool(calls)))
    with pytest.raises(mount.Refusal, match="other axis"):
        scope.jog("dec", 3, SITE, time.monotonic(), hold=0)
    assert len(calls) == 1          # never sent back


def _stops(scope, monkeypatch):
    stopped = []
    real = scope.stop
    monkeypatch.setattr(scope, "stop", lambda *a, **k: (stopped.append(1), real()))
    return stopped


def test_link_lost_midway_stops(scope, monkeypatch):
    stopped = _stops(scope, monkeypatch)
    real, n = scope.axes, []

    def flaky():
        n.append(1)
        if len(n) > 6:
            raise OSError("link lost")
        return real()
    monkeypatch.setattr(scope, "axes", flaky)
    with pytest.raises(Exception):
        scope.jog("dec", 3, SITE, time.monotonic(), hold=0)
    assert stopped


def test_interrupted_while_held_stops(scope, monkeypatch):
    stopped = _stops(scope, monkeypatch)
    sleep = time.sleep

    def interrupt(seconds):
        if seconds == 5:
            raise KeyboardInterrupt
        sleep(seconds)
    monkeypatch.setattr(mount.time, "sleep", interrupt)
    with pytest.raises(KeyboardInterrupt):
        scope.jog("dec", 3, SITE, time.monotonic(), hold=5)
    assert stopped


def test_ra_jog_at_the_meridian_keeps_its_side():
    m = mount.Mount(None, watch=False, demo=True)
    m.zenith(SITE)
    before = m.axes()
    m.jog("ra", 3, SITE, time.monotonic(), hold=0)
    assert abs(m.axes()[1] - before[1]) < 0.2      # Dec axis untouched: no change of side


@pytest.mark.parametrize("wrong", [0, 100, 200, 300])
def test_a_wrong_handset_clock_does_not_move_the_limits(monkeypatch, tmp_path, wrong):
    """23 December 2026: the limits were judged from the RA the handset says,
    so a jog near M31, 56° up, was refused as 19° up at one hour of the day and
    allowed at another. A handset whose clock is wrong still says where it is."""
    monkeypatch.setattr(mount, "CLOCK_FILE", tmp_path / "clock.json")
    m = mount.Mount(None, watch=False, demo=True)
    right = m.s.sidereal
    m.s.sidereal = lambda: (right() + wrong) % 360
    m.goto_target("M31", SITE)
    ra, dec = m.true_radec(SITE)
    target = mount.find_target("M31")
    assert abs(mount.wrap(ra - target["ra"])) < 1 and abs(dec - target["dec"]) < 1
    m.jog("dec", 3, SITE, time.monotonic(), hold=0)
