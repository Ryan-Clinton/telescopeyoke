# Offering a change to KStars: what they expect

What is still to go: [the list](upstream-waiting.md).

Read from KStars's own `AGENTS.md` and `README.md` (master 6586dc2, 27 December 2026; unchanged at 2b873db, 1 January 2027) and from their recent merge requests. Theirs
are the rules and they change: read them again before offering anything (`~/kstars-dev/kstars/AGENTS.md`, or
<https://invent.kde.org/education/kstars>). This page is the short list, for each of our pieces (`bolt-guide.md`). It covers KStars
only: the driver piece goes to INDI ([offering-to-indi.md](offering-to-indi.md)). For every project, and how it is sent: [offering-upstream.md](offering-upstream.md).

**These hold from the first line of a piece, not from the day it is offered** (28 December 2026), and so do [INDI's](offering-to-indi.md) for a driver. Writing a piece never waits for the evidence that offering it needs.

## The change
- [ ] One logical change to a merge request, on their newest master; no reformatting or tidying mixed in.
- [ ] Builds with no new warnings, and without the optional libraries (`HAVE_*` guards).
- [ ] Style: astyle at the version in `.astyle-version`, changed files only (`tools/run_astyle.sh --check --changed-since REF`; ours
      is `~/kstars-dev/astyle-env/bin/astyle --options=.astylerc`).
- [ ] New files start with the SPDX copyright and GPL-2.0-or-later lines. New public classes and methods have Doxygen comments.
- [ ] Words on screen or spoken go through `i18n()`/`i18nc()` as whole phrases with placeholders, never joined pieces.
- [ ] Settings in `kstars.kcfg`; logging by the module's category; D-Bus names never renamed or removed.
- [ ] Slow work (image processing, files) off the window's thread; widgets never touched from another thread.
- [ ] Anything that moves equipment handles failure, abort and timeout, and is no less safe by default.

## Tests
- [ ] New logic has QtTest tests beside the module's others: the normal path, the edges and the errors.
- [ ] A bug fix has a test seen to fail without the fix and pass with it.
- [ ] The module's existing tests still pass; run the programs directly, not `ctest`, and read the exit code and the `Totals:` line.
- [ ] What could not be tested is said, with steps to try it by hand.

## Documentation
- [ ] The online manual, a repository of its own (`documentation/kstars-docs-kde-org`; our clone is `~/kstars-dev/docs`): a passage for
      anything a user sees. Their README still names `kstars/doc/`, which is no longer in the source.
- [ ] A new dependency in the README's lists and `packaging/linux/debian/control`.
- [ ] The README of a part whose behaviour changed (`Tests/README.md`, the FITS pipeline's).

## The commits and the merge request
- [ ] Commit subject short, imperative, sentence case, no full stop; the body says why. Never `GIT_SILENT`.
- [ ] The description has a summary, the changes per file, notes, how to test (with the simulators), and pictures of anything new
      on screen. What was tested, where and when, is stated as it was.
- [ ] No `Co-Authored-By` or other line for an AI in a commit: KDE's [commit policy](https://community.kde.org/Policies/Commit_Policy)
      says "Authorship is for humans, not tools" (KStars's own history has such lines all the same). AI help is said in the email and the
      description instead. Our private branches keep both lines; the commits made to be sent have neither.
- [ ] The same goes for `Assisted-by`, and no tool is a copyright holder (KDE's [guidelines for contributors](https://community.kde.org/Guidelines_and_HOWTOs/Maintainers_and_Contributions), 5 December 2026).
- [ ] The owner has read the change's plain explanation and can answer for it: the same page says whoever sends a change must understand it and
      "be able to answer all questions about the code", and that a maintainer may close one thrown "over the wall".
- [ ] KDE's rules on AI were looked at again that day. A [draft](https://www.techpowerup.com/352978/kde-begins-drafting-ai-guidelines-dont-be-a-meat-proxy) of September 2026 would have descriptions, commit
      messages and replies written by the person and not by an AI; on 1 January 2027 no sign was found that it had been adopted, and the page above does not say it.
- [ ] The commits carry `ryan@ryanclinton.uk`: KDE's server refuses its own private addresses (`users.noreply.invent.kde.org`, "invalid domain"). Pushed with the key `~/.ssh/kde_invent`.
- [ ] **Not opened until the owner has tested that version themselves**, and only on the owner's go.

## Faults found in our own pieces, to look for in the next (27 December 2026)
- [ ] After a restart, with its box already ticked in the settings, everything it enables is enabled.
- [ ] Nothing tells a hand what to do while a motorized corrector is at work.
- [ ] Stop and abort end what is said, shown and awaited; a result that comes late is dropped.
- [ ] A device that goes away half way, and a number that is not one, end it safely, with a test.
- [ ] Stopped half way, the next thing said is about how things are now, not as they were before the last step.
- [ ] When it can't do its work it says why, and what was known before is not replaced by something worse.
- [ ] A saved file that is there but can't be opened is not taken for a missing one, and is not replaced.
- [ ] Two of the same kit are kept apart.
- [ ] A many-case test with a fixed seed gives the figures the description quotes, a case that must fail among them.
- [ ] Every fact shipped in a list has a source; where sources differ, it is left out.
- [ ] A wait on Align, the mount or a solver has an end, and says so.
- [ ] Commands made only for our own tests stay out of what is sent.
- [ ] A test with sound reaches a real speech service: what is in the log was not thereby said (`./ty boltsim` starts a silent one of its own).
- [ ] What failed costs nothing more: no work is done for a voice, a device or a file that is gone, and it is tried again.
- [ ] A thing measured on one star is tried with several in the image, and with one cut off by its edge.
- [ ] Where the optional part is missing (built without it, KStars's Flatpak), a test says it stays off, and the description says so.
- [ ] What the manual says about stopping, failing and trying again is what the code does, with a test for each.
- [ ] A test's limits are close to what it reaches, and the description gives the limits as well as the figures.
- [ ] The steps that move the mount are in a class that a test can run with a pretend one, not only in the window.
- [ ] What another program does for us begins after we ask, not as we ask: the time between counts as under way.
- [ ] Closing a window ends what it was doing; minimizing it does not.
- [ ] A saved list is refused for anything wrong in it, and nothing is saved that would be refused.
- [ ] What fails is told in the module's log, not only the debug log: no voice, a file not saved.
- [ ] What belongs to all of Ekos is not taken from each optical train's own settings.
- [ ] A result got a second, worse way is never passed on as if it were the first: what acts on it (a motor, learning) is told, or given nothing.
- [ ] What is drawn agrees with the numbers beside it, after every change to how the numbers are made.
- [ ] KStars's own tests of the same part, those not run automatically too (`Tests/kstars_ui`), are read and run: `testAutoCorrection` would have failed with Drift.
- [ ] What depends on the hemisphere is tested in both, and in the code beside ours too.
- [ ] Every test of a fix is run with the fix taken out, and the description says what it then showed.
- [ ] The manual's passage and the description are where a reviewer can read them (`NAME-papers` in the private review repository).

## Where each piece stands
| Piece | Checked against this list |
|---|---|
| Spoken | **Both requests open since 28 December, 12:13 UT, waiting for review** ([the program's](https://invent.kde.org/education/kstars/-/merge_requests/1935), [the manual's](https://invent.kde.org/documentation/kstars-docs-kde-org/-/merge_requests/38)); what was done before: 27 December 2026, and again on the 28th at `ee13780`: formatting clean, and the manual builds with no warning of ours (with `~/kstars-dev/docs-env8`: the manual's own theme fails on Sphinx 9, with or without our text). Used on the owner's telescope on 28 December. At `ee13780` the full tests (397) and those without Qt's speech (100) passed, the owner heard the mended voice (B1), and the pictures of both boxes are in the request (A3). **When a comment comes:** the owner answers it; the change is made on `ekos-speak-public` in `~/kstars-dev/kstars` (the manual's in `~/kstars-dev/docs`), kept the same in `paa-spoken-error` and `ours`, and pushed to the fork's `ekos-speak`, over SSH with `~/.ssh/kde_invent`; then the three required checks (astyle-check, json-validation, suse_tumbleweed_qt612) are started again by hand on the pipeline's page, as they don't start by themselves. The request as sent: `voice-papers`. All KDE's required checks passed on 28 December; no comment by 30 December. The owner approved the email on 28 December, with the two films, and had it sent, once, from `ryan@ryanclinton.uk` on 28 December, 04:29 UT; the list holds it for its moderator, as the sender is not a member: it is not to be sent again. That night the owner gave the go for the merge request too. The clean branch is public: <https://invent.kde.org/ryanclinton/kstars/-/tree/ekos-speak> (`df45b05`, the same files as `ee13780`). |
| Driver "this is home" | 27 December 2026, against [INDI's list](offering-to-indi.md). Left: its test on the mount |
| True home | `true-home-next`, `fd630fc`: passed on the telescope, and built and tested whole on 1 January 2027: **development closed**. What finished it, and what is left to send it: [its page](true-home.md). After the driver |
| The southern triangle (a fault of KStars's own, found testing Drift) | 27 December 2026. Full build (259 tests) and a run at a southern site on the simulators passed on the 28th. Branch `paa-south-triangle` (`58276da`), `south-triangle` in the private review repository; its request is `merge-request-south.md` in `drift-papers`. Ready for the owner's word. Before Drift, whose test needs it |
| The correction's timeout (KStars's own fault too: not checked after a failed solve) | 28 December 2026. Full build (257 tests) and its run on the simulators passed at `c869c75`. KStars asks for a test of it, written on the 31st (`9af521c`, the code the same). Branch `paa-correction-timeout`, `correction-timeout` in the private review repository; its request is `merge-request-timeout.md` in `drift-papers`. Left: that test run without the fix and with it (the owed job `drift-checks`), then the owner's word |
| A lost device connected again by the Scheduler ([what it showed](../roadmap.md#ekos-scheduler-on-simulators)) | 29 December 2026, on their master of that morning (`8619a32`, which changed the same file: no conflict then; on `2b873db`, 1 January 2027, one small one in `schedulerprocess.h`, so it needs a rebase, a build and its tests again), in `~/kstars-dev/reconnect`, branch `scheduler-reconnect` (`b19a6c5`), in the private review repository; its description and the manual's paragraph are in `reconnect-papers`. Two commits. The first: the limit on attempts to connect never held, as a yes or no was compared with the number allowed, so a device that could not be connected was tried every second without end; now five more tries, half a minute apart. The second: a lost device is remembered, the step stopped, only what is not connected asked to connect, and the job begun again, its sequence going on where it was; if the device can't be connected, the Scheduler shuts down as at the end of a schedule, as KStars's rules ask of a recovery, where it only stopped before with the mount as it was. Seven new cases, all failing without it on the same master: lost, lost with job progress remembered, back at once, never back, never there from the start, lost time and again, stopped meanwhile. KStars's own Scheduler tests: one other fails, `testSlewRestartLimit`, which fails without it too. Before and after, KStars alone on the simulators (`./ty ekosscheduler sim --part reconnect`, our watch left out), the same master without it and with it: camera not connected in 120 s; camera back in 4 s, focuser in 3 s, 7 frames of 7, and a stop kept. Formatting clean, no warnings; the manual builds with no warning of ours. No report of either fault found (their requests and issues, bugs.kde.org, the web). Nearest, all open on 1 January 2027: [!1877](https://invent.kde.org/education/kstars/-/merge_requests/1877), which an earlier search missed: it takes up a job when Ekos drops and returns, and changes `checkINDIState()` as ours does, so whichever is merged second is rebased; [!1939](https://invent.kde.org/education/kstars/-/merge_requests/1939), which mends the abort of a focus run that ours leans on; and [!1876](https://invent.kde.org/education/kstars/-/merge_requests/1876), which touches other lines. Unproven: that KStars alone never gets the camera back (our runs stopped at 120 and 150 s), and a device lost while focusing. The full suite (30 December): 125 of its 135 programs pass, and the ten that fail do so on `8619a32` itself without the change too, nine in the same tests and `test_ekos_guide_resolution` now and then (4 times in 10 with it, 4 in 10 without). On the cold 183M (C9, 30 December, [go 7](cooler-plunge.md), driver 2.21): disconnected in INDI, camera back in 5 s; USB power cut, back in 12 s; still cold both times, the list went on by itself and our watch was never needed. KStars 3.8.6 as released took no frame for 150 s after either, in two runs, until our watch began the list again, though after the power cut it had connected the camera itself. Not shown: the wheel's driver was started by hand after the power cut, only one frame was left of the sequence then, and it was one run. Left: the owner trying it and their word. Alone: needs none of the others |
| A refocus waits for the stars ([SkyCam](../skycam-spec.md)) | 28 December 2026, written on their master `34915ba` in `/mnt/storage/kstars-dev/sky`, branch `refocus-wait-for-stars`. In the private review repository at `24e05be8f`; its manual paragraph is in `/mnt/storage/kstars-dev/sky/docs`. The tests of its star count (20), of the refocus decisions (42, 13 of them new), of the picture handling (32) and of the picture files (92) pass. Its default of half was checked on Ekos's own count ([A5](ekos-sky-test.md)). In Ekos's windows on the simulators its own test passes, with the stars back and at the limit, and so do KStars's seven refocus tests with the option off (`ccf46dd75`). Since then, to `3f4b194e5`: a setting renamed, the usual number of stars kept after the limit, and counted afresh for another field. On this branch alone the same windows tests pass, and 13 of KStars's unit test programs (600 tests). The full suite, run with the next piece on top: nothing fails that does not fail on their master too ([A6](ekos-sky-test.md)). A picture of its settings: `/mnt/storage/kstars-dev/sky/pictures/limits-page-0923b6adc.png`. Left: a night of the owner's with it on. Alone: needs none of the others |
| Light frames without stars are repeated ([SkyCam](../skycam-spec.md)) | 29 December 2026, branch `capture-needs-stars` on top of the refocus wait, whose star count it needs, so it goes after it. In the private review repository at `0923b6adc`; its manual paragraph is in `/mnt/storage/kstars-dev/sky/docs`. Its tests pass, in Ekos's windows on the simulators too ([A10](ekos-sky-test.md)), and the full suite fails nowhere their master does not. The same picture shows its settings. Left: a night of the owner's with it on |
| Stop while the polar alignment assistant settles (KStars's own fault: it goes on and turns the mount) | **Now `assistant-stays-stopped-2` (`b7c4b86`), 31 December, one commit on their master `44f3733`**, whose `79a0adf` mends the same timer for a deleted assistant and not for a stopped one; **passed 1 January 2027**: built whole, no warning from its files; the Align tests, 8 programs, 257 tests, none failed or skipped; its own `testStopWhileSettling` and the rest of `test_ekos_pac_sim`, 6 passed (run with 8' as aligned, not KStars's 5', which its `testAutoCorrection` misses with and without this change). The fault was met on `44f3733` itself that evening: stopped while settling in True Home's window run, the assistant slewed west again. The test was seen to fail without the mend on the older code, not again on this one. Before that: 30 December 2026, on their master `07f7b96`, branch `assistant-stays-stopped` (`d0250cb`) in the private review repository: a few lines, and a test in `test_ekos_pac_sim` that fails without them and passes with them; style clean. The whole of `test_ekos_pac_sim` with it and without: the rest goes the same way, `testDeadband` and `testZeroCorrectionCompletes` passing and `testAutoCorrection` failing in both, with the same corrections to 0.1' (azimuth settles, the altitude error grows from 0.5' to 16.5'); why is not known, their code or our INDI's simulators, and it is no part of this. Left: the owner's own try and word |
| Drift | 28 December 2026. Full build (286 tests) and the simulators passed; KStars's own correction test goes the same way with it and without, at `3d3c578`. On the 31st (`7fa820b`) an image with no error takes the triangle down too. Left: that version's build and pictures (the owed job `drift-checks`), then S4b on the owner's mount (S4 waits with the learned bolts) |
| Learned bolts | **On hold since 30 December, the owner's decision, until the move to Ekos is complete: [its handover](learned-bolts-handover.md).** 27 December 2026: full build, 393 tests. On top of Drift and the timeout, 28 December: 422 tests and its runs on the simulators, none failed. Left: S4, S3, S3b and S3c on the owner's mount, the diagrams, its pictures. After Drift |
