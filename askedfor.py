#!/usr/bin/env python3
"""Stars another project would like this telescope to watch, read from a
folder the two share into the night's plan.

    ./askedfor.py          every request, and what the skyline leaves of its dates

The folder is [plan] requests in config.toml (none: nothing here runs), one
requests/ID.json a star (schemas/askedfor.schema.json). This only reads it.

A request is data, never a command: the planner makes the imaging command
here from its checked numbers, and the mount's own limits hold as for any
target. An event (an eclipse, say) is planned on its night for as long as
the star is dark and clear of the measured skyline; the nights of usual
brightness (baseline) are planned on any other night until there are enough.
"""
import argparse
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
    return " ".join([*words, "--minutes", f"{minutes:g}"])     # the minutes last: fitted() changes them


def fitted(row, minutes):
    """An event's row cut to the minutes there are, GoTo included, or None
    when they are fewer than it is worth."""
    import patrol
    imaging = int(minutes - patrol.overhead(None))
    if imaging < row["least_minutes"]:
        return None
    return dict(row, minutes=imaging, command=row["command"].rsplit(" ", 1)[0] + f" {imaging}")


def stretches(night, r, start=None, end=None):
    """When the star is dark, high enough and clear of the skyline between
    two times: [(first, last index)], split where something is in the way."""
    alt, az = night.altaz_fixed([r["ra"]], [r["dec"]])
    good = night.dark & (alt[0] >= night.horizon(az[0], night.min_alt))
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


def sessions(r):
    """Each run kept of the star: when, how many frames, and whether it fell in an event."""
    import stacking
    out = []
    for s in sorted((config.DATA / "frames" / stacking.folder_name(r["id"])).glob("*/")):
        frames = len(list(s.glob("light-*.fits")))
        try:
            began = datetime.strptime(s.name, "%Y%m%d-%H%M%S").astimezone(timezone.utc)
        except ValueError:
            continue
        if frames:
            inside = any(when(e["start"]) - timedelta(hours=1) <= began <= when(e["end"]) for e in r.get("events", []))
            out.append({"session": s.name, "started": f"{began:%Y-%m-%dT%H:%M:%SZ}", "frames": frames,
                        "in_event": inside})
    return out


def rows(night, cfg):
    """Tonight's requests as the discovery list's rows (programmeplan)."""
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
            nights = {(when(s["started"]) - timedelta(hours=12)).date() for s in kept if not s["in_event"]}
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
        length = int((window[1] - window[0]).total_seconds() // 60) if window and events else least
        later = sorted(when(e["start"]) for e in r.get("events", []) if when(e["start"]) > last)
        span = lambda a, b: [f"{a:%Y-%m-%d}", f"{b:%Y-%m-%d}"]    # noqa: E731
        what = events[0]["what"] if events else f"its usual brightness, night {len(nights) + 1} of {want['nights']}"
        out.append({"programme": r["id"], "field": r["name"], "minutes": length, "mosaic": False, "panels": 1,
                    "command": command(r, length, cfg), "window": list(window) if window else None,
                    "best_time": night.local(best) if best is not None else None,
                    "best_altitude_deg": round(float(alt[best]), 1) if best is not None else None,
                    "direction": compass(az[best]) if best is not None else None,
                    "last_run": when(kept[-1]["started"]) if kept else None,
                    "watch": [{"what": what, "source": r["source"], "tonight": bool(events),
                               "window": span(begin, end) if events else None,
                               "next": span(later[0], later[0]) if later else None}],
                    "request": r["from"], "timed": bool(events), "least_minutes": least, "why": what})
    return out


def check_event(r, e, cfg):
    """What is left of an event from here, by the planner's own skyline."""
    import sky
    begin, end = when(e["start"]), when(e["end"])
    middle = when(e["middle"]) if e.get("middle") else None
    from zoneinfo import ZoneInfo
    # The night it falls in: noon to noon, here.
    date = (begin.astimezone(ZoneInfo(cfg["site"]["timezone"])) - timedelta(hours=12)).date()
    night = sky.Night(cfg, date=date, now=begin - timedelta(days=2))
    runs, alt, _ = stretches(night, r, begin, end)
    clear = spans(night, runs, begin, end)
    minutes = round(sum((b - a).total_seconds() for a, b in clear) / 60)
    whole = (end - begin).total_seconds() / 60
    longest = max(((b - a).total_seconds() / 60 for a, b in clear), default=0)
    mid = int(np.argmin(np.abs(night.unix - (middle or begin + (end - begin) / 2).timestamp())))
    utc = lambda t: f"{t.astimezone(timezone.utc):%Y-%m-%dT%H:%MZ}"   # noqa: E731
    return {"start": e["start"], "end": e["end"],
            "state": "blocked" if not clear else "too short" if longest < e.get("least_minutes", LEAST)
            else "clear" if minutes >= whole - 15 else "partly clear",
            "clear": [[utc(a), utc(b)] for a, b in clear], "clear_minutes": minutes,
            "middle_clear": any(a <= middle <= b for a, b in clear) if middle else None,
            "middle_altitude_deg": round(float(alt[mid]), 1),
            "moon_percent": round(100 * float(night.moon_illum[mid])), "moon_up": bool(night.moon_alt[mid] > 0)}


def run(args, say=print):
    cfg = config.load()
    base = folder(cfg)
    if not base:
        raise interface.Refusal("NO_CONFIG", "No shared folder: set [plan] requests in config.toml.")
    good, bad = read(base)
    now = datetime.now(timezone.utc)
    out = []
    for r in good:
        exposure, gain = settings_for(r["g"])
        events = [check_event(r, e, cfg) for e in r.get("events", []) if when(e["end"]) > now]
        runs = sessions(r)
        out.append({"request": r, "exposure_s": exposure, "gain": gain, "events": events, "sessions": runs})
        say(f"{r['id']} ({r['name']}, G {r['g']:g}, from {r['from']}): {r['status']}; "
            f"{exposure:g} s at gain {gain}; {len(runs)} run(s) kept")
        for e in events:
            say(f"  {e['start']} to {e['end']}: {e['state']}"
                + (", " + ", ".join(f"{s[11:16]}-{f[11:16]}" for s, f in e["clear"]) if e["clear"] else "")
                + f"; Moon {e['moon_percent']}%{'' if e['moon_up'] else ', down'}")
    for name, why in bad.items():
        say(f"{name}: NOT USED: {why}")
    return {"folder": str(base), "requests": out, "refused": bad}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--json", action="store_true", help="answer in JSON")
    args = ap.parse_args()
    interface.main("askedfor", lambda: run(args), args.json)


if __name__ == "__main__":
    main()
