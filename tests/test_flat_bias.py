"""A flat with no flat-dark of its own exposure takes the shortest kept dark at its gain, offset and
temperature as its bias (21 December 2026: this sensor's darks of 16 to 180 s at 0 °C read the same)."""
import numpy as np
from astropy.io import fits

import stacking


def test_a_short_flat_takes_a_short_dark_at_its_settings(tmp_path):
    cards = {"EXPTIME": 4.0, "GAIN": 800, "OFFSET": 50, "XBINNING": 1, "READSPD": 3, "SET-TEMP": 0.0}
    for exp, level in ((60.0, 60.0), (4.0, 49.0)):
        h = fits.Header({**cards, "EXPTIME": exp})
        fits.writeto(tmp_path / f"{stacking.dark_stem(dict(h))}-v1.fits", np.full((4, 4), level, np.float32), h)
    other = fits.Header({**cards, "GAIN": 400})
    fits.writeto(tmp_path / f"{stacking.dark_stem(dict(other))}-v1.fits", np.zeros((4, 4), np.float32), other)
    c = stacking.MatchedCalibration.__new__(stacking.MatchedCalibration)
    c.masters, c.shape = {}, None
    got = c._offset_dark(tmp_path, {**cards, "EXPTIME": 2.1})
    assert got is not None and got[0, 0] == 49.0 and c.masters["flat-dark"].startswith("dark-4s-g800")
    assert c._offset_dark(tmp_path, {**cards, "EXPTIME": 2.1, "SET-TEMP": -5.0}) is None   # another temperature


def test_looking_up_what_is_kept_reads_no_pictures(tmp_path, monkeypatch):
    """What a run would lack is asked for every exposure by a chat's first briefing: the same answer from the headers alone."""
    import pytest
    light = {"INSTRUME": "183m", "TELESCOP": "main", "EXPTIME": 30.0, "GAIN": 800, "OFFSET": 50, "XBINNING": 1, "READSPD": 3, "SET-TEMP": 0.0,
             "FILTER": "L", "NAXIS1": 4, "NAXIS2": 4}
    flat = {**light, "EXPTIME": 2.1}
    for head, stem, level in ((light, stacking.dark_stem(light), 50.0), (light, stacking.dark_stem({**light, "EXPTIME": 4.0}), 49.0),
                              (flat, stacking.flat_stem(light), 900.0), (light, "badpixels", 0.0)):
        cards = {k: v for k, v in head.items() if not k.startswith("NAXIS")}
        if stem == stacking.dark_stem({**light, "EXPTIME": 4.0}):
            cards["EXPTIME"] = 4.0
        fits.writeto(tmp_path / f"{stem}-v1.fits", np.full((4, 4), level, np.float32), fits.Header(cards))
    monkeypatch.setattr(stacking, "library", lambda camera: tmp_path)
    for asked in (light, {**light, "EXPTIME": 60.0}, {**light, "FILTER": "Ha"}, {**light, "NAXIS1": 8}):
        whole = stacking.MatchedCalibration(asked["EXPTIME"], 800, header=asked)
        looked = stacking.MatchedCalibration(asked["EXPTIME"], 800, header=asked, pixels=False)
        assert (looked.missing, looked.masters, looked.needs, looked.flat_other_gain) == (whole.missing, whole.masters, whole.needs, whole.flat_other_gain)
    assert not stacking.MatchedCalibration(30.0, 800, header=light).missing
    with pytest.raises(ValueError, match="only looked up"):
        stacking.MatchedCalibration(30.0, 800, header=light, pixels=False).apply(np.zeros((4, 4)))
