# Maintainability plan

Status: **M1 to M8 and N1 to N7 done, 1 December 2026; what is left by choice is at the end.** Written 1 December 2026, after the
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
- CLAUDE.md repeats the jobs rules AGENTS.md has. They go in AGENTS.md, as Codex reads
  only that.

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
but for the time taken and the provenance's time. Both
named commit `2669ed4` with uncommitted changes: both ran from that one checkout, the old
`restack.py` as a copy beside it. Not compared: several sessions, a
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

## What M6 to M8 found

Read at `ee34be0`, 1 December 2026. Nothing was changed.

### M6: pages and records
Counted by file name in the tracked text (Dark Star's raw output apart), in our GitHub
releases, issues and discussions, and in the owner's site. A common name (`README.md`,
`data.md`) counts too high.

- Our GitHub has no issues or discussions. Release notes name about 24 of the files; the
  owner's site links `focuser.md` and `results.md`. GitHub's two-week traffic shows single
  visits to eight pages, two of them night files. Other sites' links cannot be counted.
- **Tied by code:** `research/` (investigate.py writes the leads and its README; `agent.py`
  fetches the folder), and the pages named in modules' comments.
- **Free to move, cited only from the index or one other page:** `cloudsensor`,
  `latitude-bolts`, `deep-research-report`, `indi-2517-plan`, the three `siril-2004` pieces
  and logs, `focuser-build`, the incident of 24 November, `helping-the-community`, this
  plan and the readability plan. `handset-setup.mp4` is named by nothing in it.
- **Gain:** about 12 fewer of 68 files at the top of `docs/`. **Worth doing only for** the
  Siril, INDI and outside-report files, which are work on other projects
  (`docs/upstream/`). The rest are guides or faults people search for: leave.
- Nights and research: leave. 16 of 20 nights' folders or files are named in three or more
  places, and nothing is gained by moving the others.

### M7: code
**Unused.** Following names from the commands, `ty`, the console and the hooks through
3,434 functions and methods leaves 12 never reached by name. Read: five are the web
handlers' `do_GET`, `do_POST` and the like, called by Python; three more are called only by
those; `host.open_file` is called by one of those; and `picture_from`, `quick_depth` and
`PretendPhd2.lose_star` are kept on purpose (M1). **So none found to remove.** A name
shared with something used hides an unused one, so this is not proof.

**The same job, different code.**

| Job | Where | Deliberate? | Worth doing |
|---|---|---|---|
| Reading a run's `frames.jsonl` | `stacking.read_log`; again in `goals._log`, `outcome.frames_log`, `precision` (twice) | **No.** `read_log` leaves a damaged line out and says so, and takes a frame's later entry. All the others stop on a damaged line; `goals` and `outcome` keep both of a repeated frame's entries, `precision` the later. In the 159 logs on the laptop on 1 December there is no damaged line and no repeated frame | **Yes:** N2 |
| Reading a file of JSON lines | `jobs._lines`, `agentlog`, `clouds` (several), `guidelog`, `ladder` and others, about 30 places; some skip a bad line, some drop the whole file | Mixed | Yes: one reader in `records.py` that skips and counts bad lines; moved to as each is touched |
| Angle between two places | `sky.separation`, `streak.separation` (the same sum), `moved.separation` (plain numbers), `vet.separation` (arcseconds) | `vet`: yes, the haversine form, and it says why. `moved`: yes, no numpy. `streak`: no | `streak` only, small |
| The Sun's height | `polaris.sun_now`, `calibrate.sun_altitude`, and inside `mount` twice | `mount`: yes, it is safety. `calibrate`: no | Yes: one `sun` function beside the sky's sums, which is also the `patrol` to `polaris` link. `calibrate.py` does not itself import `sky`, which is what keeps astropy offline; whether something it imports does was not followed |
| Bearing from hour angle and Dec | `focus.bearing` and `landmark.altaz` through `polaralign`, `mount.behind` by its own sum | `mount`: safety, leave | No |
| Spread by 1.4826 x MAD | 67 places in 29 modules, three of them functions (`darktest.robust`, `precision.robust`, `guider.background`) | Mostly: different samples, floors and empty cases | No: one line each, and the differences are the point |
| Finding stars | `stacking.find_stars`, `skywatch.star_places`, `guider.find_star`, `focus`'s own | Yes: round stars, any star in cloud, one guide star, doughnuts | No |
| Reading one JSON file or nothing | `_read` in `jobs`, `activity`, `live`, `obligations`, `director`, `agent` | Each gives a different empty answer | No |
| Clock words | `jobs._clock` ("UT"), `streamchat.clock_words` and `streamlook.utc` ("UTC"), `companion._clock` (its zone) | Two stream ones: no | `streamchat` to `streamlook.utc`, only if touched |

**Names.**

| Finding | Worth doing |
|---|---|
| 52 modules have a `run`: each is that command's work, reached as `module.run`. 12 have `measure`, 7 `watch` | No: the module says which |
| `restack.calibration_cards` (new in M5) and `stacking.calibration_cards` are different things | **Yes**, mine to fix: `restack.calibration_of` or the like |
| `focus.find_stars` turns the motor until stars show; `stacking.find_stars` finds them in a picture | **Yes**: `focus.search_for_stars`; private to `focus.py`'s commands, check the stream's use |
| `horizon.eye` makes the function that looks; `horizon.moved` moves a skyline, beside the module `moved` | Yes, small: `looker`, `skyline_from_elsewhere` |
| `live.py` (settings), `liveview.py`, `watch.py` (webcam), `skywatch`, `starwatch`, `runwatch` | No: file names are commands |

**Found on the way:** with no job open, `jobs.current().progress` is a function, so code that
sets `progress["steps"]` fails. `restack.run` does that; its callers were looked at by
name only (`plant`, `starwatch`, `shoot` and `patrol` each open a job somewhere).
One line in `_NoJob` mends it.

**Functions over 100 lines: 40** (methods included, `restack.run` gone).

| Kind | Which |
|---|---|
| Offline, no hardware | `clouds.approach` 189, `difference.subtract` 125, `colour.linear_narrowband` 121, `tonight.weather_report` 115, `rain.look` 113, `colour.combine` 111, `colour.run` 110, `agent.recommend` 108, `clouds.score_lines` 104, `guidegraph.draw` 102 |
| The job supervisor | `jobs.supervise` 153 |
| Sums for the mount's home | `mount.home_fit` 108 |
| Hardware, or runs the night | the other 28: the seven named above, `schedule.run` 192, `keeper.serve` 182, `horizon.run` and `trace`, `polaralign.run`, `polaris.align`, the guider's, the focuser's and focus's others, `camera_test.run`, `mount`'s others, `AltairCamera.frame`, `main`s of `shoot`, `schedule`, `guidecam`, `focuser` |

| Next, offline | Piece to come out first | Check |
|---|---|---|
| `clouds.score_lines` | Its 66-line loop over predictions: judge one | Its lines the same before and after on the kept records |
| `colour.combine`, then `run` | Reading and denoising each band; matching; writing | One kept picture remade, as M5 was |
| `difference.subtract` | Alignment and scale, the subtraction, reading the peaks | One kept pair subtracted again |
| `clouds.approach` | Its two inner functions, and the steering | Harder: it reads live pictures. Later |

The rest read in order and are long for their steps; leave.

### M8: packages
140 modules: 67 in the cycle; 34 below it or beside it that others import; the rest commands
above it or on their own.

| Group outside the cycle | Examples | What ties their names |
|---|---|---|
| Below, libraries only | `config`, `host`, `interface`, `records`, `activity`, `indi`, `guidemath`, `moved`, `tracking`, `rawimage`, `skyline`, `watchedstars`, `cameralock`, `usbpower`, `stacking`, `sky`, `feeds`, `demo`, `direct` | Imports only, in 114, 79 and 64 modules for the first few; `ROOT` from `__file__` in several |
| On their own, commands | `build_catalogue`, `focusdial`, `replay`, `desktopqueue`, `cameras`, `lighttest`, `guidelog` | `policy.py`, schemas, docs |
| Above, commands | `app`, `compare`, `corners`, `darktest`, `streak`, `moon`, `planet`, `panorama`, `precision` | `policy.py`, the console, the runner's lists, launchers |

**Answer: not a package yet; one small group could be.** Commands gain nothing by moving: each needs
a file of its name left in the root. A library moves with no command to keep. The group that could go first is the four with no
state, no command and no import of the rest of the program: `rawimage`, `skyline`,
`watchedstars` and `guidemath`. `moved` and `tracking`, named here before, are out: `moved`
keeps the suspected stall the mount refuses on, `tracking` the drift model and a `ROOT` of its
own. The four take four files of 140 from the root and touch about 17 modules' imports;
`remote.py`, the zip and Windows follow git's list, so should take the folder. Being in the
cycle does not stop a module being grouped; it makes the group pull in the rest, so the
**recommendation is still the next links first** (67 to 41).

## Proposed next, for the owner's word

| | Work | Risk |
|---|---|---|
| N1 | `_NoJob` given a `progress` of its own, one to each instance; `restack.calibration_cards` renamed | Low |
| N2 | `frames.jsonl` read by `stacking.read_log` in `goals`, `outcome` and `precision`. On every log kept here the answer is the same. A damaged line would be left out and said, where today those three stop; a repeated frame would count once in `goals` and `outcome`, where today it counts twice. **Those two changes are for the owner to accept** | Low to medium: science reads it |
| N3 | The three small links, with one Sun function for `patrol`, `polaris` and `calibrate`: the same place, astropy settings and frame as now. `mount`'s own Sun checks are not touched. The `alpaca` link keeps which camera a frame names, its settings and its cards | Low to medium |
| N4 | `clouds.score_lines`, then `colour.combine` and `colour.run`, split, each compared once if allowed; `difference.subtract` after them | Medium |
| N5 | The stream's facts out of `stream` and `streamlook`; `discovery_tonight` out of `agent`. What moves is written here and agreed before any of it does | Medium to high: runs at night |
| N6 | The four libraries in a folder, with their imports changed and no copies left in the root | Medium: after N5 |
| N7 | Siril, INDI and the outside report to `docs/upstream/` | Low |

## Not in this plan

Splitting `shoot.image`, `focus.run_motor` or `guider.guide`: they run the night, they
are proven only on the telescope, and CLAUDE.md records what three quick fixes did to
M33's framing on 5 November. When a feature next needs `shoot.image`, its run state
(the dict and the one-item lists) is the first piece to take out.

## Done since

1 December 2026: **N1**, **N2** (its two changes accepted by the owner; all 159 logs read the
same; a missing log is treated as before), **N3** (`camerainfo.py`, `sky.sun_now`, `ONE_HALF` in
`candidates`; the cycle is **59** of 141 modules) and **N7** (`docs/upstream/`, no pointers left: nothing
of ours was found to link the old places). N5 and N6 not started.

`polaris.sun_now` is gone: nothing in the repository calls it. The log reader leaves out a line that is not
JSON; a line that is JSON but not a record would still stop it.

**N4.** Bodies moved as they were:

| Function | Lines before | Now | Moved out |
|---|---|---|---|
| `clouds.score_lines` | 104 | 40 | `_judged`, one prediction |
| `colour.combine` | 111 | 56 | `_denoised`, `_line_up`, `_with_detail`, `_cropped` |
| `colour.run` | 110 | 51 | `_refuse_no_effect`, `_suffix`, `_settings`, `_keep_linear` |
| `difference.subtract` | 125 | 97 | `_plant_fakes`, `_candidate`, `_count_planted` |

Compared once, old against new, on copies. The scores: the same 2,541 lines over 60 days. IC 405
in SHO: the picture and its linear file the same bytes, the record the same but for its time. M33
on its reference, with and without 200 planted stars: the same significance image and record.
Not compared: LRGB, the stretched mix, GraXpert, Dark Star, filters that do not overlap.

## N5: what would move (for agreement, nothing moved)

**A. `onair.py`, what is happening, as the stream sees it.**

| From | What |
|---|---|
| `stream.py` | `broadcasting`, `observatory`, `phase`, `imaging`, `latest_age`, `seeing`, `runner_alive`, `due_soon`, `night_over`, and the constants `BETWEEN_S`, `START_S`, `SCHEDULE_OLD_S` |
| `streamlook.py` | `focus_stream_state` and `polar_stream_state` with what they read files with, and `transit_for` |

`director` then imports `onair`, not the sender or the drawing; `stream`, `streamlook` and
`streamchat` take the same names from it, so what is said and when it goes on air is the same code.
Stays: sending, drawing, the presenter, the chat. To look at first: the two state functions
import `focus` and `polaralign` for their file names, so `onair` is not low-level until those
names are somewhere lighter, and the constants are used by both files.
**On a night:** on air or not, and which scene, must not change; no frames, mount or sensor are touched.

**B. `programmeplan.py`, the discovery fields' times tonight.**

| From | What |
|---|---|
| `agent.py` | `discovery_tonight`, `watches`, `programme_fields`, `last_run`, `PROGRAMMES` |

`schedule.fill` imports it instead of `agent`, so the runner no longer needs what serves programs.
`agent` takes the names from it, and its answers, its schemas and `ty night` do not change. The site
is chosen as `agent._site` does it, demo or real. `recommend`, `night` and the rest stay in `agent`:
they are its answers.
**On a night:** which step fills a gap must be the same: compared on tonight's plan, old against new.

**Order:** B first, small and checked by day. A after it, by day, then looked at on the first night on air.

**Done, 1 December 2026.** B: `programmeplan.py`, tonight's answers the same, real site and demo. A: `onair.py`, with
the helpers the list above left out (`_kept`, `_picture`, `_alive`, `steps_of`, `tonight_best`,
`focus_card`, `polar_card`, `LIVE_S`, `CARD_S`, `ADJUST_S` and focus's `NIGHT_S` of 12 hours), and
`procedures.py`, the two files focusing and polar alignment write and polar alignment's 6 hours,
so `onair` needs neither of them. Before and after: the director's answers, focus and polar
states at 40 and 30 made-up moments, the schedule's, and the pictures of the director's scenes.
**Not seen on air.** The largest cycle is **46** of 144 modules; 41 was forecast, before `programmeplan`
(itself in it) was a module.

Found, not changed: `tonight_best` reads `cache/focus_runs.jsonl`, where the 183M's runs are in
`183m/cache/`, so the stream's "best tonight" leaves them out. Since mended: the stream reads the camera's
own runs, and a focus run names its camera for it.

**N6, done 1 December 2026.** `tylib/` holds `guidemath`, `rawimage`, `skyline` and `watchedstars`, the same files
byte for byte, with their imports changed in 18 modules and nothing left in the root. Every root
module but `tour` imports, from another folder too; `horizon.py --show`, a dry run behind the skyline
and the demo GoTo are as before. `remote.py` and the release follow git's list; `pip install .`
installs libraries only, as before. Not run: Windows, a restack on the desktop, the telescope.

M1 to M8 and N1 to N7 are done. **Left, by choice:** `shoot.image`, `focus.run_motor`, `guider.guide`
and the other long functions that run the night; the 46 modules still in one cycle; the pages
and records left where they are; N5 to be seen on air.
