"""The security camera's cloud map on a made-up sky, and the camera always put back."""
import subprocess
import time

import numpy as np
import pytest

import config
import readiness
import reolink
import skycam
import skywatch
from broadcast import scopecam


@pytest.fixture(autouse=True)
def no_real_call(monkeypatch):
    """A clear look in a test never flashes the person's lights nor rings their phone."""
    import alert
    monkeypatch.setattr(alert, "cleared", lambda *a, **k: None)


@pytest.fixture(autouse=True)
def answers_apart(monkeypatch, tmp_path):
    monkeypatch.setattr(skycam, "ANSWERS", tmp_path / "answers.jsonl")
    monkeypatch.setattr(skycam, "PLAIN_LOOK", tmp_path / "plain.json")

SITE = {"latitude": 51.4779, "longitude": -0.0015}
SIZE = [1280, 960]
T = 1797790000.0        # 20 December 2026, 18:06 UT
Q = [-0.338, -1.130, 2.366, 884.0, -0.09, 4.0, -40.0]
CAL = {"size": SIZE, "q": Q, "level": 17.0, "sky": [[0, 0], [1280, 0], [1280, 960], [0, 960]]}


def made_up(hidden, q=Q):
    """Bumps of the sky at T seen by a camera pointing at q, the stars `hidden(x)` says so left out."""
    _, ra, dec, mag = skycam.stars()
    v = skycam.directions(ra, dec, T, SITE)
    alt, _ = skycam.altaz(v)
    xy = skycam.project(v, np.array(q), SIZE)
    image = np.random.default_rng(1).normal(0, 1, SIZE[::-1]).astype(np.float32)
    for (x, y), m, a in zip(xy, mag, alt):
        if a > 5 and 5 < x < SIZE[0] - 5 and 5 < y < SIZE[1] - 5 and not hidden(x):
            image[round(y), round(x)] += skycam.clear_signal(m, a, CAL["level"])
    return image


def test_places_go_there_and_back():
    xy = np.array([[10.0, 20.0], [640.0, 480.0], [1200.0, 900.0]])
    assert np.allclose(skycam.project(skycam.unproject(xy, np.array(Q), SIZE), np.array(Q), SIZE), xy, atol=0.05)


def test_patchy_cloud_is_put_where_it_is_by_a_camera_come_back_a_little_turned():
    off = [Q[0] + 0.006, Q[1] - 0.008, Q[2] + 0.005, *Q[3:]]
    look = skycam.judge(made_up(lambda x: x > 640, off), T, CAL, SITE)
    assert look["placed_by"] == "stars" and skycam.state(look) == "patchy"
    left, right = ([s["seen"] for s in look["stars"] if (s["x"] < 620) == side and abs(s["x"] - 640) > 20]
                   for side in (True, False))
    assert np.mean([s is True for s in left]) > 0.9 and np.mean([s is False for s in right]) > 0.8
    star = next(s for s in look["stars"] if s["x"] > 800)
    assert skycam.toward(look, star["alt"], star["az"]).startswith(("cloud", "unknown"))


def test_overcast_is_cloud_only_when_the_camera_is_known_to_be_on_the_sky():
    nothing = made_up(lambda x: True)
    assert skycam.state(skycam.judge(nothing, T, CAL, SITE)) == "unknown"
    assert skycam.state(skycam.judge(nothing, T, CAL, SITE, Q)) == "cloud"


def test_clearing_is_the_same_stars_coming_out():
    before = skycam.judge(made_up(lambda x: x > 640), T, CAL, SITE)
    after = skycam.judge(made_up(lambda x: False), T, CAL, SITE)
    assert skycam.state(after) == "clear"
    assert skycam.trend(after, before)[0] == "clearing" and skycam.trend(before, after)[0] == "clouding over"


class Pretend:
    went = []

    def __enter__(self):
        return self

    def __exit__(self, *_):
        pass

    def presets(self):
        return [{"id": 4, "name": "telescope"}, {"id": 5, "name": "sky"}]

    def lights(self):
        return {"spotlight": False, "ir": "Off"}

    def preset_goto(self, number):
        self.went.append(number)


@pytest.fixture
def cam(monkeypatch, tmp_path):
    monkeypatch.setattr(Pretend, "went", [])
    monkeypatch.setattr(reolink, "Camera", Pretend)
    monkeypatch.setattr(skycam, "LOCK", tmp_path / "lock")
    monkeypatch.setattr(readiness, "check_streams", lambda ok: {"state": "ok"})
    monkeypatch.setattr(scopecam, "settings", lambda: None)
    monkeypatch.setattr(time, "sleep", lambda s: None)
    return Pretend


def test_back_on_the_telescope_when_stopped_and_one_watch_at_a_time(cam):
    with pytest.raises(SystemExit, match="143"):
        with skycam.OnTheSky():
            with pytest.raises(SystemExit, match="already"):
                skycam.OnTheSky().__enter__()
            skycam._stopped(15, None)
    assert cam.went == [5, 4]


def test_left_alone_only_when_the_stream_really_shows_it(cam, monkeypatch):
    monkeypatch.setattr(scopecam, "settings", lambda: {"crop": (0, 0, 1, 1)})
    with pytest.raises(SystemExit, match="stream"):
        skycam.OnTheSky().__enter__()
    assert cam.went == []


def test_the_star_watch_starts_it_and_stops_it(monkeypatch):
    done = []

    class Child:
        def __init__(self, command):
            done.append(command[-1])

        def terminate(self):
            done.append("stop")

        def wait(self, timeout):
            done.append("waited")
    monkeypatch.setattr(subprocess, "Popen", Child)
    monkeypatch.setattr(skycam, "calibration", lambda: None)
    with skywatch.SkyCamera():
        pass
    assert done == []
    monkeypatch.setattr(skycam, "calibration", lambda: CAL)
    with skywatch.SkyCamera():
        pass
    assert done == ["watch", "stop", "waited"]


def test_everything_is_kept_in_the_data_folder():
    assert all(config.DATA in p.parents for p in (skycam.RECORD, skycam.LAST, skycam.CALIBRATION, skycam.NEWEST))


def test_a_share_near_a_boundary_keeps_its_word():
    look = {"stars": [{"seen": True}] * 76 + [{"seen": False}] * 24, "placed_by": "stars"}
    assert skycam.state(look) == "patchy"
    assert skycam.settled(look, "clear") == "clear" and skycam.settled(look, "cloud") == "patchy"


def test_a_failed_sweep_still_puts_the_camera_back(monkeypatch, tmp_path):
    # 21 December 2026: the camera was left on the ground after the skyline sweep.
    import types
    import pytest
    import skysweep
    import skycam
    monkeypatch.setattr(skycam, "MOVED", tmp_path / "skycam-moved")
    monkeypatch.setattr(skysweep, "SWEEPS", tmp_path)
    back = []
    monkeypatch.setattr(skysweep, "put_back", lambda: back.append(1))
    monkeypatch.setattr(skysweep, "sweep", lambda *a: (_ for _ in ()).throw(RuntimeError("stopped")))
    args = types.SimpleNamespace(add=None, dry_run=False, in_place=False, resume=None)
    with pytest.raises(RuntimeError):
        skysweep.run(args)
    assert back == [1] and skycam.MOVED.exists()


def test_with_no_map_stars_are_counted_until_a_clear_look_finds_it(cam, monkeypatch):
    monkeypatch.setattr(skycam, "calibrate_sun", lambda: -30)
    counts, said = iter([0, 6, 15, 20]), []
    monkeypatch.setattr(skycam, "capture", lambda: [(np.zeros((40, 60), np.uint8), 0.0)])
    monkeypatch.setattr(skycam, "drifting", lambda *a: [0] * next(counts))
    tries = iter([SystemExit("no pointing fits"), {"q": 1}])

    def calibrate(*_):
        got = next(tries)
        if isinstance(got, SystemExit):
            raise got
        return got
    monkeypatch.setattr(skycam, "calibrate", calibrate)
    assert skycam.watch_plain([[0, 0], [59, 0], [59, 39]], {}, 5, say=said.append) == {"q": 1}
    assert [w for w in ("cloud", "patchy", "clear") if any(f": {w}," in s for s in said)] == ["cloud", "patchy", "clear"]
    assert cam.went == [5, 4]           # back on the telescope at the end


def test_a_look_with_no_map_reaches_a_briefing_until_it_is_old(monkeypatch, tmp_path):
    monkeypatch.setattr(skycam, "RECORD", tmp_path / "none.jsonl")
    monkeypatch.setattr(skycam, "PLAIN_LOOK", tmp_path / "plain.json")
    assert skycam.newest_lines() == []
    skycam.records.write(skycam.PLAIN_LOOK, {"t": time.time(), "words": "security camera 21:49: cloud, 2 stars"})
    assert skycam.newest_lines() == ["security camera 21:49: cloud, 2 stars"]
    assert skycam.newest_lines(time.time() + skycam.STALE_S + 1) == []


def test_a_watch_asked_for_with_the_kit_in_is_left_by_the_night_end(monkeypatch):
    # 28 December 2026: the night-end guard stopped it eight seconds after it began.
    import host
    import schedule
    stopped = []
    monkeypatch.setattr(schedule, "stop_guiding", lambda **k: "not running")
    monkeypatch.setattr(schedule, "alive", lambda pid: False)
    monkeypatch.setattr(host, "interrupt", stopped.append)
    monkeypatch.setattr(host, "ours", lambda: [(11, ["python3", "scripts/skycam.py", "watch", "--stay"]),
                                               (12, ["python3", "scripts/skycam.py", "watch"])])
    schedule.tidy(say=lambda x: None, indoors=True)
    assert stopped == [12]


def test_each_change_of_sky_is_one_event_and_a_gap_or_another_view_is_none():
    def says(t, now, framing="west"):
        return skycam.answer(t, now, "count", framing, now)["event"]
    sky = ["cloud", "cloud", "patchy", "clear", "clear", "patchy", "cloud", "unknown", "patchy", "clear"]
    assert [says(1000 + 300 * i, s) for i, s in enumerate(sky)] == [
        None, None, "clearing", "clear", None, "clouding over", "obscured", "unknown", None, "clear"]
    assert says(3800, "cloud", "sky") is None           # another view, not a change of sky
    assert says(3800 + 7200, "clear", "sky") is None    # two hours unseen
    assert skycam.newest(3800 + 7200 + 60)["state"] == "clear"
    assert skycam.newest(3800 + 7200 + 901) is None     # three looks missed


@pytest.mark.parametrize("method, satellite, cloud", [
    ("map", "clear", True), ("count", "clear", False), ("count", None, True), ("count", "cloud", True)])
def test_a_star_count_explains_a_failed_step_only_where_the_satellite_is_not_clear(monkeypatch, tmp_path, method, satellite, cloud):
    import clouds
    import schedule
    monkeypatch.setattr(skycam, "PLAIN_LOOK", tmp_path / "plain.json")
    monkeypatch.setattr(clouds, "evidence", lambda *a, **k: {"satellite": satellite})
    skycam.answer(time.time(), "cloud", method, "west", "cloud")
    assert bool(schedule.lost_to_cloud()) is cloud


def test_a_watch_from_before_answers_were_kept_is_still_heard(monkeypatch, tmp_path):
    import schedule
    monkeypatch.setattr(skycam, "PLAIN_LOOK", tmp_path / "plain.json")
    skycam.records.write(skycam.PLAIN_LOOK, {"t": time.time(), "words": "cloud, 0 stars", "sky": "cloud", "stars": 0, "framing": "west"})
    assert schedule._camera_sky() == ("cloud", False)
