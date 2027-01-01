"""The hourly mover takes a stacked session after 12 hours and one never stacked after three days."""
import os
import time

import storage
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



def lay(data, *names, size=None):
    for name in names:
        (data / name).parent.mkdir(parents=True, exist_ok=True)
        (data / name).write_bytes(b"x" * int(size or disk.BULKY))


def test_every_large_file_is_moved_but_what_is_named_as_staying(tmp_path, monkeypatch):
    data, store = tmp_path / "data", tmp_path / "store"
    store.mkdir()
    monkeypatch.setattr(disk, "free", lambda *a: 1e12)
    goes = {"gearcam/a/film.mkv", "frames/M31/2026/final.fits", "a-new-folder/a-new-kind.xyz"}
    lay(data, *goes, "cache/weather-venv/lib.npy", "cache/state.json", "cache/user.sqlite", "calibration/dark.fits",
        "cache/.var/app.bin", "loose.fits")
    lay(data, "cache/small.fits", size=5)
    later = time.time() + 4 * 86400
    quiet = {"say": lambda x: None}
    assert disk.tidy(store, data, stacked=True, **quiet) == 0                  # just written
    assert disk.tidy(store, data, now=later, **quiet) == 0                     # a night's step leaves them
    assert disk.tidy(store, data, now=later, stacked=True, **quiet) == 3 * disk.BULKY
    assert {p.relative_to(data).as_posix() for p in data.rglob("*") if p.is_symlink()} == goes
    assert len((data / "gearcam/a/film.mkv").read_bytes()) == disk.BULKY


def test_short_of_room_it_takes_newer_files_too_but_never_one_just_written(tmp_path, monkeypatch):
    data, store = tmp_path / "data", tmp_path / "store"
    store.mkdir()
    lay(data, "web/a.fits")
    monkeypatch.setattr(disk, "free", lambda *a: 1e9)
    quiet = {"say": lambda x: None, "stacked": True}
    assert disk.tidy(store, data, now=time.time() + 3600, **quiet) == 0
    assert disk.tidy(store, data, now=time.time() + 3 * 3600, **quiet) == disk.BULKY


def test_the_night_is_judged_by_room_and_copies_not_by_jobs_having_run(tmp_path, monkeypatch):
    good = {"now": 1e6, "room": 1e12, "store": tmp_path, "backed": {"ok": 1e6 - 3600}, "had": {"ran": 1e6 - 3600}}
    storage.STORE_LEAST, keep = 0, storage.STORE_LEAST
    try:
        assert storage.ready(**good) == []
        assert storage.ready(**{**good, "room": 40e9})[0][0] is False
        assert storage.ready(**{**good, "room": 10e9})[0][0] is True
        assert storage.ready(**{**good, "store": tmp_path / "gone"})
        monkeypatch.setattr(storage, "archive", lambda: None)
        assert storage.ready(**{**good, "store": None, "backed": {}, "had": {}}) == []       # no disk and no second computer set up
        assert storage.ready(**{**good, "backed": {"ok": 1e6 - 40 * 3600}})
        assert storage.ready(**{**good, "backed": {"ok": 1e6 - 3600, "problem": "desktop did not answer."}})
        assert storage.ready(**{**good, "had": {"ran": 1e6 - 30 * 3600}})
    finally:
        storage.STORE_LEAST = keep


def test_the_phone_is_told_once_before_sunset_or_at_once_when_nearly_full():
    sent = []
    send = lambda text: sent.append(text) or 1
    late, full = [(False, "the copy is late")], [(True, "10 GB free")]
    assert storage.tell(late, 1e6, 1e6 + 6 * 3600, {}, send) == 0 and not sent      # still hours to put it right
    assert storage.tell(late, 1e6, 1e6 + 3600, {}, send) == 1e6 and len(sent) == 1
    storage.tell(late, 1e6 + 3600, 1e6 + 3700, {"said": 1e6}, send)
    storage.tell([], 1e6, 1e6 + 3600, {}, send)
    assert len(sent) == 1
    storage.tell(full, 1e6, 1e6 + 9 * 3600, {}, send)
    assert len(sent) == 2


def test_the_last_night_is_the_newest_with_a_session(tmp_path):
    from datetime import date

    import outcome
    for name in ("20261229-210000", "20261231-044448", "20270101-210000"):
        (tmp_path / "frames" / "M81" / name).mkdir(parents=True)
        (tmp_path / "frames" / "M81" / name / "session.json").write_text("{}")
    assert outcome.last_evening(date(2026, 12, 31), tmp_path) == date(2026, 12, 30)
    assert outcome.last_evening(date(2026, 12, 1), tmp_path) is None


def test_a_run_taken_warm_is_not_said_to_be_waiting_for_its_stack(tmp_path):
    import numpy as np
    import outcome
    from astropy.io import fits
    run = {"session": str(tmp_path), "stacked": None}
    assert not outcome.unstackable(run)                     # no frames kept here: nothing to say
    for n, sensor in enumerate((3.2, 2.5), 1):
        fits.HDUList([fits.PrimaryHDU(), fits.ImageHDU(np.zeros((2, 2)), fits.Header({"CCD-TEMP": sensor, "SET-TEMP": -5.0}))]).writeto(tmp_path / f"light-{n:04d}.fits")
    assert outcome.unstackable(run) and not outcome.unstackable({**run, "stacked": 2})
    fits.HDUList([fits.PrimaryHDU(), fits.ImageHDU(np.zeros((2, 2)), fits.Header({"CCD-TEMP": -5.1, "SET-TEMP": -5.0}))]).writeto(tmp_path / "light-0003.fits")
    assert not outcome.unstackable(run)
