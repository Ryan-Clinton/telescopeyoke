#!/usr/bin/env python3
"""Claude Code's SessionStart and UserPromptSubmit hook: the jobs that are
running, waiting or queued, and every event still open, put in front of the
agent with each of the person's messages (jobs.py, docs/job-reporting-spec.md).

24 November 2026: asked for a progress report, the agent said it could not
tell how the dark test was going until it finished; and the test's darks had
ended four hours before anyone noticed. With this, "progress report" is
answered from the state of that moment, and an event raised while no
session was watching is still here until it is dealt with.

Prints nothing when nothing is going on, and never blocks: whatever goes
wrong here, it exits 0.
"""
import json
import os
import re
import sys
from pathlib import Path

PROJECT = Path(os.environ.get("CLAUDE_PROJECT_DIR") or Path(__file__).resolve().parents[2])
SHOWN = 12      # lines of the report at most; ./ty jobs has the rest
# The owner asking for work to go on unattended: "keep going until they are
# all done", "fill the next 8 to 10 hours", "keep yourself busy for 6-8 hours".
KEEP_GOING = re.compile(r"keep (going|busy|yoursel)|until (they are|it'?s|its|all) (all )?(done|finished)|"
                        r"fill the next|next \d+ ?(-|to) ?\d+ hours|busy fo?r? \d|while you wait|"
                        r"shedule|schedule (them|it|up)", re.I)


# "Park it" from the owner (27 December 2026: "you park it there and then, regardless of any schedule").
PARK = re.compile(r"\bpark (it|the (tele)?scope|the mount|now)\b|^\W*(emergency )?park\W*$", re.I)
NOT_PARK = re.compile(r"\b(why|did|don.?t|do not|never|when|if|should|before)\b", re.I)


# The night called off, in the owner's words (27 December 2026: "Nah leave it too rainy", and nothing was ended).
OVER = re.compile(r"\b(call(ing)? it (a|the) night|(that'?s|the) night'?s? (is )?(over|done)|night is over|"
                  r"done for (the night|tonight)|(nah|no),? leave it|leave it (for )?(tonight|too)|pack(ing)? (it )?up|"
                  r"(going|off) to bed)\b", re.I)


def outside():
    try:
        return json.loads((PROJECT / "cache" / "kit.json").read_text(encoding="utf-8")).get("state") in ("out", "bagged")
    except (OSError, ValueError):
        return False


def main():
    try:
        payload = json.loads(sys.stdin.read() or "{}")
    except Exception:
        payload = {}
    said = str(payload.get("prompt") or "")
    if len(said) < 200 and PARK.search(said) and not NOT_PARK.search(said):
        print("PARK IT NOW: your very next action is `./ty emergency-park`, alone and in the foreground, before any reply, "
              "look-up or other command. It stops whatever is running, starts the camera warming and sends the scope home. "
              "If it says NOT parked, tell the owner in one line at once: they are standing at the telescope.")
    elif len(said) < 200 and OVER.search(said) and not NOT_PARK.search(said) and outside():
        print("If this calls the night off, run `./ty bg night-end -- ./ty schedule end` now, before replying: it works bagged "
              "or unplugged too, and queues the stacks, the search and the diary by itself.")
    if KEEP_GOING.search(str(payload.get("prompt") or "")):
        print("The owner is asking for work to go on until it is all done. Record it: ./ty jobs --busy-until "
              "HH:MM \"their words\" (the Stop hook then sends you back whenever nothing runs or is queued), "
              "queue each piece with ./ty bg, and ask any question the moment it arises while the rest goes on.")
    try:
        sys.path.insert(0, str(PROJECT / "scripts" if (PROJECT / "scripts" / "policy.py").is_file() else PROJECT))
        import jobs
        sid = payload.get("session_id") or None
        import objective
        o = objective.load(jobs.home(), sid)
        if o:      # the owner's objective, in front of the agent with every message (MON-08)
            print(objective.brief(o))
        r = jobs.report(sid=sid)
        if not r["jobs"] and not r["open_events"]:
            return 0
        lines = jobs.text(r).splitlines()
        cut = [ln for ln in lines if not ln.startswith(("Finished", "  ")) or ln.startswith("  !")
               or any(ln.startswith(f"  {j['name']} (") for j in r["jobs"])]
        print("Jobs now (./ty jobs for all of it; act on and ack each open event):")
        print("\n".join(cut[:SHOWN] + ([f"... and {len(cut) - SHOWN} more lines"] if len(cut) > SHOWN else [])))
    except Exception as problem:   # a report missed is better than work stopped, but it is said (MON-04)
        print(f"jobs report failed: {type(problem).__name__}: {problem}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
