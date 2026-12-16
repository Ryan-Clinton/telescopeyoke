"""An order between frames uses the run's exposure in seconds (16 December
2026: "extend -45" crashed a run whose --exposure was given as text)."""
import types

import shoot


def test_extend_with_frames_uses_seconds(monkeypatch):
    monkeypatch.setattr(shoot, "note_order", lambda *a: None)
    args = types.SimpleNamespace(minutes=18.0, frames=18, exposure="60", accepted=None, most=None)
    shoot.take_valued(args, "extend -6", 60.0)
    assert args.frames == 12 and args.minutes == 12.0
