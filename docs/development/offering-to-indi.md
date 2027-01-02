# Offering a change to INDI: what they expect

What is still to go: [the list](upstream-waiting.md).

Read from `AGENTS.md`, `CONTRIBUTING.md` and `README.md` of INDI's `indi-3rdparty` (master 381aa43, 27 December 2026; unchanged at b15c79c, 1 January 2027). Theirs are the
rules and they change: read them again before offering anything (<https://github.com/indilib/indi-3rdparty>). For KStars see
[offering-to-kstars.md](offering-to-kstars.md); for every project, and how it is sent, [offering-upstream.md](offering-upstream.md); the pieces are in [bolt-guide.md](bolt-guide.md).

## Before anything is offered
- [ ] **Their open requests and issues for the same files, read on the day the work starts and again on the day it is sent.** On 29 December
      INDI's own request 1458 had two of our four guide pulse faults mended before we began, and we found it only at the end.
- [ ] **A driver's change is also built and tested on INDI's core from master**, as their automatic checks do, and INDI's own driver on it still shows the fault. Their core's
      requests and issues (`indi`) are read as well as the driver's (`indi-3rdparty`).
- [ ] A table of every rule in their documents against the change: PASS, FAIL, NOT APPLICABLE or UNVERIFIED, each with its evidence, and nothing missing
      counted as a pass. Kept with the text, patches, runs and device logs in the private review repository, `indi-requests/DATE/`
      (`compliance.md` of 29 December is the pattern).
- [ ] What the text says a person did or heard is checked against their own words.

## The change
- [ ] One logical change on their newest master, following the driver's own patterns.
- [ ] Every command to a device comes from the maker's protocol or a real log, named in the pull request; never a guess.
- [ ] Nothing moves or powers up on connecting, loading settings or polling. Failure, abort and timeout are handled.
- [ ] A change made in several writes says what happens when one of them fails: put back and read back, or the user told what to do. A lost
      reply does not mean the command was not carried out.
- [ ] What failed and was reported is done when the user tries again; an "all is well already" answer does not skip it.
- [ ] The build tested on the device is the one offered, by commit and checksum: a version number does not say which.
- [ ] A safety check asks the device now. A driver's own "is it moving" may be an earlier reading (EQMod's: up to half a second).
- [ ] Properties are never removed, renamed or given another meaning. INDI's standard ones first.
- [ ] **The driver's version goes up with any change in behaviour**, the same in the driver and its XML.
- [ ] No warnings; every driver that shares the code still builds.
- [ ] Style: `scripts/check-codestyle.sh FILE origin/master` (`ASTYLE_BIN=~/kstars-dev/astyle-env/bin/astyle`). It looks at the whole function
      or class touched, so old faults there count.
- [ ] A licence line in every new file, with its real author.

## Tests
- [ ] An automated test without the device, seen to fail without the change and with each safeguard taken out; a private server, port and
      settings folder, `DEVICE_AUTO_SEARCH` off, and no fixed waits.
- [ ] It runs on a fake device that records the commands, and asserts on those sent and those that must not be. A driver's own simulator
      can't fail, so it can't show what a failure does.
- [ ] **A person's test on the real device, that version, before the pull request is opened**, for anything that changes what is sent to it.
      A simulator does not count. Never "tested on hardware" unless a person did it and said so.
- [ ] The request states: model, firmware, connection, computer, INDI version, what was done and seen, and what was **not** tested, every driver
      that shares the code by name. The exact build, test and style commands are kept with their results.

## Documentation
- [ ] A request to `indilib/drivers-docs` (our clone: `~/kstars-dev/drivers-docs`) for anything a user sees, with the page's `version`, and the
      two requests linked. No user documentation in the driver's own folder.

## The pull request
- [ ] Title begins with the driver (`indi-eqmod: ...`). Description: what was missing and why, the changes, the source of the commands, the
      version, and Testing with automated, hardware and not tested kept apart.
- [ ] AI help is said. Our `Claude-Session` link comes out. Opened only on the owner's go.

## Where the driver piece stands
"This is home" (`set-home` in `~/kstars-dev/eqmod/up`), 27 December 2026: checked against this list. The request, with the test on the mount
as a table, is `~/ryanclinton.uk/notes/2026-12-26/eqmod-set-home-pull-request.md`. It stands at commit `6ee08b9`, and the telescope runs that very build (`candidate-6ee08b9`).
Done on the owner's mount: C1, C2 and S8 of [the outstanding tests](ekos-sky-test.md), S8's guiding figures over our own limit and said so in the request. Left: when it is opened is agreed with
INDI's maintainers; then their newest master and the next version number, C5 (3 minutes on the mount, no stars), and the owner's go. True home's runs do not hold it back.

Put right that evening: pressed just as a move began, the first version set RA's home and not Dec's, as the driver's "standing still" was an
earlier reading; both motors are asked now, a reply cut short counts as none, and one axis failing puts both back. If that can't be done, goto
and park are refused until home is set again. Old syncs and alignment points are cleared, the saved alignment file is renamed, and a Set
at home already changes nothing. Later that night: a park position or alignment file that could not be saved or renamed is tried again by the
next Set, which used to answer "nothing is changed". A restart of the driver forgets the refusal of goto and park. The mount can then
point wrongly until home is set again, and worse than before Set, as the alignment that made up for the old home is gone: the request says so and
asks INDI whether the refusal should be kept through a restart. On the 28th: an empty name for the alignment file stopped the driver; now it does not. Built and tried with (from `~/kstars-dev/eqmod`, all exit 0):

    ./build-all.sh                     the five drivers, no warnings; and four without the alignment options
    ctest --test-dir build18 -j3       set_home.py (32 checks) and INDI's own two, 45 s (INDI's CI does not run them)
    ./five.sh                          set_home.py on all five drivers, 10 s
    python3 mutants.py                 the test fails with each of eighteen safeguards taken out, about a minute
    check-codestyle.sh FILE origin/master   the six C++ files
    ./candidate.sh                     the committed build copied to where the telescope runs it, with BUILD.txt
    ./ty indimount sim --driver FILE   TelescopeYoke's own checks of that copy, all ok, 2 minutes
    python3 shot.py                    the manual's picture: the driver in our KStars, on a display and network of its own

**Found beside it in INDI's own code, and mended** (27 December 2026), each a branch of its own on their master, both sent on 28 December 2026 on the owner's go. The drafts are
`~/ryanclinton.uk/notes/2026-12-26/eqmod-abort-pulse-pull-requests.md`.
- `abort-guide-pulse` (`93c9411`; `b34d130` as tried on the mount, the driver's own files the same): a mount stopped in the middle of a guide pulse started tracking again when the pulse would have ended, and was
  reported as not tracking. Seen on their simulator without the change and gone with it. Passed on the real mount, 28 December (C4 of [the outstanding tests](ekos-sky-test.md)). [Request 1455](https://github.com/indilib/indi-3rdparty/pull/1455), **merged by INDI's lead developer, 29 December** (`99044ab`, driver 1.8).
- `tests-wait-for-simulation` (`e9b940b`): why `reconnect_no_motion.py` failed once. It and `park_guide_pulse.py` read a setting before the driver has
  sent it; with that made to come late both fail, and with the change both pass. No driver code. [Request 1456](https://github.com/indilib/indi-3rdparty/pull/1456), **merged by INDI's lead developer, 29 December** (`1de99f3`). INDI then
  added the driver's tests, ours among them, to its own automatic checks (request 1459).
- **Every motor command in the driver against every newer instruction** (29 December 2026). Only two timers ever command a motor, the ends of the two guide pulses; gotos, parking
  and finding home are run by one status loop. Each overlap was tried on our fake motor controller (`~/kstars-dev/eqmod/next/overlap.py`, `homing.py`). Two causes were found, each a branch on INDI's
  master of that day, local, **not sent**:
  - `end-guide-pulses` (`19300dfe`): a pulse's timer outlives tracking turned off, a second pulse on its axis, or a new connection, and RA starts again, reported as not tracking; in a goto it stops Dec on its
    way (11 s in place of 7). C4b passed on the real mount, 29 December: RA ran on 477 counts in ten seconds on INDI's own, 0 with the change. The owner heard the same. **INDI's own open request
    [1458](https://github.com/indilib/indi-3rdparty/pull/1458) had tracking off and the goto first**, so what is offered is `overlapping-guide-pulses` (`53af73ef`; the code tried as `92d6cedb`, and the serial port search turned off in two older tests, the same build): the second pulse and the new
    connection only. Both fail on INDI's code and on 1458, and pass with it; five drivers, no warnings. A pulse under 100 ms has no timer, and changes nothing: tried in nine orders, PPEC on. C4d of [the outstanding tests](ekos-sky-test.md) passed on the mount, 29 December: 478 and 476 counts on INDI's own, 0 and 0 with the change. A second reader has read the final code and text. INDI's rules want a person at the test before the request is opened (the owner had offered, and our session turned it down), so it was repeated with them beside it: 477 and 478, 0 and 0. They heard both runs. **Sent on their go, 29 December: [request 1460](https://github.com/indilib/indi-3rdparty/pull/1460).** INDI merged 1458 on 31 December, as 1.9, so ours is owed its new number, 1.10, as it promised: ready on `overlapping-guide-pulses-1.10` (`348b9e39`) in `~/kstars-dev/eqmod/next/pulse`: INDI's master of 31 December taken in and the number raised, no other change; five drivers, no warnings, the driver's four tests pass (31 December). Not sent: on the owner's go.
  - `tracking-while-parking` (`573b43ea`): **dropped, 29 December: we found it ourselves, but INDI had already mended it, so it is their fix and not ours.** On INDI 2.2.6 tracking turned on or off, a change of rate, or a direction button let go gives up a park. INDI's core has refused
    them all while parking since 25 December (`067a24102`, not in a release yet), and INDI's own driver built on that core parks in all eight of our cases. We found it only at the end: the day's look at their
    requests was in `indi-3rdparty`, and this was in `indi`. C4c had passed on the mount by then.
  - `find-home-interrupted` (`1855ac74`): what the core does not cover. Tracking turned on, or a direction button for the other axis, while finding home gives up the search, and an axis slewing to its sensor goes on until an abort.
    Tried on a fake controller only: this mount has no home sensors, so it is to be a report to INDI and not a change, on the owner's go.
  - Left alone: a hand move on Dec that began during a Dec pulse stops when the pulse ends (press again). A goto or a change of tracking rate during another movement ends where it should. A pulse can not start unless the mount tracks.

"This is home" is on that master too, for when its turn comes: `set-home-next` (`b400094b`, 1.9), all four tests pass. INDI has used 1.9 since (31 December), so it gets the next free number when it is sent.

## The Inbuilt alignment plugin

INDI's core library, `libs/alignment` (29 December 2026, B13 in the bug ledger), on their master `a08ee542`. **Being finished, not sent** (2 January 2027): `e8dbcb917`, in
`cache/upstream-hunt/inbuilt-plugin/core`, in place of `a0ab1b2a9`, which is not to be sent. The package, `report.md` first, is in the private ledger's repository, `cache/offers/packages/inbuilt-plugin`; the offer is
`indi-inbuilt-plugin` in `./ty offer`, whose text and branch are still the old ones. Left: two decisions of the owner's, in that report.

- **What was wrong**: choosing the Inbuilt plugin gave it neither the mount's type nor the sync points, as every other plugin gets. In the installed EQMod's own simulation, with its Align Method on
  Alignment Subsystem (not the default), no sync and a change from Nearest to Inbuilt, a goto turned RA 33.6° and Dec 29.1° the wrong way where 9.0° and 10.0° were due; at 33° S, 129.9° and 209.1°.
  After one or three syncs the target was not a number, and EQMod refused it. The eight turns first reported were the Skywatcher Alt-Az driver on a fake mount, not EQMod.
- **The change**: the same two calls, and two older weaknesses they would newly reach. Eight new tests, all failing without it; each part taken out fails its own. INDI's four test programs that
  use this code pass, five other drivers build, and with request 2599 merged in both sides' tests pass. In EQMod's own simulation every turn is within 0.03° of the one due. How far it goes wrong
  without the change follows the sidereal time, so the figures above are one evening's.
- **For the mount**: `./ty indimount inbuilt`; `sim` runs the same steps on EQMod's simulator. There on 30 December: with the mend every axis within 0.02° of the turn due, without a sync and
  after one; without it the place read jumped from Dec +60.0° to +79.6° with nothing moving, and no GoTo was sent.
- **On the real mount**, 1 January 2027: passed (C10 of [the outstanding tests](ekos-sky-test.md)), with the earlier version of the change; INDI does not ask for it, its rules wanting no hardware test for a change to the library alone. Request 2599, still open, adds tests at the same place.

## EQMod's backlash setting: a goto's direction forgotten (found 1 January 2027, waiting to be prepared)

- **Waiting for `upstream-preparer`** (the owner put it on the list, 1 January 2027, evening): not started; they start it, by name. Before it is sent: the real mount's test under *Shown*, and their go.
- **What is wrong**: `StartMotor()` compensates when the new direction differs from `LastRunningStatus`, which only the stop functions set. A goto that ends by itself never passes through them, so as tracking
  goes on after one that ended backwards, the driver sees no change of direction and compensates nothing. Still so on INDI's master, 1 January; no issue or request about it found in `indi-3rdparty` or `indi`.
- **The change**: one line at the end of `StartMotor()`, `LastRunningStatus[axis] = NewStatus[axis]` (`cd06d0c`, `~/kstars-dev/eqmod/next/slack`).
- **Shown**: on the driver's own simulator with 0.35° of slack put in the gears, with and without it ([the two nights](../roadmap.md#ekos-scheduler-on-simulators)). **Not shown**: that it takes up a real mount's slack (the next clear night's first test).

## Weather Watcher: how old a reading may be

29 December 2026, branch `weather-watcher-max-age` (`a7c7295`, version 2.4) on their master `a08ee54`, in `/mnt/storage/kstars-dev/sky/indi`; built in `/mnt/storage/kstars-dev/sky/indi-build` (removed 30 December for disk space; `sh /mnt/storage/kstars-dev/sky/indi-conf.sh`, then `make -C /mnt/storage/kstars-dev/sky/indi-build`, makes it again). The patch, its manual page's and the changed files are
in the private review repository, branch `weather-watcher-max-age` (`d3f2add`). **Nothing offered.** What it does and why: [SkyCam](../skycam-spec.md), piece 4.

- **Upstream**: a search of INDI's requests and issues, and the driver on their master, showed nothing about old readings on 29 December.
- **Tests**: seven of its own, and their four of the first client's settings, pass; no compiler warnings; style clean. Each safeguard taken out makes a test fail, but one: a source that cannot be read is also caught by its missing time.
- **On 30 December**: all 60 of INDI's tests that this build makes pass (its server's tests are not among them, the server being left out). One other driver, the Celestron focuser, does not compile here: this computer's newer compiler
  takes a warning in `celestronauxpacket.cpp` for an error (`make -k` goes past it); that file is INDI's own, untouched. With Ekos on the simulators it held jobs as meant ([SkyCam](../skycam-spec.md), piece 3).
- **Not done**: a real weather station. It sends nothing to a device, so INDI asks for no hardware test.
- **Known**: with a reading too old the source is asked again every 5 seconds, as INDI does for any failed reading.

## The Altair driver: the cooler

`indi-toupbase`, the driver for Altair's cameras and ten other brands of the same make (from 29 December 2026), on their master `381aa43`. The code to be sent is branch `toupbase-offer`, whose tested build is `777da6f` (every test passed on the 183M, 1 January 2027, but C9, which was run on 2.23). Until 31 December it ended at `8179e4a` (2.23) on `toupbase-headers`, with INDI's ramp at `ef5eb63`; the two tables below are of that.
To read: `toupbase-headers` (`f5d8c9e`) and `indi-temperature-ramp` (`0a176de`) in the private review repository; `toupbase-cooler` there is an early version. **Nothing offered.**

<a id="the-altair-driver-who-has-it"></a>
### Who has it, and what the requests must hold

30 December 2026, 14:50. The session that wrote versions 2.7 to 2.13 and the first ramp change is closed. **"Ekos Capture migration and camera ownership" has the driver, INDI's ramp and the requests;
"Ekos-sky-test" has the runs on the camera.** The first confirmed it that afternoon, with both ends and both trees clean, and begins the `./ty offer` record once C9 has passed. If the code changes, it moves the ends named here. Everything below was compared that day: every commit is in the two branches named, nothing is uncommitted, and the changed files in the private review repository are the same.

**What is sent is the end of the branches, never an early piece of them.** Several early versions were wrong by themselves, and the later ones put them right:

| Piece | Commits, in order (version) | Why not without the rest |
|---|---|---|
| The cooler, `indi-3rdparty`, `toupbase-headers` | `08e7c79` (2.7), `9ccbca3` (2.8), `79a0a93` (2.9), `e2e79fd` (2.10), `263c71f` (2.11), `2a5cde2` (2.13), `c743bff` (2.15), `38b8198` (2.16), `f8484a0`, `658293e`, `05345c8` (2.17 to 2.19), `8a52919`, `937ddf8`, `f1404e5`, `8179e4a` (2.20 to 2.23) | 2.7 and 2.8 alone failed on the camera; 2.8 refused a temperature asked for on connecting (mended in 2.15); 2.11 could start a cooler nobody asked for (2.13); all before 2.17 plunge when started warm with power kept; before 2.21 a sensor that warms while the power goes is cooled at once to an old step; 2.17 to 2.21 can leave a cooler off that began warmer than its sensor settles |
| A camera unplugged, the same branch | `5544c18` (2.12) | a fault of its own, so it can be a request of its own |
| Readout speed and set temperature in the header, the same branch | `7425e60` (2.14) | a request of its own; its test needs the cooler's fake camera |
| INDI's ramp, `indi`, `ramp-from-last-step` | `7f2af4d`, `ef5eb63` | the driver's cold starts were all judged with it, so the two requests name each other. The first alone still steps again when asked twice |

**What is shown on the camera, and on which build.** The six starts and the last line are of 2.23 (`8179e4a`), then the build to be sent; what `777da6f` has shown is in the list after this table:

| Shown | Build | So for the one to be sent |
|---|---|---|
| Three gentle cold starts of three (C6) | 2.11, ramp `7f2af4d` | how it starts was changed by 2.17 to 2.23: to be shown again |
| Two hours cold; unplugged warm, twice; Ekos's two hours (C7, C8) | 2.13, ramp `7f2af4d` | C9 is the next long run; what it does not cover is said in the request |
| The header's two settings, two frames | 2.14 | the rest by C9, below |
| Kept power let go, 11% kept, once | 2.18, ramp `ef5eb63` | shown again on 2.19 with more kept, next line |
| Kept power let go, 31% kept, once: asked for 21.6 at 22.6 °C, 20.0 at the lowest, settled in 202 s (`docs/nights/2026-12-30/cooler-cure-2.19.json`); 2.14, asked for 21.1 °C, had fallen to 10.3 °C | 2.19, ramp `ef5eb63` | that start had no ramp to follow; 2.21 changes what comes after the power is gone. C9, on 2.21, next line; then warm starts on 2.23 |
| Six starts of six cooled, three of them with pictures from the first moment, 3.1 °C in a minute at the most (`docs/nights/2026-12-30/cooler-starts-2.23.json`, `cooler-starts-2.23-exposing.json`) | 2.23, ramp `ef5eb63` | none began on a sensor that settles much under where it began, so [the start that never cooled](#the-start-that-never-cooled) is still not shown on the camera, nor its cure |
| Kept power let go, 31% kept, once: settled in 171 s, 1.6 °C below at the most (`docs/nights/2026-12-30/cooler-power-kept-2.23.json`) | 2.23, ramp `ef5eb63` | the driver to be sent |
| Lost while cold, twice (disconnected in INDI, its USB power cut): cold again without a plunge (2.9 °C in a minute at the most), 17 good frames, every check passed ([C9, go 8](cooler-plunge.md)) | 2.23, ramp `ef5eb63` | with KStars as released. One start was from 19 to 21 °C with power kept, the other still cold |
| Lost while cold, four times (twice disconnected in INDI, twice its USB power cut): back each time, cold again without a plunge (2.7 °C in a minute at the most), 23 good frames, every one with READSPD and SET-TEMP. All checks but one, which was the filter wheel's ([C9, go 7](cooler-plunge.md)) | 2.21, ramp `ef5eb63` | one of the four was from warm (17 to 21 °C), the others still cold. It began within 0.5 °C of where the sensor settles, with no power read, so it says nothing of [the start that never cooled](#the-start-that-never-cooled) or of much power kept |

**Before the requests are opened**, beside [the list for every change](#before-anything-is-offered) and [`./ty offer`](offering-upstream.md):
- [x] **The start that never cooled** (30 December, 16:48, on 2.21: 12 minutes at 24 °C, the cooler off, [readings](../nights/2026-12-30/c9-6-target-dropped.json)) is explained and covered by a check that fails without the cure ([below](#the-start-that-never-cooled)): done on the fake camera. Done on the camera too, 31 December, two starts of two on `5e2bf3c`, whose code is 2.23's ([readings](../nights/2026-12-30/cooler-starts-lib62-heated.json)).
- [x] The warm start with about 30% kept passes, then C9, on the commit to be sent: both on 2.23, 30 December. If the code changes after either, what it changes is tried again: the starts, the kept power and the capture run were, on `777da6f`, 1 January; C9 was not.
- [x] **The makers' new library**, on the camera: the build of `5e2bf3c` with it, at the same time as the start that is owed above. INDI took version 62.33562 on 30 December (`0add439`, their [#1462](https://github.com/indilib/indi-3rdparty/pull/1462)), which leaves the driver's own source as it was; our runs on the camera are on 60.33015. On the camera, 31 December, with it: three starts of three cooled. With 31 % of its power kept: no plunge, settled in 183 s, at most 2.0 °C below its set point ([record](../nights/2026-12-30/cooler-power-kept-lib62.json)). The whole capture run, the starts and the kept power again, on the code as it is now: passed on 1 January on `777da6f` (below).
      Built with the new one that day (`05345c8`, `~/kstars-dev/toupbase-build/lib62/`): no warnings, every call it makes is there, all the checks on the fake camera pass. The library itself is not in those checks, so the plunge and its cure
      are still to be seen on the camera with it, or the request says they were not. The header's changes are names and version only; what changed inside is not known.
- [x] Both branches moved to INDI's newest master (`0add439`; `indi` `a08ee54`), 31 December, with no conflict.
- [x] INDI's own driver on INDI's newest core still shows the faults: `0add439` on core master with the makers' new library, 31 December, on the fake camera: the plunge with power kept, a cooler switched off in a ramp and on again by its next step, a failed reading taken for 0 °C, a camera's target sent after its cooler (`indi-requests/2026-12-31/camera/indi-own-0add439-core-master-lib62.log`).
- [ ] Others' requests on the same files answered: [2577](https://github.com/indilib/indi/pull/2577), open, touches `indiccd.cpp`; none open touched `indi-toupbase` that day.
- [x] The commits put together so that each request is one change with its test, one step up in version, and no step that a later one undoes: branch `toupbase-offer` (`~/kstars-dev/toupbase-newest`, and in the review repository), 31 December.
      The cooler with the fake camera (`a9b0312`, 2.7), then a camera unplugged (`aeff16a`, 2.8), then the header's two settings (`75177c4`, 2.9); the last two use the first one's fake camera, so they go out after it. It was `8179e4a`'s code (2.23) until a second reader went through it that night; since then it differs in what they found:
      - Connecting with the sensor cold put the cooler on by itself to let its power go, against INDI's rules and our own commit message. Now it is switched off and left off; a temperature asked for within 15 s goes on from the power it had.
      - On INDI's own core a ramp outlived a reconnect and would have switched the cooler on. The driver ends it itself now, so it no longer needs our two core commits.
      - A camera whose power can't be read, or never reads under 0.1 V, could never start its cooler.
      - The camera could be freed while INDI was still saving a frame; the header asked a camera that might be closed.
      - The commit message put a plunge on our own driver 2.14 (10.3 °C) down to INDI's. The one of 20 December, 02:13 (23.8 to 12.5 °C, given 22.9), was INDI's 1.9.9 driver, not the source being changed: that one has plunged only on the fake camera, and the request says so.
      - Read a second time, `c79d55d` had three more faults: one failed power reading as it was opened gave up the gentle start; asked for a warmer temperature after a cold reconnect, the cooler stayed off; a camera unplugged as a frame was saved could still be freed too soon, two at once most of all. A third reading and another session's remark gave two more: a camera that keeps its last target was still left off when asked for a warmer one, and a cooler switch in a settings file saved by INDI 1.9.9 was acted on as it was loaded (this laptop's own `.default` file says On). **On the camera itself, 31 December, 04:38, 2.23 switched the cooler on by itself**, on the 3050 with nothing asked for: just opened, the camera said 0 °C for more than the 5 s the driver waits, so it took the sensor (18.6 °C) for cold and let its power go: 4.9 % for about 4 s at the most, switched off by the watch there. The new one starts nothing by itself, and waits 30 s for the first reading. Mended, each with a check that fails without it but for two at once, which was by reading.
      A fourth reading found one more: found with its cooler on and started without its power known, the driver let the power go again when a warmer temperature was asked for. Mended in `272379d`, with a check that fails without it: 100 of 100 on INDI's own core, 25 unpluggings of 25, 20 of 20 under a memory checker. INDI's own driver fails 71 of those, and uses memory it has freed when a camera is unplugged, in 10 runs of 10 under the memory checker. **`09c42da` is not to be used for cooling.** Before that, all 99 checks passed on INDI's own core and on ours, each commit by itself too. `c3ef51f` (104 of 104, and the same unpluggings) adds a fourth change: a camera this user may not use is refused. The vendor's library opens it and then refuses every call, and the driver said it was connected. On the camera itself, closed at USB on the 3050, 31 December: `09c42da` said connected for 2 min 29 s, `c3ef51f` said permission denied and stayed unconnected for 4 minutes. The build tried on the camera was `candidate-09c42da-core-ef5eb63-lib62` (now in `/mnt/storage/telescopeyoke/camera-driver-builds`): the same source as `75177c4`, file for file. **On the camera, uncooled, 31 December, on the 3050:** at 05:57 and 06:02 `09c42da` switched the cooler off as it connected, sent the camera nothing to start it, and Ekos took 7 frames of 1 s. Those two do not show that no power was given: the 0 % shown was not measured, and the watch's stop at 2 °C could not have fired. The run at 06:59 is the one that measured it. But from the first frame the sensor's reading fell, 24.1 to 22.8 °C in 42 s, stepped back to 24.1 as the last one ended, and was at 23.4 when it was closed 33 s later. A step of 1.0 to 1.3 °C is common in this camera's readings with the cooler off; the slow fall was measured next. **06:59 to 07:13, a build that logs the camera's own voltage and fan at every poll (for that only, not for offering): 812 looks of 812 at voltage 0, the cooler off and the fan unchanged.** With the steps taken out, the reading rose about 2.9 °C while the camera was connected and idle, fell from the first frame on, and stayed at 22.8 °C, where it began, for the last four minutes. So not the cooler, by the camera's own word; that the sensor warms while it runs free before its first exposure fits, and is not shown. While the camera says its cooler is off, the driver shows a power of 0 without asking for the voltage. Settings saved before the camera is connected are blank and refused at the next load: INDI's own driver does the same on the fake camera. (Records: `~/pxe-3050/records/driver-altair-09c42da/`, `diag-0658/`.) A fifth reading, the evening of 31 December, found a gap in `c3ef51f` that was there before it: found with its cooler on, and its start failed while the sensor was still cold, the camera was left with its cooler off when a warmer temperature was asked for again. Mended in `698831c` (the commits are now `251bfbe`, `9d3bd0f`, `5ed2a1b`, `698831c`); a cooler whose state cannot be read is now refused with an error there. Four new checks fail on `c3ef51f` and pass on it. Its full set passed on 1 January: 109 of 109 on INDI's own core, 25 unpluggings of 25, 20 of 20 under the memory checker, each commit by itself; INDI's own driver passes 28 of the 109. **On the camera, 1 January, 05:33 to 05:42, `698831c` failed**: after a USB cut the device unplugged, kept in memory for INDI's own thread, went on answering beside the new one. The camera was opened twice, every command was carried out twice, and the cooler's switch was told as On when told off, until the service's watch closed the camera. The fault came with our own change for an unplugged camera, and its test had looked at only the first thing sent. Mended in `777da6f` (the commits are now `251bfbe`, `776ddc1`, `fadd693`, `777da6f`): such a device answers nothing. The same picture was made on a fake camera that refuses a second opening, and is gone with the mend. 111 of 111 checks, 20 of 20 under the memory checker, 50 unpluggings of 50 on an idle computer (under heavy load both builds miss the test's 5 seconds now and then). **No build before `777da6f` is to be used for cooling.** The two starts of that morning count for nothing. **On the camera with `777da6f`, 1 January, 14:41 to 16:53, all passed** (`indi-requests/2026-12-31/camera/on-camera-777da6f/`): connected, and again after a USB power cut, with the cooler off at 0 %; four starts, 2.2 °C in a minute at the most; started with 31 % of its power kept, 1.9 °C below its set point (the limit is 2, so a narrow pass, and one run); 17 frames with KStars at -5 °C through a disconnection and a USB power cut, both settings in every header. Shallow starts from a warm sensor but for that one capture. A second reader went through the newest changes that evening: no serious fault; three narrow ones left in the code, as a change now would need the camera's tests again, and told in the requests. **Owed: a person's test**, as INDI's rules ask.
      Noted for INDI core, not ours and harmless here: a compressed frame's memory, taken with `malloc`, is given back with `delete []` (`CCD::uploadFile`).
      Each built with the makers' new library on INDI's newest core with our ramp (`~/kstars-dev/toupbase-build/three.sh`): no warnings, every check on the fake camera passes, style clean.
- [ ] What was not tested said by name: one camera (the 183M), the ten other brands only compiled, the days and places as they were.
- [x] A manual page for `drivers-docs` for what a user will see: a start that waits while kept power is let go, and its error after 10 minutes. Written into their pages for the Toupcam and Altair cameras, 31 December: branch `toupbase-cooler`, `~/kstars-dev/drivers-docs-cooler`, two commits, one for each request; goes out with them.
- [x] That error, the cooler switched off after 10 minutes, seen in a test: 31 December, at real speed on a fake camera whose power never comes down, given up after 600.1 s, the cooler off, in Alert, started when asked again (`cooler-given-up-after-10-minutes.log` there). Too long for the driver's own test.
- [ ] The three requests' text is drafted (`request-1-cooler.md` and the two beside it, in `indi-requests/2026-12-31/camera/`), and a fourth since, with the camera's figures filled in on 1 January; who watched it is left open. Then the owner's go, the last changes read by a second reader first. No `./ty offer` record is begun for any of these yet.

### The mount's limits

30 December 2026. INDI core, branch `telescope-limits` (`d001415`, on their master `a08ee54`) in `~/kstars-dev/indi-core/limits`; to read: `indi-mount-limits` in the private review repository. Nothing is offered, and it is not part of the cooler's requests.

- **What was missing.** No client can hold a limit for the others, or for itself once it has crashed. INDI has only settings that a few mounts keep in their own hardware (iOptron v3, 10micron, ATCS, TYR). A distance from the Sun was found nowhere in it.
- **Asked for before, and what was said.** A meridian limit for EQMod was requested in 2018 ([556](https://github.com/indilib/indi/issues/556)) and written ([612](https://github.com/indilib/indi/pull/612), by encoder counts, closed in 2019 unmerged). EQMod's author thought it belonged "at the telescope
  class level", if not with the clients; INDI's maintainer thought with the clients. One of KStars's developers answered that a client can't be trusted for safety. **So the request may be turned down on that ground; it is to be asked about before it is sent.**
  Their testers' faults with 612 are answered here: off until set, no warnings when unset, and the way back open.
- **What it does**: [the roadmap](../roadmap.md), "The mount's limits". One new property, `TELESCOPE_LIMITS`, saved with the driver's settings.
- **Tested.** 19 tests against a pretend mount: both sides, either side of each limit, no location, the Sun down, tracking that will not stop, a way back, near the pole, a park and a search for home, kept for the next start. Seen to fail with each of 18 safeguards taken out, but for one:
  "with no location the Sun is taken to be up" can show only while the Sun is down at longitude 0. INDI's own tests of parking, the simulator and coordinates pass. `limits-mutants.py` and `conf-limits.sh` in `~/kstars-dev/indi-core`.
- **The real EQMod on its simulator** (`candidate-limits.sh` in `~/kstars-dev/eqmod` builds it; `./ty indimount sim --driver FILE`): GoTos 7.6 h west and east refused, 7.3 h west allowed, tracking stopped, a hand slew further out stopped and one back let go on, a GoTo 30° from the Sun refused.
- **Found beside it, ours**: a refused GoTo's answer was missed when the next position report came within a third of a second (`indimount._set`). Mended, with a test.
- **Not shown**: a real mount; a GoTo whose path nears the Sun, outside the pretend mount; a hand slew aborted near the Sun on EQMod; other drivers (all share the class, none tried).
- **Known limits of it.** It judges by where the driver says it points, so an unsynced mount is judged wrongly. The hour angle does not say which side of the pier the tube is on. A slew is seen once a poll, so it overshoots by up to a poll's movement.

### How it came about

The first two changes, in `~/kstars-dev/toupbase`; the later ones follow in the order they were found.

| Branch | What was wrong | Now |
|---|---|---|
| `toupbase-target-first` (`08e7c79`, version 2.7) | A temperature asked for switched the cooler on and only then sent the target, so it began towards whatever the camera held (10 °C after a power cut, [measured](../validation.md#20-december-2026-the-183ms-cooler-at-a-cold-start-and-after-a-fault)). A target the camera refused left the cooler running | The target first; refused, the cooler stays off |
| `toupbase-failed-reading` (`9ccbca3`, version 2.8), on top of it | A failed reading of the sensor was kept as 0 °C, and INDI's ramp steps from that figure: at 15 °C with 1 °C a minute, the next target was -1 °C, not 14. The same between connecting and the first reading, and for as long as that one failed. Afterwards the driver said the target was reached, which ended the ramp | The last real reading is kept, the sensor is read on connecting, and a ramp under way goes on. With no reading since connecting, a temperature asked for was refused and the cooler left as it is (kept until there is one from 2.15, [below](#a-temperature-asked-for-as-it-connects)) |

- **Source of the order**: our own starts on the 183M, target first, three of three gentle; and INDIGO's driver for the same makers' cameras, which sends
  `put_Temperature` and then turns the cooler on (`ccd_temperature_handler`).
- **Tested on a fake camera** (`tests/cooler.py`, `tests/fake_altaircam.cpp`: the real driver, the vendor's calls answered by ours and written down): eleven
  checks, 5 s. On their master four of the first six fail, on the first branch alone those about readings. All eleven brands' camera drivers compile with no warning.
- **On the real 183M, 29 December, build `9ccbca3`: not passed.** Three cold starts through INDI, its ramp at 1 °C a minute (`./ty indicam bench`, files in `cache/indicam/`):

  | Start | What happened |
  |---|---|
  | 01:42, from 11.8 °C (`20261229-014152`) | gentle, 1.8 °C at most in a minute; then stuck at -0.9 °C for five minutes, short of -5 °C. A run on INDI 1.9.9 on 19 December stuck at the same figure |
  | 02:22, from 17.9 °C, USB power cut just before (`20261229-022213`) | sent 17.7 °C first, then 17.8, 16.8 and 15.3 °C at 6, 11 and 16 s, the cooler at 13 to 15%: 2.4 °C below its set point (2 allowed) and still falling when the check stopped it |
  | 02:26, from 21.2 °C, USB power cut just before, a first step of half a degree held (`--settle 120`, `20261229-022622`) | sent 21.1 °C; 19.0 °C at 27 s, 2.1 °C below it, the fall slowing and the cooler at 7 down to 3%; the check stopped it at its 2.5 °C in a minute |

  So the target sent first is not enough for a gentle start every time, and nor is a smaller first step. At 3 to 7% the cooler in the third start was not
  running flat out for the camera's own 10 °C. `altair.py`'s second start of 20 December dipped too, 1.2 °C below its set point at 5%, and came back.
  Whether the third would have come back is not known, as it was stopped.
  **The control**, 02:30, `altair.py` after the same power cut, two minutes after the third start, from 22.6 °C: at most 0.4 °C below its set point in the first 80 s, the cooler
  at 2 to 3% (`cache/jobs/20261229-023012-cold-control-31b21c`). Once each, so it points to INDI's driver and does not prove it. The difference: `altair.py` switches the cooler on
  with the sensor's own temperature as its target and lowers it after that; the driver switched it on with the lower one already given.
  **Now written so in the driver**: `79a0a93`, version 2.9, on `toupbase-start-at-sensor` (13 checks on the fake camera; all 11 brands compile).
  **On the real camera**, 02:38, from 21.5 °C (`20261229-023847`): gentle as it started, never more than about 1 °C below a set point. Stopped at 8 minutes, at 12.2 °C: the reading
  had jumped from 14.0 to 14.9 °C and then fell 2.7 °C within the minute. So the start is mended, on one start, and the ramp is not; it did not reach -5 °C and is not a pass.
  **The ramp is INDI's own, not the driver's** (`libs/indibase/indiccd.cpp`, `checkTemperatureTarget`, the same in INDI's source of 28 December): each step is the sensor's reading
  less the slope. This camera's reading jumps up about 1 °C every minute or so, with `altair.py` as well, so the steps came out uneven (15.1, 14.4, 12.9 °C). `altair.py` steps from its last target.
  **Written**: each step from the last one given, and never more than two beyond the sensor (INDI core `7f2af4d`, on `ramp-from-last-step`; 6 tests). The real driver on the fake camera,
  its reading made to jump, sent 19.0, 18.9 and 16.4 °C before the change and 19, 18 and 17 after it.
  **On the real camera it cooled all the way**, 03:09, build `e2e79fd` with that core, from 24.2 °C (`20261229-030859`): -5 °C in 32 minutes, the targets 1.0 °C apart but for the last few,
  at most 2.0 °C in a minute, straight through -0.9 °C with the cooler at about 31%, then -5.1 to -5.4 °C over three 60 s frames. One start, its cooler told off by our own watch as it connected.
  The driver's ramp back up is not shown: our watch turned the cooler off as the warm-up began (our fault, since mended).
  **Why it stuck at -0.9 °C**: most likely the same ramp. Near there the sensor runs up to 2 °C behind its target, and a target always 1 °C below the reading can never open that gap. The cooler was
  not at its limit: it passed -0.9 °C at a third of its power. The runs that stuck did not keep their targets, so this is inferred.
- **Two things told wrongly as it connects**, on the real camera (`cache/indicam/first-readings-20261229.txt`): 0 °C for about a second, which the library gives as the camera opens and the driver
  published as a reading; and the cooler's switch as ON, which was written in the driver and never asked of the camera. Both mended in `e2e79fd`, version 2.10, on `toupbase-true-at-connect`
  (18 checks on the fake camera; 3 of them fail without it). On the real camera the first reading was then a real 22.6 °C, once.
- **The camera cools by itself after a power cut** (03:50, `cache/indicam/cooler-at-connect-20261229.txt`): opened by the driver with nothing asked of it, its cooler was on and at 21% two seconds
  later, the sensor at 18.2 °C. It makes for its own 10 °C from the moment it is opened. `altair.py` is caught by it too: at 03:54, with the same commands as the gentle control of 02:30, the sensor
  fell from 21.2 to 13.2 °C, 7 °C below a set point the camera had read back as taken (`cache/jobs/20261229-035440-keeper-clear-794ef8`). So the control did not show that the fault was the
  driver's alone, and the starts at 02:22 and 02:26 may have been this. That a target given while it is already on is not followed is likely, not shown.
  Now, in `263c71f`, version 2.11, on `toupbase-true-at-connect`: the cooler off as the camera is opened, and started again only by a temperature being set, or where the sensor was already within
  3 °C of its target, held cold. 25 checks on the fake camera, 6 of them failing without it.
  **On the real camera**, once each after a power cut: left alone, power 0 for 15 s and the switch told as off (`cooler-at-connect-20261229-263c71f.txt`); given a target at 2 s, 1 °C below the sensor, at
  most 0.4 °C below it in 60 s with the cooler at 5% at most (`cooler-asked-at-once-20261229-263c71f.txt`). So it needs no rest before it starts; `altair.py`, which switches off later, does.
  Most likely what counts is that the camera's own cooling never gets going, which is not shown.
  **The first of three full cold starts is clean**, 04:14, from 21.6 °C (`20261229-041448`, with core `7f2af4d`): at most 1.7 °C below where it began in the first minute, -5 °C in 28 minutes,
  at most 2.0 °C in a minute, no stall, the cooler at 36% at most; three 60 s frames at -5.3 to -5.4 °C. **The driver's ramp back up, seen for the first time**: -5.3 to 21.0 °C in 29 minutes, at most
  1.8 °C in a minute, the cooler off at the end. The bench itself still says not passed, for two headers INDI does not write (READSPD, SET-TEMP) and because KStars would not start here
  (Flatpak's document folder is not mounted), so Ekos on the cold camera is still not shown.
  **The second is clean too**, 05:17, from 22.0 °C (`20261229-051728`): at most 1.8 °C below where it began in the first minute, -5 °C in 30 minutes, at most 2.1 °C in a minute, no stall, the cooler at
  36% at most; three frames at -5.2 to -5.4 °C; back to 21.1 °C in 29 minutes, at most 1.8 °C in a minute, the cooler off. The same three marks against it.
  **The third is clean too**, 06:20, from 22.4 °C (`20261229-062039`): lowest 20.0 °C, 42 s in, about 1.5 °C below its first set point of 21.5 °C, the cooler at 2% and then 0 as it came back; -5 °C in
  29 minutes, held at -5.3 to -5.4 °C over three frames, back to 21.6 °C in 29 minutes, at most 1.8 °C in a minute, the cooler off. That dip was a fall of 2.4 °C from the first reading, close to
  the 2.5 °C in a minute at which our guard stops it; this camera's reading also jumps by up to about 1 °C, so part of it may be the reading.
  **So three starts of three were gentle**, none more than about 1.5 °C below its set point (the limit was 2), the set points 1.0 °C apart until the last few degrees. One camera, one night, indoors.
  **Two hours cold, on `2a5cde2`: not a pass, by one frame** (08:10 to 11:08, `20261229-081021`). -5 °C in 29 minutes, at most 2.1 °C in a minute; 120 of 120 frames of 60 s, none late.
  The first read -5.6 °C, 0.1 outside the limit, as our bench began it while the sensor was still falling (it now waits for two steady minutes); the other 119 read -5.3 to -4.9 °C. Ekos opened and
  closed half way left the camera connected and its cooler on; the sensor read -4.4 °C just after, 0.6 from its target, and -5.1 °C by the end of the next frame. Warmed in 27 minutes, cooler off.
  **Ekos taking the pictures for two hours, on `2a5cde2`** (12:41 to 15:38, `20261229-124103`): 120 of 120 frames of 60 s, none late, gain and offset right in every header; the sensor -5.4 to -4.9 °C with them,
  -5.6 °C at the coldest between them; -5 °C in 26 minutes, at most 2.1 °C in a minute; still connected and cold when Ekos stopped, warmed in 26 minutes, cooler off. The bench's only marks against it are
  READSPD and SET-TEMP, which INDI does not write and our darks are matched by: writing them is [a change of its own](#two-settings-missing-from-the-frames). Once, indoors. The camera lost while cold: C9's seventh go, 30 December. Still owed: the go to offer it.
- **A camera unplugged** (found by reading, 29 December). INDI's hot plug manager removes the device and finds it again; two faults in the driver as it goes, both
  there before our changes (the restarting of the cooler is ours): it read memory it had already freed (AddressSanitizer, on the fake camera), and the removed device lived on until the next look, its timer telling properties already deleted and sending the
  closed camera a target and its cooler. Mended in `5544c18`, version 2.12, on `toupbase-camera-unplugged`: 28 checks on the fake camera, one failing on `263c71f` both times; all 11 brands compile. The cooling
  code is not touched. Found again, the camera is not connected: INDI leaves that to the client.
  **On the real camera**, 08:08, warm, once, on `2a5cde2`, its USB power cut at the hub (`cache/indicam/replug-20261229-080848.json`): gone from INDI, found again by itself 10.5 s later under the same name, the
  driver never restarted; connected by us, its cooler off at 0% for 15 s, then a frame.
  **The lead itself, pulled and put back by hand**, 11:15, warm, once, the same build (`replug-20261229-111541.json`): gone, found again by itself 16 s later (the time it was out included), not connected; connected
  by us, its cooler off at 0% for 13 readings, then a frame. That frame's gain was the driver's own 100, not the 800 set before: a client has to set the camera up again as well as connect it.
  Not shown: a loss while cold or in the middle of a frame.
  **Our own candidates up to `263c71f` could not have shown it**: their INDI library was built without udev, so it stopped looking after a minute. Built with it now, and `candidate-ramp.sh` refuses one without.
- **It goes for its own 10 °C each time it is opened, not only after a power cut** (07:46, `cache/indicam/handcold-20261229-073752.json`): our own software was holding it at 0 °C, let it go, and the driver found
  it at 10 °C with its cooler on and the sensor at 1.9 °C. Given 0 °C, it was at most 3.5 °C and back at 0 in about 40 s, and held -0.3 to -0.4 °C. The same again on `2a5cde2` at 07:57
  (`handcold-20261229-075501.json`), and `altair.py`, taking it back at -0.6 °C, read a target of 10 °C as well (`cache/jobs/20261229-075937-keeper-0e36ad`).
  So `263c71f` was wrong to start a cooler again when the sensor was within 3 °C of its target: between 7 and 13 °C it would have started one nobody asked for (it does on the fake camera, at 9 °C). Taken
  out in `2a5cde2`, version 2.13: off at every opening until a temperature is asked for. 32 checks on the fake camera; how the cooler starts and ramps is not changed.
- **What caused the plunges of 20 December**: the camera going for its own 10 °C is now seen directly after a power cut. The 02:13 start that night was not after one, and stays unexplained.
- **The cooler's own switch**, turned on before any temperature is set, now holds the sensor where it is (`263c71f`); it used to make for whatever the camera held.
- Rebuild: `build.sh`, then `ctest --test-dir test`; `brands.sh` for all brands; `candidate-ramp.sh` for the build the telescope tries, with INDI's changed library beside it: `candidate-2a5cde2-core-7f2af4d/`, with `BUILD.txt` (kept since 31 December in `/mnt/storage/telescopeyoke/driver-builds/`, as C7 and C8 were run on it).

## The filter wheel's driver: a wheel that lost its power

`indi_sx_wheel` (Starlight Xpress), found by [C9's seventh go](cooler-plunge.md) on 30 December 2026: the USB power cut took the wheel with the camera, and no filter could be changed for 24 minutes, until the driver was started again.
Its source says why, the same in INDI's master that day (`0add439`). After a failed write it keeps the dead handle, asks it four times a second for good, and stays connected, so no program knows to connect it again. No report or open request of it was found at INDI.

One more found in reading it, shown on the fake wheel only: **the filter names lost.** Connected while the wheel says it has 0 filters, INDI cuts the saved names down to none, and saves that. Our wheel has answered (0, 0) before (8 December, cause not found), but not after tonight's power cuts.

**Not a fault: the wrong filter in silence.** This page said from our notes that a wheel goes to filter 1 when its power comes on. It does not after a USB power cut of 8 s: read with no driver on it, it was back on the filter it had been on, from 4 and from 6, from its first answer about 2 s after the power came back
([every answer](../nights/2026-12-30/wheel-first-answers.json)). Not known: a longer cut, or its 12 V. The change asks for the filter again only if the wheel is on another.

**The change** (`fb577d5`, `b6fcaa4`, `8ab152b`, version 1.16; branch `sx-wheel-lost` in `~/kstars-dev/sxwheel` and, as `17158c7`, in the review repository): a wheel that does not answer is looked for once a second for 30 seconds, its slot Busy, and then said to be disconnected; standing still it is asked where it is every 2 seconds; 0 filters is not believed; connecting looks for the wheel for 5 seconds, and waits up to 30 while it says 0.
Connecting and polling never turn the wheel, as INDI's rules ask (`b6fcaa4` did, and INDI's own does on connecting): the clients are told where it stands. Only a turn that a client asked for, cut short by the loss, is asked for again.

- **On the real wheel, `fb577d5`**, 30 December, 19:46 ([record](../nights/2026-12-30/wheel-power-cut.json)): three USB power cuts, standing, turning and for 30 s. Each time it was said to be gone within 2 s, and was back on its filter with its names once connected again.
  The first try at connecting failed each time, about a second after the camera was back: the wheel sits behind two hubs and came 2.3 s after it. `b6fcaa4` is the answer to that, and to a version still told as 1.15 (INDI keeps an old `sxconfig.h` in the source, found before the one CMake makes).
- **Tested**: `tests/wheel_lost.py`, twelve checks on a fake wheel, about 45 seconds, on the very build and on INDI's newest core (`a08ee54`, 30 December, `~/kstars-dev/indi-core/next.sh`), where INDI's own driver still shows the fault. The test fails with each of fifteen safeguards taken out (`~/kstars-dev/sxwheel-build/mutants.py`). No warnings; INDI's style check passes.
- **On the real wheel, `b6fcaa4`**, 30 December, 20:45 ([record](../nights/2026-12-30/wheel-power-cut-1.16.json)): the two 8 s cuts, standing and turning, were got over with no program connecting anything, 14 s after the cut; after the 30 s one it was said to be disconnected 32 s after the cut, and the first connection worked. Filter and names right each time.
- **On the real wheel, `8ab152b`** (`~/kstars-dev/sxwheel-build/candidate-8ab152b/`), 30 December, 22:40 ([record](../nights/2026-12-30/wheel-power-cut-8ab152b.json)): the same three cuts passed. Back by itself after the two of 8 s, standing and turning; said to be disconnected after 30 s, and the first connection worked. Connecting sent the wheel nowhere: the driver said no turn, and the filter stayed where it was.
- **Ekos's list, on `b6fcaa4`**, that evening ([C9, go 8](cooler-plunge.md)): the slot was Busy 11 s through the cut, the filter was right after it, and every filter change that followed worked.
- **`8ab152b` and `bfb2276` (the same machine code) are not to be sent, nor used** (31 December, 00:00). A second reader found, on the fake wheel, that with the driver disconnected a filter asked for, or the saved settings loaded, opened the wheel and turned it: `fb577d5` took out INDI's own guard against that.
  Also: after a loss a filter number INDI had refused was sent; a wheel that takes a message and never answers hung the idle driver; a failed connection gave no reason; and one that went on saying 0 filters was connected with 12. The three cuts on the real wheel met none of these.
  All are mended, each with a check that fails on `bfb2276`. That build (`2871376`) passed the same three cuts on the real wheel at 00:08 ([record](../nights/2026-12-30/wheel-power-cut-2871376.json)).
- **To be sent: `f7070ef`** (branch `sx-wheel-one`, `~/kstars-dev/sxwheel-build/candidate-f7070ef/`; the same file, by its checksum `e4e776ef`, as `89ba611`, two of its checks tightened since). **On the real wheel, 31 December, 01:38, passed** ([record](../nights/2026-12-30/wheel-power-cut-f7070ef.json)): 16 turns and a minute standing, 143 answers, the longest 1 ms, never said not to answer; back by itself 14 s after both short cuts, said lost 32 s after the long one began and connected again at the first try. A third reading of `f21674a` (`7db9319` is the same driver, its test mended) found that a wheel said to be lost because it went on answering 0 filters was not let go, so nothing else could open it. Mended, with a check; the message for it is its own now.
- `f21674a`, after a second reading of `2871376` found smaller faults: a filter asked for in simulation could go to the real wheel once simulation was switched off; the slot could stay in alert after a loss; a wheel that went on saying 0 filters after one was asked for good. Twenty-five checks and twenty-nine safeguards on `f7070ef`, the safeguards each missed when taken out, and all of it on INDI's newest core too.
  The driver now gives the wheel one second for each answer, where INDI's waits for good.
- **On the real wheel, `f21674a`**, 31 December, 00:13 ([record](../nights/2026-12-30/wheel-power-cut-f21674a.json)): 18 filters asked for (17 turns, as it stood on one already) and a minute standing, 155 answers, the longest 1 ms, never said not to answer; then the three cuts as before, back by itself 14 s after the two short ones, said lost 32 s after the long one began.
  That the time is the wheel's own, and not a read of something already waiting: `./ty sxwheel timing`, 25 questions, nothing waiting before any or left after its answer, the longest 1.6 ms (00:20).
- **Loading the saved settings still asks for a filter**, on every wheel INDI has: its core saves the filter with them (`FilterInterface::saveConfigItems`). Not ours and not changed; the request says so.
- **Firmware**: the wheel tells none, and INDI's driver has no question for it. Its USB description says release 0001 (`bcdDevice`), 1278:0920, "SxFilterWh": given as that.
- **Owed: a person at the wheel**, about five minutes. INDI's rules (`AGENTS.md`, 2.6 and 5.3) let no request open for a change to what a driver sends until a person has confirmed the test on the device, and every run so far was a program's with nobody there. This page had left that out.
  `./ty ekoscold hand --wheel-driver ~/kstars-dev/sxwheel-build/candidate-f7070ef/indi_sx_wheel` says aloud what to do: hear it turn to each place, hear nothing as it is connected, pull its USB lead twice. Passed on the fake wheel. Then the owner's go. Their manual's page says nothing this changes.

**The wheel left with no driver on it** (30 December, seen on the real wheel after the driver was stopped). INDI's own HID library (`libs/hid/hid_libusb.c`, the same in their master) takes the wheel from the kernel to open it, and does not give it back when it closes it; and INDI ends a driver by killing it (`LocalDvrInfo.cpp`, SIGKILL), so then nothing is closed at all. It is so with their driver as with ours: both use that library.
Until the wheel's power was cut nothing but INDI could open it, `./ty sxwheel` included. `./ty sxwheel` now gives it back to the kernel itself: on the real wheel, left so for an hour, it opened and answered (30 December, 20:44). Giving it back in INDI's `hid_close` would mend a clean disconnect only: not done, and to be offered, if at all, as a change of its own to their core.

## Two settings missing from the frames

`7425e60`, version 2.14, on `toupbase-headers` (29 December 2026), on top of the cooler's changes; the same Altair driver. To read: `toupbase-headers` in the private review repository (`a9027c8`). **Nothing offered.**

- **What is missing**: the readout speed and the cooler's set temperature are in the driver's control panel and not in the FITS header. Darks are matched by both; `CCD-TEMP`
  says where the sensor was, not where it was held. INDI's drivers write neither anywhere in the source we have.
- **Now**: `READSPD` and `SET-TEMP`, both asked of the camera as the frame is written, not taken from what a client last asked. A setting that cannot be read is left out. `SET-TEMP` is
  there only while the cooler is on, as this camera says 10 °C when nobody has set it. During INDI's ramp it is the step the camera was given, so a frame begun before the ramp has ended matches no dark, as it should not.
- **Why in the driver and not Ekos or INDI's core**: INDI lets a client add any header (`FITS_HEADER`), but that is the client's word: it goes on being written after the setting has changed.
  Core knows the last temperature asked for, not whether the cooler is on. Nothing was found in Ekos that writes either.
- **Does it belong upstream**: likely. INDI took the same kind of change to this driver in August 2026, for the same reason (Conversion Gain,
  [#1381](https://github.com/indilib/indi-3rdparty/pull/1381)). It would be a request of its own. The two do not rest on the cooler's changes, but the test does (its fake camera is theirs), so it is rebased when one of them goes.
  `SET-TEMP` is the name other programs use; `READSPD` is ours, so the name is theirs to choose, and ours to follow.
- **Tested**: a frame taken on the fake camera and its header read: the cooler off, both set, a target the camera refused, a speed that cannot be read, the cooler off again. All the driver's earlier
  checks still pass, and all 11 brands compile. **On the real camera, two frames so far** (30 December, 00:02, taken by Ekos): both say READSPD 3 and SET-TEMP -5.0, as asked, the sensor at -5.3 and -5.4 °C. After a loss, and on every good frame: C9's seventh go, 30 December, on 2.21 (23 frames). Before it is offered: the owner's go.
- Rebuild: `~/kstars-dev/toupbase-build/candidate-headers.sh`, from `~/kstars-dev/toupbase-headers`; the build was `candidate-7425e60-core-7f2af4d/`, and is now the one below.

### A frame that says another's exposure (found 30 December 2026, not begun)

In INDI's core, not the Altair driver: `CCD::ExposureCompletePrivate` puts a finished frame's length and start in two members of the camera (`exposureDuration`, `exposureStartTime`), and the
header is written from them. It runs in a thread for each frame, and a camera with a guide chip has two, so a guide frame that ends as a picture is being written gives the picture its own.
Seen on INDI's CCD Simulator with PHD2 guiding by its guide chip, 1 s guide frames: 3 of 58 pictures of 4 and 8 s said EXPTIME 1.0, and one more in an earlier run, as bright as the ones beside it, had the guide frame's start as well. The same lines are in INDI's
newest master (`a08ee54`); no report of it was found. Darks are matched by EXPTIME, so such a frame would be calibrated wrongly. The owner's cameras have no guide chip, so it does not touch this rig. A cure would carry
the two values with the frame; it needs a test that makes the two end together.

### A temperature asked for as it connects

`c743bff`, version 2.15, on top of it (30 December 2026). To read: `e3c8fd0`, on `toupbase-headers` in the private review repository. **Nothing offered.** It belongs with the failed-reading change (2.8), whose fault it mends, and goes in with that one.

- **What was wrong, and ours**: since 2.8 a temperature asked for before the camera had given its first reading was refused, and nothing asked again. INDI's own driver takes it (and starts the ramp from a false 0 °C).
  On the real camera, 30 December, 00:05:51, the first go at C9: put back after a disconnection, asked for -5 °C at once, refused, and left warm (`cache/ekoscold/20261229-234144`). Any client that sets a temperature on connecting would lose it.
- **Now**: it is kept, told as Busy, and given with the first real reading, so the ramp starts from the sensor. A later request takes its place; turning the cooler off or disconnecting drops it. One out of range is refused at once, as before.
- **Tested**: the fake camera, all the earlier checks and the new ones; all 11 brands compile. Passed on the 183M on 30 December with 31% kept (the table above); C9 is the long run of it.
- **The plunge of 30 December, 00:12:40** (`cache/ekoscold/20261230-001240`, driver `7425e60`): from about 21 °C to 16.0 in 15 s, the cooler at 31%, then on down to 10.3 with 21.1 °C asked for, where our guard shut it. **The cause, shown that morning on driver 2.16**: the camera started again with the power it had when it was lost cold, 32.8% ([why, and the test](cooler-plunge.md)). What the 183M was seen to do above, its 10 °C included, is to be read with that.
- **INDI's ramp, asked again or cut off** (INDI core `ef5eb63`, on `ramp-from-last-step`, on top of `7f2af4d`; to read: `indi-temperature-ramp`, `0a176de`, in the private review repository). Three faults, each shown with the real driver on the fake camera before the change and gone after it:
  - asked twice, 2 s apart, it began again from the sensor and took a step at once: 20.3 and then 17.8 °C on the camera that night, at 1 °C a minute;
  - asked every 4 s, it took no step in 66 s, as each request started its timer again;
  - disconnected during a ramp and connected again, it gave the next step within a minute or so, and the driver switched the cooler on for it with nobody asking.
  It now goes on from the last step, begins again only when turned round or when the sensor is more than two steps behind, and ends with the connection. 9 tests of the steps; the checks with the driver are `core-ramp.py` in `~/kstars-dev/toupbase-build`.
- **The cooler's power told as 0 while it ran** (driver `38b8198`, version 2.16; `5c296c1` in the review repository): switched off and on again within 1% of its last power, clients were not told. Found by reading, mended, one new check.
- **Power kept from the cooler's last run, let go as it starts** (driver `f8484a0`, `658293e` and `05345c8`, version 2.19; `ab25178`, `09bb58f` and `3c5ae68` in the review repository; 30 December 2026). The cure for [the plunge](cooler-plunge.md):
  - started, the cooler has its target 20 °C above the sensor, looks once at 2 °C above, and with no power shown in 7 s there gets the temperature asked for: 10 s on a start with none kept. With some, the target comes down by steps (20, 14, 10, 7, 5, 3, 2 °C above), each until
    nothing is given for 5 s. It is switched off for a moment whenever the sensor is 1.5 °C down. After 10 minutes, or 5 s with the power or the sensor unread, it is switched off and told as an error (the 10 minutes by reading only);
  - opened still cold with its cooler on, as after a loss of USB: asked for a temperature it goes on from the power it has, once 3 s at the sensor's own temperature show no fall; asked for nothing, the power is let go and the cooler switched off;
  - switching off is at once, as before: it is how a guard stops the cooler, so the cure is all in the start;
  - the cooler's own switch starts it the same way, and is refused before the first reading, when it would have made for the camera's 10 °C;
  - found with it: the cooler switched off during a ramp was switched on again by the ramp's next step (by reading). The ramp now ends with it.

  **On a fake camera that keeps its power, with figures fitted to the 183M's readings:** at 30% kept and 22 °C, 2.16 fell to 9.9 °C (the real one, to 10.3). 2.19, asked for 21 °C:

  | Kept | Lowest as it was let go | It took | Lowest after |
  |---|---|---|---|
  | none | 22.0 °C | 10 s | 21.4 °C |
  | 5% | 21.2 | 56 s | 20.4 |
  | 10% | 20.5 | 70 s | 20.4 |
  | 15% | 20.4 | 93 s | 20.4 |
  | 20% | 20.3 | 103 s | 20.4 |
  | 30% | 20.3 | 184 s | 20.4 |

  Taken over at -5 °C it stayed there; at 8 °C with far too much kept it was not taken over, and went 1.8 °C down. All 11 brands compile. **On the real camera: 2.18 once, with 11% kept** ([gentle, with little to spare](cooler-plunge.md)); **2.19 not yet.**
- **Nothing told is not nothing kept, and it does not go while nothing is given** (both found on the camera's own readings by the session that ran the tests). 20 °C above the sensor hides about 17% of the power, and the camera tells its power up to 3 s late: 2.17 looked nearer once, too soon.
  2.18 looked for 7 s, but waited 30 s at 20 °C above between looks, and there the camera holds what is kept: 16% was back after one such wait. With the fake camera made to do the same, 2.18 failed at 5% and up. 2.19 steps nearer, so the cooler goes on giving a little.
- **An old step given once the power is gone** (`8a52919` and `937ddf8`, version 2.21; `e3fe2f2` and `8d688bb` in the review repository). Found by C9's fifth go: the ramp's first step was worked out when the temperature was asked for and given minutes later,
  the sensor by then warmer by as much as it had been cold. The temperature is now asked of INDI again when the power is gone, so the ramp starts from the sensor as it is. On the fake camera, at 12 °C with 30% kept and 1 °C a minute asked for, the sensor was at 21.0 °C when 2.19 gave it 11.0, and 2.21 gives 20.0.
  2.20 missed a temperature asked for before the first reading, and after a loss gave the one of before it; read by the session that runs the tests, shown on the fake camera, mended in 2.21. On the camera: C9's seventh go was on 2.21, with no power read at its start.
<a id="the-start-that-never-cooled"></a>
- **A cooler left off when its sensor began warmer than it settles** (`f1404e5`, version 2.22; `4006e78` in the review repository). C9's sixth go: asked for -5 °C at 25.7, 12 minutes at 24.0 to 24.5 °C, the power read as 0, then Idle and off. While the kept power is let go, a fall of 1.5 °C switches the cooler off until the
  sensor is back within 0.5 °C of where it began. It needed 25.2 °C and the room gave it 24. After 10 minutes that ends as an error, told for one second. **Explained by reading, by the go's own readings and on the fake camera, where it comes every time; what the driver said that day was lost, so not proven of that go.**
  It needs no power kept: a sensor falling by itself is enough. On the fake camera, in a room of 22 °C, 12 starts on each build, 1 °C a minute asked for, "unplugged and back first" making no difference:

  | Began at | Kept | 2.14, 2.16 | 2.17 | 2.18, 2.19, 2.21 | 2.22, 2.23 |
  |---|---|---|---|---|---|
  | 22.0 °C | none | cools | cools | cools | cools |
  | 23.7 | none, 2% | cools | cools | cools | cools |
  | 23.7 | 5% | cools | cools | **left off** | cools |
  | 26.0 | none | cools | cools | **left off** | cools |
  | 26.0 | 5%, 30% | cools | **left off** | **left off** | cools |

  "Left off" is no target given in 250 s, the cooler off. 2.21, followed to its end: off from 21 s, Alert at 600.0 s, Idle and off at 600.5, as the go was found ([every start](../nights/2026-12-30/cooler-start-by-build.txt)). So our own letting go of the power brought it in, with 2.17, and 2.18's longer look made it likelier. INDI's own driver has nothing of it, as it starts at once (it has the plunge, and here began its ramp at 0 °C, before its first reading). 2.22 goes on from where the sensor has settled, and a start that failed stays in Alert, its readings still told, until it is asked again.
- **Readings that jump** (`8179e4a`, version 2.23; `f5d8c9e` in the review repository). While the 183M takes pictures one reading is often 0.6 °C from the next and has been 2.3 (goes 4 and 5, readings 5 s apart, by the session that runs the tests). One low reading could switch the cooler off, and 2.22 hardly ever saw such a sensor as settled.
  The middle of the last five readings, half a second apart, is judged now, and the sensor has settled when no new high has come for 20 s. On the fake camera with jumps of up to 1.9 °C: from 22 °C with none kept 2.22 took 57 to 69 s to start and 2.23 11 s, as with none; from 26 °C, with 5 or 30% kept, 2.22 had not started in 7 minutes in 4 tries of 4, and 2.23 started in 72 s (5%) and 180 to 220 s (30%).
  The price: the middle lags by about a second, so at 20 to 30% kept the sensor goes to 19.5 °C where it went to 20.3. How the real jumps look from one half second to the next is not known.
- **On INDI's newest core** (`a08ee54`, 30 December, 47 commits after the one it was built on, our two ramp commits applied to it without a conflict): driver 2.23 passes all its checks and the ramp's four, on the fake camera, with no warnings (`~/kstars-dev/indi-core/next.sh`). The real camera has not been on it.
- **The build C9's seventh go was on**: `candidate-937ddf8-core-ef5eb63/` (2.21). **The build with all of it**: `candidate-8179e4a-core-ef5eb63/` (2.23). All the driver's checks and the ramp's pass on both. The start before it (2.19) passed on the 183M once, with 31% kept (the table above); its two cold hours, and the changed ramp over them, are C9's: C8 was on the one before.
