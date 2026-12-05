"""A guided imaging step must say its exposure, and a filter its label names
must be the one asked for (5 December 2026: OIII and Ha steps queued with no
exposure would have taken 2 s frames). No camera, no mount."""
import pytest

import interface
import schedule

PLAN = ["./shoot.py", "IC 405", "--guide", "--filter", "OIII", "--frames", "131"]


def test_the_5_december_steps_are_caught():
    assert "--exposure" in schedule.acquisition_problem("Flaming Star OIII OIII", PLAN)
    assert "no filter" in schedule.acquisition_problem(
        "NGC 2403 Ha", ["./shoot.py", "NGC 2403", "--guide", "--exposure", "300"])


def test_a_complete_step_passes():
    assert schedule.acquisition_problem("Flaming Star OIII, 300 s", PLAN + ["--exposure", "300"]) is None
    assert schedule.acquisition_problem("M31 panels", ["./patrol.py", "m31-panels"]) is None


def test_add_refuses_and_start_skips(monkeypatch):
    monkeypatch.setattr(schedule, "load", lambda: {"steps": []})
    monkeypatch.setattr(schedule, "save", lambda plan: None)
    with pytest.raises(interface.Refusal):
        schedule._add("Flaming Star OIII OIII", 131, PLAN)
    command, _ = schedule.prepared({"label": "Flaming Star OIII OIII", "command": PLAN, "until": None,
                                    "minutes": 131}, 0)
    assert command is None
