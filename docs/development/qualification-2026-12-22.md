# Qualification record, 22 December 2026

The record for the plan in `qualification-plan-2026-12-22.md`, as approved with review points
QP-01 to QP-07. Each gate says what was done, the evidence, and what it does not show. Evidence files
are in `qualification-2026-12-22/`.

## Gate A review: corrections (GA-01 to GA-04)

Gate A passed with conditions. GA-05 (two desktop sends at once while a job runs) is Gate C's.

| ID | Commit | What changed | Shown by |
|---|---|---|---|
| GA-01 | 94a51566 | When no dawn flats will be taken (always, on the person's word), the camera's warm-up starts before the park. A park that fails or takes its 10 minutes never holds it, and a failed warm-up never holds the park. At dawn by itself: park, then flats, as before | `test_night_end_order.py`: the order with timed marks, a failed park, a failed warm-up |
| GA-02 | 94a51566, fd1610fa | `night.ended` is read back, and a failure to write it is said and sent. Each observing process is confirmed gone after Ctrl-C, then SIGTERM; one that is not means no park (it may still command the mount), said and sent. PHD2's stop is confirmed by its state: "stopped", "not running", or why not, and every problem goes into the phone message | tests for an unwritable marker, a process that will not stop, PHD2 unconfirmed, and no PHD2 at all |
| GA-03 | 94a51566 | The night's end leaves the rain watch, the security camera's watch and the live view running. `kitwatch --in`, on the person's word, stops them | `test_the_outdoor_watchers_stay_until_the_kit_is_in` |
| GA-04 | e6305159, 324f4875 | Tests may not connect to the real services' ports (EQMod's and Ekos's INDI, PHD2, the page, the console) or open a real serial port, and have their own job reservations (`JOBS_MACHINE`). The final run is in a fresh clone, with the real install noted before and checked after from outside it (`./ty realsnapshot`); conftest's own guard stays | `qualification-2026-12-22/gate-a-final-clone-suite.txt` |

**A fault found by the stricter isolation (fd1610fa).** `phd2.Phd2` says a refused connection as
`interface.Refusal`, which is a `SystemExit`. `except Exception` does not catch that, so the night's
tidy stopped there whenever PHD2 was not running. Until 94a51566 the tidy came before the park, so a
night ended with PHD2 closed would have stopped before parking. `stop_guiding` now catches it and
says "not running"; a test covers it. The earlier full runs missed this because the tests reached
the real port 4400, where nothing was listening and the refusal came by another route.

**Final run (fd1610fa, fresh clone):** 962 passed, 11 skipped, exit 0, in 2 min 56 s; real
install afterwards: 0 files changed (`./ty realsnapshot check`). The clone has none of this
install's kept looks, so six tests skip there that run in the checkout: four "no sharpen run with
its pictures kept yet" and two in `test_map_place`. In the checkout (56a7fca9) they ran and passed
(`gate-a-full-suite.txt`).

## Gate A: corrections and test integrity (steps 1 and 2)

**Ready for review.** Commits: 8e2c2205 (the work) and 56a7fca9 (the services' files in the
test guard). Full suite on that commit: `qualification-2026-12-22/gate-a-full-suite.txt`.

### Findings and their fixes

| ID | Fixed in | How it is shown |
|---|---|---|
| LM-17 picture code folder | `scripts/picture.py` (`code_folder`) | read in the diff; a real run from existing stacks is step 5 |
| LM-18 mosaic join | `scripts/stitch.py` sends `config.SRC` files | a real join on the desktop is step 5 |
| LM-19 sky hook | `.claude/hooks/sky.py` | run for real at 09:2x: it reported the morning's looks as FAILED, started new ones; the radar answer was saved 1.5 min later from the 09:15 picture. The satellite look ran to the end and saved nothing: EUMETSAT had no cloud mask over the site after 07:20 ("no cloud mask over the site"), a data-source condition the hook now reports as a failed look with that line |
| LM-20 patrol, starwatch colour steps | `config.SRC / script` | `test_no_old_paths` |
| LM-21 end-to-end clock | `TY_SKY_TIME` in `scripts/sky.py` (demo only) | the test passes; a demo dry run of M27 at the tests' instant would go, at 2026-10-04 08:00 UT refuses ("-15° up"): the child's sky follows the setting, not the hour |
| LM-22 tests writing history | see "Test isolation" | the guard below |
| LM-23 every route to motion | `mount.motion_locked()` used by every lock check (EQMod start, PHD2 pulses, guider, polaris, polaralign, landmark, steer, patrol, agent, mount) | `test_root_check.py`: a wrong root refuses `may_move`, EQMod's start and PHD2's guiding; stop still goes |
| LM-24 stored commands | inventory below; menu launchers rewritten (`./ty app --install-launcher`) | `Exec=... /scripts/app.py` in both |
| LM-25 planner and packages | package strings; `nightreport` gives `./ty shoot` | `test_no_old_paths` |
| LM-26 desktop folders | a `.partial` per send, a finished duplicate dropped, folders in use kept, run settings via `TY_HOME` | the prune tried on the desktop: of eight folders and a recent `.partial`, the newest five, the busy one and the `.partial` stayed |
| QP-05 night end | `schedule.end(asked=...)`; the skill and `owner-rig.md` | `test_night_end_order.py`: on the person's word the order is stop steps, stop guiding, park, warm, then tidy, summary, phone, with each mark timed and no flats; ended by itself, flats as before |

`test_no_old_paths.py` finds 29 old launch paths in the code as it was at 08:48 and none now.

### Test isolation (QP-01)

- Before pytest imports anything, `tests/conftest.py` sets `TY_HOME` (new in `config.py`; only ever
  a folder with less in it) and `TY_DATA` to a fresh folder holding the example's `config.toml`;
  each test has its own `MOTION_LOCKED` path; `TY_RIG` and `TY_CAMERA` are cleared.
- Three caches built from `ROOT` (EQMod's simulator, the focuser server, PHD2's home) now use
  `config.DATA`, as the project's rule says; for the owner it is the same folder.
- At the end the real install's `config.toml`, `rigs`, `cache`, `frames`, `web`, `calibration`,
  `horizon`, `spots` and `MOTION_LOCKED` are compared with the start; a change fails the run. Files
  written by the services running beside the tests are named in the guard. Shown to work: a
  throwaway test writing `cache/zz-isolation-probe.txt` made the run exit 1 and name the file.
- Tests that had used the owner's settings now pin the figures (the 183M's scale, the measured
  pixels a degree) or read the real kept looks without writing (`test_map_place`).

### Damage found and what was done (QP-02)

- `cache/schedules/2026-12-21.json` (last night's plan) was overwritten by a test at 08:47 and 09:14.
  Restored from `cache/schedule.json`, which still held that night's 18 steps (made 21 Dec 16:15,
  first step 16:33, last 23:31). The test's copy: `cache/migration/schedules-2026-12-21.test-overwrite.json`.
- `2026-12-19.json` (IC 405 OIII, Monkey Head, NGC 2403) and `2026-12-20.json` (A, B) have no
  `made` time, which only test plans lack, and match the plans in `test_objective_replay`,
  `test_replan` and the night-end tests. No real plan was made those evenings: the plan of 16
  December ran until 20 December 22:04 and is kept, byte-identical, as `2026-12-16.json` and
  `2026-12-20-night.json` (copied by the observing session). Both test files were moved to
  `cache/migration/test-written/`. Nothing real is known to be lost there; nothing was reconstructed.
- The 09:13 test run also wrote into the real cache: `handset_clock.json` (the mount's clock offset,
  set to -95.1°, an artefact of the tests' fixed sky; the value before is lost), `target.json`
  ("M31 reached"), and the demo mount's files. All moved to `cache/migration/test-written/`; with
  no clock file, the mount asks for `settime` again, which the setup runs first every night.
  `web/latest.jpg` (the status page's latest frame) was replaced by a test picture; the next frame
  replaces it.
- Earlier full runs (before today) may have written the same files; their earlier values cannot be
  told apart from the services' own writes, so no other damage is claimed or ruled out.

### Stored commands (LM-24)

The stored schedule (converted on reading since 55ca3b41), owed jobs (none open), waiting jobs
(none), cron (none), the user's systemd units (all `scripts/`), the menu launchers (rewritten), the
desktop's queue (its own freetools work only, no TelescopeYoke path), the desktop's `run-picture.sh`
(`TY_PIPE`, then `scripts/picture.py`).

### Skipped tests

Five, all `test_landmark_focus.py`, "no sharp real look kept": they need a sharp daytime look of the
LED among the 117 kept, and there is none. No safety test is among them.

### Rollback (QP-06)

- **Known-good point:** the commit gate A is reviewed at. A problem found later is fixed forward
  from it, or the code is reset to it: code only.
- **To before the move** (3a4d1faf), only if the layout itself fails: put back the saved units
  (`cache/migration/systemd/`, then `systemctl --user daemon-reload` and restart), run
  `./app.py --install-launcher` from the old layout, restore the desktop's
  `run-picture.sh.before-scripts`, and clear tonight's schedule (its commands name `./scripts/`,
  which the old code cannot run).
- **Data is never rolled back:** frames, stacks, records and the night history stay as they are;
  no snapshot is restored over observations made since.

### Not shown by gate A

Real runs: the picture from existing stacks, the mosaic join, the colour steps, the third-party
simulators, the camera handover (steps 3 to 6). `setup_hold` is tested as the production decision
(demo off, a not-ready stage given); the demo itself skips it by design, so step 3 says which
safety checks the demo bypasses.
