"""The owner's objective for a session, kept on disk and supervised (6 December
2026). On the night of 5-6 December the owner's first priority (the Dec
reversal proven or shown not fixable) went unworked for two clear hours
while an imaging run, healthy, raised no event: the jobs monitor watched
processes, not the objective. This is the supervisory layer over it.

    ./ty jobs --objective "WORDS" --criteria "C1" "C2" ... [--mode MODE] [--tag WORD ...]
    ./ty jobs --evidence "WHAT WAS MEASURED"        a result towards it, kept with the time
    ./ty jobs --review "ASSESSMENT" --next "STEP"   the agent's reassessment: clears a review due
    ./ty jobs --objective-close met|blocked|set-aside "WHY"

While an objective is open, jobs.open_events adds:

- review due: REVIEW_S[mode] after the last review (or the objective's
  start), whatever the jobs are doing. Cleared only by --review with an
  assessment and a next step, never by --ack: a healthy process is not a
  review (MON-03, MON-09).
- clear sky, objective open: the camera's latest look shows stars (20 or
  more) and no running job carries one of the objective's tags (MON-01,
  MON-10). Repeats each review interval while true.
- a finished job that carries a tag: its end wakes the agent even when it
  succeeded (MON-02).
- cloud, contingency due: the camera's looks have shown no clear sky for
  CLOUD_S and no tagged job is running, while the owner gave a fallback for
  cloud (--contingency cloud "WHAT"): the fallback is named on the event
  and repeats each review interval until a tagged job runs or the sky
  clears. The owner's alternatives are kept with the objective, not left
  in the conversation (6 December 2026: the alarm LED, given for cloud
  before bed, was not used when cloud came at 05:00).
- monitoring fault: the objective record cannot be read (MON-04).

Every event carries the objective's words, criteria and newest evidence, so
the agent reads them on each wake-up after any compaction or handover
(MON-08). Modes and their longest interval between reviews: motion 120 s,
engineering 300 s, waiting 300 s, observing 900 s, processing 1800 s.
"""
import json
import time
from pathlib import Path

REVIEW_S = {"motion": 120, "engineering": 300, "waiting": 300, "observing": 900, "processing": 1800}
CLEAR_STARS = 20          # the camera's stars for a clear look (AGENTS.md: 20 or more clear)
SKY_FRESH_S = 900         # a camera look older than this says nothing about the sky now
CLOSINGS = ("met", "blocked", "set-aside")
CLOUD_S = 600             # seconds of camera looks with no clear sky before the cloud fallback is due
CONDITIONS = ("cloud", "clear", "failure")


def path(home, sid):
    return Path(home) / f"objective-{sid or 'owner'}.json"


def load(home, sid):
    """The open objective, or None. A record that cannot be read raises:
    the caller turns that into a monitoring fault, never into silence."""
    p = path(home, sid)
    if not p.exists():
        return None
    o = json.loads(p.read_text(encoding="utf-8"))
    return o if o.get("status") == "open" else None


def _write(home, sid, o):
    import records
    Path(home).mkdir(parents=True, exist_ok=True)
    records.write(path(home, sid), o)


def open_one(home, sid, words, criteria, mode="engineering", tags=(), now=None, contingencies=()):
    if mode not in REVIEW_S:
        raise SystemExit(f"--mode is one of {', '.join(REVIEW_S)}")
    now = now or time.time()
    o = {"status": "open", "words": words, "criteria": list(criteria), "mode": mode,
         "tags": [t.lower() for t in tags], "opened": now, "last_review": now, "reviews": [], "evidence": [],
         "contingencies": [{"when": w, "do": d} for w, d in contingencies]}
    for c in o["contingencies"]:
        if c["when"] not in CONDITIONS:
            raise SystemExit(f"a contingency's condition is one of {', '.join(CONDITIONS)}")
    _write(home, sid, o)
    return o


def evidence(home, sid, words, now=None):
    o = load(home, sid)
    if o is None:
        raise SystemExit("no open objective")
    o["evidence"].append({"at": now or time.time(), "words": words})
    _write(home, sid, o)
    return o


def review(home, sid, assessment, next_step, mode=None, now=None):
    """The agent's reassessment. Both parts are needed and must say
    something: a bare 'all fine' is refused."""
    o = load(home, sid)
    if o is None:
        raise SystemExit("no open objective")
    if len(assessment.split()) < 6 or len(next_step.split()) < 3:
        raise SystemExit("a review says what the evidence shows against the criteria (6 words or more) and the "
                         "next step towards them (3 or more)")
    now = now or time.time()
    o["reviews"].append({"at": now, "assessment": assessment, "next": next_step})
    o["last_review"] = now
    if mode:
        if mode not in REVIEW_S:
            raise SystemExit(f"--mode is one of {', '.join(REVIEW_S)}")
        o["mode"] = mode
    _write(home, sid, o)
    return o


def close(home, sid, how, why, now=None):
    if how not in CLOSINGS:
        raise SystemExit(f"closed as one of {', '.join(CLOSINGS)}")
    o = load(home, sid)
    if o is None:
        raise SystemExit("no open objective")
    o.update(status=how, closed=now or time.time(), closed_why=why)
    _write(home, sid, o)
    return o


def brief(o):
    """The objective as the agent must read it on every wake-up."""
    lines = [f"OBJECTIVE ({o['mode']}): {o['words']}"]
    lines += [f"  criterion: {c}" for c in o["criteria"]]
    lines += [f"  if {c['when']}: {c['do']}" for c in o.get("contingencies", [])]
    for e in o["evidence"][-3:]:
        lines.append(f"  evidence {time.strftime('%H:%M', time.gmtime(e['at']))}: {e['words']}")
    if not o["evidence"]:
        lines.append("  evidence: none yet")
    if o["reviews"]:
        r = o["reviews"][-1]
        lines.append(f"  last review {time.strftime('%H:%M', time.gmtime(r['at']))}: {r['assessment']} "
                     f"Next: {r['next']}")
    return "\n".join(lines)


def tagged(job, o):
    text = f"{job.get('name', '')} {' '.join(job.get('argv') or [])}".lower()
    return any(t in text for t in o["tags"])


def sky_clear(seen, now):
    """True, False or None (no fresh camera look) from the sky record's rows."""
    looks = [r for r in seen if r.get("source") == "camera" and r.get("kind") == "clear" and now - r["t"] < SKY_FRESH_S]
    if not looks:
        return None
    return (looks[-1].get("stars") or 0) >= CLEAR_STARS


def clouded_since(seen, now):
    """How long the camera's looks have shown no clear sky (seconds), or 0
    when the newest fresh look is clear or there is none."""
    looks = [r for r in seen if r.get("source") == "camera" and r.get("kind") == "clear"]
    if not looks or now - looks[-1]["t"] > SKY_FRESH_S or (looks[-1].get("stars") or 0) >= CLEAR_STARS:
        return 0
    start = looks[-1]["t"]
    for r in reversed(looks):
        if (r.get("stars") or 0) >= CLEAR_STARS:
            break
        start = r["t"]
    return now - start


def events(o, listing, seen, now=None):
    """The supervisory events for an open objective `o`."""
    now = now or time.time()
    every = REVIEW_S[o["mode"]]
    out = []
    due = o["last_review"] + every
    if now >= due:
        out.append({"id": f"objective:review:{int(due)}", "kind": "review due", "name": "objective",
                    "words": f"no review for {int((now - o['last_review']) / 60)} min ({o['mode']}: every "
                             f"{every // 60} min). Reassess the evidence against the criteria; "
                             f"./ty jobs --review ASSESSMENT --next STEP\n{brief(o)}",
                    "wake": True, "at": due, "objective": True})
    working = [j for j in listing if j["phase"] == "running" and tagged(j, o)]
    if sky_clear(seen, now) and not working:
        slot = int(now // every)
        busy = [j["name"] for j in listing if j["phase"] == "running" and j["kind"] in ("finite", "remote")]
        out.append({"id": f"objective:clear:{slot}", "kind": "clear sky, objective idle", "name": "objective",
                    "words": "the camera sees a clear sky and no running job works on the objective"
                             + (f" (running instead: {', '.join(busy)})" if busy else "") + f"\n{brief(o)}",
                    "wake": True, "at": now, "objective": True})
    fallback = [c for c in o.get("contingencies", []) if c["when"] == "cloud"]
    if fallback and not working and clouded_since(seen, now) >= CLOUD_S:
        slot = int(now // every)
        out.append({"id": f"objective:cloud:{slot}", "kind": "cloud, contingency due", "name": "objective",
                    "words": f"no clear sky for {int(clouded_since(seen, now) / 60)} min and nothing works on the "
                             "objective; the owner's fallback for cloud: "
                             + "; ".join(c["do"] for c in fallback) + f"\n{brief(o)}",
                    "wake": True, "at": now, "objective": True})
    for j in listing:
        if j["phase"] == "done" and tagged(j, o) and (j.get("ended") or 0) >= o["opened"]:
            out.append({"id": f"{j['id']}:objective-done", "job": j["id"], "kind": "objective step done",
                        "name": j["name"], "words": f"finished: read its result against the criteria\n{brief(o)}",
                        "wake": True, "at": j.get("ended") or now, "objective": True})
    return out
