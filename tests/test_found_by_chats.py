"""Faults a tester's chats met on 1 January 2027, each as the chat met it."""
import sys
import time
from datetime import datetime, timedelta

import chattools
import diagnose
import schedule
import skylinecheck


def test_what_the_person_sees_may_come_after_an_option(monkeypatch):
    asked = {}
    monkeypatch.setattr(diagnose, "diagnose", lambda **k: {})
    monkeypatch.setattr(diagnose, "past", lambda words: asked.update(words=words) or [])
    monkeypatch.setattr(diagnose, "show", lambda got: None)
    monkeypatch.setattr(sys, "argv", chattools.TOOLS["find_fault"][4]({"what": "the stars trail to the west"}))
    diagnose.main()
    assert asked["words"] == ["the stars trail to the west"]


def test_a_steps_name_is_the_one_still_to_come():
    plan = {"steps": [{"label": "Setup", "status": "failed"}, {"label": "M45", "status": "done"}, {"label": "Setup", "status": "queued"}]}
    assert schedule.find("Setup", plan) == 2
    assert schedule.find("1", plan) == 0 and schedule.find("M45", plan) == 1


def test_steps_of_an_earlier_night_are_said_to_be(monkeypatch):
    now, then = time.time(), (datetime.now() - timedelta(days=2)).timestamp()
    steps = [{"label": "M81", "status": "done", "start": then, "end": then + 60, "progress": 1.0},
             {"label": "M45", "status": "done", "start": now - 60, "end": now, "progress": 1.0}]
    monkeypatch.setattr(schedule, "view", lambda: {"steps": steps, "shown": [0, 1], "left_out": []})
    said = []
    schedule.show(said.append)
    assert said[0].startswith("the night of ") and "M81" in said[1] and said[2] == "tonight:" and "M45" in said[3]


def test_no_frames_is_not_every_frame_clear():
    none = {c: {"frames": 0, "kept": 0} for c in skylinecheck.CLASSES}
    assert "no frames" in skylinecheck.verdict(none)
    assert skylinecheck.verdict({**none, "clear": {"frames": 5, "kept": 5}}) == "every frame clear of every limit"


def test_a_task_stopped_on_purpose_has_not_failed():
    assert chattools.state({"phase": "failed", "stop_asked": 1.0}) == "stopped"
    assert chattools.state({"phase": "failed"}) == "failed" and chattools.state({"phase": "done", "stop_asked": 1.0}) == "done"
