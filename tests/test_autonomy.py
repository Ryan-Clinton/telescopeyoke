"""What goes on without a person: a standing arming, a night that lost its runner, a pause through cloud, and the checks that need nobody."""
import subprocess
import sys
import time
from pathlib import Path

import pytest

import interface
import kitwatch
import mount
import moved
import nightorder
import schedule
from test_nightorder import night  # noqa: F401


@pytest.fixture
def outside(night, monkeypatch):  # noqa: F811
    where = {"state": "out"}
    monkeypatch.setattr(kitwatch, "status", lambda: where)
    return where


def test_a_standing_arming_lasts_until_it_is_turned_off(outside, monkeypatch):
    import jobs
    nightorder.arm(standing=True)
    later = time.time() + 40 * 86400
    monkeypatch.setattr(schedule, "night_ended_since", lambda t: True)
    monkeypatch.setattr(jobs, "boot_id", lambda: "another start")
    assert nightorder.unarmed(later) is None and nightorder.state(later)["armed_standing"] and nightorder.state(later)["armed_until"] is None
    outside["state"] = "in"
    assert "not recorded outside" in nightorder.unarmed(later)          # indoors nothing moves
    outside["state"] = "out"
    nightorder.disarm()
    assert "has not been armed" in nightorder.unarmed(later)


def test_a_standing_arming_is_whole(outside):
    for more in ({"until": "06:00"}, {"indoors": True}, {"trial": True}):
        with pytest.raises(interface.Refusal):
            nightorder.arm(standing=True, **more)


def test_a_plan_does_not_go_stale(night):  # noqa: F811
    plan = nightorder.prepare({"targets": [{"target": "M31", "minutes": 1}] * 40}, now=time.time() - 30 * 86400)
    assert len(plan["targets"]) == 40 and nightorder.kept_plan(plan["plan"], time.time())


def lost(monkeypatch, status="running"):
    steps = [{"id": "M31", "label": "M31", "minutes": 60, "command": ["./ty", "shoot", "M31"], "status": status, "pid": 999999, "started": time.time() - 600,
              "finished": time.time() if status == "failed" else None},
             {"id": "M33", "label": "M33", "minutes": 60, "command": ["./ty", "shoot", "M33"], "status": "queued"}]
    schedule.save({"steps": steps})
    nightorder.records.write(nightorder.RUNNING, {"plan": "0" * 10, "started": time.time() - 3600, "by": "a chat"})
    monkeypatch.setattr(schedule, "runner", lambda: None)
    monkeypatch.setattr(schedule, "alive", lambda pid: False)
    monkeypatch.setattr(moved, "doubt", lambda: None)
    monkeypatch.setattr(mount, "motion_locked", lambda: None)
    monkeypatch.setattr(mount, "owner", lambda: None)
    monkeypatch.setattr(schedule, "busy", lambda: False)
    monkeypatch.setattr(schedule, "in_the_dark", lambda t: True)
    monkeypatch.setattr(nightorder, "looked_after", lambda: None)


TRACKS = {"state": "tracking"}


def twice(launch, look=lambda: TRACKS, later=600):
    """The guard's two looks."""
    first = nightorder.recover(launch=launch, look=look)
    return first, nightorder.recover(now=time.time() + later, launch=launch, look=look)


@pytest.mark.parametrize("arming", [{"until": "23:59"}, {"standing": True}])
def test_a_restart_that_closed_nina_is_told_whatever_the_arming(outside, night, monkeypatch, arming):  # noqa: F811
    """Nothing here can stop N.I.N.A.'s mount while it is closed: its person is told so, once, and no night is begun on it."""
    lost(monkeypatch)
    nightorder.arm(**arming)
    monkeypatch.setattr(nightorder, "through_nina", lambda: True)
    monkeypatch.setattr("jobs.boot_id", lambda: "after the restart")        # which ends an arming for one night
    started = lambda *words, **more: pytest.fail("started")
    assert twice(started, look=lambda: None) == (False, False)
    nightorder.recover(now=time.time() + 1300, launch=started, look=lambda: None)
    assert sum("may still be TRACKING" in words for words in night["told"]) == 1
    on = nightorder.records.read(nightorder.RUNNING)
    state, why = nightorder.phase_of(on, on, schedule.load()["steps"])
    assert state == "failed" and "may still be TRACKING" in why           # and not "somebody asked"


def test_resumed_by_hand_after_a_restart_the_lost_target_goes_first(outside, night, monkeypatch):  # noqa: F811
    lost(monkeypatch)
    nightorder.arm(standing=True)
    begun = []
    said = nightorder.resume("a chat", launch=lambda *words, **more: begun.append(words))["said"]
    assert [s["label"] for s in schedule.load()["steps"] if s["status"] == "queued"] == ["M31 (again)", "M33"]
    assert begun == [("schedule", "schedule", "run")] and "M31 again first" in said


def test_a_night_that_lost_its_runner_goes_on(outside, night, monkeypatch):  # noqa: F811
    lost(monkeypatch)
    begun = []
    launch = lambda *words, **more: begun.append(words)
    nightorder.arm("23:59")
    assert twice(launch) == (False, False)                              # for one night's arming, a restart ends it
    nightorder.arm(standing=True)
    monkeypatch.setattr(nightorder, "ready", lambda: False)
    assert twice(launch) == (False, True) and begun == [("schedule", "schedule", "run")]
    queued = lambda: [s["label"] for s in schedule.load()["steps"] if s["status"] == "queued"]
    assert queued() == ["Setup", "M31 (again)", "M33"]
    # it did not come up: tried again, with nothing queued twice, and given up in the end, said once
    for n in range(1, 12):
        nightorder.recover(now=time.time() + 600 + n * 1900, launch=launch, look=lambda: TRACKS)
    assert len(begun) == nightorder.RECOVERIES and queued() == ["Setup", "M31 (again)", "M33"]
    assert sum("does not go on by itself" in words for words in night["told"]) == 1


@pytest.mark.parametrize("why, told", [("failed", False), ("doubt", True), ("lock", True), ("in", True), ("at home", True), ("silent", True), ("day", True),
                                       ("parking", False), ("held", False)])
def test_and_not_when_something_is_wrong_or_somebody_stopped_it(outside, night, monkeypatch, why, told):  # noqa: F811
    lost(monkeypatch, "failed" if why == "failed" else "running")
    nightorder.arm(standing=True)
    look = {"at home": lambda: {"state": "stopped"}, "silent": lambda: None}.get(why, lambda: TRACKS)
    if why == "doubt":
        monkeypatch.setattr(moved, "doubt", lambda: "since 01:00: it slipped")
    if why == "lock":
        monkeypatch.setattr(mount, "motion_locked", lambda: "a cable")
    if why == "in":
        outside["state"] = "in"
    if why == "day":
        monkeypatch.setattr(schedule, "in_the_dark", lambda t: False)
    if why == "parking":
        monkeypatch.setattr(nightorder, "homing", lambda: "park")
    if why == "held":
        monkeypatch.setattr(mount, "owner", lambda: {"pid": 1})
    night["told"].clear()
    twice(lambda *a, **k: pytest.fail("started"), look)
    assert any("does not go on by itself" in words for words in night["told"]) == told


@pytest.mark.parametrize("since", ["a step began", "it was seen up"])
def test_a_night_gone_on_with_and_then_stopped_stays_stopped(outside, night, monkeypatch, since):  # noqa: F811
    lost(monkeypatch)
    nightorder.arm(standing=True)
    assert twice(lambda *a, **k: None) == (False, True)
    book = schedule.load()
    again = next(s for s in book["steps"] if s["status"] == "queued")
    if since == "a step began":
        schedule.mark_id(again["id"], status="failed", started=time.time() + 700, exit=1)
    else:
        with monkeypatch.context() as up:
            up.setattr(nightorder, "current", lambda now=None: nightorder.records.read(nightorder.RUNNING))
            nightorder.recover(now=time.time() + 1200, look=lambda: TRACKS)
    for hours in (1, 2):
        assert not nightorder.recover(now=time.time() + hours * 3600, launch=lambda *a, **k: pytest.fail("started"), look=lambda: TRACKS)


def test_the_wait_starts_once_nothing_uses_the_telescope(outside, night, monkeypatch):  # noqa: F811
    lost(monkeypatch)
    nightorder.arm(standing=True)
    begun, busy, now = [], [True], time.time()
    monkeypatch.setattr(schedule, "busy", lambda: busy[0])
    look = lambda minutes: nightorder.recover(now=now + minutes * 60, launch=lambda *a, **k: begun.append(a), look=lambda: TRACKS)
    assert not look(0) and not look(10)
    busy[0] = False
    assert not look(20) and look(30) and len(begun) == 1


def test_going_on_by_hand_forgets_an_earlier_loss():
    assert nightorder.whole({"started": 1, "lost_at": 2, "given_up": "x", "going_on": True, "recovered": [3]}) == {"started": 1, "recovered": [3]}


def test_putting_the_kit_away_ends_a_nights_arming_and_not_a_standing_one(outside):
    nightorder.arm("23:59")
    nightorder.put_away()
    assert nightorder.unarmed()
    nightorder.arm(standing=True)
    nightorder.put_away()
    assert nightorder.unarmed() is None


def test_a_chat_that_brings_a_standing_arming_into_force_is_told_of(outside, night):  # noqa: F811
    import chattools
    chattools.allowed("record_where_telescope_is", {"where": "outside"})
    assert not any("recorded the telescope as outside" in words for words in night["told"])
    nightorder.arm(standing=True)
    chattools.allowed("record_where_telescope_is", {"where": "outside"})
    assert any("recorded the telescope as outside" in words for words in night["told"])


def test_a_pause_lasts_the_night(monkeypatch):
    dark = [True]
    monkeypatch.setattr(schedule, "in_the_dark", lambda t: dark[0])
    evening = time.mktime((2026, 12, 31, 19, 0, 0, 0, 0, 0))
    assert not schedule.pause_over(evening, evening + 7 * 3600)          # cloud till two
    dark[0] = False
    assert not schedule.pause_over(evening - 4 * 3600, evening - 3600)   # paused by day, before the night
    assert schedule.pause_over(evening, evening + 13.9 * 3600)           # eight in the morning, light
    dark[0] = True
    assert schedule.pause_over(evening, evening + 17 * 3600)             # whatever the Sun is taken to be doing


@pytest.mark.parametrize("said, most", [(None, 6), (7.5, 7.5), (4, 4), (11, 7.5), (True, 6), ("7", 6), (-1, 6)])
def test_how_far_round_is_this_mounts_own(monkeypatch, said, most):
    monkeypatch.setattr(mount.config, "DEMO", False)
    monkeypatch.setattr(mount.config, "hardware", lambda: {"mount": {} if said is None else {"hour_angle_measured": said}})
    mount.max_hour_angle.cache_clear()
    try:
        assert mount.max_hour_angle() == most
    finally:
        mount.max_hour_angle.cache_clear()


def test_the_way_to_a_place_keeps_off_the_sun():
    begin, end = (-60.0, 20.0), (0.0, 20.0)
    assert mount.nearest_on_the_way(begin, end, (-30.0, 20.0)) < 1
    assert mount.nearest_on_the_way(begin, end, (-30.0, -20.0)) > 35
    assert mount.apart((0.0, 100.0), (180.0, 80.0)) < 0.01               # over the pole is the other side of the sky


def test_the_way_from_the_west_side_below_the_equator(monkeypatch):
    """Hour angle +30, Dec -18 (the axis at 198) to Dec +64: the Sun at Dec +23 is on the way."""
    monkeypatch.setattr(mount, "sun_place", lambda site: (30.0, 23.0))
    tube = Tube((mount.MERIDIAN_RA_AXIS + 30 - 180, 198.0), None)
    with pytest.raises(interface.Refusal, match="The way there"):
        mount.Mount.clear_of_sun(tube, 30.0, 64.0, {})
    mount.Mount.clear_of_sun(Tube((mount.MERIDIAN_RA_AXIS + 30 - 180, 110.0), None), 30.0, 64.0, {})      # from Dec +70, away from it
    monkeypatch.setattr(mount, "sun_place", lambda site: None)
    mount.Mount.clear_of_sun(tube, 30.0, 64.0, {})                      # and by night nothing is asked


@pytest.mark.parametrize("more, settled", [({}, True), ({"stuck": True, "turned": 0.4}, False), ({"stuck": True}, False), ({"stuck": True, "turned": 15}, True)])
def test_the_stars_do_not_say_that_it_turns(monkeypatch, tmp_path, more, settled):
    monkeypatch.setattr(moved, "SUSPECT", tmp_path / "suspect.json")
    moved.suspect("something", **more)
    assert moved.stars_settle(2.0) == settled and "something" in moved.doubt()


class Tube:
    unsolved = None

    def __init__(self, axes, sees):
        self.where_it_is, self.sees, self.said = axes, sees, []

    def axes(self):
        return self.where_it_is

    def where_really(self, ra, dec, radius):
        return self.sees and {"when": None}

    def say(self, words):
        self.said.append(words)


@pytest.mark.parametrize("axes, sees, over", [((60.0, 40.0), (-30.5, 40.4), True), ((60.0, 40.0), (-30.0, 90.0 - 45), False), ((60.0, 40.0), (20.0, 40.0), False),
                                              ((-45.0, 140.0), (45.2, 40.0), True)])
def test_a_doubt_is_settled_by_the_stars(monkeypatch, axes, sees, over):
    ended = []
    monkeypatch.setattr(mount, "true_sidereal", lambda site: 100.0)
    monkeypatch.setattr(mount, "where", lambda found, site, when: (*sees, 50.0))
    monkeypatch.setattr(moved, "log", lambda entry: None)
    monkeypatch.setattr(moved, "cleared", lambda how: ended.append(how) or True)
    monkeypatch.setattr(moved, "stars_settle", lambda within: True)
    tube = Tube(axes, sees)
    mount.Mount.confirm(tube, {})
    assert bool(ended) == over and ("WRONG" in tube.said[0]) != over


def test_a_doubt_stands_with_no_stars_or_at_the_pole(monkeypatch):
    monkeypatch.setattr(mount, "true_sidereal", lambda site: 100.0)
    monkeypatch.setattr(moved, "cleared", lambda how: pytest.fail("ended"))
    for axes in ((60.0, 40.0), (0.0, 90.0)):
        with pytest.raises(interface.Refusal):
            mount.Mount.confirm(Tube(axes, None), {})


def test_windows_has_the_same_guard(monkeypatch, tmp_path):
    ran = []
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setattr(schedule, "GUARDED", tmp_path / "guard.ran")
    task = subprocess.CompletedProcess([], 0, "<Task><Settings><Enabled>true</Enabled></Settings></Task>".encode("utf-16"), b"")
    monkeypatch.setattr(schedule.guard_fault_windows, "__defaults__", (None, lambda words, **k: task))
    schedule.install_windows(lambda *_: None, lambda words, **k: ran.append(words) or subprocess.CompletedProcess(words, 0, "", ""), wait=0)
    assert ran[0][:2] == ["schtasks", "/Create"] and ran[0][ran[0].index("/MO") + 1] == "10" and ran[0][-1].endswith("guard")
    assert schedule.guard_fault() == "it has never run"
    schedule.guarded(lambda: "not morning")
    assert schedule.guard_fault() is None
    assert schedule.guard_fault_windows(time.time() + 3600)
    task.stdout = "<Task><Settings><Enabled>false</Enabled></Settings></Task>".encode("utf-16")
    assert "turned off" in schedule.guard_fault()
    task.returncode = 1
    assert "no task" in schedule.guard_fault()


def test_the_local_server_acts_only_once_permitted(night, monkeypatch, capsys):  # noqa: F811
    import io
    import json
    import chatlink
    import mcp_server
    monkeypatch.setattr(chatlink, "hands_off", lambda: None)
    monkeypatch.setattr(chatlink, "note", lambda row: None)
    asked = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/list"}) + "\n"

    def names():
        monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}) + "\n" + asked))
        mcp_server.main()
        lines = capsys.readouterr().out.splitlines()
        assert len(lines) == 1
        return {t["name"] for t in json.loads(lines[0])["result"]["tools"]}
    monkeypatch.setattr(chatlink, "runs_a_night", lambda link: False)
    assert "start_night" not in names()
    monkeypatch.setattr(chatlink, "runs_a_night", lambda link: link == "local")
    assert {"start_night", "go_to", "confirm_pointing"} <= names()


@pytest.mark.skipif(not Path("/proc/self/stat").exists(), reason="Linux")
def test_a_program_that_has_ended_is_not_running_though_nobody_has_collected_it():
    import subprocess

    import host
    one = subprocess.Popen(["sleep", "30"])
    assert host.alive(one.pid)
    one.kill()
    end = time.time() + 5
    while host.alive(one.pid) and time.time() < end:
        time.sleep(0.02)
    assert one.returncode is None and not host.alive(one.pid)       # not yet waited for
    one.wait()


def test_the_guard_put_in_on_windows_waits_for_its_first_run(monkeypatch, tmp_path):
    monkeypatch.setattr(schedule, "GUARDED", tmp_path / "guard.ran")
    said = []

    def run(words, works=True, **_):
        if works and "/Run" in words:
            schedule.GUARDED.write_text("1")
        return subprocess.CompletedProcess(words, 0, "", "")
    schedule.install_windows(said.append, lambda words, **k: run(words, works=False), wait=0)
    assert "has not finished" in said[0]
    said.clear()
    schedule.install_windows(said.append, run)
    assert len(said) == 1 and "every 10 minutes" in said[0]
