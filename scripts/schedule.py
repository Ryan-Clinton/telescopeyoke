#!/usr/bin/env python3
"""Tonight's schedule: the agreed steps of a night, run in order, with when
each is expected to start and finish, for the console to show.

    ./ty schedule                         the schedule, with its times and progress
    ./ty schedule add "M31 panels" 60 -- ./ty patrol m31-panels
    ./ty schedule add "WASP-12 b" 250 --not-before 01:45 -- ./ty shoot WASP-12 --frames 0
    ./ty schedule add "Keep going" 0 --until 01:44 -- ./ty shoot {last} --frames 0
                                          more of whatever was imaged last, until then
    ./ty schedule add "M42 LRGB" 60 --filters L:10,R:5,G:5,B:5 -- ./ty shoot M42
                                          one step per filter (a light path with the wheel)
    ./ty schedule wait "M31 novae" 30 PID  a step already running elsewhere, by its process id
    ./ty schedule run                     run the queued steps, one after the other
    ./ty schedule fill                    what from tonight's discovery list fills the first gap
    ./ty schedule clear                   start a new schedule
    ./ty schedule end                     the night is over: park the mount and tell the person
    ./ty schedule guard                   the same, if a night's imaging has stopped and it is morning
    ./ty schedule guard --install         run the guard every 10 minutes (a systemd user timer),
                                          and the satellite keeper (clouds.py --approach) beside it

Each step has a label, its expected minutes, a command, and maybe a time
not to start before; the times of the steps after a running one follow from
when it started. A step that fails stops the schedule and fetches the person
(alert.py call): nothing after it runs on a night that has gone wrong. Kept in
config.DATA/cache/schedule.json. 19 October 2026: the night's plan was a
script nobody could see, and the console said nothing between frames.

When the last step has run in the morning (MORNING), the night is over:
the mount goes home and the person is told on their phone what the night
got and that it is parked (`end`); a schedule that finishes earlier only
says so, as the person may be out at the scope. A night can also end
outside the schedule (cloud, a camera that hangs, runs restarted by hand),
so `guard`, every 10 minutes from a timer, does the same once it is
morning, the night has imaged, nothing has been kept for IDLE_MINUTES,
nothing that drives the mount or camera is running, and the mount has
been tracking without being moved between two of its looks (STILL), so
nobody is at it with the handset. 20 October 2026:
the night ended at 05:28 in cloud, outside the schedule, and the mount
tracked on, unparked and unsaid, until the person came down. The person
asked for this; it moves the mount only home, through mount.py and its
motion lock, and only once a night.
"""
import argparse
import functools
import json
import math
import os
import re
import shlex
import signal
import subprocess
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

import activity
import config
import filepaths
import host
import interface
import records
from planning import disk

FILE = config.DATA / "cache" / "schedule.json"
RUNNER = filepaths.SCHEDULE_RUNNER
ENDED = config.DATA / "cache" / "night.ended"          # when a night was last ended (parked and told)
MORNING = (3, 9)           # local hours in which a night may be ended: after it, the person may be at the scope
IDLE_MINUTES = 30          # guard: no frame kept for this long
NIGHT_HOURS = 16           # a night's sessions: those begun within this many hours
# The application and its console are not here: left open all night they
# would keep the morning guard from ever parking. What they start (mount.py,
# shoot.py ...) is a process of its own, and is found by its own name.
IMAGING = ("shoot.py", "patrol.py", "starwatch.py", "focus.py", "focuser.py", "polaralign.py", "camera_setup.py",
           "mount.py", "direct.py", "planet.py", "skywatch.py", "snap.py", "tour.py",
           "guidecam.py", "mountprobe.py", "calibrate.py", "darktest.py", "nightsetup.py", "ninanight.py")
TY_MOVING = ("shoot", "mount", "focus", "run", "polar-align", "goto", "nightsetup", "ninanight")   # `ty` commands that drive the mount or camera
GUARDED = config.DATA / "cache" / "guard.ran"           # guard: when it last ran to its end
LOOKED = config.DATA / "cache" / "night.looked"        # guard: the mount's place at its last look
STILL = (0.02, 0.2, 15 * 60)   # guard: hours of RA, degrees of Dec, and seconds apart for "not moved between looks"


def load():
    """Tonight's plan, every step's command in the one form its checks read
    (policy.canonical): ./ty NAME and a step kept before the scripts moved
    into scripts/ (./NAME.py) are ./scripts/NAME.py here, so a check by
    script name, and the launch, see the same command whichever was typed."""
    try:
        plan = json.loads(FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"steps": []}
    import policy
    for step in plan.get("steps", []):
        if step.get("command"):
            step["command"] = policy.canonical(step["command"])
    return plan


def transaction(change):
    """A change to the plan made whole under its lock: read, changed and
    written with no other process's change between (a session's block
    marked done while the runner marks a step). Never nested: a decorated
    function calls no other."""
    @functools.wraps(change)
    def locked_change(*args, **kwargs):
        with records.locked(FILE):
            return change(*args, **kwargs)
    return locked_change


NIGHTS = config.DATA / "cache" / "schedules"   # each night's plan, kept for replaying it (nightreplay.py)


def save(plan):
    FILE.parent.mkdir(parents=True, exist_ok=True)
    records.write(FILE, plan)
    # The night's copy, by the evening the plan was made: schedule.json is
    # cleared for the next night, and a replay needs the plan as it ran.
    if plan.get("steps"):
        made = plan.get("made") or time.time()
        evening = (datetime.fromtimestamp(made) - timedelta(hours=12)).date()
        records.write(NIGHTS / f"{evening.isoformat()}.json", plan)


SUN_SET = -0.833           # degrees: the Sun's centre at sunset, refraction and its radius allowed for


def _site():
    return (config.load() if config.FILE.exists() and not config.DEMO else config.example())["site"]


def last_sunset(now, site=None):
    """When the Sun last set (unix seconds) if it is down at `now`, or None
    while it is up. Looked for over the day before, five minutes at a time."""
    return _last_sunset(int(now // 300) * 300, json.dumps(site or _site(), sort_keys=True))


@functools.lru_cache(maxsize=32)
def _last_sunset(now, site_text):
    import numpy as np
    from astropy import units as u
    from astropy.coordinates import AltAz, EarthLocation, get_sun
    from astropy.time import Time
    site = json.loads(site_text)
    here = EarthLocation(lat=site["latitude"] * u.deg, lon=site["longitude"] * u.deg,
                         height=site.get("elevation_m", 0) * u.m)
    stamps = now - np.arange(0, 86400 + 1, 300)[::-1]
    times = Time(stamps, format="unix")
    alt = get_sun(times).transform_to(AltAz(obstime=times, location=here)).alt.deg
    if alt[-1] > SUN_SET:
        return None
    up = np.nonzero(alt > SUN_SET)[0]
    return float(stamps[up[-1] + 1]) if len(up) else float(stamps[0])


def not_before(when, now, sunset=last_sunset):
    """A step's clock time as unix seconds. "YYYY-MM-DD HH:MM" is that
    moment. "HH:MM" belongs to the observing night: in darkness, the night
    began at the last sunset, so a time gone since then is tonight's and
    already past (the step goes at once), and any other is the next time it
    comes (07:05 at 19:05 is tomorrow's dawn); in daylight it is the next
    time it comes, for the night ahead.
    2 November 2026: a dawn flat at 07:05, added at 19:05, was put at 07:05
    that morning by the old rule (gone by more than twelve hours means
    tomorrow), and a 22:10 asked for at 01:00 would have waited 21 hours."""
    when = when.strip()
    if " " in when or "T" in when:
        return datetime.fromisoformat(when.replace(" ", "T")).timestamp()
    hour, minute = (int(v) for v in when.split(":"))
    began = sunset(now)
    anchor = now if began is None else began
    moment = datetime.fromtimestamp(anchor).replace(hour=hour, minute=minute, second=0, microsecond=0)
    if moment.timestamp() < anchor:
        moment += timedelta(days=1)
    return moment.timestamp()


def view(plan=None, now=None):
    """Each step with its expected start and finish (unix seconds), and its
    progress (0 to 1) while it runs, from how long it has been going."""
    plan = load() if plan is None else plan
    now = time.time() if now is None else now
    out, free = [], now
    for step in plan["steps"]:
        s = dict(step)
        minutes = 60 * s["minutes"]
        if s.get("status") in ("done", "failed", "skipped"):
            s["start"], s["end"] = s.get("started"), s.get("finished")
            s["progress"] = 1.0 if s["status"] == "done" else None
            out.append(s)       # over: its past times say nothing about when the next step can start
            continue            # (21 November 2026: a skipped step put those after it hours early)
        elif s.get("status") == "running":
            s["start"] = s["started"]
            s["end"] = not_before(s["until"], s["started"]) if s.get("until") else max(s["started"] + minutes, now)
            minutes = max(s["end"] - s["started"], 1) if s.get("until") else minutes
            s["progress"] = round(min(0.99, (now - s["started"]) / minutes), 3) if minutes else None
        else:
            start = max(free, not_before(s["not_before"], now) if s.get("not_before") else free)
            end = max(start, not_before(s["until"], now)) if s.get("until") else start + minutes
            s["start"], s["end"], s["progress"] = start, end, 0.0
        free = s["end"] if s["end"] is not None else free
        out.append(s)
    shown, left_out = in_order(out)
    return {"steps": out, "now": now, "runner": runner() is not None, "shown": shown, "left_out": left_out}


def in_order(steps):
    """(shown, left out): the places in `steps` as a person reads them, what has run in the order it ran, then what
    is running, then the queue; and apart, what was left out without running. 26 December 2026: the page gave
    20:21, 20:17, 20:40, 20:13, 20:08 in a row, among 16 skipped lines."""
    ran = lambda s: s.get("status") in ("done", "failed") or (
        s.get("status") == "skipped" and (s.get("finished") or 0) - (s.get("started") or s.get("finished") or 0) > 60)
    past = sorted((i for i, s in enumerate(steps) if ran(s)), key=lambda i: steps[i].get("started") or steps[i].get("finished") or 0)
    left_out = [i for i, s in enumerate(steps) if s.get("status") == "skipped" and not ran(s)]
    running = [i for i, s in enumerate(steps) if s.get("status") == "running"]
    known = {*past, *left_out, *running}
    return past + running + [i for i in range(len(steps)) if i not in known], left_out


def due(plan=None, now=None):
    """The label of the next queued step when the step running now has used
    its planned minutes, else None. Extra work a run adds by itself (a
    patrol's second looks) gives way to it: on 4 November 2026 the M31
    panels' second looks ran 54 minutes past their 45 and left the supernova
    after them 27 of its 90."""
    plan = load() if plan is None else plan
    now = time.time() if now is None else now
    steps = plan.get("steps", [])
    running = next((s for s in steps if s.get("status") == "running"), None)
    if running is None or not running.get("started"):
        return None
    end = not_before(running["until"], running["started"]) if running.get("until") \
        else running["started"] + 60 * running["minutes"]
    if now < end:
        return None
    queued = next((s for s in steps if s.get("status") in (None, "queued")), None)
    return queued["label"] if queued else None


FILTER_WORDS = {"Ha": "Ha", "OIII": "OIII", "SII": "SII", "Hα": "Ha"}


def acquisition_problem(label, command):
    """What an imaging step's command would get wrong, or None. On 5
    December 2026 guided OIII and Ha steps were queued with no exposure and
    would have taken the unguided 2 s default (7 minutes of light in 3.7
    hours), and "NGC 2403 Ha" had no filter at all: a guided run must say its
    exposure, and a filter the label names must be the one asked for."""
    if command and str(command[0]).startswith("-"):
        # 22 December 2026: `add LABEL MINUTES --filters L:3 ./ty shoot ...`
        # stored "--filters" as the program, a step that could only fail at
        # its start, in the dark.
        return (f"{label!r}: the command starts with the option {command[0]!r}: the step's options "
                "(--filters, --not-before, ...) go before its label, the command after its minutes.")
    if not command or not str(command[0]).endswith("shoot.py") or "--dry-run" in command:
        return None
    if "--guide" in command and "--exposure" not in command and "--ladder" not in command:
        return (f"{label!r}: a guided run needs --exposure (or --ladder); without one it takes the "
                "unguided 2 s default.")
    if any(str(c).split("=")[0] == "--blocks" for c in command):
        # The owner, 26 December 2026: "i dont want you to be able to combine things on the schedule". A fault in
        # the first filter also began the whole step again and squeezed out the rest.
        return (f"{label!r}: one filter to a step: --blocks puts several in one. Add a step for each, with --filter "
                "and --minutes.")
    asked = command[command.index("--filter") + 1] if "--filter" in command else None
    for word, name in FILTER_WORDS.items():
        if word in label.split() or f" {word}," in f" {label}":
            if asked != name:
                return f"{label!r} names {name}, but the command asks for {asked or 'no filter'}."
    return None


def _add(label, minutes, command, not_before_=None, pid=None, until=None, protect=None, deadline=None,
        uncertainty=None):
    """A step at the end of tonight's plan. `protect` ("hard" for an
    occultation, a transit or an urgent transient), `deadline` and
    `uncertainty` (minutes before the start the event may come) are Phase
    3's (windows.py), used with [plan] windows on."""
    import policy
    command = policy.canonical(command)
    problem = acquisition_problem(label, command)
    if problem:
        import interface
        raise interface.Refusal("INVALID_REQUEST", problem)
    plan = load()
    taken = {s.get("id", s["label"]) for s in plan["steps"]}
    step_id = label if label not in taken else f"{label} ({len(taken) + 1})"
    step = {"id": step_id, "label": label, "minutes": minutes, "command": command,
            "not_before": not_before_,
            "until": until,
            "pid": pid, "status": "running" if pid else "queued",
            "started": time.time() if pid else None, "finished": None}
    for key, value in (("protect", protect), ("deadline", deadline), ("uncertainty", uncertainty)):
        if value is not None:
            step[key] = value
    plan["steps"].append(step)
    save(plan)
    return step_id


add = transaction(_add)


@transaction
def add_blocks(label, minutes, command, blocks_text, protect=None, **step):
    """A colour set as blocks, one step per filter ("L:10,R:5,G:5,B:5"):
    each the imaging command with --filter and --frames added, its minutes
    in proportion to its frames, so each block is a run, and a stack, of one
    filter (filters.py). A hard window (a transit, an occultation) keeps one
    filter for its whole time, so blocks are refused for it. Returns the
    steps' ids."""
    import filters
    if protect == "hard":
        raise interface.Refusal("INVALID_REQUEST", "A hard window (a transit, an occultation) is taken in one "
                                "filter for its whole time: give it one --filter in its command, not blocks.")
    import policy
    command = policy.canonical(command)
    if not any(Path(c).name == "shoot.py" for c in command[:2]):
        raise interface.Refusal("INVALID_REQUEST", "--filters splits an imaging run (./ty shoot TARGET ...) "
                                "into blocks; this command is not one.")
    if any(c in ("--filter", "--frames", "--accepted") for c in command):
        raise interface.Refusal("INVALID_REQUEST", "With --filters each block sets its own --filter and "
                                "--frames: leave them out of the command.")
    try:
        parts = filters.blocks(blocks_text)
    except ValueError as problem:
        raise interface.Refusal("INVALID_REQUEST", f"--filters {blocks_text}: {problem}") from None
    total = sum(n for _, n in parts)
    first = step.pop("not_before_", None)        # the set starts then; the blocks follow one another
    return [_add(f"{label} {name}", round(minutes * n / total, 1),
                list(command) + ["--filter", name, "--frames", str(n)],
                not_before_=first if i == 0 else None, protect=protect, **step)
            for i, (name, n) in enumerate(parts)]


def find(ref, plan):
    """The index of a step by its number as the schedule shows it (1 is the
    first) or by its id; a refusal if there is none."""
    steps = plan["steps"]
    if str(ref).isdigit() and 1 <= int(ref) <= len(steps):
        return int(ref) - 1
    named = [i for i, step in enumerate(steps) if ref in (step.get("id", step["label"]), step["label"])]
    if named:       # a name is the step still to come, before one of that name already over, on an earlier night even
        return next((i for i in named if steps[i].get("status") in ("queued", "running")), named[0])
    raise interface.Refusal("INVALID_REQUEST", f"No step {ref} in tonight's schedule.")


@transaction
def skip(ref):
    """A queued step left out, while the schedule runs: the runner reads the
    plan again before every step (1 November 2026: changing the plan meant
    stopping the runner and editing its file by hand)."""
    plan = load()
    i = find(ref, plan)
    step = plan["steps"][i]
    if step["status"] == "running" and not _still_running(step):
        # Its job was stopped and no runner is left to mark it: it is left out,
        # not refused (21 December 2026, 17:45: the red giant stopped at 16:59
        # stayed "running" and skip refused it).
        step.update(status="skipped", finished=time.time(), interrupted=True)
        save(plan)
        return step["label"]
    if step["status"] != "queued":
        raise interface.Refusal("INVALID_REQUEST", f"Step {i + 1} is {step['status']}, not queued.")
    step.update(status="skipped", finished=time.time())
    save(plan)
    return step["label"]


def _still_running(step):
    """A step marked running whose own process, or else the runner, is alive."""
    if step.get("pid"):
        return alive(int(step["pid"]))
    if step.get("session"):
        return alive(step["session"])
    return runner() is not None


@transaction
def move(ref, position):
    """A queued step moved to `position` (1 is the first), among the rest."""
    plan = load()
    i = find(ref, plan)
    if plan["steps"][i]["status"] != "queued":
        raise interface.Refusal("INVALID_REQUEST", f"Step {i + 1} is {plan['steps'][i]['status']}, not queued.")
    step = plan["steps"].pop(i)
    plan["steps"].insert(max(0, min(int(position) - 1, len(plan["steps"]))), step)
    save(plan)
    return step["label"]


def _new_step(want, taken):
    """A step for replan from {"label", "minutes", "command", optional "action",
    "not_before", "protect"}, checked as add checks it."""
    import policy
    label, command = want["label"], policy.canonical(want["command"])
    problem = acquisition_problem(label, command)
    if problem:
        raise interface.Refusal("INVALID_REQUEST", problem)
    step_id = label if label not in taken else f"{label} ({len(taken) + 1})"
    taken.add(step_id)
    step = {"id": step_id, "label": label, "minutes": float(want.get("minutes") or 30), "command": command,
            "not_before": want.get("not_before"), "until": None, "pid": None, "status": "queued",
            "started": None, "finished": None}
    for key in ("action", "protect", "deadline"):
        if want.get(key) is not None:
            step[key] = want[key]
    return step


@transaction
def _replan(wanted, why):
    plan = load()
    steps = plan["steps"]
    by_id = {x.get("id", x["label"]): x for x in steps}
    taken = set(by_id)
    queue = []
    for w in wanted:
        if isinstance(w, str):
            x = by_id.get(w) or next((y for y in steps if y["label"] == w), None)
            if x is None or x["status"] != "queued":
                raise interface.Refusal("INVALID_REQUEST", f"replan: {w!r} is not a queued step "
                                        f"({x['status'] if x else 'no such step'})")
            queue.append(x)
        else:
            queue.append(_new_step(w, taken))
    kept = {id(x) for x in queue}
    dropped = [x for x in steps if x["status"] == "queued" and id(x) not in kept]
    for x in dropped:
        x.update(status="skipped", finished=time.time(), why=f"replanned: {why}" if why else "replanned")
    plan["steps"] = [x for x in steps if id(x) not in kept] + queue
    save(plan)
    return queue, dropped


def replan(path, why=""):
    """The whole queued plan replaced in one move (docs/autonomy-spec.md,
    step 2). The file is JSON: {"steps": [...], "running": "keep" | "defer"
    | "next"}; each of steps is a queued step's id or label, kept in that
    order, or a new step {"label", "minutes", "command", "action"}. Queued
    steps not named are skipped, said and kept in the plan's record. The
    running step is kept, deferred to after the new queue, or ended after
    its frame. Returns the lines to say, ending with what the dispatcher
    will choose next from the new plan."""
    want = json.loads(Path(path).read_text(encoding="utf-8"))
    queue, dropped = _replan(want.get("steps", []), why)
    lines = [f"queued now, in order: {', '.join(x['label'] for x in queue) or 'nothing'}"]
    if dropped:
        lines.append(f"skipped: {', '.join(x['label'] for x in dropped)}")
    running = want.get("running", "keep")
    if running_step() and running == "defer":
        lines.append(defer(position=len(queue) + 1, why=why or "replanned"))
    elif running_step() and running == "next":
        next_step()
        lines.append("the running step ends after its frame")
    try:
        chosen, _, hold, *_ = choose_step(load()["steps"], say=lambda *a: None)
        lines.append(f"next to start: {chosen['label']}" if chosen else f"nothing to start yet (hold {hold})")
    except Exception as problem:       # the choice is a check of the plan, not the plan
        lines.append(f"next to start: not worked out ({problem.__class__.__name__})")
    return lines


def achieved(step, command):
    """For an imaging step (shoot.py or patrol.py), what it got against what
    its programme wanted: {"achieved": "nothing" | "met" | "short" |
    "pending", "accepted", "wanted"}, from outcome.py's own judgement of
    each session begun while it ran. An exit of 0 says the process ended
    well, not that the observation did (5 December 2026: 1 accepted frame of
    24 must not read as 24 of 24). None for any other step, or in doubt."""
    if not any(Path(w).name in ("shoot.py", "patrol.py", "starwatch.py") for w in command):
        return None
    try:
        import outcome
        found = next((s for s in load().get("steps", []) if s.get("id") == step.get("id")), step)
        sessions = outcome.during(found.get("started") or time.time(), found.get("finished") or time.time(),
                                  step=step.get("id"))
        if not sessions:
            return {"achieved": "nothing", "accepted": 0, "wanted": None}
        records_ = [outcome.of_session(x) for x in sessions]
        # Reconciled with the quality pass (22 December 2026: Tabby read
        # "short: 9 of 28" with 19 frames still to be judged): once it has run,
        # its stacked count stands; before it, frames set aside for it leave the
        # goal pending, never short.
        accepted = sum(max(r.get("accepted") or 0, r.get("stacked") or 0) for r in records_)
        waiting = sum(r.get("deferred") or 0 for r in records_ if r.get("stacked") is None)
        wanted = sum((r.get("goals") or {}).get("desired_frames") or r.get("requested") or 0 for r in records_) or None
        verdicts = [r.get("worth_it") if r.get("worth_it") not in (None, "not judged") else r.get("searchable")
                    for r in records_]
        verdicts = [v for v in verdicts if v and v != "not judged"]
        if wanted and accepted < wanted and waiting:
            verdict = "pending"           # the quality pass has frames still to judge
        elif not verdicts:
            verdict = "met" if wanted and accepted >= wanted else "short" if wanted else "pending"
        elif "short" in verdicts:
            verdict = "short"
        elif "pending" in verdicts:
            verdict = "pending"
        else:
            verdict = "met"
        return {"achieved": verdict, "accepted": accepted, "wanted": wanted}
    except Exception:       # a doubt leaves it as the process said
        return None


def reconcile(session, say=print):
    """A background search or measurement has ended: what its step got,
    worked out again, so "pending" doesn't stand for good."""
    import outcome
    step_id = (outcome._json(Path(session) / "session.json") or {}).get("step")
    step = next((s for s in load().get("steps", []) if step_id and s.get("id") == step_id), None)
    if step is None or step.get("status") != "done":
        return None
    got = achieved(step, step.get("command") or [])
    if not got or got["achieved"] == step.get("achieved"):
        return got
    mark_id(step_id, **got)
    say(f"  schedule: {step['label']} was {step.get('achieved') or 'not judged'}, now {got['achieved']}")
    return got


def say_outcomes(step, say=print):
    """What the step's sessions got (outcome.py), a line or three each: not
    only that its time is up. A search still running in the background is
    said as pending. A help: a failure here never stops the night."""
    try:
        import outcome
        latest = load()
        found = next((s for s in latest.get("steps", []) if s.get("id") == step.get("id")), step)
        sessions = outcome.during(found.get("started") or time.time(), found.get("finished") or time.time())
        for session in sessions:
            for line in outcome.words(outcome.of_session(session)):
                say("    " + line)
    except (Exception, interface.Refusal) as problem:      # a report, never a reason to stop
        say(f"    outcome not said: {problem.__class__.__name__}: {problem}")


def adjustable(command, step_id):
    """A step's `timeout` backstop (prepared()) swapped for backstop(), whose
    end moves when the agent extends or shortens the step (5 December 2026:
    the owner wants the night run by its agent, live, with no restarts)."""
    if command[:1] != ["timeout"]:
        return command
    kill, seconds = command[2].partition("=")[2], command[3]
    return [sys.executable, str(SOURCE), "backstop", "--kill-after", kill, step_id, seconds, "--", *command[4:]]


def by_python(command):
    """Its script started by this Python and not by the file's own mode: one committed without it failed every pretend
    night at its first step (31 December 2026)."""
    at = 4 if command[:1] == ["timeout"] else 0
    return [*command[:at], sys.executable, *command[at:]] if command[at:] and command[at].endswith(".py") else command


def backstop(step_id, seconds, command, sleep=time.sleep, kill_after=None):
    """Run `command`, and stop it as `timeout --signal=INT` would (exit 124)
    once `seconds`, plus whatever the step has been extended by since (its
    "extended_s", read every few seconds), have passed; killed `kill_after`
    (KILL_AFTER_S) later if it is still going, with whatever it started.
    Otherwise its own exit code. A stop sent here goes on to it once (it
    has a process group of its own)."""
    import signal
    kill_after = KILL_AFTER_S if kill_after is None else float(kill_after)
    own_group = {} if sys.platform == "win32" else {"process_group": 0}
    began = time.time()
    child = subprocess.Popen(command, **own_group)

    def tell_all(number, _frame=None):
        # The whole group, as `timeout` does: a patrol's shoot.py ends its
        # own run (frames flushed, the guider let go), not only the patrol.
        try:
            if own_group:
                os.killpg(child.pid, number)
            else:
                child.send_signal(number)
        except OSError:
            pass            # it has ended
    for sig in (signal.SIGTERM, signal.SIGINT):
        try:
            signal.signal(sig, tell_all)
        except (OSError, ValueError):       # not the main thread (a test)
            pass
    stopped_at = None
    rain_checked = time.time()
    while child.poll() is None:
        if time.time() - rain_checked >= RAIN_CHECK_S:
            # During the block, not only between steps: a watch gone or hung is
            # restarted here and the phone told; one that cannot be is said
            # to the phone plainly (keep_rain_watch).
            rain_checked = time.time()
            keep_rain_watch(say=lambda line: print(line, file=sys.stderr, flush=True))
        try:
            step = next((x for x in load()["steps"] if x.get("id") == step_id), {})
            extra, stop_by = float(step.get("extended_s", 0)), step.get("stop_by")
        except (OSError, ValueError, KeyError):
            extra, stop_by = 0.0, None
        now = time.time()
        if stopped_at is None and now >= min(began + float(seconds) + extra, stop_by or math.inf):
            tell_all(signal.SIGINT)
            stopped_at = now
        elif stopped_at is not None and now >= stopped_at + kill_after:
            if own_group:
                tell_all(signal.SIGKILL)
            else:
                child.kill()
        sleep(5)
    return 124 if stopped_at is not None else child.returncode


def running_step():
    return next((x for x in load().get("steps", []) if x.get("status") == "running"), None)


@transaction
def _extend_record(step_id, seconds, why, stop_by=None):
    plan = load()
    for x in plan["steps"]:
        if x.get("id") == step_id:
            x["extended_s"] = float(x.get("extended_s", 0)) + seconds
            if stop_by is not None:
                x["stop_by"] = stop_by      # the hard stop goes no later, whatever it is extended to
            elif seconds > 0:
                x.pop("stop_by", None)      # checked afresh against the queue as it is now
            x["minutes"] = max(1.0, float(x.get("minutes") or 0) + seconds / 60)
            x.setdefault("decisions", []).append({"at": time.time(), "change": f"{seconds / 60:+g} min",
                                                  "why": why})
    save(plan)


def must_start(step, now):
    """When a queued step with a time of its own has to be started: with
    [plan] windows on, the same moment the runner will start it (its setup
    taken off), else its start time."""
    if choosing():
        from planning import windows
        try:
            return windows.launch_at(step, now, windows.costs())
        except Exception:       # noqa: BLE001 - its own start time, then
            pass
    return not_before(step["not_before"], now) if step.get("not_before") else None


def extend(minutes, why="", tell=None):
    """Give the running step `minutes` more (less if negative): its run is
    told between frames (shoot.py "extend N"), and its backstop moves."""
    import shoot
    step = running_step()
    if step is None:
        raise interface.Refusal("INVALID_REQUEST", "No step is running.")
    protected = []      # what its end must not pass: this step's deadline, the next fixed start
    if minutes > 0:
        # A step with a fixed start (a transit, a window) is not overrun by
        # an extension: the agent is told, and shortens or moves it instead
        # (TY-AUT-32).
        now = time.time()
        end = float(step.get("started") or now) + 60 * float(step.get("minutes") or 0) + 60 * minutes
        for name in ("deadline", "until"):      # its own end too
            own = not_before(step[name], float(step.get("started") or now)) if step.get(name) else None
            if name == "deadline" and own is not None:
                protected.append(own)
            if own is not None and end > own:
                raise interface.Refusal("INVALID_REQUEST", f"{minutes:g} more minutes would run past this step's own "
                                        f"{name}, {datetime.fromtimestamp(own):%H:%M}; extend by less, or change it.")
        for x in load()["steps"]:
            if x.get("status") == "queued" and (x.get("not_before") or x.get("deadline")):
                fixed = must_start(x, now)
                if fixed is not None and fixed > now:
                    protected.append(fixed)
                if fixed is not None and end > fixed:
                    raise interface.Refusal("INVALID_REQUEST", f"{minutes:g} more minutes would run past "
                                            f"{x['label']}'s start, setup included, at {datetime.fromtimestamp(fixed):%H:%M}; "
                                            "extend by less, or move that step.")
    cut = min(protected, default=None)
    kill = kill_after(cut)
    _extend_record(step["id"], 60 * minutes, why,
                   None if cut is None else cut - (kill if kill < BACKSTOP_S else 0))
    (tell or shoot.tell)(f"extend {minutes:g}")
    return f"{step['label']}: {minutes:+g} minutes" + (f" ({why})" if why else "")


def set_goal(accepted, why="", tell=None):
    """The running step's run is to stop once `accepted` frames are kept."""
    import shoot
    step = running_step()
    if step is None:
        raise interface.Refusal("INVALID_REQUEST", "No step is running.")
    mark_id(step["id"], goal_accepted=accepted,
            decisions=step.get("decisions", []) + [{"at": time.time(), "change": f"goal {accepted}", "why": why}])
    (tell or shoot.tell)(f"accepted {accepted}")
    return f"{step['label']}: stops at {accepted} accepted frames" + (f" ({why})" if why else "")


@transaction
def _requeue(step, position, why):
    plan = load()
    again = {k: v for k, v in step.items() if k in ("label", "minutes", "command", "filters", "until", "not_before", "deadline",
                                            "uncertainty")}
    try:
        import outcome
        earlier = [str(x) for x in outcome.during(step.get("started") or time.time(), time.time())]
    except Exception:
        earlier = []
    earlier = list(step.get("deferred_sessions", [])) + earlier
    again.update(still_to_do(step))
    again.update(id=f"{step['id']}-again-{int(time.time())}", status="queued", deferred_from=step["id"],
                 why=why, label=step["label"].removesuffix(" (again)") + " (again)", deferred_sessions=earlier)
    plan["steps"].insert(min(position, len(plan["steps"])), again)
    save(plan)
    return again["label"]


def defer(position=None, why="", tell=None):
    """Stop the running step after its frame (its frames and search kept)
    and put it back in the queue to take up again: at `position` (1 is the
    first), or after the next queued step."""
    step = running_step()
    if step is None:
        raise interface.Refusal("INVALID_REQUEST", "No step is running.")
    steps = load()["steps"]
    here = steps.index(next(x for x in steps if x.get("id") == step["id"]))
    label = _requeue(step, (position - 1) if position else here + 2, why)
    next_step(tell)
    return f"{step['label']} stopped after this frame; queued again as {label}" + (f" ({why})" if why else "")


def still_to_do(step, now=None):
    """An imaging step's minutes, command and sessions for when it is started again: what this try kept is taken off
    (26 December 2026: Ha was given its 150 minutes three times, and SII waited behind all three). {} for a step
    that kept nothing, a patrol or star watch (which count their own), or in doubt."""
    import policy
    command = policy.canonical(step.get("command") or [])
    if not any(Path(w).name == "shoot.py" for w in command[:2]):
        return {}
    try:
        import outcome
        sessions = outcome.during(step.get("started") or time.time(), now or time.time(), step=step.get("id"))
        frames = seconds = 0
        for session in sessions:
            kept = sum(1 for f in outcome.frames_log(session) if f.get("accepted"))
            frames += kept
            seconds += kept * float((outcome._json(Path(session) / "session.json") or {}).get("exposure") or 0)
    except Exception:       # noqa: BLE001 - in doubt it has its whole time again
        return {}
    if not frames:
        return {}
    minutes = max(0.0, round(float(step.get("minutes") or 0) - seconds / 60, 1))
    for flag, taken in (("--minutes", seconds / 60), ("--accepted", frames), ("--frames", frames)):
        if flag in command[:-1]:
            asked = float(command[command.index(flag) + 1])
            if asked > 0:       # --frames 0 is a run with no fixed number
                command = told(command, flag, f"{max(0.0 if flag == '--minutes' else 1, round(asked - taken, 1)):g}")
    before = list(step.get("deferred_sessions", []))
    return {"minutes": minutes, "command": command, "kept_before": int(step.get("kept_before") or 0) + frames,
            "deferred_sessions": before + [str(x) for x in sessions if str(x) not in before]}


def combine(step, say=print):
    """A deferred step taken up again: its earlier sessions and this one's
    frames stacked as one picture (restack.py, in the background; no camera
    or mount), so a patrol stopped for cloud and resumed loses nothing."""
    try:
        import outcome
        now = [str(x) for x in outcome.during(step.get("started") or time.time(), time.time())]
    except Exception:
        now = []
    sessions = list(dict.fromkeys(step["deferred_sessions"] + now))
    if len(sessions) < 2:
        return
    subprocess.Popen([sys.executable, str(config.SRC / "jobs.py"), "bg", f"combine-{step['id']}", "--",
                      sys.executable, str(config.SRC / "restack.py"), *sessions],
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    say(f"{datetime.now():%H:%M} {step['label']}: its {len(sessions)} sessions stacked as one in the background")


def next_step(tell=None):
    """End the step that is running now, gracefully: its run finishes after
    the frame it is taking, keeps its picture and search, and the schedule
    goes on to the next step."""
    import shoot
    step = running_step()
    if step:
        # The patrol round the run reads this before each panel: the stop
        # ends the step, not only the panel being taken (TY-AUT-30).
        mark_id(step["id"], stop_asked=time.time())
    return (tell or shoot.tell)("stop")


@transaction
def mark(index, **fields):
    plan = load()
    plan["steps"][index].update(fields)
    save(plan)


def alive(pid):
    return host.alive(pid)


def runner():
    """The process running the schedule now, or None. Its number outlives it, and after a restart belongs to something else."""
    try:
        if RUNNER.stat().st_mtime < time.time() - float(Path("/proc/uptime").read_text().split()[0]):
            return None
    except (OSError, ValueError):
        pass                    # no such file is found next; no such figure on this system says nothing
    try:
        pid = int(RUNNER.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return pid if alive(pid) and not host.given_again(pid, RUNNER) else None


def lent():
    """Whether the schedule running now is paused, its mount free. A pause left by a runner that has gone is not this one's."""
    held = load().get("paused") or {}
    return bool(held) and held.get("runner") == runner()


BACKSTOP_S = 240   # a step told its end time is stopped this long after it, whatever it is doing
# A step still there this long after the backstop's Ctrl-C is killed, so one
# stuck process cannot hold the night: long enough for a run's warm-up (at
# most 10 minutes) and its stack to finish. The keeper holds the cooled
# camera apart, so a killed run does not cut its cooler.
KILL_AFTER_S = 900
                   # (was 900: on 2 November 2026 the M31 panels ran 10 minutes into the transit's time)
# ...unless a protected start is waiting and the keeper has the camera: then
# only this long, as the next window can't be had again and nothing warms up.
KILL_PROTECTED_S = 120
RETRIES = 2       # a failed step is started again this many times before the person is fetched
RETRY_S = 30      # seconds between
LEAST_LEFT_MIN = 5   # an imaging step with less than this still to do is not started again for it
# How a step ends when somebody stopped it (./ty jobs --stop, Ctrl-C): SIGTERM and SIGINT, as Python and as the shell
# give them. A crash, an out-of-memory kill and the backstop end otherwise.
STOPPED_CODES = {128 + signal.SIGTERM, 128 + signal.SIGINT, 256 - signal.SIGTERM, 256 - signal.SIGINT,
                 -signal.SIGTERM, -signal.SIGINT}


SOURCE = Path(__file__).resolve()


def choosing(cfg=None):
    """Whether the runner chooses its next step ([plan] windows or dispatch
    on) rather than taking the list in order."""
    import goals
    return goals.enabled("windows", cfg) or goals.enabled("dispatch", cfg)


def choose_step(steps, say=print, now=None, cfg=None, sky=None, owed=None, costs=None):
    """(step, cutoff, hold): the step to start now and the time it must end
    by (unix seconds, before a protected start), or no step and how long to
    hold before asking again. A help that must never stop the night: if
    choosing fails, the first queued step goes as before."""
    import goals
    from planning import windows
    now = now or time.time()
    try:
        costs = windows.costs() if costs is None else costs
        if goals.enabled("dispatch", cfg):
            import dispatch
            import obligations
            if owed is None:
                owed = obligations.open_ones(obligations.refresh())
            if sky is None:
                try:
                    sky = dispatch.Sky(cfg, now)
                except (Exception, interface.Refusal) as problem:   # no sky: every target counts as up
                    say(f"{datetime.now():%H:%M} the sky not worked out ({problem.__class__.__name__}); "
                        "every target counts as up")
                    sky = None
            step, cut, hold, ranked = dispatch.choose(steps, now, sky, owed, costs, dispatch.last_target_of(steps))
            if step is not None:
                why = next((it["why"] for it in ranked if it["id"] == step.get("id", step["label"])), "")
                say(f"{datetime.now():%H:%M} chosen next: {step['label']} ({why})")
            elif hold is None and ranked:
                # Nothing it agreed to is up, and nothing rises before dawn:
                # said, and left queued, never started below the skyline.
                say(f"{datetime.now():%H:%M} none of tonight's queued steps is up above the measured skyline "
                    f"again before dawn ({', '.join(it['label'] for it in ranked)}); they stay queued")
            elif hold is not None:
                say(f"{datetime.now():%H:%M} nothing queued is up yet: waiting {hold / 60:.0f} minutes")
        else:
            step, cut, hold = windows.choose(steps, now, costs)
        if step is not None and cut is not None:
            say(f"{datetime.now():%H:%M} {step['label']}: ends by {datetime.fromtimestamp(cut):%H:%M}, before the "
                "next protected start and its setup")
        return step, cut, hold
    except (Exception, interface.Refusal) as problem:     # never a reason to stop the night
        # The ranking failed: the protected windows still hold (windows.choose,
        # no ranking), and only if that fails too the list in order.
        try:
            step, cut, hold = windows.choose(steps, now, costs if isinstance(costs, dict) else {})   # {}: the setup defaults
            say(f"{datetime.now():%H:%M} next step not ranked ({problem.__class__.__name__}: {problem}); "
                "taken by the protected windows alone")
            return step, cut, hold
        except (Exception, interface.Refusal) as again:
            say(f"{datetime.now():%H:%M} next step not chosen ({again.__class__.__name__}: {again}); "
                "taking the list in order")
            return next((s for s in steps if s.get("status") == "queued"), None), None, None


def owe_interrupted(step, code, say=print):
    """A hard window that failed is owed (Phase 4): an interrupted transit
    can't be repeated tonight, and is said so for the next chance."""
    from planning import windows
    if windows.protection(step) != "hard":
        return
    try:
        import obligations
        from datetime import date, timedelta as days
        obligations.owe("interrupted", step["label"], f"{step['label']} again, at its next window",
                        "its window was missed: it could not start in time" if code == "missed"
                        else "it ended without the frames its window needed" if code == "short"
                        else f"its protected window ended with an error (exit {code})",
                        (date.today() + days(days=30)).isoformat(), ref=step.get("id", ""))
    except (Exception, interface.Refusal) as problem:     # a record, never a reason to stop
        say(f"    not recorded as owed: {problem.__class__.__name__}: {problem}")


def restart():
    """The runner started again in its own process, with the code on disk now."""
    os.execv(sys.executable, [sys.executable, str(SOURCE), "run"])


def told(command, flag, value):
    """`command` with `flag` once, at `value`: in place of its own, never
    beside it (19 December 2026: "--minutes 10 --minutes 56.0")."""
    if flag in command[:-1]:
        at = command.index(flag) + 1
        return [*command[:at], value, *command[at + 1:]]
    return [*command, flag, value]


def kill_after(cut):
    import camera
    try:
        return KILL_PROTECTED_S if cut is not None and camera.kept() else KILL_AFTER_S
    except Exception:       # noqa: BLE001 - not known to be kept: time to warm
        return KILL_AFTER_S


def prepared(step, now, last=None, sunset=last_sunset, cut=None):
    """(command, seconds left) for a queued step started at `now`, with
    `last` the field imaged last: the command as the runner starts it, told
    its time, or (None, seconds left) for a step to skip. The runner and
    nightreplay.py both start steps through this, so a replay keeps to the
    night's own rules (the Phase 5 audit, 4 November 2026). `cut` (unix
    seconds): a flexible step must end by then, before the next protected
    start and its setup (Phase 3, windows.py); it is told so as a step is
    told its end time."""
    import policy
    command = [c.replace("{last}", last or "") for c in policy.canonical(step["command"])]
    if step.get("deadline"):
        # Its own deadline ends it however the next step is chosen.
        cut = min(x for x in (cut, not_before(step["deadline"], now, sunset)) if x is not None)
    if acquisition_problem(step.get("label", ""), command):
        # Checked again as it starts: a step queued before the check
        # existed, or edited by hand, is skipped, not run on a default.
        return None, 0
    patrolling = any(Path(c).name == "patrol.py" for c in command[:2])
    left = None
    own = not_before(step["until"], now, sunset) if step.get("until") else None
    shooting = any(Path(c).name == "shoot.py" for c in command[:2])
    kill = kill_after(cut)
    if cut is not None and own is None and (shooting or patrolling) and step.get("minutes"):
        # The next protected start only ever shortens a step. One whose own
        # minutes end before it runs those and no more: filling the time up
        # to a start is what "until" asks for, and is the agent's to ask.
        flag = "--minutes" if shooting else "--budget"
        try:
            length = max(float(step["minutes"]), float(command[command.index(flag) + 1]) if flag in command[:-1] else 0)
        except ValueError:
            length = float(step["minutes"])
        if now + 60 * length + BACKSTOP_S + kill <= cut:
            cut = None
    ends = [x for x in (own, cut) if x is not None]
    # --blocks and --ladder time themselves and refuse --minutes (shoot.py).
    timed_itself = any(w in command for w in ("--blocks", "--ladder"))
    if shooting and not ends and step.get("minutes"):
        # An imaging step with no end time is told its minutes all the same,
        # so it cannot run on into the next step or the morning; the hard stop
        # is the backstop, BACKSTOP_S after the longer of the step's minutes
        # and the run's own --minutes, whatever the run was given.
        own = command[command.index("--minutes") + 1] if "--minutes" in command[:-1] else None
        if own is None and not timed_itself:
            command = command + ["--minutes", f"{step['minutes']:g}"]
        try:
            longest = max(float(step["minutes"]), float(own or 0))
        except ValueError:
            longest = float(step["minutes"])
        command = ["timeout", "--signal=INT", f"--kill-after={kill}",
                   str(round(60 * longest) + BACKSTOP_S)] + command
    if patrolling and not ends and "--budget" not in command:
        # A patrol is told the step's minutes and takes the panels that fit
        # (4 November 2026: 8 panels in a 45-minute step ran 99 minutes).
        command = command + ["--budget", f"{step['minutes']:g}"]
        # The patrol keeps to it itself; this hard stop is a backstop only,
        # BACKSTOP_S after, as for a step with an end time.
        command = ["timeout", "--signal=INT", f"--kill-after={kill}",
                   str(round(60 * step["minutes"]) + BACKSTOP_S)] + command
    if ends:
        # More of whatever was imaged last, to fill the time before a
        # step that keeps to the clock (20 October 2026: the panels
        # ran early, and the frames all go into the panel's stack).
        left = round(min(ends) - now)
        # Before a protected start the backstop must not run into its setup:
        # the step is told to end BACKSTOP_S early, so the hard stop falls on
        # the cutoff (the replay of 3 November found windows 209 s late by it).
        # One whose own end is later than that is told the same.
        early = max(0, min(ends) - (cut - BACKSTOP_S)) if cut is not None else 0
        # Stopped that much sooner again, so one that has to be killed has let go
        # of the camera and mount by the cutoff (not where the sensor has still
        # to be warmed, KILL_AFTER_S: longer than any run is told early).
        grace = kill if cut is not None and kill < BACKSTOP_S else 0
        # A step that fills with {last} needs a field imaged last; one that
        # names its own target never waits on that.
        fills = any("{last}" in c for c in step["command"])
        if left - early < 120 or (own is not None and fills and not last):
            return None, left
        if any(Path(c).name in ("shoot.py", "patrol.py") for c in command[:2]):
            # The run is told its time and finishes gracefully, picture and all;
            # the hard stop is a backstop only (1 November 2026: steps cut off
            # mid-picture, and private timers that stopped the wrong run).
            # A patrol's --minutes is each field's; its whole time is --budget.
            if patrolling or not timed_itself:
                command = told(command, "--budget" if patrolling else "--minutes", f"{(left - early) / 60:.1f}")
            left = round(min([min(ends) - early + BACKSTOP_S] + ([cut - grace] if cut is not None else [])) - now)
        command = ["timeout", "--signal=INT", f"--kill-after={kill}", str(left)] + command
    return command, left


def hold_runner_lock():
    """True once this process holds the runner's lock (or already did)."""
    return records.hold(RUNNER)


WAIT_SAY_S = 300   # seconds between lines while waiting for a step's start: under the jobs stall limit


_CHILD = []        # the step's process, while the runner waits for it
_STOPS = []        # the stops asked of this runner, by when


def _start(command, env=None):
    """subprocess.run for a step, its process where a stop of the runner can reach it."""
    child = subprocess.Popen(command, env=env)
    _CHILD[:] = [child]
    if _STOPS:                  # asked while it was starting
        child.send_signal(signal.SIGINT)
    try:
        return subprocess.CompletedProcess(command, child.wait())
    finally:
        _CHILD.clear()


def stop_with_step():
    """A stop of the runner (./ty jobs --stop schedule, the night's end, the emergency park) goes on to the step it is
    running, which closes its frames and its guider; the runner marks it and ends once it has. Asked a second time
    the step is told harder and the runner goes. 26 December 2026: the run and PHD2 went on for a minute after the
    schedule was stopped, and the page called the step running until the next runner started."""
    def asked(_number, _frame):
        _STOPS.append(time.time())
        child = _CHILD[0] if _CHILD else None
        if child is None or child.poll() is not None:
            raise SystemExit(143)
        try:
            child.send_signal(signal.SIGINT if len(_STOPS) == 1 else signal.SIGTERM)
        except OSError:
            pass
        if len(_STOPS) > 1:
            step = running_step()
            if step:
                mark_id(step["id"], status="failed", finished=time.time(), exit=None, interrupted=True,
                        why="stopped with the schedule")
            raise SystemExit(143)
    for number in (signal.SIGTERM, signal.SIGINT):
        signal.signal(number, asked)


def with_retry_first(steps):
    """The steps to choose from: with one waiting to be tried again, it alone and whatever has a time of its own to
    keep (26 December 2026: while Tabby's Star waited its 30 s the runner chose the M31 patrol, which had 8 minutes,
    needed 11 and was lost)."""
    if not any(s.get("retrying") and s.get("status") == "queued" for s in steps):
        return steps
    from planning import windows
    return [s for s in steps if s.get("status") != "queued" or s.get("retrying") or windows.protection(s) != "flexible"]


SCIENCE = ("shoot.py", "patrol.py", "starwatch.py", "lucky.py", "mosaic.py")


def _runs(step, scripts):
    import policy
    command = policy.canonical(step.get("command") or [])
    return any(Path(w).name in scripts for w in command[:2]) or policy.script_run(command) in scripts


def is_science(step):
    return _runs(step, SCIENCE)


def is_setup(step):
    return _runs(step, ("nightsetup.py",))


def is_end(step):
    """The night's end as a step: the runner ends the night itself, in its own process, as it does in the morning. Started as
    a step it stopped the runner, and so itself, before the park (31 December 2026, a pretend night left tracking)."""
    import policy
    command = policy.canonical(step.get("command") or [])
    return [Path(w).name for w in command[:1]] == ["schedule.py"] and command[1:2] == ["end"]


PAUSE_MAX_S = 2 * 3600     # a pause nobody ends is over in the morning, and after this long at the least: the night is ended then, and parked


def pause_over(at, now=None):
    """Whether a pause made at `at` has outlasted its night. The mount is stopped through it, so a long one harms nothing: cloud till three
    and a clear end is a night to go on with."""
    now = now or time.time()
    return now - at > 16 * 3600 or (now - at > PAUSE_MAX_S and MORNING[0] <= datetime.fromtimestamp(now).hour < 12 and not in_the_dark(now))


@transaction
def _paused(value):
    plan = load()
    plan["paused"] = value
    save(plan)


@transaction
def _pause_stopped(at):
    """The mount has stopped for the pause made at `at`: not kept if that pause was ended meanwhile, which would bring it back."""
    plan = load()
    if (plan.get("paused") or {}).get("at") == at:
        plan["paused"]["stopped"] = time.time()
        save(plan)


def pause(why=""):
    """Hold the night: the run going finishes its frame and is queued again for what it is still owed, then the mount stops
    tracking, so a hold of any length brings it no nearer a limit. A setup going is finished first."""
    try:
        runner = int(RUNNER.read_text(encoding="utf-8").strip())
    except (OSError, ValueError):
        runner = 0
    if not runner or not alive(str(runner)):
        raise interface.Refusal("INVALID_REQUEST", "The schedule is not running: there is nothing to pause.")
    if (load().get("paused") or {}).get("runner") == runner:
        return "paused already"
    # This runner's only (its number is kept through a restart with new code): a pause left by a night gone holds nothing.
    _paused({"at": time.time(), "runner": runner, "why": why})
    step = running_step()
    if step and is_science(step):
        here = next(i for i, x in enumerate(load()["steps"]) if x.get("id") == step["id"])
        return defer(position=here + 2, why=why or "paused")
    return f"paused once {step['label']} has finished" if step else "paused"


def resume():
    if not load().get("paused"):
        return "not paused"
    _paused(None)
    return "going on"


def setup_hold(step, stage=None):
    """Why this step may not start yet, or None: a science step (an imaging
    run, a patrol, a star watch) waits until readiness.stage says the setup is
    done since the kit went out, or the owner waived what is missing. Setup
    and other steps (a sky watch, focus, polar, findhome) are never held."""
    if not is_science(step):
        return None
    if config.DEMO:
        return None
    import readiness
    st = stage if stage is not None else readiness.stage()
    if st.get("ready"):
        return None
    return "; ".join(f"{c['check']}: {c['detail']}" for c in st.get("left", [])) or st.get("stage", "not ready")


FIRST_LOOK_S = 180   # how long a rain watch just started has for its first look before the night is held


CONFIRM_EVERY_S = 120


def stars_confirm(step, say, look=None, sleep=time.sleep):
    """After a power cut to the mount (indimount.Place), the stars asked where the tube stands before a step moves it: a picture,
    nothing turning. False while they have not said, after a wait, for the loop to come round to the step again."""
    import moved
    if not moved.power_cut():
        return True
    look = look or (lambda: subprocess.run([sys.executable, str(config.SRC / "mount.py"), "confirm"]).returncode)
    say(f"{datetime.now():%H:%M} {step['label']}: the mount lost its power, so the stars are asked where it stands first")
    look()
    if not moved.power_cut():
        say(f"{datetime.now():%H:%M} the stars agree with the mount: going on")
        return True
    say(f"{datetime.now():%H:%M} not confirmed (cloud, or the tube was moved): asked again in {CONFIRM_EVERY_S // 60} min")
    sleep(CONFIRM_EVERY_S)
    return False


def run(say=print, sleep=time.sleep, call=None, start=None, reload=None):
    """The queued steps in order. A step given by process id is waited for;
    the rest are started here, each when the one before has ended and not
    before its time. The plan is read again before every step and each step
    found by its id, so steps can be added, moved or dropped while it runs
    (20 October 2026: a step added mid-night needed the runner restarting,
    since it worked from the plan it had read at the start, by position).
    With `reload` (restart() from the command line), a runner whose own
    code has changed on disk starts again with it between steps: on 2
    November 2026 a runner started at 02:03 ran M81 and SN 2026sqf with the
    code from before steps were told their time, and both were cut off
    unstacked."""
    # One runner a rig, by an operating-system lock held as long as this
    # runner lives (gone with it however it ends): a second would take the
    # first's running step for abandoned and start the next alongside it.
    # The PID file stays, for saying who; it no longer decides.
    if not hold_runner_lock():
        try:
            other = RUNNER.read_text(encoding="utf-8").strip()
        except OSError:
            other = "?"
        say(f"The schedule is already being run (process {other}): not starting a second runner.")
        return False
    try:
        RUNNER.parent.mkdir(parents=True, exist_ok=True)
        RUNNER.write_text(str(os.getpid()), encoding="utf-8")
    except OSError:
        pass
    try:
        rain_guard(say=say)
        why = outdoor_unready()
        # A watch started just now has made no look yet: give it its first
        # (22 December 2026: the runner started the watch and refused the
        # night in the same second, as "hung").
        waited = 0
        while why and "no look" in why and waited < FIRST_LOOK_S:
            sleep(10)
            waited += 10
            why = outdoor_unready()
        if why:
            say(f"Not starting: {why}")
            return False
    except Exception as problem:            # noqa: BLE001 - said to the phone too, never silently
        say(f"the rain watch could not be started: {problem}")
        try:
            import notify
            notify.send(f"The rain watch could not be started ({problem}): the telescope is not "
                        "protected from rain, so the night's steps are not started. The guard tries "
                        "again every 10 minutes.")
        except Exception:                   # noqa: BLE001
            pass
        # Never on into the night unguarded (22 December 2026: this path said
        # the problem and then observed anyway).
        say("Not starting: the rain watch could not be checked or started")
        return False
    start = start or _start
    ran = False
    failed_before = None        # the step before this one, where it failed for good
    started_at = time.time()
    started_here = set()
    try:
        loaded = SOURCE.stat().st_mtime
    except OSError:
        loaded = None
    while True:
        if reload and loaded is not None:
            try:
                now_ = SOURCE.stat().st_mtime
            except OSError:
                now_ = loaded
            if now_ != loaded:
                say(f"{datetime.now():%H:%M} schedule.py has changed: starting again with the new code")
                reload()
                return True
        if night_ended_since(started_at):
            say(f"{datetime.now():%H:%M} the night has been ended: no further step starts")
            return ran
        plan = load()
        steps = plan["steps"]
        held = plan.get("paused") or {}
        if held.get("runner") == os.getpid():
            if pause_over(held["at"]):
                say(f"{datetime.now():%H:%M} paused and not resumed by the morning: ending the night")
                return end(say=say, asked=True)
            if not held.get("stopped"):
                done = start([sys.executable, str(config.SRC / "mount.py"), "stop"], env=dict(os.environ))
                say(f"{datetime.now():%H:%M} paused; the mount " + ("has stopped" if done.returncode == 0 else "did NOT stop: trying again"))
                if done.returncode == 0:
                    _pause_stopped(held["at"])
            sleep(5)
            continue
        for step in steps:
            step.setdefault("id", step["label"])
        # A step this runner did not start, marked running with no process of
        # its own to wait for: the runner that started it has gone (killed, a
        # crash, a reboot). It is failed and said, never silently passed over.
        for s in steps:
            if s["status"] == "running" and not s.get("pid") and not s.get("session") and s["id"] not in started_here:
                mark_id(s["id"], status="failed", finished=time.time(), exit=None, interrupted=True)
                say(f"{datetime.now():%H:%M} {s['label']}: left running by a runner that has gone; marked failed")
        # A session's own blocks (shoot.py --blocks) are waited on, never
        # started: the session marks them; its process gone, the rest are ended.
        for s in steps:
            if s.get("session") and s["status"] in ("queued", "running") and not alive(s["session"]):
                end_session(s["session"])
                plan = load()
                steps = plan["steps"]
                break
        waiting = next((s for s in steps if s["status"] == "running" and s.get("pid")), None) or next(
            (s for s in steps if s.get("session") and s["status"] == "queued"), None)
        pool = with_retry_first(steps)
        step = waiting or next((s for s in steps if s["status"] == "queued" and s.get("retrying")), None) or next(
            (s for s in steps if s["status"] == "queued" and not s.get("session")), None)
        cut = None
        chooser = not waiting and step is not None and choosing()
        if chooser:
            # Phases 3 and 4 (docs/observing-plan-spec.md): protected steps keep
            # their start, flexible ones are timed back from it, and with
            # dispatch the next agreed step is chosen by what it would get.
            last = next((s for s in pool if s["status"] == "queued" and is_end(s)), None)      # never chosen before a target
            step, cut, hold = choose_step([s for s in pool if s is not last], say)
            if step is None and pool is not steps:
                # It cannot go now (its target set or not up, a fixed start near): the rest of the queue is not held for it.
                for s in steps:
                    if s.get("retrying"):
                        mark_id(s["id"], retrying=None)
                continue
            if step is None and hold is not None:
                if time.time() - getattr(run, "said_wait", 0) >= WAIT_SAY_S:     # not taken for a stall
                    say(f"waiting {hold / 60:.0f} min for the next step's start")
                    run.said_wait = time.time()
                sleep(min(60, max(1, hold)))
                continue
            step = step or last
        if step is None:
            if ran:
                if MORNING[0] <= datetime.now().hour < MORNING[1] and not busy():
                    end(say=say)
                else:
                    import notify
                    notify.send(f"Tonight's schedule finished at {datetime.now():%H:%M}. The telescope is still where "
                                "it was; it will be parked in the morning if nothing else runs.", say=say)
                    try:
                        # For the agent, whom this job's end wakes: what could follow.
                        say("The queue is empty and the night is not over. " + fill_words(fill()))
                    except Exception as problem:    # noqa: BLE001 - an offer, never a reason to fail
                        say(f"No offer for the time left: {problem.__class__.__name__}: {problem}")
            return True
        number = steps.index(step) + 1
        if waiting:
            say(f"waiting for {step['label']} (process {step['pid']})")
            with activity.doing("Schedule", f"waiting for {step['label']} to finish, imaging and its search"):
                # Only while it holds the mount (a patrol or run holds it from
                # its start): its stacking and search then go on by themselves
                # (5 December 2026: Tabby's patrol let the mount go to stack
                # for 19 minutes and the schedule sat idle behind it).
                import mount
                while alive(step["pid"]) and (mount.owner() or {}).get("pid") == step["pid"]:
                    sleep(20)
            if step.get("session"):
                end_session(step["session"])     # its own marks stand; only what it left open is closed
            else:
                mark_id(step["id"], status="done", finished=time.time())
            ran = True     # a night that imaged, though another process ran it: it is ended in the morning too
            continue
        if is_end(step) and not (step.get("not_before") and time.time() < not_before(step["not_before"], time.time())):
            mark_id(step["id"], status="done", started=time.time(), finished=time.time())
            return end(say=say, asked=True)
        if is_sky_step(step):
            # The rain watch, checked before each step under the sky and not only
            # at the runner's start (22 December 2026: two watches went in a
            # night and nothing between steps saw it).
            why = keep_rain_watch(say=say) or outdoor_unready(plan)
            if why:
                if time.time() - getattr(run, "said_rain", 0) >= WAIT_SAY_S:
                    say(f"{datetime.now():%H:%M} holding {step['label']}: {why}")
                    run.said_rain = time.time()
                sleep(60)
                continue
        if step.get("not_before") and not chooser:
            until = not_before(step["not_before"], time.time())
            if time.time() < until:
                # A minute at a time, then the plan again: it may have changed.
                # Said every WAIT_SAY_S, so a wait for a morning step is not
                # taken for a stall (6 December 2026: flagged twice by 07:12).
                if time.time() - getattr(run, "said_wait", 0) >= WAIT_SAY_S:
                    say(f"waiting until {datetime.fromtimestamp(until):%H:%M} for {step['label']}")
                    run.said_wait = time.time()
                sleep(min(60, until - time.time()))
                continue
        held = setup_hold(step)
        if held:
            # Science waits for the night's setup (readiness.SETUP), whoever
            # started the runner (21 December 2026: a run began with the
            # polar axis and home never measured). Setup steps still run.
            if time.time() - getattr(run, "said_setup", 0) >= WAIT_SAY_S:
                say(f"{datetime.now():%H:%M} {step['label']}: held, the setup is not done: {held}")
                run.said_setup = time.time()
            sleep(60)
            continue
        from planning import windows
        late = windows.missed(step, time.time())
        if late:
            # A transit or a deadline started too late gets too little of its
            # event to be worth the minutes (Audit 13, 7): recorded, owed as
            # an interrupted window is, and the night goes on.
            mark_id(step["id"], status="skipped", started=time.time(), finished=time.time(), why=late)
            say(f"{datetime.now():%H:%M} {step['label']}: not started, {late}")
            owe_interrupted(step, "missed", say)
            continue
        command, left = prepared(step, time.time(), last_field(), cut=cut)
        if command is None:
            mark_id(step["id"], status="skipped", started=time.time(), finished=time.time())
            why = acquisition_problem(step["label"], step["command"])
            say(f"{datetime.now():%H:%M} {step['label']}: skipped, " + (why or f"{max(left, 0)} s left"))
            continue
        try:
            if disk.words():
                # Room first: finished Moon videos go to the storage disk.
                disk.tidy(say=say)
                if disk.words():
                    say(f"{datetime.now():%H:%M} {disk.words()}")
        except Exception as problem:     # room is a help: the step runs all the same
            say(f"{datetime.now():%H:%M} disk not checked: {problem.__class__.__name__}: {problem}")
        if (load().get("paused") or {}).get("runner") == os.getpid():      # asked while this step was being got ready
            continue
        if not stars_confirm(step, say):        # the mount lost its power, and cloud hides where it stands: looked at again, step by step
            continue
        say(f"{datetime.now():%H:%M} starting {step['label']}")
        ran = True
        started_here.add(step["id"])
        mark_id(step["id"], status="running", started=time.time(), retrying=None, stop_asked=None)
        with activity.doing("Schedule", step["label"], number, len(steps)):
            try:
                # TY_SCHEDULED: the step runs unattended, so what needs a person
                # watching (a focus offset measured only once) is refused in it.
                refused = filepaths.STEP_REFUSAL
                refused.unlink(missing_ok=True)
                # Through the job launcher (jobs.py), in the foreground: the
                # step's lines still come here, and it is a job of its own that
                # ./ty jobs can report on while it runs.
                tracked = [sys.executable, str(config.SRC / "jobs.py"), "bg", f"step-{step['id']}", "--wait",
                           "--new", "the schedule's own start: it counts its tries itself",
                           "--why", step["label"], "--", *adjustable(by_python(command), step["id"])]
                done = start(tracked, env={**os.environ, "TY_SCHEDULED": "1", "TY_STEP_ID": step["id"],
                                           interface.REFUSAL_FILE: str(refused)})
            except Exception as error:
                # A step that cannot even start is a failed step, not the end
                # of the runner: on 20 October 2026 a command cut wrongly
                # stopped the night at 01:45 with nobody told.
                say(f"{datetime.now():%H:%M} {step['label']} could not start: {error}")
                done = subprocess.CompletedProcess(command, 127)
        # Stopped at its time by timeout is how a step with an end time ends.
        backstopped = done.returncode == 124 and command[:1] == ["timeout"]     # ended by Ctrl-C; 137 is a kill
        ok = done.returncode == 0 or backstopped
        if backstopped and not step.get("until"):
            say(f"{datetime.now():%H:%M} {step['label']}: ran past its {step['minutes']:g} minutes and was "
                "stopped by the backstop")
        status = "done" if ok else "failed"
        # A failed step's frames count too: what it got is known before it is tried again.
        got = achieved(step, command)
        if ok and got and got["achieved"] == "nothing":
            # Exit 0 is not a frame taken (5 December 2026: three patrols
            # "done" in a minute each, "not started ... a panel takes about
            # 61"). Said as left out, so the page and the night's record
            # do not count it observed.
            status = "skipped"
        asked = next((s.get("stop_asked") for s in load()["steps"] if s.get("id") == step["id"]), None)
        # The runner told to stop ends here, however well the step closed itself.
        stopped = bool(_STOPS) or not ok and bool(asked or done.returncode in STOPPED_CODES)
        if stopped:
            # A stop asked for is not a failure: it is not tried again and nobody is called (26 December 2026: two
            # Tabby's Stars and two Pacmans, each a step stopped or deferred that was then retried beside its copy).
            status = "done" if got and got.get("accepted") else "skipped"
            got = dict(got or {}, why="stopped with the schedule" if _STOPS else "stopped on purpose")
        mark_id(step["id"], status=status, finished=time.time(), exit=done.returncode, **(got or {}))
        if stopped:
            say(f"{datetime.now():%H:%M} {step['label']}: {got['why']}, {got.get('accepted') or 0} frames kept")
            if status == "done" and step.get("deferred_sessions"):
                combine(step, say)
            if _STOPS:
                return False
            continue
        if ok and (backstopped or status == "skipped" or (got and got["achieved"] == "short")):
            owe_interrupted(step, "short", say)       # a hard window only; it ended, and did not get its event
        if status == "done" and step.get("deferred_sessions"):
            combine(step, say)
        say(f"{datetime.now():%H:%M} {step['label']} " + {"done": "done", "skipped": "took no frames: left out"}
            .get(status, f"failed (exit {done.returncode})")
            + (f"; its goal {got['achieved']}: {got['accepted']} accepted of {got['wanted']} wanted"
               if got and status == "done" else ""))
        say_outcomes(step, say)
        if ok:
            failed_before = None
        if not ok and wait_for_cooler(say, sleep, step):
            # Not the step's doing: it goes again, and has had no try counted.
            mark_id(step["id"], status="queued")
            continue
        if not ok and watched_out(step, done.returncode):
            say(f"{datetime.now():%H:%M} {step['label']}: no clear sky by its time; going on, nobody called")
            continue
        if not ok and (cloud := lost_to_cloud(since=step.get("started"))) and after_cloud(step, got):
            say(f"{datetime.now():%H:%M} {step['label']}: cloud ({cloud}); it goes again when stars show, until "
                f"{step['until']}")
            continue
        ended = step_refusal(step.get("started")) if not ok and is_setup(step) else None
        if ended and ended["code"] == "NO_SKY":
            # Cloud until its time: what waits on the setup can never start, and held it would keep this runner, and so the
            # morning's guard, from ending the night.
            gone = [s for s in load()["steps"] if s.get("status") == "queued" and is_science(s)]
            for s in gone:
                mark_id(s["id"], status="skipped", finished=time.time(), why="the setup had no clear sky")
            say(f"{datetime.now():%H:%M} {step['label']}: {ended['message']}; left out: "
                f"{', '.join(s['label'] for s in gone) or 'nothing'}. Nobody called")
            continue
        if ended and ended["code"] == "SETUP_STOPPED":      # it has made its own second tries
            (call or fetch)(f"The telescope needs you: setup stopped, {ended['message']}")
            return False
        if not ok and step.get("tries", 0) < RETRIES:
            # Tried again by itself before anyone is fetched: on 1 November 2026
            # the camera jammed on a transit, the person was called, and the
            # same step started again cleared it ("i would rather that was
            # tried b4 i got notified").
            tries = step.get("tries", 0) + 1
            this_try = next((s for s in load()["steps"] if s.get("id") == step["id"]), step)
            left = still_to_do(this_try, this_try.get("finished"))
            if left and left["minutes"] < LEAST_LEFT_MIN:
                mark_id(step["id"], **{**left, "minutes": step["minutes"], "status": "done"})
                say(f"{datetime.now():%H:%M} {step['label']}: {left['minutes']:g} minutes short when it ended; not "
                    "started again for them")
                continue
            mark_id(step["id"], status="queued", tries=tries, retrying=True, **left)
            say(f"{datetime.now():%H:%M} trying {step['label']} again ({tries} of {RETRIES}) in {RETRY_S} s"
                + (f", for the {left['minutes']:g} minutes still to do" if left else ""))
            sleep(RETRY_S)
            continue
        if not ok:
            if chooser:
                # Its retries used up: a hard window that failed is owed (Phase 4).
                owe_interrupted(step, done.returncode, say)
            why = step_refusal(step.get("started"))
            if why:
                say(f"{datetime.now():%H:%M} {step['label']}: refused, {why['code']}: {why['message']}")
            # A refusal cloud cannot cause (a filter the wheel did not confirm,
            # the camera gone, the mount not answering) is a fault, told
            # whatever the satellite shows (Audit 4, 5; Audit 14, 6).
            cloud = None if why and why["code"] in interface.NOT_CLOUD else lost_to_cloud(since=step.get("started"))
            if cloud:
                # Cloud, expected on a patchy night, is no reason to call anyone
                # (15 November 2026, 21:58: a step lost to cloud set the house's
                # lights and speaker off). The night goes on with the next step.
                say(f"{datetime.now():%H:%M} {step['label']}: lost to cloud ({cloud}); going on, nobody called")
                continue
            if why and why["code"] in interface.TARGET_ONLY:
                # This target's trouble, not the telescope's: the rest of the
                # night does not wait for a person.
                say(f"{datetime.now():%H:%M} {step['label']}: left; the telescope is well, going on with the next step")
                continue
            try:
                offer = fill_words(fill())
            except Exception as problem:    # the offer is a help: the person is fetched all the same
                offer = f"No offer to fill the time: {problem.__class__.__name__}: {problem}"
            failed = (f"{step['label']} stopped with an error" + (f", and again after {RETRIES} more tries" if RETRIES else ""))
            if failed_before is None and not (why and why["code"] in interface.NO_STEP_CAN):
                # One step's trouble is not the night's until the next one has it too: what is left does not wait for
                # anybody (1 January 2027). The next step's own checks say whether it can run.
                failed_before = step["label"]
                say(f"{datetime.now():%H:%M} {failed}: left, and going on with the next step")
                try:
                    import notify
                    notify.send(f"{failed}. The night goes on with its next step.")
                except Exception as problem:    # noqa: BLE001 - the phone is a help
                    say(f"the phone was not told: {problem}")
                continue
            (call or fetch)(f"The telescope needs you: {failed}" + (f", as {failed_before} did before it. " if failed_before else ". ") + offer)
            return False


def wait_for_cooler(say=print, sleep=time.sleep, step=None):
    """Waits while the camera keeper recovers from a cooler fault by itself
    (keeper.recover, about 11 minutes, then the cooling); whether it had to
    and the camera is at its target again. Never past `step`'s own deadline or
    end, nor once another step's fixed start has come."""
    import keeper
    waited, began = False, time.time()
    ends = [not_before(step[k], began) for k in ("deadline", "until") if (step or {}).get(k)]
    while keeper.recovering():
        due = [s["label"] for s in (load() if step else []) if s.get("status") == "queued" and s.get("not_before")
               and s.get("id") != step.get("id") and not_before(s["not_before"], began) <= time.time()]
        if due or any(time.time() >= e for e in ends):
            say(f"{datetime.now():%H:%M} not waited for any longer: "
                + (f"{due[0]} is due" if due else f"{step['label']} has reached its end"))
            return False
        if not waited:
            say(f"{datetime.now():%H:%M} waiting: the camera is shut after a cooler fault and will be cooled again")
        waited = True
        sleep(20)
    import indicam
    return waited and bool((keeper.ask(("status",), quiet=True) or {}).get("ready")
                           or (indicam.night_now() or {}).get("state") == "ready")


def step_refusal(since=None):
    """The code and message of the refusal the step that just failed ended
    on ({"code", "message"}), from interface.REFUSAL_FILE, or None (none
    kept, or one kept before the step started)."""
    try:
        why = json.loads(filepaths.STEP_REFUSAL.read_text(encoding="utf-8"))
        return why if since is None or why.get("at", 0) >= since else None
    except (OSError, ValueError):
        return None


def lost_to_cloud(since=None):
    """Why a failed step was cloud's doing, or None: the guider's last fault
    is a missing or lost star (one written since the step started, `since`,
    never an earlier step's) and the satellite does not call it clear, or the satellite and airports put cloud over
    the site (clouds.evidence)."""
    lost, why = False, ""  # PHD2 keeps its own log; the sky is asked
    try:
        import clouds
        seen = clouds.evidence().get("satellite")
        here, mapped = _camera_sky()
        # A star count is of one view with no directions: cloud in the west must not explain away a
        # fault under a clear sky elsewhere, so against a clear satellite picture it settles nothing.
        if here in ("cloud", "patchy") and (lost or here == "cloud") and (mapped or seen != "clear"):
            # The sky over the site itself outranks the satellite (20 December
            # 2026: low cloud it called clear rang the house at 20:09).
            return why.rstrip(".") if lost else "the security camera sees cloud"
        if lost and seen == "clear":
            # Out of focus or off target loses the star as well (17 December
            # 2026: a clear sky read as cloud for want of focus).
            return None
        if seen in ("cloud", "thin or broken cloud"):
            return why.rstrip(".") if lost else f"the satellite puts {seen} over the site"
    except Exception:      # noqa: BLE001 - no evidence: not called cloud
        pass
    return why.rstrip(".") if lost else None


CLOUD_LEAST_S = 15 * 60    # with less than this left before its end, a target lost to cloud is not waited for


def _camera_sky():
    """(the security camera's newest word on the sky, whether it has the map); (None, False) with none still good."""
    try:
        import skycam
        said = skycam.newest()
        return (said["state"], said["method"] == "map") if said else (None, False)
    except Exception:      # noqa: BLE001 - extra evidence only
        return None, False


def watched_out(step, code, now=None):
    """Whether a star watch ended at its own deadline with no stars (exit 1):
    cloud, not a fault, and nothing to try again."""
    command = list(step.get("command") or [])
    if code != 1 or not command or Path(command[0]).name != "skywatch.py" or "--until" not in command:
        return False
    now = now or time.time()
    return now >= not_before(command[command.index("--until") + 1], step.get("started") or now) - 5


@transaction
def after_cloud(step, got=None, now=None):
    """Queue an imaging step cloud has ended to go again, behind a watch for
    stars, for the good frames it still owes; whether it was. The owner, 20
    December 2026: "keep going until the target is hit or it is no longer a
    viable target". So only a step with an end of its own (`until`, its
    skyline or dawn), and a count of good frames to reach."""
    now = now or time.time()
    command = list(step.get("command") or [])
    try:      # the night ended (schedule.py end) or a stop ordered: never cloud to wait out
        ended = float((config.DATA / "cache" / "night.ended").read_text(encoding="utf-8").strip())
    except (OSError, ValueError):
        ended = 0.0
    if step.get("stop_asked") or ended >= float(step.get("started") or now) - 60:
        return False
    if not step.get("until") or "--accepted" not in command or Path(command[0]).name != "shoot.py":
        return False
    if not_before(step["until"], step.get("started") or now) - now < CLOUD_LEAST_S:
        return False
    at = command.index("--accepted") + 1
    command[at] = str(max(1, int(command[at]) - int((got or {}).get("accepted") or 0)))
    plan = load()
    here = next(i for i, s in enumerate(plan["steps"]) if s.get("id") == step["id"])
    mark = f"{step['id'].split(' @')[0]} @{int(now)}"
    blank = {"status": "queued", "started": None, "finished": None, "pid": None}
    again = {k: v for k, v in step.items() if k in ("label", "minutes", "filters", "until", "deadline", "uncertainty")}
    watch = {"id": f"stars for {mark}", "label": f"wait for stars, then {step['label']}", "minutes": 30, "until": step["until"],
             "command": ["./scripts/skywatch.py", "--until", step["until"][-5:]], "not_before": None, **blank}
    plan["steps"][here + 1:here + 1] = [watch, {**again, "id": mark, "command": command, "not_before": None, **blank}]
    save(plan)
    return True


def tonight(now=None, hours=NIGHT_HOURS):
    """The night's sessions: [(field, frames kept, newest frame's time)]."""
    now = now or time.time()
    out = []
    for d in sorted((config.DATA / "frames").glob("*/2*")):
        try:
            begun = datetime.strptime(d.name[:15], "%Y%m%d-%H%M%S").timestamp()
        except ValueError:
            continue
        if now - begun > hours * 3600 or not d.is_dir():
            continue
        frames = list(d.glob("light-*.fits"))
        newest = max((f.stat().st_mtime for f in frames), default=begun)
        out.append((d.parent.name, len(frames), newest))
    return out


def summary(sessions, now=None):
    """What the night got, in one line: by field and filter, the minutes of
    frames kept against the minutes planned for them, so a block that got
    nothing is said, not hidden in a count of frames taken. 5 November 2026:
    "M33 487 frames" was reported for a night whose colour could not be
    made and whose M81 frames were mostly the wrong field."""
    got, planned = delivered(now), promised(now)
    if not got and not planned:
        fields = {}
        for field, frames, _ in sessions:
            fields[field] = fields.get(field, 0) + frames
        return ", ".join(f"{field} {n} frames" for field, n in fields.items()) or "no frames kept"
    parts = []
    for field in dict.fromkeys([f for f, _ in planned] + [f for f, _ in got]):
        bands = dict.fromkeys([b for f, b in planned if f == field] + [b for f, b in got if f == field])
        parts.append(field + " " + ", ".join(
            f"{band} {got.get((field, band), 0) / 60:.0f}"
            + (f" of {planned[(field, band)]:g}" if (field, band) in planned else "") + " min"
            for band in bands))
    return "; ".join(parts) + " (minutes of frames kept, of minutes planned)"


def delivered(now=None, hours=NIGHT_HOURS):
    """{(field folder, filter): seconds of frames kept} for the night's sessions."""
    import stacking
    now = now or time.time()
    out = {}
    for d in sorted((config.DATA / "frames").glob("*/2*")):
        try:
            begun = datetime.strptime(d.name[:15], "%Y%m%d-%H%M%S").timestamp()
        except ValueError:
            continue
        log = d / "frames.jsonl"
        if now - begun > hours * 3600 or not log.exists():
            continue
        first = next(iter(sorted(d.glob("light-*.fits"))), None)
        if first is None:
            continue
        try:
            header = stacking.load_light(first)[1]
            kept = sum(1 for line in log.read_text(encoding="utf-8").splitlines()
                       if line.strip() and json.loads(line).get("accepted"))
        except (OSError, ValueError, IndexError):
            continue
        key = (d.parent.name, str(header.get("FILTER") or "-"))
        out[key] = out.get(key, 0.0) + kept * float(header.get("EXPTIME") or 0)
    return out


def promised(now=None, hours=NIGHT_HOURS):
    """{(field folder, filter): minutes planned} from tonight's session blocks
    ("M33 L, 90 min")."""
    import re

    import stacking
    now = now or time.time()
    out = {}
    for step in load().get("steps", []):
        found = re.match(r"^(.*) (\S+), ([\d.]+) min", step.get("label") or "")
        when = step.get("started") or step.get("finished")
        if not step.get("session") or not found or (when and now - when > hours * 3600):
            continue
        key = (stacking.folder_name(found[1]), found[2])
        out[key] = out.get(key, 0.0) + float(found[3])
    return out


def mount_state(run=subprocess.run):
    """The mount's status (mount.py status --json's data), or None if it
    did not answer properly: a refusal (handset not answering or not set
    up, port busy) is no answer, never "not at home"."""
    try:
        done = run([sys.executable, str(config.SRC / "mount.py"), "status", "--json"], capture_output=True,
                   text=True, timeout=60)
        reply = json.loads(done.stdout)
    except (OSError, ValueError, subprocess.SubprocessError):
        return None
    data = reply.get("data") if isinstance(reply, dict) else None
    if not reply.get("ok", True) or not isinstance(data, dict) or "at_home" not in data:
        return None
    return data


def go_home(home=None, wait=600):
    """mount.py home, stopped with Ctrl-C (so mount.py stops the motors
    itself) if it has not finished in `wait` seconds."""
    if home:
        return home()
    proc = subprocess.Popen([sys.executable, str(config.SRC / "mount.py"), "home"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        proc.wait(timeout=wait)
    except subprocess.TimeoutExpired:
        import signal
        proc.send_signal(signal.SIGINT)
        try:
            proc.wait(timeout=30)
        except subprocess.TimeoutExpired:
            proc.kill()


DAWN_FILTERS = ("B", "G", "R", "L")    # the sky brightens through dawn: the faintest-through filter first
FLATS_LOG = config.DATA / "cache" / "dawn-flats.log"
FLATS_PID = config.DATA / "cache" / "dawn-flats.pid"   # the flats waiting for twilight, so a second end starts none


def night_filters(now=None, hours=NIGHT_HOURS):
    """The filters tonight's frames were taken in, from each session's first
    frame (the FILTER card is on the image's extension, not the primary)."""
    from astropy.io import fits
    now = now or time.time()
    seen = []
    for d in sorted((config.DATA / "frames").glob("*/2*")):
        try:
            begun = datetime.strptime(d.name[:15], "%Y%m%d-%H%M%S").timestamp()
        except ValueError:
            continue
        first = next(iter(sorted(d.glob("light-*.fits"))), None)
        if now - begun > hours * 3600 or first is None:
            continue
        try:
            with fits.open(first) as f:
                name = next((h.header["FILTER"] for h in f if h.header.get("FILTER")), None)
        except OSError:
            continue
        if name and name not in seen:
            seen.append(name)
    return seen


def dawn_filters(now=None):
    """LRGB, then any other filter imaged tonight (Ha, OIII, SII), last: a
    narrowband filter passes a sliver of the light, so it wants the
    brightest sky. 13 November 2026: the Pacman in Ha and OIII, and only
    LRGB flats would have been taken."""
    return list(DAWN_FILTERS) + [f for f in night_filters(now) if f not in DAWN_FILTERS]


def flats_at_other_gains(now=None, hours=NIGHT_HOURS):
    """{gain: [filters]} tonight's frames were taken at with no flat of that
    gain kept. The dawn flats run at the pictures' gain only, so on 20 December
    2026 Tabby's star and the red giants (gain 400) stood as unvalidated."""
    from astropy.io import fits

    import starwatch
    now = now or time.time()
    usual = int(config.hardware().get("imaging", {}).get("gain") or 1500)
    owed = {}
    for d in sorted((config.DATA / "frames").glob("*/2*")):
        try:
            begun = datetime.strptime(d.name[:15], "%Y%m%d-%H%M%S").timestamp()
        except ValueError:
            continue
        first = next(iter(sorted(d.glob("light-*.fits"))), None)
        if now - begun > hours * 3600 or first is None:
            continue
        try:
            with fits.open(first) as f:
                head = next((h.header for h in f if h.header.get("FILTER")), None)
            if head is None or int(float(head.get("GAIN", usual))) == usual or not starwatch.flat_at_another_gain(d):
                continue
        except (OSError, ValueError):
            continue
        bands = owed.setdefault(int(float(head["GAIN"])), [])
        if head["FILTER"] not in bands:
            bands.append(head["FILTER"])
    return owed


COMING_IN = config.DATA / "cache" / "coming-in.json"   # what the person said about bringing the scope in tonight


def coming_in(when, why="", now=None):
    """Keep what the person said about the scope tonight: a time they will
    bring it in (HH:MM, local), or "all-night" when it stays out till dawn.
    29 November 2026: rain was due at 05:00 and the person was coming out at
    03:30, but the night's end queued dawn flats for 07:00 and held the
    camera's warm-up behind them, so they waited in the rain's way."""
    now = now or time.time()
    if when != "all-night":
        time.strptime(when, "%H:%M")        # refuses anything else
    record = {"when": when, "why": why, "said": now}
    records.write(COMING_IN, record)
    return record


def coming_in_tonight(now=None, hours=NIGHT_HOURS):
    """What the person said tonight about bringing the scope in, or None
    when nothing was said this night (then the flats are taken as before)."""
    now = now or time.time()
    try:
        record = json.loads(COMING_IN.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return record if now - float(record.get("said", 0)) < hours * 3600 else None


def dawn_flats(popen=subprocess.Popen):
    """After a night with a cooled camera behind a filter wheel, take dawn
    sky flats in LRGB from where the telescope is parked, with nothing over
    the tube: calibrate.py waits for the twilight, camera closed until then.
    5 November 2026: after the 183M's first night no flats were taken (put
    down to dew that was really cloud), and by the time they were wanted
    the camera was packed away. Returns what to tell the person, or None."""
    import stacking
    camera = config.camera_name()
    if stacking.dark_method(camera) != "matched" or not config.hardware()["train"].get("filterwheel"):
        return None
    here = config.SRC
    # Then the camera keeper (keeper.py), if it holds the camera, warms the
    # sensor slowly and lets it go: the night's one warm-up, after the flats.
    # The two in turn by Python itself, not a Unix shell, so Windows runs them too.
    # Once a night: a second `schedule.py end` must not start a second set
    # against the same camera and wheel while the first waits for twilight.
    try:
        if alive(int(FLATS_PID.read_text(encoding="utf-8"))):
            return "The dawn flats are already waiting for the twilight (cache/dawn-flats.log)."
    except (OSError, ValueError):
        pass
    wanted = dawn_filters()
    flats = [sys.executable, str(here / "calibrate.py"), "flat", "--twilight", "--tell", "--filters", *wanted]
    # Two jobs (jobs.py): the flats, then the keeper's warm-up once the flats
    # have ended however they ended, so the sensor is always warmed slowly.
    import jobs
    FLATS_LOG.parent.mkdir(parents=True, exist_ok=True)
    flats_job = jobs.launch("dawn-flats", flats, why="the night's dawn sky flats", cwd=config.ROOT, log=FLATS_LOG)
    last = flats_job
    try:
        others = flats_at_other_gains()
    except Exception as problem:      # noqa: BLE001 - extra flats never hold up the night's end
        print(f"Flats at the photometry's gain were not worked out: {problem}", file=sys.stderr)
        others = {}
    for gain, bands in sorted(others.items()):
        last = jobs.launch(f"dawn-flats-gain{gain}", [*flats[:-len(wanted)], *bands, "--gain", str(gain)],
                           after=[f"{last}:ended"], why=f"flats at gain {gain}, as tonight's frames were taken", cwd=config.ROOT)
    jobs.launch("keeper-stop", keeper_stop(after=last), after=[f"{last}:ended"],
                why="the night's one slow warm-up, after the flats", cwd=config.ROOT)
    supervisor = (jobs.look(flats_job).get("supervisor"))
    if supervisor:
        FLATS_PID.write_text(str(supervisor), encoding="utf-8")
    return (f"Dawn flats in {', '.join(wanted[:-1])} and {wanted[-1]} will be taken from where it is parked as the sky brightens, "
            "with nothing over the tube, and you will be told when they are kept or if they fail: "
            "leave the camera, wheel and focus as they are until then.")


def camera_held():
    """Whether a session has the cooled camera: the keeper's, or the night's hold on Ekos's frames (indicam.py)."""
    import indicam
    import keeper
    return keeper.running() or bool(indicam.night_now())


def camera_ended(since):
    """How the session that ended after `since` left the camera, whichever it was, or None."""
    import indicam
    import keeper
    return keeper.ended_since(since) or indicam.night_ended(since)


def keeper_stop(after=None):
    """The command that ends the cold session there is now, and no later one. `after`: the job it waited for."""
    import indicam
    import keeper
    if indicam.night_now():
        return [sys.executable, str(Path(__file__).with_name("indicam.py")), "night-end"]
    session = keeper.session_id()
    return [sys.executable, str(Path(__file__).with_name("keeper.py")), "stop",
            *(["--of", str(session)] if session else ["--now", "the night's end"]), *(["--after-job", after] if after else [])]


def ready_to_come_in():
    """Whether the kit is recorded outside (kitwatch.py), by the person's word."""
    try:
        import kitwatch
        return kitwatch.status().get("state") == "out"
    except Exception:                       # noqa: BLE001 - never holds the night's end
        return False


def release_camera(popen=subprocess.Popen, night=True):
    """The camera keeper, if it holds the camera, told to warm the sensor
    slowly and let it go (in the background: the warm-up takes minutes).
    `night` False: the night ended before, and the person was told then."""
    import keeper
    if not camera_held() and not keeper.recovering():
        return False
    import jobs
    asked = time.time()
    warm = jobs.launch("keeper-stop", keeper_stop(), why="the camera let go: the slow warm-up", cwd=config.ROOT)
    if night and ready_to_come_in():
        # Said when it is true, not left for the person to guess (20 December
        # 2026: the kit was unplugged two minutes into the warm-up).
        # Only when both are so, read after the warm-up: warming now starts
        # before the park, so its end alone is no proof the mount is home
        # (22 December 2026).
        jobs.launch("ready-to-come-in", [sys.executable, str(Path(__file__).resolve()), "come-in-check",
                                                  "--since", f"{asked:.0f}"],
                    after=(f"{warm}:ended",), why="tell the person whether the kit can come in", cwd=config.ROOT)
    return True


def come_in_words(state, keeper_holds, ending=None):
    """What the person is told once the warm-up has ended: ready to bring in
    only when the mount reads parked AND the keeper has let the camera go
    AND kept a finished warm-up since it was asked to (`ending`,
    keeper.ended_since); otherwise which is not so. A keeper that has gone
    quiet is no proof: it may have crashed, lost the USB or timed out."""
    wrong = []
    if state is None:
        wrong.append("the mount did not answer, so its park is not confirmed")
    elif not state.get("at_home"):
        wrong.append(f"the mount is NOT parked ({state.get('state', 'where it was')})")
    if keeper_holds:
        wrong.append("the camera has NOT been let go (its keeper still holds it)")
    elif ending is None:
        wrong.append("the camera's warm-up has no recorded end, so it is not known to be warm")
    elif not ending.get("warmed"):
        wrong.append("the camera's warm-up did not finish" + (f" ({ending['words']})" if ending.get("words") else ""))
    if not wrong:
        return "Parked, the camera's warm-up finished and the camera closed: the telescope is ready to bring in."
    return "NOT ready to bring in: " + "; ".join(wrong) + ". Please check before unplugging."


def come_in_check(since=0, send=None, run=subprocess.run):
    import notify
    words = come_in_words(mount_state(run), camera_held(), camera_ended(since))
    (send or notify.send)(words)
    print(words)
    return words.startswith("Parked")


# What watches the sky or the guide star for a night and has no business
# after it: stopped by tidy() at the night's end. The status page, the
# stream's watcher and the night-end timer are services and stay.
def rain_due(look=None):
    """Why the night end takes no flats for the rain, or None: rain on the
    radar here or due within its reach. A failed look is not dry: it is said."""
    try:
        import rain
        a = (look or rain.look)()
    except Exception as problem:            # noqa: BLE001 - not known is not dry
        return f"the rain radar could not be read ({problem})"
    # The rain watch's own decision (rain.warning_state), so the flats and
    # the watch never disagree; anything but dry stops the flats.
    state, why = rain.warning_state(a)
    return None if state == "dry" else why


STALE_WATCH_S = 30 * 60
SKY_STEPS = ("shoot.py", "patrol.py", "focus.py", "polaralign.py", "mosaic.py", "lucky.py", "moon.py", "starwatch.py",
             "ekosscheduler.py")


def outdoor_unready(plan=None, kit=None, processes=None, beat=None):
    """Why the queued sky steps may not start, or None. A step under the sky
    needs the kit recorded outside and a rain watch running (17 December
    2026: the runtime, not the procedure, holds this). Darks, flats indoors
    and mount work queue no sky step and are never stopped by it."""
    import kitwatch
    steps = [s for s in (plan or load()).get("steps", []) if s.get("status") in (None, "queued", "waiting")]
    import policy     # ./ty shoot is shoot.py too: by name alone it slipped past this gate
    if not any(Path(str(w)).name in SKY_STEPS for s in steps for w in s.get("command") or []) and \
            not any(policy.script_run(s.get("command") or []) in SKY_STEPS for s in steps):
        return None
    if (kit if kit is not None else kitwatch.status()).get("state") != "out":
        return "the night's steps are under the sky but the kit is not recorded outside: ./ty kitwatch --out"
    if config.DEMO:
        return None     # no real rain on a pretend telescope: rain_guard starts no watch for it
    if not any(any(Path(w.strip('"')).name == "rain.py" for w in line) and "--wake" in line
               for _pid, line in (processes or host.ours)()):
        return "no rain watch running with the kit outside"
    # Running is not working: readiness's own check of its heartbeat. A watch
    # with no look in 30 min is hung and holds the sky steps; one whose radar
    # fails still looks (the model stands in, and three failures wake the
    # person), so it does not.
    import readiness
    r = readiness.check_rain(processes=processes, beat=beat)
    if r["state"] == "NOT" and "no look" in r["detail"]:
        return f"the rain watch is {r['detail']}"
    return None


def watch_age(beat=None, now=None):
    """Seconds since the rain watch's last look (rain.py's heartbeat), or None."""
    import records
    import rain
    rec = records.read(beat or rain.WATCH_BEAT, {}) or {}
    return (now or time.time()) - rec["t"] if rec.get("t") else None


def rain_guard(say=print, launch=None, processes=None, present=None, room=None, beat=None):
    """A rain watch that wakes the person, whenever telescope devices are
    recorded out (kitwatch.py --out, the setup's first step) and none is running: started by the schedule's run and its
    end, so the kit is guarded by code and not by an agent reading its
    briefing (17 December 2026: no rain watch ran all night, the night end
    left the kit out with a shower 8 km off, and the agent waved it off on a
    stale "in" record). Connected counts as exposed; it stays past the
    night's end (tidy leaves rain.py --wake running) until the kit is in.
    Returns the job started, or None."""
    import jobs
    import kitwatch
    launch = launch or jobs.launch
    processes = processes or host.ours
    # Out by the record the setup makes (kitwatch.py --out), not by USB:
    # darks and mount work indoors are plugged in too. `present` stays for
    # tests and is no longer the trigger.
    # Nor in the demo: a pretend night end left a real watch running for days (found 27 December 2026).
    if config.DEMO or kitwatch.status().get("state") != "out":
        return None
    running = [pid for pid, line in processes()
               if any(Path(w.strip('"')).name == "rain.py" for w in line) and "--wake" in line]
    if running:
        # Running is not working: a watch whose last look is over half an
        # hour old is hung, and is replaced (17 December 2026).
        # Every watch writes a beat as it starts and at each look; none at
        # all, or none for half an hour, is a watch not watching.
        age = watch_age(beat)
        if age is not None and age < STALE_WATCH_S:
            return None
        for pid in running:
            try:
                os.kill(pid, signal.SIGTERM)
            except OSError:
                pass
        say("the rain watch had not looked for over half an hour (or never): replaced")
    if room is None:
        try:
            import alert
            room = alert.settings().get("call_room")
        except Exception:       # noqa: BLE001 - the watch goes without a light
            room = None
    cmd = [sys.executable, str(Path(__file__).with_name("rain.py")), "--watch", "--every", "5", "--until", "in", "--wake"]
    if room:
        cmd += ["--flash", room]
    job = launch("rainwatch", cmd, why="rain on the kit while it is plugged in", cwd=config.ROOT, kind="service")
    say(f"rain watch started (it wakes the person{' and flashes ' + room if room else ''}): the kit is recorded out")
    return job


RAIN_CHECK_S = 300       # how often a running step's backstop checks the rain watch


def is_sky_step(step):
    import policy
    command = step.get("command") or []
    return any(Path(str(w)).name in SKY_STEPS for w in command) or policy.script_run(command) in SKY_STEPS


def keep_rain_watch(say=print, send=None, processes=None, beat=None):
    """With the kit recorded out: a rain watch running and looking, a new one
    started when it has gone or hung (rain_guard), and the phone told either
    way. None when the kit is guarded (or in); otherwise why, said to the phone
    as not protected. Never raises."""
    def tell(words):
        try:
            import notify
            (send or notify.send)(words)
        except Exception:                   # noqa: BLE001 - said here at least
            say(f"(not sent to the phone) {words}")
    try:
        import kitwatch
        if kitwatch.status().get("state") != "out":
            return None
        job = rain_guard(say=say, processes=processes, beat=beat)
    except Exception as problem:            # noqa: BLE001
        why = f"the rain watch could not be checked or restarted ({problem.__class__.__name__}: {problem})"
        say(why)
        tell(f"The telescope is NOT protected from rain: {why}. Please check it.")
        return why
    if job:
        tell("The rain watch had stopped (or stopped looking) with the telescope outside: a new one has "
             "been started.")
    return None


WATCHERS = ("skywatch.py", "skycam.py", "rain.py", "mountprobe.py", "runwatch.py", "liveview.py", "brokers.py")
# The night's servers and the stream: nothing to serve or show once the kit is bagged with the night over, or in.
SERVERS = {"indimount.py": "serve", "myfp2.py": "serve", "stream.py": "watch"}


# Outdoor monitoring and the streams: they stay until the person says the
# kit is in (22 December 2026), then kitwatch --in stops them (tidy(indoors=True)).
OUTDOOR = ("skycam.py", "liveview.py")


def tidy(say=print, wait_s=20, indoors=False):
    """Stop what was left watching for the night: the guider (by its own stop
    order, so its pulses end cleanly), then each watcher by Ctrl-C (so it
    closes what it holds), then by force if it is still there. Returns the
    lines said. 12 November 2026: a rain watch, a cloud watch and a loop of
    guide tests were all still running when the night was ended."""
    import signal
    said = []

    def tell(line):
        said.append(line)
        say(line)
    guiding = stop_guiding(say=tell)
    if guiding not in ("stopped", "not running"):
        tell(f"PHD2: guiding NOT confirmed stopped: {guiding}")
    import nightorder
    kept = nightorder.left()
    watched = bool(kept) and not kept.get("closed")         # what sees it home asks and stops it through the mount's link
    found = []
    for pid, line in host.ours():       # Linux and Windows alike
        names = [Path(w.strip('"')).name for w in line]
        # A rain watch that wakes the person (rain.py --wake) guards the kit
        # until it is indoors, not the night: it stays (21 November 2026,
        # "make sure the night end does not cancel the rain monitor").
        if not indoors and "rain.py" in names and "--wake" in line:
            tell(f"rain.py --wake (process {pid}): left running, until the telescope is in")
            continue
        if not indoors and any(n in OUTDOOR for n in names):
            tell(f"{next(n for n in names if n in OUTDOOR)} (process {pid}): left running, until the telescope is in")
            continue
        if "indimount.py" in names and watched:
            tell(f"indimount.py (process {pid}): left running, as a telescope a chat pointed is still to be seen still")
            continue
        if "--stay" in line and any(n in ("skycam.py", "myfp2.py", "indimount.py") for n in names):
            continue                    # asked for with the kit in (28 December 2026: stopped 8 s after it began)
        name = next((n for n in names if n in WATCHERS or indoors and SERVERS.get(n) in line), None)
        if name == "brokers.py" and "--watch" not in line:
            continue                    # a question asked of the brokers, not the night's watch of them
        if name and pid != os.getpid():
            found.append((pid, name))
    for pid, name in found:
        try:
            host.interrupt(pid)
        except OSError:
            continue
    end_by = time.time() + wait_s
    for pid, name in found:
        while time.time() < end_by and alive(pid):
            time.sleep(0.5)
        if alive(pid):
            try:
                os.kill(pid, signal.SIGTERM)
            except OSError:
                pass
            for _ in range(10):
                if not alive(pid):
                    break
                time.sleep(0.5)
        tell(f"{name} (process {pid}): " + ("NOT confirmed stopped" if alive(pid) else "stopped"))
    return said


PUT_AWAY = ("bagged", "in")


def kit_state():
    """Where the kit is by the person's word: "out", "bagged", "in", or None."""
    try:
        import kitwatch
        return kitwatch.status().get("state")
    except Exception:                       # noqa: BLE001 - never holds the night's end
        return None


def ended_at(now=None):
    """When the night now over was ended, whoever recorded it; None when it
    has not been, or went on after it (frames kept since)."""
    now = now or time.time()
    try:
        at = float(ENDED.read_text(encoding="utf-8").strip())
    except (OSError, ValueError):
        return None
    if now - at >= NIGHT_HOURS * 3600 or any(newest > at + 600 for _, frames, newest in tonight(now) if frames):
        return None
    return at


def unended(now=None):
    """Whether tonight has kept frames and has not been ended since."""
    return any(frames for _, frames, _ in tonight(now)) and ended_at(now) is None


def after_the_night(at, say=print):
    """What follows the night ended at `at` (nightafter.py: pictures, stacks,
    search, scores, backup, diary), queued once each. Why it could not be, or None."""
    try:
        import nightafter
        nightafter.follow(say=say, now=at)
        return None
    except (Exception, SystemExit) as problem:      # noqa: BLE001 - never holds the night's end; the guard tries again
        say(f"what follows the night was NOT queued: {problem}")
        return f"the stacks and the rest were not queued ({problem})"


def night_ended_since(t):
    """Whether schedule.py end has run since time t."""
    try:
        return float(ENDED.read_text(encoding="utf-8").strip()) >= t
    except (OSError, ValueError):
        return False


def stop_observing(say=print, wait_s=60):
    """Stop the schedule's runner and every step it has running, by Ctrl-C
    (so a run closes its frames and the guider), then by force. A minute: a
    KStars that will not close takes 20 s by itself (1 January 2027), and a
    step still there means no park."""
    import signal
    pids = []
    try:
        pids.append(int(RUNNER.read_text(encoding="utf-8").strip()))
    except (OSError, ValueError):
        pass
    pids += [int(s["pid"]) for s in load()["steps"] if s["status"] == "running" and s.get("pid")]
    pids = [p for p in dict.fromkeys(pids) if p != os.getpid() and alive(str(p))]
    for pid in pids:
        try:
            host.interrupt(pid)
        except OSError:
            pass
    end_by = time.time() + wait_s
    left = []
    for pid in pids:
        while time.time() < end_by and alive(str(pid)):
            time.sleep(0.5)
        if alive(str(pid)):
            try:
                os.kill(pid, signal.SIGTERM)
            except OSError:
                pass
            for _ in range(10):         # SIGTERM given 5 s to be seen to work
                if not alive(str(pid)):
                    break
                time.sleep(0.5)
        if alive(str(pid)):
            left.append(pid)
            say(f"observing (process {pid}): NOT confirmed stopped: still running after Ctrl-C and SIGTERM")
        else:
            say(f"observing (process {pid}): stopped (confirmed gone)")
    return left


def end(say=print, send=None, run=subprocess.run, now=None, home=None, start_flats=None, asked=False):
    """The night is over. Each step is said with its time, and as asked,
    confirmed or FAILED, never one for another (22 December 2026):
    1. no further step may start (night.ended written; a failure to write it
       is said, and the runner is stopped all the same);
    2. the step running and the runner stopped, each confirmed gone; PHD2's
       guiding stopped, confirmed by its state, or said unconfirmed;
    3. the camera's warm-up started at once, before the park, when no dawn
       flats will be taken: a park that fails or takes its 10 minutes does not
       hold it, nor a warm-up that fails the park;
    4. the mount sent home (mount.py, its motion lock and checks), unless an
       observing process could not be stopped (it may still command the
       mount: said, and left for a person), and its arrival checked;
    5. only then the night's own watchers tidied (the outdoor ones, the rain
       watch, the security camera and the live view, stay until the person
       says the kit is in: `kitwatch --in`, or they have already bagged it:
       then those, the servers and the stream stop here), what follows the
       night queued (nightafter.py), the night summed up and the person told.
    It works whatever state the kit is in (27 December 2026: a night called
    off with the kit bagged and unplugged was never ended, and its stacks
    and diary were forgotten): recorded in, nothing is moved; a mount not
    connected is not asked to park, and bagged, that is no fault.
    `asked`: the person ended the night (`schedule.py end`, on their word):
    never dawn flats. Ended by itself at dawn (the guard, the runner): dawn
    flats after the park, unless the scope is being brought in or rain is
    due. Returns whether it is parked, or put away with no mount to park."""
    import notify
    send = send or notify.send
    now = now or time.time()
    problems = []

    def mark(what):
        say(f"{datetime.now():%H:%M:%S} night end: {what}")
    mark("asked by the person" if asked else "the night's end, by itself")
    try:
        # First, before anything else: no further step may start (20 December
        # 2026: the runner started the next target at 22:03 while the night
        # was being ended). The runner reads ENDED before each step. Written
        # before any move, so a move that goes wrong is never tried again by
        # the guard.
        ENDED.parent.mkdir(parents=True, exist_ok=True)
        ENDED.write_text(str(now), encoding="utf-8")
        if float(ENDED.read_text(encoding="utf-8")) != now:
            raise OSError("read back differently")
        mark("no further step will start (night.ended written)")
    except (OSError, ValueError) as problem:
        problems.append(f"the night's end could not be recorded ({problem})")
        mark(f"FAILED to record the night's end ({problem}): the runner is stopped below, but a runner "
             "started later would not know the night is over")
    left = stop_observing(say=say) or []
    try:
        close_steps(now, left)
    except Exception as problem:            # noqa: BLE001 - the park and the warm-up come first
        say(f"the schedule's steps could not be closed: {problem}")
    if left:
        problems.append(f"observing process {', '.join(map(str, left))} could not be stopped")
        mark(f"FAILED: observing process {', '.join(map(str, left))} still running")
    else:
        mark("observing stopped (confirmed)")
    guiding = stop_guiding(say=say)
    if guiding == "stopped":
        mark("guiding stopped (PHD2 says Stopped)")
    elif guiding == "disconnected":
        problems.append("PHD2 did not stop guiding: its equipment was disconnected before the park")
        mark("guiding NOT stopped; PHD2's equipment disconnected, so it sends the mount no pulses")
    elif guiding and guiding != "not running":
        problems.append(f"PHD2: {guiding}")
        mark(f"guiding NOT confirmed stopped: {guiding}")
    kit = kit_state()
    said = coming_in_tonight(now)
    bringing_in = asked or kit in PUT_AWAY or bool(said and said.get("when") != "all-night")
    sessions = tonight(now)
    # No flats waiting out the night with rain on the radar (17 December
    # 2026: flats were queued with a shower 8 km off and the kit out).
    wet = rain_due() if sessions and not bringing_in else None
    flats_wanted = bool(sessions) and not bringing_in and not wet
    warming = False
    if not flats_wanted:
        warming = warm_up(mark, problems)
    flats = None
    if left or (str(guiding).startswith(STILL_GUIDING) and EQMOD not in str(guiding)):
        state = mount_state(run)
        parked = bool(state and state.get("at_home"))
        mark("park NOT asked: " + ("an observing process is still running and may command the mount" if left else
                                   "PHD2 is still guiding and would pulse the mount during it"))
    else:
        state = mount_state(run) if kit != "in" else None
        if state is None:
            mark("the kit is in: nothing to park" if kit == "in" else "bagged, and the mount is not connected: nothing to park"
                 if kit == "bagged" else "the mount did not answer: not parked")
            parked = False
        else:
            if not state.get("at_home"):
                mark("park asked")
                try:
                    go_home(home)
                    state = mount_state(run) or {}
                except Exception as problem:    # noqa: BLE001 - the rest of the night's end and its report still go
                    # Not parked unless the axes say so; the rain watch and
                    # the report below still run (22 December 2026).
                    mark(f"park FAILED: {problem}")
                    problems.append(f"the park failed ({problem})")
                    try:
                        state = mount_state(run) or {}
                    except Exception:           # noqa: BLE001
                        state = {}
                    state = {"state": "where it was (the park failed)", **state}
            parked = bool(state.get("at_home"))
            mark("parked (by the axis readouts)" if parked else f"NOT parked: {state.get('state', 'where it was')}")
    if parked:
        from broadcast import director
        director.clear()                # parked: the stream names no target now
    if flats_wanted:
        if parked:
            try:
                flats = (start_flats or dawn_flats)()
            except OSError as problem:      # could not start: the camera is still warmed below
                say(f"The dawn flats could not be started ({problem}).")
        if flats:
            mark("dawn flats started; the camera is warmed after them")
        else:
            warming = warm_up(mark, problems)
    # What can wait for the park and the warm-up: the night's own watchers
    # (the outdoor ones stay until the kit is in).
    tidy(say=say, indoors=kit in PUT_AWAY)
    try:
        rain_guard(say=say)
    except Exception as problem:            # noqa: BLE001
        say(f"the rain watch could not be started: {problem}")
    unqueued = after_the_night(now, say)
    if unqueued:
        problems.append(unqueued)
    got = summary(tonight(now))
    if state is None and kit in PUT_AWAY:
        words = f"Observation is over. Tonight: {got}. The telescope is {kit}."
    elif state is None:
        words = f"Observation is over. Tonight: {got}. The mount did not answer, so it may not be parked: please check it."
    elif parked:
        words = f"Observation is over. Tonight: {got}. The telescope is parked at home (by its axis readouts)."
    else:
        words = (f"Observation is over. Tonight: {got}. The telescope could NOT be parked: it is still "
                 f"{state.get('state', 'where it was')}. Please check it.")
    if flats:
        words += f" {flats}"
    if wet:
        words += f" No dawn flats: {wet}. Cover the scope or bring it in."
    if asked and parked:
        words += " No dawn flats: you ended the night."
    elif bringing_in and said:
        words += (f" No dawn flats: you are bringing the scope in at {said['when']}"
                  + (f" ({said['why']})" if said.get("why") else "") + ".")
    if warming:
        words += " The camera is being warmed slowly, then let go."
    if problems:
        words += " PROBLEMS: " + "; ".join(problems) + "."
    say(words)
    send(words, say=say)
    mark("the person told")
    return parked or (state is None and kit in PUT_AWAY)


def warm_up(mark, problems):
    """release_camera, said; an error starting it is a problem said and sent,
    never one that stops the night's end before its park (22 December 2026)."""
    try:
        import ninanight
        warming = ninanight.warm() if ninanight.own() else release_camera()
    except Exception as problem:            # noqa: BLE001
        problems.append(f"the camera's warm-up could not be started ({problem})")
        mark(f"FAILED to start the camera's warm-up ({problem})")
        return False
    mark("camera warm-up started" if warming else "camera: no cooled camera held, nothing to warm")
    return warming


@transaction
def close_steps(now, left=(), queued=True, why="the night was ended"):
    """The schedule says what happened at the night's end (22 December 2026:
    the step stopped by it still read "running", and the next "queued", in
    the pretend night): the step running is left out as interrupted, unless
    its process could not be stopped, and every queued step is left out,
    the night ended (`queued` False, the emergency park: they stay queued)."""
    plan = load()
    for step in plan["steps"]:
        if step["status"] == "running" and not (step.get("pid") and int(step["pid"]) in left):
            step.update(status="skipped", finished=now, interrupted=True, why=why)
        elif step["status"] == "queued" and queued:
            step.update(status="skipped", finished=now, why=f"not started: {why}")
    plan.pop("paused", None)
    save(plan)


STILL_GUIDING = "still guiding"
EQMOD = " through EQMod, which refuses guide pulses while it is not tracking"


def stop_guiding(say=print, wait_s=10):
    """PHD2's guiding stopped before the mount is parked: "stopped" (it was
    guiding and its state now says Stopped), "disconnected" (it did not stop,
    and its equipment was let go: no pulse can reach the mount), "not
    running" (nothing listens on its port, or it was not guiding), "still
    guiding: ..." (it answered, and neither stopped nor let go), or why it
    could not be reached or answered with an error."""
    import interface
    try:
        import phd2
        link = phd2.Phd2(phd2.address(), timeout=2.0)
    except interface.Refusal as problem:
        # Phd2 says a failed connection as a Refusal, which is a SystemExit:
        # `except Exception` never caught it, and the night's end stopped
        # here, before the park, whenever PHD2 was not running (found 22
        # December 2026).
        words = str(problem)
        if "Errno 111" in words or "Connection refused" in words or "Errno 61" in words or "10061" in words:
            return "not running"
        return f"PHD2 could not be reached ({words})"
    except Exception as problem:            # noqa: BLE001
        return f"PHD2 could not be reached ({problem})"
    try:
        state = link.call("get_app_state")
        if state in ("Stopped", None):
            return "not running"
        link.call("stop_capture")
        end_by = time.time() + wait_s
        while time.time() < end_by:
            state = link.call("get_app_state")
            if state == "Stopped":
                say("PHD2: guiding stopped")
                return "stopped"
            time.sleep(0.5)
        # Still guiding after the stop: its equipment let go (PHD2's own
        # set_connected), so no guide pulse can reach the mount during the
        # park (22 December 2026).
        link.call("set_connected", [False])
        end_by = time.time() + wait_s
        while time.time() < end_by:
            if not link.call("get_connected"):
                say(f"PHD2: did not stop ({state}); its equipment disconnected")
                return "disconnected"
            time.sleep(0.5)
        # Through EQMod its pulses cannot move a mount that is not tracking: EQMod
        # refuses them during a GoTo, the park and parked ("Can not guide if not
        # tracking", its simulator, 22 December 2026), so the park may go on.
        import indimount
        kit = link.call("get_current_equipment") or {}
        through = (kit.get("mount") or {}).get("name") == f"INDI Mount [{indimount.DEVICE}]"
        return (f"{STILL_GUIDING}{EQMOD if through else ''}: asked to stop and to disconnect, "
                f"still {state} after {2 * wait_s} s")
    except (Exception, interface.Refusal) as problem:      # noqa: BLE001 - a Refusal is a SystemExit
        return f"PHD2 answered with an error ({problem})"
    finally:
        try:
            link.close()
        except Exception:                   # noqa: BLE001
            pass


def driving(line, names=IMAGING, ty=TY_MOVING):
    """Whether a command line runs a script that drives the mount or camera:
    by name anywhere in it (`timeout --signal=INT N ./ty shoot`), or as
    `ty shoot`, `ty mount` and the like."""
    words = [Path(w).name for w in line]
    return any(w in names for w in words) or any(a == "ty" and b in ty for a, b in zip(words, words[1:]))


def busy():
    """A process driving the mount or camera: whatever holds the mount (Ekos's commands among them), or by its command line."""
    import mount
    if mount.owner():
        return True
    for proc in Path("/proc").glob("[0-9]*"):
        try:
            line = [w.decode(errors="replace") for w in (proc / "cmdline").read_bytes().split(b"\0") if w]
        except OSError:
            continue
        if driving(line):
            return True
    return False


def unmoved(state, now):
    """Whether the mount is tracking where it was at the guard's last look
    (within STILL): nobody is moving it with the handset or a program.
    Remembers this look."""
    last = None
    try:
        last = json.loads(LOOKED.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        pass
    try:
        records.write(LOOKED, {"time": now, "ra": state.get("ra_hours"), "dec": state.get("dec_deg")}, indent=None)
    except OSError:
        pass
    if not last or state.get("state") != "tracking" or None in (last.get("ra"), state.get("ra_hours")):
        return False
    gap = now - last.get("time", 0)
    ra = abs(state["ra_hours"] - last["ra"]) % 24
    return 0 < gap <= STILL[2] and min(ra, 24 - ra) <= STILL[0] and abs(state["dec_deg"] - last["dec"]) <= STILL[1]


def in_the_dark(when):
    """Whether the Sun was more than 6 degrees down at `when`; yes where the site is not known."""
    try:
        import sky
        from astropy.time import Time
        return sky.sun_now(config.load()["site"], Time(when, format="unix"))[0] < -6
    except (Exception, SystemExit):         # noqa: BLE001
        return True


def last_activity():
    """When the telescope was last used for anything that is not a kept
    frame: the guider's heartbeat and logs, a mount probe, the cloud watch's
    frames, the camera's newest picture. 12 November 2026, 04:02: the guard
    ended a night of guide-scope tests in a clear spell (calibration at
    03:49, guiding at 04:02), parked the mount and warmed the camera, since
    none of that kept a frame."""
    places = [filepaths.GUIDE, filepaths.GUIDE_RUN_LOG, config.DATA / "web" / "latest.jpg"]
    places += list((config.DATA / "frames" / "guide").glob("*"))
    times = []
    for place in places:
        try:
            times.append(place.stat().st_mtime)
        except OSError:
            pass
    # The sky's record only by its cameras: the radar's looks go into it too,
    # every few minutes day and night, and for as long as they counted the
    # guard never ended a night (found 27 December 2026).
    try:
        with open(filepaths.SKY_SEEN, encoding="utf-8") as f:
            rows = f.readlines()[-300:]
        seen = [json.loads(row)["t"] for row in rows if '"camera"' in row]
        if seen and in_the_dark(max(seen)):     # one still watching after dawn holds nothing up
            times.append(max(seen))
    except (OSError, ValueError, KeyError):
        pass
    return max(times, default=0.0)


def guard(say=print, send=None, run=subprocess.run, now=None, running=None):
    """End the night (`end`) if it is over and nobody has: morning, the
    night has imaged, nothing kept for IDLE_MINUTES, the schedule not
    running, nothing driving the mount or camera, this night not already
    ended, and the mount tracking unmoved since the last look. Returns why
    it did nothing, or "ended"."""
    # The rain watch first, at every hour, by this systemd timer and not by
    # an agent (17 December 2026): a kit plugged in with no watch running is
    # started one, and the phone is told it was missing.
    try:
        if rain_guard(say=say):
            import notify
            (send or notify.send)("No rain watch was running with the telescope recorded outside: one has been started "
                                  "(it wakes you if rain is due).")
    except Exception as problem:            # noqa: BLE001 - said; the guard goes on
        say(f"the rain watch could not be started: {problem}")
    try:                                    # a telescope a chat pointed, and what was to see it home gone
        import nightorder
        if nightorder.guard_again():
            say("a telescope a chat left tracking is being watched over again")
        elif nightorder.watch_any():
            say("a telescope left tracking is being watched over")
        if nightorder.recover():
            say("the night goes on: what ran it was lost")
    except (Exception, SystemExit) as problem:      # noqa: BLE001 - a refusal is a SystemExit; the guard goes on to end the night
        say(f"the watch over a chat's telescope could not be started: {problem}")
    now = now or time.time()
    # A night recorded as ended, by whatever ended it, at any hour: what
    # follows it is queued if it has not been, and a kit put away has nothing
    # left watching it.
    at = ended_at(now)
    going = runner() is not None
    if at and not going and not (running or busy)():
        after_the_night(at, say)
        if kit_state() in PUT_AWAY:
            tidy(say=say, indoors=True)
    hour = datetime.fromtimestamp(now).hour
    if not MORNING[0] <= hour < MORNING[1]:
        return "not morning"
    sessions = tonight(now)
    import keeper
    # A night of cloud keeps no frames but still leaves the camera cold and
    # the mount tracking towards its limit: the camera kept counts as a
    # night too (12 November 2026: nothing kept all night, nothing would
    # have parked it).
    if not sessions and not camera_held() and not keeper.recovering():
        return "nothing imaged tonight and the camera not kept"
    if sessions and now - max(s[2] for s in sessions) < IDLE_MINUTES * 60:
        return "still imaging"
    if now - last_activity() < IDLE_MINUTES * 60:
        return "the telescope was in use within the last half hour"
    ended = at is not None
    if ended and not camera_held():
        return "already ended"
    if going:
        return "the schedule is running"
    if (running or busy)():
        return "something is driving the mount or camera"
    # The keeper knows its users; the list of names above only backs it up.
    used = keeper.in_use(now, within=IDLE_MINUTES * 60)
    if used:
        return used
    import kitwatch
    kit = kitwatch.status()
    import indicam
    if kit.get("state") == "in" and (keeper.began() or (indicam.night_now() or {}).get("began") or 0) > float(kit.get("since") or 0):
        return "the camera's cold session began indoors: not the night's to end"
    if ended:
        # Its own warm-up was put off (the flats stopped, another job at the camera) and nothing has used it since.
        release_camera(night=False)
        return "already ended; the camera is being warmed and let go"
    # Every other state goes through the one night end, which copes with a kit
    # brought in or bagged (18 December 2026: parked 01:26, in at 01:30, and
    # at 03:04 an alert that the unplugged mount could not be reached), one
    # already home, and a mount that does not answer (said once, never moved).
    state = mount_state(run) if kit.get("state") not in PUT_AWAY else None
    if state is None or state.get("at_home"):
        end(say=say, send=send, run=run, now=now)
        return "ended"
    if not unmoved(state, now):
        return "not yet seen tracking unmoved"
    end(say=say, send=send, run=run, now=now)
    return "ended"


def install(say=print, run=subprocess.run, home=None):
    """The guard every 10 minutes, as a systemd user timer, from this
    checkout: the real one, whose motion lock and frames are the night's."""
    root = config.ROOT
    # config.HOME, not the checkout: a fresh install keeps its data in a folder of its own, and was refused (31 December 2026).
    if Path(config.DATA).resolve() != Path(config.HOME).resolve() or (Path(root) / ".git").is_file():
        import interface
        raise interface.Refusal("INVALID_REQUEST", "Install the guard from the telescope's own checkout, where its "
                                "frames and motion lock are, not from a copy, a worktree or with TY_DATA set.")
    if sys.platform == "win32":
        return install_windows(say, run)
    place = Path(home or Path.home()) / ".config" / "systemd" / "user"
    place.mkdir(parents=True, exist_ok=True)
    (place / "ty-night-end.service").write_text(
        "[Unit]\nDescription=telescopeyoke: park and say so when the night is over\n\n"
        # KillMode=process: the rain watch the guard starts outlives the
        # oneshot (17 December 2026: systemd killed it as the guard ended).
        f"[Service]\nType=oneshot\nKillMode=process\nWorkingDirectory={root}\n"
        f"ExecStart={sys.executable} {config.SRC / 'jobs.py'} bg night-end-guard --wait --kind routine -- "
        f"{sys.executable} {config.SRC / 'schedule.py'} guard\n", encoding="utf-8")
    (place / "ty-night-end.timer").write_text(
        "[Unit]\nDescription=telescopeyoke: check every 10 minutes whether the night is over\n\n"
        "[Timer]\nOnBootSec=10min\nOnUnitActiveSec=10min\n\n[Install]\nWantedBy=timers.target\n",
        encoding="utf-8")
    run(["systemctl", "--user", "daemon-reload"], check=True)
    run(["systemctl", "--user", "enable", "--now", "ty-night-end.timer"], check=True)
    say(f"The night-end guard runs every 10 minutes ({place / 'ty-night-end.timer'}). "
        "Stop it: systemctl --user disable --now ty-night-end.timer")
    # The satellite keeper beside it (12 November 2026): clouds.py --approach
    # every 10 minutes, so each picture is kept as it comes out and a sky
    # check never waits on EUMETSAT for the last hour's.
    (place / "ty-satellite.service").write_text(
        "[Unit]\nDescription=telescopeyoke: keep the newest satellite picture and the cloud's approach\n\n"
        f"[Service]\nType=oneshot\nWorkingDirectory={root}\nTimeoutStartSec=8min\n"
        f"ExecStart={sys.executable} {config.SRC / 'jobs.py'} bg satellite --wait --kind routine -- "
        f"{sys.executable} {config.SRC / 'clouds.py'} --approach\n", encoding="utf-8")
    (place / "ty-satellite.timer").write_text(
        "[Unit]\nDescription=telescopeyoke: the satellite's pictures kept every 10 minutes\n\n"
        "[Timer]\nOnBootSec=2min\nOnUnitActiveSec=10min\n\n[Install]\nWantedBy=timers.target\n",
        encoding="utf-8")
    run(["systemctl", "--user", "daemon-reload"], check=True)
    run(["systemctl", "--user", "enable", "--now", "ty-satellite.timer"], check=True)
    say(f"The satellite keeper runs every 10 minutes ({place / 'ty-satellite.timer'}). "
        "Stop it: systemctl --user disable --now ty-satellite.timer")


TASK = "TelescopeYoke guard"


def install_windows(say=print, run=subprocess.run, wait=60):
    """The same guard, every 10 minutes, by Windows' own Task Scheduler, while its owner is signed in. Not yet beside a mount on Windows."""
    quiet = Path(sys.executable).with_name("pythonw.exe")       # no window every ten minutes
    words = subprocess.list2cmdline([str(quiet if quiet.exists() else sys.executable), str(config.SRC / "schedule.py"), "guard"])
    done = run(["schtasks", "/Create", "/F", "/TN", TASK, "/SC", "MINUTE", "/MO", "10", "/TR", words], capture_output=True, text=True)
    if done.returncode:
        raise interface.Refusal("INTERNAL_ERROR", f"Windows did not take the guard's task: {(done.stderr or done.stdout).strip()[-300:]}")
    # Windows' own default is not to start a task on battery, and to end it when the mains goes: the moment it is there for.
    # schtasks has no switch for it.
    mains = run(["powershell", "-NoProfile", "-Command", f"$t = Get-ScheduledTask -TaskName '{TASK}' -ErrorAction Stop; "
                 "$t.Settings.DisallowStartIfOnBatteries = $false; $t.Settings.StopIfGoingOnBatteries = $false; "
                 "Set-ScheduledTask -InputObject $t -ErrorAction Stop | Out-Null"], capture_output=True, text=True)
    if mains.returncode:
        say("The guard will not run on battery: Windows did not take that setting. In Task Scheduler, the task's Conditions, "
            "untick 'Start the task only if the computer is on AC power'.")
    began = time.time()
    run(["schtasks", "/Run", "/TN", TASK], capture_output=True, text=True)
    # A night is refused until it has run once, and its first run takes some seconds (1 January 2027: a start 30 s after this was refused).
    while not (ran := GUARDED.exists() and GUARDED.stat().st_mtime >= began - 1) and time.time() - began < wait:
        time.sleep(1)
    if not ran:
        say("Its first run has not finished yet: nothing starts by itself until it has. Try again in a minute.")
    say(f'The guard runs every 10 minutes (Task Scheduler, "{TASK}"). Stop it: schtasks /Delete /TN "{TASK}"')


def guarded(work):
    """What the timer runs: the guard, and when it last came to its end. Windows' own record of that is in the computer's language."""
    said = work()
    try:
        GUARDED.parent.mkdir(parents=True, exist_ok=True)
        GUARDED.write_text(str(time.time()), encoding="utf-8")
    except OSError:
        pass
    return said


def guard_fault_windows(now=None, run=subprocess.run):
    # The task itself first: one deleted or turned off a minute after it ran would else count for half an hour more. As XML, whose
    # words are the same in every language.
    try:
        task = run(["schtasks", "/Query", "/TN", TASK, "/XML"], capture_output=True, timeout=20, **host.QUIET)
    except (OSError, subprocess.SubprocessError):
        return "Windows did not say whether its task is there"
    if task.returncode:
        return "Windows has no task for it"
    said = task.stdout.replace(b"\0", b"").lower()
    if b"<enabled>false" in said:
        return "its task is turned off in Task Scheduler"
    if b"<disallowstartifonbatteries>true" in said or b"<stopifgoingonbatteries>true" in said:
        return "its task stops when the computer is on battery: put it in again (./ty schedule guard --install)"
    try:
        last = float(GUARDED.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return "it has never run"
    return None if 0 <= (now or time.time()) - last <= 35 * 60 else "it has not run for over half an hour"


def guard_fault(run=subprocess.run, uptime=time.monotonic):
    """Why the ten-minute guard cannot be counted on here, or None: its timer is on, and it has run lately and without a fault."""
    if sys.platform == "win32":
        return guard_fault_windows()
    try:
        said = run(["systemctl", "--user", "show", "ty-night-end.timer", "ty-night-end.service", "-p", "Id", "-p", "ActiveState", "-p", "Result",
                    "-p", "ExecMainExitTimestampMonotonic"], capture_output=True, text=True, timeout=10).stdout
    except (OSError, subprocess.SubprocessError):
        return "this computer has no systemd to run it"
    found = {}
    for block in said.split("\n\n"):
        its = dict(line.split("=", 1) for line in block.splitlines() if "=" in line)
        found[its.get("Id")] = its
    timer, ran = found.get("ty-night-end.timer", {}), found.get("ty-night-end.service", {})
    if timer.get("ActiveState") != "active":
        return "its timer is not running"
    if ran.get("Result", "success") != "success":
        return f"it failed the last time it ran: {ran['Result']}"
    last = int(ran.get("ExecMainExitTimestampMonotonic") or 0) / 1e6      # 0 until its first run after a start
    if uptime() - last > 35 * 60 and ran.get("ActiveState") != "activating":
        return "it has not run for over half an hour"
    return None


@transaction
def mark_id(step_id, **fields):
    plan = load()
    for step in plan["steps"]:
        if step.get("id", step["label"]) == step_id:
            step.update(fields)
    save(plan)


@transaction
def add_session(blocks, pid):
    """The blocks of one imaging session (shoot.py --blocks), one step each,
    owned by that process: it marks them itself (mark_block) and the runner
    never starts them, only waits while the process lives. Replaces any of
    that process's steps left from before. Returns the steps' ids in order.
    5 November 2026: the night's cold session showed on the console as one
    bar, or not at all."""
    plan = load()
    plan["steps"] = [s for s in plan["steps"] if s.get("session") != pid]
    taken = {s.get("id", s["label"]) for s in plan["steps"]}
    ids = []
    for label, minutes in blocks:
        step_id = label if label not in taken else f"{label} ({len(taken) + 1})"
        taken.add(step_id)
        plan["steps"].append({"id": step_id, "label": label, "minutes": float(minutes), "command": None,
                              "not_before": None, "until": None, "pid": pid, "session": pid,
                              "status": "queued", "started": None, "finished": None})
        ids.append(step_id)
    plan.setdefault("made", time.time())
    save(plan)
    return ids


def mark_block(step_id, status, kept_minutes=None):
    """A session's block as it starts ("running") or ends ("done", "skipped",
    "failed"), with the time. A block that ends says on the page how many
    minutes of frames it kept against its planned minutes: 5 November 2026,
    M81 and M82's L block was marked done with 3 of its 30 minutes kept."""
    now = time.time()
    fields = {"started": now} if status == "running" else {"finished": now}
    if kept_minutes is not None:
        plan = load()
        step = next((s for s in plan["steps"] if s.get("id", s["label"]) == step_id), None)
        if step is not None:
            fields["kept_minutes"] = round(float(kept_minutes), 1)
            fields["label"] = f"{step_id}: kept {kept_minutes:.0f}"
    mark_id(step_id, status=status, **fields)


@transaction
def end_session(pid):
    """A session's process has gone: its blocks still queued are skipped and
    one still running is done (its frames are kept), with the time."""
    plan, now = load(), time.time()
    for step in plan["steps"]:
        if step.get("session") == pid and step["status"] in ("queued", "running"):
            step.update(status="done" if step["status"] == "running" else "skipped", finished=now,
                        started=step.get("started") or now)
    save(plan)


def last_field():
    """The field imaged most recently: the folder of the newest session."""
    sessions = [d for d in (config.DATA / "frames").glob("*/2*") if d.is_dir()]
    return max(sessions, key=lambda d: d.stat().st_mtime).parent.name if sessions else None


def step_target(command):
    """The object a step points the telescope at, by name, from its command:
    shoot.py NAME, patrol.py PROGRAMME (its programme's target) or a goto
    NAME. None when it names none ({last}, a park, a survey)."""
    words = list(command or [])
    for i, word in enumerate(words):
        script = Path(word).name
        after = words[i + 1] if i + 1 < len(words) else None
        if script in ("shoot.py", "patrol.py") and after and not after.startswith(("-", "{")):
            if script == "patrol.py":
                import patrol
                return patrol.programme(after).get("target")
            return after
        if word == "goto" and after and not after.startswith("-"):
            return after
        if script in ("ninanight", "ninanight.py") and after == "run" and words[i + 2:] and not words[i + 2].startswith("-"):
            return words[i + 2]
    return None


def path(step, settings, find=None, where=None):
    """Where a step's target is at its start, middle and end, against what is
    in the way: the floor, the blocked list and the spot's measured skyline.
    `step` is one of view()'s steps. Returns None for a step with no target,
    else {"target", "points": [{"at", "alt", "az", "limit"}], "behind": the
    points under their limit, "skyline": whether one is measured here}.
    1 November 2026: TOI-2046 b was planned from a spot with no skyline, and
    the corner of the house took the whole transit."""
    name = step_target(step.get("command"))
    if not name or step.get("start") is None or step.get("end") is None:
        return None
    import horizon
    find = find or (lambda n: __import__("mount").find_target(n))
    try:
        target = find(name)
    except interface.Refusal:
        return None
    where = where or altaz(settings["site"])
    view_ = settings.get("horizon", {})
    floor = float(view_.get("min_altitude", 0))
    points = []
    for at in (step["start"], (step["start"] + step["end"]) / 2, step["end"]):
        alt, az = where(target["ra"], target["dec"], at)
        limit = max(floor, horizon.in_the_way(view_, az))
        points.append({"at": at, "alt": round(alt, 1), "az": round(az, 1), "limit": round(limit, 1)})
    return {"target": name, "points": points, "behind": [p for p in points if p["alt"] < p["limit"]],
            "skyline": bool(view_.get("skyline"))}


def altaz(site):
    """(altitude, azimuth) in degrees of a fixed RA and Dec at a unix time."""
    def at(ra, dec, unix):
        import mount
        from astropy import units as u
        from astropy.coordinates import AltAz, SkyCoord
        from astropy.time import Time
        when = Time(unix, format="unix")
        seen = SkyCoord(ra=ra * u.deg, dec=dec * u.deg).transform_to(
            AltAz(obstime=when, location=mount.location(site)))
        return float(seen.alt.deg), float(seen.az.deg)
    return at


def path_words(checked):
    """One line on a step's path, or None when nothing is in its way and the
    spot's skyline is measured."""
    if not checked:
        return None
    when = lambda t: datetime.fromtimestamp(t).strftime("%H:%M")
    if checked["behind"]:
        p = checked["behind"][0]
        return (f"{checked['target']} is behind something at {when(p['at'])}: bearing {p['az']:.0f}°, "
                f"{p['alt']:.0f}° up, where the view starts at {p['limit']:.0f}°"
                + ("" if checked["skyline"] else " (no skyline measured at this spot)"))
    if not checked["skyline"]:
        low = min(checked["points"], key=lambda p: p["alt"] - p["limit"])
        return (f"no skyline measured at this spot: {checked['target']} is checked against the blocked "
                f"list only (lowest {low['alt']:.0f}° up at bearing {low['az']:.0f}°)")
    return None


def settings():
    if config.FILE.exists() and not config.DEMO:
        return config.load()
    cfg = config.example()
    if config.DEMO:         # the example has no skyline, but a pretend one may have been surveyed
        from tylib import skyline
        cfg["horizon"] = dict(cfg["horizon"], skyline=skyline.measured(config.skyline_file()).get("skyline", []))
    return cfg


FILL_GAP_S = 600       # a wait between steps shorter than this is not worth filling
FILL_OPEN_S = 4 * 3600  # how far ahead to look when nothing queued keeps to the clock


def gap(plan=None, now=None):
    """The first stretch of the schedule from now with nothing to do: (start,
    end, the 1-based place a step would go to fill it), end None when nothing
    queued after it keeps to the clock. None when the plan has no such gap."""
    now = time.time() if now is None else now
    steps = view(plan, now)["steps"]
    free = now
    for place, s in enumerate(steps, 1):
        if s["status"] in ("done", "failed", "skipped"):
            continue
        if s["status"] == "queued" and s["start"] - free >= FILL_GAP_S:
            return free, s["start"], place
        free = max(free, s["end"])
    return free, None, len(steps) + 1


def offers(costs=None):
    """What fill() may offer, as our programmes come best tonight, never a
    star another project asked for: [{"id", "name", "windows", "block"}].
    `block(room)` is (the whole block's minutes, GoTo and lost frames in it,
    the command) for what fits in `room` minutes, or None."""
    from planning import blockcost, programmeplan
    out = []
    for p in programmeplan.discovery_tonight():
        window = p.get("in_clear") or p.get("window")
        if p.get("request") or not p.get("command") or not p.get("minutes") or not window:
            continue

        def block(room, p=p):
            each = blockcost.block(p["minutes"], "--guide" in p["command"], costs=costs)["minutes"]
            fields = min(p.get("panels") or 1, int(room // each))     # a mosaic by the panels that fit
            return (each * fields, p["command"].split()) if fields else None
        out.append({"id": p["programme"], "name": p["field"], "windows": [tuple(
            datetime.fromisoformat(t) if isinstance(t, str) else t for t in window)], "block": block})
    return out


def fill(plan=None, now=None, programmes=None, check=None):
    """What to put in the time a lost step leaves: the first of tonight's
    offers (offers()) that is up at the start of the gap, fits it with its
    GoTo and lost frames counted, is not done, running or queued already, and
    whose path is clear of everything known to be in the way. Returns
    {"label", "minutes", "command", "at", "words": the one command that takes
    it} or None: an offer in words, adding nothing. `programmes` and `check`
    stand in for offers() and path(). 1 November 2026: when TOI-2046 b went
    behind the house, the telescope waited for a person to choose what next."""
    plan = load() if plan is None else plan
    now = time.time() if now is None else now
    found = gap(plan, now)
    if not found:
        return None
    start, end, place = found
    room = (end - start) / 60 if end else FILL_OPEN_S / 60
    cfg = settings() if check is None else None
    if programmes is None:
        from planning import blockcost
        programmes = offers(blockcost.kept_costs())
    had = [" ".join([s.get("label") or "", *(s.get("command") or [])]) for s in plan["steps"]
           if s.get("status") in ("done", "running", "queued")]
    for p in programmes:
        if any(re.search(rf"(?<![\w.-]){re.escape(p['id'])}(?![\w.-])", words) for words in had):
            continue
        window = next((w for w in p["windows"] if w[0].timestamp() <= start < w[1].timestamp()), None)
        if not window:
            continue
        block = p["block"](min(room, (window[1].timestamp() - start) / 60))
        if not block:
            continue
        minutes, command = block
        step = {"command": command, "start": start, "end": start + 60 * minutes}
        checked = (check or (lambda s: path(s, cfg)))(step)
        if checked and checked["behind"]:
            continue
        label = f"{p['id']}: {p['name']}, filling a lost step"
        words = f"./ty schedule add \"{label}\" {minutes:.0f} --at {place} -- {shlex.join(command)}"
        return {"label": label, "minutes": round(minutes), "command": command, "at": place, "start": start, "words": words}
    return None


def fill_words(offer):
    """The offer said to a person, or that nothing fits."""
    if not offer:
        return "Nothing from tonight's programmes fits the time left."
    return (f"To fill the time from {datetime.fromtimestamp(offer['start']):%H:%M}: {offer['label']} "
            f"({offer['minutes']:g} min): {offer['words']}")


def fetch(words):
    subprocess.run([sys.executable, str(config.SRC / "alert.py"), "call", words])


def show(say=print, check=None):
    """The schedule, with a line under each step still to come whose target
    is in the way of something, or unchecked for want of a skyline."""
    cfg = None
    seen = view()
    steps = seen["steps"]
    if any(s.get("status") == "queued" for s in steps):
        try:
            low = disk.words()
        except OSError:
            low = None
        if low:
            say(f"! {low}; ./ty storage --tidy moves finished Moon videos to the storage disk")
    import outcome
    night = tonight = outcome.evening_of()
    for i in seen["shown"]:
        s = steps[i]
        of = outcome.evening_of(datetime.fromtimestamp(s["start"])) if s["start"] else night
        if of != night:
            say("tonight:" if of == tonight else f"the night of {of:%-d %B}:")
            night = of
        when = lambda t: datetime.fromtimestamp(t).strftime("%H:%M") if t else "--:--"
        done = "" if s["progress"] is None else f" {round(100 * s['progress'])}%"
        # The number is its place in the plan, which skip, move and --at take.
        status, label = s["status"], s["label"]
        if status == "done" and (s.get("stop_asked") or str(s.get("why") or "").startswith("stopped")):     # ended early, its frames kept: not all of it
            status, done, label = "stopped", "", f"{label} ({s['accepted']} frames kept)" if s.get("accepted") else label
        say(f"{i + 1:3}  {when(s['start'])}-{when(s['end'])}  {status:8}{done:>5}  {label}")
        if s.get("status") in ("queued", "running") and s.get("command"):
            try:
                if check is None:
                    cfg = cfg or settings()
                words = path_words((check or (lambda step: path(step, cfg)))(s))
            except (Exception, interface.Refusal) as problem:    # the check is a help: the schedule shows all the same
                words = f"path not checked: {problem.__class__.__name__}: {problem}"
            if words:
                say(f"             ! {words}")
    if seen["left_out"]:
        say(f"left out, never started: {', '.join(steps[i]['label'] for i in seen['left_out'])}")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="action")
    a = sub.add_parser("add")
    a.add_argument("label")
    a.add_argument("minutes", type=float)
    a.add_argument("--not-before", metavar="HH:MM", help="tonight's clock time (in darkness, one gone since sunset goes at once), or YYYY-MM-DD HH:MM")
    a.add_argument("--until", metavar="HH:MM", help="end the step then, whatever it is doing; as --not-before")
    a.add_argument("--protect", choices=["hard", "person"],
                   help="with [plan] windows on: hard (an occultation, a transit, an urgent transient) starts its "
                        "frames at --not-before whatever ran before, its setup reserved before it")
    a.add_argument("--deadline", metavar="HH:MM", help="with [plan] windows on: finish by then; it may go earlier")
    a.add_argument("--uncertainty", type=float, metavar="MIN",
                   help="minutes before --not-before the event may come (a transit's timing error)")
    a.add_argument("--filters", metavar="F:N,...",
                   help="a colour set as blocks, one step per filter (L:10,R:5,G:5,B:5): the imaging command with "
                        "--filter and --frames added to each; not for a hard window, which keeps one filter")
    a.add_argument("command", nargs=argparse.REMAINDER)
    w = sub.add_parser("wait")
    w.add_argument("label")
    w.add_argument("minutes", type=float)
    w.add_argument("pid", type=int)
    a.add_argument("--at", type=int, metavar="N", help="put it at this place in the schedule (1 is the first)")
    sk = sub.add_parser("skip", help="leave out a queued step, while the schedule runs")
    sk.add_argument("step", help="its number as shown, or its label")
    rp = sub.add_parser("replan", help="replace the whole queued plan in one move (a JSON file)")
    rp.add_argument("file")
    rp.add_argument("--why", default="")
    mv = sub.add_parser("move", help="move a queued step to another place")
    mv.add_argument("step")
    mv.add_argument("position", type=int)
    sub.add_parser("next", help="end the step running now gracefully and go on to the next")
    ex = sub.add_parser("extend", help="give the running step more minutes (negative: fewer)")
    ex.add_argument("minutes", type=float)
    ex.add_argument("why", nargs="?", default="")
    sh = sub.add_parser("shorten", help="take minutes off the running step")
    sh.add_argument("minutes", type=float)
    sh.add_argument("why", nargs="?", default="")
    go_ = sub.add_parser("goal", help="the running step stops once this many frames are accepted")
    go_.add_argument("accepted", type=int)
    go_.add_argument("why", nargs="?", default="")
    de = sub.add_parser("defer", help="stop the running step after its frame and queue it again")
    de.add_argument("--at", type=int, help="its place in the queue (1 is first); default after the next")
    de.add_argument("why", nargs="?", default="")
    bs = sub.add_parser("backstop", help=argparse.SUPPRESS)
    bs.add_argument("--kill-after", type=float)
    bs.add_argument("step_id")
    bs.add_argument("seconds")
    bs.add_argument("cmd", nargs=argparse.REMAINDER)
    sub.add_parser("fill", help="the discovery programme that best fills the first gap, as one command")
    sub.add_parser("run")
    sub.add_parser("clear")
    sub.add_parser("end")
    ci = sub.add_parser("coming-in", help="when the person will bring the scope in tonight (HH:MM), or all-night; "
                                          "a time means no dawn flats and the camera warmed as soon as it parks")
    ci.add_argument("when", nargs="?", help="HH:MM local, or all-night; left out, what was said tonight")
    ci.add_argument("why", nargs="?", default="")
    sub.add_parser("come-in-check", help=argparse.SUPPRESS).add_argument("--since", type=float, default=0)
    sub.add_parser("tidy", help="stop what was left watching for the night (the guider, sky, rain and run "
                                "watches, the mount probe); the services stay")
    g = sub.add_parser("guard")
    g.add_argument("--install", action="store_true", help="run it every 10 minutes as a systemd user timer")
    args = ap.parse_args(argv)
    if args.action == "add":
        # Everything after "--" is the command; an option given after the
        # minutes lands in front of it, since the command takes the rest.
        rest = list(args.command)
        before, command = (rest[:rest.index("--")], rest[rest.index("--") + 1:]) if "--" in rest else ([], rest)
        if "--not-before" in before:
            args.not_before = before[before.index("--not-before") + 1]
        if "--until" in before:
            args.until = before[before.index("--until") + 1]
        if "--at" in before:
            args.at = int(before[before.index("--at") + 1])
        for flag in ("--protect", "--deadline", "--uncertainty"):
            if flag in before:
                setattr(args, flag[2:], before[before.index(flag) + 1])
        if args.protect not in (None, "hard", "person"):
            ap.error("--protect is hard or person")
        if not command:
            ap.error("add needs the command after --")
        if args.protect == "hard" and not args.not_before:
            ap.error("--protect hard needs --not-before, the time its frames must start")
        if "--filters" in before:
            args.filters = before[before.index("--filters") + 1]
        if args.filters:
            added_ids = add_blocks(args.label, args.minutes, command, args.filters, protect=args.protect,
                                   not_before_=args.not_before, until=args.until, deadline=args.deadline)
            print(f"added {len(added_ids)} blocks: {', '.join(added_ids)}")
            show()
            return
        added = add(args.label, args.minutes, command, args.not_before, until=args.until, protect=args.protect,
                    deadline=args.deadline,
                    uncertainty=float(args.uncertainty) if args.uncertainty is not None else None)
        if args.at:
            move(len(load()["steps"]), args.at)
        step = next((s for s in view()["steps"] if s.get("id") == added), None)
        try:
            words = path_words(path(step, settings())) if step else None
        except (Exception, interface.Refusal) as problem:     # the check is a help: the step is added all the same
            words = f"path not checked: {problem.__class__.__name__}: {problem}"
        if words:
            print(f"! {words}")
    elif args.action == "skip":
        # Said and done: no search for something to fill the time, nor every step's path worked out again (26 December
        # 2026: 21 s a skip, seven of them while Tabby's Star was failing unseen). ./ty schedule fill offers one.
        print(f"left out: {skip(args.step)}  (./ty schedule fill offers something for the time)")
        show(check=lambda step: None)
        return
    elif args.action == "replan":
        print("\n".join(replan(args.file, args.why)))
    elif args.action == "move":
        print(f"moved: {move(args.step, args.position)}")
    elif args.action == "fill":
        print(fill_words(fill()))
    elif args.action == "next":
        print(next_step()["note"])
    elif args.action == "extend":
        print(extend(args.minutes, args.why))
    elif args.action == "shorten":
        print(extend(-args.minutes, args.why))
    elif args.action == "goal":
        print(set_goal(args.accepted, args.why))
    elif args.action == "defer":
        print(defer(args.at, args.why))
    elif args.action == "backstop":
        sys.exit(backstop(args.step_id, args.seconds, args.cmd[1:] if args.cmd[:1] == ["--"] else args.cmd,
                          kill_after=args.kill_after))
    elif args.action == "wait":
        add(args.label, args.minutes, None, pid=args.pid)
    elif args.action == "run":
        stop_with_step()
        if not host.stay_awake("a night's schedule is running"):
            print("This computer could not be kept from going to sleep by itself: turn that off in its power settings for the night.")
        sys.exit(0 if run(reload=restart) else 1)
    elif args.action == "clear":
        with records.locked(FILE):          # as every change to the plan is (transaction)
            save({"steps": [], "made": time.time()})
    elif args.action == "end":
        sys.exit(0 if end(asked=True) else 1)     # the person's word: park and warm, no flats
    elif args.action == "come-in-check":
        sys.exit(0 if come_in_check(args.since) else 1)
    elif args.action == "coming-in":
        if args.when:
            coming_in(args.when, args.why)
        said = coming_in_tonight()
        print("Nothing said tonight: dawn flats after the night." if not said else
              "Out all night: dawn flats after the night." if said["when"] == "all-night" else
              f"Coming in at {said['when']}: no dawn flats; the camera warms as soon as it parks.")
    elif args.action == "tidy":
        if not tidy():
            print("Nothing was left watching.")
    elif args.action == "guard":
        if args.install:
            install()
        else:
            print(guarded(lambda: guard(say=lambda *_: None)))
        return
    show()


if __name__ == "__main__":
    main()
