"""Multi-star guiding and the brightness check (5 December 2026): helpers
averaged with the guide star, a helper that disagrees left out, a star
whose brightness jumps refused. Synthetic frames, no camera.

Run: python3 -m pytest tests/test_multistar.py"""
import numpy as np

import guider

STARS = [(40.0, 30.0, 150.0), (20.0, 15.0, 120.0), (60.0, 20.0, 110.0), (25.0, 48.0, 100.0), (65.0, 50.0, 90.0)]


def frame(shift=(0.0, 0.0), odd=None, seed=1):
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:64, 0:84]
    img = 20 + rng.normal(0, 1.0, (64, 84))
    for i, (x, y, peak) in enumerate(STARS):
        dx, dy = (odd if odd and i == 1 else shift)
        img += peak * np.exp(-((xx - x - dx) ** 2 + (yy - y - dy) ** 2) / (2 * 1.5 ** 2))
    return img.astype(np.float32)


def test_helpers_are_found_and_agree():
    f0 = frame()
    primary = guider.measure(f0, 40, 30)
    helpers = guider.pick_helpers(f0, primary)
    assert len(helpers) >= 3
    f1 = frame((1.0, -0.5), seed=2)
    p1 = guider.measure(f1, 41, 30)
    err, used = guider.combined_error(f1, p1, (primary.x, primary.y), helpers)
    assert used >= 3 and abs(err[0] - 1.0) < 0.2 and abs(err[1] + 0.5) < 0.2


def test_a_disagreeing_helper_is_left_out():
    f0 = frame()
    primary = guider.measure(f0, 40, 30)
    helpers = guider.pick_helpers(f0, primary)
    f1 = frame((1.0, 0.0), odd=(4.0, 0.0), seed=3)
    p1 = guider.measure(f1, 41, 30)
    err, used = guider.combined_error(f1, p1, (primary.x, primary.y), helpers)
    assert used == len(helpers) - 1 and abs(err[0] - 1.0) < 0.2


def test_brightness_jump_refused():
    recent = [100.0] * 6
    assert guider.mass_changed(100.0, recent) is None
    assert guider.mass_changed(40.0, recent) and guider.mass_changed(250.0, recent)
    assert guider.mass_changed(40.0, recent[:3]) is None
