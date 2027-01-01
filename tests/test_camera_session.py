"""The camera's cold session (docs/camera-session.md): nothing a job does
warms the sensor; only the session's end or a fault. The real keeper and the
real borrower, over the real socket, with a pretend camera."""
import argparse
import os
import signal
import subprocess
import sys
import threading
import time

import numpy as np
import pytest

import altair
import calibrate
import camera as cammod
import interface
import jobs
import keeper
import notify
import schedule
import shoot
import stacking


class Cooled:
    """A cooled camera whose sensor is always where its set point is."""
    ambient, level, disobeying, warm_finished, warm_from = 20.0, 0.0, False, True, 0.0

    def __init__(self):
        self.target, self.gain, self.asked, self.warmed, self.taken, self.fails = 0.0, 1, {}, 0, 0, 0

    def take(self, **asked):
        self.asked, self.target = dict(asked), float(asked.get("tec_target", 0.0))

    def ramp(self):
        if self.fails:
            self.fails -= 1
            raise RuntimeError("a look that failed")
        self.level = self.target
        return True

    def temperature(self):
        return self.level

    def warm_up(self, say=print, cancel=None, **_):
        self.warmed += 1
        self.level, self.target = 20.0, None
        return True

    def frame(self, seconds):
        self.taken += 1
        return np.full((64, 64), 80, np.uint16), {
            "EXPTIME": seconds, "GAIN": 800, "OFFSET": self.asked.get("offset", 50), "XBINNING": 1, "READSPD": 3,
            "SET-TEMP": self.target, "CCD-TEMP": self.level, "INSTRUME": "183m"}


@pytest.fixture
def kept(monkeypatch, tmp_path):
    """A keeper serving a pretend camera; .sent is what the phone was told."""
    for name in ("SOCKET", "KEY", "STATE", "RECOVERY"):
        monkeypatch.setattr(keeper, name, tmp_path / name.lower())
    monkeypatch.setattr(keeper, "POLL_S", 0.02)
    monkeypatch.setattr(keeper, "supported", lambda: True)
    monkeypatch.setattr(keeper.signal, "signal", lambda *a: None)
    monkeypatch.setattr(cammod, "kept", lambda: True)
    monkeypatch.setattr(altair, "fault_latched", lambda: None)
    monkeypatch.setattr(jobs, "wanted", lambda need: False)
    monkeypatch.delenv("TY_SESSION", raising=False)
    cam, sent = Cooled(), []
    monkeypatch.setattr(notify, "send", lambda words, **k: sent.append(words))
    cam.closed = threading.Event()

    def start():                    # as keeper.start: the phone is told once the camera is closed
        ended = keeper.serve(cam, say=lambda line: None)
        assert not sent
        cam.closed.set()
        keeper.told(ended, say=lambda line: None)
    thread = threading.Thread(target=start, daemon=True)
    thread.start()
    until(keeper.running)
    cam.sent, cam.thread = sent, thread
    yield cam
    keeper.ask(("stop", False), quiet=True)
    thread.join(5)


def until(true, seconds=5):
    end = time.monotonic() + seconds
    while not true():
        assert time.monotonic() < end, "never came"
        time.sleep(0.01)


def still_cold(cam, at=0.0):
    time.sleep(0.15)                # several of the keeper's looks
    assert cam.level == at
    return cam.warmed == 0 and cam.thread.is_alive() and not cam.sent


def darks(folder, monkeypatch, exposures=(180.0,), frames=4, asked=None):
    monkeypatch.setattr(stacking, "library", lambda camera: folder)
    return calibrate.run_matched(argparse.Namespace(kind="dark", gain=800, exposure=list(exposures), frames=frames,
                                                    asked=asked), "183m")


def test_jobs_that_finish_back_to_back_leave_it_cold(kept, monkeypatch, tmp_path):
    darks(tmp_path, monkeypatch)
    darks(tmp_path, monkeypatch, exposures=(300.0,))
    assert still_cold(kept)


@pytest.mark.parametrize("how", [RuntimeError("failed"), KeyboardInterrupt(), SystemExit(143),
                                 interface.Refusal("NO_USABLE_FRAMES", "cloud")])
def test_a_job_that_ends_badly_leaves_it_cold(kept, how):
    with pytest.raises(type(how)):
        with keeper.session(tec_target=-5), cammod.Camera() as cam:
            assert cam.target == -5
            raise how
    assert still_cold(kept, at=-5)  # left where the job had it, not taken back to config.toml's 0


def test_a_job_killed_outright_leaves_it_cold_and_its_settings_are_given_back(kept):
    job = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
    keeper.ask(("want", job.pid, jobs.started_at(job.pid), {"tec_target": -5.0, "offset": 80}))
    until(lambda: kept.level == -5.0)
    job.send_signal(signal.SIGKILL)
    job.wait()
    until(lambda: kept.asked == {"tec_target": -5.0})      # the offset given back, the temperature left
    assert still_cold(kept, at=-5)


def test_a_stopped_darks_run_is_taken_up_where_it_was(kept, monkeypatch, tmp_path):
    real, left = kept.frame, {"n": 3}

    def frame(seconds):
        if not left["n"]:
            raise KeyboardInterrupt
        left["n"] -= 1
        return real(seconds)
    kept.frame = frame
    with pytest.raises(KeyboardInterrupt):
        darks(tmp_path, monkeypatch)
    assert still_cold(kept)
    left["n"], kept.taken = 99, 0
    made = darks(tmp_path, monkeypatch)["files"][0]
    assert kept.taken == 1 and calibrate.fits.getheader(made)["NREUSED"] == 3
    assert not list((tmp_path / calibrate.PARTIAL).glob("*/*"))       # in the master, so not kept twice
    assert still_cold(kept)


def test_a_dark_that_is_damaged_old_or_of_other_settings_is_not_taken_up(tmp_path):
    cards = {"EXPTIME": 180.0, "GAIN": 800, "OFFSET": 50, "XBINNING": 1, "READSPD": 3, "SET-TEMP": 0.0, "CCD-TEMP": 0.0}
    like = {**cards, "NAXIS1": 64, "NAXIS2": 64}

    def put(name, **changed):
        path = tmp_path / f"{name}.fits"
        calibrate.fits.PrimaryHDU(np.full((64, 64), 80, np.uint16), calibrate.fits.Header({**cards, **changed})).writeto(
            path, checksum=True)
        return path
    put("good")
    put("other", OFFSET=80)
    put("warm", **{"CCD-TEMP": 4.0})
    damaged = put("damaged")
    raw = bytearray(damaged.read_bytes())
    raw[3000] ^= 1
    damaged.write_bytes(raw)
    old = put("old")
    os.utime(old, (1, 1))
    assert len(calibrate.taken_before(tmp_path, like)) == 1


def test_a_dark_left_out_is_kept_apart_and_never_taken_up(kept, monkeypatch, tmp_path):
    real, levels = kept.frame, [80, 83, 80, 100, 80]     # 83: the camera's own jump, kept; 100: not

    def frame(seconds):
        if not levels:
            raise KeyboardInterrupt
        data, cards = real(seconds)
        return np.full_like(data, levels.pop(0)), cards
    kept.frame = frame
    monkeypatch.setattr(calibrate, "master", lambda frames: (_ for _ in ()).throw(KeyboardInterrupt))
    with pytest.raises(KeyboardInterrupt):      # stopped after the odd one was left out, before its master
        darks(tmp_path, monkeypatch)

    def values(folder):
        return sorted(int(calibrate.fits.getdata(p)[0, 0]) for p in (tmp_path / folder).glob("*/*.fits"))
    assert values(calibrate.REJECTED) == [100] and values(calibrate.PARTIAL) == [80, 80, 80, 83]


def test_a_set_that_does_not_agree_leaves_nothing_to_take_up(kept, monkeypatch, tmp_path):
    real, n = kept.frame, [0]

    def frame(seconds):
        n[0] += 1
        data, cards = real(seconds)
        return np.full_like(data, 80 + 20 * n[0]), cards
    kept.frame = frame
    with pytest.raises(interface.Refusal):
        darks(tmp_path, monkeypatch)
    assert not list((tmp_path / calibrate.PARTIAL).glob("*/*.fits"))


def test_two_jobs_cannot_hold_it_at_different_settings(kept):
    with keeper.session(tec_target=-5):
        with pytest.raises(interface.Refusal, match="other settings"):
            keeper.ask(("want", 1, jobs.started_at(1), {}))
    assert still_cold(kept, at=-5)


def test_a_job_may_change_its_own_temperature(kept):
    with keeper.session(), cammod.Camera() as cam:
        cam.cool(-2.5)
        until(lambda: kept.level == -2.5)
    with cammod.Camera() as cam, pytest.raises(interface.Refusal):
        cam.cool(-4)                # outside a session it is nobody's to change
    assert still_cold(kept, at=-2.5)
    with keeper.session():          # until a job wants another: config.toml's own here
        until(lambda: kept.level == 0.0)


def test_a_temperature_below_the_usual_floor_is_not_kept(kept):
    with keeper.session(tec_target=-10.0, lowest=-10.0):
        until(lambda: kept.level == -10.0)
    until(lambda: kept.level == 0.0)


@pytest.mark.parametrize("blocks", [None, [("L", 1), ("R", 1)]])
@pytest.mark.parametrize("fails", [False, True])
def test_an_imaging_run_leaves_it_cold(kept, monkeypatch, blocks, fails):
    def run(args):
        with cammod.Camera() as cam:
            try:
                if fails:
                    raise RuntimeError("the run failed")
                return {}
            finally:
                shoot.warm(cam)     # what a run's frame loop does as it leaves
    rig = argparse.Namespace(close=lambda: None)
    monkeypatch.setattr(shoot, "hold_the_rig", lambda name: rig)
    monkeypatch.setattr(shoot, "held", run)
    monkeypatch.setattr(shoot, "in_blocks", run)
    args = argparse.Namespace(name="M31", gain=800, no_recentre=False, blocks=blocks)
    if fails:
        with pytest.raises(RuntimeError):
            shoot._run(args)
    else:
        shoot._run(args)
    assert still_cold(kept)


def test_one_failed_look_is_not_the_end_but_five_running_are(kept):
    kept.fails = keeper.TRIES - 1
    until(lambda: not kept.fails)
    assert still_cold(kept)
    kept.fails = 99
    until(lambda: kept.warmed == 1)


def test_the_sessions_end_warms_once_and_tells_the_phone(kept):
    keeper.ask(("stop", True))
    kept.thread.join(5)
    assert kept.warmed == 1 and len(kept.sent) == 1 and "safe to switch off" in kept.sent[0]


def test_after_a_coolers_fault_the_phone_is_not_told_it_is_safe(kept, monkeypatch):
    monkeypatch.setattr(altair, "fault_latched", lambda: {"reason": "ran away", "at": time.time()})
    keeper.ask(("stop", True))
    kept.thread.join(5)
    assert kept.closed.is_set() and not kept.sent


def test_with_a_job_still_queued_it_is_not_safe_to_switch_off(kept, monkeypatch):
    monkeypatch.setattr(jobs, "wanted", lambda need: True)
    keeper.ask(("stop", True))
    kept.thread.join(5)
    assert len(kept.sent) == 1 and "do not switch off" in kept.sent[0]


def test_a_stop_queued_earlier_stands_only_for_its_own_session_unused(kept, monkeypatch):
    now = keeper.session_id()
    monkeypatch.setattr(jobs, "stopped_by_hand", lambda job: job == "stopped")
    monkeypatch.setattr(schedule, "coming_in_tonight", lambda: None)
    assert keeper.obsolete(now, "failed") is None
    assert "is over" in keeper.obsolete(now - 100, "failed")
    assert "by hand" in keeper.obsolete(now, "stopped")
    with keeper.session():
        assert "a job has the camera" in keeper.obsolete(now, "failed")
    monkeypatch.setattr(jobs, "claimed", lambda need: "darks")
    assert "darks needs the camera" in keeper.obsolete(now, "failed")
    monkeypatch.setattr(jobs, "claimed", lambda need: None)
    monkeypatch.setattr(schedule, "coming_in_tonight", lambda: {"when": "03:30"})
    assert keeper.obsolete(now, "stopped") is None


def test_a_job_taken_off_or_interrupted_was_stopped_by_hand(monkeypatch):
    for j, by_hand in (({"phase": "cancelled"}, True), ({"phase": "failed", "exit_code": -2}, True),
                       ({"phase": "failed", "exit_code": 1}, False), ({"phase": "done", "exit_code": 0}, False)):
        monkeypatch.setattr(jobs, "look", lambda job, j=j: {"progress": {}, **j})
        assert jobs.stopped_by_hand("x") == by_hand


def test_a_handover_warms_and_does_not_tell_the_phone(kept):
    keeper.ask(("stop", False))
    kept.thread.join(5)
    assert kept.warmed == 1 and not kept.sent


def test_a_job_starts_the_session_as_a_job_of_its_own(monkeypatch):
    up, made = [], []
    monkeypatch.setattr(keeper, "running", lambda: bool(up))
    monkeypatch.setattr(keeper, "recovering", lambda: False)
    monkeypatch.setattr(altair, "fault_latched", lambda: None)
    monkeypatch.setattr(jobs, "look", lambda j: {"phase": "running"})
    monkeypatch.setattr(jobs, "launch", lambda name, cmd, **k: made.append((name, cmd[-1], k["kind"])) or name)
    keeper.bring_up(say=lambda s: None, sleep=lambda s: up.append(1))
    assert made == [("keeper", "start", "service")]


def test_after_a_fault_no_job_starts_the_cooler(monkeypatch):
    monkeypatch.setattr(keeper, "running", lambda: False)
    monkeypatch.setattr(keeper, "recovering", lambda: False)
    monkeypatch.setattr(altair, "fault_latched", lambda: {"reason": "ran away"})
    monkeypatch.setattr(keeper, "may_recover", lambda fault: False)         # it has had its one try
    monkeypatch.setattr(jobs, "launch", lambda *a, **k: pytest.fail("started"))
    with pytest.raises(interface.Refusal, match="after-fault"):
        keeper.bring_up(say=lambda s: None)


def test_only_the_keeper_starts_the_cooler(monkeypatch):
    monkeypatch.setattr(keeper, "supported", lambda: True)
    monkeypatch.delenv("TY_KEEPER", raising=False)
    assert not altair.owns_cooling()
    monkeypatch.setenv("TY_KEEPER", "1")
    assert altair.owns_cooling()


@pytest.mark.parametrize("to", [-5.0, 3.0])
def test_the_real_set_point_goes_up_or_down_in_steps_and_the_cooler_stays_on(to):
    from test_camera_handover import Lib, camera
    cam, clock, points = camera(), [0.0], []
    cam.base_profile, cam.temperature = {"tec_target": 0.0}, lambda: cam.level
    cam._set_point = points.append
    cam.obeying, cam.target_held, cam.tec_power = lambda d: None, lambda: None, lambda: (1.0, 0.3)
    cam.settings = lambda **k: None
    cam.take(tec_target=to)
    while not cam.ramp(lambda: clock[0]):
        clock[0] += altair.RAMP_EVERY_S
        assert clock[0] < 3600
    assert cam.level == to and max(abs(a - b) for a, b in zip([0.0] + points, points)) <= altair.RAMP_STEP_C
    assert (Lib.ALTAIRCAM_OPTION_TEC, 0) not in cam.handle.options
    with pytest.raises(altair.CameraError):
        cam.take(tec_target=altair.TEC_LOWEST - 1)


def test_the_morning_guard_leaves_a_session_begun_indoors(monkeypatch, tmp_path):
    import kitwatch
    morning = time.mktime((2026, 12, 20, 8, 0, 0, 0, 0, 0))
    ended = []
    monkeypatch.setattr(schedule, "rain_guard", lambda say=None: False)
    monkeypatch.setattr(schedule, "tonight", lambda now: [])
    monkeypatch.setattr(schedule, "last_activity", lambda: 0.0)
    monkeypatch.setattr(schedule, "ENDED", tmp_path / "ended")
    monkeypatch.setattr(schedule, "RUNNER", tmp_path / "runner")
    monkeypatch.setattr(schedule, "release_camera", lambda: ended.append(1) or True)
    monkeypatch.setattr(keeper, "running", lambda: True)
    monkeypatch.setattr(kitwatch, "status", lambda path=None: {"state": "in", "since": 1000.0})
    monkeypatch.setattr(keeper, "in_use", lambda now=None, within=0: "a job has the camera")
    assert schedule.guard(now=morning, running=lambda: False) == "a job has the camera" and not ended
    monkeypatch.setattr(keeper, "in_use", lambda now=None, within=0: None)
    monkeypatch.setattr(keeper, "began", lambda: 2000.0)
    assert "indoors" in schedule.guard(now=morning, running=lambda: False) and not ended
    monkeypatch.setattr(keeper, "began", lambda: 500.0)        # the night's own, the kit since brought in
    schedule.guard(now=morning, running=lambda: False)
    assert ended == [1]
    # The night already ended, its warm-up put off: done once nothing uses the camera, with no second set of pictures.
    (tmp_path / "ended").write_text(str(morning - 3600))
    asked = []
    monkeypatch.setattr(schedule, "release_camera", lambda night=True: asked.append(night))
    assert "already ended; the camera" in schedule.guard(now=morning, running=lambda: False) and asked == [False]
