# Night planner: design

Status: proposed, 20 December 2026. Not built. `./ty night` and `./ty outlook` are what there is today.

One command gathers everything the evening's talk needs, and a page shows it: the sky, every worthwhile
target with why, a recommended plan, the fallbacks and what was left out. It informs the talk
(`docs/charter.md`); it never schedules, moves or writes to another project's files.

## What is there already and is reused

| Need | Already in |
|---|---|
| Darkness, Moon, skyline, when a target is up | `sky.Night`, `tylib/skyline.py` |
| Forecast, four centres hour by hour, fog, wind, rain | `tonight.py` (`hours` keeps every hour) |
| Satellite, radar, airports | `clouds.py`, `rain.py` |
| Our programmes, dated watches, last run | `planning/programmeplan.py` |
| Candidates owed a second look, short fields | `candidates.py`, `obligations.py` |
| Research leads, transits, AAVSO, supernovae | `agent.night()`, `transits.py` |
| Stars asked for, with the rationale and runs measured | `askedfor.py` |
| What each run got, accepted and stacked | `outcome.py`, `restack.json` |
| What the camera is ready for | `instrument.py` |
| Measured cost of a visit | `patrol.visit_minutes`, `history.py` |
| The agreed night, surviving a handover | `./ty jobs --objective`, `schedule.py` |

## Gaps in today's planning, confirmed in the code

1. `tonight.py` keeps one clear spell, the longest (`_longest`); `recommend()` plans only inside it. Every
   spell is needed, from the hours it already has.
2. `sky.Night.assess` gives a target one window, first to last, so a gap behind a pole or a roof is hidden.
   `askedfor.stretches` splits them and should serve every target.
3. `recommend()` counts a visit with its GoTo (`visit_minutes`); `schedule.fill` counts the imaging alone, so
   it can offer a step that overruns its gap.
4. `in_progress()` compares the filters a picture has with each other: a filter never shot is not missed, and
   the thinnest is not always the one wanted. The real aims are a table in `docs/agents/owner-jobs.md`.
5. `ready()` takes a plate solve in the last hour as "set up"; `readiness.py` knows better.
6. A research lead's command only points (`mount.py goto`), so it is not yet an observation.
7. Lists are cut to a few entries for a terminal.

## The simplest shape

- **`./ty plan`** (`--json`, one schema): `planning/nightplan.py` calls the modules above and returns
  conditions, every candidate (reason, work done, what is missing, every window, minutes least and wanted,
  settings, next chance), the excluded with why, and the age of each source. `ty night` and `ty outlook`
  become short views of it, so there is one calculation, not two.
- **Picture aims** move from the owner-jobs table to `programmes/pictures.toml`: each target's filters and
  the minutes wanted. Minutes had come from the stacks, so nothing is typed twice and a missing filter is 0.
- **The agent's recommendation** is a small file beside the report (order, reasons, fallbacks, what is left
  out), checked against it: no overlap, GoTos counted, nothing under its least useful length. The script
  finds the options; judging their worth is the agent's and the owner's.
- **The page** is on the status page the owner opens on the home network (`serve.py`, port 8080, read only),
  not the console: `console.py` answers only on the laptop itself, on purpose. Read only suits a briefing.
- **Agreed** means recorded with `./ty jobs --objective` and its contingencies, then put in the schedule
  by the agent. The page has no button for it.
- No timer or service: it is worked out when asked for, and says when it was.

## Proved by

Pretend dates and saved forecasts: two clear spells; a target cut in two by the skyline; midnight and the
clocks; two events at once; an event cut too short; a GoTo that does not fit; a bad run not counted; a filter
never shot; a stale source; a night with no clear sky; and the schedule and kit unchanged by any of it.
