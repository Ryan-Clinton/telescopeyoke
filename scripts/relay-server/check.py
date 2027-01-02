#!/usr/bin/env python3
"""The public connector tried from outside as a directory's reviewer would: discovery, registration, sign-in, every tool, refusals.

    python3 check.py ORIGIN LOGIN-FILE          the file: {"login": ..., "password": ...}
    python3 check.py ORIGIN LOGIN-FILE --act    in place of the thirteen that read, those for a permitted chat: a whole evening on the pretend telescope
    python3 check.py ORIGIN LOGIN-FILE --rest go_to autofocus      only these of them, in the order they are written
    python3 check.py ORIGIN LOGIN-FILE --rest   and those an evening does not need: the setup's longer measurements, the science, the finished pictures

With --inspector PROGRAM last (npm's @modelcontextprotocol/inspector, its mcp-inspector), each tool is asked for through the MCP Inspector, as
Anthropic's checklist asks, and its strict check is made of what the tools say of themselves.

A login opens a pretend telescope only, so nothing here can reach a real one. Nothing secret is printed. Its connection is ended afterwards.
"""
import base64
import concurrent.futures
import contextlib
import hashlib
import http.client
import json
import re
import secrets
import subprocess
import sys
import time
import urllib.parse

INSPECTOR = sys.argv.pop() if "--inspector" in sys.argv else None
if INSPECTOR:
    sys.argv.remove("--inspector")
ORIGIN, LOGIN = sys.argv[1].rstrip("/"), json.load(open(sys.argv[2]))
ACT = next((word for word in ("--act", "--rest") if word in sys.argv), None)
BACK = "https://claude.ai/api/mcp/auth_callback"
GIVEN = {"get_target": {"name": "M81"}, "simulate_goto": {"target": "M81"}, "get_light_collected": {"target": "M81"}, "get_picture": {"which": "stack"}}
# The tools for a permitted chat, with their values: each has to work, its task to the end. Those that do not share the mount or the camera are
# asked together; the rest are in an evening's order. UP is something high enough at the time, PLAN the plan just made; a third
# value is what the answer has to come to say, within three minutes.
TOGETHER = [
    ("record_where_telescope_is", {"where": "outside"}), ("get_setup_progress", {}), ("record_answers", {"goal": "pictures", "experience": "new"}),
    ("confirm_setup_step", {"step": "moves"}), ("find_equipment", {}), ("check_software", {}), ("get_settings", {}), ("find_fault", {}),
    ("change_setting", {"section": "imaging", "key": "gain", "value": 800}), ("get_readiness", {}), ("get_disk_space", {}), ("get_tasks", {}),
    ("get_skyline", {}), ("list_landmarks", {}), ("get_instrument", {}), ("get_calibration_frames", {}), ("get_field_goals", {}),
    ("get_candidates", {}), ("get_discovery_work", {}), ("get_filter", {}), ("get_observing_record", {}), ("get_night_state", {}),
    ("get_nina", {}), ("run_nina_sequence", {}),
]
EVENING = [
    ("set_mount_clock", {}), ("get_mount_position", {}), ("nudge_axis", {"axis": "dec", "degrees": 3}), ("go_home", {}),
    ("point_at", {"bearing": 60, "height": 50}), ("go_to", {"target": "UP", "centre": True}), ("check_focus", {}), ("take_picture", {"exposure": 2}),
    ("change_filter", {"filter": "Ha"}), ("point_at", {"bearing": 20, "height": 68}), ("measure_polar_alignment", {}), ("image_target", {"target": "UP", "minutes": 1}),
    ("prepare_night", {"targets": [{"target": "UP", "minutes": 5}]}), ("start_night", {"plan": "PLAN"}),
    ("get_night_state", {}, '"status": "running"'), ("pause_night", {}), ("resume_night", {}),
    ("change_schedule", {"change": "coming_in", "time": "06:00"}), ("stop_mount", {}), ("stop_night", {}),
    ("get_mount_position", {}, "at home"), ("park_now", {}), ("get_mount_position", {}, "at home"),
]
# What no answer of any tool may hold.
NEVER = {"a folder": r"(?<![\w.])/(?:home|var|opt|mnt|root|etc|usr|tmp|run|dev|media|srv)/\w+", "a network address": r"(?<!\"version\": \")\b\d{1,3}(?:\.\d{1,3}){3}\b",
         "an email address": r"[\w.+-]+@[\w-]+\.\w+", "a device's address": r"\b(?:[0-9a-f]{2}:){5}[0-9a-f]{2}\b|by-id",
         "a key": r"\b(?:api_?key|token|password|secret)\b\W{1,4}[\w-]{12,}", "a program's fault": r"Traceback|File \""}
# The rest, the sample night being the reviewer's (sample.sh). WORK is one at a time, as each keeps the processor busy.
RUN, FOUND = "M81/20261231-044448", "M81-20261231-053325-001"
REST = [
    ("check_skyline", {"night": "2026-12-31"}), ("get_camera_cooling", {}), ("review_guiding", {}), ("draw_guiding", {}), ("free_disk_space", {}),
    ("get_observing_requests", {}), ("find_transients", {}), ("find_transits", {}), ("search_star_archive", {"star": "KIC 8462852"}), ("get_new_papers", {}),
    ("start_service", {"service": "transient_watch"}), ("warm_camera", {}),
]
WORK = [
    ("report_candidate", {"candidate": FOUND}), ("search_run", {"run": RUN}), ("measure_star", {"run": RUN}), ("find_variables", {"target": "M81"}), ("stack_run", {"run": RUN}),
    ("combine_nights", {"target": "M81"}), ("finish_picture", {"target": "M81"}), ("dismiss_candidate", {"field": "M81", "candidate": FOUND, "reason": "noise"}),
]
SETUP = [
    ("stop_task", {"task": "transients"}), ("go_home", {}), ("record_home", {}), ("find_true_home", {}), ("go_to_true_home", {}), ("measure_pointing", {}),
    ("go_to", {"target": "UP", "centre": True}), ("confirm_pointing", {}), ("take_guide_picture", {}), ("get_picture", {"which": "guide_camera"}), ("check_collimation", {}), ("watch_for_stars", {}), ("autofocus", {}), ("move_focuser", {"half_steps": 20}),
    ("help_hand_focus", {"minutes": 1}), ("guide_here", {"minutes": 2}, "", ("set_guiding_strength", {"axis": "ra", "strength": 0.7})), ("point_at", {"bearing": 75, "height": 22}),
    ("remember_landmark", {"name": "steeple"}), ("look_around", {"across": 2, "down": 2}),
    ("turn_to_landmark", {"name": "steeple"}), ("measure_dec_slack", {"rounds": 1}), ("go_to", {"target": "UP"}), ("take_calibration_frames", {"kind": "bias", "frames": 5}),
    ("image_target", {"target": "STAR", "minutes": 4, "exposure": 4, "gain": 400}, "", ("tell_imaging_run", {"order": "recentre"})), ("stack_run", {"run": "STAR"}),
    ("image_target", {"target": "SPARSE", "minutes": 2, "exposure": 4}), ("stack_run", {"run": "SPARSE"}), ("make_reference", {"run": "SPARSE"}),
    ("measure_transit", {"run": "STAR", "planet": "PLANET"}), ("go_to", {"target": "HIGH"}), ("help_turn_bolts", {}),
    ("image_moon_or_planet", {"target": "Jupiter"}), ("patrol_field", {"programme": "m31-novae", "minutes": 1}), ("watch_star", {"star": "KIC 8462852", "minutes": 5}),
    ("survey_skyline", {}), ("set_up_night", {}), ("prepare_night", {"targets": [{"target": "UP", "minutes": 5}]}), ("start_night", {"plan": "PLAN"}),
    ("prepare_night", {"targets": [{"target": "UP", "minutes": 6}]}), ("change_night", {"plan": "PLAN"}), ("park_now", {}), ("get_mount_position", {}, "at home"),
]


if ACT == "--rest" and (only := sys.argv[sys.argv.index("--rest") + 1:]):
    REST, WORK, SETUP = ([row for row in rows if row[0] in only or (len(row) > 3 and row[3][0] in only)] for rows in (TOGETHER + REST, WORK, SETUP))


def ask(method, path, body=None, form=False, **headers):
    where = urllib.parse.urlsplit(ORIGIN)
    link = (http.client.HTTPSConnection if where.scheme == "https" else http.client.HTTPConnection)(where.netloc, timeout=100)
    sent = None if body is None else urllib.parse.urlencode(body) if form else json.dumps(body)
    link.request(method, path, sent, {"User-Agent": "telescopeyoke-check", "Content-Type": "application/x-www-form-urlencoded" if form else "application/json",
                                      **headers})
    got = link.getresponse()
    raw = got.read().decode()
    try:
        raw = json.loads(raw)
    except ValueError:
        pass
    return got.status, raw, got.headers


def inspected(token, method, *words):
    """One question put by the MCP Inspector's own command: (its exit code, what it printed, what it complained of)."""
    done = subprocess.run([INSPECTOR, "--cli", ORIGIN + "/telescope", "--transport", "http", "--header", f"Authorization: Bearer {token}",
                           "--method", method, *words], capture_output=True, text=True, timeout=150)
    return done.returncode, done.stdout, done.stderr


def evening(mcp, check):
    """The tools that act, one after another, each task followed to its end."""
    def call(name, given):
        got = mcp("tools/call", {"name": name, "arguments": given})[1].get("result", {})
        said = got.get("content", [{"text": "nothing"}])[0]["text"]
        return not got.get("isError", True), said
    up = next(name for name in ("M81", "M31", "M51", "M52", "M13", "M45") if json.loads(call("simulate_goto", {"target": name})[1]).get("allowed"))
    def height(name):
        said = json.loads(call("simulate_goto", {"target": name})[1])
        return said.get("altitude_deg", 0) if said.get("allowed") else 0
    high = max(("M45", "M31", "M52", "M81", "M51", "M13", "M27"), key=height)       # room to turn 40 degrees either way
    sparse = max(("M74", "M77", "M51", "M101", "M106", "M94"), key=height)       # few stars, and nothing found in it still to be judged
    plan, star = [None], [up, ""]         # star: one with a transit tonight that is up now, of those find_transits names, and its planet
    others = []

    later = []

    def told_of(task, lines):
        """How a task is going. An answer that can't be read is shown and asked for again: one in hundreds (1 January 2027) ended a whole check."""
        for _ in range(3):
            said = call("get_task", {"task": task, "lines": lines})[1]
            with contextlib.suppress(ValueError):
                return json.loads(said)
            print(f"    get_task, asked again: {said[:300]}", flush=True)
            time.sleep(3)
        return {"state": "not told", "exit_code": None, "lines": [said[:200]]}

    def one(row):
        name, given, wanted, during = (*row, "", None)[:4] if len(row) > 2 else (*row, "", None)
        given = json.loads(json.dumps(given).replace('"UP"', json.dumps(up)).replace('"HIGH"', json.dumps(high)).replace('"PLAN"', json.dumps(plan[0]))
                           .replace("SPARSE", sparse).replace("STAR", star[0]).replace("PLANET", star[1]))
        began = time.time()
        fine, said = call(name, given)
        while (fine and wanted not in said and time.time() - began < 180) or (("TASK_RUNNING" in said or "ask again when that has ended" in said) and time.time() - began < 900):
            time.sleep(3)
            fine, said = call(name, given)
        fine = fine and wanted in said
        got = json.loads(said) if fine and said.startswith("{") else {}
        plan[0] = got.get("plan") or plan[0]
        while got.get("task") and time.time() - began < 1800:
            its = told_of(got["task"], 60 if name == "find_transits" else 6)
            if during and its["state"] == "running" and call(*during)[0]:       # something that is asked for only while this goes on
                check(during[0], True, f"during {name}")
                during = None
            if name == "start_service" and its["state"] == "running" and time.time() - began > 5:      # it goes on until it is stopped
                said = "running"
                break
            if its["state"] not in ("queued", "running", "waiting", "stalled"):
                fine, said = its["state"] == "done" and not its["exit_code"], " / ".join(its["lines"][-3:])
                break
            time.sleep(2)
        if during:
            check(during[0], False, f"never taken during {name}: {call(*during)[1][:200]}")
        if name == "find_transits" and fine:
            others[:] = [(s.replace(" ", ""), f"{s} {p}") for s, p in re.findall(r"^\s+(\S+(?: \S+)?) ([b-h])\s+[\d.]+% deep", "\n".join(its["lines"]), re.M)]
            star[:] = others.pop(0) if others else star
        if name == "image_target" and "STAR" in str(row[1]) and not fine and "limit" in said and others:       # that one is not up at this hour: the next
            star[:] = others.pop(0)
            return one(row)
        if name == "run_nina_sequence" and not fine and "no pretend N.I.N.A." in said:      # the pretend telescope is not run by one
            return name, True, f"rightly refused: {said[:200]}"
        if given.get("target") == "Jupiter" and not fine and ("Jupiter is" in said or "from Jupiter" in said):       # not up at this hour, so not in view
            return name, True, f"rightly refused: {said[:200]}"
        if name == "watch_star" and not fine and "limit" in said:       # the one star it knows is past the mount's reach for some hours of the day
            later.append(name)
            return name, True, f"rightly stopped at the limit; to be asked at another hour: {said[:200]}"
        return name, fine, f"{time.time() - began:.0f} s: {said[:260]}"
    if ACT == "--rest":
        def working():
            for row in WORK:
                check(*one(row))
        with concurrent.futures.ThreadPoolExecutor(4) as four:
            work = four.submit(working)
            for got in four.map(one, REST):
                check(*got)
            for row in SETUP:
                check(*one(row))
            work.result()
        if later:
            print("STILL TO BE ASKED at another hour:", ", ".join(later), flush=True)
        return
    with concurrent.futures.ThreadPoolExecutor(3) as three:
        for got in three.map(one, TOGETHER):
            check(*got)
    for row in EVENING:
        check(*one(row))


def main():
    wrong = []

    def check(what, fine, more=""):
        print(f"{'ok ' if fine else 'NOT'} {what} {more}", flush=True)
        if not fine:
            wrong.append(what)
    status, _, headers = ask("POST", "/telescope", {})
    check("401 says where to sign in", status == 401 and "/oauth-protected-resource/telescope" in headers["WWW-Authenticate"])
    resource = ask("GET", "/.well-known/oauth-protected-resource/telescope")[1]
    server = ask("GET", "/.well-known/oauth-authorization-server")[1]
    check("discovery", resource["resource"] == ORIGIN + "/telescope" and server["code_challenge_methods_supported"] == ["S256"])
    client = ask("POST", "/oauth/register", {"redirect_uris": [BACK], "client_name": "check"})[1]["client_id"]
    verifier = secrets.token_urlsafe(40)
    wanted = {"response_type": "code", "client_id": client, "redirect_uri": BACK, "state": "s", "code_challenge_method": "S256", "resource": ORIGIN + "/telescope",
              "code_challenge": base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()}
    told = ask("POST", "/oauth/authorize", {**wanted, "action": "allow", "login": LOGIN["login"], "password": "no"}, True)
    check("a wrong password is refused, as that and not as a code", told[0] == 403 and "login and password do not match" in str(told))
    status, _, headers = ask("POST", "/oauth/authorize", {**wanted, "action": "allow", **LOGIN}, True)
    check("the reviewer signs in", status == 303)
    code = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(headers["Location"]).query))["code"]
    token = ask("POST", "/oauth/token", {"grant_type": "authorization_code", "code": code, "client_id": client, "redirect_uri": BACK,
                                         "code_verifier": verifier, "resource": ORIGIN + "/telescope"}, True)[1]

    def mcp(method, params, path="/telescope"):
        if INSPECTOR and method == "tools/call" and params["name"] in offered and (params["name"] != "get_task" or "get_task" not in put):     # asked over and over: once is enough
            put.add(params["name"])
            code, out, err = inspected(token["access_token"], method, "--tool-name", params["name"], "--tool-args-json", json.dumps(params["arguments"]))
            try:
                got = 200, {"result": json.loads(out)}, {}
            except ValueError:
                got = 200, {"result": {"isError": True, "content": [{"type": "text", "text": f"the Inspector, exit {code}: {(err or out)[-300:]}"}]}}, {}
        else:
            got = asked(method, params, path)
        if method == "tools/call":
            for part in (got[1].get("result") or {}).get("content", []):
                told.update((params["name"], what, found[0]) for what, pattern in NEVER.items() if (found := re.search(pattern, part.get("text", ""), re.I)))
        return got

    def asked(method, params, path):
        return ask("POST", path, {"jsonrpc": "2.0", "id": 1, "method": method, "params": params}, Authorization=f"Bearer {token['access_token']}")
    told, offered, put = set(), set(), set()
    check("no good at the private door", mcp("tools/list", {}, "/mcp")[0] == 401)
    check("initialize", mcp("initialize", {"protocolVersion": "2025-06-18"})[1]["result"]["protocolVersion"] == "2025-06-18")
    tools = mcp("tools/list", {})[1]["result"]["tools"]
    offered.update(t["name"] for t in tools)
    if INSPECTOR:
        code, out, err = inspected(token["access_token"], "tools/list", "--strict")
        check("the Inspector's strict check", code == 0 and len(json.loads(out)["tools"]) == len(tools), err[-600:])
    READING = [t["name"] for t in tools if t["securitySchemes"][0]["scopes"] == ["telescope.read"]]
    check("tools", len(READING) == 13 and len(tools) > 80, f"{len(READING)} that read, {len(tools) - len(READING)} for a permitted chat")
    for name in ("get_procedure", "message_phone", "look_with_security_camera"):
        check(f"{name} refused", "error" in mcp("tools/call", {"name": name, "arguments": {}})[1])
    check("a wrong value is said", mcp("tools/call", {"name": "list_targets", "arguments": {"limit": 999}})[1]["result"]["isError"])

    def one(name):
        began = time.time()
        got = mcp("tools/call", {"name": name, "arguments": GIVEN.get(name, {})})[1].get("result", {})
        said = got.get("content", [{"text": "nothing"}])[0]["text"]
        return name, not got.get("isError", True), f"{time.time() - began:.1f} s, {len(said)} characters" + (f": {said[:200]}" if got.get("isError", True) else "")
    if ACT:
        evening(mcp, check)
    else:
        with concurrent.futures.ThreadPoolExecutor(3) as three:
            for name, fine, more in three.map(one, READING):
                check(name, fine, more)
    ask("POST", "/oauth/revoke", {"token": token["refresh_token"], "client_id": client}, True)
    check("ended when revoked", mcp("ping", {})[0] == 401)
    check("nothing told that never should be", not told, "; ".join(f"{name}: {what} {found[:60]}" for name, what, found in sorted(told)[:12]))
    sys.exit(f"{len(wrong)} wrong: {', '.join(wrong)}" if wrong else None)


if __name__ == "__main__":
    main()
