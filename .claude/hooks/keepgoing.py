#!/usr/bin/env python3
"""Claude Code's Stop hook: the agent does not end its turn with the owner's
work undone (docs/job-reporting-spec.md).

It sends the agent back, with the reason, when:
- the owner asked for work until a time (`./ty jobs --busy-until`) and
  none of this session's work is getting done; or
- an event that needs the agent (a job done, failed, waiting, stalled,
  vanished, blocked) has not been dealt with and acked; or
- the Sun is up, code jobs are owed (docs/agents/owner-jobs.md, "Code,
  no hands needed") and this session took on the owner's ongoing work
  (`./ty jobs --busy-until`): daylight work is done in daylight, so the
  night can test it on the sky (the owner, 21 December 2026, after the
  guider's changes sat from 11:09 to 16:08 as "daytime work", 78 minutes
  of it with nothing done). A session opened for one thing (a question, a
  spec, something to be reviewed) is never sent to the list: it ends when
  that is done. Until 1 January 2027 this check failed unseen each time.

At most three times in one stretch of work, so it can never hold a
session in a loop; what is still undone then stays open, in front of the
agent with each message, until it is dealt with. Only this session's own
jobs and commitments count. Any failure here lets the turn end too.

24 November 2026: a session told to "schedule them and keep going until
they are all done" stopped with three of four tests done and its two
questions saved for the end; the same morning another sat four hours
after its dark test finished.
"""
import json
import os
import sys
import time
from pathlib import Path

PROJECT = Path(os.environ.get("CLAUDE_PROJECT_DIR") or Path(__file__).resolve().parents[2])


MOST_SENDS = 3          # sends back in one stretch of work before the turn may end
STRETCH_S = 900         # a send back this long after the last one starts the count again


OWED = PROJECT / "docs" / "agents" / "owner-jobs.md"
CODE_HEADING = "## Code, no hands needed"


def code_owed(path=OWED):
    """The owed code jobs: the bullets under CODE_HEADING, first lines only."""
    try:
        text = Path(path).read_text(encoding="utf-8")
    except OSError:
        return []
    if CODE_HEADING not in text:
        return []
    part = text.split(CODE_HEADING, 1)[1].split("\n## ", 1)[0]
    return [line[2:].strip() for line in part.splitlines() if line.startswith("- ")]


def daylight_left(now=None, sun=None):
    """Minutes until the Sun sets, or None when it is down (or the site unknown)."""
    if sun is None:
        sys.path.insert(0, str(PROJECT / "scripts" if (PROJECT / "scripts" / "policy.py").is_file() else PROJECT))
        import config
        import sky
        from astropy.time import Time
        site = config.load()["site"]

        def sun(t):
            return sky.sun_now(site, Time(t))[0]
    from datetime import datetime, timedelta, timezone
    t = datetime.fromtimestamp(now or time.time(), timezone.utc)
    if sun(t) <= 0:
        return None
    for minutes in range(10, 13 * 60, 10):
        if sun(t + timedelta(minutes=minutes)) <= 0:
            return minutes
    return 13 * 60


def daylight_work(now=None, sun=None, path=OWED):
    """The send-back for owed code jobs while the Sun is up, or ""."""
    owed = code_owed(path)
    if not owed:
        return ""
    try:
        left = daylight_left(now, sun)
    except Exception as problem:        # said, not swallowed: it hid a fault for eleven days
        print(f"keepgoing: how long the Sun is up could not be worked out: {problem}", file=sys.stderr)
        return ""
    if left is None:
        return ""
    listed = "; ".join(o[:90] for o in owed[:3])
    return (f"The Sun is up for about {left} min more and {len(owed)} code job(s) are owed "
            f"(docs/agents/owner-jobs.md, \"Code, no hands needed\"): {listed}. Daylight work is done in daylight "
            "so the night can test it on the sky: start the next one now (pretend mount first where it moves the "
            "mount; that takes seconds at any hour). Saying \"next\" is not starting it.")


def reason(sid, now=None):
    sys.path.insert(0, str(PROJECT / "scripts" if (PROJECT / "scripts" / "policy.py").is_file() else PROJECT))
    import jobs
    now = now or time.time()
    listing = jobs.look_all(now)
    # Only this session's own jobs and commitments hold its turn: another
    # session's work, or the house's, never does.
    events = jobs.open_events(listing, now, sid=sid, strict=True)
    said = []
    going = jobs.active_own(listing, sid) if sid else []
    if going and not jobs.armed(sid, now):
        # 24 November 2026: a session's job ended at 20:37 with nothing armed
        # to wake its ended turn, and it sat idle until 23:31.
        said.append(f"{len(going)} job(s) of this session's are going ({', '.join(j['name'] for j in going[:4])}) "
                    "and nothing is armed to wake you when they need you: run `./ty jobs --wait-event` in the "
                    "background (or a Monitor on `./ty jobs --watch`) before ending the turn.")
    # An open objective is supervised between turns as well as during them
    # (6 December 2026: a benchmark operator replanned, started nothing and
    # ended its turn five minutes before any review fell due). The turn may
    # end only with something armed to wake it; never let go by the count.
    try:
        import objective
        held = objective.load(jobs.home(), sid)
    except Exception:
        held = None
    reason.objective = False
    if held and not jobs.armed(sid, now):
        reason.objective = True
        said.append("The owner's objective is open and nothing is armed to wake you: run `./ty jobs --wait-event` "
                    "(in the background in a live session; in the foreground in a headless one), or carry on with "
                    "the next step of it. Its record:\n" + objective.brief(held))
    idle = [e for e in events if e["kind"] == "idle"]
    others = [e for e in events if e["kind"] != "idle"]
    reason.objective = reason.objective or any(e.get("objective") for e in events)
    if idle:
        b = jobs.busy(sid) or {}
        said.append(f"The owner asked for work {jobs.until_words(b)} ({b.get('why')}), and none of "
                    "this session's work is getting done. Start or queue the next piece of work (./ty bg NAME [--after JOB] -- "
                    "COMMAND). A question for the owner is asked now, in one line, while the work that does not "
                    "need the answer goes on: never saved for the end.")
    if others:
        listed = "; ".join(f"{e['name']} {e['kind']}: {e['words'][:100]} [{e['id']}]" for e in others[:5])
        said.append(f"{len(others)} job event{'s' if len(others) != 1 else ''} not dealt with: {listed}. Act on "
                    "each (start what follows, report it, or say why nothing is needed) and ack it: "
                    "./ty jobs --ack EVENT \"what was done\".")
    day = daylight_work(now) if sid and jobs.committed(jobs.busy(sid), now) else ""
    if day:
        said.append(day)
    return " ".join(said)


def main():
    try:
        payload = json.loads(sys.stdin.read() or "{}")
        sid = payload.get("session_id") or None
        why = reason(sid)
        if not why:
            return 0
        sys.path.insert(0, str(PROJECT / "scripts" if (PROJECT / "scripts" / "policy.py").is_file() else PROJECT))
        import jobs
        import records
        count_file = jobs.home() / f"stops-{sid or 'owner'}.json"
        sent = records.read(count_file, {}) or {}
        now = time.time()
        count = sent.get("count", 0) if payload.get("stop_hook_active") and now - sent.get("at", 0) < STRETCH_S else 0
        # An open objective's review or idle clear sky is never let go by the
        # count (MON-07, 6 December 2026): the owner's priority is not
        # dropped because the agent was sent back three times.
        if count >= MOST_SENDS and not getattr(reason, "objective", False):
            # Sent back as often as is safe in one stretch: the turn ends, and
            # what is undone stays open and in front of the agent with every
            # message (running.py) until it is dealt with.
            return 0
        records.write(count_file, {"count": count + 1, "at": now})
        print(json.dumps({"decision": "block", "reason": why}))
    except Exception as problem:   # never hold a turn on a fault of this hook's own, but say it (MON-07)
        print(json.dumps({"systemMessage": f"keepgoing hook failed: {type(problem).__name__}: {problem}"}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
