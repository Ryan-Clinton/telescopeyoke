"""Ending the night stops the schedule before the park: no further target
starts, and the step running now is stopped (20 December 2026: the runner
slewed to the next target at 22:03, after the night was called at 22:02).
No telescope, no network."""
import subprocess
import sys
import time

import schedule


def test_a_runner_starts_no_step_once_the_night_is_ended(monkeypatch, tmp_path):
    monkeypatch.setattr(schedule, "ENDED", tmp_path / "night.ended")
    monkeypatch.setattr(schedule, "RUNNER", tmp_path / "runner.pid")
    monkeypatch.setattr(schedule, "FILE", tmp_path / "schedule.json")
    monkeypatch.setattr(schedule, "hold_runner_lock", lambda: True)
    monkeypatch.setattr(schedule, "rain_guard", lambda say=None: None)
    monkeypatch.setattr(schedule, "outdoor_unready", lambda: None)
    schedule.save({"steps": [{"id": "B", "label": "B", "minutes": 30, "status": "queued", "command": ["true"]}]})
    (tmp_path / "night.ended").write_text(str(time.time() + 60))   # ended while it ran
    started = []
    said = []
    schedule.run(say=said.append, start=lambda *a, **k: started.append(a))
    assert not started and schedule.load()["steps"][0]["status"] == "queued"
    assert any("night has been ended" in s for s in said)


def test_the_night_end_stops_the_runner_and_its_running_step(monkeypatch, tmp_path):
    runner = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
    shoot = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
    try:
        monkeypatch.setattr(schedule, "RUNNER", tmp_path / "runner.pid")
        monkeypatch.setattr(schedule, "FILE", tmp_path / "schedule.json")
        (tmp_path / "runner.pid").write_text(str(runner.pid))
        schedule.save({"steps": [{"id": "A", "label": "A", "minutes": 30, "status": "running", "pid": shoot.pid},
                                 {"id": "B", "label": "B", "minutes": 30, "status": "queued"}]})
        schedule.stop_observing(say=lambda s: None, wait_s=3)
        assert runner.wait(timeout=5) is not None and shoot.wait(timeout=5) is not None
    finally:
        runner.kill()
        shoot.kill()


def test_the_person_is_told_when_the_warm_up_is_done(monkeypatch):
    import jobs
    import keeper
    import kitwatch
    launched = []
    monkeypatch.setattr(keeper, "running", lambda: True)
    monkeypatch.setattr(jobs, "launch", lambda name, cmd, after=(), **k: launched.append((name, after)) or name + "-id")
    monkeypatch.setattr(schedule, "keep_sky_scores", lambda: None)
    monkeypatch.setattr(schedule, "make_pictures", lambda: None)
    monkeypatch.setattr(schedule, "start_backup", lambda: None)
    monkeypatch.setattr(schedule, "keeper_stop", lambda: ["true"])
    monkeypatch.setattr(kitwatch, "status", lambda: {"state": "out"})
    schedule.release_camera()
    assert launched == [("keeper-stop", ()), ("ready-to-come-in", ("keeper-stop-id",))]
    launched.clear()
    monkeypatch.setattr(kitwatch, "status", lambda: {"state": "in"})
    schedule.release_camera()
    assert launched == [("keeper-stop", ())]


def _night(monkeypatch, tmp_path, order, at_home=False, sessions=("M31",)):
    """end() with every device and service stood in for, each logging itself."""
    monkeypatch.setattr(schedule, "ENDED", tmp_path / "night.ended")
    monkeypatch.setattr(schedule, "stop_observing", lambda say=None: order.append("stop steps"))
    monkeypatch.setattr(schedule, "stop_guiding", lambda say=None: order.append("stop guiding") or True)
    where = {"at_home": at_home}
    monkeypatch.setattr(schedule, "mount_state", lambda run: dict(where, state="tracking"))

    def home(h):
        order.append("park")
        where["at_home"] = True
    monkeypatch.setattr(schedule, "go_home", home)
    monkeypatch.setattr(schedule, "release_camera", lambda: order.append("warm") or True)
    monkeypatch.setattr(schedule, "dawn_flats", lambda: order.append("flats") or "Dawn flats started.")
    monkeypatch.setattr(schedule, "rain_due", lambda: None)
    monkeypatch.setattr(schedule, "coming_in_tonight", lambda now=None: None)
    monkeypatch.setattr(schedule, "tidy", lambda say=None: order.append("tidy"))
    monkeypatch.setattr(schedule, "rain_guard", lambda say=None: order.append("rain watch"))
    monkeypatch.setattr(schedule, "tonight", lambda now=None: list(sessions))
    monkeypatch.setattr(schedule, "summary", lambda s: order.append("summary") or "M31, 40 frames")
    from broadcast import director
    monkeypatch.setattr(director, "clear", lambda: None)
    return lambda words, say=None: order.append("phone")


def test_ended_by_the_person_it_parks_and_warms_before_anything_else(monkeypatch, tmp_path):
    """22 December 2026: on the person's word, park and warm at once, no
    dawn flats; the watchers, the summary and the message come after."""
    order, said = [], []
    send = _night(monkeypatch, tmp_path, order)
    assert schedule.end(say=said.append, send=send, asked=True) is True
    assert order[:4] == ["stop steps", "stop guiding", "park", "warm"]
    assert "flats" not in order
    assert order.index("warm") < order.index("tidy") < order.index("summary") < order.index("phone")
    assert (tmp_path / "night.ended").exists()
    marks = [s.split("night end: ", 1)[1] for s in said if "night end: " in s]
    assert marks[:6] == ["asked by the person", "no further step will start", "guiding stopped", "park asked",
                         "parked (by the axis readouts)", "camera warm-up started"]
    assert any("No dawn flats: you ended the night." in s for s in said)


def test_ended_by_itself_at_dawn_it_takes_the_flats(monkeypatch, tmp_path):
    order = []
    send = _night(monkeypatch, tmp_path, order)
    schedule.end(say=lambda s: None, send=send)
    assert order[:4] == ["stop steps", "stop guiding", "park", "flats"]
    assert "warm" not in order            # the flats warm the camera after them
