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

## Gate B: one connected pretend night (step 3)

**Ready for review.** Code at 4558a6ce. Everything below is **simulation evidence**: the demo's
pretend mount and camera (`simulator.py`) and the real PHD2 2.6.14 on its own simulated camera and
mount. No real mount, camera, EQMod or filter wheel took part, and nothing real moved. The
rehearsal ran 10:15 to 11:28 UT through `./ty`, in its own data folder (`TY_DEMO=1`, `TY_DATA` in the
session's scratch area). Its sky was fixed at 3 October 2026, 20:45 UT and ran on from there
(`TY_SKY_TIME`).

Evidence in `qualification-2026-12-22/gate-b/`:
- `rehearsal.log`: every command with its UTC time and output, each finding and recovery as it
  happened;
- `briefing.md`: the agent's briefing;
- `handover-prompt.md` and `handover-answer.md`: the fresh session's handover.

The full suite on 4558a6ce's code, in a fresh clone, is in `gate-b-clone-suite.txt`.

### What the night did, in order (times UT)

| Time | What | Result |
|---|---|---|
| 10:15 | readiness; `./ty plan` | 13 checks NOT or unknown before setup; the planner's report for the evening |
| 10:16 | the agent's briefing, objective and criteria recorded, schedule built | 4 steps queued (Tabby, M31 guided, M33 patrol, SN 2026sqf last) |
| 10:17 | the production rule (`setup_hold`, demo off, same data) | all four science steps held ("not recorded out"), in both command forms; a focus check never held. The demo itself skips the hold by design |
| 10:17-10:23 | setup: kit out, settime, GoTo NGC 869, focus check (soft, HFR 3.95; after the pretend hands, good, HFR 1.76), GoTo Deneb, polar measured (1.1° out: bolts are hands, left), findhome | readiness: outside, clock and focus ok; polar over 10'; the demo has no camera keeper or INDI focuser |
| 10:23 | runner started | **refused the night on its own new rain watch** (finding 3) |
| 10:27 | Tabby | **failed: the planner's command had no star** (finding 4); retried twice, the person fetched (the demo says what it would send), runner ended |
| 10:30-10:31 | M31 in L and R | refused 3 times: the pretend rig is a colour camera with no wheel. My error: the skill's dry run was skipped. **The filter change cannot be rehearsed in the demo** (no pretend wheel) |
| 10:34-10:49 | M31 guided | **demo guiding used the person's PHD2 port** (finding 5), then the simulator's profile, exposure and the pretend camera's header (findings 6-8), each fixed in turn |
| 10:51-10:56 | M31 guided, dithered | **done**: 19 frames accepted, a PHD2 dither every 2 frames (7-12", settled in 13-22 s) |
| 10:56-11:01 | Tabby (starwatch, guided, 16 s) | **done**: photometry KIC 8462852 G 11.297 ± 0.106 over 2 batches; 9 frames accepted live, 19 kept for the quality pass (finding 9) |
| 11:01 | M33 patrol | left out: a panel needs about 6 minutes and I gave the step 6 |
| 11:01-11:03 | SN 2026sqf (16° up) | refused TARGET_BELOW_ALTITUDE_LIMIT; target-only, so "left; the telescope is well, going on", nobody fetched |
| 11:05-11:08 | **injected: the camera's lead out** | 3 tries, then the person fetched; **no refusal code kept** (finding 10) |
| 11:10 | recovery: the lead back in | the same step took and accepted frames |
| 11:12 | **injected: the rain watch stopped** | the watch had already gone (finding 11, open); each runner start had replaced a missing watch, and readiness read the current one ("radar read 1 min ago") |
| 11:19:32 | **injected: motion lock during a guided run** (a fresh clone's own lock) | PHD2 stopped in the same second (its log: "Guiding Ends at 11:19:32"), the run ended, no PHD2 left; the run gave the wrong reason (finding 12). Afterwards GoTo refused (dry run and real), the run refused, **stop crashed** (finding 13), and after the fix stop answered |
| 11:24-11:25 | **handover**: a fresh headless Claude session (no context; read-only commands) | took the night from the records in 32 s (`handover-answer.md`): objective and criteria, the running and queued steps, kit out and the rain watch, each failure and whether it was dealt with. It also caught what I had left: events not acknowledged, the patrol never given its time, the demo's two altitudes for M33 |
| 11:26:03-11:27:13 | **the night's end on the owner's word**, M33 guiding with a target queued | in order, each timed: asked, `night.ended` written, the runner confirmed gone; guiding (below); camera (none cooled in the demo); park asked 11:26:06, parked by the axis readouts 11:27:12; the run watch stopped, the rain watch left running; summary and the message, with its PROBLEMS line, 11:27:13 |
| 11:28 | after the end | nothing of the night running but the rain watch; the mount at home; the queued target never started; **the schedule still read "running"/"queued"** (finding 14) |
| 11:28:09 | the owner's "it's in" (`kitwatch --in`) | the rain watch stopped then, and not before |

PHD2 at the end was "NOT confirmed stopped: the connection closed". The run, stopped first, ends
the PHD2 it started itself, so the night's end found it closing. That was said and sent as a
problem: it was not counted as confirmed.

### Findings, each fixed and tested

| # | Found | Fix |
|---|---|---|
| 1 | `schedule add LABEL MIN --filters ... CMD` stored `--filters` as the program | 51e60803: refused |
| 2 | each demo command found the pretend mount at home again | 51e60803: kept in the demo's data (`simulator.handset_state`) |
| 2a | the pretend sky could be changed only from the app's panel | 3ff43dd5: `TY_DEMO=1 ./ty simulator sky` (refused outside the demo) |
| 3 | the runner refused the night because its own just-started rain watch had not looked yet | 4a5e69a1: 3 minutes for a new watch's first look |
| 4 | **the planner's programme commands lost their argument after the move** (`./ty starwatch`, `./ty patrol` with no field): a layout-move defect | 20c47390: taken whole; a test over every programme |
| 5 | **a demo guided run used the person's PHD2 (4400), or started one with the rig's profile** | 64acc258: the demo guides only through PHD2's simulator (4401, its profile, its own folder) |
| 6-7 | the simulator's profile refused; its star lost at the default exposure | ec275a90, 19e77e4e |
| 8 | the pretend camera's header was a dict; a guided frame could not be saved | a9b7969d (real cameras unaffected) |
| 9 | frames kept for the quality pass were printed as rejected | 0754fb30 |
| 10 | **a camera lost mid-step left no refusal code, so on a cloudy-looking night the runner would call it cloud and fetch nobody** | f0d52a39: kept as CAMERA_NOT_CONNECTED |
| 12 | a lock-stopped dither said "dither did not settle" | 16392e63 (its message is wrong: 74ebffe0 says what it is) |
| 13 | **my own 51e60803 broke `mount stop` in the demo** (an attribute name clash) | d8087ee4, with a test running stop through the command |
| 14 | the night's end left the stopped step "running" and the rest "queued" | f39e82ff |
| - | a failed phone send had no test (the demo cannot fail a real send) | ea236184 |

### Open, with the evidence

- **Finding 11: rain watches vanished in the rehearsal.** Two watches started by the rehearsal's
  runners ended with no ending recorded, at a time not known. No service's log shows anything
  touching them. Each runner start replaced a missing watch. The real install's watches on 20 and 21
  December all ended recorded (SIGTERM). So this is seen only in the rehearsal, where the runners
  were started from the agent's shell; the cause is not found.
- **The step's goal is judged before the quality pass:** Tabby read "short: 9 of 28" with 19 frames
  still to be judged. That happens only when the live stack falls behind, which the demo's instant
  frames cause. Noted, not changed.
- **An INVALID_REQUEST refusal is retried twice** (a minute) though it cannot change.
- **The demo's sky shifts only "now"**: the schedule's warnings judge steps at the real clock time
  (M33 "7° up"), while the mount and camera use the pretend sky.

### Not rehearsed here, and where it goes

- **The filter change and multiband monitoring:** the demo has no pretend wheel and its camera is a
  colour one. These go to Gate C, through INDI's simulator wheel.
- **EQMod:** the demo's mount is the pretend handset. Gate C, `./ty indimount sim`.
- **Stale radar:** not injected; `test_stale_radar_is_not_dry` and `test_a_hung_watch_is_replaced`.
- **A real phone send failing:** the test above.
- **A real camera's warm-up at the end:** the demo has no cooled camera. Gate C step 4, which needs
  the owner's yes to cool the camera indoors.

### Suite

975 passed, 11 skipped, 0 failed, in a fresh clone (`gate-b-clone-suite.txt`); the skips are the six
clone-only ones and the five sharp-look ones from Gate A. The outside check found 13 files of the
real install changed during the run, none the tests':
- `cache/qa/`: the README-pictures session's scratch, as that session said;
- `cache/rig-hook/`: other sessions' hooks;
- five weather and sky files at the real site's coordinates, where the tests use the example site.

All are named in both guards since 4558a6ce.

## Gate B review findings and Gate C (steps 4 to 6), 22 December 2026

Evidence in `qualification-2026-12-22/gate-c/`. **Sim** = simulation or the demo; **Real** = the
real install, its real data or the real desktop. Nothing moved; the kit stayed indoors.

### Gate B findings

| ID | Commit | Result | Evidence |
|---|---|---|---|
| GB-01 | 8051281c | The night's end, kit-in, rain guard and readiness see only processes of their own install (checkout plus TY_DATA, TY_DEMO, TY_RIG and TY_HOME, read from /proc). Real: the real install sees its 11 of 347 processes; the demo's settings see none | Sim: two installs' stand-in rain watches, A's kit-in stopped A's only (`gb01-standins.log`) |
| GB-02 | 40c07d9a | **Cause found: my own tests.** `test_out_and_in_are_recorded_by_word` ran `kitwatch --in`, whose tidy stopped every rain watch on the machine by name. Each vanished watch's last heartbeat (10:26:07, 11:10:30) falls inside a test run of mine. Reproduced at 4a5e69a1 with a stand-in; on a night it would have stopped the owner's own watch. Fixed: tests see no processes and may signal only their own. A failed first check now holds the night instead of observing unprotected. Each timed step checks the watch every 5 min during the block, and each sky step before it starts (starwatch added to the sky steps) | Sim: watch killed mid-block, replaced by the step's own check 4 min 26 s later with the phone told, no restart (`gb02-injection.log`); a watch that cannot be restored: test |
| GB-03 | 0772fc0c | "Ready to bring in" is sent only after the warm-up ends AND the mount reads parked AND the keeper has let the camera go; otherwise it says which is not so | tests |
| GB-04 | 0772fc0c | An exception starting the warm-up is said, sent and does not stop the park; an exception in the park does not stop the warm-up | tests raising in each |
| GB-05 | 7faf729c, 906fbca8 | PHD2 is now reported as one of: stopped, disconnected (it did not stop, so its equipment was let go), not running, unreachable, or still guiding. Sim: EQMod refused a guide pulse during a GoTo, during the park and while parked ("Can not guide if not tracking"), and took one only while tracking. So a PHD2 still guiding through EQMod no longer holds the park; any other route does | `eqmod-pulses.log`, tests |
| GB-06 | (none needed) | The JSON briefing was published to the demo's page; the first try was refused for overlapping times, the second taken. The served page was read back: night, order, reasons, the fallback and the set-asides all present | `briefing.json`, `briefing-publish.log`, `planning-served.html` |
| GB-07 | d1406c2d | Fixed: a step was judged "short" before its quality pass. It is now "pending" while frames wait, and the restack's stacked count stands once the pass has run | test |
| GB-08 | (none) | Real: the laptop has 42 GB free; the storage disk 502 GB; the hourly `ty-archive` timer moves stacked sessions off; the imaging stops itself under 3 GB. December's nights used 1 to 9 GB; the largest night on record (2 November, 4,752 frames) was 81 GB, which would not fit without the archive running. The 11 GB warning came from the demo's data on the 12 GB `/tmp` tmpfs | `df`, frame sizes |

### Gate C

| Area | Result | Kind |
|---|---|---|
| EQMod | `./ty indimount sim`: all 16 steps passed: site, GoTo 0.2' off, tracking, slew and stop, limits, EQMod's own floor, park, refusals while parked (`eqmod-sim.log`) | Sim (EQMod 1.0, INDI 1.9.9) |
| PHD2 | `./ty phd2 sim`: calibration and guiding in 45 s, rms 0.7", dither settled in 13 s, stopped for a move, resumed, stopped (`phd2-sim.log`); motion lock stopping PHD2: Gate B | Sim (PHD2 2.6.14) |
| Filter wheel | Not INDI on this rig: the SX wheel is driven over HID by `sxwheel.py`, so INDI's simulator tests none of it. The real `Wheel` code and `filters.change` turned L, R, G, B and back to L on a pretend device speaking the wheel's protocol (`tests/test_wheel_sequence.py`). On the sky since November | Sim |
| Camera keeper, cold handover | **Not done**: no answer on cooling indoors, and nothing plugged in. As the plan says, it goes ahead without it | — |
| Ekos | `ekos.driver_name()` is the Flatpak KStars 3.8.6's newer driver, `drivers/indi_altaircam_ccd`, present after the move (`ekos-driver.log`) | Real, read only |
| Focuser server | none running, so none stale; its 21 December job ended at 22:35 | Real |
| Nova patrol | Demo: stopped at the start, as in Gate B: PHD2's simulator did not settle against the demo's pretend sky. Real data: `patrol --analyse` on M31 of 16 December (in a test folder) ran the depth (50% of planted stars at G 17.13) and handed on to the difference, which stopped for **no L reference for M31 on the real rig** (`patrol.log`) | Sim / Real |
| Desktop (GA-05) | Three sends at once to the desktop from a test data folder: the IC 405 SHO picture made and brought back; two M31 panels joined; one raw Tabby session restacked, all overlapping. The M31 join was held back because two panels miss M31's middle; it was the guard against replacing a fuller picture. Published pictures untouched (17 and 20 December dates) (`desktop.log`) | Real data, desktop |
| Photometry | The 20 December Tabby night, already credited, measured twice in the test folder: the history still holds it once; the real record's SHA-256 is unchanged. The measurement itself stopped at "'Tabby' is not in the catalogue" (my test folder lacked the real data's catalogue entry) (`photometry.log`) | Real data |
| Backups | 226 sessions archived, 0 waiting; `backup verify 5`: 5 checked against their SHA-256 manifests, 0 failed (`backup-verify.log`) | Real |
| Services | Every unit runs from `scripts/`. The timers (night-end every 10 min, satellite, watchdog, presence, archive hourly) run the current code each time; night-end has been exit 0 on every run since its 01:19 failure during the move. `ty-serve` and `ty-newhardware` restarted at 13:19 on 6814cfd0; status page and API answer | Real |
| Planning page | GB-06 above (demo). The real page is served; tonight's briefing is the evening talk's | Sim / Real |
| Notification | A real test message sent through `./ty notify`; Telegram took it (`notification.log`) | Real |
| Shutdown | Independent failures: GA-01..04 and GB-03..05 tests | Sim |
| Handover | `jobs --adopt` on a disposable demo job: the new session was woken by the job's end at 12:29:16; the old one no longer saw it (`adopt.log`). The real ownerless `products` job was adopted. Last night's 16 blocked jobs cannot start; they are only listed | Sim / Real |

### Found in Gate C, and open

- **The satellite's clear/cloud answer has been missing since 07:56 UT.** EUMETSAT's sign-in lapsed:
  its refresh token was refused ("no longer valid") on its first use, 8 h after the 23:56 sign-in.
  The radar, the airports and the rain watch are unaffected. Signing in again (`eumetsat_login.py`)
  needs the owner's EUMETSAT password: the browser here is not signed in. Why the refresh failed is
  unknown: before 23:56 the renewal worked all day.
- There is no L reference for M31 on the 183M, so a patrol of M31 measures depth but cannot difference
  until `./ty reference M31 --make` keeps one.
- The demo's guided runs do not settle (PHD2's simulator against the pretend sky); PHD2's own simulator does.

### Needs stars

Autofocus on stars, guide-star calibration on the real guide camera and the Dec response (the
183M's cold handover, listed here before, passed indoors later the same day: below).

### Recommended frozen commit

6814cfd0 for the code (later commits are records only), on the laptop, and the desktop's
`code-6814cfd0bcd2`. Tag after the review.

## Final corrections and the frozen release, 22 December 2026

### Corrections

| ID | Commit | Result | Evidence |
|---|---|---|---|
| GC-01 | 59f3fc8d | "Ready to bring in" now needs positive evidence. The keeper keeps how its cold session ended (`cache/keeper-ended.json`): warmed only when its own warm-up words say it is safe to switch off and its loop did not break. The check is given the time the warm-up was asked and says ready only with the mount reading parked, the keeper gone, **and** a finished warm-up kept since then. A keeper that went quiet (crashed, USB lost, timed out, sensor unread) now says "NOT ready ... the warm-up has no recorded end" or "did not finish (its words)" | `tests/test_night_end_order.py::test_ready_to_bring_in_needs_a_finished_warm_up_kept` |
| GC-02 | 59f3fc8d | An exception from the park is caught: "park FAILED" in the night's log, a problem in the report, the mount re-read and not called parked; the rain watch is still kept and the phone still told ("could NOT be parked ... PROBLEMS: the park failed (...)"). `end()` returns False instead of raising | `test_a_failed_park_never_holds_the_warm_up_even_when_parking_raises`, which no longer accepts the exception |
| GC-03 | 59f3fc8d | Full suite in a fresh clone of 59f3fc8d: **993 passed, 11 skipped, 0 failed, exit 0**, 3 min 14 s (15:23:44 to 15:26:57 UT). Outside check: 3 real files changed, the research feed's arXiv caches written by the running status page, none by a test | `gate-c-final-clone-suite.txt` |

### Evidence gaps closed

- **Desktop, three sends at once (GA-05):** all three of the second batch ended 0: the Tabby
  restack (28 of 34 stacked, aligned to 0.07 px, final.fits brought back), the IC405 SHO picture
  made on the desktop and brought back, and the M31 stitch, which joined 2 sessions and by its own
  rule kept the last picture ("saved nothing": the new one lacked M31's middle). Read from the jobs'
  own records and the files they left (`gate-c/desktop.log`, end).
- **Tabby photometry replay:** with Tabby's catalogue entry in the test folder, the 20 December session measured KIC 8462852 at G 11.823 ± 0.004 (3 batches). Measured again, it was "as measured before": still one entry for that session, 13 nights; the real record unchanged (`gate-c/photometry.log`).
- **M31 difference imaging:** with a reference kept in the test folder (from 20261216-211154), the
  14 December 183M L session ran through the difference to the end: lined up on 1308 stars to
  0.39 px, 54 candidates above 5 sigma, 13 left unexplained by the vetting. The real install keeps
  no M31 reference for the 183M yet; none was made by hand: the first real `patrol --analyse` of a
  183M L session keeps its own stack as v1, as the test folder's did. Its alert reached the phone:
  test data (`gate-c/patrol.log`).
- **183M cold handover, real camera indoors, cap on (the owner's yes, 15:37):** cooled to 0 °C
  (settled 15:56), released cold, INDI's driver took it at 2.6 °C and held 0.0 °C through 5 min
  of Ekos open, a 2 s frame through INDI, Ekos closed at -0.4 °C, the keeper back at its target
  10 s later. Furthest from the target 2.6 °C: **PASSED** (`gate-c/cold-handover.json`, `.log`).
  Then the slow warm-up to 16.3 °C, and its ending kept as `warmed: true`
  (`gate-c/keeper-ended.json`): GC-01 on the real keeper. The come-in check read it and still
  said **NOT ready**, rightly: the mount did not answer (EQMod not running indoors).

### Rain protection

**Unattended observing needs a working rain watch.** With the kit recorded outside, a sky step does
not start while the watch cannot be kept (the step holds and tries again each minute), and a timed
step checks it every 5 minutes. One limit stays: if a replacement cannot be started *during* a
block, the block goes on and the phone is told "The telescope is NOT protected from rain". Until
rain protection is restored after such an alert, the night is to be treated as attended: someone
watches the radar or brings the kit in. This is a rule for the owner and the agent, not new code.

### The frozen release

- **Tag:** `qualified-2026-12-22` on **59f3fc8d** (the corrected and tested code; later commits
  are this record only).
- **Rollback point:** `6814cfd0`, Gate C's candidate, and before it `fd1610fa`, Gate A's.
  Rolling back is `git checkout` of the commit and a restart of the two services.
- **Deployed, 22 December 2026 15:29 UT:**
  - laptop checkout at 59f3fc8d; `ty-serve` and `ty-newhardware` restarted on it (page answers
    200); the timers (`ty-night-end`, `ty-archive`, `ty-satellite`, `ty-presence`, `ty-watchdog`)
    start the checkout's code each time;
  - desktop: `~/telescopeyoke-laptop/freetools/code-6814cfd0bcd2`. 6814cfd0 to 59f3fc8d changes
    only `keeper.py` and `schedule.py`, which run on the laptop, so the desktop's code is the
    frozen code for what it runs; the next send copies 59f3fc8d.
  - PHD2 2.6.14; INDI EQMod and Ekos as installed (`gate-c/ekos-driver.log`).

### Known limitations

- EUMETSAT's cloud mask has been missing since 07:56 UT: the saved sign-in was refused. Needs the
  owner to sign in again (`cache/weather-venv/bin/python scripts/eumetsat_login.py`, then again with
  the code); then a fresh cloud-mask reading is checked, not only the sign-in. Why the renewal
  failed (a refresh token from 21 December 23:56 refused within a day) stays an open question.
  Radar, airports, rain warnings and the forecasts are unaffected.
- Not proven on the real kit: autofocus on stars, PHD2's calibration and guiding on the real guide camera and EQ3, Dec
  response, dithering on the real mount. PHD2 and EQMod figures above are the simulators'.
- Demo guided runs do not settle against PHD2's simulator (`./ty phd2 sim` itself passes).

### Remaining star-dependent tests (first clear night)

| Test | Needs |
|---|---|
| Both cameras and live frames, the focuser, the security camera's sky view | kit outside, before observing |
| Polar alignment, true home | initial setup |
| PHD2 calibration on real stars, then guiding and dither | first clear spell |
| Stellar autofocus | first clear spell |

### EUMETSAT signed in again, 16:35 UT

The owner signed in through the browser; the code was exchanged (access to 00:33 UT, renewed by
EUMDAC). A fresh reading came through: `./ty clouds --approach` read the 16:10 UT scan "by
EUMETSAT's operational cloud mask" (thin or broken cloud over the site). The first sign-in had
lasted about 4 days 7 hours, not the 30 days assumed (`scripts/eumetsat_login.py`'s note): why
EUMETSAT refused its refresh token is still open; if it is the sign-in session's age, the next
refusal comes about 26 December.

### What the laptop runs after the tag

The laptop's checkout is the development checkout: nothing pulls it automatically (no cron or
service does), so it changes only by commits made in it. At f6cadcf6 its code differs from the
qualified 59f3fc8d by one new command, `skylineexport.py` (horizon files for other programs, run
by hand, imported by nothing on the night's path), its line in `policy.py`, and a comment in
`eumetsat_login.py`. Any change before the first clear night to a module the night runs
(schedule, shoot, keeper, mount, indimount, phd2, patrol, kitwatch, rain) is to be re-qualified
or left until after it; otherwise the rollback is `git checkout qualified-2026-12-22`.
