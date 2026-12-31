#!/usr/bin/env python3
"""A watch on a star that dims without warning, Tabby's star first: a short
look on any clear night, measured against the stars round it, and a
warning when it is fainter than usual.

    ./ty starwatch tabby --plan          what it would do; moves nothing
    ./ty starwatch tabby                 point, image for 10 minutes, measure, and say if it is dipping
    ./ty starwatch tabby --measure frames/Tabby/20261020-193000    a night already taken
    ./ty starwatch tabby --history       every night measured so far
    ./ty starwatch tabby --colour        5 minutes each in B and R, each against its own nights

KIC 8462852 (Tabby's star, or Boyajian's star, V 11.7 in Cygnus) dimmed by
up to 22% in irregular dips of days in the Kepler spacecraft's four years
of pictures, found by volunteers in 2015; nobody has fully explained it.
Amateurs watch it for the AAVSO because its dips come without warning, and
the first to see one lets the big telescopes take its spectrum while it
lasts: in 2017 that is how the dips named Elsie, Celeste, Skara Brae and
Angkor were caught.

`starwatch.py NAME` keeps the star by name (cache/transients.json, so
./ty mount goto Tabby knows it), runs the patrol on it (patrol.py, with
every check it makes: the motion lock first) for --minutes, then measures
it (in programmes/NAME.toml's 4 s frames, short enough not to fill the
camera's wells on a star of G 11.8) as variables.py measures every star: batches of --bin frames, each put
on Gaia's scale by the other stars in the picture. The night's median goes
into frames/FIELD/starwatch.json beside the nights before; once there are
BASELINE_NIGHTS of them, a night WARN magnitudes or more fainter than
their median, and well outside its own scatter, is called a dip. Only
nights of the same camera and filter are compared. The brightness is that
camera's instrumental band put on Gaia's G scale, so it compares night with
night in that band here, not with V-band reports elsewhere. Reporting a dip (AAVSO's
forum, its observation upload) is a person's decision.
"""
import argparse
import json
import math
import os
import sys
import time
from pathlib import Path

import numpy as np

import config
import interface
import jobs
import records
from tylib.watchedstars import STARS

MINUTES = 10.0
BIN = 10
TRANSIT_DEPTH = 0.012    # mag: the proposed companion's 1.1% transit (programmes/tabby.toml)
COLOUR_BANDS = ("B", "R")
COLOUR_MINUTES = 5.0     # each band; 30 batches' worth of 4 s frames between them
BRIGHTEST = 10.5         # G: trusted in its programme's 4 s frames (16 s ones fill the wells near G 13)
WARN = 0.03              # magnitudes fainter than usual that make a dip
BASELINE_NIGHTS = 3      # nights measured before a usual level is trusted
QUALIFY_NIGHTS = 10      # separate nights before the transit gate gives a verdict (docs/tabby-flagship.md, 3)
WITHIN = 5.0             # arcseconds from the star's place to a measured star
# The pre-registered plan for the proposed transit (docs/tabby-plan.md).
PRIMARY = ("183m", "L")  # the one camera and band that can answer it
MIN_BATCHES = 5          # a look with fewer is left out
HALF_TRANSIT_D = 21 / 48 # the windows bound the transit's middle; it runs this far either side
STRETCH_GAP_D = 0.25     # looks further apart than this are separate stretches
BASELINE_LOW, BASELINE_HIGH = 25.0, 45.0   # degrees: the altitude the window nights are seen at
DARK_SUN = -12.0         # degrees: the Sun below this for a usable hour


def star(key):
    found = STARS.get(key.lower())
    if found is None:
        raise interface.Refusal("TARGET_UNKNOWN", f"No watched star '{key}': {', '.join(STARS)}.")
    return found


def record_path(s):
    import stacking
    return config.DATA / "frames" / stacking.folder_name(s["name"]) / "starwatch.json"


def history(s):
    path = record_path(s)
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"star": s["id"], "nights": []}


def session_band(session):
    """The camera and filter a session was taken with, from its own frames."""
    import filters
    import stacking
    from astropy.io import fits
    lights = sorted(session.glob("light-*.fits"))
    try:
        header = stacking.load_light(lights[0])[1] if lights else fits.getheader(session / "final.fits")
    except (OSError, IndexError, ValueError) as why:
        # An unknown band must not join any night's baseline.
        raise interface.Refusal("NO_SESSION", f"Cannot read the camera and filter of {session.name}: {why}") from None
    camera, name = filters.band_key(header)
    return {"camera": camera, "filter": name, "band": filters.band(header)}


def series(night):
    """Which nights can be compared. One kept with no camera is the 183C's,
    unfiltered: every night before 21 November 2026."""
    return night.get("camera") or config.LEGACY_CAMERA, night.get("filter") or None


def scale(night):
    return f"{night['band']}, on Gaia's G scale," if night.get("band") else "G"


def stands(night):
    """Whether a kept measurement may be relied on. One marked (`--mark`, or
    measured on a flat at another gain) stays in the record and the files,
    with its reason, and enters no baseline, verdict, gate or colour."""
    return not night.get("unvalidated")


def usual_level(levels):
    """(the usual level, how far it wanders). The plain standard deviation as
    well as the median deviation: with few nights the median deviation can
    read 0 beside one night 70 mmag off."""
    levels = np.asarray(levels, float)
    usual = float(np.median(levels))
    mad = 1.4826 * float(np.median(np.abs(levels - usual)))
    return usual, max(mad, float(np.std(levels, ddof=1)) if len(levels) > 1 else 0.0)


def evening(look):
    """The night a look belongs to: JD turns at noon."""
    return int(look["jd"]) if look.get("jd") is not None else look["session"]


def by_night(looks, what="mag"):
    """One level a night, not a look: two looks one evening share its sky and
    calibration."""
    nights = {}
    for n in looks:
        nights.setdefault(evening(n), []).append(n[what])
    return [float(np.median(m)) for m in nights.values()]


def judge_night(nights, latest):
    """How the latest night compares with the usual level of the others
    taken with the same camera and filter."""
    # One level a night, and never the night being judged, however many looks it had.
    others = [n for n in nights if n["session"] != latest["session"] and series(n) == series(latest)
              and stands(n) and evening(n) != evening(latest)]
    before = by_night(others)
    if len(before) < BASELINE_NIGHTS:
        return {"baseline": None, "dimmer": None, "dipping": False,
                "why": f"{len(before)} other night(s) measured with this camera and filter; "
                       f"a usual level needs {BASELINE_NIGHTS}"}
    usual, spread = usual_level(before)
    error = latest["scatter"] / math.sqrt(max(latest["points"], 1))
    dimmer = latest["mag"] - usual
    dipping = dimmer >= WARN and dimmer >= 3 * math.hypot(error, spread)
    why = (f"{dimmer:+.3f} mag against the usual {usual:.3f} (night-to-night spread {spread:.3f}, "
           f"tonight's error {error:.3f})")
    # A dip is the star's alone: not on a night whose check stars were unsteady or moved with it.
    doubt = None
    if not stands(latest):
        doubt = f"the measurement does not stand ({latest['unvalidated']})"
    elif latest.get("check_scatter") is None or latest.get("check_level") is None:
        doubt = "no check star was measured, so the star's own change cannot be told from the measurement's"
    elif latest["check_scatter"] >= WARN:
        doubt = f"the check stars scattered {latest['check_scatter']:.3f} mag that night"
    levels = by_night([n for n in others if n.get("check_level") is not None], "check_level")
    if doubt is None and latest.get("check_level") is not None and len(levels) >= BASELINE_NIGHTS:
        moved = latest["check_level"] - float(np.median(levels))
        if abs(moved) >= WARN / 2:
            doubt = f"the check stars moved {moved:+.3f} mag themselves"
    if dipping and doubt:
        dipping, why = False, f"{why}; not called a dip: {doubt}"
    return {"baseline": round(usual, 3), "dimmer": round(dimmer, 3), "dipping": bool(dipping),
            "uncertainty": round(math.hypot(error, spread), 4), "why": why}


def colour_change(nights, blue="B", red="R"):
    """Whether the blue band has dimmed more than the red on the same night,
    each against its own usual level. Positive: redder than usual. A colour
    change is evidence about what is in the way, not an answer."""
    def last(band):
        found = [n for n in nights if n.get("filter") == band and stands(n)]
        return found[-1] if found else None
    b, r = last(blue), last(red)
    if b is None or r is None:
        return {"change": None, "why": f"no {blue if b is None else red} night measured yet"}
    if b.get("jd") is None or r.get("jd") is None or abs(b["jd"] - r["jd"]) > 0.5:
        return {"change": None, "why": f"the latest {blue} and {red} are not from the same night"}
    jb, jr = judge_night(nights, b), judge_night(nights, r)
    if jb["dimmer"] is None or jr["dimmer"] is None:
        return {"change": None, "why": f"{blue} and {red} each need {BASELINE_NIGHTS} earlier nights for a usual level"}
    change = jb["dimmer"] - jr["dimmer"]
    error = math.hypot(jb["uncertainty"], jr["uncertainty"])
    return {"change": round(change, 3), "uncertainty": round(error, 4), "significant": bool(abs(change) >= 3 * error),
            "why": f"{blue} {jb['dimmer']:+.3f}, {red} {jr['dimmer']:+.3f}: {blue}-{red} {change:+.3f} ± {error:.3f} mag"}


def in_window(jd, windows):
    """Whether a transit could be under way at `jd`. The paper's windows bound
    the transit's middle (T0 + 2P), so it can run half its length past each."""
    return any(a - HALF_TRANSIT_D <= jd <= b + HALF_TRANSIT_D for a, b in windows)


def left_out(night, nights, windows=()):
    """Why the plan leaves this look out (docs/tabby-plan.md), or None. The
    check stars' usual level comes from nights outside the windows only, so a
    window night cannot move the yardstick it is judged by."""
    if not stands(night):
        return f"does not stand: {night['unvalidated']}"
    if night["points"] < MIN_BATCHES:
        return f"{night['points']} batches, fewer than {MIN_BATCHES}"
    if night.get("check_scatter") is None:
        return "check stars not measured: its precision unverified"
    if night.get("check_scatter") is not None and night["check_scatter"] >= WARN:
        return f"check stars scattered {night['check_scatter']:.3f} mag"
    levels = by_night([n for n in nights if evening(n) != evening(night) and series(n) == series(night) and stands(n)
                       and n.get("check_level") is not None and n.get("jd") is not None
                       and not in_window(n["jd"], windows)], "check_level")
    if night.get("check_level") is not None and len(levels) >= BASELINE_NIGHTS:
        moved = night["check_level"] - float(np.median(levels))
        if abs(moved) >= WARN / 2:
            return f"check stars moved {moved:+.3f} mag"
    return None


def matched(n):
    """Whether a look was taken at the altitude the window nights are seen at
    (BASELINE_LOW-BASELINE_HIGH): a higher one sees less air, and its level
    is not the window nights' (docs/tabby-plan.md)."""
    up = n.get("altitude")
    if up is None and n.get("jd") is not None:
        up = altitude(star("tabby"), n["jd"])
    return up is not None and BASELINE_LOW <= up <= BASELINE_HIGH


def primary_looks(nights, windows=()):
    """(looks that count, inside the windows; outside them): the plan's band
    only, and outside them only those at the window nights' altitude
    (matched): until 2 December 2026 any altitude counted, against the
    plan's own rule."""
    used = [n for n in nights if series(n) == PRIMARY and n.get("jd") is not None
            and left_out(n, nights, windows) is None]
    return ([n for n in used if in_window(n["jd"], windows)],
            [n for n in used if not in_window(n["jd"], windows) and matched(n)])


def look_error(looks):
    return float(np.median([n["scatter"] / math.sqrt(max(n["points"], 1)) for n in looks]))


def transit_reach(nights, depth=TRANSIT_DEPTH, windows=()):
    """The plan's gate: whether the L baseline, outside every window, is steady
    enough to see the proposed transit at three sigma."""
    _, same = primary_looks(nights, windows)
    label = f"{PRIMARY[0]}, {PRIMARY[1]}"
    levels = by_night(same)
    if len(levels) < BASELINE_NIGHTS:
        return {"can_see": None, "nights": len(levels),
                "why": f"{label}: {len(levels)} baseline night(s), {BASELINE_NIGHTS} needed to measure the spread"}
    _, spread = usual_level(levels)
    noise = math.hypot(spread, look_error(same))
    if len(levels) < QUALIFY_NIGHTS:
        return {"can_see": None, "nights": len(levels), "noise": round(noise, 4),
                "why": f"{label}: preliminary, {len(levels)} of {QUALIFY_NIGHTS} nights; night-to-night noise so far "
                       f"{noise:.4f} mag against {depth / 3:.4f} needed"}
    return {"can_see": bool(depth >= 3 * noise), "nights": len(levels), "noise": round(noise, 4),
            "why": f"{label}: {len(levels)} baseline nights, noise {noise:.4f} mag; a {depth:.3f} mag transit needs "
                   f"{depth / 3:.4f} or better"}


def judge_stretch(looks, outside, depth=TRANSIT_DEPTH):
    """One stretch of looks against the baseline, by the plan's table."""
    usual, spread = usual_level(by_night(outside))         # the gate's own figures (transit_reach)
    change = float(np.median([n["mag"] for n in looks])) - usual
    error = math.hypot(spread, look_error(looks))
    if change >= depth / 2 and change >= 3 * error:
        outcome = "consistent"
    elif change + 2 * error < depth:
        outcome = "excluded"
    else:
        outcome = "inconclusive"
    return {"outcome": outcome, "looks": len(looks), "first_jd": min(n["jd"] for n in looks),
            "last_jd": max(n["jd"] for n in looks), "change": round(change, 4), "uncertainty": round(error, 4)}


def transit_window(nights, windows, depth=TRANSIT_DEPTH):
    """L looks in the proposed transit's windows, each stretch judged on its
    own because a transit may cover only some. With the gate not passed no
    figure from a window is given. "Consistent" is never a detection: 2.3
    sigma is all the proposal has, and one site sees part of a 21-hour event."""
    inside, outside = primary_looks(nights, windows)
    gate = transit_reach(nights, depth, windows)
    if not gate["can_see"]:
        return {"seen": None, "outcome": "not testable", "inside": len(inside), "outside": len(outside),
                "why": f"not testable: the gate has not passed ({gate['why']})"}
    if not inside:
        return {"seen": None, "outcome": "no data", "inside": 0, "outside": len(outside),
                "why": "the gate has passed; no usable look in a window yet"}
    inside.sort(key=lambda n: n["jd"])
    groups = [[inside[0]]]
    for n in inside[1:]:
        if n["jd"] - groups[-1][-1]["jd"] > STRETCH_GAP_D:
            groups.append([])
        groups[-1].append(n)
    stretches = [judge_stretch(g, outside, depth) for g in groups]
    outcomes = {s["outcome"] for s in stretches}
    outcome = ("consistent" if "consistent" in outcomes else "excluded" if outcomes == {"excluded"}
               else "inconclusive")
    words = {"consistent": "consistent with a transit in at least one stretch (not a detection)",
             "excluded": "excluded for the hours covered", "inconclusive": "inconclusive"}
    return {"seen": outcome == "consistent", "outcome": outcome, "inside": len(inside), "outside": len(outside),
            "stretches": stretches, "why": f"{words[outcome]}: {len(stretches)} stretch(es), {len(inside)} looks, "
                                           f"against {len(outside)} baseline looks"}


def plant(nights, windows, depth=TRANSIT_DEPTH):
    """Can the judging recover the transit? Each baseline look in turn is made
    `depth` fainter, batch by batch, and judged against the others; unchanged,
    the same looks show how often nothing is called something."""
    _, outside = primary_looks(nights, windows)
    if len(outside) < BASELINE_NIGHTS + 1:
        return {"recovered": None, "looks": len(outside),
                "why": f"{len(outside)} baseline look(s); planting needs {BASELINE_NIGHTS + 1}"}
    recovered = false = 0
    for n in outside:
        others = [x for x in outside if x is not n]
        faint = dict(n, mag=float(np.median(np.array(n["batches"]) + depth)))
        recovered += judge_stretch([faint], others, depth)["outcome"] == "consistent"
        false += judge_stretch([n], others, depth)["outcome"] == "consistent"
    return {"recovered": recovered, "false_alarms": false, "looks": len(outside),
            "why": f"a {depth:.3f} mag dip planted in each of {len(outside)} baseline looks: {recovered} recovered; "
                   f"{false} of the same looks unchanged were called consistent"}


def altitude(s, jd):
    """The star's altitude at `jd`, degrees. Kept private: with its time it
    helps place the site, so an export says only whether it met the rule."""
    import astropy.units as u
    from astropy.coordinates import AltAz, EarthLocation, SkyCoord
    from astropy.time import Time
    site = config.load()["site"]
    place = EarthLocation(lat=site["latitude"] * u.deg, lon=site["longitude"] * u.deg)
    frame = AltAz(obstime=Time(jd, format="jd"), location=place)
    return float(SkyCoord(s["ra"] * u.deg, s["dec"] * u.deg).transform_to(frame).alt.deg)


def usable_hours(s, windows):
    """The hours a transit could be seen from here: the Sun below -12°, the
    star at the mount's 20° or higher and inside its meridian limit. UT, each
    stretch trimmed inward to whole quarter hours, as the public plan gives."""
    import astropy.units as u
    from astropy.coordinates import AltAz, EarthLocation, SkyCoord, get_body
    from astropy.time import Time
    from mount import MIN_ALTITUDE, max_hour_angle
    site = config.load()["site"]
    place = EarthLocation(lat=site["latitude"] * u.deg, lon=site["longitude"] * u.deg)
    target = SkyCoord(s["ra"] * u.deg, s["dec"] * u.deg)
    answer = []
    for a, b in windows:
        start = a - HALF_TRANSIT_D
        times = Time(start + np.arange(0, b + HALF_TRANSIT_D - start, 5 / 1440), format="jd", scale="tdb").utc
        frame = AltAz(obstime=times, location=place)
        sun = get_body("sun", times, place).transform_to(frame).alt.deg
        alt = target.transform_to(frame).alt.deg
        hour = (times.sidereal_time("apparent", longitude=place.lon).hour - s["ra"] / 15 + 12) % 24 - 12
        good = (sun < DARK_SUN) & (alt >= MIN_ALTITUDE) & (np.abs(hour) <= max_hour_angle())
        edges = np.flatnonzero(np.diff(np.concatenate([[0], good.astype(int), [0]])))
        stretches = []
        for i, j in zip(edges[::2], edges[1::2]):
            first = math.ceil(times[i].unix / 900) * 900
            last = math.floor(times[j - 1].unix / 900) * 900
            if last > first:
                stretches.append({"from": time.strftime("%d %b %H:%M", time.gmtime(first)),
                                  "to": time.strftime("%d %b %H:%M", time.gmtime(last)),
                                  "hours": round((last - first) / 3600, 2)})
        answer.append({"window": [a, b], "stretches": stretches,
                       "hours": round(sum(x["hours"] for x in stretches), 2)})
    return answer


def export(s, folder, windows):
    """looks.csv, batches.csv and manifest.json as the site's posting rules
    ask (~/.cache/posting-tabby.md): only the agreed columns, so no altitude
    or position goes out with a look's time. Writes locally and sends nothing."""
    import csv
    import hashlib
    nights = history(s)["nights"]
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    with open(folder / "looks.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["session", "jd", "band", "mag", "batches", "scatter", "check_scatter", "check_level", "used",
                    "reason", "baseline_altitude"])
        for n in nights:
            if series(n) == PRIMARY or n.get("camera") == PRIMARY[0]:
                reason = left_out(n, nights, windows)
            else:
                reason = "taken with the 183C, not part of this plan"
            height = ""
            if series(n) == PRIMARY and n.get("jd") is not None and not in_window(n["jd"], windows):
                up = n.get("altitude")
                up = altitude(s, n["jd"]) if up is None else up
                height = "yes" if BASELINE_LOW <= up <= BASELINE_HIGH else "no"
            w.writerow([n["session"], n.get("jd", ""), n.get("filter") or "unfiltered", n["mag"], n["points"],
                        n["scatter"], "" if n.get("check_scatter") is None else n["check_scatter"],
                        "" if n.get("check_level") is None else n["check_level"], "no" if reason else "yes",
                        reason or "", height])
    with open(folder / "batches.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["session", "batch", "mag"])
        for n in nights:
            w.writerows([n["session"], i + 1, m] for i, m in enumerate(n.get("batches", [])))
    made = records.provenance()
    files = {name: hashlib.sha256((folder / name).read_bytes()).hexdigest() for name in ("looks.csv", "batches.csv")}
    (folder / "manifest.json").write_text(json.dumps(
        {"files": files, "provenance": {"version": made["telescopeyoke"], "commit": (made["git_commit"] or "")[:12],
                                        "python": made["python"], "libraries": made["libraries"],
                                        "uncommitted_changes": made["uncommitted_changes"]}}, indent=1) + "\n",
        encoding="utf-8")
    measured = history(s).get("provenance", {})
    ready = made["uncommitted_changes"] is False and measured.get("uncommitted_changes") is False
    return {"folder": str(folder), "looks": len(nights), "ready_to_post": ready,
            "why": "ready" if ready else "not ready to post: the code or the kept measurements have uncommitted "
                                         "changes, so measure again from a clean commit first"}


def check_stars(n, j):
    """How up to 10 stars of about the target's brightness behaved that night:
    (their typical scatter, their typical level against Gaia), so a noisy
    night or a shifted scale is told from a change in the star."""
    stars, mags = np.asarray(n["stars"]), np.asarray(n["mags"])
    if n.get("checks") and n.get("target") == j:
        # Held out of the scale's fit with the target (variables.night): an
        # independent test of it, not stars the fit was made to agree with.
        near = list(n["checks"])
    else:
        near = np.argsort(np.abs(stars[:, 2] - stars[j, 2]))
        near = [i for i in near if i != j and np.isfinite(mags[:, i]).sum() >= 3][:10]
    if not near:
        return None, None
    return (round(float(np.median([np.nanstd(mags[:, i], ddof=1) for i in near])), 4),
            round(float(np.median([np.nanmedian(mags[:, i]) - stars[i, 2] for i in near])), 4))


def compare(key, session, size=BIN, say=print):
    """One night measured four ways, to tell a change in calibration from a
    change in frames (2 December 2026: 22 November's L moved 38 mmag when
    measured again): the frames the quality pass kept or every frame, each
    with the target and its checks in the Gaia fit or held out of it.
    Both frame sets are read through links made afresh in cache/compare/,
    so nothing in the session is written or replaced; the two calibrations
    of one frame set share its measurement (variables.measured)."""
    import shutil
    import variables
    import vet
    s = star(key)
    session = Path(session)
    base = Path(config.DATA) / "cache" / "compare" / session.name
    shutil.rmtree(base, ignore_errors=True)          # no stale links from an earlier run
    kept_names = {f.name for f in vet.restack_frames(session)}
    sets = {}
    for frames in ("kept", "every"):
        where = base / frames
        where.mkdir(parents=True)
        for f in sorted(session.glob("light-*.fits")):
            if frames == "every" or f.name in kept_names:
                (where / f.name).symlink_to(f.resolve())
        for n in ("session.json", "frames.json", "frames.jsonl"):
            if (session / n).exists():
                (where / n).symlink_to((session / n).resolve())
        sets[frames] = where
    rows = []
    ways = [(frames, cal, hold) for frames in sets
            for cal, hold in (("in the fit", None), ("held out", (s["ra"], s["dec"], WITHIN)))]
    for i, (frames, cal, hold) in enumerate(ways):
        where = sets[frames]
        say(f"{session.name}: {frames} frames, target and checks {cal} ({i + 1} of {len(ways)})")
        n = variables.night(where, s["name"], size, say, brightest=BRIGHTEST, hold=hold)
        st = np.asarray(n["stars"])
        near = vet.separation(s["ra"], s["dec"], st[:, 0], st[:, 1])
        j = int(np.argmin(near))
        if near[j] > WITHIN:
            raise interface.Refusal("NO_SESSION", f"{s['id']} is not among the stars measured ({near[j]:.0f}\" away).")
        m = np.asarray(n["mags"])[:, j]
        m = m[np.isfinite(m)]
        sd = float(np.std(m, ddof=1))
        row = {"frames": frames, "frame_count": len(vet.restack_frames(where)), "calibration": cal,
               "mag": round(float(np.median(m)), 4), "batch_scatter": round(sd, 4),
               # the median's own error, for batches that scatter as noise does
               "error": round(1.2533 * sd / np.sqrt(len(m)), 4), "batches": len(m)}
        rows.append(row)
        say(f"  {row['mag']:.4f} ± {row['error']:.4f} (batches scatter {sd:.4f}, {row['batches']} of "
            f"{row['frame_count']} frames)")
    return {"session": session.name, "star": s["id"], "name": s["name"], "ways": rows, "kind": "compared"}


def flat_at_another_gain(session):
    import stacking
    lights = sorted(Path(session).glob("light-*.fits"))
    if not lights:
        return False
    head = stacking.load_light(lights[0])[1]
    return bool(getattr(stacking.Calibration(float(head.get("EXPTIME", 0)), int(float(head.get("GAIN", 0))), head),
                        "flat_other_gain", False))


def mark(key, session, why, say=print):
    """Say a kept measurement does not stand, and why; an empty `why` lifts
    it. The figures stay. Measuring the session again makes a new entry."""
    s = star(key)
    record = history(s)
    found = [n for n in record["nights"] if n["session"] == session]
    if not found:
        raise interface.Refusal("NO_SESSION", f"{s['id']} has no measurement of {session} kept.")
    if why.strip():
        found[0]["unvalidated"] = why.strip()
    else:
        found[0].pop("unvalidated", None)
    records.write(record_path(s), record, stamp=True)
    say(f"{session}: " + (f"does not stand: {why.strip()}" if why.strip() else "stands"))
    return {"star": s["id"], "name": s["name"], "night": found[0], "kind": "measured"}


def points_of(session, size=BIN):
    """The frames in each point: `size`, or fewer for a look too short to give MIN_BATCHES of those, and never under two."""
    import vet
    frames = len(vet.restack_frames(Path(session)))
    return size if frames >= MIN_BATCHES * size else max(2, frames // MIN_BATCHES)


def measure(key, session, size=BIN, say=print, night=None):
    """The star in one night's frames, added to its record. A short look (points_of) is measured too, and kept out of every baseline: its points
    are noisier than the ones it would be set beside."""
    import variables
    import vet
    s = star(key)
    session = Path(session)
    usual, size = size, size if night else points_of(session, size)
    short = f"a short look: {size} frames in each point, not {usual}" if size < usual else None
    n = night or variables.night(session, s["name"], size, say, brightest=BRIGHTEST,
                                 hold=(s["ra"], s["dec"], WITHIN))
    stars = np.asarray(n["stars"])
    if not len(stars):
        raise interface.Refusal("NO_SESSION", f"No star measured in {session.name}.")
    near = vet.separation(s["ra"], s["dec"], stars[:, 0], stars[:, 1])
    j = int(np.argmin(near))
    if near[j] > WITHIN:
        raise interface.Refusal("NO_SESSION", f"{s['id']} is not among the stars measured in {session.name} (nearest "
                                              f"{near[j]:.0f}\" away): outside the picture, too bright or crowded.")
    mags = np.asarray(n["mags"], float)[:, j]
    seen = np.isfinite(mags)
    jd = [t for t, ok in zip(n["jd"], seen) if ok and t is not None]   # the batches the star was measured in
    batch_jd = [None if t is None else round(float(t), 5) for t, ok in zip(n["jd"], seen) if ok]
    mags = mags[seen]
    if not len(mags):
        raise interface.Refusal("NO_SESSION", f"{s['id']} was not measured in any batch of {session.name}.")
    check_scatter, check_level = check_stars(n, j)
    latest = {"session": session.name, "jd": round(float(np.mean(jd)), 5) if jd else None,
              "mag": round(float(np.median(mags)), 4), "points": int(len(mags)),
              "scatter": round(float(np.std(mags, ddof=1)) if len(mags) > 1 else 0.0, 4),
              "batches": [round(float(m), 4) for m in mags], "batch_jd": batch_jd, "check_scatter": check_scatter,
              "check_level": check_level,
              "altitude": round(altitude(s, float(np.mean(jd))), 1) if jd else None,
              **({"unvalidated": short} if short else {}),
              **({"unvalidated": "flat at another gain than the frames"} if flat_at_another_gain(session) else {}),
              **session_band(session)}
    record = history(s)
    record["nights"] = [x for x in record["nights"] if x["session"] != latest["session"]] + [latest]
    record["nights"].sort(key=lambda x: x["session"])
    path = record_path(s)
    path.parent.mkdir(parents=True, exist_ok=True)
    records.write(path, record, stamp=True)
    verdict = judge_night(record["nights"], latest)
    answer = {"star": s["id"], "name": s["name"], "night": latest, "nights_measured": len(record["nights"]),
              **verdict, "kind": "measured"}
    say(f"{s['id']} on {session.name}: {scale(latest)} {latest['mag']:.3f} ± {latest['scatter']:.3f} "
        f"over {latest['points']} batches")
    say(("DIPPING: " if verdict["dipping"] else "  ") + verdict["why"])
    if verdict["dipping"]:
        say("Look again tomorrow night, and see the AAVSO's forum for whether others see it too; telling them is "
            "your decision.")
    return answer


def look(key, minutes=MINUTES, plan=False, dry_run=False, say=print, patrol_run=None, measure_run=None):
    """Point at the star, image it through the patrol, and measure it."""
    import argparse as _argparse
    import brokers
    import patrol
    s = star(key)
    brokers.keep_target(s["name"], s["ra"], s["dec"], {"kept_by": "starwatch.py", "id": s["id"]})
    patrol_run = patrol_run or (lambda a: patrol.run(a, say))
    began = __import__("time").time()
    # The telescope is let go once the frames are in, as every patrol does: the
    # search runs on in the background. On 2 November 2026 the search of
    # Tabby's field waited 8 minutes on a catalogue server with the telescope
    # held, and the night's next target stood still.
    done = patrol_run(_argparse.Namespace(programme=s["programme"], plan=plan, minutes=minutes, analyse=None, sweep=False,
                                          all_history=False, dry_run=dry_run, json=False, release=True, wait=False))
    if plan or dry_run:
        return {"star": s["id"], "name": s["name"], "patrol": done, "kind": "inferred"}
    session = (done.get("analysis") or {}).get("session") or (
        str(patrol.newest_session(s["name"], began) or "") or None)
    if not session:
        raise interface.Refusal("NO_SESSION", f"No frames of {s['id']} were kept.")
    if measure_run is None and (later := measure_later(key, [session], say)):
        return {"star": s["id"], "name": s["name"], "patrol": done, "measuring": later, "kind": "inferred"}
    measure_run = measure_run or (lambda: measure(key, session, BIN, say))
    # The frames are in and measuring moves nothing: the next step need not
    # wait for it (21 November 2026: B and R stood idle behind L's measuring).
    import mount
    mount.release()
    return dict(measure_run(), patrol=done)


def measure_later(key, sessions, say=print):
    """The measuring as a job of its own when the schedule runs this: it
    needs the frames, not the telescope, and the next step was waiting for
    it. None (measure here) when a person asked."""
    import jobs
    if config.DEMO or not os.environ.get("TY_STEP_ID"):
        return None
    job = jobs.launch(f"measure-{key}", [sys.executable, str(config.SRC / "starwatch.py"), key, "--finish",
                                         *map(str, sessions)], why="the star measured from the frames just taken",
                      cwd=config.ROOT)
    say(f"Measuring goes on as a job ({job}); the telescope is free")
    return str(job)


def finish(key, sessions, say=print):
    """Sessions already taken, stacked where they are not and each measured;
    with B and R among them, the colour too."""
    import restack
    s, measured = star(key), []
    for session in map(Path, sessions):
        if not (session / "final.fits").is_file() and len(sessions) > 1:
            restack.run(session, say=say)
        measured.append(measure(key, session, BIN, say))
        try:
            import schedule
            schedule.reconcile(session, say)
        except Exception as problem:        # noqa: BLE001 - the measurement stands without the schedule's record
            say(f"  schedule not told: {problem}")
    out = {"star": s["id"], "name": s["name"], "bands": measured, "kind": "measured"}
    if len(sessions) > 1:
        out["colour"] = colour_change(history(s)["nights"], *COLOUR_BANDS)
        say(f"Colour: {out['colour']['why']}")
    return out


def colour_look(key, minutes=COLOUR_MINUTES, dry_run=False, say=print, run_command=None):
    """The star in B then R, each measured against its own earlier nights.
    Through mount.py and shoot.py, which keep every check; shoot.py moves
    and focuses the filter. The search is left out: this measures one star."""
    import mount
    import patrol
    s = star(key)
    p = patrol.programme(s["programme"])
    extra = ["--dry-run"] if dry_run else []
    frames = math.ceil(minutes * 60 / p["exposure"])

    def step(script, *words):
        done = (run_command or patrol.carry)([sys.executable, str(config.SRC / script), *words, *extra])
        if done.returncode:
            raise interface.Refusal("INVALID_REQUEST", f"{script} stopped (exit {done.returncode}).")

    if not dry_run:
        mount.claim("starwatch.py --colour")
    try:
        sessions = []           # each shoot.py goes there itself, and solves
        for band in COLOUR_BANDS:
            began = time.time()
            # Frames only: stacking and measuring wait until both bands are
            # in, so neither holds the telescope (21 November 2026).
            step("shoot.py", s["name"], "--filter", band, "--frames", str(frames), "--minutes",
                 f"{minutes * patrol.SHOOT_CAP:g}", "--exposure", str(p["exposure"]), "--gain", str(p["gain"]),
                 "--no-restack", "--no-refocus", *(["--guide"] if p.get("guide") else []))
            if dry_run:
                continue
            session = patrol.newest_session(s["name"], began)
            if session is None:
                raise interface.Refusal("NO_SESSION", f"No {band} frames of {s['id']} were kept.")
            sessions.append(session)
    finally:
        if not dry_run:
            mount.release()
    if dry_run:
        return {"star": s["id"], "name": s["name"], "kind": "inferred"}
    if later := measure_later(key, sessions, say):
        return {"star": s["id"], "name": s["name"], "measuring": later, "kind": "inferred"}
    return finish(key, sessions, say)


# --- an independent measurement (8 December 2026) ----------------------------
# The nightly measurement runs through the picture-making path: calibrated,
# destriped, binned, cleaned, resampled and stacked in tens, then a Gaussian
# of one width for the whole night fitted at fixed places, on a Gaia scale fitted
# afresh each batch. This measures the same frames a second way, sharing only
# the calibration masters: plain apertures on native pixels, sized by each
# frame's own star width, against one fixed set of comparison stars chosen
# once for every night, with check stars kept out of the comparison.

FULL_WELL_ADU = 4095      # the 183M's raw frames are 12-bit
LINEAR_ADU = 3800         # a star peaking above this in a raw frame may be past linear: the frame is left out
STAR_SNR = 10             # a star's peak, in the box's noise, before it counts as found
AP_RADIUS = 3.0           # aperture radius, in FWHM (from the half-peak area): Tabby against its ensemble settles from about 14 px at 5-6 px FWHM (8 December 2026)
AP_SKY = (5.5, 8.5)       # sky annulus, in FWHM


def _ensemble(nights, s, size=BIN):
    """Comparison and check stars present in every night's star list: alone,
    near Tabby's brightness and colour, not too bright for 4 s frames,
    away from the frame's edges. Chosen once, by Gaia position."""
    lists = []
    for folder in nights:
        v = json.loads((folder / f"variables-{size}.json").read_text(encoding="utf-8"))
        st = np.array([[np.nan if x is None else x for x in r] for r in v["stars"]], float)
        lists.append((st, np.array(v["xy"], float), np.array(v["alone"], bool)))
    st, xy, alone = lists[0]
    t = int(np.nanargmin(np.hypot((st[:, 0] - s["ra"]) * np.cos(np.radians(s["dec"])), st[:, 1] - s["dec"])))
    g, colour = st[t, 2], st[t, 3]
    w, h = xy[:, 0].max(), xy[:, 1].max()
    sep = np.hypot((st[:, 0] - s["ra"]) * np.cos(np.radians(s["dec"])), st[:, 1] - s["dec"]) * 3600
    ok = (alone & (st[:, 2] > BRIGHTEST + 0.5) & (st[:, 2] < g + 1.3) & (np.abs(st[:, 3] - colour) < 0.4)
          & (sep > 60) & (xy[:, 0] > 0.1 * w) & (xy[:, 0] < 0.9 * w) & (xy[:, 1] > 0.1 * h) & (xy[:, 1] < 0.9 * h))
    picked = []
    for i in np.argsort(np.abs(st[:, 2] - g)):
        if not ok[i]:
            continue
        if all(np.nanmin(np.hypot((o[:, 0] - st[i, 0]) * np.cos(np.radians(st[i, 1])), o[:, 1] - st[i, 1])) * 3600 < 3
               for o, _, _ in lists[1:]):
            picked.append(i)
        if len(picked) == 16:
            break
    stars = [{"ra": float(st[i, 0]), "dec": float(st[i, 1]), "g": float(st[i, 2]), "bp_rp": float(st[i, 3])}
             for i in picked]
    target = {"ra": float(st[t, 0]), "dec": float(st[t, 1]), "g": float(g), "bp_rp": float(colour)}
    return target, stars[0::2], stars[1::2]     # comparison, check: alternate, so both span the same brightness


def _place(folder, star, size=BIN):
    """Where a star sits on the night's first kept frame, in native pixels."""
    v = json.loads((folder / f"variables-{size}.json").read_text(encoding="utf-8"))
    st = np.array([[np.nan if x is None else x for x in r] for r in v["stars"]], float)
    i = int(np.nanargmin(np.hypot((st[:, 0] - star["ra"]) * np.cos(np.radians(star["dec"])), st[:, 1] - star["dec"])))
    x, y = v["xy"][i]
    return 2 * x + 0.5, 2 * y + 0.5        # the measurement's pictures are binned 2x2


def _centroid(img, x, y, r=20):
    """A star's centre and FWHM near (x, y), or None when no star stands
    clear of the sky's noise there. The sky and its noise come from the box's
    edge, which a star (even an out-of-focus one) leaves dark; only pixels
    well above the noise place the centre; the width is from the area above
    half the peak, which the noise and a neighbour's wings hardly change."""
    x0, y0 = int(round(x)), int(round(y))
    box = img[y0 - r:y0 + r + 1, x0 - r:x0 + r + 1]
    if box.shape != (2 * r + 1, 2 * r + 1):
        return None
    edge = np.concatenate([box[:3].ravel(), box[-3:].ravel(), box[3:-3, :3].ravel(), box[3:-3, -3:].ravel()])
    b = box - np.median(edge)
    noise = 1.4826 * float(np.median(np.abs(edge - np.median(edge))))
    if b.max() < STAR_SNR * max(noise, 1e-6):
        return None
    w = np.where(b > 3 * noise, b, 0)
    yy, xx = np.mgrid[-r:r + 1, -r:r + 1]
    cx, cy = (w * xx).sum() / w.sum(), (w * yy).sum() / w.sum()
    return x0 + cx, y0 + cy, 2 * math.sqrt((b >= b.max() / 2).sum() / math.pi)


def _aperture(img, raw, x, y, fwhm):
    rad, (r1, r2) = AP_RADIUS * fwhm, (AP_SKY[0] * fwhm, AP_SKY[1] * fwhm)
    x0, y0, R = int(round(x)), int(round(y)), int(math.ceil(r2)) + 1
    box = img[y0 - R:y0 + R + 1, x0 - R:x0 + R + 1]
    if box.shape != (2 * R + 1, 2 * R + 1):
        return None, None
    yy, xx = np.mgrid[-R:R + 1, -R:R + 1]
    d = np.hypot(xx - (x - x0), yy - (y - y0))
    inner, ring = d <= rad, (d >= r1) & (d <= r2)
    sky = float(np.median(box[ring]))
    peak = int(raw[y0 - R:y0 + R + 1, x0 - R:x0 + R + 1][inner].max())
    return float((box[inner] - sky).sum()), peak


def aperture(key, sessions, size=BIN, say=print):
    """Each night measured by plain apertures against one fixed ensemble,
    beside its kept nightly measurement: where the two disagree, the
    picture-making path or the Gaia scale moved it."""
    import interface
    import stacking
    import vet
    from astropy.io import fits
    s = star(key)
    folders = [Path(x) for x in sessions]
    target, comps, checks = _ensemble(folders, s, size)
    say(f"fixed ensemble: {len(comps)} comparison and {len(checks)} check stars, G "
        f"{min(c['g'] for c in comps + checks):.2f}-{max(c['g'] for c in comps + checks):.2f} (Tabby {target['g']:.2f})")
    kept = {n["session"]: n for n in history(s)["nights"]}
    rows, bands = [], set()
    for k, folder in enumerate(folders):
        frames = vet.restack_frames(folder)
        stacking.require_frames(frames, "Aperture photometry")       # every master matched, or refused
        band = {(h.get("INSTRUME"), h.get("FILTER")) for h in (fits.getheader(f, 1) for f in frames)}
        bands.update(band)
        if len(bands) > 1:
            raise interface.Refusal("INVALID_REQUEST", f"aperture photometry refused: nights in more than one camera "
                                    f"and filter ({sorted(bands, key=str)}); measure each band apart")
        # The star list's places are on the first frame the record was made
        # from: every frame when it was measured before the quality pass.
        v = json.loads((folder / f"variables-{size}.json").read_text(encoding="utf-8"))
        every = sorted(folder.glob("light-*.fits"))
        if v.get("frames") == len(every) and every and every[0] not in frames:
            frames = [every[0]] + list(frames)
            skip_first = True
        else:
            skip_first = False
        names = [target] + comps + checks
        pos = np.array([_place(folder, x, size) for x in names])
        flux, peaks, widths = [], [], []
        other_gain = False   # a flat at another gain than the frames': the night is marked unvalidated
        for i, path in enumerate(frames):
            raw, head = stacking.load_light(path)
            cal = stacking._calibration(float(head.get("EXPTIME", 0)), int(float(head.get("GAIN", 0))),
                                        stacking.worker_cards(head))
            img = cal.apply(raw)
            other_gain = other_gain or getattr(cal, "flat_other_gain", False)
            found = [_centroid(img, x, y) for x, y in pos]
            good = [(f[0] - x, f[1] - y) for f, (x, y) in zip(found, pos) if f]
            if len(good) < len(names) // 2:
                say(f"  {folder.name} frame {i + 1}: stars not found, left out")
                continue
            pos = pos + np.median(np.array(good), axis=0)          # the field's drift, all stars together
            found = [_centroid(img, x, y) for x, y in pos]
            widths_now = [f[2] for f in found[1:len(comps) + 1] if f]
            if len(widths_now) < len(comps) // 2:
                say(f"  {folder.name} frame {i + 1}: comparison stars not found, left out")
                continue
            fwhm = float(np.median(widths_now))
            if skip_first and i == 0:
                continue                 # only to find the stars: the quality pass did not keep it
            m = [_aperture(img, raw, x, y, fwhm) for x, y in pos]
            if any(v[0] is None or v[0] <= 0 for v in m):
                say(f"  {folder.name} frame {i + 1}: a star off the frame or without light, left out")
                continue
            if max(v[1] for v in m) > LINEAR_ADU:
                say(f"  {folder.name} frame {i + 1}: a star peaks at {max(v[1] for v in m)} ADU, past "
                    f"{LINEAR_ADU}: left out")
                continue
            flux.append([v[0] for v in m])
            peaks.append([v[1] for v in m])
            widths.append(fwhm)
        flux, peaks = np.array(flux), np.array(peaks)
        nb = len(flux) // size
        if nb < 2:
            say(f"  {folder.name}: {len(flux)} frames measured, too few")
            continue
        f = flux[: nb * size].reshape(nb, size, -1).sum(axis=1)          # each batch's summed light
        ens = f[:, 1:len(comps) + 1].sum(axis=1)
        mag = -2.5 * np.log10(f / ens[:, None])                           # every star against the ensemble
        night_mag = np.median(mag, axis=0)
        scatter = np.std(mag, axis=0, ddof=1)
        row = {"session": folder.name, "frames": int(len(flux)), "batches": int(nb),
               **({"unvalidated": "flat at another gain than the frames"} if other_gain else {}),
               "fwhm_px": round(float(np.median(widths)), 2),
               "fwhm_range_px": [round(float(np.min(widths)), 2), round(float(np.max(widths)), 2)],
               "target_diff": round(float(night_mag[0]), 4), "target_scatter": round(float(scatter[0]), 4),
               "check_diff": [round(float(x), 4) for x in night_mag[len(comps) + 1:]],
               "check_scatter": round(float(np.median(scatter[len(comps) + 1:])), 4),
               "peak_adu": {"target": int(peaks[:, 0].max()), "brightest_comparison": int(peaks[:, 1:len(comps) + 1].max())},
               "kept_mag": kept.get(folder.name, {}).get("mag")}
        rows.append(row)
        say(f"step {k + 1} of {len(folders)}: {folder.name}: Tabby {row['target_diff']:+.4f} ± "
            f"{row['target_scatter']:.4f} against the ensemble ({nb} batches of {size}, FWHM {row['fwhm_px']} px "
            f"{row['fwhm_range_px']}); check stars scatter {row['check_scatter']:.4f}; peak {row['peak_adu']['target']} "
            f"of {FULL_WELL_ADU} ADU; kept measurement {row['kept_mag']}")
    if len(rows) >= 2:
        base = rows[0]
        for r in rows:
            r["target_change"] = round(r["target_diff"] - base["target_diff"], 4)
            r["kept_change"] = (round(r["kept_mag"] - base["kept_mag"], 4)
                                if r["kept_mag"] is not None and base["kept_mag"] is not None else None)
            r["check_change"] = round(float(np.median(np.array(r["check_diff"]) - np.array(base["check_diff"]))), 4)
            say(f"  {r['session']}: Tabby {r['target_change'] * 1000:+.0f} mmag by apertures, "
                f"{(r['kept_change'] or 0) * 1000:+.0f} mmag kept; check stars {r['check_change'] * 1000:+.0f} mmag")
    answer = {"star": s["id"], "target": target, "comparison": comps, "check": checks, "nights": rows,
              "method": {"aperture_fwhm": AP_RADIUS, "sky_fwhm": list(AP_SKY), "batch_frames": size,
                         "frames": "the quality pass's kept frames, calibrated with their own masters, not "
                                   "destriped, binned, cleaned or resampled"},
              "kind": "aperture"}
    out = record_path(s).parent / "aperture.json"
    records.write(out, answer, stamp=True)
    return answer


def run(args, say=print):
    s = star(args.star)
    if args.colour is not None:
        return colour_look(args.star, args.colour, args.plan or args.dry_run, say)
    if args.transit_reach or args.hours or args.plant or args.export:
        import patrol
        nights = history(s)["nights"]
        windows = [w for watch in patrol.programme(s["programme"]).get("watch", []) for w in watch.get("windows", [])]
        if args.hours:
            hours = usable_hours(s, windows)
            for h in hours:
                say(f"window {h['window'][0]} to {h['window'][1]}: {h['hours']:.2f} h")
                for x in h["stretches"]:
                    say(f"  {x['from']} to {x['to']} UT")
            return {"star": s["id"], "name": s["name"], "usable_hours": hours, "kind": "inferred"}
        if args.plant:
            planted = plant(nights, windows)
            say(planted["why"])
            return {"star": s["id"], "name": s["name"], "planted": planted, "kind": "measured"}
        if args.export:
            done = export(s, args.export, windows)
            say(f"{done['looks']} looks written to {done['folder']}; {done['why']}")
            return {"star": s["id"], "name": s["name"], "export": done, "kind": "measured"}
        reach = transit_reach(nights, windows=windows)
        window = transit_window(nights, windows)
        say(reach["why"])
        say(f"In the windows: {window['why']}")
        return {"star": s["id"], "name": s["name"], "transit_reach": reach, "transit_window": window, "kind": "measured"}
    if args.history:
        record = history(s)
        for n in record["nights"]:
            say(f"  {n['session']}: {scale(n)} {n['mag']:.3f} ± {n['scatter']:.3f} ({n['points']} batches)"
                + ("" if stands(n) else f"  DOES NOT STAND: {n['unvalidated']}"))
        return {"star": s["id"], "name": s["name"], "nights": record["nights"], "kind": "measured"}
    if args.mark:
        return mark(args.star, *args.mark, say)
    if args.finish:
        return finish(args.star, args.finish, say)
    if args.measure:
        return measure(args.star, args.measure, args.bin, say)
    if args.compare:
        return compare(args.star, args.compare, args.bin, say)
    if args.aperture:
        return aperture(args.star, [Path(x) for x in args.aperture], args.bin, say)
    return look(args.star, args.minutes, args.plan, args.dry_run, say)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("star", help=f"the watched star: {', '.join(STARS)}")
    ap.add_argument("--minutes", type=float, default=MINUTES, help=f"how long to image (default {MINUTES:g})")
    ap.add_argument("--plan", action="store_true", help="what it would do; moves nothing")
    ap.add_argument("--dry-run", action="store_true", help="every step as it would be run")
    ap.add_argument("--measure", metavar="SESSION", help="only measure a night already taken")
    ap.add_argument("--finish", nargs="+", metavar="SESSION",
                    help="stack and measure looks already taken (what a scheduled look leaves to a job of its own)")
    ap.add_argument("--history", action="store_true", help="every night measured so far")
    ap.add_argument("--mark", nargs=2, metavar=("SESSION", "WHY"),
                    help="this night's kept measurement does not stand, and why (\"\" lifts it): kept, but in no baseline")
    ap.add_argument("--compare", metavar="SESSION",
                    help="measure a night four ways (kept or every frame, target in or out of the fit); only reads")
    ap.add_argument("--colour", type=float, nargs="?", const=COLOUR_MINUTES, metavar="MINUTES",
                    help=f"image in {' then '.join(COLOUR_BANDS)}, this long each (default {COLOUR_MINUTES:g})")
    ap.add_argument("--aperture", nargs="+", metavar="SESSION",
                    help="measure these nights again by plain apertures against one fixed set of stars; only reads")
    ap.add_argument("--transit-reach", action="store_true",
                    help="whether the nights so far are steady enough for the proposed 1.1%% transit; only reads")
    ap.add_argument("--hours", action="store_true", help="the hours a proposed transit could be seen from here; only reads")
    ap.add_argument("--plant", action="store_true", help="plant the transit in each baseline look and judge it; only reads")
    ap.add_argument("--export", metavar="FOLDER", help="the looks as the site's files, written here; sends nothing")
    ap.add_argument("--bin", type=int, default=BIN, help=f"frames in each point (default {BIN})")
    ap.add_argument("--json", action="store_true", help="answer in JSON")
    args = ap.parse_args()
    interface.main("starwatch", lambda: jobs.run_as("starwatch", lambda: run(args)), args.json)


if __name__ == "__main__":
    main()
