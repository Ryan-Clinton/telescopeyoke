"""Someone turning the bolts is told before anything moves (26 December 2026)."""
import time

import pytest

import host
import mount
import notify
import records


@pytest.fixture
def said(monkeypatch, tmp_path):
    heard = []
    monkeypatch.setattr(mount, "HANDS_FILE", tmp_path / "hands.json")
    monkeypatch.setattr(mount, "HANDS_WAIT_S", 0)
    monkeypatch.setattr(host, "speak", heard.append)
    monkeypatch.setattr(notify, "send", lambda words: None)
    return heard


def test_told_once_and_only_with_someone_there(said):
    assert not mount.warn_hands("It is about to move.") and not said
    mount.hands_on()
    assert mount.warn_hands("It is about to move.")
    assert said == ["Stop turning the bolts. It is about to move."]
    assert not mount.warn_hands("It is about to move.") and len(said) == 1


def test_not_told_long_after(said):
    records.write(mount.HANDS_FILE, {"at": time.time() - mount.HANDS_S - 1})
    assert not mount.warn_hands("It is about to move.") and not said
