"""Work promised, queued and shown are three things (jobs.py, "work owed"), and a cold camera is not warmed over it.
20 December 2026: a test said to be queued behind the darks was in no queue, and the camera was warmed."""
import os
import subprocess
import sys
import time

import pytest

import indicam
import jobs
import keeper
import objective


@pytest.fixture
def home(monkeypatch, tmp_path):
    monkeypatch.setattr(jobs, "home", lambda: tmp_path)
    monkeypatch.delenv("TY_JOB", raising=False)
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", "one")
    return tmp_path


def made(home, name, phase="running", number=1, **more):
    job_id = f"20261220-1200{number:02d}-{name}-abcdef"
    (home / job_id).mkdir()
    ended = {"done": {"exit_code": 0}, "failed": {"exit_code": 1}}.get(phase, {})
    me = os.getpid()
    jobs.records.write(home / job_id / "process.json", {
        "id": job_id, "name": name, "phase": "exited" if ended else phase, "pid": me, "pid_start": jobs.started_at(me),
        "supervisor": me, "supervisor_start": jobs.started_at(me), "boot": jobs.boot_id(), "host": jobs._hostname(),
        "system": jobs._system(), "session": "one", "queued": time.time(), **ended, **more})
    return job_id


def cold_keeper(home):
    job_id = made(home, "keeper", kind="service", number=59)
    jobs._append(home / job_id / "events.jsonl", {"id": f"{job_id}:ready", "kind": "milestone", "name": "ready"})


@pytest.fixture
def cold_camera(monkeypatch):
    stopped = []
    monkeypatch.setattr(keeper, "running", lambda: True)
    monkeypatch.setattr(keeper, "ask", lambda *a, **k: {"ready": True, "users": []})
    monkeypatch.setattr(keeper, "stop", lambda **k: stopped.append(k))

    def run(*words):
        monkeypatch.setattr(sys, "argv", ["keeper.py", "stop", *words])
        keeper.main()
    return run, stopped


def test_owed_work_is_never_called_queued_and_every_session_sees_it(home):
    jobs.owe("handover", ["true"], "the hand-over on the real camera", cold=True)
    for sid in ("one", "another"):
        words = jobs.text(jobs.report(sid=sid))
        assert "Owed: handover, NOT QUEUED" in words
    assert not [j for j in jobs.look_all()]


def test_a_cold_camera_wakes_every_session_for_what_is_owed(home):
    jobs.owe("handover", ["true"], "w", cold=True)
    assert jobs.open_events(sid="another") == []
    cold_keeper(home)
    assert [e["kind"] for e in jobs.open_events(sid="another")] == ["owed"]


def test_another_session_cannot_warm_the_camera_over_it_without_saying_why(home, cold_camera):
    run, stopped = cold_camera
    jobs.owe("handover", ["true"], "w", cold=True)
    with pytest.raises(SystemExit, match="handover is owed"):
        run()
    assert not stopped
    run("--now", "the person asked")
    assert stopped


def test_nor_over_a_job_queued_or_running_that_needs_the_camera(home, cold_camera):
    run, stopped = cold_camera
    made(home, "darks", "running", needs=["camera"])
    with pytest.raises(SystemExit, match="darks needs the camera"):
        run()
    assert not stopped


def test_only_a_job_that_ended_well_closes_it(home):
    jobs.owe("handover", ["true"], "w")
    for phase, number in (("failed", 1), ("queued", 2), ("done", 3)):
        job_id = made(home, "handover", phase, number)
        jobs.records.change(jobs.owed_file(), lambda a, i=job_id: a["handover"].update(job=i))
        state = [o["state"] for o in jobs.owed()]
        assert state == {"failed": ["not queued; its last try failed"], "queued": ["queued"], "done": []}[phase]


def test_a_time_it_is_needed_by_is_an_event_before_and_after(home):
    now = time.time()
    jobs.owe("handover", ["true"], "w", by=now + 7200)
    assert jobs.owed_events([], now) == []
    assert "is needed by" in jobs.owed_events([], now + 4000)[0]["words"]
    assert "was needed by" in jobs.owed_events([], now + 7300)[0]["words"]


def test_a_job_queued_behind_the_darks_runs_after_those_darks_though_its_session_is_gone(home):
    first = made(home, "darks", "running", 1)
    waits = jobs.settled_after(["darks:ended"])
    made(home, "darks", "done", 2)              # another of the same name, ended
    assert waits == [f"{first}:ended"] and jobs.after_ok(waits) is None
    jobs.records.change(home / first / "process.json", lambda p: p.update(phase="exited", exit_code=0))
    assert jobs.after_ok(waits) is True
    with pytest.raises(jobs.NotQueued):
        jobs.settled_after(["nothing-of-the-name"])


def test_the_queued_one_really_runs_after_the_process_that_queued_it_has_ended(tmp_path):
    mark = tmp_path / "ran"
    darks = [sys.executable, "-c", "import time; time.sleep(1.5)"]
    then = [sys.executable, "-c", f"open({str(mark)!r}, 'w').write('x')"]
    code = f"import jobs; print(jobs.home()); a = jobs.launch('darks', {darks!r}); jobs.launch('next', {then!r}, after=['darks'])"
    ran = subprocess.run([sys.executable, "-c", code], cwd=jobs.Path(jobs.__file__).parent, capture_output=True, text=True,
                         timeout=60, env={**os.environ, "TY_DEMO": "1", "TY_DATA": str(tmp_path / "data")})
    assert ran.returncode == 0 and str(tmp_path) in ran.stdout, ran.stderr + ran.stdout
    assert not mark.exists()
    end = time.monotonic() + 30
    while not mark.exists():
        assert time.monotonic() < end, "the queued job never ran"
        time.sleep(0.1)


def test_a_launcher_that_dies_is_not_called_queued(home, monkeypatch):
    class Dead:
        def poll(self):
            return 1
    monkeypatch.setattr(jobs.subprocess, "Popen", lambda *a, **k: Dead())
    with pytest.raises(jobs.NotQueued, match="NOT queued"):
        jobs.launch("x", ["true"])


def test_a_handover_never_drops_an_objective(home):
    made(home, "j")
    objective.open_one(home, "one", "theirs", ["c"])
    objective.open_one(home, "two", "ours", ["c"])
    with pytest.raises(SystemExit, match="Nothing was taken over"):
        jobs.adopt("one", "two")
    assert jobs.handed("one") == "one"
    objective.close(home, "two", "set-aside", "the owner set this one aside today")
    jobs.adopt("one", "two")                    # a closed one of ours is no longer in its way
    assert objective.load(home, "two")["words"] == "theirs" and jobs.handed("one") == "two"


def test_met_needs_each_criterion_and_the_real_thing_where_it_says_so(tmp_path):
    objective.open_one(tmp_path, "s", "w", ["passed on the real camera", "the driver is in use"])
    why = "everything asked for was shown to work"
    objective.evidence(tmp_path, "s", "C1 and C2: the simulator passed")
    with pytest.raises(SystemExit, match="no evidence for C1"):
        objective.close(tmp_path, "s", "met", why)
    objective.evidence(tmp_path, "s", "C1: stayed within 0.4 °C", real=True)
    assert objective.close(tmp_path, "s", "met", why)["status"] == "met"


GOOD = {"result": {"camera_back": True}, "frame": {"level": 300.0}, "ready_again": True, "furthest_c": 0.6,
        "track": [(1, "Ekos open", 0.1, 30), (2, "Ekos closed", 0.0, 30)]}


@pytest.mark.parametrize("change", [
    {"result": {"camera_back": True, "why": "the driver failed"}}, {"result": {"camera_back": False}},
    {"frame": {"error": "no frame"}}, {"frame": None}, {"ready_again": False}, {"furthest_c": 4.0}, {"track": []}])
def test_a_hand_over_passes_only_when_all_of_it_was_seen(change):
    assert indicam.unpassed(GOOD) == []
    assert indicam.unpassed({**GOOD, **change})


def test_a_lost_connection_is_tried_again_before_the_phone_is_given_up_on(monkeypatch):
    import altair
    monkeypatch.setattr(altair, "fault_latched", lambda: None)
    monkeypatch.setattr(jobs, "wanted", lambda need: False)
    tries, waits = [], []
    keeper.told({"words": "safe", "broke": None}, say=lambda s: None, sleep=waits.append,
                send=lambda words: tries.append(words) or (1 if len(tries) == 3 else 0))
    assert len(tries) == 3 and waits == [20, 60]
