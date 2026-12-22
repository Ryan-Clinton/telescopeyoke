"""A target lost to cloud goes again when stars show, for the frames it owes
(20 December 2026). No telescope, no network."""
from pathlib import Path
import time
from datetime import datetime, timedelta

import schedule


def step(until, **more):
    return {"id": "A", "label": "A", "minutes": 30, "status": "failed", "started": time.time() - 600, "until": until,
            "command": ["./shoot.py", "A", "--accepted", "37", "--minutes", "120"], **more}


def test_it_waits_for_stars_then_takes_what_it_owes(monkeypatch, tmp_path):
    import config
    monkeypatch.setattr(config, "DATA", tmp_path)
    monkeypatch.setattr(schedule, "FILE", tmp_path / "schedule.json")
    later = f"{datetime.now() + timedelta(hours=3):%H:%M}"
    first = step(later)
    schedule.save({"steps": [first, step(later, id="B", label="B", status="queued")]})
    assert schedule.after_cloud(first, {"accepted": 3})
    _, watch, again, other = schedule.load()["steps"]
    assert Path(watch["command"][0]).name == "skywatch.py" and watch["status"] == again["status"] == "queued"
    assert again["command"][3] == "34" and again["until"] == later and other["id"] == "B"


def test_no_end_of_its_own_or_too_little_time_left_is_not_waited_for(monkeypatch, tmp_path):
    monkeypatch.setattr(schedule, "FILE", tmp_path / "schedule.json")
    assert not schedule.after_cloud(step(None))
    assert not schedule.after_cloud(step(f"{datetime.now() + timedelta(minutes=5):%H:%M}"))


def test_a_star_watch_that_reaches_its_time_is_not_a_fault():
    began = time.time() - 600
    watch = {"command": ["./skywatch.py", "--until", f"{datetime.now():%H:%M}"], "started": began}
    assert schedule.watched_out(watch, 1)
    assert not schedule.watched_out(watch, 2)
    assert not schedule.watched_out({**watch, "command": ["./skywatch.py", "--until",
                                                          f"{datetime.now() + timedelta(hours=1):%H:%M}"]}, 1)


def test_a_night_ended_or_a_stop_is_never_waited_out(monkeypatch, tmp_path):
    import config
    monkeypatch.setattr(schedule, "FILE", tmp_path / "schedule.json")
    monkeypatch.setattr(config, "DATA", tmp_path)
    later = f"{datetime.now() + timedelta(hours=3):%H:%M}"
    assert not schedule.after_cloud(step(later, stop_asked=time.time()))
    (tmp_path / "cache").mkdir()
    (tmp_path / "cache" / "night.ended").write_text(str(time.time()))
    assert not schedule.after_cloud(step(later))
