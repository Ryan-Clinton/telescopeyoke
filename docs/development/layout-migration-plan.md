# Moving the scripts out of the repository root: audit and plan

**Done, 22 December 2026, on the owner's go** ("tidy this up and test stuff and check stuff and get
audited by gpt and get this done"). What was done differs from the stages below in three ways:
- The commands the code builds name `./scripts/NAME.py`, not `./ty NAME`, so every check that reads
  a script name from a stored command (schedule, dispatch, policy) is unchanged and old stored
  commands still read; `./ty NAME` is what people and the docs type.
- `ty` runs any script by its name (`policy.ty_script`), not only a table of them.
- It was done in one night, each step checked: cb30f014 (config.SRC; no root from `__file__`),
  2888f461 (`ty` and `policy`), 14980f15 (the hooks; the first move had left the guard unable to
  import `policy` and it blocked every tool until the files were put back), abd3d527 (the move,
  the code and the laptop's systemd units), 56e63e3a (docs, skills), 2f433e6f (the desktop).
- Checks at the move: the full suite (768 passed, 3 failed: failures from before the move), the guard
  and policy tests, the demo through `./ty`, every service restarted and each timer's job run once, the
  status page, the desktop's copy run, and the release zip unpacked and its demo run. A later run at
  08:00 gave 740 passed, 2 failed, 29 errors: the same tests, aiming by the real clock.
- After the outside audit of the move (22 December 2026): the schedule and kept jobs read every command
  form as one (`policy.canonical`, at the schedule's load, every step's entry and launch, and a job's
  requeue or owed start), so the setup gate, `--filters`, a guided run's exposure check, the budgets and
  the targets see `./ty NAME` and a pre-move `./NAME.py` as `./scripts/NAME.py`; the root is known by
  its files (`config.ROOT_PROBLEM` refuses motion, stop still goes); the desktop runs each send from a
  folder of its own commit, made whole before it is used (`remote.send_code`, `picture.send_code`);
  the tests have a fixed sky (2026-10-03 20:45 UT, no install skyline) and set the demo when they run;
  every script is tested in every form, with ty's exit codes. Final full suite, 08:44 to 08:48 UT on
  22 December 2026: 952 passed, 0 failed, 5 skipped.

The plan as written before the move follows.

For review (21 December 2026). Nothing here is done yet. It answers the
proposal to move the root's Python files into a source folder, with the
public `./ty` command kept as it is.

## What is there now (measured 21 December 2026)

- 176 tracked files at the root: 155 `.py` scripts and 21 others
  (`git ls-files`). The checkout's root shows 214 entries, because the
  install's own data (`frames/`, `cache/`, `config.toml`, `web/`...) sits
  there too, ignored by git.
- One library folder already exists: `tylib/` (9 modules).
- Scripts import one another as plain top-level modules (`import config`
  128 times, `import interface` 78, `import records` 76). That works because
  Python puts a script's own folder first on its path.

## What depends on the layout

| Dependency | Where | What a move does to it |
|---|---|---|
| `config.ROOT = Path(__file__).parent` | `config.py:12` | It would point at the source folder. `HOME`, `DATA`, `EXAMPLE` and the `config.toml` lookup (lines 13-50) are built from it, so every data path would move. Highest risk. |
| The motion lock `MOTION_LOCKED`, and `LIGHTS_LOCKED` | the repository root, read through `ROOT` | They must stay at the root. If `ROOT` moved and the lock didn't, the check would look in the wrong place and find no lock: the mount would be unlocked. |
| Scripts start other scripts as `ROOT / "mount.py"` | 24 files (`mount.py`, `jobs.py`, `shoot.py`, `restack.py`, `focus.py` most often) | These need a constant for the scripts' folder. A missed one fails when it runs, possibly at night. |
| `policy.py` classifies commands | `script_of()` keeps only the file name (`policy.py:198`) | Survives the move if the file names stay the same. An unknown name is classed `hardware`, so a mistake fails closed. |
| `.claude/hooks/guard.py` | regexes on file names (`focus\.py`, `shoot\.py`, `polaralign\.py`, lines 227-499) | Survives if names stay the same and the regexes allow a folder in front (they allow `/` before the name). Needs a test for each rule. |
| The schedule's commands | `schedule.py` steps are stored as `./shoot.py ...`, `./patrol.py ...` | Stored steps and their docs would be wrong. |
| systemd user units | `~/.config/systemd/user/ty-*.service`: 8 `ExecStart` lines with absolute `…/telescopeyoke/NAME.py` | Not in git. They must be regenerated on the machine at the same moment, or the night-end guard (parks the mount, warms the camera), the rain and satellite watches, and `serve` stop starting. |
| Installers | `install.sh` (`./doctor.py`, `./app.py --install-launcher`, …), `install.ps1`, `ty.cmd`, `try-demo.cmd` | Paths to rewrite. The Windows port needs a run on Windows. |
| The desktop | `remote.py` copies to `~/telescopeyoke-laptop/remote` and runs scripts there | Script paths on the far side. |
| Docs, skills, CLAUDE.local.md | 64 Markdown files and the skills name `./mount.py`, `./landmark.py`… (40 distinct script paths in the skills) | Every command the owner types at the telescope changes. Being wrong here costs time outside in the cold. |
| Tests | 99 files under `tests/` import root modules | `conftest.py` must put the source folder on the path. |
| `pyproject.toml` | `py-modules = []`: "run from a checkout, not installed" | Unchanged unless packaging is wanted (it isn't proposed). |

## Second look (21 December 2026): what the review of this plan found

Each point was checked against the code at 8b7421bb.

| ID | Finding | Checked | What follows |
|---|---|---|---|
| LM-01 | `schedule.py` recognises steps by script file name (filters, timing, the science checks, recovery, and the outdoor gate that needs the kit recorded out and a rain watch running) | Right, and live already: `ty` passes `shoot`, `focus`, `moon` and `lucky` through, so a step queued as `./ty shoot M31` got past `outdoor_unready` today | Fixed now for the gate: `policy.script_run()` gives the script a command runs however it is called, and the gate uses it (test in `tests/test_rain_guard.py`). The other name checks move to it in stage 1A, before any stored step changes form. |
| LM-02 | The guard's procedure rules (`guard.py` `PROCEDURES`) miss nested paths and some `ty` forms | Right: `RUN` needs `./` right before the name, so `./scripts/polaralign.py` would not match. `ty` has no polar-align pass-through, so nothing slips past it today | Stage 1A: the guard matches through `policy.script_run()`, with a test for each rule in every form. |
| LM-03 | A generic launcher is wrong; `ty` dropped the pass-through's return value | Right on both. Most scripts exit through `interface.main` (`SystemExit` with the code), but `situation.py` returns its code, and `ty` returned 0 | Fixed now: `ty` returns an integer code that `main()` gives back. Stage 1 uses an explicit registry (`policy.TY_PASSES`, extended a script at a time) instead of passing any name through. |
| LM-04 | `remote.py` rsyncs tracked files and never removes old ones, so a move leaves stale copies on the desktop | Right (`remote.py:101-103`) | Stage 3: the code goes to a fresh folder per commit (`code-<sha>/`), with the data apart, and old folders are cleared by name. Never a blanket delete. |
| LM-05 | Rollback is more than `git revert`: `CLAUDE.local.md`, stored schedules and queued jobs are outside git | Right | Each stage lists its untracked state and saves it first (below). |
| LM-06 | Paths built from `__file__` outside `config.py` | Right: `remote.py:32` (its own `ROOT`), `jobs.py:900,956,2080`, `schedule.py:707,1564-1808` (12 sibling-script launches) | Stage 2 covers every `__file__` use, not just `config.ROOT`. If the repository root can't be found, hardware commands are refused rather than guessing another folder. |
| LM-07 | "Units active" is not proof the services work | Right | Stage 3's checks run each service's own work once and read its output. |

## Choices made in this plan, and why

1. **One flat source folder, not eleven subsystem packages.** Splitting the
   scripts into `mount/`, `camera/`, `science/`… means rewriting imports in
   ~150 files into package form, and deciding a home for every script that
   spans two subsystems. It also adds no safety. A single folder
   (`scripts/`) keeps every `import config` working unchanged, because the
   scripts still sit side by side. Splitting into subsystems can come later,
   inside that folder, if it is ever worth it.
2. **Keep every file name.** `policy.py` and the guard recognise commands
   by name, and both fail closed. Keeping the names keeps them correct.
3. **The owner's commands become `./ty NAME ...`.** `ty` already passes
   `mount`, `shoot`, `focus`, `tonight`, `solve` and `restack` straight
   through to the script. Making that work for every script gives one stable
   entry point that doesn't care where the files are.
4. **Data never moves.** `ROOT` stays "the repository root". A new `SRC`
   means the scripts' folder. The motion lock, `config.toml`, `frames/`,
   `cache/` and the rest stay exactly where they are.

## The stages

Each stage is done by day, with the kit indoors and no imaging run.

**Stage 0: tidy the root's non-code files (no risk). Done 22 December 2026.**
`telescopeyokeaudits.md` and `WINDOWS-RESULTS.md` had been in `docs/audits/`
and `docs/records/` since 1 December, leaving four-line pointers at the root;
nothing linked to the pointers, and they are gone. The tracked files left at
the root besides the scripts are the ones a Python project keeps there
(README, LICENSE, pyproject, installers, `ty`, config example).

**Stage 1A: one resolver for "which script is this".**
`policy.script_run()` exists now, and the outdoor gate uses it. Move the
other name checks onto it:
- the rest of `schedule.py` (lines 282, 417, 830 and the other positional
  `Path(c).name` checks);
- the guard's `PROCEDURES` and its other name regexes;
- `jobs.py`'s owner and process matching.

The registry is `policy.TY_PASSES`, extended one script at a time, and only
for scripts that are commands (each has a `main()` and is listed in
`docs/agents/commands.md`).

**Stage 1B: show nothing changed.**
Add a test that snapshots every registered command three ways:
`./NAME.py ...`, `./ty NAME ...` and `python3 /abs/NAME.py ...`. For each
it checks:
- `policy.classify` gives the same class;
- `script_run` gives the same script;
- the guard's rules fire the same way;
- the exit code comes through `ty`;
- `--rig` and `--camera` reach the script's environment.

**Stage 1C: the owner's commands become `./ty NAME`.**
Switch the docs, the skills and the schedule's help to the new form, and
propose the matching edits to `CLAUDE.local.md` (it isn't tracked, so save
a copy first). Old forms keep working, and stored schedules are left as
they are.

**Stage 2: separate the paths, files still in place.**
Give every `__file__` use in LM-06 one of these meanings:
- repository root (`ROOT`, found by marker: the folder holding `ty` and
  `AGENTS.md`);
- scripts' folder (`SRC`, `ROOT` for now);
- configuration (`HOME`);
- data (`DATA`);
- runtime state (`cache/`);
- working directory.

If `ROOT` can't be established, `Mount.may_move` and every other hardware
command refuse. Add a test that `MOTION_LOCKED` is found at `ROOT`
whatever `SRC` is. Nothing moves, and behaviour is unchanged.

**Stage 3, only on the owner's go: the move and the deployments.**
`git mv *.py scripts/` (`tylib/` goes in beside them), keeping `ty`, `ty.cmd`,
the installers and `try-demo.cmd` at the root. Set `SRC = ROOT /
"scripts"`. In the same sitting:
- **Laptop:** regenerate the systemd units with their installing command,
  then daemon-reload. Stop the running services first (`./ty jobs --stop`,
  each by name) and start them again from the new paths.
- **Desktop:** `remote.py` sends the code into a fresh folder per commit.
- **Windows:** check the installer and the demo.

**Stage 4: delete the leftovers.** Clear the old path mentions and the
desktop's old code folders (by name), and add the `CHANGELOG.md` entry.

## Checks for each stage

- `ruff check` on the changed files, and the tests aimed at the change
  (policy, guard, schedule, config, rain guard), within AGENTS.md's limits.
  The full suite only on the owner's word.
- Demo end to end:
  - `./app.py --demo`;
  - `./ty mount --demo goto M27 --dry-run`;
  - a demo `shoot` block;
  - `./schedule.py run` on a demo schedule queued in both command forms,
    with the outdoor gate refusing both while the kit is recorded in.
- Safety: with `MOTION_LOCKED` present, a move is refused in every command
  form, and stage 1B's snapshot is unchanged.
- **After stage 3, each service's work is run once and its result read:**
  - `serve`: answers `/api/v1/night`;
  - the night-end guard: its dry run;
  - the satellite watch: one `clouds.py --approach` that writes a fresh
    picture;
  - archive and backup: a `--dry-run`;
  - presence and the objective watchdog: one tick logged.

  For each unit, `systemctl --user show -p ExecStart` names the new path.
  `journalctl` since the move shows no failure.
- Root count: `git ls-files | grep -v / | wc -l` under 25.

## Rollback

The state outside git is saved before each stage and put back with the
revert:

| Stage | Outside git | Saved to |
|---|---|---|
| 1C | `CLAUDE.local.md` | `cache/migration/CLAUDE.local.md` |
| 1C, 3 | the stored schedule, the queued jobs and their commands | `cache/migration/schedule.json`, `./ty jobs --json` output |
| 3 | the 8 systemd unit files and the running services' list | `cache/migration/systemd/`, `./ty jobs` |
| 3 | the desktop's code folder | left in place; the previous commit's folder stays until stage 4 |

Rolling back stage 3 means:
1. `git revert`.
2. Restore the units from `cache/migration/systemd/`, then daemon-reload.
3. Stop the services started from the new paths, and start them from the
   old paths.
4. Put the saved schedule back, if steps were stored in the new form.
5. Point `remote.py` at the previous folder.

No observation data is touched at any stage.

## Cost and recommendation

Stages 0-2 are two days' work, and they are worth having whether or not the
files ever move: one command form for the owner, and `ROOT`/`SRC` made
explicit. Stage 3 is a morning plus a check on every machine. It doesn't
improve any night's observing, and the one serious risk in this plan (a lock
or data path pointing at the wrong folder) is in stage 3. That risk is
contained only by stage 2's tests.

My recommendation now: stage 0, then 1A and 1B (they close a hole that is
there today), then 1C, then stage 2 once its path audit is written.
Stage 3 is a separate decision for the owner once those have run through a
few nights. It should never be done on an observing day, as it restarts the services.
