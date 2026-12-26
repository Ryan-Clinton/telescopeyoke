"""The pretend bolts, and reading what KStars's bolt guide asks for."""
import pytest

import boltsim


@pytest.mark.parametrize("text, ask", [
    ("Left-right: 38' to go.\nEase the left bolt out.\nTurn the right bolt clockwise, ½ turn.", ("right bolt", 1, 0.5)),
    ("Turn the rear bolt clockwise, 1¼ turns.", ("rear bolt", 1, 1.25)),
    ("Turn the rear bolt clockwise, 2 turns.", ("rear bolt", 1, 2)),
    ("Turn the knob anticlockwise, ¼ turn.", ("knob", -1, 0.25)),
    ("Turn the front bolt clockwise, a little at a time.", ("front bolt", 1, None)),
    ("Turn the right bolt clockwise, ½ turn.\nWait: the error is still changing.", None),
    ("Hands off: measuring what that did.", None),
    ("Both are good. Tighten the bolts a little at a time.", "done"),
])
def test_told(text, ask):
    assert boltsim.told(text) == ask


def test_slack_is_taken_up_before_the_mount_moves():
    mount = boltsim.Bolts(0.0, 0.0, 2.0, 1.0, slack=0.2)
    mount.turn("right bolt", 0.5)
    assert mount.error["az"] == pytest.approx(1.0)
    mount.turn("left bolt", 0.5)                # 0.2 of it is slack
    assert mount.error["az"] == pytest.approx(0.4)
    mount.turn("left bolt", 0.2)                # and none the same way again
    assert mount.error["az"] == pytest.approx(0.0)
    assert mount.error["alt"] == 0


def test_creeping_stops_at_nothing_left():
    mount = boltsim.Bolts(0.0, 0.5, 2.0, 1.5)
    mount.creep("front bolt", 1)
    assert abs(mount.error["alt"]) < 1.1 / 60


@pytest.mark.parametrize("words, way", [("up 1.2 east 2.3", (1.2, 2.3)), ("down 1.6 west 1.2", (-1.6, -1.2)),
                                         ("down 24 east 42", (-24, 42)), ("no stars", None)])
def test_heard(words, way):
    assert boltsim.heard(f'org.kde.kstars.ekos.align: Bolt guide says: "{words}"') == way


@pytest.mark.parametrize("rates", [(1.92, 1.5), (-1.2, 0.8), (1.2, -0.8)])
def test_by_ear(rates):
    mount = boltsim.Bolts(-0.7, 0.4, *rates)
    boltsim.by_ear(mount, lambda: None, lambda: (-mount.error["alt"] * 60, -mount.error["az"] * 60), print)
    assert max(map(abs, mount.error.values())) * 60 <= 1.5
