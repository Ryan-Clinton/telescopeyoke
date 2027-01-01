"""A GoTo that takes the tube to the other side looks whether RA follows the sky (1 January 2027); one that ends with RA turning back
comes at it again from the east (test_ra_slack.py has the whole of it on the pretend mount)."""
import pytest

import mount


@pytest.fixture
def scope(monkeypatch):
    one = mount.Mount.__new__(mount.Mount)
    one.s, one.can_solve, one.said = object(), True, []
    clock = [0.0]
    monkeypatch.setattr(mount.time, "monotonic", lambda: clock[0])
    monkeypatch.setattr(mount.time, "sleep", lambda s: clock.__setitem__(0, clock[0] + s))
    monkeypatch.setattr(mount.Mount, "say", lambda self, text: self.said.append(text))
    one.clock = clock
    return one


@pytest.mark.parametrize("before, after, axes, looks, again", [
    (False, True, [80, 272, 272, 273], 1, 1), (True, False, [272, 80, 80, 81], 1, 0),       # a swing to the west turns RA back, one to the east does not
    (False, False, [60, 62, 62, 61], 0, 1), (False, False, [60, 62, 62, 62.2], 0, 0), (False, False, [60, 60.2, 60.2, 60.4], 0, 1)])
def test_it_looks_after_a_swing_and_comes_from_the_east_after_a_turn_back(monkeypatch, scope, before, after, axes, looks, again):
    waited, misses, behind = [], [(0.7, 0.1), (0.0, 0.0)], []
    monkeypatch.setattr(mount.Mount, "axes", lambda self: (axes.pop(0), 40.0))
    monkeypatch.setattr(mount.Mount, "from_behind", lambda self, target, site, offset, error, west: behind.append(1) or (west, error, True))
    monkeypatch.setattr(mount.Mount, "until_following", lambda self, target, most: waited.append(1) or True)
    monkeypatch.setattr(mount.Mount, "west", lambda self: before)
    monkeypatch.setattr(mount.Mount, "clear_of_sun", lambda self, *a: None)
    monkeypatch.setattr(mount.Mount, "aim", lambda self, h, d, site, offset, error=None, west=None: (after, [0.0, 0.0], True))
    monkeypatch.setattr(mount.Mount, "tracking", lambda self, on: None)
    monkeypatch.setattr(mount.Mount, "apply_drift_correction", lambda self, site: None)
    monkeypatch.setattr(mount.Mount, "measure_miss", lambda self, *a, **k: misses.pop(0))
    monkeypatch.setattr(mount, "save_pointing_error", lambda *a: None)
    monkeypatch.setattr(mount, "where", lambda target, site: (1.0, 40.0, 60.0))
    monkeypatch.setattr(mount, "find_target", lambda name: {"id": "X", "name": "", "ra": 1.0, "dec": 40.0})
    monkeypatch.setattr(mount.config, "DEMO", False)
    from broadcast import director
    monkeypatch.setattr(director, "mark", lambda *a: None)
    plan = {"hour_angle_hours": 0.1, "altitude_deg": 60.0, "side_note": ""}
    assert scope._goto_target("X", {"latitude": 55.0, "longitude": -6.0}, True, (0.0, 0.0), plan, 0.0) == "centred"
    assert (len(waited), len(behind)) == (looks, again)


def test_it_follows_once_the_pictures_stop_drifting(monkeypatch, scope):
    """The tube stands still for 90 s, its RA climbing at the sky's rate, then follows."""
    monkeypatch.setattr(mount.Mount, "where_really",
                        lambda self, ra, dec: {"ra": 359.9 + min(self.clock[0], 90) * 15.04 / 3600, "dec": dec})
    assert scope.until_following({"ra": 0.0, "dec": 20.0})
    assert 90 <= scope.clock[0] <= 110


def test_it_gives_up_saying_so_when_the_tube_never_follows(monkeypatch, scope):
    monkeypatch.setattr(mount.Mount, "where_really", lambda self, ra, dec: {"ra": self.clock[0] * 15.04 / 3600, "dec": dec})
    assert scope.until_following({"ra": 0.0, "dec": 20.0}) is False
    assert "standing still" in scope.said[-1]


def test_cloud_is_not_taken_for_a_tube_that_stands_still(monkeypatch, scope):
    monkeypatch.setattr(mount.Mount, "where_really", lambda self, ra, dec: None if self.clock[0] > 30 else
                        {"ra": self.clock[0] * 15.04 / 3600, "dec": dec})
    assert scope.until_following({"ra": 0.0, "dec": 20.0}) is None
