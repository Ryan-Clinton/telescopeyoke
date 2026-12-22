# Qualification plan after the layout move (22 December 2026)

For review before the work starts. It answers the outside review of commit 55ca3b41 (LM-17 to LM-26
and its sections 2 to 12) from my own checks of the code and the two machines this morning. Each
finding has its verdict and evidence. The work follows in order, each step with how it is proven.
Out of scope: new features and any change to how the mount moves beyond the safety checks named. The
telescope stays indoors and is not moved.

## 1. The findings, checked

| ID | Verdict | Evidence found |
|---|---|---|
| LM-17 picture folder | Correct | `picture.on_host` reuses `folder` for the object's frames, then passes it as `TY_PIPE`: finishing from existing stacks runs from the wrong folder |
| LM-18 mosaic join | Correct | `stitch.py:379` sends `ROOT/stitch.py`, `config.py`, ... which no longer exist |
| LM-19 sky hook | Correct, **live now** | `.claude/hooks/sky.py:73` starts `root/clouds.py`, `root/rain.py`, output discarded; the radar answer in today's briefings is from 00:45 (over 8 h old), and every message says a fresh look "has been started" |
| LM-20 patrol and starwatch | Correct | `patrol.py:1105` and `starwatch.py:653` start `ROOT/script`: multiband candidate checks and Tabby's B/R steps would fail |
| LM-21 end-to-end clock | Correct | the test passed at 09:10 and failed at 08:2x ("M27 only -16° up"): the child process uses the real clock |
| LM-22 tests write history | Correct, **damage done** | `schedule.save` also writes `cache/schedules/EVENING.json`; my new test wrote "M31 L/R/G/B" over last night's copy at 08:47 and again at 09:14, and an older test's "A, B" plan sits in `2026-12-20.json`. 21 Dec restored from `cache/schedule.json` (the test copy kept in `cache/migration/`) |
| LM-23 other routes to motion | Correct | about 14 places check `LOCK_FILE.exists()` themselves: EQMod start, PHD2's pulses, polaris, polaralign, landmark, steer, patrol, guider; only `may_move` knows `ROOT_PROBLEM` |
| LM-24 stored forms | Partly | inventory: the stored schedule (handled), owed jobs (none open), cron (none), user units (fixed). **New:** both menu launchers (`~/.local/share/applications/telescopeyoke*.desktop`) still run `/home/facepipe/telescopeyoke/app.py`. The desktop's queue holds only freetools work. A general parser is not needed |
| LM-25 planner commands | Correct, and wider | my text rewrite left the strings inside `broadcast/`, `planning/`, `moonwork/`: 25 old `./NAME.py` forms, including `nightreport.py`'s `./shoot.py` and `./patrol.py` commands |
| LM-26 desktop folders | Partly | true: two sends of one commit share a `.partial`; pruning can remove a folder a running job uses; `config.toml` is rewritten in a shared folder. Not true: the sent files differ from the commit only as `code-SHA-changed-X`, a folder of its own |
| Section 6, driver | Wrong for this rig | KStars is the Flatpak, so `ekos.driver_name()` gives the newer driver, which takes the camera over cold; the warm-first path is the distro driver's only. To be confirmed at run time, not changed |
| Section 8, night end | Correct | `schedule.end` stops watchers, checks rain and writes the summary before parking, and starts dawn flats unless a coming-in time is recorded. The end-of-night skill says both "parks and warms" (its 20 Dec order) and "starts the dawn flats" (its step 2) |
| Skipped tests | To account for | listed with reasons in step 2 |

How these were missed: my sweep searched for literal `"NAME.py"` strings, not names held in a
variable (`ROOT / script`), and the text rewrite ran only on top-level scripts. Step 1 adds a test that
fails on any `ROOT / ...py` launch and any `./NAME.py` command string in the code.

## 2. The work, in order

**Step 1. Close the confirmed regressions** (code; about 1 h)
- LM-17: a separate name for the code folder; LM-18: send `scripts/` files and run `scripts/stitch.py`;
  LM-19: the hook starts `scripts/` and checks the child is still running after a second, saying "could
  not be started" otherwise; LM-20: `config.SRC / script`.
- LM-23: one `mount.motion_locked()` (the lock file, or `ROOT_PROBLEM`) used by every place that now
  reads `LOCK_FILE.exists()`; stopping never goes through it.
- LM-24: rewrite both launchers through `./ty app --install-launcher`.
- LM-25: the package strings to `./ty NAME`; `nightreport` builds `./ty shoot`/`./ty patrol`.
- LM-26, proportionately: a `.partial` per send (`.partial-PID-RANDOM`), no pruning of a folder in use
  (`fuser` or a `.inuse-PID` marker), `config.toml` passed by environment, not written into the folder.
- A source test: no `ROOT /` join ending in `.py`, no `"./NAME.py` string, in any `scripts/` file or hook.

**Step 2. Isolate the tests** (about 45 min)
- conftest: every test runs with `TY_DATA` a temporary folder and `schedule.NIGHTS` in it, and a
  check at the end that nothing under the real `cache/` changed.
- LM-21: a `TY_SKY_TIME` setting read by the one place that gives "now" to astropy (only when
  `TY_DEMO=1`), set by the end-to-end test; shown passing at two different hours.
- The five skips listed with their reasons in the record; any that hides a safety test is fixed.
- Full suite once, from the isolated setup, then the real `cache/` compared before and after.

**Step 3. One connected pretend night through `./ty`** (about 1 h 30)
All in one `TY_DEMO=1` install with its own data folder: briefing made; schedule built; a science
step refused while setup is unfinished (both command forms); setup completed; a Tabby-style
monitoring step and a guided block with a filter change; then the failures I can inject in the demo
(camera gone, EQMod not running, no stars, stale radar, rain watch stopped, a failed step, motion lock
mid-run, a target queued at the end, phone send failing); a fresh session takes over from the records
(`./ty jobs --adopt`, `readiness`, the schedule); the night ends with timestamps for each step
(request, no new target, guiding stopped, park asked, warm-up asked, parked, camera free). Results are
what the files and logs show, not exit codes. Some failures cannot be made in the demo (a stale
focuser server from an ended session, a flat Ekos curve, the security camera turned away): those are
named in the record as not rehearsed.

**Step 4. Real third-party software in its own simulators** (about 1 h)
`./ty indimount sim` (EQMod 1.0, INDI 1.9.9) and `./ty phd2 sim` (PHD2 2.6.14): calibration, guiding,
dither and settle, stop before a slew, resume, and the motion lock stopping PHD2 with the stop
confirmed. Plus, with the kit indoors: the real 183M cooled by the keeper, handed cold to INDI and
back (no stars needed; nothing moves but the focuser if asked), and `ekos.driver_name()` confirmed as
the Flatpak's driver.

**Step 5. Real data on the desktop** (about 1 h, in a test output folder)
Existing IC 405 stacks to a finished picture by `picture.py --on desktop` (LM-17's route); two M31
patrol sessions joined by `stitch.py` on the desktop (LM-18), not replacing the published mosaic; one
raw session restacked remotely; one Tabby session's photometry rerun to a separate folder; one
archive copy checked by checksum. Nothing replayed is given new scientific credit; published pictures
and records are not touched.

**Step 6. The machines as they are** (about 30 min)
Laptop commit; desktop code folders; units and each timer's last run (by result, not "active"); the
sky hook's radar and satellite fresh after LM-19's fix; status page and API; planning page's date and
its commands all resolving; security camera's view; PHD2 profile, INDI ports; the focuser server and
its owner; a test phone message received; no ownerless jobs (the `products` job of session c684b60c is
on the list now); every stored command resolving. A fresh session asked to establish the same from the
records alone.

**Step 7. Record and freeze** (about 30 min)
`docs/development/qualification-2026-12-22.md`: what passed with its evidence, what remains unproven,
the commit on each machine, the checks that need stars (autofocus on stars, guide-star calibration, Dec
response), and the rollback (revert to the commit before the move, plus the saved units in
`cache/migration/systemd/`). Tag it as the version for the next clear night.

## 3. Decisions for Ryan

1. **Flats when you end the night yourself.** Today `schedule end` takes dawn flats unless you have
   given a coming-in time; the review asks for park and warm at once, flats never. My recommendation:
   on your word to end the night, park and warm at once with no flats, and take flats only at the dawn
   end the timer runs by itself. Either way the skill is made to say one thing.
2. **The camera indoors today** (step 4): cooling the 183M and handing it to INDI and back, with the
   cap on. My recommendation: yes; nothing moves but the camera's cooler.

Anything not decided by then goes ahead without those two parts, and the record says so.
