"""The skyline files other programs load (skylineexport.py)."""
import zipfile

import numpy as np

import skylineexport
from tylib.skyline import in_the_way

H = {"min_altitude": 20, "margin": 2, "blocked": [{"from": 350, "to": 10, "altitude": 50}]}
SKYLINE = [{"az": 5.5, "alt": 10.0}, {"az": 100.2, "alt": 30.0}, {"az": 100.5, "alt": 55.0},   # a pole
           {"az": 100.8, "alt": 30.0}, {"az": 200.0, "alt": 12.0, "open": True},
           {"az": 250.0, "alt": 40.0, "extra": 15}, {"az": 300.0, "alt": 90.0, "least": True}]


def table(text):
    pairs = [line.split(" ") for line in text.splitlines() if not line.startswith("#")]
    assert all(len(p) == 2 for p in pairs)
    return [int(p[0]) for p in pairs], [float(p[1]) for p in pairs]


def test_files(tmp_path):
    out = skylineexport.export(tmp_path, {"skyline": SKYLINE, "saved": 0, "source": "telescope"}, H)
    az, limits = table((tmp_path / "skyline-limits.hrz").read_text())
    assert az == list(range(361)) and limits[0] == limits[360]
    # Never under the planner's own limit, between the whole degrees too.
    settings = dict(H, skyline=SKYLINE)
    for a in np.arange(0, 360, 0.1):
        assert np.interp(a, az, limits) >= max(in_the_way(settings, a), 20) - 1e-6
    _, measured = table((tmp_path / "skyline-measured.hrz").read_text())
    assert max(measured[100:102]) == 55.0        # the pole, between two whole degrees
    assert measured[250] < 42                    # no doubt added
    assert out["tops_not_seen"] == 1
    with zipfile.ZipFile(tmp_path / "skyline-stellarium.zip") as z:
        ini, points = sorted(z.namelist(), reverse=True)
        assert ini.endswith("/landscape.ini") and "[location]" not in z.read(ini).decode()
        az, alt = table(z.read(points).decode())
        assert az == list(range(360)) and max(alt) == 89.0
