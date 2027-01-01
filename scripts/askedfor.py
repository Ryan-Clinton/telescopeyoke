#!/usr/bin/env python3
"""Stars another project would like this telescope to watch, read from a
folder the two share, to be weighed when a night is planned.

    ./ty askedfor               each request, and what can be seen of its events in the next 30 days
    ./ty askedfor --days 400
    ./ty photometry SESSION     measures a run of one and keeps the answer in the folder's results/

The folder is [plan] requests in config.toml (none: nothing here runs), one
requests/ID.json a star (schemas/askedfor.schema.json). Run alone this only
reads; results/ID.json is written by photometry.py, which a run's end starts.

A request is a candidate, never a command and never in a plan by itself:
`ty night` and `ty outlook` show it apart, with why it is wanted, and it is
observed once the evening's talk agrees it. The imaging command is made here
from its checked numbers, and the mount's own limits hold as for any target.
A night of usual brightness (baseline) counts once a run of it was measured
and judged good, outside the events, in the filter wanted and near the length
asked for (baseline_nights), not because frames were taken.

An event with a middle is watched for as long as it can be seen, SHOULDER
minutes either side included. One with no middle is a night inside something
longer (an eclipse of 15 days): one visit of its least_minutes.
"""
import argparse
import functools
import json
import math
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np

import config
import interface
import records

SCHEMA = "askedfor#/$defs/request"
EXPOSURES = (16, 8, 4, 2)    # seconds, longest first: 16 is what Tabby's star and its darks use
LEAST = 30                   # minutes of an event worth going for, when the request does not say
SHOULDER = 30                # minutes of steady light wanted either side of an event (as transits.BASELINE)
ENOUGH = 0.6                 # share of a baseline visit's minutes that must be good exposure: some goes on read-out

PRETEND = {"version": 1, "id": "pretend-tcrb", "from": "the demo", "status": "open", "name": "T CrB", "ra": 239.8757, "dec": 25.9202, "g": 9.8,
           "why": "Made up for the pretend telescope: a recurrent nova watched for the night it goes off.", "source": "the demo itself",
           "baseline": {"nights": 5, "minutes": 10}}


def folder(cfg=None):
    """The shared folder, or None when there is none. The demo has one of its own, with one made-up request in it."""
    if config.DEMO:
        base = config.DATA / "pretend-requests"
        if not (base / "requests").exists():
            (base / "requests").mkdir(parents=True)
            records.write(base / "requests" / "pretend-tcrb.json", PRETEND)
        return base
    if not config.FILE.exists():
        return None
    named = ((cfg or config.load()).get("plan") or {}).get("requests")
    path = Path(named).expanduser() if named else None
    return path if path and path.is_dir() else None


def read(base):
    """(requests, problems): every request that matches its schema, and
    {id: why} for each that does not, which is never planned from."""
    good, bad = [], {}
    for path in sorted((base / "requests").glob("*.json")):
        try:
            r = json.loads(path.read_text(encoding="utf-8"))
            records.check(r, SCHEMA)
            if r["id"] != path.stem:
                raise ValueError(f"its id is {r['id']}, not the file's name")
            for e in r.get("events", []):
                if not when(e["start"]) < when(e["end"]):
                    raise ValueError(f"the event at {e['start']} ends before it starts")
            good.append(r)
        except (OSError, ValueError) as problem:
            bad[path.stem] = str(problem)
    return good, bad


def when(text):
    t = datetime.fromisoformat(text.replace("Z", "+00:00"))
    if t.tzinfo is None:
        raise ValueError(f"{text} has no time zone: times are UTC, ending in Z")
    return t


def find(name):
    """A requested star as planning/targets.py's find_target gives a target, or None."""
    r = request(name)
    return r and {"id": r["id"], "alt_id": "", "name": r["name"], "kind": "star", "ra": r["ra"], "dec": r["dec"]}


def request(name):
    """The whole request that a target's name, or its frames' folder's, is of, or None."""
    base = folder()
    wanted = name.replace(" ", "").lower()
    return next((r for r in read(base)[0] if r["id"] == wanted), None) if base else None


def band_of(r, cfg):
    """(the filter a run is to use, whether this light path has it)."""
    wheel = [f.strip() for f in str((cfg.get("filterwheel") or {}).get("filters") or "").split(",") if f.strip()]
    band = r.get("filter") or ("L" if "L" in wheel else None)
    return band, band is None or band in wheel


def series(r, band):
    """How the star's nights are measured (photometry.py's comparison-BAND.json:
    the stars, and the camera, exposure and gain), or None before the first."""
    import stacking
    return records.read(config.DATA / "frames" / stacking.folder_name(r["id"]) / f"comparison-{band or 'none'}.json", None)


def settings_for(r, cfg):
    """(exposure, gain, what is owed): the longest exposure at photometry's
    gain that a star this bright does not fill the camera's range in, one
    whose dark is kept first: without it the frames could not be measured
    (20 December 2026: 8 s was picked for a star of G 11.5, with no 8 s dark)."""
    import instrument
    import stacking
    from variables import trusted
    gain, (band, have) = instrument.PHOTOMETRY_GAIN, band_of(r, cfg)
    fit = [e for e in EXPOSURES if trusted(e, gain) <= r["g"]] or [EXPOSURES[-1]]
    # Once a night of it is measured, its settings stay: nights taken another way do not compare.
    taken = (series(r, band) or {}).get("taken_with")
    if taken and (taken["camera"], taken["train"]) == (cfg["camera"].get("name"), cfg["train"]["name"]):
        fit, gain = [int(e) if (e := taken["exposure_s"]) == int(e) else e], taken["gain"]
    if not have:
        return fit[0], gain, [f"its filter, {band}, is not on this telescope"]
    lacks = {e: instrument.missing_calibration(cfg, e, gain, band) for e in fit}
    exposure = min(fit, key=lambda e: (len(lacks[e]), -e))
    owed = [f"missing {m}: it could not be measured" for m in lacks[exposure]]
    camera = cfg["camera"]
    if not owed and stacking.dark_method(camera.get("name", config.LEGACY_CAMERA)) == "matched":
        cards = {"INSTRUME": camera["name"], "EXPTIME": exposure, "GAIN": gain, "SET-TEMP": camera.get("tec_target"),
                 "READSPD": camera.get("readout_speed"), "OFFSET": camera.get("offset"),
                 "TELESCOP": cfg["train"]["name"], "XBINNING": 1, **({"FILTER": band} if band else {})}
        if stacking.MatchedCalibration(exposure, gain, header=cards, pixels=False).flat_other_gain:
            owed.append(f"no {band or 'plain'} flat at gain {gain}: measured with another gain's, and marked doubtful")
    return exposure, gain, owed


def command(r, minutes, cfg, settings=None):
    """The run's command; None when the filter asked for is not on this
    telescope, never the same run through something else."""
    exposure, gain, _ = settings or settings_for(r, cfg)
    band, have = band_of(r, cfg)
    if not have:
        return None
    words = ["./scripts/shoot.py", r["id"], "--exposure", str(exposure), "--gain", str(gain)]
    if band:
        words += ["--filter", band]
    if cfg.get("guider"):
        words += ["--guide"]
    return " ".join([*words, "--minutes", f"{minutes:g}"]) 


def stretches(night, r, start=None, end=None, dark=None):
    """When the star is dark (or `dark`), high enough and clear of the skyline between
    two times: [(first, last index)], split where something is in the way."""
    return night.stretches(r["ra"], r["dec"], start, end, dark)


def spans(night, runs, start=None, end=None):
    out = []
    for a, b in runs:
        s, e = night.local(a), night.local(b)
        s, e = (max(s, start), min(e, end)) if start else (s, e)
        if s < e:
            out.append((s, e))
    return out


def events_in(r, start, end):
    """The events any of a run fell in, as the request stands now, the middle's
    error allowed for (a night inside a longer event has no middle of its own)."""
    out = []
    for e in r.get("events", []):
        spare = timedelta(minutes=e.get("error_minutes", 0) if e.get("middle") else 0)
        if start <= when(e["end"]) + spare and end >= when(e["start"]) - spare:
            out.append(e)
    return out


def revision(r):
    """Which version of the request: git's own name for the file as it is
    (`git cat-file -p NAME` in the shared repository shows it)."""
    import hashlib
    text = (folder() / "requests" / f"{r['id']}.json").read_bytes()
    return hashlib.sha1(b"blob %d\0" % len(text) + text, usedforsecurity=False).hexdigest()


def sessions(r):
    """Each run of the star: frames taken, frames the quality pass kept
    (None: no pass yet), what photometry.py made of it (None: not measured),
    and whether any of it fell in an event."""
    import stacking
    out = []
    for s in sorted((config.DATA / "frames" / stacking.folder_name(r["id"])).glob("*/")):
        try:
            began = datetime.strptime(s.name, "%Y%m%d-%H%M%S").astimezone(timezone.utc)
        except ValueError:
            continue
        frames = len(list(s.glob("light-*.fits")))
        try:
            kept = len(json.loads((s / "restack.json").read_text(encoding="utf-8")).get("kept", []))
        except (OSError, ValueError):
            kept = None
        m = records.read(s / "photometry.json", {})
        out.append({"session": s.name, "started": f"{began:%Y-%m-%dT%H:%M:%SZ}", "frames": frames, "kept": kept,
                    "points": m.get("good"), "minutes": round(m["good"] * m["exposure_s"] / 60, 1) if m else None,
                    "elapsed": round((when(m["end"]) - when(m["start"])).total_seconds() / 60, 1) if m else None,
                    "filter": m.get("filter"), "quality": m.get("quality"), "why": m.get("why"), "found": m.get("found"),
                    "stars_used": m.get("stars_used"), "taken_with": m.get("taken_with"),
                    "in_event": bool(events_in(r, when(m["start"]) if m else began, when(m["end"]) if m else began))})
    return out


def visit_minutes(asked, runs, most=3.0):
    """How long a baseline visit is planned for, so that ENOUGH of `asked`
    minutes is good exposure: by the star's own good-exposure rate (the
    median of good minutes over the minutes taken, of its measured runs),
    never less than asked nor more than `most` times it. 20 December 2026:
    18 minutes planned gave 13.3 and 5.9 good, against the 10.8 needed."""
    rates = [s["minutes"] / s["elapsed"] for s in runs if s.get("minutes") is not None and s.get("elapsed")]
    if not rates:
        return asked
    need = ENOUGH * asked / max(float(np.median(rates)), 1e-6)
    return int(math.ceil(min(max(asked, need), most * asked)))


def baseline_verdict(r, s, cfg, book=None):
    """Whether one run counts towards the star's baseline, and why not: the
    same tests baseline_nights makes, said in words, so the project that
    asked reads the verdict in each result instead of working it out (its
    request, 21 December 2026). `book` is the star's series where known."""
    from photometry import comparable
    band, least = band_of(r, cfg)[0], ENOUGH * (r.get("baseline") or {}).get("minutes", 0)
    book = series(r, band) if book is None else book
    why = ("inside an event" if s.get("in_event") else
           f"judged {s.get('quality')}" if s.get("quality") != "good" else
           f"in {s.get('filter')}, not {band}" if s.get("filter") != band else
           f"{s.get('minutes', 0):.0f} min, under the {least:.0f} needed" if s.get("minutes", 0) < least else
           "not taken or measured as the star's series is" if not comparable(s, book) else "")
    return {"counts": not why, "why": why or "a usual-brightness night"}


def baseline_nights(r, runs, cfg):
    """The nights of its usual brightness had: a run outside its events,
    judged good, in the filter wanted, ENOUGH of the minutes asked for, and
    taken and measured as the star's series is, so that photometry.py uses it too."""
    band = band_of(r, cfg)[0]
    book = series(r, band)
    return {(when(s["started"]) - timedelta(hours=12)).date() for s in runs
            if baseline_verdict(r, s, cfg, book)["counts"]}


def visited(r, e, runs, cfg):
    """Whether an event that is one visit (no middle: a week's look, a night
    inside a long eclipse) has had it: a run in it judged good, in the filter
    wanted, ENOUGH of its minutes, and comparable with the star's series where
    there is one. A doubtful or bad run leaves it on offer. 20 December 2026:
    the weekly star in NGC 957 would have been offered every night."""
    from photometry import comparable
    if e.get("middle"):
        return False
    band, least = band_of(r, cfg)[0], ENOUGH * e.get("least_minutes", LEAST)
    book = series(r, band)
    return any(when(e["start"]) <= when(s["started"]) <= when(e["end"]) and s["quality"] == "good"
               and s["filter"] == band and s["minutes"] >= least and (not book or comparable(s, book)) for s in runs)


def keep_result(r, m, stars):
    """A measured run (photometry.measure) in the shared folder's
    results/ID.json, in place of an earlier measurement of it. Returns the file."""
    path = folder() / "results" / f"{r['id']}.json"
    path.parent.mkdir(exist_ok=True)
    run = {k: m[k] for k in ("session", "start", "end", "filter", "exposure_s", "gain", "frames", "quality", "why",
                             "found", "shows", "shallowest_fade", "coverage", "request", "points", "in_event", "level", "masters")}
    run["baseline"] = baseline_verdict(r, {**m, "minutes": (when(m["end"]) - when(m["start"])).total_seconds() / 60},
                                       config.hardware())
    run |= {"comparisons": [stars["ids"][i] for i in m["comparison_used"]],
            "checks": [stars["ids"][i] for i in stars["checks"]], "zero_point_scatter": m["check_scatter"], "check_expected": m.get("check_expected"),
            "check_moved": m.get("check_moved"), "check_spread": m.get("check_spread"), "code": (records.provenance().get("git_commit") or "unknown")[:12],
            "magnitude": "on Gaia G's scale by the comparison stars, in the filter used; not a standard magnitude"}

    def put(record):
        record["runs"] = sorted([x for x in record["runs"] if x["session"] != run["session"]] + [run],
                                key=lambda x: x["start"])
    records.change(path, put, empty={"version": 1, "id": r["id"], "runs": []}, schema="askedfor#/$defs/result")
    publish(path, f"Observing: {r['id']} measured, {run['start'][:10]}, {run['quality']}")
    return path


def publish(path, message, run=subprocess.run):
    """The result committed and pushed in the shared folder's repository, so the project that asked sees it
    (20 December 2026: two nights' results sat uncommitted until the owner asked). A failure is said and left
    for the next result or a person; the result itself is kept either way."""
    git = ["git", "-C", str(Path(path).parent)]
    try:
        if run([*git, "rev-parse", "--is-inside-work-tree"], capture_output=True).returncode:
            return False
        run([*git, "add", Path(path).name], check=True, capture_output=True)
        if not run([*git, "diff", "--cached", "--quiet"], capture_output=True).returncode:
            return True                     # nothing new
        run([*git, "commit", "-q", "-m", message], check=True, capture_output=True)
        run([*git, "pull", "-q", "--rebase"], check=True, capture_output=True, timeout=120)
        run([*git, "push", "-q"], check=True, capture_output=True, timeout=120)
        return True
    except (subprocess.SubprocessError, OSError) as problem:
        print(f"the result is kept but not pushed ({problem}): git -C {Path(path).parent} push", file=sys.stderr)
        return False


def rows(night, cfg):
    """Tonight's requests as the discovery list's rows (programmeplan), each
    marked with who asked ("request") so that nothing places it by itself."""
    import patrol
    from sky import compass
    base = folder(cfg)
    if not base:
        return []
    out = []
    first, last = night.local(0), night.local(-1)
    for r in read(base)[0]:
        if r["status"] != "open":
            continue
        events = [e for e in r.get("events", []) if when(e["start"]) < last and when(e["end"]) > first]
        kept = sessions(r)
        if events:
            events = [e for e in events if not visited(r, e, kept, cfg)]
            if not events:
                continue
        through = bool(events and events[0].get("middle"))     # watched through, not visited once
        if events:
            e = events[0]
            begin, end = when(e["start"]), when(e["end"])
            least = e.get("least_minutes", LEAST)
            if through:
                begin, end = begin - timedelta(minutes=SHOULDER), end + timedelta(minutes=SHOULDER)
        else:
            want = r.get("baseline")
            nights = baseline_nights(r, kept, cfg)
            if not want or len(nights) >= want["nights"]:
                continue
            begin = end = None
            least = visit_minutes(want["minutes"], kept)
        runs, alt, az = stretches(night, r, begin, end)
        runs = [x for x in ((a + int(np.argmax(night.future[a:b + 1])), b) for a, b in runs if night.future[b])]
        found = spans(night, runs, begin, end)
        window = max(found, key=lambda s: s[1] - s[0]) if found else None
        best = None
        if window:
            up = (night.unix >= window[0].timestamp()) & (night.unix <= window[1].timestamp())
            best = int(np.argmax(np.where(up, alt, -99)))
        if window and (window[1] - window[0]).total_seconds() / 60 < least + patrol.OVERHEAD:
            window = best = None             # too little of it to be worth the GoTo
        # The step's length, its GoTo in it; the imaging is what is left.
        length = int((window[1] - window[0]).total_seconds() // 60) if window and through else least + patrol.OVERHEAD
        settings = settings_for(r, cfg)
        later = sorted(when(e["start"]) for e in r.get("events", []) if when(e["start"]) > last)
        span = lambda a, b: [f"{a:%Y-%m-%d}", f"{b:%Y-%m-%d}"]    # noqa: E731
        what = events[0]["what"] if events else f"its usual brightness, night {len(nights) + 1} of {want['nights']}"
        out.append({"programme": r["id"], "field": r["name"], "minutes": length, "mosaic": False, "panels": 1,
                    "command": command(r, int(length - patrol.OVERHEAD), cfg, settings), "owed": settings[2],
                    "window": list(window) if window else None,
                    "best_time": night.local(best) if best is not None else None,
                    "best_altitude_deg": round(float(alt[best]), 1) if best is not None else None,
                    "direction": compass(az[best]) if best is not None else None,
                    "last_run": when(kept[-1]["started"]) if kept else None,
                    "watch": [{"what": what, "source": r["source"], "tonight": bool(events),
                               "window": span(when(events[0]["start"]), when(events[0]["end"])) if events else None,
                               "next": span(later[0], later[0]) if later else None}],
                    "request": r["from"], "timed": bool(events), "least_minutes": least, "why": what,
                    "rationale": r["why"], "note": r.get("note"),
                    "event": events[0] if events else None,
                    "runs": kept})
    return out


@functools.lru_cache(maxsize=64)
def _night(date, key):
    import sky
    cfg = json.loads(key)
    return sky.Night(cfg, date=date, now=datetime.combine(date - timedelta(days=2), datetime.min.time(), timezone.utc))


def check_event(r, e, cfg):
    """What can be seen of an event from here, by the planner's own rules,
    over every night it touches: the state says which thing is in the way."""
    from zoneinfo import ZoneInfo
    begin, end = when(e["start"]), when(e["end"])
    middle = when(e["middle"]) if e.get("middle") else None
    key = json.dumps({k: cfg[k] for k in ("site", "horizon")} | {"filterwheel": {}}, sort_keys=True, default=str)
    zone = ZoneInfo(cfg["site"]["timezone"])
    date, last = ((t.astimezone(zone) - timedelta(hours=12)).date() for t in (begin, end))
    clear, twilight, moon = [], [], None
    while date <= last:                      # noon to noon, here
        night = _night(date, key)
        found = spans(night, stretches(night, r, begin, end)[0], begin, end)
        if found and moon is None:
            i = int(np.argmin(np.abs(night.unix - found[0][0].timestamp())))
            moon = round(100 * float(night.moon_illum[i])), bool(night.moon_alt[i] > 0)
        clear += found
        twilight += spans(night, stretches(night, r, begin, end, dark=night.sun_alt < -12)[0], begin, end)
        date += timedelta(days=1)
    minutes = lambda s: (s[1] - s[0]).total_seconds() / 60      # noqa: E731
    utc = lambda t: f"{t.astimezone(timezone.utc):%Y-%m-%dT%H:%MZ}"   # noqa: E731
    total, longest = sum(map(minutes, clear)), max(map(minutes, clear), default=0)
    return {"start": e["start"], "end": e["end"],
            "error_minutes": e.get("error_minutes"), "depth": e.get("depth"),
            "state": ("only in twilight" if twilight else "not up, or behind the skyline") if not clear
            else "too short" if longest < e.get("least_minutes", LEAST)
            else "clear" if total >= minutes((begin, end)) - 15 else "partly clear",
            "clear": [[utc(a), utc(b)] for a, b in clear], "twilight": [[utc(a), utc(b)] for a, b in twilight],
            "clear_minutes": round(total), "middle_clear": any(a <= middle <= b for a, b in clear) if middle else None,
            "moon_percent": moon[0] if moon else None, "moon_up": moon[1] if moon else None}


def run(args, say=print):
    cfg = config.load()
    base = folder(cfg)
    if not base:
        raise interface.Refusal("NO_CONFIG", "No shared folder: set [plan] requests in config.toml.")
    good, bad = read(base)
    now = datetime.now(timezone.utc)
    until = now + timedelta(days=args.days)
    out = []
    for r in good:
        exposure, gain, owed = settings_for(r, cfg)
        events = [check_event(r, e, cfg) for e in r.get("events", []) if now < when(e["end"]) and when(e["start"]) < until]
        runs = sessions(r)
        out.append({"request": r, "exposure_s": exposure, "gain": gain, "owed": owed, "events": events,
                    "sessions": runs})
        say(f"{r['id']} ({r['name']}, G {r['g']:g}, from {r['from']}): {r['status']}; "
            f"{exposure:g} s at gain {gain}; {len(runs)} run(s), {len(baseline_nights(r, runs, cfg))} of "
            f"{(r.get('baseline') or {}).get('nights', 0)} baseline nights good")
        say(f"  {r['why']}")
        for o in owed:
            say(f"  OWED: {o}")
        for s in runs:
            say(f"  run {s['session']}, {s['frames']} frames: " + (
                f"{s['quality']}{' (' + s['why'] + ')' if s['why'] else ''}; {s['found']}" if s["quality"]
                else "not measured yet (./ty photometry)"))
        for e in events:
            times = e["clear"] or e["twilight"]
            say(f"  {e['start']} to {e['end']}"
                + (f" (middle +-{e['error_minutes']:g} min)" if e["error_minutes"] is not None else "")
                + (f", {e['depth']:g} mag" if e["depth"] is not None else "") + f": {e['state']}"
                + (", " + ", ".join(f"{a[11:16]}-{b[11:16]}" for a, b in times) if times else "")
                + (f"; Moon {e['moon_percent']}%{'' if e['moon_up'] else ', down'}" if e["clear"] else ""))
    for name, why in bad.items():
        say(f"{name}: NOT USED: {why}")
    return {"folder": str(base), "requests": out, "refused": bad}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--days", type=float, default=30, help="how far ahead to look at events (default 30)")
    ap.add_argument("--json", action="store_true", help="answer in JSON")
    args = ap.parse_args()
    interface.main("askedfor", lambda: run(args), args.json)


if __name__ == "__main__":
    main()
