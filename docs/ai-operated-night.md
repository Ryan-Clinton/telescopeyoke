# An AI-operated night: what exists, what is missing

The owner's requirement (5 December 2026): the agent is the night's
decision-maker. It reads the telescope's evidence and decides what to
observe, for how long, and when to stop, defer or come back; Python carries
out those decisions, keeps the live record and enforces the hardware's
safety limits whether or not an agent is there. The schedule
(`cache/schedule.json`, `./ty schedule`) stays the one authoritative record
of the night, of what was done and what is intended.

`[plan] dispatch` (the fixed-rule ranking that chooses the next step) is off
while an agent runs the night; `goals` (capture until the accepted frames a
programme wants) and `windows` (time-critical observations keep their slot)
stay on.

## What the agent can already do while the runner runs

| Need | Command | Notes |
|---|---|---|
| Add a step | `./ty schedule add LABEL MIN -- COMMAND` | read before every step |
| Reorder | `./ty schedule move N POS` | queued steps only |
| Drop | `./ty schedule skip N` | queued steps only |
| End the running step gracefully | `./ty schedule next` | through `shoot.tell("stop")`; keeps its frames and search |
| Extend or shorten the running step | `./ty schedule extend MIN "why"`, `shorten MIN "why"` | the run takes it between frames (minutes, and frames in proportion); the step's backstop moves with it; refused where it would run into the next protected start or its setup |
| Change the running step's goal | `./ty schedule goal K "why"` | the run stops once K frames are accepted |
| Defer the running step | `./ty schedule defer [--at POS] "why"` | stopped after its frame, its frames and search kept, queued again as "(again)" |
| Wait on a step started elsewhere | `./ty schedule wait LABEL MIN PID` | held only while it holds the mount |
| Defer, then take up again | `defer`, then the "(again)" step | its earlier sessions and the new one restacked as one picture when it is done |
| A patrol's later panels after extend | `extend`/`shorten` | the patrol reads the step's extension before each panel (`TY_STEP_ID`) |
| See each step's goal and the last decision | the 8080 page | beside each step |
| Hear of every run's trouble | `./ty bg watch-run --kind service -- ./ty runwatch --follow` | each warning is an event that wakes the agent |
| See what each step got | the runner's log; `outcome.py` | a step now records `achieved` (met, short, pending), `accepted` and `wanted` |
| Read the evidence | `./ty jobs`, `./ty watch-run`, `./ty clouds --approach`, `./ty rain`, `outcome.py` | |

## What is missing

| Need | Today | To build |
|---|---|---|
| A step's scientific result | `achieved` from `outcome.py`, recorded at the step's end | shown on the page beside each step; a short step offered back to the agent to decide on |
| Telling the agent | It finds out from job events | an event when a running step's acceptance rate falls, its target nears the skyline or its goal is met early |

The running patrol and run must take each change at a safe point, between
frames, never in the middle of a GoTo or a plate solve. The safety limits
(`Mount.may_move`, the guard, the motion lock) stay in Python and are never
the agent's to decide.

## Handing the night to a fresh session

Jobs answer to the session that started them. A fresh session takes the
night over with `./ty jobs --adopt OLD` (the start of the old session's
id): from then on the old session's running jobs, their events and its
busy-until are the new session's, and the old one is no longer sent back
to work. Nothing running is restarted. The old session writes a dated
handover (`docs/nights/DATE/handover.md`) first; the new one reads it,
adopts, reads the objective and the evening's briefing (`planning.html`), arms its wait, and tells the old one by `claude-link send`. It also
runs `./ty stream conversation this`, so the stream follows it.

The same when the telescope passes between two sessions that both go on: the handover is not finished until the
one taking it has adopted, and `./ty jobs --left` in the one giving it shows no job of the telescope's (26 December
2026: the mount's server stayed with the session that had finished, and the imaging session had to ask it for a restart).
