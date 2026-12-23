"""precision.py's planted dips and noise budget, on made-up light."""
import numpy as np

import precision


def test_a_planted_dip_is_found_when_the_noise_allows_and_not_when_it_does_not():
    rng = np.random.default_rng(3)
    jd = 2461000 + np.arange(400) * 30 / 86400
    stars = np.column_stack([np.zeros(30), np.zeros(30), np.linspace(10, 12, 30), np.zeros(30)])
    quiet = precision.planted_dips(jd, rng.normal(0, 0.0005, (400, 30)), stars, lambda *_: None)
    loud = precision.planted_dips(jd, rng.normal(0, 0.05, (400, 30)), stars, lambda *_: None)
    assert quiet["planted"][-1]["found_5_sigma"] > 0.9
    assert loud["planted"][-1]["found_5_sigma"] < 0.1
    assert 0.5 < quiet["one_night_error_ppm"] / quiet["if_random_ppm"] < 1.7


def test_the_air_falls_with_aperture_as_youngs_formula_says():
    small, large = (precision.budget(10.5, 1.4, 0.85, diameter=d) for d in (150, 300))
    assert abs(large["air"] / small["air"] - 2 ** (-2 / 3)) < 1e-6
    assert abs(large["light"] / small["light"] - 0.5) < 1e-6
