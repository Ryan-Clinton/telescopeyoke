#!/usr/bin/env python3
"""How far this rig is from a first night, and the next step: `ty onboard`.

A setup gets interrupted (an evening runs out, Claude Code is closed), and
the next session has to know where it got to without starting again or
taking anything for granted. This reads what the other commands already
know (doctor.py's checks, config.toml, what is kept under cache/ and
frames/) and adds the one kind of fact no command can find out: what the
person has said they saw (the mount's first moves, a first frame). Each step
says how it is known: checked now, measured, kept on disk, the person's
word, or not yet. What was done once (a frame, a picture) is kept apart
from what works now (doctor.py's checks), and counts only for the camera
and light path in use.

    ./ty onboard                     the steps, and the next one
    ./ty onboard --json
    ./ty onboard --confirm moves     the person watched the mount's first moves
                                     (also: telescope, camera, frame, first-light,
                                     motor-focuser or manual-focuser)
    ./ty onboard --goal pictures     what they want from it (also: planets, science, automate, learn)
    ./ty onboard --equipment "..."   what they say they have, in their words: the whole list each time
    ./ty onboard --experience new    how much to explain (also: experienced, ekos)

It also says what it found without asking: the USB devices, and the equipment
profiles of a KStars/Ekos already set up here, read from its own file.

Only the person confirms a step: an agent records one when they say so,
never on its own judgement. Nothing here moves anything or opens a camera.
"""
import argparse
import importlib.util
import json
import os
import sqlite3
import sys
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

import config
import filepaths
import host
import interface
import records
import services
import software

RECORD = config.DATA / "cache" / "onboard.json"
CONFIRMABLE = {
    "telescope": "the telescope in config.toml ([scope]: aperture, focal length) is theirs",
    "camera": "the camera in config.toml ([camera]: which, its pixel size and sensor) is theirs",
    "frame": "the camera in use has taken a frame they have seen",
    "moves": "they watched the mount's first moves and it turned the right ways and stopped",
    "first-light": "they have their first picture with the camera in use",
    "motor-focuser": "this rig has the project's motor focuser (docs/focuser.md)",
    "manual-focuser": "this rig's focuser is turned by hand",
}
# Each of these pairs is one question: the newer answer replaces the other.
EITHER = {"motor-focuser": "manual-focuser", "manual-focuser": "motor-focuser"}

GOALS = {
    "pictures": "pictures of galaxies and nebulae",
    "planets": "the Moon and planets",
    "science": "scientific observations and discovery",
    "automate": "automating an existing observatory",
    "learn": "learning to use a new telescope",
}
EXPERIENCE = {
    "new": "new to this: each step explained the first time",
    "experienced": "experienced: no explanations unless asked",
    "ekos": "already using KStars/Ekos: start from its profile, no explanations unless asked",
}
OBSERVATORY = {"kstars": "KStars/Ekos", "indiserver": "an INDI server", "phd2": "PHD2", "phd2.bin": "PHD2", "nina": "N.I.N.A."}
# KStars's own files, the equipment and the settings: as KDE's Flatpak keeps them, as the distro's build does, and on Windows.
LOCAL = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData/Local")
KSTARS = tuple(place / "kstars/userdb.sqlite" for place in
               (Path.home() / ".var/app/org.kde.kstars/data", Path.home() / ".local/share", LOCAL))
KSTARSRC = tuple(place / "kstarsrc" for place in
                 (Path.home() / ".var/app/org.kde.kstars/config", Path.home() / ".config", LOCAL))


def telescope(cfg=None):
    cfg = cfg or config.hardware()
    return {"aperture_mm": cfg["scope"].get("aperture_mm"), "focal_length_mm": round(config.focal_length(cfg), 1)}


def camera(cfg=None):
    cfg = cfg or config.hardware()
    cam = cfg["camera"]
    return {"camera": config.camera_name(cfg), "pixel_size_um": cam.get("pixel_size_um"),
            "width": cam.get("width"), "height": cam.get("height"), "backend": cam.get("backend")}


def mount_identity(cfg=None):
    """Which mount the settings reach, as far as they say: how (link) and
    by what (the lead's adapter, the address, the driver's device). The
    person's word for its first moves holds for this mount only."""
    m = (cfg or config.hardware()).get("mount", {})
    return {k: m[k] for k in ("link", "serial_match", "address", "device") if m.get(k) not in (None, "")}


def train(cfg=None):
    """The light path's (train's) name, as frames carry it in TELESCOP."""
    return str(((cfg or config.hardware()).get("train") or {}).get("name") or "") or None


def kept():
    try:
        return json.loads(RECORD.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def checked_against():
    """The record's schema, or None before the installer, which brings the
    library that checks it: what a person says first is kept all the same.
    The values are checked here either way."""
    return "onboard-record" if importlib.util.find_spec("jsonschema") else None


def confirm(step):
    """Keep the person's word for one step, with what it was given for: the
    settings, for the telescope and camera; the camera and light path, for a
    frame and a picture. Changing them makes the word stop counting."""
    if step not in CONFIRMABLE:
        raise interface.Refusal("INVALID_REQUEST", f"Confirm one of: {', '.join(CONFIRMABLE)}.")
    entry = {"at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
    if step == "telescope":
        entry["settings"] = telescope()
    elif step == "camera":
        entry["settings"] = camera()
    elif step in ("frame", "first-light"):
        # The camera's own figures too: a new camera put in the same profile keeps its name.
        entry["light_path"], entry["settings"] = list(config.light_path()), camera()
    elif step == "moves":
        entry["mount"] = mount_identity()

    def note(record):
        said = record.setdefault("confirmed", {})
        said[step] = entry
        said.pop(EITHER.get(step), None)
    records.change(RECORD, note, empty={}, schema=checked_against())
    return {"confirmed": step, "meaning": CONFIRMABLE[step]}


def tell(goal=None, experience=None, equipment=None):
    """Keep what the person wants, how much to explain and what they say they
    have, so the next session does not ask again. Only what they said."""
    for given, choices in ((goal, GOALS), (experience, EXPERIENCE)):
        if given is not None and given not in choices:
            raise interface.Refusal("INVALID_REQUEST", f"One of: {', '.join(choices)}.")
    said = {k: v for k, v in (("goal", goal), ("experience", experience), ("equipment", equipment)) if v}
    if said:
        records.change(RECORD, lambda record: record.setdefault("about", {}).update(said),
                       empty={}, schema=checked_against())
    return {"about": about()}


def about():
    said = kept().get("about", {})
    return {k: said.get(k) for k in ("goal", "experience", "equipment")}


def ekos_profiles(books=None):
    """The equipment profiles in KStars/Ekos on this computer, each with its
    drivers and light paths. Reads KStars's own file, never KStars, and
    changes nothing. A profile of simulators only is left out, and a
    telescope that is KStars's own sample is said to be no one's: KStars puts
    one in every new profile."""
    out = []
    for book in KSTARS if books is None else books:
        if not book.is_file():
            continue
        try:
            with closing(sqlite3.connect(f"{book.resolve().as_uri()}?mode=ro", uri=True, timeout=1)) as db:
                db.row_factory = sqlite3.Row
                tables = {r["name"] for r in db.execute("select name from sqlite_master where type = 'table'")}
                # opticaltrains came with KStars 3.6.1; without it the drivers still say something.
                rows = {t: [dict(r) for r in db.execute(f"select * from {t}")] if t in tables else []
                        for t in ("profile", "driver", "telescope", "opticaltrains")}
        except (sqlite3.Error, OSError):        # KStars writing it, or damaged: not the same as having none
            out.append({"profile": f"{book}: could not be read just now", "drivers": [], "trains": []})
            continue
        scopes = {}
        for s in rows["telescope"]:
            if s.get("Aperture") and s.get("FocalLength"):
                name = f"{s['Vendor']} {s['Model']} {s['FocalLength']:.0f}@F/{s['FocalLength'] / s['Aperture']:.1f}"
                scopes[name] = s
        for p in rows["profile"]:
            drivers = [{"role": d["role"], "driver": d["label"]} for d in rows["driver"] if d["profile"] == p["id"]]
            if not drivers or all("Simulator" in d["driver"] for d in drivers):
                continue
            trains = []
            for t in rows["opticaltrains"]:
                if t["profile"] != p["id"]:
                    continue
                scope = scopes.get(t.get("scope")) or {}
                sample = str(t.get("scope") or "").startswith("Sample ")
                trains.append({"name": t["name"], "telescope": t.get("scope"), "sample": sample,
                               "aperture_mm": None if sample else scope.get("Aperture"),
                               "focal_length_mm": None if sample else scope.get("FocalLength"),
                               "reducer": t.get("reducer"),
                               **{k: None if t.get(k) in (None, "", "--") else t[k]
                                  for k in ("mount", "camera", "focuser", "filterwheel")}})
            entry = {"profile": p["name"], "drivers": drivers, "trains": trains}
            if entry not in out:        # two KStars builds can hold the same profile
                out.append(entry)
    return out


def ekos_place(settings=None):
    """The observing place set in the KStars on this computer, or None. Read
    from its settings file, never KStars. KStars leaves out what is still its
    own default, Greenwich, so a file with neither figure was never set."""
    for file in KSTARSRC if settings is None else settings:
        try:
            lines = file.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            continue
        kept, group = {}, None
        for line in lines:
            if line.startswith("["):
                group = line.strip()
            elif group == "[Location]" and "=" in line:
                key, value = line.split("=", 1)
                kept[key.strip()] = value.strip()
        if not {"Latitude", "Longitude"} & set(kept):
            continue
        try:
            latitude, longitude = float(kept.get("Latitude", 51.468)), float(kept.get("Longitude", 0))
        except ValueError:
            continue
        if abs(latitude) <= 90 and abs(longitude) <= 180:
            return {"name": kept.get("CityName"), "latitude": latitude, "longitude": longitude}
    return None


def seen_here():
    """What is here, looked at without asking the person or any device:
    detected, not confirmed. Nothing of the real kit in the demo."""
    if config.DEMO:
        return {"usb": [], "ekos": [], "place": None, "running": []}
    import newhardware
    return {"usb": newhardware.usb_inventory(), "ekos": ekos_profiles(), "place": ekos_place(), "running": running()}


def running():
    """The observatory software going now, whose devices are not to be
    touched: by its processes' names, asking it nothing."""
    names = {Path(words[0]).name.lower().removesuffix(".exe") for _, words in host.processes() if words}
    return [shown for name, shown in OBSERVATORY.items() if name in names]


def own_site():
    try:
        site, example = config.load()["site"], config.example()["site"]
        return (site["latitude"], site["longitude"]) != (example["latitude"], example["longitude"])
    except (Exception, SystemExit):     # noqa: BLE001 - missing or unreadable settings: no site
        return False


def solved_scale():
    """The pixel scale the last plate solve measured through this light path
    (arcseconds a pixel), or None. Read from the file mount.py keeps, the
    same test as mount.last_solve, without importing the mount."""
    try:
        record = json.loads(filepaths.LAST_SOLVE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if [record.get("camera"), record.get("focal_mm")] != list(config.light_path()):
        return None
    return record.get("scale")


def settings_step(what, now, example, said, measured=()):
    """Whether one part of the light path in the settings is this rig's, and
    how that is known: the person's word for these very settings, or every
    value either set by them (changed from the example's) or `measured`
    (the plate solve's scale, a kept frame's size). One value changed does
    not make the rest theirs: a value still the example's and not measured
    leaves the part open until they confirm it."""
    if (said.get(what) or {}).get("settings") == now:
        return True, "the person's word", "confirmed as theirs"
    changed = [k for k in now if now[k] != example[k]]
    proven = [k for k in now if now[k] == example[k] and k in measured]
    # How the camera is read is the software's choice, and the usual one is right for most: never a question.
    same = [k for k in now if now[k] == example[k] and k not in measured and k != "backend"]
    if not changed:
        return False, "", "still the example's"
    detail = f"changed from the example: {', '.join(changed)}" + (
        f"; measured: {', '.join(proven)}" if proven else "")
    if same:
        return False, "", f"{detail}; still the example's and not measured: {', '.join(same)}"
    return True, "set by the person" + (", and measured" if proven else ""), detail


def scale_step():
    """What a plate solve measured: the ratio of pixel size to focal length
    (the pixel scale), not either alone, nor the aperture or sensor size."""
    measured = solved_scale()
    if not measured:
        return None
    # The pipeline solves 2x2 frames: either scale is this light path's.
    expected = min((config.scale(block=b) for b in (1, 2)), key=lambda e: abs(measured - e))
    off = abs(measured - expected) / expected
    if off > 0.05:
        return False, "measured", (f"a plate solve measured {measured:.3f}\"/px, the settings make it "
                                   f"{expected:.3f}\"/px ({off:.0%} apart): check the focal length and pixel "
                                   "size in config.toml")
    return True, "measured", f"{measured:.3f}\"/px, as the settings' focal length and pixel size make it"


def sessions():
    """Each folder of frames, newest first, with the camera and focal length
    its first frame's header names. Needs astropy (installed by then: before
    the installer there are no frames)."""
    folder = config.DATA / "frames"
    if not folder.is_dir():
        return
    try:
        from astropy.io import fits
    except ImportError:
        return
    def changed(place):
        try:
            return place.stat().st_mtime
        except OSError:         # a folder tidied away while this looked
            return 0.0
    places = sorted({p.parent for p in folder.rglob("*.fits")}, key=changed, reverse=True)
    for place in places:
        try:
            first = min(place.glob("*.fits"))
            with fits.open(first) as hdus:
                head = hdus[1].header if len(hdus) > 1 else hdus[0].header
        except (OSError, ValueError):
            continue
        focal = head.get("FOCALLEN")
        binning = head.get("XBINNING") or 1
        yield place, [head.get("INSTRUME"), round(focal) if focal else None], {
            "train": head.get("TELESCOP"),
            "size": (head.get("NAXIS1", 0) * binning, head.get("NAXIS2", 0) * binning)}


def steps(check=True):
    said = kept().get("confirmed", {})
    path = list(config.light_path())
    ready = {}
    if check:
        import doctor
        ready = doctor.report(offline=True)["ready"]

    def word(step, bound=False):
        entry = said.get(step) or {}
        if step == "moves":
            # Given for one mount: another lead, address or link is another mount.
            return entry.get("at") if entry.get("mount") == mount_identity() else None
        if bound and (entry.get("light_path") != path or entry.get("settings", camera()) != camera()):
            return None
        return entry.get("at")

    # The frames by the light path in use, newest first: its camera and focal
    # length, and its train when the frame names one (frames before
    # TELESCOP was written count by the first two).
    # A frame bigger than the sensor in the settings came from another camera.
    now = camera()
    mine = [(place, more) for place, made_with, more in sessions()
            if made_with == path and more["train"] in (None, train())
            and more["size"][0] <= (now["width"] or 0) and more["size"][1] <= (now["height"] or 0)]

    out = []

    def add(name, done, how, detail, next_step, now=False):
        out.append({"step": name, "done": bool(done), "how_known": how if done and how else "not yet",
                    "detail": detail, "next": None if done else next_step, "now": now})

    if check:
        add("installed", ready["planner"], "checked now", "the planner's libraries, catalogue and settings",
            "./install.sh (Windows: install.ps1), then ./ty doctor --offline", now=True)
    add("site", own_site(), "checked now", "the person's own latitude and longitude in config.toml",
        "put their latitude and longitude in config.toml (never guessed)")
    example = config.example()
    scale = scale_step()
    solved = ("focal_length_mm", "pixel_size_um") if scale and scale[0] else ()
    cam = camera()
    sized = ("width", "height") if any(more["size"] == (cam.get("width"), cam.get("height"))
                                       for _, more in mine) else ()
    done, how, detail = settings_step("telescope", telescope(), telescope(example), said, solved)
    add("telescope", done, how, detail, "set [scope] in config.toml to their telescope, or --confirm telescope "
        "once they say the values still the example's are theirs")
    done, how, detail = settings_step("camera", cam, camera(example), said, solved + sized)
    add("camera", done, how, detail, "set [camera] in config.toml to their camera, or --confirm camera "
        "once they say the values still the example's are theirs")
    if scale:
        done, how, detail = scale
        add("pixel scale", done, how, detail, "check [scope] focal_length_mm and [camera] pixel_size_um")
    if check:
        add("mount connected", ready["mount"], "checked now", "the mount's lead and handset, as doctor.py finds them",
            "./ty doctor --need mount, plugging in as it asks", now=True)
        blocked = doctor.goto_blocked()
        add("GoTo allowed", ready["goto"], "checked now",
            "the mount answers and nothing in its setting-up refuses a GoTo" if ready["goto"] else
            f"refused: {blocked}" if blocked else "not until the mount is connected",
            doctor.GOTO_NEXT.get(blocked, "connect the mount first"), now=True)
        add("imaging ready", ready["imaging"], "checked now",
            "the camera, its driver and the plate solver, as doctor.py finds them",
            "./ty doctor --need imaging, plugging in as it asks", now=True)
    frame = light = None
    for place, _ in mine:
        frame = frame or place
        if (place / "final.jpg").exists():
            light = place
            break
    camera_now = f"the {path[0]} at {path[1]} mm"
    add("camera frame", frame or word("frame", True),
        "kept on disk" if frame else "the person's word",
        f"a frame by {camera_now}" if frame or word("frame", True) else f"no frame yet by {camera_now}",
        "./ty snap indoors (a lens cap on is fine), then --confirm frame once they have seen it")
    used = filepaths.POINTING.exists()
    add("first moves", used or word("moves"), "proven by use" if used else "the person's word",
        "GoTos corrected by plate solving (not the same as someone watching)" if used else
        "watched by the person" if word("moves") else "nobody has said they watched the mount move",
        "with the person beside it: ./ty mount nudge (or directions), Ctrl+C during a move, one GoTo and home; "
        "--confirm moves only when they say it turned the right ways and stopped")
    add("first light", light or word("first-light", True), "kept on disk" if light else "the person's word",
        f"a finished picture by {camera_now}" if light or word("first-light", True) else
        f"no finished picture yet by {camera_now}",
        "at night: the nightly-setup skill, then imaging-run on something big and bright (./ty tonight)")
    return out


def kit():
    """What the skills choose their steps by: the camera in use (cooled or
    not, mono or colour), whether the keeper can hold it cold, and whether
    its light path has a filter wheel, from the settings, with whether those
    are still the example's; the focuser from the person's word, since a
    CH340 on USB can be anything (the owner's rig: docs/agents/owner-rig.md)."""
    cfg = config.hardware()
    name = config.camera_name(cfg)
    profile = (cfg.get("cameras") or {}).get(name) or {}
    cooled = bool(profile.get("cooled"))
    said = kept().get("confirmed", {})
    own = config.FILE.exists() and (camera() != camera(config.example()) or "camera" in said)
    return {"camera": name, "source": "settings" if own else "example", "cooled": cooled,
            # keeper.py holds only a cooled camera on Altair's own library with a target set.
            "keeper": cooled and cfg["camera"].get("backend") == "altair" and cfg["camera"].get("tec_target") is not None,
            "mono": bool(profile.get("mono")),
            "filter_wheel": bool((cfg.get("train") or {}).get("filterwheel")),
            "motor_focuser": True if "motor-focuser" in said else False if "manual-focuser" in said else None}


def report(check=True):
    found = steps(check)
    waiting = next((s for s in found if not s["done"]), None)
    return {"steps": found, "done": sum(s["done"] for s in found), "of": len(found), "checked": check,
            "next": waiting and {"step": waiting["step"], "do": waiting["next"]}, "kit": kit(),
            "about": about(), "found": seen_here(), "software": software.report(), "services": services.report(),
            "equipment": {"telescope": telescope(), "camera": camera()}}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--confirm", choices=list(CONFIRMABLE), help="keep the person's word for one step")
    ap.add_argument("--goal", choices=list(GOALS), help="keep what the person says they want from it")
    ap.add_argument("--experience", choices=list(EXPERIENCE), help="keep how much the person wants explained")
    ap.add_argument("--equipment", metavar="WORDS", help="keep what the person says they have (mount, telescope, camera ...); "
                                                         "the whole list, as it replaces the last")
    ap.add_argument("--no-check", action="store_true",
                    help="leave out what doctor.py checks now (installed, mount connected, imaging ready): quicker")
    ap.add_argument("--json", action="store_true", help="answer in JSON on stdout (see schemas/)")
    args = ap.parse_args()
    if args.confirm:
        done = interface.main("onboard", lambda: confirm(args.confirm), args.json)
        print(f"Kept: {done['meaning']}.")
        return 0
    if args.goal or args.experience or args.equipment:
        done = interface.main("onboard", lambda: tell(args.goal, args.experience, args.equipment), args.json)["about"]
        print("Kept: " + "; ".join(words.get(done[k], done[k]) for k, words in
                                   (("goal", GOALS), ("experience", EXPERIENCE), ("equipment", {})) if done[k]) + ".")
        return 0
    if args.json:
        interface.main("onboard", lambda: report(not args.no_check), True)
    data = report(not args.no_check)
    for s in data["steps"]:
        print(f"  {'✓' if s['done'] else '·'} {s['step']}: {s['detail']}" + (f" ({s['how_known']})" if s["done"] else ""))
    k = data["kit"]
    focuser = {True: "the motor focuser", False: "a focuser by hand", None: "focuser not known: ask"}[k["motor_focuser"]]
    print(f"\nKit{' (the example settings, not theirs yet)' if k['source'] == 'example' else ''}: the {k['camera']} "
          f"({'cooled' + (', kept cold by keeper.py' if k['keeper'] else ', not by keeper.py') if k['cooled'] else 'not cooled'}, "
          f"{'mono' if k['mono'] else 'colour'}), {'a' if k['filter_wheel'] else 'no'} filter wheel, {focuser}.")
    parts = data["software"]
    lacking = [s["name"] for s in parts["software"] if s["needed"] and s["state"] in ("missing", "too old")]
    print(f"\nSoftware: {parts['installed']} of {parts['of']} installed" + (f"; missing: {', '.join(lacking)}" if lacking else "")
          + (f". Next: {parts['command']}" if parts["command"] else "") + ". All of it: ./ty software.")
    outside = data["services"]
    waiting = [s["name"] for s in outside["services"] if s["next"] and s["account"] != "own"]
    print(f"Weather, accounts and messages: {outside['ready']} of {outside['of']} answering" + (f"; not yet: {', '.join(waiting)}" if waiting else "")
          + ". Each, and how to connect it: ./ty services.")
    if data["found"]["running"]:
        print(f"\nRunning now: {', '.join(data['found']['running'])}. It may be observing: open no camera, mount or "
              "focuser from here, and install nothing, until the person says it is free.")
    place = data["found"]["place"]
    if data["found"]["usb"] or data["found"]["ekos"] or place:
        print("\nFound here (not confirmed as theirs):")
    for d in data["found"]["usb"]:
        print(f"  USB: {d['kind']} ({d['name'] or 'no name'})")
    for p in data["found"]["ekos"]:
        print(f"  Ekos profile \"{p['profile']}\": " + ", ".join(f"{d['role']} {d['driver']}" for d in p["drivers"]))
        for t in p["trains"]:
            print(f"    {t['name']}: " + ("telescope not set (KStars's own sample)" if t["sample"] else
                                         f"{t['telescope']}, reducer {t['reducer']}")
                  + "".join(f", {t[k]}" for k in ("mount", "camera", "focuser", "filterwheel") if t[k]))
    if place:
        print(f"  KStars's observing place: {place['name'] or 'no name'}, {place['latitude']:.4f}, {place['longitude']:.4f} "
              "(it may be the nearest town in its list: ask)")
    asked = data["about"]
    print(f"\nWants: {GOALS.get(asked['goal'], 'not asked yet (--goal)')}. "
          f"Explain: {EXPERIENCE.get(asked['experience'], 'not asked yet (--experience)')}.\n"
          f"Says they have: {asked['equipment'] or 'not asked yet (--equipment)'}.")
    if data["next"]:
        print(f"\nNext: {data['next']['step']}. {data['next']['do']}")
    elif data["checked"]:
        print("\nEvery step is done.")
    else:
        print("\nNothing outstanding among these; installed, mount connected and imaging ready were not checked.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
