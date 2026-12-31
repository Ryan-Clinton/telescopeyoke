"""landmark.stitched, judged by where it puts things, not that it made a picture (7 December 2026)."""
from pathlib import Path

import numpy as np
import pytest

import landmark

DATA = Path(__file__).parent / "data" / "stitch-adtbox"
LOOKS = sorted(DATA.glob("*_q.npz"))


def scene(seed=1, bars=False):
    """A wide made-up scene: soft blobs (an out-of-focus wall), or with
    repeating window bars across it."""
    rng = np.random.default_rng(seed)
    import cv2
    big = cv2.GaussianBlur(rng.normal(0, 1, (900, 1400)).astype(np.float32), (0, 0), 6)
    big += cv2.GaussianBlur(rng.normal(0, 1, (900, 1400)).astype(np.float32), (0, 0), 1.5) * 0.3
    if bars:
        big[:, ::60] += 3
        big[::70, :] += 3
        big = cv2.GaussianBlur(big, (0, 0), 3)
    return (big - big.min()) / (big.max() - big.min()) * 4000 + 500


def cut(tmp_path, big, spots, h=228, w=340, deg=0.002):
    """Looks cut from the scene at known pixel places, each labelled with
    axis offsets as a search would record them (`deg` degrees a pixel)."""
    files = []
    for k, (x, y) in enumerate(spots):
        f = tmp_path / f"20261207-1500{k:02d}_q.npz"
        np.savez(f, look=big[y:y + h, x:x + w].astype(np.float16), bearing=x * deg, height=y * deg, exposure=0.004)
        files.append(f)
    return files


def placed_right(pos, spots, alone, tolerance=2.0):
    first = min(pos)
    for i, t in pos.items():
        want = np.subtract(spots[i], spots[first])
        got = t[:2, 2] - pos[first][:2, 2]
        assert np.hypot(*(got - want)) <= tolerance, (i, got, want)
    return True


def test_a_grid_taken_back_and_forth_lands_where_it_was_cut(tmp_path):
    spots = [(x, y) for y in (100, 250, 400) for x in ((60, 260, 460) if y != 250 else (460, 260, 60))]
    _, pos, worst, alone = landmark.stitched(cut(tmp_path, scene(), spots), turn=0.0)
    assert alone == [] and worst <= 4
    assert placed_right(pos, spots, alone)


def test_repeating_bars_are_placed_right_or_not_at_all(tmp_path):
    spots = [(x, y) for y in (100, 250) for x in (60, 230, 400, 570)]
    _, pos, _, alone = landmark.stitched(cut(tmp_path, scene(2, bars=True), spots), turn=0.0)
    assert placed_right(pos, spots, alone)
    assert len(pos) + len(alone) == len(spots)


def test_a_look_that_joins_nothing_is_shown_apart_not_blended(tmp_path):
    spots = [(60, 100), (260, 100), (460, 100)]
    files = cut(tmp_path, scene(), spots)
    blank = tmp_path / "20261207-150099_q.npz"
    np.savez(blank, look=np.full((228, 340), 900, np.float16), bearing=0.9, height=0.2, exposure=0.004)
    picture, pos, _, alone = landmark.stitched(files + [blank], turn=0.0)
    assert alone == [3] and 3 not in pos
    assert placed_right(pos, spots, alone)


def test_the_real_box_looks_join_and_agree():
    if len(LOOKS) < 4:
        pytest.skip("no saved looks")
    _, pos, worst, alone = landmark.stitched(LOOKS, turn=96.0)
    assert alone == [] and worst <= 4


def test_turned_upright_swaps_the_sides(tmp_path):
    spots = [(60, 100), (260, 100), (460, 100)]
    files = cut(tmp_path, scene(), spots)
    flat, *_ = landmark.stitched(files, turn=0.0)
    upright, *_ = landmark.stitched(files, turn=90.0)
    assert abs(flat.width - upright.height) <= 2 and abs(flat.height - upright.width) <= 2


@pytest.mark.parametrize("bright", [100.0, 16000.0])
def test_the_mosaic_turn_is_the_cameras_not_the_brightness(monkeypatch, tmp_path, bright):
    """7 December 2026: the brightest pixel overwrote the turn passed to stitched()."""
    turns = []
    monkeypatch.setattr(landmark, "steer_picture", lambda files, path, turn=0.0: (turns.append(turn), ("grid", 0))[1])
    monkeypatch.setattr(landmark, "look_turn", lambda b, h, lat: 95.0)
    monkeypatch.setattr(landmark, "LOOKS", tmp_path)
    monkeypatch.setattr(landmark, "SHEET", tmp_path / "sheet.jpg")
    monkeypatch.setattr(landmark, "keep_look", lambda *a: None)
    monkeypatch.setattr(landmark, "panorama", lambda *a, **k: None)
    monkeypatch.setattr(landmark.config, "load", lambda: {"site": {"latitude": 55.0}})

    class Scope:
        def seek(self, axis, to):
            pass

    class Cam:
        def frame(self, exposure):
            return np.full((64, 64), bright, np.float32), None
    import camera
    monkeypatch.setattr(camera, "luminance", lambda m: m)
    landmark.find(Scope(), {}, 0.0, 0.0, Cam(), radius=0.0, axes=(30.0, 150.0), level_at=(310.0, 4.8),
                  say=lambda line: None)
    assert turns == [95.0]


def test_a_new_siril_is_told_our_files_end_in_fits(tmp_path, monkeypatch):
    """Its own default is .fit: joining nights found nothing on a computer where Siril had just been installed (31 December 2026)."""
    import software
    import stitch
    monkeypatch.setattr(software, "siril", lambda: ["true"])
    stitch.siril(tmp_path, "join", ["close"])
    said = (tmp_path / "join.ssf").read_text().splitlines()
    assert said.index("setext fits") < said.index("close")
