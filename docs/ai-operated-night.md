# An AI-operated night: what exists, what is missing

The owner's requirement (5 December 2026): the agent is the night's
decision-maker. It reads the telescope's evidence and decides what to
observe, for how long, and when to stop, defer or come back; Python carries
out those decisions, keeps the live record and enforces the hardware's
safety limits whether or not an agent is there. The schedule
(`cache/schedule.json`, `./schedule.py`) stays the one authoritative record
of the night, of what was done and what is intended.

`[plan] dispatch` (the fixed-rule ranking that chooses the next step) is off
while an agent runs the night; `goals` (capture until the accepted frames a
programme wants) and `windows` (time-critical observations keep their slot)
stay on.

## What the agent can already do while the runner runs

| Need | Command | Notes |
|---|---|---|
| Add a step | `./schedule.py add LABEL MIN -- COMMAND` | read before every step |
| Reorder | `./schedule.py move N POS` | queued steps only |
| Drop | `./schedule.py skip N` | queued steps only |
| End the running step gracefully | `./schedule.py next` | through `shoot.tell("stop")`; keeps its frames and search |
| Wait on a step started elsewhere | `./schedule.py wait LABEL MIN PID` | held only while it holds the mount |
| See what each step got | the runner's log; `outcome.py` | a step now records `achieved` (met, short, pending), `accepted` and `wanted` |
| Read the evidence | `./ty jobs`, `./ty watch-run`, `./clouds.py --approach`, `./rain.py`, `outcome.py` | |

## What is missing

| Need | Today | To build |
|---|---|---|
| Extend or shorten the running step | Its time is fixed when it starts; only `next` (stop now) exists | `schedule.py extend N MIN` / `shorten`, read by the running patrol or run at each frame through `shoot.tell` |
| Change the running step's goal | Fixed at start | `schedule.py revise N --accepted K`, read at each frame |
| Defer and resume a patrol | Stopping ends it; a new step starts it over | `schedule.py defer N --reason WHY` keeping its frames, and `resume`, which continues the same session |
| A record of decisions | Only the runner's log | each change kept in the schedule with who decided it and why, shown on the page |
| A step's scientific result | `achieved` from `outcome.py`, recorded at the step's end | shown on the page beside each step; a short step offered back to the agent to decide on |
| Telling the agent | It finds out from job events | an event when a running step's acceptance rate falls, its target nears the skyline or its goal is met early |

The running patrol and run must take each change at a safe point, between
frames, never in the middle of a GoTo or a plate solve. The safety limits
(`Mount.may_move`, the guard, the motion lock) stay in Python and are never
the agent's to decide.
