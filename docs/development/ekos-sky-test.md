# Outstanding tests: what needs stars and what doesn't

Every test still owed on the five KStars and INDI pieces, and on the software updated on 27 December 2026. What each piece is and has
shown so far: [bolt-guide.md](bolt-guide.md). A result goes in that page's table the same day, with its figures, pass or not, and the
test comes off this list.

| Piece | Still owed, no stars | Still owed, stars |
|---|---|---|
| Spoken | A1, B1 | S1, S2, S5 |
| Driver "this is home" | C2 | S7, S8 |
| True home | A2, A3 | S7 |
| Drift | A1 | S4, S6 |
| Learned bolts | A1, B2 | S3, S6 |
| The updated software | A4, C1 | S0, S8 |

## Does not need stars

### A. The computer alone, nothing for the owner

| | Test | It passes when | State |
|---|---|---|---|
| A1 | **Each branch built whole, with KStars's own tests**: `ours`, Learned bolts, Drift, Spoken. Then `ours` on the pretend sky (`./ty ekosmount bolts --learn --sim`, `bolts --sim`, `./ty boltsim --kept`) and Spoken on its own (`./ty boltsim --focus`, `--spoken`) | every test passes; both pairs learned as given; the figures go into the four requests' [brackets] | Queued 27 December, one after another (`~/kstars-dev/queue.sh`). The build of Spoken before the author's name was put right passed all 16 of its test programs that evening |
| A2 | **True home as changed that evening**, on its own and in `ours`, then `./ty ekosmount home --sim` and `--sim --measure` | the same; home left within 0.05° | Queued behind A1 (`~/kstars-dev/queue-home.sh`). It refuses while the Sun is higher than 6° below the horizon, so by day it is run again after dark |
| A3 | **Pictures for the requests**: both Speak boxes, the True Home window at the end of a run, the Bolt Guide with an instruction and after learning | readable, in the current version | After A1 and A2 |
| A4 | **Siril 1.4.6 on the desktop**: one existing stack finished with it, then `scripts/stitch.py` and `run-picture.sh` pointed at it | the same picture as with the version before | Waits for the owner to install it there, as it asks for their password: `sudo add-apt-repository -y ppa:lock042/siril && sudo apt install -y siril` |

### B. The owner's hands or ears, no telescope outside

| | Test | It passes when |
|---|---|---|
| B1 | **Hear it and try it**: `KSTARS_APP=~/kstars-dev/app-voice ./ty boltsim --window`, the boxes and the voice list by hand, then the speech service stopped and started (step 6 of the request's "How to test") | the owner is happy with the words and the voice; a voice that fails is said in the log and comes back |
| B2 | **A ruler on the bolts**: from the pivot to where each pushes. Up-down about 35 mm if it is an M8, left-right about 37 mm if an M6 | the thread the guide names is the one that is there |
| B3 | **A new sweep of the skyline by day** from the ralphie side, the security camera between the washers. The 21 December one has a bad join at bearings 225 to 283°. The night frames since cannot settle it: no target went lower than 5° above the line there (looked at 27 December) | one skyline with no doubled window, sent on to KStars by itself |

### C. The kit plugged in and switched on, by day or under cloud

These come first at the next setup, before anything else moves.

| | Test | It passes when |
|---|---|---|
| C1 | **The updated INDI 2.2.6 and EQMod 1.8 on the real kit**: `./ty indimount serve` with the mount switched on at home, `./ty mount status`, the guide camera's picture, the focuser's count and a small move, then the first GoTo and a park | each works as before. If the mount is wrong in any of it: `./ty mount stop`, `[mount] eqmod_driver` to the way back named beside it in config.toml, the mount off and on at home, and the night goes on with that |
| C2 | **"This is home" on the mount**: steps 1 to 9 of the table at the end of `~/ryanclinton.uk/notes/2026-12-26/eqmod-set-home-pull-request.md`. INDI takes no change to a driver without it ([offering-to-indi.md](offering-to-indi.md)) | as that table says, step by step. Step 9 needs a hand on the mount's lead |

## Needs stars

In this order. A short gap takes them from the top; what is left waits for the next. Setup is as every night, up to focus. All run in one
KStars, the `ours` build in `~/kstars-dev/app`, once A1 and A2 have passed.

| | Test | Hands | It passes when |
|---|---|---|---|
| S0 | **The night's first focus**, which is also the first with the new focuser driver and the new ASTAP solving for real. If the camera is still cooling, start it anyway | none | Focus as usual. A part-cooled camera is handed over at the temperature it has reached and taken back without warming (mended 26 December, not yet met for real) |
| S1 | **Spoken focus, main telescope** (`./ty ekosmount focus --sweep`). The motor takes the focuser out in steps and back through focus while Ekos speaks | none, listen | The numbers fall going in and rise past focus, it speaks from as far out as it can measure (note the count), and its smallest is where Ekos's own focus lands. A picture is kept at each place, with the focuser's count, in `frames/focus-sweeps/`. Run twice, to see that it repeats |
| S2 | **Spoken focus, guide scope** (`--guide`). Focused by ear from well out | the guide scope's focus | PHD2's star width after is no worse than before |
| S3 | **Learned bolts** (`./ty ekosmount bolts --learn`). Three pictures, then half turns by the printed dials, the left-right pair first: it has never been learned. Then turns by amount | the bolts | It gives a figure for both pairs, from at least two turns past the slack each way, and the first turn it asks for afterwards lands within a quarter of what it said |
| S4 | **Drift.** Three new pictures, away from the pole, then the guide left following at once for 10 minutes. Its log says how far the mount itself moved | none: hands off from the third picture | Neither figure moves by more than 1' (without the fix the left-right one crept 0.18' a minute, and once ran 46' in the first two minutes) |
| S5 | **Spoken polar.** The rest of the alignment by ear, the screen not looked at | the bolts | Both within 2' by its own numbers, with no help over the chat |
| S6 | **The outside check**, which also settles why the two disagreed on the 26th. S4's and S5's pictures are 30° apart, not 20° as then. `./ty polaralign --step 25`, then `--step 20`, at once, the bolts not touched | none | Both agree with Ekos within 2'. Under 3' in all has not been shown yet. If they still differ by more, the short turn was not the cause |
| S7 | **True home**, with `./ty mount findhome` after it. Then again twice, each from a home put out on purpose by about half a degree | none | Each time `findhome` has it within 0.05° on both axes |
| S8 | **The night itself** on the new software: GoTo, guiding with PHD2 from apt (2.6.14, tried on its simulator only), park. The last row of C2's table | none | As usual |

S3 before S4 and S5: a learned bolt saves turns in S5. S4 before S5: a figure that creeps would be chased by ear. S6 straight after S5, before
the mount goes anywhere else. S7 after them: home is measured on an aligned mount.

**Cloud part way:** S1, S2 and S7 each stand alone. S3 to S6 are one sitting: broken off, the guide's three pictures are taken again. What was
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

A piece that passed is ready to offer in the order agreed (Spoken, driver, True home, Drift, Learned bolts), each on the owner's word. One
that failed goes back to the pretend sky with its log.

## Passed already

27 December 2026, before the evening's changes: `ours` through the pretend sky after 143 of KStars's own tests (both pairs learned as
given, lined up to 0.6' and 0.9' in 15 turns; bolts then put at 9' and 12' read as 8.1' and 12'; home 2.81° and 2.40° out, 0.00° after). The
driver, version 1.8, on EQMod's own simulator with its authors' two tests, and all 16 checks of `./ty indimount sim`.
