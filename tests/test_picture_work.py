"""Frame copies are removed from the working folder however a stack ends; the stack stays."""
import os
import time

import pytest

import picture


def test_a_failed_stack_leaves_no_frame_copies(monkeypatch, tmp_path):
    def broken(band, groups, work, out, say):
        (work / band).mkdir()
        (work / band / "pp_g0_00001.fits").write_bytes(b"x" * 10)
        raise SystemExit("Siril failed")
    monkeypatch.setattr(picture, "_stack_band", broken)
    with pytest.raises(SystemExit):
        picture.stack_band("L", [], tmp_path, lambda s: None)
    assert not (tmp_path / "L").exists()


def test_old_leftovers_go_and_stacks_and_live_runs_stay(tmp_path):
    old, live = tmp_path / "M81-OSC-1", tmp_path / "M33-L-2"
    for run in (old, live):
        (run / ("OSC" if run is old else "L")).mkdir(parents=True)
    (old / "OSC" / "r_all_00001.fits").write_bytes(b"x" * 100)
    (old / "OSC_stack.fits").write_bytes(b"s")
    (live / "L" / "pp.fits").write_bytes(b"x")
    then = time.time() - 7 * 3600
    for f in (old / "OSC" / "r_all_00001.fits", old / "OSC"):
        os.utime(f, (then, then))
    assert picture.tidy_work(tmp_path, lambda s: None) == 100
    assert not (old / "OSC").exists() and (old / "OSC_stack.fits").exists() and (live / "L").exists()


def test_a_running_jobs_folder_is_left_alone(tmp_path):
    run = tmp_path / "M33-L-1"
    (run / "L").mkdir(parents=True)
    (run / "L" / "pp.fits").write_bytes(b"x")
    (run / "OWNER").write_text(f"{os.getpid()}\n")   # this test's own process: alive
    then = time.time() - 7 * 3600
    for f in (run / "L" / "pp.fits", run / "L"):
        os.utime(f, (then, then))
    assert picture.tidy_work(tmp_path, lambda s: None) == 0 and (run / "L").exists()


def test_a_picture_takes_the_accepted_frames_of_the_gain_asked_for(monkeypatch, tmp_path):
    """27 December 2026: frames the run had turned down for cloud were in every picture."""
    import json

    from astropy.io import fits
    monkeypatch.setattr(picture.config, "DATA", tmp_path)
    for session, gain in (("20261120-000000", 1500), ("20261226-000000", 800)):
        d = tmp_path / "frames" / "X" / session
        d.mkdir(parents=True)
        for n in (1, 2, 3):
            head = fits.Header({"FILTER": "Ha", "GAIN": gain, "EXPTIME": 120.0})
            fits.HDUList([fits.PrimaryHDU(), fits.ImageHDU(header=head)]).writeto(d / f"light-{n:04d}.fits")
        (d / "frames.jsonl").write_text("".join(json.dumps({"index": n, "accepted": n != 2}) + "\n" for n in (1, 2)))

    def names():
        return [p.parent.name[:8] + p.name[5:10] for lights in picture.frames_of("X", "Ha").values() for p in lights]
    assert sorted(names()) == ["20261120-0001", "20261120-0003", "20261226-0001", "20261226-0003"]
    monkeypatch.setattr(picture, "GAIN", 800)
    assert names() == ["20261226-0001", "20261226-0003"] and picture.stem_of("X", "SHO") == "X-SHO-g800"
