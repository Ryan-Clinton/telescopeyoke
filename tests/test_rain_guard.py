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
    # Never the real one: until 26 December 2026 this test switched the owner's status page off, mid-night.
    monkeypatch.setattr(kitwatch, "page", lambda *_: None)
    kitwatch.main(["--out"])
    assert kitwatch.status(tmp_path / "kit.json")["state"] == "out"
    kitwatch.main(["--in"])
    assert kitwatch.status(tmp_path / "kit.json")["state"] == "in"


def test_rain_on_the_radar_stops_the_flats():
    assert "now" in schedule.rain_due(lambda: {"rain_here": True})
    assert "due" in schedule.rain_due(lambda: {"rain_here": False, "series": [0.0], "arrives_in_min": 40})
    assert schedule.rain_due(lambda: {"rain_here": False, "series": [0.0]}) is None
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


def _hour(dt_s):
    import time
    return time.strftime("%Y-%m-%dT%H:%MZ", time.gmtime(time.time() + dt_s))


def test_warning_state_on_the_met_office_products():
    """The one rain decision, on the composite, the pySTEPS nowcast and the
    IMPROVER blend (18 December 2026); unknown never reads dry."""
    import rain
    st = lambda a: rain.warning_state(a)[0]  # noqa: E731
    dry = {"rain_here": False, "series": [0.0] * 8, "arrives_min": None, "arrives_in_min": None, "age_min": 10}
    assert st(dry) == "dry"
    assert st(dict(dry, rain_here=True)) == "here"
    assert st(dict(dry, arrives_min=45, arrives_in_min=35)) == "due"
    assert st(dict(dry, arrives_min=75, arrives_in_min=65)) == "dry"
    assert st(dict(dry, rain_here=None)) == "unknown"                  # the site not measured: not dry
    assert st(dict(dry, series=None)) == "unknown"                     # no nowcast: not dry
    assert st(dict(dry, unknown_from_min=30)) == "unknown"             # unmeasured sky coming over
    assert st(dict(dry, unknown_from_min=90)) == "dry"
    wet_blend = [{"valid": _hour(1200), "p_rain": 0.8}]
    dry_blend = [{"valid": _hour(1200), "p_rain": 0.1}]
    assert st({"error": "down", "improver": wet_blend}) == "due"       # the radar gone: the blend decides
    assert st({"error": "down", "improver": dry_blend}) == "unknown"   # never dry on the blend alone
    assert st(dict(dry, stale=True, improver=wet_blend)) == "due"
    assert st(dict(dry, stale=True)) == "unknown"
    assert st(dict(dry, improver=wet_blend)) == "due"                  # rain forming in place: the blend sees it
    assert st(dict(dry, improver=dry_blend)) == "dry"
    assert st(None) == st({"error": "x"}) == "unknown"


def test_look_failing_is_an_error_not_dry(monkeypatch):
    import subprocess
    import rain
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: (_ for _ in ()).throw(OSError("no venv")))
    monkeypatch.setattr(rain, "station_rain", lambda *a: None)
    a = rain.look({"latitude": 55.0, "longitude": -6.5})
    assert a["error"] and rain.warning_state(a)[0] == "unknown"


def test_flats_use_the_watch_s_decision():
    import schedule
    assert schedule.rain_due(look=lambda: {"rain_here": False, "series": [0.0], "arrives_in_min": 30})
    assert schedule.rain_due(look=lambda: {"rain_here": False, "series": [0.0], "arrives_in_min": None}) is None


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
    clear = {"nearest_km": None, "rain_here": False, "series": [0.0] * 8, "age_min": 5}
    assert rain.pace(clear, 5, end, calm(whole))[0] == rain.CALM_EVERY_MIN
    assert rain.pace(clear, 5, end, calm(whole[:2] + whole[3:]))[0] == 5        # an hour's timestamp missing
    assert rain.pace(clear, 5, end, calm(whole[:1]))[0] == 5                    # one hour only
    assert rain.pace(dict(clear, error="down"), 5, end, calm(whole))[0] == 5   # no radar: never relaxed


def test_pace_never_slower_than_asked_nor_past_the_hung_check():
    import rain
    assert rain.pace({"nearest_km": 50}, 5, None)[0] == 5
    assert rain.CALM_EVERY_MIN < 30


def _run_watch(monkeypatch, tmp_path, answers, pressed=None, step=0, bagged=0):
    """The whole watch, as it runs: each answer one look; the phone and the
    lights recorded, not sent; the kit recorded in after the last look.
    `pressed` gives the button's minutes for each ring; the clock goes on
    `step` minutes a look."""
    import threading
    import alert
    import kitwatch
    import rain
    looks = iter(answers)
    rang, lit, said = [], [], []
    monkeypatch.setattr(rain, "WATCH_BEAT", tmp_path / "beat.json")
    monkeypatch.setattr(rain, "SILENCE", tmp_path / "silence.json")
    monkeypatch.setattr(rain, "_keep", lambda a: None)
    monkeypatch.setattr(rain, "look", lambda: next(looks))
    presses, clock = iter(pressed or []), [rain.time.time()]
    monkeypatch.setattr(rain.time, "time", lambda: clock[0])

    def ring(words, say_it=None, kind=None, kinds=None):
        rang.append(words)
        return next(presses, None)
    left = [len(answers)]

    def status():
        left[0] -= 1
        return {"state": "in" if left[0] < 0 else "bagged" if len(answers) - left[0] <= bagged else "out"}
    monkeypatch.setattr(kitwatch, "status", status)
    monkeypatch.setattr(alert, "wake", ring)
    monkeypatch.setattr(alert, "flash", lambda room, colour: lit.append(room))

    class Now(threading.Thread):
        def start(self):
            self.run()
    monkeypatch.setattr(threading, "Thread", Now)
    monkeypatch.setattr(rain.time, "sleep", lambda s: clock.__setitem__(0, clock[0] + step * 60))
    monkeypatch.setattr(rain, "pace", lambda a, every, end: (every, "test"))
    rain.watch(5, "in", room="bedroom", say=said.append, wake=True)
    return rang, lit, said


def test_the_beat_says_when_rain_due_is_not_known(monkeypatch, tmp_path):
    import json
    _run_watch(monkeypatch, tmp_path, [{"rain_here": False, "series": None, "lines": []}])      # no nowcast
    beat = json.loads((tmp_path / "beat.json").read_text())
    assert beat["radar_ok"] and beat["state"] == "unknown"


def test_watch_alarms_reach_phone_and_lights(monkeypatch, tmp_path):
    wet_blend = [{"valid": _hour(1200), "p_rain": 0.9}]
    rang, lit, _ = _run_watch(monkeypatch, tmp_path, [{"rain_here": True, "series": [1.0], "lines": ["x"]}])
    assert rang and lit == ["bedroom"]
    # the radar gone, the blend wet: the alarm, with no lines to its answer
    rang, lit, _ = _run_watch(monkeypatch, tmp_path, [{"error": "no composite", "improver": wet_blend}])
    assert rang and lit == ["bedroom"]
    # a dry look, then rain here: one alarm
    rang, lit, said = _run_watch(monkeypatch, tmp_path, [{"rain_here": False, "series": [0.0], "nearest_km": None,
                                                          "lines": []},
                                                         {"rain_here": True, "series": [1.0], "lines": ["y"]}])
    assert rang


def test_three_looks_that_cannot_tell_wake_the_person_once(monkeypatch, tmp_path):
    """The radar reading but rain never judged is as blind as no radar; one
    count for both, started again by a look that can tell."""
    cannot = {"rain_here": False, "series": None, "lines": []}
    dry = {"rain_here": False, "series": [0.0], "lines": []}
    down = {"error": "down"}
    rang = lambda looks: len(_run_watch(monkeypatch, tmp_path, looks)[0])  # noqa: E731
    assert rang([cannot] * 2) == 0
    assert rang([cannot] * 6) == 1
    assert rang([down, down, cannot, cannot, down, down]) == 1        # the two kinds mixed: still one call
    assert rang([cannot, cannot, dry, cannot, cannot]) == 0
    assert rang([cannot] * 3 + [dry] + [cannot] * 3) == 2


def test_a_silence_holds_then_rings_again_if_it_still_stands(monkeypatch, tmp_path):
    """The buttons on the phone (the owner, 26 December 2026)."""
    wet = {"rain_here": True, "series": [1.0], "lines": ["x"]}
    dry = {"rain_here": False, "series": [0.0], "lines": []}
    down = {"error": "down"}
    run = lambda looks, pressed: _run_watch(monkeypatch, tmp_path, looks, pressed, step=5)[:2]  # noqa: E731
    clean = lambda: (tmp_path / "silence.json").unlink(missing_ok=True)  # noqa: E731
    rang, lit = run([wet] * 3, [15])
    assert len(rang) == 1 and len(lit) == 1
    clean()
    assert len(run([wet] * 5, [15])[0]) == 2            # 15 minutes on, still raining
    clean()
    assert len(run([wet] * 5, [0])[0]) == 1             # I'm up: not again for the same rain
    clean()
    rang, lit = run([wet, dry, wet], [120])             # a second shower inside the silence
    assert len(rang) == 1 and len(lit) == 1
    clean()
    assert len(run([down] * 5, [30])[0]) == 1
    clean()
    assert len(run([down] * 8, [15])[0]) == 2           # the radar still gone as the silence ends
    clean()
    rang, _ = run([down] * 3 + [wet], [120])            # "cannot be read" silenced never hides rain
    assert len(rang) == 2 and "Rain is here" in rang[1]


def test_the_phones_buttons_are_read_by_their_own_alert(monkeypatch):
    import io
    import json
    import alert
    sent = ["15 blind", "I'm odd", "7 rain"]
    monkeypatch.setattr(alert.urllib.request, "urlopen", lambda *a, **k: io.BytesIO(
        "\n".join(json.dumps({"message": m}) for m in sent).encode()))
    assert alert.answered("t", 0, ("rain", "blind")) == 15
    assert alert.answered("t", 0, ("rain",)) is None
    sent.append("0 rain")
    assert alert.answered("t", 0, ("rain",)) == 0
    assert all(alert._buttons("t", "rain", alert.SILENCES[i:i + 3]).count("http, ") <= 3 for i in (0, 3))


def test_a_bagged_kit_sends_nothing_and_rings_once_uncovered(monkeypatch, tmp_path):
    # The owner, 27 December 2026: "why would i need rain alerts for a bagged telescope?"
    import notify
    sent = []
    monkeypatch.setattr(notify, "send", lambda text, **k: sent.append(text))
    wet, down = {"rain_here": True, "series": [1.0], "lines": ["x"]}, {"error": "down"}
    for looks in ([wet] * 3, [down] * 5):
        rang, lit, _ = _run_watch(monkeypatch, tmp_path, looks, bagged=len(looks))
        assert not rang and not lit and not sent
    rang, lit, _ = _run_watch(monkeypatch, tmp_path, [wet] * 4, bagged=2)      # the bag off, the rain still there
    assert len(rang) == 1 and lit == ["bedroom"] and not sent


def test_the_guard_starts_no_wake_for_a_bagged_kit(monkeypatch, tmp_path):
    # 21 December 2026: the wake rang on for two hours, the scope in its bag.
    import kitwatch
    import notify
    import schedule
    sent = []
    monkeypatch.setattr(notify, "send", lambda text, **k: sent.append(text))
    monkeypatch.setattr(kitwatch, "status", lambda *a: {"state": "bagged"})
    assert schedule.rain_guard(say=lambda *a: None, launch=lambda *a, **k: sent.append("launched"),
                               processes=lambda: []) is None and "launched" not in sent


def test_a_sky_step_through_ty_needs_the_kit_out_too():
    for command in (["./ty", "shoot", "M31"], ["./ty", "--rig", "x", "shoot", "M31"],
                    ["python3", "/a/b/ty", "focus", "--auto"]):
        assert schedule.outdoor_unready({"steps": [{"command": command}]}, {"state": "in"}, lambda: [])
    assert schedule.outdoor_unready({"steps": [{"command": ["./ty", "jobs"]}]}, {"state": "in"}, lambda: []) is None


def test_a_watch_gone_with_the_kit_out_is_restarted_and_the_phone_told(monkeypatch):
    """GB-02: the watch's absence noticed without restarting the schedule."""
    monkeypatch.setattr(kitwatch, "status", lambda: {"state": "out"})
    started, sent = [], []
    monkeypatch.setattr(schedule, "rain_guard", lambda **k: started.append(1) or "rainwatch-job")
    assert schedule.keep_rain_watch(say=lambda *a: None, send=sent.append) is None
    assert started and "a new one has been started" in sent[0]


def test_a_watch_that_cannot_be_restored_is_said_as_not_protected(monkeypatch):
    monkeypatch.setattr(kitwatch, "status", lambda: {"state": "out"})
    sent = []

    def broken(**k):
        raise OSError("the job launcher failed")
    monkeypatch.setattr(schedule, "rain_guard", broken)
    why = schedule.keep_rain_watch(say=lambda *a: None, send=sent.append)
    assert "could not be checked or restarted" in why
    assert sent[0].startswith("The telescope is NOT protected from rain")


def test_a_running_watch_is_left_and_nothing_is_sent(monkeypatch):
    monkeypatch.setattr(kitwatch, "status", lambda: {"state": "out"})
    sent = []
    monkeypatch.setattr(schedule, "rain_guard", lambda **k: None)
    assert schedule.keep_rain_watch(say=lambda *a: None, send=sent.append) is None and not sent
    monkeypatch.setattr(kitwatch, "status", lambda: {"state": "in"})
    assert schedule.keep_rain_watch(say=lambda *a: None, send=sent.append) is None


def test_the_runner_never_goes_on_unguarded_when_its_first_check_fails(monkeypatch, tmp_path):
    import notify
    monkeypatch.setattr(schedule, "RUNNER", tmp_path / "runner.pid")

    def broken(**k):
        raise OSError("no launcher")
    monkeypatch.setattr(schedule, "rain_guard", broken)
    monkeypatch.setattr(notify, "send", lambda *a, **k: None)
    said = []
    assert schedule.run(say=said.append, sleep=lambda s: None, start=lambda *a, **k: None) is False
    assert "Not starting: the rain watch could not be checked or started" in said


def test_a_running_step_checks_the_rain_watch_during_its_block(monkeypatch):
    """The backstop of a step (every timed step runs under it) looks at the
    watch every RAIN_CHECK_S while the step runs."""
    import sys
    monkeypatch.setattr(schedule, "RAIN_CHECK_S", 0)
    monkeypatch.setattr(schedule, "load", lambda: {"steps": []})
    checks = []
    monkeypatch.setattr(schedule, "keep_rain_watch", lambda **k: checks.append(1))
    code = schedule.backstop("s", 60, [sys.executable, "-c", "import time; time.sleep(1.2)"],
                             sleep=lambda s: time.sleep(0.3))
    assert code == 0 and len(checks) >= 2


def test_tabby_is_a_step_under_the_sky():
    assert schedule.is_sky_step({"command": ["./ty", "starwatch", "tabby"]})
    assert not schedule.is_sky_step({"command": ["./ty", "calibrate", "darks"]})


def test_every_push_has_every_choice_beside_it(monkeypatch):
    import alert
    # 26 December 2026: only the first push had "2 hours" and "I'm up" beside it.
    sent = []
    monkeypatch.setattr(alert, "ntfy_topic", lambda: "t")
    monkeypatch.setattr(alert, "_ntfy_post", lambda topic, words, headers: sent.append(headers["Actions"]))
    monkeypatch.setattr(alert, "answered", lambda *a: None)
    alert.wake("x", times=3, say_it=lambda *_: None, sleep=lambda s: None)
    assert len(sent) == 6
    for n in range(0, 6, 2):
        both = sent[n] + sent[n + 1]
        assert all(label in both for label in ("15 min", "30 min", "1 hour", "2 hours", "I'm up"))
