"""The motion lock, the stop and the state, while something turns (19 December
2026): a lock made during a move ends it, a motor turning is never "stopped",
a stop is confirmed, Dec is signed, and a first GoTo refused ends the run."""
import os

import pytest

os.environ["TY_DEMO"] = "1"
import config  # noqa: E402
import direct  # noqa: E402
import indimount  # noqa: E402
import mount  # noqa: E402
import shoot  # noqa: E402
import steer  # noqa: E402
from interface import Refusal  # noqa: E402


@pytest.fixture(autouse=True)
def _the_demo(monkeypatch):
    """The demo, set when the test runs: TY_DEMO above counts only if no test
    file before this one imported config (22 December 2026: after
    test_landmark_sweep, these tests read the owner's config.toml)."""
    monkeypatch.setattr(config, "DEMO", True)

SITE = config.example()["site"]


@pytest.fixture
def lock(tmp_path, monkeypatch):
    """The lock as a file of the test's own, never the real one."""
    path = tmp_path / "lock"
    monkeypatch.setattr(mount, "LOCK_FILE", path)
    return path


@pytest.fixture
def board(pretend_time, monkeypatch):
    """mount.py on direct.py and the pretend motor board, at home."""
    monkeypatch.setenv("TY_DEMO_BOARD", "0,90")
    return mount.Mount(None, watch=False, demo=True)


def running(scope):
    return [scope.s.board.status(axis)["running"] for axis in (direct.RA, direct.DEC)]


def test_a_lock_made_during_a_goto_stops_it(board, lock):
    looks = []
    real = board.slewing

    def slewing():
        looks.append(1)
        if len(looks) == 2:
            lock.write_text("a hand on the mount")
        return real()
    board.slewing = slewing
    with pytest.raises(Refusal) as refused:
        board.goto((mount.true_sidereal(SITE) + 30) % 360, 40.0)
    assert refused.value.code_name == "MOTION_LOCKED" and running(board) == [False, False]


def test_a_lock_made_on_the_way_home_stops_it(board, lock):
    board.goto((mount.true_sidereal(SITE) + 30) % 360, 40.0)
    real = board.s.board.status
    looks = []

    def status(axis):
        looks.append(1)
        if len(looks) == 12:
            lock.write_text("a hand on the mount")
        return real(axis)
    board.s.board.status = status
    with pytest.raises(Refusal) as refused:
        board.home()
    assert refused.value.code_name == "MOTION_LOCKED" and running(board) == [False, False]


def test_a_lock_ends_steering_and_its_renewals(lock, pretend_time, monkeypatch):
    scope = mount.Mount(None, watch=False, demo=True)
    monkeypatch.setattr(steer.mounts, "where", lambda *a, **k: (0, 0, 45.0))
    s = steer.Steering(scope, SITE)
    s.take("a")
    s.move("a", 1, "dec", 1, 6)
    lock.write_text("stop")
    with pytest.raises(steer.Refused):
        s.move("a", 2, "dec", 1, 6)
    assert not s.state()["moving"]


def test_a_motor_turning_with_no_goto_of_ours_is_not_stopped(board):
    board.tracking(True)
    assert not board.slewing() and board.state() == "tracking"
    board.s.board.turn(direct.DEC, 1.0)         # as another command would leave it
    assert board.s.target is None and board.slewing()
    board.stop()
    assert running(board) == [False, False] and board.state() == "stopped"


def test_a_motor_that_will_not_stop_is_said(board):
    board.s.board.ready()
    board.s.board.turn(direct.DEC, 1.0)
    real = board.s.board.ask
    board.s.board.ask = lambda letter, *a: b"" if letter in "KL" else real(letter, *a)
    with pytest.raises(Refusal) as refused:
        board.s.board.halt(direct.DEC)
    assert refused.value.code_name == "HANDSET_NOT_ANSWERING"


def test_dec_is_signed_and_steering_below_the_horizon_refused(pretend_time):
    scope = mount.Mount(None, watch=False, demo=True)
    scope._pair = lambda command: [10.0, 340.0]
    ra, dec = scope.radec()
    assert (ra, dec) == (10.0, -20.0)
    s = steer.Steering(scope, SITE)
    low = (mount.true_sidereal(SITE) + 60) % 360
    with pytest.raises(Refusal):
        s.inside(low, dec, "there")


def test_a_set_up_check_never_holds_up_a_stop(pretend_time):
    import simulator

    class Unset(simulator.SimulatedHandset):
        def write(self, command):
            super().write(command)
            if bytes(command)[:1] == b"h":
                self.reply = bytes([0, 0, 0, 1, 1, 22, 0, 0]) + b"#"
    hand = Unset()
    if not hasattr(hand, "reply"):
        pytest.skip("the pretend handset keeps its reply another way")
    with pytest.raises(Refusal):
        mount.Mount(handset=hand, watch=False)
    mount.Mount(handset=hand, watch=False, stopping=True).stop()


def test_an_indi_stop_needs_fresh_counts():
    dev = indimount.DEVICE

    class Client:
        messages = []
        props = {(dev, "CURRENTSTEPPERS"): {"updates": 1, "items": {"RAStepsCurrent": 5, "DEStepsCurrent": 5}}}

        def pump(self, seconds):
            pass                    # a driver gone quiet
    hand = object.__new__(indimount.IndiHandset)
    hand.c, hand.device = Client(), dev
    hand._set = lambda *a, **k: None
    hand._rate = lambda *a: None
    hand._slewing = lambda: False
    hand._at_rest = lambda axis: indimount.IndiHandset._at_rest(hand, axis, timeout=0.05)
    with pytest.raises(Refusal) as refused:
        hand._stop_mount()
    assert "at rest" in refused.value.message


class Refusing:
    def __init__(self, **_):
        pass

    def let_go(self):
        pass

    def goto_target(self, *a, **k):
        raise Refusal("TARGET_BELOW_ALTITUDE_LIMIT", "too low")


def test_a_first_goto_refused_ends_the_run(monkeypatch):
    monkeypatch.setattr(mount, "Mount", Refusing)
    monkeypatch.setattr(config, "load", lambda: {"site": SITE})
    with pytest.raises(Refusal):
        shoot.recentre("M31", first=True)
    assert shoot.recentre("M31") == "refused"       # a nudge while already on it: the run goes on


def test_a_solve_lost_after_arriving_is_not_a_refusal(monkeypatch):
    class Arrived(Refusing):
        went = True
    monkeypatch.setattr(mount, "Mount", Arrived)
    monkeypatch.setattr(config, "load", lambda: {"site": SITE})
    assert shoot.recentre("M31", first=True) is True
