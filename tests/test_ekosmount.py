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


def test_what_was_learned_is_told_beside_the_list(tmp_path):
    data = tmp_path / ".var/app" / ekosmount.ekospolar.APP / "data/kstars/mypolaralignbolts.json"
    assert ekosmount.learned(tmp_path, "EQ3") == []
    data.parent.mkdir(parents=True)
    listed = tmp_path / "list.json"
    listed.write_text(json.dumps({"mounts": [{"name": "EQ3", "azimuth": {"thread": "M6", "degreesPerTurn": 1.92},
                                              "altitude": {"thread": "M8"}}]}))
    data.write_text(json.dumps({"mounts": [{"name": "EQ3", "azimuth": {"degreesPerTurn": -1.8, "slackTurns": 0.2},
                                            "altitude": {"degreesPerTurn": 1.5, "slackTurns": 0.1}}]}))
    assert ekosmount.learned(tmp_path, "EQ3", listed) == [
        "Up-down bolts (M8): 1.50° a turn, the list has no figure; 0.10 of a turn of slack",
        "Left-right bolts (M6): 1.80° a turn, the list says 1.92°; 0.20 of a turn of slack"]


def test_orders_reach_the_guide_and_its_words_are_said_once(tmp_path):
    told, said = [], []

    class Session:
        home = tmp_path

        class live:
            said = []
            tell = staticmethod(lambda kind, **payload: told.append((kind, payload)))
    guide = ekosmount.Guide(Session, said.append)
    ekosmount.order(tmp_path, "turned")
    for figure in ("24.0'", "23.8'"):
        Session.live.said.append(("new_polar_state", {"message": f"Up-down: {figure} to go.\nTurn the rear bolt clockwise, ½ turn."}))
    guide.look()
    guide.look()
    assert told == [("polar_bolt_turned", {})]
    assert said == ["  Up-down: 24.0' to go. / Turn the rear bolt clockwise, ½ turn."]


def test_the_mounts_messages_are_read_while_the_bolts_are_followed(tmp_path):
    read = []

    class Scope:
        still_allowed = staticmethod(lambda: None)

        class s:
            class c:
                pump = staticmethod(read.append)

    class Session:
        class kstars:
            poll = staticmethod(lambda: None)
        log = open(tmp_path / "log", "w+")
    assert ekosmount.follow(Session, Scope, 1, None, lambda: len(read) > 1) is None
    assert len(read) == 2


def test_a_failed_picture_begins_the_three_again_from_the_first_place(monkeypatch, tmp_path):
    """26 December 2026: the third picture had one star, and the whole run was lost."""
    import argparse
    from types import SimpleNamespace as Box
    import ekospolar
    import polaralign
    at, ways, tries = [-9.0], [], []
    scope = Box(radec=lambda: (0.0, 56.9), axes=lambda: (0.0, 56.9))
    session = Box(live=Box(tell=lambda *a, **k: None), home=tmp_path, kstars=Box(poll=lambda: 0))

    def turned(_, way):
        ways.append(way)
        at[0] += way

    def measure(live, move, settings, say, **k):
        tries.append(at[0])
        move(1)
        move(2)
        if len(tries) == 1:
            raise TimeoutError("Ekos did not give the third picture solved in 45 s")
        return 0, {"az": 1.0, "alt": 1.0, "total": 1.4}
    monkeypatch.setattr(polaralign, "positions", lambda ha, dec, west, site, step, sky: [(-step * n, dec) for n in range(3)])
    monkeypatch.setattr("mount.true_sidereal", lambda site: 0.0)
    monkeypatch.setattr(polaralign, "ra_only", turned)
    monkeypatch.setattr(ekospolar, "measure", measure)
    monkeypatch.setattr(ekosmount, "Guide", lambda *a: Box(at=0, look=lambda: None))
    monkeypatch.setattr(ekosmount, "follow", lambda *a, **k: "stopped")
    monkeypatch.setattr(ekosmount, "learned", lambda *a, **k: [])
    monkeypatch.setattr(ekosmount.time, "sleep", lambda s: None)
    args = argparse.Namespace(step=20, exposure=2, gain=1500, mount="x", learn=False, minutes=1, cloud=None)
    ekosmount.bolts(session, scope, {}, None, args, lambda t: None)
    east = [-21, 1, -21, 1]             # past each place and back, so the slack is taken up the way it tracks
    assert ways == [*east, 20, 20, *east] and tries == [-9.0, -9.0]


def test_ekos_giving_up_is_heard_at_once_and_a_wait_keeps_the_mounts_link_read():
    import threading
    import time
    import ekospolar
    live = ekospolar.Live.__new__(ekospolar.Live)
    live.links, live.said, live.changed = {}, [], threading.Condition()
    looks = []

    def look():
        looks.append(1)
        if len(looks) == 2:
            live.said.append(("new_polar_state", {"stage": "Idle"}))
    test = ekospolar.unless_given_up(ekospolar.stage("Please rotate"), "picture 2")
    began = time.monotonic()
    with pytest.raises(TimeoutError, match="gave up on picture 2"):
        live.wait(test, 60, 0, "picture 2 solved", look)
    assert len(looks) == 2 and time.monotonic() - began < 5
