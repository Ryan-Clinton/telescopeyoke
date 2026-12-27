# The five KStars pieces on the sky: the test plan

For the next clear gap (written 27 December 2026). What each piece is and has shown so far: [bolt-guide.md](bolt-guide.md).
All five run in one KStars, the `ours` build in `~/kstars-dev/app`. Each result goes in that page's table the same night, with
its figures, pass or not.

## Ready before the sky clears (the session's work, no sky)

- [ ] `ours` brought up to date: the voice, the bolt guide, the drift fix with the plate solver's angle, True home with both its corrections.
- [ ] `ours` through the pretend sky: `./ty ekosmount bolts --learn --sim` and `./ty ekosmount home --sim`. A piece that fails here
      is not tested outside.
- [x] The driver: "set home" in EQMod 1.7 (`eqmod-1.7-set-home.patch`), on EQMod's own simulator, with its authors' two tests (27 December).
      `drivers/indi_eqmod_17` runs it from inside KStars's Flatpak (INDI 2.2.6) under our 1.9.9 server, as the camera's driver runs;
      `./ty indimount sim --driver "$PWD/drivers/indi_eqmod_17"` passes all 16 checks, as the driver of 26 December does.
- [ ] The same driver on the mount, at the start of the next setup, before anything else: `[mount] eqmod_driver` in config.toml set to
      its full path, the mount switched on at home, `./ty indimount serve`, `./ty mount status`, then the setup's first GoTo and a park.
      If any of it is wrong, `./ty mount stop`, the setting back to `~/kstars-dev/eqmod/build/indi_eqmod_telescope` (full path), the
      mount off and on at home, and the night goes on with that.
- [x] `./ty ekosmount focus` starts the spoken focus on the real cameras: `--sweep` for test 1, `--guide` for test 2. Not yet run on them.

## On the sky, in this order

A short gap takes them from the top; what is left waits for the next. Setup is as every night, up to focus.

| | Test | Hands | It passes when |
|---|---|---|---|
| 1 | **Spoken focus, main telescope.** The motor takes the focuser out in steps and back through focus while Ekos speaks | none, listen | The numbers fall going in and rise past focus, it speaks from as far out as it can measure (note the count), and its smallest is where Ekos's own focus lands |
| 2 | **Spoken focus, guide scope.** Focused by ear from well out | the guide scope's focus | PHD2's star width after is no worse than before |
| 3 | **Learned bolts.** Three pictures, then half turns by the printed dials, the left-right pair first: it has never been learned. Then turns by amount | the bolts | It gives a figure for both pairs, and the first turn it asks for afterwards lands within a quarter of what it said |
| 4 | **Drift.** The guide left following for 10 minutes | none: hands off | Neither figure moves by more than 1' (without the fix the left-right one crept 0.18' a minute, so 1.8') |
| 5 | **Spoken polar.** The rest of the alignment by ear, the screen not looked at | the bolts | Both within 2' by its own numbers, with no help over the chat |
| 6 | **The outside check.** `./ty polaralign --step 25`, then `--step 20`, at once, the bolts not touched | none | Both agree with Ekos within 2'. Under 3' in all has not been shown yet |
| 7 | **True home**, with `./ty mount findhome` after it. Then again twice, each from a home put out on purpose by about half a degree | none | Each time `findhome` has it within 0.05° on both axes |

3 before 4 and 5: a learned bolt saves turns in 5. 4 before 5: a figure that creeps would be chased by ear. 6 straight after 5, before
the mount goes anywhere else. 7 last: home is measured on an aligned mount.

**Cloud part way:** 1, 2 and 7 each stand alone. 3 to 6 are one sitting: broken off, the guide's three pictures are taken again. What was
learned about the bolts is kept.

**Left running beside it, no hands:** the time from the start to the first spoken number (it was 2 min 22 s), and the security camera lined
up with the stars again once it is back on its stand (`./ty skycam calibrate --sky`).

## Afterwards

The night's imaging goes on from 7: focused, aligned and home. A piece that passed is ready to offer in the order agreed (spoken, driver, True
home, drift, learned bolts), each on the owner's word. One that failed goes back to the pretend sky with its log.
