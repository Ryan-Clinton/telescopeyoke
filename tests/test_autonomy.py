"""What goes on without a person: a standing arming, a night that lost its runner, a pause through cloud, and the checks that need nobody."""
import subprocess
import sys
import time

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
    monkeypatch.setattr(nightorder, "looked_after", lambda: None)


def test_a_night_that_lost_its_runner_goes_on(outside, monkeypatch):
    lost(monkeypatch)
    begun = []
    launch = lambda *words, **more: begun.append(words)
    nightorder.arm("23:59")
    assert not nightorder.recover(launch=launch)                        # for one night's arming, a restart ends it
    nightorder.arm(standing=True)
    monkeypatch.setattr(nightorder, "ready", lambda: False)
    assert nightorder.recover(launch=launch) and begun == [("schedule", "schedule", "run")]
    left = [s["label"] for s in schedule.load()["steps"] if s["status"] == "queued"]
    assert left == ["Setup", "M31 (again)", "M33"]
    assert not nightorder.recover(now=time.time() + 120, launch=launch)      # not again at once


@pytest.mark.parametrize("why", ["failed", "doubt", "lock", "in"])
def test_and_not_when_something_is_wrong_or_somebody_stopped_it(outside, monkeypatch, why):
    lost(monkeypatch, "failed" if why == "failed" else "running")
    nightorder.arm(standing=True)
    if why == "doubt":
        monkeypatch.setattr(moved, "doubt", lambda: "since 01:00: it slipped")
    if why == "lock":
        monkeypatch.setattr(mount, "motion_locked", lambda: "a cable")
    if why == "in":
        outside["state"] = "in"
    assert not nightorder.recover(launch=lambda *a, **k: pytest.fail("started"))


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
    schedule.install_windows(lambda *_: None, lambda words, **k: ran.append(words) or subprocess.CompletedProcess(words, 0, "", ""))
    assert ran[0][:2] == ["schtasks", "/Create"] and ran[0][ran[0].index("/MO") + 1] == "10" and ran[0][-1].endswith("guard")
    assert schedule.guard_fault() == "it has never run"
    schedule.guarded(lambda: "not morning")
    assert schedule.guard_fault() is None
    assert schedule.guard_fault_windows(time.time() + 3600)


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
