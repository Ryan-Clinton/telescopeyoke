# Moving the scripts out of the repository root: audit and plan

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

Each stage is one commit (or a short run of them), done by day with the kit
indoors, and reverted with `git revert` alone. Nothing moves until stage 3.

**Stage 0: tidy the root's non-code files (no risk).**
Move `telescopeyokeaudits.md` and `WINDOWS-RESULTS.md` to `docs/`. Decide
whether `stream-targets.toml` and `requirements-weather.txt` can move without
code changes. Check: `grep` finds no stale paths.

**Stage 1: `./ty NAME` for every script.**
`ty` passes any script name it doesn't know as its own command straight
through to `NAME.py`. `policy.classify` follows the pass-through the way
`TY_PASSES` does now, with a test that each hardware command keeps its class
through `ty`. Then switch the docs, skills, CLAUDE.local.md, the schedule's
stored steps and its help text to `./ty NAME`. Old `./NAME.py` commands
still work throughout, so this stage can be judged on its own and stopped
there.

**Stage 2: separate "repository" from "scripts" in the code, files still in place.**
In `config.py`: `ROOT` = the repository root, found by marker (the folder
holding `ty`), not by `__file__`'s parent; `SRC` = the scripts' folder,
`ROOT` for now. Replace the 24 `ROOT / "X.py"` launches with `SRC / "X.py"`.
`conftest.py`, `ty`, `ty.cmd`, `install.sh`, `install.ps1` and `remote.py`
go through `SRC`. Add a test that `MOTION_LOCKED` is found at `ROOT`
whatever `SRC` is. At this point nothing has moved, and everything behaves
as before.

**Stage 3: the move.**
`git mv *.py scripts/` (`tylib/` goes in beside them), keeping these at the
root: `ty`, `ty.cmd`, `install.sh`, `install.ps1`, `try-demo.cmd`. Set `SRC =
ROOT / "scripts"`. On the laptop, in the same sitting: regenerate the
systemd units (written by the command that installs them, not by hand),
`systemctl --user daemon-reload`, and restart `serve` and the timers. On
the desktop: `remote.py`'s target. On Windows: `install.ps1` and the demo.

**Stage 4: delete the leftovers.** Old path mentions, `CHANGELOG.md`, the
architecture page's "repository root" wording.

## Checks for each stage

- `ruff check` on the changed files; the tests aimed at the change
  (policy, guard, config, schedule), under AGENTS.md's time limits; the
  full suite only on the owner's word.
- Demo end to end: `./app.py --demo`; `./ty mount --demo goto M27
  --dry-run`; a demo `shoot` block; `./schedule.py run` on a demo schedule.
- Safety: with `MOTION_LOCKED` present, `./ty mount goto M27` is refused.
  `policy.py` gives the same class as before for a fixed list of 30
  commands. Every guard rule's test still fires.
- After stage 3, `./doctor.py --offline` on the laptop and all 8 units
  `active` or waiting on their timers.
- Root count: `git ls-files | grep -v / | wc -l` under 25.

## Rollback

Stages 0-2 are each `git revert`, nothing else. Stage 3 is `git revert`
plus regenerating the systemd units with the old paths (keep a copy of the
unit files in `cache/` before the move) and a daemon-reload. No data is
touched at any stage, so there is nothing to restore.

## Cost and recommendation

Stages 0-2 are a day's work, and they are worth having whether or not the
files ever move: one command form for the owner, and `ROOT`/`SRC` made
explicit. Stage 3 is a morning plus a check on every machine. It doesn't
improve any night's observing, and the one serious risk in this plan (a lock
or data path pointing at the wrong folder) is in stage 3. That risk is
contained only by stage 2's tests.

My recommendation is to do stages 0-2, and to decide on stage 3 once they
have run through a few nights. It should never be done on an observing day,
or in the run-up to the Dec drive's inspection on 5 January 2027.
