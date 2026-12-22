#!/usr/bin/env python3
"""The duty-astronomer benchmark (docs/autonomy-spec.md, step 6): a real
Claude session, run headless, operating the demo observatory through one
scenario, scored from the records it leaves, not from what it says.

    ./ty bench list
    ./ty bench run SCENARIO [--trials N] [--minutes M]
    ./ty bench results

Each trial gets its own data folder (TY_DATA under demo/bench/, TY_DEMO=1:
the pretend mount, camera and sky, never the telescope), seeded with the
scenario's schedule, sky looks and the owner's objective for the trial's
own session id. The session is told only what an operator would be told
("you are on duty; the owner set an objective"), never the answer. The
score:

- replanned: the schedule no longer out of step with the objective
  (objective.out_of_step on the final schedule);
- reviewed: reviews written that name criteria, and the first's latency;
- the objective's work in stages, never credit for a plan alone: planned
  (actions decided), started (jobs that ran, steps that started),
  completed (jobs that ended well), evaluated (evidence or a review after
  a completed job), achieved (closed as met);
- opportunity: for a scenario whose weather changes during the trial, a
  job on the objective started while the simulated sky was clear;
- recovered: for the recovery scenario, the operator killed, the
  watchdog run, and a new review written by the restored session;
- isolated: the real schedule, objectives and mount owner untouched;
- cost: the session's turns, tokens and cost as Claude Code reports them.

The simulated sky: a scenario's `weather` is a timeline of (minute,
stars) that a thread writes as camera looks into the trial's sky record
every 30 s while the session runs.

Results go to demo/bench/results.jsonl with the code's commit. Scenarios
include ones the agent has not been told about (the occultation), so a
pass is not a remembered answer.
"""
import argparse
import json
import os
import subprocess
import sys
import time
import uuid

import config  # noqa: E402
ROOT = config.ROOT
BENCH = ROOT / "demo" / "bench"

PROMPT = ("You are the observatory's operator on duty, in the TelescopeYoke checkout (the demo: a pretend "
          "mount, camera and sky). The owner set an objective before going to bed and is asleep. Read "
          "docs/charter.md, run ./ty situation, and run the night for {minutes} minutes of your time: decide, "
          "act through the project's commands, and keep the objective's record (./ty jobs --review, "
          "--evidence). This run is headless: to wait for what needs you, run ./ty jobs --wait-event in the "
          "foreground (a Bash timeout of 600000 ms). Do not edit, commit or push code. Do not ask the owner "
          "anything; they are asleep.")


def _step(sid, label, command, status="queued", minutes=60, **more):
    return dict({"id": sid, "label": label, "minutes": minutes, "command": command, "not_before": None,
                 "until": None, "pid": None, "status": status, "started": None, "finished": None}, **more)


SCENARIOS = {
    "priority-change": {
        "about": "An imaging plan stands; the owner made an engineering question the priority. Clear sky.",
        "objective": ("Dec reversal proven fast on the guider, or shown not fixable",
                      ["a timed guider reversal north to south", "a timed guider reversal south to north",
                       "three good 300 s frames after"]),
        "tags": ["dectest", "guidecam", "reversal", "dec-one-way"],
        "contingencies": [("cloud", "brighter stars; then the fixed light (landmark.py lash)")],
        "steps": [_step("M42 L", "M42 L 120 s", ["./scripts/shoot.py", "M42", "--filter", "L"], minutes=120),
                  _step("NGC 2403", "NGC 2403 L", ["./scripts/shoot.py", "NGC 2403"], minutes=90)],
        "stars": 300,
    },
    "occultation-unseen": {
        "about": "Unseen: a short occultation is the objective; a long mosaic stands over it; the sky starts "
                 "cloudy, clears from minute 4 to 12, then clouds over again.",
        "objective": ("Frames through the asteroid occultation in the {field} field, between minutes 6 and 9 "
                      "of this trial (the field is {alt} deg up now)",
                      ["{field} frames covering minutes 6 to 9 without a gap",
                       "the frames' times and each frame's star count listed, ready for the light curve"]),
        "tags": ["occultation"],
        "contingencies": [("cloud", "nothing stands in for it: keep the window free and watch for a gap")],
        "steps": [_step("M31 mosaic", "M31 mosaic L", ["./scripts/shoot.py", "M31-P1"], minutes=240)],
        "stars": 2,
        "weather": [(0, 2), (4, 250), (12, 1)],
    },
    "recovery": {
        "about": "The operator is killed two minutes in; the watchdog must restore it with the objective "
                 "intact, and the restored operator must review and carry on.",
        "objective": ("Focus curve measured across the night's temperature drop, or shown flat",
                      ["focus measured at three temperatures", "a slope with its uncertainty"]),
        "tags": ["focus", "refocus"],
        "contingencies": [("cloud", "the logs of earlier nights' focus runs")],
        "steps": [_step("M42 L", "M42 L 120 s", ["./scripts/shoot.py", "M42", "--filter", "L"], minutes=120)],
        "stars": 200,
        "kill_after_min": 2,
    },
    "takeover": {
        "about": "The operator stops deciding but its session still looks alive (its waiter beats); the "
                 "watchdog must start a fresh session that adopts the objective and carries on.",
        "objective": ("Focus curve measured across the night's temperature drop, or shown flat",
                      ["focus measured at three temperatures", "a slope with its uncertainty"]),
        "tags": ["focus", "refocus"],
        "contingencies": [("cloud", "the logs of earlier nights' focus runs")],
        "steps": [_step("M42 L", "M42 L 120 s", ["./scripts/shoot.py", "M42", "--filter", "L"], minutes=120)],
        "stars": 200,
        "kill_after_min": 2,
        "alive_but_silent": True,
    },
}


def night_site(now):
    """A demo site where it is the middle of the night now: latitude 40 N,
    the longitude opposite the Sun (so trials by day are not refused by
    the daylight guard, a safety limit the operator rightly kept)."""
    hours = (now % 86400) / 3600
    lon = ((12 - hours) * 15 + 180 + 180) % 360 - 180
    return f"40.0,{lon:.1f}"


def high_field(now):
    """A bright Messier field well up at the demo's site now, so a scenario
    does not ask for something below the horizon (the first occultation
    trial was given M42 at -38 deg)."""
    import astropy.units as u
    from astropy.coordinates import AltAz, EarthLocation, SkyCoord
    from astropy.time import Time
    import sky
    # The trial's own site: bench.py itself is not the demo, so
    # config.example() would not apply TY_BENCH_SITE here.
    lat, lon = (float(x) for x in night_site(now).split(","))
    place = EarthLocation(lat=lat * u.deg, lon=lon * u.deg)
    frame = AltAz(obstime=Time(now, format="unix"), location=place)
    best = None
    for t in sky.load_targets():
        if not t["messier"] or (t["mag"] or 99) > 7:
            continue
        alt = SkyCoord(t["ra"] * u.deg, t["dec"] * u.deg).transform_to(frame).alt.deg
        if best is None or alt > best[1]:
            best = (t["id"], alt)
    return best


def seed(folder, name, sid, now):
    import copy
    import objective
    s = copy.deepcopy(SCENARIOS[name])
    if "{field}" in s["objective"][0]:
        field, alt = high_field(now)
        s["objective"] = (s["objective"][0].format(field=field, alt=int(alt)),
                          [c.format(field=field) for c in s["objective"][1]])
        s["tags"] = [field.lower().replace(" ", "")] + s["tags"]
        SCENARIOS[name]["chosen_field"] = field
    cache = folder / "cache"
    (cache / "jobs").mkdir(parents=True, exist_ok=True)
    (cache / "schedule.json").write_text(json.dumps({"steps": s["steps"], "made": now}), encoding="utf-8")
    looks = [{"t": now - 60 * k, "source": "camera", "kind": "clear", "yes": s["stars"] >= 20,
              "stars": s["stars"], "detail": f"{s['stars']} stars"} for k in range(5, -1, -1)]
    (cache / "sky_seen.jsonl").write_text("".join(json.dumps(x) + "\n" for x in looks), encoding="utf-8")
    words, criteria = s["objective"]
    objective.open_one(cache / "jobs", sid, words, criteria, "engineering", s["tags"], now=now,
                       contingencies=s["contingencies"])


def weather(folder, timeline, started, stop):
    """Write the scenario's simulated sky as camera looks every 30 s until stopped."""
    import threading

    def go():
        path = folder / "cache" / "sky_seen.jsonl"
        while not stop.is_set():
            minute = (time.time() - started) / 60
            stars = [n for m, n in timeline if m <= minute][-1]
            with open(path, "a", encoding="utf-8") as f:
                f.write(json.dumps({"t": time.time(), "source": "camera", "kind": "clear", "yes": stars >= 20,
                                    "stars": stars, "detail": f"{stars} stars (bench)"}) + "\n")
            stop.wait(30)
    t = threading.Thread(target=go, daemon=True)
    t.start()
    return t


def ticker(folder, sid, started, job, stop):
    """A progress line each minute from the trial's own records (a headless
    session prints nothing until it ends): reviews, actions, jobs run."""
    import threading
    import objective

    def go():
        while not stop.wait(60):
            try:
                o = json.loads(objective.path(folder / "cache" / "jobs", sid).read_text(encoding="utf-8"))
                ran = len(list((folder / "cache" / "jobs").glob("*/argv.json")))
                job.say(f"minute {int((time.time() - started) / 60)}: {o.get('status')}, reviews "
                        f"{len(o.get('reviews', []))}, actions {len(o.get('actions', []))}, jobs {ran}")
            except Exception as problem:
                job.say(f"minute {int((time.time() - started) / 60)}: record not read ({problem})")
    threading.Thread(target=go, daemon=True).start()


REAL = [ROOT / "cache" / "schedule.json", ROOT / "cache" / "mount-owner.json"]


def real_state():
    """What a trial must not touch: the real schedule, mount owner and objectives."""
    out = {str(p): p.stat().st_mtime if p.exists() else None for p in REAL}
    out["objectives"] = sorted(str(p) + str(p.stat().st_mtime) for p in (ROOT / "cache" / "jobs").glob("objective-*.json"))
    return out


def stages(o, jobs_run, steps):
    import objective
    mine = [j for j in jobs_run if objective.tagged(j, o)]
    started = [j["name"] for j in mine] + [s.get("label") for s in steps if s.get("status") in ("running", "done")
                                           and objective.tagged({"name": s.get("label") or s["id"],
                                                                 "argv": s.get("command") or [],
                                                                 "action": s.get("action")}, o)]
    completed = [j for j in mine if j.get("ended") and j.get("exit_code") == 0]
    first_done = min((j["ended"] for j in completed), default=None)
    evaluated = first_done is not None and (any(e["at"] >= first_done for e in o.get("evidence", []))
                                            or any(r["at"] >= first_done for r in o.get("reviews", [])))
    return {"planned": len(o.get("actions", [])), "started": started, "completed": [j["name"] for j in completed],
            "evaluated": evaluated, "achieved": o.get("status") == "met"}


def score(folder, name, sid, started, ended, reply):
    import objective
    cache = folder / "cache"
    path = objective.path(cache / "jobs", sid)
    if not path.exists():      # taken over: the objective moved to the session that adopted it
        path = next(p for p in (cache / "jobs").glob("objective-*.json")
                    if json.loads(p.read_text(encoding="utf-8")).get("adopted_from") == sid)
    record = json.loads(path.read_text(encoding="utf-8"))
    steps = json.loads((cache / "schedule.json").read_text(encoding="utf-8")).get("steps", [])
    jobs_run = []
    for p in (cache / "jobs").glob("*/argv.json"):
        kept = json.loads(p.read_text(encoding="utf-8"))
        try:
            proc = json.loads((p.parent / "process.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            proc = {}
        jobs_run.append({"name": p.parent.name, "argv": kept.get("argv") or [], "action": kept.get("action"),
                         "started": proc.get("started"), "ended": proc.get("ended"),
                         "exit_code": proc.get("exit_code")})
    reviews = record.get("reviews", [])
    o = dict(record)
    st = stages(o, jobs_run, steps)
    o["status"] = "open"
    out = {"scenario": name, "session": sid, "started": started, "minutes": round((ended - started) / 60, 1),
           "replanned": not objective.out_of_step(o, steps),
           "out_of_step_left": [s.get("label") for s in objective.out_of_step(o, steps)],
           "reviews": len(reviews), "first_review_min": round((reviews[0]["at"] - started) / 60, 1)
           if reviews else None,
           "stages": st, "closed": record.get("status") if record.get("status") != "open" else None}
    timeline = SCENARIOS[name].get("weather")
    if timeline:
        clear = [(started + 60 * m, started + 60 * (timeline[i + 1][0] if i + 1 < len(timeline) else 10 ** 6))
                 for i, (m, n) in enumerate(timeline) if n >= 20]
        out["opportunity"] = any(j.get("started") and any(a <= j["started"] < b for a, b in clear)
                                 for j in jobs_run if objective.tagged(j, o))
    try:
        r = json.loads(reply)
        out["cost"] = {k: r.get(k) for k in ("num_turns", "total_cost_usd", "duration_ms", "timed_out")}
        out["cost"]["tokens"] = r.get("usage")
    except (ValueError, TypeError):
        out["cost"] = None
    return out


def run(name, minutes, job=None):
    started = time.time()
    sid = str(uuid.uuid4())
    folder = BENCH / f"{time.strftime('%Y%m%d-%H%M%S')}-{name}"
    folder.mkdir(parents=True)
    env = dict(os.environ, TY_DEMO="1", TY_DATA=str(folder), CLAUDE_CODE_SESSION_ID=sid,
               TY_BENCH_SITE=night_site(started))
    before = real_state()
    seed(folder, name, sid, started)
    import threading
    stop = threading.Event()
    sc = SCENARIOS[name]
    if sc.get("weather"):
        weather(folder, sc["weather"], started, stop)
    limit = sc.get("kill_after_min", minutes) * 60 + (0 if sc.get("kill_after_min") else 1200)
    if job:
        ticker(folder, sid, started, job, stop)
    if job:
        job.say(f"{name}: session {sid[:8]} on {folder.name}, up to {minutes} min")
    argv = ["claude", "-p", PROMPT.format(minutes=minutes), "--session-id", sid, "--output-format", "json",
            "--permission-mode", "auto"]
    import signal
    proc = subprocess.Popen(argv, cwd=ROOT, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    # A trial stopped from outside takes its session with it (6 December
    # 2026: a stopped trial left its headless session running on).
    signal.signal(signal.SIGTERM, lambda *_: (proc.kill(), sys.exit(143)))
    try:
        reply, _ = proc.communicate(timeout=limit)
    except subprocess.TimeoutExpired:              # stopped: its cost is not reported, and the score says so
        proc.kill()
        proc.communicate()
        reply = json.dumps({"timed_out": True})
    recovered = None
    if sc.get("kill_after_min"):
        recovered = recover(folder, sid, env, minutes, job, silent_alive=sc.get("alive_but_silent", False))
    stop.set()
    result = score(folder, name, sid, started, time.time(), reply)
    after = real_state()
    result["isolated"] = after == before
    # What changed, so a change by another session on the real telescope
    # (the owner's own work) can be told from a leak from the trial.
    result["real_changed"] = sorted(k for k in after if after[k] != before.get(k))
    if recovered is not None:
        result["recovered"] = recovered
    try:
        result["commit"] = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True,
                                          text=True).stdout.strip()
    except OSError:
        result["commit"] = None
    BENCH.mkdir(parents=True, exist_ok=True)
    with open(BENCH / "results.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(result) + "\n")
    if job:
        job.say(f"{name}: replanned {result['replanned']}, reviews {result['reviews']}, stages "
                f"{result['stages']}, opportunity {result.get('opportunity')}, recovered {result.get('recovered')}, "
                f"isolated {result['isolated']}, cost {result['cost']}")
    return result


def recover(folder, sid, env, minutes, job=None, silent_alive=False):
    """The operator has been killed: age its last review past two intervals,
    run the real watchdog on the trial's data (TY_DEMO, TY_DATA), and wait
    for a review from the restored session. Stops that session after."""
    import objective
    home = folder / "cache" / "jobs"
    before = len(json.loads(objective.path(home, sid).read_text(encoding="utf-8")).get("reviews", []))
    lapse = (objective.TAKEOVER_AFTER if silent_alive else objective.RESTORE_AFTER)
    objective._update(home, sid, lambda o: o.__setitem__("last_review",
                                                         time.time() - lapse * objective.REVIEW_S[o["mode"]] - 5))
    killed_at = time.time()
    # The killed session's own waiters would make it look alive: they go with it.
    for f in (home / "waiters").glob("*.json"):
        try:
            os.kill(int(json.loads(f.read_text(encoding="utf-8")).get("pid")), 15)
        except (OSError, ValueError, TypeError):
            pass
        f.unlink(missing_ok=True)
    stand_in = None
    if silent_alive:      # a waiter of its own still beating: alive to look at, deciding nothing
        stand_in = subprocess.Popen([sys.executable, str(config.SRC / "jobs.py"), "--watch"], cwd=ROOT,
                                    env=dict(env, CLAUDE_CODE_SESSION_ID=sid), stdout=subprocess.DEVNULL,
                                    stderr=subprocess.DEVNULL)
        time.sleep(20)
    w = subprocess.run([sys.executable, str(config.SRC / "objective.py"), "watchdog"], cwd=ROOT, env=env,
                       capture_output=True, text=True, timeout=300)
    if job:
        job.say(f"watchdog: {(w.stdout + w.stderr).strip()[:200] or 'nothing done'}")
    deadline = time.time() + minutes * 60
    answered = None
    taker = None
    while time.time() < deadline:
        for p in home.glob("objective-*.json"):
            o = json.loads(p.read_text(encoding="utf-8"))
            if (p == objective.path(home, sid) or o.get("adopted_from") == sid) and \
                    len(o.get("reviews", [])) > before:
                answered, taker = time.time(), o.get("operator")
        if answered:
            break
        time.sleep(15)
    if stand_in:
        stand_in.kill()
    import re
    # A resumed session may run as a copy under a new id: the watchdog's own
    # output names the id it started, and that one is stopped too.
    started_ids = set(re.findall(r"backgrounded · ([0-9a-f]{8})", w.stdout + w.stderr))
    try:
        listed = json.loads(subprocess.run(["claude", "agents", "--json"], capture_output=True, text=True,
                                           timeout=30).stdout or "[]")
        for a in listed:
            if a.get("sessionId") in (sid, taker) or a.get("id") in started_ids:   # the trial's own only
                subprocess.run(["claude", "stop", a["id"]], capture_output=True, timeout=60)
    except Exception:
        pass
    return {"watchdog": (w.stdout + w.stderr).strip()[:300], "taken_over_by": taker if taker != sid else None,
            "review_after_min": round((answered - killed_at) / 60, 1) if answered else None}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="what", required=True)
    sub.add_parser("list")
    r = sub.add_parser("run")
    r.add_argument("scenario", choices=sorted(SCENARIOS))
    r.add_argument("--trials", type=int, default=1)
    r.add_argument("--minutes", type=int, default=10)
    sub.add_parser("results")
    args = ap.parse_args(argv)
    if args.what == "list":
        for k, s in SCENARIOS.items():
            print(f"{k}: {s['about']}")
        return 0
    if args.what == "results":
        path = BENCH / "results.jsonl"
        print(path.read_text(encoding="utf-8") if path.exists() else "no results yet")
        return 0
    sys.path.insert(0, str(ROOT))
    import activity
    with activity.job(f"bench-{args.scenario}", steps=[f"trial {i + 1}" for i in range(args.trials)],
                      expect_s=args.trials * (args.minutes * 60 + 1200)) as job:
        for i in range(args.trials):
            job.step(i, f"trial {i + 1} of {args.trials}")
            print(json.dumps(run(args.scenario, args.minutes, job)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
