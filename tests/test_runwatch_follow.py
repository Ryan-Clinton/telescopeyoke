"""runwatch --follow moves to a newer run as soon as it starts, not after
the old one has been quiet for GIVE_UP (5 December 2026). No camera.

Run: python3 -m pytest tests/test_runwatch_follow.py"""
import types

import runwatch


def test_a_newer_run_ends_the_watch_on_the_old(tmp_path, monkeypatch):
    old, new = tmp_path / "M31" / "a", tmp_path / "M31" / "b"
    for s in (old, new):
        s.mkdir(parents=True)
        (s / "session.json").write_text('{"exposure": 60}')
    monkeypatch.setattr(runwatch, "newest_session", lambda base=None: new)
    monkeypatch.setattr(runwatch.Watch, "look", lambda self, now=None: [])
    said = []
    args = types.SimpleNamespace(session=str(old), once=False, every=0, follow=True)
    out = runwatch.run(args, say=said.append, sleep=lambda s: None, clock=lambda: 0.0)
    assert out["ended"] is False and "newer run" in said[-1]


def test_without_follow_it_stays(tmp_path, monkeypatch):
    old = tmp_path / "M31" / "a"
    old.mkdir(parents=True)
    (old / "session.json").write_text('{"exposure": 60}')
    monkeypatch.setattr(runwatch, "newest_session", lambda base=None: tmp_path / "other")
    monkeypatch.setattr(runwatch.Watch, "look", lambda self, now=None: [])
    args = types.SimpleNamespace(session=str(old), once=True, every=0, follow=False)
    assert runwatch.run(args, say=lambda s: None, sleep=lambda s: None, clock=lambda: 0.0)["session"] == str(old)
