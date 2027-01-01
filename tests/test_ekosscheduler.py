"""ekosscheduler.py's files and its following of a night, without KStars."""
import xml.etree.ElementTree as ET

import numpy as np
import pytest
from astropy.io import fits

import ekoscapture
import ekosscheduler as es

NOW = 1_798_500_000
ENDED = ["T Shutdown complete.", "T Scheduler started."]          # Ekos's own log, the newest first


def job(name="M 33 / a", **more):
    return {"name": name, "ra": 23.46, "dec": 30.66,
            "frames": [{"filter": "L", "exposure": 4, "count": 3}], **more}


def test_the_list_keeps_our_rules_and_a_late_start_is_not_dropped(tmp_path):
    root = ET.fromstring(es.schedule_list([job(start=NOW + 900), job("late", start=NOW - 900, guide=False)], tmp_path, "P", NOW))
    first, late = root.findall("Job")
    assert float(first.findtext("Coordinates/J2000RA")) == pytest.approx(23.46 / 15)
    assert first.find("StartupCondition/Condition").text == "At" and late.find("StartupCondition/Condition").text == "ASAP"
    assert [c.text for c in first.iter("Constraint")] == ["MinimumAltitude", "EnforceArtificialHorizon"]
    assert first.find("CompletionCondition/Condition").text == "Sequence"
    assert float(first.findtext("PositionAngle")) < -180          # KStars takes anything from there up as an angle to turn to
    assert [s.text for s in late.iter("Step")] == ["Track", "Focus", "Align"]
    assert root.find("StartupProcedure").get("enabled") == root.find("ShutdownProcedure").get("enabled") == "false"
    assert es.SETTINGS["SchedulerWeather"] == es.SETTINGS["StopEkosAfterShutdown"] == es.SETTINGS["PreemptiveShutdown"] == "false"


def test_our_steps_become_jobs_and_what_is_not_ekos_work_stays_ours():
    steps = [("SN", "./scripts/shoot.py NGC-3310 --exposure 16 --gain 800 --filter L --guide --accepted 135 --minutes 75"),
             ("Ha and SII", "./scripts/shoot.py IC405 --blocks Ha:150,SII:140 --exposure 120 --gain 800 --dither 5 --no-refocus"),
             ("novae", "./scripts/patrol.py m31-novae"), ("auto", "./scripts/shoot.py X --exposure auto --filter L")]
    plan = {"steps": [{"label": a, "id": a, "minutes": 60, "status": "queued", "command": c.split()} for a, c in steps]
            + [{"label": "done", "status": "done", "command": steps[0][1].split()}]}
    jobs, ours = es.from_schedule(plan, lambda name: {"ra": 10, "dec": 20}, NOW)
    assert [j["name"] for j in jobs] == ["SN", "Ha and SII"] and [label for label, _ in ours] == ["novae", "auto"]
    assert jobs[0]["frames"] == [{"filter": "L", "exposure": 16, "gain": 800, "count": 135, "dither": -1}]
    assert [(f["filter"], f["count"]) for f in jobs[1]["frames"]] == [("Ha", 75), ("SII", 70)]
    assert jobs[0]["guide"] and jobs[0]["focus"] and not jobs[1]["guide"] and not jobs[1]["focus"]


@pytest.fixture
def ekos(monkeypatch):
    """The Scheduler as far as Night sees it."""
    class Fake:
        said, state, log = [], es.IDLE, []

        def call(self, method, *args):
            self.said.append(method)
            self.state = {"start": es.RUNNING, "stop": es.IDLE}.get(method, self.state)
            return True
    fake = Fake()
    monkeypatch.setattr(es, "call", fake.call)
    monkeypatch.setattr(es, "status", lambda: fake.state)
    monkeypatch.setattr(es, "jobs_now", lambda: [])
    monkeypatch.setattr(es, "prop", lambda name: fake.log)
    monkeypatch.setattr(ekoscapture, "status", lambda: ekoscapture.IDLE)
    return fake


def frame(folder, n, level):
    fits.writeto(folder / f"Light_{n:03}.fits", np.full((2, 2), level, "f4"),
                 fits.Header({"FILTER": "L", "EXPTIME": 4.0}))


def asked(night, which):
    return ET.parse(es.sequence_file(night.folder, which)).findtext("Job/Count")


def night_of(folder, jobs, **more):
    return es.Night(folder, jobs, lambda name: lambda path, header, pixels: pixels[0, 0] > 0, say=lambda text: None, **more)


def test_a_frame_turned_down_is_asked_for_again_and_a_new_session_knows_it(tmp_path, ekos):
    one = job()
    night = night_of(tmp_path, [one])
    assert night.submit() and asked(night, one) == "3"
    for n, level in enumerate((1, 0, 1)):
        frame(night.frames(one), n, level)
    assert night.look() == 3 and asked(night, one) == "4" and night.owed(one) == {"L 4": 1}
    again = night_of(tmp_path, None)
    assert again.owed(one) == {"L 4": 1} and again.look() == 0
    frame(night.frames(one), 3, 1)
    ekos.state, ekos.log = es.IDLE, ENDED
    assert not again.step() and not again.due()


def test_a_better_target_goes_first_and_the_rest_is_kept(tmp_path, ekos):
    night = night_of(tmp_path, [job("a"), job("b")])
    night.submit()
    ekos.said.clear()
    night.put_first(job("nova"))
    assert ekos.said == ["stop", "loadScheduler", "start"]
    assert [j.findtext("Name") for j in ET.parse(tmp_path / "night.esl").findall("Job")] == ["nova", "a", "b"]


def test_cloud_stops_it_once_and_it_goes_on_after(tmp_path, ekos):
    sky = ["clear", "cloud", "cloud", "clear"]
    night = night_of(tmp_path, [job()], sky=lambda: sky.pop(0))
    night.submit()
    ekos.said.clear()
    assert all(night.step() for _ in range(4))
    assert ekos.said == ["stop", "loadScheduler", "start"]


def test_a_target_whose_time_is_over_is_left_out_and_nothing_good_ends_the_asking(tmp_path, ekos):
    night = night_of(tmp_path, [job("over", until=1)])
    assert not night.submit() and ekos.said == []
    night = night_of(tmp_path / "b", [job()])
    night.submit()
    for _ in range(es.PASSES):
        ekos.state, ekos.log = es.IDLE, ENDED
        assert night.step()
    ekos.state, ekos.log = es.IDLE, ENDED
    assert not night.step()


def test_a_target_ekos_calls_complete_but_short_of_good_frames_goes_on_once(tmp_path, ekos, monkeypatch):
    night = night_of(tmp_path, [job("a"), job("b")])
    night.submit()
    monkeypatch.setattr(es, "jobs_now", lambda: [{"name": "a", "state": es.COMPLETE}, {"name": "b", "state": es.BUSY}])
    ekos.said.clear()
    assert night.step() and ekos.said == ["stop", "loadScheduler", "start"]
    assert night.step() and len(ekos.said) == 3         # no good frame since: the other target has its turn


def test_a_target_worked_on_with_no_frame_coming_is_given_again(tmp_path, ekos, monkeypatch):
    night = night_of(tmp_path, [job("a")], stall=0)
    night.submit()
    monkeypatch.setattr(es, "jobs_now", lambda: [{"name": "a", "state": es.BUSY}])
    ekos.said.clear()
    assert night.step() and ekos.said == []             # its exposure is not over
    night.moved -= 5
    assert night.step() and ekos.said == ["stop", "loadScheduler", "start"]
    for _ in range(es.PASSES):
        night.moved -= 5
        more = night.step()
    assert not more and ekos.state == es.IDLE


def test_a_stop_in_ekos_is_a_persons_and_holds_for_every_session_until_it_is_cleared(tmp_path, ekos):
    night = night_of(tmp_path, [job("a"), job("b")])
    night.submit()
    ekos.state, ekos.log = es.IDLE, ["T Job 'a' has not been processed upon scheduler stop, marking aborted.", "T Scheduler started.",
                                     "T Shutdown complete."]            # the end of an earlier run is not this one's
    ekos.said.clear()
    assert not night.step() and "start" not in ekos.said
    again = night_of(tmp_path, None)
    assert not again.submit() and not again.put_first(job("nova")) and not again.step() and "start" not in ekos.said
    assert "stopped in Ekos" in again.stopped()
    again.clear()
    assert again.submit() and ekos.said[-1] == "start"


def test_a_stop_by_command_reaches_a_running_night_under_cloud_too(tmp_path, ekos):
    night = night_of(tmp_path, [job()], sky=lambda: "cloud")
    night.submit()
    assert night.step() and night.held
    es.mark(tmp_path).write_text("asked for by command\n")
    night.sky = lambda: "clear"
    ekos.said.clear()
    assert not night.step() and "start" not in ekos.said


def test_devices_ekos_could_not_connect_are_tried_again(tmp_path, ekos):
    night = night_of(tmp_path, [job()])
    night.submit()
    ekos.state, ekos.log = es.IDLE, ["T Job 'a' has not been processed", "T One or more INDI devices timed out. Check INDI control panel for details.",
                                     "T Scheduler started."]
    assert night.step() and not night.stopped()


@pytest.mark.parametrize("when", ["stop", "loadScheduler", "start"])
def test_a_stop_that_comes_while_the_list_is_given_leaves_it_stopped(tmp_path, ekos, monkeypatch, when):
    night = night_of(tmp_path, [job()])
    night.submit()
    ekos.said.clear()

    def call(method, *args):
        if method == when and not night.stopped():
            es.mark(tmp_path).write_text("asked for by command\n")       # Ekos idle: its own stop does nothing
        return ekos.call(method, *args)
    monkeypatch.setattr(es, "call", call)
    assert not night.submit() and ekos.state == es.IDLE
    assert ("start" in ekos.said) == (when == "start")


def test_a_night_is_stopped_by_command_with_no_kstars_open(tmp_path, monkeypatch, capsys):
    """And none is opened for it: D-Bus would start one for a call to its name."""
    (tmp_path / "night.json").write_text("{}")

    def absent():
        assert es.mark(tmp_path).exists()           # the word is kept before Ekos is asked
        raise es.ekos.Absent("KStars is not open")
    monkeypatch.setattr(es.ekos, "owner", absent)
    monkeypatch.setattr(es.sys, "argv", ["ekosscheduler.py", "stop", str(tmp_path)])
    es.main()
    assert "stopped" in capsys.readouterr().out


def test_guide_frames_with_the_star_lost_are_counted(tmp_path):
    (tmp_path / "PHD2_GuideLog_5_2026-12-29_010000.txt").write_text('1,1.0,"DROP",,\n')
    (tmp_path / "PHD2_GuideLog_5_2026-12-29_020000.txt").write_text(
        'Frame,Time,mount\n1,1.0,"Mount",0.1\n2,2.0,"DROP",,,"Star lost - low mass"\nINFO: SET LOCK POSITION\n3,3.0,"Mount",0.1\n')
    assert es.guide_frames(tmp_path) == (3, 1)


def test_a_frame_of_another_filter_or_exposure_than_asked_is_turned_down_and_asked_for_again(tmp_path, ekos):
    one = job()
    night = night_of(tmp_path, [one])
    night.submit()
    for n, (band, took) in enumerate((("L", 4.0), ("R", 4.0), ("L", 1.0))):        # the second: the wheel had moved by itself
        fits.writeto(night.frames(one) / f"Light_L_4_secs_{n:03}.fits", np.ones((2, 2), "f4"), fits.Header({"FILTER": band, "EXPTIME": took}))
    assert night.look() == 3 and night.owed(one) == {"L 4": 2} and asked(night, one) == "5"


# --- the real telescope ---

SITE = {"latitude": 55.0, "longitude": -6.5, "elevation": 50}


def at(hours, dec=30.0):
    """A target this many hours west of the meridian at NOW."""
    import mount
    from astropy.time import Time
    zero = mount.where({"ra": 0.0, "dec": dec}, SITE, Time(NOW, format="unix"))[0]
    return dict(job("t"), ra=(zero - hours * 15) % 360, dec=dec)


def test_a_target_is_taken_only_while_the_mount_may_follow_it(monkeypatch):
    import mount
    monkeypatch.setattr(mount, "max_hour_angle", lambda: 6.0)
    whole, _ = es.within(at(0), SITE, NOW + 3600, NOW, skyline=False)
    assert whole["until"] == NOW + 3600 and whole["start"] is None          # at once, to the end
    short, _ = es.within(at(4), SITE, NOW + 6 * 3600, NOW, skyline=False)
    assert 1.4 * 3600 <= short["until"] - NOW <= 2 * 3600                   # a quarter hour inside 6 h from the meridian
    later, _ = es.within(at(-7), SITE, NOW + 6 * 3600, NOW, skyline=False)
    assert later["start"] - NOW >= 1.2 * 3600
    assert es.within(at(0, dec=-30), SITE, NOW + 3600, NOW, skyline=False)[0] is None
    assert es.within(dict(at(0), until=NOW - 1), SITE, NOW + 3600, NOW, skyline=False) == (None, "its time is over")


def test_the_dark_is_this_nights_or_the_next():
    from datetime import UTC, datetime
    for hour, day in ((23, 30), (12, 30)):
        begin, end = es.dark(SITE, datetime(2026, 12, day, hour, tzinfo=UTC).timestamp())
        begin, end = (datetime.fromtimestamp(t, UTC) for t in (begin, end))
        assert begin.hour == (23 if hour == 23 else 18) or hour == 12 and begin.hour == 17
        assert (end.day, end.hour) in ((31, 6), (31, 7))


class Scope:
    def __init__(self, hour_angle, dec=40.0):
        import types
        self.hour_angle, self.dec, self.moving, self.s = hour_angle, dec, False, types.SimpleNamespace()

    def still_allowed(self):
        pass

    def slewing(self):
        return self.moving

    def radec(self):
        return -self.hour_angle, self.dec           # with the sidereal time taken as 0


@pytest.fixture
def watched(monkeypatch):
    import mount
    monkeypatch.setattr(mount, "true_sidereal", lambda site: 0.0)
    monkeypatch.setattr(mount, "max_hour_angle", lambda: 6.0)
    monkeypatch.setattr(es, "WATCH_S", 0)

    def made(*where):
        scope = Scope(*where)
        return scope, es.Watch(scope, SITE)
    return made


@pytest.mark.parametrize("where, word", [((95, 60), "HOUR"), ((60, -10), "ALTITUDE")])
def test_a_mount_past_its_limits_ends_the_night_on_the_second_look(watched, ekos, where, word):
    from interface import Refusal
    scope, watch = watched(*where)
    scope.moving = True
    watch(None)
    watch(None)                     # on its way: the driver's own limits have that
    scope.moving = False
    watch(None)
    with pytest.raises(Refusal) as why:
        watch(None)
    assert word in why.value.code_name


def test_the_pole_is_no_limit_and_a_target_past_the_meridian_is_given_again_once(watched, ekos, monkeypatch):
    scope, watch = watched(100, 89)
    watch(None)
    watch(None)
    ekos.state, given = es.RUNNING, []
    night = type("N", (), {"say": lambda self, text: None, "submit": lambda self: given.append(1)})()
    monkeypatch.setattr(es, "jobs_now", lambda: [{"name": "a", "state": es.BUSY}])
    monkeypatch.setattr(ekoscapture, "status", lambda: ekoscapture.CAPTURING)
    scope.dec = 40
    for hour_angle in (-0.2, 0.2, 0.6, 0.7):
        scope.hour_angle = hour_angle
        watch(night)
    assert given == [1]
    es.Watch.__call__(es.Watch(scope, SITE), night)     # begun past it: nothing to do
    assert given == [1]


def test_a_night_on_the_sky_is_never_given_up_but_not_asked_for_without_pause(tmp_path, ekos):
    night = night_of(tmp_path, [job()], all_night=True)
    ekos.log = ENDED
    assert night.submit()
    for _ in range(es.PASSES + 5):
        ekos.state = es.IDLE
        assert night.step()
    assert night.passes == es.PASSES
    night.asked -= es.RETRY_S
    assert night.step() and night.passes == es.PASSES + 1


def test_a_driver_without_our_limits_is_refused(monkeypatch):
    import mount
    from interface import Refusal
    monkeypatch.setattr(mount, "max_hour_angle", lambda: 7.5)
    held = {"HOUR_ANGLE": 7.5, "SUN_DISTANCE": 40, "HORIZONLIMITSLIMITGOTOENABLE": "On"}

    class Client:
        def pump(self, seconds):
            pass

        def get(self, device, name, element):
            return held.get(element)
    scope = Scope(0)
    scope.s.c = Client()
    es.limits_in_the_driver(scope)
    for element, wrong in (("HOUR_ANGLE", None), ("HOUR_ANGLE", 0), ("HOUR_ANGLE", 12), ("SUN_DISTANCE", 0), ("HORIZONLIMITSLIMITGOTOENABLE", "Off")):
        was, held[element] = held[element], wrong
        with pytest.raises(Refusal):
            es.limits_in_the_driver(scope)
        held[element] = was


def test_the_nights_profile_has_phd2_the_wheel_and_the_rigs_focus(tmp_path, monkeypatch):
    import json
    import sqlite3

    import config
    import ekos as real
    import ekosmount
    import filters
    inside = tmp_path / ".var/app/org.kde.kstars"
    (inside / "data/kstars").mkdir(parents=True)
    (inside / "config").mkdir()
    db = sqlite3.connect(inside / "data/kstars/userdb.sqlite")
    for made in ("profile (id integer primary key, name, guidertype, guiderhost, guiderport)", "driver (label, role, profile)",
                 "opticaltrains (id integer primary key, profile, focuser, filterwheel, guider)", "opticaltrainsettings (opticaltrain, settings)",
                 "filter (Vendor, Model, Type, Color, Offset, UseAutoFocus)"):
        db.execute(f"create table {made}")
    for n, name in enumerate((real.PROFILE, ekosmount.PROFILE), 1):
        db.execute("insert into profile (id, name, guidertype) values (?, ?, 0)", (n, name))
        db.execute("insert into opticaltrains (id, profile) values (?, ?)", (n + 10, n))
    db.execute("insert into opticaltrainsettings values (11, ?)", (json.dumps({"1": {"focusThreshold": 150}}).encode(),))
    db.commit()
    monkeypatch.setattr(filters, "offset_of", lambda band: (None, "none") if band == "Ha" else (2.4, None))
    monkeypatch.setattr(config, "hardware", lambda: {"focuser": {"indi_scale": -3.125}})
    es.equip(tmp_path, "Altair", "Focuser", "SX Wheel", ["L", "Ha"], "127.0.0.1:4400", 1.26)
    assert db.execute("select guidertype, guiderport from profile order by id").fetchall() == [(0, None), (1, 4400)]
    focus = json.loads(db.execute("select settings from opticaltrainsettings where opticaltrain=12").fetchone()[0])["1"]
    assert focus["focusThreshold"] == 150 and focus["focusFilter"] == "L" and focus["focusTicks"] == real.SETTINGS["focusTicks"]
    assert db.execute("select Color, Offset, UseAutoFocus from filter").fetchall() == [("L", -8, 0), ("Ha", 0, 1)]
    written = (inside / "config/kstarsrc").read_text()
    assert "GuideAutoStar=true" in written and "ExecuteMeridianFlip=false" in written and "SchedulerWeather=false" in written


def test_the_night_end_and_the_sky_gate_know_it(monkeypatch):
    import mount
    import schedule
    monkeypatch.setattr(schedule, "driving", lambda line: False)
    monkeypatch.setattr(mount, "owner", lambda: {"what": "Ekos's Scheduler"})
    assert schedule.busy()
    monkeypatch.setattr(mount, "owner", lambda: None)
    assert not schedule.busy()
    assert schedule.is_sky_step({"command": ["./ty", "ekosscheduler", "night", "cache/ekosscheduler/tonight"]})
