"""Out-of-focus stars count as a clear sky (17 December 2026)."""
import numpy as np

import skywatch


def doughnut_field(n, size=(1600, 2400), radius=120, seed=1):
    rng = np.random.default_rng(seed)
    lum = rng.normal(500, 10, size)
    yy, xx = np.mgrid[0:size[0], 0:size[1]]
    for _ in range(n):
        y, x = rng.integers(radius, size[0] - radius), rng.integers(radius, size[1] - radius)
        r = np.hypot(yy - y, xx - x)
        lum[(r < radius) & (r > radius / 3)] += 60
    return lum


def test_doughnuts_are_seen():
    assert skywatch.blurred_stars(doughnut_field(6)) >= skywatch.BLURRED_ENOUGH


def test_plain_sky_is_not():
    assert skywatch.blurred_stars(doughnut_field(0)) < skywatch.BLURRED_ENOUGH
