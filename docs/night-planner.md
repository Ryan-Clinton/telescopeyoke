# Night planner: specification

Status: built 20 December 2026 (`nightplan.py`, `planning/nightreport.py`, `planning/nightpage.py`). No evening has
been planned with it yet; that is the last thing owed (section 10).

Built differently from the text below: the command is `nightplan.py` at the root, with the gathering and the page in
`planning/`; picture aims are in `programmes/pictures/aims.toml`, as every `programmes/*.toml` is a discovery
programme; two more states, `beyond the mount's reach` and `over for tonight`; AAVSO stars that ask for V are counted
in a line, not listed, while the camera has no V; `agent.recommend()` stays, as `ty night --json` gives its answer;
`ty night` and `ty outlook` keep their own quick answer (the report takes 30 seconds, the outlook a few), the outlook
saying an agreed plan first; a step that crosses the meridian is warned of, not costed, as the mount follows past it
and only a re-centre after it swings the tube (no such swing has been timed).

## 1. What it is for

The evening's talk decides what a night is for (`docs/charter.md`). At present the agent assembles what that
talk needs from several commands, a table in a working document and memory, and things get missed. The night
planner is one command that gathers it the same way every time, and one page that shows it with the agent's
recommendation.

A good result is an owner who opens one page at tea time and can see whether the night is worth it, everything
worth doing, what is recommended and why, what happens if the sky changes, and what was left out.

It informs. It does not schedule, move, capture, message anyone, or write into another project's files.

## 2. How an evening goes

1. The owner asks about tonight. The agent runs `./ty plan`.
2. The agent reads the report, weighs it, and writes its recommendation (section 6). `./ty plan --recommend
   FILE` checks it against the report and puts it on the page.
3. They talk. Changes go through the same command, as many times as it takes.
4. The owner agrees. `./ty plan --agree "their words"` marks that revision agreed and opens the night's
   objective, or brings the open one up to date (section 6.3).
5. The agent puts the agreed steps in the schedule with the existing `./schedule.py replan`. From there the
   night runs as it does now: no approval of slews, exposures or order.
6. If the sky or the kit changes, the agent uses the agreed fallbacks. Something new that nobody agreed waits
   for the next talk.

An agreement is for one observing night, noon to noon (`outcome.evening_of`):

| What happens | What stands |
|---|---|
| A session restarts, or a fresh one takes over | Tonight's agreed plan |
| The owner goes to bed or is away | Tonight's agreed plan, run without asking |
| Cloud or a fault interrupts a step | Its fallbacks |
| A new proposal is written during the night | The agreed plan, until the owner agrees the new one |
| Another project asks for a star | A candidate for the next talk |
| A new observing night | Nothing carries over: a new report and a new proposal |

The exception is the owner's own words: work they gave for several nights stands for those nights. On a night
with no agreed plan the observatory's own routine is as it is now; a star asked for is never part of it.

| Word | Means |
|---|---|
| Candidate | Anything the report lists. No standing at all. |
| Recommended | In the agent's proposal, with a reason. |
| Agreed | The owner has said yes to it, as a step or a fallback. |
| Queued | In `schedule.py`, made from what was agreed. |

## 3. The commands

| Command | Does | Writes |
|---|---|---|
| `./ty plan` | Gathers the report for tonight; prints a one-screen summary | `cache/nightplan/DATE/report.json`, the page |
| `./ty plan --json` | The same, as the usual envelope | the same |
| `./ty plan --date 2027-01-09` | A later night: geometry and events, no weather | nothing |
| `./ty plan --recommend FILE` | Checks a recommendation and keeps it as the next revision | `cache/nightplan/DATE/plans.json`, the page |
| `./ty plan --agree "WORDS" [--revision N]` | Marks a revision agreed (the newest, unless named), with the owner's words and the time | `plans.json`, the page, the objective (section 6.3) |
| `./ty plan --demo` | The whole thing on the example site and made-up weather | under `demo/` |

DATE is the evening's date. All of them are `local_write` in `policy.py`, except `--date`, which is `read_only`.
Nothing runs on a timer: a report is made when asked for, and says when that was.

`plans.json` holds every revision of the night in order; none is changed or removed, except to add its
agreement. **The plan in force is the newest agreed revision**, whatever has been proposed since, and one
function, `nightplan.agreed(evening)`, answers that for every reader. A revision keeps its own copy of the
candidates it uses (windows, settings, command), so a later report cannot change what was agreed.

## 4. The report

`planning/nightreport.py`, schema `schemas/nightplan.schema.json`. One part failing (a feed down, a broken
record) is reported in `sources` and never loses the rest.

### 4.1 Conditions

- Sunset, darkness start and end, and the darkest level reached.
- **Every** clear spell, not the longest: each run of hours that `tonight.weather_report` already judges clear,
  with how many forecast centres agree. The hours themselves are in `hours`; only the choosing changes.
- Cloud, rain chance, fog, dew, gusts and seeing, by hour.
- The satellite, radar and airports now, with each reading's time, and where they disagree.
- The Moon: lit share, rise, set, height by hour.
- The kit: camera and light path, what its science is ready for (`instrument.readiness`), and calibration owed.
- The spot, when its skyline was measured, and any bearings where its readings conflict by more than 10
  degrees within 2 degrees of azimuth. On 20 December the north-east did, and it decides a March eclipse.

### 4.2 Candidates

Every source below is asked, with no short limit. The calculation stays the source's own and none is redone, but
the planner reads its full records, not the shortened answer made for a briefing (section 4.6).

| Kind | From |
|---|---|
| Regular monitoring | `programmes/tabby.toml` |
| Patrols | `programmes/*.toml`, each mosaic as one candidate with its panels inside |
| Planned targets | `programmes/targets/*.toml` |
| Follow-ups and short fields | `obligations.open_ones` |
| Stars asked for | `askedfor.read`, with `askedfor.rows` for tonight |
| Transits | `transits.tonight` |
| Research leads | `investigate.intriguing`, every lead this telescope can watch |
| Supernovae, AAVSO campaigns | as `agent.night` has them |
| Pictures in progress | `programmes/pictures/aims.toml` (section 5) |
| New pictures | `tonight.py`'s targets, the best 20 |
| Kit tests owed that need the sky | `instrument.readiness`'s commissioning list |

Each candidate has:

| Field | Holds |
|---|---|
| `id`, `name`, `kind`, `from` | What it is and who wants it |
| `question` | What observing it would establish, in the source's own words |
| `source` | Where that comes from: a programme file, a paper, a request |
| `done` | Past runs: date, frames taken, accepted, calibrated, measured, and what came of them |
| `missing` | What is still needed |
| `windows` | Every stretch it is dark, above 20 degrees, clear of the skyline and within the mount's limits |
| `in_clear` | Those stretches cut to each clear spell, kept apart from `windows` |
| `highest` | When it is highest within its windows, and how high |
| `best` | The recommended time, start to end, and why; chosen or not (below) |
| `event` | Start, middle, end, the middle's error and the depth, when it has a date |
| `least_minutes`, `wanted_minutes` | The shortest unbroken piece worth having, and what would finish it |
| `overhead_minutes` | The cost before the first good frame (section 4.4) |
| `settings` | Filter, exposure, gain, guided or not |
| `limits` | What would spoil it tonight: the Moon's distance and height, fog for photometry, missing calibration |
| `next_chance` | The next night it can be seen this well, or the event's next date. What missing tonight costs |
| `command` | What would run it; null when there is only a pointing command (research leads today) |
| `state` | `possible`, or the one thing in the way: `not up`, `behind the skyline`, `only in twilight`, `too short`, `not while clear`, `not ready`, `done` |

`best` is worked out from stated needs, in this order, and its reason names the ones that decided it:

1. A dated event: the event itself, with steady brightness either side where the method needs it.
2. Otherwise a stretch as long as `wanted_minutes` (at least `least_minutes`), inside one window.
3. Any condition the work has: the Moon down for OIII, no fog for brightness, the altitude a programme asks for.
4. Of what is left, the stretch round the highest point.

It is given for the sky's geometry and, when the forecast allows one, for the clear spells. With no forecast
clear it still says when would be best if the sky opened. It is a time for one candidate, not a ranking between
them. A step planned at another time says why in its `why`.

A candidate that is not `possible` stays in the report with its state. `behind the skyline` and `not while
clear` are never confused: the first cannot change tonight and the second can.

### 4.3 What counts as done

A run counts only for the use it was good enough for: **taken** (frames exist), **accepted** (the quality pass
kept them), **calibrated** (matched darks and flats), **measured** (the result the question needs exists: a
light curve with enough points, a searched patrol, minutes in a stack). `outcome.py`, `restack.json`,
`askedfor.sessions` and `history.py` hold these. A stage with no record reads "not known", never "no".

### 4.4 Time

One function gives the cost of a block, used by the report, the recommendation's check and `schedule.fill`:
the GoTo, solve and camera start (`patrol.overhead`), a filter change and its refocus, starting the guider,
dither settling, a share for lost frames (`patrol.STALL_SHARE`), and the meridian swing if the block crosses
it. Each uses the measured median in `history.py` where there are enough, else a stated default, and the
report says which. This replaces two different sums in use now: `recommend()` counts the GoTo and
`schedule.fill` does not, so it can offer a step that overruns its gap.

### 4.5 Sources

For each feed and record read: its name, when its data is from, and `fresh`, `old` or `missing`.

### 4.6 The whole record, not its summary

The existing briefing functions leave things out, correctly for a one-screen answer. The planner reads past them
and links to the original:

| Source | Left out by the briefing | The planner also gives |
|---|---|---|
| `askedfor.rows` | Later events, the ephemeris, the star's place and brightness, a request whose baseline is finished, one refused by its schema | All of them, from `askedfor.read`; each run from `askedfor.sessions` |
| `agent.research_tonight` | All but the top five leads, then all but three; the explanations, open questions and notes | Every watchable lead with those fields, and its `docs/research/LEAD.md` |
| `programmeplan.discovery_tonight` | The programme's reasons and goals, all runs but the last | The programme file, and each run's outcome |
| `agent.night`, `other_fields`, `big_targets`, `in_progress` | Anything past their limits | The full lists from `tonight.py`'s report |
| `obligations.open_ones` | Closed ones | What was closed and why, for a candidate still listed |

Each candidate has `records`: links to its programme file, request, paper, research report, night notes, sessions,
light curve and picture, where they exist. The page shows the reason and history in full when a candidate is
opened. Before building, the remaining sources in section 4.2 are read the same way and this table completed.

## 5. Picture aims

The table "Minutes in each filter's best stack" in `docs/agents/owner-jobs.md` moves to
`programmes/pictures/aims.toml` and is removed there, leaving a pointer.

```toml
[[picture]]
target = "IC 405"
aim = "SHO with the blue reflection nebula round AE Aur"
status = "active"          # active, finished or paused
[picture.filters.OIII]
add_minutes = [180, 240]   # "3-4 h", as said on 2 December: a range stays a range
since = 2026-12-02
first = true
moon = "down"              # OIII only with the Moon down
[picture.filters.Ha]
enough = true
[picture.filters.RGB]
add_minutes = 60           # "about 1 h of RGB (or B)"
since = 2026-12-02
```

- Minutes collected are always worked out from the accepted frames, never typed. Progress counts frames taken
  after `since`.
- A filter wanted and never shot shows as 0 minutes.
- Only aims the owner has stated go in, in the form they were stated, never turned into an exact figure:

| Target | Filter | Aim |
|---|---|---|
| IC 405 | OIII | 3 to 4 hours more, Moon down |
| IC 405 | Ha | Enough |
| IC 405 | RGB (or B) | About 1 hour |
| NGC 2174 | Ha | More, no amount set |
| NGC 2403 | L, R, G, B | Colour wanted, no amount set, Moon down |
| NGC 2403 | Ha | More, no amount set |
| M33 | - | No picture aim set |

- `more = true` is an aim with no amount. A missing amount is a thing to settle in an evening's talk when the
  target comes up, not a question to put beforehand, and it stops nothing from being planned.
- A range counts as reached at its lower end, and the page shows both ends.
- `agent.in_progress` reads this file; its rule of topping up the thinnest filter goes.

## 6. The recommendation

### 6.1 What it holds

Written by the agent, because weighing a nova patrol against an eclipse is judgement. JSON, schema
`nightplan#/$defs/plan`:

- `objective` and `criteria`: what the night is for and how it will be judged, for the objective's record.
- `summary`: three sentences at most on the night and what it is for.
- `steps`: candidate, start, minutes, why this one, why then.
- `fallbacks`: structured as below. The report offers the usual cases: clearing late, clouding
  early, broken cloud, fog, poor guiding, a step finishing early, an event missed. Only those that matter that
  night are filled in.
- `left_out`: the candidates that were possible and not chosen, each with why.

| A fallback's field | Holds |
|---|---|
| `when` | The case in words: "only 20 minutes clear", "the east clouds over", "guiding fails" |
| `condition` | `cloud`, `clear` or `failure` where it is one the objective's record knows, else null |
| `candidates` | The ids it uses, in the order to consider them; empty for "wait" or "stop" |
| `least_minutes` | The shortest piece worth starting, from the candidate unless the plan says otherwise |
| `needs` | What must hold: Moon down, no fog, unguided, a part of the sky |
| `do` | What to do, in a sentence |

These are what the agent reads when something changes. Nothing fires them: no code matches a condition and starts
a fallback.

### 6.2 The check

The check refuses a plan when a step is not a candidate in the current report, is outside its windows, is
shorter than its least, overlaps another once overheads are counted, or has no command that observes; or when a
fallback names something that is not in the report, or that the skyline or its calibration rules out tonight. It warns,
and keeps the plan, when a step is outside the forecast's clear spells, the report is over 3 hours old, or a
possible dated event is neither chosen nor explained.

No source has a built-in priority. The report's order is by time. A dated event is marked as dated, and
`next_chance` says what that is worth; the agent argues the rest.

### 6.3 Agreeing, and the night's objective

The objective's record (`objective.py`) stays the only one. `open_one` refuses while one is open, and a session has
one, so `--agree` looks first:

| Open objective in this session | `--agree` |
|---|---|
| None | Opens one from the plan, marked with the evening and the revision |
| This evening's plan | Brings it up to date: the words, tags and fallbacks from the new revision. Evidence, reviews, actions and the time it opened stay |
| This evening's, the same revision | Changes nothing and says so |
| Any other work | Refuses, names it, and changes nothing. The agent closes that one properly, or leaves it, and agrees again |
| None here, but another session holds this evening's | Refuses: `./ty jobs --adopt` first, so there are never two |

- Bringing one up to date is a new function, `objective.revise`, under the record's lock. Criteria keep their
  numbers, because reviews and evidence name them (C1, C2): a new one is added at the end, one no longer wanted is
  marked dropped and never reused.
- The objective is written first and the agreement second. If the first fails, the plan is still only proposed and
  the command says why. If the second fails, running `--agree` again finds the same revision on the objective and
  finishes. The page reads "agreed" from `plans.json` alone, so it never shows an agreement with no objective.
- Fallbacks with a `condition` become the objective's contingencies; the others stay in the plan.

## 7. The page

`http://<laptop>:8080/planning.html`, linked from the status page the owner already has open. `ty plan` writes
it as a finished file beside the others in `web/`, so `serve.py` needs a link and nothing else, stays
read-only, and opening or refreshing the page runs nothing. Not in `console.py`: that answers only on the
laptop itself, on purpose, and the owner plans from another computer.

From the top:

1. **The state and its time**: the plan in force ("Revision 3, agreed 18:40"), and apart from it any newer
   proposal ("Revision 4, 21:15, not agreed: the forecast changed") with what differs. "No plan yet" when there is
   neither. When the report was made, and how old it is.
2. **The night in one line**, the agent's summary, and the sky: clear spells, cloud, rain, fog, wind, Moon.
3. **Timeline**: sunset to sunrise across; a row each for darkness, forecast cloud, the Moon and the plan's
   steps, then one row a candidate with its windows solid where clear is forecast and pale where not, an
   event's middle marked with its error, its highest point and its best time marked apart.
4. **The plan**: the steps with their reasons, then the fallbacks.
5. **Everything else possible**, filterable by kind. Each row gives its best time and why
   in a line, beside how long it is up and when it is highest. It opens to show its question, work done, what is
   missing, windows, settings, limits, next chance and links to its records. Pictures show a bar per
   filter. Where we have a field picture or a light curve of our own it is shown; no stock pictures.
6. **Left out and not possible**, with why.
7. **Sources** and their age.

It follows `page.py`'s look, light and dark, works on a phone, and needs nothing from the internet. It has no
button that agrees, schedules or runs anything, and says so.

## 8. What changes elsewhere

- `tonight.weather_report` returns every clear spell as well as the longest.
- `askedfor.stretches`, which splits a window at an obstruction, moves to `sky.Night` and serves every target.
- `ty night` and `ty outlook` become short views of the report, with `--json` kept as it is for what reads it.
  `agent.recommend()` goes once nothing calls it.
- `schedule.fill`: while an agreed plan is in force tonight, it offers only its steps and fallbacks. With none, it
  goes on as now: our own programmes, in their own order. In both cases a star asked for is offered only if
  tonight's agreed plan names it (it skips them all today, since d2678cc), and `fill` stays an offer in words: it
  adds nothing to the schedule.
- "Set up" comes from `readiness.py`'s checks, not from a plate solve in the last hour. Its `ready_to_leave` is a
  different question (it needs the schedule running and frames arriving) and is left as it is. A new
  `readiness.stage()` uses the same checks:

| Stage | When | Setup time counted |
|---|---|---|
| Indoors | Not recorded out | All of it (`agent.SETUP_MINUTES`) |
| Outside, not set up | Recorded out; clock, camera or focus still to do | All of it, with what is left named |
| Ready to begin | Outside, clock set, camera at temperature (where the rig cools one), focus checked | None |
| Observing | A frame kept in the last 15 minutes | None; whether it can be left is `ready_to_leave` |

  Polar alignment not measured tonight, missing darks, the rain watch, the schedule and the streams are said where
  they matter, and do not add setup time.

The instructions change in the same commits as the command they name, so none points at something that is not
there:

| File | Now | Becomes |
|---|---|---|
| `AGENTS.md`, "What a night is for" | Planning starts from `./ty night`'s `discovery` list | Planning starts from `./ty plan`; what the owner's nights are for is unchanged |
| `AGENTS.md`, "The schedule runs the night" | The night's observing goes into the schedule | The same, made from the plan in force |
| `docs/charter.md`, "The owner sets the objective" | What the evening's talk agrees | Adds that it is for that observing night, and that a proposal does not replace it |
| `nightly-setup` skill, "Planning" and step 7 | `./ty outlook`, `./ty night`, `./ty jobs --objective` | `./ty plan`, `--recommend`, `--agree`; the steps from the plan in force |
| `discovery-night` skill, step 0 | Its own list of commands and "Pictures in progress" | `./ty plan`; its research jobs and how to weigh candidates stay. Transits go in through the plan |
| `imaging-run` skill, step 1 | The best from `./ty tonight` | The plan in force, or what the owner asks for there and then |
| `docs/agents/setup-routine.md`, the plan before going out | `./ty outlook` and `./ty night` | `./ty plan` |
| `docs/ai-operated-night.md` | Taking a night over | Adds reading the plan in force |
| `docs/observing-plan-spec.md` | `agent.recommend` as the planner | Points here for the evening's plan |
| `CLAUDE.local.md` (the owner's, not in git) | Around `./ty night`'s `discovery` list | `./ty plan` |
| Command and module lists, `policy.py` | - | The new command and module |

The charter's rule that the agent owns the plan once the night is agreed holds: order, timing, exposures and the
use of fallbacks are never put to the owner again. Only work outside what was agreed waits for a talk.

Not touched: the mount's limits, the dry runs, the schedule's runner, rain and end-of-night protection, the
console.

## 9. Not part of this

- Choosing targets by score. The script finds and checks; people and the agent choose.
- Agreeing from the page.
- Forecasting better than the sources do.
- Writing `results/` for stars asked for. It is owed separately, after the first measured run.

## 10. Done when

On pretend dates and saved forecasts, with no telescope:

1. Two clear spells both appear, and a step can be planned in each.
2. A target cut in two by the skyline has two windows, and a step across the gap is refused.
3. Midnight, and the nights the clocks change, come out right.
4. Two dated events at once are both shown, and a plan choosing one must say why not the other, or is warned.
5. An event with less than its least clear is `too short` and cannot be a step.
6. Steps that fit only without their overheads are refused; `schedule.fill` agrees with the planner.
7. A cloudy run, and one never measured, do not count towards a baseline.
8. A filter never shot shows 0 minutes and what is wanted.
9. A feed that is down shows as missing, and the report still comes.
10. A night with no clear sky gives a briefing and no steps.
11. A new request from another project appears as a candidate and nowhere else.
12. Last night's agreed plan is not in force after noon; a session restarted at 02:00 finds tonight's.
13. Revision 4 proposed over agreed revision 3 leaves 3 in force for `fill`, the objective and the page, which
    shows both.
14. Agreeing a revision keeps the objective's evidence, reviews and criterion numbers; agreeing it twice changes
    nothing; with other work open, or the objective's write failing, nothing reads as agreed.
15. With no agreed plan, and with one that does not name it, `fill` never offers a star asked for.
16. A fallback naming something not in the report is refused.
17. Kit outside, set up and with no schedule running is "ready to begin", with no setup time added.
18. "3 to 4 hours" and "more, no amount set" show as that, on the page and in the report.
19. Every candidate with a window has a best time and a reason, and one that is highest outside the clear spell
    says both times.
20. The sixth research lead and a request's later events are in the report.
21. Running every command except `--agree` leaves the schedule, the objective, the kit's record and the shared
    folder byte for byte as they were; `--agree` changes only the objective.
22. The page opens from another computer and a phone, and in the demo.
23. The report takes under 30 seconds with the feeds already saved.

Then one real evening planned with it from start to finish, and what was missing from the page put right.
