# Maintainability plan

Status: **M1 and M2 done, 1 December 2026; M3, M4 and M5 too; M6 to M8 not started.** Written 1 December 2026, after the
[readability plan](readability-plan.md), from an outside follow-up (R09 to R17) and
a read-only look at the source at `9327553`. The owner decides what is marked **Decide**.

The first plan was documentation and presentation. This one takes the source. It is smaller than R09 to
R17 in what it changes so far; M6 to M8 look at what it had left out.

## What was measured

Root modules, parsed with Python's `ast`. A name counts as used if it appears as
code or in a short string in any of them, or as a word in tracked code or settings
files outside `docs/` and `schemas/`. Methods, and code only unused code calls, were
not counted. Near-copies: functions of eight lines or more, over 60% alike line by line.

| Question | Result |
|---|---|
| Unused top-level functions and classes | 5 found, 180 lines (M1); not an exhaustive search |
| Copies | 2 identical pairs of 5 lines or more (`creep_off`, `creep_back`, in `guider.py` and `phd2.py`); 6 near pairs; the same job done by different code was not looked for |
| Import cycles | None at the top of files. Counting imports inside functions, one of 94 modules and one of 2 |
| Import links between modules | 852 |
| Functions over 100 lines, over 200 | 42 and 8, of 3,655 |

**The cycle hangs on few links.** Removing one link, `config.load()` importing
`horizon`, takes 94 to 74 (done in M2, which gave 72; the figures after it are from before). No other single link saves more than 4. Taken greedily the
next are `director` to `stream` (71), `schedule` to `agent` (64), `director` to
`streamlook` (58), `process` to `starwatch` (55), `sky` to `horizon` (52), and down to
34 after twelve.

**My earlier answer was too crude.** It said 43 modules lie outside the cycle, as a
reason not to act; it did not say one link holds 20 modules in. It offered to remove
four unused functions; reading them (M1) gives two.

| Long function | Lines | Local names | Deepest nesting | What makes it long |
|---|---|---|---|---|
| `shoot.image` | 441 | 62 | 7 | Run state in a dict and one-item lists shared with three inner functions |
| `focus.run_motor` | 298 | 41 | 5 | One 211-line `try` |
| `guider.guide` | 259 | 53 | 11 | One 209-line `try`; the deepest nesting of the eight |
| `stream.watch` | 250 | 68 | 6 | One 200-line `try` |
| `horizon.eye` | 249 | 43 | 5 | Contains `look`, 167 lines |
| `focus.run` | 229 | 67 | 6 | One 189-line `try` |
| `restack.run` | 226 | 75 | 5 | One 114-line `with`; touches no hardware |
| `patrol.run` | 225 | 41 | 4 | A 66-line loop and its ending |

## Verdicts on R09 to R17

| ID | Verdict |
|---|---|
| R09 move documentation | **Open: M6.** GitHub Markdown cannot redirect, but which pages are linked from outside was never counted |
| R10 move research | **Open: M6.** 976 files under `research/` and `nights/` are cited by path from 46 files outside them, and evidence records its own paths; whether any part is free to move is not known |
| R11 agent instructions | **Yes, part:** M4 |
| R12 naming | **Open: M7.** Not surveyed |
| R13 unused code | **Part done:** M1 for what was found; methods and code only unused code calls are M7 |
| R14 duplication | **Part done:** nothing to merge among the copies found; the same job done by different code is M7 |
| R15 coupling | **Done above;** it leads to M2 and M3 |
| R16 packages | **Deferred; judged again in M8.** Names are the interface (`ty`, `policy.py`, hooks, services, 198 quoted names) |
| R17 long functions | **Open:** M5 first; the other 41 over 100 lines are sorted in M7 |

R14: `creep_off` and `creep_back` are the same in both guiders because `phd2.py` answers
as `guider.Supervisor` does; a shared base would tie the PHD2 route, not yet proven with
PHD2 itself, to the one that is. `alpaca._answer` and `direct._answer` (69% alike)
each speak the handset's language for different hardware. The other four near pairs
are 7 to 11 lines of the first function.

## Stages

Each is its own commit, in this order. `ruff check` on the changed files; nothing else
is added to a commit, and there are no tests.

### M1. Unused code
| What | Found | Do |
|---|---|---|
| `stream.opening_due` | Nothing calls it; nothing else in `stream.py` uses `NIGHT_FILE` | Removed, with `NIGHT_S` |
| `feeds.keep_aavso_key` | The key file is read; nothing writes it | Removed; reading stays |
| `goals.quick_depth` | For the observing plan, whose Phase 4 is held (`observing-plan-spec.md`, "Decisions use quick measures") | Keep |
| `colour.picture_from` | Remakes a picture from its kept `-linear.fits`: the only way back | Keep |
| `simulator.PretendPhd2` | How PHD2 guiding was tried (`docs/validation.md`) | Keep |

Also two comments R08 missed because they begin "The tests": `stacking.py:29` and
`guidecam.py:67`.

### M2. The skyline's reading, out of `horizon.py`
A new `skyline.py` holds the file's path and the functions that only read or
calculate: `measured`, `limit`, `in_the_way`. `horizon.py` keeps the survey and
`keep()`, and imports the names back so every caller still works. `config.py` and
`sky.py` import `skyline`. `skyline.py` imports none of the program: `config.py` owns
the path (`skyline_file`) and passes it.
**Safety:** this code decides where the house is in the way. The functions move
unchanged, word for word. Before and after, `./horizon.py --show` must say the same,
and a blocked bearing must still be refused or warned of in a dry run. As it touches
what the mount is kept clear of, it is tried once in the demo (safety invariant 4).
*Done:* the same measurement gives 72 (`horizon.py --show` unchanged; the old and new functions equal at 360 bearings; M2 and M3 still warned of; demo GoTo run), and `docs/architecture.md` has the module.

### M3. A few more links, each read first
| Link | Idea |
|---|---|
| `stacking` to `camera` | `colour`, `is_mono` and `luminance` are array arithmetic: a small module, with `camera` importing the names back |
| `process` to `starwatch` | Only `starwatch.STARS` is used: move the table |
| `simulator` to `mount` | Reads the mount's clock and sums: look, act only if simple |
| `director` to `stream` and `streamlook` | Uses eight or so of their functions: **leave** until the stream needs work |
| `schedule` to `agent` | One call in `fill`: **leave**, it runs the night |

*Done when* the first two are gone or written off here with the reason. A lower
number is not the aim, and afterwards the measurement is repeated and the next five
links worth cutting are named here, not cut: a link is cut only where the piece plainly belongs elsewhere.

**Done, 1 December 2026.** `rawimage.py` holds the three image functions, and the
measuring modules that wanted only those (`depth`, `plant`, `precision`, `streak`,
`companion`, `corners`) take them from it. `watchedstars.py` holds the table, which
`process`, `agent` and `streamlook` read. Both moved unchanged; the largest cycle goes
from 72 to **67** (140 modules, 855 links). `simulator` to `mount` left: the pretend plate
solve needs the mount's clock file, sidereal time and place.

The next five worth cutting, measured on that code and **not cut**. Alone each saves
little; "after" is the cycle with it and those above it gone.

| Link | What it is | After |
|---|---|---|
| `candidates` to `vet` | One constant, `ONE_HALF` | 64 |
| `patrol` to `polaris` | One function, `sun_now`, which belongs with the sky's sums | 62 |
| `alpaca` to `camera` | `PROFILES`, `identify` and `SETTINGS`, in three lines; an extraction must keep which camera a frame names itself as, its settings and its header cards | 59 |
| `director` to `stream` and `streamlook` | The stream's facts (on air, imaging, due soon, night over, transit), apart from the sender and the drawing | 41, with the next |
| `schedule` to `agent` | `discovery_tonight`: the planner's part of `agent` | in the 41 |

The first three are small. The last two are the ones that matter, and both touch code
that runs during a night.

### M4. Agent instructions
AGENTS.md is 4,756 words, 2,442 of them rows of the layout table; `compendium.py`'s
row alone is 199. Every agent loads it all each session.
- Rows over 70 words (7 of them) move their detail to a page for that subject, or to
  the module's own docstring, leaving a sentence and a pointer.
- The safety invariants, the no-testing section and the conventions are **not
  touched**: they are rules, and shortening one changes it.
- CLAUDE.md repeats the jobs rules AGENTS.md has. **Decide** which keeps them;
  recommended: AGENTS.md, as Codex reads only that.

**Done, 1 December 2026.** Seven rows shortened; their detail is in the modules' opening
lines and `docs/skills-and-agents.md`. No row is over 70 words. CLAUDE.md keeps only
Claude's part of the jobs rules. AGENTS.md is 4,257 words, from 4,756; no safety or
testing rule was touched. The row for `.claude/` is in one place, unchanged.

### M5. `restack.run`
The one long function that moves nothing, takes no frame and can be repeated
on kept data. Split at its existing stages into functions in the same file, with
no change in order, arithmetic or messages.
**Done, 1 December 2026.** `run` is the order of work; the stages are `collect`, `measure`,
`choose`, `map_defects`, `prepare_best`, `make_reference`, `register`, `weigh`, `average`,
`trim` and `calibration_cards`, their bodies moved as they were. Saving stays in `run`.

Compared once, on copies of one session and the masters (IC 405, 21 November 2026, 15
frames of 120 s in Ha, 12 stacked): the two `final.fits` equal in every pixel and every
header card, `final.jpg` the same bytes, the same messages, and `restack.json` the same
but for the time taken and the provenance's time. Not compared: several sessions, a
colour camera, frames that would not line up, missing masters. `run` needs a job
round it, as `main` gives it, and did before.

### M6. Can any page or record move? (reading only)
For each page under `docs/`, each folder under `docs/research/` and each night: the
tracked files that cite it, whether code reads or writes it, whether the home page,
`docs/listings.md` or a GitHub issue or release of ours links to it, and, for evidence,
whether a record inside names its own path.
*Done when* this page lists what is free to move and what would be gained, or says
that nothing is. Nothing moves in this stage.

### M7. What the first search could not see (reading only)
- **Unused methods, and chains of unused code:** start from the commands, `ty`, the
  console's table, the hooks and services, and follow calls by name; each candidate
  is read before it is called unused, as `picture_from` and `quick_depth` showed why.
- **The same job in different code:** list the functions of each subject side by side
  and read them: star finding and HFR; sky background and noise; angles, sidereal time
  and separation; frame headers; JSON and log reading; time formatting; waiting for a
  device. Say for each whether the difference is deliberate.
- **Names:** module-level functions whose name does not say what they do where they are
  called (`run`, `guide`, `watch`, `eye`, `image` among them), and one word used for
  two things. Private names are cheap to change; commands, `--json` fields, header
  keys and settings are not and stay.
- **The other 41 functions over 100 lines:** each marked as offline, or running the
  night or hardware, with the piece that would come out first.

*Done when* each has a short table here with the files and lines. What is worth
changing becomes a stage of its own, on the owner's word.

### M8. Packages, judged again
After M3's measurement: which modules lie outside the remaining cycle, whether cut off
from it or with imports running one way only (they use it, or it uses them), and for
those, what their file names are tied to. Then say yes, with a first
group, or no, with the reason.

M6, M7 and M8 each name the commit they examined.

## Not in this plan

Splitting `shoot.image`, `focus.run_motor` or `guider.guide`: they run the night, they
are proven only on the telescope, and CLAUDE.md records what three quick fixes did to
M33's framing on 5 November. When a feature next needs `shoot.image`, its run state
(the dict and the one-item lists) is the first piece to take out.

## To decide

M6 to M8 change nothing and can run at any time. (Recommended: M7 first.)
