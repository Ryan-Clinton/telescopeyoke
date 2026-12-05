"""The Twitch channel's title, category and tags, set from what the telescope
is doing, each time the stream starts and each time it moves to a new target.

    ./stream.py twitch-login       once: sign this laptop in to the channel (a code to enter at twitch.tv/activate)

Twitch only lets an app change a channel with the owner's permission. The app
is "TelescopeYoke", registered at dev.twitch.tv as a public client: its
client ID goes in config.toml as [stream] twitch_client_id, and it is not a
secret. The person signs in once with Twitch's device code (they type a short
code at twitch.tv/activate), granting channel:manage:broadcast (title,
category and tags) and chat:read and chat:edit (streamchat.py's answers). The tokens are kept in ~/.config/telescopeyoke/twitch.json,
readable only by them, never shown and never logged. It also grants chat:read and
chat:edit, for the chat's commands (streamchat.py). A public client's sign-in
lasts while it is used at least once a month.

Nothing here may stop the stream: every failure is said once and the stream
goes on with the channel's info as it was.
"""
import json
import os
import time
from pathlib import Path

import requests

import config

TOKEN_FILE = Path(os.path.expanduser("~/.config/telescopeyoke/twitch.json"))
SCOPE = "channel:manage:broadcast chat:read chat:edit"   # the title, category and tags; the chat's commands
DEVICE = "https://id.twitch.tv/oauth2/device"
TOKEN = "https://id.twitch.tv/oauth2/token"
API = "https://api.twitch.tv/helix"
SCIENCE = "509670"          # Twitch's "Science & Technology" category
BASE_TAGS = ["Astronomy", "Telescope", "Space", "Science", "Astrophotography"]
SITE = "TelescopeYoke"


def client_id():
    return str(config.hardware().get("stream", {}).get("twitch_client_id", "")).strip() or None


def describe(state, targets=None):
    """(title, tags) for the channel, from the stream's picture state
    (streamlook.from_status). Nothing that names the place."""
    if targets is None:
        from broadcast import streamlook
        targets = streamlook.targets()
    target = state.get("target") or ""
    entry = targets.get("targets", {}).get(target, {})
    name = f"{entry['common']} ({target})" if entry.get("common") else target
    kind = state.get("kind")
    if kind == "transit":
        title = f"Live telescope: timing a transit of the exoplanet {state['transit']['planet']}, as it happens"
        extra = ["Exoplanet", "ExoplanetTransit", "CitizenScience", "SpaceScience"]
    elif kind == "patrol":
        title = f"Live telescope: nova patrol of the {name}, searching for new stars"
        extra = ["Nova", "Galaxy", "CitizenScience"] + (["Andromeda"] if target == "M31" else [])
    elif kind == "watch":
        title = f"Live telescope: is {state['watch']['star']} dimming tonight?"
        extra = ["VariableStar", "TabbysStar", "CitizenScience"]
    elif kind in ("moon", "lucky", "live", "mineral"):
        title = f"Live telescope: imaging {name}, one exposure at a time"
        extra = ["Moon", "Lunar", "LuckyImaging"]
    else:
        title = f"Live telescope: imaging {name}, one exposure at a time"
        extra = ["DeepSky", "LiveImaging"]
    m = state.get("mission") or {}
    if m.get("stream_title"):
        # The night's question sells it (stream-targets.toml [missions]); focusing
        # and polar alignment are chapters of it and never change it.
        title = m["stream_title"]
    if state.get("setup") and not state.get("cloud"):
        # The setup card on air (4 November 2026): the steps, not a target yet.
        title = "Live telescope: getting ready for the night, step by step"
        extra = ["Setup", "Telescope"]
    if state.get("cloud"):
        # skywatch.py waiting for a gap (4 November 2026): never a run's title.
        title = "Live telescope: waiting for the cloud to clear" + (
            f" over the {name}" if entry.get("common") else f" at {name}" if name else "")
        extra = ["Clouds", "Weather"]
    if state.get("next"):
        # Tonight's plan in the title, what comes next (schedule.py): on 1 November
        # 2026 the person asked for the streams to be named after the night's plan.
        later = str(state["next"]).replace(" UTC", "")
        if len(f"{title} · then {later} | {SITE}") <= 140:
            title = f"{title} · then {later}"
    title = f"{title} | {SITE}"
    # The mission's own tags first, so the ten Twitch keeps say what this is.
    tags = [t for t in extra + BASE_TAGS if " " not in t and len(t) <= 25][:10]
    return title[:140], tags


def _keep(tokens):
    TOKEN_FILE.parent.mkdir(parents=True, exist_ok=True)
    descriptor = os.open(TOKEN_FILE, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as out:
        json.dump(tokens, out)
    os.chmod(TOKEN_FILE, 0o600)


def _tokens():
    try:
        return json.loads(TOKEN_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def login(say=print, post=requests.post, get=requests.get, sleep=time.sleep, client=None):
    """Sign the laptop in with Twitch's device code: say where to go and
    the code to type, then wait for the person to approve."""
    client = client or client_id()
    if not client:
        say("No [stream] twitch_client_id in config.toml: register the app at dev.twitch.tv first "
            "(docs/live-page.md).")
        return False
    start = post(DEVICE, data={"client_id": client, "scopes": SCOPE}, timeout=30).json()
    say(f"Go to {start['verification_uri']} and approve TelescopeYoke (the code is {start['user_code']}). "
        f"Waiting up to {start['expires_in'] // 60} minutes.")
    deadline = time.time() + start["expires_in"]
    while time.time() < deadline:
        sleep(start.get("interval", 5))
        reply = post(TOKEN, data={"client_id": client, "scopes": SCOPE, "device_code": start["device_code"],
                                  "grant_type": "urn:ietf:params:oauth:grant-type:device_code"}, timeout=30)
        found = reply.json()
        if reply.status_code == 200 and found.get("access_token"):
            user = get(f"{API}/users", headers={"Authorization": f"Bearer {found['access_token']}",
                                                 "Client-Id": client}, timeout=30).json()["data"][0]
            _keep({"access_token": found["access_token"], "refresh_token": found["refresh_token"],
                   "broadcaster_id": user["id"], "login": user["login"], "scopes": found.get("scope", [])})
            say(f"Signed in as {user['login']}: the stream will set the channel's title, category and tags.")
            return True
        if found.get("message") not in ("authorization_pending", "slow_down"):
            say(f"Twitch refused the sign-in: {found.get('message', reply.status_code)}")
            return False
    say("The code ran out before it was approved: run it again.")
    return False


PHONE_EVERY_S = 20 * 3600      # at most one code to the phone an evening, as YouTube's
PHONE_STAMP = TOKEN_FILE.with_name("twitch-code-sent")
_phone = {"busy": False}


def sign_in_by_phone(say=print, send=None, start_thread=True):
    """The sign-in lapsed with nobody at the laptop: the device link and code
    go to the person's Telegram, as YouTube's do, and the login waits for them
    to approve it there (5 December 2026: the link was printed where nobody
    saw it and the code ran out). In a thread, so the stream goes on; at most
    one at a time and one an evening. True when a code was started."""
    try:
        sent_ago = time.time() - PHONE_STAMP.stat().st_mtime
    except OSError:
        sent_ago = float("inf")
    if _phone["busy"] or sent_ago < PHONE_EVERY_S or not client_id():
        return False
    send = send or (lambda text: __import__("notify").send(text, say=say))

    def tell(line):
        say(line)
        if line.startswith(("Go to ", "Signed in as ")):
            send(("Twitch's sign-in has run out. " if line.startswith("Go to ") else "Twitch: ") + line)

    def run():
        _phone["busy"] = True
        try:
            PHONE_STAMP.parent.mkdir(parents=True, exist_ok=True)
            PHONE_STAMP.touch()
            if login(say=tell):
                PHONE_STAMP.unlink(missing_ok=True)
        except Exception as error:      # noqa: BLE001 - the stream goes on whatever Twitch says
            say(f"Twitch sign-in by phone failed: {type(error).__name__}")
        finally:
            _phone["busy"] = False

    if start_thread:
        import threading
        threading.Thread(target=run, daemon=True).start()
    else:
        run()
    return True


def _refresh(tokens, client, post=requests.post):
    reply = post(TOKEN, data={"client_id": client, "grant_type": "refresh_token",
                              "refresh_token": tokens["refresh_token"]}, timeout=30)
    found = reply.json()
    if reply.status_code != 200 or not found.get("access_token"):
        return None
    tokens = dict(tokens, access_token=found["access_token"], refresh_token=found.get("refresh_token",
                                                                                         tokens["refresh_token"]))
    _keep(tokens)
    return tokens


_SENT = {"info": None, "wait_until": 0.0}


def redacted(text, tokens=None):
    """`text` with any token taken out, for anything said or logged."""
    text = str(text)
    for value in (tokens or {}).values():
        if isinstance(value, str) and len(value) > 8 and value in text:
            text = text.replace(value, "<token>")
    return text


def refreshed(post=requests.post):
    """Fresh tokens after the old ones lapsed, kept; None when the sign-in itself has lapsed."""
    client, tokens = client_id(), _tokens()
    if not client or not tokens:
        return None
    try:
        return _refresh(tokens, client, post)
    except (requests.RequestException, ValueError, KeyError):
        return None


def chat_tokens():
    """The tokens when the sign-in allows the chat's commands, else None."""
    from broadcast import streamchat
    tokens = _tokens()
    return tokens if tokens and streamchat.CHAT_SCOPES <= set(tokens.get("scopes") or []) else None


def set_channel(title, tags, say=print, patch=requests.patch, post=requests.post, clock=time.time):
    """The channel's title, category (Science & Technology) and tags. True
    when Twitch took them, or already has them; never raises. Nothing is
    sent when they are unchanged, and after Twitch says too many (429)
    nothing is sent again until it says so."""
    if (title, tuple(tags)) == _SENT["info"]:
        return True
    if clock() < _SENT["wait_until"]:
        return False
    client, tokens = client_id(), _tokens()
    if not client or not tokens:
        say("The channel's info was left as it is: this laptop is not signed in to Twitch "
            "(./stream.py twitch-login).")
        return False
    body = {"title": title, "game_id": SCIENCE, "tags": tags}
    try:
        for _ in range(2):
            reply = patch(f"{API}/channels", params={"broadcaster_id": tokens["broadcaster_id"]}, json=body,
                          headers={"Authorization": f"Bearer {tokens['access_token']}", "Client-Id": client},
                          timeout=30)
            if reply.status_code == 204:
                _SENT["info"] = (title, tuple(tags))
                say(f"Channel title set: {title}")
                return True
            if reply.status_code == 429:
                reset = float(getattr(reply, "headers", {}).get("Ratelimit-Reset", 0) or 0)
                _SENT["wait_until"] = max(reset, clock() + 60)
                say("Twitch says too many changes: the channel's info waits a minute.")
                return False
            if reply.status_code != 401:
                break
            tokens = _refresh(tokens, client, post)
            if tokens is None:
                say("The Twitch sign-in has lapsed: the link to sign in again goes to the phone")
                sign_in_by_phone(say=say)
                return False
        say(f"Twitch did not take the channel's info ({reply.status_code}); left as it is.")
    except (requests.RequestException, ValueError, KeyError) as error:
        say(f"The channel's info was left as it is: {redacted(error, tokens)}")
    return False
