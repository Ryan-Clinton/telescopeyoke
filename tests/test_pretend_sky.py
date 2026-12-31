"""The pretend camera's sky: real places the right way round, calibration frames that correct it, and no network needed."""
import io
import json

import numpy as np
from PIL import Image

import picture
import simulator
from planning import pretendsky


def test_east_is_left_and_north_the_last_rows():
    stars = np.array([[150.0, 69.0, 10.0, 0.82], [150.2, 69.0, 10.0, 0.82], [150.0, 69.1, 10.0, 0.82]])
    centre, east, north = pretendsky.placed(stars, 150.0, 69.0, 1300, 1500)
    assert np.allclose(centre[:2], (750, 650)) and np.allclose(centre[2:], pretendsky.ZERO)
    assert east[0] < 750 and north[1] > 650
    assert abs(north[1] - 650 - 360 / pretendsky.SCALE) < 1


def test_with_no_network_the_stars_are_made_up():
    said = []

    def broken(*a, **k):
        raise OSError("no network")
    assert pretendsky.fetch("M99", 1.0, 2.0, say=said.append, gaia=broken) is False
    assert pretendsky.load("M99") is None and "made-up stars" in said[-1]


def test_a_field_is_kept_with_its_credit(monkeypatch):
    picture_file = io.BytesIO()
    Image.fromarray(np.full((1300, 1500, 3), 20, np.uint8)).save(picture_file, "JPEG")
    reply = type("Reply", (), {"content": picture_file.getvalue(), "raise_for_status": lambda self: None})()
    stars = np.array([[10.1, 20.1, 9.0, 0.5], [10.0, 20.0, 14.0, 0.9]])     # the second is the galaxy's own middle
    assert pretendsky.fetch("M98", 10.0, 20.0, say=lambda s: None, get=lambda *a, **k: reply, gaia=lambda *a: stars)
    assert len(pretendsky.load("M98")["stars"]) == 1
    monkeypatch.setattr(pretendsky, "without_stars", lambda picture, *_: picture)         # tried above, and slow
    assert pretendsky.fetch("TOI-1", 10.0, 20.0, say=lambda s: None, get=lambda *a, **k: reply, gaia=lambda *a: stars, kind="transient")
    assert len(pretendsky.load("TOI-1")["stars"]) == 2         # a star pointed at is there to be measured
    assert "DSS2" in json.loads(pretendsky.kept("M98").with_suffix(".json").read_text())["from"]


def test_the_cap_leaves_only_the_sensor_and_a_flat_shows_the_corners():
    cam = simulator.SimulatedCamera(wait=False)
    sky = dict(simulator.SKY, target="demo")
    dark = cam.exposed(dict(sky, cap=True), [0, 0], 2.0, 1)
    flat = cam.exposed(dict(sky, panel=True), [0, 0], 0.25, 2)
    assert abs(np.median(dark) - simulator.BLACK) < 1 and dark.max() > 100
    assert 0.7 < np.median(flat[:60, :60]) / np.median(flat[1070:1130, 1270:1330]) < 0.85


def test_a_frame_judged_after_the_run_counts_as_it_was_judged(tmp_path):
    rows = [{"index": 1, "accepted": True}, {"index": 2, "accepted": False, "deferred": True},
            {"index": 3, "accepted": False, "deferred": True}, {"index": 4, "accepted": False}]
    (tmp_path / "frames.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    (tmp_path / "restack.json").write_text(json.dumps({"kept": ["light-0001.fits", "light-0002.fits"]}))
    assert picture.turned_down(tmp_path) == {"light-0003.fits", "light-0004.fits"}


def test_a_catalogue_that_is_down_leaves_the_made_up_stars(tmp_path, monkeypatch):
    """depth.gaia refuses, and a refusal is no Exception: it stopped the pretend night's setup (31 December 2026)."""
    import config
    import interface
    from planning import pretendsky

    def down(*_):
        raise interface.Refusal("REMOTE_FAILED", "no catalogue answers")
    monkeypatch.setattr(config, "DATA", tmp_path)
    said = []
    assert pretendsky.fetch("M52", 351.2, 61.6, say=said.append, gaia=down) is False and "made-up stars" in said[-1]


def test_a_real_night_is_played_back_in_order_and_cloud_uses_no_frame(tmp_path):
    import stacking
    for n in (1, 2):
        stacking.save_light(tmp_path / "night", n, np.full((64, 64), 48 + 100 * n, np.uint16), {"EXPTIME": 16.0, "GAIN": 1500})
    assert simulator.main(["sky", "--replay", "M31", str(tmp_path / "night")]) in (0, 2)     # refused outside the demo
    simulator.set_sky(target="M31", replay={"M31": str(tmp_path / "night")}, replayed={}, cloud=False)
    look = simulator.SimulatedCamera(wait=False)
    assert np.median(look.frame(16)[0]) == 148
    simulator.set_sky(cloud=True)
    assert abs(np.median(look.frame(16)[0]) - (48 + 0.25 * 200 + 60)) < 3
    simulator.set_sky(cloud=False)
    assert np.median(look.frame(16)[0]) == 248
    assert look.frame(2)[0].shape == (2 * simulator.SHAPE[0], 2 * simulator.SHAPE[1])        # a short one is the pretend sky's
    simulator.set_sky(replay={}, replayed={}, target="demo")


def test_a_stack_with_its_edges_cut_is_placed_by_the_stars_it_was_drawn_from(tmp_path, monkeypatch):
    """With no plate solver: it was taken to be centred where it was aimed, 17 pixels out, and nothing in it matched the catalogue."""
    import config
    import records
    monkeypatch.setattr(config, "DATA", tmp_path)
    rng = np.random.default_rng(3)
    catalogue = np.column_stack([10 + rng.uniform(-0.2, 0.2, 90), 20 + rng.uniform(-0.18, 0.18, 90), rng.uniform(9, 12, 90), np.full(90, 0.8)])
    stars = pretendsky.placed(catalogue, 10.0, 20.0, 1300, 1500)
    path = pretendsky.kept("M97")
    path.parent.mkdir(parents=True)
    np.savez_compressed(path, stars=stars[np.argsort(catalogue[:, 2])].astype(np.float32), glow=np.zeros((3, 1300, 1500), np.float32))
    records.write(path.with_suffix(".json"), {"name": "M97", "ra": 10.0, "dec": 20.0, "stars": 90, "from": "test"})
    m = pretendsky.MARGIN
    frame = simulator.spots(stars[:, :2] - m, stars[:, 2:], 2.0).mean(axis=0) + rng.normal(100, 1, simulator.SHAPE).astype(np.float32)
    ra, dec = pretendsky.where(frame, 10.0, 20.0)
    assert abs(ra - 10) * 3600 < 1 and abs(dec - 20) * 3600 < 1
    ra, dec = pretendsky.where(frame[17:, 29:], 10.0, 20.0)         # its middle is half that further along: north, and west
    assert abs((dec - 20) * 3600 / pretendsky.SCALE - 8.5) < 0.6
    assert abs((ra - 10) * 3600 * np.cos(np.radians(20)) / pretendsky.SCALE + 14.5) < 0.6
    assert pretendsky.where(frame, 50.0, 20.0) is None
