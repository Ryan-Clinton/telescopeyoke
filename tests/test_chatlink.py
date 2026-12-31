"""The way in from an ordinary AI chat (relay.py, chatlink.py): who is let in, what they may ask, and that
one telescope's chat never reaches another's. The real relay on a port of this computer, and pretend rigs."""
import base64
import hashlib
import http.client
import json
import threading
import time
import urllib.parse

import pytest

import chatlink
import chattools
import interface
import livestate
import mcp_server
import relay

BACK = "https://claude.ai/api/mcp/auth_callback"
GPT = "https://chatgpt.com/connector/oauth/abc-123_X"
VERIFIER = "v" * 50
CHALLENGE = base64.urlsafe_b64encode(hashlib.sha256(VERIFIER.encode()).digest()).rstrip(b"=").decode()


class Site:
    def __init__(self, path):
        self.path, self.origin = path, "https://relay.example"
        self.start()

    def start(self, port=0):
        self.store = relay.Store(self.path)
        self.server = relay.server(self.store, self.origin, port)
        self.port = self.server.server_address[1]
        threading.Thread(target=self.server.serve_forever, args=(0.02,), daemon=True).start()

    def stop(self):
        self.server.shutdown()
        self.server.server_close()

    def ask(self, method, path, body=None, **headers):
        link = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        if isinstance(body, dict) and path.startswith("/oauth/") and path != "/oauth/register":
            body = urllib.parse.urlencode(body)
        elif isinstance(body, (dict, list)):
            body = json.dumps(body)
        link.request(method, path, body, {k.replace("_", "-"): v for k, v in headers.items()})
        got = link.getresponse()
        raw = got.read()
        link.close()
        try:
            raw = json.loads(raw)
        except ValueError:
            raw = raw.decode()
        return got.status, raw, dict(got.getheaders())

    def client(self, callback=BACK):
        return self.ask("POST", "/oauth/register", {"redirect_uris": [callback], "client_name": "Claude"})[1]["client_id"]

    def request(self, client, callback=BACK, **more):
        return {"response_type": "code", "client_id": client, "redirect_uri": callback, "state": "s1",
                "code_challenge": CHALLENGE, "code_challenge_method": "S256", "resource": self.origin + "/mcp", **more}

    def pair(self, key, code="ABCDEFGHJKMN"):
        assert self.ask("POST", "/rig/code", {"code": relay.digest(code)}, Authorization=f"Bearer {key}")[0] == 200
        return code

    def tokens(self, key, callback=BACK):
        """A whole sign-in: (client ID, the token answer)."""
        client = self.client(callback)
        status, _, headers = self.ask("POST", "/oauth/authorize",
                                      {**self.request(client, callback), "action": "allow", "pair": self.pair(key)})
        assert status == 303
        got = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(headers["Location"]).query))
        assert (got["state"], got["iss"]) == ("s1", self.origin) and headers["Location"].startswith(callback + "?")
        status, answer, _ = self.ask("POST", "/oauth/token", self.exchange(client, got["code"], callback))
        assert status == 200
        return client, answer

    def exchange(self, client, code, callback=BACK, verifier=VERIFIER):
        return {"grant_type": "authorization_code", "code": code, "client_id": client, "redirect_uri": callback,
                "code_verifier": verifier}

    def refresh(self, client, token):
        return self.ask("POST", "/oauth/token", {"grant_type": "refresh_token", "refresh_token": token, "client_id": client})

    def mcp(self, token, method="tools/call", params=None, **headers):
        return self.ask("POST", "/mcp", {"jsonrpc": "2.0", "id": 7, "method": method, "params": params or {}},
                        Authorization=f"Bearer {token}", **headers)


@pytest.fixture
def site(tmp_path, monkeypatch):
    monkeypatch.setattr(relay, "HOLD_S", 0.2)
    monkeypatch.setattr(relay, "ANSWER_S", 1.0)
    site = Site(str(tmp_path / "relay.db"))
    yield site
    site.stop()


class Rig:
    """A pretend telescope's computer: answers with its own name."""

    def __init__(self, site, name):
        self.site, self.name, self.going, self.got = site, name, True, []
        self.id, self.key = site.store.add(name)
        self.thread = threading.Thread(target=self.run, daemon=True)

    def run(self):
        while self.going:
            try:
                status, work, _ = self.site.ask("POST", "/rig/next", {}, Authorization=f"Bearer {self.key}")
                if status == 200:
                    self.got.append(work)
                    self.site.ask("POST", "/rig/answer", {"id": work["id"], "answer": {"jsonrpc": "2.0", "id": 0, "result": {
                        "content": [{"type": "text", "text": self.name}]}}}, Authorization=f"Bearer {self.key}")
            except OSError:
                threading.Event().wait(0.02)

    def __enter__(self):
        self.thread.start()
        while self.id not in self.site.server.RequestHandlerClass.board.seen:
            threading.Event().wait(0.005)
        return self

    def __exit__(self, *_):
        self.going = False
        self.thread.join(3)


def text(answer):
    return answer["result"]["content"][0]["text"]


def test_nothing_without_a_token(site):
    for headers in ({}, {"Authorization": "Bearer no"}, {"Authorization": "Basic eA=="}, {"Authorization": "Bearer "}):
        status, _, got = site.ask("POST", "/mcp", {"jsonrpc": "2.0", "id": 1, "method": "tools/list"}, **headers)
        assert status == 401 and "/.well-known/oauth-protected-resource" in got["WWW-Authenticate"]
    assert site.ask("GET", "/mcp")[0] == 401
    for what in ("next", "answer", "code", "links", "revoke"):
        assert site.ask("POST", f"/rig/{what}", {})[0] == 401


def test_a_rigs_key_and_a_refresh_token_are_not_a_chats(site):
    key = site.store.add("one")[1]
    _, got = site.tokens(key)
    assert site.mcp(key)[0] == 401 and site.mcp(got["refresh_token"])[0] == 401
    assert site.ask("POST", "/rig/next", {}, Authorization=f"Bearer {got['access_token']}")[0] == 401


def test_discovery_agrees_with_itself(site):
    resource = site.ask("GET", "/.well-known/oauth-protected-resource")[1]
    server = site.ask("GET", "/.well-known/oauth-authorization-server")[1]
    assert resource["authorization_servers"] == [server["issuer"]] and resource["resource"] == site.origin + "/mcp"
    assert server["code_challenge_methods_supported"] == ["S256"] and server["authorization_response_iss_parameter_supported"]


@pytest.mark.parametrize("callback", [
    "https://evil.example/cb", "https://claude.ai.evil.example/api/mcp/auth_callback", "http://claude.ai/api/mcp/auth_callback",
    BACK + "/../x", BACK + "?x=1", BACK + "\n", "https://chatgpt.com/connector/oauth/../../x",
    "https://claude.ai@evil.example/api/mcp/auth_callback"])
def test_only_the_chats_own_callbacks(site, callback):
    assert site.ask("POST", "/oauth/register", {"redirect_uris": [callback]})[0] == 400
    # ...nor put in later, beside a good registration
    status, _, headers = site.ask("GET", "/oauth/authorize?" + urllib.parse.urlencode(site.request(site.client(), callback)))
    assert status == 400 and "Location" not in headers


def test_a_forged_client_is_never_redirected_to(site):
    claims = base64.urlsafe_b64encode(json.dumps({"r": ["https://evil.example/"], "n": "x"}).encode()).decode().rstrip("=")
    for client in (claims + ".", claims + "." + site.client().partition(".")[2], "", "x.y", "é.é"):
        status, _, headers = site.ask("GET", "/oauth/authorize?" + urllib.parse.urlencode(site.request(client, "https://evil.example/")))
        assert status == 400 and "Location" not in headers


@pytest.mark.parametrize("wrong", [{"code_challenge_method": "plain"}, {"code_challenge": ""}, {"response_type": "token"},
                                   {"resource": "https://other.example/mcp"}])
def test_no_sign_in_without_pkce_or_for_another_server(site, wrong):
    status, _, headers = site.ask("GET", "/oauth/authorize?" + urllib.parse.urlencode(site.request(site.client(), **wrong)))
    assert status == 303 and "error=" in headers["Location"] and "code=" not in headers["Location"]


def test_the_page_says_who_asks_and_cannot_be_framed(site):
    client = site.ask("POST", "/oauth/register", {"redirect_uris": [BACK], "client_name": "<script>"})[1]["client_id"]
    status, page, headers = site.ask("GET", "/oauth/authorize?" + urllib.parse.urlencode(site.request(client, state='"><script>')))
    assert status == 200 and "claude.ai" in page and "<script>" not in page
    assert "frame-ancestors 'none'" in headers["Content-Security-Policy"]


def test_a_pairing_code_is_for_once_and_not_for_long(site):
    _, key = site.store.add("one")
    allow = {**site.request(site.client()), "action": "allow"}

    def typed(code):
        return site.ask("POST", "/oauth/authorize", {**allow, "pair": code})[0]
    assert typed("WRONGWRONGWR") == typed("") == 403
    site.pair(key)
    assert typed("abcd-efgh jkmn") == 303           # as a person types it
    assert typed("ABCDEFGHJKMN") == 403             # again
    site.pair(key)
    site.store.do("UPDATE pairs SET expires = 1")
    assert typed("ABCDEFGHJKMN") == 403             # late
    site.pair(key)
    site.pair(key, "NNNNNNNNNNNN")
    assert typed("ABCDEFGHJKMN") == 403             # a newer one was made


def test_deny_gives_nothing(site):
    site.pair(site.store.add("one")[1])
    _, _, headers = site.ask("POST", "/oauth/authorize", {**site.request(site.client()), "action": "deny", "pair": "ABCDEFGHJKMN"})
    assert "error=access_denied" in headers["Location"] and not site.store.all("SELECT * FROM links")


def test_a_sign_in_code_needs_its_verifier_and_works_once(site):
    _, key = site.store.add("one")
    client = site.client()

    def code():
        got = site.ask("POST", "/oauth/authorize", {**site.request(client), "action": "allow", "pair": site.pair(key)})[2]["Location"]
        return dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(got).query))["code"]
    for wrong in ({"verifier": "w" * 50}, {"callback": GPT}):
        one = code()
        assert site.ask("POST", "/oauth/token", site.exchange(client, one, **wrong))[0] == 400
        assert site.ask("POST", "/oauth/token", site.exchange(client, one))[0] == 400       # spent by the wrong try
    assert site.ask("POST", "/oauth/token", site.exchange(site.client(GPT), code()))[0] == 400
    one = code()
    assert site.ask("POST", "/oauth/token", site.exchange(client, one))[0] == 200
    assert site.ask("POST", "/oauth/token", site.exchange(client, one))[0] == 400


def test_each_chat_reaches_its_own_telescope_only(site):
    with Rig(site, "Ann") as ann, Rig(site, "Bob") as bob:
        for_ann, for_bob = site.tokens(ann.key)[1]["access_token"], site.tokens(bob.key, GPT)[1]["access_token"]
        for _ in range(5):
            assert text(site.mcp(for_ann)[1]) == "Ann" and text(site.mcp(for_bob)[1]) == "Bob"
        assert len(ann.got) == len(bob.got) == 5
        # One rig ends its own chats, never another's, even when it knows the ID.
        link = site.store.links(bob.id)[0]["id"]
        assert site.ask("POST", "/rig/revoke", {"link": link}, Authorization=f"Bearer {ann.key}")[1] == {"ended": 0}
        assert site.mcp(for_bob)[0] == 200


def test_one_rig_cannot_answer_for_another():
    board, got = relay.Switchboard(), []
    board.next("ann", 0)
    asker = threading.Thread(target=lambda: got.append(board.ask("ann", {"method": "x"}, "c", 2)))
    asker.start()
    work = board.next("ann", 1)
    assert not board.answer("bob", work["id"], {"result": "false"})
    assert board.answer("ann", work["id"], {"result": "true"})
    asker.join(2)
    assert got == [{"result": "true"}]


def test_revoked_is_ended_at_once(site):
    with Rig(site, "one") as rig:
        client, got = site.tokens(rig.key)
        other = site.tokens(rig.key, GPT)[1]["access_token"]
        assert site.mcp(got["access_token"])[0] == 200
        link = site.store.links(rig.id)[0]["id"]
        assert site.ask("POST", "/rig/revoke", {"link": link}, Authorization=f"Bearer {rig.key}")[1] == {"ended": 1}
        assert site.mcp(got["access_token"])[0] == 401 and site.refresh(client, got["refresh_token"])[0] == 400
        assert site.mcp(other)[0] == 200
        site.ask("POST", "/rig/revoke", {}, Authorization=f"Bearer {rig.key}")
        assert site.mcp(other)[0] == 401
        # the chat's own end of it
        client, got = site.tokens(rig.key)
        assert site.ask("POST", "/oauth/revoke", {"token": got["refresh_token"], "client_id": client})[0] == 200
        assert site.mcp(got["access_token"])[0] == 401


def test_a_stolen_refresh_token_ends_the_connection(site):
    client, first = site.tokens(site.store.add("one")[1])
    status, second, _ = site.refresh(client, first["refresh_token"])
    assert status == 200 and second["refresh_token"] != first["refresh_token"]
    assert site.refresh(client, first["refresh_token"])[0] == 200           # the answer was lost and asked for again
    site.store.do("UPDATE tokens SET spent = spent - 3600 WHERE spent IS NOT NULL")
    assert site.refresh(client, first["refresh_token"])[0] == 400           # long after: a copy
    assert site.mcp(second["access_token"])[0] == 401 and site.refresh(client, second["refresh_token"])[0] == 400


def test_tokens_end(site):
    client, got = site.tokens(site.store.add("one")[1])
    site.store.do("UPDATE tokens SET expires = 1 WHERE kind = 'access'")
    assert site.mcp(got["access_token"])[0] == 401 and site.refresh(client, got["refresh_token"])[0] == 200


def test_nothing_secret_is_kept(site):
    key = site.store.add("one")[1]
    _, got = site.tokens(key)
    site.pair(key)
    kept = "".join(str(tuple(r)) for t in ("rigs", "pairs", "links", "codes", "tokens", "kept") for r in site.store.all(f"SELECT * FROM {t}"))
    assert kept and not any(s in kept for s in (key, got["access_token"], got["refresh_token"], "ABCDEFGHJKMN"))


def test_a_restarted_relay_keeps_its_chats(site):
    with Rig(site, "one") as rig:
        token, port = site.tokens(rig.key)[1]["access_token"], site.port
        site.stop()
        with pytest.raises(OSError):
            site.mcp(token)
        site.start(port)
        for _ in range(100):
            if text(site.mcp(token)[1]) == "one":
                break
            threading.Event().wait(0.03)
        assert text(site.mcp(token)[1]) == "one"


def test_a_rig_away_is_said_to_be_and_nothing_else(site):
    rig, key = site.store.add("one")
    token = site.tokens(key)[1]["access_token"]
    answer = site.mcp(token)[1]
    assert answer["result"]["isError"] and "not connected" in text(answer) and answer["id"] == 7
    assert "error" in site.mcp(token, "tools/list")[1]                      # never seen: nothing to go by
    site.store.do("INSERT INTO kept VALUES (?, 'tools/list', ?)", rig, '{"tools": []}')
    assert site.mcp(token, "tools/list")[1]["result"] == {"tools": []}      # so the chat keeps its connector


def test_a_rig_that_never_answers_is_not_waited_for_for_ever(site):
    rig, key = site.store.add("one")
    token = site.tokens(key)[1]["access_token"]
    site.ask("POST", "/rig/next", {}, Authorization=f"Bearer {key}")        # connected, then silent
    assert "too long" in text(site.mcp(token)[1])
    board = site.server.RequestHandlerClass.board
    assert not board.open and not board.waiting[rig]


def test_what_is_refused_at_the_door(site):
    with Rig(site, "one") as rig:
        token = site.tokens(rig.key)[1]["access_token"]
        mine = {"Authorization": f"Bearer {token}"}
        assert site.mcp(token, Origin="https://evil.example")[0] == 403
        assert site.mcp(token, Origin="https://claude.ai")[0] == 200
        assert site.mcp(token, "completion/complete")[1]["error"]["code"] == -32601
        assert site.ask("POST", "/mcp", [], **mine)[1]["error"]["code"] == -32600
        assert site.ask("POST", "/mcp", "{", **mine)[0] == 400
        assert site.ask("POST", "/mcp", "[" * 60000, **mine)[0] == 400
        assert site.ask("POST", "/mcp", " " * (relay.BODY + 1), **mine)[0] == 413
        assert site.ask("POST", "/mcp", {"jsonrpc": "2.0", "method": "notifications/initialized"}, **mine)[0] == 202
        assert site.ask("GET", "/mcp", **mine)[0] == 405
        assert len(rig.got) == 1                                            # only the good one reached it


# The rig's own end: what may be asked is decided here, whatever the relay sends.

@pytest.fixture
def log(tmp_path, monkeypatch):
    monkeypatch.setattr(chatlink, "LOG", tmp_path / "chatlink.jsonl")
    return lambda: [json.loads(line) for line in (tmp_path / "chatlink.jsonl").read_text().splitlines()]


def call(name, **arguments):
    return chatlink.answer({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": name, "arguments": arguments}}, "a chat")


def test_only_named_reading_tools_from_outside(monkeypatch, log):
    ran = []
    monkeypatch.setitem(mcp_server.TOOLS, "park", ("Park it.", {}, [], lambda a: ran.append(a) or {}, False))
    monkeypatch.setitem(mcp_server.OUTPUT, "park", "status")
    assert "error" in call("park") and not ran                              # a tool added later is not let out by being added
    assert "error" in call(None) and "error" in call(["get_status"])
    names = {t["name"] for t in chatlink.answer({"id": 1, "method": "tools/list"})["result"]["tools"]}
    assert names - {n for n, t in chattools.TOOLS.items() if t[0] == "read"} == chatlink.READS == set(mcp_server.TOOLS) - {"park"}
    assert "error" in chatlink.answer({"id": 1, "method": "shell"}) and "error" in chatlink.answer("text")
    assert [r["ok"] for r in log()] == [False, False, False, True, False, False] and log()[0]["what"] == "park"


def test_every_tool_offered_says_it_only_reads():
    assert all(t["annotations"]["readOnlyHint"] and not t["annotations"]["destructiveHint"] for t in mcp_server.tool_list())


def test_every_tool_has_a_title_and_all_its_hints():
    tools = mcp_server.tool_list() + mcp_server.night_tool_list() + chattools.listing(True)
    for tool in tools:
        hints = tool["annotations"]
        assert tool["title"] == hints["title"] and len(tool["name"]) <= 64
        assert all(isinstance(hints[k], bool) for k in ("readOnlyHint", "destructiveHint", "openWorldHint", "idempotentHint"))
        assert not (hints["readOnlyHint"] and hints["destructiveHint"])
    assert chattools.OVERWRITES | chattools.ONLINE <= set(chattools.TOOLS)


def test_nothing_from_outside_can_move_the_mount(monkeypatch, log):
    import mount
    monkeypatch.setattr(mount.Mount, "may_move", mount.Mount.may_move)      # put back afterwards
    chatlink.hands_off()
    monkeypatch.setattr(mcp_server.agent, "status", lambda: mount.Mount.may_move(object()))
    got = call("get_status")
    assert got["result"]["isError"] and "MOTION_LOCKED" in text(got)


def test_a_chat_is_told_how_to_read_it(log):
    said = chatlink.answer({"id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18"}})["result"]["instructions"]
    assert "stale" in said and "no shell" in said


def test_a_quick_question_passes_a_slow_one(monkeypatch, log):
    going, done = threading.Event(), threading.Event()
    monkeypatch.setattr(mcp_server.agent, "night", lambda demo=False: going.set() or done.wait(5) and {} or {})
    monkeypatch.setattr(mcp_server.agent, "status", lambda: {"mount": "idle"})
    slow = threading.Thread(target=call, args=("get_night_plan",))
    slow.start()
    assert going.wait(2) and "idle" in text(call("get_status")) and slow.is_alive()
    done.set()
    slow.join(2)
    assert [r["what"] for r in log()] == ["get_status", "get_night_plan"]


def test_an_answer_too_long_says_so(monkeypatch, log):
    monkeypatch.setattr(mcp_server.agent, "status", lambda: {"x": "y" * chatlink.TOO_BIG})
    assert "too long" in text(call("get_status"))


def test_losing_the_relay_is_waited_out(monkeypatch):
    waits, tries = [], iter([OSError("no internet")] * 6 + [None])

    def ask(kept, what, body=None, timeout=20):
        problem = next(tries)
        if problem:
            raise problem
    monkeypatch.setattr(chatlink, "ask", ask)
    with pytest.raises(StopIteration):          # the seventh answers; the eighth ends the test
        chatlink.serve({"url": "https://relay.example", "key": "k"}, say=lambda *_, **__: None, sleep=waits.append)
    assert waits == [2, 5, 15, 60, 60, 60]


def test_the_key_only_goes_over_https():
    with pytest.raises(interface.Refusal):
        chatlink.turn_on("http://relay.example", "k")


def test_a_code_is_never_given_to_the_relay(monkeypatch):
    sent = []
    monkeypatch.setattr(chatlink, "ask", lambda kept, what, body=None, timeout=20: sent.append(body) or {"minutes": 10, "url": "u"})
    code = chatlink.new_code({"url": "u", "key": "k"})["code"]
    assert relay.digest(relay.tidy(code.lower())) == sent[0]["code"] and code not in str(sent)


# Readings that say how old they are.

def test_old_is_stale_and_missing_is_unavailable():
    assert livestate.reading(1000, 60, "clear", now=1030)["state"] == "live"
    old = livestate.reading(1000, 60, "clear", now=1061)
    assert (old["state"], old["age_s"], old["observed_at"]) == ("stale", 61, "1970-01-01T00:16:40Z")
    assert livestate.satellite({"satellite": None, "satellite_why": "no picture"})["state"] == "unavailable"
    assert livestate.radar({"error": "gone"})["why"] == "gone"
    # 30 December 2026: a slow service was told to a chat as airports that had not reported
    assert "no airport" in livestate.airports({"airports": []})[0]["why"]
    assert "did not answer" in livestate.airports({"airports": None})[0]["why"]


def test_a_failing_source_does_not_lose_the_others(monkeypatch):
    import clouds

    def broken():
        raise SystemExit("no config")
    monkeypatch.setattr(clouds, "evidence", broken)
    monkeypatch.setattr(livestate, "_rain_look", lambda: {"picture_at": "2026-12-30T21:45:00+00:00", "rain_here": True})
    got = livestate.sky()
    assert got["satellite"]["state"] == "unavailable" and got["radar"]["rain_here"] is True


def test_guiding_ten_minutes_at_a_time(tmp_path, monkeypatch):
    home = tmp_path / "cache" / "phd2-home" / "PHD2"
    home.mkdir(parents=True)
    rows = "\n".join(f'{i},{i * 60}.0,"{"DROP" if i == 12 else "Mount"}",0,0,{0.1 if i < 10 else 0.3},0,0,0,0,,0,,,,5000,40,0'
                     for i in range(1, 20))
    (home / "PHD2_GuideLog_2026-12-28_020000.txt").write_text(
        "PHD2 version 2.6.14 [Linux], Log version 2.5. Log enabled at 2026-12-28 02:00:00\n\nGuiding Begins at 2026-12-28 02:00:00\n"
        "Pixel scale = 10.0 arc-sec/px, Binning = 1\nExposure = 2000 ms\nFrame,Time,mount,dx,dy,RARawDistance,DECRawDistance,"
        "RAGuideDistance,DECGuideDistance,RADuration,RADirection,DECDuration,DECDirection,XStep,YStep,StarMass,SNR,ErrorCode\n"
        f"{rows}\nGuiding Ends at 2026-12-28 02:20:00\n")
    monkeypatch.setattr(livestate.config, "DATA", tmp_path)
    got = livestate.last_session(now=time.time())
    first, second = got["sessions"][0]["blocks"]
    assert (got["unit"], first["rms"], second["rms"], second["star_lost"]) == ("arcsec", 1.0, 3.0, 1)


# A question is never lost to a telescope's computer that has gone (30 December 2026: the chat link was started
# again, and the first question went to the connection the old one had left behind and waited 90 s for nothing).

def asked(board, rig="ann", wait=3):
    got = []
    thread = threading.Thread(target=lambda: got.append(board.ask(rig, {"method": "x"}, "c", wait)))
    thread.start()
    return got, thread


def test_a_restarted_rig_gets_what_the_old_one_was_given():
    board = relay.Switchboard()
    board.next("ann", 0, run="old")
    got, thread = asked(board)
    work = board.next("ann", 1, run="old")                      # given to the old one, which then dies
    again = board.next("ann", 1, run="new")
    assert again["id"] == work["id"] and board.answer("ann", again["id"], {"result": 1})
    thread.join(2)
    assert got == [{"result": 1}]


def test_the_old_ones_waiting_line_takes_nothing_more():
    board, old = relay.Switchboard(), []
    line = threading.Thread(target=lambda: old.append(board.next("ann", 3, run="old")))
    line.start()
    while "ann" not in board.seen:
        threading.Event().wait(0.005)
    board.next("ann", 0, run="new")
    line.join(1)
    assert old == [None]


def test_nothing_is_given_to_a_closed_connection():
    board = relay.Switchboard()
    board.next("ann", 0, run="one")
    got, thread = asked(board)
    assert board.next("ann", 1, run="one", alive=lambda: False) is None
    work = board.next("ann", 1, run="one")
    board.answer("ann", work["id"], {"result": 1})
    thread.join(2)
    assert got == [{"result": 1}]


def test_a_chat_soon_hears_that_the_rig_has_gone(monkeypatch):
    monkeypatch.setattr(relay, "AWAY_S", 0.3)
    board = relay.Switchboard()
    board.next("ann", 0)
    got, thread = asked(board, wait=30)
    thread.join(3)
    assert got == ["away"]
