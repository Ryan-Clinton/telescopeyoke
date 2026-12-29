"""ekosmount.py without KStars or kit: its profile in KStars's database, the bolts and the focus."""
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
        Session.live.said.append(("new_polar_state", {"updatedError": 0.4, "updatedAZError": 0.0, "updatedALTError": -0.4}))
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
    monkeypatch.setattr(polaralign, "keep_ekos", lambda *a: None)
    monkeypatch.setattr(ekosmount, "Guide", lambda *a: Box(at=0, look=lambda: None, errors=[(n, 1.0, 1.0, 1.4) for n in range(5)], asked=[], lost=[], slips=[]))
    monkeypatch.setattr(ekosmount, "follow", lambda *a, **k: "stopped")
    monkeypatch.setattr(ekosmount, "learned", lambda *a, **k: [])
    monkeypatch.setattr(ekosmount.time, "sleep", lambda s: None)
    args = argparse.Namespace(step=20, exposure=2, gain=1500, mount="x", learn=False, minutes=1, cloud=None, still=0, hands_off=False)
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


# --- goto: Ekos slews and centres -----------------------------------------

class FakeEkos:
    """Ekos's answers over D-Bus, and a pretend mount that starts to turn a moment after it is asked."""
    J2000 = {"id": "M52", "ra": 351.2, "dec": 61.6}

    def __init__(self, slew="(true,)", ends=1, arrives=True):
        self.slew, self.ends, self.arrives, self.asked, self.at, self.looks = slew, ends, arrives, [], (10.0, 10.0), 0

    def call(self, path, method, *args, timeout=None):
        name = method.split(".")[-1]
        if name == "Get":
            if args[1] == "status":
                return f"(<({self.ends},)>,)"
            return "(<['newest', 'older', 'said before']>,)" if self.asked else "(<['said before']>,)"
        self.asked.append((name, args))
        if name == "slew":
            self.goal = float(args[0]) * 15, float(args[1])
            return self.slew
        return "(true,)"

    def slewing(self):
        self.looks += 1
        if self.looks == 4 and self.arrives:
            self.at = self.goal
        return self.looks in (2, 3)

    def radec(self):
        return self.at

    def still_allowed(self):
        pass


def go(monkeypatch, tmp_path, fake):
    import types
    monkeypatch.setattr(ekosmount.ekos, "call", fake.call)
    monkeypatch.setattr(ekosmount, "keep_reading", lambda scope: None)
    monkeypatch.setattr(ekosmount, "START_S", 0.2)
    monkeypatch.setattr(ekosmount.time, "sleep", lambda s: __import__("threading").Event().wait(0.1))
    session = types.SimpleNamespace(home=tmp_path, kstars=types.SimpleNamespace(poll=lambda: None),
                                    live=types.SimpleNamespace(tell=lambda *a, **k: None))
    said = []
    try:
        return ekosmount.go_there(session, fake, {"latitude": 55.0, "longitude": -6.0}, fake.J2000, None, said.append,
                                  pretend=True), said
    finally:
        fake.kept = json.loads((tmp_path / "last-goto.json").read_text())


def test_goto_waits_for_a_mount_slow_to_start_then_centres_without_a_sync(monkeypatch, tmp_path):
    fake = FakeEkos()
    good, said = go(monkeypatch, tmp_path, fake)
    assert good and fake.kept["centred"]
    assert [name for name, _ in fake.asked] == ["slew", "setTargetCoords", "setSolverAction", "captureAndSolve"]
    assert dict(fake.asked)["setSolverAction"] == (1,)
    assert [line["said"] for line in fake.kept["said"] if line["module"] == "Align"] == ["older", "newest"]


@pytest.mark.parametrize("fake, error", [(FakeEkos(slew="(false,)"), "refused"), (FakeEkos(arrives=False), "stopped")])
def test_goto_stops_ekos_when_the_slew_fails(monkeypatch, tmp_path, fake, error):
    with pytest.raises(ekosmount.Refusal, match=error):
        go(monkeypatch, tmp_path, fake)
    assert [name for name, _ in fake.asked][-2:] == ["abort", "abort"]
    assert not fake.kept["centred"]


def test_goto_that_ekos_cannot_solve_is_not_centred(monkeypatch, tmp_path):
    good, _ = go(monkeypatch, tmp_path, FakeEkos(ends=2))
    assert good is False


def test_the_real_goto_checks_the_place_before_the_camera_changes_hands(monkeypatch):
    import types

    import mount

    def refuse(*a):
        raise ekosmount.Refusal("TARGET_BELOW_ALTITUDE_LIMIT", "too low")
    monkeypatch.setattr(mount, "motion_locked", lambda: None)
    monkeypatch.setattr(mount, "eqmod_serving", lambda: ekosmount.MOUNT_PORT)
    monkeypatch.setattr(mount, "Mount", lambda: types.SimpleNamespace(may_move=lambda: None))
    monkeypatch.setattr(mount, "plan_goto", refuse)
    monkeypatch.setattr(ekosmount.config, "load", lambda: {"site": {}})
    monkeypatch.setattr(ekosmount.ekos, "with_camera", lambda *a: pytest.fail("the camera was handed over"))
    with pytest.raises(ekosmount.Refusal, match="too low"):
        ekosmount.real(types.SimpleNamespace(command="goto", target=["M52"]), print)


@pytest.mark.parametrize("stuck", [False, True])
def test_a_sweep_by_ear_goes_through_focus_and_ends_where_it_began_going_in(monkeypatch, stuck):
    import filters
    import focus
    import focuser
    places, kept, heard, forgotten = [], {"at": 20000}, [], []
    own = {"indi_position": 12100, "ended_hfr": 2.1, "time": 15000}
    monkeypatch.setattr(focus, "last_star_focus", lambda: own)

    def go(place):
        places.append(place)
        return not (stuck and place < 12000)
    monkeypatch.setattr(ekosmount.ekos, "indi_count", lambda: 12000)
    monkeypatch.setattr(ekosmount.ekos, "indi_go", go)
    monkeypatch.setattr(filters, "wheel_in_train", lambda: False)
    monkeypatch.setattr(focuser, "forget_position", lambda: forgotten.append(1))

    def follow(session, scope, minutes, seen, done=None):
        for _ in range(2):
            heard.append(f"{3 + abs(places[-1] - 12000) / 50:.1f}")
    monkeypatch.setattr(ekosmount, "follow", follow)
    monkeypatch.setattr(ekosmount, "keep_picture", lambda session, place, result: result.setdefault("pictures", []).append(place) or "kept")

    def run():
        kept.pop("pictures", None)
        return ekosmount.sweep(None, None, None, heard, kept, lambda text: None)
    if stuck:
        with pytest.raises(RuntimeError, match="did not reach"):
            run()
    else:
        assert run() and kept["off"] == -100
        for other in ({"indi_position": 12200}, {"indi_position": None}, {"time": 5000}):     # elsewhere, unknown, too long ago
            monkeypatch.setattr(focus, "last_star_focus", lambda other=other: {**own, **other})
            assert not run() and kept["good"]
        monkeypatch.setattr(focus, "last_star_focus", lambda: own)
        monkeypatch.setattr(ekosmount, "keep_picture", lambda *a: None)
        assert not run() and kept["agrees"] and kept["missing"] == len(ekosmount.SWEEP)
    assert places[0] > 12000 and places[-2:] == [12000 + ekosmount.FROM_OUT, 12000] and kept["back"] and not forgotten


@pytest.mark.parametrize("comes", [True, False])
def test_a_sweep_keeps_a_picture_at_each_place(monkeypatch, tmp_path, comes):
    from types import SimpleNamespace
    folder = tmp_path / ".var/app" / ekosmount.ekospolar.APP / "data/kstars/autofocus/2026-12-27"
    folder.mkdir(parents=True)
    (folder / "old.fits").write_text("an older one")
    told = []

    def tell(command, **settings):
        told.append(command)
        if comes and command == "focus_capture":
            (folder / "new.fits").write_text("a picture")
    monkeypatch.setattr(ekosmount.time, "sleep", lambda seconds: None)
    monkeypatch.setattr(ekosmount.config, "DATA", tmp_path / "data")
    session, result = SimpleNamespace(home=tmp_path, live=SimpleNamespace(tell=tell)), {"at": 1798000000.0}
    kept = ekosmount.keep_picture(session, 14400, result, seconds=0.2)
    assert told == ["focus_stop", "focus_set_all_settings", "focus_capture", "focus_loop"] and (folder / "old.fits").exists()
    if comes:
        assert kept.name == "1798000000-14400.fits" and kept.read_text() == "a picture" and result["pictures"] == [(14400, str(kept))]
    else:
        assert kept is None and "pictures" not in result


@pytest.mark.parametrize("words, good", [
    (["no stars", "40", "20", "3.1", "9"], True), (["40", "20", "10", "3"], False), (["40", None, "3", "9"], False),
    (["3", "3.1", "3", "3.1"], False), ([], False), (["40", "20", "3.1", "3.4", "3", "9"], True),       # the air
    (["40", "6", "35", "3", "30", "8", "20"], False), (["40", "20", "3", "3.2"], False)])
def test_spoken_sizes_lead_to_focus_only_with_larger_ones_both_sides(words, good):
    assert ekosmount.falls_and_rises(words) is good


def test_a_pretend_picture_turns_as_the_axis_moves():
    turn = ekosmount.picture_turn
    assert abs(turn(30, 58, 0, 0, 51)) < 1e-9               # a perfect axis: north is up
    assert abs(turn(0, 58, 0, 0.5, 51)) < 1e-6              # raised, looking along the meridian: none
    # Swung round, on the meridian: cos(latitude) / cos(declination) of the swing.
    assert abs(turn(0, 60, 0.5, 0, 51)) == pytest.approx(0.5 * 0.6293 / 0.5, rel=0.02)
    assert turn(30, 58, 0.5, 0, 51) * turn(30, 58, -0.5, 0, 51) < 0


def test_a_run_on_the_bolts_is_judged_by_ekos_and_not_by_the_voice(tmp_path):
    from types import SimpleNamespace
    mine = ekosmount.own_list(tmp_path)
    mine.parent.mkdir(parents=True)
    rate = {"degreesPerTurn": 1.0, "degreesPerTurnEachWay": [1.0, 1.1], "slackTurns": 0.2}
    mine.write_text(json.dumps({"mounts": [{"name": "EQ3", "azimuth": rate, "altitude": rate}]}))
    args = SimpleNamespace(learn=True, mount="EQ3")

    def run(moved=30.0, end=1.0, lines=("azimuth", "altitude")):
        """The right bolt is asked in by half a turn, 60' a turn, which moves the azimuth by `moved`."""
        guide = SimpleNamespace(
            errors=[(n, 31.0, 0.5, 31.0) for n in range(5)] + [(n, 31.0 - moved, 0.5, end) for n in range(10, 16)],
            asked=[(2, "Left-right: 31' to go.\nEase the left bolt out.\nTurn the right bolt clockwise, ½ turn."), (6, "Hands off: measuring."),
                   (14, "Both are good.")])
        result = {"numbers": [], "guide": [f'Bolt guide: learned "EQ3" {axis} 1 degrees a turn, slack 0.2 of a turn' for axis in lines]}
        return ekosmount.judge(result, guide, tmp_path, args, lambda text: None), result
    good, result = run()
    # asked before the learning began, and so not made
    before = SimpleNamespace(errors=[(0, 31.0, 0.5, 31.0), (9, 1.0, 0.5, 1.0)], asked=[
        (0, "Left-right: 31' to go.\nEase the left bolt out.\nTurn the right bolt clockwise, ½ turn."), (3, "Learning the up-down bolts"), (6, "Hands off")])
    assert not ekosmount.turns_made(before, {"az": (1.0, 0.2)})
    assert good and result["turns"] == [{"axis": "az", "turn": 0.5, "least": 18.0, "most": 30.0, "moved": 30.0, "as_said": True}]
    assert not run(moved=5)[0] and not run(end=3.5)[0] and not run(lines=["altitude"])[0]
    args.learn = False
    assert run(lines=[])[0]
    assert not ekosmount.judge({"guide": []}, SimpleNamespace(errors=[], asked=[]), tmp_path, args, lambda text: None)


@pytest.mark.parametrize("creep, pictures, good", [(0.0, 60, True), (0.5, 60, True), (1.8, 60, False), (0.0, 6, False)])
def test_figures_that_creep_with_the_bolts_left_alone_are_seen(creep, pictures, good):
    errors = [(n * 10, 12 + creep * n / pictures + (n % 2) * 0.3, -4.0, 12.6) for n in range(pictures)]
    assert ekosmount.sat_still(errors, lambda text: None) is good


@pytest.mark.parametrize("times, good", [(range(0, 610, 10), True), (range(0, 300, 10), False),
                                         ([*range(0, 200, 10), *range(300, 610, 10)], False)])
def test_figures_that_do_not_cover_the_time_asked_for_are_not_a_pass(times, good):
    assert ekosmount.sat_still([(when, 12.0, -4.0, 12.6) for when in times], lambda text: None, 10) is good


def test_one_picture_far_out_is_seen():
    errors = [(n * 10, 12.0 + (3 if n == 30 else 0), -4.0, 12.6) for n in range(61)]
    assert not ekosmount.sat_still(errors, lambda text: None, 10)


def test_what_was_known_comes_back_when_nothing_was_learned(tmp_path):
    mine = ekosmount.own_list(tmp_path)
    mine.parent.mkdir(parents=True)
    aside = mine.with_name("aside.json")
    aside.write_text("{}")
    ekosmount.put_back(aside, tmp_path, "EQ3", lambda text: None)
    assert mine.read_text() == "{}" and not aside.exists()
    aside.write_text("old")
    mine.write_text(json.dumps({"mounts": [{"name": "EQ3", "azimuth": {"degreesPerTurn": 1.5}}]}))
    ekosmount.put_back(aside, tmp_path, "EQ3", lambda text: None)
    assert aside.read_text() == "old" and "1.5" in mine.read_text()


# (how far the figures ran off, how far the pictures say the mount fell behind)
@pytest.mark.parametrize("ran_off, fell, good", [(0.2, 15.3, True), (46.0, 15.3, False), (0.0, 0.1, False)])
def test_a_mount_that_stops_tracking_is_not_a_turned_bolt_and_tracks_again_after(monkeypatch, ran_off, fell, good):
    from types import SimpleNamespace
    told, guide = [], SimpleNamespace(errors=[], slips=[], look=lambda: None)

    def follow(session, scope, minutes, seen, done):
        guide.errors += [(0, -12.0 + (ran_off if told else 0), 1.0, 12.0)] * 5
        guide.slips += [(0, fell if told else 0.1)] * 5
    monkeypatch.setattr(ekosmount, "follow", follow)
    assert ekosmount.stood_still(None, SimpleNamespace(tracking=told.append), guide, None, lambda text: None) is good
    assert told == [False, True]


def test_ekos_polar_result_is_the_one_readiness_reads(tmp_path, monkeypatch):
    """28 December 2026: Ekos measured the axis and readiness still said "not measured"."""
    import json
    import polaralign
    given = []

    class Scope:
        def drift_model(self, site):
            return self

        def set_polar(self, azimuth, altitude):
            given.append((azimuth, altitude))
    monkeypatch.setattr(polaralign, "TRIED_FILE", tmp_path / "polar_tried.json")
    monkeypatch.setattr(polaralign, "POLAR_FILE", tmp_path / "polar.json")
    monkeypatch.setattr(polaralign.mount, "forget_home_measurement", lambda: given.append("home set aside"))
    polaralign.keep_ekos(Scope(), {"latitude": 55.0}, {"az": 12.0, "alt": -6.0, "total": 9.1})
    kept = json.loads((tmp_path / "polar.json").read_text())
    assert (kept["azimuth_deg"], kept["altitude_deg"], kept["trusted"], kept["by"]) == (0.2, -0.1, True, "ekos")
    assert kept == json.loads((tmp_path / "polar_tried.json").read_text())
    assert given == [(0.2, -0.1), "home set aside"]
    sizes = polaralign.out_by(kept["azimuth_deg"], kept["altitude_deg"], 55.0)
    assert sizes == {"azimuth": (6.9, False), "altitude": (6.0, False)}
