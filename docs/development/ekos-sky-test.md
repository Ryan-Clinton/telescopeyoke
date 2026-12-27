# The five KStars pieces on the sky: the test plan

For the next clear gap (written 27 December 2026). What each piece is and has shown so far: [bolt-guide.md](bolt-guide.md).
All five run in one KStars, the `ours` build in `~/kstars-dev/app`. Each result goes in that page's table the same night, with
its figures, pass or not.

## Ready before the sky clears (the session's work, no sky)

- [x] `ours` brought up to date: the voice, the bolt guide, the drift fix with the plate solver's angle, True home with both its corrections.
- [x] `ours` through the pretend sky, after 143 of KStars's own tests: `./ty ekosmount bolts --learn --sim` (both pairs learned as given,
      lined up to 0.6' and 0.9' in 15 turns; bolts then put at 9' and 12' read as 8.1' and 12') and `./ty ekosmount home --sim`
      (home 2.81° and 2.40° out, 0.00° after).
- [x] The driver: "set home" in EQMod, version 1.8 as offered to INDI (`eqmod-1.8-set-home.patch`), on EQMod's own simulator, with its authors' two tests (27 December).
      INDI on the laptop is 2.2.6 since that day, so it runs as any driver does, and is the one in config.toml. It passes all 16 checks
      of `./ty indimount sim`, as the driver of 26 December does.
- [ ] The updated INDI on the kit, at the start of the next setup, before anything else: `./ty indimount serve` with the mount switched
      on at home, `./ty mount status`, the guide camera's picture, the focuser's count and a small move, then the setup's first GoTo and
      a park. If the mount is wrong in any of it: `./ty mount stop`, `[mount] eqmod_driver` to the way back named beside it in
      config.toml, the mount off and on at home, and the night goes on with that.
- [ ] "This is home" on the mount, by day or under cloud: the table at the end of `~/ryanclinton.uk/notes/2026-12-26/eqmod-set-home-pull-request.md`.
      INDI takes no change to a driver without it ([offering-to-indi.md](offering-to-indi.md)). Its last row is test 7 below, with the night itself.
- [x] `./ty ekosmount focus` starts the spoken focus on the real cameras: `--sweep` for test 1, `--guide` for test 2. Not yet run on them.

## On the sky, in this order

A short gap takes them from the top; what is left waits for the next. Setup is as every night, up to focus.

| | Test | Hands | It passes when |
|---|---|---|---|
| 1 | **Spoken focus, main telescope.** The motor takes the focuser out in steps and back through focus while Ekos speaks | none, listen | The numbers fall going in and rise past focus, it speaks from as far out as it can measure (note the count), and its smallest is where Ekos's own focus lands. A picture is kept at each place, with the focuser's count, in `frames/focus-sweeps/`: they are the real stars the ring measure is tried on. Run twice, to see that it repeats |
| 2 | **Spoken focus, guide scope.** Focused by ear from well out | the guide scope's focus | PHD2's star width after is no worse than before |
| 3 | **Learned bolts.** Three pictures, then half turns by the printed dials, the left-right pair first: it has never been learned. Then turns by amount | the bolts | It gives a figure for both pairs, and the first turn it asks for afterwards lands within a quarter of what it said |
| 4 | **Drift.** Three new pictures, away from the pole, then the guide left following at once for 10 minutes. Its log says how far the mount itself moved | none: hands off from the third picture | Neither figure moves by more than 1' (without the fix the left-right one crept 0.18' a minute, and once ran 46' in the first two minutes) |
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
