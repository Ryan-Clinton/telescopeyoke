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
