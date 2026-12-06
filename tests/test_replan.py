"""schedule.py replan: the whole queued plan replaced in one move, under
the schedule's lock; on a temporary schedule file, no hardware."""
import json

import pytest

import interface
import schedule


@pytest.fixture
def plan(tmp_path, monkeypatch):
    monkeypatch.setattr(schedule, "FILE", tmp_path / "schedule.json")
    monkeypatch.setattr(schedule, "acquisition_problem", lambda label, command: None)
    monkeypatch.setattr(schedule, "choose_step", lambda steps, say=None: (
        next((s for s in steps if s["status"] == "queued"), None), None, 0))
    steps = [{"id": i, "label": i, "minutes": 60, "command": ["./shoot.py", i], "status": st}
             for i, st in (("IC 405 OIII", "running"), ("Monkey Head", "queued"), ("NGC 2403", "queued"))]
    schedule.save({"steps": steps})
    return tmp_path


def test_a_priority_change_rebuilt_in_one_move(plan):
    want = {"steps": [{"label": "[A1] ST4 direction", "minutes": 5, "command": ["./guidecam.py", "pulse"],
                       "action": "A1"},
                      {"label": "[A2] reversal south", "minutes": 20,
                       "command": ["./shoot.py", "--dec-one-way", "south"], "action": "A2"},
                      "Monkey Head"]}
    (plan / "want.json").write_text(json.dumps(want))
    lines = schedule.replan(plan / "want.json", "Dec first")
    steps = schedule.load()["steps"]
    queued = [s["label"] for s in steps if s["status"] == "queued"]
    assert queued == ["[A1] ST4 direction", "[A2] reversal south", "Monkey Head"]
    assert next(s for s in steps if s["id"] == "NGC 2403")["status"] == "skipped"
    assert any("skipped: NGC 2403" in x for x in lines)
    assert lines[-1] == "next to start: [A1] ST4 direction"


def test_a_step_already_run_cannot_be_requeued_by_name(plan):
    (plan / "want.json").write_text(json.dumps({"steps": ["IC 405 OIII"]}))
    with pytest.raises(interface.Refusal):
        schedule.replan(plan / "want.json")
    assert [s["status"] for s in schedule.load()["steps"]] == ["running", "queued", "queued"]
