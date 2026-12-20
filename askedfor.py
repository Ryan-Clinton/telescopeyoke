#!/usr/bin/env python3
"""Stars another project asks this telescope to watch, and what it can do
about each: the two sides share a folder instead of sending messages.

    ./askedfor.py                     every request, and what the skyline leaves of it
    ./askedfor.py --answer            write the answers that are out of date
    ./askedfor.py --answer --push     and commit and push them (when a night is planned)
    ./askedfor.py --note ID "words"   words of ours on one request, kept in its answer

The folder is [plan] requests in config.toml (none: nothing here runs). In
it, requests/ID.json is written only by the project that asks and
answers/ID.json only by this program, so the two never edit one file. The
shapes are schemas/askedfor.schema.json; the folder's README is the protocol.

A request is data, never a command: the planner makes the imaging command
here from its checked numbers, and the mount's own limits hold as for any
target. An event (an eclipse, say) is planned on its night for as long as
the star is dark and clear of the measured skyline; the nights of usual
brightness (baseline) are planned on any other night until there are enough.
Nothing here moves the mount or uses the camera.
"""
import argparse
import hashlib
import json
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np

import config
import interface
import records

SCHEMA = "askedfor#/$defs/request"
ANSWER = "askedfor#/$defs/answer"
EXPOSURES = (16, 8, 4, 2)    # seconds, longest first: 16 is what Tabby's star and its darks use
LEAST = 30                   # minutes of an event worth going for, when the request does not say
VERSION = 1                  # of how an answer is worked out: a change makes them all again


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


def basis(r, cfg):
    """What an answer rests on: the request, the skyline, the frames kept
    and which events are past. The same, and the answer stands."""
    past = [when(e["end"]) < datetime.now(timezone.utc) for e in r.get("events", [])]
    text = json.dumps([VERSION, r, cfg["horizon"], past, sessions(r)], sort_keys=True, default=str)
    return hashlib.sha256(text.encode()).hexdigest()[:16]


def answer(r, cfg, note=None):
    exposure, gain = settings_for(r["g"])
    now = datetime.now(timezone.utc)
    events = [dict(check_event(r, e, cfg), past=when(e["end"]) < now) for e in r.get("events", [])]
    return {"version": 1, "id": r["id"], "basis": basis(r, cfg), "checked": f"{now:%Y-%m-%dT%H:%M:%SZ}",
            "state": "planned" if r["status"] == "open" else "withdrawn", "problem": None,
            "exposure_s": exposure, "gain": gain, "events": events, "sessions": sessions(r), "note": note}


def kept(base, name):
    try:
        return json.loads((base / "answers" / f"{name}.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def write_answers(base, cfg, notes=None):
    """Write each answer whose basis has changed. Returns their files."""
    good, bad = read(base)
    out = []
    for r in good:
        old = kept(base, r["id"])
        note = (notes or {}).get(r["id"], old.get("note"))
        if old.get("basis") != basis(r, cfg) or note != old.get("note"):
            out.append((r["id"], answer(r, cfg, note)))
    for name, why in bad.items():
        old = kept(base, name)
        if old.get("problem") != why:
            out.append((name, {"version": 1, "id": name, "basis": None, "state": "refused", "problem": why,
                               "checked": f"{datetime.now(timezone.utc):%Y-%m-%dT%H:%M:%SZ}",
                               "events": [], "sessions": old.get("sessions", []), "note": old.get("note")}))
    paths = []
    for name, record in out:
        path = base / "answers" / f"{name}.json"
        records.write(path, record, schema=ANSWER)
        paths.append(path)
    return paths


def git(base, *words):
    done = subprocess.run(["git", "-C", str(base), *words], capture_output=True, text=True, timeout=120)
    if done.returncode:
        raise interface.Refusal("INVALID_REQUEST", f"git {words[0]}: {(done.stderr or done.stdout).strip()[-300:]}")
    return done.stdout


def push(base):
    """Commit the answers alone and push them, over whatever came meanwhile."""
    git(base, "add", "--", "answers")
    if git(base, "status", "--porcelain", "--", "answers").strip():
        git(base, "commit", "-q", "-m", "Telescope: answers to the stars asked for", "--", "answers")
    git(base, "pull", "--rebase", "--autostash", "-q")
    if git(base, "rev-list", "@{u}..HEAD").strip():
        git(base, "push", "-q")


def run(args, say=print):
    cfg = config.load()
    base = folder(cfg)
    if not base:
        raise interface.Refusal("NO_CONFIG", "No shared folder: set [plan] requests in config.toml.")
    good, bad = read(base)
    notes = None
    if args.note:
        name, words = args.note
        if name not in {r["id"] for r in good}:
            raise interface.Refusal("TARGET_UNKNOWN", f"No request {name}.")
        notes = {name: words}
    written = []
    if args.answer or args.push or notes:
        if args.push:
            git(base, "pull", "--rebase", "--autostash", "-q")
            good, bad = read(base)
        written = write_answers(base, cfg, notes)
        if args.push:
            push(base)
        for path in written:
            say(f"answered {path.stem}")
    else:
        for r in good:
            a = kept(base, r["id"])
            if a.get("basis") != basis(r, cfg):
                a = answer(r, cfg, a.get("note"))
            say(f"{r['id']} ({r['name']}, G {r['g']:g}, from {r['from']}): {r['status']}; "
                f"{a['exposure_s']:g} s at gain {a['gain']}; {len(a['sessions'])} run(s) kept")
            for e in a["events"]:
                if not e["past"]:
                    say(f"  {e['start']} to {e['end']}: {e['state']}"
                        + (", " + ", ".join(f"{s[11:16]}-{f[11:16]}" for s, f in e["clear"]) if e["clear"] else "")
                        + f"; Moon {e['moon_percent']}%{'' if e['moon_up'] else ', down'}")
        for name, why in bad.items():
            say(f"{name}: NOT USED: {why}")
    return {"folder": str(base), "requests": good, "refused": bad, "answered": [p.stem for p in written]}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--answer", action="store_true", help="write the answers that are out of date")
    ap.add_argument("--push", action="store_true", help="with the answers written, commit and push them")
    ap.add_argument("--note", nargs=2, metavar=("ID", "WORDS"), help="words of ours kept in one answer")
    ap.add_argument("--json", action="store_true", help="answer in JSON")
    args = ap.parse_args()
    interface.main("askedfor", lambda: run(args), args.json)


if __name__ == "__main__":
    main()
