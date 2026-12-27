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
- next step not taken: a review's next step, and one review interval later
  no job sharing one of that step's own words (a command, a mode: four
  letters or more) has run or ended, and no evidence naming one was added:
  another tagged job is not the promised one.
  A review is a decision; this checks it became an action.
- schedule out of step: while the objective is open, the schedule's
  running step or its next queued one does nothing for it (none of the
  objective's tags), and no review has let that step go ahead (--allow
  ID). The schedule is to say the current plan, not the evening's: the
  agent defers, skips or moves the step (schedule.py defer, skip, move)
  and puts the objective's work in, or lets it run on purpose in a review
  (6 December 2026: two hours of OIII left next in line after the owner
  made the Dec the night's priority).
- time running short: the dark, clear minutes the forecast centres give
  (the most hopeful of them, so it is never a false alarm from one gloomy
  model) are fewer than the minutes of the objective's sky work still
  queued (its steps; a step marked "sky": false, such as analysis or a
  fixed light, does not count). Clear sky is the scarce thing: say what
  to drop or move.
- sky unobserved: no camera look in SKY_FRESH_S, so clear, cloud and the
  fallback cannot be judged; once each interval.
- monitoring fault: the objective record cannot be read (MON-04).

A review names the criteria it judges by number (C1, C2...; `brief` numbers
them) or says "none": length alone is not a review. Nothing here asks the
owner's leave for anything: the agent opens, works, reviews and closes the
objective itself; the record only keeps the owner's words in front of it
and checks that decisions become actions. Opening one while another is
open is refused (close it first, with why); closing as met needs evidence
recorded; blocked or set aside needs the reason in a sentence.

The watchdog (`./ty objective watchdog`, from the ty-watchdog timer each
minute) is the part that does not depend on the agent. Two intervals
without a review, and the operator session not alive (no waiter of its
own, not a live background session in `claude agents --json`): it resumes
that same session in the background (`claude --bg --resume SESSION
PROMPT`). Four intervals, with the operator alive but not deciding, or
resumed and still silent a whole interval after: a fresh background
session is started to take the objective over (`./ty jobs --adopt OLD`,
so there is never a second operator). At most three of these an hour, and
none for an hour after a usage or login refusal; the demo's TY_DEMO and
TY_DATA are named in the prompt and inherited. Three intervals: one message to the owner's phone per
lapse, as the last step. A closed objective is an intended end and is
never restored (MON-06).

Event IDs carry the session's key, so two sessions' objectives never
share an ack. Every change is made under the record's lock.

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


def _update(home, sid, how):
    """how(o) on the open objective, under the record's lock (SUP-10)."""
    import records
    def change(o):
        if o.get("status") != "open":
            raise SystemExit("no open objective")
        how(o)
    return records.change(path(home, sid), change, empty={})[0]


def key(sid):
    return (sid or "owner")[:8]


def open_one(home, sid, words, criteria, mode="engineering", tags=(), now=None, contingencies=()):
    if mode not in REVIEW_S:
        raise SystemExit(f"--mode is one of {', '.join(REVIEW_S)}")
    now = now or time.time()
    o = {"status": "open", "words": words, "criteria": list(criteria), "mode": mode,
         "tags": [t.lower() for t in tags], "opened": now, "last_review": now, "reviews": [], "evidence": [],
         "contingencies": [{"when": w, "do": d} for w, d in contingencies], "key": key(sid),
         "operator": sid}
    for c in o["contingencies"]:
        if c["when"] not in CONDITIONS:
            raise SystemExit(f"a contingency's condition is one of {', '.join(CONDITIONS)}")
    import records
    Path(home).mkdir(parents=True, exist_ok=True)

    def put(record):           # the check and the write under one lock (a broken record is replaced)
        if record.get("status") == "open":
            raise SystemExit("an objective is open: close it first (./ty jobs --objective-close HOW WHY)")
        record.clear()
        record.update(o)
    try:
        return records.change(path(home, sid), put, empty={})[0]
    except ValueError:
        _write(home, sid, o)
        return o


def evidence(home, sid, words, now=None, action=None, real=False):
    """A result, for the criteria it names (C1, C2...); `real`: seen on the real equipment."""
    return _update(home, sid, lambda o: o["evidence"].append({"at": now or time.time(), "words": words,
                                                               "action": action, "real": real}))


def unproven(o):
    """The criteria no evidence names, or that ask for the real thing ("real" in
    their words) and have only evidence not marked as seen on it."""
    import re
    out = []
    for i, words in enumerate(o["criteria"], 1):
        rows = [e for e in o["evidence"] if f"C{i}" in re.findall(r"\bC\d+\b", e["words"])]
        if re.search(r"\breal\b", words, re.I):
            rows = [e for e in rows if e.get("real")]
        if not rows:
            out.append(f"C{i}")
    return out


def review(home, sid, assessment, next_step, mode=None, now=None, allow=()):
    """The agent's reassessment. Both parts are needed and must say
    something: a bare 'all fine' is refused."""
    import re
    if len(assessment.split()) < 6 or len(next_step.split()) < 3:
        raise SystemExit("a review says what the evidence shows against the criteria (6 words or more) and the "
                         "next step towards them (3 or more)")
    if not re.search(r"\bC\d+\b|\bnone\b", assessment):
        raise SystemExit("a review names the criteria it judges (C1, C2... as ./ty jobs shows them), or 'none' "
                         "when no criterion has moved")
    if mode and mode not in REVIEW_S:
        raise SystemExit(f"--mode is one of {', '.join(REVIEW_S)}")
    now = now or time.time()

    def add(o):
        # The next step becomes an action with an ID (A1, A2...): the jobs
        # (./ty bg --action A3, or [A3] in a schedule step's label) and the
        # evidence (--evidence ... --action A3) that carry it out name it.
        actions = o.setdefault("actions", [])
        aid = f"A{len(actions) + 1}"
        actions.append({"id": aid, "words": next_step, "at": now,
                        "criteria": sorted(set(re.findall(r"\bC\d+\b", assessment)))})
        o["reviews"].append({"at": now, "assessment": assessment, "next": next_step, "action": aid})
        o["last_review"] = now
        o["allowed"] = sorted(set(allow))     # an allow lasts to the next review: each review decides again
        if mode:
            o["mode"] = mode
    return _update(home, sid, add)


def close(home, sid, how, why, now=None):
    if how not in CLOSINGS:
        raise SystemExit(f"closed as one of {', '.join(CLOSINGS)}")
    if len(why.split()) < 6:
        raise SystemExit("say why in a sentence: what was shown, or what stands in the way")

    def shut(o):
        if how == "met" and not o["evidence"]:
            raise SystemExit("met with no evidence recorded: ./ty jobs --evidence WHAT first")
        if how == "met" and unproven(o):
            raise SystemExit(f"not met: no evidence for {', '.join(unproven(o))}. ./ty jobs --evidence \"C1: what was shown\" "
                             "(--real when seen on the real equipment, which a criterion that says real needs)")
        o.update(status=how, closed=now or time.time(), closed_why=why)
    return _update(home, sid, shut)


def brief(o):
    """The objective as the agent must read it on every wake-up."""
    lines = [f"OBJECTIVE ({o['mode']}): {o['words']}"]
    lines += [f"  C{i}: {c}" for i, c in enumerate(o["criteria"], 1)]
    lines += [f"  if {c['when']}: {c['do']}" for c in o.get("contingencies", [])]
    for e in o["evidence"][-3:]:
        lines.append(f"  evidence {time.strftime('%H:%M', time.gmtime(e['at']))}: {e['words']}")
    if not o["evidence"]:
        lines.append("  evidence: none yet")
    if o["reviews"]:
        r = o["reviews"][-1]
        lines.append(f"  last review {time.strftime('%H:%M', time.gmtime(r['at']))}: {r['assessment']} "
                     f"Next: {r.get('action', '')} {r['next']} (./ty bg NAME --action {r.get('action', 'A?')} -- ...)")
    return "\n".join(lines)


def action_of(job):
    """The objective action a job or schedule step carries: its record's
    `action`, or [A3] in its name or label."""
    import re
    if job.get("action"):
        return job["action"]
    m = re.search(r"\[(A\d+)\]", job.get("name") or job.get("label") or "")
    return m.group(1) if m else None


def tagged(job, o):
    """Whether a job works on the objective: it carries one of its actions,
    or one of its tags is a whole word of its name or command (not inside
    another word, SUP-06)."""
    import re
    if action_of(job) in {a["id"] for a in o.get("actions", [])}:
        return True
    words = set(re.findall(r"[a-z0-9_.-]+", f"{job.get('name', '')} {' '.join(job.get('argv') or [])}".lower()))
    words |= {w.removeprefix("./").removesuffix(".py") for w in words}
    text = f"{job.get('name', '')} {' '.join(job.get('argv') or [])}"
    if any(t in words or (" " in t and phrase(t).search(text)) for t in o["tags"]):
        return True
    return not o["tags"] and bool(targets(text) & targets(" ".join([o["words"], *o.get("criteria", [])])))


def phrase(tag):
    """A tag of several words as it may be written: "ic 405" is IC405 and IC-405 too, never IC 4051."""
    import re
    return re.compile(r"(?<![a-z0-9])" + r"[ _-]?".join(map(re.escape, tag.split())) + r"(?![a-z0-9])", re.I)


COMMON = {"then", "with", "after", "first", "next", "start", "again", "from", "that", "this", "into", "test",
          "tests", "step", "steps", "run", "runs", "until", "more", "once", "each", "both", "same", "check"}
CATALOGUES = r"(?:m|ngc|ic|sh2|sn|at|toi|wasp|hd|kic|ssy|xo|abell|barnard|vdb|ldn)"
NOT_NAMES = COMMON | {"star", "stars", "nebula", "galaxy", "cluster", "patrol", "transit", "wait", "ekos", "guided",
                      "unguided", "tonight", "night", "gain", "flats", "darks", "frames", "keep", "going"}


def targets(text):
    """The objects a text names: catalogue numbers, and its capitalised words. An objective given no tags is known
    by them (26 December 2026: "Flaming Star IC 405 Ha" was called out of step with an objective to image the
    Flaming Star (IC 405), four times, each answered by hand)."""
    import re
    numbers = re.findall(rf"(?<![A-Za-z0-9]){CATALOGUES}[ _-]?\d[\w]*", text, re.I)
    names = re.findall(r"(?<![A-Za-z0-9])[A-Z][a-z]{3,}", text)
    return {re.sub(r"[ _-]", "", n).lower() for n in numbers} | {n.lower() for n in names if n.lower() not in NOT_NAMES}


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


def step_words(words):
    import re
    return {w for w in re.findall(r"[a-z0-9_]+", words.lower()) if len(w) >= 4 and w not in COMMON}


def job_words(j):
    import re
    text = f"{j.get('name', '')} {' '.join(j.get('argv') or [])}".lower()
    return set(re.findall(r"[a-z0-9_]+", text))


def out_of_step(o, steps):
    """The schedule's steps that hold the night against the objective: the
    running one and every queued one that is not the objective's work and
    that no review let go ahead. Every queued step, not the first: the
    dispatcher may choose any of them (schedule.choose_step)."""
    look = [s for s in steps if s.get("status") in ("running", "queued")]
    return [s for s in look if s["id"] not in o.get("allowed", [])
            and not tagged({"name": s.get("label") or s["id"], "argv": s.get("command") or [],
                            "action": s.get("action")}, o)]


COVER_MIN = 30           # the forecast's cloud cover (%) under which an hour counts as clear (clouds.py)
DARK_SUN = -12           # the Sun's altitude below which an hour counts as dark enough for star work


def clear_minutes(centres, now, sun, hours=14):
    """{centre: dark clear minutes in the next `hours`} from the forecast
    centres' hourly cloud (feeds.weather_centres) and sun(t) -> altitude."""
    out = {}
    times = centres.get("time") or []
    for model, figures in centres.items():
        if model == "time":
            continue
        cover = figures.get("cloud_cover") or []
        total = 0.0
        for k, t in enumerate(times):
            if t + 3600 <= now or t > now + hours * 3600 or k >= len(cover) or cover[k] is None:
                continue
            if cover[k] < COVER_MIN and sun(t + 1800) < DARK_SUN:
                total += (min(t + 3600, now + hours * 3600) - max(t, now)) / 60
        out[model] = round(total)
    return out


def sky_work(o, steps):
    """Minutes of the objective's queued and running steps that need clear sky."""
    return round(sum(float(s.get("minutes") or 0) for s in steps
                     if s.get("status") in ("queued", "running") and s.get("sky", True)
                     and tagged({"name": s.get("label") or s["id"], "argv": s.get("command") or [],
                                 "action": s.get("action")}, o)))


def events(o, listing, seen, now=None, steps=None, clear=None):
    """The supervisory events for an open objective `o`."""
    now = now or time.time()
    every = REVIEW_S[o["mode"]]
    k = o.get("key", "owner")
    out = []
    due = o["last_review"] + every
    if now >= due:
        out.append({"id": f"objective:{k}:review:{int(due)}", "kind": "review due", "name": "objective",
                    "words": f"no review for {int((now - o['last_review']) / 60)} min ({o['mode']}: every "
                             f"{every // 60} min). Reassess the evidence against the criteria; "
                             f"./ty jobs --review ASSESSMENT --next STEP\n{brief(o)}",
                    "wake": True, "at": due, "objective": True})
    # The schedule runner is not the work: it may only be waiting for a
    # start time (6 December 2026, benchmark: a runner tagged to the
    # objective hid the clear sky for two minutes of an occultation).
    working = [j for j in listing if j["phase"] == "running" and tagged(j, o)
               and "schedule.py" not in " ".join(j.get("argv") or [])]
    if sky_clear(seen, now) and not working:
        slot = int(now // every)
        busy = [j["name"] for j in listing if j["phase"] == "running" and j["kind"] in ("finite", "remote")]
        out.append({"id": f"objective:{k}:clear:{slot}", "kind": "clear sky, objective idle", "name": "objective",
                    "words": "the camera sees a clear sky and no running job works on the objective"
                             + (f" (running instead: {', '.join(busy)})" if busy else "") + f"\n{brief(o)}",
                    "wake": True, "at": now, "objective": True})
    # Only work on the fallback itself quiets it: a star test still running
    # under cloud is the approach that is not working, not a reason to wait.
    fallback = [c for c in o.get("contingencies", []) if c["when"] == "cloud"]
    on_it = any(j["phase"] == "running" and job_words(j) & step_words(" ".join(c["do"] for c in fallback))
                for j in listing)
    if fallback and not on_it and clouded_since(seen, now) >= CLOUD_S:
        slot = int(now // every)
        out.append({"id": f"objective:{k}:cloud:{slot}", "kind": "cloud, contingency due", "name": "objective",
                    "words": f"no clear sky for {int(clouded_since(seen, now) / 60)} min and nothing works on the "
                             "objective; the owner's fallback for cloud: "
                             + "; ".join(c["do"] for c in fallback) + f"\n{brief(o)}",
                    "wake": True, "at": now, "objective": True})
    # An imaging run's own frames are the look: the run watch says when their stars dim (26 December 2026: this
    # was raised every few minutes over a run keeping every frame).
    imaging = any(j["phase"] == "running" and j["name"].startswith("shoot-") for j in listing)
    if sky_clear(seen, now) is None and not imaging:
        out.append({"id": f"objective:{k}:unobserved:{int(now // every)}", "kind": "sky unobserved",
                    "name": "objective", "wake": True, "at": now, "objective": True,
                    "words": f"no camera look at the sky for {SKY_FRESH_S // 60} min: clear, cloud and the "
                             f"fallback cannot be judged. Look (skywatch) or say why not in the review\n{brief(o)}"})
    need = sky_work(o, steps or [])
    if clear and need and max(clear.values()) < need:
        out.append({"id": f"objective:{k}:short:{int(now // every)}", "kind": "time running short",
                    "name": "objective", "wake": True, "at": now, "objective": True,
                    "words": f"{need} min of the objective's sky work queued, and at most {max(clear.values())} "
                             f"dark clear min forecast ({', '.join(f'{m} {v}' for m, v in clear.items())}): "
                             f"choose what matters most now, or what can be done without stars\n{brief(o)}"})
    wrong = out_of_step(o, steps or [])
    if wrong:
        out.append({"id": f"objective:{k}:schedule:{int(now // every)}", "kind": "schedule out of step",
                    "name": "objective", "wake": True, "at": now, "objective": True,
                    "words": "the schedule does not say the current plan: "
                             + "; ".join(f"{s['status']} {s.get('label') or s['id']!r}" for s in wrong)
                             + " does nothing for the objective. Defer, skip or move it (schedule.py defer, skip, "
                               "move ID), put the objective's next work in, or let it run on purpose "
                               f"(./ty jobs --review ... --allow ID)\n{brief(o)}"})
    if o["reviews"]:
        r = o["reviews"][-1]
        aid = r.get("action")
        promised = step_words(r["next"])

        def carries(j):
            # By its action ID when it has one; by the step's own words only
            # for a job started without one.
            a = action_of(j)
            return a == aid if a else bool(job_words(j) & promised)
        acted = any(carries(j) and (j["phase"] == "running" or (j.get("ended") or 0) >= r["at"]) for j in listing) \
            or any(e["at"] >= r["at"] and (e.get("action") == aid if e.get("action") else
                                            bool(step_words(e["words"]) & promised)) for e in o["evidence"])
        if not acted and now >= r["at"] + every:
            out.append({"id": f"objective:{k}:not-acted:{int(r['at'])}", "kind": "next step not taken",
                        "name": "objective", "wake": True, "at": r["at"] + every, "objective": True,
                        "words": f"the review at {time.strftime('%H:%M', time.gmtime(r['at']))} said next: "
                                 f"{r['next']}; nothing of the objective has run since and no evidence was added"
                                 f"\n{brief(o)}"})
    for j in listing:
        if j["phase"] == "done" and tagged(j, o) and (j.get("ended") or 0) >= o["opened"]:
            out.append({"id": f"{j['id']}:objective-done", "job": j["id"], "kind": "objective step done",
                        "name": j["name"], "words": f"finished: read its result against the criteria\n{brief(o)}",
                        "wake": True, "at": j.get("ended") or now, "objective": True})
    return out


RESTORE_AFTER = 2         # review intervals without a review before the operator is restored
RESTORES_AN_HOUR = 3      # at most this many restores in any hour; then the phone
TAKEOVER_AFTER = 4        # intervals: an operator alive but silent this long is taken over by a fresh session
TAKEOVER_PROMPT = ("You are taking over as the observatory's operator: session {old} stopped reviewing the "
                   "owner's objective for {minutes} min. First run ./ty jobs --adopt {old} (its jobs, events "
                   "and the objective become yours), then ./ty situation, act on it, write the review "
                   "(./ty jobs --review ... --next ...) and keep ./ty jobs --wait-event armed.")
RESTORE_PROMPT = ("The owner's objective has had no review for {minutes} min and this session was not "
                  "answering, so it has been resumed by the watchdog. Run ./ty situation, act on what it "
                  "says needs deciding, write the review (./ty jobs --review ... --next ...), and arm "
                  "./ty jobs --wait-event before the turn ends.")


def restore(o, sid, now, alive, run):
    """Resume the objective's operator session in the background when its
    reviews have stopped for RESTORE_AFTER intervals and nothing of it is
    alive (no waiter of its own, not a live background session). Never for
    a closed objective (an intended end), never a second operator (the same
    session id is resumed), at most RESTORES_AN_HOUR. Returns what was done,
    or None. `alive(sid)` and `run(argv)` are given so the tests need no
    Claude."""
    lapse = now - o["last_review"]
    if lapse < RESTORE_AFTER * REVIEW_S[o["mode"]] or not sid:
        return None
    recent = [t for t in o.get("restores", []) if now - t < 3600]
    if len(recent) >= RESTORES_AN_HOUR:
        return None
    if o.get("restore_blocked_until", 0) > now:
        return None
    import os
    demo = (f" This is the demo: every command here runs with TY_DEMO=1 TY_DATA={os.environ['TY_DATA']}, never "
            "the telescope.") if os.environ.get("TY_DEMO") == "1" and os.environ.get("TY_DATA") else ""
    every = REVIEW_S[o["mode"]]
    tried = [r for r in o.get("restore_log", []) if r["at"] >= o["last_review"]]
    resumed_no_answer = tried and now - tried[-1]["at"] >= every
    if lapse >= TAKEOVER_AFTER * every and (alive(sid) or resumed_no_answer or (tried and not tried[-1]["ok"])):
        # Alive but not deciding, or resumed and still silent: a fresh session
        # takes the objective over (--adopt moves it, so the old one is no
        # longer its operator and there are never two).
        argv = ["claude", "--bg", TAKEOVER_PROMPT.format(old=sid, minutes=int(lapse / 60)) + demo]
        ok, said = run(argv)
        return {"at": now, "ok": ok, "said": said[-300:], "how": "takeover"}
    if alive(sid) or tried:
        return None
    argv = ["claude", "--bg", "--resume", sid, RESTORE_PROMPT.format(minutes=int(lapse / 60)) + demo]
    ok, said = run(argv)
    return {"at": now, "ok": ok, "said": said[-300:], "how": "resume"}


def overdue(o, now=None):
    """Seconds past three review intervals without a review, or 0."""
    now = now or time.time()
    return max(0.0, now - o["last_review"] - 3 * REVIEW_S[o["mode"]])


def _alive(sid):
    """Whether the operator session still answers: a waiter of its own
    beating (jobs.armed), or a background session of that id not stopped."""
    import subprocess
    import jobs
    if jobs.armed(sid):
        return True
    try:
        listed = json.loads(subprocess.run(["claude", "agents", "--json"], capture_output=True, text=True,
                                           timeout=30).stdout or "[]")
    except Exception:
        return True        # cannot tell: do not start a second operator on a guess
    return any(a.get("sessionId") == sid and a.get("state") not in ("stopped", "exited", "failed")
               for a in listed)


def _run(argv):
    import subprocess
    try:
        r = subprocess.run(argv, capture_output=True, text=True, timeout=120)
        return r.returncode == 0, (r.stdout + r.stderr).strip()
    except Exception as problem:
        return False, f"{type(problem).__name__}: {problem}"


def watchdog(home, now=None, send=None, alive=None, run=None):
    """Every open objective three intervals without a review: one message
    to the owner's phone per lapse. Runs apart from any Claude session,
    each minute from its timer. Before that the session's own events (a
    review due at one interval, the Stop hook) are the recovery; nothing
    here can start a Claude session, so the phone is the last step, not
    the first."""
    now = now or time.time()
    said = []
    for p in sorted(Path(home).glob("objective-*.json")):
        sid = p.stem.removeprefix("objective-")
        try:
            o = load(home, sid)
        except (OSError, ValueError) as problem:
            said.append(f"objective record {p.name} unreadable: {problem}")
            continue
        if not o:
            continue
        done = restore(o, o.get("operator") or sid, now, alive or _alive, run or _run)
        if done:
            def keep(r, done=done):
                r.setdefault("restores", []).append(done["at"])
                r.setdefault("restore_log", []).append(done)
                said_lower = done["said"].lower()
                if not done["ok"] and ("limit" in said_lower or "auth" in said_lower or "login" in said_lower):
                    r["restore_blocked_until"] = done["at"] + 3600      # no retry into a usage or login wall
            _update(home, sid, keep)
            said.append(f"operator {done['how']} {'started' if done['ok'] else 'failed'}: {done['said'][:200]}")
        if not overdue(o, now) or o.get("escalated") == o["last_review"]:
            continue
        words = (f"TelescopeYoke: no review of the objective for {int((now - o['last_review']) / 60)} min "
                 f"(due every {REVIEW_S[o['mode']] // 60}). The agent may have stopped.\n{brief(o)}")
        said.append(words)
        if (send or _send)(words):       # marked only once delivered: a failed send is tried next minute
            _update(home, sid, lambda r: r.__setitem__("escalated", r["last_review"]))
    return said


def _send(words):
    import notify
    return notify.send(words)


if __name__ == "__main__":
    import sys
    if sys.argv[1:] == ["watchdog"]:
        import jobs
        for line in watchdog(jobs.home()):
            print(line)
    else:
        print(__doc__)
