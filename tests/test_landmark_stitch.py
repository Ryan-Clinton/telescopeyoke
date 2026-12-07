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
