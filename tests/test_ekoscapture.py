"""ekoscapture.py's sequence file and its stop, without KStars."""
import contextlib
import xml.etree.ElementTree as ET

import pytest

import ekoscapture


def test_a_sequence_never_steers_the_cooler_and_keeps_its_settings():
    text = ekoscapture.sequence([{"exposure": 60, "count": 5, "filter": "L", "gain": 800, "offset": 50},
                                 {"exposure": 0.5, "count": 2, "type": "Dark"}], "/a/b & c")
    first, second = ET.fromstring(text).findall("Job")
    assert "Temperature>" not in text.replace("RefocusOnTemperatureDelta", "")
    assert [first.findtext(k) for k in ("Exposure", "Count", "Type", "Filter", "FITSDirectory")] \
        == ["60", "5", "Light", "L", "/a/b & c"]
    assert {v.get("name"): v.findtext("OneElement") for v in first.iter("PropertyVector")} \
        == {"CCD_CONTROLS": "800", "CCD_OFFSET": "50"}
    assert second.find("Filter") is None and not list(second.iter("PropertyVector"))


def test_the_readout_speed_goes_with_the_gain_and_either_alone():
    text = ekoscapture.sequence([{"exposure": 1, "count": 1, "gain": 800, "speed": 3}, {"exposure": 1, "count": 1, "speed": 0}], "/a")
    assert [[(e.get("name"), e.text) for e in job.iter("OneElement")] for job in ET.fromstring(text).findall("Job")] \
        == [[("Gain", "800"), ("Speed", "3")], [("Speed", "0")]]


def test_stop_aborts_and_a_suspended_sequence_is_not_stopped(monkeypatch):
    asked = []
    monkeypatch.setattr(ekoscapture, "call", lambda method, *args: asked.append(method))
    monkeypatch.setattr(ekoscapture, "status", lambda: ekoscapture.SUSPENDED)
    with pytest.raises(TimeoutError):
        ekoscapture.stop(timeout=0.1)
    monkeypatch.setattr(ekoscapture, "status", lambda: ekoscapture.ABORTED)
    ekoscapture.stop(timeout=0.1)
    assert asked == ["abort", "abort"]


def test_a_filter_dither_and_refocus_are_in_the_sequence_when_asked_for():
    root = ET.fromstring(ekoscapture.sequence([{"exposure": 60, "count": 5, "filter": "Ha", "dither": 3},
                                               {"exposure": 60, "count": 5}], "/a", refocus=45))
    first, second = root.findall("Job")
    assert (first.findtext("GuideDitherPerJob"), second.findtext("GuideDitherPerJob")) == ("3", "-1")
    assert "%F" in first.findtext("PlaceholderFormat") and "%F" not in second.findtext("PlaceholderFormat")
    assert (root.find("RefocusEveryN").get("enabled"), root.findtext("RefocusEveryN")) == ("true", "45")


def test_idle_between_two_jobs_is_not_the_end(monkeypatch):
    left = [1]
    monkeypatch.setattr(ekoscapture, "call", lambda method, *args: left[0])
    monkeypatch.setattr(ekoscapture, "status", lambda: ekoscapture.IDLE)
    assert not ekoscapture.ended()
    left[0] = 0
    assert ekoscapture.ended()
    left[0] = 1
    monkeypatch.setattr(ekoscapture, "status", lambda: ekoscapture.ABORTED)
    assert ekoscapture.ended()


class Ekos:
    """Takes what it is asked for at once; `stops`: rounds it aborts after one frame, having `said`
    (a focus ended it, lines from Focus, Focus was told to stop); `silent`: how many rounds no frame comes in."""

    def __init__(self, monkeypatch, folder, stops=(), said=(0, 0, 0), silent=0):
        self.folder, self.stops, self.asked, self.state = folder, stops, [], ekoscapture.IDLE
        self.silent, says = silent, iter([(0, 0, 0), said])
        monkeypatch.setattr(ekoscapture, "ends_said", lambda heard: next(says, (0, 0, 0)))
        monkeypatch.setattr(ekoscapture, "focus_heard", contextlib.nullcontext)
        monkeypatch.setattr(ekoscapture, "stop", lambda: setattr(self, "state", ekoscapture.ABORTED))
        monkeypatch.setattr(ekoscapture, "load", self.load)
        monkeypatch.setattr(ekoscapture, "start", lambda: None)
        monkeypatch.setattr(ekoscapture, "until", lambda *args: True)
        monkeypatch.setattr(ekoscapture, "status", lambda: self.state)
        monkeypatch.setattr(ekoscapture, "call", lambda *args: 0)
        monkeypatch.setattr(ekoscapture, "log_text", str)
        monkeypatch.setattr(ekoscapture.time, "sleep", lambda s: None)
        monkeypatch.setattr(ekoscapture, "whole", lambda path: ({"FILTER": path.name[0]}, None))

    def load(self, path):
        jobs = [(j.findtext("Filter"), int(j.findtext("Count"))) for j in ET.parse(path).findall("Job")]
        self.asked.append(jobs)
        if len(self.asked) <= self.silent:
            self.state = ekoscapture.CAPTURING
            return
        stopped = len(self.asked) in self.stops
        for band, count in jobs:
            for _ in range(1 if stopped else count):
                (self.folder / f"{band}{len(list(self.folder.iterdir())):03d}.fits").touch()
        self.state = ekoscapture.ABORTED if stopped else ekoscapture.COMPLETE


WANTED = [{"filter": "L", "exposure": 1, "accepted": 3}, {"filter": "R", "exposure": 1, "accepted": 2}]


def quietly(folder, judge=lambda *args: True, **more):
    return ekoscapture.take(WANTED, folder, judge, say=lambda line: None, **more)


def test_only_what_was_turned_down_is_asked_for_again(monkeypatch, tmp_path):
    ekos = Ekos(monkeypatch, tmp_path / "f")
    got = quietly(tmp_path / "f", lambda path, *read: path.name != "L001.fits")
    assert ekos.asked == [[("L", 3), ("R", 2)], [("L", 1)]] and got == ({"L": 3, "R": 2}, "done")


def test_a_stop_in_ekos_wins_over_a_caller_that_would_go_on(monkeypatch, tmp_path):
    asked = []
    for name, said in (("exposing", (0, 0, 0)), ("focusing", (1, 5, 1)), ("Focus unheard", (1, 0, 0))):
        ekos = Ekos(monkeypatch, tmp_path / name, stops=(1,), said=said)
        assert quietly(tmp_path / name, go_on=lambda: asked.append(1) or True)[1] == "stopped"
        assert len(ekos.asked) == 1 and not asked


def test_a_focus_that_failed_goes_on_only_if_the_caller_says_so(monkeypatch, tmp_path):
    ekos = Ekos(monkeypatch, tmp_path / "a", stops=(1,), said=(1, 5, 0))
    assert quietly(tmp_path / "a")[1] == "focus failed" and len(ekos.asked) == 1
    ekos = Ekos(monkeypatch, tmp_path / "b", stops=(1,), said=(1, 5, 0))
    assert quietly(tmp_path / "b", go_on=lambda: True) == ({"L": 3, "R": 2}, "done")
    assert ekos.asked[1:] == [[("L", 2), ("R", 1)]]


def test_our_own_stop_is_asked_before_every_start(monkeypatch, tmp_path):
    ekos = Ekos(monkeypatch, tmp_path / "a")
    assert quietly(tmp_path / "a", stopped=lambda: True)[1] == "stopped" and not ekos.asked
    told = []                           # said while the caller waits for the sky to clear
    ekos = Ekos(monkeypatch, tmp_path / "b", stops=(1,), said=(1, 5, 0))
    got = quietly(tmp_path / "b", go_on=lambda: told.append(1) or True, stopped=lambda: bool(told))
    assert got[1] == "stopped" and len(ekos.asked) == 1


def test_a_camera_that_sends_nothing_is_asked_again_and_not_for_ever(monkeypatch, tmp_path):
    ekos = Ekos(monkeypatch, tmp_path / "a", silent=1)
    assert quietly(tmp_path / "a", quiet=-9) == ({"L": 3, "R": 2}, "done") and len(ekos.asked) == 2
    ekos = Ekos(monkeypatch, tmp_path / "b", silent=9)
    with pytest.raises(TimeoutError):
        quietly(tmp_path / "b", quiet=-9)
    assert len(ekos.asked) == ekoscapture.STALLS + 1


def test_a_camera_still_away_when_asked_again_is_asked_once_more(monkeypatch, tmp_path):
    ekos, tries = Ekos(monkeypatch, tmp_path / "f"), []

    def until(test, timeout, what, every=0.3):
        tries.append(what)
        if len(tries) == 1:
            raise TimeoutError(what)
    monkeypatch.setattr(ekoscapture, "until", until)
    monkeypatch.setattr(ekos, "folder", tmp_path / "nothing-comes")
    (tmp_path / "nothing-comes").mkdir()
    real = ekos.load
    monkeypatch.setattr(ekoscapture, "load", lambda path: (setattr(ekos, "folder", tmp_path / "f") if tries else None, real(path)))
    assert quietly(tmp_path / "f") == ({"L": 3, "R": 2}, "done") and len(ekos.asked) == 2


def opened(monkeypatch, tmp_path, **more):
    import camerainfo
    monkeypatch.setattr(camerainfo, "identify", lambda header, **kw: None)
    folder = tmp_path / "ekos"
    monkeypatch.setattr(ekoscapture.ekos, "call", lambda *args, **k: "(<'CCD Simulator'>,)")
    return Ekos(monkeypatch, folder, **more), ekoscapture.EkosCamera(gain=5, folder=folder)


def test_ekos_is_asked_for_one_frame_unless_a_run_wants_more_and_pause_leaves_none(monkeypatch, tmp_path):
    ekos, cam = opened(monkeypatch, tmp_path)
    assert cam.name == "CCD Simulator"
    with cam:
        cam.frame(1)
        cam.frame(1)
        assert [jobs[0][1] for jobs in ekos.asked] == [1, 1]
        cam.ahead(5)
        cam.frame(1)
        cam.frame(1)                    # the second comes from the same sequence
        assert [jobs[0][1] for jobs in ekos.asked] == [1, 1, 5]
        cam.pause()                     # the mount is about to move: nothing from before it is given out after it
        assert not ekoscapture.frames(cam.folder)
        cam.frame(1)
        assert len(ekos.asked) == 4
    assert not cam.folder.exists()


def test_a_stop_in_ekos_is_not_a_camera_error_and_a_silent_camera_is(monkeypatch, tmp_path):
    from indi import IndiError
    ekos, cam = opened(monkeypatch, tmp_path, stops=(1,))
    cam.ahead(5)
    cam.frame(1)
    with pytest.raises(ekoscapture.StoppedInEkos):
        cam.frame(1)
    ekos, cam = opened(monkeypatch, tmp_path, silent=1)
    cam.SLOW = -9
    with pytest.raises(IndiError):
        cam.frame(1)


def test_exposures_that_failed_are_the_cameras_error_not_a_persons_stop(monkeypatch, tmp_path):
    from indi import IndiError
    failed, again = "2026 Capture failed. Check INDI Control Panel for details.", "2026 Restarting capture attempt #1"
    assert ekoscapture.gave_up(f"{failed}\n{failed}") and ekoscapture.gave_up(f"2026 Camera capture stopped\n{failed}")
    assert ekoscapture.gave_up("2026 Camera capture stopped\n2026 Exposure timeout. Too many. Aborting...")
    assert not ekoscapture.gave_up(f"2026 Camera capture stopped\n2026 Capturing 4.000-second L image...\n{again}\n{failed}")
    ekos, cam = opened(monkeypatch, tmp_path, stops=(1,))
    cam.ahead(5)
    cam.frame(1)
    monkeypatch.setattr(ekoscapture, "log_text", lambda: failed)
    with pytest.raises(IndiError, match="camera failed"):
        cam.frame(1)


def test_frames_nobody_keeps_are_not_asked_for_for_ever(monkeypatch, tmp_path):
    ekos = Ekos(monkeypatch, tmp_path / "f")
    assert quietly(tmp_path / "f", lambda *args: False) == ({"L": 0, "R": 0}, "too many turned down")
    assert len(ekos.asked) == ekoscapture.ROUNDS


def test_two_runs_that_both_find_ekos_idle_do_not_both_have_it(monkeypatch, tmp_path):
    """Idle when asked says nothing of who else has just asked: the hold is taken first, and goes with the camera."""
    import subprocess
    import sys
    from interface import Refusal
    asked = []
    monkeypatch.setattr(ekoscapture.ekos, "here", lambda: tmp_path)
    monkeypatch.setattr(ekoscapture.ekos, "call", lambda *a, **k: asked.append(a) or "(<'CCD Simulator'>,)")
    monkeypatch.setattr(ekoscapture, "status", lambda: ekoscapture.STOPPED[0] if isinstance(ekoscapture.STOPPED, tuple) else min(ekoscapture.STOPPED))
    hold = (f"import sys; sys.path.insert(0, {str(ekoscapture.config.SRC)!r}); import cameralock; from pathlib import Path; "
            f"lock = cameralock.CameraLock(Path({str(tmp_path / 'ekos.lock')!r}), what='Ekos'); print('has it', flush=True); sys.stdin.read()")
    with subprocess.Popen([sys.executable, "-c", hold], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True) as other:
        assert other.stdout.readline() == "has it\n"
        for begin in (lambda: ekoscapture.EkosCamera(folder=tmp_path / "f"), lambda: ekoscapture.take([], tmp_path / "f", None),
                      lambda: next(ekoscapture.steady(tmp_path / "f", 1, 1)), lambda: ekoscapture.trial(tmp_path / "f", {})):
            with pytest.raises(Refusal, match="Ekos is in use by"):
                begin()
        assert asked == []
        other.kill()
    cam = ekoscapture.EkosCamera(folder=tmp_path / "f")
    assert (tmp_path / "ekos.lock").read_text()
    cam.close()
    assert not (tmp_path / "ekos.lock").read_text()


def test_the_bench_has_ekos_before_it_touches_the_camera(monkeypatch, tmp_path):
    import indicam
    from interface import Refusal

    def had():
        raise Refusal("CAMERA_BUSY", "Ekos is in use by process 1")
    monkeypatch.setattr(ekoscapture.ekos, "only_one", had)
    monkeypatch.setattr(indicam, "open_camera", lambda *a: pytest.fail("the camera was opened"))
    for bench in (ekoscapture.bench, indicam.bench):
        with pytest.raises(Refusal, match="Ekos is in use"):
            bench(None)


def test_a_sequence_left_by_a_command_that_died_is_stopped_and_any_other_is_left_alone(monkeypatch, tmp_path):
    from interface import Refusal
    ekos, cam = opened(monkeypatch, tmp_path)
    cam.ahead(5)
    cam.frame(1)
    kept = cam.ours
    asked = kept.read_text()
    assert not cam._left_behind()           # this command's own, and it is running
    monkeypatch.setattr(ekoscapture.ekos, "started", lambda pid: "another process's start")
    assert cam._left_behind()
    cam.close()
    assert not kept.exists()                # ended properly: nothing is ours any more
    monkeypatch.setattr(ekoscapture, "status", lambda: ekoscapture.CAPTURING)
    stopped = []
    monkeypatch.setattr(ekoscapture, "stop", lambda: stopped.append(1))
    with pytest.raises(Refusal, match="taking a sequence already"):
        ekoscapture.EkosCamera(folder=tmp_path / "f")
    assert not stopped
    kept.write_text(asked)
    ekoscapture.EkosCamera(folder=tmp_path / "f")
    assert stopped


def test_an_ekos_frames_guiding_is_judged_over_the_frame_and_not_from_when_it_was_asked_for():
    import shoot
    cam = object.__new__(ekoscapture.EkosCamera)
    began, ended = shoot.exposed_over(cam, {"DATE-OBS": "2026-12-30T15:00:00.500", "EXPTIME": 8.0}, 5.0)
    assert ended - began == 8 and abs(began - 1798642800.5) < 0.01
    assert shoot.exposed_over(object(), {}, 5.0)[0] == 5.0


def test_a_frame_taken_through_another_filter_than_asked_is_asked_for_again(monkeypatch, tmp_path):
    ekos, folder = Ekos(monkeypatch, tmp_path / "f"), tmp_path / "f"
    folder.mkdir()
    (folder / "Red_L_1.fits").touch()
    assert quietly(folder) == ({"L": 3, "R": 2}, "done") and ekos.asked == [[("L", 3), ("R", 2)]]


def test_a_move_waits_for_the_nights_ekos_to_open(monkeypatch):
    import indicam
    import interface
    states = [{"state": "cooling", "sensor_c": 3.2, "target_c": -5}] * 3 + [{"state": "ready"}]
    monkeypatch.setattr(indicam, "night_now", lambda: states.pop(0) if len(states) > 1 else states[0])
    said, slept = [], []
    ekoscapture.wait_for_night(said.append, slept.append)
    assert len(slept) == 3 and "3 °C of -5" in said[0] and len(said) == 1
    states[:] = [{"state": "cooling", "sensor_c": None, "target_c": -5}]
    with pytest.raises(interface.Refusal, match="try again in about 10 minutes"):
        ekoscapture.wait_for_night(said.append, lambda s: None)
    monkeypatch.setattr(indicam, "night_now", lambda: None)         # no hold: Ekos is the person's own
    ekoscapture.wait_for_night(said.append, lambda s: 1 / 0)
