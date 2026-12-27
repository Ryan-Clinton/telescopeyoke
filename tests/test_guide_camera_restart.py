"""A stalled guide camera has its driver restarted before PHD2 is asked to guide again (26 December 2026: three steps
were started again on one that sent nothing). PHD2 and the driver stood in for; no telescope."""
import threading
import time

import pytest

import indimount
import phd2

STALL = "After 16.0 sec the camera has not completed a 1.0 sec exposure, so it has been disconnected"


class Link:
    def __init__(self):
        self.events, self.changed = [], threading.Condition()

    def alert(self, words):
        self.events.append({"Event": "Alert", "Msg": words, "_seen": time.time()})


@pytest.fixture
def guiding(monkeypatch):
    sup, done = phd2.Supervisor(say=lambda s: None, link=Link()), []
    monkeypatch.setattr(indimount, "restart_guide_camera", lambda say=None: done.append("driver") or True)
    monkeypatch.setattr(sup, "_connect", lambda: done.append("connect"))
    monkeypatch.setattr(sup, "creep_off", lambda: None)
    monkeypatch.setattr(sup, "_watch_lock", lambda: None)
    sup.link.call = lambda *a: "Stopped"
    sup.link.address = "test"
    return sup, done


def guide(sup, done, words, times=1):
    left = [words] * times

    def go(why):
        done.append("guide")
        if left:
            sup.link.alert(left.pop())
            raise phd2.Fault("PHD2 could not guide")
    return go


def test_a_stall_at_the_start_restarts_the_driver(guiding, monkeypatch):
    sup, done = guiding
    monkeypatch.setattr(sup, "_guide", guide(sup, done, STALL))
    sup.start()
    assert done == ["connect", "guide", "driver", "connect", "guide"]


def test_a_lost_star_restarts_nothing(guiding, monkeypatch):
    sup, done = guiding
    monkeypatch.setattr(sup, "_guide", guide(sup, done, "failed to find a suitable guide star"))
    with pytest.raises(phd2.Fault):
        sup.start()
    assert "driver" not in done


def test_a_camera_left_hung_by_the_run_before_is_restarted(guiding, monkeypatch):
    sup, done = guiding
    tries = []

    def connect():
        tries.append(1)
        if len(tries) == 1:
            raise phd2.Fault(f"{phd2.WOULD_NOT_CONNECT} (its equipment profile).")
    monkeypatch.setattr(sup, "_connect", connect)
    monkeypatch.setattr(sup, "_guide", lambda why: done.append("guide"))
    sup.start()
    assert done == ["driver", "guide"]


def test_a_stall_during_the_run_restarts_the_driver_first(guiding, monkeypatch):
    sup, done = guiding
    sup.link.alert(STALL)
    monkeypatch.setattr(sup, "_guide", lambda why: done.append("guide"))
    sup.recover("PHD2 stopped")
    assert done == ["driver", "connect", "guide"]


def test_no_more_than_twice_a_run(guiding, monkeypatch):
    sup, done = guiding
    monkeypatch.setattr(sup, "_guide", guide(sup, done, STALL, times=9))
    for _ in range(4):
        with pytest.raises(phd2.Fault):
            sup.start()
    assert done.count("driver") == phd2.DRIVER_RESTARTS


def test_only_the_guide_cameras_driver_is_found(tmp_path):
    for pid, parent, words in ((10, 1, "python3"), (11, 10, "indiserver"), (12, 11, "indi_eqmod_telescope"),
                               (13, 11, "/x/bin/indi_altair_ccd"),    # the wrapper has handed over to it
                               (14, 1, "indi_altair_ccd"), (21, 1, "indiserver"),
                               (22, 21, "indi_altair_legacy_ccd")):
        d = tmp_path / str(pid)
        d.mkdir()
        (d / "stat").write_text(f"{pid} (a (b) c) S {parent} 0 0")
        (d / "cmdline").write_bytes(words.encode() + b"\0-v\0")
    assert indimount._guide_drivers(10, proc=tmp_path) == [13]
