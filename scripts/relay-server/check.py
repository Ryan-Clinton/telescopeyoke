#!/usr/bin/env python3
"""The public connector tried from outside as a directory's reviewer would: discovery, registration, sign-in, every tool, refusals.

    python3 check.py ORIGIN LOGIN-FILE      the file: {"login": ..., "password": ...}

Nothing secret is printed. Its connection is ended afterwards.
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

ORIGIN, LOGIN = sys.argv[1].rstrip("/"), json.load(open(sys.argv[2]))
BACK = "https://claude.ai/api/mcp/auth_callback"
GIVEN = {"get_target": {"name": "M81"}, "simulate_goto": {"target": "M81"}, "get_light_collected": {"target": "M81"}, "get_picture": {"which": "stack"}}


def ask(method, path, body=None, form=False, **headers):
    link = http.client.HTTPSConnection(urllib.parse.urlsplit(ORIGIN).hostname, timeout=100)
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


def main():
    wrong = []

    def check(what, fine, more=""):
        print(f"{'ok ' if fine else 'NOT'} {what} {more}", flush=True)
        if not fine:
            wrong.append(what)
    status, _, headers = ask("POST", "/read", {})
    check("401 says where to sign in", status == 401 and "/oauth-protected-resource/read" in headers["WWW-Authenticate"])
    resource = ask("GET", "/.well-known/oauth-protected-resource/read")[1]
    server = ask("GET", "/.well-known/oauth-authorization-server")[1]
    check("discovery", resource["resource"] == ORIGIN + "/read" and server["code_challenge_methods_supported"] == ["S256"])
    client = ask("POST", "/oauth/register", {"redirect_uris": [BACK], "client_name": "check"})[1]["client_id"]
    verifier = secrets.token_urlsafe(40)
    wanted = {"response_type": "code", "client_id": client, "redirect_uri": BACK, "state": "s", "code_challenge_method": "S256", "resource": ORIGIN + "/read",
              "code_challenge": base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()}
    check("a wrong password is refused", ask("POST", "/oauth/authorize", {**wanted, "action": "allow", "login": LOGIN["login"], "password": "no"}, True)[0] == 403)
    status, _, headers = ask("POST", "/oauth/authorize", {**wanted, "action": "allow", **LOGIN}, True)
    check("the reviewer signs in", status == 303)
    code = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(headers["Location"]).query))["code"]
    token = ask("POST", "/oauth/token", {"grant_type": "authorization_code", "code": code, "client_id": client, "redirect_uri": BACK,
                                         "code_verifier": verifier, "resource": ORIGIN + "/read"}, True)[1]

    def mcp(method, params, path="/read"):
        return ask("POST", path, {"jsonrpc": "2.0", "id": 1, "method": method, "params": params}, Authorization=f"Bearer {token['access_token']}")
    check("no good at the private door", mcp("tools/list", {}, "/mcp")[0] == 401)
    check("initialize", mcp("initialize", {"protocolVersion": "2025-06-18"})[1]["result"]["protocolVersion"] == "2025-06-18")
    tools = [t["name"] for t in mcp("tools/list", {})[1]["result"]["tools"]]
    check("tools", len(tools) > 5, str(len(tools)))
    for name in ("park_now", "go_to", "get_procedure"):
        check(f"{name} refused", "error" in mcp("tools/call", {"name": name, "arguments": {}})[1])
    check("a wrong value is said", mcp("tools/call", {"name": "list_targets", "arguments": {"limit": 999}})[1]["result"]["isError"])

    def one(name):
        began = time.time()
        got = mcp("tools/call", {"name": name, "arguments": GIVEN.get(name, {})})[1].get("result", {})
        said = got.get("content", [{"text": "nothing"}])[0]["text"]
        return name, not got.get("isError", True), f"{time.time() - began:.1f} s, {len(said)} characters" + (f": {said[:200]}" if got.get("isError", True) else "")
    with concurrent.futures.ThreadPoolExecutor(3) as three:
        for name, fine, more in three.map(one, tools):
            check(name, fine, more)
    ask("POST", "/oauth/revoke", {"token": token["refresh_token"], "client_id": client}, True)
    check("ended when revoked", mcp("ping", {})[0] == 401)
    sys.exit(f"{len(wrong)} wrong: {', '.join(wrong)}" if wrong else None)


if __name__ == "__main__":
    main()
