# Second sweep: plan

Status: **done, 1 December 2026: a record. What runs the equipment is not yet seen on a night.** Written 1 December 2026, read at `e815d13`, after the
[maintainability plan](maintainability-plan.md). It covers the twelve questions (S01 to S12) raised
from outside, each measured here; the work is in stages at the end. "**Decide**" is the owner's.
Code not named below was not read. No tests, no CI; `ruff check`
and, where a stage says so, one comparison on copies.

## What was measured

| Question | Found |
|---|---|
| S01 | 140 Python files in the root. **101 are commands, 39 are not.** A command's file must stay at its name |
| S02 | 37 functions over 100 lines, methods included; 7 over 200 |
| S03 | A cycle of 46. Thirteen links, listed below, take it to 25 |
| S04 | About 25 JSON files kept by `write_text`, against the rule that `records.write` keeps them; about 35 readers of JSON lines |
| S05 | Four misleading names found; file names are commands |
| S06 | 150 lines build a path in `cache`; 15 paths are built in more than one place |
| S07 | 274 handlers of any exception; 124 do nothing or give an empty answer; 75 of those have no comment saying why |
| S08 | Little that is dead: 116 sessions still have the old `frames.json`, and the 183C's files are at their old place |
| S09 | 22 pages over 3,000 words; `validation.md` is 17,967 |
| S10 | About 6,850 words are loaded at each start of a session on this rig, 5,362 of them in the repository |
| S11 | Release zip 9.5 MB. `tour.gif` 3.2 MB; the focuser box's print files 2.4 MB; a night picture 0.9 MB |
| S12 | 64 of 101 commands have `--json`; refusals made as plain exits come back as `INTERNAL_ERROR` |

## S01 Packages

**The limit.** Moving every file that is not a command would leave 101 in the root. Of the 39, `config` fixes
`ROOT`, `agent` is classed in `policy.py`, and these are tied as well:

| Group | Files | What ties them | Verdict |
|---|---|---|---|
| Broadcast | `director`, `onair`, `streamlook`, `streamstory`, `streamchat`, `narrator`, `mission`, `clips`, `twitch` | 66 import sites; six importers outside (`stream`, `mount`, `patrol`, `schedule`, `moon`, `lucky`); `streamlook` finds `stream-targets.toml` from its own place | **Yes: P1.** `youtube`, `testmode` and `stream` are commands and stay; `procedures` is written by focusing and stays |
| Planning | `windows`, `programmeplan`, `footprint`, `demo`, `sky`, `feeds` | `sky` finds `data/targets.csv`, `programmeplan` finds `programmes/` and `demo` a picture from their own places; `sky` has 21 importers | **Yes, second: P2,** without `sky` and `feeds` |
| Small pieces | `lunar`, `mineral`, `moved`, `tracking`, `refocus` | `moved` keeps the suspected stall the mount refuses on; `refocus` starts `focus.py` from its own place | `lunar` and `mineral` **yes (P2);** the other three stay |
| Hardware | `camera`, `camerainfo`, `cameralock`, `altair`, `indi`, `direct`, `usbpower`, `filters`, `guider`, `simulator` | **The safety hook refuses an inline script by the module names it imports.** From a package the name comes after a dot, and the hook would let it through | **No,** unless the hook is changed first, which is the owner's. A folder `hardware/` also exists, for designs |
| Core | `config`, `interface`, `records`, `host`, `activity` | 397 import sites in 121 modules; hooks import `config`, `jobs` and `records` from the root; the schemas and the version are found from `records`' place | **No:** every file changes for no clearer code |
| Imaging | `stacking` | 40 importers, and a worker process for each core | No: one file |

P1 and P2 take **15** files: 140 to 125. Under 110 needs the core and the hardware groups, or commands moved.
A command in a package needs a launcher left at its old name, which takes no file away.

**Decide:** eight rarely typed tools (`build_catalogue`, `focusdial`, `replay`, `compare`, `lighttest`,
`skylinecheck`, `tour`, `release`) could live in `tools/`. It breaks their names in docs, skills and `policy.py`,
and each needs the root put on its path. They are used only by the docs, `policy.py`,
two schemas, the release skill and (`tour`) the runner's list. Possible; recommended: after the rest.

## S02 Long functions

Read in full: `linear_narrowband`, `weather_report` and `rain.look`. The others in part.

| Function | Lines | Comes out | Risk |
|---|---|---|---|
| `colour.linear_narrowband` | 121 | The sky, the nebula and stars apart, the palette's mix, the star reduction, the record. Its argument `sky` is reused for something else half way down: a name each | Low; compared once, as before |
| `tonight.weather_report` | 115 | The hours' rows; the notes; the verdict (GO, MARGINAL, NO-GO) as one function of plain values | Low; the verdict on the same forecast, before and after |
| `agent.recommend` | 108 | Three inner functions share the lists of steps and of what is left: passed, or a small class | Low to medium; tonight's answer |
| `rain.look` | 113 | Choosing the movement; carrying the rain forward | Medium: live pictures, and the rain alert rests on it |
| `guidegraph.draw` | 102 | Its scales | Low, little gained |
| `clouds.approach` | 189 | The kept answer; the arrival; the stretches | Medium: live pictures |
| `jobs.supervise` | 153 | The record; the SSH wrapping; waiting its turn; running the child | Medium: `jobs.py` carries a core shared with the owner's other projects, so it is changed there or not at all |

**Those that run hardware.** The order of what is sent does not change; a calculation comes out only if it
touches nothing.

| Function | What can come out | What stays |
|---|---|---|
| `shoot.image` | The guiding cards written into a frame's header, about 20 lines from plain values; `more`'s cloud and time decisions, as a function of plain values giving an answer and its words | The order of re-centring, dithering, opening and warming the camera, and every `break` |
| `focus.run_motor`, `guider.guide`, `horizon.eye`, `keeper.serve`, `schedule.run`, `patrol.run` | "Q3: what can come out", below | The same |

A change to `shoot.image` says in its commit what it does to framing, temperature, minutes and the mount's safety.

## S03 Links

Cut one after another; alone, most save nothing.

| Link | What it is | Cycle after |
|---|---|---|
| `collimation` to `focus` | Takes `luminance` from `focus`: from `tylib.rawimage` | 46 |
| `horizon` to `skywatch` | `star_places`, sums on a picture: to `tylib` | 45 |
| `guider` to `guidecam` | One constant, the camera's model | 44 |
| `refocus` to `focus` | One path, `FOCUS_LOG` (S06) | 44 |
| `onair` to `transits` | The kept archive of planets, read as a table | 40 |
| `altair` to `camera_probe` | The look at a camera after a lost frame: given to it by whoever opens it, not imported | 37 |
| `history` to `depth` | `measurements`, `fit` and `predict`: the depth model | 37 |
| `reference` to `footprint` | Two calls | 36 |
| `obligations` and `outcome` to `goals` | What a field's goals are, read from `programmes/` | 33 |
| `schedule` to `storage` | The disk's words and its tidying | 32 |
| `mosaic` to `mount` | `last_solve` and `find_target` | 31 |
| `simulator` to `mount` | The pretend solve's clock, place and wrap | 25 |

The first five are small and come first. `find_target` and `last_solve` read catalogues and a record, and move
nothing, but `mount.py` is the mount's safety, so taking them out is a stage by itself with a demo run. The
`altair` link is on a camera fault's path: last.

## S04 Records

- **Writing.** These keep JSON with `write_text`, so a crash leaves half a file: `live`, `moon`, `ladder`,
  `lucky` (two), `mineral` (two), `guidegraph`, `guider` (four), `schedule`, `focuser`, `mountprobe`, `starwatch`,
  `camera_probe` (three), `usbguard`, `usbpower`. Each to `records.write`, with no schema added. `guider`, `clouds`
  and `serve` also write a scratch file and swap it, which is safe: leave those. Low risk; the guider's files are
  used while it guides, so they are done by themselves.
- Before any of them moves, each is put in a table here: who writes it (one process or several), how often, and whether
  it is waited on. `records.write` uses one `.part` name for a file, so two writers at once would meet in it, waits for
  the disk, and on Windows may wait 5 s for a reader. A file written by two, or many times a minute, may be better
  as it is.
- **Reading.** One `records.lines(path)`: the entries, with bad lines left out and counted, nothing if there is no
  file. For `agentlog`, `clouds` (seven), `guidelog`, `ladder`, `collimation`, `alert`, `moved`, `focus` (two),
  `windows`, `streak` and `lighttest`. **It changes what some do with a bad line** (a whole file dropped becomes
  one line dropped), so each change is listed
  here and agreed first. `stacking.log_entries` stays: it also keeps one entry
  a frame.

## S05 Names

`focus.find_stars` (it turns the motor) to `search_for_stars`; `horizon.eye` to `looker`; `horizon.moved` to
`skyline_from`; `colour.linear_narrowband`'s second `sky`. Each is used in one or two files. `run`, `main`,
`measure` and `keep` in many modules are read as `module.run`, and stay.

## S06 Paths

Fifteen paths are built in more than one place, among them `last_solve.json`, `transients.json`, `keeper.json`,
`guide.json`, `schedule.runner`, `pointing.json` and `drift_model.json`; the stream's "best tonight" was wrong
because one of two such paths was. `procedures.py` already holds two. Make it `kept.py`: the shared paths only,
each once, as functions where the camera decides. A path used in one module stays there. Low risk; the demo's and
the rigs' folders as now.

## S07 Exceptions

Read: 22 of the silent handlers in the mount, camera, guider, run and job code. Most guard a record or a picture
that is never worth stopping for, and are right. To change:

| Where | Now | Change |
|---|---|---|
| `altair.py:419` | A camera opened only to watch is told to hold its cooler off; if that fails nothing is said | First, what going on means: `camera_test.py --watch-cooler` asks for the cooler off, and only watches. Refuse, warn or try again is the owner's, once that is set out |
| `shoot.py:1490`, `1511` | A block's or a session's end not marked in the schedule, silently | Say it once |
| `mount.narrowband_in_path` | Any failure reads as "no narrowband filter" | Say why, same answer |
| `jobs.py`, `put` and `_save` | A job's record not written, silently | Shared core: raised there, not here |
| The other comment-less ones | Not read | One module at a time; each gets a comment saying why, a narrower exception, or words |

`BaseException` is caught in 22 places; those are read in the same stage. No handler round hardware is narrowed
without knowing what the library raises.

## S08 Compatibility

Kept, because it is in use: `frames.json` (116 sessions), `LEGACY_CAMERA` and the 183C's old folders (not moved),
the old single `[camera]`, installs from before 0.4.3. `interface.run` still turns a plain `SystemExit` into
`INTERNAL_ERROR`: S12 shrinks the need. Searching for words such as "legacy", "older" and "from before" found no
dead fallback; code that is old without saying so would not show. **Nothing to remove now.**
**Decide:** running `./cameras.py move-183c --go` would let part of it go later.

## S09 Documentation

| What | Do |
|---|---|
| Specs that are built (`gui`, `windows-port`, `job-reporting-spec`, `observing-plan-spec`, `mono-upgrade`, `skills-and-agents`, `image-processing-spec`) | Stay at their addresses; `docs/README.md` says what each is |
| The three tidy-up plans | To `docs/development/` when this one is done; nothing of ours outside the repository was found to link them |
| The incident of 24 November | To `docs/records/` |
| `validation.md`, 17,967 words | "Current conclusions" stays. **Decide:** the dated account to `docs/validation/` by month, each old heading kept in place as a line that links on |
| `docs/agents/commands.md`, 8,839 words, four lines of over 1,500 characters | The long lines' detail to the page for their subject |

## S10 What an agent loads

Each time: AGENTS.md 4,257, CLAUDE.md 1,105, the owner's local file 600, the memory index 885.

- AGENTS.md's table, about 1,950 words: a row that only describes goes, as `docs/architecture.md` has it; a row
  with a rule or a command stays. About 900 words off is a guess. Each row shown to the owner first.
- CLAUDE.md, "Things that span several files": the data folders and the skyline are in the architecture page now; a
  pointer. About 150 words.
- The safety invariants, the no-testing section and the conventions: **not touched.** The owner's own files: theirs.

## S11 Assets

- `docs/handset-setup.mp4` (0.5 MB) is linked by nothing in the repository but the plans. **Decide:** link it from
  [First night](../first-night.md), recommended if it still shows the handset rightly, or drop it.
- The print files (2.4 MB) could be left out of the zip: GitHub keeps them, and the design's source (`.scad`, the
  README) stays in.
- `tour.gif` is the README's: stays. The history keeps every old file; it is not rewritten.

## S12 Commands

- **Refusals.** A `raise SystemExit("words")` in a command that has `--json` becomes `INTERNAL_ERROR`, though it is a
  plain refusal. `calibrate.py` has 12, `camera_test.py` three, `restack.py` one. Each gets a `Refusal` with an existing
  code; a new code only where none fits, with its row in `interface.py` and `docs/agents/state-model.md`. The
  words and the exit code do not change; each changed code is listed.
- **Eleven commands make their own JSON** (`alpaca`, `companion`, `console`, `doctor`, `jobs`, `ladder`, `mount`,
  `phd2`, `policy`, `schedule`, `tonight`). `mount` and `doctor` stay. The others are read, and changed only if
  `interface.main` gives the same answer.
- 37 commands have no `--json`. Not a fault: added when something needs it.
- Options that mean one thing under several names were not surveyed.

## Q3: what can come out

Each function read in full. "Pure" is plain values in, a value or words out: no device, file, clock or message. The ones
marked Yes (a, b, c, d, f, i) were moved on 1 December 2026, each its own commit.

| | From | What comes out | Lines | Stays, and must be in the same order | Recommended |
|---|---|---|---|---|---|
| a | `shoot.image` | The guiding cards: from `went` and `settled`, the header's cards in their order | 17 | `supervisor.during` called before it; the wheel asked again before that; `sxwheel.cards` | **Yes.** Pure |
| b | `shoot.image` | The cloud part of `more`: from whether the run goes through cloud, whether it is already waiting and for how long, whether the last frame was kept: stop, wait, say it again, or re-centre | 20 | Every check before it, in its order: told to stop, orders, focus, time, accepted frames, the Sun and the limits. The words, and `told`, are set where they are now | **Yes.** Pure if the words stay |
| c | `keeper.serve` | The words of how the warm-up ended, from its four figures and flags | 25 | `warm_up`, the last reading and the close; the phone told after | **Yes.** Pure; the words say when it is safe to switch off, so not one may change |
| d | `focus.run_motor` | The dry run's answers | 45 | The refusals before it; nothing is opened before it | **Yes.** It looks for the port, and opens nothing |
| e | `focus.run_motor` | Reading `--practise`'s places | 4 | The refusal after it | No: too small |
| f | `guider.guide` | The RMS of the last frames; a dither's part along RA; why a star found is not used (saturated, jumped) | 14 | The pulses, the orders and the heartbeat: the loop as it is | **Yes,** three small ones. Pure. The guider closes a loop on the mount, so after a through d |
| g | `horizon.eye` | Nothing: what is pure is already out (`read_day`, `read_night`, `read_torch`, `aim_doubt`); the rest is moves, frames and one shared state | 0 | All of it | No |
| h | `schedule.run` | Whether a step ended well, from its exit code and command | 3 | All of it | No: too small |
| i | `patrol.run` | Putting the time left into a `shoot.py` command; reading `--colour-at` | 12 | The GoTo, the frames and the search | **Yes.** Pure, the time left being worked out before |
| j | `patrol.run` | The plan (up to `--plan`'s answer) | 45 | The claim on the mount, after the lock and the readiness are checked | Not now: it reads the network and the devices, and the readiness it finds is what stops a patrol |
| k | `shoot.image` | Why a frame's end means a pause (re-centre, dither, drift, hold, focus) | 25 | | No: each test calls the next only if it must, and two of them change what is kept |

**What each would do on a night.** a, b: framing, sensor temperature, minutes and the mount's safety the same,
as no order of exposing, dithering, centring or cooling changes; b is the one to watch, as its answer ends or goes on
with a run in cloud. c: the cooler's ramp and the close are not touched. d, i: nothing before a move changes. f: the
pulses sent are the same. Each is its own commit, read against the old lines, and seen on the first night after.

## Stages

Each is its own commit or few.

| | Stage | From | Risk |
|---|---|---|---|
| Q1 | `broadcast/` | S01, P1 | Medium: the director's answers and scenes compared; `mount` imports `director` |
| Q2 | `colour.linear_narrowband`, `tonight.weather_report`, `agent.recommend` split | S02 | Low; one comparison each if allowed |
| Q3 | Long functions that run hardware read, and what is pure listed here with what it would do to the code round it; agreed before any of it, `shoot.image`'s two included, is moved | S02 | Reading: none. The two: medium |
| Q4 | Five small links, `kept.py`, names | S03, S05, S06 | Low |
| Q5 | `records.write` where it is missing; `records.lines` | S04 | Low to medium |
| Q6 | The cooler's silence and the others named; then the unread handlers | S07 | Low to medium |
| Q7 | Refusals with codes | S12 | Low; a changed code is a change for a program reading it |
| Q8 | `windows`, `programmeplan`, `footprint`, `demo`, `lunar` and `mineral` in packages | S01, P2 | Medium |
| Q9 | The middle links: `goals`, `depth`, `storage`, `footprint` | S03 | Medium |
| Q10 | `find_target` and `last_solve` out of `mount` | S03 | **Mount:** demo first; the limits and the lock do not move |
| Q11 | `altair` to `camera_probe`, `simulator` to `mount` | S03 | Camera faults; the demo |
| Q12 | Agent files, docs, the zip | S09, S10, S11 | Low |

**What it would come to.** 125 files in the root, after Q1 and Q8 (one fewer or more as new small modules come out
of the rest). A cycle of 25 to 30. Under 110 files would mean moving the core, the hardware or commands, for the
reasons above; a target alone is not one.

**Services.** The status page and the stream hold old code in memory beside moved files: a request failed that way
on 1 December. They are restarted straight after each stage that moves a file, never while a run or a broadcast is on.

**On a night.** No stage goes in while the telescope is out. Q1, Q3, Q8, Q10 and Q11 are watched on the first
night after.

**Q2, done.** The three functions are 56, 46 and 47 lines, from 121, 115 and 108. The same before and after on 24
pictures from a crop of IC 405's real stacks (12 with a stand-in for Dark Star, which is not installed here, 12 without
star removal), 3,000 made-up nights' reports, every input of the verdict (320) and 5,000 made-up plans.

**Q1, done.** `broadcast/` holds the nine files, moved whole but for their imports, and `streamlook` takes the root from
`config`. 131 files in the root. The director's answers, the focus and polar states, tonight's plan and the 16 scenes are
the same before and after. Not seen on air.

**Q4, done.** The five links are cut: the cycle is 40, from 46, counted over the root and both packages (it was 46 before
Q1 as well; an earlier figure of 42 left the packages out). Shared paths are in `filepaths.py`, which was
`procedures.py`; the name `kept` is a local in too many places. `jobs.py` keeps its two paths (a shared core), and
the agents' hook its one. `focus.search_for_stars`, `horizon.looker` and `horizon.skyline_elsewhere` (`skyline_from`
was taken). The stream now reads the kept list of planets as it is, however old, and never asks the archive.

**Q5, done but for what changes an answer.**

| Writer | Who writes it | How often | Done |
|---|---|---|---|
| `live` | A person's command | Seldom | `records.write` |
| `moon`, `ladder`, `lucky` (two), `mineral` (two), `mountprobe`, `focuser`'s bench, `camera_probe` (three) | The one command running | Once or a few times a run, after the frames | `records.write` |
| `guidegraph` | One command | After a graph is sent | `records.write` |
| `guider`: calibration steps (three), the check | Who holds the guide camera | At the end of a calibration, test or check | `records.write` |
| `schedule`, the guard's last look | The guard's timer | Each look | `records.write` |
| `usbpower` | One command | When a camera's port is found | `records.write` |
| `guider`: state, orders, answers, who holds it | Several processes; the state each second | Many times a minute | As they are: a scratch file and a swap, no wait for the disk |
| `usbguard` | Several processes, while the mount or the wheel is opened | Each opening | As it is: two writers would meet in one `.part`, and a lock there could hold up the mount |
| `starwatch`'s manifest | One command | Once | As it is: a published file, its bytes unchanged |
| `mount`'s recording, first line | One process | Once, before anything reads it | As it is |

`records.lines` reads for `agentlog`, `guidelog`, `alert`, `moved`, `focus` (two) and `windows`, which already left out a
bad line. The rest would change, so are as they were:

| Reader | A bad line now | With `records.lines` |
|---|---|---|
| `clouds`: the history, scores, looks and frames (five) | The whole file counts as empty | That line left out |
| `clouds`: the last predictions and horizons (three) | Reading stops there, so a prediction may be kept twice, or no earlier one found | That line left out |
| `ladder` | The frames after it are not counted | That line left out, and a longer exposure may pass |
| `collimation --history`, `streak`, `lighttest` | The command fails | That line left out |

The `clouds` ones, `collimation` and `streak` were then moved, each saying how many lines it left out (`records.lines`
tells its caller if asked). `ladder` and `lighttest` stay: a missing frame there should stop it. `live.py` changes its
settings under the file's lock; a missing or damaged file is begun again, as before.

**Q6, done.** Every handler of `BaseException` was read: each raises again or hands the failure on. Of the silent ones
with no comment, most are under a docstring that says why, or guard a record or a picture. Changed:

| Where | Now |
|---|---|
| `altair`, `camera_test`: the cooler told to stay off, and it would not | Said. The camera is still opened: the watch's own alarm, when the sensor falls or the cooler draws, is what it is for, and refusing would take that away. Nothing sent to the cooler changes |
| `shoot`: a block or the session not marked on the schedule | Said |
| `focus`: a filter's offset kept with no temperature | Said |
| `mount.narrowband_in_path` | Says why; same answer |
| `stream`: the YouTube broadcast not opened | Said |

**A fault found.** A `Refusal` is a `SystemExit`, so `except Exception` does not catch it, and some handlers meant
to carry on did not. Mended:

| Where | Before, on a refusal | Now |
|---|---|---|
| `patrol.known_novae` | A mosaic patrol did not start if the Rochester lists could not be fetched | The last list kept, or none, and said |
| `patrol`: a panel's search in the background; `--sweep` | The rest of the patrol or sweep ended | That panel or session is said, and the rest go on |
| `schedule`: ranking, the sky, what is owed, the outcome, the path's words | The runner ended | Carries on as its comment says |
| `footprint` (two), `programmeplan` | Refused for a name not in the catalogue | No place; the one name |

Handlers elsewhere that may meet a refusal were not all followed. **On a night:** no change to framing, the sensor's
temperature or the mount's safety; a patrol or the runner goes on where it ended, so minutes are saved.

**Q7, done.** Sixteen plain exits are refusals with codes; the words and the exit code (1) are the same.

| Code | Was `INTERNAL_ERROR` |
|---|---|
| `INVALID_REQUEST` | `calibrate`: bias or several exposures for the wrong camera, a bad-pixel map for the 183C, the Sun up, bright darks (two), a bias at zero; `camera_test`: no reading, set point too cold, no device |
| `CALIBRATION_MISSING` | `calibrate badpixels` with no darks |
| `FILTER_NOT_CONFIRMED` | `calibrate flat` with no filter confirmed |
| `NO_SKY` | `calibrate flat`: the sky never bright enough, hardly any light |
| `NO_USABLE_FRAMES` | `calibrate`: no flat kept; `restack`: too few stars in every frame |

In a schedule step, a filter not confirmed or a calibration missing now counts as a fault, not as cloud.
The commands that print JSON of their own give an object, not the envelope, so `interface.main` would change every one:
all stay.

**After Q7, changed.** `CALIBRATION_REFUSED` is the code of six of `calibrate`'s refusals, and is never put down to cloud.
`INVALID_REQUEST` itself can be: the guider's lost star and a step whose own command stopped both use it. A list of
novae that cannot be had is "not known", in the order and on the console. A refusal about the motion lock, the site, the
settings or the Sun is not passed over while choosing a step.

**Q8, done.** `planning/` has `windows`, `programmeplan`, `footprint` and `demo`; `moonwork/` has `lunar` and `mineral`. 125
files in the root. `lunar` and `windows` moved without a change, `mineral` with one import.

**Q9, done.** The cycle is 34, from 40, over the root and the packages. `goals` is out of it: what it takes from `depth` and
`reference` is in `planning/depthmodel.py` and `planning/keptrefs.py`. `reference` takes a frame's geometry from
`tylib/skyframe.py`, `history` the depth model, and `schedule`, `moon` and `colour` the disk from `planning/disk.py`;
`storage.py` is the command. The old names still answer.

Q8 and Q9 before and after, with the same settings: the depth model from 71 measurements, every goal, the footprints,
the programmes' fields, the disk's answers, the setup costs and a made-up Moon's disc are the same. A demo GoTo ran.

**Q10, done.** `planning/targets.py` has `find_target`, `last_solve` and the place's angles; `mount.py` offers the same names,
and the limits, the Sun, the lock and every move stay in it. All 3,522 known names, the last solve and five dry
runs are the same; a demo GoTo, and one centred by the pretend solve, ran.

**Q11, done,** in two commits. The simulator takes its clock's path from `filepaths` and its angles from `planning.targets`.
The camera's link was cut a step further on than planned: `camera_probe` no longer needs `camera_test`, so `altair`
still calls the probe itself after a lost frame and `altair.py` is unchanged. The cycle is **24**. Root files: **125**.

**Q12, done.** The finished plans are in `docs/development/`, the incident of 24 November in `docs/records/`. The four
long lines of the agents' commands are points with the same words, but one stale sentence (that guiding was not
built). CLAUDE.md's skyline item points to the architecture page. The release zip leaves out the focuser box's print
files, and says where they are.

AGENTS.md's table lost the thirteen rows that only describe a module (the architecture page has each), and gained one for the
packages. `validation.md`'s fifteen dated accounts are in `docs/validation/` by month, each old heading kept with a link
to its account. `handset-setup.mp4` is gone: nothing linked to it, and it showed the place on the handset's screen.

**The core and the hardware** are not ruled out for ever: not in this plan.

## Found on the way

- The safety hook's list lacked eight modules that drive equipment, and missed one imported from a package or in a
  list. Mended 1 December 2026. It does not stop a script in a file, and is not meant to: the limits are in the code.
- `./mount.py --demo` wrote the real `cache/target.json` and the activity files: a demo GoTo of 1 December showed as
  the stream's target. Mended that day: both go under `cache/demo/`, so setting, marking, reading and clearing are all
  apart. `TY_DEMO=1` already kept its own. A demo GoTo and home left the real ones unchanged.
- In `keeper.serve` the printed cooling line, with "is the camera's 12 V lead plugged in?", was under an `elif` never
  reached when the keeper runs as a job with a temperature to read. Mended 1 December 2026; not yet seen on the camera.
- `onair.transit_for` could ask the archive over the network from inside the stream's own look. Mended with Q4.

**Taken back,** 1 December 2026, at the owner's word: the safety hook's longer list (it is as it was before this sweep);
calibration refusals counting as faults and not as cloud; the runner ending on a refusal while choosing a step, which it
now says and goes on.

## The old tests, run once

On 1 December 2026, the ban on testing lifted, the suite removed on 4 November (`506e75b^`) ran on copies with no
network, devices or settings: before both sweeps (`27f2592`) and after (`b94f3b2`). It is not in the repository.

| | Run | Pass | Fail | Skipped |
|---|---|---|---|---|
| `27f2592` | 2,340 | 2,095 | 232 | 13 |
| `b94f3b2` | 2,360 | 2,099 | 248 | 13 |

- **20 more run.** Two tests run once for each documentation page: 30 for pages new since, 10 for pages gone. All pass.
  The other 2,330 are the same tests.
- **225 fail on both,** 23 only after, 7 only before. Of the 225, 214 give the same first error. Of the other 11, five
  look for `focus.find_stars` by its old name; two stop on the Rochester lists before, and get past them after; one is the
  cloud words with no settings, below; three differ in a name, a text or the order of a list.
- **The 23:** 18 patch or call something at its old name or place, two were the harness's, one needed a camera in its
  made-up settings, one calls `opening_due`, removed as unused. The last is `shoot.what_dimmed` ending a run when there
  is no `config.toml`: it fails on the old code too when run alone, so it was there before; mended in `59651af`. The
  other 21 pass once pointed at the right place, `opening_due`'s aside.
- **The 7 that pass only after:** four stopped on the Rochester lists, so the mend to `patrol.known_novae` is seen to work; two
  met a difference in how the code is laid out that they patch; one, a run waiting out cloud, was not followed.
- **What it does not show:** the 225 say nothing new of what they cover, the tests know nothing after 4 November, and no
  equipment was used.
- The full run was at `b94f3b2`. After it came `58d3266` (the rules taken back) and `59651af`; on those only the hook,
  policy, interface, calibration, schedule and dispatch tests and the 23 were run: no new failure.

## Left as it is

The eight tools stay in the root: moving them changes eight commands' names for no clearer code. The 183C's files stay
where they are. Neither is owed.
