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


BOOK = {"levels": [None, 13.0, 13.1], "comparison": [1], "checks": [2],
        "taken_with": {"camera": "183m", "train": "183m", "exposure_s": 4.0, "gain": 400}}


@pytest.fixture(autouse=True)
def no_series(monkeypatch):
    """No star has a measured night, whatever this computer's own frames hold."""
    monkeypatch.setattr(askedfor, "series", lambda r, band: None)


def test_a_star_once_measured_keeps_its_exposure(darks, monkeypatch):
    assert askedfor.settings_for(dict(ASKED, g=13.4), CFG)[0] == 16
    monkeypatch.setattr(askedfor, "series", lambda r, band: BOOK)
    assert askedfor.settings_for(dict(ASKED, g=13.4), CFG)[:2] == (4, 400)
    assert "--exposure 4 " in askedfor.command(dict(ASKED, g=13.4), 30, CFG)


def test_an_exposure_with_no_dark_is_not_picked(darks):
    assert askedfor.settings_for(dict(ASKED, g=13.4), CFG)[0] == 16
    exposure, _, owed = askedfor.settings_for(dict(ASKED, g=11.5), CFG)      # 8 s would do, but has no dark
    assert exposure == 4 and "flat" in owed[0]


def test_a_filter_not_on_the_telescope_makes_no_command(darks):
    assert askedfor.command(dict(ASKED, filter="V"), 30, CFG) is None
    assert "not on this telescope" in askedfor.settings_for(dict(ASKED, filter="V"), CFG)[2][0]
    assert "--filter L" in askedfor.command(ASKED, 30, CFG)


def run(**changes):
    return {"started": "2026-12-25T20:00:00Z", "in_event": False, "quality": "good", "filter": "L", "minutes": 26.0,
            "stars_used": photometry.stars_used(BOOK), "taken_with": BOOK["taken_with"], **changes}


def test_only_a_good_run_counts_towards_the_baseline(monkeypatch):
    assert not askedfor.baseline_nights(ASKED, [run()], CFG)         # no series kept to belong to
    monkeypatch.setattr(askedfor, "series", lambda r, band: BOOK)
    assert len(askedfor.baseline_nights(ASKED, [run(), run(started="2026-12-26T01:00:00Z")], CFG)) == 1     # one night
    for bad in (run(quality="doubtful"), run(quality="bad"), run(quality=None, filter=None, minutes=None),
                run(in_event=True), run(filter="R"), run(minutes=10.0),
                run(taken_with={**BOOK["taken_with"], "exposure_s": 8.0}), run(stars_used="others")):
        assert not askedfor.baseline_nights(ASKED, [bad], CFG)


def test_a_run_is_in_an_event_when_any_of_it_is():
    at = lambda h, m=0, d=31: datetime(2026, 12, d, h, m, tzinfo=timezone.utc)       # noqa: E731
    assert askedfor.events_in(ASKED, at(21, 0), at(22, 30))          # began before it, ran into it
    assert askedfor.events_in(ASKED, at(21, 0), at(21, 55))          # within the middle's error
    assert not askedfor.events_in(ASKED, at(20, 0), at(21, 45))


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


def test_a_weekly_visit_once_good_is_not_offered_again(monkeypatch, darks):
    week = {"what": "week", "start": "2026-12-28T17:00Z", "end": "2027-01-04T07:00Z", "least_minutes": 25}
    asked = dict(ASKED, events=[week])
    monkeypatch.setattr(askedfor, "folder", lambda cfg=None: "here")
    monkeypatch.setattr(askedfor, "read", lambda base: ([asked], {}))
    had = lambda **c: run(started="2026-12-29T20:00:00Z", in_event=True, **c)     # noqa: E731
    for runs, offered in (([], 1), ([had()], 0), ([had(quality="doubtful")], 1), ([had(quality="bad")], 1),
                          ([had(minutes=5.0)], 1), ([run()], 1)):                 # run(): the week before
        monkeypatch.setattr(askedfor, "sessions", lambda r, runs=runs: [dict(s, session="x") for s in runs])
        assert len(askedfor.rows(Evening(), CFG)) == offered, runs


def test_a_result_is_kept_once_a_run_and_matches_its_schema(tmp_path, monkeypatch):
    monkeypatch.setattr(askedfor, "folder", lambda cfg=None: tmp_path)
    m = {"session": "20261225-200000", "start": "2026-12-25T20:00:08Z", "end": "2026-12-25T20:30:00Z", "filter": "L",
         "exposure_s": 16.0, "gain": 400, "frames": 100, "quality": "good", "why": None, "found": "no fade seen",
         "shows": "no fade", "shallowest_fade": 0.03, "coverage": [], "request": "a" * 40, "check_spread": 0.004,
         "points": [{"utc": "2026-12-25T20:00:08Z", "mag": 13.4, "error": 0.01, "quality": "good"}], "in_event": False,
         "level": 13.4, "masters": {"dark": "d"}, "check_scatter": 0.004, "comparison_used": [1]}
    stars = {"ids": ["1", "2", "3"], "comparison": [1], "checks": [2]}
    askedfor.keep_result(ASKED, m, stars)
    path = askedfor.keep_result(ASKED, dict(m, quality="doubtful", why="soft"), stars)
    kept = json.loads(path.read_text())
    assert [r["quality"] for r in kept["runs"]] == ["doubtful"] and kept["runs"][0]["comparisons"] == ["2"]
    records.check(kept, "askedfor#/$defs/result")
    assert kept["runs"][0]["baseline"] == {"counts": False, "why": "judged doubtful"}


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
    mag, noise, check, _, _ = photometry.points([row], photometry.RADII.index(16), [1, 2], [3, 4], np.zeros(5))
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
    _, _, every, _, _ = photometry.points([row], pick, [1, 2, 3], [0, 1, 2, 3, 4], np.full(5, 13.0))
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


def test_too_short_a_run_is_not_called_steady():
    checks = np.full((15, 4), 13.4) + np.linspace(0, 1, 15)[:, None]
    quality, why, figures = photometry.judge(checks[:, 0], np.ones(15, bool), checks, [], [])
    assert quality == "doubtful" and "too few" in why and figures["check_scatter"] is None
    late = np.full((29, 4), 13.4)
    late[20:] += 0.3                                     # the last frames count too
    assert photometry.judge(late[:, 0], np.ones(29, bool), late, [], [])[0] == "doubtful"


def test_a_shallow_eclipse_needs_its_nights_to_agree_as_closely():
    good, checks, before = np.ones(60, bool), np.random.default_rng(4).normal(13.4, 0.004, (60, 4)), [{"check_level": [13.4] * 4}]
    judge = lambda moved, limit: photometry.judge(checks[:, 0], good, checks + moved, [], before, limit)     # noqa: E731
    assert judge(0.014, 0.02)[0] == "good" and judge(0.014, 0.010)[0] == "doubtful"
    quality, why, figures = judge(np.array([0.02, -0.02, 0.02, -0.02]), 0.02)     # no common shift, and no agreement
    assert quality == "doubtful" and "against each other" in why and abs(figures["check_moved"]) < 0.003


def test_no_fade_is_said_only_when_one_would_have_shown():
    good, flat, usual = np.ones(60, bool), np.random.default_rng(4).normal(13.4, 0.004, 60), [13.398, 13.402, 13.400]

    def told(mag=flat, noise=0.01, usual=usual, quality="good", depth=0.10, **figures):
        return photometry.told(mag, np.full(60, noise), good, {"check_scatter": 0.004, **figures}, usual, quality, depth)
    assert told(flat + 0.1)[0] == "fade"
    assert told()[0] == "no fade" and told()[2] == 0.03
    for unsure in (told(noise=0.10), told(check_scatter=0.10), told(check_spread=0.04), told(usual=[]),
                   told(usual=[13.3, 13.5]), told(quality="doubtful"), told(quality="bad"), told(depth=0.02)):
        assert unsure[0] == "inconclusive" and "no fade seen" not in unsure[1]


def test_what_was_watched_of_an_event_leaves_out_the_gaps():
    e = ASKED["events"][0]                                # 22:00 to 04:00, middle 01:00
    at = askedfor.when(e["start"]).timestamp()
    times = [datetime.fromtimestamp(at + 60 * m, timezone.utc) for m in [*range(-30, 121), *range(240, 301)]]
    seen, = photometry.coverage([e], times)
    assert seen["minutes"] == 180 and seen["share"] == 0.5 and seen["longest_gap_minutes"] == 120
    assert not seen["middle_watched"]
    assert "share" not in photometry.coverage([{k: v for k, v in e.items() if k != "middle"}], times)[0]


def test_an_unknown_clock_is_not_a_known_one(tmp_path):
    for value, known in ((True, True), (False, False), ("unknown", False)):
        (tmp_path / "session.json").write_text(json.dumps({"clock": {"synchronized": value}}))
        assert photometry.clock_known(tmp_path) is known


def test_a_wandering_comparison_star_is_left_out():
    mags = np.random.default_rng(5).normal(0, 0.005, (50, 10))
    mags[:, 3] += np.linspace(0, 0.1, 50)
    assert 3 not in photometry.steady(mags) and len(photometry.steady(mags)) >= 8


# --- the whole chain: a run's end to the shared results file -----------------

class Sky:
    """Frames of a made-up field written as a run leaves them, and what the solver and catalogue would say of it."""
    size = 800

    def __init__(self):
        from astropy.wcs import WCS
        rng = np.random.default_rng(7)
        grid = np.array([(x, y) for y in (190, 330, 470, 610) for x in (190, 330, 470, 610)], float)
        self.places = np.vstack([[[400.0, 400.0]], grid + rng.uniform(-12, 12, grid.shape)])
        self.mags = np.concatenate([[13.4], rng.uniform(13.0, 13.8, len(grid))])
        self.wcs = WCS(naxis=2)
        self.wcs.wcs.crpix, self.wcs.wcs.crval = [self.size / 4, self.size / 4], [50.0, 40.0]
        self.wcs.wcs.cd, self.wcs.wcs.ctype = np.diag([-1.46, 1.46]) / 3600, ["RA---TAN", "DEC--TAN"]
        ra, dec = self.wcs.pixel_to_world_values(*((self.places.T - 0.5) / 2))
        self.gaia = np.column_stack([ra, dec, self.mags, np.full(len(ra), 0.8)])

    def frame(self, dim, cloud, fwhm, rng):
        img, s = rng.normal(100, 3, (self.size, self.size)), fwhm / 2.3548
        light = 10 ** (-0.4 * (self.mags - 13.4)) * 60000 * cloud
        light[0] *= 10 ** (-0.4 * dim)
        for (x, y), l in zip(self.places, light):
            x0, y0 = int(x) - 25, int(y) - 25
            yy, xx = np.mgrid[y0:y0 + 51, x0:x0 + 51]
            img[y0:y0 + 51, x0:x0 + 51] += l * np.exp(-((xx - x) ** 2 + (yy - y) ** 2) / (2 * s * s)) / (2 * np.pi * s * s)
        return img.astype(np.float32)

    def session(self, folder, start, dims, cloud={}, soft={}, warm=()):
        from datetime import timedelta
        from astropy.io import fits
        folder.mkdir(parents=True)
        rng = np.random.default_rng(int(start.timestamp()) % 1000)
        for i, dim in enumerate(dims):
            head = fits.Header({"INSTRUME": "183m", "TELESCOP": "183m", "FILTER": "L", "EXPTIME": 16.0, "GAIN": 400,
                                "TY_ONTGT": i not in warm, "DATE-OBS": f"{start + timedelta(seconds=90 * i):%Y-%m-%dT%H:%M:%S}"})
            fits.HDUList([fits.PrimaryHDU(), fits.ImageHDU(self.frame(dim, cloud.get(i, 1), soft.get(i, 6.0), rng), head)]
                         ).writeto(folder / f"light-{i:04d}.fits")
        (folder / "session.json").write_text(json.dumps({"clock": {"synchronized": True}}))


def test_from_a_runs_end_to_the_shared_results(tmp_path, monkeypatch):
    from concurrent.futures import ThreadPoolExecutor

    import config
    import depth
    import jobs
    import shoot
    import stacking
    import vet
    sky, shared, launched = Sky(), tmp_path / "shared", []
    (shared / "requests").mkdir(parents=True)
    asked = dict(ASKED, ra=float(sky.gaia[0, 0]), dec=float(sky.gaia[0, 1]))
    (shared / "requests" / "ssy-1.json").write_text(json.dumps(asked))
    monkeypatch.undo()                                    # the field's own series, kept by the runs below
    monkeypatch.setattr(config, "DATA", tmp_path)
    monkeypatch.setattr(askedfor, "folder", lambda cfg=None: shared)
    monkeypatch.setattr(stacking, "_calibration", lambda *a: type("C", (), {
        "apply": staticmethod(lambda raw: raw), "flat_other_gain": False, "masters": {"dark": "made up"}})())
    monkeypatch.setattr(stacking, "require_frames", lambda *a: None)
    monkeypatch.setattr(depth, "gaia", lambda *a: sky.gaia)
    monkeypatch.setattr(vet, "variables", lambda *a: [])
    monkeypatch.setattr(photometry, "source_ids", lambda stars: [str(i) for i in range(len(stars))])
    monkeypatch.setattr(photometry, "sky_places", lambda image, stars, hint: (
        np.column_stack([2 * v + 0.5 for v in sky.wcs.world_to_pixel_values(*np.array(stars)[:, :2].T)]), sky.wcs,
        (sky.size // 2, sky.size // 2)))
    monkeypatch.setattr(photometry, "ProcessPoolExecutor", ThreadPoolExecutor)
    monkeypatch.setattr(jobs, "launch", lambda name, command, **k: launched.append((name, command, k)) or f"job-{len(launched)}")

    def night(day, hour, dims, **k):
        at = datetime(2026, 12, day, hour, tzinfo=timezone.utc)
        folder = tmp_path / "frames" / stacking.folder_name("ssy-1") / f"{at.astimezone():%Y%m%d-%H%M%S}"
        sky.session(folder, at, dims, **k)
        # The quality pass kept three frames of it on one night, and never finished on the others: all are measured.
        if day == 28:
            (folder / "restack.json").write_text(json.dumps({"kept": [f"light-{i:04d}.fits" for i in range(3)]}))
        launched.clear()
        shoot.restack_later(folder, say=lambda line: None)
        (_, _, _), (name, command, how) = launched
        assert name == "photometry-ssy-1" and how["after"] == ("job-1:ended",)
        photometry.measure(command[-1], say=lambda line: None)
        return json.loads((shared / "results" / "ssy-1.json").read_text())["runs"][-1]

    usual = night(27, 20, [0.0] * 22)
    assert usual["quality"] == "good" and usual["shows"] == "inconclusive" and not usual["in_event"]
    night(28, 20, [0.0] * 22)
    runs = askedfor.sessions(asked)
    assert len(askedfor.baseline_nights(dict(asked, baseline={"nights": 3, "minutes": 5}), runs, CFG)) == 2
    eclipse = night(31, 22, [0.0] * 4 + [0.3] * 26, cloud={10: 0.5}, soft={12: 11.0}, warm=(14,))
    records.check(json.loads((shared / "results" / "ssy-1.json").read_text()), "askedfor#/$defs/result")
    assert eclipse["shows"] == "fade" and eclipse["quality"] == "good" and eclipse["in_event"]
    assert eclipse["frames"] == len(eclipse["points"]) == 30
    assert [i for i, p in enumerate(eclipse["points"]) if p["quality"] != "good"] == [10, 12, 14]
    assert "cloud" in eclipse["points"][10]["why"] and "soft" in eclipse["points"][12]["why"]
    assert abs(np.median([p["mag"] for p in eclipse["points"][15:]]) - usual["level"] - 0.3) < 0.02
    assert eclipse["coverage"][0]["minutes"] > 40 and not eclipse["coverage"][0]["middle_watched"]
    assert eclipse["request"] == askedfor.revision(asked)
    # The eclipse moved to other days: the same night now counts as outside it, for the planner and the measurement alike.
    moved = dict(asked, events=[dict(asked["events"][0], start="2027-01-05T22:00Z", middle="2027-01-06T01:00Z", end="2027-01-06T04:00Z")])
    assert not any(s["in_event"] for s in askedfor.sessions(moved))


def test_a_kept_result_is_committed_and_pushed(tmp_path):
    import subprocess as sp

    import askedfor
    remote, work = tmp_path / "remote.git", tmp_path / "work"
    sp.run(["git", "init", "-q", "--bare", str(remote)], check=True)
    sp.run(["git", "clone", "-q", str(remote), str(work)], check=True)
    for k, v in (("user.email", "t@t"), ("user.name", "t")):
        sp.run(["git", "-C", str(work), "config", k, v], check=True)
    (work / "seed").write_text("x")
    sp.run(["git", "-C", str(work), "add", "seed"], check=True)
    sp.run(["git", "-C", str(work), "commit", "-qm", "seed"], check=True)
    sp.run(["git", "-C", str(work), "push", "-q", "origin", "HEAD"], check=True)
    (work / "results").mkdir()
    (work / "results" / "ssy-1.json").write_text("{}")
    assert askedfor.publish(work / "results" / "ssy-1.json", "Observing: ssy-1 measured")
    log = sp.run(["git", "--git-dir", str(remote), "log", "--oneline", "-1"], capture_output=True, text=True).stdout
    assert "ssy-1 measured" in log


def test_a_new_field_reaches_further_for_brighter_stars(monkeypatch):
    """Comparison and check stars for a new field: up to twice as far on the
    bright side as the faint, nearest by that stretched distance first
    (SignalSearchYoke, 21 December 2026)."""
    import numpy as np
    import photometry
    import variables
    target = {"name": "T", "ra": 100.0, "dec": 40.0}
    mags = [12.0] + [12.0 - 2.2, 12.0 + 1.0, 12.0 - 1.0, 12.0 + 1.1] + [12.0 + 1.15] * 4
    stars = np.array([[100.0 + 0.05 * i if i else 100.0, 40.0, m, 0.8] for i, m in enumerate(mags)])

    def placed(rows, wcs, shape, brightest, faintest):
        keep = (rows[:, 2] >= brightest) & (rows[:, 2] <= faintest)
        r = rows[keep]
        return r, np.full((len(r), 2), 500.0), np.ones(len(r), bool)
    monkeypatch.setattr(variables, "placed", placed)
    me, chosen = photometry.choose(stars, np.zeros((len(stars), 2)), (1000, 1000), target)
    got = list(chosen[:, 2])
    assert 12.0 - 2.2 in got                       # 2.2 brighter is inside the reach (2.4)
    assert got.index(12.0 - 1.0) < got.index(12.0 + 1.0)    # 1 brighter counts as 0.5 away


def test_a_run_inside_a_long_event_is_judged_by_its_mean():
    """A 0.15 mag fade over a whole noisy run (0.12 a frame, as 192461... at 16 s) is found when the run lies
    wholly inside the event and is judged as one level; by its deepest group it is not sure."""
    import numpy as np
    import photometry
    rng = np.random.default_rng(3)
    mag = 13.78 + 0.15 + rng.normal(0, 0.12, 70)
    noise = np.full(70, 0.12)
    good = np.ones(70, bool)
    usual = [13.78, 13.785]
    shows, _, _ = photometry.told(mag, noise, good, {"check_scatter": 0.033}, usual, "good", whole=True)
    assert shows == "fade"
    shows, _, _ = photometry.told(13.78 + rng.normal(0, 0.12, 70), noise, good, {"check_scatter": 0.033}, usual,
                                  "good", whole=True)
    assert shows != "fade"


def test_a_baseline_visit_is_planned_by_the_stars_own_good_rate():
    # 20 December 2026: 18 minutes planned gave 13.3 and 5.9 good, against 10.8 needed.
    runs = [{"minutes": 13.3, "elapsed": 30.0}, {"minutes": 5.9, "elapsed": 40.0}, {"minutes": None, "elapsed": None}]
    assert askedfor.visit_minutes(18, runs) == 37        # 0.6 x 18 / median(0.443, 0.148)
    assert askedfor.visit_minutes(18, []) == 18           # no runs yet: as asked
    assert askedfor.visit_minutes(18, [{"minutes": 1.0, "elapsed": 60.0}]) == 54   # never more than 3x
    assert askedfor.visit_minutes(18, [{"minutes": 30.0, "elapsed": 30.0}]) == 18  # never less than asked
