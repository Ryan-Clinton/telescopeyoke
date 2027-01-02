"""The public connector, for the directories: which tools it has, who may use the ones that act, and what an answer leaves out."""
import json
import urllib.parse

import pytest

import chatlink
import chattools
import config
import mcp_server
import publicview
import relay
from test_chatlink import Offering, away, log, site, text  # noqa: F401  (fixtures among them)

DOOR = "telescope"


def at_the_door(tool, method="tools/call", asked=None, /, **arguments):
    return chatlink.answer({"id": 1, "method": method, "params": {"name": tool, "arguments": arguments}}, "a chat", "link", DOOR, asked)


def refused(got):
    return got["result"]["isError"]


# At the relay

def test_it_says_its_own_tools_and_no_others(site):  # noqa: F811
    with Offering(site, "one") as rig:
        token = site.tokens(rig.key, door=DOOR)[1]["access_token"]
        rig.permitted = (site.store.links(rig.id)[0]["id"],)
        tools = {t["name"]: t for t in site.mcp(token, "tools/list", door=DOOR)[1]["result"]["tools"]}
        assert set(tools) == set(relay.PUBLIC) | set(relay.acting()) and all(t["title"] for t in tools.values())
        assert all(tools[name]["annotations"]["readOnlyHint"] for name in relay.PUBLIC) and not tools["go_to"]["annotations"]["readOnlyHint"]
        for name in ("get_procedure", "get_agent_context", "message_phone", None, ["get_status"]):
            assert "error" in site.mcp(token, params={"name": name}, door=DOOR)[1]
        assert "error" in site.mcp(token, "resources/read", {"uri": "telescope://status"}, door=DOOR)[1]
        assert not rig.got                                                  # none of that reached the telescope
        site.mcp(token, params={"name": "get_status", "arguments": {}, "_meta": {"x": "y"}}, door=DOOR)
        assert rig.got[0]["door"] == DOOR and rig.got[0]["message"]["params"] == {"name": "get_status", "arguments": {}}
        site.mcp(token, params={"name": "park_now"}, door=DOOR)
        assert rig.got[1]["link"] == rig.permitted[0]                       # which chat asks: whether it may is the telescope's to say
    away(site, rig)
    assert len(site.mcp(token, "tools/list", door=DOOR)[1]["result"]["tools"]) == len(tools)


def test_a_chat_that_asked_only_to_read_is_never_passed_on_to_act(site):  # noqa: F811
    with Offering(site, "one") as rig:
        client = site.client()
        ask = {**site.request(client, resource=f"{site.origin}/{DOOR}", scope=relay.READ), "action": "allow"}
        assert "It can only read" in site.ask("GET", "/oauth/authorize?" + urllib.parse.urlencode(ask))[1]
        back = site.ask("POST", "/oauth/authorize", {**ask, "pair": site.pair(rig.key)})[2]["Location"]
        code = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(back).query))["code"]
        got = site.ask("POST", "/oauth/token", site.exchange(client, code))[1]
        assert got["scope"] == relay.READ and site.refresh(client, got["refresh_token"])[1]["scope"] == relay.READ
        status, _, headers = site.mcp(got["access_token"], params={"name": "go_to", "arguments": {"target": "M31"}}, door=DOOR)
        assert status == 403 and "insufficient_scope" in headers["WWW-Authenticate"] and relay.CONTROL in headers["WWW-Authenticate"]
        assert not rig.got and site.mcp(got["access_token"], params={"name": "get_status"}, door=DOOR)[0] == 200
        assert relay.CONTROL in site.tokens(rig.key, door=DOOR)[1]["scope"].split()
        assert site.tokens(rig.key)[1]["scope"] == relay.READ               # the private door's is as it was


def test_the_sign_in_page_says_it_may_be_operated(site):  # noqa: F811
    page = site.ask("GET", "/oauth/authorize?" + urllib.parse.urlencode(site.request(site.client(), resource=f"{site.origin}/{DOOR}")))[1]
    assert "asks to operate it" in page and "chatlink permit" in page and "armed" in page


# At the telescope

def test_only_a_chat_permitted_there_may_act(monkeypatch, log, tmp_path):  # noqa: F811
    """On a real telescope as on a pretend one."""
    monkeypatch.setattr(chatlink, "PERMITTED", tmp_path / "permitted.json")
    monkeypatch.setattr(chatlink, "settings", lambda: None)
    monkeypatch.setattr(config, "DEMO", False)
    ran = []
    for module, name in ((chattools, "call"), (mcp_server, "call_night_tool")):
        monkeypatch.setattr(module, name, lambda tool, given, by: ran.append(tool) or {"content": [{"text": '{"ok": true, "data": {"task": "J1"}}'}]})
    for name in publicview.ACTS:
        got = at_the_door(name)
        assert refused(got) and "./ty chatlink permit link" in text(got), name
    assert not ran
    chatlink.permit("link", True)
    assert json.loads(text(at_the_door("go_to", target="M31"))) == {"task": "J1"} and "J1" in text(at_the_door("start_night", plan="x"))
    for name in (*publicview.NOT_OFFERED, "get_agent_context", None):
        assert "error" in at_the_door(name), name
    assert "error" in at_the_door(None, "tools/list") and "error" in at_the_door(None, "resources/read")
    assert refused(at_the_door("start_service", service="live_stream"))
    assert ran == ["go_to", "start_night"]
    chatlink.permit("link", False)
    assert refused(at_the_door("park_now")) and len(ran) == 2


def test_every_tool_is_there_or_has_its_reason():
    ours = set(chattools.TOOLS) | set(mcp_server.NIGHT_TOOLS)
    assert ours - set(relay.PUBLIC) == set(publicview.ACTS) | set(publicview.NOT_OFFERED)
    assert not set(publicview.ACTS) & (set(relay.PUBLIC) | set(publicview.NOT_OFFERED))
    assert relay.acting() == publicview.listing(), "./ty chattools --public writes it again"


def test_a_tool_that_moves_the_telescope_or_needs_it_armed_says_so():
    for name, its in relay.acting().items():
        level = chattools.TOOLS[name][0] if name in chattools.TOOLS else None
        assert level != "move" or "Moves the telescope; needs it armed." in its["description"], name
        assert level != "camera" or "armed" in its["description"] or name == "start_service", name


def test_what_a_permitted_chat_is_told_leaves_out_the_place(monkeypatch, log):  # noqa: F811
    here = {"site": {"name": "Nowhere Town", "latitude": 54.9512, "longitude": -6.6043}}
    monkeypatch.setattr(publicview.config, "load", lambda: here)
    monkeypatch.setattr(publicview.config, "example", lambda: here)
    monkeypatch.setattr(chatlink, "runs_a_night", lambda link: True)
    said = {"ok": True, "data": {"lines": ["Nowhere Town at 54.95, -6.6043; focus 6.61, seen 54.9"], "at": 54.951, "fwhm": 2.45}}
    monkeypatch.setattr(chattools, "call", lambda *_: {"content": [{"text": json.dumps(said)}]})
    got = json.loads(text(at_the_door("get_readiness")))
    assert "Nowhere" not in str(got) and "6.6043" not in str(got) and "54.95" not in str(got)
    assert "focus 6.61, seen" in got["lines"][0] and got["fwhm"] == 2.45
    said.update(ok=False, errors=[{"message": "Not started: x. Someone arms it: ./ty nightorder arm.", "advice": "Arm it: ./ty nightorder arm."}])
    assert text(at_the_door("go_to", target="M31")) == "Not started: x. Someone arms it: ./ty nightorder arm."


def test_an_error_of_nothing_is_not_taken_for_a_place_near_greenwich():
    said = ["(Each line is printed as it happens: read this command's output whole.)", "off by +0.0', 0.00", "at -0.0021"]
    assert publicview.unplaced(said, [51.4779, -0.0021]) == ["off by +0.0', 0.00", "at (place)"]


def test_a_chat_reads_the_telescopes_work_and_not_the_rest_of_the_computers(monkeypatch, log):  # noqa: F811
    import jobs
    monkeypatch.setattr(chatlink, "runs_a_night", lambda link: True)
    rows = [{"id": i, "name": n, "parent": p, "phase": "running", "log": "/none"} for i, n, p in (
        ("1", "chat-go-to", None), ("2", "schedule", None), ("3", "shoot-M31", "2"), ("4", "focus", "3"), ("5", "backup-daily", None), ("6", "tax-return", "5"), ("7", "rainwatch", None))]
    monkeypatch.setattr(jobs, "look_all", lambda now=None: rows)
    monkeypatch.setattr(jobs, "look", lambda i, now=None: next(r for r in rows if r["id"] == i))
    monkeypatch.setattr(jobs, "find", lambda name: next((r["id"] for r in rows if name in (r["id"], r["name"])), None))
    assert [t["task"] for t in json.loads(text(at_the_door("get_tasks")))["tasks"]] == ["1", "2", "3", "4", "7"]
    assert not refused(at_the_door("get_task", task="shoot-M31"))
    for other in ("backup-daily", "6", "nothing"):
        assert refused(at_the_door("get_task", task=other)) and "get_tasks lists them" in text(at_the_door("get_task", task=other))


def test_how_the_setup_goes_is_told_without_what_is_near_the_telescope(monkeypatch, log):  # noqa: F811
    monkeypatch.setattr(chatlink, "runs_a_night", lambda link: True)
    monkeypatch.setattr(chattools, "answered", lambda *_, **__: {"done": 1, "of": 2, "steps": [{"step": "site", "done": True, "detail": "set", "now": True}],
                                                                "services": [{"detail": "Some City Airport 42 km W"}], "found": {"usb": ["x"]}})
    assert json.loads(text(at_the_door("get_setup_progress"))) == {"done": 1, "of": 2, "steps": [{"step": "site", "done": True, "detail": "set"}]}


def test_a_permitted_chat_is_told_the_equipment_kstars_has_and_not_where(monkeypatch, log):  # noqa: F811
    monkeypatch.setattr(chatlink, "runs_a_night", lambda link: True)
    train = {"name": "Primary", "telescope": "Sky-Watcher 150P", "sample": False, "aperture_mm": 150, "focal_length_mm": 750, "reducer": .9, "camera": "Altair 183M",
             "filterwheel": "SX CCD", "gain": 800, "filters": [{"name": "Ha", "focus_offset": 3, "exposure_s": 60}]}
    found = {"usb": ["x"], "programs": [{"program": "KStars/Ekos", "which": "KDE's Flatpak", "place": {"name": "SECRET"}, "skylines": [{"name": "SECRET wall"}],
                                         "profiles": [{"profile": "Back garden", "in_use": True, "guiding": "PHD2", "elsewhere": "SECRET.local", "trains": [train]}]}]}
    sample = {"name": "Guide", "telescope": "Sample Guide 300@F/6.0", "sample": True, "aperture_mm": None, "focal_length_mm": None, "camera": "GPCAM"}
    found["programs"][0]["profiles"][0]["trains"].append(sample)
    monkeypatch.setattr(chattools, "answered", lambda *_, **__: {"done": 1, "of": 2, "steps": [], "found": found, "kept_elsewhere": ["SECRET"]})
    said = text(at_the_door("get_setup_progress"))
    assert "SECRET" not in said
    assert json.loads(said)["kept_elsewhere"] == [{"program": "KStars/Ekos", "which": "KDE's Flatpak", "profile": "Back garden", "in_use": True, "guiding": "PHD2", "light_paths": [
        {"name": "Primary", "telescope": "Sky-Watcher 150P", "aperture_mm": 150, "focal_length_mm": 750, "reducer": .9, "camera": "Altair 183M", "filterwheel": "SX CCD", "filters": ["Ha"]},
        {"name": "Guide", "telescope": "not set: it holds KStars's own sample, which is nobody's", "camera": "GPCAM"}]}]


@pytest.mark.parametrize("said, sent", [
    ("free on /mnt/storage/x: 338 GB", "free on (folder): 338 GB"), ("opened /dev/serial/by-id/usb-FTDI_AB12-if00-port0", "opened (folder)"),
    ("mail a.person@example.org now", "mail (address) now"), ("api_key=abcd1234efgh", "api_key (hidden)"), ("Authorization: Bearer abc123def456", "Authorization: Bearer (hidden)"),
    ("the key to a good focus is patience", "the key to a good focus is patience"), ("M31/20261231-015238, 12/14 kept", "M31/20261231-015238, 12/14 kept")])
def test_what_no_answer_should_ever_hold(said, sent):
    assert publicview.clean(said) == sent


def test_a_trace_cut_short_by_the_lines_asked_for_is_still_left_out(monkeypatch):
    import chattools
    import jobs
    lines = ["began", "Traceback (most recent call last):", '  File "/x/a.py", line 9, in b', "    get()", "    ^^^^^", "HTTPError: 500"]
    monkeypatch.setattr(jobs, "look_all", lambda: [{"id": "t"}])
    monkeypatch.setattr(jobs, "find", lambda task: "t")
    monkeypatch.setattr(publicview, "ours", lambda *a: True)
    monkeypatch.setattr(chattools, "task", lambda a: {"lines": lines[-a["lines"]:]})
    assert publicview._task({"task": "t", "lines": 3})["lines"] == ["began", "HTTPError: 500"]
    assert publicview._task({"task": "t", "lines": 1})["lines"] == ["HTTPError: 500"]


def test_a_task_that_failed_says_what_and_not_where_in_the_program():
    trace = ["Traceback (most recent call last):", '  File "/x/phd2.py", line 9, in start', "    run()", "    ~~~^^", "FileNotFoundError: no phd2", "ended"]
    assert publicview.without_trace(["began", *trace]) == ["began", "FileNotFoundError: no phd2", "ended"]
    assert publicview.without_trace(trace[1:]) == ["FileNotFoundError: no phd2", "ended"]         # its first lines not asked for
    assert publicview.without_trace(["  1/4 done", "", "all done"]) == ["  1/4 done", "", "all done"]


def test_an_answer_does_not_direct_the_chat():
    said = "STARS VISIBLE: frame saved.\nGaps can be small. In live observation (past the setup) start the next step now: do not wait for the person to say.\nDone at 23:10."
    assert publicview.unplaced(said, (1.0, 2.0)) == "STARS VISIBLE: frame saved.\nGaps can be small. \nDone at 23:10." .replace("small. ", "small.")
    assert publicview.unplaced("It asked at 22.51 h. The person was there.", (1.0, 2.0)) == "It asked at 22.51 h. The person was there."


@pytest.mark.parametrize("said, sent", [
    ("clock: not set tonight: ./ty mount settime", "clock: not set tonight"), ("Set it only after looking: `./ty mount status`.", "Set it only after looking."),
    ("none running: ./ty kitwatch --out, then the rain watch (schedule.py's guard starts one)", "none running (schedule.py's guard starts one)"),
    ("take them by day (./ty calibrate dark)", "take them by day"), ("polar-align and run ./ty mount findhome.", "polar-align.")])
def test_a_command_left_out_leaves_a_whole_sentence(said, sent):
    assert publicview.clean(said) == sent


def test_an_answer_has_no_network_address():
    assert publicview.clean([{"version": "4.10.0.84"}, {"version": "at 192.168.1.50"}]) == [{"version": "4.10.0.84"}, {"version": "at (address)"}]
    assert publicview.clean("not at 192.168.1.50 nor ec:71:db:aa:bb:cc, at 12:30:05, v7.2.0") == "not at (address) nor (address), at 12:30:05, v7.2.0"


def test_the_settings_it_may_not_change_are_not_sent(monkeypatch, log):  # noqa: F811
    monkeypatch.setattr(chatlink, "runs_a_night", lambda link: True)
    rows = json.loads(text(at_the_door("get_settings")))["settings"]
    assert rows and all(chattools.settable(r["section"], r["key"]) for r in rows)


def test_what_is_round_the_telescope_is_shown_to_a_permitted_chat_only(monkeypatch, log):  # noqa: F811
    monkeypatch.setattr(chattools, "work", lambda *_: {"taken": "t", "_image": "eA=="})
    assert refused(at_the_door("get_picture", which="landmark")) and not refused(at_the_door("get_picture", which="stack"))
    monkeypatch.setattr(chatlink, "runs_a_night", lambda link: True)
    assert not refused(at_the_door("get_picture", which="landmark"))


@pytest.mark.parametrize("door", ["mcp", DOOR])
def test_a_request_given_again_after_a_restart_is_not_done_twice(monkeypatch, log, tmp_path, door):  # noqa: F811
    monkeypatch.setattr(chatlink, "DONE", tmp_path / "done.json")
    monkeypatch.setattr(chatlink, "runs_a_night", lambda link: True)
    ran = []
    monkeypatch.setattr(chattools, "call", lambda tool, given, by: ran.append(tool) or {"content": [{"text": '{"ok": true, "data": {}}'}]})

    def ask(tool, asked):
        return chatlink.answer({"id": 1, "method": "tools/call", "params": {"name": tool, "arguments": {}}}, "a chat", "link", door, asked)
    ask("nudge_axis", "q1")
    again = ask("nudge_axis", "q1")
    assert ran == ["nudge_axis"] and refused(again) and "may or may not" in text(again)
    ask("nudge_axis", "q2")
    ask("get_readiness", "q3")
    ask("get_readiness", "q3")
    assert ran == ["nudge_axis"] * 2 + ["get_readiness"] * 2


def test_the_reviewers_telescope_is_open_and_only_ever_a_pretend_one(monkeypatch):
    import nightorder
    monkeypatch.setenv("TY_DEMO_OPEN", "1")
    monkeypatch.setattr(config, "DEMO", True)
    assert chatlink.runs_a_night("anyone") and nightorder.unarmed() is None and not chatlink.runs_a_night(None)
    monkeypatch.setattr(config, "DEMO", False)
    assert not chatlink.runs_a_night("anyone") and not nightorder.open_demo()


@pytest.mark.parametrize("name", ["Sun", "the Sun"])
def test_the_sun_is_refused_for_being_the_sun(name):
    got = json.loads(at_the_door("simulate_goto", target=name)["result"]["content"][0]["text"])
    assert got["allowed"] is False and "never points at the Sun" in got["why"]


def test_a_forecast_with_nothing_to_add_is_not_told_as_none(monkeypatch):
    """ChatGPT told a tester the forecast was unavailable beside the clear hours from it (2 January 2027)."""
    def told(weather):
        rep = {"weather": weather, "date": "2027-01-02", "moon": {}, "targets": [], **dict.fromkeys(("dark_level", "dark_start", "dark_end", "dark_hours", "sunset", "sunrise"))}
        monkeypatch.setattr(publicview, "_plan", lambda: {"rep": rep, "clear": None, "skyline": False})
        monkeypatch.setattr("agent.big_targets", lambda *a, **k: [])
        return publicview._night({"detail": True})["notes"]
    assert told({"verdict": "GO", "notes": []}) == [] and told({"verdict": "GO", "notes": ["windy"]}) == ["windy"]
    assert told(None) == ["no forecast available"]
