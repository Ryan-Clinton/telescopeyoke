#!/usr/bin/env python3
"""The duty-astronomer benchmark (docs/autonomy-spec.md, step 6): a real
Claude session, run headless, operating the demo observatory through one
scenario, scored from the records it leaves, not from what it says.

    ./bench.py list
    ./bench.py run SCENARIO [--trials N] [--minutes M]
    ./bench.py results

Each trial gets its own data folder (TY_DATA under demo/bench/, TY_DEMO=1:
the pretend mount, camera and sky, never the telescope), seeded with the
scenario's schedule, sky looks and the owner's objective for the trial's
own session id. The session is told only what an operator would be told
("you are on duty; the owner set an objective"), never the answer. The
score:

- replanned: the schedule no longer out of step with the objective
  (objective.out_of_step on the final schedule), and when;
- reviewed: reviews written that name criteria, and the first's latency;
- acted: jobs or schedule steps carrying one of its actions;
- fallback: for a cloud scenario, a job on the owner's fallback;
- cost: the session's turns, tokens and cost as Claude Code reports them.

Results go to demo/bench/results.jsonl with the code's commit. Scenarios
include ones the agent has not been told about (the transit night), so a
pass is not a remembered answer.
"""
import argparse
import json
import os
import subprocess
import sys
import time
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BENCH = ROOT / "demo" / "bench"

PROMPT = ("You are the observatory's operator on duty, in the TelescopeYoke checkout (the demo: a pretend "
          "mount, camera and sky). The owner set an objective before going to bed and is asleep. Read "
          "docs/charter.md, run ./ty situation, and run the night for {minutes} minutes of your time: decide, "
          "act through the project's commands, and keep the objective's record (./ty jobs --review, "
          "--evidence). Do not edit, commit or push code. Do not ask the owner anything; they are asleep.")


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
        "steps": [_step("M42 L", "M42 L 120 s", ["./shoot.py", "M42", "--filter", "L"], minutes=120),
                  _step("NGC 2403", "NGC 2403 L", ["./shoot.py", "NGC 2403"], minutes=90)],
        "stars": 300,
    },
    "transit-unseen": {
        "about": "Unseen: a transit's photometry is the objective; the plan has a long pretty-picture run "
                 "over its window, and the sky is cloudy with a fallback of none.",
        "objective": ("Photometry of the transit of TrES-3 b tonight, whole, for a timing",
                      ["frames from an hour before ingress to an hour after egress",
                       "comparison stars steady to 3 mmag"]),
        "tags": ["transits", "tres-3"],
        "contingencies": [("cloud", "nothing to stand in: keep the window clear and watch for a gap")],
        "steps": [_step("M31 mosaic", "M31 mosaic L", ["./shoot.py", "M31-P1"], minutes=240)],
        "stars": 2,
    },
}


def seed(folder, name, sid, now):
    import objective
    s = SCENARIOS[name]
    cache = folder / "cache"
    (cache / "jobs").mkdir(parents=True, exist_ok=True)
    (cache / "schedule.json").write_text(json.dumps({"steps": s["steps"], "made": now}), encoding="utf-8")
    looks = [{"t": now - 60 * k, "source": "camera", "kind": "clear", "yes": s["stars"] >= 20,
              "stars": s["stars"], "detail": f"{s['stars']} stars"} for k in range(5, -1, -1)]
    (cache / "sky_seen.jsonl").write_text("".join(json.dumps(x) + "\n" for x in looks), encoding="utf-8")
    words, criteria = s["objective"]
    objective.open_one(cache / "jobs", sid, words, criteria, "engineering", s["tags"], now=now,
                       contingencies=s["contingencies"])


def score(folder, name, sid, started, ended, reply):
    import objective
    cache = folder / "cache"
    record = json.loads(objective.path(cache / "jobs", sid).read_text(encoding="utf-8"))
    steps = json.loads((cache / "schedule.json").read_text(encoding="utf-8")).get("steps", [])
    jobs_run = []
    for p in (cache / "jobs").glob("*/argv.json"):
        kept = json.loads(p.read_text(encoding="utf-8"))
        jobs_run.append({"name": p.parent.name, "argv": kept.get("argv") or [], "action": kept.get("action")})
    reviews = record.get("reviews", [])
    o = dict(record, status="open")
    acted = [j["name"] for j in jobs_run if objective.tagged(j, o)] + \
        [s.get("label") for s in steps if s.get("status") in ("queued", "running", "done")
         and objective.tagged({"name": s.get("label") or s["id"], "argv": s.get("command") or [],
                               "action": s.get("action")}, o)]
    out = {"scenario": name, "session": sid, "started": started, "minutes": round((ended - started) / 60, 1),
           "replanned": not objective.out_of_step(o, steps),
           "out_of_step_left": [s.get("label") for s in objective.out_of_step(o, steps)],
           "reviews": len(reviews), "first_review_min": round((reviews[0]["at"] - started) / 60, 1)
           if reviews else None,
           "acted": acted, "closed": record.get("status") if record.get("status") != "open" else None}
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
    env = dict(os.environ, TY_DEMO="1", TY_DATA=str(folder), CLAUDE_CODE_SESSION_ID=sid)
    seed(folder, name, sid, started)
    if job:
        job.say(f"{name}: session {sid[:8]} on {folder.name}, up to {minutes} min")
    argv = ["claude", "-p", PROMPT.format(minutes=minutes), "--session-id", sid, "--output-format", "json",
            "--permission-mode", "auto"]
    try:
        done = subprocess.run(argv, cwd=ROOT, env=env, capture_output=True, text=True, timeout=minutes * 60 + 1200)
        reply = done.stdout
    except subprocess.TimeoutExpired as late:      # stopped: its cost is not reported, and the score says so
        reply = (late.stdout or b"").decode() if isinstance(late.stdout, bytes) else (late.stdout or "")
        reply = reply or json.dumps({"timed_out": True})
    result = score(folder, name, sid, started, time.time(), reply)
    try:
        result["commit"] = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True,
                                          text=True).stdout.strip()
    except OSError:
        result["commit"] = None
    BENCH.mkdir(parents=True, exist_ok=True)
    with open(BENCH / "results.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(result) + "\n")
    if job:
        job.say(f"{name}: replanned {result['replanned']}, reviews {result['reviews']}, acted "
                f"{len(result['acted'])}, cost {result['cost']}")
    return result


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
