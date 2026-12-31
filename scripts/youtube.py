#!/usr/bin/env python3
"""The YouTube broadcast's title, description, category, tags and thumbnail,
set from what the telescope is doing, as twitch.py does for Twitch.

    ./ty stream youtube-login --client FILE   once: sign this laptop in to the channel
                                              (a code to enter at google.com/device)
    ./ty youtube status                       what stands between the stream and viewers
                                              (one line), then the stream's ingest and
                                              every broadcast with its state
    ./ty youtube open                         open a broadcast on the arriving stream if
                                              none is open (the stream does this itself)

YouTube only lets an app change a channel's broadcasts with the owner's
permission. The app is "TelescopeYoke", a Google Cloud OAuth client of the
"TVs and limited input devices" kind, so that this laptop can sign in with a
short code typed on any computer. Its JSON (client ID and secret) is given
once with --client and kept, with the sign-in's tokens, in
~/.config/telescopeyoke/youtube.json, readable only by the person, never
shown and never logged. The scope is youtube (manage the channel's
broadcasts and videos).

Until it is signed in nothing is sent, and nothing here may stop the
stream: every failure is said once and the broadcast keeps what it had.
Built on 1 November 2026, when the YouTube title had to be set by hand in
Studio ("TelescopeYoke Live Stream" until then). A custom thumbnail needs
the channel to be phone-verified on YouTube's side; until it is, that one
step is refused and said.
"""
import json
import os
import time
from pathlib import Path

import requests

import config

TOKEN_FILE = Path(os.path.expanduser("~/.config/telescopeyoke/youtube.json"))
CLIENT_FILE = Path(os.path.expanduser("~/.config/telescopeyoke/youtube-client.json"))   # kept since 1 Nov 2026
SCOPE = "https://www.googleapis.com/auth/youtube"
DEVICE = "https://oauth2.googleapis.com/device/code"
TOKEN = "https://oauth2.googleapis.com/token"
API = "https://www.googleapis.com/youtube/v3"
UPLOAD = "https://www.googleapis.com/upload/youtube/v3"
SCIENCE = "28"               # YouTube's "Science & Technology" category
TITLE_MOST = 100             # YouTube's limit
DESCRIPTION_MOST = 5000
TAGS_MOST = 500              # characters, all tags together
SITE = "TelescopeYoke"

KIT = ("Kit: Sky-Watcher 150P (150 mm f/5 Newtonian) on an EQ3 Pro GoTo mount, Altair {camera} camera; "
       "plate solving and stacking done live by TelescopeYoke's own software.")
HASHTAGS = {"transit": "#exoplanet #exoplanettransit #citizenscience",
            "patrol": "#nova #citizenscience #galaxy",
            "moon": "#moon #lunar #luckyimaging"}


def _keep(found):
    TOKEN_FILE.parent.mkdir(parents=True, exist_ok=True)
    descriptor = os.open(TOKEN_FILE, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as out:
        json.dump(found, out)
    os.chmod(TOKEN_FILE, 0o600)


def _saved():
    try:
        return json.loads(TOKEN_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def client_from(path):
    """(client_id, client_secret) from the JSON Google Cloud gives for an
    OAuth client ({"installed": {...}} or the fields themselves)."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    data = data.get("installed") or data.get("web") or data
    return data["client_id"], data["client_secret"]


def login(client_file, say=print, post=requests.post, sleep=time.sleep):
    """Sign the laptop in with Google's device code: say where to go and the
    code to type, then wait for the person to approve."""
    client, secret = client_from(client_file)
    start = post(DEVICE, data={"client_id": client, "scope": SCOPE}, timeout=30).json()
    if "user_code" not in start:
        say(f"Google refused to start the sign-in: {start.get('error_description') or start.get('error')}")
        return False
    say(f"Go to {start['verification_url']} and enter the code {start['user_code']} to let TelescopeYoke "
        f"set the broadcast's title and description. Waiting up to {start['expires_in'] // 60} minutes.")
    deadline = time.time() + start["expires_in"]
    while time.time() < deadline:
        sleep(start.get("interval", 5))
        found = post(TOKEN, data={"client_id": client, "client_secret": secret, "device_code": start["device_code"],
                                  "grant_type": "urn:ietf:params:oauth:grant-type:device_code"}, timeout=30).json()
        if found.get("access_token"):
            _keep({"client_id": client, "client_secret": secret, "access_token": found["access_token"],
                   "refresh_token": found.get("refresh_token"), "expires_at": time.time() + found.get("expires_in", 0)})
            say("Signed in: the stream will set the YouTube broadcast's title, description and tags.")
            return True
        if found.get("error") not in ("authorization_pending", "slow_down"):
            say(f"Google refused the sign-in: {found.get('error_description') or found.get('error')}")
            return False
    say("The code ran out before it was approved: run it again.")
    return False


def _access(post=requests.post, clock=time.time):
    """A working access token, refreshed when it is near its end; None when
    not signed in or the refresh is refused."""
    saved = _saved()
    if not saved or not saved.get("refresh_token"):
        return None
    if clock() < saved.get("expires_at", 0) - 120:
        return saved["access_token"]
    found = post(TOKEN, data={"client_id": saved["client_id"], "client_secret": saved["client_secret"],
                              "refresh_token": saved["refresh_token"], "grant_type": "refresh_token"},
                 timeout=30).json()
    if not found.get("access_token"):
        REFUSED[0] = found.get("error_description") or found.get("error") or "refused"
        return None
    REFUSED[0] = None
    _keep(dict(saved, access_token=found["access_token"], expires_at=clock() + found.get("expires_in", 0)))
    return found["access_token"]


REFUSED = [None]            # why Google last refused the saved sign-in, None when it worked
# One sign-in code to the phone per failure, not one every half hour until
# someone answers (22 November 2026: six in an evening nobody wanted them).
# Kept in a file so a restarted stream does not send another; the next
# evening's stream may ask again, and signing in clears it.
PHONE_EVERY_S = 20 * 3600
PHONE_STAMP = TOKEN_FILE.with_name("youtube-code-sent")
_phone = {"busy": False}


def _code_sent_ago():
    """Seconds since a sign-in code last went to the phone."""
    try:
        return time.time() - PHONE_STAMP.stat().st_mtime
    except OSError:
        return float("inf")


def refused(post=requests.post):
    """Why the saved sign-in no longer works ("Token has been expired or
    revoked."), or None when it works or there is none. 15 November 2026:
    Google refused it, no broadcast was opened, and the channel showed
    nothing while the laptop streamed; nothing said why."""
    if not signed_in():
        return None
    try:
        return None if _access(post) else (REFUSED[0] or "refused")
    except Exception:      # noqa: BLE001 - Google unreachable is not a refused sign-in
        return None


def sign_in_by_phone(say=print, send=None, post=requests.post, sleep=time.sleep, clock=time.monotonic):
    """Sign in again with nobody at the laptop: Google's device code sent to
    the person's Telegram (the link and the code to type), then wait for
    them to approve it on their phone. Google lets only the account's owner
    approve, so this is as far as it can go by itself. At most one at a time
    and one every PHONE_EVERY_S. True once signed in."""
    if _phone["busy"] or _code_sent_ago() < PHONE_EVERY_S:
        return False
    saved = _saved() or {}
    if not saved.get("client_id"):
        try:            # no sign-in kept at all: the app's own client file will do
            saved["client_id"], saved["client_secret"] = client_from(CLIENT_FILE)
        except (OSError, ValueError, KeyError):
            return False
    _phone.update(busy=True)
    send = send or (lambda text: __import__("notify").send(text, say=say))
    try:
        client, secret = saved["client_id"], saved["client_secret"]
        start = post(DEVICE, data={"client_id": client, "scope": SCOPE}, timeout=30).json()
        if "user_code" not in start:
            say(f"YouTube sign-in could not be started: {start.get('error_description') or start.get('error')}")
            return False
        text = (f"YouTube's sign-in has run out ({REFUSED[0] or 'refused'}), so the channel shows nothing. "
                f"To put it back, open {start['verification_url']} on your phone and enter {start['user_code']} "
                f"(good for {start['expires_in'] // 60} min). Nothing else to do.")
        say(text)
        send(text)
        PHONE_STAMP.parent.mkdir(parents=True, exist_ok=True)
        PHONE_STAMP.touch()
        deadline = clock() + start["expires_in"]
        while clock() < deadline:
            sleep(start.get("interval", 5))
            found = post(TOKEN, data={"client_id": client, "client_secret": secret,
                                      "device_code": start["device_code"],
                                      "grant_type": "urn:ietf:params:oauth:grant-type:device_code"}, timeout=30).json()
            if found.get("access_token"):
                _keep({"client_id": client, "client_secret": secret, "access_token": found["access_token"],
                       "refresh_token": found.get("refresh_token") or saved.get("refresh_token"),
                       "expires_at": time.time() + found.get("expires_in", 0)})
                REFUSED[0] = None
                PHONE_STAMP.unlink(missing_ok=True)     # a later failure may say so at once
                say("YouTube signed in again from the phone")
                send("YouTube signed in again: the broadcast opens with the stream.")
                return True
            if found.get("error") not in ("authorization_pending", "slow_down"):
                say(f"YouTube sign-in from the phone refused: {found.get('error_description') or found.get('error')}")
                return False
        say("YouTube sign-in code ran out unapproved; no other goes to the phone until the next evening's stream")
        return False
    except Exception as error:      # noqa: BLE001 - the stream goes on whatever Google says
        say(f"YouTube sign-in by phone failed: {type(error).__name__}")
        return False
    finally:
        _phone["busy"] = False


def signed_in():
    saved = _saved()
    return bool(saved and saved.get("refresh_token"))


def usable():
    """Whether YouTube can be looked after at all: signed in, or able to
    sign in again by phone from the app's client file."""
    return signed_in() or CLIENT_FILE.exists()


def diagnose(found):
    """(word, why): the one thing standing between the stream and viewers
    on YouTube, from state(), and so what to do about it:
      "live"       a broadcast is live: nothing
      "signin"     no working sign-in: a code to the phone
      "no-ingest"  YouTube receives no stream: start the stream again
      "open"       no broadcast open on the stream: open one, then start again
      "restart"    a broadcast waits at "ready": it only starts when a stream
                   begins (2 and 15 November 2026), so start the stream again
      "preparing"  stuck at "Preparing stream": Dual stream on (30 October,
                   1 November 2026), which only the person can switch off"""
    if found is None:
        return "signin", f"YouTube's sign-in is refused ({REFUSED[0] or 'not signed in'})"
    casts, streams = found.get("broadcasts") or [], found.get("streams") or []
    if any(b.get("life") == "live" for b in casts):
        return "live", "a broadcast is live"
    active = {x["id"] for x in streams if x.get("status") == "active"}
    if not active:
        seen = ", ".join(f"{x.get('status')}/{x.get('health')}" for x in streams) or "no stream"
        return "no-ingest", f"YouTube is not receiving the stream ({seen})"
    mine = [b for b in casts if b.get("bound") in active and b.get("life") in OPEN]
    if not mine:
        return "open", "no broadcast is open on the stream YouTube receives"
    waiting = [b for b in mine if b.get("life") in ("created", "ready")]
    if waiting:
        return "restart", f"broadcast {waiting[0]['id']} waits at \"ready\" for a stream to begin"
    return "preparing", (f"broadcast {mine[0]['id']} is stuck at \"{mine[0]['life']}\" (Preparing stream): "
                         "check Dual stream is off in YouTube Studio, Live, Stream settings")


def listing(title, state, plan_lines=(), science=None):
    """(title, description, tags) for the broadcast: the title as the stream
    gives it, cut to YouTube's 100 characters; a description of tonight's
    plan from the schedule, what the observation is for, the kit and the
    mission's hashtags. Only what is measured or planned; nothing that names
    the place."""
    title = title.replace(f" | {SITE}", "")
    if len(title) > TITLE_MOST and " · then " in title:
        # Never cut mid-name ("· then TOI-2046 b", 1 November 2026): the plan's
        # next step goes first; the description has the whole plan.
        title = title.split(" · then ")[0]
    if len(f"{title} | {SITE}") <= TITLE_MOST:
        title = f"{title} | {SITE}"
    lines = ["A small automatic backyard telescope, live: every picture on screen is real and comes straight "
             "from the camera."]
    if (state.get("mission") or {}).get("goal"):
        lines += ["", f"Now: {state['mission']['goal']}"]
    if science:
        lines += ["", science]
    if plan_lines:
        lines += ["", "Tonight's plan (UK time):"] + [f"- {line}" for line in plan_lines]
    kind = state.get("kind")
    lines += ["", KIT.format(camera=(config.camera_name() or "183C").upper()), "", f"#astronomy #telescope #astrophotography #livestream {HASHTAGS.get(kind, '#space')}"]
    words = {"transit": ["exoplanet", "exoplanet transit", "citizen science"],
             "patrol": ["nova", "galaxy", "citizen science"],
             "moon": ["moon", "lunar", "lucky imaging"]}.get(kind, ["deep sky"])
    tags, total = [], 0
    for tag in words + [str(state.get("target") or ""), "astronomy", "telescope", "astrophotography",
                        "live telescope", "space"]:
        if tag and tag not in tags and total + len(tag) + 1 <= TAGS_MOST:
            tags.append(tag)
            total += len(tag) + 1
    return title[:TITLE_MOST], "\n".join(lines)[:DESCRIPTION_MOST], tags


def plan_lines(schedule):
    """Tonight's steps from the schedule (schedule.view), as "00:10-04:20
    TOI-2046 b transit": what the night is doing and will do."""
    out = []
    for s in (schedule or {}).get("steps") or []:
        if s.get("status") in ("failed", "skipped") or not s.get("start"):
            continue
        end = f"-{time.strftime('%H:%M', time.localtime(s['end']))}" if s.get("end") else ""
        done = " (done)" if s.get("status") == "done" else ""
        out.append(f"{time.strftime('%H:%M', time.localtime(s['start']))}{end} {s['label']}{done}")
    return out


_SENT = {"listing": None}


def set_broadcast(title, description, tags, thumbnail=None, say=print, get=requests.get, put=requests.put,
                  post=requests.post):
    """The live broadcast's title, description, category and tags, and its
    thumbnail from `thumbnail` (a JPEG) when given. True when YouTube took
    them, or already had them; never raises. Nothing is sent when they are
    unchanged or when not signed in."""
    if (title, description, tuple(tags)) == _SENT["listing"]:
        return True
    try:
        token = _access(post)
        if not token:
            return False
        auth = {"Authorization": f"Bearer {token}"}
        live = get(f"{API}/liveBroadcasts", params={"part": "id", "broadcastStatus": "active",
                                                    "broadcastType": "all"}, headers=auth, timeout=30).json()
        items = live.get("items") or []
        if not items:
            say("YouTube has no live broadcast on this channel now: its title is left as it is.")
            return False
        video = items[0]["id"]
        current = get(f"{API}/videos", params={"part": "snippet", "id": video}, headers=auth, timeout=30).json()
        snippet = dict((current.get("items") or [{}])[0].get("snippet") or {})
        # Kept as YouTube has them: only these four fields are ours.
        snippet.update(title=title, description=description, categoryId=SCIENCE, tags=list(tags))
        for gone in ("thumbnails", "localized", "publishedAt", "channelId", "channelTitle", "liveBroadcastContent"):
            snippet.pop(gone, None)
        reply = put(f"{API}/videos", params={"part": "snippet"}, headers=auth,
                    json={"id": video, "snippet": snippet}, timeout=30)
        if reply.status_code != 200:
            say(f"YouTube kept the broadcast's title as it was ({reply.status_code}).")
            return False
        _SENT["listing"] = (title, description, tuple(tags))
        say(f"YouTube title set: {title}")
        if thumbnail and Path(thumbnail).exists():
            picture = post(f"{UPLOAD}/thumbnails/set", params={"videoId": video},
                           headers=dict(auth, **{"Content-Type": "image/jpeg"}),
                           data=Path(thumbnail).read_bytes(), timeout=60)
            if picture.status_code != 200:
                say("YouTube refused the thumbnail (a custom thumbnail needs the channel phone-verified).")
        return True
    except Exception as error:      # the stream goes on whatever YouTube says
        say(f"The YouTube broadcast's info was left as it is: {type(error).__name__}")
        return False


def state(get=requests.get, post=requests.post):
    """What YouTube sees now: {"streams": [{id, title, status, health}],
    "broadcasts": [{id, title, life, privacy, bound, auto_start}]}, or None
    when not signed in. 2 November 2026: the fourth night running the laptop
    sent to YouTube while the channel showed nothing, and nothing said why."""
    token = _access(post)
    if not token:
        return None
    auth = {"Authorization": f"Bearer {token}"}
    streams = get(f"{API}/liveStreams", params={"part": "id,snippet,status", "mine": "true", "maxResults": 10},
                  headers=auth, timeout=30).json().get("items") or []
    casts = get(f"{API}/liveBroadcasts", params={"part": "id,snippet,status,contentDetails", "mine": "true",
                                                 "maxResults": 10}, headers=auth, timeout=30).json().get("items") or []
    return {"streams": [{"id": x["id"], "title": x["snippet"].get("title"),
                         "status": x["status"].get("streamStatus"),
                         "health": (x["status"].get("healthStatus") or {}).get("status")} for x in streams],
            "broadcasts": [{"id": b["id"], "title": b["snippet"].get("title"),
                            "life": b["status"].get("lifeCycleStatus"), "privacy": b["status"].get("privacyStatus"),
                            "bound": b["contentDetails"].get("boundStreamId"),
                            "auto_start": b["contentDetails"].get("enableAutoStart")} for b in casts]}


OPEN = ("created", "ready", "testStarting", "testing", "liveStarting", "live")


ON_AIR = ("testStarting", "testing", "liveStarting", "live")


def end_broadcasts(say=print, get=requests.get, post=requests.post):
    """End every broadcast still on air, when the stream has stopped. Ours
    are opened with auto-stop off, so a pause between steps does not end
    them; but then nothing ended them at the night's end either, and the
    channel showed a live broadcast with nothing coming (4 November
    2026). Returns how many were ended; never raises."""
    try:
        token = _access(post)
        if not token:
            return 0
        auth = {"Authorization": f"Bearer {token}"}
        ended = 0
        for b in state(get, post)["broadcasts"]:
            if b["life"] in ON_AIR:
                went = post(f"{API}/liveBroadcasts/transition", params={"broadcastStatus": "complete",
                            "id": b["id"], "part": "status"}, headers=auth, timeout=30)
                if went.status_code == 200:
                    ended += 1
                    say(f"YouTube broadcast {b['id']} ended with the stream.")
                else:
                    say(f"YouTube would not end broadcast {b['id']} ({went.status_code}).")
        return ended
    except Exception as error:      # never holds up the stream's stop
        say(f"YouTube's broadcast was not ended: {type(error).__name__}")
        return 0


def ensure_broadcast(title, description, say=print, get=requests.get, post=requests.post, clock=time.time,
                     before_start=False):
    """A broadcast open on the stream YouTube is receiving: the one already
    there, or a new public one bound to it that starts by itself. Returns
    its id, or None (not signed in, no stream arriving, or YouTube said
    no); never raises. YouTube ends a broadcast when the stream pauses (the
    stream stops after five quiet minutes) and does not always open the
    next: on 2 November 2026 every broadcast was "complete" while the
    laptop sent a healthy stream, the fourth night the channel showed
    nothing.

    With `before_start`, called just before the stream starts sending: the
    stream is the one the channel's broadcasts are bound to, arriving or
    not, so the new broadcast is waiting when the stream begins, which is
    the moment YouTube's auto-start acts on. A broadcast made while the
    stream was already arriving sat at "ready" until the stream restarted."""
    try:
        token = _access(post)
        if not token:
            return None
        found = state(get, post)
        if before_start:
            bound = [b["bound"] for b in found["broadcasts"] if b["bound"]]
            ours = max(set(bound), key=bound.count) if bound else None
            arriving = [ours] if ours else [x["id"] for x in found["streams"]][:1]
        else:
            arriving = [x["id"] for x in found["streams"] if x["status"] == "active"]
        if not arriving:
            return None
        auth = {"Authorization": f"Bearer {token}"}
        for b in found["broadcasts"]:
            if b["life"] in OPEN and b["bound"] in arriving:
                if b["life"] == "ready" and not before_start:
                    # Auto-start waits for the stream to begin, and one already
                    # arriving never does: start it now.
                    went = post(f"{API}/liveBroadcasts/transition", params={"broadcastStatus": "live",
                                "id": b["id"], "part": "status"}, headers=auth, timeout=30)
                    if went.status_code == 200:
                        say(f"YouTube broadcast {b['id']} started: youtube.com/watch?v={b['id']}")
                    else:       # 2 November 2026: 403 here, and auto-start took it live a minute later
                        why = ((went.json().get("error") or {}).get("errors") or [{}])[0].get("reason")
                        say(f"YouTube broadcast {b['id']} is ready; it starts with the stream "
                            f"({went.status_code} {why} on starting it now).")
                return b["id"]
        start = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(clock() + 30))
        made = post(f"{API}/liveBroadcasts", params={"part": "snippet,status,contentDetails"}, headers=auth,
                    json={"snippet": {"title": title[:TITLE_MOST], "description": description[:DESCRIPTION_MOST],
                                      "scheduledStartTime": start},
                          "status": {"privacyStatus": "public", "selfDeclaredMadeForKids": False},
                          # Kept open through a pause between steps: an ended broadcast is
                          # never reopened by YouTube, and the channel goes blank.
                          "contentDetails": {"enableAutoStart": True, "enableAutoStop": False,
                                             "monitorStream": {"enableMonitorStream": False}}},
                    timeout=30)
        if made.status_code != 200:
            say(f"YouTube would not open a new broadcast ({made.status_code}): the channel shows nothing.")
            return None
        video = made.json()["id"]
        bound = post(f"{API}/liveBroadcasts/bind", params={"id": video, "part": "id,contentDetails",
                                                           "streamId": arriving[0]}, headers=auth, timeout=30)
        if bound.status_code != 200:
            say(f"YouTube opened broadcast {video} but would not join it to the stream ({bound.status_code}).")
            return None
        say(f"YouTube had no open broadcast: opened {video}, starting by itself, at youtube.com/watch?v={video}")
        return video
    except Exception as error:      # the stream goes on whatever YouTube says
        say(f"YouTube's broadcast was not checked: {type(error).__name__}")
        return None


CHUNK = 32 * 1024 * 1024      # a recording goes up in pieces, each tried again on its own


def upload(video, title, description, tags=(), privacy="private", thumbnail=None, say=print,
           post=requests.post, put=requests.put, sleep=time.sleep, altered=False, language="en"):
    """A finished recording put on the channel; its YouTube ID. It goes up
    private unless told otherwise, so it can be looked at before anyone sees it. `altered` answers YouTube's
    question about realistic scenes made or changed with AI."""
    video, size = Path(video), Path(video).stat().st_size
    token = _access(post)
    if not token:
        raise SystemExit("Not signed in to YouTube: ./ty stream youtube-login")
    auth = {"Authorization": f"Bearer {token}"}
    body = {"snippet": {"title": title[:TITLE_MOST], "description": description[:DESCRIPTION_MOST],
                        "tags": list(tags), "categoryId": SCIENCE, "defaultLanguage": language, "defaultAudioLanguage": language},
            "status": {"privacyStatus": privacy, "selfDeclaredMadeForKids": False,
                       "containsSyntheticMedia": bool(altered)}}
    begun = post(f"{UPLOAD}/videos", params={"uploadType": "resumable", "part": "snippet,status"}, json=body,
                 headers=dict(auth, **{"X-Upload-Content-Length": str(size), "X-Upload-Content-Type": "video/*"}),
                 timeout=60)
    if begun.status_code != 200:
        raise SystemExit(f"YouTube refused the upload ({begun.status_code}): {begun.text[:300]}")
    where, at, failed = begun.headers["Location"], 0, 0
    with open(video, "rb") as f:
        while True:
            f.seek(at)
            part = f.read(CHUNK)
            try:
                reply = put(where, data=part, timeout=600,
                            headers={"Content-Range": f"bytes {at}-{at + len(part) - 1}/{size}"})
                code = reply.status_code
            except requests.RequestException:
                code = 0
            if code in (200, 201):
                found = reply.json()["id"]
                break
            if code != 308:
                failed += 1
                if failed > 5 or 400 <= code < 500:
                    raise SystemExit(f"The upload stopped at {at / size:.0%} ({code or 'no answer'}).")
                sleep(5 * failed)
                try:                             # what YouTube has of it, to go on from there
                    reply = put(where, data=b"", headers={"Content-Range": f"bytes */{size}"}, timeout=60)
                except requests.RequestException:
                    continue
                if reply.status_code in (200, 201):
                    found = reply.json()["id"]
                    break
                if reply.status_code != 308:
                    continue
            else:
                failed = 0
            got = reply.headers.get("Range")
            at = int(got.rsplit("-", 1)[1]) + 1 if got else 0
            say(f"{at / size:.0%} up")
    say(f"up, {privacy}: https://youtu.be/{found}")
    if thumbnail:
        picture = post(f"{UPLOAD}/thumbnails/set", params={"videoId": found}, data=Path(thumbnail).read_bytes(),
                       headers=dict(auth, **{"Content-Type": "image/jpeg"}), timeout=60)
        say("thumbnail set" if picture.status_code == 200 else f"YouTube refused the thumbnail ({picture.status_code})")
    return found


def set_privacy(video, privacy, say=print, get=requests.get, put=requests.put, post=requests.post, altered=False):
    """A video made public, unlisted or private: read back from YouTube, True
    when it is so. Nothing is ever deleted: private keeps its views and its link.
    YouTube does not say how its AI question was answered, and forgets a Yes that is not
    sent again: `altered` sends it."""
    auth = {"Authorization": f"Bearer {_access(post)}"}

    def now():
        items = get(f"{API}/videos", params={"part": "status", "id": video}, headers=auth, timeout=30).json().get("items")
        return items[0]["status"] if items else None
    status = now()
    if status is None:
        say(f"{video} is not on this channel.")
        return False
    keep = {k: status[k] for k in ("license", "embeddable", "publicStatsViewable", "selfDeclaredMadeForKids")
            if k in status}
    if altered:
        keep["containsSyntheticMedia"] = True
    reply = put(f"{API}/videos", params={"part": "status"}, headers=auth, timeout=30,
                json={"id": video, "status": dict(keep, privacyStatus=privacy)})
    after = (now() or {}).get("privacyStatus")
    say(f"{video} is {after}" + ("" if after == privacy else f": YouTube did not make it {privacy} "
                                 f"({reply.status_code} {reply.text[:200] if reply.status_code != 200 else ''})"))
    return after == privacy


def set_details(video, title, description, tags=(), say=print, get=requests.get, put=requests.put, post=requests.post,
                language="en"):
    """The title, description and tags of a video already up: read back from YouTube, True when they are so."""
    auth = {"Authorization": f"Bearer {_access(post)}"}

    def now():
        items = get(f"{API}/videos", params={"part": "snippet", "id": video}, headers=auth, timeout=30).json().get("items")
        return items[0]["snippet"] if items else None
    if now() is None:
        say(f"{video} is not on this channel.")
        return False
    want = {"title": title[:TITLE_MOST], "description": description[:DESCRIPTION_MOST], "tags": list(tags)}
    reply = put(f"{API}/videos", params={"part": "snippet"}, headers=auth, timeout=30,
                json={"id": video, "snippet": dict(want, categoryId=SCIENCE, defaultLanguage=language, defaultAudioLanguage=language)})
    after = now() or {}
    done = after.get("title") == want["title"] and after.get("description") == want["description"]
    say(f"{video} is now {after.get('title')!r}" + ("" if done else f": YouTube did not take it all ({reply.status_code} {reply.text[:200]})"))
    return done


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description="What YouTube sees of the channel's live stream; a recording put up.")
    ap.add_argument("action", choices=["status", "open", "upload", "details", "privacy"])
    ap.add_argument("what", nargs="?", help="upload: the video file; details and privacy: the video's ID")
    ap.add_argument("privacy", nargs="?", choices=["public", "unlisted", "private"], help="with privacy")
    ap.add_argument("--details", help="with upload and details: a JSON file with title, description, tags and thumbnail, altered (made or changed with AI) and language")
    ap.add_argument("--altered", action="store_true", help="with privacy: its scenes were made or changed with AI")
    args = ap.parse_args(argv)
    if args.action == "upload":
        if not args.what or not args.details:
            ap.error("upload FILE --details FILE.json")
        d = json.loads(Path(args.details).read_text(encoding="utf-8"))
        upload(args.what, d["title"], d["description"], d.get("tags", ()), thumbnail=d.get("thumbnail"),
               altered=d.get("altered", False), language=d.get("language", "en"), say=lambda words: print(words, flush=True))
        return 0
    if args.action == "details":
        if not args.what or not args.details:
            ap.error("details ID --details FILE.json")
        d = json.loads(Path(args.details).read_text(encoding="utf-8"))
        return 0 if set_details(args.what, d["title"], d["description"], d.get("tags", ()),
                                  language=d.get("language", "en")) else 1
    if args.action == "privacy":
        if not args.what or not args.privacy:
            ap.error("privacy ID public|unlisted|private")
        return 0 if set_privacy(args.what, args.privacy, altered=args.altered) else 1
    if args.action == "open":
        return 0 if ensure_broadcast("TelescopeYoke: live from the telescope",
                                     "Live from a 150 mm telescope in a back garden.") else 1
    found = state()
    word, why = diagnose(found)
    print(f"{word}: {why}")
    if found is None:
        print("Sign in: ./ty stream youtube-login --client ~/.config/telescopeyoke/youtube-client.json "
              "(the stream also sends a code to the phone by itself)")
        return 1
    for x in found["streams"]:
        print(f"stream {x['id']}: {x['title']!r}, {x['status']}, health {x['health']}")
    for b in found["broadcasts"]:
        print(f"broadcast {b['id']}: {b['title']!r}, {b['life']}, {b['privacy']}, "
              f"bound to {b['bound']}, auto-start {b['auto_start']}")
    if not found["broadcasts"]:
        print("no broadcasts")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
