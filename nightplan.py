#!/usr/bin/env python3
"""The evening's briefing (docs/night-planner.md). The script gathers the
facts, so nothing is forgotten (the dark hours, the Moon and the targets;
never the weather, which is a separate question); the agent weighs them and writes the
briefing; the page shows it, web/planning.html.

    ./ty plan                      gather tonight's facts: the Moon, every candidate, what was done on each
    ./ty plan --brief FILE         put the agent's written briefing (JSON) on the page
    ./ty plan --date 2027-01-09    a later night's facts; nothing is written
    ./ty plan --demo               the example site, kept under demo/

Add --json for the facts in full, which is what the briefing is written from.
It schedules, moves and sends nothing: what the talk settles goes into
./schedule.py as always. Kept in cache/nightplan/DATE/ (the evening's date):
report.json and briefing.json.

A briefing belongs to what was asked of the telescope when it was written
(inputs(): the programmes, the picture aims, the stars asked for, the
follow-ups owed). Once any of those changes the page says it is out of date,
until it is written again (20 December 2026: new aims and requests were
talked over while the page kept the morning's plan, under fresh figures).
"""
import argparse
import hashlib
import json
import os
import re
import sys
from datetime import date as date_type
from datetime import datetime, time, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import config
import interface
import records

SLACK = timedelta(seconds=90)      # times in a briefing are to the minute


def folder(evening):
    return config.DATA / "cache" / "nightplan" / str(evening)


def moment(text, report):
    """HH:MM within the observing night, as a time."""
    day = date_type.fromisoformat(report["evening"])
    at = time(*map(int, text.split(":")))
    return datetime.combine(day if at.hour >= 12 else day + timedelta(days=1), at,
                            tzinfo=ZoneInfo(report["site"]["timezone"]))


def spans(rows):
    return [(datetime.fromisoformat(a), datetime.fromisoformat(b)) for a, b in rows]


def clock(at):
    return f"{at:%H:%M}"


def moon_at(report, at, c):
    """Whether the Moon is in the way at a step's start, in plain words."""
    import sky
    m = min(report["conditions"]["moon"]["hours"], key=lambda h: abs(datetime.fromisoformat(h["time"]) - at), default=None)
    if not m:
        return ""
    if m["altitude_deg"] <= 0:
        return "Moon down"
    if m["altitude_deg"] < 15:
        return "Moon low"
    apart = float(sky.separation(c["ra"], c["dec"], m["ra"], m["dec"]))
    return "Far from the Moon" if apart >= 60 else "Not far from the Moon" if apart >= 30 else "Close to the Moon"


def check(brief, report):
    """What is wrong with a briefing's schedule: a candidate that is not in
    the facts, a time it cannot be seen, or two at once with the GoTo and
    lost frames counted. Fills in when each step ends, and the Moon."""
    from planning import nightreport
    have = {c["id"]: c for c in report["candidates"]}
    wrong = [f"{x['candidate']} is not in tonight's facts" for x in brief["targets"] + brief["also"] if x["candidate"] not in have]
    told = {t["candidate"] for t in brief["targets"]}
    # Every picture in progress that can be seen tonight is weighed in the
    # briefing, as a target or under "also", never left out (the owner,
    # 20 December 2026: pictures asked for were missing from the page).
    named = told | {x["candidate"] for x in brief["also"]}
    wrong += [f"{c['id']} (a picture in progress, visible tonight) is not in the briefing: a target or under also"
              for c in report["candidates"] if c.get("kind") == "picture in progress" and c.get("windows")
              and c["id"] not in named]
    wrong += [f"{s['name']} is in the schedule but not among the targets" for s in brief["schedule"] if s.get("candidate") and s["candidate"] not in told]
    timed = []
    for s in brief["schedule"]:
        start = end = moment(s["start"], report)
        if s.get("candidate"):
            c = have.get(s["candidate"])
            if not c:
                wrong.append(f"{s['candidate']} is not in tonight's facts")
                continue
            end = start + timedelta(minutes=nightreport.block_of(c, s["minutes"], report.get("costs"))["minutes"])
            s["end"] = clock(end)
            s["moon"] = moon_at(report, start, c)
            if not any(a - SLACK <= start and end <= b + SLACK for a, b in spans(c["windows"])):
                wrong.append(f"{s['name']}: {clock(start)}-{clock(end)} with its GoTo is outside "
                             + (", ".join(f"{clock(a)}-{clock(b)}" for a, b in spans(c["windows"])) or "any time it can be seen"))
        timed.append((start, end, s["name"]))
    timed.sort()
    return wrong + [f"{a[2]} runs to {clock(a[1])}, over {b[2]} at {clock(b[0])}"
                    for a, b in zip(timed, timed[1:]) if a[1] > b[0] + SLACK]


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, default=str).encode()).hexdigest()[:12]


def weighed(asked, report):
    """The digest a briefing names as what it was written from: what was asked
    (inputs), and how far each candidate had got when the facts were gathered
    (its state, the frames taken and whether they are calibrated)."""
    return digest([asked, {c["id"]: [c["state"], c["done"]] for c in report["candidates"]}])


def inputs():
    """{what: digest} of everything asked of the telescope, as it is now:
    what a briefing is weighed from and nothing else tells it has changed.
    Read from this computer's files in a moment, with no network."""
    import askedfor
    import goals
    import obligations
    from planning import pictures
    out = {f"the programme {name}": digest(path.read_text(encoding="utf-8")) for name, path in goals.files()}
    out |= {f"the picture aim for {p['target']}": digest(p) for p in pictures.aims()}
    base = askedfor.folder()
    if base:
        out |= {f"the request for {p.stem}": digest(p.read_text(encoding="utf-8")) for p in sorted((base / "requests").glob("*.json"))}
    if not config.DEMO:
        out |= {f"the follow-up: {o['what']}": digest([o["why"], o["until"]]) for o in obligations.open_ones()}
    return out


def outdated(report, brief, now=None, current=None):
    """Why a kept briefing no longer stands, in words; [] when it does, or
    when there is none."""
    if not brief:
        return []
    sunrise = report["conditions"].get("sunrise")
    if sunrise and (now or datetime.now(ZoneInfo("UTC"))) > datetime.fromisoformat(sunrise):
        return ["that night is over"]
    had, have = brief.get("inputs"), inputs() if current is None else current
    if had is None:
        return ["it does not say what it was written from"]
    return ([f"{k} is new" for k in have if k not in had] + [f"{k} has changed" for k in have if k in had and had[k] != have[k]]
            + [f"{k} is gone" for k in had if k not in have])


def publish(path, report):
    """Check a written briefing, and keep it: only one written from the
    facts as they stand, by someone who has seen the one it replaces."""
    current = inputs()
    if report.get("inputs") != current:
        raise interface.Refusal("INVALID_REQUEST", "Not published: what is asked of the telescope has changed since the facts were gathered. "
                                "Run ./ty plan --json again and weigh the briefing afresh.")
    try:
        brief = {"schedule": [], "changes": [], "also": [], **json.loads(Path(path).read_text(encoding="utf-8"))}
        records.check(brief, "nightplan#/$defs/briefing")
    except (OSError, ValueError) as problem:
        raise interface.Refusal("INVALID_REQUEST", f"{path} is not a briefing: {problem}") from None
    if brief["facts"] != report["facts"]:
        raise interface.Refusal("INVALID_REQUEST", f"Not published: it was written from facts {brief['facts']}, and they are now {report['facts']}. "
                                "Read them (./ty plan --json) and weigh the briefing afresh.")
    wrong = check(brief, report)
    if wrong:
        raise interface.Refusal("INVALID_REQUEST", "Not published. " + "; ".join(wrong))
    kept = folder(report["evening"]) / "briefing.json"
    with records.locked(kept):
        there = (records.read(kept) or {}).get("written")
        if brief["replaces"] != there:
            raise interface.Refusal("INVALID_REQUEST", f"Not published: the briefing on the page was written {there or 'never'}, and this one replaces "
                                    f"{brief['replaces'] or 'none'}. Read {kept}, then say it in `replaces`.")
        brief["inputs"] = current
        brief["written"] = datetime.now(ZoneInfo(report["site"]["timezone"])).isoformat(timespec="milliseconds")
        records.write(kept, brief)
    return brief


def say(report):
    """The facts in short: the sky, what is dated, and the rest by name."""
    c = report["conditions"]
    d, m = c["darkness"], c["moon"]
    print(f"Evening of {report['evening']}. " + (f"Dark {d['start'][11:16]}-{d['end'][11:16]}" if d.get("start") else "No full darkness")
          + f"; Moon {m['illumination']}% lit" + (f", rises {m['rise'][11:16]}" if m.get("rise") else "") + (f", sets {m['set'][11:16]}" if m.get("set") else "") + ".")
    kinds = {}
    for x in report["candidates"]:
        kinds.setdefault(x["kind"], []).append(x["id"] + (f" ({x['event']['what']})" if x["event"] else "")
                                               + ("" if x["state"] == "possible" else f" [{x['state']}]"))
    for kind, names in kinds.items():
        print(f"  {kind}: {', '.join(names)}")
    for s in report["sources"]:
        if s["state"] == "missing":
            print(f"  MISSING {s['name']}: {s['why']}")


def render(report):
    """The page as it stands now, saying so if its briefing is out of date."""
    from planning import nightpage
    brief = records.read(folder(report["evening"]) / "briefing.json")
    return nightpage.page(report, brief, outdated(report, brief))


def served(written, port=8080):
    """Whether the status page's server gives out this briefing: True, False,
    or None when no server answers."""
    import urllib.request
    try:
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(f"http://127.0.0.1:{port}/planning.html", timeout=10) as r:
            return f'content="{written}"' in r.read().decode("utf-8")
    except OSError:
        return None


def write_page(report):
    out = config.DATA / "web" / "planning.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    part = out.with_suffix(".part")
    part.write_text(render(report), encoding="utf-8")
    part.replace(out)
    return out


def newest():
    """The facts last gathered, which the briefing was written from."""
    kept = sorted(p for p in folder("x").parent.glob("*/report.json") if re.fullmatch(r"\d{4}-\d\d-\d\d", p.parent.name))
    if not kept:
        raise interface.Refusal("INVALID_REQUEST", "No facts gathered yet: run ./ty plan first.")
    return records.read(kept[-1])


def work(args):
    from planning import nightreport
    if args.brief:
        report = newest()
        brief = publish(args.brief, report)
    else:
        asked = None if args.date else inputs()      # before the gathering: a change during it is then seen
        report = nightreport.gather(config.load(), args.date, demo=bool(config.DEMO))
        if not args.date:
            before = records.read(folder(report["evening"]) / "briefing.json") or {}
            report |= {"inputs": asked, "facts": weighed(asked, report), "briefing": before.get("written")}
            records.write(folder(report["evening"]) / "report.json", report, schema="nightplan", stamp=True)
        say(report)
    if args.date:
        return report
    print(f"The page: {write_page(report)}")
    if args.brief:
        on = None if config.DEMO else served(brief["written"])
        print(f"Published, written {brief['written']}. " + {True: "The served page shows it.", None: "No server was asked or answered, so the served page is not checked."}.get(
            on, "NOT on the served page: look at ./ty jobs serve."))
        return report | {"briefing": brief["written"], "served": on}
    kept = records.read(folder(report["evening"]) / "briefing.json")
    why = outdated(report, kept)
    print(f"Facts {report['facts']}. " + ("No briefing yet: write it (--brief FILE)." if not kept else
          f"The briefing written {kept['written']} " + (f"is OUT OF DATE: {'; '.join(why)}. Write it again." if why else "stands.")))
    return report


def main():
    parser = argparse.ArgumentParser(description="The evening's facts, and the briefing written from them.")
    parser.add_argument("--date", type=date_type.fromisoformat, help="a later night; writes nothing")
    parser.add_argument("--brief", metavar="FILE", help="put the written briefing (JSON) on the page")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--demo", action="store_true", help="the example site")
    args = parser.parse_args()
    if args.demo and not config.DEMO:        # config reads it once, as it is imported
        os.environ["TY_DEMO"] = "1"
        os.execv(sys.executable, [sys.executable, str(config.ROOT / "nightplan.py"), *sys.argv[1:]])
    interface.main("plan", lambda: work(args), args.json)


if __name__ == "__main__":
    main()
