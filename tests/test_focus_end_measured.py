"""A focus logged with no measured end (ended_hfr None) is no star focus reference."""
import focus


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
