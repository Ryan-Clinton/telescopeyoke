"""Faults a tester's chats met on 1 January 2027, each as the chat met it."""
import contextlib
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


def test_a_candidates_report_names_the_telescope_it_was_found_with(monkeypatch):
    import report
    monkeypatch.setattr(report.config, "hardware", lambda: {"scope": {"aperture_mm": 80, "focal_length_mm": 480}, "camera": {"name": "asi533"}})
    packet = {"id": "M81-1", "object": "M81", "ra": 148.79, "dec": 69.04, "ra_hms": "09:55:09.67", "dec_dms": "+69:02:22.8", "position_error_arcsec": 0.3,
              "discovered_utc": None, "mag": 13.5, "mag_error": 0.02, "band": "Clear", "limit_5sigma": None, "last_non_detection": None, "nights_seen": 1,
              "nights_measured": 1, "checks": {}, "reference": None, "not_yet": []}
    said = report.text(packet)
    assert "80 mm telescope, 480 mm focal length (f/6.0), camera asi533" in said
    assert "None" not in said and "150P" not in said


def test_a_step_ended_early_is_not_all_done(monkeypatch):
    now = time.time()
    steps = [{"label": "M45", "status": "done", "start": now - 60, "end": now, "progress": 1.0, "stop_asked": now, "accepted": 5},
             {"label": "M81", "status": "done", "start": now - 60, "end": now, "progress": 1.0, "stop_asked": None, "accepted": 9}]
    monkeypatch.setattr(schedule, "view", lambda: {"steps": steps, "shown": [0, 1], "left_out": []})
    said = []
    schedule.show(said.append)
    assert "stopped" in said[0] and "100%" not in said[0] and "5 frames kept" in said[0]
    assert "done" in said[1] and "100%" in said[1]


def test_a_watch_with_no_end_given_has_one_still_to_come(monkeypatch):
    """Its end was 22:00 whatever the hour, so after ten at night it gave up before its first frame."""
    import skywatch
    asked = {}
    monkeypatch.setattr(skywatch, "watch", lambda until, *a, **k: asked.update(until=until) or True)
    monkeypatch.setattr(sys, "argv", ["ty skywatch"])
    with contextlib.suppress(SystemExit):
        skywatch.main()
    ahead = (datetime.strptime(asked["until"], "%H:%M") - datetime.now().replace(year=1900, month=1, day=1)).total_seconds() % 86400
    assert 2.9 * 3600 < ahead < 3.1 * 3600


def test_frames_left_for_the_final_stack_are_said():
    """"259 taken, 17 accepted, 220 stacked" read as if 242 had been thrown away."""
    import collections

    import outcome
    r = collections.defaultdict(lambda: None, session="/x/M45/20261231-002429", field="M45", captured=259, accepted=17, deferred=242, stacked=220,
                                limited_by=[], faults=[], owed=[])
    head = outcome.words(r)[0]
    assert "17 accepted as it ran, 242 left for the final stack to judge, 220 stacked" in head
