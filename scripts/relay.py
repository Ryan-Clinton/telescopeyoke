#!/usr/bin/env python3
"""The relay between an ordinary AI chat and someone's telescope.

    relay.py --db FILE serve --port 8099 --origin https://relay.example
    relay.py --db FILE add NAME        a new rig: prints its key, once (--pretend: a pretend telescope)
    relay.py --db FILE list | remove RIG
    relay.py --db FILE open | close    whether a telescope may get its own key (closed until opened)
    relay.py --db FILE reviewer RIG LOGIN      a directory reviewer's sign-in, to a pretend telescope only: prints its password, once
    relay.py --db FILE challenge TOKEN         OpenAI's proof of the address

It runs on a web server, not beside a telescope. A chat (Claude, ChatGPT)
reaches it at /mcp; each rig dials out to it (chatlink.py), so a rig needs
no open port, address or account on the server. It knows many rigs: every
token belongs to one, and a question goes to that one and no other.

It holds no telescope's data and no way to act on one. What may be asked is
decided again on the rig. There are two doors, and a sign-in at one is no
good at the other:

    /mcp    a person's own connector: what each chat may do is the rig's to say
    /telescope   the public one, for the directories: the tools in PUBLIC, which read, and in ACTING, which run the telescope, and no
            others, whatever the rig offers. The relay says what they are itself, so they are the same for everybody. Which chat
            may use ACTING's is the rig's to say, and it says none until its owner permits one

    GET  /.well-known/oauth-protected-resource[/mcp, /telescope]    RFC 9728
    GET  /.well-known/oauth-authorization-server        RFC 8414
    POST /oauth/register     RFC 7591. Only the callbacks in CALLBACKS; the client ID is its
                             own registration, signed, so nothing is stored for a stranger
    GET, POST /oauth/authorize   asks for the one-time code made on the telescope's computer
                             (./ty chatlink code): that is the sign-in, and says which rig
    POST /oauth/token        PKCE S256; an access token for an hour, a refresh token used once
    POST /oauth/revoke       RFC 7009
    POST /mcp, /telescope    JSON-RPC over Streamable HTTP, answered as plain JSON
    POST /rig/register       a new telescope's key, while registration is open
    POST /rig/next, /rig/answer, /rig/code, /rig/links, /rig/revoke, /rig/offers, /rig/rekey, /rig/delete      a rig, with its key

Codes, keys and tokens are kept only as SHA-256. Standard library only, and
nothing of TelescopeYoke's is imported: this file, with relay_tools.json beside it, is what is deployed.
"""
import argparse
import base64
import collections
import functools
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
from pathlib import Path

CALLBACKS = re.compile(r"https://(claude\.ai|claude\.com)/api/mcp/auth_callback"
                       r"|https://chatgpt\.com/connector_platform_oauth_redirect"
                       r"|https://chatgpt\.com/connector/oauth/[A-Za-z0-9_-]{1,100}")
ORIGINS = ("https://claude.ai", "https://claude.com", "https://chatgpt.com")
READ, CONTROL = "telescope.read", "telescope.control"      # CONTROL only at the public door: at /mcp what a chat may do is the rig's alone to say
SCOPES = {"mcp": (READ,), "telescope": (READ, CONTROL)}
ACTING = Path(__file__).with_name("relay_tools.json")       # written by ./ty chattools --public
METHODS = ("initialize", "ping", "tools/list", "tools/call", "resources/list", "resources/read")
KEPT = ("initialize", "tools/list", "resources/list")       # the same whoever asks: told while the rig is away
READING = ("initialize", "ping", "tools/list", "tools/call")        # at /telescope
PROTOCOLS = ("2025-06-18", "2025-03-26", "2024-11-05")
PRIVACY = "https://ryanclinton.uk/projects/telescopeyoke/privacy/"
A_DAY, RIGS_MOST = 40, 2000             # new telescopes: in a day, and in all
UNUSED_S, SILENT_S = 7 * 86400, 180 * 86400     # one that registered itself goes: no chat in a week, or not heard from in this long
CHALLENGE = re.compile(r"[A-Za-z0-9_-]{43}")
CODE_S, PAIR_S, ACCESS_S, REFRESH_S = 300, 600, 3600, 60 * 86400
REUSE_S = 60            # a refresh asked for again this soon is a lost answer, not a stolen token
HOLD_S = 20             # how long a rig's question for work is held
AWAY_S = 30             # no word from a rig for this long: it is away
ANSWER_S = 90           # Cloudflare gives up on an answer at 100 s
QUEUE = 40              # questions waiting for one rig: Claude asked 26 at once (1 January 2027), most answered in a second or two
BODY, ANSWER = 64 * 1024, 1024 * 1024
SCHEMA = """
CREATE TABLE IF NOT EXISTS rigs (id TEXT PRIMARY KEY, name TEXT NOT NULL, key TEXT UNIQUE NOT NULL, added REAL, seen REAL);
CREATE TABLE IF NOT EXISTS pairs (code TEXT PRIMARY KEY, rig TEXT NOT NULL, expires REAL NOT NULL);
CREATE TABLE IF NOT EXISTS links (id TEXT PRIMARY KEY, rig TEXT NOT NULL, client TEXT, host TEXT, made REAL, used REAL);
CREATE TABLE IF NOT EXISTS codes (code TEXT PRIMARY KEY, link TEXT NOT NULL, client TEXT, redirect TEXT, challenge TEXT, expires REAL);
CREATE TABLE IF NOT EXISTS tokens (token TEXT PRIMARY KEY, kind TEXT NOT NULL, link TEXT NOT NULL, client TEXT, expires REAL, spent REAL);
DROP TABLE IF EXISTS kept;
CREATE TABLE IF NOT EXISTS lists (link TEXT, method TEXT, answer TEXT, PRIMARY KEY (link, method));
CREATE TABLE IF NOT EXISTS secret (one INTEGER PRIMARY KEY CHECK (one = 1), value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS settings (name TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS reviewers (login TEXT PRIMARY KEY, password TEXT NOT NULL, rig TEXT NOT NULL);
"""
# Added to records that were there before: `own`, it registered itself; `offers`, a digest of who may do what there.
ADDED = {"rigs": ("own INTEGER NOT NULL DEFAULT 0", "pretend INTEGER NOT NULL DEFAULT 0", "offers TEXT"),
         "links": ("door TEXT NOT NULL DEFAULT 'mcp'", "scope TEXT NOT NULL DEFAULT 'telescope.read'")}


def number(what, low, high):
    return {"type": "integer", "description": what, "minimum": low, "maximum": high}


# The public door's tools that read, for every chat: name: (what it does, its values, those required, reaches the public internet).
# chatlink.py answers them through publicview.py, which keeps the answers short and leaves out where the telescope is.
# A description says what a tool returns, and never what the AI should do: Anthropic's policy, 2F. The directories' rules, which hold for
# every change here: docs/development/directory-rules.md.
PUBLIC = {
    "get_status": ("The state of the user's telescope: mount, camera, imaging run and plate solver, each as a fixed word such as idle or capturing.",
                   {}, [], False),
    "get_sky_now": ("The sky over the user's telescope as observed now, not forecast: satellite, the three nearest airports' cloud, rain radar and "
                    "the telescope's own camera. Each is live, stale or unavailable, with its age in seconds.", {}, [], True),
    "get_night_plan": ("Tonight at the user's telescope, from forecasts: whether it is worth observing, the clear and dark hours, the Moon and the five best "
                       "targets.", {"detail": {"type": "boolean", "description": "also the notes behind the verdict, and twelve targets"}}, [], True),
    "list_targets": ("Objects to observe tonight from the user's site, best first, with when and where in the sky each is best.",
                     {"limit": number("how many; 10 without it", 1, 30), "now_only": {"type": "boolean", "description": "only those up now"},
                      "kind": {"type": "string", "description": "e.g. galaxy, planet, globular, nebula", "maxLength": 30}}, [], True),
    "get_target": ("One astronomical object: where it is in the user's sky now, and whether the telescope could point at it.",
                   {"name": {"type": "string", "description": "e.g. M27, NGC 7000, Ring Nebula, Vega", "minLength": 1, "maxLength": 60}}, ["name"], False),
    "simulate_goto": ("Whether the telescope could be pointed at a target now, within its height and mount limits, and why not. A calculation: nothing moves.",
                      {"target": {"type": "string", "description": "e.g. M27", "minLength": 1, "maxLength": 60}}, ["target"], False),
    "get_current_session": ("The newest imaging run: its target, the frames taken, kept and rejected with the reasons, and the newest frame's star quality.",
                            {}, [], False),
    "get_guiding": ("How the autoguiding is going, from PHD2: its state now, and its newest session's error in arcseconds, ten minutes at a time.", {}, [], False),
    "get_schedule": ("The night's observing steps in order, with their times and how each went.", {}, [], False),
    "get_night_results": ("What one night's observing got, run by run.",
                          {"night": {"type": "string", "description": "YYYY-MM-DD; last night without it", "pattern": r"^\d{4}-\d\d-\d\d$"}}, [], False),
    "get_light_collected": ("How much light a target has had over all nights: each session's frames and minutes taken and kept, its filter and gain.",
                            {"target": {"type": "string", "description": "e.g. M31", "minLength": 1, "maxLength": 60}}, ["target"], False),
    "get_picture": ("A picture from the user's telescope: its newest frame, the stack so far, a finished picture of a target, the guiding graph or the guide camera's newest frame.",
                    {"which": {"type": "string", "enum": ["newest_frame", "stack", "finished", "combined", "guiding", "landmark", "look_around", "guide_camera"], "description":
                               "which picture; combined is every night of a target in one, and landmark and look_around are of what is round the telescope"},
                     "target": {"type": "string", "description": "for finished and combined: its target", "minLength": 1, "maxLength": 60}}, ["which"], False),
    "check_equipment": ("Which parts of the telescope answer (mount, camera, plate solver, planner) and what is wrong with any that do not.", {}, [], False),
}


def public_tools():
    named = {name: name.replace("_", " ").capitalize() for name in PUBLIC}
    return [{"name": name, "title": named[name], "description": what,
             "inputSchema": {"type": "object", "properties": values, "required": needed, "additionalProperties": False},
             "securitySchemes": [{"type": "oauth2", "scopes": [READ]}],
             "annotations": {"title": named[name], "readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": online}}
            for name, (what, values, needed, online) in PUBLIC.items()] + [
        {"name": name, "title": its["annotations"]["title"], **its, "securitySchemes": [{"type": "oauth2", "scopes": [READ, CONTROL]}]}
        for name, its in acting().items()]


@functools.cache
def acting():
    """The tools for a chat its telescope's owner has permitted."""
    return json.loads(ACTING.read_text(encoding="utf-8"))


def public_answer(method, params):
    """What the public door says without asking the telescope."""
    if method == "tools/list":
        return {"tools": public_tools()}
    asked = params.get("protocolVersion")
    return {"protocolVersion": asked if asked in PROTOCOLS else PROTOCOLS[0], "capabilities": {"tools": {}},
            "serverInfo": {"name": "telescopeyoke", "title": "TelescopeYoke", "version": "1.0"},
            "instructions": "The user's own telescope, through the TelescopeYoke software on its computer. " + ", ".join(PUBLIC) + " read it. The other "
                            "tools answer a chat that the telescope's owner has permitted at its computer, and those that use the camera or move the "
                            "telescope also need it armed there. A night that has been started runs on the telescope's computer: it goes on, "
                            "and parks, with the chat closed. Something that takes minutes returns a task, which get_task follows. Live readings carry a "
                            "state and an age. Times ending in Z are UTC."}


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
        for table, columns in ADDED.items():
            there = {row["name"] for row in self.db.execute(f"PRAGMA table_info({table})")}
            for column in columns:
                if column.split()[0] not in there:
                    self.db.execute(f"ALTER TABLE {table} ADD COLUMN {column}")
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
    def add(self, name, own=False, pretend=False):
        rig, key = secrets.token_hex(8), "tyrig_" + secrets.token_urlsafe(32)
        self.do("INSERT INTO rigs (id, name, key, added, own, pretend) VALUES (?, ?, ?, ?, ?, ?)", rig, name, digest(key), time.time(), own, pretend)
        return rig, key

    def register(self, name):
        """A new telescope's key, or why not."""
        with self:
            if not self.setting("open"):
                return "closed"
            self.sweep()
            if (self.one("SELECT COUNT(*) AS n FROM rigs WHERE own AND added > ?", time.time() - 86400)["n"] >= A_DAY
                    or self.one("SELECT COUNT(*) AS n FROM rigs")["n"] >= RIGS_MOST):
                return "full"
            return self.add(name, own=True)

    def rekey(self, rig):
        key = "tyrig_" + secrets.token_urlsafe(32)
        self.do("UPDATE rigs SET key = ? WHERE id = ?", digest(key), rig)
        return key

    def remove(self, rig):
        """A telescope and everything kept of it."""
        with self:
            self.unlink(rig)
            for table in ("pairs", "reviewers"):
                self.do(f"DELETE FROM {table} WHERE rig = ?", rig)
            return self.do("DELETE FROM rigs WHERE id = ?", rig)

    def sweep(self):
        """What is finished with: old codes and tokens, connections with no token left, telescopes that registered themselves and
        were never used or have gone. One added by hand is never swept."""
        now = time.time()
        with self.lock:
            for table in ("pairs", "codes", "tokens"):
                self.do(f"DELETE FROM {table} WHERE expires < ?", now)
            for table in ("codes", "tokens", "lists"):          # left by a connection that is gone
                self.do(f"DELETE FROM {table} WHERE link NOT IN (SELECT id FROM links)")
            for row in self.all("SELECT id, rig FROM links WHERE made < ? AND id NOT IN (SELECT link FROM tokens)", now - 3600):
                self.unlink(row["rig"], row["id"])
            for row in self.all("SELECT id FROM rigs WHERE own AND ((added < ? AND id NOT IN (SELECT rig FROM links)) OR COALESCE(seen, added) < ?)",
                                now - UNUSED_S, now - SILENT_S):
                self.unlink(row["id"])
                self.do("DELETE FROM pairs WHERE rig = ?", row["id"])
                self.do("DELETE FROM rigs WHERE id = ?", row["id"])

    def setting(self, name, value=None):
        if value is not None:
            self.do("INSERT OR REPLACE INTO settings VALUES (?, ?)", name, value)
        row = self.one("SELECT value FROM settings WHERE name = ?", name)
        return row["value"] if row else ""

    def reviewer(self, rig, login):
        """A login and password for a directory's reviewer, who has no telescope's computer to make a code on. To a pretend telescope only."""
        if not self.one("SELECT id FROM rigs WHERE id = ? AND pretend", rig):
            return None
        password = secrets.token_urlsafe(18)
        self.do("INSERT OR REPLACE INTO reviewers VALUES (?, ?, ?)", login, digest(password), rig)
        return password

    def offers(self, rig, now):
        """Who may do what at a telescope has changed: what its chats were told they had is forgotten, never told again while it is away."""
        with self:
            if self.do("UPDATE rigs SET offers = ? WHERE id = ? AND offers IS NOT ?", now, rig, now):
                self.do("DELETE FROM lists WHERE link IN (SELECT id FROM links WHERE rig = ?)", rig)

    def rig(self, key):
        return self.one("SELECT * FROM rigs WHERE key = ?", digest(key))

    def pair(self, rig, code):
        """`code` is already a digest: the relay never sees the code before someone types it."""
        with self:
            self.do("DELETE FROM pairs WHERE rig = ? OR expires < ?", rig, time.time())     # the newest only
            self.do("INSERT INTO pairs VALUES (?, ?, ?)", code, rig, time.time() + PAIR_S)

    def links(self, rig):
        return [dict(r) for r in self.all("SELECT id, client, host, made, used, door FROM links WHERE rig = ? ORDER BY made", rig)]

    def unlink(self, rig, link=None):
        """End one connection, or all a rig has: its tokens stop at once."""
        gone = [r["id"] for r in self.all("SELECT id FROM links WHERE rig = ? AND (? IS NULL OR id = ?)", rig, link, link)]
        for one in gone:
            self.end(one)
        return len(gone)

    def end(self, link):
        """All that is kept of one connection. Nothing else deletes one, so nothing of it is left behind."""
        for table in ("tokens", "codes", "lists"):
            self.do(f"DELETE FROM {table} WHERE link = ?", link)
        self.do("DELETE FROM links WHERE id = ?", link)


class OAuth:
    def __init__(self, store, origin):
        self.store, self.origin, self.resource = store, origin, origin + "/mcp"

    def resource_metadata(self, door="mcp"):
        return {"resource": f"{self.origin}/{door}", "authorization_servers": [self.origin], "scopes_supported": list(SCOPES[door]),
                "bearer_methods_supported": ["header"], "resource_name": "TelescopeYoke"}

    def server_metadata(self):
        o = self.origin
        return {"issuer": o, "authorization_endpoint": o + "/oauth/authorize", "token_endpoint": o + "/oauth/token",
                "registration_endpoint": o + "/oauth/register", "revocation_endpoint": o + "/oauth/revoke",
                "response_types_supported": ["code"], "grant_types_supported": ["authorization_code", "refresh_token"],
                "code_challenge_methods_supported": ["S256"], "token_endpoint_auth_methods_supported": ["none"],
                "revocation_endpoint_auth_methods_supported": ["none"], "scopes_supported": [READ, CONTROL],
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
                     "response_types": ["code"], "token_endpoint_auth_method": "none", "scope": f"{READ} {CONTROL}"}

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
        ask = {k: query[k] for k in ("client_id", "redirect_uri", "state", "code_challenge", "resource", "scope") if query.get(k)}
        if query.get("response_type") != "code":
            return None, self.back(ask, error="unsupported_response_type")
        if query.get("code_challenge_method") != "S256" or not CHALLENGE.fullmatch(query.get("code_challenge", "")):
            return None, self.back(ask, error="invalid_request")
        door = self.door(query.get("resource"))
        if not door:
            return None, self.back(ask, error="invalid_target")
        asked = ask.get("scope", "").split()        # all of the door's when it does not say; never more than it asks for
        return dict(ask, name=client["n"], door=door, granted=" ".join(s for s in SCOPES[door] if s == READ or not asked or s in asked)), None

    def door(self, resource):
        """Which door a sign-in is for, or None for one that is not here."""
        if not resource or resource.rstrip("/") in (self.resource, self.origin):
            return "mcp"
        return "telescope" if resource.rstrip("/") == self.origin + "/telescope" else None

    def allow(self, ask, typed, login="", password=""):
        """Where to send the browser once a good one-time code is typed (or, at the public door, a reviewer's login), or None."""
        with self.store as s:
            pair = s.one("SELECT rig FROM pairs WHERE code = ? AND expires > ?", digest(tidy(typed)), time.time())
            if pair:
                s.do("DELETE FROM pairs WHERE rig = ?", pair["rig"])
            elif ask["door"] == "telescope" and login:
                pair = s.one("SELECT rig FROM reviewers JOIN rigs ON rigs.id = rig WHERE login = ? AND password = ? AND pretend", login, digest(password))
            if not pair:
                return None
            link, code, now = secrets.token_hex(8), secrets.token_urlsafe(32), time.time()
            s.do("INSERT INTO links (id, rig, client, host, made, door, scope) VALUES (?, ?, ?, ?, ?, ?, ?)", link, pair["rig"], ask["name"],
                 urllib.parse.urlsplit(ask["redirect_uri"]).hostname, now, ask["door"], ask["granted"])
            s.do("DELETE FROM codes WHERE expires < ?", now)
            s.do("INSERT INTO codes VALUES (?, ?, ?, ?, ?, ?)", digest(code), link, ask["client_id"], ask["redirect_uri"],
                 ask["code_challenge"], now + CODE_S)
        return self.back(ask, code=code)

    def token(self, form):
        bad = 400, {"error": "invalid_grant"}
        door = self.door(form.get("resource"))
        if not door:
            return 400, {"error": "invalid_target"}
        now, client = time.time(), form.get("client_id", "")

        def elsewhere(s, held):
            """The token is asked for the other door than the one signed in at."""
            link = s.one("SELECT door FROM links WHERE id = ?", held["link"])
            return not link or (form.get("resource") and link["door"] != door)
        with self.store as s:
            if form.get("grant_type") == "authorization_code":
                held = s.one("SELECT * FROM codes WHERE code = ?", digest(form.get("code", "")))
                s.do("DELETE FROM codes WHERE code = ?", digest(form.get("code", "")))      # once, right or wrong
                challenge = b64(hashlib.sha256(form.get("code_verifier", "").encode()).digest())
                if (not held or held["expires"] < now or held["client"] != client or held["redirect"] != form.get("redirect_uri")
                        or not hmac.compare_digest(challenge, held["challenge"]) or elsewhere(s, held)):
                    return bad
                return 200, self.issue(s, held["link"], client)
            if form.get("grant_type") == "refresh_token":
                held = s.one("SELECT * FROM tokens WHERE token = ? AND kind = 'refresh'", digest(form.get("refresh_token", "")))
                if not held or held["expires"] < now or held["client"] != client or elsewhere(s, held):
                    return bad
                if held["spent"] and now - held["spent"] > REUSE_S:
                    # A spent token coming back is a copy in someone's hands: the whole connection ends (OAuth 2.1, 4.3.1).
                    s.end(held["link"])
                    return bad
                s.do("UPDATE tokens SET spent = COALESCE(spent, ?) WHERE token = ?", now, held["token"])
                return 200, self.issue(s, held["link"], client)
        return 400, {"error": "unsupported_grant_type"}

    def issue(self, s, link, client):
        now, access, refresh = time.time(), secrets.token_urlsafe(32), secrets.token_urlsafe(32)
        s.do("DELETE FROM tokens WHERE expires < ?", now)
        for token, kind, life in ((access, "access", ACCESS_S), (refresh, "refresh", REFRESH_S)):
            s.do("INSERT INTO tokens VALUES (?, ?, ?, ?, ?, NULL)", digest(token), kind, link, client, now + life)
        return {"access_token": access, "token_type": "Bearer", "expires_in": ACCESS_S, "refresh_token": refresh,
                "scope": s.one("SELECT scope FROM links WHERE id = ?", link)["scope"]}

    def revoke(self, form):
        """RFC 7009: the token's whole connection; 200 whether or not it was one."""
        with self.store as s:
            held = s.one("SELECT link FROM tokens WHERE token = ? AND client = ?", digest(form.get("token", "")), form.get("client_id", ""))
            if held:
                s.end(held["link"])

    def holder(self, header, door="mcp"):
        """The connection a bearer token belongs to, its rig with it, or None: also for a token of the other door."""
        scheme, _, token = (header or "").partition(" ")
        if scheme.lower() != "bearer":
            return None
        row = self.store.one("SELECT links.*, rigs.name AS rig_name, rigs.seen, rigs.offers FROM tokens JOIN links ON links.id = tokens.link "
                             "JOIN rigs ON rigs.id = links.rig WHERE token = ? AND kind = 'access' AND expires > ? AND door = ?",
                             digest(token.strip()), time.time(), door)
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

    def ask(self, rig, message, client, wait=None, link=None, door="mcp"):
        """The rig's answer, or 'away', 'busy' or 'slow'."""
        ident = secrets.token_hex(12)
        with self.changed:
            if not self.here(rig):
                return "away"
            if len(self.waiting[rig]) >= QUEUE:
                return "busy"
            work = {"id": ident, "message": message, "client": client, "link": link, "door": door}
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
button[value=allow]{{background:#e6e9ef;color:#0b0f17}}code{{background:#141a26;padding:.1rem .3rem}}.bad{{color:#ff9d8a}}a{{color:#9ec5ff}}</style></head><body><main>
{}</main></body></html>"""


def consent(ask, problem="", login=""):
    e = html.escape
    fields = {"response_type": "code", "code_challenge_method": "S256", **{k: v for k, v in ask.items() if k not in ("name", "door", "granted")}}
    hidden = "".join(f'<input type="hidden" name="{e(k)}" value="{e(v)}">' for k, v in fields.items())
    host = e(urllib.parse.urlsplit(ask["redirect_uri"]).hostname or "")
    public = ask["door"] == "telescope"
    more = ("It can only read. It cannot move the telescope, use the camera or change anything." if public and CONTROL not in ask["granted"] else
            "<b>It also asks to operate it</b>: to move it, use its camera, run a night, and change its settings and schedule. "
            "That stays off until you permit this chat on the telescope's computer, with <code>./ty chatlink permit</code>, and moving the telescope or using "
            "its camera also needs it armed there, for a night or for every night." if public else
            "It can only read. It cannot move the telescope, use the camera or change anything, unless someone at the telescope's computer "
            "separately permits this chat to run a night.")
    also = (f"""<details{" open" if login else ""}><summary>Sign in with a test account</summary><p>For reviewers. It opens a pretend telescope.</p>
<label for="login">Login</label> <input id="login" name="login" value="{e(login)}" autocomplete="username" maxlength="60">
<label for="password">Password</label> <input id="password" name="password" type="password" autocomplete="current-password" maxlength="100"></details>
<p>Your site's name and coordinates are not sent. The region it is in could still be worked out from the answers.</p>
<p>What passes through this service, and what it keeps: <a href="{PRIVACY}">privacy</a>.</p>""" if public else "")
    return PAGE.format(f"""<h1>Connect your telescope to a chat</h1>
<p>An account at <b>{host}</b> asks to read your telescope: tonight's plan, the sky, guiding, the imaging run, its pictures and what is plugged in.
{more}</p>
<p>On the telescope's computer, run <code>./ty chatlink code</code> and type the code it shows.</p>
{f'<p class="bad" role="alert">{e(problem)}</p>' if problem else ''}
<form method="post" action="/oauth/authorize">{hidden}<label for="pair">One-time code</label>
<input id="pair" name="pair" autocomplete="one-time-code" autocapitalize="characters" spellcheck="false" maxlength="40" autofocus>{also}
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
        if path == "/.well-known/oauth-protected-resource/telescope":
            return self.send(200, self.oauth.resource_metadata("telescope"))
        if path == "/.well-known/openai-apps-challenge":
            token = self.oauth.store.setting("challenge")
            return self.send(200, token, "text/plain") if token else self.send(404, {"error": "not_found"})
        if path in ("/.well-known/oauth-authorization-server", "/.well-known/oauth-authorization-server/mcp", "/.well-known/oauth-authorization-server/telescope"):
            return self.send(200, self.oauth.server_metadata())
        if path == "/oauth/authorize":
            got = urllib.parse.parse_qs(query, max_num_fields=30)
            return self.authorize({k: v[0] for k, v in got.items() if len(v) == 1})
        if path in ("/mcp", "/telescope"):
            return self.send(405, {"error": "method_not_allowed"}, Allow="POST") if self.oauth.holder(
                self.headers.get("Authorization"), path[1:]) else self.unauthorised(path[1:])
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
        if path in ("/mcp", "/telescope"):
            return self.mcp(path[1:])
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
        # A space picked up in the copying is not part of either.
        back = self.oauth.allow(ask, query.get("pair", ""), query.get("login", "").strip(), query.get("password", "").strip())
        self.note(f"allow {'given' if back else 'refused: wrong or old code'}")
        if back:
            return self.send(303, Location=back)
        login = query.get("login", "").strip()[:60] if ask["door"] == "telescope" else ""
        return self.send(403, consent(ask, "That test login and password do not match. Check both and type the password again." if login else
                                      "That code is not right, or its ten minutes are over. Make a new one and try again.", login), "text/html; charset=utf-8")

    def unauthorised(self, door="mcp", short=False):
        """No good sign-in (401), or with `short` a good one that did not ask to operate the telescope (403, RFC 6750 3.1)."""
        had = ', error="insufficient_scope"' if short else ', error="invalid_token"' if self.headers.get("Authorization") else ""
        self.close_connection = True        # a body may not have been read
        where = self.oauth.origin + "/.well-known/oauth-protected-resource" + ("/telescope" if door == "telescope" else "")
        self.send(403 if short else 401, {"error": "insufficient_scope" if short else "invalid_token" if had else "unauthorized"}, WWW_Authenticate=(
            f'Bearer resource_metadata="{where}", scope="{" ".join(SCOPES[door])}"{had}'))

    def mcp(self, door):
        origin = self.headers.get("Origin")
        if origin and origin not in ORIGINS:            # another site's page in someone's browser
            self.close_connection = True
            return self.send(403, {"error": "forbidden_origin"})
        link = self.oauth.holder(self.headers.get("Authorization"), door)
        if not link:
            return self.unauthorised(door)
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
        if method not in (READING if door == "telescope" else METHODS):
            return fail(-32601, "Method not found")
        if method == "ping":
            return self.send(200, {"jsonrpc": "2.0", "id": ident, "result": {}})
        if door == "telescope":
            params = message.get("params") if isinstance(message.get("params"), dict) else {}
            if method != "tools/call":
                return self.send(200, {"jsonrpc": "2.0", "id": ident, "result": public_answer(method, params)})
            if not isinstance(params.get("name"), str) or params["name"] not in PUBLIC and params["name"] not in acting():
                return fail(-32602, "There is no such tool.")
            if params["name"] in acting() and CONTROL not in link["scope"].split():
                return self.unauthorised(door, short=True)
            # Rebuilt, so that nothing else a chat sends goes on to a telescope.
            message = {"jsonrpc": "2.0", "id": ident, "method": method, "params": {"name": params["name"], "arguments": params.get("arguments")}}
        began = time.monotonic()
        got = self.board.ask(link["rig"], message, f"{link['client']} at {link['host']}", link=link["id"], door=door)
        self.note(f"rig {link['rig']} {method}: {got if isinstance(got, str) else 'answered'} in {time.monotonic() - began:.1f} s")
        if isinstance(got, dict):
            if method in KEPT and "result" in got:          # this chat's own, and only if what it may do has not changed meanwhile
                self.oauth.store.do("INSERT OR REPLACE INTO lists SELECT links.id, ?, ? FROM links JOIN rigs ON rigs.id = links.rig "
                                    "WHERE links.id = ? AND rigs.offers IS ?", method, json.dumps(got["result"]), link["id"], link["offers"])
            return self.send(200, dict(got, jsonrpc="2.0", id=ident))
        if method in KEPT:
            kept = self.oauth.store.one("SELECT answer FROM lists WHERE link = ? AND method = ?", link["id"], method)
            if kept:
                return self.send(200, {"jsonrpc": "2.0", "id": ident, "result": json.loads(kept["answer"])})
        seen = time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime(link["seen"])) if link["seen"] else "never"
        words = {"away": f"The telescope's computer is not connected (last heard from: {seen}). It may be off, asleep or without internet. "
                         "Nothing is known of the telescope or its sky now; its own night's work does not depend on this connection.",
                 "busy": "The telescope's computer has too many questions waiting. Try again in a minute.",
                 "slow": "The telescope's computer took too long to answer. It is connected. What was asked for may still have been done: the telescope's "
                         "state and tasks say so."}[got]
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
        if what == "register":
            return self.register()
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
        if what in ("next", "offers") and re.fullmatch(r"[0-9a-f]{64}", str(body.get("offers"))) and body["offers"] != rig["offers"]:
            store.offers(rig["id"], body["offers"])
        if what == "offers":
            return self.send(200, {"ok": True})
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
        if what == "rekey":
            return self.send(200, {"key": store.rekey(rig["id"])})
        if what == "delete":
            store.remove(rig["id"])
            self.note(f"rig {rig['id']} deleted itself")
            return self.send(200, {"deleted": True})
        return self.send(404, {"error": "not_found"})

    def register(self):
        """A telescope's own key, for whoever asks while registration is open. nginx limits how often one address may."""
        fine, body = self.json_body()
        if not fine:
            return None
        name = "".join(c for c in str((body if isinstance(body, dict) else {}).get("name") or "") if c.isprintable())[:40].strip() or "A telescope"
        got = self.oauth.store.register(name)
        self.note(f"new rig: {got if isinstance(got, str) else got[0]}")
        if isinstance(got, str):
            return self.send(403 if got == "closed" else 429, {"error": got})
        return self.send(201, {"rig": got[0], "key": got[1], "name": name})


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
    a = does.add_parser("add")
    a.add_argument("name")
    a.add_argument("--pretend", action="store_true", help="a pretend telescope: the only kind a reviewer's login opens")
    for word in ("list", "open", "close"):
        does.add_parser(word)
    does.add_parser("challenge").add_argument("token")
    v = does.add_parser("reviewer")
    v.add_argument("rig")
    v.add_argument("login")
    does.add_parser("remove").add_argument("rig")
    args = ap.parse_args()
    os.umask(0o077)
    store = Store(args.db)
    if args.do == "serve":
        print(f"relay for {args.origin} on 127.0.0.1:{args.port}", flush=True)

        def sweeping():
            while True:
                with store:
                    store.sweep()
                time.sleep(3600)
        threading.Thread(target=sweeping, daemon=True).start()
        server(store, args.origin, args.port).serve_forever()
    elif args.do == "add":
        rig, key = store.add(args.name, pretend=args.pretend)
        print(f"rig {rig} ({args.name}). Its key, shown once:\n{key}")
    elif args.do in ("open", "close"):
        store.setting("open", "1" if args.do == "open" else "")
        print("Anyone may join a telescope now." if args.do == "open" else "Closed: nobody new can join. Those here go on.")
    elif args.do == "challenge":
        store.setting("challenge", args.token)
        print("Served at /.well-known/openai-apps-challenge")
    elif args.do == "reviewer":
        password = store.reviewer(args.rig, args.login)
        if not password:
            sys.exit("Only for a pretend telescope: add NAME --pretend")
        print(f"login {args.login}, password shown once:\n{password}")
    elif args.do == "list":
        print("Open: anyone may join." if store.setting("open") else "Closed: nobody new can join.")
        for r in store.all("SELECT * FROM rigs"):
            print(r["id"], r["name"], "seen " + time.strftime("%Y-%m-%d %H:%M", time.gmtime(r["seen"])) if r["seen"] else "never seen",
                  f"{len(store.links(r['id']))} connection(s)")
    else:
        print("removed" if store.remove(args.rig) else "no such rig")


if __name__ == "__main__":
    main()
