"""ekosmount.py without KStars or kit: its profile in KStars's database, and how True home's end is told."""
import json
import sqlite3

import ekosmount
import pytest

TABLES = """
create table profile (id integer primary key, name, host, port, city, province, country, indiwebmanagerport, autoconnect,
                      guidertype, guiderhost, guiderport, indihub, portselector, remotedrivers, scripts, driversource);
create table driver (id integer primary key, label, role, profile);
create table opticaltrains (id integer primary key, profile, name, mount, dustcap, lightbox, scope, reducer, rotator,
                            focuser, filterwheel, camera, guider);
create table opticaltrainsettings (id integer primary key, opticaltrain, settings);
create table profilesettings (id integer primary key, profile, settings);
create table telescope (id integer primary key, Vendor, Aperture, Model, Type, FocalLength);
insert into profile (name) values ('TY focus');
insert into driver (label, role, profile) values ('Altair', 'CCD', 1);
"""


def test_its_profile_is_made_afresh_and_the_others_are_left(tmp_path):
    book = tmp_path / "userdb.sqlite"
    db = sqlite3.connect(book)
    db.executescript(TABLES)
    for _ in range(2):
        ekosmount.set_profile(book, "Altair AA183MPROTEC", "Altair", ("Sky-Watcher", "150P", 150, 675))
    assert db.execute("select name from profile").fetchall() == [("TY focus",), ("TY mount",)]
    (profile,) = db.execute("select id from profile where name='TY mount'").fetchone()
    assert db.execute("select label from driver where profile=?", (profile,)).fetchall() == [("EQMod Mount",), ("Altair",)]
    ((train, mount, scope, camera),) = db.execute("select id, mount, scope, camera from opticaltrains").fetchall()
    assert (mount, scope, camera) == ("EQMod Mount", "Sky-Watcher 150P 675@F/4.5", "Altair AA183MPROTEC")
    assert set(json.loads(db.execute("select settings from profilesettings").fetchone()[0]).values()) == {train}
    assert db.execute("select count(*) from telescope").fetchone() == (1,)


@pytest.mark.parametrize("said, ends", [
    ("Done. The mount is parked at its true home.", True),
    ("Not measured, and home is as it was. Too few places solved", True),
    ("The mount did not answer in time; it was told to stop.", True),
    ("Stopped.", True),
    ("Measuring at 8 places.", False),
    ("Hour angle -4 h: out by 3.20° in hour angle, 2.40° in declination.", False),
    ("There. Setting home.", False),
    ("Home is set. Checking it.", False),
])
def test_what_ends_true_home(said, ends):
    assert bool(ekosmount.ENDS.match(said)) == ends


def test_the_simulator_runs_only_in_its_own_network(monkeypatch):
    seen = []
    monkeypatch.setattr(ekosmount.sys, "argv", ["ekosmount.py", "home", "--sim"])
    monkeypatch.delenv("TY_POLAR_SEALED", raising=False)
    monkeypatch.setattr(ekosmount, "prepare", lambda *a: None)
    monkeypatch.setattr(ekosmount.ekospolar, "sealed", lambda *a: seen.append(a) or 0)
    monkeypatch.setattr(ekosmount, "simulate", lambda *a: pytest.fail("outside the seal"))
    with pytest.raises(SystemExit):
        ekosmount.main()
    assert seen
