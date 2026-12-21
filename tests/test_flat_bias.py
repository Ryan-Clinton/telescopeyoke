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
