#!/usr/bin/env python3
"""The evening's plan: one report of everything the night could hold, the
agent's recommendation checked against it, and what the person agreed
(docs/night-planner.md).

    ./ty plan                          gather tonight's report, write web/planning.html, say it in a screen
    ./ty plan --date 2027-01-09        a later night: places and events, no weather; nothing is written
    ./ty plan --recommend FILE         check a recommendation (JSON) and keep it as the next revision
    ./ty plan --agree "THEIR WORDS"    the person agreed the newest revision (--revision N for another)
    ./ty plan --demo                   the example site and made-up weather, kept under demo/

Add --json for the whole answer. It informs: nothing here schedules, moves,
captures or sends anything. The agreed steps are left in steps.json for
`./schedule.py replan`, which the agent runs.

Kept in cache/nightplan/DATE/ (the evening's date): report.json, and
plans.json with every revision in order. A revision is never changed except
to add its agreement. The plan in force is the newest agreed one, whatever
was proposed since; agreed() is the one answer to that.
"""
import argparse
import json
import os
import re
import shlex
import sys
from datetime import date as date_type
from datetime import datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

import config
import interface
import records

OLD_REPORT_H = 3             # a report older than this is said when a plan is checked against it
SLACK_S = 90                 # seconds a step may stand outside its window or over its neighbour: times are to the minute
SCHEMA = "nightplan"
PLAN = "nightplan#/$defs/plan"
CLOSED = ("not up", "behind the skyline", "beyond the mount's reach", "only in twilight", "not ready", "done")
OBSERVES = ("shoot.py", "patrol.py", "mosaic.py")     # what takes frames of a target; a bare GoTo does not


def folder(evening):
    return config.DATA / "cache" / "nightplan" / str(evening)


def this_evening(cfg=None, now=None):
    """The evening being planned or observed, noon to noon at the site."""
    import outcome
    now = now or datetime.now(timezone.utc)
    if now.tzinfo:
        zone = (cfg or config.load())["site"]["timezone"]
        now = now.astimezone(ZoneInfo(zone)).replace(tzinfo=None)
    return outcome.evening_of(now).isoformat()


def planned_evening(cfg, now=None):
    """The evening a plan is made for: this one, or the coming one when its
    report was already made in the morning (sky.Night's rule, after dawn)."""
    evening = this_evening(cfg, now)
    coming = (date_type.fromisoformat(evening) + timedelta(days=1)).isoformat()
    return coming if (folder(coming) / "report.json").exists() else evening


def revisions(evening):
    return records.read(folder(evening) / "plans.json", {}).get("revisions", [])


def agreed(evening=None, now=None):
    """The plan in force for an evening (this one's unless named): the
    newest agreed revision, or None."""
    if evening is None:
        try:
            evening = this_evening(now=now)
        except SystemExit:           # no site set: nothing can have been planned
            return None
    return next((r for r in reversed(revisions(evening)) if r.get("agreed")), None)


def named(plan):
    """Every candidate a revision uses, as a step or a fallback, in order."""
    ids = [s["candidate"] for s in plan["steps"]] + [c for f in plan["fallbacks"] for c in f["candidates"]]
    return list(dict.fromkeys(ids))


# --- the check -------------------------------------------------------------------

def moment(text, report):
    """A step's start, as ISO or HH:MM: the one within the observing night."""
    zone = ZoneInfo(report["site"]["timezone"])
    if re.fullmatch(r"\d{1,2}:\d{2}", str(text)):
        day = date_type.fromisoformat(report["evening"])
        at = time(*map(int, text.split(":")))
        return datetime.combine(day if at.hour >= 12 else day + timedelta(days=1), at, tzinfo=zone)
    at = datetime.fromisoformat(str(text))
    return at if at.tzinfo else at.replace(tzinfo=zone)


def spans(rows):
    return [(datetime.fromisoformat(a), datetime.fromisoformat(b)) for a, b in rows]


def holds(rows, start, end):
    slack = timedelta(seconds=SLACK_S)
    return any(a - slack <= start and end <= b + slack for a, b in spans(rows))


def observes(command):
    words = shlex.split(command or "")
    return bool(words) and words[0].rsplit("/", 1)[-1] in OBSERVES


def command_for(candidate, minutes):
    """The candidate's command for this many minutes of light. Only
    shoot.py's --minutes is the whole light; patrol.py's is each field's."""
    words = shlex.split(candidate["command"])
    if words[0].endswith("shoot.py") and "--minutes" in words:
        words[words.index("--minutes") + 1] = f"{minutes:g}"
    return words


def clock(at):
    return at.strftime("%H:%M")


def check(plan, report, now=None):
    """(the plan with its steps' times, cost and own copy of its candidates,
    what refuses it, what to be warned of)."""
    from planning import nightreport
    now = now or datetime.now(timezone.utc)
    have = {c["id"]: c for c in report["candidates"]}
    costs = report.get("costs")
    wrong, warn, steps = [], [], []
    for n, s in enumerate(plan["steps"], 1):
        c = have.get(s["candidate"])
        if not c:
            wrong.append(f"step {n}: {s['candidate']} is not in the current report")
            continue
        label = f"step {n}, {c['id']}"
        try:
            start = moment(s["start"], report)
        except ValueError:
            wrong.append(f"{label}: its start, {s['start']!r}, is neither HH:MM nor a full time")
            continue
        block = nightreport.block_of(c, s["minutes"], costs)
        end = start + timedelta(minutes=block["minutes"])
        if c["state"] in (*CLOSED, "too short"):
            wrong.append(f"{label}: {c['state']} tonight" + (f" ({'; '.join(c['limits'])})" if c["limits"] else ""))
        elif not holds(c["windows"], start, end):
            wrong.append(f"{label}: {clock(start)}-{clock(end)} with its overheads is outside its windows ("
                         + (", ".join(f"{clock(a)}-{clock(b)}" for a, b in spans(c["windows"])) or "none") + ")")
        if s["minutes"] < c["least_minutes"]:
            wrong.append(f"{label}: {s['minutes']:g} min is under its least, {c['least_minutes']}")
        if not observes(c["command"]):
            wrong.append(f"{label}: no command observes it" + (f" ({c['command']} does not)" if c["command"] else ""))
        elif report["conditions"].get("spells") is None:
            warn.append(f"{label}: there is no forecast to set it against")
        elif not holds(c["in_clear"], start, end):
            warn.append(f"{label}: {clock(start)}-{clock(end)} is not all in a clear spell of the forecast")
        if c.get("meridian") and start < datetime.fromisoformat(c["meridian"]) < end:
            warn.append(f"{label}: crosses the meridian about {clock(datetime.fromisoformat(c['meridian']))}; a re-centre after "
                        "that swings the tube over the pole, time not counted here")
        steps.append({"candidate": c["id"], "start": start.isoformat(), "end": end.isoformat(),
                      "minutes": s["minutes"], "block_minutes": block["minutes"], "overhead_minutes": block["overhead"],
                      "why": s["why"], "command": command_for(c, s["minutes"]) if c["command"] else None})
    steps.sort(key=lambda s: datetime.fromisoformat(s["start"]))
    for a, b in zip(steps, steps[1:]):
        over = datetime.fromisoformat(a["end"]) - datetime.fromisoformat(b["start"])
        if over > timedelta(seconds=SLACK_S):
            wrong.append(f"{a['candidate']} and {b['candidate']} overlap by {over.total_seconds() / 60:.0f} min "
                         f"once overheads are counted ({a['overhead_minutes']:g} min of the first is not light)")
    for f in plan["fallbacks"]:
        for i in f["candidates"]:
            c = have.get(i)
            if not c:
                wrong.append(f"fallback {f['when']!r}: {i} is not in the current report")
            elif c["state"] in CLOSED:
                wrong.append(f"fallback {f['when']!r}: {i} is {c['state']} tonight")
            elif f.get("least_minutes") is not None and f["least_minutes"] < c["least_minutes"]:
                warn.append(f"fallback {f['when']!r}: {f['least_minutes']:g} min is under {i}'s least, {c['least_minutes']}")
    said = {s["candidate"] for s in plan["steps"]} | {x["candidate"] for x in plan["left_out"]}
    for x in plan["left_out"]:
        if x["candidate"] not in have:
            warn.append(f"left out: {x['candidate']} is not in the current report")
    for c in report["candidates"]:
        if c["event"] and c["state"] in ("possible", "not while clear") and c["id"] not in said:
            warn.append(f"{c['id']}: a dated event tonight, neither planned nor explained in left_out")
    age = (now - datetime.fromisoformat(report["made"])).total_seconds() / 3600
    if age > OLD_REPORT_H:
        warn.append(f"the report is {age:.1f} h old: run ./ty plan again before relying on it")
    plan = dict(plan, steps=steps)
    plan["candidates"] = {i: {k: have[i][k] for k in ("name", "kind", "from", "question", "windows", "in_clear", "least_minutes",
                                                      "wanted_minutes", "settings", "limits", "command", "state", "cost",
                                                      "field_minutes")}
                          for i in named(plan) if i in have}
    return plan, wrong, warn


# --- keeping a revision ------------------------------------------------------------

def report_of(evening):
    report = records.read(folder(evening) / "report.json", None)
    if not report:
        raise interface.Refusal("INVALID_REQUEST", f"No report for the evening of {evening}: run ./ty plan first.")
    return report


def recommend(path, evening, now=None):
    """Check a recommendation and keep it as the next revision."""
    now = now or datetime.now(timezone.utc)
    report = report_of(evening)
    try:
        with open(path, encoding="utf-8") as f:
            wanted = json.load(f)
    except (OSError, ValueError) as problem:
        raise interface.Refusal("INVALID_REQUEST", f"{path} could not be read as a plan: {problem}") from None
    plan = {"summary": "", "steps": [], "fallbacks": [], "left_out": [], **wanted}
    try:
        records.check(plan, PLAN)
    except records.Rejected as problem:
        raise interface.Refusal("INVALID_REQUEST", f"Not a plan. {problem}") from None
    plan, wrong, warn = check(plan, report, now)
    if wrong:
        raise interface.Refusal("INVALID_REQUEST", "Not kept. " + "; ".join(wrong))

    def put(store):
        rows = store.setdefault("revisions", [])
        rows.append({"revision": len(rows) + 1, "made": now.isoformat(timespec="seconds"), "report_made": report["made"],
                     "warnings": warn, **plan, "agreed": None})
    store, _ = records.change(folder(evening) / "plans.json", put, empty={"evening": evening, "revisions": []},
                              schema="nightplan#/$defs/plans")
    return store["revisions"][-1]


def steps_file(evening, plan):
    """The agreed steps as `schedule.py replan` takes them. The candidate's
    id is in the label, so the objective knows the step as its own work."""
    steps = [{"label": f"{s['candidate']}: {plan['candidates'][s['candidate']]['name']}", "minutes": round(s["block_minutes"]),
              "command": s["command"], "not_before": clock(datetime.fromisoformat(s["start"]))}
             for s in plan["steps"]]
    path = folder(evening) / "steps.json"
    records.write(path, {"steps": steps})
    return path


def agree(words, evening, number=None, now=None):
    """Mark a revision agreed, the night's objective first (section 6.3)."""
    import jobs
    import objective
    now = now or datetime.now(timezone.utc)
    rows = revisions(evening)
    if not words.strip():
        raise interface.Refusal("INVALID_REQUEST", "Give the person's own words: --agree \"yes, go with that\".")
    if not rows:
        raise interface.Refusal("INVALID_REQUEST", f"Nothing has been proposed for the evening of {evening}: --recommend FILE first.")
    plan = next((r for r in rows if r["revision"] == (number or rows[-1]["revision"])), None)
    if not plan:
        raise interface.Refusal("INVALID_REQUEST", f"There is no revision {number}: the newest is {rows[-1]['revision']}.")
    in_force = agreed(evening)
    if in_force and in_force["revision"] > plan["revision"]:
        raise interface.Refusal("INVALID_REQUEST", f"Revision {in_force['revision']} was agreed after {plan['revision']}: "
                                "propose the older one again as a new revision.")
    sid, home = jobs.session(), jobs.home()
    if not sid:
        raise interface.Refusal("INVALID_REQUEST", "The objective belongs to the agent's session, and this is not one.")
    mark = {"evening": evening, "revision": plan["revision"]}
    mine = objective.load(home, sid)
    mine = mine if mine and mine.get("status") == "open" else None
    others = [s for s, o in objective.for_evening(home, evening).items() if s != sid and o.get("status") == "open"]
    if others:
        raise interface.Refusal("INVALID_REQUEST", f"Session {others[0]} holds this evening's objective: "
                                f"./ty jobs --adopt {others[0]} first, so there is one.")
    said = dict(words=plan["objective"], criteria=plan["criteria"], tags=named(plan),
                contingencies=[(f["condition"], f["do"]) for f in plan["fallbacks"] if f.get("condition")], plan=mark)
    if not mine:
        objective.open_one(home, sid, mode="observing", **said)
        did = "the night's objective is open"
    elif (mine.get("plan") or {}).get("evening") != evening:
        raise interface.Refusal("INVALID_REQUEST", f"Nothing agreed: this session's objective is other work, "
                                f"\"{mine['words']}\". Close it (./ty jobs --objective-close HOW WHY), then agree again.")
    elif mine["plan"] == mark and plan["agreed"]:
        return plan, f"revision {plan['revision']} was already agreed: nothing changed"
    elif mine["plan"] == mark:
        did = "the objective already had it"
    else:
        objective.revise(home, sid, **said)
        did = "the night's objective is brought up to date"

    def put(store):
        row = next(r for r in store["revisions"] if r["revision"] == plan["revision"])
        row["agreed"] = {"at": now.isoformat(timespec="seconds"), "words": words}
    store, _ = records.change(folder(evening) / "plans.json", put, schema="nightplan#/$defs/plans")
    plan = next(r for r in store["revisions"] if r["revision"] == plan["revision"])
    steps_file(evening, plan)
    return plan, f"revision {plan['revision']} agreed; {did}"


# --- saying it ------------------------------------------------------------------------

def hours(row):
    return ", ".join(f"{clock(a)}-{clock(b)}" for a, b in spans(row)) or "none"


def say_report(report, plans, say=print):
    """One screen: the sky, what is possible by its best time, the rest counted."""
    c = report["conditions"]
    say(f"Evening of {report['evening']}, made {datetime.fromisoformat(report['made']).astimezone():%H:%M}")
    dark = c.get("darkness") or {}
    if dark.get("start"):
        say(f"Dark {hours([(dark['start'], dark['end'])])}. Moon {c['moon']['illumination']}%.")
    if c.get("spells") is None:
        say("No forecast." if not report["later_night"] else "A later night: places and events only.")
    else:
        rows = [f"{clock(datetime.fromisoformat(s['from']))}-{clock(datetime.fromisoformat(s['to']))}"
                + (f" ({s['centres_clear']:g} of {s['centres']:g} centres)" if s.get("centres") else "") for s in c["spells"]]
        say(f"Clear spells: {', '.join(rows) or 'none forecast'}. {c['verdict']}, mean cloud {c['mean_cloud']}%.")
    say("")
    shown = [x for x in report["candidates"] if x["state"] in ("possible", "not while clear")]
    for x in shown:
        b = x["best"]
        at = (b or {}).get("if_clear") or b
        say(f"  {x['id'][:34]:<34} {x['kind'][:20]:<20} up {hours(x['windows'])}"
            + (f"; best {clock(datetime.fromisoformat(at['start']))}-{clock(datetime.fromisoformat(at['end']))}" if at else "")
            + ("" if x["state"] == "possible" or c.get("spells") is None else "; no clear spell")
            + ("; DATED: " + x["event"]["what"] if x["event"] else ""))
    rest = {}
    for x in report["candidates"]:
        if x not in shown:
            rest.setdefault(x["state"], []).append(x["id"])
    for state, ids in rest.items():
        say(f"  {state}: {', '.join(ids)}")
    for line in report.get("not_listed", []):
        say(f"  {line}")
    for s in report["sources"]:
        if s["state"] == "missing":
            say(f"  MISSING {s['name']}: {s['why']}")
    force = next((r for r in reversed(plans) if r.get("agreed")), None)
    say("")
    say(f"In force: revision {force['revision']}, {force['objective']}" if force else "No plan agreed for this evening.")
    if plans and plans[-1] is not force:
        say(f"Proposed, not agreed: revision {plans[-1]['revision']}, {plans[-1]['objective']}")


def say_plan(plan, say=print):
    say(f"Revision {plan['revision']}: {plan['objective']}")
    for s in plan["steps"]:
        a, b = (datetime.fromisoformat(s[k]) for k in ("start", "end"))
        say(f"  {clock(a)}-{clock(b)} {s['candidate']}, {s['minutes']:g} min of light: {s['why']}")
    for w in plan["warnings"]:
        say(f"  warning: {w}")


def page(cfg, report, plans):
    from planning import nightpage
    out = config.DATA / "web" / "planning.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    part = out.with_suffix(".part")
    part.write_text(nightpage.page(report, plans), encoding="utf-8")
    part.replace(out)
    return out


def work(args):
    from planning import nightreport
    cfg = config.load()
    demo = bool(config.DEMO)
    if args.date:
        if args.recommend or args.agree is not None:
            raise interface.Refusal("INVALID_REQUEST", "--date only looks: a plan is made and agreed on its own evening.")
        report = nightreport.gather(cfg, args.date, demo=demo)
        if not args.json:
            say_report(report, [])
        return {"report": report, "plans": [], "in_force": None}
    evening = planned_evening(cfg)
    said = None
    if args.recommend:
        said = recommend(args.recommend, evening)
        say_plan(said)
    elif args.agree is not None:
        said, what = agree(args.agree, evening, args.revision)
        print(what)
        print(f"Into the schedule: ./schedule.py replan {folder(evening) / 'steps.json'} --why \"revision {said['revision']} agreed\"")
    else:
        report = nightreport.gather(cfg, demo=demo)
        evening = report["evening"]          # after dawn it is the coming evening's
        records.write(folder(evening) / "report.json", report, schema=SCHEMA, stamp=True)
        if not args.json:
            say_report(report, revisions(evening))
    report, plans = report_of(evening), revisions(evening)
    where = page(cfg, report, plans)
    print(f"The page: {where}")
    force = agreed(evening)
    return {"report": report, "plans": plans, "in_force": force and force["revision"]}


def main():
    parser = argparse.ArgumentParser(description="The evening's report, plan and agreement.")
    parser.add_argument("--date", type=date_type.fromisoformat, help="a later night, with no weather; writes nothing")
    parser.add_argument("--recommend", metavar="FILE", help="check a plan (JSON) and keep it as the next revision")
    parser.add_argument("--agree", metavar="WORDS", help="the person agreed, in their own words")
    parser.add_argument("--revision", type=int, help="with --agree: which one (the newest)")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--demo", action="store_true", help="the example site and made-up weather")
    args = parser.parse_args()
    if args.demo and not config.DEMO:        # config reads it once, as it is imported
        os.environ["TY_DEMO"] = "1"
        os.execv(sys.executable, [sys.executable, str(config.ROOT / "nightplan.py"), *sys.argv[1:]])
    interface.main("plan", lambda: work(args), args.json)


if __name__ == "__main__":
    main()
