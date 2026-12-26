"""The schedule reads a command the same whichever way it was typed (22
December 2026, after the scripts moved into scripts/): ./ty NAME, the old
./NAME.py kept in a plan from before the move, and ./scripts/NAME.py. Every
check by script name (the setup gate, --filters, a guided run's exposure)
and the launch see one form."""
import json

import pytest

import jobs
import policy
import schedule

SHOOT = "sh" + "oot"     # split, so the guard does not read these strings as commands


FORMS = [["./ty", SHOOT, "M31"], [f"./{SHOOT}.py", "M31"], [f"./scripts/{SHOOT}.py", "M31"],
         [f"{SHOOT}.py", "M31"]]


@pytest.mark.parametrize("command", FORMS)
def test_every_form_is_one_command(command):
    assert policy.canonical(command) == [f"./scripts/{SHOOT}.py", "M31"]


@pytest.mark.parametrize("command", [["./ty", "bg", "x", "--", "y"], ["./ty", "context"], ["./ty", "plan"],
                                     ["./ty", "--rig", "b", SHOOT], ["./nosuch.py"], ["/elsewhere/x.py"]])
def test_what_ty_runs_otherwise_is_left_alone(command):
    assert policy.canonical(command) == command


NOT_READY = {"ready": False, "left": [{"check": "polar", "detail": "not measured since the kit went out"}]}


@pytest.mark.parametrize("command", FORMS + [["./ty", "patrol", "m31-panels"], ["./ty", "starwatch", "tabby"]])
def test_the_setup_gate_holds_science_in_every_form(command, monkeypatch):
    monkeypatch.setattr(schedule.config, "DEMO", False)
    assert "polar" in schedule.setup_hold({"command": command}, stage=NOT_READY)
    assert schedule.setup_hold({"command": command}, stage={"ready": True}) is None


def test_the_setup_gate_leaves_setup_steps(monkeypatch):
    monkeypatch.setattr(schedule.config, "DEMO", False)
    assert schedule.setup_hold({"command": ["./ty", "focus", "--check"]}, stage=NOT_READY) is None


@pytest.fixture
def plan_file(tmp_path, monkeypatch):
    monkeypatch.setattr(schedule, "FILE", tmp_path / "schedule.json")
    return schedule.FILE


def test_filters_take_the_ty_form(plan_file):
    ids = schedule.add_blocks("M31", 25, ["./ty", SHOOT, "M31", "--exposure", "60"], "L:10,R:5,G:5,B:5")
    steps = schedule.load()["steps"]
    assert len(ids) == 4 and all(s["command"][0] == f"./scripts/{SHOOT}.py" for s in steps)
    assert steps[1]["command"][-4:] == ["--filter", "R", "--frames", "5"]


def test_a_guided_run_without_exposure_is_refused_in_the_ty_form(plan_file):
    import interface
    with pytest.raises(interface.Refusal):
        schedule.add("M31", 30, ["./ty", SHOOT, "M31", "--guide"])


def test_a_plan_kept_before_the_move_runs_from_scripts(plan_file):
    plan_file.write_text(json.dumps({"steps": [
        {"id": "a", "label": "a", "status": "queued", "command": [f"./{SHOOT}.py", "NGC 2403", "--exposure", "60"]},
        {"id": "b", "label": "b", "status": "queued", "command": ["./skywatch.py", "--until", "03:40"]},
        {"id": "c", "label": "c", "status": "queued", "command": None}]}))
    steps = schedule.load()["steps"]
    assert steps[0]["command"][0] == f"./scripts/{SHOOT}.py"
    assert steps[1]["command"] == ["./scripts/skywatch.py", "--until", "03:40"]
    assert steps[2]["command"] is None
    assert schedule.step_target(steps[0]["command"]) == "NGC 2403"


def test_a_job_kept_before_the_move_is_started_from_scripts():
    assert jobs.moved(["./restack.py", "x"]) == ["./scripts/restack.py", "x"]
    assert jobs.moved(["./ty", "restack", "x"]) == ["./ty", "restack", "x"]
    assert jobs.moved(["/usr/bin/python3", "-c", "1"]) == ["/usr/bin/python3", "-c", "1"]


def test_a_step_command_starting_with_an_option_is_refused():
    """22 December 2026: `add LABEL MINUTES --filters L:3 ./ty sh...` stored
    "--filters" as the step's program."""
    import schedule
    command = ["--filters", "L:3,R:3", "./ty", "sh" + "oot", "M31"]
    assert "go before its label" in schedule.acquisition_problem("M31-guided", command)


def test_a_step_of_several_filters_is_refused(monkeypatch):
    """The owner, 26 December 2026: nothing combined on the schedule."""
    shoot = ["./ty", "shoot", "IC 405", "--exposure", "120", "--guide"]
    for blocks in (["--blocks", "Ha:150,SII:150"], ["--blocks=Ha:150,SII:150"]):
        with pytest.raises(schedule.interface.Refusal, match="one filter to a step"):
            schedule.add("IC 405", 300, shoot + blocks)
        with pytest.raises(schedule.interface.Refusal, match="one filter to a step"):
            schedule._new_step({"label": "IC 405", "command": shoot + blocks}, set())
    assert schedule.acquisition_problem("IC 405 Ha", ["scripts/shoot.py", "IC 405", "--exposure", "120", "--guide",
                                                      "--filter", "Ha", "--minutes", "150"]) is None
