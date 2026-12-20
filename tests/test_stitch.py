"""stitch.py's choice of sessions and its crop; the joining is Siril's."""
import numpy as np
from astropy.io import fits

import config
import stitch


def test_largest_shared_rectangle():
    a, b = np.zeros((80, 160), bool), np.ones((80, 160), bool)
    a[16:64, 24:120] = a[40:80, :40] = True
    assert stitch.box([a, b]) == (16, 24, 48, 96)
    b[:, 80:] = False
    assert stitch.box([a, b]) == (16, 24, 48, 56)


def test_sessions_used_and_left_out(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATA", tmp_path)

    def session(stamp, **cards):
        folder = tmp_path / "frames" / "M33" / stamp
        folder.mkdir(parents=True)
        fits.writeto(folder / "final.fits", np.zeros((3, 4, 4), np.float32), fits.Header(cards))
        return folder

    session("20261102-000000", EXPTIME=704.0, NFRAMES=44)
    session("20261104-000000", EXPTIME=2208.0, NFRAMES=138)
    session("20261105-000000", EXPTIME=2016.0, FILTER="L", TY_CALIB=False)
    session("20261106-000000", EXPTIME=3720.0, FILTER="L", TY_CALIB=True)
    session("20261107-000000", EXPTIME=32.0)
    session("20261108-000000", EXPTIME=900.0, FILTER="R", TY_CALIB=True)
    (session("20261110-000000", EXPTIME=1440.0) / "restack.json").write_text('{"summary": {"median_residual_px": 7.1}}')
    (session("20261109-000000", EXPTIME=900.0) / "not-for-pictures").write_text("moisture patch")
    used, left = stitch.choose("M33", say=lambda _: None)
    assert [(u["session"], u["band"], u["frames"]) for u in used] == [
        ("M33/20261102-000000", "OSC", 44), ("M33/20261104-000000", "OSC", 138)]
    why = {item["session"][4:12]: item["why"] for item in left}
    assert set(why) == {"20261105", "20261106", "20261107", "20261108", "20261109", "20261110"}
    assert why["20261106"] == "the only L session" and why["20261109"] == "moisture patch"
