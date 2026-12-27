"""The skyline files other programs load (skylineexport.py)."""
import json
import sqlite3
import zipfile

import numpy as np

import config
import ekos
import horizon
import skylineexport
from tylib.skyline import in_the_way

H = {"min_altitude": 20, "margin": 2, "blocked": [{"from": 350, "to": 10, "altitude": 50}]}
SKYLINE = [{"az": 5.5, "alt": 10.0}, {"az": 100.2, "alt": 30.0}, {"az": 100.5, "alt": 55.0},   # a pole
           {"az": 100.8, "alt": 30.0}, {"az": 200.0, "alt": 12.0, "open": True},
           {"az": 250.0, "alt": 40.0, "extra": 15}, {"az": 300.0, "alt": 90.0, "least": True}]

SURVEYS = [("TelescopeYoke skyline: back", SKYLINE, H, False), ("TelescopeYoke skyline: front", SKYLINE, H, True)]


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


def test_bearings_nobody_looked_at_are_said(tmp_path):
    """A panorama from 20 to 240 degrees, as panorama.round_the_compass keeps it."""
    skyline = [{"az": 19.9, "alt": 0.0, "open": True, "unseen": True}, {"az": 21.0, "alt": 30.0},
               {"az": 239.0, "alt": 30.0}, {"az": 240.1, "alt": 0.0, "open": True, "unseen": True}]
    out = skylineexport.export(tmp_path, {"skyline": skyline, "saved": 0, "source": "panorama"}, H)
    assert out["degrees_not_surveyed"] == 139        # 241 to 359, and 0 to 19
    for name in ("limits", "measured"):
        assert "NOT SURVEYED: 139" in (tmp_path / f"skyline-{name}.hrz").read_text()


def test_the_kstars_file_is_named_and_short(tmp_path):
    skylineexport.export(tmp_path, {"skyline": SKYLINE, "saved": 0, "source": "telescope"}, H)
    lines = [line for line in (tmp_path / "skyline-kstars.txt").read_text().splitlines() if not line.startswith("#")]
    assert lines[0] == f"Horizon {skylineexport.REGION}" and len(lines) == 182 and all(len(line.split(" ")) == 2 for line in lines[1:])


def test_a_new_survey_goes_into_kstars_once_one_is_there(tmp_path, monkeypatch):
    book, is_open = tmp_path / "userdb.sqlite", [False]
    monkeypatch.setattr(ekos, "USERDB", book)
    monkeypatch.setattr(ekos, "running", lambda: is_open[0])
    monkeypatch.setattr(horizon, "RESULTS", tmp_path / "horizon.json")
    monkeypatch.setattr(skylineexport, "surveys", lambda: [(SURVEYS[1][0], kept[-1], H, True)])
    db = kstars_book(book)

    def ours():
        row = db.execute("select name from horizons where label=?", (SURVEYS[1][0],)).fetchone()
        return row and db.execute(f"select max(Alt) from {row[0]} where Az between 199 and 201").fetchone()[0]
    kept = [SKYLINE]
    horizon.keep(SKYLINE, "telescope")
    assert ours() is None                       # never asked for: KStars is left alone
    skylineexport.into_kstars(book, SURVEYS)
    before = ours()
    kept.append([dict(p, alt=70.0) for p in SKYLINE])
    is_open[0] = True
    horizon.keep(kept[-1], "telescope")
    assert ours() == before
    is_open[0] = False
    horizon.keep(kept[-1], "telescope")
    assert ours() >= 70


def kstars_book(book):
    db = sqlite3.connect(book)
    db.execute("create table horizons (id integer primary key autoincrement, name text not null, label text not null, enabled integer not null)")
    db.execute("insert into horizons (name, label, enabled) values ('horizon_1', 'my shed', 1)")
    db.execute("create table horizon_1 (Az real, Alt real)")
    db.commit()
    return db


def test_into_kstars_replaces_only_ours(tmp_path):
    book = tmp_path / "userdb.sqlite"
    db = kstars_book(book)
    for _ in range(2):
        skylineexport.into_kstars(book, SURVEYS)
    assert db.execute("select name, label, enabled from horizons").fetchall() == [
        ("horizon_1", "my shed", 1), ("horizon_2", SURVEYS[0][0], 0), ("horizon_3", SURVEYS[1][0], 1)]
    points = db.execute("select Az, Alt from horizon_2").fetchall()
    assert len(points) <= 256 and points[-1] == (360.0, points[0][1])
    settings = dict(H, skyline=SKYLINE)
    for a in np.arange(0, 360, 0.1):
        assert np.interp(a, *zip(*points)) >= max(in_the_way(settings, a), 20) - 1e-6


def test_every_spot_and_only_the_one_in_use_is_on(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "SPOTS", tmp_path)
    monkeypatch.setattr(config, "SPOT", "front")
    monkeypatch.setattr(config, "DATA", tmp_path)
    (tmp_path / "cache").mkdir()
    for spot, low in (("front", 25), ("back", 30), ("unmeasured", 20)):
        (tmp_path / f"{spot}.toml").write_text(f"[horizon]\nmin_altitude = {low}\n")
        if spot != "unmeasured":
            (tmp_path / f"cache/horizon-{spot}.json").write_text(json.dumps({"skyline": SKYLINE, "saved": 0}))
    assert [(name, h["min_altitude"], on) for name, _, h, on in skylineexport.surveys()] == [
        ("TelescopeYoke skyline: back", 30, False), ("TelescopeYoke skyline: front", 25, True)]
