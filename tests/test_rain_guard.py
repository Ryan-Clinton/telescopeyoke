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
    import time
    fresh, hung = {"t": time.time(), "radar_ok": True}, {"t": time.time() - 3600, "radar_ok": True}
    assert schedule.outdoor_unready(sky, {"state": "out"}, watch, fresh) is None
    assert schedule.outdoor_unready(sky, {"state": "out"}, watch, hung)            # running, not looking
    assert schedule.outdoor_unready(sky, {"state": "out"}, watch, dict(fresh, radar_ok=False)) is None  # degraded
    assert schedule.outdoor_unready(darks, {"state": "in"}, lambda: []) is None


def test_nothing_plugged_keeps_a_said_in(tmp_path):
    path = tmp_path / "kit.json"
    import records
    records.write(path, {"state": "in", "since": 1, "by": "said"})
    kitwatch.watch(look=lambda: set(), path=path, say=lambda *a: None)
    assert kitwatch.status(path)["state"] == "in"


def test_warning_state_unknown_and_model():
    """The cases an independent check ran against the rain decision (17 December 2026)."""
    import time
    import rain
    st = lambda a: rain.warning_state(a)[0]  # noqa: E731
    dry = {"rain_here": False, "nearest_km": None, "arrives_min": None}
    assert st(dry) == "dry"
    assert st(dict(dry, nearest_km=12)) == "due"                       # movement unknown
    assert st(dict(dry, nearest_km=31)) == "due"                       # 31 km, unknown: was dry
    assert st(dict(dry, nearest_km=12, speed_kmh=40)) == "dry"         # known, not coming
    iso = lambda dt_s: time.strftime("%Y-%m-%dT%H:%MZ", time.gmtime(time.time() + dt_s))  # noqa: E731
    soon, yesterday = {"first_wet": iso(20 * 60)}, {"first_wet": iso(-86400)}
    assert st(dict(dry, nearest_km=80, speed_kmh=40, model=soon)) == "due"
    assert st(dict(dry, nearest_km=80, speed_kmh=40, model=yesterday)) == "dry"   # was due
    assert st(dict(dry, model=soon)) == "unknown"                      # model alone, radar clear: not dry
    assert st(dict(dry, stale=True, model=soon)) == "due"
    assert st(dict(dry, stale=True)) == "unknown"                      # was dry
    assert st(None) == st({"error": "x"}) == "unknown"
    # an old copy of the model (kept when the fetch failed) never raises an alarm, never reads dry
    old = dict(soon, stale=True)
    assert st(dict(dry, nearest_km=80, speed_kmh=40, model=old)) == "unknown"
    assert st(dict(dry, stale=True, model=old)) == "unknown"
    # the radar gone altogether: the model alone decides
    assert st({"error": "no pictures", "model": soon}) == "due"
    assert st({"error": "no pictures", "model": old}) == "unknown"
    # fresh radar evidence is never weakened by an old model copy (was unknown in each)
    assert st({"rain_here": True, "model": old}) == "here"
    assert st(dict(dry, arrives_min=5, model=old)) == "due"
    assert st(dict(dry, nearest_km=12, model=old)) == "due"


def test_model_read_when_the_radar_has_no_pictures(monkeypatch):
    import rain
    calls = []

    class R:
        def json(self):
            return {"radar": {"past": []}}
    monkeypatch.setattr(rain.requests, "get", lambda *a, **k: R())
    monkeypatch.setattr(rain, "model_rain", lambda *a, **k: calls.append(1) or {"first_wet": None})
    a = rain.look({"latitude": 55.0, "longitude": -6.5})
    assert a["error"] and calls and "model" in a


def test_flats_use_the_watch_s_decision():
    import schedule
    assert schedule.rain_due(look=lambda: {"rain_here": False, "nearest_km": 40, "arrives_min": None})
    assert schedule.rain_due(look=lambda: {"rain_here": False, "nearest_km": None, "arrives_min": None}) is None


def test_pace_missing_forecast_is_not_calm():
    import time
    import rain
    hours = [time.time() + 3600 * k for k in range(3)]
    w = {"time": hours, "cloud_cover": [0, None, 0], "precipitation_probability": [0, 0, 0]}
    assert rain.pace({"nearest_km": None}, 5, __import__("datetime").datetime.fromtimestamp(hours[-1]), w)[0] == 5


def test_pace_calm_only_on_a_whole_forecast_and_a_dry_warning():
    import datetime
    import time
    import rain
    t0 = time.time() - 600
    end = datetime.datetime.fromtimestamp(t0 + 3 * 3600)
    calm = lambda ts: {"time": ts, "cloud_cover": [0] * len(ts), "precipitation_probability": [0] * len(ts)}  # noqa: E731
    whole = [t0 + 3600 * k for k in range(4)]
    clear = {"nearest_km": None}
    assert rain.pace(clear, 5, end, calm(whole))[0] == rain.CALM_EVERY_MIN
    assert rain.pace(clear, 5, end, calm(whole[:2] + whole[3:]))[0] == 5        # an hour's timestamp missing
    assert rain.pace(clear, 5, end, calm(whole[:1]))[0] == 5                    # one hour only
    soon = {"first_wet": time.strftime("%Y-%m-%dT%H:%MZ", time.gmtime(time.time() + 1200))}
    assert rain.pace(dict(clear, model=soon), 5, end, calm(whole))[0] == 5     # model wet, radar clear


def test_pace_never_slower_than_asked_nor_past_the_hung_check():
    import rain
    assert rain.pace({"nearest_km": 50}, 5, None)[0] == 5
    assert rain.CALM_EVERY_MIN < 30


def _run_watch(monkeypatch, tmp_path, answers):
    """The whole watch, as it runs: each answer one look; the phone and the
    lights recorded, not sent; the kit recorded in after the last look."""
    import threading
    import alert
    import kitwatch
    import rain
    looks = iter(answers)
    rang, lit, said = [], [], []
    monkeypatch.setattr(rain, "WATCH_BEAT", tmp_path / "beat.json")
    monkeypatch.setattr(rain, "_keep", lambda a: None)
    monkeypatch.setattr(rain, "look", lambda: next(looks))
    left = [len(answers)]

    def status():
        left[0] -= 1
        return {"state": "out" if left[0] >= 0 else "in"}
    monkeypatch.setattr(kitwatch, "status", status)
    monkeypatch.setattr(alert, "wake", lambda words, say_it=None: rang.append(words))
    monkeypatch.setattr(alert, "flash", lambda room, colour: lit.append(room))

    class Now(threading.Thread):
        def start(self):
            self.run()
    monkeypatch.setattr(threading, "Thread", Now)
    monkeypatch.setattr(rain.time, "sleep", lambda s: None)
    monkeypatch.setattr(rain, "pace", lambda a, every, end: (every, "test"))
    rain.watch(5, "in", room="bedroom", say=said.append, wake=True)
    return rang, lit, said


def test_watch_alarms_reach_phone_and_lights(monkeypatch, tmp_path):
    import time
    soon = {"first_wet": time.strftime("%Y-%m-%dT%H:%MZ", time.gmtime(time.time() + 1200))}
    old = dict(soon, stale=True)
    # fresh radar rain here, with an old copy of the model: still the alarm
    rang, lit, _ = _run_watch(monkeypatch, tmp_path, [{"rain_here": True, "model": old, "lines": ["x"]}])
    assert rang and lit == ["bedroom"]
    # the radar gone, the model fresh and wet: the alarm, with no lines to its answer (was KeyError)
    rang, lit, _ = _run_watch(monkeypatch, tmp_path, [{"error": "no pictures", "model": soon}])
    assert rang and lit == ["bedroom"]
    # a dry look, then rain here: one alarm
    rang, lit, said = _run_watch(monkeypatch, tmp_path, [{"rain_here": False, "nearest_km": None, "lines": []},
                                                         {"rain_here": True, "lines": ["y"]}])
    assert rang


def test_extra_sources_never_lose_the_radar(monkeypatch):
    import rain
    monkeypatch.setattr(rain.feeds if hasattr(rain, "feeds") else __import__("feeds"), "ukv_rain",
                        lambda *a, **k: {"time": ["2026-12-18T10:00", "2026-12-18T10:15"], "precipitation": [None, 0.2]})
    m = rain.model_rain(55.0, -6.5)
    assert m["most_mm_15min"] == 0.2


def test_radar_picture_failure_still_reads_the_model(monkeypatch):
    import rain
    calls = []

    class R:
        def json(self):
            return {"host": "h", "radar": {"past": [{"path": "/p", "time": 0}] * 7}}
    monkeypatch.setattr(rain.requests, "get", lambda *a, **k: R())
    monkeypatch.setattr(rain, "_frame", lambda *a: (_ for _ in ()).throw(OSError("tile")))
    monkeypatch.setattr(rain, "model_rain", lambda *a, **k: calls.append(1) or {"first_wet": None})
    a = rain.look({"latitude": 55.0, "longitude": -6.5})
    assert a["error"] and calls


def test_no_usb_at_the_night_end_keeps_out(tmp_path):
    import kitwatch
    import records
    p = tmp_path / "kit.json"
    records.write(p, {"state": "out", "since": 1})
    rec = kitwatch.watch(look=set, path=p, say=lambda *a: None)
    assert rec["state"] == "out"          # was "unknown", and the rain guard restarted nothing
