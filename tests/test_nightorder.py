"""A night asked for by its targets (nightorder.py): who may start one, what a chat can put in it, and how it is held and ended."""
import json
import os
import subprocess
import time

import pytest

import chatlink
import interface
import jobs
import kitwatch
import mcp_server
import nightorder
import schedule


@pytest.fixture
def night(tmp_path, monkeypatch):
    """An armed night with a pretend launcher: what was launched, and what the phone was told."""
    kit = {"state": "out"}
    monkeypatch.setattr(kitwatch, "status", lambda path=None: kit)
    monkeypatch.setattr(jobs, "boot_id", lambda: kit.get("boot", "one"))
    for name, at in (("FOLDER", tmp_path), ("ARMED", tmp_path / "armed.json"), ("RUNNING", tmp_path / "running.json")):
        monkeypatch.setattr(nightorder, name, at)
    monkeypatch.setattr(schedule, "FILE", tmp_path / "schedule.json")
    monkeypatch.setattr(schedule, "NIGHTS", tmp_path / "nights")
    monkeypatch.setattr(schedule, "ENDED", tmp_path / "night.ended")
    monkeypatch.setattr(schedule, "RUNNER", tmp_path / "runner.pid")
    monkeypatch.setattr(schedule, "guard_fault", lambda: kit.get("guard"))
    monkeypatch.setattr(nightorder, "ready", lambda: False)
    monkeypatch.setattr(nightorder, "filters_here", lambda: ["L", "Ha"])
    monkeypatch.setattr(nightorder, "in_the_way", lambda targets, now: [])
    monkeypatch.setattr(jobs, "look_all", lambda now=None: kit.get("jobs", []))
    kit["told"], kit["launched"] = [], []
    monkeypatch.setattr(nightorder, "UP_S", 0)          # nothing really comes up here to be waited for
    monkeypatch.setattr(nightorder, "APPEAR_S", 0)
    monkeypatch.setattr(nightorder, "tell", kit["told"].append)
    kit["launch"] = lambda name, *words: kit["launched"].append(words)
    monkeypatch.setattr(nightorder, "away", kit["launch"])
    monkeypatch.setattr(nightorder, "looked_after", lambda: nightorder.watched(lambda *a, **k: {}))
    nightorder.arm((time.strftime("%H:%M", time.localtime(time.time() + 7200))))
    return kit


def plan(*targets):
    return nightorder.prepare({"targets": [{"target": t, "minutes": 60} for t in targets]})["plan"]


def begin(number, night):
    return nightorder.start(number, "a chat", launch=night["launch"])


def test_a_night_is_the_setup_the_targets_and_the_end(night):
    got = begin(plan("M33", "M31"), night)
    assert [s["what"] for s in got["running"]["steps"]] == ["Setup", "M33", "M31", "Night's end"]
    assert night["launched"] == [("schedule", "run")] and "a chat" in night["told"][0]
    assert nightorder.left() and not nightorder.left().get("closed")        # watched over from here, whatever becomes of the night
    assert schedule.is_end(schedule.load()["steps"][-1]) and schedule.is_setup(schedule.load()["steps"][0])


def test_started_twice_is_started_once(night):
    number = plan("M33")
    begin(number, night)
    assert begin(number, night)["already"] and len(night["launched"]) == 1
    with pytest.raises(interface.Refusal, match="Another plan"):
        begin(plan("M31"), night)


@pytest.mark.parametrize("change, why", [
    (lambda k: nightorder.disarm(), "not been armed"),
    (lambda k: k.update(state="in"), "not recorded outside"),
    (lambda k: k.update(boot="two"), "restarted"),
    (lambda k: schedule.ENDED.write_text(str(time.time() + 1)), "has ended"),
    (lambda k: nightorder.records.write(nightorder.ARMED, {"at": 1, "until": 2, "boot": "one"}), "run out"),
    (lambda k: nightorder.records.write(nightorder.ARMED, {"at": 1, "until": time.time() + 99, "boot": None}), "restarted")])
def test_not_armed_starts_nothing_and_still_stops_and_parks(night, change, why):
    number = plan("M33")
    change(night)
    with pytest.raises(interface.Refusal, match=why) as refused:
        begin(number, night)
    assert refused.value.code_name == "NOT_ARMED" and not night["launched"]
    nightorder.stop(launch=night["launch"])
    nightorder.park(launch=night["launch"])
    assert night["launched"] == [("schedule", "end"), ("emergency-park",)]


def test_a_night_is_not_started_over_a_run_still_going(night):
    """31 December 2026: a chat's run was still stacking when another chat started a night, whose first target failed at once."""
    night["jobs"] = [{"id": "J1", "name": "chat-image-target", "phase": "running", "command": "/x/ty shoot M37 --minutes 10"}]
    with pytest.raises(interface.Refusal, match="chat-image-target"):
        begin(plan("M33"), night)
    night["jobs"][0]["phase"] = "done"
    assert begin(plan("M33"), night)["already"] is False


def test_not_armed_with_the_kit_in(night):
    night["state"] = "in"
    with pytest.raises(interface.Refusal, match="not recorded outside"):
        nightorder.arm("07:00")


@pytest.mark.parametrize("one", [
    {"target": "--demo", "minutes": 60}, {"target": "M33; echo x", "minutes": 60}, {"target": "$(id)", "minutes": 60},
    {"target": ["M33"], "minutes": 60}, {"target": "M33", "minutes": "60 --hold"}, {"target": "M33", "minutes": 1e9},
    {"target": "M33", "minutes": True}, {"target": "M33", "minutes": float("nan")}, {"target": "M33", "minutes": 60, "filter": "--hold"},
    {"target": "Nowhere 12", "minutes": 60}, "M33", None])
def test_nothing_a_chat_gives_becomes_a_command(night, one):
    got = nightorder.prepare({"targets": [one]})
    assert got["plan"] is None and len(got["refused"]) == 1


def test_a_step_is_only_what_this_makes(night):
    number = nightorder.prepare({"targets": [{"target": "m33", "minutes": 90, "filter": "Ha", "command": ["echo"]}]})["plan"]
    begin(number, night)
    said = schedule.load()["steps"][1]["command"]
    assert said[0].endswith("shoot.py") and said[1:6] == ["M33", "--minutes", "90", "--filter", "Ha"] and "echo" not in said


@pytest.mark.parametrize("number", ["../../config", "0" * 10, None, 7])
def test_only_a_plan_it_made(night, number):
    with pytest.raises(interface.Refusal):
        begin(number, night)
    assert not night["launched"]


def test_a_plan_from_another_day_starts_and_is_judged_by_tonights_sky(night, monkeypatch):
    number = plan("M33")
    kept = nightorder.FOLDER / "plans" / f"{number}.json"
    nightorder.records.write(kept, dict(nightorder.records.read(kept), made=time.time() - 13 * 3600))
    monkeypatch.setattr(nightorder, "in_the_way", lambda targets, now: ["M33 is behind the roof till two"])
    assert begin(number, night)["warnings"] == ["M33 is behind the roof till two"]


def test_steps_made_at_the_telescope_are_left_alone(night):
    schedule._replan([{"label": "Tabby", "minutes": 30, "command": ["./ty", "shoot", "M45"]}], "")
    with pytest.raises(interface.Refusal, match="left as they are"):
        begin(plan("M33"), night)
    assert [s["label"] for s in schedule.load()["steps"]] == ["Tabby"] and not night["launched"]


def test_a_runner_that_would_not_start_leaves_no_night(night):
    def broken(*_):
        raise interface.Refusal("INTERNAL_ERROR", "no")
    with pytest.raises(interface.Refusal):
        nightorder.start(plan("M33"), launch=broken)
    assert nightorder.current() is None and not [s for s in schedule.load()["steps"] if s["status"] == "queued"]


def test_a_change_keeps_the_setup_what_is_running_and_the_end(night):
    begin(plan("M33", "M31"), night)
    schedule.mark_id(schedule.load()["steps"][1]["id"], status="running")
    nightorder.change(plan("M45"), "a chat")
    assert [(s["label"], s["status"]) for s in schedule.load()["steps"] if s["status"] != "skipped"] == [
        ("M33", "running"), ("Setup", "queued"), ("M45", "queued"), ("Night's end", "queued")]
    nightorder.disarm()
    with pytest.raises(interface.Refusal, match="not been armed"):
        nightorder.change(plan("M31"), "a chat")


# The runner

def runner(monkeypatch, start, wait=lambda s: None):
    for name in ("rain_guard", "keep_rain_watch"):
        monkeypatch.setattr(schedule, name, lambda say=None: None)
    monkeypatch.setattr(schedule, "outdoor_unready", lambda plan=None: None)
    monkeypatch.setattr(schedule, "setup_hold", lambda step: None)
    monkeypatch.setattr(schedule.disk, "words", lambda: None)
    ended = []
    monkeypatch.setattr(schedule, "end", lambda say=None, asked=False: ended.append(asked) or True)
    schedule.run(say=lambda *_: None, sleep=wait, start=start, call=lambda words: pytest.fail(words))
    return ended


def two_steps():
    schedule._replan([{"label": "Night's end", "minutes": 5, "command": ["./ty", "schedule", "end"]},
                      {"label": "M33", "minutes": 5, "command": ["./ty", "shoot", "M33"]}], "")


@pytest.mark.parametrize("chooses, ran", [(True, ["M33"]), (False, [])])
def test_the_end_is_the_runners_own_and_never_chosen_before_a_target(night, monkeypatch, chooses, ran):
    two_steps()
    monkeypatch.setattr(schedule, "choosing", lambda cfg=None: chooses)
    monkeypatch.setattr(schedule, "choose_step", lambda steps, say=None: (next((s for s in steps if s["status"] == "queued"), None), None, None))
    monkeypatch.setattr(schedule, "achieved", lambda step, command: {})
    started = []

    def start(command, env):
        started.append(env["TY_STEP_ID"])
        return subprocess.CompletedProcess(command, 0)
    assert runner(monkeypatch, start) == [True] and started == ran
    assert any(s["label"] == "Night's end" and s["status"] == "done" for s in schedule.load()["steps"])


def pause_with(monkeypatch, wait):
    schedule._replan([{"label": "M33", "minutes": 5, "command": ["./ty", "shoot", "M33"]},
                      {"label": "Night's end", "minutes": 5, "command": ["./ty", "schedule", "end"]}], "")
    monkeypatch.setattr(schedule, "choosing", lambda cfg=None: False)
    did = []

    def start(command, env):
        did.append("stop" if command[-1] == "stop" else "M33")
        if did == ["M33"]:
            schedule.pause("visitors")              # half way through the run
        return subprocess.CompletedProcess(command, 0)
    monkeypatch.setattr(schedule, "next_step", lambda tell=None: None)
    monkeypatch.setattr(schedule, "achieved", lambda step, command: {})
    return did, runner(monkeypatch, start, wait)


def test_a_pause_stops_the_mount_and_the_target_is_taken_up_again(night, monkeypatch):
    did, ended = pause_with(monkeypatch, lambda s: schedule.resume())
    assert did == ["M33", "stop", "M33"] and ended == [True]


def test_a_pause_nobody_ends_ends_the_night(night, monkeypatch):
    def wait(s):
        held = schedule.load()["paused"]
        schedule._paused({**held, "at": held["at"] - 1800})
    did, ended = pause_with(monkeypatch, wait)
    assert did == ["M33", "stop"] and ended == [True]


def test_a_pause_ended_while_the_mount_was_stopping_stays_ended(night):
    schedule._paused({"at": 5, "runner": os.getpid()})
    schedule.resume()
    schedule._pause_stopped(5)
    assert not schedule.load()["paused"]


def test_another_nights_pause_holds_nothing(night, monkeypatch):
    two_steps()
    schedule._paused({"at": 1, "runner": os.getpid() + 1})
    monkeypatch.setattr(schedule, "choosing", lambda cfg=None: False)
    assert runner(monkeypatch, None) == [True]


def test_a_night_stopped_by_a_fault_goes_on_with_what_failed(night):
    """31 December 2026: the pretend camera unplugged; the schedule stopped for hands, and no chat could take it up again."""
    begin(plan("M81", "M51"), night)
    steps = schedule.load()["steps"]
    schedule.mark_id(steps[0]["id"], status="done", finished=time.time())
    schedule.mark_id(steps[1]["id"], status="failed", started=time.time(), finished=time.time())
    later = time.time() + 120               # the runner long gone
    assert nightorder.state(later)["running"]["stopped"].endswith(nightorder.FAULT) and nightorder.state(later)["running"]["state"] == "failed" and nightorder.current(later) is None
    night["launched"].clear()
    nightorder.resume("a chat", now=later, launch=night["launch"])
    assert night["launched"] == [("schedule", "run")] and nightorder.current(later)
    assert [s["label"] for s in schedule.load()["steps"] if s["status"] == "queued"] == ["M81 (again)", "M51", "Night's end"]


def test_a_night_parked_on_someones_word_is_not_called_a_fault(night):
    """31 December 2026: "park it" left the chat told a fault needed hands, and to resume."""
    begin(plan("M81", "M51"), night)
    for step in schedule.load()["steps"][:2]:
        schedule.mark_id(step["id"], status="done", finished=time.time(), why="stopped with the schedule")
    assert nightorder.state(time.time() + 120)["running"]["stopped"] == nightorder.ASKED


def test_a_fresh_plan_takes_the_place_of_a_night_stopped_by_a_fault(night):
    begin(plan("M81"), night)
    schedule.mark_id(schedule.load()["steps"][0]["id"], status="failed", finished=time.time())
    nightorder.start(plan("M51"), "a chat", now=time.time() + 120, launch=night["launch"])
    assert [s["label"] for s in schedule.load()["steps"] if s["status"] == "queued"] == ["Setup", "M51", "Night's end"]


def job(tmp_path, name, phase, *said):
    log = tmp_path / f"{name}.txt"
    log.write_text("\n".join(said))
    return {"id": f"J-{name}", "name": name, "phase": phase, "started": time.time(), "log": str(log), "command": ""}


def test_a_night_whose_schedule_refuses_is_not_called_running(night, tmp_path, monkeypatch):
    """31 December 2026: for its first minute it read as running, and after that as stopped because somebody asked."""
    def refuses(*_):
        night["jobs"] = [job(tmp_path, "schedule", "failed", "looking", "Not starting: the rain watch has made no look yet")]
    monkeypatch.setattr(nightorder, "away", refuses)
    monkeypatch.setattr(nightorder, "UP_S", 5)
    number = plan("M33")
    with pytest.raises(interface.Refusal, match="no look yet") as refused:
        nightorder.start(number, "a chat")
    assert refused.value.code_name == "NIGHT_NOT_STARTED" and not any("was started" in t for t in night["told"])
    said = nightorder.state()["running"]
    assert said["state"] == "failed" and "no look yet" in said["stopped"] and nightorder.current() is None
    # put right: the same plan starts, the failed try still on record
    assert not begin(number, night)["already"] and nightorder.state()["running"]["state"] == "starting"
    schedule.mark_id(schedule.load()["steps"][0]["id"], status="running", started=time.time() + 1)
    assert nightorder.state()["running"]["state"] == "running"


@pytest.mark.parametrize("name, phase, said, state", [
    ("park", "queued", [], "requested"),
    ("park", "running", ["emergency park: going home now"], "in progress"),
    ("park", "running", ["emergency park: going home now", "emergency park: parked at home"], "parked"),
    ("park", "failed", ["emergency park: The scope is NOT parked: the mount would not go home."], "not parked"),
    ("park", "failed", ["Traceback", "OSError: gone"], "not parked"),
    ("night-stop", "running", ["night end: park asked"], "in progress"),
    ("night-stop", "done", ["night end: parked (by the axis readouts)", "The telescope is parked"], "parked"),
    ("night-stop", "failed", ["night end: park FAILED: no answer", "night end: NOT parked: tracking"], "not parked"),
    ("night-stop", "done", ["night end: the kit is in: nothing to park"], "nothing to park")])
def test_a_park_says_how_it_stands(night, tmp_path, name, phase, said, state):
    night["jobs"] = [job(tmp_path, name, phase, *said)]
    got = nightorder.state()["parking"]
    assert got["state"] == state and got["task"] == f"J-{name}" and (state in ("not parked", "nothing to park")) == ("why" in got)
    nightorder.records.write(nightorder.FOLDER / "left.json", {"at": time.time() + 2})
    assert "parking" not in nightorder.state()              # a chat has moved it since


def test_a_park_asked_for_gives_its_task(night, tmp_path, monkeypatch):
    monkeypatch.setattr(nightorder, "away", lambda *_: night.update(jobs=[job(tmp_path, "park", "running")]))
    got = nightorder.park("a chat")
    assert got["task"] == "J-park" and got["parking"] == "requested"


def test_darks_in_a_night_are_taken_as_asked(night):
    got = nightorder.prepare({"targets": [{"target": "darks", "kind": "darks", "minutes": 1, "frames": 30, "exposure": 16, "gain": 800},
                                          {"target": "M31", "minutes": 1}, {"target": "M33", "minutes": 1200, "frames": 5}]})
    assert nightorder.command(got["targets"][0]) == ["./ty", "calibrate", "dark", "--gain", "800", "--exposure", "16", "--frames", "30"]
    assert got["targets"][0]["minutes"] == 9 and len(got["targets"]) == 2 and "frames: not for image" in got["refused"][0]["why"]


# From a chat

def ask(name, link="abc", /, **arguments):
    return chatlink.answer({"id": 1, "method": "tools/call", "params": {"name": name, "arguments": arguments}}, "Claude at claude.ai", link)


@pytest.fixture
def chat(night, tmp_path, monkeypatch):
    monkeypatch.setattr(chatlink, "LOG", tmp_path / "log.jsonl")
    monkeypatch.setattr(chatlink, "PERMITTED", tmp_path / "permitted.json")
    monkeypatch.setattr(chatlink.config, "DEMO", True)
    return night


def test_a_permitted_chat_runs_a_night(chat):
    chatlink.permit("abc", True)
    number = json.loads(ask("prepare_night", targets=[{"target": "M33", "minutes": 60}])["result"]["content"][0]["text"])["data"]["plan"]
    assert not ask("start_night", plan=number)["result"]["isError"] and chat["launched"] == [("schedule", "run")]


def test_a_chat_may_ask_for_what_the_night_controller_takes(chat):
    chatlink.permit("abc", True)
    one = mcp_server.NIGHT_TOOLS["prepare_night"][1]["targets"]
    values = one["items"]["properties"]
    assert one["maxItems"] == nightorder.TARGETS and set(values) == {"target", "minutes", "filter", "through_cloud", "kind", *nightorder.PICTURE, *nightorder.DARKS}
    for key, limits in {"minutes": nightorder.MINUTES, **nightorder.PICTURE, **nightorder.DARKS}.items():
        assert (values[key]["minimum"], values[key]["maximum"]) == limits
    assert values["kind"]["enum"] == list(nightorder.KINDS)
    assert not ask("prepare_night", targets=[{"target": "M33", "minutes": 1}] * 13)["result"]["isError"]


def test_a_chat_that_only_reads_is_neither_shown_nor_given_them(chat):
    chatlink.permit("abc", True)
    for link in ("another", None):
        names = {t["name"] for t in chatlink.answer({"id": 1, "method": "tools/list"}, "x", link)["result"]["tools"]}
        assert names >= chatlink.READS and not names & set(mcp_server.NIGHT_TOOLS)
        assert all("error" in ask(name, link) for name in mcp_server.NIGHT_TOOLS)
    chatlink.permit("abc", False)
    assert "error" in ask("park_now") and not chat["launched"]


def test_on_a_real_telescope_a_night_is_for_a_permitted_chat_and_an_armed_night(chat, monkeypatch):
    monkeypatch.setattr(chatlink.config, "DEMO", False)
    number = plan("M33")
    assert "error" in ask("start_night", plan=number) and "error" in ask("park_now") and not chat["launched"]
    chatlink.permit("abc", True)
    nightorder.disarm()
    assert "NOT_ARMED" in str(ask("start_night", plan=number)) and not chat["launched"]
    nightorder.arm(time.strftime("%H:%M", time.localtime(time.time() + 7200)))
    ask("start_night", plan=number)
    assert chat["launched"] == [("schedule", "run")]


def test_no_tool_arms_a_night():
    assert not [n for n in mcp_server.NIGHT_TOOLS if "arm" in n] and not set(mcp_server.NIGHT_TOOLS) & set(mcp_server.TOOLS)


def test_a_scheduled_run_never_stacks_before_it_ends(monkeypatch):
    """A pause stops the mount once the run has ended: a stack made inside the run held it six minutes."""
    import shoot
    monkeypatch.setattr(shoot.config, "DEMO", True)
    monkeypatch.delenv("TY_SCHEDULED", raising=False)
    monkeypatch.delenv("TY_JOB", raising=False)
    assert shoot.stacks_here()
    monkeypatch.setenv("TY_SCHEDULED", "1")
    assert not shoot.stacks_here()
    monkeypatch.delenv("TY_SCHEDULED")
    monkeypatch.setenv("TY_JOB", "a job")
    assert not shoot.stacks_here()


def test_armed_by_day_with_no_time_given_lasts_as_long_as_one_arming_may(night):
    import datetime
    noon = datetime.datetime(2026, 12, 31, 12).timestamp()
    got = nightorder.arm(now=noon, indoors=True)
    assert got["camera_armed"] and not got["armed"] and got["armed_until"].startswith("2027-01-01T04:00")
    assert nightorder.arm(now=noon + 8 * 3600, indoors=True)["armed_until"].startswith("2027-01-01T07:00")


def test_it_is_not_armed_to_move_without_the_guard_that_sees_it_home(night, monkeypatch):
    monkeypatch.setattr(nightorder.config, "DEMO", False)
    nightorder.disarm()
    night["guard"] = "its timer is not running"
    with pytest.raises(interface.Refusal, match="schedule guard --install"):
        nightorder.arm("23:59")
    with pytest.raises(interface.Refusal, match="timer is not running"):
        nightorder.watched(lambda *a, **k: pytest.fail("moved"))
    assert nightorder.arm("23:59" if time.localtime().tm_hour > 8 else "12:00", indoors=True)["camera_armed"]       # its camera needs no guard


def test_a_trial_indoors_is_an_hour_of_single_moves(night):
    with pytest.raises(interface.Refusal, match="recorded indoors"):
        nightorder.arm(trial=True)
    night["state"] = "in"
    got = nightorder.arm(trial=True)
    assert not got["armed"] and "go_to" in got["armed_for_a_trial"] and got["armed_until"]
    assert nightorder.unarmed(single=True) is None and "single moves only" in nightorder.unarmed()
    assert "run out" in nightorder.unarmed(time.time() + 3601, single=True)
    with pytest.raises(interface.Refusal, match="trial"):
        begin(plan("M33"), night)
    night["state"] = "out"
    assert "not recorded indoors" in nightorder.unarmed(single=True)


@pytest.mark.parametrize("timer, service, why", [
    ("active", "Result=success\nExecMainExitTimestampMonotonic=9000000000", None), ("inactive", "Result=success", "not running"),
    ("active", "Result=exit-code\nExecMainExitTimestampMonotonic=9000000000", "failed"),
    ("active", "Result=success\nExecMainExitTimestampMonotonic=5000000000", "half an hour")])
def test_the_guard_is_counted_on_only_when_it_runs(timer, service, why):
    said = f"Id=ty-night-end.timer\nActiveState={timer}\n\nId=ty-night-end.service\nActiveState=inactive\n{service}\n"
    got = schedule.guard_fault(lambda *a, **k: subprocess.CompletedProcess(a, 0, said), lambda: 9600.0)
    assert got is None if why is None else why in got

    def none(*a, **k):
        raise FileNotFoundError
    assert "systemd" in schedule.guard_fault(none)


def test_with_nina_each_target_is_a_run_of_the_persons_own_sequence(night, monkeypatch):
    import ninanight
    monkeypatch.setattr(nightorder, "through_nina", lambda: True)
    monkeypatch.setattr(nightorder, "ready", lambda: True)
    monkeypatch.setattr(ninanight, "chosen_pattern", lambda given=None: "My night.json")
    got = nightorder.prepare({"targets": [{"target": "M33", "minutes": 90}, {"target": "M31", "minutes": 60, "filter": "Ha"},
                                          {"target": "darks", "kind": "darks", "minutes": 5}]})
    assert [t["target"] for t in got["targets"]] == ["M33"] and len(got["refused"]) == 2
    begin(got["plan"], night)
    first, last = schedule.load()["steps"]
    assert first["command"][-5:] == ["./scripts/ninanight.py", "run", "M33", "--hours", "1.5"] and schedule.is_end(last)
    assert schedule.step_target(first["command"]) == "M33" and schedule.driving(first["command"])


def test_a_night_that_ended_says_which_step_failed_and_where_the_telescope_is(night, monkeypatch):
    """1 January 2027: told only that the night had "ended", a chat did not say its plan had failed, and offered to park a telescope already indoors."""
    now = time.time()
    nightorder.records.write(nightorder.RUNNING, {"plan": "x", "started": now - 900, "by": "a chat"})
    monkeypatch.setattr(schedule, "night_ended_since", lambda when: True)
    monkeypatch.setattr(schedule, "load", lambda: {"steps": [
        {"label": "M81", "status": "done", "finished": now - 5000}, {"label": "M106", "status": "failed", "finished": now - 600, "achieved": "nothing"},
        {"label": "Night's end", "status": "skipped", "finished": now - 500, "why": "not started: the night was ended"}]})
    night["state"] = "in"
    got = nightorder.last_night()
    assert got["state"] == "ended" and "M106" in got["failed"] and got["telescope"] == "recorded indoors"
    assert [s["what"] for s in got["steps"]] == ["M106", "Night's end"]
