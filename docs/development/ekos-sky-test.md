# Outstanding tests: what needs stars and what doesn't

Every test still owed on the KStars and INDI pieces, and on the software updated on 27 December 2026. What each piece is and has
shown so far: [bolt-guide.md](bolt-guide.md). A result goes in that page's table the same day, with its figures, pass or not, and the
test comes off this list.

| Piece | Still owed, no stars | Still owed, stars |
|---|---|---|
| Spoken | nothing: **both requests to KStars are open since 28 December**, the program's [!1935](https://invent.kde.org/education/kstars/-/merge_requests/1935) and the manual's [!38](https://invent.kde.org/documentation/kstars-docs-kde-org/-/merge_requests/38) | **Done 28 December** ("Passed already"): focus and polar by ear, and S6 after it |
| Driver "this is home" | C5, on the commit that is sent | nothing: S8 is closed, and True home's runs (S7) are not the driver's |
| Driver, stopped during a guide pulse | **nothing: C4 passed 28 December**, sent to INDI that day and merged on the 29th ([1455](https://github.com/indilib/indi-3rdparty/pull/1455)) | none |
| Driver, guide pulses that outlive tracking off, a second pulse, a new connection or a goto | C4b ([what it is](offering-to-indi.md)) | none |
| True home | nothing | S7, then C3 |
| Drift | A1 | S4b (alone, as it is to be sent), S4, and S6 beside it |
| Learned bolts | A1, A1b on the bolts alone, A3, B2 | S4, S3, S6, then S3b and S3c on later nights |
| A refocus waits for the stars | A6 | S9 |
| Light frames without stars are repeated | A10 | S9, with both options on |
| INDI's Altair driver, the cooler | C6, C7, then C8 ([what it is](offering-to-indi.md#the-altair-driver-the-cooler)); its tests on a fake camera passed 29 December (A7) | none |
| Ekos's Scheduler, for the night's imaging | C9 | S10 |
| The updated software | none | S0, S8 |

**Spoken is offered on its own, so it is tested on its own**: every Spoken test here runs in the build that has nothing else of ours
(`KSTARS_APP=~/kstars-dev/app-voice`), and does not wait for the other pieces.

**Learned bolts and Drift are tested as they would stand in KStars**: the bolts on top of Drift and nothing else of ours, in
`~/kstars-dev/app-bolts-next` (branch `bolts-on-drift`), by the guide's own buttons, as it has no voice and none of our private orders.
Drift goes first and alone, so it has a short run of its own as well (S4b).
True home and the night itself run in `ours`, all five together; what is offered of True home is built and tested alone in A2.

## Does not need stars

### A. The computer alone, nothing for the owner

| | Test | It passes when | State |
|---|---|---|---|
| A1 | **Each branch built whole, with KStars's own tests**: `ours`, Learned bolts, Drift, Spoken. Then `ours` on the pretend sky (`./ty ekosmount bolts --learn --sim`, `bolts --sim`, `./ty boltsim --kept`) and Spoken on its own (`./ty boltsim --focus`, which also stops the speech service and starts it again, and `--spoken`). Last, Spoken built as on a computer without Qt's speech (`./ty kstarsdev build --without Qt6TextToSpeech`) | No failure and no new warning, skipped tests counted apart; both pairs learned as given; the failed speech said once and back within 35 s; without speech it builds and both boxes stay off; style and manual checks pass. The bolts pass or fail by Ekos's own figures: the voice has a line of its own. Kept with it: the commit of KStars and of the branch, the compiler, Qt, the counts | **Done, 27 December:** `ours` at `e8de776`, with KStars's own tests and on the pretend sky ("Passed already" below). Learned bolts alone, at `d76f069`: built whole, 393 tests in 11 programs, none failed or skipped, no warning from our files. **Spoken passed at `ee13780` (the voice mended after its night under the sky), 28 December:** 16 programs, 397 tests, none failed or skipped, and both pretend runs: focus by ear, and aligned by ear in 8 turns to +1.8', -1.2'. In `app-voice`. Built as on a computer without Qt's speech, 5 programs, 100 tests passed. **The bolts on the finished Drift (`bolts-on-drift`, `f54879b`, in `app-bolts`), 28 December:** 422 tests in 11 programs, none failed or skipped; `bolts --still 1 --sim` passed, the figures within 0.3' with the mount not tracking for a minute; `boltsim --corrector` **failed**: the bolt guide closed as it should, but the correction did not stop at its time limit when the pictures stopped solving, as the limit was not looked at after a failed solve, nor is it in KStars today. Mended the same night (Drift `2fe7037`, the bolts `e97c15b`, `ours` `6bc21a9`), to be shown by the same check on `ours`; no motorised corrector is in S4 or S3, so `f54879b` stays right for them. **`ours` with all of it (`6bc21a9`, in `app-next`, so that the telescope's own `app` stays as it is), 28 December:** 600 tests in 18 programs, none failed or skipped. Its pretend home run passed (0.00° left on both axes), `bolts --still 1 --sim` came out all as given, and a corrector stopped at its 60 s with 15 pictures in a row unsolved. The first tries of those two failed for the pretend sky, whose stars went with the hour; it is the same rich field at any hour now. A correction also settles on a pretend mount that swings and turns as a real one (`boltsim --settle`): KStars alone 0.8' from the pole, with Drift's first version 1.7'. Passed as well: `bolts --learn --still 1 --sim`, where the mount also stops tracking during one learning turn on each pair and the rates must come out as given. **Done the same morning:** True home alone, going back to clouded places (`e0cbff5`, in `app-home-next`): 376 tests in 11 programs, and its window run all as given. Drift alone (`3d3c578`, in `app-drift`): 286 in 8, and `bolts --still 1 --sim` within 1.1' of the bolts. The correction's time limit alone (`c869c75`, in `app-limit`): 257 in 8, stopped at its 60 s after 27 pictures with no stars. The correction triangle at southern sites alone (`58276da`, offered apart): 259 in 8. `ours` with all of these (`cb5d5e8`, in `app-next`): 610 in 18, and its settle, corrector, `--measure` and `--put-out 0.5 -0.5` runs as given. None failed or skipped in any. KStars's own `test_ekos_pac_sim` comes out the same with Drift and without: at its own 5' threshold it goes either way, one pass and one failure each on clean settings, as its first altitude figure (0.5') is on the edge of what KStars leaves alone, and over the edge KStars takes the azimuth move for a wrong direction in altitude; at 8' both passed, 48.2' to 4.5' in three corrections (one run each; `cache/pac-own-20261228/`). The triangle as drawn, north and south, tracking and not: `./ty boltsim --triangle [--south]`, `cache/triangle-20261228/`. **Learned bolts on Drift's newest version and the time limit (`bolts-on-drift`, `0e029e3`, in `app-bolts-next`; `app-bolts` stays `f54879b`):** 422 tests in 11 programs, none failed or skipped; `bolts --still 1 --sim`, `boltsim --corrector` and `bolts --learn --still 1 --sim` all as given, the last by its own buttons, pressed as a person would (it takes no orders as `ours` does): 1.30 and 1.70° a turn learned as given, aligned in 17 turns to 2.1' in all. **Nothing is left of A1.** All by `~/kstars-dev/queue.sh` and `tonight.sh` |
| A1b | **What can go wrong with the bolts**, in `testboltguide` and `testbolttuner`, never tried on a clear night: closed while learning (`learningStoppedHalfWay`); stopped after one pair, or learning that fails later (`aPairIsKeptOnceItIsLearned`, `turnsThatContradictWhatWasKnown`: what was saved holds); a picture lost after a turn (`afterALostImageTwoNewOnesMustAgree`); a restart (`tuningLearnsAndIsKept`, `boltsim --kept`); 900 made-up mounts (`someoneAtManyMounts`). A motorised corrector switched on while the guide is open closes it (`./ty boltsim --corrector`, INDI's pretend one), and its correction stops when its time is up though the pictures can't tell the error (the same command, since Drift's last change) | no failure | **Done in `ours`, 27 December**, but for the time limit, which needs Drift's last change. **Again on 29 December**, on the pretend sky: the bolts' own build (`0e029e3`, `app-bolts-next`): `boltsim --kept`, `boltsim --corrector` (stopped at its 60 s, 21 pictures unsolved) and `bolts --learn --still 1 --sim` (1.70° and 1.30° a turn for 1.7° and 1.3°, aligned in 17 turns, 1.8' from the pole) all as given; `ours` (`2267648`, `app-next`): `boltsim --settle` (0.7' from the pole) and `--corrector` as given. The first tries of the bolts' `--corrector` and `--learn` were spoiled as another KStars test on this computer closed their pretend servers |
| A2 | **True home, alone and in `ours`**: the seven parts under this table. A2a to A2e are the branch offered to KStars (`true-home-to-send`) with nothing else of ours; A2f is `ours`, which the telescope runs. A pass of one is not a pass of the other | every part, each kept with its commit | A2a to A2d and A2g passed; A2e is partly done, and A2f is owed. Each is marked in the table below. The branch alone is queued (`~/kstars-dev/queue.sh`, then the jobs `alone-window` and `alone-measure`) |
| A3 | **Pictures for the requests**: both Speak boxes (**done 28 December**, `./ty boltsim --pictures`, kept beside the request); True Home before Start, while measuring, done, stopped part way, and refusing (`ekosmount home --sim --window` takes them all as it runs, into `cache/ekosmount-sim*/pictures/`); the Bolt Guide with an instruction and after learning; Drift's correction triangle while the mount is not tracking, which has to agree with the figures | readable, taken from the very build offered | True Home's **done 28 December**, from the build offered (`e0cbff5`), kept in `cache/true-home-pictures-e0cbff5/`; the rest after A1 |
| A4 | **A refocus waits for the stars: its rules**, `KSTARS_DEV=~/kstars-dev/sky ./ty kstarsdev test` of `test_starcountmonitor`, `test_camerastate` and `test_cameraprocess` (branch `refocus-wait-for-stars`, nothing else of ours) | no failure. Among them: cloud that thickens bit by bit never becomes the usual sky; each target, filter and exposure has its own reference; a count that failed is not a frame without stars; the wait's limit is not begun again by a cloudy frame; a focus problem is refocused at the limit. **Passed** 29 December, at `24e05be8f`: 20, 42 and 32, none failed, and KStars's own `testfitsdata` 92, one skipped by itself |
| A5 | **The threshold on Ekos's own count**: its star search, run on our kept frames of a night with cloud, both ways it can count (the middle quarter of the picture, which is its default, and the whole) | the frames whose starlight had gone are found, and clear ones are not. **Done** 29 December on 852 frames: half is the right default, with false alarms where few stars are counted. Figures: [the spec](../skycam-spec.md), "The threshold on Ekos's own count" |
| A6 | **The whole of it in Ekos's windows, on the simulators**: a sequence with a refocus every few minutes, the CCD Simulator's faintest star made brighter part way (its cloud), then put back. Again without putting it back. Again with the option off. With it, KStars's own capture tests and the full suite | the refocus waits, says so, and goes with the first frame that has its stars; at the limit it goes without them; with the option off nothing differs from KStars as it is. **Partly passed** 29 December, at `ccf46dd75`: the first two, as the test `testCaptureRefocusWaitsForStars` (again at `3f4b194e5`, the branch alone, with 13 of KStars's unit test programs, 600 tests, none failed; it waited with 0 stars where about 110 are usual, and refocused once they were back; with a limit of 1 minute it refocused without them), and KStars's own seven refocus tests with the option off. Owed: its other capture tests and the full suite |
| A7 | **INDI's Altair driver on a fake camera**: the cooler given its target before it is switched on, and a failed reading not taken for 0 °C (`ctest --test-dir ~/kstars-dev/toupbase-build/test`, the real driver with the maker's library answered by ours) | every check passes (eleven), no warnings, and all eleven brands that share the code compile | **Done 29 December**, at `9ccbca3`. INDI's own driver fails four of the first six. It says nothing of a real camera: that is C6 |
| A10 | **Light frames without stars are repeated**, `KSTARS_DEV=~/kstars-dev/sky`, branch `capture-needs-stars`: the unit tests of A4, and `testCaptureNeedsStars` in Ekos's windows on the simulators. Then the same job run by Ekos's Scheduler, and once with a refocus due as well and both options on. Never two of these at once: in the sealed sandbox they share one folder, and one empties it under the other | the job ends with all its frames with stars, and the count of files the scheduler makes is the same number. **Partly passed** 29 December, at `54970733e`: units 24, 53 and 32, none failed; 8 of 8 frames captured with 3 without stars kept apart and not counted, by Capture alone and by a job of the Scheduler, in two fields one after the other under one name. Both options together passed before the last change (stars counted afresh for another field); KStars's own capture count tests (23) too. Owed: the full suite |
| A8 | **A pretend night with Ekos the only one to ask for a picture**: `./ty ekoscapture night` ([what it showed](../roadmap.md#ekos-capture-on-simulators)) | two filters have the frames asked for, those under cloud turned down and taken again; dithered and refocused in the sequence; stopped in mid exposure and stays so; the second target, darks, bias and flats; parked | **Passed** 29 December, 8.4 minutes: 8 and 5 frames accepted, 3 turned down and 3 more asked for, 1 refocus, no window. Since then PHD2 is named in the profile (the frames and calibration parts passed again, 14 dithers), and by themselves `--part stops` (every way of stopping, and a refocus that fails under cloud), `dropout` (the camera gone 30 and 95 s) and `shoot` (`shoot.py` on Ekos's frames: to its count, stopped at Ekos's window, the camera gone 30 and 75 s) passed |
| A9 | **A pretend night run by Ekos's Scheduler**: `./ty ekosscheduler sim --part science`, `cloud`, `faults` ([what it showed](../roadmap.md#ekos-scheduler-on-simulators)) | science: two targets, two filters, a better target breaking in and the first going on after it, frames turned down and taken again. Cloud: stopped, tracking, unparked, then on to its count; a later target waited for without parking. Faults: a camera lost that nobody else connects again, KStars killed and the night taken up from its folder, the Scheduler stopped in KStars with our loop still running, a new session, a change of plan, the stop taken back, the park | **Passed 29 December at `6822a226`**, all three parts. Science, 7.9 minutes: 7 L and 4 R, 4 L and 3 L good frames, exactly those asked for, 3 turned down and taken again, no stall. Cloud, 10.7: 6 and 2 frames; the later target waited for unparked, its first frame 80 s after its time. Faults, 10.5: the camera still disconnected after two minutes, connected when our watch gave the list again; 4 good frames before KStars was killed, 8 after; the stop in KStars held until taken back. **Science again from a new clone of GitHub at `d3844708`**, by the written steps (`./ty ekoscapture sim` once, then this): passed in 9.1 minutes, PHD2's star lost in 0 of 111 guide frames; before Auto star was on, a new profile lost it in 187 of 207. **`--part reconnect`**, what KStars does by itself: 3.8.6 fails it (the camera not connected in 120 s), KStars with our change passes (3 s, the focuser 4 s, 7 frames of 7, a stop kept). Owed still: the `stop` command on a running Ekos (in C9) |

**A2, part by part.** The pretend mount's home is 3.2° and 2.4° out, its tube 0.5° out of square, its polar axis off the pole. Its site is
where it is midnight now, so it runs at any hour.

| | What | It passes when | State |
|---|---|---|---|
| A2a | The branch alone, the whole of KStars built, with the Align tests it had | it builds with no new warning; formatting checked; no failure, skipped tests counted apart | **Passed** 28 December, at `78318a5`: built; no warning from its files; the 15 changed source files in KStars's style; 11 test programs, 365 tests, none failed, none skipped. Again at `d7ce84f`: 366, none failed or skipped. **And at `e0cbff5`**, the version to be sent: built; 11 programs, 376 tests, none failed or skipped. **And at `c46f5b6`**, which waits for clouds and is the version to be sent now: built; no warning from its files; 11 programs, 388 tests, none failed or skipped |
| A2b | `testhomefit` | errors of home, cone and polar axis given to it come back; places that cannot settle home, or do not agree, are refused | **Passed** 28 December, at `78318a5`: 18, none failed, in KStars's own build |
| A2c | `testtruehomerun`, and the same with each of 28 safeguards taken out | no failure; every one taken out is noticed | **Passed** 28 December, at `78318a5`: 80, none failed, in KStars's own build. At `d7ce84f`, built apart: 81, none failed, and 28 of 28 noticed |
| A2d | `test_indihomeswitch` | a driver that can only set home gets its Set, and its answer | **Passed** 28 December, at `78318a5`: 10, none failed; it fails with the old lookup |
| A2e | **The branch alone, start to finish, by its own window**: `KSTARS_APP=~/kstars-dev/app-home ./ty ekosmount home --sim --window`, then the same with `--measure`. The first presses Stop during the measuring; starts again, and has KStars's real polar alignment assistant started beside it; presses Start while that is going; then runs to the end | Stop, and the assistant starting: the run ends, home and park position as they were. It does not start while the assistant is going. Then home set, checked and left within **0.05°** on both axes, mount parked. Measure only: home and the park position as they were | **Partly**, 28 December, at `78318a5`: measure only passed; a whole run, put out 0.5° more on purpose, found -2.31° and +2.90° as it should, set home, and left 0.00° and 0.00°; its Stop, and refusing while the assistant is going, passed. With the assistant started beside it, two faults were found, mended in `d7ce84f`. **The first command passed whole on that build**, 28 December: Stop, giving way to the assistant and refusing while it is going, home and park position as they were after each; then home found 2.81° and 2.40° out, set, checked, left 0.00° and 0.00°, parked. **And whole again at `e0cbff5`**, the same figures, and its measure only: home and the park position as they were |
| A2f | `ours`: `./ty ekosmount home --sim`, `--sim --measure`, `--sim --put-out 0.5 -0.5` | the same limits; put out on purpose, it finds within 0.05° what the counts say | **At `2267648`**, the version the four runs are done on, 29 December, 02:41, `--sim --cloud 60`: three places hidden, all gone back to; home 2.81° and 2.40° out, set, checked, left 0.00° and 0.00°, parked. The cloud passed before a round ended with nothing gained, so the long wait itself was not tried here (its tests do); run again the same night, after the tests' KStars was given a process space of its own (`64111bc3`), with `--put-out 0.5 0.5`: as given; put out by 0.5° and -0.5° it found -2.31° and +1.90°, just as it should, and left 0.00° and 0.00°; measure only found -2.81° and +2.40° and left home and the park position as they were. Before that: **Passed** 28 December, `ours` at `cb5d5e8`: measure only left home and the park position as they were; put out by 0.5° and -0.5°, it found -2.31° and +1.90°, just as it should, and left 0.00° and 0.00°. The first command was done with a cloud (`--cloud 60`): three places hidden, all three gone back to and measured, home left 0.00° and 0.00° |
| A2g | Refusals, in A2c's tests: the Sun up, no home to set, a mount in use, parked by something else, gone | it says why; nothing moves or home is as it was | **Passed** with A2c; the giving way is `givesWay`. With the real assistant: A2e |

True Home itself says "Done" within **0.15°**: that is its limit on a real mount, whose gears have slack. The pretend one has none, so it is asked for
0.05°. `ekoshome.py` holds both figures.

### B. The owner's hands or ears, no telescope outside

| | Test | It passes when |
|---|---|---|
| B1 | **Heard 28 December, midday**: the owner heard the mended voice in KStars (`ee13780`), then eight accents and speakers from the same speech service ("very little difference"), and leaves it as it is. The rest of this row was not gone through by ear. **Hear it and try it**: `KSTARS_APP=~/kstars-dev/app-voice ./ty boltsim --window`. By ear, as a line in the log is no proof of a sound: tick Speak; choose another voice; untick it part way through a number; Speak ticked in Focus and in Align at once, and a voice chosen in one while the other speaks; both boxes reached and ticked from the keyboard. Then `./ty boltsim --lose-voice on`, and `off` (this KStars uses a speech service of its own: stopping the computer's does nothing to it) | the words and the voice are right to the owner; a new voice gives a sample; unticked, it stops at once; never two voices together; without the service the log says so once, and it is heard again within 35 s. The rest is tested without ears: the boxes and voice after a restart (`boltsim --voice`), one voice for every optical train and nothing said late after a stop (`testvoice`, `testfocus`) |
| B2 | **What the bolts are**, for comparing, not a pass or fail: across each bolt's thread, and from the pivot to where it pushes, both pairs. Nothing is loosened or taken off for it. The list has M8 for up-down and no thread for left-right, as the sources differ | written beside what S3 learns: a turn should move the mount by the angle whose tangent is pitch over distance (an M8's pitch is 1.25 mm, an M6's 1.0). If they differ, that is the finding |
| B3 | **A new sweep of the skyline by day** from the ralphie side, the security camera between the washers. The 21 December one has a bad join at bearings 225 to 283°. The night frames since cannot settle it: no target went lower than 5° above the line there (looked at 27 December) | one skyline with no doubled window, sent on to KStars by itself |

### C. The kit plugged in and switched on, by day or under cloud

Best before dusk, or on any dull day, so that no clear sky is spent on them. At the next setup they come before anything else moves; if it is
already clear and dark, only C1 is done, and C2 and C3 wait for the next dull hour.

**One build is tested, and it is named.** The telescope runs a copy of the driver that later builds do not touch (`candidate.sh` in
`~/kstars-dev/eqmod` makes it, with `BUILD.txt` beside it), and `./ty indimount serve` prints its path, checksum and commit as it starts (`--stay` with the kit indoors, or the night-end guard stops it within ten minutes). Since 28 December
that is `6ee08b9`: `ec33793`, which passed C1 and C2, with one thing changed, how the alignment file's name is read when home is set (an empty name
stopped the driver). Nothing sent to the mount changed, so C1 and C2's steps 1 and 7 to 11 stand; C2's steps 2 to 6
are repeated on it, as they press Set. What was passed counts for as long as the code that talks to the mount stays the same, by `git diff`; C5 is for what is around it.

**The driver does not wait for the others** (28 December): True home needs the driver, never the other way round, and Drift, Learned bolts and C4 are requests of their
own. The telescope runs `6ee08b9` for them meanwhile.


| | Test | It passes when |
|---|---|---|
| C1 | **Passed 27 December** ("Passed already"). **The updated INDI 2.2.6 and EQMod 1.8 on the real kit**: `./ty indimount serve` with the mount switched on at home, `./ty mount status`, the guide camera's picture, the focuser's count and a small move, then the first GoTo, `./ty mount stop` during a slew, and a park | the way back is there first (`ls` its path); serve names the candidate's build, on INDI 2.2.6; nothing moves on connecting; the counts read home (8388608 and 9532608) with the tube at home; the stop stops both axes; the park ends within 50 steps of home; picture and focuser as before. If the mount is wrong in any of it: `./ty mount stop`, `[mount] eqmod_driver` to the way back named beside it in config.toml, the mount off and on at home, and the night goes on with that |
| C2 | **Passed 28 December, steps 1 to 11, at `ec33793`** ("Passed already"). **Steps 2 to 6 passed again on `6ee08b9`, 28 December, 04:55 to 04:58**, with an alignment file put away. **"This is home" on the mount**: steps 1 to 11 of the table at the end of `~/ryanclinton.uk/notes/2026-12-26/eqmod-set-home-pull-request.md`. INDI takes no change to a driver without it ([offering-to-indi.md](offering-to-indi.md)) | as that table says, step by step, each with its figures and the driver's log. The owner watches the mount; step 11 needs a hand on its lead |
| C3 | **Owed, twice**: at the next setup before anything relies on home, as S7's last run was broken off with home set half a degree out on purpose (switched on at home, `./ty mount status`, then the whole `findhome`), and again when S7 is done. It is for the mount's own good and holds no request back. **Everything as it should be for the night**: step 12 of that table | the counts read home with the tube at home, the park position is home, no syncs or alignment points |
| C4 | **Passed, by the counts and by the sound of the motor, 28 December, 18:13 to 19:09** ("Passed already"). **Stopped during a guide pulse**, by `./ty pulsetest --fault` on `6ee08b9`, then `./ty pulsetest` on `candidate-abort-b34d130`, put in `config.toml` (`eqmod_driver`) for that test alone | without the mend the RA count runs on after the stop; with it both counts stand still. The owner saw or heard it: recorded at the motor by their phone |
| C4b | **Passed on the real EQ3, 29 December, 10:30 to 10:36 UT**, ten checks of ten with each driver (motor boards 0107, kit indoors). INDI's own: RA ran on 477 counts in 10 s after the west pulse and 477 after the double one, none after the north one (`cache/hometest/20261229-103031`). Mended: 0 on both axes all three times (`20261229-103335`). Parked at home after each; `6ee08b9` put back. **The owner's phone recording at the RA motor says the same** (`20261229-103335/ra-motor-phone.m4a`, drawn in `ra-motor-sound.png` by `ra-motor-sound.py`; lined up with the log by the laptop's voice): the motor's tones 53.09 Hz apart, tracking being 53.11 counts a second. Tones above the gaps between them, tracking and then after the order to stop: INDI's own 13.5 and 13.3 dB (west), 13.5 and -0.2 (north), 12.5 and 11.9 (two west); mended 13.6 and -0.4, 13.6 and -0.9, 12.7 and -0.3; nothing running, -0.3. The owner's own words on what they heard are still to come. No stars. **Three guide pulses that outlive their end**, from home, about three minutes a run: tracking turned off during a west pulse and a north one, then two west pulses, the second before the first has ended, and a stop. `./ty pulsetest --track-off --fault` on INDI's own driver as it is now (`~/kstars-dev/eqmod/candidate-indi-master-4385e53`), then `./ty pulsetest --track-off` on `~/kstars-dev/eqmod/candidate-pulses-19300dfe`, each put in `config.toml` (`eqmod_driver`) for its run alone, then `6ee08b9` put back. Neither has "set home". The owner sees or hears it, as INDI asks for a person. Passed on the pretend mount with both, 29 December, ten checks each | without the mend the RA count runs on after tracking off in the west pulse and after the stop in the double one; with it both counts stand still all three times |
| C5 | **Owed, once: the driver as it is sent.** When the commit to be sent is settled (on INDI's newest master, with the version number that is next then), its build goes on the telescope and `./ty hometest` is run: C2's steps 2 to 6, about 3 minutes, no stars, the owner watching. INDI wants the very version tried, and theirs will have moved on | first, on the computer: all five drivers build with no warnings, `set_home.py` and INDI's own tests pass, and the files that talk to the mount are those of `6ee08b9` (`git diff` empty). Then 13 checks of 13, and the mount did not move at Set |
| C6 | **Failed 29 December, at `9ccbca3`.** Start 1 (01:42, sensor 11.8 °C, `cache/indicam/20261229-014152.json`) was gentle, 1 °C a minute, then stuck at -0.9 °C from 01:58 and never reached -5. Start 2 (02:22, 17.9 °C, `20261229-022213.json`) fell to 15.3 °C in 16 s, 2.4 °C below its first set point of 17.7 °C, with the cooler at 13 to 15% power; the bench stopped it. So sending the target first is not enough by itself. Start 3 is an investigation, not a pass: the first step half a degree, held 2 minutes (`--settle 120`). It fell 2.1 °C below in 27 s (`20261229-022622.json`). **A control**, our own `altair.py` straight after (`./ty keeper start`, 02:30, same power cut): 0.4 °C below at most. That was read as the driver and not the camera, **wrongly**: the same start at 03:54 fell 7 °C below ([validation](../validation.md#20-december-2026-the-183ms-cooler-at-a-cold-start-and-after-a-fault)). **`79a0a93`**, which copies our order (target the sensor's own, cooler on, then the target), 02:38 (`20261229-023847.json`): gentle at the start, but stopped at 8 min and 12.2 °C, 2.7 °C in a minute against the bench's 2.5: the reading jumps up about 1 °C every minute or so and INDI steps from the reading. Not a pass. The same driver with INDI's own ramp mended (`79a0a93`, core `7f2af4d`), 03:01: void, its server closed after 32 s of cooling by another KStars test on this computer, whose Ekos runs `pkill indiserver` as it starts a profile; gentle that far. The camera's USB power was cut and its cooler read as off. The three starts were then to be on `e2e79fd` (core `7f2af4d`), which also gives a true temperature from its first message (22.6 °C at 1.0 s; `79a0a93` said 0 for a second), begun 03:08. **Start 1 on it** (`20261229-030859.json`, from 24.2 °C): gentle and even all the way, its targets 1.0 °C apart, never more than 2.0 °C in a minute, past -0.9 without stopping, -5 °C after 32 min at 38% power, and held there (-5.1 to -5.4) over three 60 s frames. Its warm-up is not shown: our own watch took the far warm-up target for a runaway and shut the cooler off (mended, `62004e2b`), and Ekos's visit failed as Flatpak could not start on this laptop. **The camera runs its cooler for its own 10 °C by itself from the moment it is opened after a power cut** (21% power within two seconds on `e2e79fd`, `cooler-at-connect-20261229.txt`); our service's watch had been switching it off, which plain Ekos has not. **`263c71f`** (core `7f2af4d`) switches it off as it connects: power 0 for 15 s with nobody else touching it, and asked to cool one second after its first reading, 0.4 °C below its target at most in a minute (`cooler-at-connect-20261229-263c71f.txt`, `cooler-asked-at-once-20261229-263c71f.txt`). **The three starts that count are now on it.** **Start 1, 04:14** (`20261229-041448.json`, from 21.6 °C): lowest 19.9 °C in the first minute, -5 °C after 28 min and never more than 2.0 °C in a minute, held at -5.3 to -5.4 over three 60 s frames, then warmed to 21.0 °C in 29 min at 1.8 °C a minute at most, the cooler off at the end. The bench marks it not passed only for Ekos's visit (Flatpak still cannot start here) and two headers INDI never writes. **Start 2, 05:17** (`20261229-051728.json`, from 22.0 °C): lowest 20.2 °C in the first minute, -5 °C in about 30 min and never more than 2.1 °C in a minute, held at -5.2 to -5.4 over three frames, warmed to 21.1 °C in 29 min at 1.8 °C a minute at most; the same three marks against it. **Start 3, 06:20** (`20261229-062039.json`, from 22.4 °C): lowest 20.0 °C in the first minute, -5 °C in about 29 min, never more than 2.4 °C in a minute (the bench stops at 2.5), held at -5.3 to -5.4 over three frames, warmed to 21.6 °C in 29 min at 1.8 °C a minute at most; the same three marks. **So three of three were gentle, reached -5 °C and warmed slowly.** Ekos's visit is still owed, and is C7's half-way step. No KStars outside a process space of its own runs while the camera is cold. **The test as it stands: INDI's Altair driver, three cold starts on the 183M**, build `candidate-9ccbca3`, indoors with the cap on and the camera free, each after its USB power is cut: `./ty indicam bench --hold 3`, about 1.1 h a start. Step by step in [the owner's jobs](../agents/owner-jobs.md#by-day-with-the-kit-indoors-or-out). No hands and no mount; it waits for S7 and any science that needs the camera | the bench check passes, and no start goes more than 2 °C below its set point (ours: 1.2 and 0.8). KStars's own driver is not started cold to compare: it risks the camera, and the fix does not depend on it |
| C7 | **Its unplugging passed with the hub's power cut in place of the lead**, warm, 29 December, 08:08, driver `2a5cde2` (`cache/indicam/replug-20261229-080848.json`): gone from INDI, found again by itself 10 s later under the same name and not connected, connected by the command, its cooler at 0% for 13 readings, a frame. The lead itself, by hand, is still owed. **The two cold hours begun 08:10.** The driver cold for two hours, on `candidate-2a5cde2-core-7f2af4d` (2.13): C6's build with the way it cools unchanged, its cooler always off as it opens the camera, and which lets go of a camera that is unplugged (C6's could not have noticed after its first minute; found by reading, 29 December). The keeper's cold hand-over at 0 °C was tried on it first, 07:46: to INDI it rose to 3.5 °C for a few seconds, came back and held at -0.4 °C, and gave a frame; back to the keeper it warmed to 8.9 °C, our own fault: the camera goes for its own 10 °C each time it is opened, and the 30 s rest added that morning for a warm one was given to a cold one too. Mended, and at 07:57 again: back at -0.5 °C and ready in 13 s ([validation](../validation.md#20-december-2026-the-183ms-cooler-at-a-cold-start-and-after-a-fault)), `./ty indicam bench` (about 3 hours), Ekos opened and closed half way; then `./ty indicam replug`, warm, which needs the owner's hand on the camera's USB lead | the bench check says PASSED; after the lead INDI takes the camera away and finds it again by itself, not connected; connected again by the command, its cooler is off and it gives a frame. It shows the driver holding the camera cold. Its frames are asked for by our own command, not by Ekos |
| C8 | **Owed, after C7: Ekos takes the pictures**, two hours of 60 s frames by Ekos Capture with the sensor held cold by the same build, the cap on, nothing of ours asking for a frame. `./ty indicam bench --ekos` (about 3 hours): C7's own cooling, guard and warm-up, every frame of the hold Ekos's, ended if the sensor falls 2.5 °C in a minute. Its frames were tried on the simulators (`ekoscapture night --part steady`): **passed** 29 December, twelve of twelve, and what the guard raises ends it. No hands | every frame asked for arrives, with its headers right; the sensor stays within 0.5 °C of its set point; the camera is still connected and cold when Ekos stops, then warms slowly. With C6 and C7 this is the first step of [the move to Ekos](../roadmap.md#handing-work-to-established-software). `keeper.py` stays until a whole night has run this way |
| C9 | **Owed, after C8: a list run by Ekos's Scheduler indoors**, cap on, targets without focus, centring or guiding, with the 183M cold by the same build and the wheel. Two filters to their counts; the camera disconnected in INDI and left so, then the same with its USB power cut and put back; `./ty ekosscheduler stop FOLDER` part way, then `clear`. The command: `./ty ekoscold bench` (`--dry-run` says what it does), both KStars on one cooling, the INDI service up with the camera and no keeper. Its KStars profile has no mount. **Passed on the simulators, 29 December** (`./ty ekoscold sim`), the power cut there being the camera's device gone from INDI and back unconnected: KStars 3.8.6 connected it by itself in 8 s after that and went on, but not after a disconnection, where our watch had to give the list again; our changed KStars did both by itself (3 s and 8 s). No hands: the USB power is cut as in C6. A driver that does not say within 40 s that the camera is gone fails it, and is disconnected by us | the counts are met; `night.json` and the files agree; after that the frames go on and the sensor was neither warmed nor cooled faster than our guard allows; after `stop` no frame comes until `clear` and a new start. **Then the two losses again on our changed KStars** (`~/kstars-dev/app-reconnect`), our watch left out: the camera comes back by KStars alone, and is as cold as a real loss of power allows, warmed or cooled no faster than our guard allows. Without that the change is not offered |

## Needs stars

In the order of the table (the numbers are only names). A short gap takes them from the top; what is left waits for the next. Setup is as
every night, up to focus. S4 and S3 in the bolts' (`KSTARS_APP=~/kstars-dev/app-bolts-next`), the rest in
`ours` (`~/kstars-dev/app`), each once its part of A1 and A2 has passed.

| | Test | Hands | It passes when |
|---|---|---|---|
| S0 | **Passed 28 December** ("Passed already"). **The night's first focus** (`./ty focus --auto`), which is also the first with the new focuser driver and the new ASTAP solving for real. If the camera is still cooling, start it anyway | none | Focus as usual: where it lands is what S1 is held against. A part-cooled camera is handed over at the temperature it has reached and taken back without warming (mended 26 December, not yet met for real) |
| S11 | **Owed: the first focus since KStars's opening, asking and closing went into one place** (29 December, `ekos.py`). On the simulators its opening, one owner, a failed focus (put back where it began) and a stop in mid focus were shown; **a focus followed to a verified end by `ekos.focus` was not**, the pretend stars being too sharp to measure near focus: only the unit tests cover it. The night's own `./ty focus --auto`, in Flatpak's KStars, and while it runs `./ty ekos stop` typed once from another terminal, then the focus again | none | the first is stopped within a minute and says the focuser's place is unknown, the camera is back with the keeper, cold; the second ends verified, KStars closed |
| S1 | **Spoken focus by the motor** (`./ty ekosmount focus --sweep`) | none | **Dropped, 28 December, not passed**: the owner could not see what it was for, and they are right. The voice is for a person at the knob, and the number is KStars's own. The part of ours a sweep would try, the ring measure far out, was gone through by hand that night |
| S2 | **Spoken focus, guide scope** (`./ty ekosmount focus --guide`) | the guide scope's focus | **Dropped, 28 December, not run**: the owner leaves the guide scope's focus alone. The request to KStars says it was not tried there |
| S5 | **Spoken polar**, by the numbers said aloud | the bolts | **Passed 28 December** ("Passed already") |
| S6 | **The outside check**, the bolts not touched since: `./ty polaralign --step 25`, then `--step 20`, at once. After S5, and again after S3 | none | Two results, kept apart, each axis and both readings written down. How far our two differ is the check's own scatter: more than 2' on an axis and it is inconclusive, taken again, and no fault of what is being checked. **Agreement:** both within 2' of Ekos on each axis. Both give azimuth as the turn of the base, so the axes compare as they are; the totals don't, as ours counts azimuth by what it moves the pole (times the cosine of the latitude) and Ekos doesn't. This is KStars's measurement, not the voice's. It also settles the disagreement of the 26th, as Ekos's own pictures are now 30° apart, not 20° (ours are 25° and 20°): if they still differ by more, the short turn was not the cause. **Alignment:** the pole within 3' in all by our own reading, which has not been shown yet |
| S4 | (Its command tried whole on the pretend sky, 29 December, `--sim --still 1 --hands-off` on `app-bolts-next`: all as given; the figures moved 0.1' and 0.2' at most in the minute, and 0.0' with the mount not tracking and 15.2' behind.) **Drift, before anything is learned by its figures**: `KSTARS_APP=~/kstars-dev/app-bolts-next ./ty ekosmount bolts --still 10 --hands-off` (alone and silent: the owner put the learned bolts off to another night, 28 December; with `--learn --fresh` in place of `--hands-off` it goes on into S3). Three new pictures, away from the pole, then ten minutes with the bolts left alone, then a minute with the mount not tracking (the command stops it and starts it again), as a mount does whose gears have slack | none: hands off from the third picture | The command judges it: neither figure moves by more than 1' in either part and no single picture by more than 2' in the ten minutes, the pictures themselves say the mount fell 12 to 18' behind in the minute, the figures cover the whole ten minutes, and none is missing for longer than a minute; pictures that gave no figure are counted (without the fix the left-right one crept 0.18' a minute, and once ran 46' in the first two minutes). If it fails it stops there by itself and says why: nothing is learned, and what was known of the mount is put back |
| S4b | (Its command tried whole on the pretend sky, 29 December, `--sim --still 1 --hands-off` on `app-drift`, and again after `64111bc3`: all as given, 0.1' and 0.2' at most, and 0.0' while not tracking.) **Drift alone**, the version to be sent, as KStars wants it tried by its author: `KSTARS_APP=~/kstars-dev/app-drift ./ty ekosmount bolts --still 5`. Any time the mount is aligned or is about to be; apart from S4 and S3, as it is another KStars. Five minutes hands off, the minute not tracking, then the owner turns one left-right bolt half a turn by its dial, and back | one bolt | As S4 by the command. Then by eye: the left-right figure goes with the bolt and comes back but for its slack, and the up-down one stays within 2' |
| S3 | **For another night (the owner, 28 December).** **Learned bolts**, going straight on in the same run as S4. Learn my mount, then half turns, left-right first (never learned yet) with **Dials** ticked and the printed dials; then up-down with **Dials** unticked, as those bolts have none. The number the dial really stopped at is what is entered. Then its turns by amount until it says both are good, and the bolts tightened | the bolts | The command judges it by Ekos's figures: both pairs learned in this run, each way; on each pair a turn by amount moved the mount by what the guide said, within a quarter, slack allowed for; at the end, after tightening, within 3' in all. Then S6 at once |
| S3b | **What it learned, used again**: the next night the mount is set up, its ordinary polar alignment, `./ty ekosmount bolts` in the same build | the bolts | It has the mount and what it learned without being told, asks for no learning, and ends within 3' |
| S3c | **Learned a second time**, on another night, `--learn --fresh`, from wherever the mount then is | the bolts | Both pairs again within a quarter of the first time. More than that is looked into before the software is blamed |
| S7 | **Begun 28 December, none counted yet** ("Passed already" says where it stands). **True home**, four runs, each followed by `findhome`: "S7, run by run" below | none | as written there |
| S8 | **Closed 28 December: all passed but the guiding figures** ("Passed already"), which are not repeated (the owner): the same knocks came as often with the older driver, and this change has no guiding code. **A real session** on the new software, about 30 minutes of the night's own work: GoTo, one sync, tracking, 15 minutes guided by PHD2 from apt (2.6.14, tried on its simulator only), park, connect again. Step 13 of C2's table | none | The figures in that step: each has its own limit |
| S9 | **A refocus waits for the stars**, on a night of broken cloud: Ekos's own Capture taking the pictures (our `shoot.py` does not go through it), a refocus every 15 minutes, the option on. Needs A4 to A6 first. It takes the camera from the night's work, so it is for cloud too broken to image through | none | A refocus that falls due in cloud waits and is done when the stars are back, with the sequence never aborted for it; in clear sky none waits. The star counts and what the security camera saw are kept beside it |
| S10 | **The night's imaging steps by Ekos's Scheduler**, once 1 to 3 of [the roadmap's order](../roadmap.md#handing-work-to-established-software) are switched, C9 has passed, and PHD2 is named as the guider in this rig's own KStars profile with Auto star on (it says internal now, and has no word on Auto star). It takes the camera and the mount from the night's work, so not on a night science needs | none | every target reached its good frames or its end; none started early or was parked for; cloud and a change of plan lost no frame; the mount kept every limit. Then our own part of each goes |

**S7, run by run.** Before it: C2 passed on the named driver, polar aligned, the counts at home. Each run is one command, then the whole
`findhome` at another declination than True Home's 40°:
`./ty mount findhome --dec 50`, where all eight places clear the skyline (looked at 27 December; at 30° two are hidden). `--dry-run` first.
**From 29 December at sixteen places**: `--hours -4 -3.5 -3 -2.5 -2 -1.5 -1 -0.75 0.75 1 1.5 2 2.5 3 3.5 4`. With eight at Dec 50° and the places' usual 0.03° of scatter, RA's margin
comes out at 0.04° however often it is run (it has, every whole one so far), over the 0.03° allowed; with sixteen it is about 0.025°. The limits stay as they were. The scatter is partly
the same from run to run (readings repeat to about 0.02°), so the margin is the fit's own figure, not a proof of what is common to every place.

| Run | Command | It passes when |
|---|---|---|
| 1, as found | `KSTARS_APP=~/kstars-dev/app-next ./ty ekosmount home --when-clear`: waits for stars, then starts by itself. The owner has already started it from its window twice, so none of the four needs them | "Done", parked, and `findhome` as below |
| 2 | `KSTARS_APP=~/kstars-dev/app-next ./ty ekosmount home --put-out 0.5 0.5` | also: before setting, it found the put-out within 0.1° on each axis |
| 3 | `KSTARS_APP=~/kstars-dev/app-next ./ty ekosmount home --put-out -0.5 -0.5` | the same |
| 4, measure only | `KSTARS_APP=~/kstars-dev/app-next ./ty ekosmount home --measure`, straight after run 3 and its `findhome` | home and the park position as they were; it finds home within 0.05° of what `findhome` left, given both margins |

- **Which KStars.** All four runs are by command, on `app-next`: `ours` at **`2267648`**, built 28 December, 23:37, with the True home of the branch to be
  sent (`c46f5b6`). `app-home-next` is an older build of that branch, from before it waited for cloud, and is not used for these runs; nor is the `ours` of
  27 December (`e8de776`). How it came to this is in the notes that follow. `app`, which the telescope runs, is left alone.
- **28 December, 22:00, the first try under the sky, on `e0cbff5`: ended by a fault of its own**, home as it was. Three places measured (hour angle
  -4, -3 and -2 h: out by -2.11/-2.23/-2.25° and 7.83/7.81/7.82°, where `findhome` had said -2.58 and 7.98), then cloud hid the other five. On the way back
  to them it said "The mount did not answer in time". The mount had: `tick()` counts what the last place took, slew and solve, until the next
  one starts, so a tick between the two was over the 30 s allowed for an answer. Mended in **`a1b8f1a`** (`placeDone` starts the count again; the test
  `slowSolves` fails with those words without it). All four runs are done on it, and `ours` needs it before runs 2 to 4.
- **No more button for the owner** (28 December: pressed twice, on two builds, and it works). Run 1 goes on by command like the others, on `app-next` (`07a1f4a`,
  its True home files the same as `a1b8f1a`'s): `KSTARS_APP=~/kstars-dev/app-next ./ty ekosmount home --when-clear`, which opens KStars, waits
  for the security camera to see stars, and starts.
- **True home waits for the cloud** (28 December, the owner's: "resume missed measurements rather than starting again"). Until then a round that gained nothing ended the run and threw its places away: 23:03
  got three of eight, and the next gap began from none. Now, with too few places, it keeps them, looks at one missed place every two minutes, and measures the
  rest when that one solves (two hours at most, and the same for its check; Stop ends it). Mended the same night: `7088460` and `554e21c` took a place
  the mount had not reached for a clouded one, and would have sent a stuck mount there every two minutes for two hours. Now it does not wait then, and the two hours count the looks too:
  **`c46f5b6`** on the branch to be sent (103 tests in `testtruehomerun`, 38 safeguards each caught by one), and the same True home files on `ours`
  (`2267648`). No run before these counts as one of the four, **which are done on them**. Places are kept within a run, never from one run to the next: between them the mount could have been moved or switched off.
- **Putting home out** (`--put-out`): from home, by the motor counts. RA goes a degree too far east and comes back, so it ends turning west with its
  slack taken up. Then home is set there. The counts say how far the motor turned, never where the tube points, so what
  True Home should find is the put-out **plus what the last `findhome` left**. The record has both, with their signs. A run that
  ends before home is right again is followed by one without `--put-out`.
- **`findhome` counts only** as a whole one (not `--check`, which borrows the earlier fit), its fit accepted, every place solved
  after home was set. Places kept from one broken off before are dropped as home is set.
- **Two figures, never one**: what `findhome` measured, and its margin. It passes at 0.05° or less measured on each axis with a margin
  of 0.03° or less, and is reported as "0.04° ± 0.03°". "Within 0.05°" is claimed only where the two together are under it. A larger margin makes it
  inconclusive, and `findhome` is run again. Its pictures are its own, but it fits the same five errors as True Home, so a
  fault in that idea would show in neither.
- **The tripod must not move between the runs.** How well it is polar aligned does not matter, as both fit the polar axis's error along with home:
  each `findhome` gives it, and the four have to agree within their margins. If they do not, S7 is inconclusive.
- **Kept without anyone writing it down**, in `cache/ekosmount/home-runs/`: start and end (UTC), the commit of KStars and the driver's checksum, by window or command, the
  counts and park position before and after, the put-out, all it said, passed or not. `findhome` keeps its places and fit in `cache/findhome/`.

| Broken off (cloud, a lead, Stop) | Then |
|---|---|
| before "Setting home" | home is as it was: the run again from the start |
| between "Setting home" and "Home is set" | unknown: `./ty mount status`, the counts read with the tube seen by the camera, then `findhome` before anything relies on home |
| after "Home is set", before "Done" | home is new but unchecked: `findhome` says what it is, and the run is done again for the count |
| during `findhome` | True Home's part stands; `findhome` is finished in the next gap if home has not been set since and the kit not moved |

A run broken off never counts as a pass. After the last `findhome` the mount goes home (`./ty mount home`), and `./ty mount status` has to say so.

S4 before S3: the bolts are learned by the figures Drift steadies. S5 before both: a mount the guide has already aligned would leave the voice nothing to show. Spoken alone has no Drift in it, so its figures may
creep as KStars's own do (0.18' a minute on the 26th): done in ten minutes that is under 2', and S6 says what it came to. S6 straight after,
before the mount goes anywhere else. S7 after them: home is measured on an aligned mount.

**Cloud part way:** S7 stands alone. S4 and S3 with their S6 are one sitting: broken off, the guide's three pictures are taken again. What was
learned about the bolts is kept.

**Kept of every run on the bolts** (`cache/ekosmount/bolt-runs/`), without anyone writing it down: the build's commit, the mount and latitude,
every figure Ekos gave and every turn the guide asked for with its time, what each turn did, the rates and slack, why anything was not
learned, and the guide's file before and after. KStars's own log is kept beside it.

**Watched for beside them, nothing to set up:**
- the time from the start of the guide to the first spoken number (it was 2 min 22 s; 45 s of that has been taken out since);
- one of the first three pictures lost to cloud: it should be waited for and the others kept (passed on the pretend sky only);
- the security camera lined up with the stars again once it is back on its stand: `./ty skycam calibrate --sky`.

**Depends on S4 and S6:** the guide taking three fresh pictures before it says "Both are good". Creep was why it was wanted. If Drift holds
the figures within 1' it is not needed; if not, it is built.

## The rest of the rig

Owed on the telescope but not part of these pieces, in [the owner's jobs](../agents/owner-jobs.md): with stars, "The next clear night" and
"The filter science"; without, "By day, with the kit" and "Code, no hands needed".

## Afterwards

A result goes into its request with who did it, the build and the log. What was got on the fallback driver is a night's work, not a test of the
new one.

**The driver is ready to offer** when C5 has passed, its commit and figures are in the request, INDI's maintainers have been asked when they would like it, and the owner has said
to send it, with its manual page. Its guiding figures stand as they are: over our own limit, the knocks as frequent with the older driver, not repeated.

**True home is ready to offer** when A2 and A3 have passed on the commit to be sent, S7's four runs on that commit or one whose True Home files are the
same (`git diff` empty), the driver's change is accepted by INDI or its maintainers have agreed to it, its figures are in the request, and the owner has
said to send it.

**The Altair driver's cooler is ready to offer** when C6 has passed on the commit to be sent, its figures are in the request, and the owner has said to send it.

A piece that passed is ready to offer in the order recommended on 27 December: Spoken, Drift, True home, Learned bolts to KStars, and the driver to INDI on its own track, as soon as it is ready, since True home waits for it. Each goes on the owner's word. The next need not wait until the last is accepted, only until its first answers are in and dealt with. One
that failed goes back to the pretend sky with its log.

## Passed already
**28 December 2026, 18:13 to 18:17, C4 on the real mount** (EQ3, motor controller 0107), under cloud, from home, `./ty pulsetest`. Tracking, a guide pulse of
1.5 s, the driver's own stop sent during it, then ten readings a second or so apart:

| Driver | West pulse | North pulse |
|---|---|---|
| `6ee08b9`, without the mend (`cache/hometest/20261228-181309`) | **RA ran on**, 477 counts over the ten readings (about the tracking rate), while the driver said it was not tracking | stood still |
| `b34d130`, with it (`cache/hometest/20261228-181625`) | 0 counts on both axes | 0 counts on both axes |

Only a pulse in RA shows the fault; a north one stops either way. `6ee08b9` is "this is home", whose code for pulses and abort is INDI's own, unaltered. The commit to be sent is `93c9411`: `b34d130` with the
search for serial ports turned off in its test. By a pretend mount with PPEC, on all five drivers: east pulses show the fault too, and with the mend no motor is started after the stop. Both again at 18:37 and 18:38 (`20261228-183710`, `20261228-183844`), and from 18:44
to 18:47 on the owner's go, at the mount (`20261228-184452`, `20261228-184622`): the same each time, 477 or 478 counts and 0. A last time from
19:05 to 19:09 (`20261228-190526`, `20261228-190758`), what is happening said aloud and the owner's phone recording at the RA motor: 477 and 0. **The recording says the
same** (`20261228-190526/ra-motor-phone.m4a`, drawn in `ra-motor-sound.png` by `ra-motor-sound.py`): the motor's tones are 53.09 Hz apart, and tracking on this mount is 53.11
counts a second. Above the gaps between the tones, in dB: old driver 11.3 tracking, 11.6 after a west stop, -0.1 after a north one; mended 12.3 tracking, 0.0 after a
west stop, 0.3 after a north one; nothing running, 0.3. After the old driver's west stop it went quiet for 0.9 s, then ran for another 20 s, until it was stopped again.
The owner, who held the phone: "the motor noise is clear and rhythmic". The recording as a video: https://youtu.be/GeO_vk3t9R8. Parked at home after each,
8388608 and 9532608. The same on EQMod's own pretend mount first.

**29 December 2026, run 1 on `2267648`, 00:57 to 01:04: "Done", parked, all eight places and all four of its check** (`home-runs/20261229-005727.json`). Home as found: -0.01° RA, -0.07° Dec, ± 0.09°;
after setting, 0.01° and 0.02° by its own check. `findhome` after it, 01:07, eight places of eight: -0.00° ± 0.04° RA, +0.01° ± 0.03° Dec: inside 0.05°, RA's margin over what is allowed, so **inconclusive yet**.
Measured again at sixteen places from 01:08: cloud from 01:09, seven kept (-4, -3, -2.5, -2, -1, +3, +4 h), the rest at the next stars. Run 2 waits for it, as it moves home.
**28 December 2026, 23:46, run 1 on `2267648`: home found and set, not counted.** Five of eight places in patchy cloud: -2.62° RA, 7.98° Dec, ± 0.12° (`findhome` at 21:38: -2.58°, 7.98°);
set about 23:54. Its own check solved nothing by 00:42 and was ended by hand to free the mount, so run 1 is done again at the next stars, from the home it set.
**28 December 2026, S7 so far, none counted.** Run 1 (04:44): home set, its own check lost to cloud; `findhome` after it, all eight places, left -0.01° ± 0.04° RA and
-0.02° ± 0.03° Dec, so RA's margin is just over what is allowed. Run 2 twice void: at 05:22 True Home was started from its window while `--put-out` was moving the mount (it refused, home untouched);
at 05:32 the put-out worked, cloud hid the first four places, and rain ended the night at 05:36 with home still put out by 0.5° on both axes and the leads out before the mount was home.
**Next time:** home as every night (switched on at home, `findhome`), then runs 1 to 4 from the start, then Drift (S4).

**28 December 2026, 05:04 to 05:21, S8 on the real mount**, driver `6ee08b9`:
| What | Result |
|---|---|
| GoTo M51 | 4.1' in hour angle and 3.1' in Dec out before centring, 0.0' after (`20261228-050357-e-goto-346058`) |
| Sync, made at a plate solve 24.3' from what the driver reported, read back, then cleared | 0.00' from the solved place; cleared, 0.00' from what it reported before; still tracking (`cache/hometest/20261228-052039-session-sync.json`) |
| Park | home by the counts, 8388608 and 9532608 |
| Disconnected and connected again in software | still parked, the same counts to the step (`cache/hometest/20261228-052125-session-reconnect.json`) |
| **15 minutes guided by PHD2: not passed** | RA 2.9", Dec 2.2" RMS, against a usual 1.3 to 2.2" and 0.5 to 1.7"; the star lost four times in the last minute, its light down by half (`20261228-050359-e-guide-a909b1`). Minutes 9 to 12 alone were 1.0 to 1.5" and 0.8 to 1.1". The rest had knocks of 10 to 20" on both axes at once, gone within seconds; before the two largest the driver had been sent only a short RA pulse and nothing in Dec. The same knocks, more of them, are in PHD2's logs of 26 December, before this driver. What makes them is not known. Not repeated: closed by the owner, as the driver is not the likely cause |


**28 December 2026, 01:46 to 02:28, Spoken at the telescope**, `539f841` (its voice was mended after, see below), gusty. The owner says Spoken's tests under the sky are complete:

| What | Result |
|---|---|
| Focus by ear, main telescope, the owner's hand on the knob, 02:05 to 02:13 (`20261228-020425-by-ear4-4681ba`) | 28 at the start, 53 the wrong way, then 12, 6.9 and about 3; the lowest 2.4, the last 2.7. Our own check straight after read HFR 3.76, where 1.93 is usual: still soft by that, the wind and the focus not told apart. The owner: "on a wind free night you can dial it in quite nicely using this" |
| Polar by ear, 02:19 to 02:23 (`20261228-021751-s5c-polar-6b5f5c`) | from 6.1' out (3.4' east, 5.0' high) to under 1' in the last 14 pictures, 0.5' at the end by its own numbers. The owner repeated the numbers and turned by them. Before going out they were told the first figures and which bolts to begin with; both axes began under 10', and no bolt was turned off first, so it shows the voice in use and not a blind trial of it |
| S6 straight after, bolts not touched | `--step 25`: 0.3' west, 0.3' high. `--step 20`: 1.5' east, 0.2' high. Our two differ by 1.8' in azimuth, inside the 2' allowed; each is within 2' of Ekos on each axis, and the pole within 3' |
| **What it found** | the default voice was not English. To list the voices Qt goes through every language and puts back only the voice's name, so the speech service read the numbers in the last language of the list, another at each start. Mended in `ee13780`: the old voice read them as Hawaiian, Hebrew, Hindi and more on a silent copy of the service, the mended one as English every time. `./ty boltsim --focus` checks it now |

The films, public since 28 December: [focus by ear](https://youtu.be/vDUNKJdxB9c), [polar by ear](https://youtu.be/p2TGYgYq55w) (titles and descriptions: `docs/youtube-videos.md`).

Not known: whether the screen was looked at during the focus, and whether the bolts were tightened before the last numbers.

**27 December 2026, 23:08 to 23:16, C1 on the real mount**, driver `ec33793` (1.8) on INDI 2.2.6, showers about, no stars used:

| What | Result |
|---|---|
| Connecting | nothing moved. The counts read 7590406 and 10237064, not home: serve would not go on, and was started with `--at-home` on the owner's word that the kit was set up. Home by the counts alone after a switch-on is C2's step 10 |
| Dec 3 degrees out and back at home; RA 3 degrees out and back away from it | both back where they began, by the counts |
| GoTo to M97, whole | arrived, by the counts (no plate solve) |
| `./ty mount stop` during a slew, twice | both axes stopped, and the counts did not change by one step afterwards (9 s and 15 s watched). Timed the second time: still within 2.4 s of the command being given, its own start-up included |
| Park | 8388608 and 9532608: 0 steps from home |
| Guide camera; focuser | 6 of 6 frames came; 10900 to 10950 and back |

Whether the tube did what the counts say was not asked of the owner.

**The same night, 23:27 to 23:31, C2's steps 2 to 6 on the real mount** (EQ3, motor controller 0107, driver `ec33793`), the owner at the mount. The driver's log
with every command, the figures, the script and a film are in `cache/c2-set-home/`:

| Step | Result |
|---|---|
| 2 | home read 8388608 and 9532608, the tube at home |
| 3 | each axis turned about 4 degrees and aborted: three readings after it the same, to the step |
| 4 | Set at 8440866 and 9583562: OK, the counts read home to the step, two `E` commands and no `J`. **The owner, asked whether the tube stayed completely still: "yes"** |
| 5 | refused (ALERT, no `E`) while parked, tracking, during a slew of each axis and just as each began; tracking went on, and the parked mount stayed parked |
| 6 | driven back by the counts to where it began, to the step; Set there: counts and park position home. Set again: OK, no `E`, a park position of someone's own left alone |

Step 5's "just as one starts" failed twice on the pretend mount first: the script had read the state the driver gives as a move begins as its answer to Set. The driver's log had
the refusal both times; the script was put right, not the driver. Rain ended it there.

**27 December 2026, evening, `ours` at `e8de776`** (GCC 15.3.0, Qt 6.11.3), the computer alone:

| What | Result |
|---|---|
| KStars's own tests with ours, 10 programs | 285 passed, none failed or skipped |
| Learned bolts alone (`bolt-guide-only` at `d76f069`), 11 programs | 393 passed, none failed or skipped |
| `./ty ekosmount bolts --learn --still 1 --sim` | both pairs learned as given (1.70° and 1.29° for 1.7° and 1.3° a turn); aligned in 15 turns, 0.5' from the pole by Ekos's figures; a turn by amount within a quarter on each pair; the voice's words are Ekos's figures |
| `./ty ekosmount bolts --sim` | the figures follow the bolts to 1.3'; a minute without tracking moved them by 0.1' |
| S4's second part, in the command as it will be run outside | the mount stopped for a minute, 15.3' of sky went by, and the figures moved by 0.0' |
| `./ty boltsim --kept` | the mount and both boxes remembered after a restart |
| `./ty boltsim --corrector` | the guide closes when a motorised corrector is switched on |

28 December 2026, on the kit, between showers and in gusts:

- **C2, "This is home", steps 1 to 11, at `ec33793`** (EQ3, controller 0107). Steps 2 to 6 again and on film, 01:15 to 01:18: all 13 checks passed
  (`./ty hometest`). Steps 1 and 7 to 11, 03:00 to 03:06, the owner's hands on the switch and the lead: all 13 passed (`./ty leadtest`). Switched off,
  it would not connect, and the driver gives no reason why; back on, the counts read home. The lead out: "tty read failed, check connection", and the same
  counts once back. Set pressed with the lead out: refused, "Home was not set: the mount did not answer as it should", nothing changed. Set away from
  home (81,191 and 51,778 steps): both counts home, no alignment points left, the old file renamed, park at the new home; still so after the driver was restarted. For the first
  1 min 30 s of the lead test the lead was out at the mount's end only, which leaves the adapter on USB: the words said which lead and not which end.
  The films, public since 28 December: [part 1](https://youtu.be/KvZlCx4VVfI), [part 2, the leads](https://youtu.be/ju8cFz9dDsk) (titles and descriptions: `docs/youtube-videos.md`).
- **S0:** Ekos ended at 10656 (HFR 2.69) at 01:46, in gusts, and our check read 2.40. After the focus by ear the counts had moved, and Ekos ended at 11975 (2.56); our check there at
  02:30, in a quieter minute, read 1.97 against the usual 1.93.
- **S7, run 1 as found, 02:37 to 02:44**, by command and in `ours` (`e8de776`), so not the owner's own run by its button: home 1.08° out in RA and 1.24° in declination,
  give or take 0.09°; set; 0.00° and 0.01° by its own check; parked. `findhome` after it, 03:09: +0.03° ± 0.04° and -0.01° ± 0.03°, eight places. **It cannot count for the version offered**, as
  that build has the older True home, and it is inconclusive by the rule too: the RA margin is over 0.03°, and four of the eight places were taken before cloud and the lead test, four after, with home set again twice between.
- **S7, run 2, 03:13 to 03:17: broken off by cloud**, three places solved of eight. Home was left set 0.5° out on each axis, as put. Next: `./ty mount home`, a run without
  `--put-out`, its `findhome` whole, then runs 1 to 4, each from home (`./ty mount home` before it, or it refuses).

Earlier:

27 December 2026, before the evening's changes: `ours` through the pretend sky after 143 of KStars's own tests (both pairs learned as
given, lined up to 0.6' and 0.9' in 15 turns; bolts then put at 9' and 12' read as 8.1' and 12'; home 2.81° and 2.40° out, 0.00° after). 

**C2's steps 2 to 6 on `6ee08b9`**, 28 December, 04:55 to 04:58, under cloud: `./ty hometest`, 13 checks of 13 (`cache/hometest/20261228-045532`). Set at 8439834 and
9583092: both counts read home, 8388608 and 9532608, two position commands and no motor started. Refused while parked, tracking, and as each axis turned or started. Driven
back to where it began, to the step, and set there; pressed again, nothing changed; parked at home. An alignment file written just before (92 bytes, no points in it) was
renamed `AlignData.xml.20261228-045639` at the first Set, and the driver said "The alignment file is kept as ..., and is no longer loaded."

**S7's run 1**, 28 December, from 04:44, `app-home` (`78318a5`) by its window, the owner pressing it: home 0.70° out in RA and 0.49° in Dec, give or take 0.09°, from 7 places of
8, and set. Its own check lost 3 of its 4 places to cloud, so **not a pass**: home was set and not checked. `findhome` after it (04:59 to 05:02, 8 places of 8) puts home out by -0.01° ± 0.04° in RA and -0.02° ± 0.03° in Dec: well inside
0.05°, with RA's margin a little over the 0.03° asked for. C2's Set was pressed between the two, back at the same counts to the step. The run is owed once more, after S8.

**The knocks in S8's guiding, looked into** (28 December, from PHD2's own logs). Five of 10" and more in 15 minutes, 20 an hour; on 26 December, with the older driver, 53 in
156 minutes, also 20 an hour, and its runs came to 1.9 to 4.2" in RA and 1.6 to 3.1" in Dec. PHD2's pulses end when they should on both nights (0.06 s over as a rule, 0.13 s at worst). In four of tonight's five no Dec pulse
had been sent just before, and in three Dec moved too. Our change to the driver has nothing in the guiding or the tracking. So the change is not a likely cause; wind or something loose
fits better, and neither is shown. What would tell is whether the motors' counts moved at a knock; that was not measured, as the owner closed it there (28 December).

The driver, that night, at commit `ec33793` (computer only, no mount): five drivers built with no warnings; `set_home.py`, 29 checks on each of the
five against the fake motor controller; its authors' two tests; Home > Find as before; the test fails with each of 16 safeguards taken out; every check
of `./ty indimount sim` (18); the picture for the manual. **On the mount so far: C1 and C2** (above); C3, S7 and S8 are owed. How to run them: [offering-to-indi.md](offering-to-indi.md).

**True home going back to places it missed** (the owner's idea during S7's run 1, 28 December 2026). In that run cloud hid one place of eight, and three of
the check's four, so home was set and not checked. `true-home-go-back`, one commit on `d7ce84f`: when a round ends with places missed, only those are visited
again, reached turning the same way as the rest, for as long as each round measures something more. Its tests pass (91, and 31 safeguards) without KStars.
It is in the branch for KStars since the rain ended S7: `e0cbff5`, the two commits with this folded in (before it: `d7ce84f`, built whole that morning, its KStars tests passed). As S7 has to be done
again from the start, it costs no clear sky. On the computer it is done (A2a, A2e, A2f), a run with places clouded over among them.

At `6ee08b9`, 28 December (computer only): five drivers with no warnings, and once more from an empty folder; `set_home.py`, now 32 checks, on each of the
five; its authors' two tests; 18 safeguards; the 18 checks of `./ty indimount sim`. `ec33793` fails the new three: with an empty name for the alignment file the driver stops.

True home, 27 and 28 December (computer only): A2b, A2c, A2d and A2g, above. The commit is `78318a5` since the 28th: `df2bf80` with four lines of its tests changed, nothing of True home itself. `d7ce84f`, the same night, mends two faults that A2e found in how it
shares Align with the polar alignment assistant: started beside a run, the assistant was stopped along with it and True home did not say so; and after the assistant
had been stopped part way, True home took Align for busy until Align's own Stop was pressed. KStars's full build had failed on three of them and the fourth would have stopped its test, as the quick build had lacked KStars's string settings; it has them now. The mount runs of 26 December were an earlier version.
