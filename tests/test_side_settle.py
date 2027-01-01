"""A GoTo that takes the tube to the other side waits for RA's gears before its plate solve (1 January 2027)."""
import pytest

import mount


@pytest.mark.parametrize("before, after, waits", [(False, True, 1), (True, True, 0), (False, False, 0), (True, False, 1)])
def test_the_wait_comes_once_and_only_after_a_change_of_side(monkeypatch, before, after, waits):
    scope = mount.Mount.__new__(mount.Mount)
    slept, misses = [], [(0.1, 0.1), (0.0, 0.0)]
    scope.s, scope.can_solve = object(), True
    monkeypatch.setattr(mount.Mount, "say", lambda self, *a: None)
    monkeypatch.setattr(mount.Mount, "west", lambda self: before)
    monkeypatch.setattr(mount.Mount, "clear_of_sun", lambda self, *a: None)
    monkeypatch.setattr(mount.Mount, "aim", lambda self, h, d, site, offset, error=None, west=None: (after, [0.0, 0.0], True))
    monkeypatch.setattr(mount.Mount, "tracking", lambda self, on: None)
    monkeypatch.setattr(mount.Mount, "apply_drift_correction", lambda self, site: None)
    monkeypatch.setattr(mount.Mount, "measure_miss", lambda self, *a, **k: misses.pop(0))
    monkeypatch.setattr(mount, "save_pointing_error", lambda *a: None)
    monkeypatch.setattr(mount, "where", lambda target, site: (1.0, 40.0, 60.0))
    monkeypatch.setattr(mount, "find_target", lambda name: {"id": "X", "name": "", "ra": 1.0, "dec": 40.0})
    monkeypatch.setattr(mount.time, "sleep", slept.append)
    monkeypatch.setattr(mount.config, "DEMO", False)
    from broadcast import director
    monkeypatch.setattr(director, "mark", lambda *a: None)
    plan = {"hour_angle_hours": 0.1, "altitude_deg": 60.0, "side_note": ""}
    assert scope._goto_target("X", {"latitude": 55.0, "longitude": -6.0}, True, (0.0, 0.0), plan, 0.0) == "centred"
    assert slept.count(mount.SIDE_SETTLE) == waits
