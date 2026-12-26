"""./ty jobs --left: what a session still owns, read from what is there (26 December 2026)."""
import json
import time

import pytest

import jobs


@pytest.fixture
def house(tmp_path, monkeypatch):
    monkeypatch.setattr(jobs, "home", lambda: tmp_path)
    monkeypatch.setattr(jobs, "_NAMES", [])
    monkeypatch.setattr(jobs, "unsaved", lambda: [])
    monkeypatch.setattr(jobs, "session_ended", lambda sid: sid == "gone")
    monkeypatch.setattr(jobs, "running", lambda pid, *a: bool(pid))
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", "me")

    def make(job_id, session, phase, **more):
        (tmp_path / job_id).mkdir()
        (tmp_path / job_id / "log.txt").write_text("said")
        (tmp_path / job_id / "process.json").write_text(json.dumps(dict(
            {"name": job_id, "session": session, "phase": phase, "ended": time.time()}, **more)))
    return make


def items():
    return {x["item"]: x for x in jobs.left("me")}


def test_what_i_run_is_mine_until_another_session_adopts_it(house, tmp_path):
    house("eqmod", "me", "running", pid=1, kind="service")
    house("theirs", "live", "running", pid=1, kind="service")
    house("timer", None, "running", pid=1, kind="service")
    assert set(items()) == {"job:eqmod"}
    with pytest.raises(SystemExit):         # a name is no handover of a running job
        jobs.name_owner("job:eqmod", "the imaging session", "it has the telescope", "me")
    (tmp_path / "handover.json").write_text(json.dumps({"me": {"to": "live", "when": time.time()}}))
    assert not items()


def test_dead_entries_clear_and_live_ones_do_not(house):
    house("never", "me", "blocked", blocked="build failed")
    house("old", "gone", "exited", exit_code=1)
    house("mine-failed", "me", "exited", exit_code=1)
    house("going", "me", "running", pid=1, kind="service")
    house("theirs", "live", "blocked", blocked="x")
    assert jobs.clear("dead", "replaced") == 2
    assert set(items()) == {"event:mine-failed:end", "job:going"}      # my own failure is read, not swept away
    assert jobs.look("never")["phase"] == "cancelled"
    for word in ("going", "theirs"):
        with pytest.raises(SystemExit):
            jobs.clear(word, "x")
    assert jobs.clear("mine-failed", "read: no stars") == 1
    assert set(items()) == {"job:going"}


def test_an_acked_blocked_job_is_still_on_the_list(house, tmp_path):
    house("never", "me", "blocked", blocked="build failed")
    (tmp_path / "acks.jsonl").write_text(json.dumps({"event": "never:end", "words": "seen", "at": 1}) + "\n")
    assert items()["job:never"]["dead"]
    assert jobs.clear("dead", "replaced") == 1 and not items()


def test_a_named_file_comes_back_when_it_changes(house, monkeypatch):
    changed = [time.time() - 60]
    monkeypatch.setattr(jobs, "unsaved", lambda: [("file:plan.md", "not in git", changed[0])])
    assert not items()["file:plan.md"]["owner"]
    jobs.name_owner("file:plan.md", "the owner", "unpublished draft", "me")
    assert items()["file:plan.md"]["owner"] == "the owner"
    changed[0] = time.time() + 60
    assert not items()["file:plan.md"]["owner"]


def test_git_that_cannot_answer_is_not_nothing_left(monkeypatch):
    def no(*a, **k):
        raise OSError
    monkeypatch.setattr(jobs.subprocess, "run", no)
    assert jobs.unsaved()


def test_a_handover_passes_on_only_what_there_was(house, tmp_path):
    house("before", "me", "running", pid=1, kind="service", queued=100)
    house("after", "me", "running", pid=1, kind="service", queued=300)
    house("orphan", "gone", "running", pid=1, kind="service", queued=50)
    (tmp_path / "handover.json").write_text(json.dumps({"me": {"to": "live", "when": 200}, "gone": {"to": "me", "when": 400}}))
    assert set(items()) == {"job:after", "job:orphan"}
    assert jobs.owner_of(jobs.look("before")) == "live"
