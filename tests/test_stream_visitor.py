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

