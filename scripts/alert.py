#!/usr/bin/env python3
"""Tell the house when the sky turns: a Hue light changes colour and a Google
Home speaker says so.

    ./ty alert watch           keep watching; alert when cloud or rain arrives, and when it clears
    ./ty alert check           look once and say what it finds; alerts as watch would
    ./ty alert test cloud      make the alert for cloud now (also: clouded, rain, clear)
    ./ty alert say "words"     say something on the speaker
    ./ty alert call "words"    get the person's attention: every light pulses, the speaker
                               says it, and it goes to their phone by Telegram
    ./ty alert flash "Living room"  pulse only the lights in that room of the Hue app (green),
                               no speaker: for a house with other people in it
    ./ty alert ntfy            make the phone's ntfy topic (once) and say how to subscribe
    ./ty alert wake ["words"]  wake the person: an urgent ntfy push every minute until a button is pressed
    ./ty alert pair            press the button on the Hue bridge, then run this once
    ./ty alert pin             keep the certificate the bridge shows now (after it was reset or updated)
    ./ty alert lights          the lights the bridge has, and which do colour
    ./ty alert speakers        the speakers found on the network

--dry-run on any of them says what would be done and touches nothing.

What it watches: the stars in the frames of an imaging run that is going
(real cloud, as the telescope sees it), and the forecast for the next hour
(rain, and cloud when no run is going). Setting it up: docs/alerts.md. The
Hue and speaker code follows pastie's (github.com/Ryan-Clinton/pastie-hon).
"""
import argparse
import hashlib
import http.client
import http.server
import json
import secrets
import socket
import ssl
import sys
import threading
import time
import urllib.error
import urllib.request

import numpy as np

import config
import records

CACHE = config.DATA / "cache"
PAIRING = CACHE / "hue.json"            # the bridge's address and the key it issued
STATE = CACHE / "alerts.json"           # what was last announced, so each change is told once
SPEECH = CACHE / "speech"               # rendered sentences, by what they say
FRAMES = config.DATA / "frames"

# Colours as CIE xy, which is what the bridge's current interface speaks:
# unmistakable from the next room, not colour management.
COLOURS = {"Green": (0.17, 0.70), "Red": (0.675, 0.322), "Orange": (0.55, 0.41), "Yellow": (0.45, 0.48),
           "Blue": (0.167, 0.04), "Purple": (0.28, 0.11), "Pink": (0.40, 0.19), "Cyan": (0.17, 0.34)}
# What each thing worth telling looks and sounds like, unless [alerts] says otherwise.
EVENTS = {
    "cloud": ("Orange", "Getting cloudy."),
    "clouded": ("Red", "Clouded out. The telescope has lost the stars."),
    "rain": ("Blue", "Rain is on the way. Cover the telescope."),
    "clear": ("Green", "The sky has cleared."),
}
DEFAULTS = {"seconds": 20, "brightness": 100, "restore": True, "every": 60,
            # The house's lights and speaker for call(): off unless the person turns them on for a night
            # (15 November 2026, 21:58: the speaker and every light woke the children).
            "call_house": False}

# The sky as the run's frames show it: the light of each frame's measured
# stars, set against the best the run has managed. Cloud dims the stars long
# before it hides them, and the count of stars is no guide, since a rich field
# is counted only up to a limit (every frame of 13 October 2026 said 300,
# while their light held steady to within a tenth).
RECENT = 5              # frames judged together, so one gust or satellite decides nothing
ENOUGH = 12             # frames a run needs before its best count means anything
THIN, GONE, BACK = 0.6, 0.2, 0.85       # shares of the best light: getting cloudy, clouded out, clear again
STALE = 180             # seconds without a frame after which a run is not "going"
SETTLED = 5             # looks in a row the sky must read clear before "cleared" is said: broken
                        # cloud on 14 October 2026 said cloud, clear and cloud again inside four minutes
# The forecast for the hour ahead.
RAIN_CHANCE, RAIN_MM = 50, 0.1
CLOUD_NOW, CLOUD_NEXT = 40, 70          # per cent: clear enough now, and cloudy enough next hour, to say so


TRIES = 4               # times the bridge is asked before giving up


class AlertError(RuntimeError):
    pass


def settings():
    """[alerts] from config.toml over the defaults, with the pairing kept by `pair`."""
    found = dict(DEFAULTS)
    if PAIRING.exists():
        found.update(json.loads(PAIRING.read_text(encoding="utf-8")))
    found.update(config.hardware().get("alerts", {}))
    found.update(TONIGHT)
    return found


# For one watch only (--light, --no-speaker, --only): the person's choice for
# a night, over [alerts]. 5 December 2026: "summon me by flashing my bedroom
# light if you see rain on the way. do not touch living room lights tonight
# people sleeping there".
TONIGHT = {}


# --- the Hue bridge -----------------------------------------------------------

class Bridge:
    """The few calls of the bridge's current interface (CLIP v2) this needs.
    A key from the old interface is accepted as it is."""

    def __init__(self, address, key):
        if not address or not key:
            raise AlertError("No Hue bridge is set up: press its button and run ./ty alert pair")
        self.address, self.key = address, key
        # The bridge's certificate names its own id, not its address, so no
        # name is checked; the certificate itself is. The one it showed when
        # it was paired (or first asked, for a pairing older than this) is
        # kept, and a bridge showing another is refused: the key is never
        # sent to it. Only the light is refused; the speaker still speaks.
        self.pin = kept_pin(address)
        self.context = ssl.create_default_context()
        self.context.check_hostname, self.context.verify_mode = False, ssl.CERT_NONE

    def ask(self, path, method="GET", body=None):
        data = None if body is None else json.dumps(body).encode()
        headers = {"hue-application-key": self.key, "Content-Type": "application/json"}
        # Tried a few times: on 14 October 2026, over a weak Wi-Fi link, a
        # light was turned green and the call to put it back timed out, so
        # it stayed green.
        for attempt in range(TRIES):
            link = http.client.HTTPSConnection(self.address, timeout=10, context=self.context)
            try:
                link.connect()
                seen = hashlib.sha256(link.sock.getpeercert(binary_form=True)).hexdigest()
                if not self.pin:
                    keep_pin(self.address, seen)
                    self.pin = seen
                elif seen != self.pin:
                    raise AlertError(f"The Hue bridge at {self.address} showed a different certificate from the "
                                     "one kept for it, so it was not sent the key. If the bridge was reset or "
                                     "updated, run ./ty alert pin")
                link.request(method, "/clip/v2/resource" + path, body=data, headers=headers)
                answer = link.getresponse()
                if answer.status in (401, 403):
                    raise AlertError("The Hue bridge refused the key: run ./ty alert pair again")
                if answer.status >= 400:
                    raise AlertError(f"The Hue bridge answered {answer.status}")
                return json.load(answer).get("data", [])
            except (OSError, http.client.HTTPException, ValueError) as error:
                if attempt == TRIES - 1:
                    raise AlertError(f"Could not reach the Hue bridge: {error}") from error
                time.sleep(2)
            finally:
                link.close()

    def lights(self):
        return self.ask("/light")

    def light(self, light_id):
        found = self.ask(f"/light/{light_id}")
        if not found:
            raise AlertError("That light is no longer on the bridge.")
        return found[0]

    def put(self, light_id, body):
        self.ask(f"/light/{light_id}", "PUT", body)


def does_colour(light):
    return isinstance(light.get("color"), dict)


def state_of(light):
    """The parts of a light's state worth putting back."""
    state = {"on": {"on": bool(light.get("on", {}).get("on", False))}}
    if "brightness" in (light.get("dimming") or {}):
        state["dimming"] = {"brightness": light["dimming"]["brightness"]}
    if isinstance((light.get("color") or {}).get("xy"), dict):
        state["color"] = {"xy": dict(light["color"]["xy"])}
    return state


def still_shows(light, wanted):
    """Whether a light still shows what it was set to. Someone who switched
    it off or changed it during an alert meant to: it is then left alone."""
    if bool(light.get("on", {}).get("on")) is not bool(wanted["on"]["on"]):
        return False
    level = light.get("dimming", {}).get("brightness")
    if level is None or abs(float(level) - float(wanted["dimming"]["brightness"])) > 5:
        return False
    if "color" in wanted:
        xy = (light.get("color") or {}).get("xy") or {}
        return all(abs(float(xy.get(axis, 0)) - float(wanted["color"]["xy"][axis])) <= 0.05 for axis in "xy")
    return True


def find_light(bridge, name):
    lights = bridge.lights()
    for light in lights:
        if name in (light.get("id"), light.get("metadata", {}).get("name")):
            return light
    known = ", ".join(sorted(light.get("metadata", {}).get("name", "?") for light in lights))
    raise AlertError(f"No light called '{name}' on the bridge. It has: {known}")


def colour_light(bridge, light, colour, brightness=100, seconds=20, restore=True, sleep=time.sleep):
    """Show `colour` on one light for `seconds`, breathing so it is noticed,
    then put the light back as it was if nobody has changed it meanwhile.
    A white-only light pulses instead. Returns what was done, in words."""
    before = state_of(light)
    wanted = {"on": {"on": True}, "dimming": {"brightness": float(brightness)}}
    if does_colour(light):
        x, y = COLOURS.get(colour, COLOURS["Orange"])
        wanted["color"] = {"xy": {"x": x, "y": y}}
    name = light.get("metadata", {}).get("name", light["id"])
    if not does_colour(light):
        colour = "white (it does no colour)"      # 21 November 2026: "went blue" on a white bulb misled
    bridge.put(light["id"], {**wanted, "alert": {"action": "breathe"}})
    sleep(seconds)
    if not restore:
        return f"{name} set {colour.lower()} and left so"
    if not still_shows(bridge.light(light["id"]), wanted):
        return f"{name} went {colour.lower()}; it was changed meanwhile, so it was left alone"
    bridge.put(light["id"], before)
    return f"{name} went {colour.lower()} for {seconds:g} s and was put back"


def certificate(address):
    """The SHA-256 of the certificate the bridge at `address` shows now."""
    pem = ssl.get_server_certificate((address, 443), timeout=10)
    return hashlib.sha256(ssl.PEM_cert_to_DER_cert(pem)).hexdigest()


def kept_pin(address):
    """The certificate kept for the bridge at `address`, or None."""
    try:
        kept = json.loads(PAIRING.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return kept.get("hue_cert") if kept.get("hue_address") == address else None


def keep_pin(address, fingerprint):
    """Keep `fingerprint` as the bridge's certificate, beside its key."""
    def add(kept):
        if not kept or kept.get("hue_address") != address:
            raise AlertError("No pairing is kept for that bridge: press its button and run ./ty alert pair")
        kept["hue_cert"] = fingerprint
    records.change(PAIRING, add, indent=None, private=True)


def pair(address=None):
    """Ask the bridge for a key. Its button must have been pressed in the last
    half minute; the key and the address are kept in cache/hue.json."""
    if not address:
        with urllib.request.urlopen("https://discovery.meethue.com/", timeout=10) as answer:
            bridges = json.load(answer)
        if not bridges:
            raise AlertError("No Hue bridge was found on this network. Give its address with --address.")
        address = bridges[0]["internalipaddress"]
    pinned = certificate(address)
    context = ssl.create_default_context()
    context.check_hostname, context.verify_mode = False, ssl.CERT_NONE
    request = urllib.request.Request(f"https://{address}/api", method="POST",
                                     data=json.dumps({"devicetype": "telescopeyoke#laptop"}).encode())
    with urllib.request.urlopen(request, timeout=10, context=context) as answer:
        reply = json.load(answer)[0]
    if "error" in reply:
        raise AlertError(f"The bridge at {address} said: {reply['error'].get('description', reply['error'])}. "
                         "Press the round button on top of it and run this again within half a minute.")
    PAIRING.parent.mkdir(parents=True, exist_ok=True)
    records.write(PAIRING, {"hue_address": address, "hue_key": reply["success"]["username"], "hue_cert": pinned},
                  indent=None, private=True)
    return address


# --- the speaker ---------------------------------------------------------------

def spoken(text, render=None):
    """The sentence as MP3, rendered once and kept: rendering is the slow part."""
    path = SPEECH / (hashlib.sha256(text.encode()).hexdigest()[:16] + ".mp3")
    if path.exists() and path.stat().st_size:
        return path.read_bytes()
    if render is None:
        try:
            from gtts import gTTS
        except ImportError as error:
            raise AlertError("Speech needs gTTS: sudo apt install python3-gtts") from error
        from io import BytesIO

        def render(words):
            out = BytesIO()
            gTTS(text=words, lang="en", tld="co.uk").write_to_fp(out)
            return out.getvalue()
    audio = render(text)
    if not audio:
        raise AlertError("The speech service returned nothing.")
    SPEECH.mkdir(parents=True, exist_ok=True)
    path.write_bytes(audio)
    return audio


def lan_address():
    """This computer's address as the speaker sees it. Nothing is sent: the
    socket only asks which way the traffic would go."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.connect(("192.0.2.1", 80))
        return sock.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        sock.close()


class Served:
    """One file, held in memory, at a path nobody could guess, for as long as
    the speaker needs to fetch it. A speaker cannot be handed sound, only an
    address to fetch it from, and this is the whole of what is offered."""

    def __init__(self, body, kind="audio/mp3"):
        path = "/" + secrets.token_urlsafe(24) + ".mp3"

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                if self.path != path:
                    self.send_error(404)
                    return
                self.send_response(200)
                self.send_header("Content-Type", kind)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args):
                pass

        self.server = http.server.ThreadingHTTPServer((lan_address(), 0), Handler)
        self.url = f"http://{self.server.server_address[0]}:{self.server.server_address[1]}{path}"

    def __enter__(self):
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        return self.url

    def __exit__(self, *exc):
        self.server.shutdown()
        self.server.server_close()


def cast():
    try:
        import pychromecast
    except ImportError as error:
        raise AlertError("The speaker needs pychromecast: sudo apt install python3-pychromecast") from error
    return pychromecast


def speakers():
    found, browser = cast().get_chromecasts(timeout=8)
    try:
        return sorted((s.cast_info.friendly_name, s.cast_info.model_name or "", s.cast_info.host) for s in found)
    finally:
        browser.stop_discovery()


def connect(name, address=None):
    """The named speaker: straight to its address if that is known, since
    finding speakers by name fails on some networks, and by searching if not."""
    import uuid
    pychromecast = cast()
    # Tried three times: from the garden the laptop's Wi-Fi is weak, and on
    # 14 October one try in two failed there, while from the house on the
    # 16th every one of three found it in under three seconds.
    for _ in range(3 if address else 0):
        try:
            speaker = pychromecast.get_chromecast_from_host((address, 8009, uuid.UUID(int=0), "", name), timeout=8)
            speaker.wait(timeout=15)
            return speaker
        except Exception:       # the address may have changed; look for it by name after
            time.sleep(2)
    found, browser = pychromecast.get_chromecasts(timeout=10)
    try:
        for speaker in found:
            if speaker.cast_info.friendly_name == name:
                speaker.wait(timeout=15)
                return speaker
    finally:
        browser.stop_discovery()
    raise AlertError(f"Could not find a speaker called '{name}'. ./ty alert speakers lists them.")


def announce(text, name, address=None, volume=None):
    """Say `text` on the speaker and let go of it, so what was playing can resume."""
    audio = spoken(text)
    speaker = connect(name, address)
    before = None
    with Served(audio) as url:
        try:
            if volume is not None:
                before = speaker.status.volume_level
                speaker.set_volume(float(volume))
            media = speaker.media_controller
            media.play_media(url, "audio/mp3")
            media.block_until_active(timeout=15)
            started = time.time()
            while time.time() - started < 8 and media.status.player_state != "PLAYING":
                time.sleep(0.2)
            while time.time() - started < 45 and media.status.player_state not in ("IDLE", "UNKNOWN"):
                time.sleep(0.3)
        finally:
            if before is not None:
                speaker.set_volume(before)
            try:
                speaker.quit_app()
            except Exception:   # tidying up must not hide what went before
                pass
    return f"said on {name}: {text}"


# --- what is worth telling -----------------------------------------------------

def sky_from_frames(stars):
    """'clear', 'cloud' or 'clouded' from the light of a run's stars, frame
    by frame, oldest first, or None while there are too few frames to say.
    The last few are set against the best the run has shown. A frame with no
    stars measured counts as none."""
    stars = [s or 0 for s in stars]
    if len(stars) < ENOUGH:
        return None
    best = float(np.percentile(stars[:-RECENT], 90))
    if best <= 0:
        return None
    share = float(np.median(stars[-RECENT:])) / best
    return "clouded" if share <= GONE else "cloud" if share <= THIN else "clear" if share >= BACK else None


def run_going(now=None, frames=FRAMES):
    """The light of the stars in each frame of the imaging run that is going,
    or None: the newest session with a frame in the last few minutes."""
    now = now or time.time()
    logs = sorted(frames.glob("*/*/frames.jsonl"), key=lambda p: p.stat().st_mtime) if frames.exists() else []
    if not logs or now - logs[-1].stat().st_mtime > STALE:
        return None
    return [entry.get("flux") for entry in records.lines(logs[-1])]


def forecast(weather, now=None):
    """(rain coming, cloud coming) for the hour ahead, from feeds.weather();
    None for either when the forecast does not reach the hour ahead."""
    now = now or time.time()
    t = np.array(weather["time"], dtype=float)
    here = int(np.searchsorted(t, now, side="right")) - 1
    if here < 0 or here + 1 >= len(t):
        return None, None
    ahead = (here, here + 1)
    rain = any((weather["precipitation_probability"][i] or 0) >= RAIN_CHANCE
               or (weather["precipitation"][i] or 0) >= RAIN_MM for i in ahead)
    cloud = weather["cloud_cover"][here] <= CLOUD_NOW and weather["cloud_cover"][here + 1] >= CLOUD_NEXT
    return rain, cloud


def decide(before, sky, rain, cloud_forecast):
    """What to tell, as a list of events, and what to remember: `before` is
    {"sky": ..., "rain": ...} from last time. Each change is told once. With
    a run going the frames say what the sky is doing; with none, the forecast
    may say cloud is coming, and never that it has cleared."""
    events, now = [], dict(before)
    if rain and not before.get("rain"):
        events.append("rain")
    # Not known (no forecast) keeps what was known: never "no rain" from no forecast.
    now["rain"] = before.get("rain", False) if rain is None else bool(rain)
    if sky is None and cloud_forecast and before.get("sky") in (None, "clear"):
        sky = "cloud"
    was = before.get("sky")
    if sky == "clear" and was in ("cloud", "clouded"):
        # Clearing is said only once it has lasted, and only after cloud.
        now["clear_looks"] = before.get("clear_looks", 0) + 1
        if now["clear_looks"] < SETTLED:
            return events, now
        events.append("clear")
    elif sky is not None and sky != was and sky != "clear":
        # Cloud after clear, or worse cloud; thinning from clouded out to cloud is not news.
        if not (was == "clouded" and sky == "cloud"):
            events.append(sky)
    if sky is not None:
        now["sky"], now["clear_looks"] = sky, 0
    return events, now


def tell(event, dry_run=False, say_it=print):
    """Make the alert for one event: the light, then the speaker. Each is done
    if it is set up; one failing does not stop the other."""
    s = settings()
    colour, words = EVENTS[event]
    colour, words = s.get(f"{event}_colour", colour), s.get(f"{event}_words", words)
    if dry_run or config.DEMO:
        say_it(f"Would turn {s.get('light', 'no light chosen')} {colour.lower()} and say \"{words}\" "
               f"on {s.get('speaker', 'no speaker chosen')}.")
        return
    done = []
    thread = None
    if s.get("light"):
        def lit():
            try:
                bridge = Bridge(s.get("hue_address"), s.get("hue_key"))
                done.append(colour_light(bridge, find_light(bridge, s["light"]), colour,
                                         s["brightness"], s["seconds"], s["restore"]))
            except AlertError as error:
                done.append(f"light: {error}")
        thread = threading.Thread(target=lit)
        thread.start()          # the light holds its colour while the speaker talks
    if s.get("speaker"):
        try:
            done.append(announce(words, s["speaker"], s.get("speaker_address"), s.get("volume")))
        except AlertError as error:
            done.append(f"speaker: {error}")
    if thread:
        thread.join()
    for line in done or ["Nothing is set up to tell: see docs/alerts.md."]:
        say_it(line)


def check(dry_run=False, say_it=print):
    """Look once: the run's frames and the forecast. Tells what has changed
    since last time and returns the events told."""
    import feeds
    before = json.loads(STATE.read_text(encoding="utf-8")) if STATE.exists() else {}
    counts = run_going()
    sky = sky_from_frames(counts) if counts else None
    try:
        site = config.load()["site"]
        rain, cloud = forecast(feeds.weather(site["latitude"], site["longitude"]))
        if any(u.get("state") in ("stale", "unavailable") and u["source"].startswith("Open-Meteo")
               for u in feeds.used.values()):
            # An old copy of the forecast is not tonight's: not known, so it
            # can never clear a rain warning (tonight.py holds a GO back the same way).
            say_it("forecast is an old copy (its source did not answer): rain in the next hour not known")
            rain, cloud = None, None
    except Exception as error:      # no network, no site: the frames still count
        say_it(f"forecast not read: {error}")
        rain, cloud = None, None    # not known: neither rain nor dry
    events, now = decide(before, sky, rain, cloud)
    watching = "no run going" if counts is None else f"a run going, {len(counts)} frames, sky {sky or 'not yet judged'}"
    say_it(f"{time.strftime('%H:%M')}  {watching}; rain in the next hour: "
           f"{'not known (no forecast)' if rain is None else 'yes' if rain else 'no'}"
           + (f"  -> {', '.join(events)}" if events else ""))
    for event in events:
        if TONIGHT.get("only") and event not in TONIGHT["only"]:
            say_it(f"{event}: not told tonight (--only {','.join(TONIGHT['only'])})")
            continue
        if event == "rain" and indoors():
            say_it("rain: not told, the kit is indoors (no telescope device on USB)")
            continue
        tell(event, dry_run, say_it)
    if not dry_run:
        STATE.parent.mkdir(parents=True, exist_ok=True)
        records.write(STATE, now, indent=None)
    return events


def indoors():
    """The kit recorded brought in, on the owner's word (kitwatch.py --in):
    the record alone (18 December 2026: only the owner's word changes where
    the kit is; nothing on USB is read for it)."""
    import kitwatch
    try:
        return kitwatch.status().get("state") == "in"
    except Exception:
        return False        # not known: warn, as before


CALL_WORDS = "The telescope needs your attention."   # all a call ever says out loud


def call(words, dry_run=False, say_it=print, bridge=None, speak=None, send=None):
    """Get the person's attention when the telescope needs their hands or
    eyes: every light on the bridge pulses (red where it can), the speaker
    says `words`, and they go to their phone by Telegram. Every light, not
    the one chosen for the sky, so only when the person has said that is
    welcome (19 October 2026: "im the only one in the house tonight so you
    can flash all the lights"). Each part is done if it is set up; one
    failing does not stop the others."""
    s = settings()
    if dry_run or config.DEMO:
        lights = "every light" if s.get("call_house") else f"the {s.get('call_room', 'Living room')} lights"
        say_it(f"Would pulse {lights}, say \"{CALL_WORDS}\" on {s.get('speaker', 'no speaker chosen')} "
               "and send the whole message by Telegram.")
        return
    done, threads = [], []
    if not s.get("call_house"):
        # The living room's lights only, by the Hue app's room, and no speaker:
        # every light lit the children's bedroom (15 November 2026, 21:58).
        # The person: "you can flash the living room light all you want".
        try:
            flash(s.get("call_room", "Living room"), "Red", say_it=say_it, bridge=bridge)
            done.append(f"the {s.get('call_room', 'Living room')} lights went red")
        except AlertError as error:
            done.append(f"lights: {error}")
        bridge = None
    try:
        if bridge is None and not s.get("call_house"):
            raise AlertError("no other lights for calls ([alerts] call_house)")
        bridge = bridge or Bridge(s.get("hue_address"), s.get("hue_key"))
        for light in bridge.lights():
            def lit(light=light):
                try:
                    done.append(colour_light(bridge, light, "Red", s["brightness"], s["seconds"], s["restore"]))
                except AlertError as error:
                    done.append(f"light: {error}")
            threads.append(threading.Thread(target=lit))
            threads[-1].start()
    except AlertError as error:
        done.append(f"lights: {error}")
    if s.get("speaker"):
        # Always the same few words out loud; the whole of it goes by
        # Telegram. 15 November 2026: the speaker read out a schedule step
        # and its command line ("i do not want my speaker reading war and
        # peace"); the person wants only that the telescope needs them.
        try:
            done.append((speak or announce)(CALL_WORDS, s["speaker"], s.get("speaker_address"), s.get("volume")))
        except AlertError as error:
            done.append(f"speaker: {error}")
    if send is None:
        import notify
        send = notify.send
    try:
        done.append("not sent by Telegram (no bot is set up here, or it failed)" if send(words) == 0 else "sent by Telegram")
    except Exception as error:      # a help, never a step anything waits on
        done.append(f"Telegram: {error}")
    for thread in threads:
        thread.join()
    for line in done:
        say_it(line)


NTFY = CACHE / "ntfy.json"      # the person's ntfy topic: random, so only their phone hears it
NTFY_SERVER = "https://ntfy.sh"
WAKE_EVERY, WAKE_TIMES = 60, 10  # seconds between pushes, and how many before giving up


def ntfy_topic(make=False):
    """The kept topic, made (random, unguessable: on ntfy.sh the topic is
    the only lock) when `make` and there is none."""
    if NTFY.exists():
        return json.loads(NTFY.read_text(encoding="utf-8"))["topic"]
    if not make:
        raise AlertError("No ntfy topic yet: run ./ty alert ntfy and subscribe to it in the ntfy app")
    topic = "ty-" + secrets.token_urlsafe(18).replace("_", "").replace("-", "")[:22]
    records.write(NTFY, {"topic": topic, "server": NTFY_SERVER})
    return topic


def _ntfy_post(topic, words, headers):
    request = urllib.request.Request(f"{NTFY_SERVER}/{topic}", data=words.encode("utf-8"), method="POST",
                                     headers=headers)
    with urllib.request.urlopen(request, timeout=15) as reply:
        reply.read()


SILENCES = ((15, "15 min"), (30, "30 min"), (60, "1 hour"), (120, "2 hours"))      # the owner, 26 December 2026


def answered(topic, since, kinds=None):
    """What was pressed since `since`: the minutes of silence asked for (0
    for "I'm up"), or None for nothing yet. The buttons post "MINUTES KIND"
    to TOPIC-ok; `kinds` are the alerts whose buttons count, so an old
    "radar cannot be read" on the phone never answers a rain alert."""
    try:
        with urllib.request.urlopen(f"{NTFY_SERVER}/{topic}-ok/json?poll=1&since={int(since)}", timeout=15) as r:
            lines = r.read().decode("utf-8").splitlines()
    except (OSError, ValueError):
        return None
    pressed = None
    for line in lines:
        try:
            minutes, kind = str(json.loads(line).get("message", "")).split()
            minutes = int(minutes)
        except (ValueError, AttributeError):
            continue
        if (kinds is None or kind in kinds) and minutes in (0, *(m for m, _ in SILENCES)):
            pressed = minutes       # the last press counts
    return pressed


def _buttons(topic, kind, choices):
    return "; ".join(f"http, {label}, {NTFY_SERVER}/{topic}-ok, method=POST, body={minutes} {kind}, clear=true"
                     for minutes, label in choices)


def wake(words, every=WAKE_EVERY, times=WAKE_TIMES, say_it=print, sleep=time.sleep, kind="alert", kinds=None):
    """Wake the person: an urgent ntfy push (the app's alarm, through Do Not
    Disturb where they allowed it), sent again every `every` seconds until
    they press a button or `times` have gone. 20 November 2026: "a text or
    multiple texts probably wont do it". The words stay generic: they pass
    through ntfy.sh, so never the site's name. Returns the minutes of silence
    they asked for (0 for "I'm up"), None for no answer. ntfy shows three
    buttons at most, so the longest silence and "I'm up" are on a second,
    soundless message beside every push (the owner, 26 December 2026: "why
    do i not get all the choices on every alert?"; it went with the first only)."""
    topic, started = ntfy_topic(), time.time()
    kinds = kinds or (kind,)
    headers = {"Title": "Telescope", "Priority": "urgent", "Tags": "umbrella,rotating_light",
               "Actions": _buttons(topic, kind, [(m, f"Silence {t}") for m, t in SILENCES[:3]])}
    more = {"Title": "Telescope: more choices", "Priority": "low",
            "Actions": _buttons(topic, kind, [(m, f"Silence {t}") for m, t in SILENCES[3:]] + [(0, "I'm up")])}
    for n in range(1, times + 1):
        try:
            _ntfy_post(topic, words, more)
            _ntfy_post(topic, words, headers)
            say_it(f"  wake {n}/{times}: pushed by ntfy")
        except OSError as problem:
            say_it(f"  wake {n}/{times}: ntfy failed ({problem})")
        for _ in range(int(every // 5)):
            sleep(5)
            minutes = answered(topic, started, kinds)
            if minutes is not None:
                say_it("  wake: acknowledged " + (f"(silence for {minutes} min)" if minutes else "(I'm up)"))
                return minutes
    say_it(f"  wake: no answer after {times} pushes")
    return None


SKY_CALLED = CACHE / "sky-called.json"     # the sky last told of while bagged: one call for each clear spell
CLEAR_WORDS = "The sky has cleared. The telescope is still bagged: take the bag off to go on."


def cleared(sky, say_it=print, kit=None, room=None, since=0):
    """The sky has cleared over a bagged telescope: fetch the person, by the call room's lights (green), a Telegram
    message and the phone's alarm until they answer. Once a clear spell; cloud makes the next one new. 27 December
    2026: it cleared at 23:27, one silent message went, and half an hour of clear sky was lost ("you were supposed
    to flash the lights"). With `room`, the owner asked to be called when it clears:
    that room's lights, bagged or not, once a clear spell from `since` on. Returns the thread, or None when there is nothing to tell."""
    import kitwatch
    import records
    kit = kit or kitwatch.status()
    if (kit.get("state") != "bagged" and not room) or sky not in ("clear", "cloud"):
        return None
    before = records.read(SKY_CALLED, {}) or {}
    records.write(SKY_CALLED, {"sky": sky, "t": time.time()})
    if sky != "clear" or (before.get("sky") == "clear" and before.get("t", 0) >= (since if room else kit.get("since") or 0)):
        return None
    words = CLEAR_WORDS if kit.get("state") == "bagged" else "The sky has cleared, by the security camera."

    def lights():
        flash(room or settings().get("call_room", "Living room"), "Green", say_it=say_it)

    def telegram():
        import notify
        notify.send(words)

    def fetch():
        for part in (lights, telegram, lambda: wake(words, say_it=say_it, kind="clear")):
            try:
                part()
            except Exception as error:      # one failing never stops the others
                say_it(f"  clear sky call: {error}")
    thread = threading.Thread(target=fetch, daemon=True)
    thread.start()
    return thread


def room_lights(bridge, room):
    """The lights the bridge puts in the room named `room` (the Hue app's
    room, matched whole, ignoring case), never by the lights' own names:
    on 7 November 2026 a light named "Living room ceiling" was in a child's
    bedroom, and a match on names flashed it twice at night."""
    rooms = [r for r in bridge.ask("/room") if r.get("metadata", {}).get("name", "").lower() == room.lower()]
    if len(rooms) != 1:
        names = ", ".join(r.get("metadata", {}).get("name", "?") for r in bridge.ask("/room"))
        raise AlertError(f"No single room is called \"{room}\" on the bridge (it has: {names})")
    inside = {child["rid"] for child in rooms[0].get("children", [])}
    devices = {service["rid"]: device["id"] for device in bridge.ask("/device")
               for service in device.get("services", []) if service.get("rtype") == "light"}
    return [light for light in bridge.lights() if light["id"] in inside or devices.get(light["id"]) in inside]


def flash(room, colour="Green", dry_run=False, say_it=print, bridge=None):
    """Pulse only the lights in one room of the Hue app, and say nothing on
    the speaker: the call for when other people are in the house."""
    s = settings()
    if config.DEMO and bridge is None:       # no lights of the house's from a pretend telescope
        say_it(f"The pretend telescope flashes nobody's lights: on a real one, the {room}'s would have pulsed {colour.lower()} now.")
        return
    bridge = bridge or Bridge(s.get("hue_address"), s.get("hue_key"))
    chosen = room_lights(bridge, room)
    if not chosen:
        raise AlertError(f"The room \"{room}\" has no lights on the bridge")
    names = ", ".join(light.get("metadata", {}).get("name", light["id"]) for light in chosen)
    if dry_run or config.DEMO:
        say_it(f"Would pulse {colour.lower()}, in the room \"{room}\": {names}; no speaker.")
        return
    done, threads = [], []
    for light in chosen:
        def lit(light=light):
            try:
                done.append(colour_light(bridge, light, colour, s["brightness"], s["seconds"], s["restore"]))
            except AlertError as error:
                done.append(f"light: {error}")
        threads.append(threading.Thread(target=lit))
        threads[-1].start()
    for thread in threads:
        thread.join()
    for line in done:
        say_it(line)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("command", choices=["watch", "check", "test", "say", "call", "flash", "pair", "pin", "lights",
                                            "speakers", "ntfy", "wake"])
    ap.add_argument("what", nargs="?", help="for test: cloud, clouded, rain or clear; for say and call: the words; "
                    "for flash: the room's name in the Hue app")
    ap.add_argument("--address", help="for pair: the bridge's address, if it is not found by itself")
    ap.add_argument("--dry-run", action="store_true", help="say what would be done; no light, no speaker")
    ap.add_argument("--light", help="for watch, check and test: this light instead of [alerts] light")
    ap.add_argument("--no-speaker", action="store_true", help="for watch, check and test: no speaker")
    ap.add_argument("--only", help="for watch and check: tell only these events (as rain or rain,clouded)")
    args = ap.parse_args(argv)
    if args.light:
        TONIGHT["light"] = args.light
    if args.no_speaker:
        TONIGHT["speaker"] = None
    if args.only:
        TONIGHT["only"] = [e.strip() for e in args.only.split(",")]
        unknown = [e for e in TONIGHT["only"] if e not in EVENTS]
        if unknown:
            ap.error("--only takes: " + ", ".join(EVENTS))
    try:
        if args.command == "pair":
            print(f"Paired with the bridge at {pair(args.address)}. ./ty alert lights shows what it has.")
        elif args.command == "pin":
            # After a bridge was reset or updated: keep the certificate it shows now.
            address = settings().get("hue_address")
            if not address:
                raise AlertError("No Hue bridge is set up: press its button and run ./ty alert pair")
            keep_pin(address, certificate(address))
            print(f"Kept the certificate the bridge at {address} shows now; another will be refused.")
        elif args.command == "lights":
            s = settings()
            for light in Bridge(s.get("hue_address"), s.get("hue_key")).lights():
                print(f"{light.get('metadata', {}).get('name', '?'):28} {'colour' if does_colour(light) else 'white only'}")
        elif args.command == "speakers":
            for name, model, host in speakers():
                print(f"{name:28} {model:20} {host}")
        elif args.command == "say":
            s = settings()
            if not args.what:
                ap.error("say needs the words")
            if not s.get("speaker"):
                raise AlertError("No speaker is chosen: see docs/alerts.md")
            print(f"Would say \"{args.what}\" on {s['speaker']}." if args.dry_run
                  else announce(args.what, s["speaker"], s.get("speaker_address"), s.get("volume")))
        elif args.command == "ntfy":
            topic = ntfy_topic(make=True)
            print(f"In the ntfy app: + (subscribe), server {NTFY_SERVER}, topic {topic}. Then on the phone, "
                  "the topic's settings: allow it through Do Not Disturb. Try it: ./ty alert wake")
        elif args.command == "wake":
            words = args.what or "Test: the telescope's wake-up. Press any button."
            if args.dry_run:
                print(f"Would push \"{words}\" to ntfy topic {ntfy_topic()} every {WAKE_EVERY} s, "
                      f"up to {WAKE_TIMES} times, until a button is pressed.")
            else:
                wake(words)
        elif args.command == "call":
            if not args.what:
                ap.error("call needs the words")
            call(args.what, args.dry_run)
        elif args.command == "flash":
            if not args.what:
                ap.error("flash needs the room's name in the Hue app, such as \"Living room\"")
            flash(args.what, dry_run=args.dry_run)
        elif args.command == "test":
            if args.what not in EVENTS:
                ap.error("test needs one of: " + ", ".join(EVENTS))
            tell(args.what, args.dry_run)
        elif args.command == "check":
            check(args.dry_run)
        else:
            every = settings()["every"]
            print(f"Watching the sky every {every:g} s. Ctrl+C to stop.")
            while True:
                try:
                    check(args.dry_run)
                except AlertError as error:
                    print(error)
                time.sleep(every)
    except AlertError as error:
        sys.exit(str(error))
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
