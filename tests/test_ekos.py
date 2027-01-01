"""ekos.py follows Ekos's D-Bus signals to a final state within its time even
when D-Bus goes silent, and a run that does not complete puts the focuser back
where it began, or leaves its position unknown."""
import json
import os
import time

import pytest

import ekos

LINES = [
    "/KStars/Ekos/Focus: org.kde.kstars.Ekos.Focus.newStatus ((5,),)\n",
    "/KStars/Ekos/Focus: org.kde.kstars.Ekos.Focus.newLog ('Capturing image...',)\n",
    "/KStars/Ekos/Focus: org.kde.kstars.Ekos.Focus.newHFR (2.5, 20200)\n",
    "/KStars/Ekos/Focus: org.kde.kstars.Ekos.Focus.newStatus ((3,),)\n",
]


@pytest.fixture(autouse=True)
def own_filter_record(monkeypatch, tmp_path):
    import filters
    monkeypatch.setattr(filters, "path", lambda cfg=None: tmp_path / "filter-focus.json")
    monkeypatch.setattr(filters, "wheel_in_train", lambda cfg=None: True)
    monkeypatch.setattr(ekos, "owner", lambda: ":1.42")
    monkeypatch.setattr(ekos, "here", lambda: tmp_path)


def monitor(lines, close=True):
    """gdbus monitor: a real pipe with these lines in it, left open (silent) unless close."""
    read, write = os.pipe()
    os.write(write, "".join(lines).encode())
    if close:
        os.close(write)

    class Monitor:
        def __init__(self, *a, **k):
            self.stdout = os.fdopen(read, "r")

        def terminate(self):
            pass
    return Monitor


def test_follow_reads_points_and_stops_at_a_final_state(monkeypatch):
    monkeypatch.setattr(ekos.subprocess, "Popen", monitor(LINES))
    monkeypatch.setattr(ekos.time, "sleep", lambda s: None)
    state, points, lines = ekos.follow(lambda: None, 60, say=lambda s: None)
    assert state == ekos.ABORTED and points == [(2.5, 20200)] and lines == ["Capturing image..."]


def test_follow_reads_ekos_3_8_signals(monkeypatch):
    """As KStars 3.8.6 sent them on the simulators, 18 December 2026: newHFR
    carries whether the frame is in focus and the train's name too."""
    lines = [
        "/KStars/Ekos/Focus: org.kde.kstars.Ekos.Focus.newStatus ((5,), 'Primary')\n",
        "/KStars/Ekos/Focus: org.kde.kstars.Ekos.Focus.newHFR (3.9734820464383001, 75000, true, 'Primary')\n",
        "/KStars/Ekos/Focus: org.kde.kstars.Ekos.Focus.newLog ('[Focuser Simulator] Autofocus starting...',)\n",
        "/KStars/Ekos/Focus: org.kde.kstars.Ekos.Focus.newStatus ((1,), 'Primary')\n",
    ]
    monkeypatch.setattr(ekos.subprocess, "Popen", monitor(lines))
    monkeypatch.setattr(ekos.time, "sleep", lambda s: None)
    state, points, log = ekos.follow(lambda: None, 60, say=lambda s: None)
    assert state == ekos.COMPLETE and points == [(3.9734820464383001, 75000)]
    assert log == ["[Focuser Simulator] Autofocus starting..."]


def test_a_silent_monitor_still_times_out(monkeypatch):
    monkeypatch.setattr(ekos.subprocess, "Popen", monitor(LINES[:2], close=False))
    monkeypatch.setattr(ekos.time, "sleep", lambda s: None)
    state, points, lines = ekos.follow(lambda: None, 0.3, say=lambda s: None)
    assert state is None and lines == ["Capturing image..."]


def fake_run(monkeypatch, tmp_path, back, lets_go=True, moving="Ok"):
    went, forgot = [], []
    endings = iter([(ekos.FAILED, [], []), (ekos.ABORTED if lets_go else None, [], [])])
    monkeypatch.setattr(ekos, "here", lambda: tmp_path)
    monkeypatch.setattr(ekos, "start", lambda: None)
    monkeypatch.setattr(ekos, "indi_count", lambda: 19950)
    monkeypatch.setattr(ekos, "indi_state", lambda: moving)
    monkeypatch.setattr(ekos, "focus_call", lambda *a: "")
    monkeypatch.setattr(ekos, "follow", lambda *a, **k: next(endings))
    monkeypatch.setattr(ekos, "indi_go", lambda place: went.append(place) or back)
    monkeypatch.setattr(ekos.time, "sleep", lambda s: None)
    import focuser
    monkeypatch.setattr(focuser, "forget_position", lambda: forgot.append(1))
    return ekos.focus(say=lambda s: None), went, forgot


def test_a_failed_run_goes_back_to_its_start(monkeypatch, tmp_path):
    result, went, forgot = fake_run(monkeypatch, tmp_path, back=True)
    assert result["returned"] and went == [19950] and not forgot


def test_a_return_that_fails_leaves_the_position_unknown(monkeypatch, tmp_path):
    result, went, forgot = fake_run(monkeypatch, tmp_path, back=False)
    assert not result["returned"] and forgot == [1]


def test_nothing_is_sent_back_until_ekos_says_it_has_let_go(monkeypatch, tmp_path):
    for kw in ({"lets_go": False}, {"moving": "Busy"}, {"moving": "Alert"}, {"moving": ""}):
        result, went, forgot = fake_run(monkeypatch, tmp_path, back=True, **kw)
        assert went == [] and forgot == [1] and not result["verified"]


@pytest.mark.parametrize("after, asked, home", [
    ((None, [], []), ekos.ABORTED, True),                       # silence, and still ended when asked
    ((None, [], []), 7, False),                                 # it is at work again, the listener dead
    ((None, [(2.0, 19900)], []), ekos.ABORTED, False),          # it began again
    ((None, [], ["Focusing outward by 600 steps..."]), 7, False),
    ((None, [], ["Focus failed: No stars were found."]), ekos.ABORTED, True),      # its advice, after the "aborted"
    ((None, [], ["KStars closed"]), None, False),
    ((ekos.ABORTED, [], []), ekos.ABORTED, True)])
def test_a_run_ekos_ended_itself_is_not_asked_to_say_so_twice(monkeypatch, tmp_path, after, asked, home):
    """22:06 and 00:48, 31 December 2026: it had said "aborted", and the place was called unknown."""
    fake_run(monkeypatch, tmp_path, back=True)
    endings, went = iter([(ekos.ABORTED, [(-1.0, 9893)], ["Autofocus failed"]), after]), []
    monkeypatch.setattr(ekos, "follow", lambda *a, **k: next(endings))
    monkeypatch.setattr(ekos, "prop", lambda name: asked)
    monkeypatch.setattr(ekos, "indi_go", lambda place: went.append(place) or True)
    assert ekos.focus(say=lambda s: None)["returned"] is home and went == ([19950] if home else [])


def test_a_star_not_measured_is_no_focus(monkeypatch, tmp_path):
    monkeypatch.setattr(ekos, "here", lambda: tmp_path)
    monkeypatch.setattr(ekos, "start", lambda: None)
    monkeypatch.setattr(ekos, "indi_count", lambda: 14371)
    monkeypatch.setattr(ekos, "follow", lambda *a, **k: (ekos.COMPLETE, [(-1.0, 14371)], []))
    monkeypatch.setattr(ekos, "history", lambda r: (_ for _ in ()).throw(AssertionError("kept unmeasured")))
    result = ekos.focus(say=lambda s: None)
    assert result["hfr"] is None and not result["verified"]


def test_the_final_hfr_is_only_one_measured_where_it_ended(monkeypatch, tmp_path):
    monkeypatch.setattr(ekos, "here", lambda: tmp_path)
    monkeypatch.setattr(ekos, "start", lambda: None)
    monkeypatch.setattr(ekos, "indi_count", lambda: 14371)
    monkeypatch.setattr(ekos, "follow", lambda *a, **k: (ekos.COMPLETE, [(2.41, 14347)], []))
    monkeypatch.setattr(ekos, "history", lambda r: (_ for _ in ()).throw(AssertionError("kept unmeasured")))
    assert ekos.focus(say=lambda s: None)["hfr"] is None


def handover(monkeypatch, tmp_path, run, released=True, driver="indi_altair_ccd", settled=0.0, listed=None):
    """with_camera with the keeper, the FIFO and INDI stood in for; what was done, in order."""
    import altair
    import indicam
    import keeper
    monkeypatch.setattr(altair, "fault_latched", lambda: None)     # never this rig's own kept fault
    done, holding = [], {"keeper": True}
    monkeypatch.setattr(keeper, "running", lambda: holding["keeper"])

    def let_go(say=print, release=False, wait=900, over=True):
        done.append("released cold" if release else "warmed")
        holding["keeper"] = not released
        return released
    monkeypatch.setattr(keeper, "stop", let_go)
    monkeypatch.setattr(keeper, "hold_here", lambda say=print: settled)
    monkeypatch.setattr(keeper, "ask", lambda *a, **k: None)
    monkeypatch.setattr(ekos, "running", lambda: False)
    monkeypatch.setattr(ekos, "driver_name", lambda: driver)
    monkeypatch.setattr(indicam, "listed", listed or (lambda: done.append("driver seen")))
    monkeypatch.setattr(indicam, "take_cold", lambda target, held: done.append(f"taken at {target:g}"))
    monkeypatch.setattr(ekos, "camera_driver", lambda action: done.append(f"driver {action}"))
    monkeypatch.setattr(indicam, "uncooled", lambda: done.append("cooler off"))
    monkeypatch.setattr(ekos, "stop", lambda: done.append("kstars stopped"))
    monkeypatch.setattr(ekos.time, "sleep", lambda s: None)

    def again(*a, **k):
        done.append("keeper started")
        holding["keeper"] = True
    monkeypatch.setattr(ekos.subprocess, "run", again)
    return ekos.with_camera(say=lambda s: None, run=run), done


def test_the_camera_goes_over_and_comes_back(monkeypatch, tmp_path):
    result, done = handover(monkeypatch, tmp_path, run=lambda say: {"verified": True, "hfr": 2.1, "end": 14371})
    assert done == ["warmed", "driver start", "cooler off", "kstars stopped", "driver stop", "keeper started"]
    assert result["verified"] and result["camera_back"]


def test_with_the_newer_driver_it_goes_over_cold_and_is_never_warmed(monkeypatch, tmp_path):
    result, done = handover(monkeypatch, tmp_path, run=lambda say: {"verified": True}, driver=str(ekos.NEWER))
    assert done == ["driver start", "driver seen", "released cold", "taken at 0", "kstars stopped", "driver stop",
                    "keeper started"]
    assert result["verified"] and result["camera_back"]


def test_the_watch_over_a_cold_camera_holds_nothing_up_and_its_fault_still_counts(monkeypatch):
    import indicam
    let_it_end = ekos.threading.Event()

    def take(target, held):
        held()
        assert let_it_end.wait(5)
        raise RuntimeError("the sensor left its target")
    monkeypatch.setattr(indicam, "take_cold", take)
    watched = ekos.take_cold(0)         # back while the watch goes on
    let_it_end.set()
    with pytest.raises(RuntimeError, match="left its target"):
        watched()


def test_a_newer_driver_that_does_not_come_up_leaves_the_camera_with_the_keeper(monkeypatch, tmp_path):
    import interface

    def absent():
        raise interface.Refusal("CAMERA_NOT_CONNECTED", "INDI's camera driver did not come up")
    result, done = handover(monkeypatch, tmp_path, run=lambda say: {"verified": True}, driver=str(ekos.NEWER), listed=absent)
    assert done == ["driver start", "driver stop"] and "did not come up" in result["why"] and not result["verified"]
    result, done = handover(monkeypatch, tmp_path, run=lambda say: {"verified": True}, driver=str(ekos.NEWER), settled=None)
    assert done == [] and "never settled" in result["why"]


def test_a_focus_that_breaks_still_gives_the_camera_back_unverified(monkeypatch, tmp_path):
    def broken(say):
        raise RuntimeError("Ekos did not bring the camera online")
    result, done = handover(monkeypatch, tmp_path, run=broken)
    assert not result["verified"] and result["camera_back"] and done[-2:] == ["driver stop", "keeper started"]


def test_an_open_kstars_is_found_before_the_camera_changes_hands(monkeypatch, tmp_path):
    import altair
    import keeper
    monkeypatch.setattr(altair, "fault_latched", lambda: None)
    monkeypatch.setattr(keeper, "running", lambda: True)
    monkeypatch.setattr(keeper, "session_id", lambda: None)
    monkeypatch.setattr(ekos, "running", lambda: True)
    monkeypatch.setattr(ekos, "here", lambda: tmp_path)
    monkeypatch.setattr(keeper, "stop", lambda **k: pytest.fail("the camera was let go"))
    result = ekos.with_camera(say=lambda s: None, run=lambda say: {"verified": True})
    assert not result["verified"] and "left alone" in result["why"]


def test_the_driver_is_stopped_even_where_kstars_will_not_close(monkeypatch, tmp_path):
    def run(say):
        def stubborn():
            raise SystemExit("KStars is open")
        monkeypatch.setattr(ekos, "stop", stubborn)
        return {"verified": True}
    result, done = handover(monkeypatch, tmp_path, run=run, driver=str(ekos.NEWER))
    assert done[-2:] == ["driver stop", "keeper started"] and result["camera_back"]


def test_a_camera_still_cooling_is_held_where_it_is_for_the_hand_over(monkeypatch):
    """26 December 2026: a clear gap waited minutes for 0 °C."""
    import keeper
    state = {"ready": False, "level_c": 4.0, "target_c": 0.0, "tec_power": (0.6, 0.1)}
    wanted = []

    def ask(request, quiet=False):
        if request[0] == "want":
            wanted.append(request[3])
            state.update(ready=True, target_c=request[3]["tec_target"])
        return dict(state)
    monkeypatch.setattr(keeper, "ask", ask)
    hold = lambda sleep=lambda s: None: keeper.hold_here(say=lambda s: None, sleep=sleep)  # noqa: E731
    assert hold() == 4.0 and wanted == [{"tec_target": 4.0}]
    assert hold() == 4.0 and len(wanted) == 1               # there already: nothing asked
    state.update(ready=False, tec_power=(0.0, 0.0))         # not cooling yet: waited for, as before
    assert hold(lambda s: state.update(ready=True)) == 4.0 and len(wanted) == 1


def test_nothing_is_taken_when_the_keeper_keeps_the_camera(monkeypatch, tmp_path):
    result, done = handover(monkeypatch, tmp_path, run=lambda say: {"verified": True}, released=False)
    assert done == ["warmed"] and not result["verified"]


@pytest.mark.parametrize("how, kept", [("starts not", "L"), ("returned", "L"), ("lost", None), ("breaks after", None),
                                       ("killed", None)])
def test_the_filter_reference_survives_only_a_focuser_put_back(monkeypatch, tmp_path, how, kept):
    """Through the handover, where a break inside the run leaves no "state"."""
    import filters
    import focus
    import focuser
    filters.set_focused("L")
    monkeypatch.setattr(ekos, "here", lambda: tmp_path)
    monkeypatch.setattr(ekos, "start", lambda: None)
    counts = iter([19950, RuntimeError("INDI gone")] if how == "breaks after" else [19950, 19950])

    def count():
        n = next(counts)
        if isinstance(n, Exception):
            raise n
        return n
    monkeypatch.setattr(ekos, "indi_count", count)
    monkeypatch.setattr(ekos, "indi_state", lambda: "Ok")
    monkeypatch.setattr(ekos, "indi_go", lambda place: how == "returned")
    monkeypatch.setattr(focuser, "forget_position", lambda: None)
    endings = iter([(ekos.COMPLETE if how == "breaks after" else ekos.FAILED, [], []), (ekos.ABORTED, [], [])])

    def follow(*a, **k):
        if how == "killed":
            raise SystemExit(143)
        return next(endings)
    monkeypatch.setattr(ekos, "follow", follow)
    if how == "starts not":
        monkeypatch.setattr(ekos, "start", lambda: (_ for _ in ()).throw(RuntimeError("no KStars")))
    try:
        focus.keep_filter_focus(handover(monkeypatch, tmp_path, run=ekos.focus)[0])
    except SystemExit:
        assert how == "killed"
    now = filters.load()["focused_for"]
    assert now["filter"] == kept and bool(now.get("unknown")) == (kept is None)


def test_kstars_is_told_never_to_load_a_drivers_saved_settings(tmp_path):
    """20 December 2026: the saved settings it loaded stopped the cooler at -5 °C."""
    rc = tmp_path / "kstarsrc"
    rc.write_text("[Align]\na=1\n\n[Ekos]\nprofile=TY focus\nloadConfigOnConnection=true\n\n[indi]\nb=2\n")
    ekos.keep_drivers(rc)
    ekos.keep_drivers(rc)
    said = rc.read_text()
    inside = said.split("[Ekos]")[1].split("[indi]")[0].split("\n")
    assert inside.count("neverLoadConfig=true") == 1 and "loadConfigOnConnection=true" not in inside
    assert "profile=TY focus" in inside and "[Align]\na=1" in said and "[indi]\nb=2" in said
    ekos.keep_drivers(tmp_path / "new" / "kstarsrc")
    assert "[Ekos]\nneverLoadConfig=true" in (tmp_path / "new" / "kstarsrc").read_text()


def recorded(monkeypatch, tmp_path, bus_is_ours=True):
    """A program standing in for our KStars, recorded as start() does; what is asked of the bus."""
    import subprocess
    asked, program = [], subprocess.Popen(["sleep", "60"], start_new_session=True)
    time.sleep(0.3)
    monkeypatch.setattr(ekos, "here", lambda: tmp_path)
    monkeypatch.setattr(ekos, "answers", lambda known: bus_is_ours)
    monkeypatch.setattr(ekos, "running", lambda: False)
    monkeypatch.setattr(ekos, "call", lambda path, method, *a, **k: asked.append((method, *a)) or "(<0>,)")
    ekos.keep_ours(program.pid)
    return asked, program


def test_ekos_is_stopped_then_kstars_asked_to_quit_then_ended(monkeypatch, tmp_path):
    asked, program = recorded(monkeypatch, tmp_path)
    known = ekos.ours()
    assert [pid for pid, _ in known] == [program.pid]
    monkeypatch.setattr(ekos.time, "monotonic", lambda clock=iter(range(0, 10**6, 6)): next(clock))   # no 10 s waits
    ekos.stop()
    assert [m[0].split(".")[-1] for m in asked] == ["stop", "Get", "activateAction"]
    assert program.wait(5) == -15 and not any(ekos.started(pid) == began for pid, began in known)
    assert not (tmp_path / "kstars.pid").exists()


def test_flatpaks_go_between_is_ours_though_no_child_of_what_was_started(monkeypatch, tmp_path):
    """29 December 2026, on the simulators: the KStars on the bus is known by xdg-dbus-proxy, whose parent had gone."""
    import subprocess
    monkeypatch.setattr(ekos, "here", lambda: tmp_path)
    program = subprocess.Popen(["sh", "-c", "(sleep 2 &) ; exec sleep 1"], start_new_session=True)
    time.sleep(0.3)
    ekos.keep_ours(program.pid)
    assert len(ekos.ours()) == 2
    program.wait()
    assert len(ekos.ours()) == 1        # what was started has gone, and what it left is still known


def test_a_kstars_on_the_bus_that_is_not_ours_is_not_asked_to_quit(monkeypatch, tmp_path):
    asked, program = recorded(monkeypatch, tmp_path, bus_is_ours=False)
    monkeypatch.setattr(ekos.time, "monotonic", lambda clock=iter(range(0, 10**6, 6)): next(clock))
    ekos.stop()
    assert asked == [] and program.wait(5) == -15


def test_a_number_used_again_an_older_file_and_another_start_of_the_computer_are_nobody_of_ours(monkeypatch, tmp_path):
    """The number in a file left behind may be anybody's by now, and the KStars that is open a person's own."""
    asked, program = recorded(monkeypatch, tmp_path)
    monkeypatch.setattr(ekos, "running", lambda: True)
    kept = json.loads((tmp_path / "kstars.pid").read_text())
    for left in (json.dumps({**kept, "ours": [[program.pid, "1"]]}), str(program.pid), json.dumps({**kept, "boot": "before"}), "", "{"):
        (tmp_path / "kstars.pid").write_text(left)
        assert ekos.ours() == []
        with pytest.raises(SystemExit, match="not started by this command"):
            ekos.stop(anyone=True)
        assert program.poll() is None and asked == []
    program.kill()
    program.wait()


def test_what_ekos_says_is_on_the_status_page_and_goes_when_it_ends(monkeypatch, tmp_path):
    monkeypatch.setattr(ekos.activity, "FILE", tmp_path / "activity.json")
    said = []
    with ekos.shown("Focusing with Ekos", said.append) as say:
        for line in ("HFR 2.48 at 10850", "HFR 3.09 at 10750", "[MyFocuserPro2] Capturing image..."):
            say(line)
        words = [e["words"] for e in ekos.activity.now()]
    assert words == ["Focusing with Ekos: Capturing image... · HFR so far: 2.48 at 10850, 3.09 at 10750"]
    assert said[-1] == "[MyFocuserPro2] Capturing image..."     # the log keeps the line as Ekos said it
    assert ekos.activity.now() == []


# --- the one way in -------------------------------------------------------

def test_what_gdbus_prints_is_read_as_what_it_means():
    for said, meant in (("(<2>,)", 2), ("(<(2,)>,)", 2), ("(true,)", True), ("(<@as []>,)", []), ("()", None), ("(uint32 7,)", 7),
                        ("""(<'[{"name":"it\\'s <b> true"}]'>,)""", '[{"name":"it\'s <b> true"}]'), ("(<['b', \"it's\"]>,)", ["b", "it's"])):
        assert ekos.value(said) == meant and type(ekos.value(said)) is type(meant)


def gdbus(monkeypatch, *answers):
    """Each command given to gdbus, answered in turn: text, or an error's."""
    import types
    monkeypatch.undo()
    asked, answers = [], iter(answers)

    def run(command, **k):
        asked.append(command)
        said = next(answers)
        bad = said.startswith("Error")
        return types.SimpleNamespace(returncode=int(bad), stdout="" if bad else said, stderr=said if bad else "")
    monkeypatch.setattr(ekos.subprocess, "run", run)
    return asked


def test_a_closed_kstars_is_never_started_by_asking_it_something(monkeypatch):
    """D-Bus starts the installed KStars for a call to its name, so none is ever sent there."""
    asked = gdbus(monkeypatch, "Error: GDBus.Error:org.freedesktop.DBus.Error.NameHasNoOwner: no such name")
    with pytest.raises(ekos.Absent):
        ekos.ask("Scheduler", "stop")
    assert len(asked) == 1 and asked[0][asked[0].index("-d") + 1] == "org.freedesktop.DBus"
    asked = gdbus(monkeypatch, "(':1.7',)", "(<(12,)>,)")
    assert ekos.get("Guide", "status") == 12 and asked[1][asked[1].index("-d") + 1] == ":1.7"


def test_a_kstars_without_the_call_says_so_and_silence_is_no_answer(monkeypatch):
    gdbus(monkeypatch, "(':1.7',)", "Error: GDBus.Error:org.freedesktop.DBus.Error.UnknownMethod: No such method 'x'")
    with pytest.raises(ekos.Unsupported, match="Focus.canAutoFocus"):
        ekos.ask("Focus", "canAutoFocus")

    def silent(command, timeout, **k):
        raise ekos.subprocess.TimeoutExpired(command, timeout)
    monkeypatch.setattr(ekos.subprocess, "run", silent)
    with pytest.raises(ekos.EkosError, match="no answer"):
        ekos.get("Capture", "status")


def test_kstars_closed_in_mid_focus_ends_the_wait_at_once(monkeypatch):
    monkeypatch.setattr(ekos.subprocess, "Popen", monitor([*LINES[:2], "The name :1.42 does not have an owner\n"], close=False))
    monkeypatch.setattr(ekos.time, "sleep", lambda s: None)
    state, points, lines = ekos.follow(lambda: None, 60, say=lambda s: None)
    assert state is None and lines[-1] == "KStars closed"


def test_an_equipment_profile_kstars_has_not_got_is_said(monkeypatch):
    asked = []
    monkeypatch.setattr(ekos, "call", lambda path, method, *a, **k: asked.append(method) or "(false,)")
    with pytest.raises(ekos.EkosError, match="no equipment profile 'TY focus'"):
        ekos.connect("TY focus")
    assert len(asked) == 1              # not started on whichever profile was chosen before


HOLDER = """
import sys
sys.path.insert(0, {scripts!r})
import cameralock
from pathlib import Path
lock = cameralock.CameraLock(Path({lock!r}), command="focus.py --auto", what="Ekos")
print("has it", flush=True)
sys.stdin.read()
"""


def test_one_command_has_ekos_and_only_a_person_stops_anothers(monkeypatch, tmp_path):
    import subprocess
    import sys
    from interface import Refusal
    (tmp_path / "kstars.pid").write_text("1")
    done = []
    monkeypatch.setattr(ekos, "_stop", lambda: done.append("stopped"))
    monkeypatch.setattr(ekos, "indi_count", lambda: 14000)
    monkeypatch.setattr(ekos, "running", lambda: True)
    monkeypatch.setattr(ekos, "focus_call", lambda *a: pytest.fail("another command's Ekos was taken for ours"))
    with subprocess.Popen([sys.executable, "-c", HOLDER.format(scripts=str(ekos.config.SRC), lock=str(tmp_path / "ekos.lock"))],
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True) as other:
        assert other.stdout.readline() == "has it\n"
        for refused in (ekos.start, ekos.stop):
            with pytest.raises(Refusal, match="Ekos is in use by process .*focus.py --auto"):
                refused()
        said = ekos.with_camera(say=lambda s: None, run=lambda say: pytest.fail("run"))
        assert not said["verified"] and "left alone" in said["why"] and not done
        ekos.stop(anyone=True)
        assert done == ["stopped"]
        other.stdin.close()
    ekos.stop()                         # that command over, however it ended: free
    assert done == ["stopped"] * 2


def test_only_ekos_py_speaks_to_kstars():
    """A second way in is how its answers came to be read four ways, and a closed KStars to be opened by a stop."""
    import re
    other = re.compile(r"""["'](?:gdbus|qdbus6?|dbus-send|busctl)["']|import dbus|KStars/Ekos/""")
    found = {p.name for p in ekos.config.SRC.rglob("*.py") if other.search(p.read_text(encoding="utf-8"))}
    # kstarswindow.py presses a pretend KStars's buttons, on the accessibility bus.
    assert found == {"ekos.py", "kstarswindow.py"}
