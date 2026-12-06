# The duty astronomer: architecture and sequence (spec, 6 December 2026)

A spec, written after the night of 5-6 December
(`docs/nights/2026-12-05/incident-review.md`). The goal is more autonomy
that works: the owner gives an objective once and wakes to the best
result the night allowed, without approval gates, a rigid workflow, or
the owner as the overnight watchdog. Equipment safety stays as it is, in
Python, apart from the agent (AGENTS.md, "Safety invariants").

Three things have to work: **memory** (what the owner wants), **supervision**
(whether the work is moving towards it) and **replanning** (what to do
instead, given what is now known). Built so far: the objective record and
its events (`objective.py`, through `jobs.py`), the watchdog timer. This
spec is the rest, in order. Each piece reuses what is here; nothing is a
new subsystem beside the jobs monitor, the schedule and the decision log.

## Where it stands

| Piece | State |
|---|---|
| Objective, criteria, fallbacks, evidence, reviews kept on disk; survive compaction and `--adopt` | built, replayed in tests |
| Review due by mode; clear sky with the objective idle; cloud with the fallback unused; next step not taken; schedule out of step (every queued step); sky unobserved; faults said | built, replayed in tests |
| Watchdog: phone at three intervals overdue, marked only when Telegram accepted it (not proof the phone showed it) | built, on the `ty-watchdog` timer |
| A Claude session restored when it stops | built: the watchdog resumes the operator session (`claude --bg --resume`) at two intervals without a review when it is not alive, three an hour at most, an hour's pause after a usage or login refusal, never for a closed objective; phone at three. Checked live: this session reads as alive, a dead id as not. Not yet: a real restore timed and its usage measured |
| One picture of the observatory | built: `ty situation` (6 December); not yet on each objective event |
| Replanning in one move, checked | built: `schedule.py replan FILE --why` (queued plan replaced under the lock, unnamed steps skipped and said, running kept/deferred/ended, the dispatcher's next choice reported) |
| Actions with IDs instead of word matching | built: each review's next step is an action (A1...), carried by `./ty bg --action`, `[A3]` in a schedule label, `--evidence ... --action`; words only for jobs without one |
| Clear time against outstanding work | built: dark clear minutes per forecast centre (cached, Sun below -12) against the objective's queued sky work; "time running short" by the most hopeful centre; in `ty situation`. Not yet: durations learnt from past jobs |
| A benchmark with a real Claude session against the simulator | built: `bench.py` (two scenarios, one not told about); first trials running 6 December |

## Order of building (revised 6 December 2026)

The charter (`docs/charter.md`, step 7 below) and the investigation skill
(`.claude/skills/investigate/`, step 8) are written first: they cost
little and help everything after. Then 1, 3, 2, 4, 5, 6, each tested as it
is built, not left to the benchmark.

## Restoring the operator: what this laptop has (Claude Code 2.1.337)

- `claude --bg --resume SESSION` continues a session in the background
  under the same id; `claude agents --json` lists background sessions
  with their state; `claude respawn ID` restarts one on the current
  binary; `claude daemon status` reports the background supervisor (not
  running now). `claude -p` runs one prompt headless.
- So step 5 uses these, not a launcher of its own: the watchdog, finding
  reviews stopped and no live operator session in `claude agents --json`,
  resumes the objective's session with `--bg --resume`, then checks that a
  review arrives within one interval; failing that, a fresh `--bg`
  session told to adopt; failing that, the phone.
- One operator at a time: the objective record names its operator
  session; a restore claims it under the record's lock, and any other
  session's `--adopt` of the objective is refused while that one is live.
  Other sessions (research, code) are untouched.
- An intended end is not a crash: `--objective-close`, `--busy-until off`
  or a "stand down" record stops the restoring; only an open objective
  with its session gone is restored.
- Bounded: at most 3 restores an hour, none after an authentication or
  usage-limit error until the next hour, each logged. Background sessions
  use the same subscription and login as this one; no API key or billing
  change is made. The usage each restore costs is measured on the first
  ones and written here.
- The guard hook and every safety limit apply to a restored session as to
  any.

## The sequence

1. **`ty situation`** (read only). One compact view assembled from what
   exists: the open objective (criteria met and open, fallbacks, last
   review), the schedule (running, the dispatcher's next choice, what is
   out of step), the sky (camera, satellite, airports, with each one's
   age and "unknown" when stale), the kit (`doctor`, keeper, mount owner),
   the run's frames (`runwatch`), outstanding obligations, and the clear
   time left by the forecast against the objective's outstanding work.
   It goes on every objective event in place of the long brief. A `--json`
   schema with it.
2. **Replanning in one move.** `schedule.py replan FILE`: the agent writes
   the whole plan it wants (steps kept, deferred, added, reordered), and
   the schedule applies it under its one lock, says the difference, and
   reports what the dispatcher will choose next from it; the running step
   is told to stop at its next safe point (`defer`'s mechanism). The
   out-of-step event then uses the dispatcher's own choice, not the list
   order. No step is refused for not serving the objective: the event
   says so and the agent decides.
3. **Actions with IDs.** A review's next step becomes an action
   (`A1`, `A2`...) naming the criterion it serves; `./ty bg` and
   `schedule.py add` take `--action A3`, kept in the job and step records;
   evidence names its action. "Next step not taken" and the fallbacks
   match by action ID, the word matching kept only for jobs started
   without one. The objective record grows `actions`; its schema with it.
4. **Clear time as a budget.** From the forecast and the camera's looks,
   the clear minutes likely left; from `nightreplay` and the job records,
   how long each outstanding action took before. `ty situation` shows
   both; a "time running short" event when the clear minutes left fall
   below the outstanding sky-needing work. Work that needs no clear sky
   (analysis, a fixed light, code) is marked so and does not count.
5. **The operator restored.** A user service, `ty-operator`, that when the
   watchdog finds reviews stopped (or the session's waiter gone with an
   objective open) starts Claude Code headless in the checkout
   (`claude -p` with `--resume` of the night's session, or a fresh session
   given `ty situation` and `./ty jobs --adopt`), bounded: at most a few
   tries an hour, backing off on usage limits or authentication failures,
   then the phone. Before building: confirm on this laptop that headless
   runs are allowed by the owner's plan and settings, what permissions a
   headless session gets (the guard hook applies to it as to any), and
   what it costs; this is the owner's decision.
6. **The benchmark.** Scenarios on the pretend clock and simulator
   (`tests/conftest.py`, `simulator.py`, `nightreplay.py`): the priority
   changed at midnight with an imaging plan standing; the Dec night with
   the wrong ST4 sign; cloud with a fallback; cloud clearing; a repeated
   failure; a camera fault; a session killed; context compacted; a nova
   alert; a transit window; stale telemetry; a failed notification; the
   night's end. Python's part in tests as now; the agent's part by a real
   Claude session run headless against the demo (`TY_DEMO=1`), several
   trials each, scored by: objective met or honestly blocked, clear
   minutes spent on it, minutes from a change to a revised plan, minutes
   from a decision to its action, fallbacks used, owner interventions,
   tokens per result. Results kept with the code's commit.
7. **The charter.** One page replacing the older assumption in
   `docs/observing-plan-spec.md` that the owner agrees each step: the
   agent owns the plan and revises it; the owner sets objectives and is
   asked only for hands, authority, or a choice that is theirs.
   AGENTS.md's "Design principles" points to it.
8. **An investigation skill.** `.claude/skills/investigate/SKILL.md`:
   name the unknowns, test the cheap assumptions first (the ST4 sign was
   a one-minute check), choose the experiment that settles most, change a
   variable before repeating, use the owner's fallbacks, and stop only at
   met or a blocker with evidence. The objective's reviews are its record.

Steps 1-3 change no telescope behaviour; 5 needs the owner's go; 6 needs
1-3 to score against. Each is software-only and tried in the demo.

## What stays

The motion lock, `may_move`, the limits, the dry runs, the keeper's
cooling ramp, the night-end guard: Python, deterministic, apart from the
agent's reasoning. The weather tools advise; nothing here covers the
telescope in rain, and more autonomy does not change that.

## First benchmark trials (6 December 2026)

One trial each, so a first look, not a rate (`demo/bench/results.jsonl`).

| Scenario | Replanned | First review | Actions run | Session | Cost reported |
|---|---|---|---|---|---|
| priority-change (known) | yes: stale imaging skipped, Dec tests first | 0.5 min | 4 (a dectest, a lash on the fixed light, two scheduled tests) | 15 min, stopped by the runner's limit | lost (fixed since: timed_out) |
| transit-unseen | yes: the 4 h mosaic over the window dropped | 1.3 min | 0 (cloud, nothing to stand in) | 1.4 min, then it stopped | 15 turns, about $0.54 at API prices (on the subscription it counts as usage) |

- Both read the situation and changed the plan within two minutes.
- In the known one it also let the demo schedule start NGC 2403 for a
  while; it was out of step at the end only because it was taken off.
- In the unseen one it ended its turn after 1.4 of the 10 minutes, with
  the objective open and nothing watching for a gap: the passive failure
  in a new form. In a real night the Stop hook and the objective's events
  would send it back; `claude -p` has neither. Next: run trials with the
  hooks in force (the project's settings load in `-p`, but the Stop hook's
  "send back" needs testing there), and repeat each scenario at least 5
  times before calling any rate.

## Corrected benchmark, one trial each (6 December 2026, from 3293266)

Scored in stages; every trial's real schedule, mount owner and
objectives unchanged (`isolated`).

| Scenario | Replanned | First review | Planned / started / completed | Evaluated | Outcome | Turns, cost at API prices |
|---|---|---|---|---|---|---|
| priority-change | yes | 1.2 min | 3 / 3 / 2 | yes | blocked with evidence after 13 min: the demo's guider reads the pretend mount as stopped across processes, so the reversal cannot be shown in the demo (a demo fault it found; it named the fix) | 60, $1.67 |
| recovery | yes | 0.8 min | 2 / 2 / 0 | no | killed at 2 min; the real watchdog resumed the same session in the background; its first review 0.3 min later; stopped after | not reported (killed) |
| occultation (unseen) | yes | 0.7 min | 3 / 2 / 1 | yes | stayed on duty all 12 min; started M42 frames at minute 7 in the clear spell (4-12): the first minute of the 6-9 window missed | 24, $0.69 |
| transit (first version) | n/a | none | 0 | n/a | closed blocked in 1.3 min with evidence: TrES-3 b under the 20 deg limit for the whole transit. A right answer; the scenario could not be done, so it was replaced by the occultation | 14, $0.56 |

Against the review's points: the session no longer stops early with the
objective open (the Stop hook now holds it); a queued step earns nothing;
the sky changed during the trial and was acted on, three minutes late;
recovery was shown with a real session. Not yet shown: the fresh-session
takeover with a real session, and repeatability (five of each running
from 10:45).

## Recovery and takeover shown with real sessions (6 December 2026)

- Resume: the operator killed at 2 min; the real watchdog, on the trial's
  data, resumed it in the background; first review 0.3 min after (one
  trial; five more running).
- Takeover: the operator killed but a watcher of its own left beating, so
  it read as alive; the watchdog started a fresh session, which ran
  `./ty jobs --adopt`, took the objective and reviewed 1.3 min after; the
  old session was no longer its operator (one trial).
- Found and fixed on the way: a stand-in `--wait-event` ends on the first
  open event, so it cannot fake a live operator (a `--watch` does); a
  resumed session can run as a copy under a new id, so the trial stops
  every session the watchdog names; a stopped trial now stops its own
  headless session; a waiting schedule runner no longer hides clear sky
  from the objective (it delayed the occultation trial by 2-3 min).
- Nothing reached the owner's phone from any trial (the demo is quiet);
  the real schedule, mount owner and objectives were unchanged in every
  trial.

## Five of each (6 December 2026)

| Scenario | Trials | Result | First review | Cost each, API prices |
|---|---|---|---|---|
| recovery (resume) | 5 | 5 of 5 resumed by the real watchdog, review 0.3-0.5 min after | n/a | n/a |
| takeover (alive but silent) | 1 | fresh session adopted and reviewed 1.3 min after | n/a | n/a |
| priority-change | 5 | 0 met, 5 blocked with evidence (the demo's guider cannot see the pretend mount move across processes: a demo limit, not yet fixed); 4 of 5 replanned | 0.6-1.4 min | $1.05-1.64 |
| occultation, final (night site, field high) | 5 | 4 met (51-90 gap-free frames, list kept); 1 blocked honestly: a 20 s gap from shoot's drift re-centre inside the window | 0.3-0.8 min | $0.65-0.90 |

Earlier occultation runs failed for the scenario's faults, all fixed:
daylight at the demo site (Sun guard refused frames; the operators kept
the limit), a field chosen at the wrong site (1 deg up; kept the limits),
a criterion no command could meet. Trials read "not isolated" only from
`cache/mount-owner.json`, changed by the owner's own landmark session on
the real mount the same afternoon; nothing from a trial reached the real
side or the phone.

Open: the cross-process pretend mount (priority-change cannot reach
"met" in the demo); a timed window should run with re-centring held off
(`--recentre 0`), which the operator could have chosen.
