"""ekoscold.py's losses and its judging, without KStars or a camera."""
import contextlib
import json
import os
import socket
import sqlite3
import subprocess
import threading
from pathlib import Path
from types import SimpleNamespace

import numpy as np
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

    def wheel_again(self, filters):
        self.did.append("wheel again")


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
    # Its power went with the camera's; a loss in INDI alone leaves the wheel be.
    assert rig.did.count("wheel again") == 1 and rig.did[-2] == "wheel again"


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


@pytest.mark.parametrize("on, back", [("On", True), ("Off", True), ("Off", False)])
def test_the_camera_is_closed_before_its_power_is_cut_and_must_come_back(monkeypatch, on, back):
    did, state = [], {"CONNECT": on}

    def put(cam, name, **items):
        did.append(name)
        if name == "CONNECTION":
            state["CONNECT"] = "Off"
    client = SimpleNamespace(devices=lambda: ["Altair AA183MPROTEC", "MyFocuserPro2"], get=lambda *a: state["CONNECT"], set=put,
                             wait=lambda *a: None, pump=lambda s: None, wait_for=lambda *a: None, close=lambda: did.append("closed"))
    monkeypatch.setattr(ec.indi, "Indi", lambda *a: client)
    monkeypatch.setattr(ec.indicam, "no_fault", lambda *a: None)

    def cycle(say):
        assert state["CONNECT"] == "Off"
        did.append("cut")
        return {"back": back}
    if back:
        ec.fresh("Altair", print, cycle)
    else:
        with pytest.raises(ec.Refusal):
            ec.fresh("Altair", print, cycle)
    assert did == (["CCD_COOLER", "CONNECTION"] if on == "On" else []) + ["cut", "closed"]


def test_a_blank_a_repeated_and_a_cut_short_picture_are_told(tmp_path):
    from astropy.io import fits
    rng = np.random.default_rng(1)
    for name in ("a", "b", "blank", "again", "short"):
        pixels = rng.integers(150, 200, (40, 60)).astype("uint16")
        if name == "a":
            first = pixels
        fits.writeto(tmp_path / f"{name}.fits", {"blank": pixels * 0 + 7, "again": first}.get(name, pixels))
    short = tmp_path / "short.fits"
    short.write_bytes(short.read_bytes()[:3000])
    assert ec.pictures([tmp_path / "a.fits", tmp_path / "b.fits"]) == []
    told = ec.pictures([tmp_path / f"{name}.fits" for name in ("a", "b", "blank", "again", "short")])
    assert [line.split(".")[0] for line in told] == ["blank", "again", "short"]
    assert ec.pictures([tmp_path / "a.fits", tmp_path / "again.fits"], pretend=True) == []


def test_the_good_pictures_after_each_loss_are_counted(tmp_path):
    from astropy.io import fits
    where = tmp_path / "installed" / "first"
    where.mkdir(parents=True)
    rng, judged = np.random.default_rng(2), {}
    for name, at, ok in (("one", "00:00:10", True), ("warm", "00:01:10", False), ("two", "00:02:10", True)):
        fits.writeto(where / f"{name}.fits", rng.integers(150, 200, (20, 20)).astype("uint16"), fits.Header({"DATE-OBS": f"1970-01-01T{at}"}))
        judged[f"{name}.fits"] = ["L 30", ok]
    (tmp_path / "installed" / "night.json").write_text(json.dumps({"judged": {"first": judged}}))
    (tmp_path / "record.json").write_text(json.dumps({"sensor": [[5, True, -5, 30], [60, False, None, None], [70, True, 18, 0]]}))
    said = []
    assert ec.look(tmp_path, said.append) == []
    assert said == ["installed: 2 good pictures", "after the loss of 00:01:00, before the next: 1"]
    judged["two.fits"][1] = False
    (tmp_path / "installed" / "night.json").write_text(json.dumps({"judged": {"first": judged}}))
    assert ec.look(tmp_path, said.append) == ["no good picture after the loss of 00:01:00"]


@pytest.mark.parametrize("gives, cooled", [(20, True), (None, False)])
def test_a_start_that_gives_no_target_has_not_cooled(monkeypatch, gives, cooled):
    clock, key = [0.0], ("cam", "CCD_TEMPERATURE")

    class Client:
        messages, props, exposed = [], {key: {"state": "Busy"}}, 0

        def set(self, cam, name, **values):
            self.exposed += name == "CCD_EXPOSURE"

        def pump(self, seconds):
            clock[0] += seconds
            if clock[0] == gives:
                self.messages.append("[INFO] Set CCD temperature to 23.0C")

        def get(self, cam, name, element=None):
            return {"COOLER_ON": "On" if gives else "Off", "COOLER_POWER": "3"}.get(element)
    client = Client()
    monkeypatch.setattr(ec.indicam, "aim", lambda *a: None)
    rig = SimpleNamespace(client=client, cam="cam", target=-5, start=24.0, say=lambda line: None, guard=lambda: None,
                          sensor=lambda: 24.0 - (clock[0] - gives) / 60 if gives and clock[0] > gives else 24.0)
    got = ec.one_start(rig, exposing=30, clock=lambda: clock[0])
    assert (got["cooled"], got["given_after_s"], got["first_c"]) == (cooled, gives, 24.0) and client.exposed
    assert clock[0] == (95 if gives else 300) and got["fastest_fall_c_min"] == (1.0 if gives else 0.0)


@pytest.mark.parametrize("mended", [True, False])
def test_a_wheel_still_said_to_be_in_place_after_its_power_went_has_not_passed(mended):
    clock, wheel = [0.0], "SX Wheel"

    class Client:
        messages = []
        props = {(wheel, "FILTER_SLOT"): {"state": "Ok"}, (wheel, "FILTER_NAME"): {"items": {"FILTER_SLOT_NAME_1": "L"}}}
        on, slot = "On", 1

        def set(self, device, name, **values):
            self.slot, self.on = values.get("FILTER_SLOT_VALUE", self.slot), values.get("CONNECT", self.on)

        def pump(self, seconds):
            clock[0] += seconds

        def get(self, device, name, element=None):
            return self.on if name == "CONNECTION" else self.slot
    client = Client()

    def cut():
        if mended:
            client.on = "Off"
            client.messages.append("[ERROR] Filter wheel lost.")
        return SimpleNamespace(is_alive=lambda: False)
    got = ec.wheel_cut(client, wheel, 3, False, cut, lambda line: None, clock=lambda: clock[0])
    assert (got["noticed"], got["said_gone"], got["in_place"], got["names_kept"]) == (mended, mended, True, True)


@pytest.mark.parametrize("fault, failed", [(None, []), ("deaf", ["said to be gone"]), ("names", ["the lead out and in"])])
def test_what_a_person_at_the_wheel_is_told_and_what_fails(fault, failed):
    """The hands are the pretend person's: the lead goes out and in as it is said aloud."""
    clock, wheel, told = [0.0], "SX Wheel", []

    class Client:
        messages, props = [], {(wheel, "FILTER_SLOT"): {"state": "Ok"}, (wheel, "FILTER_NAME"): {"items": {"FILTER_SLOT_NAME_1": "L"}}}
        on, slot, out = "On", 1, None

        def set(self, device, name, **values):
            self.slot = values.get("FILTER_SLOT_VALUE", self.slot)
            if "DISCONNECT" in values:
                self.on = "Off"
            if "CONNECT" in values:
                self.on = "Off" if self.out is not None else "On"
                self.messages += ["[ERROR] Filter wheel not connected."] if self.out is not None else []

        def pump(self, seconds):
            clock[0] += seconds
            if self.out is not None and clock[0] - self.out > 30 and fault != "deaf":
                self.on = "Off"
            self.props[wheel, "FILTER_SLOT"]["state"] = "Busy" if self.out is not None else "Ok"

        def get(self, device, name, element=None):
            return self.on if name == "CONNECTION" else self.slot

        def limits(self, *_):
            return 1.0, 7.0
    client = Client()

    def say(line, aloud):
        told.append(line) if aloud else None
        if "Pull out" in line:
            client.out = clock[0]
        if "Put it back" in line:
            client.out = None
            if fault == "names":
                client.props[wheel, "FILTER_NAME"] = {"items": {}}
    wrong = ec.Hand(client, wheel, say, lambda: None, clock=lambda: clock[0]).run()
    assert len(wrong) == len(failed) and all(any(part in one for one in wrong) for part in failed), wrong
    assert sum("Pull out" in line for line in told) == sum("Put it back" in line for line in told) == 2


def test_a_wheel_not_yet_on_usb_is_asked_again_and_its_answers_kept():
    clock, said = [0.0], [[0, 0], [1, 7]]

    def open_wheel():
        if clock[0] < 1:
            raise OSError("open failed")
        return SimpleNamespace(write=lambda two: 2, read=lambda n, ms: said[clock[0] >= 2], close=lambda: None)
    got = ec.answers(open_wheel, 2.5, lambda: clock[0], lambda s: clock.__setitem__(0, clock[0] + s))
    assert got == [(0.0, None, None), (0.5, None, None), (1.0, 0, 0), (1.5, 0, 0), (2.0, 1, 7)]


def test_a_sensor_is_heated_by_pictures_with_the_cooler_left_alone():
    clock, sent = [0.0], []

    class Client:
        props = {("cam", "CCD_EXPOSURE"): {"state": "Ok"}}

        def set(self, device, name, **values):
            sent.append(name)

        def pump(self, seconds):
            clock[0] += seconds

        def wait(self, true, *_):
            assert true()
    rig = SimpleNamespace(client=Client(), cam="cam", say=lambda line: None, guard=lambda: None, sensor=lambda: 24 + clock[0] / 300)
    got = ec.heated(rig, 10, clock=lambda: clock[0])
    assert got == {"from_c": 24.0, "to_c": 26.0, "minutes": 10} and set(sent) == {"CCD_EXPOSURE", "CCD_ABORT_EXPOSURE"}


def start_as_told(**changed):
    return {"asked_unread": True, "sent_unread": False, "first_target_c": 22.5, "given_from_c": 23.5, **changed}


@pytest.mark.parametrize("changed, wrong", [
    ({}, ""), ({"asked_unread": False}, "not shown"), ({"sent_unread": True}, "before the first reading"),
    ({"first_target_c": None}, "no target"), ({"first_target_c": -1.0}, "its first target was -1.0")])
def test_a_start_asked_for_at_once_is_judged_by_what_the_cooler_was_given(changed, wrong):
    said = ec.at_once_wrong(start_as_told(**changed))
    assert wrong in said and bool(said) == bool(wrong)


BUILDS = Path.home() / "kstars-dev/toupbase-build"
MENDED, FAKE = BUILDS / "candidate-09c42da-core-ef5eb63-lib62/indi_altaircam_ccd", BUILDS / "w-three/libfake_altaircam.so"


@pytest.mark.skipif(not (MENDED.exists() and FAKE.exists()), reason="the driver and its fake camera are built apart from this project")
@pytest.mark.parametrize("late_s, wrong", [(5, ""), (0, "not shown")])
def test_the_real_driver_on_its_fake_camera_starts_from_the_first_reading(monkeypatch, tmp_path, late_s, wrong):
    """The driver itself, on a pair of sockets for a server, its camera's library answered by the fake: no camera is reached."""
    comes_c = 23.5

    def camera(degrees):
        (tmp_path / "state.new").write_text(f"temperature {round(degrees * 10)}\ncameras 1\n")
        (tmp_path / "state.new").replace(tmp_path / "state")

    def sent():
        return (tmp_path / "calls").read_text().splitlines()
    camera(0 if late_s else comes_c)
    (tmp_path / "calls").touch()
    ours, its = socket.socketpair()
    driver = subprocess.Popen([MENDED], stdin=its, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env={
        **os.environ, "HOME": str(tmp_path), "INDICONFIG": str(tmp_path / "config.xml"), "FAKE_CAMERA": str(tmp_path), "LD_PRELOAD": str(FAKE)})

    def server():
        """What indiserver does with a driver's lines: passed on without their XML declarations."""
        with contextlib.suppress(OSError):
            for line in driver.stdout:
                if not line.startswith(b"<?xml"):
                    its.sendall(line)
    threading.Thread(target=server, daemon=True).start()
    monkeypatch.setattr(socket, "create_connection", lambda *a, **k: ours)
    monkeypatch.setattr(ec.indicam, "fault_latched", lambda: None)
    monkeypatch.setattr(ec.indicam, "AIM_FILE", tmp_path / "aim.json")
    monkeypatch.setattr(ec, "RAMP_SEEN_S", 3.0)
    monkeypatch.setattr(ec, "START_LIMIT_S", 40.0)
    before = []

    def comes():
        before.extend(sent())
        camera(comes_c)
    timer = threading.Timer(late_s + 3, comes)        # INDI's client listens for 2 s before it connects anything
    try:
        timer.start()
        rig = ec.Rig({"camera": "Altair Fake"}, -5, print, at_once=True)
        if not late_s:
            rig.client.pump(3)
        monkeypatch.setattr(rig, "guard", lambda: None)
        got = ec.one_start(rig)
    finally:
        timer.cancel()
        driver.kill()
        driver.wait()
        ours.close()
        its.close()
    said = ec.at_once_wrong(got)
    assert wrong in said and bool(said) == bool(wrong) and got["cooled"] and rig.start == comes_c
    if late_s:
        assert not [one for one in before if one != "cooler 0"], "something was sent to the cooler before the first reading"
        assert sent()[0] == "target 400" and "cooler 1" in sent()       # 20 °C above the sensor, at most 40: the kept power let go first
        assert got["first_target_c"] == comes_c - 1 and got["first_c"] == comes_c and got["read_after_s"] >= 2


def test_a_camera_only_connected_has_its_cooler_told_as_off():
    import ekoscold
    good = [(1.0, True, "Idle", 0.0, None), (2.0, True, "Idle", 0.0, 15.0)]
    assert ekoscold.switch_wrong(good, ["connected"]) == []
    assert "told as on" in ekoscold.switch_wrong([(1.0, False, "Alert", 0.0, 15.0)], [])[0]
    assert "drew 3.3%" in ekoscold.switch_wrong([*good, (3.0, True, "Idle", 3.3, 15.0)], [])[0]
    assert "said twice" in ekoscold.switch_wrong(good, ["connected", "connected"])[0]
    assert ekoscold.switch_wrong([], [])
