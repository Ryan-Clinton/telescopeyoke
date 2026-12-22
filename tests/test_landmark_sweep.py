"""The LED looked for along the axis that was worked on (12 December 2026:
RA had not moved, Dec was 7.6° out, and a two-axis search took 12 minutes)."""
import numpy as np
import pytest

import landmark

SITE = {"latitude": 54.7, "longitude": -6.0}
LAST = (321.15, 38.93)


class Scope:
    def __init__(self):
        self.at = [0.0, 90.0]

    def axes(self):
        return tuple(self.at)

    def tracking(self, on):
        pass


class Cam:
    """The light is a burnt-out patch, in view within 0.3° of `led`."""
    def __init__(self, scope, led):
        self.scope, self.led = scope, led

    def frame(self, exposure):
        f = np.full((912, 1360), 300.0)
        if all(abs(a - b) < 0.3 for a, b in zip(self.scope.at, self.led)):
            f[440:472, 660:692] = 16376
        return f, None


@pytest.fixture
def look(monkeypatch, tmp_path):
    import camera
    monkeypatch.setattr(camera, "luminance", lambda m: m)
    monkeypatch.setattr(landmark, "LOOKS", tmp_path)
    monkeypatch.setattr(landmark, "scale", lambda: 0.000407436654315252)   # the owner's 183M on the 150P
    monkeypatch.setattr(landmark, "saved", lambda n: {})
    monkeypatch.setattr(landmark, "last_axes", lambda n, note: LAST)
    monkeypatch.setattr(landmark, "axes_px", lambda: np.array([[-339.0, 399.0], [438.0, 261.0]]))
    monkeypatch.setattr(landmark, "map_locate", lambda n, q: None)
    monkeypatch.setattr(landmark, "sun_clear", lambda *a, **k: None)
    monkeypatch.setattr(landmark, "_show", lambda *a: None)
    monkeypatch.setattr(landmark.time, "sleep", lambda s: None)
    went = []

    def to(scope, ra, dec, latitude, rate=600.0):
        scope.at = [ra, dec]
        went.append((round(ra, 2), round(dec, 2)))
    monkeypatch.setattr(landmark, "_to", to)

    def run(touched, led):
        scope = Scope()
        return landmark.sweep("led", scope, Cam(scope, led), SITE, touched, say=lambda *a: None), went
    return run


def test_tonight_dec_plus_only_and_ra_never_moves(look):
    got, went = look("dec", (321.15, 46.55))
    assert abs(got["moved_deg"] - 7.6) < 0.4
    assert got["looks"] <= 17
    assert {ra for ra, _ in went} == {321.15}
    decs = [d for _, d in went]
    assert decs[2] < LAST[1] and decs[3:] == sorted(decs[3:])      # one step below, then only up


def test_dec_minus_comes_after_plus(look):
    got, went = look("dec", (321.15, 36.9))
    assert got["moved_deg"] < 0
    assert max(d for _, d in went) > 48


def test_one_step_below_is_the_third_look(look):
    got, went = look("dec", (321.15, 38.41))
    assert got["looks"] == 3


def test_ra_only_leaves_dec_alone(look):
    got, went = look("ra", (324.0, 38.93))
    assert got and {d for _, d in went} == {38.93}


def test_nothing_touched_is_one_look(look):
    got, went = look("none", (321.15, 46.55))
    assert got is None and went == [LAST]


def test_the_map_is_followed_at_once(look, monkeypatch):
    P = landmark.axes_px()
    asked = []

    def locate(n, q):
        asked.append(1)
        return {"e": np.array([0.0, -7.6]) @ P, "agree": 3, "of": 3, "features": 40} if len(asked) == 1 else None
    monkeypatch.setattr(landmark, "map_locate", locate)
    got, went = look("dec", (321.15, 46.55))
    assert got["looks"] == 2 and went[1] == (321.15, 46.53)


def test_a_light_the_map_puts_elsewhere_is_not_it(look, monkeypatch):
    monkeypatch.setattr(landmark, "SATURATED", 1e9)                # a dim light: the map decides
    monkeypatch.setattr(landmark, "map_locate",
                        lambda n, q: {"e": np.array([900.0, 900.0]), "agree": 3, "of": 3, "features": 40})
    got, _ = look("dec", LAST)
    assert got is None


def test_a_saturated_light_wins_over_the_map(look, monkeypatch):
    monkeypatch.setattr(landmark, "SATURATED", 0)
    monkeypatch.setattr(landmark, "map_locate",
                        lambda n, q: {"e": np.array([900.0, 900.0]), "agree": 3, "of": 3, "features": 40})
    got, _ = look("dec", (321.15, 46.55))
    assert got is not None


def test_the_last_place_is_kept(monkeypatch, tmp_path):
    monkeypatch.setattr(landmark.config, "DATA", tmp_path)
    note = {"ra_axis_deg": 1.0, "dec_axis_deg": 2.0}
    assert landmark.last_axes("led", note) == (1.0, 2.0)
    landmark.keep_last("led", (321.14, 46.55))
    assert landmark.last_axes("led", note) == (321.14, 46.55)
