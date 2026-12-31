#!/usr/bin/env python3
"""The public connector tried from outside as a directory's reviewer would: discovery, registration, sign-in, every tool, refusals.

    python3 check.py ORIGIN LOGIN-FILE          the file: {"login": ..., "password": ...}
    python3 check.py ORIGIN LOGIN-FILE --act    in place of the thirteen that read, those for a permitted chat: a whole evening on the pretend telescope

A login opens a pretend telescope only, so nothing here can reach a real one. Nothing secret is printed. Its connection is ended afterwards.
"""
import base64
import concurrent.futures
import hashlib
import http.client
import json
import secrets
import sys
import time
import urllib.parse

ORIGIN, LOGIN, ACT = sys.argv[1].rstrip("/"), json.load(open(sys.argv[2])), "--act" in sys.argv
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


def evening(mcp, check):
    """The tools that act, one after another, each task followed to its end."""
    def call(name, given):
        got = mcp("tools/call", {"name": name, "arguments": given})[1].get("result", {})
        said = got.get("content", [{"text": "nothing"}])[0]["text"]
        return not got.get("isError", True), said
    up = next(name for name in ("M81", "M31", "M51", "M52", "M13", "M45") if json.loads(call("simulate_goto", {"target": name})[1]).get("allowed"))
    plan = [None]

    def one(row):
        name, given, wanted = (*row, "")[:3]
        given = json.loads(json.dumps(given).replace('"UP"', json.dumps(up)).replace('"PLAN"', json.dumps(plan[0])))
        began = time.time()
        fine, said = call(name, given)
        while fine and wanted not in said and time.time() - began < 180:
            time.sleep(3)
            fine, said = call(name, given)
        fine = fine and wanted in said
        got = json.loads(said) if fine and said.startswith("{") else {}
        plan[0] = got.get("plan") or plan[0]
        while got.get("task") and time.time() - began < 900:
            its = json.loads(call("get_task", {"task": got["task"], "lines": 6})[1])
            if its["state"] not in ("queued", "running", "waiting", "stalled"):
                fine, said = its["state"] == "done" and not its["exit_code"], " / ".join(its["lines"][-3:])
                break
            time.sleep(2)
        return name, fine, f"{time.time() - began:.0f} s: {said[:260]}"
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
    check("a wrong password is refused", ask("POST", "/oauth/authorize", {**wanted, "action": "allow", "login": LOGIN["login"], "password": "no"}, True)[0] == 403)
    status, _, headers = ask("POST", "/oauth/authorize", {**wanted, "action": "allow", **LOGIN}, True)
    check("the reviewer signs in", status == 303)
    code = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(headers["Location"]).query))["code"]
    token = ask("POST", "/oauth/token", {"grant_type": "authorization_code", "code": code, "client_id": client, "redirect_uri": BACK,
                                         "code_verifier": verifier, "resource": ORIGIN + "/telescope"}, True)[1]

    def mcp(method, params, path="/telescope"):
        return ask("POST", path, {"jsonrpc": "2.0", "id": 1, "method": method, "params": params}, Authorization=f"Bearer {token['access_token']}")
    check("no good at the private door", mcp("tools/list", {}, "/mcp")[0] == 401)
    check("initialize", mcp("initialize", {"protocolVersion": "2025-06-18"})[1]["result"]["protocolVersion"] == "2025-06-18")
    tools = mcp("tools/list", {})[1]["result"]["tools"]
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
    sys.exit(f"{len(wrong)} wrong: {', '.join(wrong)}" if wrong else None)


if __name__ == "__main__":
    main()
