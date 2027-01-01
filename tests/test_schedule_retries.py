"""The schedule's faults of 26 December 2026 (docs/nights/2026-12-26/schedule.md): a stop asked for is not a failure,
a retry goes before the next step and for the time still to do, a stopped runner takes its step with it, and the page
reads in order. No telescope, no network."""
import json
import os
import signal
import subprocess
import sys
import time
from datetime import datetime

import pytest

import schedule

SHOOT = "./scripts/sh" + "oot.py"


@pytest.fixture
def night(monkeypatch, tmp_path):
    monkeypatch.setattr(schedule.config, "DATA", tmp_path)
    for name, file in (("ENDED", "night.ended"), ("RUNNER", "runner.pid"), ("FILE", "schedule.json")):
        monkeypatch.setattr(schedule, name, tmp_path / file)
    for name, value in (("hold_runner_lock", True), ("rain_guard", None), ("outdoor_unready", None),
                        ("keep_rain_watch", None), ("setup_hold", None), ("wait_for_cooler", False),
                        ("lost_to_cloud", None), ("choosing", True), ("step_refusal", None), ("busy", True)):
        monkeypatch.setattr(schedule, name, lambda *a, _v=value, **k: _v)
    monkeypatch.setattr(schedule, "fill", lambda *a, **k: None)
    monkeypatch.setattr(schedule, "_STOPS", [])
    monkeypatch.setattr("notify.send", lambda *a, **k: 0)
    return tmp_path


def step(name, command=("true",), **more):
    return {"id": name, "label": name, "minutes": 30, "status": "queued", "command": list(command), "started": None,
            "finished": None, "pid": None, "not_before": None, "until": None, **more}


def go(codes, chosen=None):
    """The runner over the plan, each start ending with the next of `codes`: the ids started, and what was said."""
    began, said, called = [], [], []

    def start(command, env=None):
        began.append(env["TY_STEP_ID"])
        code = codes.pop(0) if codes else 0
        return subprocess.CompletedProcess(command, code() if callable(code) else code)
    schedule.run(say=said.append, sleep=lambda s: None, start=start, call=called.append)
    return began, said, called


def status(name):
    return next(s for s in schedule.load()["steps"] if s["id"] == name)


@pytest.mark.parametrize("code", [241, 143, 130, 254])
def test_a_step_somebody_stopped_is_not_tried_again(night, code):
    schedule.save({"steps": [step("A"), step("B")]})
    began, said, called = go([code])
    assert began == ["A", "B"] and not called
    assert status("A")["status"] == "skipped" and status("A")["why"] == "stopped on purpose"


def test_a_step_ended_by_next_or_defer_that_ends_badly_is_not_tried_again(night):
    schedule.save({"steps": [step("A"), step("B")]})

    def asked():
        schedule.mark_id("A", stop_asked=time.time())
        return 1
    assert go([asked])[0] == ["A", "B"]


def test_a_failed_step_goes_again_before_one_ahead_of_it(night, monkeypatch):
    # The dispatcher ranks the other first, as it did the M31 patrol.
    import dispatch
    from planning import windows
    monkeypatch.setattr("goals.enabled", lambda name, cfg=None: name == "windows")
    monkeypatch.setattr(windows, "costs", lambda *a, **k: {})
    assert dispatch
    schedule.save({"steps": [step("Tabby"), step("M31")]})

    def fails():
        plan = schedule.load()
        plan["steps"].reverse()             # M31 comes first now
        schedule.save(plan)
        return 1
    began, said, _ = go([fails])
    assert began == ["Tabby", "Tabby", "M31"]
    assert not status("Tabby").get("retrying")


def test_a_fixed_start_still_goes_before_a_retry(monkeypatch):
    steps = [step("A", retrying=True), step("B"), step("T", protect="hard", not_before="23:00")]
    assert [s["id"] for s in schedule.with_retry_first(steps)] == ["A", "T"]
    assert schedule.with_retry_first(steps[1:]) == steps[1:]


def session(base, kept, turned_down=0, at=None, exposure=120.0, of="Ha"):
    d = base / "frames" / "IC405" / datetime.fromtimestamp(at or time.time()).strftime("%Y%m%d-%H%M%S")
    d.mkdir(parents=True)
    (d / "session.json").write_text(json.dumps({"exposure": exposure, "step": of}))
    (d / "frames.jsonl").write_text("".join(json.dumps({"index": i, "accepted": i < kept}) + "\n"
                                            for i in range(kept + turned_down)))
    return d


def test_a_retry_is_for_the_time_still_to_do(night):
    schedule.save({"steps": [step("Ha", [SHOOT, "IC405", "--filter", "Ha", "--exposure", "120", "--minutes", "150",
                                         "--accepted", "75"], minutes=158)]})

    def five_frames():
        session(night, 5, turned_down=2)
        return 1
    began, said, _ = go([five_frames, 0])
    got = status("Ha")
    assert began == ["Ha", "Ha"] and got["minutes"] == 148 and got["kept_before"] == 5
    assert got["command"][got["command"].index("--minutes") + 1] == "140"
    assert got["command"][got["command"].index("--accepted") + 1] == "70"
    assert len(got["deferred_sessions"]) == 1 and any("148 minutes still to do" in s for s in said)


def test_nothing_kept_leaves_the_retry_its_whole_time(night):
    session(night, 0, turned_down=3)
    assert schedule.still_to_do(step("Ha", [SHOOT, "IC405"], started=time.time() - 60)) == {}


def test_a_step_all_but_done_is_not_started_again(night):
    schedule.save({"steps": [step("Ha", [SHOOT, "IC405", "--filter", "Ha", "--exposure", "120"], minutes=30)]})
    began, _, called = go([lambda: session(night, 14) and 1])
    assert began == ["Ha"] and status("Ha")["status"] == "done" and not called


def test_one_step_that_will_not_go_does_not_end_the_night(night):
    schedule.save({"steps": [step("A"), step("B"), step("C")]})
    began, said, called = go([1, 1, 1])
    assert began == ["A", "A", "A", "B", "C"] and not called
    assert [status(n)["status"] for n in "ABC"] == ["failed", "done", "done"]


def test_two_running_that_will_not_go_call_the_person(night):
    schedule.save({"steps": [step("A"), step("B"), step("C")]})
    began, _, called = go([1] * 6)
    assert began == ["A"] * 3 + ["B"] * 3 and len(called) == 1 and "A" in called[0] and "B" in called[0]
    assert status("C")["status"] == "queued"


def test_two_apart_do_not(night):
    schedule.save({"steps": [step("A"), step("B"), step("C"), step("D")]})
    began, _, called = go([1, 1, 1, 0, 1, 1, 1, 0])
    assert began[-1] == "D" and not called


def test_a_locked_mount_stops_at_the_first(night, monkeypatch):
    monkeypatch.setattr(schedule, "step_refusal", lambda *a: {"code": "MOTION_LOCKED", "message": "the roof"})
    schedule.save({"steps": [step("A"), step("B")]})
    began, _, called = go([1, 1, 1])
    assert set(began) == {"A"} and len(called) == 1


def test_the_page_reads_in_order():
    steps = [dict(step("late"), status="done", started=300, finished=400), dict(step("early"), status="failed", started=100, finished=200),
             dict(step("never"), status="skipped", finished=250), step("next"), dict(step("now"), status="running", started=500)]
    shown, left = schedule.in_order(steps)
    assert [steps[i]["id"] for i in shown] == ["early", "late", "now", "next"] and [steps[i]["id"] for i in left] == ["never"]


def test_stopping_the_runner_stops_its_step_and_marks_it(tmp_path):
    """The real runner, with a real step under it, told to stop as ./ty jobs --stop does."""
    program = """
import sys, time
sys.path.insert(0, {scripts!r})
import schedule
from pathlib import Path
base = Path({base!r})
schedule.ENDED, schedule.RUNNER, schedule.FILE = base / "ended", base / "runner", base / "schedule.json"
for name in ("rain_guard", "outdoor_unready", "keep_rain_watch", "setup_hold"):
    setattr(schedule, name, lambda *a, **k: None)
schedule.choosing = lambda cfg=None: False
schedule.stop_with_step()
print("result", schedule.run(call=lambda w: print("CALLED")), flush=True)
"""
    ended = tmp_path / "ended-well"
    child = ("import signal, sys, time\nsignal.signal(signal.SIGINT, lambda *a: (open(%r, 'w').close(), sys.exit(0)))\n"
             "open(%r, 'w').close()\ntime.sleep(60)" % (str(ended), str(tmp_path / "going")))
    (tmp_path / "schedule.json").write_text(json.dumps({"steps": [step("A", [sys.executable, "-c", child]), step("B")]}))
    runner = subprocess.Popen([sys.executable, "-c", program.format(scripts=str(schedule.config.SRC), base=str(tmp_path))],
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=dict(os.environ))
    try:
        end = time.monotonic() + 40
        while not (tmp_path / "going").exists() and time.monotonic() < end and runner.poll() is None:
            time.sleep(0.1)
        runner.send_signal(signal.SIGTERM)
        out, _ = runner.communicate(timeout=30)
    finally:
        runner.kill()
    assert ended.exists(), out
    steps = json.loads((tmp_path / "schedule.json").read_text())["steps"]
    assert steps[0]["status"] == "skipped" and steps[1]["status"] == "queued", out
    assert "CALLED" not in out and "result False" in out


def test_stopping_the_run_inside_a_step_is_said_on_the_step(night, monkeypatch):
    import jobs
    schedule.save({"steps": [dict(step("Tabby's Star"), status="running", started=time.time())]})
    known = {"s": {"id": "s", "name": "step-Tabby's Star"}, "r": {"id": "r", "name": "shoot-Tabby", "parent": "s"},
             "x": {"id": "x", "name": "restack"}}
    monkeypatch.setattr(jobs, "look", lambda i: known[i])
    jobs._tell_the_schedule(known["x"])
    assert not status("Tabby's Star").get("stop_asked")
    jobs._tell_the_schedule(known["r"])
    assert status("Tabby's Star")["stop_asked"]
