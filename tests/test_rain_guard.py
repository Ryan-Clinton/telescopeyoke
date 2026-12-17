"""The rain watch is started by code while the kit is recorded outside
(17 December 2026: none ran all night, and a stale kitwatch "in" record let
the rain be waved off). Where the kit is comes from the setup's record and
the person's word, not from USB: darks and mount work indoors are plugged in."""
import time

import kitwatch
import schedule


def _guard(monkeypatch, state, procs=()):
    monkeypatch.setattr(kitwatch, "status", lambda: {"state": state, "since": 0} if state else {})
    monkeypatch.setattr(schedule, "watch_age", lambda beat=None, now=None: 60)   # a watch that is looking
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


def test_stale_radar_is_not_dry():
    assert schedule.rain_due(look=lambda: {"stale": True})


def test_a_watch_with_no_beat_is_replaced(tmp_path, monkeypatch):
    killed, started = [], []
    monkeypatch.setattr(schedule.os, "kill", lambda pid, sig: killed.append(pid))
    monkeypatch.setattr(kitwatch, "status", lambda: {"state": "out"})
    schedule.rain_guard(say=lambda *a: None, launch=lambda *a, **k: started.append(a),
                        processes=lambda: [(7, ["python3", "rain.py", "--watch", "--wake"])], beat=tmp_path / "none.json")
    assert killed == [7] and started


def test_sky_steps_need_the_kit_out_and_a_watch():
    sky = {"steps": [{"command": ["./shoot.py", "M31"]}]}
    darks = {"steps": [{"command": ["./calibrate.py", "dark"]}]}
    watch = lambda: [(1, ["python3", "rain.py", "--watch", "--wake"])]  # noqa: E731
    assert schedule.outdoor_unready(sky, {"state": "in"}, watch)
    assert schedule.outdoor_unready(sky, {"state": "out"}, lambda: [])
    assert schedule.outdoor_unready(sky, {"state": "out"}, watch) is None
    assert schedule.outdoor_unready(darks, {"state": "in"}, lambda: []) is None


def test_nothing_plugged_keeps_a_said_in(tmp_path):
    path = tmp_path / "kit.json"
    import records
    records.write(path, {"state": "in", "since": 1, "by": "said"})
    kitwatch.watch(look=lambda: set(), path=path, say=lambda *a: None)
    assert kitwatch.status(path)["state"] == "in"


def test_warning_state_unknown_and_model():
    import time
    import rain
    dry = {"rain_here": False, "nearest_km": None, "arrives_min": None}
    assert rain.warning_state(dry) == "dry"
    assert rain.warning_state(dict(dry, nearest_km=12)) == "due"                       # movement unknown
    assert rain.warning_state(dict(dry, nearest_km=12, speed_kmh=40)) == "dry"         # known, not coming
    soon = time.strftime("%Y-%m-%dT%H:%MZ", time.gmtime(time.time() + 20 * 60))
    model = {"first_wet": soon}
    assert rain.warning_state(dict(dry, nearest_km=80, speed_kmh=40, model=model)) == "due"
    assert rain.warning_state(dict(dry, model=model)) == "dry"                          # model alone, radar clear
    assert rain.warning_state(dict(dry, stale=True, model=model)) == "due"


def test_pace_never_slower_than_asked_nor_past_the_hung_check():
    import rain
    assert rain.pace({"nearest_km": 50}, 5, None)[0] == 5
    assert rain.CALM_EVERY_MIN < 30
