"""Stopping a job by name (21 December 2026: "--stop myfp2" found a failed
duplicate while the 16:05 server ran on, and a job of a session gone for
six hours needed the owner's --force)."""
import json

import jobs


def make(tmp_path, monkeypatch, phases):
    monkeypatch.setattr(jobs, "home", lambda: tmp_path)
    for job_id, phase in phases.items():
        (tmp_path / job_id).mkdir()
        (tmp_path / job_id / "process.json").write_text("{}")
    monkeypatch.setattr(jobs, "look", lambda job_id: {"name": "myfp2", "phase": phases[job_id]})


def test_the_running_one_is_found_before_a_newer_failed_one(tmp_path, monkeypatch):
    make(tmp_path, monkeypatch, {"20261221-160504-myfp2-c52d11": "running",
                                 "20261221-223506-myfp2-de45c2": "failed"})
    assert jobs.find("myfp2") == "20261221-160504-myfp2-c52d11"


def test_with_none_running_the_newest_is_found(tmp_path, monkeypatch):
    make(tmp_path, monkeypatch, {"20261221-160504-myfp2-c52d11": "done",
                                 "20261221-223506-myfp2-de45c2": "failed"})
    assert jobs.find("myfp2") == "20261221-223506-myfp2-de45c2"


def register(tmp_path, monkeypatch, sid, alive):
    folder = tmp_path / ".claude" / "sessions"
    folder.mkdir(parents=True)
    (folder / "4242.json").write_text(json.dumps({"pid": 4242, "sessionId": sid}))
    monkeypatch.setattr(jobs.Path, "home", lambda: tmp_path)
    monkeypatch.setattr(jobs.host, "alive", lambda pid, *a: alive)


def test_an_ended_sessions_job_may_be_stopped_without_force(tmp_path, monkeypatch):
    register(tmp_path, monkeypatch, "other", alive=False)
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", "me")
    jobs.owned({"name": "myfp2", "session": "other"})


def test_a_live_sessions_job_still_needs_force(tmp_path, monkeypatch):
    register(tmp_path, monkeypatch, "other", alive=True)
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", "me")
    try:
        jobs.owned({"name": "myfp2", "session": "other"})
    except SystemExit as e:
        assert "another session's job" in str(e)
    else:
        raise AssertionError("a live session's job was taken without --force")


def test_no_register_is_not_ended(tmp_path, monkeypatch):
    monkeypatch.setattr(jobs.Path, "home", lambda: tmp_path)
    assert jobs.session_ended("other") is False


def failed_job(tmp_path, job_id, log_lines, ended):
    import json as _json
    (tmp_path / job_id).mkdir()
    (tmp_path / job_id / "process.json").write_text(_json.dumps(
        {"command": "./polaralign.py --step 20", "phase": "exited", "exit_code": 1, "ended": ended}))
    log = tmp_path / job_id / "log.txt"
    log.write_text("\n".join(log_lines) + "\n")
    return {"id": job_id, "command": "./polaralign.py --step 20", "ended": ended, "log": str(log)}


def test_a_failure_says_its_hidden_cause_and_that_it_repeats(tmp_path, monkeypatch):
    monkeypatch.setattr(jobs, "home", lambda: tmp_path)
    monkeypatch.setattr(jobs, "_NAMES", [])
    failed_job(tmp_path, "20261221-170932-polar-9706f8", ["no stars"], ended=1000.0)
    j = failed_job(tmp_path, "20261221-172522-polar3-b560bb",
                   ["position 1: the stars are out of focus (HFR 25.1)", "Nothing was measured."], ended=2000.0)
    assert "out of focus (HFR 25.1)" in jobs._hidden_cause(j, "no stars in the picture")
    assert jobs._again(j).startswith("failure 2 of this command")


def test_a_first_failure_is_not_called_a_repeat(tmp_path, monkeypatch):
    monkeypatch.setattr(jobs, "home", lambda: tmp_path)
    monkeypatch.setattr(jobs, "_NAMES", [])
    j = failed_job(tmp_path, "20261221-172522-polar3-b560bb", ["no stars"], ended=2000.0)
    assert jobs._again(j) == ""
    assert jobs._hidden_cause(j, "no stars") == ""


def test_an_ownerless_job_is_said_with_how_to_adopt_it():
    r = {"open_events": [], "acked_unresolved": [], "jobs": [], "recent": [], "other_sessions": 1,
         "ownerless": [{"name": "myfp2", "id": "20261221-160504-myfp2-c52d11", "session": "b9232b11-aaaa"}],
         "computer": None, "camera": {"words": "free"}, "mount": {"words": "free"}, "busy_until": None}
    words = jobs.text(r)
    assert "./ty jobs --adopt b9232b11" in words
