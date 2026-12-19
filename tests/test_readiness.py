"""The readiness report reads what is true, never assumes a pass, and checks
the streams only once frames come (17 December 2026)."""
import readiness

NOW = 1797480000.0


def test_kit_not_recorded_out_is_not_ready():
    assert readiness.check_outside(NOW, kit={"state": "in", "since": NOW})["state"] == "NOT"


def test_an_old_out_record_stands():
    # the owner's word does not age (18 December 2026)
    assert readiness.check_outside(NOW, kit={"state": "out", "since": NOW - 5 * 86400})["state"] == "ok"


def test_no_rain_watch_is_not():
    assert readiness.check_rain(processes=lambda: [])["state"] == "NOT"
    watch = lambda: [(1, ["python3", "rain.py", "--watch", "--wake"])]  # noqa: E731
    assert readiness.check_rain(watch, {"t": NOW - 300, "radar_ok": True, "state": "dry"}, NOW)["state"] == "ok"
    assert readiness.check_rain(watch, {"t": NOW - 300, "radar_ok": True}, NOW)["state"] == "NOT"   # no decision kept


def test_a_running_watch_must_be_looking():
    watch = lambda: [(1, ["python3", "rain.py", "--watch", "--wake"])]  # noqa: E731
    assert readiness.check_rain(watch, {"t": NOW - 3600, "radar_ok": True}, NOW)["state"] == "NOT"   # hung
    assert readiness.check_rain(watch, {"t": NOW - 60, "radar_ok": False, "failed_looks": 3}, NOW)["state"] == "NOT"
    assert readiness.check_rain(watch, {}, NOW)["state"] == "NOT"
    blind = {"t": NOW - 60, "radar_ok": True, "state": "unknown", "why": "no nowcast from the radar"}
    assert readiness.check_rain(watch, blind, NOW)["state"] == "NOT"         # the radar read, but no warning possible
    assert readiness.check_rain(watch, dict(blind, state="due"), NOW)["state"] == "ok"


def test_any_not_stops_ready(monkeypatch):
    ok = {"state": "ok"}
    for name in ("outside", "rain", "clock", "camera", "focus", "polar", "calibration", "schedule"):
        monkeypatch.setattr(readiness, f"check_{name}", lambda *a, n=name, **k: {**ok, "check": n})
    monkeypatch.setattr(readiness, "check_imaging", lambda *a, **k: {**ok, "check": "imaging"})
    monkeypatch.setattr(readiness, "check_streams", lambda *a, **k: {"state": "NOT", "check": "streams"})
    assert readiness.report(NOW)["ready_to_leave"]        # streams never block
    monkeypatch.setattr(readiness, "check_clock", lambda *a, **k: {"state": "NOT", "check": "clock"})
    assert not readiness.report(NOW)["ready_to_leave"]


def test_streams_follow_the_nights_watcher():
    """No stream tonight is the owner's choice, never a NOT."""
    assert readiness.check_streams(False, processes=lambda: [])["state"] == "unknown"
    running = lambda: [(1, ["python3", "./stream.py", "watch", "--tonight"])]  # noqa: E731
    assert readiness.check_streams(True, processes=running)["state"] == "ok"


def test_imaging_needs_a_recent_frame():
    assert readiness.check_imaging(NOW, newest=NOW - 60)["state"] == "ok"
    assert readiness.check_imaging(NOW, newest=NOW - 3600)["state"] == "NOT"


def test_darks_must_match_gain_and_temperature():
    index = "| 2 s | 800 | 80 | 3 | -5.0 | 20 | 1 Dec | 1 |\n"
    assert readiness.check_calibration(index, gain=800, temp=-5)["state"] == "ok"
    assert readiness.check_calibration(index, gain=800, temp=0)["state"] == "NOT"
    assert readiness.check_calibration(index, gain=1500)["state"] == "NOT"


def test_finished_steps_are_not_a_plan():
    assert readiness.check_schedule({"steps": [{"status": "done"}]})["state"] == "NOT"
    assert readiness.check_schedule({"steps": [{"status": None, "label": "M31"}]}, runner=True)["state"] == "ok"


def test_camera_must_be_at_temperature():
    assert readiness.check_camera({"ready": False, "sensor_c": 12, "target_c": 0})["state"] == "NOT"
    assert readiness.check_camera({"ready": True, "sensor_c": 0.1, "target_c": 0})["state"] == "ok"


def test_queued_steps_need_a_runner():
    plan = {"steps": [{"label": "M31"}]}
    assert readiness.check_schedule(plan, runner=False)["state"] == "NOT"
    assert readiness.check_schedule(plan, runner=True)["state"] == "ok"
