"""One try by itself after a cooler fault, and never after a runaway or a second fault."""
import os
import time

import pytest

import altair
import keeper
import records


@pytest.fixture
def rig(monkeypatch, tmp_path, pretend_time):
    (tmp_path / "cache").mkdir()
    monkeypatch.setattr(altair.config, "DATA", tmp_path)
    monkeypatch.setattr(keeper, "RECOVERY", tmp_path / "recovery.json")
    monkeypatch.setattr(keeper, "STATE", tmp_path / "keeper.json")
    monkeypatch.setattr(keeper, "running", lambda: False)
    monkeypatch.setattr(keeper.signal, "signal", lambda *a: None)
    did = []
    monkeypatch.setattr(keeper, "reset", lambda say=print: did.append(("reset", time.time())) or True)
    return did


def go(did):
    return keeper.recover(altair.fault_latched(), say=lambda s: None, sleep=time.sleep,
                          tell=lambda s: did.append(("told", s)), again=lambda: did.append(("cooling", None)))


def test_one_try_after_the_rest_and_a_reset(rig):
    altair.latch_fault("x", kind=altair.CHANGED)
    began = time.time()
    assert go(rig)
    assert [d[0] for d in rig] == ["told", "reset", "cooling"] and rig[1][1] - began >= altair.FAULT_REST_S
    assert altair.fault_latched()["cleared_at"]


def test_a_second_fault_stays_shut(rig):
    altair.latch_fault("x", kind=altair.CHANGED)
    go(rig)
    rig.clear()
    altair.latch_fault("y", kind=altair.CHANGED)
    assert not go(rig) and [d[0] for d in rig] == ["told"] and not altair.fault_latched()["cleared_at"]


@pytest.mark.parametrize("kind", [altair.RUNAWAY, altair.OTHER])
def test_a_runaway_or_an_unnamed_fault_stays_shut(rig, kind):
    altair.latch_fault("x", kind=kind)
    assert not go(rig) and [d[0] for d in rig] == ["told"] and not altair.fault_latched()["cleared_at"]


def test_no_reset_no_cooling(rig, monkeypatch):
    monkeypatch.setattr(keeper, "reset", lambda say=print: False)
    altair.latch_fault("x", kind=altair.UNREAD)
    assert not go(rig) and not altair.fault_latched()["cleared_at"] and "cooling" not in [d[0] for d in rig]


def test_stop_calls_it_off(rig, monkeypatch):
    import jobs
    pid = os.getpid()
    records.write(keeper.RECOVERY, {"at": time.time(), "state": "resting", "pid": pid, "pid_start": jobs.started_at(pid),
                                    "boot": jobs.boot_id()})
    sent = []
    monkeypatch.setattr(keeper.os, "kill", lambda p, s: s and sent.append((p, s)))
    assert keeper.recovering() and keeper.stop(say=lambda s: None) and sent == [(pid, keeper.signal.SIGTERM)]
    assert records.read(keeper.RECOVERY)["state"] == "cancelled"


def test_the_night_waits_for_it(monkeypatch):
    import schedule
    answers = iter([True, True, False, False])
    monkeypatch.setattr(keeper, "recovering", lambda: next(answers))
    monkeypatch.setattr(keeper, "ask", lambda *a, **k: {"ready": True})
    slept = []
    assert schedule.wait_for_cooler(lambda s: None, slept.append) and len(slept) == 2
    assert not schedule.wait_for_cooler(lambda s: None, slept.append)


def test_a_recovery_is_followed_to_its_end(rig, monkeypatch):
    """Waited for while it rests, resets and cools; over when cold, or when its time is up."""
    altair.latch_fault("x", kind=altair.CHANGED)
    go(rig)
    kept = records.read(keeper.RECOVERY)
    assert kept["state"] == "cooling" and keeper.recovering()
    keeper.recovery_is("ready")
    assert not keeper.recovering()
    keeper.recovery_is("failed")
    assert records.read(keeper.RECOVERY)["state"] == "ready"        # an ended one is not reopened
    records.write(keeper.RECOVERY, {**kept, "at": time.time() - keeper.RECOVERED_IN_S - 1})
    assert not keeper.recovering()


def test_a_second_fault_ends_it_failed(rig):
    altair.latch_fault("x", kind=altair.CHANGED)
    go(rig)
    altair.latch_fault("y", kind=altair.CHANGED)
    go(rig)
    assert records.read(keeper.RECOVERY)["state"] == "failed" and not keeper.recovering()


def test_the_wait_ends_for_what_is_due(monkeypatch):
    import schedule
    monkeypatch.setattr(keeper, "recovering", lambda: True)
    monkeypatch.setattr(schedule, "not_before", lambda when, now: 0 if when == "past" else 9e9)
    monkeypatch.setattr(schedule, "load", lambda: [])
    assert not schedule.wait_for_cooler(lambda s: None, None, {"id": 1, "label": "a", "deadline": "past"})
    monkeypatch.setattr(schedule, "load", lambda: [{"id": 2, "label": "b", "status": "queued", "not_before": "past"}])
    assert not schedule.wait_for_cooler(lambda s: None, None, {"id": 1, "label": "a"})
