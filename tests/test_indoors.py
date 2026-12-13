"""The rain alert's "kit indoors": a telescope device plugged in now is the kit
out, whatever kitwatch recorded (13 December 2026: "in since 8 December"
still stood with the scope out and in use)."""
import alert
import kitwatch


def test_plugged_in_beats_an_old_in(monkeypatch):
    monkeypatch.setattr(kitwatch, "status", lambda: {"state": "in", "since": 0})
    monkeypatch.setattr(kitwatch, "present", lambda: {"1a86:7523"})
    assert alert.indoors() is False


def test_unplugged_after_a_record_is_in(monkeypatch):
    monkeypatch.setattr(kitwatch, "status", lambda: {"state": "in", "since": 0})
    monkeypatch.setattr(kitwatch, "present", lambda: set())
    assert alert.indoors() is True
