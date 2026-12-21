"""A star taken back after cloud must be where the guide star was last seen, not a neighbour within the
search radius (20 December 2026: the red giant's guider sat 40" out in Dec on another star)."""
from types import SimpleNamespace

import guider


def test_a_neighbour_is_not_taken_back_after_cloud():
    star = lambda x, y: SimpleNamespace(x=x, y=y, peak=100)
    assert guider.not_used(star(100.5, 100.4), (100, 100), lost=True) is None
    assert "came back" in guider.not_used(star(100.4, 104.2), (100, 100), lost=True)
    assert guider.not_used(star(103, 100), (100, 100), lost=False) is None
