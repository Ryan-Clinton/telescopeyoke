# The evening's briefing

In use from 20 December 2026 (`nightplan.py`, `planning/`). It replaces the planner built that morning, which listed
candidates and kept revisions and agreements: a catalogue to read through, not a briefing.

## What it is for

Asked how tonight is looking, the agent sits down with the evidence and writes what an astronomer who had prepared for
the night would say: whether it is worth going out, what to do and why, what has been done on each target before and
what is still needed. It goes on one page, `planning.html`, a table of the targets and a proposed schedule first, the reasoning under them.

**The script makes sure nothing is forgotten. The agent interprets.** It is not a catalogue, a timeline or a way to
run the night, and it is not for finding things to look at in general: MeanwhileInSpace does that.

## How an evening goes

1. `./ty plan --json` gathers the facts (about 30 seconds): the dark hours, the Moon, the kit, and every
   candidate with when it can be seen, its best time, its past runs, what is missing and when the chance comes again.
   They come from the discovery programmes, Tabby's star, the stars other projects ask for, dated transits, leads,
   pictures in progress and tests the kit is owed.
2. The agent reads what the facts point to: the last nights' notes, the measurements, the request's own source, the
   pictures themselves.
3. It writes the briefing (below) and publishes it: `./ty plan --brief FILE`.
4. **Only then does it reply**: the recommendation in a few lines, and the page's address.
5. They talk. A change of mind is a new briefing in place of the old one. What is settled becomes
   the night's objective (`./ty jobs --objective`) and the schedule (`./schedule.py`), as for any other work.

## Writing it

JSON, its shape in `schemas/nightplan.schema.json` under `$defs/briefing`. A paragraph may hold `*emphasis*` and
`[links](https://...)`.

| Field | What goes in it |
|---|---|
| `assessment` | The night and the recommendation, in two or three sentences. |
| `night` | The reasoning: what the Moon does through the night, and how the order follows from it. |
| `targets` | Those worth doing, most important first: `candidate` (its id in the facts), `name`, `what` it is, `why` tonight, `previous` work and what came of it, what it still `needs` and `short` (why, done and needs in a sentence or two each, for the table). |
| `schedule` | The proposed night in order, from dark to dawn: `start`, `name`, `candidate` and `minutes` of light, and a `note`. Fill the dark hours. Whether the Moon is in the way at each start is worked out, in plain words. |
| `changes` | What to keep and what to drop if the night is cut short. |
| `also` | Candidates set aside, a line each: why not tonight. |

- Say why in terms of the science and of our own record, with the figures that matter. Never "it is visible".
- Every target in the schedule is in the target table, however many that is; `--brief` refuses one that is not. The rest go
  in `also`, or are left for the page to list.
- The most important target goes early unless the sky gives a reason, and the reason is written down. The table shows
  each target's best time beside its proposed one.
- The Moon decides whether a target is worth doing, not only for how long. Use what our own runs reached under it
  (`frames/*/*/depth.json`) before giving a faint search moonlit time.
- **No weather.** This plans the night by the Moon and the targets; the forecast is a separate conversation, and never
  shortens, stops or reorders the plan (the owner, 20 December 2026). Bringing the kit in for rain is the rain watch's
  job on the night.
- No pictures (the owner, 20 December 2026).
- Setting up is not counted. Cooling and carrying out are done before dark; what is left is a quick polar check and
  focus check, 10 to 15 minutes (the owner, the same day).
- A doubtful measurement is called doubtful, with the reason.

`--brief` refuses a target that is not in the facts, a time it cannot be seen, and two targets at once with the GoTo
and lost frames counted (`planning/blockcost.py`). The page adds only when each target can be seen.

## Kept

`cache/nightplan/DATE/report.json` and `briefing.json`, DATE being the evening the night began. `--date` gathers a later
night's places and events, and writes nothing. `--demo` does it all for the example site, under `demo/`.

It schedules, moves, captures and sends nothing.
