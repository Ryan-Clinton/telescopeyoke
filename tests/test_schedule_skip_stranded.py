"""A step left "running" after its job was stopped is left out by skip
(21 December 2026, 17:45: the red giant stopped at 16:59 was refused)."""
import pytest

import interface
import schedule


def plan_with(monkeypatch, step, alive):
    plan = {"steps": [dict({"id": "rg", "label": "red giant", "status": "running"}, **step)]}
    monkeypatch.setattr(schedule, "FILE", schedule.FILE.with_name("test-skip-never-written.json"))
    monkeypatch.setattr(schedule, "load", lambda: plan)
    monkeypatch.setattr(schedule, "save", lambda p: None)
    monkeypatch.setattr(schedule, "alive", lambda pid: alive)
    return plan


def test_a_stranded_running_step_is_skipped(monkeypatch):
    plan = plan_with(monkeypatch, {"pid": 4242}, alive=False)
    assert schedule.skip("rg") == "red giant"
    assert plan["steps"][0]["status"] == "skipped"


def test_a_step_still_running_is_refused(monkeypatch):
    plan_with(monkeypatch, {"pid": 4242}, alive=True)
    with pytest.raises(interface.Refusal):
        schedule.skip("rg")
