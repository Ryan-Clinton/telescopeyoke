"""keplerwindows.pass_state on a made-up Kepler stretch: a transit planted
at 0.2, 0.35, 0.5 and 1.1% is told apart from flat flux, a gap and a slow
wander. No files, no network.

Run: python3 -m pytest tests/test_keplerwindows.py"""
import numpy as np
import pytest

import keplerwindows as kw


def stretch(seed=0, noise=1.0e-4, wander=0.0):
    rng = np.random.default_rng(seed)
    t = np.arange(990.0, 1010.0, kw.CADENCE)
    f = 1 + rng.normal(0, noise, t.size) + wander * (t - 1000) / 10
    return t, f, np.full(t.size, noise)


def plant(t, f, depth, centre=1000.0):
    f = f.copy()
    f[np.abs(t - centre) < kw.DURATION / 2] *= 1 - depth
    return f


def test_flat_flux_rules_out_the_transit():
    t, f, e = stretch()
    assert kw.pass_state(t, f, e, 1000.0)[0] == "seen"


def test_wander_is_not_a_dip():
    t, f, e = stretch(wander=0.003)
    state, m = kw.pass_state(t, f, e, 1000.0)
    assert state == "seen" and abs(m["depth"]) < 5e-4


def test_a_gap_leaves_it_open():
    t, f, e = stretch()
    keep = np.abs(t - 1000.0) > 0.3
    assert kw.pass_state(t[keep], f[keep], e[keep], 1000.0)[0] == "gap"


@pytest.mark.parametrize("depth", [0.002, 0.0035, 0.005, 0.011])
def test_planted_depth_is_recovered(depth):
    t, f, e = stretch(seed=3)
    m = kw.measure(t, plant(t, f, depth), e, 1000.0)
    assert abs(m["depth"] - depth) < 4 * m["error"] + 1e-4


@pytest.mark.parametrize("depth", [0.002, 0.0035, 0.005])
def test_a_shallower_dip_is_a_dip_not_a_rule_out(depth):
    t, f, e = stretch(seed=4)
    assert kw.pass_state(t, plant(t, f, depth), e, 1000.0)[0] == "dip"


def test_the_full_transit_itself_is_not_ruled_out():
    t, f, e = stretch(seed=5)
    assert kw.pass_state(t, plant(t, f, 0.011), e, 1000.0)[0] == "gap"
