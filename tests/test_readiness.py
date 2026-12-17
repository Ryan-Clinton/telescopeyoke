"""The readiness report reads what is true, never assumes a pass, and checks
the streams only once frames come (17 December 2026)."""
import readiness

NOW = 1797480000.0


def test_kit_not_recorded_out_is_not_ready():
    assert readiness.check_outside(NOW, kit={"state": "in", "since": NOW})["state"] == "NOT"


def test_an_old_out_record_is_unknown_not_ok():
    assert readiness.check_outside(NOW, kit={"state": "out", "since": NOW - 5 * 86400})["state"] == "unknown"


def test_no_rain_watch_is_not():
    assert readiness.check_rain(processes=lambda: [])["state"] == "NOT"
    assert readiness.check_rain(processes=lambda: [(1, ["python3", "rain.py", "--watch", "--wake"])])["state"] == "ok"


def test_streams_wait_for_frames():
    assert readiness.check_streams(False)["state"] == "unknown"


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
    assert readiness.check_schedule({"steps": [{"status": None, "label": "M31"}]})["state"] == "ok"
