#!/usr/bin/env python3
"""The evening's briefing (docs/night-planner.md). The script gathers the
facts, so nothing is forgotten; the agent weighs them and writes the
briefing; the page shows it, web/planning.html.

    ./ty plan                      gather tonight's facts: the sky, every candidate, what was done on each
    ./ty plan --brief FILE         put the agent's written briefing (JSON) on the page
    ./ty plan --date 2027-01-09    a later night's facts: places and events, no weather; nothing is written
    ./ty plan --demo               the example site and made-up weather, kept under demo/

Add --json for the facts in full, which is what the briefing is written from.
It schedules, moves and sends nothing: what the talk settles goes into
./schedule.py as always. Kept in cache/nightplan/DATE/ (the evening's date):
report.json and briefing.json.
"""
import argparse
import json
import os
import re
import shutil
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


def check(brief, report):
    """What is wrong with the times a briefing gives: a target that is not in
    the facts, a time it cannot be seen, or two at once with the GoTo and
    lost frames counted. Fills in each target's end."""
    from planning import nightreport
    have = {c["id"]: c for c in report["candidates"]}
    wrong, timed = [], []
    for t in brief["targets"]:
        c = have.get(t["candidate"])
        if not c:
            wrong.append(f"{t['candidate']} is not in tonight's facts")
            continue
        if not t.get("start"):
            continue
        start = moment(t["start"], report)
        end = start + timedelta(minutes=nightreport.block_of(c, t["minutes"], report.get("costs"))["minutes"])
        t["end"] = clock(end)
        if not any(a - SLACK <= start and end <= b + SLACK for a, b in spans(c["windows"])):
            wrong.append(f"{t['name']}: {clock(start)}-{clock(end)} with its GoTo is outside "
                         + (", ".join(f"{clock(a)}-{clock(b)}" for a, b in spans(c["windows"])) or "any time it can be seen"))
        timed.append((start, end, t["name"]))
    timed.sort()
    wrong += [f"{a[2]} runs to {clock(a[1])}, over {b[2]} at {clock(b[0])}" for a, b in zip(timed, timed[1:]) if a[1] > b[0] + SLACK]
    wrong += [f"also: {x['candidate']} is not in tonight's facts" for x in brief["also"] if x["candidate"] not in have]
    return wrong


def publish(path, report):
    """Check a written briefing, keep it and bring its pictures into web/."""
    try:
        brief = {"changes": [], "also": [], **json.loads(Path(path).read_text(encoding="utf-8"))}
        records.check(brief, "nightplan#/$defs/briefing")
    except (OSError, ValueError) as problem:
        raise interface.Refusal("INVALID_REQUEST", f"{path} is not a briefing: {problem}") from None
    wrong = check(brief, report)
    if wrong:
        raise interface.Refusal("INVALID_REQUEST", "Not published. " + "; ".join(wrong))
    web = config.DATA / "web"
    for t in brief["targets"]:
        for p in t.get("pictures", []):
            kept = web / p["file"]
            if not kept.is_file():             # a figure from elsewhere comes in under its own name
                source = Path(p["file"]).expanduser()
                if not source.is_file():
                    raise interface.Refusal("INVALID_REQUEST", f"Not published. There is no picture {p['file']}.")
                (web / "planning").mkdir(parents=True, exist_ok=True)
                shutil.copyfile(source, web / "planning" / source.name)
                p["file"] = f"planning/{source.name}"
    brief["written"] = datetime.now(ZoneInfo(report["site"]["timezone"])).isoformat(timespec="minutes")
    records.write(folder(report["evening"]) / "briefing.json", brief)
    return brief


def say(report):
    """The facts in short: the sky, what is dated, and the rest by name."""
    c = report["conditions"]
    print(f"Evening of {report['evening']}. " + ("No forecast." if c.get("spells") is None else
          "Clear: " + (", ".join(f"{clock(a)}-{clock(b)}" for a, b in spans((s["from"], s["to"]) for s in c["spells"])) or "no spell forecast")
          + f". {c['verdict']}, mean cloud {c['mean_cloud']}%."))
    kinds = {}
    for x in report["candidates"]:
        kinds.setdefault(x["kind"], []).append(x["id"] + (f" ({x['event']['what']})" if x["event"] else "")
                                               + ("" if x["state"] in ("possible", "not while clear") else f" [{x['state']}]"))
    for kind, names in kinds.items():
        print(f"  {kind}: {', '.join(names)}")
    for s in report["sources"]:
        if s["state"] == "missing":
            print(f"  MISSING {s['name']}: {s['why']}")


def write_page(report):
    from planning import nightpage
    out = config.DATA / "web" / "planning.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    part = out.with_suffix(".part")
    part.write_text(nightpage.page(report, records.read(folder(report["evening"]) / "briefing.json", None)), encoding="utf-8")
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
        publish(args.brief, report)
    else:
        report = nightreport.gather(config.load(), args.date, demo=bool(config.DEMO))
        if not args.date:
            records.write(folder(report["evening"]) / "report.json", report, schema="nightplan", stamp=True)
        say(report)
    if not args.date:
        print(f"The page: {write_page(report)}" + ("" if (folder(report["evening"]) / "briefing.json").exists()
                                                  else ", waiting for the briefing (--brief FILE)"))
    return report


def main():
    parser = argparse.ArgumentParser(description="The evening's facts, and the briefing written from them.")
    parser.add_argument("--date", type=date_type.fromisoformat, help="a later night, with no weather; writes nothing")
    parser.add_argument("--brief", metavar="FILE", help="put the written briefing (JSON) on the page")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--demo", action="store_true", help="the example site and made-up weather")
    args = parser.parse_args()
    if args.demo and not config.DEMO:        # config reads it once, as it is imported
        os.environ["TY_DEMO"] = "1"
        os.execv(sys.executable, [sys.executable, str(config.ROOT / "nightplan.py"), *sys.argv[1:]])
    interface.main("plan", lambda: work(args), args.json)


if __name__ == "__main__":
    main()
