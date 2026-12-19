"""A figure is never given more standing than its evidence has."""
import numpy as np
import pytest

import patrol
import precision
import stacking
import starwatch
import transits


def look(n, mag, **more):
    return {"session": f"s{n:02d}", "jd": 2461400.0 + n, "mag": mag, "points": 8, "scatter": 0.01, "camera": "183m",
            "filter": "L", "check_scatter": 0.01, "check_level": 0.0, "altitude": 35.0, **more}


def test_a_marked_night_is_in_no_baseline():
    good = [look(i, 11.80 + 0.002 * (i % 3)) for i in range(10)]
    wrong = look(11, 11.88, unvalidated="before the fix")
    assert starwatch.transit_reach(good)["noise"] == starwatch.transit_reach(good + [wrong])["noise"]
    assert "before the fix" in starwatch.left_out(wrong, good + [wrong])
    assert not starwatch.judge_night(good + [wrong], wrong)["dipping"]


def test_a_dip_needs_a_check_star():
    good = [look(i, 11.80 + 0.002 * (i % 3)) for i in range(10)]
    assert starwatch.judge_night(good, look(11, 11.95))["dipping"]
    alone = starwatch.judge_night(good, look(11, 11.95, check_scatter=None, check_level=None))
    assert not alone["dipping"] and "no check star" in alone["why"]


def test_the_verdict_uses_the_gates_own_noise():
    outside = [look(i, 11.80) for i in range(9)] + [look(9, 11.87)]      # the median deviation alone reads 0
    judged = starwatch.judge_stretch([look(12, 11.81)], outside)
    assert judged["uncertainty"] == pytest.approx(starwatch.transit_reach(outside)["noise"], abs=1e-4)


def test_losing_a_comparison_star_is_not_the_target_changing():
    comps = np.full((100, 3), 1000.0)
    comps[50:, 0] = np.nan                       # often missing: left out all night
    comps[10, 1] = np.nan                        # once: that frame has no figure
    mag = precision.light_curve(np.full(100, 500.0), comps)
    assert np.isnan(mag[10]) and np.ptp(mag[np.isfinite(mag)]) == 0


def fitted(drop, rng=np.random.default_rng(1)):
    jd = 2461400 + np.arange(0, 0.25, 0.002)
    mag = 11 + rng.normal(0, 0.003, len(jd))
    mag[np.abs(jd - 2461400.125) < 0.05] += drop
    return transits.fit(jd, mag, 2461400.125, 2.4)


def test_only_a_dip_is_a_transit():
    assert transits.verdict(fitted(0.015), 1.4).startswith("Transit measured")
    assert transits.verdict(fitted(0.0), 1.4).startswith("No transit detected")
    assert transits.verdict(fitted(-0.015), 1.4).startswith("No transit detected")


def test_masters_are_matched_by_how_the_sensor_was_read():
    assert stacking.read_alike({"TY_BITS": 12}, {"TY_BITS": 12.0})
    assert not stacking.read_alike({"TY_BITS": 12}, {"TY_BITS": 10})
    assert stacking.read_alike({}, {"TY_BITS": 12})
    assert ("ZNAXIS1", 5440) in stacking.worker_cards({"ZNAXIS1": 5440})


def test_a_candidate_is_followed_in_its_own_band_or_not_at_all(tmp_path, monkeypatch):
    from astropy.io import fits
    import depth
    import forced
    session = tmp_path / "M31" / "20261219-200000"
    session.mkdir(parents=True)
    fits.PrimaryHDU(np.ones((90, 90), np.float32), fits.Header({"FILTER": "L"})).writeto(session / "final.fits")
    asked = []
    monkeypatch.setattr(depth, "plate", lambda lum, name: None)
    monkeypatch.setattr(forced, "above_reference", lambda *a, band=None: asked.append(band))
    assert patrol.tonight(session, {"zeropoint": 25.0})(10.0, 41.0) == (None, None, None)
    assert asked == ["L"]
