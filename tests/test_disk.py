"""The hourly mover takes a stacked session after 12 hours and one never stacked after three days."""
import os
import time

from planning import disk


def test_unstacked_sessions_wait_longer_but_are_moved(tmp_path):
    now = 1e9
    for name, days, stacked in (("a", 1, True), ("b", 1, False), ("c", 4, False)):
        s = tmp_path / "frames" / "M31" / name
        s.mkdir(parents=True)
        for f in ["light-1.fits"] + ["final.fits"] * stacked:
            (s / f).write_text("x")
            os.utime(s / f, (now - days * 86400,) * 2)
    assert {s.name for s in disk.finished_frames(tmp_path, now, stacked=True)} == {"a", "c"}


def test_single_frames_are_moved_after_a_week_and_still_open(tmp_path):
    data, store = tmp_path / "data", tmp_path / "store"
    f = data / "frames" / "20261003-162724.fits"
    f.parent.mkdir(parents=True)
    store.mkdir()
    f.write_bytes(b"frame")
    assert disk.tidy(store, data, say=lambda x: None) == 0
    assert disk.tidy(store, data, say=lambda x: None, now=time.time() + 8 * 86400) == 5
    assert f.is_symlink() and f.read_bytes() == b"frame"
