"""The rain alert's "kit indoors" is the owner's recorded word alone (18 December 2026)."""
import alert
import kitwatch


def test_record_alone_decides(monkeypatch):
    for plugged in ({"1a86:7523"}, set()):
        monkeypatch.setattr(kitwatch, "present", lambda p=plugged: p)
        monkeypatch.setattr(kitwatch, "status", lambda: {"state": "in", "since": 0})
        assert alert.indoors() is True
        monkeypatch.setattr(kitwatch, "status", lambda: {"state": "out", "since": 0})
        assert alert.indoors() is False
