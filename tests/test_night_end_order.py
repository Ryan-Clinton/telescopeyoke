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
    monkeypatch.setattr(schedule, "keeper_stop", lambda: ["true"])
    monkeypatch.setattr(kitwatch, "status", lambda: {"state": "out"})
    schedule.release_camera()
    assert launched == [("keeper-stop", ()), ("ready-to-come-in", ("keeper-stop-id:ended",))]
    launched.clear()
    monkeypatch.setattr(kitwatch, "status", lambda: {"state": "in"})
    schedule.release_camera()
    assert launched == [("keeper-stop", ())]


def _night(monkeypatch, tmp_path, order, at_home=False, sessions=("M31",), parks=True, warms=True,
           left=(), guiding="stopped", kit="out"):
    """end() with every device and service stood in for, each logging itself."""
    monkeypatch.setattr(schedule, "ENDED", tmp_path / "night.ended")
    monkeypatch.setattr(schedule, "stop_observing", lambda say=None: order.append("stop steps") or list(left))
    monkeypatch.setattr(schedule, "stop_guiding", lambda say=None: order.append("stop guiding") or guiding)
    where = {"at_home": at_home}
    monkeypatch.setattr(schedule, "mount_state", lambda run: dict(where, state="tracking"))

    def home(h):
        order.append("park")
        where["at_home"] = parks
    monkeypatch.setattr(schedule, "go_home", home)
    monkeypatch.setattr(schedule, "release_camera", lambda: order.append("warm") or warms)
    monkeypatch.setattr(schedule, "dawn_flats", lambda: order.append("flats") or "Dawn flats started.")
    monkeypatch.setattr(schedule, "rain_due", lambda: None)
    monkeypatch.setattr(schedule, "coming_in_tonight", lambda now=None: None)
    monkeypatch.setattr(schedule, "tidy", lambda say=None, indoors=False: order.append("tidy indoors" if indoors else "tidy"))
    monkeypatch.setattr(schedule, "after_the_night", lambda at, say=None: order.append("follow"))
    monkeypatch.setattr(schedule, "kit_state", lambda: kit)
    monkeypatch.setattr(schedule, "rain_guard", lambda say=None: order.append("rain watch"))
    monkeypatch.setattr(schedule, "tonight", lambda now=None: list(sessions))
    monkeypatch.setattr(schedule, "summary", lambda s: order.append("summary") or "M31, 40 frames")
    from broadcast import director
    monkeypatch.setattr(director, "clear", lambda: None)
    return lambda words, say=None: order.append(("phone", words))


def _marks(said):
    return [s.split("night end: ", 1)[1] for s in said if "night end: " in s]


def test_ended_by_the_person_it_warms_and_parks_before_anything_else(monkeypatch, tmp_path):
    """22 December 2026: on the person's word, warm and park at once, no
    dawn flats; the watchers, the summary and the message come after."""
    order, said = [], []
    send = _night(monkeypatch, tmp_path, order)
    assert schedule.end(say=said.append, send=send, asked=True) is True
    assert order[:4] == ["stop steps", "stop guiding", "warm", "park"]
    assert "flats" not in order
    assert order.index("park") < order.index("tidy") < order.index("summary")
    assert (tmp_path / "night.ended").exists()
    assert _marks(said)[:7] == ["asked by the person", "no further step will start (night.ended written)",
                                "observing stopped (confirmed)", "guiding stopped (PHD2 says Stopped)",
                                "camera warm-up started", "park asked", "parked (by the axis readouts)"]
    assert any("No dawn flats: you ended the night." in s for s in said)


def test_a_failed_park_does_not_hold_the_warm_up(monkeypatch, tmp_path):
    order, said = [], []
    send = _night(monkeypatch, tmp_path, order, parks=False)
    assert schedule.end(say=said.append, send=send, asked=True) is False
    assert order.index("warm") < order.index("park")
    assert "NOT parked: tracking" in _marks(said)
    assert "could NOT be parked" in order[-1][1]


def test_a_failed_warm_up_does_not_hold_the_park(monkeypatch, tmp_path):
    order, said = [], []
    send = _night(monkeypatch, tmp_path, order, warms=False)
    assert schedule.end(say=said.append, send=send, asked=True) is True
    assert "park" in order
    assert "camera: no cooled camera held, nothing to warm" in _marks(said)


def test_an_unwritable_night_end_is_said_and_steps_are_still_stopped(monkeypatch, tmp_path):
    order, said = [], []
    send = _night(monkeypatch, tmp_path, order)
    blocker = tmp_path / "file"
    blocker.write_text("")
    monkeypatch.setattr(schedule, "ENDED", blocker / "night.ended")       # under a file: cannot be made
    schedule.end(say=said.append, send=send, asked=True)
    assert any(m.startswith("FAILED to record the night's end") for m in _marks(said))
    assert "stop steps" in order and "PROBLEMS: the night's end could not be recorded" in order[-1][1]


def test_an_observing_process_that_will_not_stop_means_no_park(monkeypatch, tmp_path):
    order, said = [], []
    send = _night(monkeypatch, tmp_path, order, left=(4242,))
    assert schedule.end(say=said.append, send=send, asked=True) is False
    assert "park" not in order and "warm" in order
    assert "FAILED: observing process 4242 still running" in _marks(said)
    assert "park NOT asked: an observing process is still running and may command the mount" in _marks(said)
    assert "observing process 4242 could not be stopped" in order[-1][1]


def test_phd2_not_confirmed_stopped_is_said(monkeypatch, tmp_path):
    order, said = [], []
    send = _night(monkeypatch, tmp_path, order, guiding="asked to stop, still Guiding after 10 s")
    schedule.end(say=said.append, send=send, asked=True)
    assert "guiding NOT confirmed stopped: asked to stop, still Guiding after 10 s" in _marks(said)
    assert "PHD2: asked to stop" in order[-1][1]


def test_ended_by_itself_at_dawn_it_parks_then_takes_the_flats(monkeypatch, tmp_path):
    order = []
    send = _night(monkeypatch, tmp_path, order)
    schedule.end(say=lambda s: None, send=send)
    assert order[:4] == ["stop steps", "stop guiding", "park", "flats"]
    assert "warm" not in order            # the flats warm the camera after them


def test_the_outdoor_watchers_stay_until_the_kit_is_in(monkeypatch):
    import host
    lines = {101: ["python3", "scripts/skycam.py", "--watch"], 102: ["python3", "scripts/liveview.py"],
             103: ["python3", "scripts/rain.py", "--wake"], 104: ["python3", "scripts/runwatch.py"]}
    stopped = []
    monkeypatch.setattr(schedule, "stop_guiding", lambda say=None: "not running")
    monkeypatch.setattr(host, "ours", lambda: list(lines.items()))
    monkeypatch.setattr(host, "interrupt", lambda pid: stopped.append(pid) or lines.pop(pid, None))
    monkeypatch.setattr(schedule, "alive", lambda pid: int(pid) in lines)
    said = schedule.tidy(say=lambda s: None, wait_s=1)
    assert stopped == [104]
    assert sum("left running, until the telescope is in" in s for s in said) == 3
    said = schedule.tidy(say=lambda s: None, wait_s=1, indoors=True)
    assert sorted(stopped) == [101, 102, 103, 104]


def test_no_phd2_running_is_not_running_and_never_ends_the_night_end():
    """phd2.Phd2 says a refused connection as a Refusal, a SystemExit: it
    passed `except Exception` and stopped the night's end before the park
    whenever PHD2 was not running (found 22 December 2026). Nothing listens
    on PHD2's port in the tests (conftest refuses it)."""
    assert schedule.stop_guiding(say=lambda s: None) == "not running"


def test_a_rain_watch_just_started_gets_its_first_look_before_the_night_is_held(monkeypatch, tmp_path):
    """22 December 2026: the runner started the watch and refused the night
    in the same second because that watch had made no look yet."""
    monkeypatch.setattr(schedule, "ENDED", tmp_path / "night.ended")
    monkeypatch.setattr(schedule, "RUNNER", tmp_path / "runner.pid")
    monkeypatch.setattr(schedule, "FILE", tmp_path / "schedule.json")
    monkeypatch.setattr(schedule, "hold_runner_lock", lambda: True)
    monkeypatch.setattr(schedule, "rain_guard", lambda say=None: None)
    answers = iter(["the rain watch is running but no look in the last 30 min (hung?)"] * 2 + [None] * 99)
    monkeypatch.setattr(schedule, "outdoor_unready", lambda: next(answers))
    schedule.save({"steps": []})
    slept, said = [], []
    schedule.run(say=said.append, sleep=slept.append, start=lambda *a, **k: None)
    assert slept[:2] == [10, 10] and not any(s.startswith("Not starting") for s in said)
    answers = iter(["the rain watch is running but no look in the last 30 min (hung?)"] * 99)
    monkeypatch.setattr(schedule, "outdoor_unready", lambda: next(answers))
    said = []
    assert schedule.run(say=said.append, sleep=lambda s: None, start=lambda *a, **k: None) is False
    assert any(s.startswith("Not starting: the rain watch") for s in said)


def test_the_night_end_closes_the_running_and_queued_steps(monkeypatch, tmp_path):
    """22 December 2026, the pretend night: after the end, the stopped step
    still read 'running' and the next 'queued'."""
    order, said = [], []
    send = _night(monkeypatch, tmp_path, order)
    monkeypatch.setattr(schedule, "FILE", tmp_path / "schedule.json")
    schedule.save({"steps": [
        {"id": "A", "label": "A", "minutes": 5, "status": "done", "command": ["true"]},
        {"id": "B", "label": "B", "minutes": 20, "status": "running", "pid": 4242, "command": ["true"]},
        {"id": "C", "label": "C", "minutes": 10, "status": "queued", "command": ["true"]}]})
    schedule.end(say=said.append, send=send, asked=True)
    steps = {s["id"]: s for s in schedule.load()["steps"]}
    assert steps["A"]["status"] == "done"
    assert steps["B"]["status"] == "skipped" and steps["B"]["interrupted"]
    assert steps["C"]["status"] == "skipped" and "night was ended" in steps["C"]["why"]


def test_an_exception_starting_the_warm_up_never_stops_the_park(monkeypatch, tmp_path):
    """GB-04: an error raised starting the warm-up (a job that cannot be
    launched, the keeper not answering), not only 'no camera'."""
    order, said = [], []
    send = _night(monkeypatch, tmp_path, order)

    def broken():
        order.append("warm")
        raise OSError("the keeper did not answer")
    monkeypatch.setattr(schedule, "release_camera", broken)
    assert schedule.end(say=said.append, send=send, asked=True) is True
    assert order.index("warm") < order.index("park")
    assert any(m.startswith("FAILED to start the camera's warm-up") for m in _marks(said))
    assert "the camera's warm-up could not be started" in order[-1][1]


def test_a_failed_park_never_holds_the_warm_up_even_when_parking_raises(monkeypatch, tmp_path):
    order, said = [], []
    send = _night(monkeypatch, tmp_path, order)

    def home(h):
        order.append("park")
        raise OSError("the mount did not answer")
    monkeypatch.setattr(schedule, "go_home", home)
    assert schedule.end(say=said.append, send=send, asked=True) is False
    assert order.index("warm") < order.index("park")
    # GC-02: the exception is caught: the rain watch kept and the person told why.
    assert "rain watch" in order
    assert any(m.startswith("park FAILED") for m in _marks(said))
    assert "could NOT be parked" in order[-1][1] and "the park failed (the mount did not answer)" in order[-1][1]


def test_ready_to_bring_in_only_when_parked_and_the_camera_let_go():
    """GB-03: warming now starts before the park, so its end alone proves
    nothing about the mount."""
    warm = {"warmed": True}
    assert schedule.come_in_words({"at_home": True}, False, warm).startswith("Parked, the camera's warm-up finished")
    assert "NOT parked" in schedule.come_in_words({"at_home": False, "state": "tracking"}, False)
    assert "not confirmed" in schedule.come_in_words(None, False)
    assert "NOT been let go" in schedule.come_in_words({"at_home": True}, True)
    assert schedule.come_in_words({"at_home": False}, True).startswith("NOT ready")


def test_ready_to_bring_in_needs_a_finished_warm_up_kept(tmp_path, monkeypatch):
    """GC-01: a keeper gone quiet (crashed, USB lost, warm-up timed out) is
    not a warm camera; only the keeper's own kept ending says so."""
    import keeper
    monkeypatch.setattr(keeper, "ENDED", tmp_path / "keeper-ended.json")
    parked = {"at_home": True}
    assert "no recorded end" in schedule.come_in_words(parked, False, keeper.ended_since(0))
    keeper.record_end({"warmed": False, "broke": None, "words": "The camera's warm-up was cut short at -5.0 °C"})
    told = schedule.come_in_words(parked, False, keeper.ended_since(0))
    assert told.startswith("NOT ready") and "did not finish" in told and "cut short" in told
    keeper.record_end({"warmed": True, "broke": "USB gone", "words": None})
    assert schedule.come_in_words(parked, False, keeper.ended_since(0)).startswith("NOT ready")
    keeper.record_end({"warmed": True, "broke": None, "words": None})
    assert schedule.come_in_words(parked, False, keeper.ended_since(0)).startswith("Parked")
    assert keeper.ended_since(time.time() + 60) is None      # an ending from before the warm-up was asked
    assert keeper.warmed_words(True, 15.0, 14.0, True, -10.0).endswith(keeper.SAFE)
    assert not keeper.warmed_words(False, 15.0, 14.0, True, -10.0).endswith(keeper.SAFE)
    assert not keeper.warmed_words(True, -5.0, 14.0, False, -10.0).endswith(keeper.SAFE)


def test_a_goal_is_pending_while_the_quality_pass_has_frames_to_judge(monkeypatch):
    """GB-07: Tabby read 'short: 9 of 28' with 19 frames set aside for the
    quality pass; after it, its stacked count stands."""
    import outcome
    step = {"id": "t", "label": "t", "started": 1, "finished": 2}
    monkeypatch.setattr(schedule, "load", lambda: {"steps": [step]})
    monkeypatch.setattr(outcome, "during", lambda *a, **k: ["s"])
    record = {"accepted": 9, "deferred": 19, "stacked": None, "requested": 28, "goals": {},
              "worth_it": "not judged", "searchable": "not judged"}
    monkeypatch.setattr(outcome, "of_session", lambda s: record)
    command = ["./scripts/starwatch.py", "tabby"]
    assert schedule.achieved(step, command) == {"achieved": "pending", "accepted": 9, "wanted": 28}
    record.update(stacked=28)
    assert schedule.achieved(step, command)["achieved"] == "met"
    record.update(stacked=12)
    assert schedule.achieved(step, command) == {"achieved": "short", "accepted": 12, "wanted": 28}


def test_one_install_never_counts_another_installs_processes(tmp_path):
    """GB-01: the same script names, two installs: a process is ours only with
    our checkout and our data settings."""
    import host
    root = tmp_path / "checkout"
    (root / "scripts").mkdir(parents=True)
    words = ["python3", "scripts/rain.py", "--watch", "--wake"]
    a = host.install_of(1, words, environ={"TY_DATA": "/data/a"}, cwd=str(root))
    b = host.install_of(2, words, environ={"TY_DATA": "/data/b"}, cwd=str(root))
    real = host.install_of(3, words, environ={}, cwd=str(root))
    demo = host.install_of(4, words, environ={"TY_DEMO": "1"}, cwd=str(root))
    other = host.install_of(5, words, environ={}, cwd=str(tmp_path / "clone"))
    assert len({a, b, real, demo, other}) == 5
    assert a[0] == str(root.resolve()) and a[1] == "/data/a"
    assert host.install_of(6, ["sleep", "60"], environ={}, cwd=str(root)) is None


class _Phd2:
    """A pretend PHD2 link: guiding, and whether it stops or lets go."""
    def __init__(self, stops, lets_go):
        self.stops, self.lets_go, self.state, self.connected = stops, lets_go, "Guiding", True
        self.mount = "On-camera"

    def call(self, method, params=None):
        if method == "get_app_state":
            return self.state
        if method == "stop_capture" and self.stops:
            self.state = "Stopped"
        if method == "set_connected" and self.lets_go:
            self.connected = False
        if method == "get_connected":
            return self.connected
        if method == "get_current_equipment":
            return {"mount": {"name": self.mount}}

    def close(self):
        pass


def _phd2(monkeypatch, link):
    import phd2
    monkeypatch.setattr(phd2, "Phd2", lambda *a, **k: link)
    monkeypatch.setattr(phd2, "address", lambda: ("127.0.0.1", 4400))
    monkeypatch.setattr(schedule.time, "sleep", lambda s: None)


def test_phd2_stopped_disconnected_and_still_guiding_are_told_apart(monkeypatch):
    """GB-05."""
    _phd2(monkeypatch, _Phd2(stops=True, lets_go=True))
    assert schedule.stop_guiding(say=lambda s: None, wait_s=0.01) == "stopped"
    _phd2(monkeypatch, _Phd2(stops=False, lets_go=True))
    assert schedule.stop_guiding(say=lambda s: None, wait_s=0.01) == "disconnected"
    _phd2(monkeypatch, _Phd2(stops=False, lets_go=False))
    assert schedule.stop_guiding(say=lambda s: None, wait_s=0.01).startswith(schedule.STILL_GUIDING)


def test_phd2_unreachable_is_not_called_not_running(monkeypatch):
    import interface
    import phd2

    def timed_out(*a, **k):
        raise interface.Refusal("PHD2_NOT_RUNNING", "timed out")
    monkeypatch.setattr(phd2, "Phd2", timed_out)
    assert schedule.stop_guiding(say=lambda s: None).startswith("PHD2 could not be reached")


def test_no_park_while_phd2_still_guides(monkeypatch, tmp_path):
    order, said = [], []
    send = _night(monkeypatch, tmp_path, order, guiding="still guiding: asked to stop and to disconnect")
    schedule.end(say=said.append, send=send, asked=True)
    assert "park" not in order
    assert any("park NOT asked: PHD2 is still guiding" in m for m in _marks(said))


def test_a_disconnected_phd2_lets_the_park_go_on_and_is_said(monkeypatch, tmp_path):
    order, said = [], []
    send = _night(monkeypatch, tmp_path, order, guiding="disconnected")
    schedule.end(say=said.append, send=send, asked=True)
    assert "park" in order
    assert any("PHD2's equipment disconnected" in m for m in _marks(said))


def test_still_guiding_through_eqmod_lets_the_park_go_on(monkeypatch, tmp_path):
    """EQMod refuses guide pulses while it is not tracking (its simulator,
    gate-c/eqmod-pulses.log): through it the park goes on; any other way holds it."""
    link = _Phd2(stops=False, lets_go=False)
    link.mount = "INDI Mount [EQMod Mount]"
    _phd2(monkeypatch, link)
    guiding = schedule.stop_guiding(say=lambda s: None, wait_s=0.01)
    assert guiding.startswith(schedule.STILL_GUIDING) and schedule.EQMOD in guiding
    order, said = [], []
    send = _night(monkeypatch, tmp_path, order, guiding=guiding)
    schedule.end(say=said.append, send=send, asked=True)
    assert "park" in order
    assert any("refuses guide pulses while it is not tracking" in m for m in _marks(said))
