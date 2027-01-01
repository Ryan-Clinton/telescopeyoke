#!/usr/bin/env python3
"""What another program here already knows about a person's equipment, read
from its own files: KStars/Ekos, INDI, N.I.N.A. and PHD2.

    ./ty existing                    what each has kept
    ./ty existing --json

Someone whose telescope already works should not have to describe it again.
Only files are read: no program is asked, no device opened and nothing
changed. A file may be of another evening's equipment, so what it says is
offered to the person (./ty onboard), never taken as theirs. N.I.N.A.'s
profile can hold a key to a website: only the parts named here are read.
"""
import argparse
import json
import math
import os
import re
import sqlite3
import sys
import time
import xml.etree.ElementTree as ElementTree
from contextlib import closing
from pathlib import Path

import host
import interface

HOME = Path.home()
LOCAL = Path(os.environ.get("LOCALAPPDATA") or HOME / "AppData/Local")
# Each KStars there can be here: which it is, its equipment, its settings.
KSTARS = (("KDE's Flatpak", HOME / ".var/app/org.kde.kstars/data/kstars/userdb.sqlite", HOME / ".var/app/org.kde.kstars/config/kstarsrc"),
          ("the system's package", HOME / ".local/share/kstars/userdb.sqlite", HOME / ".config/kstarsrc"),
          ("Windows", LOCAL / "kstars/userdb.sqlite", LOCAL / "kstarsrc"))
INDI = HOME / ".indi"
NINA = LOCAL / "NINA/Profiles"
PHD2 = (HOME / "Documents/PHD2", HOME / "PHD2")
GUIDERS = {0: "Ekos's own", 1: "PHD2", 2: "LinGuider"}


def _number(text, least=None):
    """A finite number, or None; below `least` is a program's way of saying not set."""
    try:
        value = float(text)
    except (TypeError, ValueError):
        return None
    return value if math.isfinite(value) and (least is None or value >= least) else None


def _named(value):
    return None if value in (None, "", "--") else value


def indi_saved(device, folder=None):
    """{property: {element: text}} INDI saved for one device, or {}. Where a
    driver saved a property twice, the last stands, as it does when INDI loads it."""
    if not device:
        return {}
    try:
        root = ElementTree.parse((folder or INDI) / f"{device}_config.xml").getroot()
    except (OSError, ElementTree.ParseError):
        return {}
    return {v.get("name"): {e.get("name"): (e.text or "").strip() for e in v} for v in root}


def _indi_camera(device, folder):
    kept = indi_saved(device, folder)
    controls = {k.lower(): v for k, v in kept.get("CCD_CONTROLS", {}).items()}
    return {"gain": _number(kept.get("CCD_GAIN", {}).get("GAIN", controls.get("gain")), 0),
            "offset": _number(kept.get("CCD_OFFSET", {}).get("OFFSET", controls.get("offset")), 0)}


def _filters(wheel, rows, folder):
    """The wheel's filters in slot order: Ekos's table, with the focus offset
    and exposure it has for each, or else the names INDI saved."""
    if not wheel:
        return []
    mine = [r for r in rows if r.get("Vendor") == wheel and _named(r.get("Color"))]
    if mine:
        return [{"name": r["Color"], "focus_offset": r.get("Offset"), "exposure_s": r.get("Exposure")} for r in mine]
    names = indi_saved(wheel, folder).get("FILTER_NAME", {})
    slots = sorted(names, key=lambda k: int(re.sub(r"\D", "", k) or 0))
    return [{"name": names[k], "focus_offset": None, "exposure_s": None} for k in slots if names[k]]


def ekos_profiles(book, in_use=None, indi=None):
    """The equipment profiles in one KStars, each with its drivers and light
    paths, and whether it is the one Ekos was last left on. A profile of
    simulators only is left out, and a telescope that is KStars's own sample
    is said to be no one's: KStars puts one in every new profile."""
    out = []
    if not book.is_file():
        return out
    try:
        with closing(sqlite3.connect(f"{book.resolve().as_uri()}?mode=ro", uri=True, timeout=1)) as db:
            db.row_factory = sqlite3.Row
            tables = {r["name"] for r in db.execute("select name from sqlite_master where type = 'table'")}
            # opticaltrains came with KStars 3.6.1; without it the drivers still say something.
            rows = {t: [dict(r) for r in db.execute(f'select * from "{t}"')] if t in tables else []
                    for t in ("profile", "driver", "telescope", "opticaltrains", "opticaltrainsettings", "filter")}
    except (sqlite3.Error, OSError):        # KStars writing it, or damaged: not the same as having none
        return [{"profile": f"{book}: could not be read just now", "in_use": None, "drivers": [], "trains": [], "guiding": None, "elsewhere": None}]
    scopes = {}
    for s in rows["telescope"]:
        if s.get("Aperture") and s.get("FocalLength"):
            name = f"{s['Vendor']} {s['Model']} {s['FocalLength']:.0f}@F/{s['FocalLength'] / s['Aperture']:.1f}"
            scopes[name] = s
    capture = {}        # what the Capture tab was left at for each light path
    for r in rows["opticaltrainsettings"]:
        try:
            capture[r["opticaltrain"]] = json.loads(r["settings"]).get("0") or {}
        except (TypeError, ValueError, AttributeError):
            continue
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
            gear = {k: _named(t.get(k)) for k in ("mount", "camera", "focuser", "filterwheel", "rotator", "guider")}
            tab, saved = capture.get(t.get("id"), {}), _indi_camera(gear["camera"], indi)
            gain, offset = _number(tab.get("captureGainN"), 0), _number(tab.get("captureOffsetN"), 0)
            trains.append({"name": t["name"], "telescope": t.get("scope"), "sample": sample,
                           "aperture_mm": None if sample else scope.get("Aperture"),
                           "focal_length_mm": None if sample else scope.get("FocalLength"),
                           "reducer": t.get("reducer"), **gear,
                           "gain": saved["gain"] if gain is None else gain,
                           "offset": saved["offset"] if offset is None else offset,
                           # INDI's folder is one for the whole computer (KDE's Flatpak is let into it): not this KStars's own.
                           "from_indi": [k for k, own in (("gain", gain), ("offset", offset)) if own is None and saved[k] is not None],
                           "temperature_c": _number(tab.get("cameraTemperatureN"), -49),       # -50, the lowest it offers, is one never set
                           "filters": _filters(gear["filterwheel"], rows["filter"], indi)})
        host = _named(p.get("host"))
        out.append({"profile": p["name"], "in_use": p["name"] == in_use, "drivers": drivers, "trains": trains,
                    "guiding": GUIDERS.get(p.get("guidertype")),
                    "elsewhere": host if host not in (None, "localhost", "127.0.0.1", "::1") else None})
    return out


def _settings(file):
    """{(group, key): text} of one KStars settings file, or {}."""
    try:
        written = file.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return {}
    kept, group = {}, None
    for line in written:
        if line.startswith("["):
            group = line.strip().strip("[]")
        elif "=" in line:
            key, value = line.split("=", 1)
            kept[group, key.strip()] = value.strip()
    return kept


def _place(name, latitude, longitude):
    latitude, longitude = _number(latitude), _number(longitude)
    if latitude is None or longitude is None or abs(latitude) > 90 or abs(longitude) > 180:
        return None
    return {"name": name, "latitude": latitude, "longitude": longitude}


def ekos_place(kept):
    """The observing place set in KStars, or None. KStars leaves out what is
    still its own default, Greenwich, so neither figure means never set."""
    latitude, longitude = kept.get(("Location", "Latitude")), kept.get(("Location", "Longitude"))
    if latitude is None and longitude is None:
        return None
    return _place(kept.get(("Location", "CityName")), latitude or 51.468, longitude or 0)


def ekos_sensor(kept):
    """The sensor of the camera Ekos last worked out a field for, or None. It
    does not say which camera that was."""
    width, height, pixel = (_number(kept.get(("Scheduler", k)), 1e-6) for k in ("CameraWidth", "CameraHeight", "CameraPixelWidth"))
    if not (width and height and pixel):
        return None
    return {"width": int(width), "height": int(height), "pixel_size_um": round(pixel, 3)}


def ekos_skylines(book):
    """The skylines (artificial horizons) drawn in one KStars: name, points, in use."""
    out = []
    try:
        with closing(sqlite3.connect(f"{book.resolve().as_uri()}?mode=ro", uri=True, timeout=1)) as db:
            for table, label, enabled in db.execute("select name, label, enabled from horizons").fetchall():
                if re.fullmatch(r"\w+", table):
                    points, = db.execute(f'select count(*) from "{table}"').fetchone()
                    out.append({"name": label, "points": points, "in_use": bool(enabled)})
    except (sqlite3.Error, OSError):
        pass
    return out


def skyline_points(book, name=None):
    """(name, points) of the skyline in use in one KStars, or of the one named, as horizon.py keeps them. KStars draws a
    line from point to point as listed and nothing outside it, so one that does not go right round is open sky past its ends."""
    with closing(sqlite3.connect(f"{book.resolve().as_uri()}?mode=ro", uri=True, timeout=1)) as db:
        rows = [r for r in db.execute("select name, label, enabled from horizons") if re.fullmatch(r"\w+", r[0])]
        rows = [r for r in rows if (r[1] == name if name else r[2])]
        if len(rows) != 1:
            raise ValueError("no skyline of that name in KStars" if name else "no skyline is switched on in KStars" if not rows else
                             "more than one skyline is switched on in KStars: name one of " + ", ".join(r[1] for r in rows))
        drawn = db.execute(f'select Az, Alt from "{rows[0][0]}"').fetchall()
    if len(drawn) < 2:
        raise ValueError("that skyline has no line in it")
    line = [(float(drawn[0][0]), float(drawn[0][1]))]
    for az, alt in drawn[1:]:       # each bearing the short way from the last, so a line across north stays one line
        line.append((line[-1][0] + (float(az) - line[-1][0] + 180) % 360 - 180, float(alt)))
    line.sort()
    if line[-1][0] - line[0][0] < 350:
        line = [(line[0][0] - 0.1, 0.0), *line, (line[-1][0] + 0.1, 0.0)]
    tops = {}
    for az, alt in line:
        tops[round(az % 360, 1)] = max(alt, tops.get(round(az % 360, 1), 0.0))
    return rows[0][1], [{"az": az, "alt": alt} for az, alt in sorted(tops.items())]


def kstars(places=None, indi=None):
    """Each KStars here with something of the person's in it, kept apart: two
    can hold profiles of one name that differ, and only one is in use."""
    out = []
    for which, book, settings in KSTARS if places is None else places:
        kept = _settings(settings)
        entry = {"program": "KStars/Ekos", "which": which, "last_used": _day(book, settings),
                 "profiles": ekos_profiles(book, kept.get(("Ekos", "profile")), indi), "place": ekos_place(kept),
                 "sensor": ekos_sensor(kept), "skylines": ekos_skylines(book) if book.is_file() else []}
        if entry["profiles"] or entry["place"]:
            out.append(entry)
    return out


def _day(*files):
    times = [f.stat().st_mtime for f in files if f.is_file()]
    return time.strftime("%Y-%m-%d", time.localtime(max(times))) if times else None


def nina(folder=None):
    """N.I.N.A. in the shape of kstars(): its equipment profiles, the last
    used first and marked in use. Written from its source (NINA.Profile, December 2026); a device
    never chosen is left out, with the figures that would be its own defaults."""
    found, files = [], sorted((folder or NINA).glob("*.profile"))
    for file in files:
        try:
            root = ElementTree.parse(file).getroot()
        except (OSError, ElementTree.ParseError):
            continue

        def value(*path):
            here = root
            for name in path:
                here = next((c for c in here if c.tag.rsplit("}", 1)[-1] == name), None)
                if here is None:
                    return None
            return (here.text or "").strip() or None

        def device(part):
            ident = value(part, "Id")
            return None if ident in (None, "No_Device") else value(part, "LastDeviceName") or ident

        gear = {"mount": device("TelescopeSettings"), "camera": device("CameraSettings"),
                "focuser": device("FocuserSettings"), "filterwheel": device("FilterWheelSettings"),
                "rotator": device("RotatorSettings"), "guider": None}
        focal, ratio = _number(value("TelescopeSettings", "FocalLength"), 1), _number(value("TelescopeSettings", "FocalRatio"), 0.1)
        filters = []
        for wheel in root:
            if not wheel.tag.endswith("FilterWheelSettings"):
                continue
            for info in wheel.iter():
                parts = {c.tag.rsplit("}", 1)[-1].lstrip("_").lower(): c.text for c in info}
                if parts.get("name") and "position" in parts:
                    filters.append((_number(parts["position"]) or 0, {
                        "name": parts["name"], "focus_offset": _number(parts.get("focusoffset")),
                        "exposure_s": _number(parts.get("autofocusexposuretime"), 0)}))
        place = _place(value("AstrometrySettings", "Site"), value("AstrometrySettings", "Latitude"), value("AstrometrySettings", "Longitude"))
        guiding = value("GuiderSettings", "GuiderName")
        entry = {"profile": value("Name") or file.stem, "in_use": False,
                 "drivers": [{"role": role, "driver": name} for role, name in gear.items() if name],
                 "trains": [{"name": "Primary", "telescope": value("TelescopeSettings", "Name"), "sample": False,
                             "aperture_mm": round(focal / ratio, 1) if focal and ratio else None, "focal_length_mm": focal,
                             "reducer": None, **gear,        # its focal length is the one in use, a reducer included
                             "gain": _number(value("CameraSettings", "Gain"), 0),
                             "offset": _number(value("CameraSettings", "Offset"), 0),
                             "temperature_c": _number(value("CameraSettings", "Temperature")),
                             "pixel_size_um": _number(value("CameraSettings", "PixelSize"), 0.1) if gear["camera"] else None,
                             "filters": [f for _, f in sorted(filters, key=lambda f: f[0])] if gear["filterwheel"] else []}],
                 "guiding": None if guiding in (None, "No_Guider") else guiding.replace("_Single", ""), "elsewhere": None,
                 "place": place if place and (place["latitude"], place["longitude"]) != (0, 0) else None}
        if entry["drivers"] or focal:
            found.append((value("LastUsed") or "", entry))
    if not found:
        return []
    profiles = [entry for _, entry in sorted(found, key=lambda f: f[0], reverse=True)]
    profiles[0]["in_use"] = True
    places = [p.pop("place") for p in profiles]
    return [{"program": "N.I.N.A.", "which": "Windows", "last_used": _day(*files), "profiles": profiles, "place": places[0],
             "sensor": None, "skylines": []}]


def phd2_guiding(folders=None):
    """What PHD2 last guided with, from the newest guide log that says, or None."""
    logs = [log for folder in (PHD2 if folders is None else folders) for log in folder.glob("PHD2_GuideLog_*.txt")]
    for log in sorted(logs, key=lambda p: p.name, reverse=True)[:20]:
        try:
            text = log.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        begun = text.rfind("Guiding Begins")
        if begun < 0:
            continue
        head = text[begun:begun + 4000]

        def said(pattern):
            match = re.search(pattern, head, re.M)
            return match and match.group(1).strip()

        camera = said(r"^\s*Camera = ([^,\n]+)")
        if not camera or "Simulator" in camera:
            continue
        return {"program": "PHD2", "profile": said(r"^Equipment Profile = (.+)$"), "camera": camera,
                "mount": said(r"^\s*Mount = ([^,\n]+)"), "focal_length_mm": _number(said(r"Focal length = ([\d.]+)"), 1),
                "pixel_size_um": _number(said(r"pixel size = ([\d.]+)"), 0.1), "when": log.name[14:24]}
    return None


def report():
    return {"programs": kstars() + nina(), "guiding": phd2_guiding()}


NOTHING = {"programs": [], "guiding": None}


def differences(found, telescope, camera):
    """Where TelescopeYoke's own settings no longer say what the profile in
    use says (a telescope changed in Ekos and not here), in words. Nothing
    when it is not plain which profile is in use: that is asked, not guessed."""
    using = [(x, p) for x in found["programs"] for p in x["profiles"] if p["in_use"]]
    if len(using) != 1:
        return []
    program, profile = using[0]
    out = []
    lengths = {t["name"]: t["focal_length_mm"] * (t["reducer"] or 1) for t in profile["trains"] if t["focal_length_mm"]}
    ours = telescope.get("focal_length_mm")
    # A guide telescope is a light path too, so any that agrees will do. Within 3%: makers' figures are rounded.
    if lengths and ours and not any(abs(there / ours - 1) <= 0.03 for there in lengths.values()):
        out.append(f"focal length: {ours:g} mm here; {program['program']}'s profile \"{profile['profile']}\" has "
                   + ", ".join(f"{length:g} mm ({name})" for name, length in lengths.items()))
    pixels = [t["pixel_size_um"] for t in profile["trains"] if t.get("pixel_size_um")]
    sensor = program["sensor"]
    if sensor and camera.get("width") and (sensor["width"], sensor["height"]) != (camera["width"], camera["height"]):
        out.append(f"camera: {camera['width']} x {camera['height']} pixels here; {program['program']} last used one of {sensor['width']} x {sensor['height']}")
    elif pixels and camera.get("pixel_size_um") and not any(abs(p - camera["pixel_size_um"]) < 0.05 for p in pixels):
        out.append(f"camera: pixels of {camera['pixel_size_um']:g} µm here; {program['program']} has {pixels[0]:g} µm")
    return out


def nina_unopened(found, folder=None):
    """N.I.N.A. installed here and never opened: it has kept no profile, and is still what its person means to use."""
    if not host.WINDOWS or any(x["program"] == "N.I.N.A." for x in found["programs"]):
        return False
    return any(Path(folder or os.environ.get("ProgramFiles", r"C:\Program Files")).glob("N.I.N.A*/NINA.exe"))


def lines(found):
    """The report in words, one fact a line."""
    out = ["N.I.N.A. is installed and has no profile yet: open it once and choose your camera and mount in it, and they are read from there"] if nina_unopened(found) else []
    for x in found["programs"]:
        out.append(f"{x['program']} ({x['which']}), last used {x['last_used'] or 'not known'}")
        for p in x["profiles"]:
            out.append(f"  Profile \"{p['profile']}\"" + (", the one in use" if p["in_use"] else "") + (": " if p["drivers"] else "")
                       + ", ".join(f"{d['role']} {d['driver']}" for d in p["drivers"])
                       + (f"; guides with {p['guiding']}" if p["guiding"] else "")
                       + (f"; its devices are on another computer, {p['elsewhere']}" if p["elsewhere"] else ""))
            out += [f"    {t['name']}: {_light_path(t)}" for t in p["trains"]]
        if x["sensor"]:
            s = x["sensor"]
            out.append(f"  The last camera it worked out a field for: {s['width']} x {s['height']} pixels of {s['pixel_size_um']:g} µm (which camera, it does not say)")
        for k in x["skylines"]:
            out.append(f"  Skyline: {k['name']}, {k['points']} points" + (" (to plan by it: ./ty horizon --from-kstars)" if k["in_use"] else ", switched off"))
        if x["place"]:
            w = x["place"]
            out.append(f"  Observing place: {w['name'] or 'no name'}, {w['latitude']:.4f}, {w['longitude']:.4f} (it may be the nearest town: ask)")
    if len(found["programs"]) > 1:
        out.append("More than one of these is here: ask which they use. Do not mix what one says with another.")
    g = found["guiding"]
    if g:
        out.append(f"PHD2 last guided on {g['when']}: {g['camera']}"
                   + (f", {g['focal_length_mm']:g} mm focal length" if g["focal_length_mm"] else "")
                   + (f", pixels of {g['pixel_size_um']:g} µm" if g["pixel_size_um"] else ""))
    return out


def _light_path(t):
    size = " ".join(f"{t[k]:g} mm {what}" for k, what in (("aperture_mm", "aperture,"), ("focal_length_mm", "focal length")) if t[k])
    parts = ["telescope not set (KStars's own sample)" if t["sample"] else (t["telescope"] or "telescope") + (f" ({size})" if size else "")]
    if t["reducer"] and not t["sample"]:
        parts.append(f"reducer {t['reducer']:g}")
    parts += [t[k] for k in ("mount", "camera", "focuser", "filterwheel", "rotator") if t[k]]
    parts += [f"{words} {t[k]:g}" + (" (INDI's, shared by every KStars here)" if k in t.get("from_indi", ()) else "") for k, words in (("gain", "gain"), ("offset", "offset"), ("temperature_c", "cooled to"), ("pixel_size_um", "pixels of"))
              if t.get(k) is not None]
    if t["filters"]:
        parts.append("filters " + " ".join(f["name"] for f in t["filters"]))
    return ", ".join(parts)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--json", action="store_true", help="answer in JSON on stdout (see schemas/)")
    args = ap.parse_args()
    data = interface.main("existing", report, args.json)
    print("\n".join(lines(data)) or "No KStars/Ekos, N.I.N.A. or PHD2 has kept any equipment here.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
