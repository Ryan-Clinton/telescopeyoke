#!/usr/bin/env python3
"""The relay between an ordinary AI chat and someone's telescope.

    relay.py --db FILE serve --port 8099 --origin https://relay.example
    relay.py --db FILE add NAME        a new rig: prints its key, once
    relay.py --db FILE list | remove RIG

It runs on a web server, not beside a telescope. A chat (Claude, ChatGPT)
reaches it at /mcp; each rig dials out to it (chatlink.py), so a rig needs
no open port, address or account on the server. It knows many rigs: every
token belongs to one, and a question goes to that one and no other.

It holds no telescope's data and no way to act on one. It passes on seven
MCP methods; what may be asked is decided again on the rig, which offers
only what reads.

    GET  /.well-known/oauth-protected-resource[/mcp]    RFC 9728
    GET  /.well-known/oauth-authorization-server        RFC 8414
    POST /oauth/register     RFC 7591. Only the callbacks in CALLBACKS; the client ID is its
                             own registration, signed, so nothing is stored for a stranger
    GET, POST /oauth/authorize   asks for the one-time code made on the telescope's computer
                             (./ty chatlink code): that is the sign-in, and says which rig
    POST /oauth/token        PKCE S256; an access token for an hour, a refresh token used once
    POST /oauth/revoke       RFC 7009
    POST /mcp                JSON-RPC over Streamable HTTP, answered as plain JSON
    POST /rig/next, /rig/answer, /rig/code, /rig/links, /rig/revoke      a rig, with its key

Codes, keys and tokens are kept only as SHA-256. Standard library only, and
nothing of TelescopeYoke's is imported: this one file is what is deployed.
"""
import argparse
import base64
import collections
import hashlib
import hmac
import html
import json
import os
import re
import secrets
import select
import socket
import sqlite3
import sys
import threading
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

CALLBACKS = re.compile(r"https://(claude\.ai|claude\.com)/api/mcp/auth_callback"
                       r"|https://chatgpt\.com/connector_platform_oauth_redirect"
                       r"|https://chatgpt\.com/connector/oauth/[A-Za-z0-9_-]{1,100}")
ORIGINS = ("https://claude.ai", "https://claude.com", "https://chatgpt.com")
SCOPE = "telescope.read"
METHODS = ("initialize", "ping", "tools/list", "tools/call", "resources/list", "resources/read")
KEPT = ("initialize", "tools/list", "resources/list")       # the same whoever asks: told while the rig is away
CHALLENGE = re.compile(r"[A-Za-z0-9_-]{43}")
CODE_S, PAIR_S, ACCESS_S, REFRESH_S = 300, 600, 3600, 60 * 86400
REUSE_S = 60            # a refresh asked for again this soon is a lost answer, not a stolen token
HOLD_S = 20             # how long a rig's question for work is held
AWAY_S = 30             # no word from a rig for this long: it is away
ANSWER_S = 90           # Cloudflare gives up on an answer at 100 s
QUEUE = 8               # questions waiting for one rig
BODY, ANSWER = 64 * 1024, 1024 * 1024
SCHEMA = """
CREATE TABLE IF NOT EXISTS rigs (id TEXT PRIMARY KEY, name TEXT NOT NULL, key TEXT UNIQUE NOT NULL, added REAL, seen REAL);
CREATE TABLE IF NOT EXISTS pairs (code TEXT PRIMARY KEY, rig TEXT NOT NULL, expires REAL NOT NULL);
CREATE TABLE IF NOT EXISTS links (id TEXT PRIMARY KEY, rig TEXT NOT NULL, client TEXT, host TEXT, made REAL, used REAL);
CREATE TABLE IF NOT EXISTS codes (code TEXT PRIMARY KEY, link TEXT NOT NULL, client TEXT, redirect TEXT, challenge TEXT, expires REAL);
CREATE TABLE IF NOT EXISTS tokens (token TEXT PRIMARY KEY, kind TEXT NOT NULL, link TEXT NOT NULL, client TEXT, expires REAL, spent REAL);
CREATE TABLE IF NOT EXISTS kept (rig TEXT, method TEXT, answer TEXT, PRIMARY KEY (rig, method));
CREATE TABLE IF NOT EXISTS secret (one INTEGER PRIMARY KEY CHECK (one = 1), value TEXT NOT NULL);
"""


def digest(text):
    return hashlib.sha256(str(text).encode()).hexdigest()


def b64(data):
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def tidy(code):
    """A typed code as it was made: capitals, no spaces or dashes."""
    return re.sub(r"[^A-Z0-9]", "", str(code).upper())


class Store:
    """The relay's own records, one connection behind one lock."""

    def __init__(self, path):
        self.db = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
        self.db.row_factory = sqlite3.Row
        self.lock = threading.RLock()
        self.db.executescript("PRAGMA journal_mode=WAL; PRAGMA secure_delete=ON;" + SCHEMA)
        self.db.execute("INSERT OR IGNORE INTO secret VALUES (1, ?)", (secrets.token_hex(32),))
        self.secret = self.one("SELECT value FROM secret")["value"].encode()

    def __enter__(self):
        """All of it or none, and nobody else between."""
        self.lock.acquire()
        self.db.execute("BEGIN IMMEDIATE")
        return self

    def __exit__(self, kind, *_):
        self.db.execute("ROLLBACK" if kind else "COMMIT")
        self.lock.release()

    def one(self, sql, *values):
        with self.lock:
            return self.db.execute(sql, values).fetchone()

    def all(self, sql, *values):
        with self.lock:
            return self.db.execute(sql, values).fetchall()

    def do(self, sql, *values):
        with self.lock:
            return self.db.execute(sql, values).rowcount

    # rigs
    def add(self, name):
        rig, key = secrets.token_hex(8), "tyrig_" + secrets.token_urlsafe(32)
        self.do("INSERT INTO rigs VALUES (?, ?, ?, ?, NULL)", rig, name, digest(key), time.time())
        return rig, key

    def remove(self, rig):
        with self:
            self.unlink(rig)
            self.do("DELETE FROM pairs WHERE rig = ?", rig)
            self.do("DELETE FROM kept WHERE rig = ?", rig)
            return self.do("DELETE FROM rigs WHERE id = ?", rig)

    def rig(self, key):
        return self.one("SELECT * FROM rigs WHERE key = ?", digest(key))

    def pair(self, rig, code):
        """`code` is already a digest: the relay never sees the code before someone types it."""
        with self:
            self.do("DELETE FROM pairs WHERE rig = ? OR expires < ?", rig, time.time())     # the newest only
            self.do("INSERT INTO pairs VALUES (?, ?, ?)", code, rig, time.time() + PAIR_S)

    def links(self, rig):
        return [dict(r) for r in self.all("SELECT id, client, host, made, used FROM links WHERE rig = ? ORDER BY made", rig)]

    def unlink(self, rig, link=None):
        """End one connection, or all a rig has: its tokens stop at once."""
        gone = [r["id"] for r in self.all("SELECT id FROM links WHERE rig = ? AND (? IS NULL OR id = ?)", rig, link, link)]
        for one in gone:
            for table in ("tokens", "codes"):
                self.do(f"DELETE FROM {table} WHERE link = ?", one)
            self.do("DELETE FROM links WHERE id = ?", one)
        return len(gone)


class OAuth:
    def __init__(self, store, origin):
        self.store, self.origin, self.resource = store, origin, origin + "/mcp"

    def resource_metadata(self):
        return {"resource": self.resource, "authorization_servers": [self.origin], "scopes_supported": [SCOPE],
                "bearer_methods_supported": ["header"], "resource_name": "TelescopeYoke"}

    def server_metadata(self):
        o = self.origin
        return {"issuer": o, "authorization_endpoint": o + "/oauth/authorize", "token_endpoint": o + "/oauth/token",
                "registration_endpoint": o + "/oauth/register", "revocation_endpoint": o + "/oauth/revoke",
                "response_types_supported": ["code"], "grant_types_supported": ["authorization_code", "refresh_token"],
                "code_challenge_methods_supported": ["S256"], "token_endpoint_auth_methods_supported": ["none"],
                "revocation_endpoint_auth_methods_supported": ["none"], "scopes_supported": [SCOPE],
                "authorization_response_iss_parameter_supported": True}

    def sign(self, text):
        return b64(hmac.new(self.store.secret, text.encode(), hashlib.sha256).digest())

    def register(self, body):
        uris = body.get("redirect_uris") if isinstance(body, dict) else None
        if not isinstance(uris, list) or not 0 < len(uris) <= 5 or not all(
                isinstance(u, str) and CALLBACKS.fullmatch(u) for u in uris):
            return 400, {"error": "invalid_redirect_uri", "error_description": "only Claude's and ChatGPT's own callbacks"}
        name = "".join(c for c in str(body.get("client_name") or "") if c.isprintable())[:60] or "An AI chat"
        claims = b64(json.dumps({"r": uris, "n": name}, separators=(",", ":")).encode())
        return 201, {"client_id": f"{claims}.{self.sign(claims)}", "client_id_issued_at": int(time.time()), "client_name": name,
                     "redirect_uris": uris, "grant_types": ["authorization_code", "refresh_token"],
                     "response_types": ["code"], "token_endpoint_auth_method": "none", "scope": SCOPE}

    def client(self, client_id):
        claims, _, signature = str(client_id).partition(".")
        if not hmac.compare_digest(signature.encode(), self.sign(claims).encode()):
            return None
        return json.loads(base64.urlsafe_b64decode(claims + "=" * (-len(claims) % 4)))

    def back(self, ask, **answer):
        """The callback with an answer; `iss` always (RFC 9207)."""
        return ask["redirect_uri"] + "?" + urllib.parse.urlencode(
            {**answer, **({"state": ask["state"]} if ask.get("state") else {}), "iss": self.origin})

    def asked(self, query):
        """(request, None), or (None, where to send the browser). Raises ValueError for a client or callback that is
        not one of ours: that is said on the page, never redirected to (RFC 6749 4.1.2.1)."""
        client = self.client(query.get("client_id", ""))
        if not client or query.get("redirect_uri") not in client["r"]:
            raise ValueError("not a chat this relay knows")
        ask = {k: query[k] for k in ("client_id", "redirect_uri", "state", "code_challenge") if query.get(k)}
        if query.get("response_type") != "code":
            return None, self.back(ask, error="unsupported_response_type")
        if query.get("code_challenge_method") != "S256" or not CHALLENGE.fullmatch(query.get("code_challenge", "")):
            return None, self.back(ask, error="invalid_request")
        if not self.ours(query.get("resource")):
            return None, self.back(ask, error="invalid_target")
        return dict(ask, name=client["n"]), None

    def ours(self, resource):
        return not resource or resource.rstrip("/") in (self.resource, self.origin)

    def allow(self, ask, typed):
        """Where to send the browser once a good one-time code is typed, or None."""
        with self.store as s:
            pair = s.one("SELECT rig FROM pairs WHERE code = ? AND expires > ?", digest(tidy(typed)), time.time())
            if not pair:
                return None
            s.do("DELETE FROM pairs WHERE rig = ?", pair["rig"])
            link, code, now = secrets.token_hex(8), secrets.token_urlsafe(32), time.time()
            s.do("INSERT INTO links VALUES (?, ?, ?, ?, ?, NULL)", link, pair["rig"], ask["name"],
                 urllib.parse.urlsplit(ask["redirect_uri"]).hostname, now)
            s.do("DELETE FROM codes WHERE expires < ?", now)
            s.do("INSERT INTO codes VALUES (?, ?, ?, ?, ?, ?)", digest(code), link, ask["client_id"], ask["redirect_uri"],
                 ask["code_challenge"], now + CODE_S)
        return self.back(ask, code=code)

    def token(self, form):
        bad = 400, {"error": "invalid_grant"}
        if not self.ours(form.get("resource")):
            return 400, {"error": "invalid_target"}
        now, client = time.time(), form.get("client_id", "")
        with self.store as s:
            if form.get("grant_type") == "authorization_code":
                held = s.one("SELECT * FROM codes WHERE code = ?", digest(form.get("code", "")))
                s.do("DELETE FROM codes WHERE code = ?", digest(form.get("code", "")))      # once, right or wrong
                challenge = b64(hashlib.sha256(form.get("code_verifier", "").encode()).digest())
                if (not held or held["expires"] < now or held["client"] != client or held["redirect"] != form.get("redirect_uri")
                        or not hmac.compare_digest(challenge, held["challenge"])):
                    return bad
                return 200, self.issue(s, held["link"], client)
            if form.get("grant_type") == "refresh_token":
                held = s.one("SELECT * FROM tokens WHERE token = ? AND kind = 'refresh'", digest(form.get("refresh_token", "")))
                if not held or held["expires"] < now or held["client"] != client:
                    return bad
                if held["spent"] and now - held["spent"] > REUSE_S:
                    # A spent token coming back is a copy in someone's hands: the whole connection ends (OAuth 2.1, 4.3.1).
                    s.do("DELETE FROM tokens WHERE link = ?", held["link"])
                    s.do("DELETE FROM links WHERE id = ?", held["link"])
                    return bad
                s.do("UPDATE tokens SET spent = COALESCE(spent, ?) WHERE token = ?", now, held["token"])
                return 200, self.issue(s, held["link"], client)
        return 400, {"error": "unsupported_grant_type"}

    def issue(self, s, link, client):
        now, access, refresh = time.time(), secrets.token_urlsafe(32), secrets.token_urlsafe(32)
        s.do("DELETE FROM tokens WHERE expires < ?", now)
        for token, kind, life in ((access, "access", ACCESS_S), (refresh, "refresh", REFRESH_S)):
            s.do("INSERT INTO tokens VALUES (?, ?, ?, ?, ?, NULL)", digest(token), kind, link, client, now + life)
        return {"access_token": access, "token_type": "Bearer", "expires_in": ACCESS_S, "refresh_token": refresh, "scope": SCOPE}

    def revoke(self, form):
        """RFC 7009: the token's whole connection; 200 whether or not it was one."""
        with self.store as s:
            held = s.one("SELECT link FROM tokens WHERE token = ? AND client = ?", digest(form.get("token", "")), form.get("client_id", ""))
            if held:
                s.do("DELETE FROM tokens WHERE link = ?", held["link"])
                s.do("DELETE FROM links WHERE id = ?", held["link"])

    def holder(self, header):
        """The connection a bearer token belongs to, its rig with it, or None."""
        scheme, _, token = (header or "").partition(" ")
        if scheme.lower() != "bearer":
            return None
        row = self.store.one("SELECT links.*, rigs.name AS rig_name, rigs.seen FROM tokens JOIN links ON links.id = tokens.link "
                             "JOIN rigs ON rigs.id = links.rig WHERE token = ? AND kind = 'access' AND expires > ?",
                             digest(token.strip()), time.time())
        if row:
            self.store.do("UPDATE links SET used = ? WHERE id = ?", time.time(), row["id"])
        return row


class Switchboard:
    """Questions waiting for each rig, and the answers on their way back."""

    def __init__(self):
        self.changed = threading.Condition()
        self.waiting = collections.defaultdict(collections.deque)
        self.open, self.seen, self.run = {}, {}, {}

    def here(self, rig):
        return time.monotonic() - self.seen.get(rig, -AWAY_S) < AWAY_S

    def ask(self, rig, message, client, wait=None, link=None):
        """The rig's answer, or 'away', 'busy' or 'slow'."""
        ident = secrets.token_hex(12)
        with self.changed:
            if not self.here(rig):
                return "away"
            if len(self.waiting[rig]) >= QUEUE:
                return "busy"
            work = {"id": ident, "message": message, "client": client, "link": link}
            held = self.open[ident] = {"rig": rig, "answer": None, "work": work, "given": None}
            self.waiting[rig].append(work)
            self.changed.notify_all()
            until = time.monotonic() + (wait or ANSWER_S)
            try:
                while held["answer"] is None:
                    left = until - time.monotonic()
                    if left <= 0:
                        return "slow"
                    if held["given"] is None and not self.here(rig):
                        return "away"           # nobody has come for it, and nobody is there
                    self.changed.wait(min(left, 1.0))
                return held["answer"]
            finally:
                del self.open[ident]
                self.waiting[rig] = collections.deque(q for q in self.waiting[rig] if q["id"] != ident)

    def next(self, rig, hold=None, run=None, alive=lambda: True):
        """The next question for a rig, or None after `hold` seconds. `run` names the rig's process: when a new one
        asks, what the old one was given and never answered is asked again, and the old one's lines get nothing more.
        `alive` says whether whoever asked is still on the line."""
        with self.changed:
            self.seen[rig] = time.monotonic()
            if self.run.get(rig) != run:
                self.run[rig] = run
                for held in self.open.values():
                    if held["rig"] == rig and held["given"] is not None and held["answer"] is None:
                        held["given"] = None
                        self.waiting[rig].append(held["work"])
                self.changed.notify_all()
            until = time.monotonic() + (HOLD_S if hold is None else hold)
            while self.run.get(rig) == run and alive():
                if self.waiting[rig]:
                    work = self.waiting[rig].popleft()
                    self.open[work["id"]]["given"] = run or "?"
                    self.seen[rig] = time.monotonic()
                    return work
                left = until - time.monotonic()
                if left <= 0:
                    self.seen[rig] = time.monotonic()
                    return None
                self.changed.wait(min(left, 1.0))
            return None

    def answer(self, rig, ident, answer):
        """Only the rig that was asked may answer."""
        with self.changed:
            self.seen[rig] = time.monotonic()
            held = self.open.get(ident)
            if not held or held["rig"] != rig:
                return False
            held["answer"] = answer
            self.changed.notify_all()
            return True


PAGE = """<!doctype html><html lang="en-GB"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex, nofollow"><title>TelescopeYoke</title><style>
body{{background:#0b0f17;color:#e6e9ef;font:17px/1.5 system-ui,sans-serif;margin:0}}main{{max-width:30rem;margin:8vh auto;padding:0 1.2rem}}
h1{{font-size:1.4rem}}input[name=pair]{{width:100%;box-sizing:border-box;font:1.5rem ui-monospace,monospace;letter-spacing:.1em;
padding:.6rem;border-radius:.5rem;border:1px solid #55607a;background:#141a26;color:inherit;text-transform:uppercase}}
button{{font:inherit;padding:.6rem 1.4rem;border-radius:.5rem;border:1px solid #55607a;margin:1rem .6rem 0 0;background:#141a26;color:inherit}}
button[value=allow]{{background:#e6e9ef;color:#0b0f17}}code{{background:#141a26;padding:.1rem .3rem}}.bad{{color:#ff9d8a}}</style></head><body><main>
{}</main></body></html>"""


def consent(ask, problem=""):
    e = html.escape
    fields = {"response_type": "code", "code_challenge_method": "S256", **{k: v for k, v in ask.items() if k != "name"}}
    hidden = "".join(f'<input type="hidden" name="{e(k)}" value="{e(v)}">' for k, v in fields.items())
    host = e(urllib.parse.urlsplit(ask["redirect_uri"]).hostname or "")
    return PAGE.format(f"""<h1>Connect your telescope to a chat</h1>
<p>An account at <b>{host}</b> asks to read your telescope: tonight's plan, the sky, guiding, the imaging run and what is plugged in.
It can only read. It cannot move the telescope, use the camera or change anything, unless someone at the telescope's computer
separately permits this chat to run a night.</p>
<p>On the telescope's computer, run <code>./ty chatlink code</code> and type the code it shows.</p>
{f'<p class="bad" role="alert">{e(problem)}</p>' if problem else ''}
<form method="post" action="/oauth/authorize">{hidden}<label for="pair">One-time code</label>
<input id="pair" name="pair" autocomplete="off" autocapitalize="characters" spellcheck="false" maxlength="40" autofocus>
<button name="action" value="allow">Allow</button><button name="action" value="deny">Deny</button></form>
<p><b>Only do this if you have just asked your own chat to connect.</b> If someone sent you this page, choose Deny: it would connect
their account, not yours.</p>""")


class Handler(BaseHTTPRequestHandler):
    server_version, sys_version, protocol_version, timeout = "relay", "", "HTTP/1.1", 60
    oauth = board = None

    def log_message(self, *_):
        pass                # note() says what is worth keeping: never a query, a token or an answer

    def note(self, what):
        print(f"{time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())} {what}", flush=True)

    def send(self, status, body=b"", kind="application/json", **headers):
        if isinstance(body, (dict, list)):
            body = json.dumps(body).encode()
        elif isinstance(body, str):
            body = body.encode()
        self.send_response(status)
        if status != 204:
            self.send_header("Content-Length", str(len(body)))
        if body:
            self.send_header("Content-Type", kind)
        safe = {"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer",
                "X-Robots-Tag": "noindex", "Strict-Transport-Security": "max-age=31536000",
                # The form's answer is a redirect to the chat, which a browser holds to form-action too.
                "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; frame-ancestors 'none'; "
                                           "base-uri 'none'; form-action 'self' " + " ".join(ORIGINS)}
        for name, value in {**safe, **{k.replace("_", "-"): v for k, v in headers.items()}}.items():
            self.send_header(name, value)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def page(self, status, words):
        self.send(status, PAGE.format(f"<h1>TelescopeYoke</h1><p>{html.escape(words)}</p>"), "text/html; charset=utf-8")

    def body(self, limit=BODY):
        """The request's body, or None once a refusal has been sent."""
        try:
            length = int(self.headers.get("Content-Length") or -1)
        except ValueError:
            length = -1
        if length < 0 or length > limit or self.headers.get("Transfer-Encoding"):
            self.close_connection = True
            self.send(413 if length > limit else 411, {"error": "invalid_request"})
            return None
        return self.rfile.read(length)

    def json_body(self, limit=BODY):
        """(True, value), or (False, None) once a refusal has been sent."""
        raw = self.body(limit)
        if raw is None:
            return False, None
        try:
            return True, json.loads(raw)
        except (ValueError, RecursionError):
            self.send(400, {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Parse error"}})
            return False, None

    def form(self):
        """A form's fields, one value each, or None once a refusal has been sent."""
        raw = self.body()
        if raw is None:
            return None
        got = urllib.parse.parse_qs(raw.decode("utf-8", "replace"), keep_blank_values=True, max_num_fields=30)
        if any(len(v) > 1 for v in got.values()):
            self.send(400, {"error": "invalid_request"})
            return None
        return {k: v[0] for k, v in got.items()}

    def do_GET(self):
        path, _, query = self.path.partition("?")
        if path in ("/.well-known/oauth-protected-resource", "/.well-known/oauth-protected-resource/mcp"):
            return self.send(200, self.oauth.resource_metadata())
        if path in ("/.well-known/oauth-authorization-server", "/.well-known/oauth-authorization-server/mcp"):
            return self.send(200, self.oauth.server_metadata())
        if path == "/oauth/authorize":
            got = urllib.parse.parse_qs(query, max_num_fields=30)
            return self.authorize({k: v[0] for k, v in got.items() if len(v) == 1})
        if path == "/mcp":
            return self.send(405, {"error": "method_not_allowed"}, Allow="POST") if self.oauth.holder(
                self.headers.get("Authorization")) else self.unauthorised()
        if path == "/health":
            return self.send(200, {"ok": True})
        if path == "/robots.txt":
            return self.send(200, "User-agent: *\nDisallow: /\n", "text/plain")
        self.send(404, {"error": "not_found"})

    do_HEAD = do_GET

    def do_DELETE(self):
        self.send(405, {"error": "method_not_allowed"}, Allow="POST")

    def do_POST(self):
        path = self.path.partition("?")[0]
        if path == "/mcp":
            return self.mcp()
        if path.startswith("/rig/"):
            return self.rig(path[5:])
        if path == "/oauth/register":
            fine, body = self.json_body()
            if fine:
                status, answer = self.oauth.register(body)
                self.note(f"register {status}")
                self.send(status, answer)
            return None
        if path in ("/oauth/authorize", "/oauth/token", "/oauth/revoke"):
            form = self.form()
            if form is None:
                return None
            if path == "/oauth/authorize":
                return self.authorize(form, posted=True)
            if path == "/oauth/revoke":
                self.oauth.revoke(form)
                return self.send(200, {})
            status, answer = self.oauth.token(form)
            self.note(f"token {form.get('grant_type', '')[:20]!r} {status}")
            return self.send(status, answer)
        self.close_connection = True        # its body was not read
        self.send(404, {"error": "not_found"})

    def authorize(self, query, posted=False):
        try:
            ask, back = self.oauth.asked(query)
        except ValueError:
            return self.page(400, "This request did not come from a chat this relay knows. Start again from your chat's connector settings.")
        if back:
            return self.send(303, Location=back)
        if not posted:
            return self.send(200, consent(ask), "text/html; charset=utf-8")
        if query.get("action") != "allow":
            return self.send(303, Location=self.oauth.back(ask, error="access_denied"))
        back = self.oauth.allow(ask, query.get("pair", ""))
        self.note(f"allow {'given' if back else 'refused: wrong or old code'}")
        if back:
            return self.send(303, Location=back)
        return self.send(403, consent(ask, "That code is not right, or its ten minutes are over. Make a new one and try again."),
                         "text/html; charset=utf-8")

    def unauthorised(self):
        had = ', error="invalid_token"' if self.headers.get("Authorization") else ""
        self.close_connection = True        # a body may not have been read
        self.send(401, {"error": "invalid_token" if had else "unauthorized"}, WWW_Authenticate=(
            f'Bearer resource_metadata="{self.oauth.origin}/.well-known/oauth-protected-resource", scope="{SCOPE}"{had}'))

    def mcp(self):
        origin = self.headers.get("Origin")
        if origin and origin not in ORIGINS:            # another site's page in someone's browser
            self.close_connection = True
            return self.send(403, {"error": "forbidden_origin"})
        link = self.oauth.holder(self.headers.get("Authorization"))
        if not link:
            return self.unauthorised()
        fine, message = self.json_body()
        if not fine:
            return None
        method = message.get("method") if isinstance(message, dict) else None
        ident = message.get("id") if isinstance(message, dict) else None

        def fail(code, words):
            return self.send(200, {"jsonrpc": "2.0", "id": ident, "error": {"code": code, "message": words}})
        if not isinstance(message, dict) or not isinstance(ident, (str, int, type(None))):
            ident = None
            return fail(-32600, "Invalid request")
        if ident is None or not isinstance(method, str):
            return self.send(202)                       # a notification, or an answer to nothing we asked
        if method not in METHODS:
            return fail(-32601, "Method not found")
        if method == "ping":
            return self.send(200, {"jsonrpc": "2.0", "id": ident, "result": {}})
        began = time.monotonic()
        got = self.board.ask(link["rig"], message, f"{link['client']} at {link['host']}", link=link["id"])
        self.note(f"rig {link['rig']} {method}: {got if isinstance(got, str) else 'answered'} in {time.monotonic() - began:.1f} s")
        if isinstance(got, dict):
            if method in KEPT and "result" in got:
                self.oauth.store.do("INSERT OR REPLACE INTO kept VALUES (?, ?, ?)", link["rig"], method, json.dumps(got["result"]))
            return self.send(200, dict(got, jsonrpc="2.0", id=ident))
        if method in KEPT:
            kept = self.oauth.store.one("SELECT answer FROM kept WHERE rig = ? AND method = ?", link["rig"], method)
            if kept:
                return self.send(200, {"jsonrpc": "2.0", "id": ident, "result": json.loads(kept["answer"])})
        seen = time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime(link["seen"])) if link["seen"] else "never"
        words = {"away": f"The telescope's computer is not connected (last heard from: {seen}). It may be off, asleep or without internet. "
                         "Nothing is known of the telescope or its sky now; its own night's work does not depend on this connection.",
                 "busy": "The telescope's computer has too many questions waiting. Try again in a minute.",
                 "slow": "The telescope's computer took too long to answer. It is connected; try again, or ask for less."}[got]
        if method == "tools/call":
            return self.send(200, {"jsonrpc": "2.0", "id": ident, "result": {"content": [{"type": "text", "text": words}], "isError": True}})
        return fail(-32000, words)

    def connected(self):
        """Whether whoever sent this request is still there to hear the answer."""
        try:
            return not select.select([self.connection], [], [], 0)[0] or bool(self.connection.recv(1, socket.MSG_PEEK))
        except (OSError, ValueError):
            return False

    def rig(self, what):
        store = self.oauth.store
        scheme, _, key = (self.headers.get("Authorization") or "").partition(" ")
        rig = store.rig(key) if scheme == "Bearer" and key else None
        if not rig:
            self.close_connection = True
            return self.send(401, {"error": "unknown_rig"})
        fine, body = self.json_body(ANSWER)
        if not fine:
            return None
        body = body if isinstance(body, dict) else {}
        store.do("UPDATE rigs SET seen = ? WHERE id = ?", time.time(), rig["id"])
        if what == "next":
            work = self.board.next(rig["id"], run=str(body.get("run"))[:40], alive=self.connected)
            return self.send(200, work) if work else self.send(204)
        if what == "answer":
            fine = isinstance(body.get("answer"), dict) and self.board.answer(rig["id"], body.get("id"), body["answer"])
            return self.send(200 if fine else 410, {"ok": fine})
        if what == "code":
            if not re.fullmatch(r"[0-9a-f]{64}", str(body.get("code"))):
                return self.send(400, {"error": "invalid_request"})
            store.pair(rig["id"], body["code"])
            return self.send(200, {"minutes": PAIR_S // 60, "url": self.oauth.resource})
        if what == "links":
            return self.send(200, {"name": rig["name"], "url": self.oauth.resource, "links": store.links(rig["id"])})
        if what == "revoke":
            with store:
                gone = store.unlink(rig["id"], body.get("link"))
            self.note(f"rig {rig['id']} ended {gone} connection(s)")
            return self.send(200, {"ended": gone})
        return self.send(404, {"error": "not_found"})


class Server(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 64

    def handle_error(self, request, address):
        if not isinstance(sys.exc_info()[1], (ConnectionError, TimeoutError)):
            super().handle_error(request, address)


def server(store, origin, port, host="127.0.0.1"):
    handler = type("Bound", (Handler,), {"oauth": OAuth(store, origin.rstrip("/")), "board": Switchboard()})
    return Server((host, port), handler)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--db", required=True)
    does = ap.add_subparsers(dest="do", required=True)
    s = does.add_parser("serve")
    s.add_argument("--port", type=int, default=int(os.environ.get("PORT", 8099)))
    s.add_argument("--origin", required=True, help="this relay's own address, https://...")
    does.add_parser("add").add_argument("name")
    does.add_parser("list")
    does.add_parser("remove").add_argument("rig")
    args = ap.parse_args()
    os.umask(0o077)
    store = Store(args.db)
    if args.do == "serve":
        print(f"relay for {args.origin} on 127.0.0.1:{args.port}", flush=True)
        server(store, args.origin, args.port).serve_forever()
    elif args.do == "add":
        rig, key = store.add(args.name)
        print(f"rig {rig} ({args.name}). Its key, shown once:\n{key}")
    elif args.do == "list":
        for r in store.all("SELECT * FROM rigs"):
            print(r["id"], r["name"], "seen " + time.strftime("%Y-%m-%d %H:%M", time.gmtime(r["seen"])) if r["seen"] else "never seen",
                  f"{len(store.links(r['id']))} connection(s)")
    else:
        print("removed" if store.remove(args.rig) else "no such rig")


if __name__ == "__main__":
    main()
