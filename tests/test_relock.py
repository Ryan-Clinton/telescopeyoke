"""A star taken back after cloud must be where the guide star was last seen, not a neighbour within the
search radius (20 December 2026: the red giant's guider sat 40" out in Dec on another star)."""
from types import SimpleNamespace

import guider


def test_a_neighbour_is_not_taken_back_after_cloud():
    star = lambda x, y: SimpleNamespace(x=x, y=y, peak=100)
    assert guider.not_used(star(100.5, 100.4), (100, 100), lost=True) is None
    assert "came back" in guider.not_used(star(100.4, 104.2), (100, 100), lost=True)
    assert guider.not_used(star(103, 100), (100, 100), lost=False) is None


def test_the_mode_says_what_the_controller_guides(monkeypatch):
    s = guider.Supervisor.__new__(guider.Supervisor)
    for cal, asked, want in (({"dec_guided": True}, None, "RA+Dec"), ({"dec_guided": True}, "north", "RA+Dec north"),
                             ({"dec_guided": False, "dec_works": "north"}, None, "RA+Dec north"),
                             ({"dec_guided": False, "dec_works": "north"}, "south", "RA"),
                             ({"dec_guided": False}, None, "RA")):
        monkeypatch.setattr(guider, "load_calibration", lambda c=cal: c)
        s.dec_one_way = asked
        assert s.mode() == want
