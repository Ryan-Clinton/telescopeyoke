"""The landmark search's mosaic is registered from the pictures (7 December
2026): four real looks round the ADT box, taken by the axes with the mount's
offsets a degree out, must all match and line the box up."""
from pathlib import Path

import numpy as np
import pytest

cv2 = pytest.importorskip("cv2")
import landmark  # noqa: E402

LOOKS = sorted((Path(__file__).parent / "data" / "stitch-adtbox").glob("*_q.npz"))


def test_every_look_matches():
    picture, pos, fit, alone = landmark.stitched(LOOKS, turn=96.0)
    assert len(LOOKS) == 4 and alone == []
    assert picture.width > 0


def test_a_look_with_nothing_shared_is_flagged_not_dropped(tmp_path):
    blank = tmp_path / "20990101-000000_9.00_9.00_q.npz"
    np.savez(blank, look=np.random.default_rng(1).random((456, 680)).astype(np.float16), bearing=-2.5, height=0.4,
             exposure=0.004)
    _, pos, _, alone = landmark.stitched(LOOKS + [blank])
    assert alone == [4] and 4 in pos


@pytest.mark.parametrize("bright", [100.0, 16000.0])
def test_the_mosaic_turn_is_the_cameras_not_the_brightness(monkeypatch, tmp_path, bright):
    """7 December 2026: the brightest pixel overwrote the turn passed to stitched()."""
    turns = []
    monkeypatch.setattr(landmark, "stitched", lambda files, path, turn=0.0: turns.append(turn))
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
