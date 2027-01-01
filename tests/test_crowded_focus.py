"""The size of the stars in a crowded field: bright stars beside burnt-out ones do not make good focus read soft."""
import numpy as np
import pytest

import focus
import stacking

ALONE = [(50 + 60 * n, 50, 20000.0, 4.0, 1.0) for n in range(8)]                         # read 1.8 each
BESIDE = [(50 + 60 * n, 200, 50000.0, 4.0, 1.0) for n in range(6)]                       # read 5.5: the next one's light
BURNT = [(68 + 60 * n, 200, 900000.0, 9.0, 1.0) for n in range(6)]


@pytest.fixture
def lum(monkeypatch):
    picture = np.random.default_rng(1).normal(100, 1, (300, 600)).astype(np.float32)
    for x, y, *_ in BURNT:
        picture[y, x] = 4 * focus.WHITE
    monkeypatch.setattr(focus, "half_flux_radius", lambda lum, x, y, reach: 5.5 if y == 200 else 1.8)
    return picture


def test_stars_with_a_bright_neighbour_are_left_out(lum, monkeypatch):
    monkeypatch.setattr(stacking, "find_stars", lambda lum, limit: [*BURNT, *BESIDE, *ALONE])
    assert focus.measure_stars(lum) == (pytest.approx(1.8), 8)


def test_with_too_few_alone_the_field_is_still_measured(lum, monkeypatch):
    monkeypatch.setattr(stacking, "find_stars", lambda lum, limit: [*BURNT, *BESIDE])
    assert focus.measure_stars(lum) == (pytest.approx(5.5), 6)
