"""The readiness report reads what is true, never assumes a pass, and checks
the streams only once frames come (17 December 2026)."""
import pytest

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
    for name in ("outside", "rain", "clock", "camera", "focus", "polar", "home", "calibration", "schedule", "storage", "guider", "services"):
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


def _setup_files(tmp_path, monkeypatch, files):
    import json

    import config
    monkeypatch.setattr(config, "DATA", tmp_path)
    monkeypatch.setattr(config, "load", lambda *a, **k: {"site": {"latitude": 55.0}})
    (tmp_path / "cache").mkdir(parents=True)
    for name, body in files.items():
        if name == "home_fit.json":      # each findhome keeps its fit in its own run folder
            (tmp_path / "cache" / "findhome" / "run").mkdir(parents=True)
            (tmp_path / "cache" / "findhome" / "run" / "fit.json").write_text(json.dumps(body))
        (tmp_path / "cache" / name).parent.mkdir(exist_ok=True)
        (tmp_path / "cache" / name).write_text(json.dumps(body))


OUT = {"state": "out", "since": NOW - 3600}


def test_polar_and_home_from_before_the_kit_went_out_do_not_count(tmp_path, monkeypatch):
    # 21 December 2026: the kit came in and went out again; last night's polar and home are not tonight's.
    _setup_files(tmp_path, monkeypatch, {
        "polar.json": {"azimuth_deg": 0.01, "altitude_deg": 0.01, "measured": NOW - 7200},
        "home_fit.json": {"fits": True, "saved": NOW - 7200, "ra_home_error_deg": 0.0, "dec_home_error_deg": 0.0}})
    assert readiness.check_polar(NOW, OUT)["state"] == "NOT"
    assert readiness.check_home(NOW, OUT)["state"] == "NOT"


def test_polar_is_judged_on_each_axis(tmp_path, monkeypatch):
    # 13' of azimuth alone passed the old combined test (under 14.1').
    _setup_files(tmp_path, monkeypatch, {"polar.json": {"azimuth_deg": 0.38, "altitude_deg": 0.0, "measured": NOW - 60}})
    assert readiness.check_polar(NOW, OUT)["state"] == "NOT"
    _setup_files(tmp_path / "b", monkeypatch, {"polar.json": {"azimuth_deg": 0.2, "altitude_deg": 0.1, "measured": NOW - 60}})
    assert readiness.check_polar(NOW, OUT)["state"] == "ok"


@pytest.mark.parametrize("ended, more, state", [(NOW - 100, {}, "ok"), (NOW - 400, {}, "NOT"), (NOW - 100, {"passed": False}, "NOT"),
                                                 (NOW - 100, {"measure_only": True}, "NOT")])
def test_true_home_by_ekos_counts_once_it_has_checked_itself(tmp_path, monkeypatch, ended, more, state):
    """1 January 2027: home was set and checked, and readiness still gave the figure measured before it."""
    _setup_files(tmp_path, monkeypatch, {
        "polar.json": {"measured": NOW - 600}, "home_fit.json": {"fits": True, "saved": NOW - 300, "ra_home_error_deg": 1.4, "dec_home_error_deg": 3.7},
        "ekosmount/last-home.json": {"ended": ended, "passed": True, "measure_only": False, **more}})
    assert readiness.check_home(NOW, OUT)["state"] == state


def test_home_needs_findhome_after_polar_then_truehome_when_far(tmp_path, monkeypatch):
    fit = {"fits": True, "saved": NOW - 300, "ra_home_error_deg": 2.0, "dec_home_error_deg": 6.1}
    _setup_files(tmp_path, monkeypatch, {"polar.json": {"measured": NOW - 600}, "home_fit.json": fit})
    assert readiness.check_home(NOW, OUT)["state"] == "NOT"                  # far out, not yet recorded
    _setup_files(tmp_path / "b", monkeypatch, {"polar.json": {"measured": NOW - 600}, "home_fit.json": fit,
                                                "direct_mount.json": {"home_saved": NOW - 100}})
    assert readiness.check_home(NOW, OUT)["state"] == "ok"                   # truehome recorded it
    _setup_files(tmp_path / "c", monkeypatch, {"polar.json": {"measured": NOW - 60}, "home_fit.json": fit,
                                                "direct_mount.json": {"home_saved": NOW - 100}})
    assert readiness.check_home(NOW, OUT)["state"] == "NOT"                  # polar changed after it


def test_a_waiver_is_the_owners_words_for_this_deployment_only(tmp_path, monkeypatch):
    _setup_files(tmp_path, monkeypatch, {})
    readiness.waive("home", "skip home tonight", NOW, OUT)
    assert "home" in readiness.waivers(NOW, OUT)
    assert readiness.waivers(NOW, {"state": "out", "since": NOW - 60}) == {}  # carried in and out again


def test_science_waits_for_setup_but_setup_steps_do_not():
    import schedule
    not_ready = {"ready": False, "left": [{"check": "polar", "detail": "not measured"}]}
    assert schedule.setup_hold({"command": ["./shoot.py", "M31"]}, not_ready)
    assert schedule.setup_hold({"command": ["./patrol.py", "m31-novae"]}, not_ready)
    assert schedule.setup_hold({"command": ["./skywatch.py"]}, not_ready) is None
    assert schedule.setup_hold({"command": ["./mount.py", "findhome"]}, not_ready) is None
    assert schedule.setup_hold({"command": ["./shoot.py", "M31"]}, {"ready": True, "left": []}) is None


def test_findhome_keeps_its_places_only_for_the_same_home_and_deployment(monkeypatch, tmp_path):
    # 21 December 2026: cloud cut findhome short three times; a rerun now
    # visits only the places it lacks, while home and the deployment stand.
    import time

    import mount
    import readiness
    monkeypatch.setattr(mount, "HOME_PARTIAL", tmp_path / "partial.json")
    monkeypatch.setattr(readiness, "deployed", lambda now, kit=None: 1000.0)
    import records
    rows = [{"hour_angle_h": -2, "side": "east"}]
    records.write(mount.HOME_PARTIAL, {"reference": ["direct", 5], "dec_deg": 40, "saved": time.time(), "rows": rows})
    assert mount.kept_home_rows(["direct", 5], 40) == rows
    assert mount.kept_home_rows(["direct", 6], 40) == []
    assert mount.kept_home_rows(["direct", 5], 30) == []
    # Home set by EQMod reads the same counts as before: only forgetting them keeps the old home's places out.
    monkeypatch.setattr(mount, "POINTING_FILE", tmp_path / "pointing.json")
    monkeypatch.setattr(mount, "HOME_FILE", tmp_path / "home.json")
    mount.forget_pointing()
    assert mount.kept_home_rows(["direct", 5], 40) == []
    records.write(mount.HOME_PARTIAL, {"reference": ["direct", 5], "dec_deg": 40, "saved": 999.0, "rows": rows})
    assert mount.kept_home_rows(["direct", 5], 40) == []


def test_a_later_soft_check_undoes_a_focus_and_old_focus_does_not_count(tmp_path, monkeypatch):
    # 21 December 2026: Ekos "focused" at 16:55 and readiness said ok all evening over doughnut stars.
    import config
    monkeypatch.setattr(config, "camera_folder", lambda *a, **k: tmp_path)
    _setup_files(tmp_path, monkeypatch, {"focus_runs.jsonl": {"saved": NOW - 600, "hfr": 1.45}})
    assert readiness.check_focus(NOW, OUT)["state"] == "ok"
    assert readiness.check_focus(NOW, {"state": "out", "since": NOW - 60})["state"] == "NOT"   # before the kit went out
    (tmp_path / "cache" / "focus_soft.json").write_text('{"saved": %f, "hfr": null, "doughnut_px": 48}' % (NOW - 60))
    found = readiness.check_focus(NOW, OUT)
    assert found["state"] == "NOT" and "doughnuts 48" in found["detail"]


def test_home_stays_measured_after_truehome_sets_its_file_aside(tmp_path, monkeypatch):
    fit = {"fits": True, "saved": NOW - 300, "ra_home_error_deg": 1.29, "dec_home_error_deg": 0.08}
    _setup_files(tmp_path, monkeypatch, {"polar.json": {"measured": NOW - 600}, "home_fit.json": fit,
                                         "direct_mount.json": {"home_saved": NOW - 100}})
    (tmp_path / "cache" / "home_fit.json").unlink()                       # truehome's sethome forgets it
    assert readiness.check_home(NOW, OUT)["state"] == "ok"


def test_services_need_a_live_owner_and_a_device_that_answers(monkeypatch):
    # 21 December 2026: a closed session's focuser server held the port while every move failed.
    import config
    monkeypatch.setattr(config, "hardware", lambda *a, **k: {"mount": {"link": "indi"}})
    left = lambda name: {"phase": "running", "session": "b9232b11dead"} if name == "myfp2" else None  # noqa: E731
    found = readiness.check_services(look=left, ended=lambda sid: True, focuser=(14151, "Alert"), mount_link=True)
    assert found["state"] == "NOT" and "--adopt b9232b11" in found["detail"] and "Alert" in found["detail"]
    good = readiness.check_services(look=lambda n: None, ended=lambda s: False, focuser=(12100, "Ok"), mount_link=True)
    assert good["state"] == "ok"
    assert "EQMod" in readiness.check_services(look=lambda n: None, ended=lambda s: False, focuser=(12100, "Ok"),
                                               mount_link=False)["detail"]
