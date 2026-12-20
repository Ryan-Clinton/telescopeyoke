#!/usr/bin/env python3
"""Stars another project would like this telescope to watch, read from a
folder the two share, to be weighed when a night is planned.

    ./askedfor.py               each request, and what can be seen of its events in the next 30 days
    ./askedfor.py --days 400

The folder is [plan] requests in config.toml (none: nothing here runs), one
requests/ID.json a star (schemas/askedfor.schema.json). This only reads it.

A request is a candidate, never a command and never in a plan by itself:
`ty night` and `ty outlook` show it apart, with why it is wanted, and it is
observed once the evening's talk agrees it. The imaging command is made here
from its checked numbers, and the mount's own limits hold as for any target.
A night of usual brightness (baseline) counts once the star has been
measured in it, not because frames were taken.
"""
import argparse
import functools
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np

import config
import interface
import records

SCHEMA = "askedfor#/$defs/request"
EXPOSURES = (16, 8, 4, 2)    # seconds, longest first: 16 is what Tabby's star and its darks use
LEAST = 30                   # minutes of an event worth going for, when the request does not say


def folder(cfg=None):
    """The shared folder, or None when there is none (or in the demo)."""
    if config.DEMO or not config.FILE.exists():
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
    base = folder()
    if not base:
        return None
    wanted = name.replace(" ", "").lower()
    for r in read(base)[0]:
        if r["id"] == wanted:
            return {"id": r["id"], "alt_id": "", "name": r["name"], "kind": "star", "ra": r["ra"], "dec": r["dec"]}
    return None


def settings_for(g):
    """(exposure, gain): the longest exposure at photometry's gain that a
    star this bright does not fill the camera's range in."""
    from instrument import PHOTOMETRY_GAIN
    from variables import trusted
    return next((e for e in EXPOSURES if trusted(e, PHOTOMETRY_GAIN) <= g), EXPOSURES[-1]), PHOTOMETRY_GAIN


def command(r, minutes, cfg):
    exposure, gain = settings_for(r["g"])
    wheel = [f.strip() for f in str((cfg.get("filterwheel") or {}).get("filters") or "").split(",") if f.strip()]
    band = r.get("filter") or ("L" if "L" in wheel else None)
    words = ["./shoot.py", r["id"], "--exposure", str(exposure), "--gain", str(gain)]
    if band in wheel:
        words += ["--filter", band]
    if cfg.get("guider"):
        words += ["--guide"]
    return " ".join([*words, "--minutes", f"{minutes:g}"]) 


def stretches(night, r, start=None, end=None, dark=None):
    """When the star is dark (or `dark`), high enough and clear of the skyline between
    two times: [(first, last index)], split where something is in the way."""
    alt, az = night.altaz_fixed([r["ra"]], [r["dec"]])
    good = (night.dark if dark is None else dark) & (alt[0] >= night.horizon(az[0], night.min_alt))
    if start:
        step = night.unix[1] - night.unix[0]
        good &= (night.unix > start.timestamp() - step) & (night.unix < end.timestamp() + step)
    edges = np.flatnonzero(np.diff(np.concatenate([[0], good.astype(int), [0]])))
    return [(int(a), int(b) - 1) for a, b in zip(edges[::2], edges[1::2])], alt[0], az[0]


def spans(night, runs, start=None, end=None):
    out = []
    for a, b in runs:
        s, e = night.local(a), night.local(b)
        s, e = (max(s, start), min(e, end)) if start else (s, e)
        if s < e:
            out.append((s, e))
    return out


def measured(session, r):
    """How many points of a light curve a session gave of the star
    (variables.py's measurements), or None when it has not been measured."""
    from variables import BIN
    try:
        record = json.loads((session / f"variables-{BIN}.json").read_text(encoding="utf-8"))
        at = np.array([s[:2] for s in record["stars"]], dtype=float)
    except (OSError, ValueError, KeyError, IndexError):
        return None
    if not len(at):
        return 0
    apart = np.hypot((at[:, 0] - r["ra"]) * np.cos(np.radians(r["dec"])), at[:, 1] - r["dec"]) * 3600
    i = int(np.argmin(apart))
    return sum(1 for row in record["flux"] if row[i]) if apart[i] < 3 and record["alone"][i] else 0


def sessions(r):
    """Each run of the star: frames taken, frames the quality pass kept
    (None: no pass yet), points measured, and whether it fell in an event."""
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
        inside = any(when(e["start"]) - timedelta(hours=1) <= began <= when(e["end"]) for e in r.get("events", []))
        out.append({"session": s.name, "started": f"{began:%Y-%m-%dT%H:%M:%SZ}", "frames": frames, "kept": kept,
                    "points": measured(s, r), "in_event": inside})
    return out


def baseline_nights(r, runs):
    """The nights outside its events with enough points of it measured."""
    from variables import LEAST as POINTS
    return {(when(s["started"]) - timedelta(hours=12)).date() for s in runs
            if not s["in_event"] and (s["points"] or 0) >= POINTS}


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
            e = events[0]
            begin, end = when(e["start"]), when(e["end"])
            least = e.get("least_minutes", LEAST)
        else:
            want = r.get("baseline")
            nights = baseline_nights(r, kept)
            if not want or len(nights) >= want["nights"]:
                continue
            begin = end = None
            least = want["minutes"]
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
        length = int((window[1] - window[0]).total_seconds() // 60) if window and events else least + patrol.OVERHEAD
        later = sorted(when(e["start"]) for e in r.get("events", []) if when(e["start"]) > last)
        span = lambda a, b: [f"{a:%Y-%m-%d}", f"{b:%Y-%m-%d}"]    # noqa: E731
        what = events[0]["what"] if events else f"its usual brightness, night {len(nights) + 1} of {want['nights']}"
        out.append({"programme": r["id"], "field": r["name"], "minutes": length, "mosaic": False, "panels": 1,
                    "command": command(r, int(length - patrol.OVERHEAD), cfg), "window": list(window) if window else None,
                    "best_time": night.local(best) if best is not None else None,
                    "best_altitude_deg": round(float(alt[best]), 1) if best is not None else None,
                    "direction": compass(az[best]) if best is not None else None,
                    "last_run": when(kept[-1]["started"]) if kept else None,
                    "watch": [{"what": what, "source": r["source"], "tonight": bool(events),
                               "window": span(begin, end) if events else None,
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
        exposure, gain = settings_for(r["g"])
        events = [check_event(r, e, cfg) for e in r.get("events", []) if now < when(e["end"]) and when(e["start"]) < until]
        runs = sessions(r)
        out.append({"request": r, "exposure_s": exposure, "gain": gain, "events": events, "sessions": runs})
        say(f"{r['id']} ({r['name']}, G {r['g']:g}, from {r['from']}): {r['status']}; "
            f"{exposure:g} s at gain {gain}; {len(runs)} run(s), {len(baseline_nights(r, runs))} of "
            f"{(r.get('baseline') or {}).get('nights', 0)} baseline nights measured")
        say(f"  {r['why']}")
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
