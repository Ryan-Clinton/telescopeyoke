"""The rain watch is started by code while the kit is recorded outside
(17 December 2026: none ran all night, and a stale kitwatch "in" record let
the rain be waved off). Where the kit is comes from the setup's record and
the person's word, not from USB: darks and mount work indoors are plugged in."""
import time

import kitwatch
import schedule


def _guard(monkeypatch, state, procs=()):
    monkeypatch.setattr(kitwatch, "status", lambda: {"state": state, "since": 0} if state else {})
    started = []
    schedule.rain_guard(say=lambda *_: None, launch=lambda name, cmd, **kw: started.append(cmd) or "job",
                        processes=lambda: list(procs), room="Daddy Bedroom")
    return started


def test_recorded_out_starts_a_watch_that_wakes_until_the_kit_is_in(monkeypatch):
    (cmd,) = _guard(monkeypatch, "out")
    assert "--wake" in cmd and "Daddy Bedroom" in cmd
    assert cmd[cmd.index("--until") + 1] == "in"          # no hour of the morning ends it


def test_darks_indoors_plugged_in_start_none(monkeypatch):
    monkeypatch.setattr(kitwatch, "present", lambda: {"10c4:ea60", "1278:0920"})
    assert not _guard(monkeypatch, "in")


def test_one_already_running_is_not_doubled(monkeypatch):
    assert not _guard(monkeypatch, "out", procs=[(1, ["python3", "./rain.py", "--watch", "--wake"])])


def test_the_systemd_guard_starts_a_missing_watch_and_says_so(monkeypatch):
    sent = []
    monkeypatch.setattr(schedule, "rain_guard", lambda say=print: "job")
    schedule.guard(say=lambda *_: None, send=sent.append, now=0)
    assert sent and "rain watch" in sent[0]


def test_out_and_in_are_recorded_by_word(tmp_path, monkeypatch):
    monkeypatch.setattr(kitwatch, "KIT", tmp_path / "kit.json")
    monkeypatch.setattr(kitwatch, "present", lambda: set())
    kitwatch.main(["--out"])
    assert kitwatch.status(tmp_path / "kit.json")["state"] == "out"
    kitwatch.main(["--in"])
    assert kitwatch.status(tmp_path / "kit.json")["state"] == "in"


def test_rain_on_the_radar_stops_the_flats():
    assert "now" in schedule.rain_due(lambda: {"rain_here": True})
    assert "due" in schedule.rain_due(lambda: {"rain_here": False, "arrives_in_min": 40})
    assert schedule.rain_due(lambda: {"rain_here": False}) is None
    assert "could not" in schedule.rain_due(lambda: {"error": "down"})


def test_a_hung_watch_is_replaced(tmp_path, monkeypatch):
    import records
    import schedule
    beat = tmp_path / "beat.json"
    records.write(beat, {"t": time.time() - 3600, "radar_ok": True}, indent=None)
    started, killed = [], []
    monkeypatch.setattr(schedule.os, "kill", lambda pid, sig: killed.append(pid))
    monkeypatch.setattr(kitwatch, "status", lambda: {"state": "out"})
    schedule.rain_guard(say=lambda *a: None, launch=lambda *a, **k: started.append(a),
                        processes=lambda: [(42, ["python3", "rain.py", "--watch", "--wake"])], beat=beat)
    assert killed == [42] and started


def test_flats_wait_stops_for_rain():
    import calibrate
    import interface
    import pytest
    with pytest.raises(interface.Refusal):
        calibrate.wait_for_twilight(sleep=lambda s: None, altitude=lambda: -12, wet=lambda: "rain 5 km away")
    calibrate.wait_for_twilight(sleep=lambda s: None, altitude=lambda: -3, wet=lambda: None)


def test_unplugged_is_not_indoors(monkeypatch):
    import alert
    monkeypatch.setattr(kitwatch, "present", lambda: set())
    monkeypatch.setattr(kitwatch, "status", lambda: {"state": "out"})
    assert not alert.indoors()
    monkeypatch.setattr(kitwatch, "status", lambda: {"state": "in"})
    assert alert.indoors()
