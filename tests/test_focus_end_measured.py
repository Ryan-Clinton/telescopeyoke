"""focus_motor reports where it ended only as measured there: a run whose
last look found no stars ends with ended_hfr None, never an earlier best,
and better_or_back keeps no such run."""
import focus


class Motor:
    def __init__(self):
        self.at = 0

    def move(self, n):
        self.at += n


def run(blind_at_end, tmp_path):
    motor = Motor()
    calls = {"n": 0}

    def read(frames):
        calls["n"] += 1
        hfr = 2.0 + abs(motor.at - 40) / 40          # best focus at +40
        return [None] * frames if blind_at_end and calls["stop"] else [hfr] * frames
    calls["stop"] = False
    live = focus.Broadcast("auto", 2.0, path=tmp_path / "live.json")
    orig_stage = live.stage

    def stage(name):
        if name == "to the best":
            calls["stop"] = True
        return orig_stage(name)
    live.stage = stage
    return focus.focus_motor(motor, read, 2.0, say=lambda *a: None, live=live, slack=0)


def test_an_unmeasured_end_is_none(tmp_path):
    result = run(True, tmp_path)
    assert result["ended_hfr"] is None


def test_a_measured_end_is_kept(tmp_path):
    result = run(False, tmp_path)
    assert result["ended_hfr"] is not None


def test_better_or_back_keeps_no_unmeasured_end():
    class Drive:
        moved = 0
        homed = False

        def home(self, backlash):
            Drive.homed = True
    out = focus.better_or_back(Drive(), lambda: {"readings": [(0, 2.5)], "fit": {"ok": True}, "ended_hfr": None},
                               0, say=lambda *a: None)
    assert out["kept"] is False and Drive.homed


def test_an_unmeasured_end_is_no_star_focus_reference(tmp_path, monkeypatch):
    import json
    import refocus
    log = tmp_path / "focus-log.jsonl"
    log.write_text(json.dumps({"time": 100.0, "position": -17000, "ended_hfr": 1.9, "focuser_c": 5.0}) + "\n"
                   + json.dumps({"time": 200.0, "position": -9000, "ended_hfr": None, "focuser_c": 4.0}) + "\n")
    assert focus.last_star_focus(log)["position"] == -17000
    monkeypatch.setattr(refocus.filepaths, "focus_log", lambda: log)
    monkeypatch.setattr(refocus, "temperature_log", lambda: tmp_path / "none.jsonl")
    assert refocus.last_focus(now=300.0) == (100.0, 5.0)
