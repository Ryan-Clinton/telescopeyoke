#!/usr/bin/env python3
"""The planner's skyline set against what a night's frames show.

    ./ty skylinecheck 2026-11-03            every session of that night (the evening's date)
    ./ty skylinecheck 2026-11-03 --json

For every frame of every session, where the target was (altitude and
bearing at the frame's time, from its catalogue or mosaic place: a GoTo
centres it by plate solve to within a fifth of a frame, about 0.13
degrees) and which of the planner's limits it was under, kept apart:

- clear: above every limit;
- margin: above the measured skyline but within its margin ([horizon]
  margin), so the planner counts it as down for image quality, not
  because anything is in the way;
- skyline: at or below the measured skyline itself, a physical obstruction
  if the skyline is right there;
- floor or blocked: under [horizon] min_altitude or a blocked direction.

With each, how many frames the run kept. Frames kept below the measured
skyline say the skyline is too high there; frames kept as well inside the
margin as in the clear say the margin cost them. It reads the frame logs,
the site and the skyline; it changes nothing, and the margin is the
person's setting.
"""
import argparse
from datetime import date

import config
import interface

CLASSES = ("clear", "margin", "skyline", "blocked", "floor")


def site_and_horizon(cfg=None):
    cfg = cfg or (config.load() if config.FILE.exists() else config.example())
    return cfg["site"], cfg["horizon"]


def limits_at(az, h):
    """(floor, blocked, skyline, skyline with its margin) in degrees at
    each bearing in `az` (a numpy array)."""
    import numpy as np
    import horizon
    floor = np.full_like(az, float(h["min_altitude"]))
    blocked = np.zeros_like(az)
    for b in h.get("blocked", []):
        lo, hi = b["from"] % 360, b["to"] % 360
        inside = (az >= lo) & (az <= hi) if lo <= hi else (az >= lo) | (az <= hi)
        blocked[inside] = np.maximum(blocked[inside], b["altitude"])
    skyline = h.get("skyline") or []
    raw = horizon.limit(skyline, az, 0.0) if skyline else np.zeros_like(az)
    padded = horizon.limit(skyline, az, h.get("margin", 0.0)) if skyline else np.zeros_like(az)
    return floor, blocked, raw, padded


def classify(alt, floor, blocked, raw, padded):
    """The limit a frame was under, as CLASSES names it: the strictest one
    it falls below, the measured skyline before its margin."""
    if alt <= floor:
        return "floor"
    if alt <= blocked:
        return "blocked"
    if alt <= raw:
        return "skyline"
    if alt <= padded:
        return "margin"
    return "clear"


def where(field, times, site):
    """(alt, az) arrays of a field's place at unix times, or None if it
    can't be found."""
    import numpy as np
    import astropy.units as u
    from astropy.coordinates import AltAz, EarthLocation, SkyCoord
    from astropy.time import Time
    import mount
    try:
        t = mount.find_target(field)
    except (Exception, interface.Refusal):
        return None
    loc = EarthLocation(lat=site["latitude"] * u.deg, lon=site["longitude"] * u.deg,
                        height=site.get("elevation_m", 0) * u.m)
    frame = AltAz(obstime=Time(np.asarray(times), format="unix"), location=loc)
    aa = SkyCoord(ra=t["ra"] * u.deg, dec=t["dec"] * u.deg).transform_to(frame)
    return aa.alt.deg, aa.az.deg


def check(evening, data=None, cfg=None):
    import history
    site, h = site_and_horizon(cfg)
    rows = [s for s in history.sessions(data=data) if s["night"] == evening.isoformat()]
    out = []
    for s in rows:
        frames = [f for f in s["log"] if isinstance(f.get("taken"), (int, float))]
        if not frames:
            continue
        pos = where(s["field"], [f["taken"] for f in frames], site)
        if pos is None:
            out.append({"field": s["field"], "session": s["folder"].name, "found": False})
            continue
        alt, az = pos
        floor, blocked, raw, padded = limits_at(az, h)
        counts = {c: {"frames": 0, "kept": 0} for c in CLASSES}
        for i, f in enumerate(frames):
            c = classify(alt[i], floor[i], blocked[i], raw[i], padded[i])
            counts[c]["frames"] += 1
            counts[c]["kept"] += bool(f.get("accepted"))
        out.append({"field": s["field"], "session": s["folder"].name, "found": True,
                    "alt": [round(float(alt.min()), 1), round(float(alt.max()), 1)],
                    "az": [round(float(az.min()), 1), round(float(az.max()), 1)],
                    "skyline_there": [round(float(raw.min()), 1), round(float(raw.max()), 1)],
                    "limits": counts, "verdict": verdict(counts)})
    totals = {c: {"frames": sum(r["limits"][c]["frames"] for r in out if r.get("found")),
                  "kept": sum(r["limits"][c]["kept"] for r in out if r.get("found"))} for c in CLASSES}
    return {"night": evening.isoformat(), "margin": h.get("margin", 0.0), "min_altitude": h["min_altitude"],
            "skyline_points": len(h.get("skyline") or []), "sessions": out, "totals": totals,
            "verdict": verdict(totals)}


SIGHTINGS = config.DATA / "cache" / "skyline-sightings.json"
CLEAR_STARS, GONE_STARS = 20, 8
CLOUD_LIKELY = 8.0      # degrees above the measured skyline past which a sighting is more likely cloud     # the one star rule (clouds.py --scores): 20 or more clear, under 8 cloud


def sightings(evening, data=None, cfg=None):
    """Where a target went behind something, from its own frames: the first
    frame after which the stars stay under GONE_STARS, following one with
    CLEAR_STARS or more, with the target's altitude and bearing then. A
    skyline point measured by the night's imaging itself (5 December 2026:
    M33 setting behind the house at about 221 degrees). Cloud looks the same,
    so each is a sighting for the survey to check, not a skyline point."""
    import history
    site, h = site_and_horizon(cfg)
    out = []
    for s in history.sessions(data=data):
        if s["night"] != evening.isoformat():
            continue
        frames = [f for f in s["log"] if isinstance(f.get("taken"), (int, float)) and f.get("stars") is not None]
        # Each edge of a stretch of two or more frames with the stars gone:
        # where it went (clear, then gone) and where it came back (gone, then
        # clear). A narrow thing in the way (a chimney, a roof's corner) is
        # passed behind and out again in one run: on 5 December 2026 the
        # skyline said M33 would go behind something at 215-224 degrees,
        # 66 up, from about 22:15 and come out about 22:36. Cloud passes
        # the same way, so each is a sighting to check, not a point.
        gone = [f["stars"] < GONE_STARS for f in frames]
        i = 1
        while i < len(frames):
            if gone[i] and not gone[i - 1] and frames[i - 1]["stars"] >= CLEAR_STARS:
                j = i
                while j < len(frames) and gone[j]:
                    j += 1
                if j - i >= 2:
                    edges = [("went", i - 1, i)] + ([("came back", j - 1, j)] if j < len(frames) else [])
                    for kind, before, after in edges:
                        pos = where(s["field"], [frames[before]["taken"], frames[after]["taken"]], site)
                        if pos is None:
                            continue
                        alt, az = pos
                        _, _, raw, _ = limits_at(az, h)
                        top = (float(alt[0]) + float(alt[1])) / 2
                        out.append({"field": s["field"], "session": s["folder"].name, "edge": kind,
                                    "taken": frames[after]["taken"], "az": round(float(az[1]), 1),
                                    "alt": round(top, 1), "between": [round(float(alt[0]), 1), round(float(alt[1]), 1)],
                                    "skyline_there": round(float(raw[1]), 1),
                                    "difference": round(top - float(raw[1]), 1),
                                    # Far above the measured skyline is more
                                    # likely cloud (19 November 2026: 20 degrees).
                                    "likely": "cloud" if top - float(raw[1]) > CLOUD_LIKELY else "skyline",
                                    "stars": [frames[before]["stars"], frames[after]["stars"]]})
                i = j
            i += 1
    return out


def keep_sightings(found):
    """Added to cache/skyline-sightings.json, one per session."""
    import records

    def add(rows):
        have = {(r["session"], r.get("edge"), r["taken"]) for r in rows}
        rows.extend(r for r in found if (r["session"], r.get("edge"), r["taken"]) not in have)
    return records.change(SIGHTINGS, add, empty=[])[0]


def share(c):
    return c["kept"] / c["frames"] if c["frames"] else None


def verdict(counts):
    """What the frames say about the limits, in words."""
    said = []
    if not any(c["frames"] for c in counts.values()):
        return "no frames that night to check it by"
    sky, margin, clear = (counts[k] for k in ("skyline", "margin", "clear"))
    if sky["frames"]:
        if sky["kept"]:
            said.append(f"{sky['kept']} of {sky['frames']} frames kept at or below the measured skyline: "
                        "it is too high there, or the target was off its centre")
        else:
            said.append(f"none of {sky['frames']} frames at or below the measured skyline kept: it holds")
    if margin["frames"]:
        m, c = share(margin), share(clear)
        if c is not None and m is not None and m >= c - 0.1:
            said.append(f"{margin['kept']} of {margin['frames']} frames inside the margin kept, as well as in the "
                        f"clear ({100 * c:.0f}%): the margin cost these frames nothing in quality")
        else:
            said.append(f"{margin['kept']} of {margin['frames']} frames inside the margin kept"
                        + (f", against {100 * c:.0f}% in the clear" if c is not None else ""))
    for kind, limit in (("floor", "the lowest height set"), ("blocked", "a direction set as blocked")):
        if (low := counts.get(kind, {"frames": 0}))["frames"]:
            said.append(f"{low['frames']} frames under {limit}, {low['kept']} of them kept")
    return "; ".join(said) or "every frame clear of every limit"


def run(args, say=print):
    if getattr(args, "sightings", False):
        found = sightings(date.fromisoformat(args.night))
        for r in found:
            say(f"  {r['field']} {r['session'][9:13]} {r['edge']}: stars {r['stars'][0]} -> {r['stars'][1]} at bearing "
                f"{r['az']}, {r['alt']} up (between {r['between'][0]} and {r['between'][1]}); the measured skyline there is "
                f"{r['skyline_there']}, so it is {abs(r['difference']):.1f} deg "
                f"{'higher' if r['difference'] > 0 else 'lower'} than measured; likely {r['likely']}")
        if not found:
            say("No target went from clear to gone in that night's frames.")
        keep_sightings(found)
        return {"sightings": found}
    result = check(date.fromisoformat(args.night))
    say(f"Night of {result['night']}: margin {result['margin']:g} degrees above {result['skyline_points']} "
        f"measured skyline points, lowest altitude {result['min_altitude']:g}")
    for r in result["sessions"]:
        if not r["found"]:
            say(f"  {r['field']} {r['session'][9:13]}: not in the catalogue")
            continue
        parts = ", ".join(f"{c} {v['kept']}/{v['frames']}" for c, v in r["limits"].items() if v["frames"])
        say(f"  {r['field']} {r['session'][9:13]}: alt {r['alt'][0]}-{r['alt'][1]}, az {r['az'][0]}-{r['az'][1]}, "
            f"skyline {r['skyline_there'][0]}-{r['skyline_there'][1]}; kept/frames {parts}")
    if not result["skyline_points"]:
        result["verdict"] = "no skyline has been measured here, so only the lowest altitude was checked: " + result["verdict"]
    say(f"All: {result['verdict']}")
    return result


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("night", help="the evening's date (YYYY-MM-DD)")
    ap.add_argument("--json", action="store_true", help="answer in JSON")
    ap.add_argument("--sightings", action="store_true",
                    help="where each target went behind something, from its frames' stars; kept for the survey")
    args = ap.parse_args()
    interface.main("skylinecheck", lambda: run(args), args.json)


if __name__ == "__main__":
    main()
