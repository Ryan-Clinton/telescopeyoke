"""A parent job waiting on a child job (a patrol on its shoot.py) is not
called stalled while the child works; it is when the child has finished
and the parent says nothing (5 December 2026). No processes; the job
folders are written by hand.

Run: python3 -m pytest tests/test_parent_stall.py"""
import json

import pytest

import jobs

NOW = 1_800_000_000.0


def job(root, name, parent=None, quiet=0, exit_code=None):
    d = root / name
    d.mkdir()
    (d / "process.json").write_text(json.dumps({
        "phase": "exited" if exit_code is not None else "running", "pid": 1, "kind": "finite",
        "parent": parent, "exit_code": exit_code, "started": NOW - 3600}))
    (d / "progress.json").write_text(json.dumps({"last_output": NOW - quiet}))
    return name


@pytest.fixture
def root(tmp_path, monkeypatch):
    monkeypatch.setattr(jobs, "home", lambda: tmp_path)
    monkeypatch.setattr(jobs, "folder", lambda i: tmp_path / i)
    monkeypatch.setattr(jobs, "running", lambda *a: True)
    monkeypatch.setattr(jobs, "_launcher_alive", lambda p, d, now: (False, False))
    monkeypatch.setattr(jobs, "_mtime", lambda p: None)
    return tmp_path


def test_a_working_child_keeps_its_quiet_parent_running(root):
    p = job(root, "20261205-1900-patrol", quiet=1200)
    job(root, "20261205-1901-shoot", parent=p, quiet=30)
    assert jobs.look(p, NOW)["phase"] == "running"


def test_through_two_levels(root):
    s = job(root, "20261205-1859-step", quiet=1200)
    p = job(root, "20261205-1900-patrol", parent=s, quiet=1200)
    job(root, "20261205-1901-shoot", parent=p, quiet=30)
    assert jobs.look(s, NOW)["phase"] == "running"


def test_a_stalled_child_stalls_itself_not_its_parent(root):
    p = job(root, "20261205-1900-patrol", quiet=1200)
    c = job(root, "20261205-1901-shoot", parent=p, quiet=1200)
    assert jobs.look(c, NOW)["phase"] == "stalled"
    assert jobs.look(p, NOW)["phase"] == "running"


def test_a_finished_child_leaves_a_silent_parent_stalled(root):
    p = job(root, "20261205-1900-patrol", quiet=1200)
    job(root, "20261205-1901-shoot", parent=p, quiet=1200, exit_code=1)
    assert jobs.look(p, NOW)["phase"] == "stalled"


def test_no_child_quiet_parent_stalls(root):
    p = job(root, "20261205-1900-patrol", quiet=1200)
    assert jobs.look(p, NOW)["phase"] == "stalled"


def overdue(root, name):
    g = json.loads((root / name / "progress.json").read_text())
    g.update({"operation": "Plate solving", "deadline_s": 600, "operation_since": NOW - 900})
    (root / name / "progress.json").write_text(json.dumps(g))


def test_a_working_child_keeps_an_overdue_parent_running(root):
    """6 December 2026, 00:06: the patrol's "Plate solving" past its 10
    minutes while M31-P8 imaged."""
    p = job(root, "20261205-1900-patrol", quiet=30)
    overdue(root, p)
    job(root, "20261205-1901-shoot", parent=p, quiet=30)
    assert jobs.look(p, NOW)["phase"] == "running"


def test_an_overdue_parent_alone_is_stalled(root):
    p = job(root, "20261205-1900-patrol", quiet=30)
    overdue(root, p)
    assert jobs.look(p, NOW)["phase"] == "stalled"
