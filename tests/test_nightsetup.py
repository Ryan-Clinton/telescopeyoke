"""The evening's setup (nightsetup.py): what it does when a step fails, with every command's answer made up here. Nothing
runs: Setup.ty is replaced, and what is left to do is a list the answers shorten."""
import signal
import subprocess
import sys
import time

import pytest

import emergencypark
import interface
import nightsetup
import policy
import readiness
import schedule

OVER = "azimuth 52', altitude 48' measured since the kit went out: over 10' on an axis: the bolts"
NOT_YET = "not measured since the kit went out"
CLOUD = (1, "20:00:00  0 stars\nNo clear sky before the deadline.")
STARS = (0, "20:00:00  90 stars\nSTARS VISIBLE")
BLURRED = (0, "0 stars; 5 blurred stars: OUT OF FOCUS, the sky clear\nSTARS VISIBLE")


def seen(hfr, good=False, rings=None):
    return 0, 'focus check 1/3\n{"ok": true, "data": {"hfr": %s, "good": %s, "doughnut_px": %s}}' % (
        hfr or "null", str(good).lower(), rings or "null")


class Night(nightsetup.Setup):
    """A setup whose commands answer from a script: {first words: [answer, ...]}, the last one again for ever; an answer
    is (code, words) or (code, words, {check: its new state, None done})."""

    def __init__(self, left, answers, minutes=None):
        self.now, self.to_do, self.answers, self.ran, self.told = time.time(), dict(left), answers, [], []
        self.minutes = minutes or {}
        super().__init__(until=time.strftime("%H:%M", time.localtime(self.now + 8 * 3600)), say=lambda w: None, sleep=self.wait, clock=lambda: self.now, tell=self.told.append,
                         stage=lambda: {"left": [{"check": k, "detail": v} for k, v in self.to_do.items()]})
        self.end = self.now + 8 * 3600
        self.motor, self.served = True, 0

    def wait(self, seconds):
        self.now += seconds

    def ty(self, *words):
        line = " ".join(words)
        self.ran.append(line)
        if line.startswith("mount goto") and not any(k.startswith("mount goto") for k in self.answers):
            return 0, "there"
        key = next(k for k in self.answers if line.startswith(k))
        self.now += self.minutes.get(key, 0.5) * 60
        got = self.answers[key].pop(0) if len(self.answers[key]) > 1 else self.answers[key][0]
        for check, state in (got[2] if len(got) > 2 else {}).items():
            self.to_do.pop(check, None) if state is None else self.to_do.update({check: state})
        return got[:2]

    def services(self):
        self.served += 1

    def where(self):
        return "NGC 869"

    def dark(self):
        return True

    def touched(self):
        return True

    def link(self):
        return "eqdir"

    def cold(self):
        pass

    def times(self, words):
        return sum(r.startswith(words) for r in self.ran)


@pytest.fixture(autouse=True)
def still(monkeypatch):
    import mount
    monkeypatch.setattr(mount, "claim", lambda what=None: None)
    monkeypatch.setattr(readiness, "_polar_command", lambda: "./ty polaralign --step 20")
    monkeypatch.setattr(readiness, "last_home_fit", lambda: (time.time(), {}))


@pytest.fixture(autouse=True)
def kept(monkeypatch, tmp_path):
    monkeypatch.setattr(nightsetup, "KEPT", tmp_path / "kept.json")


@pytest.fixture(autouse=True)
def knocks(monkeypatch):
    """What readiness was told no longer holds."""
    told = []
    monkeypatch.setattr(readiness, "disturb", lambda steps, why, now=None: told.append((tuple(steps), why)))
    return told


def usual(**more):
    return {"skywatch": [STARS], "focus --check": [(*seen(1.8, True), {"focus": None})],
            "polaralign": [(0, "fine", {"polar": None})], "mount findhome": [(0, "fits", {"home": None})], **more}


ALL = {"focus": "not checked", "polar": NOT_YET, "home": NOT_YET}


def test_a_night_with_nothing_wrong_goes_straight_through():
    night = Night(ALL, usual())
    night.run()
    assert [r for r in night.ran if "goto" not in r and "skywatch" not in r] == [
        "focus --check --json", "polaralign --step 20", "mount findhome"]
    assert not night.told and not night.times("focus --auto")


def test_what_is_done_already_is_not_done_again(knocks):
    night = Night({}, usual(**{"mount goto": [(0, "off by +2.0' in hour angle, -3.0' in Dec\n  centred")]}))
    night.run()
    assert not night.times("polaralign") and not night.times("mount findhome") and not knocks


@pytest.mark.parametrize("miss, moved", [("+50.0' in hour angle, +2.0' in Dec", False),      # 27' on the sky at Dec +57
                                         ("+2.0' in hour angle, -48.0' in Dec", True)])
def test_a_mount_moved_while_it_was_away_is_measured_again(monkeypatch, miss, moved):
    night = Night({}, usual(**{"mount goto": [(0, f"off by {miss}")]}))
    monkeypatch.setattr(readiness, "disturb", lambda steps, why, now=None: night.to_do.update(dict.fromkeys(steps, NOT_YET)))
    night.run()
    assert (night.times("polaralign"), night.times("mount findhome")) == ((1, 1) if moved else (0, 0))


def test_stopped_between_polar_and_home_it_measures_both(monkeypatch):
    night = Night({"home": NOT_YET}, usual())
    monkeypatch.setattr(readiness, "disturb", lambda steps, why, now=None: night.to_do.update(dict.fromkeys(steps, NOT_YET)))
    night.run()
    assert night.times("polaralign") == 1 and night.times("mount findhome") == 1


def test_cloud_all_night_ends_at_the_time_given_and_not_after():
    night = Night(ALL, usual(skywatch=[CLOUD]), {"skywatch": 30})
    night.end = night.now + 2 * 3600
    with pytest.raises(nightsetup.Stuck, match="no stars"):
        night.run()
    assert 0 <= night.now - night.end <= 31 * 60 and not night.times("focus")


def test_no_wait_of_its_own_runs_past_the_end():
    night = Night(ALL, usual())
    night.end = night.now + 60
    night.dark = lambda: False
    with pytest.raises(nightsetup.Stuck, match="no stars"):
        night.run()
    assert night.now - night.end < 2


def test_a_time_already_past_is_refused_not_taken_for_tomorrow():
    half_past_five = time.mktime((2026, 12, 31, 5, 30, 0, 0, 0, -1))
    with pytest.raises(nightsetup.interface.Refusal, match="has passed"):
        nightsetup.Setup("05:00", clock=lambda: half_past_five)
    assert nightsetup.Setup("05:00", clock=lambda: half_past_five - 12 * 3600).end == half_past_five - 1800


def test_a_second_start_does_nothing_and_says_nothing(monkeypatch, tmp_path, capsys):
    import mount
    import notify
    kept = tmp_path / "nightsetup.json"
    monkeypatch.setattr(nightsetup, "KEPT", kept)
    kept.write_text("the first one's")
    first = subprocess.Popen([sys.executable, "-c", f"import sys, time\nsys.path.insert(0, {str(nightsetup.config.SRC)!r})\n"
                              f"import records\nprint(records.hold({str(tmp_path / 'nightsetup.running')!r}), flush=True)\ntime.sleep(60)"],
                             stdout=subprocess.PIPE, text=True)
    try:
        assert first.stdout.readline().strip() == "True"
        monkeypatch.setattr(nightsetup, "stage", lambda: {"stage": "setting up", "left": []})
        monkeypatch.setattr(mount, "motion_locked", lambda: None)
        monkeypatch.setattr(notify, "send", lambda *a, **k: pytest.fail("the phone was told"))
        monkeypatch.setattr(nightsetup, "Setup", lambda *a, **k: pytest.fail("a second setup began"))
        assert nightsetup.main([]) == 1
    finally:
        first.kill()            # as a power cut would end it: the lock goes with it
        first.wait()
    assert "already running" in capsys.readouterr().out and kept.read_text() == "the first one's"
    assert nightsetup.records.hold(tmp_path / "nightsetup.running")


def test_every_move_is_tried_dry_first():
    night = Night(ALL, usual())
    night.run()
    gotos = [r for r in night.ran if "goto" in r]
    assert gotos[0].endswith("--dry-run") and len(gotos) == 2 * night.times("skywatch")


def test_one_soft_reading_under_cloud_moves_no_focuser():
    night = Night(ALL, usual(**{"focus --check": [seen(3.9), seen(2.6), (*seen(1.8, True), {"focus": None})]}))
    night.run()
    assert not night.times("focus --auto")


def test_two_that_agree_do():
    night = Night(ALL, usual(**{"focus --check": [seen(3.9), seen(3.8), (*seen(1.8, True), {"focus": None})],
                                "focus --auto": [(0, "focused", {"focus": None})]}))
    night.run()
    assert night.times("focus --auto") == 1


def test_stars_seen_only_as_blurs_are_focus_not_cloud():
    night = Night(ALL, usual(skywatch=[BLURRED, STARS], **{"focus --check": [seen(None)],
                                                          "focus --auto": [(0, "focused", {"focus": None})]}))
    night.run()
    assert night.times("focus --auto") == 1


def test_out_of_focus_said_by_a_plate_solve_is_acted_on():
    night = Night({"polar": NOT_YET}, usual(polaralign=[(1, "the stars are out of focus (HFR 25)"), (0, "ok", {"polar": None})],
                                            **{"focus --auto": [(0, "focused")]}))
    night.run()
    assert night.times("focus --auto") == 1 and night.times("polaralign") == 2


def test_cloud_is_waited_out_however_often_it_comes():
    cloudy = [(1, "no stars")] * 4 + [(0, "ok", {"polar": None})]
    night = Night({"polar": NOT_YET}, usual(polaralign=cloudy, skywatch=[STARS, *[CLOUD, STARS] * 4]), {"skywatch": 5})
    night.run()
    assert night.times("polaralign") == 5 and not night.told


def test_the_same_failure_under_stars_stops_it_and_says_why():
    night = Night({"polar": NOT_YET}, usual(polaralign=[(1, "the camera sent no frame")]))
    with pytest.raises(nightsetup.Stuck, match="twice: the camera sent no frame"):
        night.run()
    assert night.times("polaralign") == 2 and night.served == 2         # the services looked at again between the two


def test_no_stars_all_night_ends():
    night = Night(ALL, usual(skywatch=[CLOUD]), {"skywatch": 30})
    with pytest.raises(nightsetup.Stuck, match="no stars"):
        night.run()
    assert not night.times("focus") and not night.times("polaralign")


def test_the_polar_axis_out_asks_for_hands_once_with_the_numbers_read_out(monkeypatch):
    monkeypatch.setattr(readiness, "_polar_command", lambda: "./ty ekosmount bolts --hands-off")
    monkeypatch.setattr(readiness, "_record", lambda name, key, folder=None: (time.time() + 60, {}))     # just measured
    answers = {"ekosmount bolts --hands-off": [(0, "", {"polar": OVER})], "ekosmount bolts --minutes": [(0, "", {"polar": None})]}
    night = Night({"polar": NOT_YET}, usual(**answers))
    night.run()
    assert len(night.told) == 1 and "azimuth 52'" in night.told[0]
    answers["ekosmount bolts --minutes"] = [(0, "", {"polar": OVER})]
    night = Night({"polar": NOT_YET}, usual(**answers))
    with pytest.raises(nightsetup.Stuck, match="bolts need turning"):
        night.run()


def test_started_again_after_the_bolts_it_measures_again(monkeypatch):
    monkeypatch.setattr(readiness, "_record", lambda name, key, folder=None: (time.time() - 600, {}))
    night = Night({"polar": OVER}, usual())
    night.run()
    assert night.times("polaralign") == 1


def test_home_out_is_put_right_once():
    night = Night({"home": NOT_YET}, usual(**{"mount findhome": [(0, "", {"home": "out by RA 1.0°, Dec 0.0°: truehome"})],
                                              "mount truehome": [(0, "", {"home": None})]}))
    night.run()
    assert night.times("mount truehome") == 1
    night = Night({"home": "out by RA 1.0°, Dec 0.0°: truehome"}, usual(**{"mount truehome": [(0, "")]}))
    with pytest.raises(nightsetup.Stuck, match="still out by"):
        night.run()


def test_with_a_handset_true_home_ends_in_switching_it_off_and_on():
    night = Night({"home": "out by RA 1.0°, Dec 0.0°: truehome"}, usual(**{"mount truehome": [(0, "")], "mount settime": [(0, "")]}))
    night.link = lambda: "handset"
    with pytest.raises(nightsetup.Stuck, match="switch the handset off and on"):
        night.run()


def test_a_home_measured_before_the_clock_was_set_is_measured_again(monkeypatch):
    monkeypatch.setattr(readiness, "last_home_fit", lambda: (time.time() - 60, {}))
    monkeypatch.setattr(readiness, "_record", lambda name, key, folder=None: (time.time(), {}))
    night = Night({"home": "out by RA 1.0°, Dec 0.0°: truehome"}, usual())
    night.run()
    assert night.times("mount findhome") == 1 and not night.times("mount truehome")


def test_a_home_measured_badly_is_not_measured_for_ever():
    night = Night({"home": NOT_YET}, usual(**{"mount findhome": [(0, "It is not acted on")]}))
    with pytest.raises(nightsetup.Stuck, match="measuring home failed twice"):
        night.run()


def test_the_lock_stops_it_at_once():
    night = Night(ALL, usual(**{"mount goto": [(1, "Motion is locked: hands on it")]}))
    with pytest.raises(nightsetup.Stuck, match="locked"):
        night.run()
    assert len(night.ran) == 1


def test_brought_in_part_way_it_goes_no_further():
    night = Night(ALL, usual(**{"focus --check": [(*seen(1.8, True), {"focus": None, "outside": "recorded in"})]}))
    with pytest.raises(nightsetup.Stuck, match="not recorded outside"):
        night.run()
    assert not night.times("polaralign")


def test_the_servers_home_is_only_taken_on_trust_before_anything_moved(monkeypatch, tmp_path):
    import jobs
    import mount
    started = []
    serving = iter([None, None, 7624, 7624])
    (tmp_path / "log.txt").write_text("start this again with --at-home, on the owner's word")
    monkeypatch.setattr(mount, "eqmod_serving", lambda: next(serving))
    monkeypatch.setattr(jobs, "look", lambda job: {"phase": "exited"})
    monkeypatch.setattr(jobs, "folder", lambda job: tmp_path)
    night = Night({}, {})
    night.start = lambda name, *words: started.append(words)
    night.touched = lambda: False
    night.mount_server()
    assert started == [("indimount", "serve"), ("indimount", "serve", "--at-home")]
    serving = iter([None] * 9)
    night.touched = lambda: True
    with pytest.raises(nightsetup.Stuck, match="put the tube at home by hand"):
        night.mount_server()


def test_a_child_that_will_not_stop_is_gone_before_the_emergency_park_forces_this(monkeypatch):
    """STOP_S, then two seconds, then this program is killed: the child has to be gone first, or it would move on alone."""
    night = nightsetup.Setup(time.strftime("%H:%M", time.localtime(time.time() + 3600)))
    night.child = subprocess.Popen([sys.executable, "-c", "import signal,time\nfor s in (2,15): signal.signal(s, signal.SIG_IGN)\n"
                                    "print('up', flush=True); time.sleep(60)"], stdout=subprocess.PIPE)
    night.child.stdout.readline()
    began = time.monotonic()
    night.stop_child()
    assert night.child.poll() == -signal.SIGKILL and time.monotonic() - began < emergencypark.STOP_S + 2


def test_a_park_and_the_nights_end_know_it():
    assert "nightsetup.py" in emergencypark.MOVES
    assert schedule.driving(["python3", "/x/scripts/nightsetup.py"]) and schedule.driving(["./ty", "nightsetup"])
    assert policy.classify(["./ty", "nightsetup"]) == "hardware"


def test_the_demo_never_hands_the_real_mount_to_ekos(monkeypatch):
    monkeypatch.undo()
    monkeypatch.setattr(readiness.config, "DEMO", True)
    assert "polaralign" in readiness._polar_command()
    import ekosmount
    with pytest.raises(ekosmount.Refusal, match="--sim"):
        ekosmount.real(None, print)


@pytest.mark.parametrize("places, again", [(8, False), (5, True)])
def test_only_a_home_measurement_cut_short_is_taken_up_again(monkeypatch, tmp_path, places, again):
    """Every place visited and the answer rejected: kept, they were all the next run had, and it was rejected for ever."""
    import mount
    for name in ("HOME_FILE", "HOME_PARTIAL", "GEOMETRY_FILE"):
        monkeypatch.setattr(mount, name, tmp_path / f"{name}.json")
    monkeypatch.setattr(mount, "HOME_RUNS", tmp_path)
    monkeypatch.setattr(mount, "home_fit", lambda rows, dec: {
        "fits": False, "why_not": "it needs 0.15°", "ra_home_error_deg": 1.0, "dec_home_error_deg": 0.0, "ra_home_sigma_deg": None,
        "sway_deg": None, "places": places, "rms_deg": 0.2, "residuals": [], "left_out": None})
    scope = object.__new__(mount.Mount)
    scope.recording, scope.say = True, lambda words: None

    def survey(*args, on_row, **more):
        rows = [{"hour_angle_h": h} for h in range(places)]
        on_row(rows)
        return {"rows": rows}
    scope.pointing_survey = survey
    scope.find_home({})
    assert mount.HOME_PARTIAL.exists() == again


def test_a_mount_switched_off_and_on_has_no_measured_home(monkeypatch, tmp_path):
    monkeypatch.undo()
    import kitwatch
    now = time.time()
    monkeypatch.setattr(readiness.config, "DATA", tmp_path)
    kit = {"state": "out", "since": now - 3600}
    monkeypatch.setattr(kitwatch, "status", lambda path=None: kit)
    monkeypatch.setattr(readiness, "_since_noon", lambda now: now - 7200)
    monkeypatch.setattr(readiness, "last_home_fit", lambda: (now - 600, {"fits": True}))
    assert readiness.check_home(now, kit)["state"] == "ok"
    readiness.disturb(["home"], "the mount was switched off and on", now - 60)
    got = readiness.check_home(now, kit)
    assert got["state"] == "NOT" and "switched off and on" in got["detail"]
    assert readiness.since("polar", now, kit) == (now - 3600, None)


def test_after_a_power_cut_the_mount_is_stopped_before_anything_else():
    nightsetup.records.write(nightsetup.KEPT, {"state": "setting up"})
    night = Night(ALL, usual(**{"mount stop": [(0, "stopped")]}))
    night.run()
    assert night.ran[0] == "mount stop"
    night = Night(ALL, usual(**{"mount stop": [(1, "no answer")]}))
    with pytest.raises(nightsetup.Stuck, match="could not be told to stop"):
        night.run()
    assert night.ran == ["mount stop"]


def night_of(monkeypatch, tmp_path, code):
    """The runner given a setup, a picture and the night's end, the setup ending on `code`: (steps run, said, called)."""
    monkeypatch.setattr(schedule, "ENDED", tmp_path / "night.ended")
    monkeypatch.setattr(schedule, "RUNNER", tmp_path / "runner.pid")
    monkeypatch.setattr(schedule, "FILE", tmp_path / "schedule.json")
    monkeypatch.setattr(schedule.filepaths, "STEP_REFUSAL", tmp_path / "refusal.json")
    monkeypatch.setattr(schedule, "rain_guard", lambda say=None: None)
    monkeypatch.setattr(schedule, "keep_rain_watch", lambda say=None: None)
    monkeypatch.setattr(schedule, "outdoor_unready", lambda plan=None: None)
    monkeypatch.setattr(schedule, "wait_for_cooler", lambda *a: False)
    monkeypatch.setattr(schedule, "lost_to_cloud", lambda since=None: None)
    monkeypatch.setattr(schedule, "choosing", lambda cfg=None: False)
    monkeypatch.setattr(schedule, "setup_hold", lambda step: "polar: not measured" if schedule.is_science(step) else None)
    monkeypatch.setattr(schedule.disk, "words", lambda: None)
    schedule.save({"steps": [{"id": n, "label": n, "minutes": 5, "status": "queued", "command": c, "not_before": None, "until": None}
                             for n, c in (("Setup", ["./ty", "nightsetup"]), ("M45", ["./ty", "shoot", "M45"]),
                                          ("End", ["./ty", "schedule", "end"]))]})
    ran, said, called = [], [], []
    # The end is the runner's own act: as a step it stopped the runner, and itself, before the park.
    monkeypatch.setattr(schedule, "end", lambda say=None, asked=False: ran.append("End") or True)

    def start(command, env):
        if env["TY_STEP_ID"] == "Setup":
            assert command[command.index("--why") + 3] == sys.executable        # never by the file's own mode
        ran.append(env["TY_STEP_ID"])
        monkeypatch.setenv(nightsetup.interface.REFUSAL_FILE, env[nightsetup.interface.REFUSAL_FILE])
        nightsetup.interface.note_refusal(nightsetup.interface.Refusal(code, "the bolts need turning"))
        return subprocess.CompletedProcess(command, 1)
    schedule.run(say=said.append, sleep=lambda s: None, call=called.append, start=start)
    return ran, said, called


def test_a_setup_that_needs_hands_is_not_tried_again_and_the_person_is_told_why(monkeypatch, tmp_path):
    ran, _, called = night_of(monkeypatch, tmp_path, "SETUP_STOPPED")
    assert ran == ["Setup"] and len(called) == 1 and "bolts need turning" in called[0]


def test_a_setup_clouded_out_leaves_out_the_pictures_and_still_ends_the_night(monkeypatch, tmp_path):
    ran, _, called = night_of(monkeypatch, tmp_path, "NO_SKY")
    assert ran == ["Setup", "End"] and not called
    assert next(s for s in schedule.load()["steps"] if s["id"] == "M45")["status"] == "skipped"


def test_asked_for_after_five_on_a_long_night_it_has_until_it_gets_light(monkeypatch):
    import datetime as d
    site = {"latitude": 51.5, "longitude": 0.0, "elevation": 10}
    monkeypatch.setattr(nightsetup, "settings", lambda: {"site": site})
    half_past_five = d.datetime(2026, 12, 31, 5, 30).timestamp()
    end = d.datetime.fromtimestamp(nightsetup.Setup(clock=lambda: half_past_five).end)
    assert (6, 0) < (end.hour, end.minute) < (8, 0)
    with pytest.raises(interface.Refusal, match="05:00 has passed"):
        nightsetup.Setup(clock=lambda: half_past_five + 5 * 3600)


@pytest.mark.parametrize("demo, said, turned", ((True, None, True), (False, None, False), (True, False, False)))
def test_the_pretend_telescope_focuses_with_its_own_motor(monkeypatch, demo, said, turned):
    """On a real rig the motor is there when its person has said so; the pretend one always has it, unless told it is by hand."""
    monkeypatch.setattr(nightsetup.config, "DEMO", demo)
    night = Night(ALL, {"focus --auto": [(0, "verified")]})
    night.motor = said
    if turned:
        night.refocus()
    else:
        with pytest.raises(nightsetup.Stuck, match="no motor focuser"):
            night.refocus()
    assert night.times("focus --auto") == turned


def test_a_pretend_night_is_set_up_by_day_and_a_real_one_is_not(monkeypatch):
    """A reviewer's morning: "start the night" failed on the simulated telescope from 05:00 to 13:00 (2 January 2027)."""
    nine = time.mktime((2027, 1, 2, 9, 38, 0, 0, 0, -1))
    monkeypatch.setattr(nightsetup, "dark_until", lambda when: when)
    monkeypatch.setattr(nightsetup.config, "DEMO", True)
    assert nightsetup.Setup(clock=lambda: nine).end == nine + nightsetup.DEMO_H * 3600
    monkeypatch.setattr(nightsetup.config, "DEMO", False)
    with pytest.raises(interface.Refusal, match="05:00 has passed"):
        nightsetup.Setup(clock=lambda: nine)


def test_a_field_to_set_up_on_at_every_hour_of_the_sky():
    """None was high enough from 11:30 to 17:00 sidereal, a spring evening's sky: the night's setup waited and waited (2 January 2027)."""
    site = {"latitude": 51.48, "longitude": 0.0}
    import polaralign
    assert [h for h in range(24) if not polaralign.where(site, sidereal=h * 15.0)] == []
