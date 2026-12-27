"""The telescope's camera on the stream: large while it slews or someone is at it, and brightened at night."""

import numpy as np

from broadcast import director, scopecam


def test_someone_at_the_telescope_takes_the_picture_at_once():
    before = {"view": "sky", "since": 100.0}
    assert director.main_view({"camera": True, "person": True}, before, 101.0)["view"] == "camera"
    assert director.main_view({"camera": False, "person": True}, before, 101.0)["view"] == "sky"
    assert director.main_view({"camera": True}, before, 101.0)["view"] == "sky"


def test_a_visitor_is_kept_a_while_after_last_seen():
    v = scopecam.Visitor()
    assert not v.here(1000.0)
    v.seen_at = 1000.0
    assert v.here(1010.0) and not v.here(1000.0 + scopecam.SEEN_S)


def test_a_dark_garden_is_brightened_beside_a_lit_window():
    night = np.full((870, 1274, 3), 8, np.uint8)
    night[:120, 1100:] = 255
    out = scopecam.lifted(night)
    assert out[500, 500, 0] == 40 and scopecam.useful(out) and not scopecam.useful(night)
    day = np.full((870, 1274, 3), 120, np.uint8)
    assert (scopecam.lifted(day) == day).all()


def test_someone_walking_in_is_seen_and_grain_or_a_brighter_exposure_is_not():
    v, rng = scopecam.Visitor(), np.random.default_rng(1)
    def night(level=8):
        return np.clip(rng.normal(level, 1, (60, 80)), 0, 255)
    for t in range(20):
        v.look(night(), 1000.0 + t / 2)
    v.look(night(20), 1010.0)
    v.look(night(20), 1010.5)
    assert not v.seen_at
    for t in range(2):
        picture = night()
        picture[20:40, 30 + t:40 + t] = 22
        v.look(picture, 1020.0 + t / 2)
    assert v.seen_at == 1020.5


def test_the_moon_coming_out_on_the_wall_is_not_someone():
    v = scopecam.Visitor()
    for t in range(40):
        picture = np.full((60, 80), 8.0)
        picture[:30, 30:] += min(t, 20)         # 20 levels in ten seconds, over 1,500 cells
        v.look(picture, 1000.0 + t / 2)
    assert not v.seen_at
