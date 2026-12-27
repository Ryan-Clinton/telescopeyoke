# Outstanding tests: what needs stars and what doesn't

Every test still owed on the five KStars and INDI pieces, and on the software updated on 27 December 2026. What each piece is and has
shown so far: [bolt-guide.md](bolt-guide.md). A result goes in that page's table the same day, with its figures, pass or not, and the
test comes off this list.

| Piece | Still owed, no stars | Still owed, stars |
|---|---|---|
| Spoken | A1, A3, B1 | S1, S2, S5, and S6 beside it |
| Driver "this is home" | C1, C2, C3 | S7, S8 |
| True home | A2, A3 | S7 |
| Drift | A1 | S4, S6 |
| Learned bolts | A1, A3, B2 | S3, S6 |
| The updated software | A4, C1 | S0, S8 |

**Spoken is offered on its own, so it is tested on its own**: every Spoken test here runs in the build that has nothing else of ours
(`KSTARS_APP=~/kstars-dev/app-voice`), and does not wait for the other pieces. The other pieces' sky tests run in `ours`, all five
together; what is offered of each is built and tested alone in A1 and A2.

## Does not need stars

### A. The computer alone, nothing for the owner

| | Test | It passes when | State |
|---|---|---|---|
| A1 | **Each branch built whole, with KStars's own tests**: `ours`, Learned bolts, Drift, Spoken. Then `ours` on the pretend sky (`./ty ekosmount bolts --learn --sim`, `bolts --sim`, `./ty boltsim --kept`) and Spoken on its own (`./ty boltsim --focus`, which also stops the speech service and starts it again, and `--spoken`). Last, Spoken built as on a computer without Qt's speech (`./ty kstarsdev build --without Qt6TextToSpeech`) | No failure and no new warning, skipped tests counted apart; both pairs learned as given; the failed speech said once and back within 35 s; without speech it builds and both boxes stay off; style and manual checks pass. Kept with it: the commit of KStars and of the branch, the compiler, Qt, the counts | `ours` passed on 27 December: 285 tests in 10 programs, none failed or skipped. `bolts --learn --sim` learned and aligned as given; its last step, by voice, is run again with a speech service, which that simulator had lacked. The rest is queued, one after another (`~/kstars-dev/queue.sh`) |
| A2 | **True home as changed that evening**, on its own and in `ours`, then `./ty ekosmount home --sim` and `--sim --measure` | the same; home left within 0.05° | Queued behind A1 (`~/kstars-dev/queue-home.sh`). It refuses while the Sun is higher than 6° below the horizon, so by day it is run again after dark |
| A3 | **Pictures for the requests**: both Speak boxes, the True Home window at the end of a run, the Bolt Guide with an instruction and after learning | readable, in the current version | After A1 and A2 |
| A4 | **Siril 1.4.6 on the desktop**: one existing stack finished with it, then `scripts/stitch.py` and `run-picture.sh` pointed at it | the same picture as with the version before | Waits for the owner to install it there, as it asks for their password: `sudo add-apt-repository -y ppa:lock042/siril && sudo apt install -y siril` |

### B. The owner's hands or ears, no telescope outside

| | Test | It passes when |
|---|---|---|
| B1 | **Hear it and try it**: `KSTARS_APP=~/kstars-dev/app-voice ./ty boltsim --window`. By ear, as a line in the log is no proof of a sound: tick Speak; choose another voice; untick it part way through a number; Speak ticked in Focus and in Align at once; both boxes reached and ticked from the keyboard. Then `./ty boltsim --lose-voice on`, and `off` (this KStars uses a speech service of its own: stopping the computer's does nothing to it) | the words and the voice are right to the owner; a new voice gives a sample; unticked, it stops at once; never two voices together; without the service the log says so once, and it is heard again within 35 s. The rest is tested without ears: the boxes and voice after a restart (`boltsim --voice`), one voice for every optical train and nothing said late after a stop (`testvoice`, `testfocus`) |
| B2 | **A ruler on the bolts**: from the pivot to where each pushes. Up-down about 35 mm if it is an M8, left-right about 37 mm if an M6 | the thread the guide names is the one that is there |
| B3 | **A new sweep of the skyline by day** from the ralphie side, the security camera between the washers. The 21 December one has a bad join at bearings 225 to 283°. The night frames since cannot settle it: no target went lower than 5° above the line there (looked at 27 December) | one skyline with no doubled window, sent on to KStars by itself |

### C. The kit plugged in and switched on, by day or under cloud

Best before dusk, or on any dull day, so that no clear sky is spent on them. At the next setup they come before anything else moves; if it is
already clear and dark, only C1 is done, and C2 and C3 wait for the next dull hour.

**One build is tested, and it is named.** The telescope runs a copy of the driver that later builds do not touch (`candidate.sh` in
`~/kstars-dev/eqmod` makes it, with `BUILD.txt` beside it), and `./ty indimount serve` prints its path, checksum and commit as it starts. On 27 December
that is `ec33793`. C2, C3, S7 and S8 count for INDI only on that build: not on the fallback, and not after another change to the driver's code.


| | Test | It passes when |
|---|---|---|
| C1 | **The updated INDI 2.2.6 and EQMod 1.8 on the real kit**: `./ty indimount serve` with the mount switched on at home, `./ty mount status`, the guide camera's picture, the focuser's count and a small move, then the first GoTo, `./ty mount stop` during a slew, and a park | the way back is there first (`ls` its path); serve names the candidate's build, on INDI 2.2.6; nothing moves on connecting; the counts read home (8388608 and 9532608) with the tube at home; the stop stops both axes; the park ends within 50 steps of home; picture and focuser as before. If the mount is wrong in any of it: `./ty mount stop`, `[mount] eqmod_driver` to the way back named beside it in config.toml, the mount off and on at home, and the night goes on with that |
| C2 | **"This is home" on the mount**: steps 1 to 11 of the table at the end of `~/ryanclinton.uk/notes/2026-12-26/eqmod-set-home-pull-request.md`. INDI takes no change to a driver without it ([offering-to-indi.md](offering-to-indi.md)) | as that table says, step by step, each with its figures and the driver's log. The owner watches the mount; step 11 needs a hand on its lead |
| C3 | **Everything as it should be for the night**: step 12 of that table | the counts read home with the tube at home, the park position is home, no syncs or alignment points |

## Needs stars

In the order of the table (the numbers are only names). A short gap takes them from the top; what is left waits for the next. Setup is as
every night, up to focus. S1, S2 and S5 run in the Spoken build, the rest in `ours` (`~/kstars-dev/app`), each once its part of A1 and A2 has passed.

| | Test | Hands | It passes when |
|---|---|---|---|
| S0 | **The night's first focus** (`./ty focus --auto`), which is also the first with the new focuser driver and the new ASTAP solving for real. If the camera is still cooling, start it anyway | none | Focus as usual: where it lands is what S1 is held against. A part-cooled camera is handed over at the temperature it has reached and taken back without warming (mended 26 December, not yet met for real) |
| S1 | **Spoken focus, main telescope** (`./ty ekosmount focus --sweep`), within three hours of S0. The motor takes the focuser 2400 counts out, in through focus to 1000 past it, and back, stopping at 11 places while Ekos speaks | none, listen | The command judges it: the numbers fall to one smallest and rise from it, none more than a fifth larger than the one before on the way there (the air); the smallest is within 150 counts (0.12 mm) of S0's focus; a picture is kept at every place; the focuser is back where it began. Twice, both passing. Kept in `frames/focus-sweeps/`: the pictures, each taken just after its number at the same place, and the numbers with their times, counts and settings. From them: how far out it can measure, and which numbers were star detection's and which the ring measure's |
| S2 | **Spoken focus, guide scope** (`./ty ekosmount focus --guide`), a whole disc with no hole, unlike the main telescope's. PHD2's star width first, over 20 looks. Then focused by ear alone, the screen not looked at, once from well out and once from well in | the guide scope's focus | Each time, the median width of the same star at the same exposure and gain is within a tenth of the first, or better |
| S5 | **Spoken polar**, straight from the night's own setup, before anything else has aligned the mount. By ear alone from the first live number, the screen not looked at and no help over the chat. If either axis starts less than 10' out, its bolt is turned half a turn off first | the bolts | Both within 2' by its own numbers. Kept from the log: the errors at the start and the end, and the minutes |
| S6 | **The outside check**, the bolts not touched since: `./ty polaralign --step 25`, then `--step 20`, at once. After S5, and again after S4 | none | Two results, kept apart, each axis and both readings written down (how far they differ is the check's own scatter). **Agreement:** both within 2' of Ekos on each axis. This is KStars's measurement, not the voice's. It also settles the disagreement of the 26th, as the pictures are now 30° apart, not 20°: if they still differ by more, the short turn was not the cause. **Alignment:** the pole within 3' in all by our own reading, which has not been shown yet |
| S3 | **Learned bolts** (`./ty ekosmount bolts --learn`). Three pictures, then half turns by the printed dials, the left-right pair first: it has never been learned. Then turns by amount | the bolts | It gives a figure for both pairs, from at least two turns past the slack each way, and the first turn it asks for afterwards lands within a quarter of what it said |
| S4 | **Drift.** Aligned by the learned guide first. Then three new pictures, away from the pole, then the guide left following at once for 10 minutes. Its log says how far the mount itself moved | none: hands off from the third picture | Neither figure moves by more than 1' (without the fix the left-right one crept 0.18' a minute, and once ran 46' in the first two minutes) |
| S7 | **True home**, with `./ty mount findhome` after it. Then again twice, from a home put out on purpose: half a degree on both axes, then half a degree the other way in RA only (`./ty mount jog`, then Set there). The counts before each Set say how far it was put out | none | Each time: Set answered OK, the counts read home, and `findhome` has it within 0.05° on both axes, written with its own margin (0.03° on 26 December, so nothing closer is claimed). The two put out on purpose are first measured within 0.1° of what the counts say. The table to fill in is in the request |
| S8 | **A real session** on the new software, about 30 minutes of the night's own work: GoTo, one sync, tracking, 15 minutes guided by PHD2 from apt (2.6.14, tried on its simulator only), park, connect again. Step 13 of C2's table | none | The figures in that step: each has its own limit |

S5 before S3: a mount the guide has already aligned would leave the voice nothing to show. Spoken alone has no Drift in it, so its figures may
creep as KStars's own do (0.18' a minute on the 26th): done in ten minutes that is under 2', and S6 says what it came to. S6 straight after,
before the mount goes anywhere else. S7 after them: home is measured on an aligned mount.

**Cloud part way:** S1, S2 and S7 each stand alone. S5 with its S6 is one sitting, S3 and S4 with theirs another: broken off, the guide's three pictures are taken again. What was
learned about the bolts is kept.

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

A piece that passed is ready to offer in the order agreed (Spoken, driver, True home, Drift, Learned bolts), each on the owner's word. One
that failed goes back to the pretend sky with its log.

## Passed already

27 December 2026, before the evening's changes: `ours` through the pretend sky after 143 of KStars's own tests (both pairs learned as
given, lined up to 0.6' and 0.9' in 15 turns; bolts then put at 9' and 12' read as 8.1' and 12'; home 2.81° and 2.40° out, 0.00° after). 

The driver, that night, at commit `ec33793` (computer only, no mount): five drivers built with no warnings; `set_home.py`, 29 checks on each of the
five against the fake motor controller; its authors' two tests; Home > Find as before; the test fails with each of 16 safeguards taken out; every check
of `./ty indimount sim`; the picture for the manual. How to run them: [offering-to-indi.md](offering-to-indi.md).
