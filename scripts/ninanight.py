"""A night through N.I.N.A.: a target put into a copy of the person's own saved
sequence, checked against TelescopeYoke's limits, then loaded, started,
stopped and parked by N.I.N.A. itself (docs/development/nina.md).

    ./ty ninanight plan M33 --pattern "C:/.../My night.json" --hours 2
    ./ty ninanight start M33 --pattern "C:/.../My night.json" --hours 2
    ./ty ninanight run M33 --hours 2        the same, and stays with it to its end (a step of the schedule)
    ./ty ninanight run --as-it-is           the person's own sequence, open in N.I.N.A., not changed at all
    ./ty ninanight follow                   stay with the one that is running
    ./ty ninanight stop
    ./ty ninanight park

Without --pattern it is the one set as [nina] pattern. Starting one needs
[mount] link = "nina": then ./ty mount, the emergency park, the night's end and
the watch over a telescope left tracking (nightorder.Hold) all reach the mount
through N.I.N.A. as well (Driver, below), and that watch is what stops a
sequence that runs late past a limit, or one with hours of its own.

N.I.N.A. holds the mount and the camera, and has none of our limits. So the
target is checked over all the time it may be imaged, and three quarters of
an hour more for the pattern's own start; the copy is given its hours as a
limit; and a pattern that would slew anywhere else, or wait for a time of its
own, is refused. The person's file is only read. Watching it is ./ty nina.
If N.I.N.A. is lost in the middle of a run (a crash, a restart of Windows) it is
opened again with what it had connected; closed by its person, it is left closed.
A camera that stops giving pictures is disconnected and connected again, once.
"""
import argparse
import contextlib
import hashlib
import http.client
import json
import os
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlencode

import config
import host
import interface
import mount
import nina
import notify
import phd2
import records

# The plugin's calls that act, and the only ones made: at 127.0.0.1 alone, as nina.ask.
ACTS = {
    "load": ("POST", "/sequence/load"),
    "start": ("GET", "/sequence/start?skipValidation=false"),     # N.I.N.A.'s own checks are never skipped
    "stop": ("GET", "/sequence/stop"),
    "stop slew": ("GET", "/equipment/mount/slew/stop"),
    "stop guiding": ("GET", "/equipment/guider/stop"),
    "park": ("GET", "/equipment/mount/park"),
    "unpark": ("GET", "/equipment/mount/unpark"),
    "track": ("GET", "/equipment/mount/tracking"),
    "slew": ("GET", "/equipment/mount/slew"),
    "warm": ("GET", "/equipment/camera/warm?minutes=-1"),         # over the minutes in the person's own profile
    "disconnect camera": ("GET", "/equipment/camera/disconnect"),
    **{f"connect {one}": ("GET", f"/equipment/{one}/connect") for one in nina.DEVICES},
}
TRACK, TRACK_OFF = 0, 4          # the plugin's own numbers for sidereal and stopped
KEPT = config.DATA / "cache" / "nina"
LOOK_EVERY = timedelta(minutes=5)
LONGEST_H = 12
LOOK_S, LOST_S, UNSEEN_S, PARKS_ITSELF_S, SAME_S, TRACK_S = 15, 45, 600, 60, 0.5, 8
GONE = 3               # pictures of the last nina.LATELY that never came: the camera is connected again, once a run, and after that its person is told
OPENS_S, CONNECTS_S = 120, 60
SHORTEST_H = 0.1         # less than this left of a run is not begun again
SAVES_S = 180          # a picture not yet saved after this long since the last one was, is not waited for
SLACK_H = 0.75           # the pattern's start (cooling, focusing) comes before its target's own time begins
SHORT_WAIT_S = 300
ASTRAY_DEG = 0.01
MOVING_THE_MOUNT = ("Guiding", "Calibrating", "LostLock")      # PHD2's own states
ABORT, SKIP_THE_SET = 1, 2       # N.I.N.A.'s InstructionErrorBehavior
UNPARK = {"$type": "NINA.Sequencer.SequenceItem.Telescope.UnparkScope, NINA.Sequencer", "Name": "Unpark Scope"}
LAST = [{"$type": "NINA.Sequencer.SequenceItem.Guider.StopGuiding, NINA.Sequencer", "Name": "Stop Guiding"},
        {"$type": "NINA.Sequencer.SequenceItem.Telescope.ParkScope, NINA.Sequencer", "Name": "Park Scope"}]


def act(what, body=None, port=nina.PORT, timeout=20, **values):
    """Ask N.I.N.A. to do one of ACTS. What it answered, or a Refusal with its reason."""
    how, path = ACTS[what]
    path += "?" + urlencode(values) if values else ""
    line = http.client.HTTPConnection("127.0.0.1", port, timeout=timeout)
    try:
        line.request(how, "/v2/api" + path, body=body, headers={"Content-Type": "application/json"} if body else {})
        said = json.loads(line.getresponse().read())
    except (OSError, http.client.HTTPException, ValueError) as odd:
        raise interface.Refusal("INVALID_REQUEST", f"N.I.N.A. did not answer '{what}' ({type(odd).__name__}): look at its screen, "
                                                   "where it may be asking something.") from None
    finally:
        line.close()
    if not isinstance(said, dict) or not said.get("Success"):
        why = (said or {}).get("Error") or "no reason given"
        if what == "load" and "already running" in why:
            why += ". If nothing is being taken, a question from an earlier start is open on N.I.N.A.'s screen: answer Cancel there, then start again"
        raise interface.Refusal("INVALID_REQUEST", f"N.I.N.A. refused '{what}': {why}")
    return said.get("Response")


def own():
    """Whether N.I.N.A. is what holds this telescope: every stop, park and night then goes through it."""
    return not config.DEMO and config.hardware().get("mount", {}).get("link") == "nina"


# As N.I.N.A. 3.2 shows it (1 January 2027). TelescopeYoke cannot do it: the plugin has no call for the mount's place.
SITE_IN_NINA = ("in N.I.N.A., put your latitude and longitude under Options > General > Astrometry, then under Equipment > Mount disconnect and "
                "connect again, and answer its question with 'From N.I.N.A. to Mount'")


class Driver:
    """The mount N.I.N.A. has, answering as an Alpaca telescope does, so that alpaca.AlpacaHandset and all of mount.py above it (the
    limits, the lock, the hold on the mount) work it with nothing of their own. Home is N.I.N.A.'s park."""
    SAID = {"rightascension": "RightAscension", "declination": "Declination", "atpark": "AtPark", "slewing": "Slewing",
            "sitelatitude": "SiteLatitude", "sitelongitude": "SiteLongitude", "name": "Name", "canpark": "CanPark",
            "canslewasync": "CanSlew", "cansettracking": "CanSetTrackingEnabled", "tracking": "TrackingEnabled"}
    SITE_BY = SITE_IN_NINA
    FIXED = {"canslew": False, "canfindhome": False, "canunpark": True, "athome": False, "canmoveaxis": False, "axisrates": []}

    def __init__(self, port=nina.PORT):
        self.port, self.said, self.asked = port, None, 0

    def info(self):
        if self.said and time.monotonic() - self.asked < SAME_S:       # a dozen questions of one status are one look
            return self.said
        try:
            said = nina.ask("mount", self.port)
        except OSError:
            raise interface.Refusal("MOUNT_NOT_CONNECTED", "N.I.N.A. does not answer, and [mount] link is \"nina\": open N.I.N.A., with its Advanced "
                                                           "API plugin on.") from None
        if not (said or {}).get("Connected"):
            raise interface.Refusal("MOUNT_NOT_CONNECTED", "No mount is connected in N.I.N.A.: connect it there first.")
        self.said, self.asked = said, time.monotonic()
        return said

    def fresh(self):
        self.said = None
        return self.info()

    def moving(self):
        """In the driver's own words. N.I.N.A. reads the mount's place only every two seconds or so, and a place that old, set against the
        sky's turning, made a mount that stood still look as if it slewed (1 January 2027)."""
        now = self.fresh()
        return "slewing" if now.get("Slewing") else "tracking" if now.get("TrackingEnabled") else "stopped"

    def get(self, what, **_):
        import alpaca
        if what in self.FIXED:
            return self.FIXED[what]
        said = self.info()
        if what == "connected":
            return True
        if what == "alignmentmode":
            return 2 if said.get("AlignmentMode") == "GermanPolar" else -1
        if what == "equatorialsystem":
            return {"JNOW": 1, "J2000": 2}.get(said.get("EquatorialSystem"), 0)
        if what == "sideofpier":
            return {"pierEast": 0, "pierWest": 1}.get(said.get("SideOfPier"), -1)
        if what not in self.SAID or said.get(self.SAID[what]) in (None, "NaN"):
            raise alpaca.DriverError(0x400, f"N.I.N.A. does not say {what}")
        return said[self.SAID[what]]

    def put(self, what, timeout=None, **values):
        try:
            self._put(what, **values)
        finally:
            self.said = None

    def _put(self, what, **values):
        import alpaca
        if what == "connected":
            self.info()
        elif what == "abortslew":
            stop(self.port)             # the sequence first, which would only move it again
        elif what == "park":
            with contextlib.suppress(interface.Refusal):        # a mount left tracking is worse than a sequence that would not stop
                stop(self.port)
            act("park", port=self.port)
        elif what == "unpark":
            act("unpark", port=self.port)
            waited(lambda: not self.fresh().get("AtPark"), 20)
        elif what == "tracking":
            wanted = bool(values["Tracking"])
            said = None
            try:
                act("track", port=self.port, mode=TRACK if wanted else TRACK_OFF)
            except interface.Refusal as odd:
                said = odd              # it says "no success" of a mount that does stop, two seconds later (1 January 2027): the mount is asked
            if not waited(lambda: self.fresh().get("TrackingEnabled") is wanted, TRACK_S, SAME_S):
                raise said or interface.Refusal("HANDSET_NOT_ANSWERING", f"N.I.N.A. was told to turn tracking {'on' if wanted else 'off'}, and the mount "
                                                                         "does not say it is. Look at it.")
        elif what == "slewtocoordinatesasync":
            if running(self.port):
                raise interface.Refusal("MOUNT_IN_USE", "N.I.N.A. is running a sequence, which has the mount: let it finish, or ./ty mount stop.")
            ra, dec = values["RightAscension"] * 15, values["Declination"]
            if self.get("equatorialsystem") == 1:
                ra, dec = alpaca._precess(ra, dec, to_j2000=True)       # the plugin takes J2000 whatever the driver works in
            act("slew", port=self.port, ra=f"{ra % 360:.6f}", dec=f"{dec:.6f}")
            waited(lambda: self.fresh().get("Slewing"), 3, SAME_S)                 # it answers before the mount has begun
        else:
            raise alpaca.DriverError(0x400, f"N.I.N.A. is not asked to change {what}")


def centre(target, port=nina.PORT, timeout=300):
    """The target put in the middle by N.I.N.A.'s own plate solving, as it is set up there."""
    return act("slew", port=port, timeout=timeout, ra=f"{target['ra'] % 360:.6f}", dec=f"{target['dec']:.6f}", center="true", waitForResult="true")


def warm(port=nina.PORT):
    """Whether the camera N.I.N.A. has was told to warm up: only one whose cooler is on."""
    camera = nina.ask("camera", port) or {}
    if not camera.get("Connected") or not camera.get("CoolerOn"):
        return False
    act("warm", port=port)
    return True


# ------------------------------------------------------------ N.I.N.A. lost, and its camera

class Closed(interface.Refusal):
    """N.I.N.A. is no longer running, in the middle of a run, and its person did not close it."""


def remember(port=nina.PORT):
    """What N.I.N.A. has connected and the profile it is in, kept as a run begins: what open_again() puts back."""
    import jobs
    had = {}
    for one in nina.DEVICES:
        with contextlib.suppress(OSError, interface.Refusal):       # an older plugin may not know them all
            had.update({one: d["Id"] for d in nina.ask(f"{one} choices", port) or [] if d.get("Connected") and d.get("Id")})
    profile = next((p.get("Id") for p in nina.ask("profiles", port) or [] if p.get("IsActive")), None)
    records.write(KEPT / "connected.json", {"at": time.time(), "boot": jobs.boot_id(), "profile": profile, "devices": had})


def is_open():
    return any(words and words[0].replace("\\", "/").rpartition("/")[2].lower() in ("nina", "nina.exe") for _, words in host.processes())


def closed_by_its_person(folder=None):
    """Whether N.I.N.A. was closed as a person closes it: it then lets go of everything, the safety monitor last, and its log ends so (3.2, seen
    2 January 2027). One that crashed or was killed ends anywhere. A restart of Windows is told apart by lost_to_a_restart()."""
    logs = sorted(Path(folder or Path(os.environ.get("LOCALAPPDATA", "")) / "NINA/Logs").glob("*.log"), key=lambda f: f.stat().st_mtime)
    return bool(logs) and any("SafetyMonitorVM.cs|Disconnect|" in line for line in logs[-1].read_text(encoding="utf-8", errors="replace").strip().splitlines()[-5:])


def lost_to_a_restart():
    """Whether this computer has started again since the run began. Windows' start is worked out to the minute, which may round either way."""
    import jobs
    then, now = (records.read(KEPT / "connected.json") or {}).get("boot"), jobs.boot_id()
    try:
        return abs(int(then.removeprefix("boot-")) - int(now.removeprefix("boot-"))) > 2
    except (AttributeError, ValueError):
        return bool(then and now) and then != now


def answers(port):
    try:
        return bool(nina.ask("version", port))
    except (OSError, interface.Refusal):
        return False


def connected(one, port):
    try:
        return bool((nina.ask(one, port) or {}).get("Connected"))
    except (OSError, interface.Refusal):
        return False


def listed_as(one, which, port):
    """Whether this device is connected in N.I.N.A., or None where it is not in its list (yet)."""
    try:
        return next((bool(d.get("Connected")) for d in nina.ask(f"{one} choices", port) or [] if d.get("Id") == which), None)
    except (OSError, interface.Refusal):
        return None


def open_again(port=nina.PORT):
    """N.I.N.A. opened in the profile the run had, with the same equipment connected. None, or why not. It moves nothing by itself."""
    had = records.read(KEPT / "connected.json") or {}
    if not had.get("devices", {}).get("mount"):
        return "what it had connected was not kept"
    if not answers(port):
        if is_open():
            return "N.I.N.A. is open and does not answer: it may be asking something on its screen"
        if closed_by_its_person() and not lost_to_a_restart():
            return "it was closed by somebody, so it is left closed"
        programs = sorted(Path(os.environ.get("ProgramFiles", r"C:\Program Files")).glob("N.I.N.A*/NINA.exe"))
        if not programs:
            return "N.I.N.A. was not found on this computer"
        host.left_running([str(programs[-1]), *(["--profileid", had["profile"]] if had.get("profile") else [])])
        if not waited(lambda: answers(port), OPENS_S, 2.0):
            return f"it was opened and has not answered in {OPENS_S} s: look at its screen"
    missing = []
    for one in (d for d in nina.DEVICES if d in had["devices"]):
        # It answers before it has looked for its devices, and a connect asked then is an "unknown error" (2 January 2027).
        if not waited(lambda: listed_as(one, had["devices"][one], port) is not None, CONNECTS_S, 2.0):
            missing.append(f"{one} (N.I.N.A. does not list it)")
            continue
        if listed_as(one, had["devices"][one], port):
            continue                    # asked again, it would let go of it first
        try:
            act(f"connect {one}", port=port, timeout=CONNECTS_S, to=had["devices"][one])
        except interface.Refusal as odd:
            missing.append(f"{one} ({odd})")
    if not (connected("mount", port) and connected("camera", port)):
        return "N.I.N.A. is open again and not all of its equipment would connect: " + ("; ".join(missing) or "the mount or the camera")
    return None


def camera_again(port, sleep=time.sleep):
    """The camera disconnected and connected again under a sequence, which goes on from where it was. None, or why not. Never one that is
    being cooled: letting go of it stops its cooler at once, which is its person's to choose."""
    here = nina.ask("camera", port) or {}
    if here.get("CoolerOn"):
        return "it is being cooled, and disconnecting it would stop its cooler at once"
    which = next((d.get("Id") for d in nina.ask("camera choices", port) or [] if d.get("Connected")), None)
    if not which:
        return "N.I.N.A. does not say which camera it has"
    asked = time.time()
    act("stop", port=port)
    if not waited(lambda: not running(port), 30):
        return "its sequence would not stop for it"
    act("disconnect camera", port=port, timeout=CONNECTS_S)
    sleep(5)
    act("connect camera", port=port, timeout=CONNECTS_S, to=which)
    if not waited(lambda: connected("camera", port), 20):
        return "it did not connect again"
    if (records.read(KEPT / "stopped.json") or {}).get("at", 0) >= asked:
        return "the run was stopped meanwhile"
    begin(port)
    return None


# ------------------------------------------------------------ the copy

def kind(node):
    return str(node.get("$type", "")).split(",")[0].rsplit(".", 1)[-1]


def inside(node):
    """Every object in a sequence file, the node itself first."""
    if isinstance(node, dict):
        yield node
        for value in node.values():
            yield from inside(value)
    elif isinstance(node, list):
        for value in node:
            yield from inside(value)


def degrees_minutes(value):
    """(whole, minutes, seconds) of a positive number of degrees or hours."""
    seconds = round(value * 3600, 2)
    return int(seconds // 3600), int(seconds % 3600 // 60), round(seconds % 60, 2)


def aim(coordinates, target):
    """N.I.N.A.'s own boxes for a place (J2000), filled in. It reads them in the file's order and needs NegativeDec before the degrees:
    after them, the minutes were added the wrong way and M42 was 0.8° out (seen 31 December 2026)."""
    for box_name in ("RAHours", "RAMinutes", "RASeconds", "NegativeDec", "DecDegrees", "DecMinutes", "DecSeconds"):
        coordinates.pop(box_name, None)
    h, m, s = degrees_minutes(target["ra"] % 360 / 15)
    d, dm, ds = degrees_minutes(abs(target["dec"]))
    south = target["dec"] < 0
    coordinates.update(RAHours=h, RAMinutes=m, RASeconds=s, NegativeDec=south,
                       DecDegrees=-d if south else d, DecMinutes=dm, DecSeconds=ds)


def of(what, values):
    return {"$type": f"System.Collections.ObjectModel.ObservableCollection`1[[NINA.Sequencer.{what}, NINA.Sequencer]], System.ObjectModel",
            "$values": values}


def box(which, name, items):
    return {"$type": f"NINA.Sequencer.Container.{which}, NINA.Sequencer",
            "Strategy": {"$type": "NINA.Sequencer.Container.ExecutionStrategy.SequentialStrategy, NINA.Sequencer"},
            "Name": name, "IsExpanded": True, "Conditions": of("Conditions.ISequenceCondition", []),
            "Items": of("SequenceItem.ISequenceItem", items), "Triggers": of("Trigger.ISequenceTrigger", [])}


def made(pattern, target, hours):
    """The person's sequence with this target in it and `hours` as its most. The pattern is a whole saved sequence, or one
    target's template, which is put in an empty sequence. Refused where it would point anywhere else."""
    whole = json.loads(json.dumps(pattern))
    fields = [n for n in inside(whole) if kind(n) == "DeepSkyObjectContainer"]
    if len(fields) != 1:
        raise interface.Refusal("INVALID_REQUEST", f"The pattern has {len(fields)} targets in it; it must have one, which is replaced.")
    field = fields[0]
    own = field.get("Target") or {}
    if not isinstance(own.get("InputCoordinates"), dict):
        raise interface.Refusal("INVALID_REQUEST", "The pattern's target has no coordinates to replace: save it again in N.I.N.A. 3.")
    aim(own["InputCoordinates"], target)
    own["TargetName"] = field["Name"] = target["id"]
    within, points = {id(n) for n in inside(field)}, False
    for step in inside(whole):
        if step is own or not isinstance(step.get("Coordinates"), dict):
            continue
        if id(step) not in within or not step.get("Inherited"):
            raise interface.Refusal("INVALID_REQUEST", f"The pattern's '{step.get('Name') or kind(step)}' points somewhere of its own, which is not "
                                                       "checked: take it out, or let it use the target's place.")
        aim(step["Coordinates"], target)
        points = True
        # N.I.N.A. goes on to the exposures after a slew that failed, wherever the tube is left. Its "skip to the end instructions"
        # says so in its log and goes on all the same; "skip this set" and "abort" do stop them (3.2, tried 31 December 2026).
        # Skipping the target's own set leaves the end steps to run, so the slew has to be in that set and not in one inside it.
        if not any(step is one for one in field["Items"]["$values"]):
            raise interface.Refusal("INVALID_REQUEST", f"The pattern's '{step.get('Name') or kind(step)}' is in a set inside the target's: if it "
                                                       "failed, N.I.N.A. would image anyway. Move it out, directly under the target.")
        if step.get("ErrorBehavior") != ABORT:
            step["ErrorBehavior"] = SKIP_THE_SET
    for step in inside(whole):      # a wait for dusk or an altitude puts the target at an hour nobody checked
        if kind(step).startswith("Wait") and not (kind(step) == "WaitForTimeSpan" and (step.get("Time") or 0) <= SHORT_WAIT_S):
            raise interface.Refusal("INVALID_REQUEST", f"The pattern's '{step.get('Name') or kind(step)}' waits, so when the target is imaged is not "
                                                       "known: take it out, and start the night when it is time.")
    if not points:
        raise interface.Refusal("INVALID_REQUEST", "The pattern never points at its target: put a slew or a centring first under it.")
    minutes = max(1, round(hours * 60))
    held = field.setdefault("Conditions", of("Conditions.ISequenceCondition", []))
    # Once through, and no longer than was checked: a container goes round again for as long as all its conditions hold.
    if not any(kind(c) == "LoopCondition" for c in held["$values"]):
        held["$values"].append({"$type": "NINA.Sequencer.Conditions.LoopCondition, NINA.Sequencer", "CompletedIterations": 0, "Iterations": 1})
    held["$values"].append({"$type": "NINA.Sequencer.Conditions.TimeSpanCondition, NINA.Sequencer",
                            "Hours": minutes // 60, "Minutes": minutes % 60, "Seconds": 0})
    if kind(whole) == "SequenceRootContainer":
        # Past the time that was checked nothing holds a mount left tracking.
        if not any(kind(n) in ("ParkScope", "FindHome") for n in inside(whole["Items"]["$values"][-1])):
            raise interface.Refusal("INVALID_REQUEST", "The pattern does not park at its end: add 'Park Scope' to its end steps in N.I.N.A.")
        return whole
    # Stopping a guider nobody has makes N.I.N.A. ask on its screen whether to start at all (1 January 2027).
    last = [dict(step) for step in LAST if guides(whole) or kind(step) != "StopGuiding"]
    return box("SequenceRootContainer", f"TelescopeYoke {target['id']}",
               [box("StartAreaContainer", "Start", [dict(UNPARK)]), box("TargetAreaContainer", "Targets", [whole]), box("EndAreaContainer", "End", last)])


# ------------------------------------------------------------ the checks

def checked(target, site, hours, now=None):
    """Our limits at every look from now until the time is up. The first broken one is the refusal."""
    from astropy import units as u
    from astropy.coordinates import AltAz, SkyCoord, get_sun
    from astropy.time import Time
    now = now or datetime.now(timezone.utc)
    end, when, lowest = now + timedelta(hours=hours), now, 90.0
    place = SkyCoord(ra=target["ra"] * u.deg, dec=target["dec"] * u.deg)
    while True:
        at = Time(when)
        ha, dec, altitude = mount.where(target, site, at)
        said = f"{target['id']} at {when:%H:%M} UT"
        if altitude < mount.MIN_ALTITUDE:
            raise interface.Refusal("TARGET_BELOW_ALTITUDE_LIMIT", f"{said} is {altitude:.0f}° up, under {mount.MIN_ALTITUDE}°.")
        mount._plan(ha, dec, altitude, said)     # the hours from the meridian, and the lock
        hidden = mount.behind(ha, dec, altitude, site)
        if hidden:
            raise interface.Refusal("TARGET_BEHIND_SKYLINE", f"{said} is {hidden}")
        sun = get_sun(at)
        if sun.transform_to(AltAz(obstime=at, location=mount.location(site))).alt.deg > -1 and (
                place.transform_to(sun.frame).separation(sun).deg < mount.SUN_DISTANCE):
            raise interface.Refusal("TARGET_NEAR_SUN", f"{said} is within {mount.SUN_DISTANCE}° of the Sun.")
        lowest = min(lowest, float(altitude))
        if when >= end:
            return {"from": now.isoformat(timespec="minutes"), "to": end.isoformat(timespec="minutes"), "lowest_deg": round(lowest, 1)}
        when = min(end, when + LOOK_EVERY)


def chosen_pattern(given=None):
    given = given or config.hardware().get("nina", {}).get("pattern")
    if not given:
        raise interface.Refusal("INVALID_REQUEST", "Which saved sequence to follow is not set: save one in N.I.N.A., then set [nina] pattern to its file "
                                                   "(or give --pattern).")
    return given


def plan(name, pattern, hours):
    """The copy, written beside our own files, and what was checked. Nothing is asked of N.I.N.A."""
    pattern = chosen_pattern(pattern)
    if not 0 < hours <= LONGEST_H:
        raise interface.Refusal("INVALID_REQUEST", f"--hours is from a few minutes to {LONGEST_H}.")
    if not mount.own_site_set():
        raise interface.Refusal("SITE_NOT_SET", "config.toml has no location of its own: set yours before a target is checked.")
    try:
        said = json.loads(Path(pattern).read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as odd:
        raise interface.Refusal("INVALID_REQUEST", f"The pattern could not be read ({odd}).") from None
    target = mount.find_target(name)
    whole = made(said, target, hours)
    looked = checked(target, config.load()["site"], hours + SLACK_H)
    path = KEPT / f"{target['id'].replace(' ', '')}.json"
    records.write(path, whole)
    return {"target": target["id"], "pattern": str(pattern), "sequence": str(path), "hours": hours, **looked}, whole


# ------------------------------------------------------------ N.I.N.A.

def waited(asked, seconds, every=1.0):
    """asked() until it is true or the seconds are up; its last answer."""
    until = time.monotonic() + seconds
    while not (so := asked()) and time.monotonic() < until:
        time.sleep(every)
    return so


def running(port):
    return bool(nina.sequence(nina.ask("sequence", port)).get("running"))


def refuse_demo():
    if config.DEMO:
        raise interface.Refusal("INVALID_REQUEST", "The demo has no pretend N.I.N.A.: use N.I.N.A.'s own simulators.")


def ask_phd2(what, port):
    """The PHD2 N.I.N.A. guides with, asked one thing, or None where it cannot be: at the address N.I.N.A. has, which need not be
    the one in our settings, as another may be open beside it."""
    try:
        where = nina.phd2_address(port)
        if not where:
            return None
        link = phd2.Phd2(where)
        try:
            return link.call(what)
        finally:
            link.close()
    except (interface.Refusal, OSError):
        return None


def steps_in(whole):
    """The kinds of step in a sequence file, or in the plugin's listing, which names them "Start Guiding" and "Dither After Exposures_Trigger"."""
    return {kind(n) or str(n.get("Name") or "").split("_")[0].replace(" ", "") for n in inside(whole)}


def guides(whole):
    return "StartGuiding" in steps_in(whole)


def unready_to_guide(whole, guider, port):
    """Why a sequence that guides could not, or None. N.I.N.A. calls PHD2 connected as soon as PHD2 is open, with none of PHD2's own
    equipment connected, and then images on unguided (seen 31 December 2026)."""
    if not guider["connected"] and steps_in(whole) & {"StartGuiding", "StopGuiding", "Dither", "DitherAfterExposures"}:
        # "Stop guiding" counts: N.I.N.A. asks on its screen before it starts, and waits there for somebody (1 January 2027).
        return "The sequence has a guiding step, and no guider is connected in N.I.N.A.: connect it there first."
    if not guides(whole):
        return None
    if not str(guider.get("Name", "")).startswith("PHD2"):
        return None
    if ask_phd2("get_connected", port) is not False:
        return None         # ready, or it cannot be asked: N.I.N.A. says it is connected, and we cannot tell more
    return "The pattern guides, and PHD2 is open with its own camera and mount not connected: connect them in PHD2 first."


def refuse_unwatched():
    if not own():
        raise interface.Refusal("INVALID_REQUEST", "Nothing here would see N.I.N.A.'s mount stopped at a limit, as [mount] link is not \"nina\": "
                                                   "./ty mount link nina, where N.I.N.A. is what runs this telescope.")


def site_blocked(port=nina.PORT):
    """SITE_DIFFERS or SITE_UNKNOWN where the mount in N.I.N.A. is not set to this site, or None. The driver chooses its side of the pier and
    keeps its own limits by it."""
    import alpaca
    if not mount.own_site_set():
        return None                     # refused for that by itself (SITE_NOT_SET)
    site = config.load()["site"]
    problem = alpaca.site_problem(Driver(port), site["latitude"], site["longitude"])
    return None if problem == "SITE_UNKNOWN" and config.hardware()["mount"].get("alpaca_trust_site") else problem


def ready_for_one(port):
    """N.I.N.A.'s state, where a sequence may be started in it."""
    now = nina.report(port)
    if not now["answers"]:
        raise interface.Refusal("INVALID_REQUEST", nina.lines(now)[0])
    if now["sequence"].get("running"):
        raise interface.Refusal("MOUNT_IN_USE", "N.I.N.A. is running a sequence: let it finish, or ./ty ninanight stop.")
    missing = [one for one in ("camera", "mount") if not now["equipment"][one]["connected"]]
    if missing:
        raise interface.Refusal("INVALID_REQUEST", f"Not connected in N.I.N.A.: {', '.join(missing)}. Connect it there first.")
    if blocked := site_blocked(port):
        raise interface.Refusal("GOTO_REFUSED", f"The mount in N.I.N.A. {'is set to another place than' if blocked == 'SITE_DIFFERS' else 'does not say it is at'} "
                                         f"this computer's site, and no night is started on it: {SITE_IN_NINA}.")
    return now


def start(name, pattern, hours, replace=False, port=nina.PORT):
    refuse_demo()
    refuse_unwatched()
    told, whole = plan(name, pattern, hours)
    now = ready_for_one(port)
    if why := unready_to_guide(whole, now["equipment"]["guider"], port):
        raise interface.Refusal("INVALID_REQUEST", why)
    if now["equipment"]["mount"].get("AtPark") and not any(kind(n) == "UnparkScope" for n in inside(whole)):
        raise interface.Refusal("INVALID_REQUEST", "The mount is parked and the pattern has no 'Unpark Scope' step: add one to its start in N.I.N.A.")
    # Loading takes the place of what is on its screen, and the plugin cannot put that back: ours is replaced, anyone else's only when told.
    before = nina.ask("sequence", port)
    ours = records.read(KEPT / "loaded.json") or {}
    if now["sequence"].get("steps") and mark(before) != ours.get("mark") and not replace:
        raise interface.Refusal("INVALID_REQUEST", "N.I.N.A. has a sequence open that TelescopeYoke did not put there. Save it in N.I.N.A., "
                                                   "then start again with --replace.")
    if before:
        records.write(KEPT / f"before-{datetime.now(timezone.utc):%Y%m%d-%H%M%S}.json", before)
    act("load", json.dumps(whole), port)
    loaded = nina.ask("sequence", port)
    records.write(KEPT / "loaded.json", {"target": told["target"], "mark": mark(loaded)})
    if wrong := astray(loaded, mount.find_target(name)):
        raise interface.Refusal("INVALID_REQUEST", f"Loaded, not started: N.I.N.A. would point at {wrong}, not at {told['target']}.")
    begin(port)
    return {**told, "started": True}


def begin(port):
    if mount.motion_locked():
        raise interface.Refusal("MOTION_LOCKED", f"Loaded, not started. Motion is locked: {mount.motion_locked()}")
    remember(port)
    act("start", port=port)
    if not waited(lambda: running(port), 15):
        raise interface.Refusal("INVALID_REQUEST", "Loaded, and N.I.N.A. has not begun: look at its screen, where its own checks may be asking something.")


def places(tree):
    """Each different place an open sequence points at, in its order: (RA, Dec) in degrees."""
    found = []
    for one in inside(tree):
        at = one.get("Coordinates")
        if isinstance(at, dict) and at.get("RADegrees") is not None and at.get("Dec") is not None:
            here = float(at["RADegrees"]), float(at["Dec"])
            if not any(mount.apart(here, other) < ASTRAY_DEG for other in found):
                found.append(here)
    return found


def start_as_it_is(port=nina.PORT):
    """The sequence open in N.I.N.A., whoever made it, started with nothing in it read into or changed: its targets, loops, triggers, waits
    and plugins are the person's. When each target comes is then theirs to say, so each is only asked to be inside the limits at some time in
    the next half day; the watch (nightorder.Hold) keeps the limits as it runs, and follow() parks the mount if it does not park itself."""
    refuse_demo()
    refuse_unwatched()
    now_there = ready_for_one(port)
    tree = nina.ask("sequence", port)
    if not nina.sequence(tree)["loaded"]:
        raise interface.Refusal("INVALID_REQUEST", "No sequence is open in N.I.N.A.: open yours there first.")
    if why := unready_to_guide(tree, now_there["equipment"]["guider"], port):
        raise interface.Refusal("INVALID_REQUEST", why)
    if not mount.own_site_set():
        raise interface.Refusal("SITE_NOT_SET", "config.toml has no location of its own: set yours before a target is checked.")
    site, now = config.load()["site"], datetime.now(timezone.utc)
    for ra, dec in places(tree):
        place = {"id": f"RA {ra:.3f}°, Dec {dec:+.3f}°", "ra": ra, "dec": dec}
        why = None
        for half_hours in range(2 * LONGEST_H):
            try:
                checked(place, site, 0, now + timedelta(hours=half_hours / 2))
                break
            except interface.Refusal as refused:
                if refused.code_name == "MOTION_LOCKED":
                    raise
                why = why or refused
        else:
            raise interface.Refusal(why.code_name, f"The open sequence points at a place that is never inside the limits in the next {LONGEST_H} hours: {why.message}")
    begin(port)
    return {"as_it_is": True, "started": True, "places": len(places(tree))}


def watched_over():
    """The watch every move from a chat has, over this sequence too: it asks mount.py where the telescope is, and so N.I.N.A."""
    import chattools
    import nightorder
    nightorder.watched(chattools.begin, hours=nightorder.TRACK_H)


def pictures(port):
    """(exposures the open sequence has taken, pictures N.I.N.A. has saved since it was opened), each None where it does not say."""
    try:
        return sum(int(one.get("ExposureCount") or 0) for one in inside(nina.ask("sequence", port))), int(nina.ask("pictures", port))
    except (OSError, TypeError, ValueError, interface.Refusal):
        return None, None


def all_saved(before, port, say, every, sleep, lost_before=0):
    """{"taken", "saved", "never_came"} of this run, once N.I.N.A. has saved what it took. It looks for the stars in each picture first: 50 s for each of a
    20-megapixel camera's (1 January 2027: a run was called done with one of its four on the disk)."""
    waited_s, last, lost = 0, None, lost_before + nina.never_came(port)["pictures"]
    while True:
        (took0, kept0), (took, kept) = before, pictures(port)
        if None in (took0, took):
            return {}
        done = {"taken": took - took0 if took >= took0 else took, "saved": max(0, kept - kept0), "never_came": lost}
        waited_s = waited_s + every if done == last else 0
        if done["saved"] >= done["taken"] or waited_s >= SAVES_S:
            return done
        if last is None:
            say(f"The telescope is parked. N.I.N.A. is still saving its pictures: {done['saved']} of {done['taken']} so far.")
        last = done
        sleep(every)


def follow(port=nina.PORT, say=print, every=LOOK_S, sleep=time.sleep, send=None, mend=False):
    """Stay with the sequence that is running to its end, saying each step as it comes; then see the mount parked. A look that fails
    between two that do not is nothing; N.I.N.A. gone for UNSEEN_S is an error, as nothing more can be asked of it.
    `mend` (a run's own): N.I.N.A. lost is Closed at once, for run() to open again, and a camera gone silent is connected again."""
    last, over, seen, lost, home, ran = None, 0, time.monotonic(), False, False, time.time()
    before, told, mended, lost_before = pictures(port), False, False, 0

    def stopped():
        return (records.read(KEPT / "stopped.json") or {}).get("at", 0) >= ran
    while over < 2:                     # twice: between two sets it may say for a moment that nothing runs
        try:
            now = nina.report(port)
        except (OSError, interface.Refusal):
            now = {"answers": False}
        if not now["answers"]:
            if time.monotonic() - seen > UNSEEN_S:
                raise interface.Refusal("INVALID_REQUEST", f"N.I.N.A. has not answered for {UNSEEN_S // 60} minutes with its sequence running: look at it. "
                                                           "Switching the mount off stops it.")
            if time.monotonic() - seen > LOST_S and not lost:
                lost = True
                say("N.I.N.A. does not answer: closed, or ended? Its mount goes on as it was, and nothing here can stop it until N.I.N.A. is open again with the mount connected.")
                if mend and not stopped() and not is_open() and not closed_by_its_person():
                    raise Closed("INVALID_REQUEST", "N.I.N.A. ended by itself in the middle of the run.")
            sleep(every)
            continue
        there = now["equipment"]["mount"]
        if there.get("connected"):
            home = bool(there.get("AtPark"))
        elif not now["sequence"].get("running"):
            if stopped():
                return {"ended": True, "stopped": True, "parked": home}
            if now["sequence"].get("finished"):         # its own last step let go of the equipment
                if home:
                    return {"ended": True, "parked": True, "failed": now["sequence"].get("failed") or [],
                            **all_saved(before, port, say, every, sleep, lost_before)}
                raise interface.Refusal("INVALID_REQUEST", "The sequence has ended and disconnected the mount, which was not seen parked before that: look at it, "
                                                           "or connect it in N.I.N.A. and ./ty emergency-park.")
            raise interface.Refusal("INVALID_REQUEST", "N.I.N.A. no longer runs the sequence and has no mount connected, as after it was closed and opened again. Connect "
                                                       "the mount there, then ./ty emergency-park, or start the night again.")
        seen, sequence = time.monotonic(), now["sequence"]
        over = 0 if sequence.get("running") else over + 1
        ran = ran if over else time.time()
        gone = now.get("never_came") or {}
        if gone.get("lately", 0) >= GONE and not told and not over:
            many, why = f"the camera has not given {gone['lately']} of its last {nina.LATELY} pictures", None
            if mend and not mended:
                mended = True
                try:
                    why = camera_again(port, sleep)
                except (OSError, interface.Refusal) as odd:
                    why = str(odd)
                if why is None:
                    lost_before += gone["pictures"]         # N.I.N.A. counts from the last start of the sequence
            else:
                why = "it was once already" if mended else "only a run started from here does that"
            told = why is not None
            goes_on = "the sequence goes on" if running(port) else "the run ends here: the mount is parked next"
            words = f"N.I.N.A.: {many}. " + ("It was disconnected and connected again, and the sequence goes on." if why is None else
                                             f"It was not connected again from here ({why}), and {goes_on}. In N.I.N.A., Equipment > Camera: disconnect it and "
                                             "connect it again; if that does not bring it back, its USB lead out and in.")
            say(words)
            (send or notify.send)(words)
        words = nina.lines(now)[-2 if now["last_picture"] else -1:]
        if words != last and not over:
            say("; ".join(w.strip() for w in words))
            last = words
        sleep(every)
    failed = sequence.get("failed") or []
    parked = waited(lambda: (nina.ask("mount", port) or {}).get("AtPark") or stopped(), PARKS_ITSELF_S, 3.0)
    if stopped():           # somebody's stop leaves the mount where they stopped it, for them, and for the watch over its limits
        return {"ended": True, "stopped": True, "parked": bool((nina.ask("mount", port) or {}).get("AtPark"))}
    if not parked:
        say("The sequence has ended and did not park the mount: parking it.")
        park(port)
    return {"ended": True, "parked": True, "failed": failed, **all_saved(before, port, say, every, sleep, lost_before)}


def run(name=None, pattern=None, hours=None, replace=False, as_it_is=False, port=nina.PORT, say=print):
    """Started, watched over and followed to its end: one step of the schedule. Ended itself (Ctrl-C, the night's end, the emergency
    park), it stops the sequence, which would else go on with nobody following it."""
    done = {}
    try:
        refuse_demo()
        refuse_unwatched()
        watched_over()
        done = start_as_it_is(port) if as_it_is else start(name, pattern, hours, replace, port)
        say("; ".join(lines(done)))
        began = time.monotonic()
        try:
            return {**done, **follow(port, say, mend=True)}
        except Closed:
            return {**done, **gone_on(name, pattern, hours, began, port, say)}
    except (KeyboardInterrupt, SystemExit) as why:
        if done.get("started") and not isinstance(why, interface.Refusal):
            stop(port)
        raise


def gone_on(name, pattern, hours, began, port, say, send=None):
    """After N.I.N.A. was lost under a run: opened again, and the target begun again for the time that was left, once. Only on a mount still
    tracking, or parked: one that is neither may have lost its power, and its place with it. A person's own sequence is gone from its screen with
    it, and cannot be put back from here: the mount is parked."""
    def tell(words):
        say(words)
        (send or notify.send)(words)
    say("N.I.N.A. ended by itself in the middle of the run. Opening it again.")
    if why := open_again(port):
        raise interface.Refusal("INVALID_REQUEST", f"N.I.N.A. ended in the middle of the run and is not back: {why}. Its mount may still be TRACKING, and nothing "
                                                   "here can stop it until N.I.N.A. is open with the mount connected, or the mount is switched off.")
    at = nina.ask("mount", port) or {}
    if not (at.get("TrackingEnabled") or at.get("AtPark")):
        raise interface.Refusal("INVALID_REQUEST", "N.I.N.A. ended in the middle of the run and was opened again, and the mount does not say it is still tracking: it "
                                                   "may have lost its power, and its place with it. Look at it.")
    left = (hours or 0) - (time.monotonic() - began) / 3600
    if not name or left < SHORTEST_H:
        park(port)
        tell("N.I.N.A. ended in the middle of the run. It was opened again and the mount is parked.")
        return {"ended": True, "parked": True, "failed": ["N.I.N.A. ended part way"]}
    again = start(name, pattern, left, True, port)
    tell(f"N.I.N.A. ended in the middle of the run. It was opened again, and {again['target']} goes on for the {left * 60:.0f} minutes left.")
    return {**again, **follow(port, say, mend=False)}


def astray(tree, target):
    """Where the loaded sequence would really point, by N.I.N.A.'s own reading of it, if that is not the target; or None."""
    places = [n["Coordinates"] for n in inside(tree) if isinstance(n.get("Coordinates"), dict) and "RADegrees" in n["Coordinates"]]
    if not places:
        return "nowhere it says"
    for one in places:
        ra, dec = float(one["RADegrees"]), float(one["Dec"])
        if mount.apart((ra, dec), (target["ra"], target["dec"])) > ASTRAY_DEG:
            return f"RA {ra:.3f}°, Dec {dec:+.3f}°"
    return None


# What changes in the plugin's listing as a sequence runs, or only by the clock.
PROGRESS = {"Status", "CompletedIterations", "RemainingTime", "TargetTime", "DateTime", "TimeToFlip", "ExposureCount", "Exposures", "OriginalHFR",
            "HFRTrendPercentage", "DeltaTemperature", "ElapsedTime", "Drift", "CurrentAltitude", "ExpectedTime", "ExpectedDateTime",
            "CurrentIllumination", "DitherProgressExposures"}


def mark(tree):
    """A sequence known again by everything the plugin lists of it but its progress: a changed exposure, filter, gain, loop or trigger
    makes it the person's own (their edit is theirs to keep). The plugin lists no more than that, and what it may list one day is counted too."""
    def settled(node):
        if isinstance(node, dict):
            return {k: settled(v) for k, v in sorted(node.items()) if k not in PROGRESS}
        return [settled(v) for v in node] if isinstance(node, list) else node
    return hashlib.sha256(json.dumps(settled(tree or []), sort_keys=True).encode()).hexdigest()


def stop(port=nina.PORT):
    """Never refused. The sequence, a slew under way, then the guiding, which N.I.N.A. leaves going after a sequence is stopped and
    even once the mount is parked (seen 31 December 2026). Each is tried whatever the others did."""
    refuse_demo()
    records.write(KEPT / "stopped.json", {"at": time.time()})       # so follow() knows this from an ending of its own
    wrong = []
    for what in ("stop", "stop slew", "stop guiding"):
        try:
            act(what, port=port)
        except interface.Refusal as odd:
            if not (what != "stop" and "not connected" in str(odd).lower()):
                wrong.append(str(odd))
    still = not wrong and not waited(lambda: not running(port), 30)
    if not wrong and not still and not waited(lambda: ask_phd2("get_app_state", port) not in MOVING_THE_MOUNT, 15):
        wrong.append("PHD2 is still guiding")
    if wrong or still:
        raise interface.Refusal("INVALID_REQUEST",
                                "NOT STOPPED: " + ("; ".join(wrong) or "N.I.N.A. still says its sequence is running") + ". Stop it on its screen.")
    return {"stopped": True}


def park(port=nina.PORT, seconds=240):
    """Stopped, then parked where N.I.N.A.'s mount driver parks, and said so only once the mount says it. Parked even if something
    would not stop, which is then the refusal: a mount left tracking all night is the worse of the two."""
    refuse_demo()
    left = None
    try:
        stop(port)
    except interface.Refusal as odd:
        left = str(odd)
    if mount.motion_locked():
        raise interface.Refusal("MOTION_LOCKED", f"{left or 'Stopped'}. NOT PARKED. Motion is locked: {mount.motion_locked()}")
    act("park", port=port)
    if not waited(lambda: (nina.ask("mount", port) or {}).get("AtPark"), seconds, 2.0):
        raise interface.Refusal("INVALID_REQUEST", f"NOT PARKED: the mount has not said so in {seconds} s. Look at it, and at N.I.N.A.'s screen.")
    if left:
        raise interface.Refusal("INVALID_REQUEST", f"Parked, as the mount says, but {left}")
    return {"stopped": True, "parked": True}


def lines(done):
    if done.get("stopped") and done.get("ended"):
        return ["The sequence was stopped part way. The mount is " + ("parked." if done["parked"] else "where it was stopped: ./ty ninanight park sends it home.")]
    if done.get("ended"):
        return ["The sequence has ended and the mount is parked, as it says itself." +
                (f" N.I.N.A. says these steps FAILED: {', '.join(done['failed'])}." if done["failed"] else "") +
                (f" {done['never_came']} picture(s) NEVER CAME from the camera." if done.get("never_came") else "") +
                ("" if not done.get("taken") else f" Pictures saved: {done['saved']}, all it took." if done["saved"] >= done["taken"] else
                 f" It took {done['taken']} pictures and has saved {done['saved']}: leave N.I.N.A. open, and look at its screen.")]
    if done.get("as_it_is"):
        return [f"Your own sequence, as it is: {done['places']} place(s), each inside the limits at some time tonight. N.I.N.A. has begun it."]
    if "target" not in done:
        return ["Parked, as the mount itself says." if done.get("parked") else "Stopped."]
    return [f"{done['target']}: clear of the limits from {done['from'][11:16]} to {done['to'][11:16]} UT, never under {done['lowest_deg']}°.",
            f"Sequence: {done['sequence']}", "N.I.N.A. has begun it. Watch it: ./ty nina" if done.get("started") else "Nothing was asked of N.I.N.A."]


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("what", choices=("plan", "start", "run", "follow", "stop", "park"))
    ap.add_argument("target", nargs="?", help="the target, by name")
    ap.add_argument("--pattern", help="the person's own saved sequence or target template (.json); only read")
    ap.add_argument("--hours", type=float, help="the most time on the target; its place in the sky is checked for all of it")
    ap.add_argument("--replace", action="store_true", help="put it in place of a sequence somebody else has open in N.I.N.A.")
    ap.add_argument("--as-it-is", action="store_true", help="run: the sequence open in N.I.N.A., unchanged")
    ap.add_argument("--dry-run", action="store_true", help="run and start: check, and ask nothing of N.I.N.A. that acts")
    ap.add_argument("--port", type=int, default=nina.PORT)
    ap.add_argument("--json", action="store_true", help="answer in JSON on stdout (see schemas/)")
    args = ap.parse_args()

    def say(words):
        print(words, file=sys.stderr if args.json else sys.stdout, flush=True)

    def go():
        if args.what in ("stop", "park"):
            return stop(args.port) if args.what == "stop" else park(args.port)
        if args.what == "follow":
            return follow(args.port, say)
        if args.what == "run" and args.as_it_is:
            refuse_demo()
            refuse_unwatched()
            return ready_for_one(args.port) and {"checked": True} if args.dry_run else run(as_it_is=True, port=args.port, say=say)
        if not (args.target and args.hours):
            raise interface.Refusal("INVALID_REQUEST", f"{args.what} needs a target and --hours.")
        if args.what == "plan" or args.dry_run:
            return plan(args.target, args.pattern, args.hours)[0]
        if args.what == "run":
            return run(args.target, args.pattern, args.hours, args.replace, port=args.port, say=say)
        import chattools
        refuse_demo()
        refuse_unwatched()
        watched_over()
        done = start(args.target, args.pattern, args.hours, args.replace, args.port)
        chattools.begin("nina-night", ["ninanight", "follow"])      # sees it parked, and tells the watch that somebody has the telescope
        return done
    print("\n".join(lines(interface.main("ninanight", go, args.json))))
    return 0


if __name__ == "__main__":
    sys.exit(main())
