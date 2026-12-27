"""The call when the sky clears over a bagged telescope (alert.cleared)."""

import pytest

import alert
import notify


@pytest.fixture
def told(tmp_path, monkeypatch):
    done = []
    monkeypatch.setattr(alert, "SKY_CALLED", tmp_path / "sky.json")
    monkeypatch.setattr(alert, "settings", lambda: {"call_room": "Study"})
    monkeypatch.setattr(alert, "flash", lambda room, colour, **k: done.append((room, colour)))
    monkeypatch.setattr(alert, "wake", lambda words, **k: done.append("alarm"))
    monkeypatch.setattr(notify, "send", lambda words: done.append("telegram"))

    def sky(now, state="bagged"):
        done.clear()
        thread = alert.cleared(now, lambda _: None, {"state": state, "since": 1})
        if thread:
            thread.join()
        return list(done)
    return sky


def test_lights_message_and_alarm_once_a_clear_spell(told):
    assert told("cloud") == []
    assert told("clear") == [("Study", "Green"), "telegram", "alarm"]
    assert told("clear") == [] and told("patchy") == [] and told("clear") == []
    assert told("cloud") == [] and len(told("clear")) == 3


def test_nothing_while_it_is_not_bagged(told):
    assert told("clear", "out") == [] and told("clear", "in") == []


def test_lights_that_fail_do_not_stop_the_alarm(told, monkeypatch):
    def broken(*a, **k):
        raise alert.AlertError("no bridge")
    monkeypatch.setattr(alert, "flash", broken)
    assert told("clear") == ["telegram", "alarm"]


def test_a_room_asked_for_is_called_bagged_or_not_from_when_it_was_asked(told):
    import time

    def sky(now, since):
        thread = alert.cleared(now, lambda _: None, {"state": "out", "since": 1}, room="Living room", since=since)
        if thread:
            thread.join()
            return True
        return False
    asked = time.time() - 1
    assert sky("clear", asked) and not sky("clear", asked)      # once a clear spell
    assert sky("clear", time.time() + 1)                        # a watch asked for since is a new one
