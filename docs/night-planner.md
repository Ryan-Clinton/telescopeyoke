# Night planner: specification

Status: specified 20 December 2026, not built. Today's tools are `./ty outlook` and `./ty night`.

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
4. The owner agrees. `./ty plan --agree "their words"` marks the plan agreed and opens the night's objective.
5. The agent puts the agreed steps in the schedule with the existing `./schedule.py replan`. From there the
   night runs as it does now: no approval of slews, exposures or order.
6. If the sky or the kit changes, the agent uses the agreed fallbacks. Something new that nobody agreed waits
   for the next talk.

If there is no talk (the owner is asleep or away), what was last agreed stands. The planner never makes the
observatory wait for a person beyond that.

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
| `./ty plan --recommend FILE` | Checks and keeps a recommendation | `cache/nightplan/DATE/plan.json`, the page |
| `./ty plan --agree "WORDS"` | Marks the plan agreed, with the owner's words and the time | `plan.json`, the page, the objective (`objective.open_one`) |
| `./ty plan --demo` | The whole thing on the example site and made-up weather | under `demo/` |

DATE is the evening's date. All of them are `local_write` in `policy.py`, except `--date`, which is `read_only`.
Nothing runs on a timer: a report is made when asked for, and says when that was.

A change to a plan already agreed returns it to "recommended" until it is agreed again, and the agreed
version is kept beside it (`plan-agreed-HHMM.json`), so what was said yes to can always be read.

## 4. The report

`planning/nightplan.py`, schema `schemas/nightplan.schema.json`. One part failing (a feed down, a broken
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

Every source below is asked, with no short limit. A source's own command gives its answer; none is recalculated.

| Kind | From |
|---|---|
| Regular monitoring | `programmes/tabby.toml` |
| Patrols | `programmes/*.toml`, each mosaic as one candidate with its panels inside |
| Planned targets | `programmes/targets/*.toml` |
| Follow-ups and short fields | `obligations.open_ones` |
| Stars asked for | `askedfor.rows` |
| Transits | `transits.tonight` |
| Research leads | `agent.research_tonight` |
| Supernovae, AAVSO campaigns | as `agent.night` has them |
| Pictures in progress | `programmes/pictures.toml` (section 5) |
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
| `event` | Start, middle, end, the middle's error and the depth, when it has a date |
| `least_minutes`, `wanted_minutes` | The shortest unbroken piece worth having, and what would finish it |
| `overhead_minutes` | The cost before the first good frame (section 4.4) |
| `settings` | Filter, exposure, gain, guided or not |
| `limits` | What would spoil it tonight: the Moon's distance and height, fog for photometry, missing calibration |
| `next_chance` | The next night it can be seen this well, or the event's next date. What missing tonight costs |
| `command` | What would run it; null when there is only a pointing command (research leads today) |
| `state` | `possible`, or the one thing in the way: `not up`, `behind the skyline`, `only in twilight`, `too short`, `not while clear`, `not ready`, `done` |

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

## 5. Picture aims

The table "Minutes in each filter's best stack" in `docs/agents/owner-jobs.md` moves to
`programmes/pictures.toml` and is removed there, leaving a pointer.

```toml
[[picture]]
target = "IC 405"
aim = "SHO with the blue reflection nebula round AE Aur"
status = "active"          # active, finished or paused
[picture.filters.OIII]
add_minutes = 210          # from the 2 December figures: 3 to 4 hours more
since = 2026-12-02
first = true
moon = "down"              # OIII only with the Moon down
[picture.filters.Ha]
enough = true
[picture.filters.RGB]
add_minutes = 60
since = 2026-12-02
```

- Minutes collected are always worked out from the accepted frames, never typed. Progress counts frames taken
  after `since`.
- A filter wanted and never shot shows as 0 minutes.
- Only aims the owner has stated go in. NGC 2174 (more Ha) and NGC 2403 (L, R, G, B and more Ha) have no
  minutes recorded, so they go in without any and the page says "no amount set". M33 has no aim recorded.
- `agent.in_progress` reads this file; its rule of topping up the thinnest filter goes.

## 6. The recommendation

Written by the agent, because weighing a nova patrol against an eclipse is judgement. JSON, schema
`nightplan#/$defs/plan`:

- `summary`: three sentences at most on the night and what it is for.
- `steps`: candidate, start, minutes, why this one, why then.
- `fallbacks`: each with `when` and what to do. The report offers the usual cases: clearing late, clouding
  early, broken cloud, fog, poor guiding, a step finishing early, an event missed. Only those that matter that
  night are filled in.
- `left_out`: the candidates that were possible and not chosen, each with why.

The check refuses a plan when a step is not a candidate in the current report, is outside its windows, is
shorter than its least, overlaps another once overheads are counted, or has no command that observes. It warns,
and keeps the plan, when a step is outside the forecast's clear spells, the report is over 3 hours old, or a
possible dated event is neither chosen nor explained.

No source has a built-in priority. The report's order is by time. A dated event is marked as dated, and
`next_chance` says what that is worth; the agent argues the rest.

## 7. The page

`http://<laptop>:8080/planning.html`, linked from the status page the owner already has open. `ty plan` writes
it as a finished file beside the others in `web/`, so `serve.py` needs a link and nothing else, stays
read-only, and opening or refreshing the page runs nothing. Not in `console.py`: that answers only on the
laptop itself, on purpose, and the owner plans from another computer.

From the top:

1. **The state and its time**: no plan yet, recommended, or agreed at 19:40. "Made at 18:05" and how old.
2. **The night in one line**, the agent's summary, and the sky: clear spells, cloud, rain, fog, wind, Moon.
3. **Timeline**: sunset to sunrise across; a row each for darkness, forecast cloud, the Moon and the plan's
   steps, then one row a candidate with its windows solid where clear is forecast and pale where not, and an
   event's middle marked with its error.
4. **The plan**: the steps with their reasons, then the fallbacks.
5. **Everything else possible**, filterable by kind. Each opens to show its question, work done, what is
   missing, windows, settings, limits and next chance. Pictures show a bar per filter. Where we have a field
   picture or a light curve of our own it is shown; no stock pictures.
6. **Left out and not possible**, with why.
7. **Sources** and their age.

It follows `page.py`'s look, light and dark, works on a phone, and needs nothing from the internet. It has no
button that agrees, schedules or runs anything, and says so.

## 8. What changes elsewhere

- `tonight.weather_report` returns every clear spell as well as the longest.
- `askedfor.stretches`, which splits a window at an obstruction, moves to `sky.Night` and serves every target.
- `ty night` and `ty outlook` become short views of the report, with `--json` kept as it is for what reads it.
  `agent.recommend()` goes once nothing calls it.
- `schedule.fill`: while an agreed plan exists for tonight, it offers only its steps and fallbacks. With none,
  it goes on as now.
- "Set up" comes from `readiness.py`, not from a plate solve in the last hour.
- The `nightly-setup` and `discovery-night` skills call `./ty plan` in place of their own lists of commands.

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
12. Running every command except `--agree` leaves the schedule, the objective, the kit's record and the shared
    folder byte for byte as they were; `--agree` changes only the objective.
13. The page opens from another computer and a phone, and in the demo.
14. The report takes under 30 seconds with the feeds already saved.

Then one real evening planned with it from start to finish, and what was missing from the page put right.
