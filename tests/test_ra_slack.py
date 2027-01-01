"""A centred GoTo on a pretend mount with the owner's mount's slack (1 January 2027): whichever way it arrives, the tube goes with the sky
at once. Without RA's slack taken up, the night's failures come back, which is what says the pretend mount is good enough to try this on."""
import numpy as np
import pytest

import config
import mount
import moved
import simulator
from interface import Refusal
from planning import targets

SITE = config.example()["site"]


@pytest.fixture
def scope(pretend_time, monkeypatch, tmp_path):
    monkeypatch.setattr(config, "DEMO", True)
    monkeypatch.setattr(simulator, "handset_state", lambda: tmp_path / "handset.json")
    monkeypatch.setattr(simulator, "_sky_file", lambda: tmp_path / "sky.json")
    monkeypatch.setattr(moved, "suspect", lambda *a, **k: None)
    image, kept = np.zeros(simulator.SHAPE, np.uint8), {}

    def look(self, ra, dec, **_):
        mount.time.sleep(3)
        self.ask(b"e")                       # the motors brought up to now
        return simulator.solve(image)
    monkeypatch.setattr(mount.Mount, "where_really", look)
    monkeypatch.setattr(mount, "load_pointing_error", lambda west: list(kept.get(west, (0.0, 0.0))))
    monkeypatch.setattr(mount, "save_pointing_error", lambda error, west: kept.update({west: error}))
    simulator.set_sky(polar=[0.0, 0.0], home=[0.0, 0.0])
    one = mount.Mount(None, watch=False)
    one.said = []
    monkeypatch.setattr(mount.Mount, "say", lambda self, text: self.said.append(text))
    yield one
    simulator.DEMO_SCOPE = None


def go(scope, monkeypatch, hours, dec=40.0):
    """A centred GoTo to a place this many hours west of the meridian: how it ended, and how far the tube then drifts against the sky in a
    minute, in arcminutes of RA."""
    from astropy import units as u
    from astropy.coordinates import HADec, ICRS, SkyCoord
    from astropy.time import Time
    spot = SkyCoord(HADec(ha=hours * 15 * u.deg, dec=dec * u.deg, obstime=Time.now(), location=targets.location(SITE))).transform_to(ICRS())
    monkeypatch.setattr(mount, "find_target", lambda name: {"id": "X", "name": "", "ra": spot.ra.deg, "dec": spot.dec.deg})
    outcome = scope.goto_target("X", SITE, solve=True)
    first = scope.where_really(0, 0)
    mount.time.sleep(60)
    return outcome, abs(mount.wrap(scope.where_really(0, 0)["ra"] - first["ra"])) * 60


def untaken(monkeypatch):
    """The GoTo as it was: RA's slack left where the move ended."""
    monkeypatch.setattr(mount.Mount, "from_behind", lambda self, target, site, offset, error, west: (west, error, True))
    monkeypatch.setattr(mount.Mount, "until_following", lambda self, target, most=0: None)


@pytest.mark.parametrize("home", [(0.0, 0.0), (2.0, -1.5), (-2.0, 1.5)])
@pytest.mark.parametrize("places", [(-1.0, 0.2), (-1.0, 1.5), (1.0, -1.5), (-1.75,), (-1.0, -1.5), (1.5, 1.0)])
def test_the_tube_goes_with_the_sky_at_once(scope, monkeypatch, home, places):
    simulator.set_sky(home=list(home))
    for hours in places:
        outcome, drift = go(scope, monkeypatch, hours)
        assert outcome == "centred" and drift < 0.5, (hours, drift, scope.said)


def test_as_it_was_the_tube_stood_still_after_a_swing(scope, monkeypatch):
    untaken(monkeypatch)
    go(scope, monkeypatch, -1.0)
    assert go(scope, monkeypatch, 0.2)[1] > 10       # 01:12 and 01:50: the sky's 15' a minute, and the guide star with it


def test_as_it_was_a_correction_after_the_wait_opened_it_again(scope, monkeypatch):
    """03:10: the wait for RA over, the first solve is 45' out and its correction turns RA back."""
    untaken(monkeypatch)
    monkeypatch.setattr(mount.Mount, "until_following", lambda self, target, most=0: mount.time.sleep(150))
    go(scope, monkeypatch, -1.0)
    simulator.set_sky(home=[0.75, 0.0])
    assert go(scope, monkeypatch, 0.5)[1] > 5, scope.said


def test_as_it_was_a_small_correction_was_lost(scope, monkeypatch):
    """04:19: no swing, 15' out to the west; the correction back hardly moved the tube."""
    untaken(monkeypatch)
    simulator.set_sky(home=[15.2 / 60, 0.0], slack=[0.35, 2.1 / 60])      # Dec moved by 2.1', RA by 1.7'
    go(scope, monkeypatch, -1.75)
    assert any("did not show" in line for line in scope.said), scope.said


def test_a_lead_out_is_still_caught(scope, monkeypatch):
    go(scope, monkeypatch, -1.0)
    simulator.set_sky(lead_out=True)
    with pytest.raises(Refusal) as refused:
        go(scope, monkeypatch, -1.5)
    assert refused.value.code_name == "MOUNT_NOT_MOVING"


@pytest.mark.parametrize("places", [(-1.0, 0.2), (1.0, -1.5), (-1.0, -1.5)])
def test_a_driver_that_takes_the_slack_up_is_left_to_it(scope, monkeypatch, places):
    simulator.set_sky(slack=[0.0, 2.1 / 60])                            # as the tube is once the driver has run through it
    scope.s.takes_up_slack = lambda: True
    monkeypatch.setattr(mount.Mount, "from_behind", lambda self, *a: pytest.fail("done twice"))
    for hours in places:
        outcome, drift = go(scope, monkeypatch, hours)
        assert outcome == "centred" and drift < 0.5, scope.said


@pytest.mark.parametrize("places", [(-1.0, 0.2), (-1.0, -1.5)])
def test_a_driver_that_only_says_so_is_caught_by_the_stars(scope, monkeypatch, places):
    scope.s.takes_up_slack = lambda: True
    for hours in places:
        outcome, drift = go(scope, monkeypatch, hours)
        assert outcome == "centred" and drift < 0.5, scope.said
    assert any("did not take RA's slack up" in line for line in scope.said)


@pytest.mark.parametrize("driver", [True, False])
def test_a_tube_standing_still_past_any_slack_stops_the_mount(scope, monkeypatch, driver):
    go(scope, monkeypatch, -1.0)
    scope.s.takes_up_slack = lambda: driver
    look = mount.Mount.until_following

    def out(self, *a):                      # the lead comes out as the swing ends
        simulator.set_sky(lead_out=True)
        return look(self, *a)
    monkeypatch.setattr(mount.Mount, "until_following", out)
    monkeypatch.setattr(mount.Mount, "measure_miss", lambda self, *a, **k: pytest.fail("went on to centre"))
    with pytest.raises(Refusal) as refused:
        go(scope, monkeypatch, 0.5)
    assert refused.value.code_name == "MOUNT_NOT_MOVING" and not scope.s.tracking
