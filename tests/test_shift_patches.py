"""landmark.shift_patches: the shift measured in the most detailed patches, and their agreement (7 December 2026)."""
import numpy as np
from scipy.ndimage import gaussian_filter, shift as moved

import landmark


def scene():
    rng = np.random.default_rng(3)
    img = gaussian_filter(rng.normal(0, 1, (1200, 1600)), 2) * 0.2       # plain wall
    img[300:600, 900:1300] += gaussian_filter(rng.normal(0, 1, (300, 400)), 2) * 3   # the box: detail
    return img * 1000 + 5000


def test_patches_sit_on_the_detail_and_agree_on_a_true_shift():
    a = scene()
    b = moved(a, (-7.4, 12.6), order=3)          # the scene 12.6 px right, 7.4 px up
    dx, dy, sure, spread, patches = landmark.shift_patches(a, b, 40)
    assert sure > 0 and spread <= 1.0
    assert abs(dx - 12.6) < 0.3 and abs(dy + 7.4) < 0.3
    on_box = [p for p in patches if 900 - 200 < p[0] < 1300 and 300 - 200 < p[1] < 600]
    assert on_box                                 # the detail is used, not just the middle
    gaps = [np.hypot(p[0] - q[0], p[1] - q[1]) for i, p in enumerate(patches) for q in patches[i + 1:]]
    assert min(gaps) >= 200                       # spread out, not crowded on one stretch


def test_disagreeing_patches_are_reported_not_hidden():
    a = scene()
    a[700:1000, 200:600] += gaussian_filter(np.random.default_rng(4).normal(0, 1, (300, 400)), 2) * 3000
    b = moved(a, (0, 10), order=3)
    b[300:600, 900:1300] = moved(a, (0, 16), order=3)[300:600, 900:1300]   # the box moved differently
    *_, spread, patches = landmark.shift_patches(a, b, 40)
    assert spread is None or spread > 2


def test_opencv_tracking_finds_a_known_shift():
    a = scene()
    b = moved(a, (-3.3, 5.6), order=3)
    dx, dy, kept, spread, _ = landmark.shift_tracked(a, b)
    assert abs(dx - 5.6) < 0.1 and abs(dy + 3.3) < 0.1 and kept >= 8
