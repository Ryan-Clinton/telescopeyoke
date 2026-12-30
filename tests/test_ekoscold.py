"""ekoscold.py's losses and its judging, without KStars or a camera."""
import sqlite3
from pathlib import Path
from types import SimpleNamespace

import pytest

import ekoscold as ec
import ekosscheduler as es


class Rig:
    target, cards = -5, False

    def __init__(self, says_gone):
        self.on, self.says_gone, self.did = True, says_gone, []

    def look(self):
        pass

    def say(self, line):
        pass

    def connected(self):
        return self.on

    def speed(self):
        return 3

    def disconnect(self):
        self.on = False
        self.did.append("disconnected by us")

    def cut_power(self):
        self.did.append("power cut")
        self.on = not self.says_gone

    def cool(self):
        self.did.append("cooled")


@pytest.mark.parametrize("says_gone", [True, False])
def test_the_camera_is_lost_both_ways_and_a_silent_driver_is_a_failure(says_gone):
    now, good, rig = [0.0], [0], Rig(says_gone)
    night = SimpleNamespace(tally=lambda job: {"L 4": [good[0], 0]}, moved=0, stalls=0)
    losses = ec.Losses(rig, {}, clock=lambda: now[0])

    def after(seconds):
        now[0] += seconds
        losses(night)
    after(1)
    assert not losses.all
    good[0] = 2
    after(1)
    assert rig.did == ["disconnected by us"] and "back" not in losses.all[0]
    rig.on, night.stalls = True, 1
    after(5)
    assert losses.all[0]["cold"] and rig.did[-1] == "cooled"
    good[0] = 4
    after(1)
    after(1)
    after(ec.UNSAID_S)
    assert losses.all[1].get("unsaid", False) is not says_gone
    assert ("disconnected by us" in rig.did[2:]) is not says_gone
    rig.on = True
    after(1)
    good[0] = 6
    after(1)
    assert [lost["by"] for lost in losses.all] == ["our watch", "KStars itself"]
    assert len(losses.all) == 2 and rig.did[-1] == "cooled"


def test_a_camera_that_never_comes_back_ends_the_run():
    now, rig = [0.0], Rig(True)
    losses = ec.Losses(rig, {}, clock=lambda: now[0])
    night = SimpleNamespace(tally=lambda job: {"L 4": [2, 0]}, stalls=0)
    losses(night)
    now[0] = ec.LONGEST_AWAY_S + 1
    with pytest.raises(es.Lost):
        losses(night)


def test_a_warm_frame_is_turned_down():
    bits = {}
    judge = ec.judging(Rig(True), lambda line: None, bits)("first")
    path = Path("first/a.fits")
    assert [judge(path, header, None) for header in ({"CCD-TEMP": -4.6}, {"CCD-TEMP": 3}, {})] == [True, False, False]
    judge(path, {"BITPIX": 16, "GAIN": 800, "OFFSET": 50, "XBINNING": 1, "DATE-OBS": "then"}, None)
    assert bits == {path: (16, 800, 50, 1, "then", 3, None)}


def test_a_frame_that_matches_no_dark_is_turned_down():
    rig, path = Rig(True), Path("a.fits")
    rig.cards = True
    judge = ec.judging(rig, lambda line: None, {})("first")
    assert [judge(path, {"CCD-TEMP": -4.6, **card}, None) for card in ({"SET-TEMP": -5.0}, {"SET-TEMP": -4.5}, {})] == [True, False, False]


def test_the_fastest_change_leaves_out_the_time_away():
    kept = [(0, True, 20, 0), (30, True, 19, 0), (60, True, 18, 0), (70, False, 18, 0), (80, True, 5, 0), (100, True, 7, 0)]
    assert ec.fastest(kept) == (2, 2)


def test_the_profile_has_no_mount_and_no_focuser(tmp_path):
    book = tmp_path / "userdb.sqlite"
    with sqlite3.connect(book) as db:
        db.executescript("""
            create table profile (id integer primary key, name, host, port, autoconnect, guidertype, indihub, portselector, driversource);
            create table driver (id integer primary key, label, role, profile);
            create table opticaltrains (id integer primary key, profile, name, mount, dustcap, lightbox, scope, reducer, rotator, focuser,
                                        filterwheel, camera, guider);
            create table opticaltrainsettings (opticaltrain, settings);
            create table profilesettings (profile, settings);""")
    for _ in range(2):          # written again, never twice
        ec.set_profile(book, "Altair", "Altair AA183MPROTEC", "SX Wheel")
    with sqlite3.connect(book) as db:
        assert db.execute("select label, role from driver").fetchall() == [("Altair", "CCD"), ("SX Wheel", "Filter")]
        assert db.execute("select mount, focuser, guider, filterwheel, camera from opticaltrains").fetchall() == [
            ("--", "--", "--", "SX Wheel", "Altair AA183MPROTEC")]


@pytest.mark.parametrize("refusals", [0, 2, 99])
def test_a_target_the_driver_refuses_is_asked_for_again(monkeypatch, refusals):
    asked, prop = [], {"state": "Ok"}

    def aim(*_):
        asked.append(1)
        prop["state"] = "Alert" if len(asked) <= refusals else "Busy"
    client = SimpleNamespace(props={("cam", "CCD_TEMPERATURE"): prop}, pump=lambda s: None, wait_for=lambda *a: None, set=lambda *a, **k: None,
                             get=lambda *a: "On")
    rig = object.__new__(ec.Rig)
    rig.client, rig.cam, rig.target, rig.guard, rig.kept, rig.say = client, "cam", -5.0, None, [], lambda line: None
    monkeypatch.setattr(ec.indicam, "aim", aim)
    monkeypatch.setattr(ec.indicam, "temperature", lambda *a: 18.0)
    monkeypatch.setattr(ec.indicam, "go", lambda *a, **k: asked.append("went"))
    if refusals == 99:
        with pytest.raises(ec.Refusal):
            rig.cool()
        assert "went" not in asked
    else:
        rig.cool()
        assert asked == [1] * (refusals + 1) + ["went"]
