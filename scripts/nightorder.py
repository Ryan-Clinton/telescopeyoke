#!/usr/bin/env python3
"""A night asked for by its targets, and whether a chat elsewhere may start one tonight.

    ./ty nightorder arm [--until HH:MM]    a permitted chat may start and change tonight's plan, until then (07:00)
    ./ty nightorder arm --indoors          its camera, focuser and filter wheel only: darks, a test picture. The mount stays still
    ./ty nightorder arm --standing         whenever the telescope is recorded outside, night after night and through a restart, until disarmed
    ./ty nightorder disarm                 no longer, from now; a night already running goes on
    ./ty nightorder status                 armed or not, and the night it is running
    ./ty nightorder prepare FILE           the plan for {"targets": [{"target", "minutes", "filter", "kind"}]}, and what is refused
    ./ty nightorder start PLAN             run it: the setup, each target in turn, parked at the end
    ./ty nightorder change PLAN            swap what is still queued for that plan
    ./ty nightorder pause                  finish the frame, stop tracking and hold, till morning at the latest (then it is ended)
    ./ty nightorder resume                 go on, with what was still owed
    ./ty nightorder stop                   end the night: park, then warm the camera
    ./ty nightorder park                   the emergency park, at once
    ./ty nightorder hold                   watch over a telescope a chat has left tracking (started by itself with every move a chat asks for)

What a chat gives is targets, minutes, filters and which of KINDS. Nothing it gives is ever a command: this makes those, so a chat can ask
for nothing the schedule's own steps would not do. How a night is run is behind prepare(), start(), change(), pause(), resume(),
stop() and state(): schedule.py today, and Ekos's Scheduler for the imaging later, with nothing to change in a chat.

Arming (docs/development/night-from-a-chat.md) is a record of its own, apart from where the kit is. It ends at its hour,
when the night ends, when the kit is no longer recorded out, when this computer restarts, and when it is turned off. A standing
one is the owner's word for every night: it holds whenever the kit is recorded out, and ends only when it is turned off. Only
this command and the application make it; no tool a chat reaches does. Stopping and parking need none.
"""
import argparse
import contextlib
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path
from datetime import datetime, timedelta

import config
import host
import interface
import records

FOLDER = config.DATA / "cache" / "nightorder"
ARMED, RUNNING = FOLDER / "armed.json", FOLDER / "running.json"
ARMED_H = 16            # the longest one night's arming lasts; a standing one has no end
HOLD_S, LOOK_S, JOBS_S = 2 * 3600, 120, 20      # a telescope left tracking by a chat: how long it may be, how often it is looked at, and the jobs
AHEAD_S = 600           # it is sent home this long before a limit: four looks, any of which may fail, and the way home
TOLD_AGAIN_S = 900      # one that cannot be stopped is told again after this, then after twice as long each time, up to four hours
FAULTY_S = 600          # no look possible for this long, for a fault of our own: it is stopped, and somebody told
PARKING_S = 900         # a night's end parks it within this of being recorded: until then that is its to do
OTHERS_S = 600          # under the least altitude this long while a night, a job or a command has it: stopped all the same. Some look low on purpose
PAST_S = LOOK_S         # past the hour angle's limit, whoever has it: stopped at the second look
RECOVER_S, RECOVERIES, LOST_S = 1800, 3, 300        # a night whose runner is gone: between tries to go on with it, how many, and how long it is seen gone first
TRIAL_S = 3600          # a trial indoors, somebody beside it: the longest one arming lasts
TRIAL = ("go_to", "point_at", "nudge_axis", "go_home")       # and all that may move it then
SETTLE_S, LEFT_S = 120, 12 * 3600      # a move asked for is under way by then; one left longer ago than this is no longer the chat's
UNSEEN_S = 3600         # no answer for this long while something else has it: told
TURNING_S, UNSEEN = 900, 3      # no slew takes this long; looks in a row with no answer before it is stopped
TARGETS, MINUTES = 100, (1, 1440)      # what one message may hold, and a day: how much fits a night is the sky's and the schedule's to say
PICTURE = {"gain": (0, 10000), "exposure": (0.001, 600), "good_frames": (1, 5000)}      # what a picture may also be given
DARKS = {"gain": PICTURE["gain"], "exposure": PICTURE["exposure"], "frames": (1, 200)}      # and the camera's darks
TRACK_H = 12            # the longest a chat may ask for with a GoTo, in place of HOLD_S. The limits send it home sooner whatever is asked
UP_S, APPEAR_S = 15, 4  # how long a start waits to see the schedule running, and a park or an end to have its task's number
KINDS = ("image", "patrol", "star_watch", "darks")      # a picture; a programme's field searched; one star followed; the camera's darks
SETUP_MIN, END_MIN = 90, 5
OPEN = ("queued", "running")


def refuse(words, code="INVALID_REQUEST"):
    raise interface.Refusal(code, words)


# Arming

def arm(until=None, now=None, indoors=False, trial=False, standing=False):
    """By somebody at the telescope's computer. With no time given: to 07:00, or as long as one arming lasts where
    that is sooner (armed by day). `trial`: indoors, that person beside the mount, for single moves and an hour at most."""
    import jobs
    import kitwatch
    now = now or time.time()
    if trial and kitwatch.status().get("state") != "in":
        refuse("A trial is for a telescope recorded indoors, with you beside it. Outside, arm it for the night.")
    if standing and (until or indoors or trial):
        refuse("A standing arming has no hour, and is for the telescope outside: --standing alone.")
    if not indoors:
        need_guard()
    if standing:
        records.write(ARMED, {"at": now, "standing": True})
        return state(now)
    if trial:
        records.write(ARMED, {"at": now, "until": now + TRIAL_S, "boot": jobs.boot_id(), "trial": True})
        return state(now)
    if not indoors and kitwatch.status().get("state") != "out":
        refuse("The telescope is not recorded outside: ./ty kitwatch --out first, or arm --indoors for its camera alone.")
    asked, until = until, until or "07:00"
    try:
        hour, minute = map(int, until.split(":"))
        end = datetime.fromtimestamp(now).replace(hour=hour, minute=minute, second=0, microsecond=0)
    except ValueError:
        refuse(f"{until!r} is not a time: HH:MM")
    end = (end + timedelta(days=end.timestamp() <= now)).timestamp()
    if not asked:
        end = min(end, now + ARMED_H * 3600)
    if end - now > ARMED_H * 3600:
        refuse(f"{until} has passed: a later time, for a night that starts now.")
    records.write(ARMED, {"at": now, "until": end, "boot": jobs.boot_id(), "indoors": bool(indoors)})
    return state(now)


def need_guard():
    """What starts hold() again if it is lost: without it a telescope left tracking has one process between it and the tripod."""
    import schedule
    why = None if config.DEMO else schedule.guard_fault()
    if why:
        refuse(f"Not armed to move: the ten-minute guard, which sees a telescope home if all else is lost, is not working ({why}). At the "
               "telescope's computer: ./ty schedule guard --install.", "NOT_ARMED")


def disarm():
    ARMED.unlink(missing_ok=True)
    return state()


def standing():
    try:
        return bool((records.read(ARMED, empty=None) or {}).get("standing"))
    except ValueError:
        return False


def put_away():
    """The kit put away or covered: a night's arming is over, and a chat recording it outside again does not bring it back. A standing one is
    for every night it is out, and waits for the next."""
    if not standing():
        ARMED.unlink(missing_ok=True)


def open_demo():
    """The pretend telescope a directory's reviewer signs in to: nobody is at its computer to permit a chat or arm it. Never a real one."""
    return config.DEMO and os.environ.get("TY_DEMO_OPEN") == "1"


def unarmed(now=None, moving=True, single=False):
    """Why no chat may start or change a night now, or None: it may. With moving False: why it may not use the camera. `single`: one of
    the moves a trial indoors allows."""
    import jobs
    import kitwatch
    import schedule
    now = now or time.time()
    if open_demo():
        return None
    try:
        kept = records.read(ARMED, empty=None) or {}
    except ValueError:
        kept = {}
    if kept.get("standing"):
        return None if kitwatch.status().get("state") == "out" else "the telescope is not recorded outside"
    if not kept.get("until"):
        return "the telescope's computer has not been armed for tonight"
    if now >= kept["until"] or now < kept["at"]:
        return "tonight's arming has run out"
    if not kept.get("boot") or kept["boot"] != jobs.boot_id():
        return "the telescope's computer has restarted since it was armed"
    if moving and kept.get("indoors"):
        return "it is armed for the camera indoors, not to move"
    if kept.get("trial"):
        if kitwatch.status().get("state") != "in":
            return "it was armed for a trial indoors, and is not recorded indoors now"
        if moving and not single:
            return "it is armed for a trial indoors, which allows single moves only: " + ", ".join(TRIAL)
    elif not kept.get("indoors") and kitwatch.status().get("state") != "out":
        return "the telescope is not recorded outside"
    if schedule.night_ended_since(kept["at"]):
        return "the night it was armed for has ended"
    return None


def need_arming():
    why = unarmed()
    if why:
        refuse(f"Not started: {why}. Someone at the telescope's computer arms it: ./ty nightorder arm.", "NOT_ARMED")


# Plans

def filters_here():
    import filters
    import sxwheel
    return [n for n in sxwheel.names() if n] if filters.wheel_in_train() else []


def prepare(want, now=None):
    """The plan in full, what was refused and why, and its number. Changes nothing but the plan kept."""
    import mount
    now = now or time.time()
    asked = want.get("targets") if isinstance(want, dict) else None
    if not isinstance(asked, list) or not asked:
        refuse('Give the targets in order: {"targets": [{"target": "M33", "minutes": 90}]}')
    if len(asked) > TARGETS:
        refuse(f"At most {TARGETS} targets in one plan.")
    if through_nina():
        import ninanight
        ninanight.chosen_pattern()
    have, good, refused = filters_here(), [], []
    for one in asked:
        one = one if isinstance(one, dict) else {}
        name, minutes, filt, kind = one.get("target"), one.get("minutes"), one.get("filter"), one.get("kind") or "image"
        try:
            if not isinstance(name, str) or not re.fullmatch(r"[\w][\w .+'-]{0,39}", name):
                refuse("not a target's name")
            if kind not in KINDS:
                refuse(f"kind is one of {', '.join(KINDS)}")
            if kind == "patrol" and not (config.ROOT / "programmes" / f"{name}.toml").exists():
                refuse("the programmes are " + ", ".join(sorted(p.stem for p in (config.ROOT / "programmes").glob("*.toml"))))
            target = mount.find_target(name)["id"] if kind == "image" else watched_star(name) if kind == "star_watch" else name
            if isinstance(minutes, bool) or not isinstance(minutes, (int, float)) or not MINUTES[0] <= minutes <= MINUTES[1]:
                refuse(f"minutes is a number from {MINUTES[0]} to {MINUTES[1]}")
            if through_nina():
                extra = [k for k in ("filter", "through_cloud", *PICTURE, *DARKS) if one.get(k)]
                if kind != "image" or extra:
                    refuse("N.I.N.A. runs this telescope: a target and its minutes are given here, and " + (", ".join(extra) or f"a {kind}") +
                           " is in the person's own saved sequence, or not done through it")
            if filt is not None and kind != "image":
                refuse("only a picture has a filter of its own here")
            if filt is not None and filt not in have:
                refuse(f"the filters here are {', '.join(have)}" if have else "this telescope has no filter wheel")
            takes = {"image": PICTURE, "darks": DARKS}.get(kind, {})
            more = {k: one[k] for k in {**PICTURE, **DARKS} if one.get(k) is not None}
            if set(more) - set(takes):
                refuse(f"{' and '.join(k for k in more if k not in takes)}: not for {kind}" + (f", which takes {', '.join(takes)}" if takes else ""))
            for key, value in more.items():
                low, high = takes[key]
                if isinstance(value, bool) or not isinstance(value, (int, float)) or not low <= value <= high or (
                        key != "exposure" and value != int(value)):
                    refuse(f"{key} is a {'number' if key == 'exposure' else 'whole number'} from {low:g} to {high:g}")
            if one.get("through_cloud"):
                if one["through_cloud"] is not True or kind != "image":
                    refuse("through_cloud is true or left out, and only for a picture")
                more["through_cloud"] = True
        except interface.Refusal as why:
            refused.append({"target": str(name)[:40], "why": why.message})
            continue
        if kind == "darks" and more:            # the plan's times hold only if they fit
            minutes = max(minutes, math.ceil(more.get("frames", 20) * (more.get("exposure", 2) + 1) / 60))
        good.append({"target": target, "minutes": round(float(minutes), 1), **({"filter": filt} if filt else {}), **more,
                     **({"kind": kind} if kind != "image" else {})})
    if not good:
        return {"plan": None, "targets": [], "refused": refused, "warnings": []}
    plan = {"targets": good, "made": now}
    number = hashlib.sha256(json.dumps(plan, sort_keys=True).encode()).hexdigest()[:10]
    records.write(FOLDER / "plans" / f"{number}.json", plan)
    return {"plan": number, "targets": good, "refused": refused, "warnings": in_the_way(good, now) + [w for w in [host.may_restart()] if w]}


def watched_star(name):
    """The star watch's own word for a star, from any name it has there; refused for one it does not follow."""
    from tylib.watchedstars import STARS, named
    return named(name) or refuse(f"the stars followed here are {', '.join(s['name'] for s in STARS.values())}; another star is a picture of "
                                 "its field, measured afterwards")


def in_the_way(targets, now):
    """What stands before each target at about the time it would be imaged, a setup before the first."""
    import schedule
    said, at = [], now + (0 if ready() else 30 * 60)
    for one in targets:
        end = at + one["minutes"] * 60
        words = schedule.path_words(schedule.path({"command": command(one), "start": at, "end": end}, schedule.settings()))
        said += [words] if words else []
        at = end
    return said


def through_nina():
    import ninanight
    return ninanight.own()


def ready():
    if through_nina():
        return True             # cooling, focusing and centring are in the person's own sequence, and its mount's home is its own
    import readiness
    return readiness.stage()["ready"]


def command(one):
    """The run for one step of a plan."""
    import readiness
    if through_nina():
        return ["./ty", "ninanight", "run", one["target"], "--hours", f"{one['minutes'] / 60:.3g}"]
    if one.get("kind") == "darks":
        return ["./ty", "calibrate", "dark", *(w for k in DARKS if one.get(k) is not None for w in (f"--{k}", f"{one[k]:g}"))]
    if one.get("kind"):
        return ["./ty", {"patrol": "patrol", "star_watch": "starwatch"}[one["kind"]], one["target"], "--minutes", f"{one['minutes']:g}"]
    words = ["./ty", "shoot", one["target"], "--minutes", f"{one['minutes']:g}"]
    if one.get("filter"):
        words += ["--filter", one["filter"]]
    if one.get("gain") is not None:
        words += ["--gain", f"{one['gain']:g}"]
    if one.get("good_frames"):
        words += ["--accepted", f"{one['good_frames']:g}"]
    elif one.get("through_cloud"):      # a count of good frames waits for a gap as it is
        words.append("--through-cloud")
    guided = not config.DEMO and readiness.check_guider()["state"] == "ok"
    if guided or one.get("exposure"):
        words += [*(["--guide"] if guided else []), "--exposure", f"{one['exposure']:g}" if one.get("exposure") else "ladder"]
    return words


def steps(plan):
    named = [f"{t['target']} {t['filter']}" if t.get("filter") else t["target"] for t in plan["targets"]]
    return [{"label": label, "minutes": t["minutes"], "command": command(t)} for label, t in zip(named, plan["targets"])]


def kept_plan(number, now):
    if not isinstance(number, str) or not re.fullmatch(r"[0-9a-f]{10}", number):
        refuse("That is not a plan's number: prepare one first.")
    plan = records.read(FOLDER / "plans" / f"{number}.json", empty=None)
    if not plan:
        refuse("There is no such plan: prepare one first.")
    return plan


# Running one

def current(now=None):
    """The night this started and that is still going, or None."""
    import schedule
    kept = records.read(RUNNING, empty=None) or {}
    if not kept or schedule.night_ended_since(kept["started"]):
        return None
    try:
        going = bool(schedule.runner())
    except OSError:
        going = False
    # The runner takes a moment to come up; one that has ended, or is long gone (stopped for hands, a restart), is no night running.
    return kept if going or (now or time.time()) - began(kept) < 60 and not over(newest_job("schedule", since=began(kept))) else None


def began(kept):
    """When the night was last set going: started, or resumed."""
    return kept.get("resumed") or kept["started"]


def newest_job(*names, since=0):
    import jobs
    found = [j for j in jobs.look_all() if j["name"] in names and (j.get("started") or j.get("queued") or 0) >= since]
    return max(found, key=lambda j: j.get("started") or j.get("queued") or 0, default=None)


def over(job):
    return bool(job) and job["phase"] in ("done", "failed", "vanished", "cancelled", "blocked")


def never_began(kept, steps_):
    """Why a night that is not running never got as far as a step, in its runner's own words, or None: it did."""
    if not never_ran(kept, steps_):
        return None
    said = [line for line in lines_of(newest_job("schedule", since=began(kept))) if line.strip()]
    return next((line.partition("Not starting:")[2].strip() for line in reversed(said) if "Not starting:" in line),
                said[-1].strip()[-300:] if said else "the schedule did not come up, and left no words of why")


def lines_of(job):
    try:
        return Path(job["log"]).read_text(encoding="utf-8", errors="replace").splitlines()[-200:]
    except (OSError, KeyError, TypeError):
        return []


def seen_running(since):
    """Waits a little for the schedule just launched: why it did not start, or None (it runs, or is still coming up: state() says which)."""
    import schedule
    end = time.time() + UP_S
    while time.time() < end:
        job = newest_job("schedule", since=since)
        if over(job):
            return never_began(records.read(RUNNING), schedule.load()["steps"])
        if schedule.runner():
            return None
        time.sleep(0.5)
    return None


def need_running(since):
    why = seen_running(since)
    if why:
        tell(f"The night did not start: {why}.")
        refuse(f"The night did not start: {why}. Nothing is being observed. Put that right, then start or resume it again.", "NIGHT_NOT_STARTED")


def halted(now=None):
    """The night this started whose schedule has stopped for a person's hands with steps still to come, or None. resume() goes on
    with it, as an agent at the computer does with ./ty schedule run; start() puts another plan in its place."""
    import schedule
    kept = records.read(RUNNING, empty=None) or {}
    if not kept or current(now) or schedule.night_ended_since(kept["started"]):
        return None
    return kept if any(s["status"] in OPEN for s in schedule.load()["steps"]) else None


def in_a_service():
    """Whether systemd runs this as a service. INVOCATION_ID alone does not say: a desktop's terminal hands on its own."""
    try:
        return Path("/proc/self/cgroup").read_text().strip().endswith(".service")
    except OSError:
        return False


def away(name, *words, kind="finite", after=None):
    """A job of its own, outside whatever asked for it: the chat link's service may stop or restart, and its share of the
    processor and memory is last in line, neither of which is the night's."""
    job = [sys.executable, str(config.SRC / "jobs.py"), "bg", name, "--kind", kind, "--new", "asked for through nightorder.py",
           *(["--after", f"{after}:ended"] if after else []), "--",
           str(config.ROOT / "ty"), *words]
    if in_a_service() and shutil.which("systemd-run") and Path(os.environ.get("XDG_RUNTIME_DIR") or "/nowhere", "bus").exists():
        env = [f"--setenv={k}={os.environ[k]}" for k in ("TY_DATA", "TY_RIG", "TY_DEMO", "TY_DEMO_FAST", "TY_DEMO_OPEN", "PATH") if os.environ.get(k)]
        job = ["systemd-run", "--user", "--collect", "--quiet", "-p", "KillMode=process", f"--working-directory={config.ROOT}", *env, *job]
    try:
        done = subprocess.run(job, cwd=config.ROOT, capture_output=True, text=True, timeout=60)
    except subprocess.TimeoutExpired:
        refuse(f"{name} did not start within a minute: look at get_tasks.", "INTERNAL_ERROR")
    if done.returncode:
        refuse(f"{name} could not be started: {(done.stderr or done.stdout).strip()[-300:]}", "INTERNAL_ERROR")


# Jobs that have the mount or the camera and that schedule.driving() does not know by `ty NAME`.
MOVERS = ("polaralign.py", "patrol.py", "starwatch.py", "planet.py", "moon.py", "horizon.py", "landmark.py", "calibrate.py", "ekosmount.py")


def driver():
    """The job that has the mount or the camera now, and whether it is a chat's: (words, True or False), or (None, False)."""
    import chattools
    import jobs
    import policy
    import schedule
    going = {j["id"]: j for j in jobs.look_all() if j["phase"] in ("running", "waiting", "stalled")
             or (j["phase"] == "queued" and j["name"].startswith("chat-"))}

    def chats(j, seen=()):
        """A chat's own, or started by one of a chat's: a patrol's imaging run is a job of its own."""
        tool = j["name"].removeprefix("chat-").replace("-", "_")
        if j["name"].startswith("chat-") and tool in chattools.TOOLS:
            return chattools.TOOLS[tool][0] in ("camera", "move")
        above = going.get(j.get("parent"))
        return bool(above) and above["id"] not in seen and chats(above, (*seen, j["id"]))
    found = (None, False)
    for j in going.values():
        words = str(j.get("command") or "").split()
        ours = chats(j)
        if ours or schedule.driving(words) or policy.script_run(words) in MOVERS or words[1:3] == ["phd2", "guide"]:
            found = f"{j['name']} ({j['id']})", ours
            if not ours:
                return found
    return found


def using():
    """The job that has the mount or the camera now, by its name and ID, or None: a night started over it loses its first target."""
    return driver()[0]


def looked_after():
    """Before a night begins: the telescope is watched over from then until it is seen still, as after a chat's own move. The night parks it
    at its end; one that gives up part way, or whose park fails, does not."""
    import chattools
    watched(chattools.begin)


def start(number, by="this computer", now=None, launch=None):
    """Run a prepared plan. Asked again for the one running, it says so and starts nothing."""
    import schedule
    now = now or time.time()
    with records.locked(RUNNING):
        on = current(now)
        if on and on["plan"] == number:
            return dict(state(now), already=True)
        if on:
            refuse("Another plan is running tonight: change it, or stop it first.", "NIGHT_RUNNING")
        need_arming()
        plan = kept_plan(number, now)
        if any(s["status"] in OPEN for s in schedule.load()["steps"]) and not halted(now):
            refuse("The schedule already has steps of its own tonight, made at the telescope's computer. They are left as they are.",
                   "NIGHT_RUNNING")
        held = using()
        if held:
            refuse(f"{held} is still using the telescope: start the night when it has ended, or stop it first.", "MOUNT_IN_USE")
        looked_after()
        tonight = steps(plan) + [{"label": "Night's end", "minutes": END_MIN, "command": ["./ty", "schedule", "end"]}]
        if not ready():
            tonight.insert(0, {"label": "Setup", "minutes": SETUP_MIN, "command": ["./ty", "nightsetup"]})
        schedule.resume()               # nothing of an earlier night's pause
        schedule._replan(tonight, "")
        records.write(RUNNING, {"plan": number, "started": now, "by": by})
        warnings = in_the_way(plan["targets"], now)     # the plan may have been made on another day, for another sky
        try:
            (launch or away)("schedule", "schedule", "run")
        except BaseException:
            schedule._replan([], "it could not be started")
            RUNNING.unlink(missing_ok=True)
            raise
    if not launch:
        need_running(now)
    tell(f"Tonight's plan was started by {by}: {', '.join(s['label'] for s in tonight)}.")
    return dict(state(now), already=False, warnings=warnings)


def change(number, by="this computer", now=None):
    """The targets still queued swapped for a prepared plan's; what is running, the setup and the night's end stay."""
    import schedule
    now = now or time.time()
    with records.locked(RUNNING):
        on = current(now)
        if not on:
            refuse("No night started this way is running: start the plan instead.")
        if on["plan"] == number:
            return dict(state(now), already=True)
        need_arming()
        no_fault()
        plan = kept_plan(number, now)
        queued = [s for s in schedule.load()["steps"] if s["status"] == "queued"]
        first = [s["id"] for s in queued if schedule.is_setup(s)]
        last = [s["id"] for s in queued if s["label"] == "Night's end"]
        if not last:
            refuse("The night is already ending.")
        schedule._replan([*first, *steps(plan), *last], f"changed by {by}")
        records.write(RUNNING, dict(on, plan=number))
    tell(f"Tonight's plan was changed by {by}: now {', '.join(s['label'] for s in steps(plan))}.")
    return dict(state(now), already=False)


def pause(by="this computer", now=None):
    import schedule
    now = now or time.time()
    if not current(now):
        refuse("No night started this way is running.")
    said = schedule.pause(f"paused by {by}")
    tell(f"The night was paused by {by}. It is ended and parked in the morning if nobody resumes it.")
    return dict(state(now), said=said)


def resume(by="this computer", now=None, launch=None):
    import schedule
    now = now or time.time()
    if not current(now) and halted(now):
        return go_on(by, now, launch)
    if not current(now):
        refuse("No night started this way is running.")
    need_arming()
    looked_after()
    said = schedule.resume()
    tell(f"The night was resumed by {by}.")
    return dict(state(now), said=said)


def failed_step(on, steps_):
    """(the step whose failure stopped the night, or None when it was stopped on someone's word; where the queue begins)."""
    first = next((i for i, s in enumerate(steps_) if s["status"] == "queued"), len(steps_))
    last = steps_[first - 1] if first else None
    return last if last and last["status"] == "failed" and (last.get("finished") or 0) >= on["started"] else None, first


def lost_steps(steps_):
    """The steps still said to be under way whose process is gone: a restart, or the runner lost."""
    import schedule
    return [s for s in steps_ if s["status"] == "running" and not (s.get("pid") and schedule.alive(str(s["pid"])))]


def put_back(lost, now, why):
    """Each goes again, first, for what it is still owed."""
    import schedule
    for step in reversed(lost):
        schedule.mark_id(step["id"], status="failed", finished=now, exit=None, interrupted=True)
        schedule._requeue(dict(step, status="failed"), 0, why)


def go_on(by, now, launch=None):
    """A night stopped by a fault, its cause put right: the step that failed, or was lost with what ran it, goes again for what it is still
    owed, then the rest."""
    import schedule
    with records.locked(RUNNING):
        need_arming()
        held = using()
        if held:
            refuse(f"{held} is still using the telescope: resume when it has ended, or stop it first.", "MOUNT_IN_USE")
        looked_after()
        on, steps_ = records.read(RUNNING), schedule.load()["steps"]
        again, first = failed_step(on, steps_)
        if again:
            schedule._requeue(again, first, f"the night was resumed by {by}")
        elif lost := lost_steps(steps_):        # 1 January 2027: resumed after a restart, the target it fell on was left out
            put_back(lost, now, f"the night was resumed by {by}")
            again = lost[0]
        records.write(RUNNING, dict(whole(on), resumed=now))
        (launch or away)("schedule", "schedule", "run")
    if not launch:
        need_running(now)
    tell(f"The night was resumed by {by}" + (f", {again['label']} first." if again else "."))
    return dict(state(now), said="going on" + (f", with {again['label']} again first" if again else ""))


def whole(on):
    """The night's record without what recover() noted of an earlier loss, which is over once the night runs again."""
    return {k: v for k, v in on.items() if k not in ("lost_at", "going_on", "given_up")}


def recover(now=None, launch=None, look=None):
    """By the ten-minute guard: a night whose runner is gone with a step still under way (this computer restarted, or the runner was lost) is
    gone on with, the setup first where the telescope is no longer ready. Only under a standing arming: that is the owner's word for it. A
    night stopped by a step's own fault, or because somebody asked, is not: it has no step under way.

    Twice seen lost, ten minutes apart, so that a park or a night's end has time to say so. In that night's own dark. And only a mount still
    tracking: one that lost its power has lost its count too, reads as at home wherever the tube is, and does not track."""
    import kitwatch
    import mount
    import moved
    import schedule
    now = now or time.time()
    kept = records.read(ARMED, empty=None) or {}
    runs = current(now)
    if runs and whole(runs) != runs:
        records.write(RUNNING, whole(runs))
    on, standing = halted(now), kept.get("standing")
    if not on or on.get("given_up") or not (standing or through_nina()):        # N.I.N.A.'s mount is asked after whatever the arming was
        return False
    steps_ = schedule.load()["steps"]
    lost = lost_steps(steps_)
    tries = on.get("recovered", [])
    # put back in the queue already, and what runs it did not come up: once it has begun a step, a stop is somebody's, or that step's fault
    begun = bool(tries) and on.get("going_on") and not any((s.get("started") or 0) > tries[-1] for s in steps_)
    if not (lost or begun) or tries and now - tries[-1] < RECOVER_S:
        return False
    if using() or homing() or mount.owner() or schedule.busy():         # its last step, still at it, or a park: the wait starts after that
        if on.get("lost_at"):
            records.write(RUNNING, {k: v for k, v in on.items() if k != "lost_at"})
        return False
    if not on.get("lost_at"):
        records.write(RUNNING, dict(on, lost_at=now))
        return False
    if now - on["lost_at"] < LOST_S:
        return False

    def give_up(why):
        records.write(RUNNING, dict(on, given_up=why))
        tell(f"The night lost what ran it (a restart, or a fault) and does not go on by itself: {why}. resume_night, or ./ty nightorder resume, "
             "goes on with it once that is seen to.")
        return False
    at = None
    if through_nina() and kitwatch.status().get("state") == "out":      # before the arming is looked at: a restart ends one night's by itself
        at = (look or schedule.mount_state)()
        if not at:
            import ninanight
            try:
                why = ninanight.open_again()
            except (OSError, interface.Refusal) as odd:
                why = str(odd)
            at = None if why else (look or schedule.mount_state)()
            if at and not standing:         # the watch over its limits goes on (guard_again), which could not reach it before
                return give_up("N.I.N.A. was lost with it, and is open again with its equipment connected. The night had been armed for once, which a restart ends")
        if not at:
            return give_up(f"N.I.N.A. is closed, as a restart leaves it, or has no mount connected, and it could not be put back from here ({why}). The mount may still be TRACKING, and nothing here can "
                           "stop it until N.I.N.A. is open with the mount connected again: do that first, or switch the mount off")
    if not standing:
        return False
    if unarmed(now) or now - on["started"] > ARMED_H * 3600 or not (config.DEMO or schedule.in_the_dark(now)):
        return give_up("it is no longer that night, or the telescope is not out")
    if moved.doubt() or mount.motion_locked():
        return give_up("where the telescope points is in doubt, or its motion is locked")
    if len(tries) >= RECOVERIES:
        return give_up(f"it was tried {RECOVERIES} times")
    at = at or (look or schedule.mount_state)()
    if not at or at["state"] != "tracking":
        return give_up("the mount does not say it is still tracking, so it may have lost its power, and its place with it")
    with records.locked(RUNNING):
        looked_after()
        put_back(lost, now, "the runner was lost under it")
        if lost and not ready() and not any(schedule.is_setup(s) for s in lost):
            queued = [s["id"] for s in schedule.load()["steps"] if s["status"] == "queued"]
            schedule._replan([{"label": "Setup", "minutes": SETUP_MIN, "command": ["./ty", "nightsetup"]}, *queued], "")
        records.write(RUNNING, {**whole(on), "resumed": now, "recovered": [*tries, now], "going_on": True})
        (launch or away)("schedule", "schedule", "run")
    tell("The night had lost what ran it (a restart, or a fault). It is being gone on with by itself" + (
        ", with " + ", ".join(s["label"] for s in lost) + " again." if lost else "."))
    return True


def stop(by="this computer", launch=None):
    """End the night. Needs no arming."""
    tell(f"The night is being ended, asked by {by}.")
    return {"asked": "the night's end: park, then warm the camera", **sent("night-stop", launch, "schedule", "end")}


def park(by="this computer", launch=None):
    """The emergency park. Needs no arming."""
    got = sent("park", launch, "emergency-park")
    tell(f"An emergency park was asked by {by}.")
    return {"asked": "the emergency park", **got}


def sent(name, launch, *words):
    """A park or a night's end set going, with its task's number: under way, and not yet parked."""
    since = time.time()
    (launch or away)(name, *words)
    job = newest_job(name, since=since)
    while not job and not launch and time.time() - since < APPEAR_S:        # through systemd it is recorded a moment later
        time.sleep(0.25)
        job = newest_job(name, since=since)
    return {**({"task": job["id"]} if job else {}), "parking": "requested",
            "note": "not parked yet: get_night_state's `parking` says when it is, or that it is not and why"}


PARKED = ("emergency park: parked at home", "night end: parked (")
NOT_PARKED = ("NOT parked", "park FAILED", "not parked", "park NOT asked")


def parking():
    """How the last park or night's end asked for by itself stands, by its own words: requested, in progress, parked (the mount said so), not
    parked and why, or nothing to park. None when a chat has moved the telescope, or a night was started, since."""
    job = newest_job("park", "night-stop", since=time.time() - ARMED_H * 3600)
    if not job:
        return None
    at = job.get("started") or job.get("queued") or 0
    if max(left().get("at") or 0, began(records.read(RUNNING, empty=None) or {"started": 0})) > at:
        return None
    said, how, why = lines_of(job), "in progress", None
    bad = next((line for line in reversed(said) if any(w in line for w in NOT_PARKED)), None)
    if any(w in line for line in said for w in PARKED):
        how = "parked"
    elif bad:
        how, why = "not parked", bad
    elif any("nothing to park" in line for line in said):
        how, why = "nothing to park", next(line for line in reversed(said) if "nothing to park" in line)
    elif job["phase"] == "queued":
        how = "requested"
    elif over(job):
        how, why = "not parked", said[-1] if said else "it ended without a word"
    return {"state": how, "task": job["id"], **({"why": why.strip()[-300:]} if why else {}),
            "asked_at": datetime.fromtimestamp(at).astimezone().isoformat(timespec="minutes")}


def past_a_limit(at, ahead_s=0, low_too=True):
    """Which limit the telescope has tracked past, or will have in `ahead_s` seconds, from its status, or None. A GoTo is checked as it is made; tracking on is not. Judged from
    where the axes are and the true time: what a handset with a wrong clock says of itself is another place on the sky. `low_too` False: only what could harm it, not the least altitude."""
    import mount
    if None in (at.get("ra_hours"), at.get("dec_deg")):
        return None
    site = (config.example() if config.DEMO else config.load())["site"]
    ra = at["ra_hours"] * 15
    if None not in (at.get("ra_axis_deg"), at.get("dec_axis_deg")):
        ra = mount.true_sidereal(site) - (at["ra_axis_deg"] - mount.MERIDIAN_RA_AXIS + (180 if 90 < at["dec_axis_deg"] < 270 else 0))
    def there(seconds):
        hour_angle, dec, altitude = mount.where({"ra": (ra - seconds / 239.345) % 360, "dec": at["dec_deg"]}, site)     # the sky turns past it
        if low_too and altitude < mount.MIN_ALTITUDE:
            return f"{LOW} {altitude:.0f} degrees up"
        if abs(hour_angle) > mount.max_hour_angle() * 15:
            return f"{abs(hour_angle) / 15:.1f} hours from the meridian"
        try:
            mount.refuse_near_sun(hour_angle, dec, site)
        except interface.Refusal:
            return SUN
        return None
    now, soon = there(0), there(ahead_s) if ahead_s else None
    return f"it is {now}" if now else f"it is about to be {soon}" if soon else None


def ty(*words):
    """TY_SCHEDULED: nobody is beside it, so a mount whose place is in doubt is not moved (Mount.may_move)."""
    try:
        done = subprocess.run(host.runnable([str(config.ROOT / "ty"), *words]), cwd=config.ROOT, capture_output=True, text=True, timeout=900, stdin=subprocess.DEVNULL,
                              env={**os.environ, "TY_SCHEDULED": "1"})
    except subprocess.TimeoutExpired:
        return False, "it had not ended in a quarter of an hour"
    return done.returncode == 0, done.stdout + done.stderr


# A telescope a chat has pointed. LEFT says when one last moved it, and whether that has been seen to its end.

LOW = "only "           # how the least altitude is said: it keeps pictures out of the murk. The tripod was measured clear down to 21 degrees up
SUN = "near the Sun"    # one that tracks keeps its distance from it; one stopped has it come nearer, 15 degrees an hour
FAULT_KEYS = ("problem", "problem_at", "silent")


def left():
    try:
        return records.read(FOLDER / "left.json", empty=None) or {}
    except (OSError, ValueError):   # unreadable: taken as one to look after, and as a fault, since one may have been kept in it
        return {"at": 0, "problem": "what was kept of a chat's last move cannot be read"}


def no_fault():
    """Refused while a telescope a chat left could not be stopped: nothing new is asked of it, a night least of all."""
    kept = left()
    if kept.get("problem") and not kept.get("closed"):
        refuse(f"Not moved: {kept['problem']}. stop_mount or go_home first, or somebody looks at it.", "MOUNT_NOT_MOVING")
    if not (kept.get("closed") or not kept) and (FOLDER / "guard-fault.json").exists():
        refuse("Not moved: the watch over the last move was lost and could not be started again. go_home first, or somebody looks at it.",
               "MOUNT_NOT_MOVING")


def watched(begin, going_home=False, hours=None):
    """Before a chat moves it: kept, and hold() running, `hours` being how long it was asked to be left tracking (HOLD_S without). Refused if that will not start, or would not be started again if it were lost, as
    then nothing would stop the telescope."""
    need_guard()
    with records.locked(FOLDER / "left.json"):
        if not going_home:
            no_fault()
        before = left()
        fault = {} if before.get("closed") else {k: before[k] for k in FAULT_KEYS if before.get(k)}
        records.write(FOLDER / "left.json", {"at": time.time(), **({"hours": min(hours, TRACK_H)} if hours else {}), **fault})
    for _ in range(20):
        got = begin("hold", ["nightorder", "hold"], kind="service")
        if not (got.get("already") and before.get("closed")):
            return
        time.sleep(0.5)             # the last one is just ending
    refuse("What sees the telescope home afterwards did not start, so it was not moved: ask again.", "INTERNAL_ERROR")


def watch_any(launch=None, look=None):
    """By the ten-minute guard: a telescope outside and tracking that nothing watches, whoever pointed it (a command here, Ekos, the
    handset), is watched too. That watch stops it past the hour angle's limit, tells of the Sun, never sends it anywhere, and ends when it is still.
    A mount that does not answer is not told of: by day it is most often switched off."""
    import kitwatch
    import schedule
    kept = left()
    if kept and not kept.get("closed") or kitwatch.status().get("state") != "out":
        return False
    at = (look or schedule.mount_state)()
    if not at or at["state"] != "tracking":
        return False
    with records.locked(FOLDER / "left.json"):
        if left() != kept:
            return False                        # a chat has begun to move it meanwhile: that one is watched
        records.write(FOLDER / "left.json", {"at": time.time(), "elsewhere": True})
    (launch or away)("hold", "nightorder", "hold", kind="service")
    return True


def hold_again(launch=None, look=None):
    """By the ten-minute guard: a telescope still to be seen home, whose hold() has gone (a restart, a fault), has it started again. One
    left longer ago than an evening, or before the night was ended, is asked first: seen still it is over, and one switched off since does not
    answer and stays open here, never called safe."""
    import jobs
    import schedule
    kept = left()
    if not kept or kept.get("closed"):
        return False
    there = jobs.find("hold")
    if there and jobs.look(there)["phase"] in ("running", "waiting", "stalled", "queued"):
        return False
    old = time.time() - kept["at"] > LEFT_S
    if not kept.get("problem") and (old or schedule.night_ended_since(kept["at"])):
        at = (look or schedule.mount_state)()
        if at and at["state"] == "stopped":
            let_go(kept["at"])
            return False
        if not at and old:
            return False
    (launch or away)("hold", "nightorder", "hold", kind="service")
    return True


def guard_again(launch=None, look=None):
    """hold_again for the ten-minute guard. One that will not start is told to the phone, once an hour, and kept, so that nothing more is
    moved from a chat meanwhile (need_guard)."""
    fault = FOLDER / "guard-fault.json"
    try:
        again = hold_again(launch, look)
    except (Exception, SystemExit) as problem:      # noqa: BLE001 - a refusal is a SystemExit
        before = records.read(fault, empty=None) or {}
        due = time.time() - (before.get("told") or 0) > 3600
        if due:
            tell(f"A telescope a chat left tracking is not being watched, and the watch could not be started ({problem}). Look at it. "
                 "Switching the mount off stops it.")
        records.write(fault, {"at": time.time(), "told": time.time() if due else before["told"], "why": str(problem)[:300]})
        raise
    fault.unlink(missing_ok=True)
    return again


def beginning():
    """Whether a chat's move may be under way or about to be: the mount can look still, or not answer, and be about to turn."""
    kept = left()
    return bool(kept) and not kept.get("closed") and (time.time() - kept["at"] < SETTLE_S or bool(using()) or bool(homing()))


def brought_in(look=None):
    """The kit is said to be indoors: what a chat last pointed is over, unless the mount says it is still turning, or may be about to."""
    import schedule
    kept = left()
    if kept and not kept.get("closed") and not beginning():
        at = (look or schedule.mount_state)()
        if not at or at["state"] == "stopped":
            let_go(kept["at"])


def let_go(at):
    """No longer the chat's, unless a chat has moved it again since `at`."""
    with records.locked(FOLDER / "left.json"):
        kept = left()
        if kept and kept.get("at") == at:
            records.write(FOLDER / "left.json", {**kept, "closed": True})


def homing():
    """The emergency park or a night's end asked for from a chat, while it runs: driver() does not count them, as nothing waits for them."""
    import jobs
    return next((j["name"] for j in jobs.look_all() if j["name"] in ("park", "night-stop") and j["phase"] in ("running", "waiting", "stalled", "queued")), None)


def camera_only(job):
    """Whether this is a chat's job that has the camera and asks nothing of the mount."""
    import chattools
    return bool(job) and chattools.TOOLS.get(job.split(" ")[0].removeprefix("chat-").replace("-", "_"), ("",))[0] == "camera"


def true_place(at):
    """(RA, Dec) in degrees, the RA from where the axes are and the true time where the mount gives its axes: a handset's own RA is out by
    its clock, and moves as the clock is set."""
    import mount
    ra = at["ra_hours"] * 15
    if None not in (at.get("ra_axis_deg"), at.get("dec_axis_deg")):
        site = (config.example() if config.DEMO else config.load())["site"]
        ra = mount.true_sidereal(site) - (at["ra_axis_deg"] - mount.MERIDIAN_RA_AXIS + (180 if 90 < at["dec_axis_deg"] < 270 else 0))
    return ra % 360, at["dec_deg"]


class Hold:
    """One telescope left tracking, looked at until it is SEEN still. A night, a job or another command having it is no end: it is looked at
    through them, and stopped if one leaves it past a limit. Nor is its pointing somewhere else: that may be somebody at the handset, and may
    be a fault. From then on it is `elsewhere`, as one no chat pointed: stopped at a limit, and not sent home for want of asking."""

    def __init__(self, look, do, clock, sleep):
        self.look, self.do, self.clock, self.sleep = look, do, clock, sleep
        self.mark = self.place = self.turning = None
        self.settled = 0
        self.since, self.next, self.unseen, self.busy = clock(), 0, 0, False
        self.sun_at = 0
        self.failed, self.silent, self.tell_at, self.tell_after = bool(left().get("problem")), bool(left().get("silent")), 0, TOLD_AGAIN_S
        self.blind, self.elsewhere, self.past = 0, None, None
        self.others_now = bool(left().get("elsewhere"))

    def done(self, words):
        """Ended, unless a chat has moved it again since this was looked at."""
        try:
            with records.locked(FOLDER / "left.json"):
                if left().get("at") != self.mark:
                    return None
                records.write(FOLDER / "left.json", {"at": self.mark, "closed": True})
        except OSError:                 # it is over all the same: the guard asks the mount again
            pass
        return words

    def still(self):
        """A command's word that it was sent home or stopped is not the telescope's: it is asked."""
        for _ in range(3):
            at = self.look()
            if at and at["state"] == "stopped":
                return True
            self.sleep(5)
        return False

    def unsafe(self, why, now, silent=False):
        """It could not be stopped: kept as an open fault until it is seen still, tried at every look, and told again as time passes. `silent`:
        for want of an answer from the mount."""
        self.failed, self.silent = True, silent
        self.place = None               # its own way home may have moved it part of the way
        if now >= self.tell_at:         # told before it is kept: a full disk keeps nothing
            tell(f"The telescope was left tracking by a chat and {why}: IT COULD NOT BE STOPPED. Look at it. Switching the mount off stops it.")
            self.tell_at, self.tell_after = now + self.tell_after, min(2 * self.tell_after, 4 * 3600)
        with records.locked(FOLDER / "left.json"):
            kept = left()
            if kept.get("at") == self.mark:
                records.write(FOLDER / "left.json", {**{k: v for k, v in kept.items() if k != "place"}, "problem": f"{why}, and it could not be stopped",
                                                     "problem_at": kept.get("problem_at") or time.time(), "silent": silent})

    def unsafe_told(self, now, words=None):
        """The phone told, whatever else cannot be done."""
        if now >= self.tell_at:
            tell(words or "What watches over a telescope a chat left tracking has a fault: IT MAY NOT BE STOPPED. Look at it. Switching the mount off stops it.")
            self.tell_at, self.tell_after = now + self.tell_after, min(2 * self.tell_after, 4 * 3600)

    def sun_told(self, now, who):
        """Every hour while it lasts, on a clock of its own: a mount that cannot be stopped is another matter, and is told of at once."""
        if now >= self.sun_at:
            tell(f"The telescope is tracking within 40 degrees of the Sun, {who}. It is not stopped, as the Sun would come nearer to one that stands "
                 "still. Send it home, or cover it.")
            self.sun_at = now + 3600

    def mended(self, how):
        """What was told as a fault is over, and that is told too."""
        self.failed, self.silent, self.tell_at, self.tell_after = False, False, 0, TOLD_AGAIN_S
        tell(f"The telescope a chat left tracking {how}.")
        with records.locked(FOLDER / "left.json"):
            records.write(FOLDER / "left.json", {k: v for k, v in left().items() if k not in FAULT_KEYS})

    def keep_place(self, here):
        """Kept, so that one started again after a fault or a restart knows it from where somebody has pointed the telescope since."""
        self.place = here
        with records.locked(FOLDER / "left.json"):
            kept = left()
            if kept.get("at") == self.mark:
                records.write(FOLDER / "left.json", {**kept, "place": here})

    def stopped_for(self, why, now, who):
        """Past a limit while a night, a job or a command has it (PAST_S, or OTHERS_S where it is only low): stopped where it is, and told. It
        is watched on."""
        if SUN in why:
            return self.sun_told(now, f"while {who} has it")
        self.past = None
        done, _ = self.do("mount", "stop")
        if not (done and self.still()):
            return self.unsafe(f"{why}, while {who} has it", now)
        tell(f"The telescope was left tracking while {who} has it, and {why}: it has been stopped where it is.")
        return None

    def step(self):
        """One look: why it is over, or None to look again."""
        import chattools
        import kitwatch
        import mount
        import schedule
        now, kept = self.clock(), left()
        if kept.get("closed"):
            return "it has been let go"
        if kept.get("at") == 0 and self.mark:       # it cannot be read: put back from what is known here, if it can be
            with contextlib.suppress(OSError):
                records.write(FOLDER / "left.json", {"at": self.mark, **({"problem": "it could not be stopped", "silent": self.silent} if self.failed else {})})
        elif kept.get("at") != self.mark:           # a chat is moving it (again): from the start
            self.mark, self.since, self.place, self.next = kept.get("at"), now, kept.get("place"), 0
            self.settled = now + SETTLE_S
            self.others_now = bool(kept.get("elsewhere"))
        night = chattools.schedule_running() and not schedule.lent()    # a paused one lends it the mount, and has stopped it only once
        if not chattools.schedule_running() and current(now):
            return None                             # a night just asked for: not there yet, and it may not come
        job, ours = driver()
        if not job and (name := homing()):
            job, ours = name, True
        has_it = "the night" if night else job
        paused = chattools.schedule_running() and not night         # it goes on again, and may be watched by nobody else then
        if self.busy and not has_it:
            self.next = 0                           # just ended: this is where it was left
        if has_it:
            self.since = now
            if night or ours:                       # anybody else's may only want the camera: whether it took the telescope anywhere is seen when it has ended
                self.place = None
        self.busy = bool(has_it)
        if now < self.next or (not has_it and now < self.settled):
            return None                             # until then the move may be still to begin, or have been too quick to be seen
        self.next = now + LOOK_S
        at = self.look()
        why, can_go, limit = None, True, False
        if not at:
            self.unseen += 1
            other = has_it or (mount.owner() and "another command")
            if other and not night and self.unseen * LOOK_S >= UNSEEN_S:        # a night's own run keeps its limits
                self.unsafe_told(now, f"The telescope a chat pointed has not answered for an hour while {other} has it: whether it is near a limit "
                                      "cannot be seen. Look at it.")
            if self.unseen < UNSEEN or other and self.unseen * LOOK_S < HOLD_S:         # the lead may be that one's
                return None
            if self.others_now and not self.failed:     # switched off, most likely. The guard watches it again if it answers and tracks
                tell("The telescope was tracking, and its mount no longer answers: it is no longer watched. If you switched it off, nothing is needed.")
                return self.done("the mount no longer answers")
            why, can_go = "it has stopped answering", False
        else:
            self.unseen = 0
            if at["state"] == "stopped":
                self.past = None
                if self.failed:
                    self.mended("is still now")
                return None if has_it or paused else self.done("the telescope is still")
            if at["state"] == "slewing":
                self.turning = self.turning or now
                if has_it or now - self.turning < TURNING_S:
                    return None
                why = "it has been turning for a quarter of an hour"
            else:
                self.turning = None
                try:
                    why = past_a_limit(at, 0, False) if self.others_now else past_a_limit(at, 0 if has_it else AHEAD_S)
                    self.blind = 0
                    limit = bool(why)
                except (Exception, SystemExit) as problem:          # noqa: BLE001 - the settings cannot be read, say: that is no reason to let it go on
                    self.blind += 1
                    if self.blind >= UNSEEN:
                        why = f"where its limits are cannot be worked out ({type(problem).__name__})"
                if self.failed and self.silent and not why:
                    self.mended("answers again, inside its limits. It is still watched over")
                if has_it and not (self.failed and camera_only(job) and not mount.owner()):     # a fault stays one until it is seen still, whatever else goes on
                    self.past = (self.past or now) if limit else None
                    return self.stopped_for(why, now, has_it) if limit and now - self.past >= self.grace(why) else None
                if not why and self.failed:
                    why = "it is still tracking"
                if not why and at.get("ra_hours") is not None:
                    here = true_place(at)
                    if not self.place:
                        self.keep_place(here)
                    if (abs(mount.wrap(here[0] - self.place[0])) * math.cos(math.radians(min(89, abs(here[1])))) > 1
                            or abs(here[1] - self.place[1]) > 1):
                        self.keep_place(here)
                        self.since = now
                        if not paused and not self.others_now:
                            self.keep_elsewhere()
                if not why and schedule.night_ended_since(self.mark) and not schedule.night_ended_since(time.time() - PARKING_S):
                    why = "the night has ended and it was not parked"
        unasked = (kept.get("hours") or HOLD_S / 3600) * 3600
        if not why and (self.others_now or now - self.since < unasked):
            return None
        why = why or f"nothing has been asked of it for {unasked / 3600:g} hours"
        if mount.owner():                           # a command has it: that one's to stop, unless it leaves it past a limit
            self.past = (self.past or now) if limit else None
            return self.stopped_for(why, now, "another command") if limit and now - self.past >= self.grace(why) else None
        self.past = None
        if can_go and not config.DEMO and kitwatch.status().get("state") != "out":
            can_go = False                          # covered or indoors: hands may be on it, so it is stopped and not turned
        if self.others_now and SUN in why and can_go:
            return self.stopped_for(why, now, "somebody")
        can_go = can_go and not self.others_now     # nobody asked this for a move
        went, said = self.do("mount", "home") if can_go else (False, "")
        if not went and not limit and self.others(said, now):
            return None
        if can_go and not went and SUN in why:
            return self.sun_told(now, "and it could not be sent home: " + (said.strip().splitlines() or ["no reason given"])[-1][:200])
        stopped, words = (True, "") if went else self.do("mount", "stop")
        if not stopped and not limit and self.others(words, now):
            return None                             # another program has the mount's lead: its own to stop, for as long as an evening's look
        if not stopped and self.elsewhere:
            why += ", with another program holding the mount's lead"
        if not (stopped and self.still()):
            return self.unsafe(why, now, silent=not at)
        self.elsewhere = None
        tell(f"The telescope was left tracking{'' if self.others_now else ' by a chat'} and {why}: " + ("it has been sent home." if went else "it has been stopped where it is."))
        return self.done(f"{why}: {'sent home' if went else 'stopped'}")

    @staticmethod
    def grace(why):
        """How long another may leave it past this limit: the hour angle's is the one that breaks things."""
        return OTHERS_S if LOW in why else PAST_S

    def keep_elsewhere(self):
        """It points somewhere no chat sent it, and nothing says who did: watched on, and told once."""
        self.others_now = True
        with records.locked(FOLDER / "left.json"):
            kept = left()
            if kept.get("at") == self.mark:
                records.write(FOLDER / "left.json", {**kept, "elsewhere": True})
        tell("The telescope is pointing somewhere else than the chat left it, and is still tracking. If that was you, nothing is needed: it is left to "
             "you, and stopped only at the hour angle's limit. If it was not, look at it.")

    def others(self, said, now):
        """Whether a command was refused because another program has the mount, and has not had it for two hours yet."""
        if "being commanded by" not in said and "open in another command" not in said:
            return False
        self.elsewhere = self.elsewhere or now
        return now - self.elsewhere < HOLD_S


def at_work():
    """Whether a night or a job has the telescope, as far as can be told."""
    import chattools
    try:
        return chattools.schedule_running() or bool(using())
    except (Exception, SystemExit):         # noqa: BLE001 - not known: it is not left turning for that
        return False


def hold(say=print, sleep=time.sleep, look=None, do=ty, clock=time.time):
    """A chat points the telescope and is closed: nothing else would stop it tracking into the tripod, the ground or the morning's Sun
    (the night-end guard ends only a night that has imaged). Two hours, or those asked for, with nothing more asked of it, or a limit reached, and it is sent
    home. It ends when the telescope is seen still, and not before. One that somebody else pointed is only stopped, at a limit."""
    import schedule
    its = Hold(look or schedule.mount_state, do, clock, sleep)
    faulty = None                               # since when no look has been possible
    while True:
        due = its.next
        try:
            over = its.step()
        except (Exception, SystemExit) as problem:  # noqa: BLE001 - a refusal is a SystemExit; whatever went wrong, the telescope is still to be seen home
            say(f"looked at again: {type(problem).__name__}: {problem}")
            over, faulty = None, faulty or clock()
            if clock() - faulty >= FAULTY_S:    # it cannot see: stopped if it will, and somebody has to know
                try:
                    its.mark = its.mark or left().get("at")
                    if at_work():               # a stop would end what it is doing: told, and stopped once that is over
                        its.unsafe_told(clock())
                    elif do("mount", "stop")[0] and its.still():
                        tell("What watches over a telescope a chat left has a fault of its own, so the telescope has been stopped where it is.")
                        over = its.done("it could not be watched, and was stopped")
                    else:
                        its.unsafe("what watches over it has a fault of its own", clock(), silent=True)
                except (Exception, SystemExit) as again:        # noqa: BLE001
                    say(f"and that could not be kept: {again}")
                    its.unsafe_told(clock())
        else:
            faulty = faulty if its.next == due else None    # only a look that was made says it is well
        if over:
            say(over)
            return over
        sleep(JOBS_S)


def tell(words):
    """To the phone. A message lost never loses the act it tells of."""
    import notify
    try:
        notify.send(words, say=lambda *_: None)
    except Exception as problem:            # noqa: BLE001
        print(f"the phone was not told: {problem}", file=sys.stderr)


FAULT = "a fault needed hands (get_task schedule says which): put it right, then resume"
ASKED = ("parked or stopped because somebody asked, not by a fault: it is over. stop_night closes it, with the steps still queued; "
         "resume only if the person asks to go on")


def phase_of(on, stopped, steps_):
    """(the night's state in one word, and why where it is not going on)."""
    import schedule
    if stopped:
        if on.get("given_up"):
            return "failed", f"what ran it was lost (a restart, or a fault), and it does not go on by itself: {on['given_up']}"
        if on.get("lost_at"):
            return "failed", "what ran it was lost (a restart, or a fault). The guard looks again within ten minutes"
        if (step := failed_step(on, steps_)[0]):
            return "failed", f"{step['label']} failed. {FAULT}"
        why = never_began(on, steps_)
        return ("failed", f"it did not start: {why}. Put that right, then resume or start it again") if why else ("stopped", ASKED)
    if schedule.load().get("paused"):
        return "paused", None
    if any(s["status"] == "running" for s in steps_):
        return "running", None
    if never_ran(on, steps_):
        return "starting", None
    return "waiting", None


def never_ran(on, steps_):
    """Whether no step has begun since the night was set going. An earlier plan's, left out as this one took its place, is not one."""
    return not any((s.get("started") or 0) >= began(on) or s["status"] in ("done", "failed") and (s.get("finished") or 0) >= began(on) for s in steps_)


def last_night():
    """The night this started that has ended since: completed (its own end reached, and parked), or ended, with what became of each step (a chat
    told only "ended" left out that the plan had failed, 1 January 2027) and where the telescope is. None while one is going."""
    import kitwatch
    import schedule
    kept = records.read(RUNNING, empty=None) or {}
    if not kept or not schedule.night_ended_since(kept["started"]):
        return None
    steps_ = [s for s in schedule.load()["steps"] if (s.get("finished") or 0) >= kept["started"]]
    end = next((s for s in reversed(steps_) if s["label"] == "Night's end"), {})
    failed = [s["label"] for s in steps_ if s["status"] == "failed"]
    where = {"in": "recorded indoors", "out": "recorded outside", "bagged": "recorded outside, covered"}.get(kitwatch.status().get("state"))
    return {"plan": kept["plan"], "state": "completed" if end.get("status") == "done" else "ended",
            **({"failed": f"{', '.join(failed)} failed: tell the person"} if failed else {}), **({"telescope": where} if where else {}),
            "steps": [{"what": s["label"], "status": s["status"], **{k: s[k] for k in ("why", "achieved", "accepted") if s.get(k) is not None}}
                      for s in steps_]}


def state(now=None):
    import schedule
    now = now or time.time()
    why, stopped = unarmed(now), halted(now)
    on = current(now) or stopped
    kept = {} if unarmed(now, moving=False) else records.read(ARMED, {})
    single = unarmed(now, single=True) is None
    fault = {} if left().get("closed") else left()
    steps_ = schedule.load()["steps"]
    phase, because = phase_of(on, stopped, steps_) if on else (None, None)
    parks, last = parking(), last_night()
    return {"armed": why is None, "why_not": why, **({"armed_for_a_trial": ", ".join(TRIAL)} if single and why else {}),
            **({"telescope_not_stopped": fault["problem"]} if fault.get("problem") else {}), "camera_armed": unarmed(now, moving=False) is None,
            "armed_until": datetime.fromtimestamp(kept["until"]).astimezone().isoformat(timespec="minutes") if kept.get("until") else None,
            **({"armed_standing": True} if kept.get("standing") else {}),
            **({"parking": parks} if parks else {}), **({"last_night": last} if last else {}),
            "running": on and {"plan": on["plan"], "by": on["by"], "state": phase, "paused": bool(schedule.load().get("paused")),
                               **({"stopped": because} if because else {}),
                               "steps": [{"what": s["label"], "minutes": s["minutes"], "status": s["status"],
                                          **({"why": s["why"]} if s.get("why") else {})}
                                         for s in steps_
                                         if s["status"] in OPEN or (s.get("finished") or 0) >= on["started"]]}}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("do", choices=("arm", "disarm", "status", "prepare", "start", "change", "pause", "resume", "stop", "park", "hold"))
    ap.add_argument("what", nargs="?", help="prepare: a JSON file; start and change: a plan's number")
    ap.add_argument("--until", metavar="HH:MM", help="arm: until then (07:00, or 16 hours where that is sooner)")
    ap.add_argument("--standing", action="store_true", help="arm: whenever the telescope is recorded outside, until disarmed")
    ap.add_argument("--indoors", action="store_true", help="arm: the camera, focuser and wheel only; the mount stays still")
    ap.add_argument("--trial", action="store_true", help="arm: indoors, you beside the mount: single moves only, for an hour")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    def work():
        if args.do in ("prepare", "start", "change") and not args.what:
            refuse(f"{args.do} what? ./ty nightorder --help")
        if args.do == "prepare":
            with open(args.what, encoding="utf-8") as f:
                got = prepare(json.load(f))
        else:
            got = {"arm": lambda: arm(args.until, indoors=args.indoors, trial=args.trial, standing=args.standing), "disarm": disarm, "status": state, "start": lambda: start(args.what),
                   "change": lambda: change(args.what), "pause": pause, "resume": resume, "stop": stop, "park": park,
                   "hold": lambda: (host.stay_awake("a telescope is tracking"), hold())[1]}[args.do]()
        if not args.json:
            print(json.dumps(got, indent=1, ensure_ascii=False))
        return got
    interface.main(f"nightorder {args.do}", work, args.json)


if __name__ == "__main__":
    main()
