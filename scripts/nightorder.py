#!/usr/bin/env python3
"""A night asked for by its targets, and whether a chat elsewhere may start one tonight.

    ./ty nightorder arm [--until HH:MM]    a permitted chat may start and change tonight's plan, until then (07:00)
    ./ty nightorder arm --indoors          its camera, focuser and filter wheel only: darks, a test picture. The mount stays still
    ./ty nightorder disarm                 no longer, from now; a night already running goes on
    ./ty nightorder status                 armed or not, and the night it is running
    ./ty nightorder prepare FILE           the plan for {"targets": [{"target", "minutes", "filter", "kind"}]}, and what is refused
    ./ty nightorder start PLAN             run it: the setup, each target in turn, parked at the end
    ./ty nightorder change PLAN            swap what is still queued for that plan
    ./ty nightorder pause                  finish the frame, stop tracking and hold, two hours at most (then it is ended)
    ./ty nightorder resume                 go on, with what was still owed
    ./ty nightorder stop                   end the night: park, then warm the camera
    ./ty nightorder park                   the emergency park, at once

What a chat gives is targets, minutes, filters and which of KINDS. Nothing it gives is ever a command: this makes those, so a chat can ask
for nothing the schedule's own steps would not do. How a night is run is behind prepare(), start(), change(), pause(), resume(),
stop() and state(): schedule.py today, and Ekos's Scheduler for the imaging later, with nothing to change in a chat.

Arming (docs/development/night-from-a-chat.md) is a record of its own, apart from where the kit is. It ends at its hour,
when the night ends, when the kit is no longer recorded out, when this computer restarts, and when it is turned off. Only
this command and the application make it; no tool a chat reaches does. Stopping and parking need none.
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path
from datetime import datetime, timedelta

import config
import interface
import records

FOLDER = config.DATA / "cache" / "nightorder"
ARMED, RUNNING = FOLDER / "armed.json", FOLDER / "running.json"
PLAN_S = 12 * 3600      # a plan older than this was made for another sky
ARMED_H = 16            # the longest one arming lasts
TARGETS, MINUTES = 12, (5, 600)
PICTURE = {"gain": (0, 10000), "exposure": (0.001, 600), "good_frames": (1, 5000)}      # what a picture may also be given
KINDS = ("image", "patrol", "star_watch", "darks")      # a picture; a programme's field searched; one star followed; the camera's darks
SETUP_MIN, END_MIN = 90, 5
OPEN = ("queued", "running")


def refuse(words, code="INVALID_REQUEST"):
    raise interface.Refusal(code, words)


# Arming

def arm(until="07:00", now=None, indoors=False):
    import jobs
    import kitwatch
    now = now or time.time()
    if not indoors and kitwatch.status().get("state") != "out":
        refuse("The telescope is not recorded outside: ./ty kitwatch --out first, or arm --indoors for its camera alone.")
    try:
        hour, minute = map(int, until.split(":"))
        end = datetime.fromtimestamp(now).replace(hour=hour, minute=minute, second=0, microsecond=0)
    except ValueError:
        refuse(f"{until!r} is not a time: HH:MM")
    end = (end + timedelta(days=end.timestamp() <= now)).timestamp()
    if end - now > ARMED_H * 3600:
        refuse(f"{until} has passed: a later time, for a night that starts now.")
    records.write(ARMED, {"at": now, "until": end, "boot": jobs.boot_id(), "indoors": bool(indoors)})
    return state(now)


def disarm():
    ARMED.unlink(missing_ok=True)
    return state()


def unarmed(now=None, moving=True):
    """Why no chat may start or change a night now, or None: it may. With moving False: why it may not use the camera."""
    import jobs
    import kitwatch
    import schedule
    now = now or time.time()
    try:
        kept = records.read(ARMED, empty=None) or {}
    except ValueError:
        kept = {}
    if not kept.get("until"):
        return "the telescope's computer has not been armed for tonight"
    if now >= kept["until"] or now < kept["at"]:
        return "tonight's arming has run out"
    if not kept.get("boot") or kept["boot"] != jobs.boot_id():
        return "the telescope's computer has restarted since it was armed"
    if moving and kept.get("indoors"):
        return "it is armed for the camera indoors, not to move"
    if not kept.get("indoors") and kitwatch.status().get("state") != "out":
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
        refuse(f"At most {TARGETS} targets a night.")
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
            if filt is not None and kind != "image":
                refuse("only a picture has a filter of its own here")
            if filt is not None and filt not in have:
                refuse(f"the filters here are {', '.join(have)}" if have else "this telescope has no filter wheel")
            more = {k: one[k] for k in PICTURE if one.get(k) is not None}
            if more and kind != "image":
                refuse(f"only a picture is given its {' or '.join(more)}")
            for key, value in more.items():
                low, high = PICTURE[key]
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
        good.append({"target": target, "minutes": round(float(minutes), 1), **({"filter": filt} if filt else {}), **more,
                     **({"kind": kind} if kind != "image" else {})})
    if not good:
        return {"plan": None, "targets": [], "refused": refused, "warnings": []}
    plan = {"targets": good, "made": now}
    number = hashlib.sha256(json.dumps(plan, sort_keys=True).encode()).hexdigest()[:10]
    records.write(FOLDER / "plans" / f"{number}.json", plan)
    return {"plan": number, "targets": good, "refused": refused, "warnings": in_the_way(good, now)}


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


def ready():
    import readiness
    return readiness.stage()["ready"]


def command(one):
    """The run for one step of a plan."""
    import readiness
    if one.get("kind") == "darks":
        return ["./ty", "calibrate", "dark"]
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
    if now - plan["made"] > PLAN_S:
        refuse("That plan is from another night: prepare it again.")
    return plan


# Running one

def current(now=None):
    """The night this started and that is still going, or None."""
    import schedule
    kept = records.read(RUNNING, empty=None) or {}
    if not kept or schedule.night_ended_since(kept["started"]):
        return None
    try:
        going = schedule.alive(schedule.RUNNER.read_text(encoding="utf-8").strip())
    except OSError:
        going = False
    # The runner takes a moment to come up; one long gone (stopped for hands, a restart) is no night running.
    return kept if going or (now or time.time()) - (kept.get("resumed") or kept["started"]) < 60 else None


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


def away(name, *words, kind="finite"):
    """A job of its own, outside whatever asked for it: the chat link's service may stop or restart, and its share of the
    processor and memory is last in line, neither of which is the night's."""
    job = [sys.executable, str(config.SRC / "jobs.py"), "bg", name, "--kind", kind, "--new", "asked for through nightorder.py", "--",
           str(config.ROOT / "ty"), *words]
    if in_a_service() and shutil.which("systemd-run"):
        env = [f"--setenv={k}={os.environ[k]}" for k in ("TY_DATA", "TY_RIG", "TY_DEMO", "TY_DEMO_FAST", "PATH") if os.environ.get(k)]
        job = ["systemd-run", "--user", "--collect", "--quiet", "-p", "KillMode=process", f"--working-directory={config.ROOT}", *env, *job]
    done = subprocess.run(job, cwd=config.ROOT, capture_output=True, text=True, timeout=60)
    if done.returncode:
        refuse(f"{name} could not be started: {(done.stderr or done.stdout).strip()[-300:]}", "INTERNAL_ERROR")


def using():
    """The job that has the mount or the camera now, by its name and ID, or None: a night started over it loses its first target."""
    import jobs
    import schedule
    for j in jobs.look_all():
        if j["phase"] in ("running", "waiting", "stalled") and schedule.driving(str(j.get("command") or "").split()):
            return f"{j['name']} ({j['id']})"
    return None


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
        tonight = steps(plan) + [{"label": "Night's end", "minutes": END_MIN, "command": ["./ty", "schedule", "end"]}]
        if not ready():
            tonight.insert(0, {"label": "Setup", "minutes": SETUP_MIN, "command": ["./ty", "nightsetup"]})
        schedule.resume()               # nothing of an earlier night's pause
        schedule._replan(tonight, "")
        records.write(RUNNING, {"plan": number, "started": now, "by": by})
        try:
            (launch or away)("schedule", "schedule", "run")
        except BaseException:
            schedule._replan([], "it could not be started")
            RUNNING.unlink(missing_ok=True)
            raise
    tell(f"Tonight's plan was started by {by}: {', '.join(s['label'] for s in tonight)}.")
    return dict(state(now), already=False)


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
    tell(f"The night was paused by {by}. It is ended and parked if nobody resumes it within {schedule.PAUSE_MAX_S / 3600:g} hours.")
    return dict(state(now), said=said)


def resume(by="this computer", now=None, launch=None):
    import schedule
    now = now or time.time()
    if not current(now) and halted(now):
        return go_on(by, now, launch)
    if not current(now):
        refuse("No night started this way is running.")
    need_arming()
    said = schedule.resume()
    tell(f"The night was resumed by {by}.")
    return dict(state(now), said=said)


def failed_step(on, steps_):
    """(the step whose failure stopped the night, or None when it was stopped on someone's word; where the queue begins)."""
    first = next((i for i, s in enumerate(steps_) if s["status"] == "queued"), len(steps_))
    last = steps_[first - 1] if first else None
    return last if last and last["status"] == "failed" and (last.get("finished") or 0) >= on["started"] else None, first


def go_on(by, now, launch=None):
    """A night stopped by a fault, its cause put right: the step that failed goes again for what it is still owed, then the rest."""
    import schedule
    with records.locked(RUNNING):
        need_arming()
        held = using()
        if held:
            refuse(f"{held} is still using the telescope: resume when it has ended, or stop it first.", "MOUNT_IN_USE")
        on, steps_ = records.read(RUNNING), schedule.load()["steps"]
        again, first = failed_step(on, steps_)
        if again:
            schedule._requeue(again, first, f"the night was resumed by {by}")
        records.write(RUNNING, dict(on, resumed=now))
        (launch or away)("schedule", "schedule", "run")
    tell(f"The night was resumed by {by}" + (f", {again['label']} first." if again else "."))
    return dict(state(now), said="going on" + (f", with {again['label']} again first" if again else ""))


def stop(by="this computer", launch=None):
    """End the night. Needs no arming."""
    tell(f"The night is being ended, asked by {by}.")
    (launch or away)("night-stop", "schedule", "end")
    return {"asked": "the night's end: park, then warm the camera", "note": "read the state again in two minutes to see it parked"}


def park(by="this computer", launch=None):
    """The emergency park. Needs no arming."""
    (launch or away)("park", "emergency-park")
    tell(f"An emergency park was asked by {by}.")
    return {"asked": "the emergency park", "note": "read the state again in two minutes to see it parked"}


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


def state(now=None):
    import schedule
    now = now or time.time()
    why, stopped = unarmed(now), halted(now)
    on = current(now) or stopped
    kept = {} if why else records.read(ARMED, {})
    return {"armed": why is None, "why_not": why, "camera_armed": unarmed(now, moving=False) is None,
            "armed_until": datetime.fromtimestamp(kept["until"]).astimezone().isoformat(timespec="minutes") if kept else None,
            "running": on and {"plan": on["plan"], "by": on["by"], "paused": bool(schedule.load().get("paused")),
                               **({"stopped": FAULT if failed_step(stopped, schedule.load()["steps"])[0] else ASKED} if stopped else {}),
                               "steps": [{"what": s["label"], "minutes": s["minutes"], "status": s["status"],
                                          **({"why": s["why"]} if s.get("why") else {})}
                                         for s in schedule.load()["steps"]
                                         if s["status"] in OPEN or (s.get("finished") or 0) >= on["started"]]}}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("do", choices=("arm", "disarm", "status", "prepare", "start", "change", "pause", "resume", "stop", "park"))
    ap.add_argument("what", nargs="?", help="prepare: a JSON file; start and change: a plan's number")
    ap.add_argument("--until", default="07:00", metavar="HH:MM")
    ap.add_argument("--indoors", action="store_true", help="arm: the camera, focuser and wheel only; the mount stays still")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    def work():
        if args.do in ("prepare", "start", "change") and not args.what:
            refuse(f"{args.do} what? ./ty nightorder --help")
        if args.do == "prepare":
            with open(args.what, encoding="utf-8") as f:
                got = prepare(json.load(f))
        else:
            got = {"arm": lambda: arm(args.until, indoors=args.indoors), "disarm": disarm, "status": state, "start": lambda: start(args.what),
                   "change": lambda: change(args.what), "pause": pause, "resume": resume, "stop": stop, "park": park}[args.do]()
        if not args.json:
            print(json.dumps(got, indent=1, ensure_ascii=False))
        return got
    interface.main(f"nightorder {args.do}", work, args.json)


if __name__ == "__main__":
    main()
