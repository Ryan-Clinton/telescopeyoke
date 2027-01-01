"""What each command does where Ekos takes the frames, and who holds the camera cold there."""
import os
import signal
import sys
from types import SimpleNamespace

import pytest

import indicam
import jobs
import records


def test_tests_of_the_camera_itself_are_refused_in_words(monkeypatch):
    import camera
    import darktest
    monkeypatch.setattr(camera, "BACKEND", "ekos")
    with pytest.raises(SystemExit, match="not the cooler"):
        darktest.run(SimpleNamespace())


def held(monkeypatch, tmp_path, **more):
    monkeypatch.setattr(indicam, "NIGHT_FILE", tmp_path / "night.json")
    records.write(indicam.NIGHT_FILE, {"pid": os.getpid(), "pid_start": jobs.started_at(os.getpid()), "boot": jobs.boot_id(),
                                       "began": 100.0, "at": 200.0, "state": "ready", "sensor_c": -4.9, "target_c": -5, **more})


def test_the_nights_end_knows_the_camera_is_ekoss_and_waits_for_its_warm_up(monkeypatch, tmp_path):
    import keeper
    import readiness
    import schedule
    monkeypatch.setattr(keeper, "running", lambda: False)
    monkeypatch.setattr(keeper, "ended_since", lambda since: None)
    held(monkeypatch, tmp_path)
    assert schedule.camera_held() and schedule.keeper_stop(after="flats")[-1] == "night-end"
    assert readiness.check_camera()["state"] == "ok"
    held(monkeypatch, tmp_path, state="cooling")
    assert readiness.check_camera()["state"] == "NOT"
    home = {"at_home": True}
    held(monkeypatch, tmp_path, pid=0, state="ended", warmed=False)
    assert not schedule.camera_held() and schedule.camera_ended(250) is None
    assert "did not finish" in schedule.come_in_words(home, False, schedule.camera_ended(150))
    held(monkeypatch, tmp_path, pid=0, state="ended", warmed=True)
    assert schedule.come_in_words(home, False, schedule.camera_ended(150)).startswith("Parked")


def test_a_park_warms_the_camera_ekos_has_and_never_tells_it_twice(monkeypatch, tmp_path):
    import emergencypark
    import keeper
    told = []
    monkeypatch.setattr(keeper, "running", lambda: False)
    monkeypatch.setattr(indicam.os, "kill", lambda pid, sig: sig and told.append((pid, sig)))
    held(monkeypatch, tmp_path)
    assert emergencypark.warm(lambda line: None) is True and told == [(os.getpid(), signal.SIGTERM)]
    held(monkeypatch, tmp_path, state="warming")
    assert emergencypark.warm(lambda line: None) is True and len(told) == 1
    held(monkeypatch, tmp_path, pid=0)
    assert emergencypark.warm(lambda line: None) is False


class Camera:
    """Goes away at the third look and is back at the fifth, its cooler off."""
    target = -5
    cooled = True

    def __init__(self):
        self.did, self.looks, self.cooler = [], 0, False
        self.client = SimpleNamespace(get=lambda *a: "On" if self.cooler else "Off", close=lambda: self.did.append("let go"))
        self.cam = self.guard = self.note = None

    def cool(self):
        self.did.append("cool")
        self.cooler = True

    def look(self):
        self.looks += 1
        if self.looks == 3:
            self.cooler = False

    def connected(self):
        return self.looks not in (3, 4)

    def sensor(self):
        return -5.0

    def warm(self):
        self.did.append("warm")
        return {"reached": True, "cooler_off": True}


def test_the_hold_cools_a_camera_that_came_back_opens_a_kstars_that_ended_and_always_warms(monkeypatch):
    rig, states, opened = Camera(), [], []
    monkeypatch.setattr(indicam, "steady", lambda *a, **k: None)
    monkeypatch.setattr(indicam, "join", lambda *a: None)
    monkeypatch.setattr(indicam, "power", lambda *a: 40)
    monkeypatch.setattr(indicam.time, "monotonic", lambda: 100.0 * rig.looks)

    def over():
        if rig.looks == 9:
            sys.exit(143)               # told to stop, as a job is
    with pytest.raises(SystemExit):
        indicam.hold(rig, lambda line: None, lambda state, **more: state and states.append((state, *more.values())),
                     lambda: opened.append(1), lambda: rig.looks != 7, lambda: sys.exit("KStars would not close"), over)
    assert rig.did == ["cool", "cool", "warm", "let go"] and len(opened) == 2
    assert states == [("cooling",), ("ready",), ("the camera is away",), ("cooling",), ("ready",), ("warming",), ("ended", True)]


def test_an_uncooled_hold_waits_for_no_temperature_and_leaves_the_cooler_off(monkeypatch):
    rig, states = Camera(), []
    rig.cooled = False
    rig.cool = lambda: rig.did.append("off")
    monkeypatch.setattr(indicam, "steady", lambda *a, **k: pytest.fail("waited for a temperature"))
    monkeypatch.setattr(indicam, "power", lambda *a: 0)
    indicam.hold(rig, lambda line: None, lambda state, **more: state and states.append(state),
                 lambda: None, lambda: True, lambda: None, lambda: rig.looks == 2)
    assert rig.did == ["off", "warm", "let go"] and states == ["cooling", "ready", "warming", "ended"]


@pytest.mark.parametrize("warmed", [True, False])
def test_a_night_told_to_end_is_a_failure_only_if_it_was_not_warmed(monkeypatch, tmp_path, warmed):
    import types
    import ekoscold
    import keeper
    monkeypatch.setattr(indicam, "NIGHT_FILE", tmp_path / "night.json")
    monkeypatch.setattr(keeper, "running", lambda: False)
    monkeypatch.setattr(indicam, "watched", lambda: True)
    monkeypatch.setattr(indicam, "controls", lambda *a: None)
    monkeypatch.setattr(indicam.signal, "signal", lambda *a: None)
    monkeypatch.setattr(ekoscold, "Rig", lambda *a: types.SimpleNamespace(client=None, cam="cam", sensor=lambda: 22.5))

    def told_to_end(rig, say, note, *rest):
        note("ended", warmed=warmed)
        raise SystemExit(143)
    monkeypatch.setattr(indicam, "hold", told_to_end)
    args = types.SimpleNamespace(target=-5, gain=800, offset=50, uncooled=False, speed=3)
    if warmed:
        indicam.night(args)
    else:
        with pytest.raises(SystemExit):
            indicam.night(args)
