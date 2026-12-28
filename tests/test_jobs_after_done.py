"""--after X:done means X finished well (13 December 2026: read as a milestone
called "done", three queued tests were blocked as soon as X finished)."""
import jobs


def jobs_with(phase, monkeypatch):
    monkeypatch.setattr(jobs, "find", lambda word: "x1")
    monkeypatch.setattr(jobs, "look", lambda job_id: {"name": "x", "phase": phase, "events": []})


def test_done_after_x_done(monkeypatch):
    jobs_with("done", monkeypatch)
    assert jobs.after_ok(["x:done"]) is True


def test_waits_while_x_runs(monkeypatch):
    jobs_with("running", monkeypatch)
    assert jobs.after_ok(["x:done"]) is None


def test_never_when_x_failed(monkeypatch):
    jobs_with("failed", monkeypatch)
    assert isinstance(jobs.after_ok(["x:done"]), str)


def test_a_job_seen_as_it_ends_is_looked_at_again(monkeypatch):
    jobs_with("done", monkeypatch)
    seen = iter(["vanished", "done"])
    monkeypatch.setattr(jobs, "look", lambda job_id: {"name": "x", "phase": next(seen), "events": []})
    monkeypatch.setattr(jobs.time, "sleep", lambda seconds: None)
    assert jobs.after_ok(["x"]) is True


def test_one_that_stays_gone_still_ends_the_chain(monkeypatch):
    jobs_with("vanished", monkeypatch)
    monkeypatch.setattr(jobs, "replacement", lambda job_id: job_id)
    monkeypatch.setattr(jobs.time, "sleep", lambda seconds: None)
    assert isinstance(jobs.after_ok(["x"]), str)
