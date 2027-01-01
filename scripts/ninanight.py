"""A night through N.I.N.A.: a target put into a copy of the person's own saved
sequence, checked against TelescopeYoke's limits, then loaded, started,
stopped and parked by N.I.N.A. itself (docs/development/nina.md).

    ./ty ninanight plan M33 --pattern "C:/.../My night.json" --hours 2
    ./ty ninanight start M33 --pattern "C:/.../My night.json" --hours 2
    ./ty ninanight stop
    ./ty ninanight park

N.I.N.A. holds the mount and the camera, and has none of our limits. So the
target is checked over all the time it may be imaged, and three quarters of
an hour more for the pattern's own start; the copy is given its hours as a
limit; and a pattern that would slew anywhere else, or wait for a time of its
own, is refused. The person's file is only read. Watching it is ./ty nina.
Tried with simulated equipment only.
"""
import argparse
import http.client
import json
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import config
import interface
import mount
import nina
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
}
KEPT = config.DATA / "cache" / "nina"
LOOK_EVERY = timedelta(minutes=5)
LONGEST_H = 12
SLACK_H = 0.75           # the pattern's start (cooling, focusing) comes before its target's own time begins
SHORT_WAIT_S = 300
ASTRAY_DEG = 0.01
MOVING_THE_MOUNT = ("Guiding", "Calibrating", "LostLock")      # PHD2's own states
ABORT, SKIP_THE_SET = 1, 2       # N.I.N.A.'s InstructionErrorBehavior
UNPARK = {"$type": "NINA.Sequencer.SequenceItem.Telescope.UnparkScope, NINA.Sequencer", "Name": "Unpark Scope"}
LAST = [{"$type": "NINA.Sequencer.SequenceItem.Guider.StopGuiding, NINA.Sequencer", "Name": "Stop Guiding"},
        {"$type": "NINA.Sequencer.SequenceItem.Telescope.ParkScope, NINA.Sequencer", "Name": "Park Scope"}]


def act(what, body=None, port=nina.PORT, timeout=20):
    """Ask N.I.N.A. to do one of ACTS. What it answered, or a Refusal with its reason."""
    how, path = ACTS[what]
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
        raise interface.Refusal("INVALID_REQUEST", f"N.I.N.A. refused '{what}': {(said or {}).get('Error') or 'no reason given'}")
    return said.get("Response")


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


def plan(name, pattern, hours):
    """The copy, written beside our own files, and what was checked. Nothing is asked of N.I.N.A."""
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


def guides(whole):
    return any(kind(n) == "StartGuiding" for n in inside(whole))


def unready_to_guide(whole, guider, port):
    """Why a sequence that guides could not, or None. N.I.N.A. calls PHD2 connected as soon as PHD2 is open, with none of PHD2's own
    equipment connected, and then images on unguided (seen 31 December 2026)."""
    if not guides(whole):
        return None
    if not guider["connected"]:
        return "The pattern guides, and no guider is connected in N.I.N.A.: connect it there first."
    if not str(guider.get("Name", "")).startswith("PHD2"):
        return None
    if ask_phd2("get_connected", port) is not False:
        return None         # ready, or it cannot be asked: N.I.N.A. says it is connected, and we cannot tell more
    return "The pattern guides, and PHD2 is open with its own camera and mount not connected: connect them in PHD2 first."


def start(name, pattern, hours, replace=False, port=nina.PORT):
    refuse_demo()
    told, whole = plan(name, pattern, hours)
    now = nina.report(port)
    if not now["answers"]:
        raise interface.Refusal("INVALID_REQUEST", nina.lines(now)[0])
    if now["sequence"].get("running"):
        raise interface.Refusal("MOUNT_IN_USE", "N.I.N.A. is running a sequence: let it finish, or ./ty ninanight stop.")
    missing = [one for one in ("camera", "mount") if not now["equipment"][one]["connected"]]
    if missing:
        raise interface.Refusal("INVALID_REQUEST", f"Not connected in N.I.N.A.: {', '.join(missing)}. Connect it there first.")
    if why := unready_to_guide(whole, now["equipment"]["guider"], port):
        raise interface.Refusal("INVALID_REQUEST", why)
    if now["equipment"]["mount"].get("AtPark") and not any(kind(n) == "UnparkScope" for n in inside(whole)):
        raise interface.Refusal("INVALID_REQUEST", "The mount is parked and the pattern has no 'Unpark Scope' step: add one to its start in N.I.N.A.")
    # Loading takes the place of what is on its screen, and the plugin cannot put that back: ours is replaced, anyone else's only when told.
    before = nina.ask("sequence", port)
    ours = records.read(KEPT / "loaded.json") or {}
    if now["sequence"].get("steps") and shape(before) != ours.get("shape") and not replace:
        raise interface.Refusal("INVALID_REQUEST", "N.I.N.A. has a sequence open that TelescopeYoke did not put there. Save it in N.I.N.A., "
                                                   "then start again with --replace.")
    if before:
        records.write(KEPT / f"before-{datetime.now(timezone.utc):%Y%m%d-%H%M%S}.json", before)
    act("load", json.dumps(whole), port)
    loaded = nina.ask("sequence", port)
    records.write(KEPT / "loaded.json", {"target": told["target"], "shape": shape(loaded)})
    if wrong := astray(loaded, mount.find_target(name)):
        raise interface.Refusal("INVALID_REQUEST", f"Loaded, not started: N.I.N.A. would point at {wrong}, not at {told['target']}.")
    if mount.motion_locked():
        raise interface.Refusal("MOTION_LOCKED", f"Loaded, not started. Motion is locked: {mount.motion_locked()}")
    act("start", port=port)
    if not waited(lambda: running(port), 15):
        raise interface.Refusal("INVALID_REQUEST", "Loaded, and N.I.N.A. has not begun: look at its screen, where its own checks may be asking something.")
    return {**told, "started": True}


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


def shape(tree):
    """The names of a sequence's steps, to know our own again."""
    return [name for name, _, _ in nina.steps(tree or [])]


def stop(port=nina.PORT):
    """Never refused. The sequence, a slew under way, then the guiding, which N.I.N.A. leaves going after a sequence is stopped and
    even once the mount is parked (seen 31 December 2026). Each is tried whatever the others did."""
    refuse_demo()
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
    if "target" not in done:
        return ["Parked, as the mount itself says." if done.get("parked") else "Stopped."]
    return [f"{done['target']}: clear of the limits from {done['from'][11:16]} to {done['to'][11:16]} UT, never under {done['lowest_deg']}°.",
            f"Sequence: {done['sequence']}", "N.I.N.A. has begun it. Watch it: ./ty nina" if done.get("started") else "Nothing was asked of N.I.N.A."]


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("what", choices=("plan", "start", "stop", "park"))
    ap.add_argument("target", nargs="?", help="the target, by name")
    ap.add_argument("--pattern", help="the person's own saved sequence or target template (.json); only read")
    ap.add_argument("--hours", type=float, help="the most time on the target; its place in the sky is checked for all of it")
    ap.add_argument("--replace", action="store_true", help="put it in place of a sequence somebody else has open in N.I.N.A.")
    ap.add_argument("--port", type=int, default=nina.PORT)
    ap.add_argument("--json", action="store_true", help="answer in JSON on stdout (see schemas/)")
    args = ap.parse_args()

    def go():
        if args.what in ("stop", "park"):
            return stop(args.port) if args.what == "stop" else park(args.port)
        if not (args.target and args.pattern and args.hours):
            raise interface.Refusal("INVALID_REQUEST", f"{args.what} needs a target, --pattern and --hours.")
        if args.what == "plan":
            return plan(args.target, args.pattern, args.hours)[0]
        return start(args.target, args.pattern, args.hours, args.replace, args.port)
    print("\n".join(lines(interface.main("ninanight", go, args.json))))
    return 0


if __name__ == "__main__":
    sys.exit(main())
