#!/usr/bin/env python3
"""Stream the telescope live to YouTube, Twitch or both while it is imaging.

    ./ty stream                    what it would do now, and why; streams nothing
    ./ty stream watch              keep watching: stream while a run is imaging, stop when it is not
    ./ty stream cuts               the last stream's list for editing: keep, speed up, cut
    ./ty stream overwrite F.mkv "WORDS" --with "OTHERS"   change words of the conversation in a recording's edit
    ./ty stream watch --to F.mp4   the same into a file, to try it with no account and no key
    ./ty stream watch --install    run `watch` as a systemd user service, from boot; it idles while off
    ./ty stream frame              make one picture of what would be sent, as cache/stream-preview.jpg
    ./ty stream frame --director   the same with the director's answer written over it, to see why
    ./ty stream preview            the new look (docs/stream-look.md) in each state, as cache/stream-preview/*.png
    ./ty stream scenes             each of the director's scenes drawn, as cache/stream-scenes/*.png (and 9:16)
    ./ty stream frame --vertical   the 9:16 picture for phones, as cache/stream-vertical.jpg
    ./ty stream key youtube-vertical  YouTube's vertical live key: the 9:16 picture is sent too
    ./ty stream director           what the stream shows now and why, and what it left out (director.py)
    ./ty stream director --clear   forget the target the telescope was last aimed at
    ./ty stream conversation this  put this Claude session's conversation on the stream (hide, show, off)
    ./ty stream twitch-login       once: let it set the Twitch channel's title, category and tags (twitch.py)
    ./ty stream key                paste the stream key in (not shown as typed); kept readable only by you
    ./ty stream key youtube        the same for one service, when streaming to more than one

Off unless [stream] enabled in config.toml (the Settings screen has it).
Where it goes is [stream] service: "youtube", "twitch", or "custom" with
[stream] url; or several at once, as a list (["youtube", "twitch"]) or
joined with + ("youtube+twitch", which is what the Settings screen writes).
The picture is encoded once and sent to every one through ffmpeg's tee
muxer, each with onfail=ignore, so one service dropping the stream leaves
the others on air (the dropped one comes back at the next start).

A stream key is the person's and works like a password: kept readable only
by them under ~/.config/telescopeyoke/, never in config.toml, never shown,
never written to a log. Each service has its own file, stream-key-youtube,
stream-key-twitch or stream-key-custom (`./ty stream key SERVICE`). The
plain stream-key (`./ty stream key`) is the key when there is one service,
as it always was, and when there are several it is still the Twitch key
when stream-key-twitch is missing: it held the Twitch key before there
were two. A service with no key is left out, said once, and the stream goes
to the others.

What is sent: the running stack, beside the newest frame, with the target,
how many frames, and what is next; the owner's conversation with Claude
(broadcast/conversation.py), the security camera's view of the telescope
(broadcast/scopecam.py) and the cloud map, drawn by broadcast/studio.py.
The pictures change every few seconds, so a few frames a
second are sent, the picture repeating between updates, with a sound track
as the services expect: silent, but for the focus tones while focusing
([stream] focus_tones, on unless set false). The video is encoded by the laptop's own
video hardware where it has some (Intel Quick Sync, through VAAPI), so it
does not take the processors the stacking needs.

What is going on, and so what is shown, is decided in one place,
director.py, from the target the telescope was last aimed at, the activity
lines, the newest picture's age, the lucky imaging's stage and the
schedule; its answer is kept in cache/broadcast.json every LOOK_S.

It starts when a run's newest frame is under START_S old, when the camera
has a fresh picture whatever takes it, while a Moon video is stacked, or
while the telescope focuses or is polar aligned (observatory(): their own
files, with a look of their own and the focus tones as the sound), and stops when
nothing new has come for STOP_S: cloud, the end of the night, or the
telescope put away. YouTube makes and ends a broadcast by itself when its stream key
has Auto-start and Auto-stop on; Twitch goes live when the stream arrives.
"""
import argparse
import getpass
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
from PIL import Image

import config
from broadcast.onair import (BETWEEN_S, START_S, broadcasting, due_soon, imaging, latest_age,  # noqa: F401
                             night_over, observatory, phase, runner_alive, seeing, set_up)

WEB = config.DATA / "web"
KEY_FILE = Path(os.path.expanduser("~/.config/telescopeyoke/stream-key"))
PREVIEW = config.DATA / "cache" / "stream-preview.jpg"   # not web/: that goes on the pages
PROGRESS = config.DATA / "cache" / "stream-progress.txt"   # ffmpeg's own speed reports
WIDTH, HEIGHT = 1920, 1080
FALLBACK = (1280, 720)  # when the upload cannot keep up with 1080p
BITRATE = {(1920, 1080): "5000k", (1280, 720): "3000k", (1080, 1920): "4000k"}
VERTICAL = (1080, 1920)  # the phones' picture (YouTube's vertical live), sent when it has its own key
FPS = 30                # frames a second sent, as the services expect
INPUT_FPS = 10          # pictures a second handed to ffmpeg, which repeats each up to FPS
FADE = 3                # pictures in a crossfade: 300 ms
SLOW_S = 60             # falling behind this long (sustained, not a blip): go down to FALLBACK
BREAKS = 3              # the stream breaking off this often within BREAKS_S at 1080p: go down too
BREAKS_S = 600
TEST_S = 20             # Twitch's bandwidth test at the start: seconds of 1080p sent and not shown
MEASURE_S = 300         # a transit's light curve is measured again this often
LOOK_S = 2              # how often the focus and polar files are looked at while watching
STOP_S = 300            # no new frame for this long: stop streaming
# RTMPS (TLS): the stream key is in the address, and plain RTMP sends it
# unencrypted. Both services publish these secure ingest points.
INGEST = {
    "youtube": "rtmps://a.rtmps.youtube.com:443/live2/{key}",
    "twitch": "rtmps://live.twitch.tv:443/app/{key}",
    "youtube-vertical": "rtmps://a.rtmps.youtube.com:443/live2/{key}",
}


NAMES = {"youtube": "YouTube", "twitch": "Twitch", "custom": "the custom address",
         "youtube-vertical": "YouTube's vertical live"}


def settings():
    found = config.hardware().get("stream", {})
    return {"enabled": bool(found.get("enabled", False)), "service": found.get("service", "youtube"),
            "url": found.get("url", ""), "tones": bool(found.get("focus_tones", True)),
            "narration": bool(found.get("narration", False)), "clips": bool(found.get("clips", False))}


def services(s):
    """The services streamed to, in order: [stream] service as one name, a
    list of names, or names joined with +."""
    found = s["service"]
    names = found if isinstance(found, (list, tuple)) else str(found).split("+")
    out = []
    for name in (str(n).strip().lower() for n in names):
        if name and name not in out:
            out.append(name)
    return out or ["youtube"]


def key_file(service=None):
    """Where a service's own key is kept; KEY_FILE, the plain one, for None."""
    return KEY_FILE if service is None else KEY_FILE.with_name(f"stream-key-{service}")


def _read(path):
    try:
        return path.read_text(encoding="utf-8").strip() or None
    except OSError:
        return None


def key_path(service=None, alone=True):
    """The file `service`'s key is read from, or None when there is none:
    its own file first, then the plain KEY_FILE when it is the only service
    (`alone`) or Twitch, whose key that file held before there were two."""
    places = [KEY_FILE] if service is None else \
        [key_file(service)] + ([KEY_FILE] if alone or service == "twitch" else [])
    return next((p for p in places if _read(p)), None)


def key(service=None, alone=True):
    """The stream key, or None. Read only here, and only when streaming."""
    found = key_path(service, alone)
    return _read(found) if found else None


def keep_key(text, service=None):
    """Keep a stream key (`service`'s own, or the plain one), readable only
    by its owner. False when empty."""
    text = text.strip()
    if not text:
        return False
    path = key_file(service)
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as out:
        out.write(text + "\n")
    os.chmod(path, 0o600)
    return True


def destination(s, stream_key):
    if s["service"] == "custom":
        if not s["url"]:
            return None
        if plain_with_key(s["url"], stream_key):
            return None
        return s["url"].replace("{key}", stream_key)
    template = INGEST.get(s["service"])
    return template.format(key=stream_key) if template else None


def plain_with_key(url, stream_key):
    """Plain rtmp:// carrying the key would send it unencrypted: refused."""
    return url.startswith("rtmp://") and ("{key}" in url or bool(stream_key) and stream_key in url)


def destinations(s):
    """([(service, address, key)], [(service, why it is left out)]) for
    the services in `s`: one without a key, or not known, is left out."""
    names = services(s)
    found, left = [], []
    for name in names:
        if name not in INGEST and name != "custom":
            left.append((name, f"{name} left out: not a service this streams to (youtube, twitch or custom)."))
            continue
        stream_key = key(name, alone=len(names) == 1)
        address = destination(dict(s, service=name), stream_key) if stream_key else None
        if address:
            found.append((name, address, stream_key))
        elif stream_key and name == "custom" and s.get("url") and plain_with_key(s["url"], stream_key):
            left.append((name, f"{NAMES[name]} left out: its url is plain rtmp://, which would send the "
                               "stream key unencrypted; give its rtmps:// address."))
        elif stream_key:
            left.append((name, f"{NAMES[name]} left out: no [stream] url in config.toml."))
        else:
            left.append((name, f"{NAMES[name]} left out: no stream key in {key_file(name)} "
                               f"(./ty stream key {name})."))
    return found, left


def hidden(text, keys):
    """Text with the key, or every one of `keys`, taken out, for anything
    that might be shown."""
    for stream_key in ([keys] if isinstance(keys, str) else keys or []):
        if stream_key:
            text = text.replace(stream_key, "<stream key>")
    return text


def status():
    try:
        return json.loads((WEB / "status.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def night_ending(st, between, active):
    """Whether the night is done with the stream: no run imaging, nothing else
    worth going on air for (a lucky-imaging video of the Moon, the live view,
    focusing, polar alignment), no next step due, and the schedule run to its
    end. The stream then stops at once: there is no end-of-night card, whose
    figures came from the last run's status and were often another night's
    (30 October 2026)."""
    return not imaging(st) and not active and not between and night_over(st)


def decide(streaming, st, quiet_since, now, between=False, ending=False, active=False):
    """("start" | "stop" | "carry on", quiet_since): start when a run is
    imaging, or when the observatory is focusing or polar aligning
    (`active`); carry on between targets while the schedule has more due
    (`between`); stop at once when the night is over (`ending`); otherwise
    stop once nothing new has come for STOP_S."""
    if imaging(st) or active:
        return ("carry on" if streaming else "start"), None
    if not streaming:
        return "carry on", None
    quiet_since = now if quiet_since is None else quiet_since
    if between:
        return "carry on", quiet_since
    if ending:
        return "stop", quiet_since
    return ("stop" if now - quiet_since >= STOP_S else "carry on"), quiet_since


def resumed(action, streaming, live):
    """decide()'s action for a stream that was on air and has dropped
    (`live`, no ffmpeg): what would carry on starts again, whatever the rules
    for a first start say. 20 December 2026: YouTube dropped it while the
    star watch waited for cloud, and it stayed off as if never set up."""
    return "start" if live and not streaming and action == "carry on" else action


def one_video(action, streaming, paused):
    """decide()'s action on a night's own stream (--tonight) with the telescope outside: one YouTube video a night,
    so nothing but the night's end stops it, whatever the schedule does (the owner, 26 December 2026: a changed or
    finished schedule, five quiet minutes or a test each ended the video and began another). `paused`: a test or the
    skyline survey, never shown, stops the sending and leaves the video open."""
    if paused:
        return "stop" if streaming else "hold"
    return "carry on" if action == "stop" else action


RESUME_S = 30 * 60     # a watcher started again this soon after the last picture sent goes on with that stream


def was_live(now):
    """Whether the stream was on air until just now: ffmpeg's progress file,
    which a stop by the rules takes away."""
    try:
        return 0 <= now - PROGRESS.stat().st_mtime < RESUME_S
    except OSError:
        return False


def session_of(st):
    """The newest session folder of the run status.json describes."""
    try:
        return sorted(p for p in (config.DATA / "frames" / st["name"]).iterdir() if p.is_dir())[-1]
    except (KeyError, OSError, IndexError):
        return None


def pictures(st=None):
    """The stack and the newest single frame; no stack when status.json
    says web/stack.jpg is an earlier run's (serve.stack_status)."""
    stack = single = None
    if ((st or {}).get("stack") or {}).get("current") is not False:
        try:
            with Image.open(WEB / "stack.jpg") as im:
                stack = im.convert("RGB")
        except OSError:
            pass
    try:
        # Read on its own: no stack must never cost the newest frame.
        with Image.open(WEB / "latest.jpg") as im:
            single = im.convert("RGB")
    except OSError:
        pass
    return stack, single


OPEN_S = 60               # the night-opens card is held this long when the stream first goes on air


def utc_clock(value):
    """'21:10 UTC' from a datetime or an ISO time with its zone; None if it is neither."""
    import datetime
    try:
        when = value if isinstance(value, datetime.datetime) else datetime.datetime.fromisoformat(str(value))
        if when.tzinfo is None:
            return None             # a time without its zone cannot be said in UTC
        return when.astimezone(datetime.timezone.utc).strftime("%H:%M UTC")
    except (TypeError, ValueError):
        return None


def programme_words(p):
    field = p.get("field") or ""
    if field == "Tabby":
        return "Tabby's star"
    if p.get("mosaic"):
        return f"{field} mosaic fields"
    if "novae" in (p.get("programme") or ""):
        return f"{field} nova patrol"
    return field


def open_lines(brief, st):
    """The night-opens card: the forecast's verdict and clear spell, the
    darkness, the Moon, and what tonight will try, from agent.night() and
    tonight's schedule. Only what is known."""
    lines = []
    if brief.get("verdict"):
        cloud = brief.get("mean_cloud_percent")
        lines.append(("THE SKY", f"forecast {brief['verdict']}" + (f", {cloud}% cloud on average" if cloud is not None
                                                                    else "")))
    window = brief.get("clear_window") or []
    if len(window) == 2 and all(utc_clock(t) for t in window):
        lines.append(("CLEAR SPELL", f"{utc_clock(window[0])[:5]} to {utc_clock(window[1])}"
                      + (f", about {brief['clear_hours']} h" if brief.get("clear_hours") else "")))
    dark = brief.get("darkness") or {}
    if utc_clock(dark.get("start")) and utc_clock(dark.get("end")):
        level = f"{dark['level']} darkness" if dark.get("level") else "dark"
        lines.append(("DARK", f"{level} from {utc_clock(dark['start'])[:5]} to {utc_clock(dark['end'])}"))
    moon = brief.get("moon") or {}
    if moon.get("illumination") is not None:
        words = f"{moon['illumination']}% lit, {'waxing' if moon.get('waxing') else 'waning'}"
        if utc_clock(moon.get("rise")):
            words += f", rises {utc_clock(moon['rise'])}"
        if utc_clock(moon.get("set")):
            words += f", sets {utc_clock(moon['set'])}"
        lines.append(("THE MOON", words))
    trying = [s["label"].split(",")[0] for s in (st.get("schedule") or {}).get("steps") or []
              if s.get("status") in ("queued", "running")
              and not s["label"].lower().startswith(("goto", "focus", "keep going"))]
    if not trying:
        found = brief.get("discovery") or []
        clear = [p for p in found if p.get("in_clear")]
        trying = [programme_words(p) for p in (clear or [p for p in found if p.get("window")])]
    if trying:
        lines.append(("TONIGHT WILL TRY", ", ".join(dict.fromkeys(trying[:5]))))
    # A Moon step on tonight's plan gets its own line, said as what will
    # happen; never when no Moon step is planned.
    import sky
    if any(sky.object_kind(t) == "moon" for t in trying):
        lit = (f"{moon['illumination']}% lit, {'waxing' if moon.get('waxing') else 'waning'} · "
               if moon.get("illumination") is not None else "")
        lines.append(("TONIGHT: THE MOON", f"{lit}coming up: close-up imaging → frame selection → final stack"))
    return lines


def hope_words(step, names=None):
    """One step of tonight's plan (agent.night()'s recommendation) as what it
    hopes to find, in words for someone who has never used a telescope."""
    import re
    if names is None:
        from broadcast import streamlook
        names = {k: v.get("common") for k, v in streamlook.targets().get("targets", {}).items()}
    what, why = step.get("what") or "", step.get("why") or ""
    field = what.split("-")[0].upper() if what.lower().startswith(("m31", "m33")) else what
    name = f"the {names[field]}" if names.get(field) else field
    nights = re.search(r"seen on (\d+) nights", why)
    if what.lower() == "tabby":
        return "Measure Tabby's star, the star with the strangest dips known, for a new dip"
    if nights:
        return (f"Look again at a faint spot in {name} seen on {nights.group(1)} earlier nights: "
                "a new star, or nothing?")
    if "novae" in what:
        return f"Search {name} for novae: stars that suddenly flare up thousands of times brighter"
    if "panels" in what:
        return f"Photograph {name} edge to edge and compare it with earlier nights, star by star"
    return f"Photograph {name}"


def cloud_lines(brief, schedule=None):
    """The waiting-for-cloud card (4 November 2026: "a card saying what we
    hope to achieve if the cloud clears"): [(time, hope)] for tonight's plan
    and the forecast's clear spell. Prefer the actual queue to the planner's
    recommendations."""
    queued = (schedule or {}).get("steps") or []
    if queued:
        hopes = []
        for step in queued:
            if step.get("status") not in ("queued", "running"):
                continue
            command = step.get("command") or []
            if command and Path(command[0]).stem in ("focus", "mount", "sxwheel"):
                continue
            clock = time.strftime("%H:%M", time.gmtime(step["start"])) if step.get("start") else ""
            hopes.append((clock, step["label"]))
    else:
        steps = ((brief or {}).get("recommendation") or {}).get("steps") or []
        hopes = [((utc_clock(s.get("start")) or "")[:5], hope_words(s)) for s in steps]
    window = (brief or {}).get("clear_window") or []
    sky = (f"The forecast gives a clear spell {utc_clock(window[0])[:5]} to {utc_clock(window[1])}"
           if len(window) == 2 and all(utc_clock(t) for t in window) else None)
    return {"hopes": hopes[:5], "sky": sky}


def night_began(now):
    """When tonight's setting up could have begun: the last noon, local time."""
    import datetime
    local = datetime.datetime.fromtimestamp(now)
    noon = local.replace(hour=12, minute=0, second=0, microsecond=0)
    return (noon if local >= noon else noon - datetime.timedelta(days=1)).timestamp()


def _record(name, key, folder=None):
    """A cache record's time (its `key`) and the record, or (None, {})."""
    path = (folder or config.DATA) / "cache" / name
    try:
        if name.endswith(".jsonl"):
            lines = path.read_text(encoding="utf-8").strip().splitlines()
            d = json.loads(lines[-1]) if lines else {}
        else:
            d = json.loads(path.read_text(encoding="utf-8"))
        return float(d.get(key) or 0) or None, d
    except (OSError, ValueError, AttributeError):
        return None, {}


def setup_steps(now, imaging_now=False):
    """The setup card's steps (4 November 2026: "show the steps and cross
    them out when complete"), each (label, "done" | "now" | "open", detail),
    from what the steps' own commands keep: the handset's clock
    (mount.py settime), the last focus run or check (focus.py), the polar
    measurement (polaralign.py), and a run imaging the first target."""
    began = night_began(now)
    clock, _ = _record("handset_clock.json", "saved")
    focused, f = _record("focus_runs.jsonl", "saved", config.camera_folder())
    polar, p = _record("polar.json", "measured")
    hfr = f.get("checked_hfr") or f.get("hfr") or f.get("best_hfr")
    try:
        import readiness
        rain_on = readiness.check_rain()["state"] == "ok"
    except Exception:       # noqa: BLE001 - the card goes on without it
        rain_on = False
    # The rain watch first, as the setup does (17 December 2026).
    found = [("Rain watch on", rain_on, None),
             ("Set the handset", bool(clock and clock >= began), None),
             ("Check focus, and fine-tune it if needed", bool(focused and focused >= began),
              f"in focus: star size {hfr:.2f}" if hfr else None),
             ("Check the polar alignment", bool(polar and polar >= began),
              f"{p['total_deg']:.2f}° from the pole" if p.get("total_deg") is not None else None),
             ("Find and centre the first target", bool(imaging_now), None)]
    out, current = [], False
    for label, done, detail in found:
        state = "done" if done else ("open" if current else "now")
        current = current or not done
        out.append((label, state, detail if done else None))
    return out


def setup_card_due(directed, segment, now, st=None, talking=False):
    """Whether the stream is setting up rather than observing: while the star
    watch waits for cloud to clear, whatever else is done; and from the kit
    being recorded outside (or the handset set) until a run is imaging.
    Focusing and polar alignment keep their own looks (`segment`)."""
    if segment:
        return False
    if directed.get("programme") == _cloud_words():
        return True
    if directed.get("run_current") or (directed.get("scene") or "").startswith("moon_") \
            or directed.get("programme") == "live view":
        return False
    # Only once tonight's setting up has begun and while it goes on (a step, or
    # the two talking, within SETUP_S): never all afternoon, nor after packing up.
    began = night_began(now)
    clock, _ = _record("handset_clock.json", "saved")
    focused, _ = _record("focus_runs.jsonl", "saved", config.camera_folder())
    polar, _ = _record("polar.json", "measured")
    out = _kit_out_since(now)
    if not out and not (clock and clock >= began):
        return False
    times = [t for t in (out, clock, focused, polar) if t and t >= began]
    if not times or (now - max(times) > SETUP_S and not talking):
        return False
    start = out if out and out >= began else began
    if imaged_tonight(st or {}, start, now) or night_ended(start):
        return False                    # between targets, or packing up: not setting up
    return True


SETUP_S = 90 * 60
# The steps a night needs before its imaging goes on air (onair.set_up), by name: never by their place in the list.
NEEDED = ("Set the handset", "Check focus, and fine-tune it if needed", "Check the polar alignment")


def needed_done(now):
    return sum(state == "done" for label, state, _ in setup_steps(now) if label in NEEDED)


def imaged_tonight(st, since, now):
    """Whether a run has taken a picture since `since`."""
    age = st.get("age")
    return bool(st.get("name")) and isinstance(age, (int, float)) and now - age > since


def night_ended(since):
    """Whether the night was ended (schedule.py end) after `since`."""
    try:
        return float((config.DATA / "cache" / "night.ended").read_text(encoding="utf-8").strip()) > since
    except (OSError, ValueError):
        return False


def _cloud_words():
    from broadcast import director
    return director.CLOUD


class Hopes:
    """Tonight's plan for the cloud card, read on a thread of its own every
    HOPES_S (it reads the forecast), so the picture never waits for it."""

    def __init__(self, get=None):
        self.brief, self.read_at, self.get = None, None, get

    def __call__(self, now):
        import threading
        if self.read_at is None or now - self.read_at >= HOPES_S:
            self.read_at = now
            threading.Thread(target=lambda: setattr(self, "brief", night_brief(self.get) or self.brief),
                             daemon=True).start()
        return self.brief


HOPES_S = 600


def night_brief(get=None):
    """Tonight's plan (agent.night), or None when it cannot be had."""
    try:
        if get is None:
            import agent
            get = agent.night
        return get()
    except Exception:
        return None


class Opening:
    """The night-opens card, from the first time the stream goes on air in a
    night until OPEN_S later. Tonight's plan is read on its own thread (it
    reads the forecast), so going on air never waits for it; with no plan,
    there is no card."""

    def __init__(self, now, get=None):
        import threading
        self.until, self.brief = now + OPEN_S, None
        threading.Thread(target=lambda: setattr(self, "brief", night_brief(get)), daemon=True).start()

    def showing(self, now):
        return bool(self.brief) and now < self.until


def between_state(st, now):
    """The card between targets: what comes next and how far the getting
    ready has gone, from what is being done now (activity.py)."""
    import activity
    steps = (st.get("schedule") or {}).get("steps") or []
    upcoming = next((s for s in steps if s.get("status") in ("running", "queued")
                     and not s["label"].lower().startswith(("goto", "focus"))), None)
    labels = {"goto": "moving telescope", "solve": "confirming field", "focus": "checking focus",
              "imaging": "imaging"}
    found = activity.step_of(activity.phase())
    current = activity.ORDER.index(found) if found else None
    checklist = [(labels[name], "now" if i == current else ("done" if current is not None and i < current else "open"))
                 for i, name in enumerate(activity.ORDER)]
    label = upcoming["label"] if upcoming else "the next target"
    begins = max(0, (upcoming.get("start") or now) - now) if upcoming else 0
    tonight = [(s["label"].split(",")[0], {"done": "done", "running": "running"}.get(s.get("status"), "open"))
               for s in steps if not s["label"].lower().startswith(("goto", "focus", "keep going"))]
    return {"kind": "between", "target": label.split(",")[0], "now": now, "next": None,
            "between": {"programme": label, "begins_in_s": begins, "steps": checklist}, "tonight": tonight}


MAP_S = 45 * 60           # a cloud map older than this is not the sky now


def cloud_map(now):
    """clouds.py's newest satellite picture with the radar's rain on it
    (rain.py), {"map", "map_label", "map_short"}, or {} when it is old."""
    path = WEB / "clouds.jpg"
    try:
        if now - path.stat().st_mtime > MAP_S:
            return {}
        with Image.open(path) as im:
            picture = im.convert("RGB")
    except OSError:
        return {}
    seen = None
    try:
        import clouds
        import rain
        picture, seen = rain.painted(picture, clouds.View(config.load()["site"], "close").box, now)
    except Exception:       # noqa: BLE001 - the cloud alone, then
        pass
    if not seen:
        return {"map": picture}
    when = time.strftime("%H:%M", time.localtime(seen))
    return {"map": picture, "map_short": "CLOUD, AND RAIN IN BLUE",
            "map_label": f"CLOUD FROM THE SATELLITE · RAIN IN BLUE, RADAR {when} · THE RING IS THE TELESCOPE"}


def studio_state(st):
    """The conversation, the telescope's camera and the view (watch's
    `Studio`), as the picture's state has them."""
    found = st.get("studio") or {}
    camera = found.get("camera")
    return dict(found, camera=None if camera is None else Image.fromarray(camera))


def observing_state(st, now):
    """The observing picture's state: the run's, the studio's, and PHD2's
    guiding where that is what guides."""
    from broadcast import streamlook
    state = dict(streamlook.from_status(st, now, session_of(st)), **studio_state(st))
    if state.get("guiding"):
        state["instruments"] = dict(state.get("instruments") or {}, guiding=state["guiding"])
    return state


def studio_card(state, st, directed):
    """The setup card's state, or the cloud card's, for studio.py's layouts."""
    card = state["cloud"]
    return dict(state, setup=not card["waiting"], cloud=card["waiting"], hopes=card["hopes"], last_age=None)


class Studio:
    """The stream's two other sources, the conversation and the telescope's
    camera, and which is large. Each is on a thread of its own and either can
    be missing: the stream goes on without it."""

    def __init__(self, say=print, talk=None, camera=None):
        from broadcast import conversation, guidefeed, scopecam
        owner = config.hardware().get("stream", {}).get("owner") or "Owner"
        self.talk = talk or conversation.Conversation(owner, say=say).start()
        s = scopecam.settings()
        self.camera = camera or (scopecam.ScopeView(s, say=say).start() if s else None)
        self.visitor = scopecam.Visitor().start() if s and camera is None else None
        self.telescope, self.sky, self.say = self.camera, None, say
        self.view, self.checks, self.checked_at, self.was_moving = None, None, 0.0, False
        self.guide = guidefeed.Guiding().start()
        self.chart, self.chart_at = {}, 0.0
        self.place, self.place_of, self.place_at = None, None, 0.0

    def look(self, directed, carded, on_air, outside, now, upcoming=None):
        """What there is now, for `frame`."""
        from broadcast import director
        parking = directed["activity"] == "parking"
        moving, person = parking or directed["activity"] == "slewing", False
        waiting = directed["programme"] == director.CLOUD
        from broadcast import scopecam
        sky = scopecam.waiting()
        if sky and self.sky is None:
            self.camera = self.sky = scopecam.SkyView(sky, say=self.say).start()
        elif not sky and self.sky is not None:
            self.sky.stop()
            self.camera, self.sky = self.telescope, None
        if self.camera is not None:
            # The telescope's only while it moves, someone is at it, or the setup card is up: read all night it is
            # 4 Mbit/s of the Wi-Fi for a picture nobody is shown.
            person = self.visitor is not None and not sky and self.visitor.here(now)
            busy = moving or person
            self.camera.want(bool(sky) or (on_air and busy) or carded, now_please=busy and not self.was_moving)
            self.was_moving = busy
        if self.visitor is not None:
            self.visitor.wanted = on_air and not sky
        talk = self.talk.view(now)
        camera = self.camera.picture(now) if self.camera is not None else None
        if waiting and now - self.chart_at > 30:
            self.chart, self.chart_at = cloud_map(now), now
        chart = self.chart if waiting else {}
        setup = carded and not waiting
        if setup and now - self.checked_at > 30:
            self.read_checks(now)
        self.view = director.main_view({"talk": talk, "camera": camera is not None, "map": bool(chart),
                                        "moving": moving, "person": person, "setup": setup, "cloud": waiting}, self.view, now)
        if sky and camera is not None and self.view["view"] in ("map", "sky"):
            self.view = {"view": "camera", "since": now}
        self.find_place(directed.get("target") if moving or not carded else upcoming, now)
        return dict({"map": None}, **chart, talk=talk, camera=camera, view=self.view["view"],
                    camera_label="THE SKY TO THE WEST" if sky else None,
                    note="The telescope is bagged against the rain. This is the sky above it, live." if sky else None,
                    moving=moving, person=person, bagged=bool(sky),
                    parking=parking, checks=self.checks, place=None if parking else self.place,
                    guiding=self.guide.view(now))

    def find_place(self, name, now):
        """Where in the sky `name` is, over the skyline, read on its own thread."""
        import threading
        if name != self.place_of:
            self.place, self.place_of, self.place_at = None, name, 0.0
        if not name or now - self.place_at < 60:
            return
        self.place_at = now

        def read():
            from broadcast import skyplace
            found = skyplace.read(name)
            if name == self.place_of:
                self.place = found
        threading.Thread(target=read, daemon=True).start()

    def read_checks(self, now):
        """How ready the observatory is (readiness.py), read on its own thread."""
        import threading
        self.checked_at = now

        def read():
            try:
                import readiness
                self.checks = readiness.report()["checks"]
            except Exception:       # noqa: BLE001 - the picture goes on without them
                pass
        threading.Thread(target=read, daemon=True).start()

    def stop(self):
        self.talk.stop()
        self.guide.stop()
        for camera in (self.telescope, self.sky):
            if camera is not None:
                camera.stop()
        if self.visitor is not None:
            self.visitor.stop()


def worth_showing(found):
    """Whether there is something better than a card to show while setting up:
    the telescope in light, or a conversation."""
    return found.get("camera") is not None or bool((found.get("talk") or {}).get("recent"))


def kit_outside(now):
    """Whether the telescope is recorded outside tonight (kitwatch.py)."""
    return _kit_out_since(now) is not None


def _kit_out_since(now):
    """When the telescope was recorded going outside for tonight, or None."""
    try:
        import kitwatch
        import readiness
        kit = kitwatch.status()
        # From the first time out: taking the bag off is not the night beginning again.
        return float(kit.get("deployed") or kit["since"]) if readiness.check_outside(now, kit)["state"] == "ok" else None
    except Exception:       # noqa: BLE001 - not known: not outside
        return None


def frame(st, now=None, mode="imaging"):
    """The picture sent (docs/stream-look.md, drawn by streamlook.py): while
    imaging, the stack with one exposure and the side panel; between
    targets, the card with what comes next; at the night's end, its
    summary; while focusing or polar aligning ("focus", "polar"), their
    looks. What it shows is the director's answer (st["director"], worked
    out here when not given)."""
    from broadcast import director
    from broadcast import ekosfeed
    from broadcast import streamlook
    now = now or time.time()
    if "director" not in st:
        st = dict(st, director=director.direct(director.gather(st, now), director.last()))
    stack, single = pictures(st)
    if not st["director"]["run_current"] and st["director"]["image"] != "stack":
        stack = None                    # an earlier run's stack, of what the telescope has left
    if mode in ("focus", "polar"):
        from broadcast import streamstory
        found = (streamlook.focus_stream_state if mode == "focus" else streamlook.polar_stream_state)(now)
        if found is not None:
            state = {"kind": mode, "target": "", "now": now, mode: found, "talk": (st.get("studio") or {}).get("talk"),
                     "headline": streamlook.headline_of(st["director"], now)}
            state["story"] = streamstory.plan(state, st, now)
            return streamlook.compose(state).image
        mode = "imaging"                # gone between looking and drawing: what was there before
    if mode == "cloud":
        # Setting up or waiting for a gap: no telescope picture, the setup's
        # steps and what tonight hopes for instead.
        state = {"kind": "cloud", "target": "", "now": now,
                 "cloud": dict(cloud_lines(st.get("night_brief"), st.get("schedule")),
                               waiting=st["director"].get("programme") == director.CLOUD,
                               steps=setup_steps(now, st["director"].get("run_current")))}
        state = dict(state, **studio_state(st))
        if state.get("view") in ("conversation", "camera", "map"):
            state = studio_card(state, st, st["director"])
        canvas = streamlook.compose(dict(state, ekos=ekosfeed.now_said(now)))
        canvas.image.info["camera_box"], canvas.image.info["log_top"] = canvas.camera_box, canvas.log_top
        return canvas.image
    if mode == "open" and st.get("night_brief"):
        state = {"kind": "open", "target": "", "now": now, "open": {"lines": open_lines(st["night_brief"], st)}}
    elif mode == "between":
        state = between_state(st, now)
    else:
        state = observing_state(st, now)
    canvas = streamlook.compose(dict(state, ekos=ekosfeed.now_said(now)), stack, single)
    canvas.image.info["camera_box"], canvas.image.info["log_top"] = canvas.camera_box, canvas.log_top
    canvas.image.info["crawl"] = canvas.crawl          # run along the bottom by Composer, not drawn in
    return canvas.image


def encoder(device=None, size=(WIDTH, HEIGHT)):
    """ffmpeg's video encoding arguments: the laptop's video hardware where
    there is some that works, else the processors. The pictures come in
    INPUT_FPS a second and go out at FPS, each repeated."""
    rate = BITRATE[size]
    common = ["-b:v", rate, "-maxrate", rate, "-bufsize", f"{2 * int(rate[:-1])}k", "-g", str(FPS * 2)]
    scale = f"scale={size[0]}:{size[1]}," if size not in ((WIDTH, HEIGHT), VERTICAL) else ""
    if device is not None:
        return ["-vaapi_device", str(device), "-vf", f"fps={FPS},{scale}format=nv12,hwupload",
                "-c:v", "h264_vaapi", *common]
    return ["-vf", f"fps={FPS},{scale}format=yuv420p", "-c:v", "libx264", "-preset", "veryfast",
            "-tune", "stillimage", *common]


def command(target, device=None, size=(WIDTH, HEIGHT), audio_fd=None, record=False, picture=(WIDTH, HEIGHT)):
    """ffmpeg taking raw pictures on its input and sending them to `target`
    (an rtmp:// address, a file to try it, or a list of addresses),
    reporting its speed in PROGRESS. Several are fed from one encoding by
    the tee muxer, each with onfail=ignore so one failing leaves the rest.
    The sound is silence, or with `audio_fd` raw sound read from that
    descriptor (Tones: the focus run's tones and the narrator). With
    `record`, what is sent is also written to the clips' rolling buffer
    (clips.py)."""
    sound = (["-f", "s16le", "-ar", str(TONE_RATE), "-ac", "1", "-i", f"pipe:{audio_fd}"] if audio_fd is not None
             else ["-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=44100"])
    targets = [target] if isinstance(target, str) else list(target)
    if len(targets) > 1 or record:
        from broadcast import clips
        sent = [f"[f=flv:onfail=ignore]{t}" if t.startswith("rtmp") else f"[onfail=ignore]{t}" for t in targets]
        out = ["-map", "0:v", "-map", "1:a", "-flags", "+global_header", "-f", "tee",
               "|".join(sent + ([clips.output()] if record else []))]
    else:
        out = ["-f", "flv", targets[0]] if targets[0].startswith("rtmp") else [targets[0]]
    return ["ffmpeg", "-loglevel", "error", "-y", "-progress", str(PROGRESS), "-stats_period", "5",
            "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{picture[0]}x{picture[1]}", "-r", str(INPUT_FPS), "-i", "-",
            *sound, *encoder(device, size), "-c:a", "aac", "-b:a", "64k", "-ar", "44100", "-ac", "2",
            "-shortest", *out]


TONE_RATE = 22050         # the focus aid's own (focus.RATE)
TONE_CHUNK_S = 0.1        # sound handed to ffmpeg this much at a time, paced by the clock


class Tones:
    """The stream's sound while the telescope focuses: for each new reading
    a click and a tone, higher the sharper the stars (focus.pitch, as the
    focus aid's), or two clicks for a reading with no stars; silence
    between. Written to ffmpeg's second input on a thread of its own,
    paced by the clock, so the pictures never wait on it; it ends when
    ffmpeg does (a broken pipe) or on stop()."""

    def __init__(self, fd, clock=time.monotonic, sleep=time.sleep):
        import threading
        self.fd, self.clock, self.sleep = fd, clock, sleep
        self.queue, self.lock = np.zeros(0, dtype=np.int16), threading.Lock()
        self.seen, self.run_started = None, None
        self.stopped = threading.Event()
        self.thread = threading.Thread(target=self.run, daemon=True)

    def start(self):
        self.thread.start()
        return self

    def hear(self, found):
        """Queue the sound for the newest reading of a focus run's state
        (streamlook.focus_stream_state), if it is new."""
        import focus
        if not found or not found.get("running"):
            return
        count = found.get("count") or 0
        if found.get("started") != self.run_started:
            self.run_started, self.seen = found.get("started"), count     # a new run: from its next reading
            return
        if count <= (self.seen or 0):
            return
        self.seen = count
        hfr, usual = found.get("last_hfr"), found.get("usual_hfr")
        if not hfr:
            samples = focus.waveform("double")
        else:
            fraction = min(1.0, (usual or hfr) / hfr)        # 1 at the usual best or sharper
            samples = focus.waveform("tone", focus.pitch(fraction))
        with self.lock:
            self.queue = np.concatenate([self.queue, (0.4 * 32767 * samples).astype(np.int16)])

    def add(self, samples):
        """Queue any sound (the narrator's voice), -1..1 at TONE_RATE."""
        with self.lock:
            self.queue = np.concatenate([self.queue, (0.8 * 32767 * np.clip(samples, -1, 1)).astype(np.int16)])

    def chunk(self, n):
        """The next `n` samples: queued sound, then silence."""
        with self.lock:
            out, self.queue = self.queue[:n], self.queue[n:]
        return np.concatenate([out, np.zeros(n - len(out), dtype=np.int16)]).astype("<i2").tobytes()

    def run(self):
        n = int(TONE_RATE * TONE_CHUNK_S)
        tick = self.clock()
        try:
            while not self.stopped.is_set() and self.fd is not None:
                os.write(self.fd, self.chunk(n))
                tick += TONE_CHUNK_S
                self.sleep(max(0.0, tick - self.clock()))
        except (OSError, TypeError):      # ffmpeg has gone (or stop() closed it): so has the sound
            pass
        finally:
            self.close()

    def close(self):
        with self.lock:
            fd, self.fd = self.fd, None          # closed once only: the number may be reused after
        if fd is not None:
            try:
                os.close(fd)
            except OSError:
                pass

    def stop(self):
        self.stopped.set()
        if not self.thread.is_alive():
            self.close()


def reported(text, name):
    """ffmpeg's newest `name=` progress report as a number, or None."""
    found = [line.split("=", 1)[1].strip().rstrip("x") for line in text.splitlines() if line.startswith(name + "=")]
    try:
        return float(found[-1]) if found else None
    except ValueError:
        return None


def speed(text):
    """ffmpeg's newest speed= report (1.0 keeps up), or None."""
    return reported(text, "speed")


def falling_behind(reports, now, within=SLOW_S, drops=None, frames=None, breaks=()):
    """True when the stream is not getting out as fast as it is made: every
    speed report for `within` seconds under 0.95; ffmpeg dropping more than
    a second's frames in that time (`drops`: (time, drop_frames)); its frame
    count standing still that long (`frames`: (time, frame)), which is how a
    stalled connection shows; or the stream breaking off BREAKS times in
    BREAKS_S (`breaks`: their times). Encoder speed alone says little about
    the network, so it takes any of them."""
    if sum(1 for t in breaks if now - t <= BREAKS_S) >= BREAKS:
        return True
    if frames:
        old = [f for t, f in frames if now - t >= within]
        if old and frames[-1][1] <= old[-1]:
            return True
    if drops:
        old = [d for t, d in drops if now - t >= within]
        if old and drops[-1][1] - old[-1] > FPS:
            return True
    recent = [s for t, s in reports if now - t <= within]
    return len(recent) >= 3 and reports[0][0] <= now - within and all(s < 0.95 for s in recent)


def combined_rate(targets, vertical=False):
    """The upload all the streams need together at 1080p, in kbit/s: one
    1080p stream for each rtmp destination, and the 9:16 one when it is
    sent too."""
    rtmp = [t for t in ([targets] if isinstance(targets, str) else targets) if str(t).startswith("rtmp")]
    rate = int(BITRATE[(WIDTH, HEIGHT)][:-1]) * max(1, len(rtmp))
    return rate + (int(BITRATE[VERTICAL][:-1]) if vertical else 0)


def bandwidth_test(target, device=None, run=subprocess.run, seconds=TEST_S, vertical=False):
    """The size to start at: 1080p if a short test to Twitch kept up, else
    720p. Twitch takes a stream key with ?bandwidthtest=true without
    showing it to anyone. Other services have no such test: 1080p, and the
    stream watches itself. `target` may be a list: the test goes to the
    Twitch one among them, at the bitrate of every stream together
    (combined_rate), as all of them share the one upload: a test of one
    5 Mbit/s stream passing said nothing about two."""
    targets = [target] if isinstance(target, str) else list(target)
    twitch_target = next((t for t in targets if "live.twitch.tv" in t), None)
    if twitch_target is None:
        return (WIDTH, HEIGHT)
    rate = combined_rate(targets, vertical)
    video = encoder(device)
    i = video.index("-b:v")
    video[i + 1:i + 2] = [f"{rate}k"]
    i = video.index("-maxrate")
    video[i + 1:i + 2] = [f"{rate}k"]
    i = video.index("-bufsize")
    video[i + 1:i + 2] = [f"{2 * rate}k"]
    progress = PROGRESS.with_name("stream-bandwidth.txt")
    try:
        run(["ffmpeg", "-loglevel", "error", "-y", "-progress", str(progress), "-re", "-f", "lavfi",
             "-i", f"testsrc2=size={WIDTH}x{HEIGHT}:rate={FPS}", "-f", "lavfi",
             "-i", "anullsrc=channel_layout=stereo:sample_rate=44100", "-t", str(seconds),
             *video, "-c:a", "aac", "-b:a", "64k", "-f", "flv", twitch_target + "?bandwidthtest=true"],
            capture_output=True, timeout=seconds + 60)
        text = progress.read_text()
    except (OSError, subprocess.SubprocessError):
        return FALLBACK
    found, lost = speed(text), reported(text, "drop_frames") or 0
    return (WIDTH, HEIGHT) if found is not None and found >= 0.95 and lost <= FPS else FALLBACK


def measure_transit(st, running, say=print):
    """Start `transits.py measure` on the run at low priority, in its own
    process, if the run is a transit and none is going; returns it."""
    from broadcast import streamlook
    if running is not None and running.poll() is None:
        return running
    p = streamlook.transit_for(st.get("name") or "")
    session = session_of(st)
    if not p or session is None:
        return None
    return subprocess.Popen(["nice", "-n", "19", sys.executable, str(Path(__file__).with_name("transits.py")),
                             "measure", str(session), "--planet", p["planet"]],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def open_youtube_first(st, now, say=print, wait=20):
    """Open a YouTube broadcast before the stream starts sending, so its
    auto-start fires when the stream begins (youtube.ensure_broadcast). At
    most `wait` seconds: the stream never waits longer on YouTube.
    2 November 2026: the fourth night the channel showed nothing."""
    import threading

    import youtube

    def run():
        try:
            youtube.ensure_broadcast(f"{st.get('name') or 'The telescope'} LIVE | TelescopeYoke",
                                     "Live from a 150 mm telescope in a back garden.", say=say, before_start=True)
        except Exception as problem:       # the stream starts all the same
            say(f"the YouTube broadcast could not be opened: {type(problem).__name__}")
    worker = threading.Thread(target=run, daemon=True)
    worker.start()
    worker.join(wait)


def announce(st, now, say=print, twitch_on=True, youtube_on=False):
    """Set the Twitch channel's title, category and tags for this run, and
    the YouTube broadcast's title, description, tags and thumbnail when
    signed in (youtube.py), on its own thread: the feed never waits on them."""
    import threading

    import config

    from broadcast import streamlook
    from broadcast import twitch

    def run():
        state = dict(streamlook.from_status(st, now, session_of(st)), setup=bool(st.get("setup_card")))
        title, tags = twitch.describe(state)
        if twitch_on:
            try:
                twitch.set_channel(title, tags, say=say)
            except Exception as error:           # the stream goes on whatever Twitch says
                say(f"The channel's info was left as it is: {error}")
        if youtube_on:
            import youtube
            state = dict(state, mission=state.get("mission") or {})
            planet = (state.get("transit") or {}).get("planet")
            science = (f"Timing the transit of the exoplanet {planet}: when it comes against the prediction "
                       "refines its orbit; timings like this go to the ExoClock project, which keeps them up "
                       "to date for ESA's Ariel mission.") if planet else None
            yt_title, description, yt_tags = youtube.listing(title, state, youtube.plan_lines(st.get("schedule")),
                                                             science)
            # The broadcast itself is YouTubeKeeper's: this only gives it its words,
            # once it is live (the stream takes a minute or two to reach YouTube).
            for _ in range(10):
                if youtube.set_broadcast(yt_title, description, yt_tags,
                                         thumbnail=config.DATA / "web" / "stack.jpg", say=say):
                    break
                time.sleep(30)
    threading.Thread(target=run, daemon=True).start()


YT_LOOK_S = 60            # how often YouTube is asked what it shows, while on air
YT_FIRST_S = 90           # the first look, once the stream has had time to reach YouTube
YT_RESTART_GAP_S = 240    # never start the stream again for YouTube more often than this
YT_RESTARTS_HOUR = 4      # nor more than this in an hour: then it is told, not tried
YT_TELL_S = 600           # on air this long and YouTube still not live: tell the person


class YouTubeKeeper:
    """While on air to YouTube, makes sure viewers can watch: every
    YT_LOOK_S, on its own thread, asks YouTube what stands in the way
    (youtube.diagnose) and does what that calls for by itself. A refused
    sign-in sends a code to the phone; no broadcast open, one waiting at
    "ready", or no stream arriving starts the stream again (`restart_due`,
    which the watch loop acts on), since YouTube only starts a broadcast as
    a stream begins. Whatever is still wrong after YT_TELL_S goes to the
    person's Telegram once, and so does YouTube coming back.

    Every failure of 21 October to 15 November 2026 in one place
    (docs/youtube-stream-problems.md): the channel blank while the laptop
    sent a healthy stream, found each time by the person."""

    def __init__(self, state=None, tell=None, say=print):
        import youtube
        self.state = state or youtube.state
        self.tell = tell or (lambda text: __import__("notify").send(text, say=say))
        self.say = say
        self.since, self.asked, self.busy = None, -1e9, False
        self.word, self.told, self.wanted, self.restarts = None, None, False, []
        self.opened = False           # a broadcast opened: its title is to be set again

    def started(self, now):
        self.since, self.asked, self.wanted = now, now - YT_LOOK_S + YT_FIRST_S, False

    def stopped(self):
        self.since, self.wanted = None, False

    def look(self, now):
        if self.since is None or self.busy or now - self.asked < YT_LOOK_S:
            return
        self.asked, self.busy = now, True
        import threading
        threading.Thread(target=self.ask, args=(now,), daemon=True).start()

    def restart_due(self, now):
        """True once when the stream should start again for YouTube."""
        if not self.wanted:
            return False
        self.restarts = [t for t in self.restarts if now - t < 3600]
        if (self.restarts and now - self.restarts[-1] < YT_RESTART_GAP_S) \
                or len(self.restarts) >= YT_RESTARTS_HOUR:
            return False
        self.wanted = False
        self.restarts.append(now)
        return True

    def ask(self, now):
        import youtube
        try:
            word, why = youtube.diagnose(self.state())
            if word == "signin" and youtube.sign_in_by_phone(say=self.say):     # waits for the phone
                word, why = youtube.diagnose(self.state())
            if word == "open" and youtube.ensure_broadcast("TelescopeYoke: live from the telescope",
                                                           "Live from a 150 mm telescope in a back garden.",
                                                           say=self.say):
                youtube._SENT["listing"] = None          # the new broadcast gets its own title
                self.opened, self.wanted = True, True
            elif word in ("restart", "no-ingest") and word == self.word:
                # Twice running, a minute apart: a broadcast takes up to a
                # minute to go live after a stream begins, never two.
                self.wanted = True
        except Exception as error:          # YouTube unreachable: ask again next time
            self.say(f"{time.strftime('%H:%M')} YouTube not asked: {type(error).__name__}")
            return
        finally:
            self.busy = False
        if word != self.word:
            self.say(f"{time.strftime('%H:%M')} YouTube: {why}")
        self.word = word
        if word == "live":
            if self.told:
                self.tell(f"{time.strftime('%H:%M')} YouTube is live again: youtube.com/@TelescopeYoke/live")
            self.told = None
        elif self.since is not None and now - self.since >= YT_TELL_S and self.told != word:
            self.told = word
            self.tell(f"{time.strftime('%H:%M')} YouTube shows nothing: {why}. "
                      + ("Only you can change that." if word == "preparing" else "Still trying by itself."))


def chat(say=print):
    """Answer the chat's commands (streamchat.py) on their own thread while
    streaming; False when the sign-in does not allow it (said once)."""
    import threading

    from broadcast import streamchat
    from broadcast import twitch
    tokens = twitch.chat_tokens()
    if tokens is None:
        say("The chat's commands are off: sign in again with ./ty stream twitch-login to allow them.")
        return False
    threading.Thread(target=streamchat.run, args=(status, tokens, say), daemon=True).start()
    return True


class Composer:
    """Draws the picture on its own thread every few seconds, so the loop
    feeding ffmpeg never waits on it: a 1080p picture takes most of a
    second to draw, and the feed must not stall for it (20 October 2026: at
    0.79x speed when it did). `view` is what to draw: (status, mode)."""

    def __init__(self, draw=None, every=3.0):
        import threading
        self.draw, self.every = draw or frame, every
        self.view, self.ready, self.lock = None, [], threading.Lock()
        self.base, self.strip, self.crawl, self.crawl_from = None, None, None, 0.0
        self.camera, self.camera_box = None, None      # scopecam.ScopeCam, and where its picture goes
        self.log_top = None                            # Ekos's log over its foot starts here
        self.stopped = threading.Event()
        self.thread = threading.Thread(target=self.run, daemon=True)
        self.thread.start()

    def run(self):
        last, said = None, None
        while not self.stopped.is_set():
            if self.view is not None:
                st, mode = self.view
                try:
                    new = self.draw(st, time.time(), mode)
                    # A new picture crossfades in over FADE pictures rather than jumping.
                    out = [Image.blend(last, new, (i + 1) / (FADE + 1)).tobytes() for i in range(FADE)] \
                        if last is not None and last.size == new.size else []
                    out.append(new.tobytes())
                    crawl = new.info.get("crawl")
                    box = new.info.get("camera_box")
                    with self.lock:
                        self.ready = out
                        self.base = np.asarray(new) if crawl or box else None
                        self.camera_box, self.log_top = box, new.info.get("log_top")
                        if crawl and crawl != self.crawl:
                            from broadcast import streamlook
                            self.strip, self.crawl, self.crawl_from = streamlook.crawl_strip(crawl), crawl, time.time()
                        elif not crawl:
                            self.strip, self.crawl = None, None
                    last = new
                except Exception as error:          # one bad picture never ends the stream
                    if str(error) != said:              # said once, not every 3 s
                        print(f"picture not drawn, the last one stays: {error}", flush=True)
                        said = str(error)
            self.stopped.wait(self.every)

    def next(self, current):
        """The next picture's bytes: the next of a fade, else the newest with
        the crawl moved along, else `current`."""
        from broadcast import streamlook
        with self.lock:
            if len(self.ready) > 1:
                return self.ready.pop(0)
            if self.strip is not None and self.base is not None:
                moved = streamlook.crawled(self.base, self.strip, time.time() - self.crawl_from)
                if moved is not None:
                    return moved.tobytes()
                self.strip = None                       # it has run out at the left
            if self.camera_box and self.base is not None and self.camera is not None:
                live = self.camera.picture()
                if live is not None:                    # the telescope moves between drawings
                    x, y, w, h = self.camera_box
                    moved = self.base.copy()
                    label = moved[y:y + 34, x:x + streamlook.CAMERA_LABEL].copy()
                    moved[y:y + h, x:x + w] = live if live.shape[:2] == (h, w) else np.asarray(
                        streamlook.fit(Image.fromarray(live), (w, h), streamlook.COLOURS["panel"]))
                    moved[y:y + 34, x:x + streamlook.CAMERA_LABEL] = label
                    if self.log_top:
                        moved[self.log_top:y + h, x:x + w] = self.base[self.log_top:y + h, x:x + w]
                    return moved.tobytes()
            return self.ready[0] if self.ready else current

    def stop(self):
        self.stopped.set()


def frame_vertical(st, now=None, mode="imaging"):
    """The 9:16 picture (streamlook.vertical): the camera's newest picture,
    or the stack while a run is imaging, with the mission's words."""
    from broadcast import director
    from broadcast import streamlook
    now = now or time.time()
    if "director" not in st:
        st = dict(st, director=director.direct(director.gather(st, now), director.last()))
    stack, single = pictures(st)
    d = st["director"]
    picture = stack if d["image"] == "stack" and d["run_current"] else single
    state = observing_state(st, now)
    if mode in ("focus", "polar"):
        state = dict(state, kind=mode)
    if mode == "cloud":
        state, picture = dict(state, kind="cloud", cloud=dict(
            cloud_lines(st.get("night_brief"), st.get("schedule")), waiting=d.get("programme") == director.CLOUD,
            steps=setup_steps(now, d.get("run_current")))), None
        if state.get("view") or state.get("talk"):
            state = studio_card(state, st, d)
    canvas = streamlook.vertical(state, picture)
    canvas.image.info["camera_box"] = canvas.camera_box
    return canvas.image


class VerticalFeed:
    """The phones' picture, sent alongside the main one to YouTube's
    vertical live with its own key (./ty stream key youtube-vertical): its
    own ffmpeg and its own Composer, so it never holds up the main feed,
    and it stops with it. Silent."""

    def __init__(self, address, device=None, run=subprocess.Popen, say=print):
        self.composer = Composer(draw=frame_vertical)
        self.process = run(command(address, device, VERTICAL, picture=VERTICAL), stdin=subprocess.PIPE,
                           stderr=subprocess.PIPE)
        # Its own errors, keys taken out, marked as the 9:16 feed's: thrown
        # away, a failure of the vertical feed could not be told apart.
        passed_on(self.process, [address.rsplit("/", 1)[-1]], lambda line: say(f"9:16 feed: {line}"))
        self.stopped, self.dead = False, None     # when its ffmpeg went, if it has
        import threading
        self.thread = threading.Thread(target=self.run, daemon=True)
        self.thread.start()

    def run(self):
        shown, tick = None, time.monotonic()
        while not self.stopped:
            shown = self.composer.next(shown)
            if shown is not None:
                try:
                    self.process.stdin.write(shown)
                except (BrokenPipeError, OSError, ValueError):
                    self.dead = time.time()    # gone: the main feed carries on, and watch starts it again
                    self.composer.stop()
                    return
            tick = max(tick + 1 / INPUT_FPS, time.monotonic() - 1)
            time.sleep(max(0.0, tick - time.monotonic()))

    def stop(self):
        self.stopped = True
        self.composer.stop()
        try:
            self.process.stdin.close()
            self.process.wait(timeout=30)
        except Exception:
            pass


def vertical_address():
    """YouTube's vertical live address, when it has a key of its own; else None."""
    found = key("youtube-vertical", alone=False)
    return INGEST["youtube-vertical"].format(key=found) if found else None


def passed_on(process, keys, say=print):
    """Pass ffmpeg's own messages on, on their own thread, with every key
    taken out: its errors name the address, key and all (a tee destination
    that fails is printed whole)."""
    import threading
    pipe = getattr(process, "stderr", None)
    if pipe is None:
        return

    def run():
        for line in iter(pipe.readline, b""):
            text = line.decode("utf-8", "replace").rstrip()
            if text:
                if lost_destination(text):
                    process.lost_at = getattr(process, "lost_at", None) or time.time()
                say(hidden(text, keys))
    threading.Thread(target=run, daemon=True).start()


def lost_destination(line):
    """Whether one of ffmpeg's lines says a tee destination has failed and the
    stream goes on without it ("Slave muxer #1 failed: ..., continuing with
    1/2 slaves"). With onfail=ignore the other service stays on air, but the
    lost one never rejoins by itself."""
    return "tee" in line.lower() and "slave" in line.lower() and "fail" in line.lower()


REJOIN_S = 60          # a destination lost this long is brought back by starting the stream again
REJOINS_PER_HOUR = 6   # at most: a service down for good must not keep breaking the other


def rejoin_due(process, now, rejoins):
    """Whether to start the stream again to bring a lost destination back."""
    lost = getattr(process, "lost_at", None)
    recent = [t for t in rejoins if now - t < 3600]
    return lost is not None and now - lost >= REJOIN_S and len(recent) < REJOINS_PER_HOUR


def watch(to=None,say=print, sleep=time.sleep, clock=time.time, run=subprocess.Popen, wait=True, tonight=False):
    """Stream while a run is imaging, until stopped (`tonight`: until the
    night is ended, then it ends itself: started on the owner's word). While streaming is off
    or there is no key it waits, looking again each minute, so switching it
    on is all it takes (`wait` False: say why and return)."""
    told, began = None, clock()
    while True:
        s = settings()
        found, left = ([("file", to, None)], []) if to else (destinations(s) if s["enabled"] else ([], []))
        if found:
            break
        why = ("Streaming is off ([stream] enabled in config.toml); nothing is sent." if not s["enabled"]
               else " ".join(w for _, w in left) + " Nothing is sent.")
        if why != told:
            say(why)
            told = why
        if not wait or (tonight and night_ended(began)):
            return
        sleep(60)
    for _, why in left:
        say(why)
    names = [name for name, _, _ in found]
    target = to or [address for _, address, _ in found]
    stream_keys = [k for _, _, k in found]
    twitch_on = to is None and "twitch" in names
    import youtube
    youtube_on = to is None and "youtube" in names and youtube.usable()
    device = working_device()
    say(f"Video encoding on {device or 'the processors (no working video hardware)'}")
    size = (WIDTH, HEIGHT)
    process, quiet_since, shown, retry_at = None, None, None, 0.0
    live = to is None and tonight and was_live(clock())      # on air, through a drop or a restart, until a stop by the rules
    reports, drops, frames, breaks, measuring, measured_at, announced = [], [], [], [], None, 0.0, None
    rejoins = []          # when the stream was started again to bring a lost destination back
    tested = False
    chatting = None
    # Always the full picture: ffmpeg is told its input is WIDTH x HEIGHT and
    # scales to the size sent itself (encoder()). 4 November 2026: after the
    # bandwidth test chose 1280x720, pictures shrunk here were read as
    # 1920x1080 and the stream showed garbage.
    composer = Composer(draw=frame)
    studio = Studio(say=say)
    composer.camera = studio.camera
    from broadcast import cutlist, scopecam
    sources, outside = {}, False
    shown_log = cutlist.Log() if to is None else None      # what was on, for editing the recording
    tick = clock()
    hopes = Hopes()
    from broadcast import director
    import testmode
    testing = None
    segment, segment_state, directed, looked_at, tones, voice = None, None, None, -1e9, None, None
    phones = None             # the 9:16 feed, while on air with a vertical key
    on_youtube = YouTubeKeeper(say=say) if youtube_on else None
    reload, keys_looked_at, over = False, clock(), False
    try:
        while True:
            st, now = status(), clock()
            if to is None and now - keys_looked_at >= KEYS_LOOK_S:
                # A key or service changed in Settings takes effect without a
                # restart by hand: the watcher starts again on the new ones.
                keys_looked_at = now
                fresh = settings()
                again = [address for _, address, _ in destinations(fresh)[0]] if fresh["enabled"] else []
                if again != target:
                    say(f"{time.strftime('%H:%M')} the stream's services or keys have changed: starting again")
                    reload = True
                    break
            if tonight and night_ended(began):
                say(f"{time.strftime('%H:%M')} the night is ended: the stream with it")
                over = True
                break
            if now - looked_at >= LOOK_S:
                # Focusing or polar alignment going on: read from their files, not every picture.
                segment, segment_state, _ = broadcasting(now)
                # What is going on and what is shown, decided once (director.py)
                # and kept in cache/broadcast.json: on air whenever the camera
                # has a fresh picture, whatever takes it, and the night over
                # only when nothing is happening, whatever the schedule says.
                directed = director.update(st, now, segment)
                looked_at, outside = now, kit_outside(now)
                testing = testmode.active(now) if to is None else None
                if tones is not None and segment == "focus" and s["tones"]:
                    tones.hear(segment_state)
                if process is not None:
                    side_jobs(st, directed, now, voice if tones is not None else None, s["clips"] and to is None, say)
            surveying = directed["scene"] == "skyline"       # never streamed (director.py)
            # The setup card is something to watch: on air while it is due.
            carded = not surveying and setup_card_due(directed, segment, now, st,
                                                      bool((sources.get("talk") or {}).get("recent")))
            held = scopecam.waiting() is not None
            sources = studio.look(directed, carded, process is not None, outside, now, next_label(st))
            # Setting up is on air for the telescope and the talk, never for a
            # card alone (the owner, 17 December 2026).
            waiting = directed["programme"] == director.CLOUD
            active = directed["on_air"] or (carded and (waiting or worth_showing(sources)))
            between = not surveying and not imaging(st) and runner_alive() and due_soon(st, now)
            ending = surveying or (directed["scene"] == "end" and not carded and night_ending(st, between, active))
            action, quiet_since = decide(process is not None or live, st, quiet_since, now, between, ending, active)
            if action == "start" and not (outside and (carded or segment) and not waiting and worth_showing(sources)) \
                    and not held and not set_up(st, directed, needed_done(now)):
                action = "carry on"      # nothing observed yet, and nothing of the setup to show
            if testing:          # darks, flats and tests never go on air (testmode.py)
                action, quiet_since = ("stop" if process is not None or live else "carry on"), None
            whole_night = tonight and to is None and (outside or held) and live
            if whole_night:
                action = one_video(action, process is not None, bool(testing) or surveying)
            action = resumed(action, process is not None, live)
            # What the telescope sees, in the usual layout: no card ever takes
            # its place (no night-opens plan, no between-targets steps; 30
            # October 2026).
            # The one card: waiting for the cloud to clear, what tonight hopes
            # for in place of a starless picture (asked for, 4 November 2026).
            # Then the setup card's steps too (asked for the same night): the
            # card until tonight's setting up is done and a run is imaging,
            # and again whenever the star watch waits for cloud.
            composer.camera = studio.camera
            cloudy = carded
            mode = segment or ("cloud" if cloudy else "imaging")
            if shown_log is not None:
                shown_log.note(cutlist.facts(process is not None, mode, directed, sources,
                                             on_youtube.word if on_youtube is not None else None), now)
            composer.view = (dict(st, director=directed, studio=sources, night_brief=hopes(now) if cloudy else None), mode)
            if phones is not None and phones.dead and now - phones.dead >= 60 and process is not None:
                phones.stop()
                upright = vertical_address()
                phones = VerticalFeed(upright, device, say=say) if upright else None
                if phones is not None:
                    phones.composer.camera = studio.camera
                say(f"{time.strftime('%H:%M')} the 9:16 picture broke off: " + ("sending it again" if phones
                                                                                  else "no key now, so not"))
            if phones is not None:
                phones.composer.view, phones.composer.camera = composer.view, studio.camera
            if action == "start":
                if now < retry_at:
                    sleep(1)
                    continue
                if not tested and to is None:
                    size, tested = bandwidth_test(target, device, vertical=bool(vertical_address())), True
                    with composer.lock:
                        composer.ready = []
                doing = {"focus": "focusing", "polar": "polar aligning"}.get(segment) \
                    or (f"imaging {st.get('name')}" if imaging(st) else "at work")
                if youtube_on and to is None:
                    open_youtube_first(st, now, say)
                say(f"{time.strftime('%H:%M')} {doing}: streaming {size[0]}x{size[1]} to "
                    f"{to or ' and '.join(NAMES[n] for n in names)} "
                    f"({hidden(' '.join([target] if isinstance(target, str) else target), stream_keys)})")
                if carded:                             # not the card it had ready from before this was worth showing
                    shown = None
                    with composer.lock:
                        composer.ready, composer.base = [], None
                PROGRESS.parent.mkdir(parents=True, exist_ok=True)
                PROGRESS.write_text("")
                listen = os.pipe() if (s["tones"] or s["narration"]) and os.name == "posix" else None
                process, reports, drops, frames = run(
                    command(target, device, size, audio_fd=listen and listen[0], record=s["clips"] and to is None),
                    stdin=subprocess.PIPE,
                    stderr=subprocess.PIPE, **({"pass_fds": (listen[0],)} if listen else {})), [], [], []
                if listen:
                    os.close(listen[0])                 # ffmpeg has its own copy
                    tones = Tones(listen[1]).start()
                    if s["narration"]:
                        from broadcast import narrator
                        voice = narrator.Narrator(tones.add)
                live = True
                passed_on(process, stream_keys, say)
                if on_youtube is not None:
                    on_youtube.started(now)
                opening(st, directed, now)
                upright = vertical_address() if to is None else None
                if upright and phones is None:
                    phones = VerticalFeed(upright, device, say=say)
                    phones.composer.camera = studio.camera
                    say(f"{time.strftime('%H:%M')} and the 9:16 picture to YouTube's vertical live")
            elif action == "stop":
                say(f"{time.strftime('%H:%M')} " + (f"test mode ({testing})" if testing else
                                                     "the night is over" if ending else
                                                     f"nothing new for {STOP_S // 60} minutes") + ": stream stopped")
                tones = quiet(tones)
                if process is not None:
                    process.stdin.close()
                    process.wait(timeout=30)
                process, quiet_since, shown, live = None, None, None, bool(whole_night)
                if not whole_night:
                    PROGRESS.unlink(missing_ok=True)
                if phones is not None:
                    phones, _ = None, phones.stop()
                if on_youtube is not None:
                    on_youtube.stopped()
                if youtube_on and not whole_night:
                    # Opened with auto-stop off (a pause must not end it), so
                    # ended here, or the channel shows "live" with nothing coming.
                    import threading
                    threading.Thread(target=youtube.end_broadcasts, kwargs={"say": say}, daemon=True).start()
            if process is not None and twitch_on and chatting is None:
                chatting = chat(say)
            # The channel's title follows the mission (the target and its
            # programme), never focusing or polar alignment.
            # The plan's next step is part of it: a changed plan changes the title too.
            upcoming = next((x.get("label") for x in ((st.get("schedule") or {}).get("steps") or [])
                             if x.get("status") == "queued"), None)
            programme = (directed["target"], directed["programme"], upcoming, carded) \
                if (directed["target"] or carded) and not segment else None
            if process is not None and (twitch_on or youtube_on) and programme and programme != announced:
                announced = programme
                announce(dict(st, director=directed, setup_card=carded), now, say,
                         twitch_on=twitch_on, youtube_on=youtube_on)
            if process is not None:
                if on_youtube is not None:
                    on_youtube.look(now)
                    if on_youtube.opened:
                        on_youtube.opened, announced = False, None     # its title set again
                    if on_youtube.restart_due(now):
                        # YouTube starts a broadcast only as a stream begins: a
                        # few seconds' gap, on Twitch too (15 November 2026).
                        say(f"{time.strftime('%H:%M')} starting the stream again for YouTube")
                        ended(process, say)
                        process, retry_at, tones = None, now + 5, quiet(tones)
                        continue
                if imaging(st) and now - measured_at > MEASURE_S:
                    measuring, measured_at = measure_transit(st, measuring, say), now
                shown = composer.next(shown)
                if shown is None:
                    sleep(0.2)                         # the first picture is still being drawn
                    continue
                if rejoin_due(process, now, rejoins):
                    # 1 November 2026: YouTube and Twitch go through one tee; a lost
                    # one comes back only with a fresh start, a few seconds for both.
                    say(f"{time.strftime('%H:%M')} a destination dropped off the stream: starting it again to "
                        "bring it back")
                    rejoins.append(now)
                    ended(process, say)
                    process, retry_at, tones = None, now + 5, quiet(tones)
                    continue
                try:
                    process.stdin.write(shown)
                except (BrokenPipeError, OSError):
                    # Never a tight loop: wait, and the next try is a fresh start.
                    say(f"{time.strftime('%H:%M')} the stream broke off; trying again in 30 s")
                    ended(process, say)
                    process, retry_at, tones = None, now + 30, quiet(tones)
                    breaks = [t for t in breaks if now - t <= BREAKS_S] + [now]
                    if size == (WIDTH, HEIGHT) and falling_behind([], now, breaks=breaks):
                        size = FALLBACK
                        say(f"{time.strftime('%H:%M')} it broke off {len(breaks)} times in "
                            f"{BREAKS_S // 60} minutes: going down to {size[0]}x{size[1]}")
                        with composer.lock:
                            composer.ready = []
                    continue
                try:
                    progress = PROGRESS.read_text()
                except OSError:
                    progress = ""
                found, lost, sent = speed(progress), reported(progress, "drop_frames"), reported(progress, "frame")
                if found is not None and (not reports or now - reports[-1][0] >= 5):
                    reports = (reports + [(now, found)])[-30:]
                    if lost is not None:
                        drops = (drops + [(now, lost)])[-30:]
                    if sent is not None:
                        frames = (frames + [(now, sent)])[-30:]
                if size == (WIDTH, HEIGHT) and falling_behind(reports, now, drops=drops, frames=frames):
                    size = FALLBACK
                    say(f"{time.strftime('%H:%M')} the stream is falling behind (speed {reports[-1][1]:.2f}): "
                        f"going down to {size[0]}x{size[1]}")
                    process.stdin.close()
                    tones = quiet(tones)
                    process.wait(timeout=30)
                    process, shown = None, None
                    with composer.lock:
                        composer.ready = []            # pictures of the old size would not fit
                    continue
                # Paced by the clock, not by how long the writing took.
                tick = max(tick + 1 / INPUT_FPS, clock() - 1)
                sleep(max(0.0, tick - clock()))
            else:
                sleep(10)
    except KeyboardInterrupt:
        pass
    finally:
        if shown_log is not None:
            shown_log.close(clock())
        composer.stop()
        studio.stop()
        quiet(tones)
        if phones is not None:
            phones.stop()
        if process is not None:
            process.stdin.close()
            process.wait(timeout=30)
        if over:
            PROGRESS.unlink(missing_ok=True)
            if youtube_on:              # or it stays "live" with nothing coming, and the next night goes into it
                youtube.end_broadcasts(say=say)
    if reload:
        return watch(to, say, sleep, clock, run, wait, tonight)


KEYS_LOOK_S = 60      # how often a streaming watcher looks for changed services or keys


def ended(process, say=print, wait=10):
    """An ffmpeg that has broken off, finished with: its pipe closed, killed
    if it is still there, waited for so it leaves no zombie behind, and how it
    ended said. Never raises: the stream goes on to its next start."""
    for step in (lambda: process.stdin.close(), lambda: process.kill()):
        try:
            step()
        except (OSError, ValueError, AttributeError):
            pass
    try:
        code = process.wait(timeout=wait)
    except Exception:
        code = None
    say(f"{time.strftime('%H:%M')} ffmpeg ended ({'still running' if code is None else f'exit {code}'})")
    return code


def next_label(st):
    """The target of the plan's next observing step ("IC 405, Ha": IC 405)."""
    return next((x["label"].split(",")[0] for x in ((st.get("schedule") or {}).get("steps") or [])
                 if x.get("status") in ("running", "queued") and x.get("label")
                 and not x["label"].lower().startswith(("goto", "focus", "keep going"))), None)


def opening(st, directed, now):
    """As the stream goes on air: TELESCOPEYOKE LIVE and tonight's mission,
    a line across the top for a few seconds, then straight on with the
    picture (director.opening). Never a card in place of the picture."""
    try:
        from broadcast import director
        from broadcast import streamlook
        m = streamlook.from_status(dict(st, director=directed), now).get("mission")
        director.opening("TELESCOPEYOKE LIVE" + (f" · TONIGHT: {m['title']}" if m else ""), now)
        director.event("TELESCOPEYOKE LIVE", now)
    except Exception:
        pass


_CUTTING = {"thread": None}


def side_jobs(st, directed, now, voice, clipping, say=print):
    """Every LOOK_S while on air: the narrator's turn and cutting the clips
    that are due, neither ever holding up a picture."""
    import threading
    if voice is not None:
        try:
            from broadcast import streamlook
            voice.tick(streamlook.from_status(dict(st, director=directed), now).get("mission"), now)
        except Exception:
            pass
    if clipping and not (_CUTTING["thread"] and _CUTTING["thread"].is_alive()):
        from broadcast import clips

        def cut():
            try:
                clips.cut_due(say=say)
            except Exception as error:
                say(f"clips: {error}")
        _CUTTING["thread"] = threading.Thread(target=cut, daemon=True)
        _CUTTING["thread"].start()


def quiet(tones):
    """Stop the tones' thread, if there is one; None, for what it was."""
    if tones is not None:
        tones.stop()
    return None


def _encodes(device, seconds=30):
    """A second of encoding on `device` works. A card hung in the kernel
    (13 November 2026: the AMD card after the laptop slept) leaves ffmpeg
    unkillable, and subprocess.run's timeout then waits on it for ever: the
    stream never started. Here a test past its time is left behind, killed
    but not waited for, and the card counted as not working."""
    p = subprocess.Popen(
        ["ffmpeg", "-hide_banner", "-loglevel", "error", "-vaapi_device", str(device), "-f", "lavfi",
         "-i", "testsrc=size=320x240:rate=5", "-t", "1", "-vf", "format=nv12,hwupload", "-c:v", "h264_vaapi",
         "-f", "null", "-"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        return p.wait(timeout=seconds) == 0
    except subprocess.TimeoutExpired:
        p.kill()
        return False


def working_device(devices=None, test=None):
    """The first video device whose hardware encoder really works, tried
    with a second of encoding; None if none does. This laptop has two:
    renderD128 (Intel, no driver for its encoder) failed, renderD129 (the
    AMD Radeon) worked (20 October 2026)."""
    devices = devices if devices is not None else sorted(Path("/dev/dri").glob("renderD*"))
    test = test or _encodes
    for device in devices:
        try:
            if test(device):
                return device
        except (OSError, subprocess.SubprocessError):
            continue
    return None


def unit(root=None, python=None, data=None):
    """The systemd user service that keeps `watch` running."""
    root = Path(root or config.ROOT)
    python = python or sys.executable
    env = f"Environment=TY_DATA={data}\n" if data else ""
    return (f"[Unit]\nDescription=telescopeyoke: stream the telescope live while it images\n\n"
            f"[Service]\nWorkingDirectory={root}\n{env}ExecStart={python} {root / config.SRC.relative_to(config.ROOT) / 'jobs.py'} bg stream --wait --kind service "
            f"-- {python} -u {root / config.SRC.relative_to(config.ROOT) / 'stream.py'} watch\n"
            f"Restart=always\nRestartSec=30\nNice=10\n\n[Install]\nWantedBy=default.target\n")


def install(say=print, run=subprocess.run, home=None):
    place = Path(home or Path.home()) / ".config" / "systemd" / "user"
    place.mkdir(parents=True, exist_ok=True)
    (place / "ty-stream.service").write_text(unit(data=os.environ.get("TY_DATA")), encoding="utf-8")
    run(["systemctl", "--user", "daemon-reload"], check=True)
    run(["systemctl", "--user", "enable", "--now", "ty-stream.service"], check=True)
    say(f"Installed {place / 'ty-stream.service'}: it streams while a run is imaging, once [stream] enabled is on "
        f"and a key is in {KEY_FILE.parent}. Stop it: systemctl --user disable --now ty-stream.service")


def youtube_end(say=print, st=None, end=None):
    """End YouTube broadcasts left showing live after the stream stopped
    (./ty stream youtube-end); refused while a run is imaging, as that
    broadcast is the one on air."""
    import youtube
    st = status() if st is None else st
    if imaging(st):
        say(f"{st.get('name')} is imaging: its broadcast is on air, so nothing is ended.")
        return 1
    ended = (end or youtube.end_broadcasts)(say=say)
    if not ended:
        say("No YouTube broadcast was on air (or this laptop is not signed in to YouTube).")
    return 0


def waiting_screen(word, crop=None, say=print):
    """./ty stream waiting on [--crop L,T,R,B] | off: the sky by the security camera while the stream waits for it to
    clear (scopecam.SkyView). It starts and stops no stream: a running one takes it up within seconds."""
    from broadcast import scopecam
    if word == "off":
        scopecam.WAITING.unlink(missing_ok=True)
        say("the waiting screen is off")
        return 0
    try:
        left, top, right, bottom = (float(v) for v in (crop or "0,0,1,1").split(","))
        good = 0 <= left < right <= 1 and 0 <= top < bottom <= 1
    except ValueError:
        good = False
    if word != "on" or not good:
        raise SystemExit("./ty stream waiting on [--crop LEFT,TOP,RIGHT,BOTTOM] (shares of the picture), or off")
    import records
    records.write(scopecam.WAITING, {"crop": [left, top, right, bottom], "turn": 180, "since": time.time()})
    say("the waiting screen is on: the sky by the security camera, whenever the stream runs")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("action", nargs="?",
                    choices=["watch", "frame", "preview", "scenes", "director", "key", "twitch-login",
                             "youtube-login", "youtube-end", "conversation", "waiting", "cuts", "overwrite"])
    ap.add_argument("service", nargs="?", help="with key: whose key it is; with conversation: this, a session's ID, "
                    "hide, show or off; with waiting: on or off; with cuts: the evening's date; "
                    "with overwrite: the recording")
    ap.add_argument("words", nargs="?", help="with overwrite: the words to take out of the conversation")
    ap.add_argument("--with", dest="instead", default="", metavar="WORDS", help="with overwrite: put these there instead")
    ap.add_argument("--session", metavar="ID", help="with overwrite: the session shown, for a stream from before "
                    "the log kept its words (27 December 2026)")
    ap.add_argument("--crop", help="with waiting on: the part of the security camera's picture to show (all of it), "
                    "left,top,right,bottom as shares of the picture the right way up")
    ap.add_argument("--to", help="with watch: stream into this file instead, to try it")
    ap.add_argument("--tonight", action="store_true",
                    help="with watch: end at the night's end (schedule.py end); started only on the owner's word")
    ap.add_argument("--install", action="store_true", help="with watch: run it as a systemd user service")
    ap.add_argument("--director", action="store_true",
                    help="with frame: write the director's answer over the picture (kept here, never sent)")
    ap.add_argument("--client", help="with youtube-login: the OAuth client JSON from Google Cloud")
    ap.add_argument("--clear", action="store_true", help="with director: forget the target last aimed at")
    ap.add_argument("--without", action="append", default=[], metavar="WORDS",
                    help="with cuts: cut out whenever these words of the conversation were on the screen")
    ap.add_argument("--remove", action="append", default=[], metavar="FROM-TO",
                    help="with cuts: cut out between two times on the picture's clock, 22:31:10-22:33:00")
    ap.add_argument("--vertical", action="store_true",
                    help="with frame: the 9:16 picture for phones, as cache/stream-vertical.jpg")
    args = ap.parse_args(argv)
    if args.action == "watch" and args.install:
        return install()
    if args.action == "watch":
        return watch(args.to, tonight=args.tonight)
    if args.action == "twitch-login":
        from broadcast import twitch
        return 0 if twitch.login() else 1
    if args.action == "youtube-login":
        import youtube
        if not args.client:
            raise SystemExit("youtube-login needs --client FILE: the OAuth client's JSON from Google Cloud "
                             "(docs/streaming.md, \"YouTube's title and description\")")
        return 0 if youtube.login(args.client) else 1
    if args.action == "youtube-end":
        return youtube_end()
    if args.action == "conversation":
        from broadcast import conversation
        return conversation.main(args.service)
    if args.action == "cuts":
        from broadcast import cutlist
        return cutlist.main(args.service, without=args.without, remove=args.remove)
    if args.action == "overwrite":
        from broadcast import overwrite
        return overwrite.main(args.service, args.words, args.instead, args.session)
    if args.action == "waiting":
        return waiting_screen(args.service, args.crop)
    if args.service and (args.action != "key" or args.service not in NAMES):
        ap.error(f"a service is named only with key, and is one of {', '.join(sorted(NAMES))}")
    if args.action == "key":
        whose = f"{NAMES[args.service]} stream key" if args.service else "Stream key"
        text = getpass.getpass(f"{whose} (not shown): ") if sys.stdin.isatty() else sys.stdin.readline()
        print(f"Kept in {key_file(args.service)}." if keep_key(text, args.service)
              else "Nothing pasted: the key is unchanged.")
        return
    if args.action == "preview":
        from broadcast import streamlook
        streamlook.preview(config.DATA / "cache" / "stream-preview", WEB)
        return
    if args.action == "scenes":
        from broadcast import streamlook
        streamlook.scenes(config.DATA / "cache" / "stream-scenes")
        return
    if args.action == "director":
        from broadcast import director
        if args.clear:
            director.clear()
            print("No target now: the next GoTo, Moon video or imaging run names one.")
            return
        print(director.report(director.direct(director.gather(status()), director.last())))
        return
    if args.action == "frame":
        from broadcast import director
        from broadcast import streamlook
        PREVIEW.parent.mkdir(parents=True, exist_ok=True)
        st = status()
        st = dict(st, director=director.direct(director.gather(st), director.last()))
        if args.vertical:
            out = config.DATA / "cache" / "stream-vertical.jpg"
            out.parent.mkdir(parents=True, exist_ok=True)
            frame_vertical(st).save(out, quality=90)
            print(f"saved {out}")
            return
        picture = frame(st)
        if args.director:
            picture = streamlook.debug_overlay(picture, director.report(st["director"]))
        picture.save(PREVIEW, quality=90)
        print(f"saved {PREVIEW}")
        return
    s, st = settings(), status()
    names = services(s)
    print(f"Streaming is {'on' if s['enabled'] else 'off'}; to {' and '.join(names)}.")
    found, left = destinations(s)
    for name in names:
        if any(n == name for n, _, _ in found):
            print(f"  {name}: stream key in place ({key_path(name, alone=len(names) == 1)}).")
        else:
            print("  " + next(why for n, why in left if n == name))
    print(f"A run is {'imaging now: it would stream' if imaging(st) else 'not imaging: it would wait'}.")
    device = working_device()
    print(f"Video encoding: {device or 'the processors'}; "
          f"ffmpeg {'found' if shutil.which('ffmpeg') else 'NOT found'}.")


if __name__ == "__main__":
    sys.exit(main())
