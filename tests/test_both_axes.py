"""Home to the LED with both axes together (12 December 2026), on the pretend motor board."""
import pytest

import landmark
import mount

LAT = 54.7


@pytest.fixture
def scope(pretend_time, monkeypatch):
    monkeypatch.setenv("TY_DEMO_BOARD", "0,90")
    made = mount.Mount(demo=True)
    monkeypatch.setattr(made, "may_move", lambda *a, **k: None)
    return made


def test_home_to_the_led_goes_together(scope):
    assert landmark._together(scope, -38.8, 41.1, LAT)
    ra, dec = scope.axes()
    assert abs((ra - 321.2 + 180) % 360 - 180) < 0.1
    assert abs(dec - 41.1) < 0.1


def test_short_legs_and_unsafe_ways_are_left_to_the_old_move(scope, monkeypatch):
    assert not landmark._together(scope, 1.0, 89.0, LAT)
    monkeypatch.setattr(landmark, "scan_ok", lambda ra, dec, lat: dec > 60)
    assert not landmark._together(scope, -38.8, 41.1, LAT)
    ra, dec = scope.axes()
    assert (round(ra, 1) % 360, round(dec, 1)) == (0.0, 90.0)


def test_the_motion_lock_is_asked_first(scope, monkeypatch):
    def locked(*a, **k):
        raise mount.Refusal("MOTION_LOCKED", "locked")
    monkeypatch.setattr(scope, "may_move", locked)
    with pytest.raises(BaseException):
        landmark._together(scope, -38.8, 41.1, LAT)
    assert round(scope.axes()[1], 1) == 90.0
