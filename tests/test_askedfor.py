"""Stars asked for, from request to result: what a run is made of, which runs
count, and the brightness measured on synthetic frames. No telescope, no
network.

Run: python3 -m pytest tests/test_askedfor.py"""
import json
from datetime import datetime, timezone

import numpy as np
import pytest

import askedfor
import instrument
import photometry
import records

CFG = {"camera": {"name": "183m", "tec_target": 0, "readout_speed": 3, "offset": 50}, "train": {"name": "183m"},
       "filterwheel": {"filters": "L,R,G,B"}, "guider": {"backend": "native"}}
ASKED = {"version": 1, "id": "ssy-1", "from": "Test", "status": "open", "name": "A star", "ra": 50.0, "dec": 40.0,
         "g": 13.4, "why": "w", "source": "s", "baseline": {"nights": 3, "minutes": 30},
         "events": [{"what": "eclipse", "start": "2026-12-31T22:00Z", "middle": "2027-01-01T01:00Z",
                     "end": "2027-01-01T04:00Z", "error_minutes": 10}]}


@pytest.fixture
def darks(monkeypatch):
    """Darks of 4 and 16 s kept, as on the owner's rig, and no flat at the gain."""
    import stacking
    monkeypatch.setattr(instrument, "missing_calibration", lambda cfg, e, gain, band: [] if e in (4, 16) else [f"a {e} s dark"])
    monkeypatch.setattr(stacking, "dark_method", lambda camera: "matched")
    monkeypatch.setattr(stacking, "MatchedCalibration", lambda *a, **k: type("C", (), {"flat_other_gain": True})())


def test_an_exposure_with_no_dark_is_not_picked(darks):
    assert askedfor.settings_for(dict(ASKED, g=13.4), CFG)[0] == 16
    exposure, _, owed = askedfor.settings_for(dict(ASKED, g=11.5), CFG)      # 8 s would do, but has no dark
    assert exposure == 4 and "flat" in owed[0]


def test_a_filter_not_on_the_telescope_makes_no_command(darks):
    assert askedfor.command(dict(ASKED, filter="V"), 30, CFG) is None
    assert "not on this telescope" in askedfor.settings_for(dict(ASKED, filter="V"), CFG)[2][0]
    assert "--filter L" in askedfor.command(ASKED, 30, CFG)


def run(**changes):
    return {"started": "2026-12-25T20:00:00Z", "in_event": False, "quality": "good", "filter": "L", "minutes": 26.0, **changes}


def test_only_a_good_run_counts_towards_the_baseline():
    assert len(askedfor.baseline_nights(ASKED, [run(), run(started="2026-12-26T01:00:00Z")], CFG)) == 1     # one night
    for bad in (run(quality="doubtful"), run(quality="bad"), run(quality=None, filter=None, minutes=None),
                run(in_event=True), run(filter="R"), run(minutes=10.0)):
        assert not askedfor.baseline_nights(ASKED, [bad], CFG)


def test_a_run_is_in_an_event_when_any_of_it_is():
    at = lambda h, m=0, d=31: datetime(2026, 12, d, h, m, tzinfo=timezone.utc)       # noqa: E731
    assert askedfor.in_event(ASKED, at(21, 0), at(22, 30))          # began before it, ran into it
    assert askedfor.in_event(ASKED, at(21, 0), at(21, 55))          # within the middle's error
    assert not askedfor.in_event(ASKED, at(20, 0), at(21, 45))


class Evening:
    """A night of 5-minute samples with the star up from 20:00 to 02:00."""
    unix = datetime(2026, 12, 31, 18, tzinfo=timezone.utc).timestamp() + 300.0 * np.arange(145)
    future = np.ones(145, bool)

    def local(self, i):
        return datetime.fromtimestamp(float(self.unix[i]), timezone.utc)

    def stretches(self, ra, dec, start=None, end=None, dark=None):
        good = (np.arange(145) >= 24) & (np.arange(145) <= 96)
        if start:
            good &= (self.unix > start.timestamp() - 300) & (self.unix < end.timestamp() + 300)
        i = np.flatnonzero(good)
        return ([(int(i[0]), int(i[-1]))] if len(i) else []), np.full(145, 50.0), np.full(145, 90.0)


def rows(monkeypatch, request):
    monkeypatch.setattr(askedfor, "folder", lambda cfg=None: "here")
    monkeypatch.setattr(askedfor, "read", lambda base: ([request], {}))
    monkeypatch.setattr(askedfor, "sessions", lambda r: [])
    return askedfor.rows(Evening(), CFG)[0]


def test_an_eclipse_is_watched_through_with_steady_light_before(monkeypatch, darks):
    row = rows(monkeypatch, ASKED)
    assert f"{row['window'][0]:%H:%M}" == "21:30" and row["minutes"] == 270       # to 02:00, when it sets


def test_a_night_inside_a_long_eclipse_is_one_visit(monkeypatch, darks):
    night = {"what": "night of", "start": "2026-12-31T17:00Z", "end": "2027-01-01T07:00Z", "least_minutes": 30}
    row = rows(monkeypatch, dict(ASKED, events=[night]))
    assert row["minutes"] < 35 and "--minutes 30" in row["command"]


def test_a_result_is_kept_once_a_run_and_matches_its_schema(tmp_path, monkeypatch):
    monkeypatch.setattr(askedfor, "folder", lambda cfg=None: tmp_path)
    m = {"session": "20261225-200000", "start": "2026-12-25T20:00:08Z", "end": "2026-12-25T20:30:00Z", "filter": "L",
         "exposure_s": 16.0, "gain": 400, "frames": 100, "quality": "good", "why": None, "found": "no fade seen",
         "points": [{"utc": "2026-12-25T20:00:08Z", "mag": 13.4, "error": 0.01, "quality": "good"}], "in_event": False,
         "level": 13.4, "masters": {"dark": "d"}, "check_scatter": 0.004, "comparison_used": [1]}
    stars = {"ids": ["1", "2", "3"], "comparison": [1], "checks": [2]}
    askedfor.keep_result(ASKED, m, stars)
    path = askedfor.keep_result(ASKED, dict(m, quality="doubtful", why="soft"), stars)
    kept = json.loads(path.read_text())
    assert [r["quality"] for r in kept["runs"]] == ["doubtful"] and kept["runs"][0]["comparisons"] == ["2"]
    records.check(kept, "askedfor#/$defs/result")


# --- the brightness itself ---------------------------------------------------

PLACES = np.array([[200.0, 200.0], [420.0, 180.0], [190.0, 430.0], [430.0, 420.0], [300.0, 310.0]])
LIGHT = np.array([30000.0, 40000.0, 25000.0, 35000.0, 28000.0])


def frame(dim=1.0, shift=(0.0, 0.0), fwhm=6.0, seed=1):
    yy, xx = np.mgrid[0:620, 0:620]
    s = fwhm / 2.3548
    img = np.random.default_rng(seed).normal(50, 3, (620, 620))
    for k, (x, y) in enumerate(PLACES + shift):
        img += LIGHT[k] * (dim if k == 0 else 1) * np.exp(-((xx - x) ** 2 + (yy - y) ** 2) / (2 * s * s)) / (2 * np.pi * s * s)
    return img


def magnitude(image):
    where, widths = photometry.find(image, PLACES)
    flux, error, _ = photometry.light(image, image, where, 0.915)
    row = {"flux": flux.tolist(), "error": error.tolist()}
    mag, noise, check, _ = photometry.points([row], photometry.RADII.index(16), [1, 2], [3, 4], np.zeros(5))
    return mag[0], noise[0], widths, check[0]


def test_a_fade_is_measured_whatever_the_drift_and_the_seeing():
    usual, noise, widths, check = magnitude(frame())
    assert abs(np.median(widths) - 6) < 0.5 and 0.003 < noise < 0.03
    for shift, fwhm in (((0, 0), 6.0), ((31.3, -22.6), 6.0), ((3.0, 4.0), 6.8)):
        faded, _, _, again = magnitude(frame(dim=10 ** (-0.4 * 0.10), shift=shift, fwhm=fwhm, seed=2))
        assert abs((faded - usual) - 0.10) < 0.035
        assert np.all(np.abs(again - check) < 0.035)


def test_a_comparison_star_off_the_frame_does_not_move_the_scale():
    where, _ = photometry.find(frame(), PLACES)
    flux, error, _ = photometry.light(frame(), frame(), where, 0.915)
    row, pick = {"flux": flux.tolist(), "error": error.tolist()}, photometry.RADII.index(16)
    _, _, every, _ = photometry.points([row], pick, [1, 2, 3], [0, 1, 2, 3, 4], np.full(5, 13.0))
    whole = photometry.points([row], pick, [1, 2, 3], [4], every[0])[0][0]
    assert abs(photometry.points([row], pick, [1, 3], [4], every[0])[0][0] - whole) < 1e-6


def test_no_stars_is_said_not_measured():
    assert photometry.find(np.random.default_rng(3).normal(50, 3, (620, 620)), PLACES) is None


def test_what_a_run_is_worth_and_what_it_shows():
    rng = np.random.default_rng(4)
    good, steady = np.ones(60, bool), rng.normal(13.4, 0.004, (60, 4))
    flat = steady[:, 0]
    assert photometry.judge(flat, good, steady, [], [])[0] == "good"
    assert photometry.judge(flat, good, steady + np.linspace(0, 0.2, 60)[:, None], [], [])[0] == "doubtful"
    assert photometry.judge(flat, np.arange(60) < 5, steady, [], [])[0] == "bad"
    moved = photometry.judge(flat, good, steady + 0.04, [], [{"check_level": [13.4] * 4}])
    assert moved[0] == "doubtful" and "other nights" in moved[1]
    usual = [13.398, 13.402, 13.400]
    assert photometry.told(flat + 0.1, good, 0.004, usual, "good").startswith("fade seen: 0.1")
    assert photometry.told(flat, good, 0.004, usual, "good").startswith("no fade seen")
    assert "cannot be ruled out" in photometry.told(flat, good, 0.004, [], "good")
    assert photometry.told(flat, good, 0.004, usual, "bad") == "could not be judged"


def test_a_wandering_comparison_star_is_left_out():
    mags = np.random.default_rng(5).normal(0, 0.005, (50, 10))
    mags[:, 3] += np.linspace(0, 0.1, 50)
    assert 3 not in photometry.steady(mags) and len(photometry.steady(mags)) >= 8
