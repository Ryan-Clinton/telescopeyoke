"""One try by itself after a cooler fault of any kind, once its cooler is seen to be off; a second needs its cause found, and a
third stays shut. What clears one is what is seen, never a word."""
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
    monkeypatch.setattr("newhardware.usb_inventory", lambda: ["the camera"])
    monkeypatch.setattr("kitwatch.KIT", tmp_path / "kit.json")
    monkeypatch.setattr("rain.WATCH_BEAT", tmp_path / "rain-watch.json")
    monkeypatch.setattr(keeper, "reset", lambda say=print: did.append(("reset", time.time())) or True)
    monkeypatch.setattr(altair, "seen_off", lambda sleep=None: did.append(("looked", time.time())))
    return did


def go(did):
    return keeper.recover(altair.fault_latched(), say=lambda s: None, sleep=time.sleep,
                          tell=lambda s: did.append(("told", s)), again=lambda: did.append(("cooling", None)))


def test_one_try_after_the_rest_and_a_reset(rig):
    altair.latch_fault("x", kind=altair.CHANGED)
    began = time.time()
    assert go(rig)
    assert [d[0] for d in rig] == ["told", "reset", "looked", "cooling"] and rig[1][1] - began >= altair.FAULT_REST_S
    assert altair.fault_latched()["cleared_at"]


def test_a_second_fault_stays_shut(rig):
    altair.latch_fault("x", kind=altair.CHANGED)
    go(rig)
    rig.clear()
    altair.latch_fault("y", kind=altair.CHANGED)
    assert not go(rig) and [d[0] for d in rig] == ["told"] and not altair.fault_latched()["cleared_at"]


@pytest.mark.parametrize("kind", [altair.NO_POWER, altair.UNREAD, altair.RUNAWAY, altair.UNBIDDEN])
def test_each_named_fault_has_its_one_try(rig, kind):
    """The kinds kept between 3 December 2026 and 1 January 2027; the last two waited for a person each time."""
    altair.latch_fault("x", kind=kind)
    assert go(rig) and altair.fault_latched()["cleared_at"]


def test_a_cooler_not_seen_to_be_off_is_never_cooled(rig, monkeypatch):
    monkeypatch.setattr(altair, "seen_off", lambda sleep=None: "its cooler draws 0.3 V though told to be off")
    altair.latch_fault("x", kind=altair.UNBIDDEN)
    assert not go(rig) and "cooling" not in [d[0] for d in rig] and not altair.fault_latched()["cleared_at"]
    assert "draws 0.3 V" in rig[-1][1] and not keeper.recovering()


# Every kind of fault kept on the real camera between 10 November 2026 and 1 January 2027, in the words it was kept in.
KEPT = [
    (altair.RUNAWAY, "the sensor is at -17.6 °C with the cooler set to 7.4 °C: the cooler is not obeying its set point"),
    (altair.NO_POWER, "the cooler has drawn nothing for 15 s with the air at about 13 °C and its target -5 °C: its 12 V lead may be out"),
    (altair.CHANGED, "the cooler's target is 17.5 °C, not the 18 °C it was set to: it changed by itself, as after its power was cut"),
    (altair.UNREAD, "the sensor's temperature has not been read for 30 s with the cooler on"),
    (altair.RUNAWAY, "the sensor is at 10.3 °C through INDI, set to 21.1 °C: the cooler is not obeying its set point"),
    (altair.OTHER, "the camera was not taken over cold (the cooler draws nothing)"),
    (altair.OTHER, "the cooler is on with no target of ours, and does not go off when told")]


@pytest.mark.parametrize("kind, reason", KEPT)
def test_each_fault_the_camera_has_had_is_put_right_once_with_nobody_asked(rig, kind, reason):
    altair.latch_fault(reason, kind=kind)
    assert go(rig) and [d[0] for d in rig] == ["told", "reset", "looked", "cooling"]


@pytest.mark.parametrize("kind, reason", KEPT)
def test_none_of_them_is_cooled_again_with_its_cooler_not_seen_off(rig, monkeypatch, kind, reason):
    monkeypatch.setattr(altair, "seen_off", lambda sleep=None: "its cooler draws 0.3 V though told to be off")
    altair.latch_fault(reason, kind=kind)
    with pytest.raises(altair.CameraError, match="0.3 V"):
        time.sleep(700)
        keeper.clear(because="the driver", hands="the lead pushed in", say=lambda s: None, sleep=time.sleep)
    assert not go(rig) and not altair.fault_latched()["cleared_at"]


def clear(**said):
    return keeper.clear(say=lambda s: None, sleep=time.sleep, **said)


def test_a_first_fault_is_cleared_on_the_look_alone(rig):
    altair.latch_fault("x", kind=altair.OTHER)
    with pytest.raises(altair.CameraError, match="10 minutes"):
        clear()
    time.sleep(700)
    assert clear() and [d[0] for d in rig] == ["reset", "looked"] and altair.fault_latched()["cleared_at"]
    assert clear() is None


def test_a_second_needs_its_cause_and_a_third_stays_shut(rig):
    for n in range(2):
        altair.latch_fault("x", kind=altair.RUNAWAY)
        time.sleep(700)
        if n:
            with pytest.raises(altair.CameraError, match="--because"):
                clear()
        assert clear(because="the build of 1 January, taken out")
    altair.latch_fault("x", kind=altair.RUNAWAY)
    time.sleep(700)
    rig.clear()
    with pytest.raises(altair.CameraError, match="3 cooler faults"):
        clear(because="another build")
    assert not rig and not altair.fault_latched()["cleared_at"]
    assert clear(hands="the 12 V lead was half out: pushed in")


def test_a_third_is_shut_only_until_they_are_old(rig):
    for _ in range(3):
        altair.latch_fault("x", kind=altair.RUNAWAY)
        time.sleep(700)
    time.sleep(altair.REPEAT_S)
    assert clear()


def test_a_stop_on_purpose_is_not_counted(rig):
    altair.latch_fault("the cooler check ended: 143", kind=altair.OTHER)
    altair.not_a_fault(altair.fault_latched(), "stopped on purpose")
    assert altair.fault_latched()["cleared_at"] and not altair.faults_lately()
    altair.latch_fault("x", kind=altair.RUNAWAY)
    assert len(altair.faults_lately()) == 1 and go(rig)


def test_a_pretend_camera_s_faults_are_kept_beside_its_own(rig, monkeypatch, tmp_path):
    altair.latch_fault("the real one")
    monkeypatch.setattr(altair, "FAULT_FILE", str(tmp_path / "sim" / "cooler-fault.json"))
    (tmp_path / "sim").mkdir()
    for _ in range(3):
        altair.latch_fault("a pretend one")
        time.sleep(1)
    monkeypatch.undo()
    monkeypatch.setattr(altair.config, "DATA", tmp_path)
    assert (tmp_path / "cache" / altair.FAULTS_LOG).read_text().count("latched") == 1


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


@pytest.mark.parametrize("bagged, rain, on_usb, fault", [
    (True, None, [], False), (False, "here", [], False), (False, "due", [], False),
    (False, "dry", [], True), (True, "here", ["the camera"], True), (False, None, [], True)])
def test_unplugged_to_be_covered_from_rain_is_no_fault(rig, monkeypatch, tmp_path, bagged, rain, on_usb, fault):
    monkeypatch.setattr("newhardware.usb_inventory", lambda: on_usb)
    records.write(tmp_path / "kit.json", {"state": "bagged" if bagged else "out"})
    if rain:
        records.write(tmp_path / "rain-watch.json", {"t": time.time(), "state": rain})
    altair.latch_fault("not read", kind=altair.UNREAD)
    assert bool(go(rig)) is fault
    assert bool(rig) is fault           # else nothing told, nothing reset, nothing cooled
    assert altair.fault_latched()["cleared_at"]


class Opened:
    """A camera opened to be looked at: one (temperature, power) for each look."""
    def __init__(self, looks):
        assert os.environ["TY_COOLER_OFF"]      # told off as it opens
        self.looks = iter(looks)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        pass

    def temperature(self):
        self.now = next(self.looks)
        return self.now[0]

    def tec_power(self):
        return self.now[1]


OFF = (0.0, 0.0)


@pytest.mark.parametrize("looks, why", [
    ([(15.0, OFF)] * 15, None),
    ([(15.0 + n / 10, OFF) for n in range(15)], None),                   # warming by being open
    ([(15.0, OFF)] * 14 + [(15.0, (0.3, 0.05))], "draws"),
    ([(15.0 - n / 2, OFF) for n in range(15)], "fell"),
    ([(15.0, OFF)] * 14 + [(None, OFF)], "not read"),
    ([(15.0, None)] * 15, "does not say")])
def test_what_counts_as_off(looks, why):
    said = altair.seen_off(sleep=lambda s: None, opened=lambda: Opened(looks))
    assert said is None if why is None else why in said
    assert "TY_COOLER_OFF" not in os.environ


def test_a_camera_that_does_not_open_is_not_known_to_be_off():
    def opened():
        raise altair.Refusal("CAMERA_NOT_CONNECTED", "none found")
    assert "none found" in altair.seen_off(sleep=lambda s: None, opened=opened)


def night(monkeypatch, tmp_path, kinds, mends=True):
    """What a night's hold on Ekos's frames does through a fault of each of `kinds` in turn."""
    import indicam
    did, kinds = [], iter(kinds)

    def run():
        did.append("held")
        kind = next(kinds, None)
        if kind:
            altair.latch_fault("x", kind=kind)
            raise indicam.interface.Refusal("CAMERA_NOT_CONNECTED", "the guard shut it")

    def mend(fault):
        did.append("mended" if mends else "not mended")
        return mends and bool(altair.clear_fault(clock=lambda: time.time() + 700))
    try:
        indicam.again_after_fault(run, lambda state, **more: did.append(state), mend, lambda: did.append("driver"))
    except indicam.interface.Refusal:
        did.append("refused")
    return did


def test_a_night_on_ekos_goes_on_after_a_fault(rig, monkeypatch, tmp_path):
    assert night(monkeypatch, tmp_path, [altair.RUNAWAY]) == ["held", "recovering", "mended", "driver", "held"]


def test_a_night_on_ekos_ends_where_it_is_not_put_right(rig, monkeypatch, tmp_path):
    assert night(monkeypatch, tmp_path, [altair.OTHER], mends=False) == ["held", "recovering", "not mended", "ended", "refused"]


def test_the_keeper_puts_right_a_fault_another_program_left(rig, monkeypatch):
    """INDI's watch keeps a fault and the keeper is started after it: put right, not refused. A try under way is left alone."""
    came = []
    monkeypatch.setattr(keeper, "recover", lambda fault: came.append(fault["kind"]))
    monkeypatch.setattr("sys.argv", ["keeper.py", "start"])
    altair.latch_fault("x", kind=altair.RUNAWAY)
    with pytest.raises(SystemExit):
        keeper.main()
    assert came == [altair.RUNAWAY]
    monkeypatch.setattr(keeper, "recovering", lambda: True)
    with pytest.raises(SystemExit, match="already"):
        keeper.main()
    assert len(came) == 1
