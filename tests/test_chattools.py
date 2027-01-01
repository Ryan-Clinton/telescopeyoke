"""What a chat may ask of the telescope (chattools.py): who, when, with what values, and that nothing it gives is a command."""
import json
import shutil
import time

import pytest

import chatlink
import chattools
import interface
import config
import mcp_server
import nightorder
import policy
import schedule
from test_nightorder import ask, chat, night  # noqa: F401  (fixtures)

VALUES = {"target": "M31", "run": "M31/20261231-015238", "star": "KIC 8462852", "programme": "m31-novae", "filter": "Ha", "task": "chat-x",
          "field": "m31-novae", "candidate": "C1", "night": "2026-12-30", "name": "chimney", "where": "scope", "room": "Kitchen", "value": 5,
          "section": "imaging", "key": "gain", "until": "23:00", "time": "23:00", "not_before": "23:00", "step": "M31"}


def values(name):
    """Every value the tool takes, filled in: once for each choice it offers."""
    _, _, takes, _, _, _ = chattools.TOOLS[name]
    base = {k: v["enum"][0] if "enum" in v else VALUES[k] if k in VALUES else True if v["type"] == "boolean" else v["minimum"]
            if "minimum" in v else "words" for k, v in takes.items()}
    return [base] + [dict(base, **{k: one}) for k, v in takes.items() for one in v.get("enum", [])[1:]]


def commands():
    return [(name, chattools.argv(name, chattools.checked(name, v))) for name, t in chattools.TOOLS.items() if t[5] != "here" for v in values(name)]


@pytest.fixture
def ran(chat, monkeypatch):  # noqa: F811
    """A permitted, armed chat, with every command caught instead of run."""
    chatlink.permit("abc", True)
    chat["ran"], chat["found"] = [], {"state": "stopped", "at_home": True}
    monkeypatch.setattr(schedule, "mount_state", lambda: chat["found"])
    monkeypatch.setattr(chattools, "answered", lambda its, wait=0, asking=False: chat["ran"].append(its) or {"said": "done"})
    monkeypatch.setattr(chattools, "begin", lambda name, its, kind="finite": chat["ran"].append(its) or {"task": name})
    monkeypatch.setattr(chattools, "schedule_running", lambda: False)
    monkeypatch.setattr(chattools, "NOT_PRETEND", set())
    return chat


def refusal(got):
    said = json.loads(got["result"]["content"][0]["text"])
    return None if said["ok"] else said["errors"][0]["code"]


def names(link="abc"):
    return {t["name"] for t in chatlink.answer({"id": 1, "method": "tools/list"}, "x", link)["result"]["tools"]}


def test_every_command_is_the_projects_own_and_reaches_no_further_than_its_level():
    for name, its in commands():
        level, how = chattools.TOOLS[name][0], chattools.TOOLS[name][5]
        assert policy.ty_script(its) or its[0] in policy.TY_READS or its[0] in policy.TY, (name, its)
        reach = policy.classify(["./ty", *its])
        if level == "read":
            assert reach == "read_only", (name, its, reach)
        if "dry" in how:
            assert policy.classify(["./ty", *its, "--dry-run"]) in ("read_only", "local_write"), (name, its)


def test_every_command_of_the_project_is_reached_or_has_its_reason():
    reached = {(policy.ty_script(its) or "agent.py") for _, its in commands()} | {
        policy.ty_script(c) for _, c in chattools.SERVICES.values()} | {"seccam.py", "config.py", "jobs.py", "keeper.py", "doctor.py"}
    excused = {f"{n}.py" for which in chattools.WHY_NOT.values() for n in which.split()}
    # Every script that can be run, not only those policy.py lists: picture.py, which makes the finished pictures, was in neither.
    runnable = {p.name for p in config.SRC.glob("*.py") if "__main__" in p.read_text(encoding="utf-8")}
    assert not sorted((set(policy.COMMANDS) | runnable) - reached - excused)
    assert not sorted(excused - {p.name for p in config.SRC.glob("*.py")})


def test_no_tool_takes_a_command_or_a_path():
    for name, (level, _, takes, needed, _, _) in chattools.TOOLS.items():
        assert level in chattools.LEVELS and set(needed) <= set(takes), name
        for key, shape in takes.items():
            assert shape.get("type") != "string" or "enum" in shape or "pattern" in shape, (name, key)
    assert not set(chattools.TOOLS) & (set(mcp_server.TOOLS) | set(mcp_server.NIGHT_TOOLS))


@pytest.mark.parametrize("tool, given", [
    ("go_to", {"target": "--solve"}), ("go_to", {"target": "M31; rm -rf ~"}), ("go_to", {"target": "M31\n"}), ("go_to", {}),
    ("stack_run", {"run": "M31/.."}), ("stack_run", {"run": "../M31"}), ("stack_run", {"run": "/etc"}),
    ("find_fault", {"what": "--cause"}), ("point_at", {"bearing": 10, "height": 5}), ("get_procedure", {"name": "../../AGENTS"}),
    ("change_schedule", {"change": "run"}), ("go_to", {"target": "M31", "force": True}), ("message_phone", {"message": "a\x00b"})])
def test_what_is_not_a_value_is_refused(ran, tool, given):
    assert refusal(ask(tool, **given)) == "INVALID_REQUEST" and not ran["ran"]


def test_a_chat_that_only_reads_gets_only_what_reads(ran):
    reads = {n for n, t in chattools.TOOLS.items() if t[0] == "read"}
    for link in ("another", None):
        assert names(link) == chatlink.READS | reads
        assert all("error" in ask(n, link) for n in set(chattools.TOOLS) - reads)
    assert not ran["ran"] and names() >= set(chattools.TOOLS)


def test_a_real_telescope_is_used_by_a_permitted_chat_once_it_is_armed(ran, monkeypatch):
    import moved
    monkeypatch.setattr(config, "DEMO", False)
    monkeypatch.setattr(moved, "doubt", lambda: None)
    assert "error" in ask("go_to", "another", target="M31") and "error" in ask("stop_mount", "another") and not ran["ran"]
    assert refusal(ask("go_to", target="M31")) is None and ran["ran"][-2:] == [["nightorder", "hold"], ["mount", "goto", "M31"]]
    ran["ran"].clear()
    monkeypatch.setattr(moved, "doubt", lambda: "since 01:00: it did not turn")
    assert refusal(ask("go_to", target="M31")) == "MOUNT_NOT_MOVING" and not ran["ran"]
    assert refusal(ask("stop_mount")) is None and refusal(ask("take_picture")) is None
    nightorder.disarm()
    monkeypatch.setattr(moved, "doubt", lambda: None)
    assert refusal(ask("go_to", target="M31")) == "NOT_ARMED"


def test_home_is_recorded_from_a_chat_only_where_it_can_be_true(ran, monkeypatch):
    import moved
    monkeypatch.setattr(config, "DEMO", False)
    monkeypatch.setattr(moved, "doubt", lambda: None)
    assert refusal(ask("record_home")) is None
    for found in (None, {"state": "tracking", "at_home": False}, {"state": "stopped", "at_home": False}):
        ran["found"] = found
        assert refusal(ask("record_home")) == "MOUNT_NOT_MOVING"
    ran["found"] = {"state": "stopped", "at_home": True}
    assert refusal(ask("record_home")) is None
    monkeypatch.setattr(moved, "doubt", lambda: "since 01:00: it did not turn")      # every limit is counted from it: somebody who can see the tube
    assert refusal(ask("record_home")) == "MOUNT_NOT_MOVING"
    nightorder.disarm()
    assert refusal(ask("record_home")) == "NOT_ARMED"


def test_a_chat_does_not_bring_back_an_arming_that_ended_when_it_was_put_away(ran, monkeypatch, tmp_path):
    import kitwatch
    monkeypatch.setattr(kitwatch, "KIT", tmp_path / "kit.json")
    nightorder.records.write(tmp_path / "kit.json", {"state": "in", "since": 1.0})
    monkeypatch.setattr(kitwatch, "status", lambda path=None: nightorder.records.read(tmp_path / "kit.json"))
    monkeypatch.setattr(kitwatch, "present", lambda: [])
    monkeypatch.setattr(kitwatch, "page", lambda out: None)
    monkeypatch.setattr(schedule, "unended", lambda: False)
    monkeypatch.setattr(schedule, "tidy", lambda **k: None)
    kitwatch.main(["--out"])
    assert refusal(ask("go_to", target="M31")) is None
    nightorder.records.write(nightorder.FOLDER / "left.json", {"at": 1.0})
    kitwatch.main(["--in"])
    assert nightorder.left()["closed"]
    kitwatch.main(["--out"])
    assert refusal(ask("go_to", target="M31")) == "NOT_ARMED"
    nightorder.arm("23:59" if time.localtime().tm_hour > 8 else "12:00")
    kitwatch.main(["--bagged"])
    kitwatch.main(["--out"])
    assert refusal(ask("go_to", target="M31")) == "NOT_ARMED"


def test_the_mounts_link_is_not_taken_away_from_a_telescope_left_tracking(ran, monkeypatch):
    import jobs
    stopped = []
    monkeypatch.setattr(chattools, "the_task", lambda a: "J1")
    monkeypatch.setattr(jobs, "look", lambda j: {"name": "eqmod"})
    monkeypatch.setattr(jobs, "stop", lambda j: stopped.append(j) or "stopped")
    nightorder.records.write(nightorder.FOLDER / "left.json", {"at": 1.0})
    assert refusal(ask("stop_task", task="eqmod")) == "INVALID_REQUEST" and not stopped
    nightorder.records.write(nightorder.FOLDER / "left.json", {"at": 1.0, "closed": True})
    assert refusal(ask("stop_task", task="eqmod")) is None and stopped


def test_a_schedule_made_at_the_computer_keeps_the_mount(ran, monkeypatch):
    monkeypatch.setattr(chattools, "schedule_running", lambda: True)
    monkeypatch.setattr(schedule, "runner", lambda: 7)
    monkeypatch.setattr(schedule, "load", lambda: {"steps": [], "paused": {"runner": 6}})       # a pause left by one that has gone
    assert refusal(ask("go_to", target="M31")) == refusal(ask("take_picture")) == "NIGHT_RUNNING" and not ran["ran"]
    assert refusal(ask("stop_mount")) is None
    monkeypatch.setattr(schedule, "load", lambda: {"steps": [], "paused": {"runner": 7}})
    assert refusal(ask("go_to", target="M31")) is None


@pytest.mark.parametrize("section, key", [("skycam", "clearing_cool"), ("site", "latitude"), ("solver", "program"), ("camera", "driver"), ("mount", "link"), ("mount", "max_slew"),
                                          ("focuser", "backend"), ("stream", "enabled"), ("webcam", "built_in"), ("indi", "port")])
def test_what_protects_or_runs_something_is_not_set_from_a_chat(ran, monkeypatch, section, key):
    monkeypatch.setattr(config, "save", lambda *_: pytest.fail("written"))
    assert refusal(ask("change_setting", section=section, key=key, value=5)) == "INVALID_REQUEST"
    assert (section, key) in [s[:2] for s in config.SETTINGS]


@pytest.mark.parametrize("section, key, now, loose, strict", [
    ("horizon", "min_altitude", 25, 20, 30), ("horizon", "margin", 3, None, 3), ("horizon", "use_survey", True, False, True), ("mount", "nudge_check", False, None, True)])
def test_a_protection_is_only_made_stricter_from_a_chat(ran, monkeypatch, section, key, now, loose, strict):
    wrote = []
    monkeypatch.setattr(config, "save", wrote.append)
    monkeypatch.setattr(config, "DEMO", False)
    monkeypatch.setattr(config, "section_of", lambda here, s: {key: now})
    assert refusal(ask("change_setting", section=section, key=key, value=loose)) == "INVALID_REQUEST" and not wrote
    assert refusal(ask("change_setting", section=section, key=key, value=strict)) is None and wrote


def test_a_chat_sets_up_a_camera_of_another_name(ran, monkeypatch, tmp_path):
    """31 December 2026: an Ekos owner's mono camera and corrector could not be set from the browser, and set-up stopped there."""
    monkeypatch.setattr(config, "FILE", tmp_path / "config.toml")
    monkeypatch.setattr(config, "DEMO", False)
    monkeypatch.setattr(chattools, "same_make", lambda: ["indi_altaircam_ccd"])
    config.save({("scope", "focal_length_mm"): 750})

    def put(section, key, value):
        return refusal(ask("change_setting", section=section, key=key, value=value))
    assert put("imaging", "camera", "mine") == "INVALID_REQUEST"            # it has no table yet
    for key, value in {"model": "183M", "mono": True, "cooled": True, "pixel_size_um": 2.4, "width": 5440, "height": 3648}.items():
        assert put("cameras.mine", key, value) is None
    for key, value in {"camera": "mine", "corrector": 0.9, "filterwheel": True}.items():
        assert put("trains.mine-cc", key, value) is None
    assert put("imaging", "camera", "mine") is None and put("camera", "driver", "indi_altaircam_ccd") is None
    now = config.load()
    assert config.camera_name(now) == "mine" and config.focal_length(now) == 675 and now["camera"]["mono"] and now["train"]["filterwheel"]
    assert now["camera"]["driver"] == "indi_altaircam_ccd"
    assert ("cameras.mine", "mono", True) in [(s["section"], s["key"], s["value"]) for s in chattools.settings({})["settings"]]
    # What runs or protects something, and names that could be anything else, are still not a chat's.
    assert {put("cameras.mine", "cooled", False), put("camera", "driver", "sh"), put("cameras.mine", "backend", "altair"), put("cameras.UP", "mono", True),
            put("cameras.a.b", "mono", True), put("trains.mine-cc", "corrector", 0)} == {"INVALID_REQUEST"}


def test_a_trial_indoors_allows_single_moves_and_no_more(ran, monkeypatch, tmp_path):
    import kitwatch
    monkeypatch.setattr(kitwatch, "status", lambda path=None: {"state": "in"})
    nightorder.arm(trial=True)
    for name in nightorder.TRIAL:
        assert refusal(ask(name, **values(name)[0])) is None, name
    for name in ("image_target", "set_up_night", "survey_skyline"):
        assert refusal(ask(name, **values(name)[0])) == "NOT_ARMED", name


def test_what_ends_moves_or_replaces_something_says_so():
    """Both directories read destructiveHint; OpenAI: that it can be undone is no reason to leave it out."""
    hints = {t["name"]: t["annotations"] for t in chattools.listing(True) + mcp_server.night_tool_list()}
    assert all(hints[n]["destructiveHint"] for n, t in chattools.TOOLS.items() if t[0] == "move")
    assert chattools.OVERWRITES <= set(chattools.TOOLS)
    for name in ("stop_task", "change_schedule", "stack_run", "finish_picture", "stop_mount", "change_night", "start_night", "pause_night", "stop_night", "park_now"):
        assert hints[name]["destructiveHint"] and not hints[name]["readOnlyHint"], name
    adds = {n for n, h in hints.items() if not h["readOnlyHint"] and not h["destructiveHint"]}
    assert adds >= {"prepare_night", "take_picture", "check_focus", "find_fault"}


def test_the_settings_a_chat_may_change_are_settings():
    ours = {s[:2] for s in config.SETTINGS}
    assert set(chattools.SETTABLE) <= {s for s, _ in ours}
    assert all((s, k) in ours for s, keys in chattools.SETTABLE.items() for k in keys or ())


def test_nothing_uses_the_kit_unarmed_and_stopping_always_may(ran):
    nightorder.disarm()
    for name, t in chattools.TOOLS.items():
        if t[0] in ("camera", "move"):
            given = {"service": "camera_cooling"} if name == "start_service" else values(name)[0]
            assert refusal(ask(name, **given)) == "NOT_ARMED", name
    assert not ran["ran"]
    assert refusal(ask("stop_mount")) is None and refusal(ask("warm_camera")) is None


def test_what_only_watches_needs_no_arming(ran, monkeypatch):
    """31 December 2026: a chat told the telescope was outside could not start its rain watch until somebody armed it."""
    nightorder.disarm()
    monkeypatch.setattr(chattools, "start_service", lambda a: a)
    for service in chattools.SERVICES:
        monkeypatch.setattr(chattools, "NOT_PRETEND", set())
        watch = service in chattools.WATCHES
        try:
            chattools.allowed("start_service", {"service": service})
            assert watch, service
        except interface.Refusal as why:
            assert why.code_name == "NOT_ARMED" and not watch, service


def test_arming_that_has_run_out(ran, monkeypatch):
    kept = nightorder.records.read(nightorder.ARMED)
    nightorder.records.write(nightorder.ARMED, dict(kept, until=kept["at"] + 0.001))
    assert refusal(ask("go_to", target="M31")) == "NOT_ARMED" and not ran["ran"]


def test_armed_indoors_is_for_the_camera_alone(ran):
    nightorder.disarm()
    ran["state"] = "in"
    nightorder.arm("23:59" if time.localtime().tm_hour > 8 else "12:00", indoors=True)
    assert refusal(ask("take_calibration_frames", kind="dark")) is None
    assert refusal(ask("go_to", target="M31")) == "NOT_ARMED"
    assert refusal(ask("start_night", plan="0" * 10)) == "NOT_ARMED"


def test_a_move_is_tried_dry_first_and_a_refusal_there_ends_it(ran, monkeypatch):
    ask("go_to", target="M31", centre=True)
    assert ran["ran"] == [["mount", "goto", "M31", "--solve", "--dry-run"], ["nightorder", "hold"], ["mount", "goto", "M31", "--solve"]]
    ran["ran"].clear()
    monkeypatch.setattr(chattools, "answered", lambda its, wait=0, asking=False: chattools.refuse("locked", "MOTION_LOCKED"))
    assert refusal(ask("go_to", target="M31")) == "MOTION_LOCKED" and not ran["ran"]


def test_true_home_is_set_by_the_command_the_mounts_link_takes(ran, monkeypatch):
    """1 January 2027: through EQMod mount.py truehome refuses, and a chat was given nothing else."""
    monkeypatch.setattr(config, "DEMO", False)
    for link, runs in (("indi", [["ekosmount", "home"]]), ("wifi", [["mount", "truehome", "--dry-run"], ["mount", "truehome"]])):
        monkeypatch.setattr(config, "hardware", lambda path=None, link=link: {"mount": {"link": link}})
        ran["ran"].clear()
        ask("go_to_true_home")
        assert [its for its in ran["ran"] if its != ["nightorder", "hold"]] == runs


def test_a_night_running_keeps_the_mount_and_a_paused_one_lends_it(ran, monkeypatch):
    night_ = {"paused": False}
    monkeypatch.setattr(nightorder, "state", lambda now=None: {"running": night_})
    assert refusal(ask("go_to", target="M31")) == refusal(ask("take_picture")) == "NIGHT_RUNNING"
    assert refusal(ask("tell_imaging_run", order="recentre")) == "NO_SESSION"           # no run to tell
    monkeypatch.setattr(chattools, "imaging", lambda: True)
    assert refusal(ask("tell_imaging_run", order="recentre")) is None and refusal(ask("stop_mount")) is None
    night_["paused"] = True
    assert refusal(ask("go_to", target="M31")) is None


def test_the_schedule_is_not_changed_unarmed_while_it_runs(ran, monkeypatch):
    nightorder.disarm()
    assert refusal(ask("change_schedule", change="next")) is None
    monkeypatch.setattr(chattools, "schedule_running", lambda: True)
    assert refusal(ask("change_schedule", change="next")) == "NOT_ARMED"


def test_asked_for_twice_it_is_started_once(tmp_path, monkeypatch):
    import threading

    import jobs
    there, started = {}, []
    monkeypatch.setattr(nightorder, "FOLDER", tmp_path)
    monkeypatch.setattr(jobs, "find", there.get)
    monkeypatch.setattr(jobs, "look", lambda job: {"phase": "running"})
    monkeypatch.setattr(nightorder, "away", lambda name, *its, kind, after=None: started.append(name) or there.update({name: "J1"}))
    got = []
    asking = [threading.Thread(target=lambda: got.append(chattools.begin("chat-x", ["focus", "--check"]))) for _ in range(4)]
    [t.start() for t in asking], [t.join() for t in asking]
    assert started == ["chat-x"] and sorted(g["already"] for g in got) == [False, True, True, True]


def test_a_picture_goes_as_one_a_chat_can_take(ran, tmp_path, monkeypatch):
    import numpy as np
    from PIL import Image
    (tmp_path / "web").mkdir()
    Image.fromarray(np.random.default_rng(1).integers(0, 255, (3000, 4000, 3), dtype="uint8")).save(tmp_path / "web" / "latest.jpg")
    monkeypatch.setattr(config, "DATA", tmp_path)
    got = ask("get_picture", which="newest_frame")["result"]["content"]
    assert got[1]["mimeType"] == "image/jpeg" and "_image" not in got[0]["text"]


def test_the_finished_picture_is_sirils_and_a_preview_is_called_one(ran, tmp_path, monkeypatch):
    from PIL import Image
    web = tmp_path / "web"
    web.mkdir()
    monkeypatch.setattr(config, "DATA", tmp_path)
    assert chattools.argv("finish_picture", {"target": "M81", "background": "1"})[:4] == ["picture", "M81", "--sky", "1"]
    Image.new("RGB", (40, 30)).save(web / "M81-final.jpg")
    assert "preview" in chattools.picture({"which": "finished", "target": "M81"})["what"]
    Image.new("RGB", (40, 30)).save(web / "M81-OSC.jpg")
    (web / "M81-OSC.json").write_text(json.dumps({"made_by": "picture.py"}))
    assert chattools.picture({"which": "finished", "target": "M81"})["file"] == "M81-OSC.jpg"
    with pytest.raises(interface.Refusal, match="combine_nights"):
        chattools.picture({"which": "combined", "target": "M81"})
    shutil.copy(web / "M81-OSC.jpg", web / "M81-mosaic-OSC.jpg")
    assert chattools.picture({"which": "combined", "target": "M81"})["file"] == "M81-mosaic-OSC.jpg"


def test_the_demos_frames_never_go_to_the_desktop(monkeypatch):
    monkeypatch.setattr(config, "hardware", lambda: {"pictures": {"host": "desktop"}})
    for demo in (True, False):
        monkeypatch.setattr(config, "DEMO", demo)
        assert ("--on" in chattools.argv("finish_picture", {"target": "M81"})) is not demo


def test_settings_are_checked_and_the_demos_are_not_written(ran, monkeypatch):
    monkeypatch.setattr(config, "save", lambda *_: pytest.fail("written"))
    assert refusal(ask("change_setting", section="imaging", key="gain", value=800)) is None
    assert refusal(ask("change_setting", section="telegram", key="token", value="x")) == "INVALID_REQUEST"
    assert "token" not in ask("get_settings")["result"]["content"][0]["text"].lower()


def test_a_task_that_is_not_a_chats_is_left_alone(ran, monkeypatch):
    import jobs
    monkeypatch.setattr(jobs, "find", lambda word: word)
    monkeypatch.setattr(jobs, "look", lambda job: {"name": "schedule"})
    monkeypatch.setattr(jobs, "stop", lambda job: pytest.fail("stopped"))
    assert refusal(ask("stop_task", task="schedule")) == "INVALID_REQUEST"


def test_a_night_of_more_than_pictures(ran):
    plan = nightorder.prepare({"targets": [{"target": "m31-novae", "minutes": 30, "kind": "patrol"}, {"target": "KIC 8462852", "minutes": 60, "kind": "star_watch"},
                                           {"target": "M33", "minutes": 40}, {"target": "nowhere", "minutes": 9, "kind": "patrol"},
                                           {"target": "AE UMa", "minutes": 9, "kind": "star_watch"}]})
    assert [r["target"] for r in plan["refused"]] == ["nowhere", "AE UMa"]
    assert [s["command"][1:3] for s in nightorder.steps(plan)] == [["patrol", "m31-novae"], ["starwatch", "tabby"], ["shoot", "M33"]]


@pytest.mark.parametrize("name", ["tabby", "Tabby's Star", "KIC8462852", "Boyajian's star"])
def test_a_watched_star_by_any_of_its_names(name):
    from planning import targets
    assert nightorder.watched_star(name) == "tabby" and targets.find_target(name)["id"] == "KIC 8462852"


def test_the_procedures_are_there():
    for name in chattools.PROCEDURES:
        assert len(chattools.procedure({"name": name})["procedure"]) > 500
    assert "get_procedure" in chatlink.HANDS


def test_a_picture_given_its_own_gain_and_frames(night):  # noqa: F811
    want = {"target": "IC 405", "minutes": 60, "gain": 800, "exposure": 120, "good_frames": 30}
    plan = nightorder.prepare({"targets": [want, dict(want, gain="800"), dict(want, target="m31-novae", kind="patrol")]})
    assert len(plan["refused"]) == 2
    assert nightorder.steps(plan)[0]["command"][3:] == ["--minutes", "60", "--gain", "800", "--accepted", "30", "--exposure", "120"]


def test_a_picture_that_waits_for_a_gap_in_the_cloud(night):  # noqa: F811
    want = {"target": "M51", "minutes": 60, "through_cloud": True}
    plan = nightorder.prepare({"targets": [want, dict(want, good_frames=30), dict(want, through_cloud="yes"),
                                           dict(want, target="m31-novae", kind="patrol")]})
    assert len(plan["refused"]) == 2
    words = [s["command"] for s in nightorder.steps(plan)]
    assert "--through-cloud" in words[0] and "--through-cloud" not in words[1]


def test_a_second_request_for_something_else_is_not_given_the_first_ones_task(monkeypatch, tmp_path):
    import jobs
    folder = tmp_path / "20261231-055800-chat-report-candidate-0d5c0a"
    folder.mkdir()
    (folder / "argv.json").write_text(json.dumps({"argv": ["/x/ty", "report", "A-001"], "action": None}))
    monkeypatch.setattr(jobs, "find", lambda name: folder.name)
    monkeypatch.setattr(jobs, "folder", lambda job: tmp_path / job)
    monkeypatch.setattr(jobs, "look", lambda job: {"phase": "running"})
    assert chattools.begin("chat-report-candidate", ["report", "A-001"])["already"]
    with pytest.raises(interface.Refusal, match="A-001"):
        chattools.begin("chat-report-candidate", ["report", "A-002"])


def test_work_on_pictures_waits_its_turn(monkeypatch):
    import jobs
    rows = [{"id": "1", "name": "chat-stack-run", "phase": "running", "queued": 1}, {"id": "2", "name": "chat-find-variables", "phase": "queued", "queued": 2},
            {"id": "3", "name": "chat-search-run", "phase": "done", "queued": 3}, {"id": "4", "name": "chat-go-to", "phase": "running", "queued": 4}]
    monkeypatch.setattr(jobs, "look_all", lambda now=None: rows)
    assert chattools.in_front("chat-finish-picture") == "2"         # behind the last in the queue, not beside it
    assert chattools.in_front("chat-park-now") is None and chattools.in_front("chat-go-to") is None
    assert chattools.HEAVY <= {f"chat-{name.replace('_', '-')}" for name in chattools.TOOLS}


def test_a_task_asked_about_before_its_record_is_there_is_waited_for(tmp_path, monkeypatch):
    import jobs
    seen = iter([None, None, "20261231-174817-chat-x-b251ec"])
    monkeypatch.setattr(jobs, "find", lambda word: next(seen))
    monkeypatch.setattr(jobs, "folder", lambda word: tmp_path)
    monkeypatch.setattr(chattools.time, "sleep", lambda s: None)
    assert chattools.the_task({"task": "20261231-174817-chat-x-b251ec"}).endswith("b251ec")


def test_a_chats_pictures_are_guided_where_there_is_a_guider(monkeypatch):
    import readiness
    monkeypatch.setattr(chattools.config, "DEMO", False)
    monkeypatch.setattr(readiness, "check_guider", lambda: {"state": "ok"})
    assert "--guide" in chattools.shoot({"target": "M51", "frames": 5})
    assert "--guide" not in chattools.shoot({"target": "M51", "frames": 5, "guide": False})
    monkeypatch.setattr(readiness, "check_guider", lambda: {"state": "NOT"})
    assert "--guide" not in chattools.shoot({"target": "M51", "frames": 5})
