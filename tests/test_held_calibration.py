"""The Gaia scale a target is read against does not move when the target or
its check stars change (variables.on_gaia's `held`, 2 December 2026).

Run: python3 -m pytest tests/test_held_calibration.py (a second; no files,
no hardware)."""
import numpy as np

import variables


def field(n=60, seed=1):
    """One batch of n stars across a picture, every one exactly on Gaia's
    scale plus a smooth tilt the fit must take out."""
    rng = np.random.default_rng(seed)
    xy = rng.uniform(0, 3000, (n, 2))
    g = rng.uniform(10.5, 14.0, n)
    tilt = 0.02 * xy[:, 0] / 3000 - 0.01 * xy[:, 1] / 3000
    flux = 10 ** (-0.4 * (g - 25.0 - tilt))
    return xy, g, flux[None, :]


def test_a_dip_in_a_held_target_moves_no_other_star():
    xy, g, flux = field()
    held = np.zeros(len(g), bool)
    held[[0, 1, 2, 3]] = True                      # the target and three checks
    before = variables.on_gaia(flux, g, xy, held=held)
    dipped = flux.copy()
    dipped[0, 0] *= 10 ** (-0.4 * 0.012)           # the proposed transit, 12 mmag
    after = variables.on_gaia(dipped, g, xy, held=held)
    assert np.allclose(np.delete(after - before, 0), 0, atol=1e-9)
    assert abs((after - before)[0, 0] - 0.012) < 1e-6   # the whole dip is measured


def test_held_checks_do_not_steer_the_scale():
    xy, g, flux = field()
    held = np.zeros(len(g), bool)
    held[[0, 1, 2, 3]] = True
    before = variables.on_gaia(flux, g, xy, held=held)
    moved = flux.copy()
    moved[0, 1:4] *= 10 ** (-0.4 * 0.05)            # every check 50 mmag fainter
    after = variables.on_gaia(moved, g, xy, held=held)
    assert abs((after - before)[0, 0]) < 1e-9       # the target's level is untouched
    assert np.allclose((after - before)[0, 1:4], 0.05, atol=1e-6)


def test_without_held_the_target_is_in_its_own_fit():
    """The fault the mask fixes, so this test fails if it ever stops mattering."""
    xy, g, flux = field(n=40)
    # A real night's scatter (10 mmag): with none, the fit's 3-sigma clip
    # throws the dipped target out by itself and hides the fault.
    flux = flux * 10 ** (-0.4 * np.random.default_rng(2).normal(0, 0.01, flux.shape))
    before = variables.on_gaia(flux, g, xy)
    dipped = flux.copy()
    dipped[0, 0] *= 10 ** (-0.4 * 0.012)
    after = variables.on_gaia(dipped, g, xy)
    assert abs((after - before)[0, 0] - 0.012) > 1e-5
