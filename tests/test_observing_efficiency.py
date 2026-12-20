"""The schedule's hand-overs between steps, and what a night is told when it
goes wrong, with no telescope: pretend steps, sessions and clocks."""
import json
import signal
import subprocess
import sys
import time
import types

import pytest

import guider
import history
import interface
import outcome
import patrol
import readiness
import runwatch
import schedule
from planning import windows


def step(**fields):
    return {"id": "a", "label": "a", "status": "queued", "command": ["shoot.py", "M31"], "minutes": 60, **fields}


# --- one protected start after another ---------------------------------------
def test_a_due_deadline_step_still_ends_at_the_hard_window(monkeypatch):
    now = time.time()
    due, hard = step(id="due", deadline="x"), step(id="hard", not_before="y")
    monkeypatch.setattr(windows, "protection", lambda s: "hard" if s["id"] == "hard" else "deadline")
    monkeypatch.setattr(windows, "launch_at", lambda s, *a, **k: now + 3600 if s["id"] == "hard" else now - 1)
    monkeypatch.setattr(windows, "_clock", lambda *a: now + 7200)
    assert windows.choose([due, hard], now)[:2] == (due, now + 3600)
    monkeypatch.setattr(windows, "launch_at", lambda s, *a, **k: now + 300 if s["id"] == "hard" else now - 1)
    chosen, _, wait = windows.choose([due, hard], now)
    assert chosen is None and wait == pytest.approx(300)
    monkeypatch.setattr(windows, "launch_at", lambda s, *a, **k: now - 1)
    assert windows.choose([due, hard], now)[:2] == (hard, None)


def test_a_deadline_step_started_late_still_ends_by_its_deadline(monkeypatch):
    now = time.time()
    monkeypatch.setattr(windows, "setup_seconds", lambda *a, **k: 0.0)
    clock = {"soon": now + 1200, "later": now + 600}
    due = step(deadline="soon", minutes=30, command=["shoot.py", "M31"])
    chosen, until, _ = windows.choose([due], now, {}, when=lambda text, at: clock[text])
    assert chosen is due and until == now + 1200
    monkeypatch.setattr(schedule, "kill_after", lambda cut: schedule.KILL_PROTECTED_S)
    monkeypatch.setattr(schedule, "not_before", lambda text, at, sunset=None: clock[text])
    command, _ = schedule.prepared(due, now, cut=until)
    kill, stop = int(command[2].split("=")[1]), int(command[3])
    assert float(command[command.index("--minutes") + 1]) * 60 < stop and stop + kill <= 1200


def test_extending_stops_short_of_the_steps_own_deadline(monkeypatch):
    now = time.time()
    running = step(status="running", started=now, minutes=20, deadline="x")
    monkeypatch.setattr(schedule, "load", lambda: {"steps": [running]})
    monkeypatch.setattr(schedule, "not_before", lambda text, at: now + 1500)
    with pytest.raises(interface.Refusal, match="own deadline"):
        schedule.extend(10, tell=lambda words: None)


@pytest.mark.parametrize("fields, cut", [({"deadline": "x"}, None), ({"until": "x"}, 1200), ({"until": "soon"}, 1260)])
def test_an_end_is_kept_however_the_step_was_chosen(monkeypatch, fields, cut):
    """The windows off, or an `until` at the cutoff: told early, and killed by the end."""
    now = time.time()
    monkeypatch.setattr(schedule, "not_before", lambda text, at, sunset=None: now + 1200)
    monkeypatch.setattr(schedule, "kill_after", lambda cut: schedule.KILL_PROTECTED_S)
    command, _ = schedule.prepared(step(minutes=30, **fields), now, cut=cut and now + cut)
    kill, stop = int(command[2].split("=")[1]), int(command[3])
    end = cut or 1200
    told = float(command[command.index("--minutes") + 1]) * 60
    assert told <= end - schedule.BACKSTOP_S + 3 and stop + kill <= end + 1


def test_an_extension_never_carries_the_hard_stop_past_its_deadline(monkeypatch):
    now, plan = time.time(), {}
    running = step(status="running", started=now, minutes=10, deadline="x")
    plan["steps"] = [running]
    monkeypatch.setattr(schedule, "load", lambda: plan)
    monkeypatch.setattr(schedule, "save", lambda p: None)
    monkeypatch.setattr(schedule, "not_before", lambda text, at: now + 1200)
    monkeypatch.setattr(schedule, "kill_after", lambda cut: schedule.KILL_PROTECTED_S)
    schedule.extend(10, tell=lambda words: None)
    assert running["stop_by"] == pytest.approx(now + 1200 - schedule.KILL_PROTECTED_S)
    running.update(stop_by=time.time() - 1, extended_s=600)
    assert schedule.backstop("a", 3600, [sys.executable, "-c", "import time; time.sleep(30)"],
                             sleep=lambda s: time.sleep(0.2)) == 124


def test_a_cut_shortens_a_step_and_never_lengthens_it():
    now = time.time()
    short = step(minutes=10, command=["shoot.py", "M31", "--minutes", "10"])
    plenty = schedule.prepared(short, now, cut=now + 3600)[0]
    assert plenty.count("--minutes") == 1 and plenty[plenty.index("--minutes") + 1] == "10"
    tight = schedule.prepared(dict(short, minutes=60, command=["shoot.py", "M31", "--minutes", "60"]), now, cut=now + 1800)[0]
    assert tight.count("--minutes") == 1 and float(tight[tight.index("--minutes") + 1]) < 30


def test_extending_stops_short_of_the_next_protected_start(monkeypatch):
    now = time.time()
    monkeypatch.setattr(schedule, "choosing", lambda: True)
    monkeypatch.setattr(windows, "launch_at", lambda s, *a, **k: now + 1200)
    monkeypatch.setattr(windows, "costs", lambda: None)
    assert schedule.must_start(step(deadline="x"), now) == now + 1200


@pytest.mark.skipif(sys.platform == "win32", reason="process groups")
def test_the_backstop_stops_what_the_step_started_too(tmp_path, monkeypatch):
    monkeypatch.setattr(schedule, "load", lambda: {"steps": []})
    told = tmp_path / "told"
    grandchild = (f"import signal,sys,time\nsignal.signal(signal.SIGINT, lambda *a: (open({str(told)!r},'w').write('x'), "
                  "sys.exit(0)))\nprint('up', flush=True)\ntime.sleep(30)")
    parent = ("import subprocess,sys\np=subprocess.Popen([sys.executable,'-c',%r])\ntry: p.wait()\n"
              "except KeyboardInterrupt: p.wait()" % grandchild)
    before = [signal.getsignal(s) for s in (signal.SIGINT, signal.SIGTERM)]
    try:
        assert schedule.backstop("a", 1.0, [sys.executable, "-c", parent], sleep=lambda s: time.sleep(0.2)) == 124
    finally:
        signal.signal(signal.SIGINT, before[0])
        signal.signal(signal.SIGTERM, before[1])
    assert told.exists()


def test_a_patrol_goes_to_its_field_once():
    commands = patrol.steps({"target": "M31", "minutes": 10, "exposure": 60, "gain": 800})
    assert [c[1].rsplit("/", 1)[-1] for c in commands] == ["shoot.py"]


def test_a_sessions_step_is_the_one_it_names(tmp_path):
    for name, whose in (("20261219-200000", "mine"), ("20261219-200100", "other"), ("20261219-200200", None)):
        folder = tmp_path / "frames" / "M31" / name
        folder.mkdir(parents=True)
        (folder / "session.json").write_text(json.dumps({"step": whose} if whose else {}))
    start = time.mktime(time.strptime("20261219-195900", "%Y%m%d-%H%M%S"))
    assert [f.name for f in outcome.during(start, start + 600, tmp_path, "mine")] == ["20261219-200000", "20261219-200200"]


def test_a_lost_star_under_a_clear_sky_is_not_cloud(monkeypatch):
    import clouds
    monkeypatch.setattr(schedule, "_camera_sky", lambda: None)       # not tonight's own camera
    monkeypatch.setattr(guider, "read_state", lambda: {"reason": "the guide star was lost"})
    for seen, cloud in (("clear", False), ("cloud", True), (None, True)):
        monkeypatch.setattr(clouds, "evidence", lambda seen=seen: {"satellite": seen})
        assert bool(schedule.lost_to_cloud()) is cloud


# --- the guider's wait --------------------------------------------------------
def test_the_settling_wait_is_not_paid_in_full_before_every_frame():
    import inspect
    body = inspect.getsource(guider.Supervisor.settle)
    assert "SETTLE_AGAIN_S if self.unsettled else SETTLE_S" in body
    for moved in (guider.Supervisor.dither, guider.Supervisor.after_move, guider.Supervisor.recover):
        assert "self.unsettled = False" in inspect.getsource(moved) or "start(" in inspect.getsource(moved)


# --- what the watch says -------------------------------------------------------
def watch(tmp_path, meta, frames=()):
    folder = tmp_path / "M31" / "20261219-200000"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "session.json").write_text(json.dumps(meta))
    if frames:
        (folder / "frames.jsonl").write_text("".join(json.dumps(f) + "\n" for f in frames))
    return runwatch.Watch(folder)


def test_a_run_with_no_first_frame_is_said(tmp_path):
    w = watch(tmp_path, {"exposure": 180, "stages": {"camera": 1000.0}})
    assert w.look(1000 + 600) == []
    assert "no first frame" in w.look(1000 + 800)[0] and w.look(1000 + 860) == []
    assert "ending" in w.look(1000 + 2000)[0] and w.ended


def test_a_past_stall_does_not_hide_the_next(tmp_path, monkeypatch):
    monkeypatch.setattr(runwatch, "cloud_data", lambda *a: [])
    taken = [0, 60, 1260, 1320, 1380]
    frames = [{"index": i, "taken": 1e9 + t, "accepted": True, "reason": "", "fwhm": 4.0, "roundness": 1.0, "stars": 50} for i, t in enumerate(taken)]
    w = watch(tmp_path, {"exposure": 60}, frames)
    assert any("no frame for" in line for line in w.look(1e9 + 1380 + 400))


# --- readiness and the costs ---------------------------------------------------
def test_a_picture_made_from_old_frames_is_not_imaging(tmp_path, monkeypatch):
    monkeypatch.setattr(readiness.config, "DATA", tmp_path)
    folder = tmp_path / "frames" / "M31" / "20261219-200000"
    folder.mkdir(parents=True)
    (folder / "final.fits").write_bytes(b"")
    now = time.time()
    assert readiness.newest_frame(now) == 0
    (folder / "frames.jsonl").write_text(json.dumps({"index": 1, "taken": now - 40, "accepted": True}) + "\n")
    assert readiness.newest_frame(now) == now - 40


def test_getting_started_leaves_out_the_first_frames_light():
    def row(guiding, guider=None):
        stages = {"asked": 1000.0, "camera": 1060.0, **({"guiding": 1050.0} if guiding else {})}
        return {"stages": stages, "exposure": 180, "guider": guider, "night": "2026-12-19", "first": 1250.0, "last": 1450.0,
                "log": [{"accepted": True, "taken": 1250.0}, {"accepted": True, "taken": 1450.0}]}
    took = history.to_first_exposure([row(True), row(True, "phd2"), row(False)], "phd2")
    assert took["guided"]["n"] == 1 and took["unguided"]["median"] == 70
    night = history.night_time([row(False)])[0]
    assert (night["light_kept_min"], night["getting_started_min"], night["frame_gaps_min"]) == (6.0, 1.2, 0.3)


def test_a_stopped_patrol_waits_for_its_run(monkeypatch):
    waits = []

    class Child:
        returncode = 0

        def wait(self):
            waits.append(1)
            if len(waits) == 1:
                raise KeyboardInterrupt
    monkeypatch.setattr(subprocess, "Popen", lambda *a, **k: Child())
    with pytest.raises(KeyboardInterrupt):
        patrol.carry(["x"])
    assert len(waits) == 2


# --- PHD2's word --------------------------------------------------------------
@pytest.mark.parametrize("connected, state, event, held, seen", [
    (False, "Stopped", None, False, None), (True, "Stopped", None, True, None), (True, "Paused", None, True, None),
    (True, "LostLock", None, True, False), (True, "Guiding", {"Event": "GuideStep", "SNR": 20}, True, True),
    (True, "Guiding", None, True, None), (True, "Guiding", {"Event": "StarLost"}, True, False)])
def test_phd2_sees_a_star_only_when_it_measured_one(monkeypatch, connected, state, event, held, seen):
    import phd2

    class Link:
        def __init__(self, *a):
            pass

        def call(self, method, *a, **k):
            return {"get_connected": connected, "get_app_state": state}[method]

        def wait_event(self, names, since, timeout):
            return event

        def close(self):
            pass
    monkeypatch.setattr(phd2, "address", lambda: "127.0.0.1:4400")
    monkeypatch.setattr(phd2.socket, "create_connection", lambda *a, **k: types.SimpleNamespace(close=lambda: None))
    monkeypatch.setattr(phd2, "Phd2", Link)
    assert phd2.star_now()[:2] == (held, seen)

    def silent(*a, **k):
        raise TimeoutError("timed out")
    monkeypatch.setattr(phd2.socket, "create_connection", silent)
    assert phd2.star_now()[0], "a PHD2 that does not answer still has the camera"


def test_one_targets_trouble_is_named_as_such():
    assert interface.TARGET_ONLY <= set(interface.ERRORS) and "MOUNT_UNREACHABLE" not in interface.TARGET_ONLY


def test_a_frame_left_for_the_quality_pass_does_not_end_the_watch(tmp_path):
    frames = [{"index": 1, "accepted": True, "taken": time.time() - 10, "stars": 150, "fwhm": 4.3,
               "roundness": 0.86},
              {"index": 2, "accepted": False, "deferred": True, "fwhm": None, "stars": 0,
               "reason": "live stack behind; kept for the quality pass"}]
    assert isinstance(watch(tmp_path, {"exposure": 4.0}, frames).look(), list)
