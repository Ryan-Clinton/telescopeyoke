# True Home: what finishes it

True Home is a tool for Ekos that finds a mount's home by plate solving, sets it there and checks it. The version for KStars is
`true-home-next`, `fd630fc`, in the private review repository: `a15477a` with the three faults below mended, on their master of 31 December. This page says what completes it; no other page adds to it.

**Development closed 1 January 2027: all five lines below are met.** What is left is sending it, at the end of this page.

**Completed when** each line below is met. They are the tests agreed before the runs, and what KStars publishes for any change.

| | Needed | Met by |
|---|---|---|
| 1 | It finds and sets home within 0.05° on the telescope | four runs of four, 29 and 31 December 2026, at most 0.04° from a separate measurement ([result](../results.md#true-home-against-our-own-measurement-29-and-31-december-2026)). How it measures, aims and sets home is unchanged in the version for KStars; what the mends touch is how a run ends early |
| 2 | Stop, a lost mount, cloud, the Sun, and other tools starting are handled, and it says how it left home | 114 tests of its steps; 43 safeguards, each noticed when taken out, at `fd630fc`; the window on simulators; 43 minutes of real cloud waited out |
| 3 | KStars's own rules: builds without new warnings, its style, new and existing tests pass, a manual passage, pictures, how to test | at `fd630fc`, alone, 1 January 2027: the whole of KStars built, no warning from its files; 11 programs, 399 tests, none failed or skipped; start to finish by its own window on the simulators, home 3.2° and 2.4° out left 0.00° out on both axes, and Measure only (note below); the manual's passage and the request are written, in `true-home-papers` |
| 4 | It still fits KStars's code | it is on their master of 31 December (`44f3733`), without a conflict |
| 5 | Somebody who did not write it has read the code for faults | read, 31 December: four points, all right, three of them faults in the code, mended the same night (below) |

**The window's run took two goes on 1 January.** In the first, KStars's own polar alignment assistant was told to stop while the mount settled and turned the mount again all the same
(its own fault, [mended apart](offering-to-kstars.md)); True Home then would not start, as it should not. The test now says so when it happens and stops the assistant again; in the second go it did not happen, and everything passed. True Home's code was the same in both.

**What blocks it.** Only one of these, named with its evidence:
- a real fault: the mount moves when it should not or does not stop, home or the park position is left wrong without it saying so, or KStars crashes;
- something KStars's published rules ask for that is not done;
- something it cannot work without.

A wording, a look, a rare case that ends safely and says so, or an idea for more is none of them. It is noted and does not hold it.

**What is tried on the telescope again:** nothing, unless a later change alters how it moves, stops, parks, sets home or works home out, and then
only the run that shows that part. Moving it onto newer KStars code, wording and tests are for the computer.

**Then it stops.** Development is closed once the five are met. It opens again for a fault met in use or an answer from KStars's developers, for
that and nothing else. Ordinary nights add to what is known of it; none is waited for.

## What the reading found, 31 December 2026

None is in how home is measured or set, so the runs on the telescope stand.

| Fault | Now |
|---|---|
| The guider, or another tool, starting while the new home was being checked: the last message said home was as it was, though it had been set | it says that home is set and not checked. Two tests; they fail without the mend |
| Another mount chosen in Align during a run: the first was not halted, and its park position not put back | halted, and put back. Two tests; they fail without the mend |
| A slew that the driver refused: Align then synced the mount to its last solution, unasked, and True Home waited ten minutes | the slew counts as failed, with no sync. A few lines in Align itself, with no test of their own: what True Home does with a failed slew is tested |
| "EQMod from version 1.8" was wrong: 1.8 and 1.9 have gone to other changes | the code and the manual name the function; the request gets the number when it is known |

## Left to send it, which is not development

1. **The driver's "this is home"**, which it cannot work without: sent to INDI first, at the time agreed with its maintainers.
2. That day: onto KStars's newest code, built, its tests run once, the driver's version number and the links put in the request.
3. The owner opens it once from its window, on the pretend mount, no sky: KStars asks that the person sending a change has tried it. Then their go.

**Known limits, said in the request:** the northern hemisphere only; one mount, two nights; the separate measurement uses the same camera, so an error common to both would not show; the two-hour limit on waiting for cloud has been reached in its tests only.
