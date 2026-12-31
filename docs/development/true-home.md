# True Home: what finishes it

True Home is a tool for Ekos that finds a mount's home by plate solving, sets it there and checks it. The version for KStars is
`true-home-candidate`, `a15477a`, in the private review repository. This page says what completes it; no other page adds to it.

**Completed when** each line below is met. They are the tests agreed before the runs, and what KStars publishes for any change.

| | Needed | Met by |
|---|---|---|
| 1 | It finds and sets home within 0.05° on the telescope | four runs of four, 29 and 31 December 2026, at most 0.04° from a separate measurement ([result](../results.md#true-home-against-our-own-measurement-29-and-31-december-2026)). The files that do it are the same in the version for KStars |
| 2 | Stop, a lost mount, cloud, the Sun, and other tools starting are handled, and it says how it left home | 110 tests of its steps; 41 safeguards taken out one at a time, each noticed; the window on simulators; 43 minutes of real cloud waited out |
| 3 | KStars's own rules: builds without new warnings, its style, new and existing tests pass, a manual passage, pictures, how to test | 11 programs, 395 tests, none failed or skipped, that version alone; the manual's passage and the request are written, in `true-home-papers` |
| 4 | It still fits KStars's code | it merges without a conflict into their master of 31 December (`44f3733`) |
| 5 | Somebody who did not write it has read the code for faults | being read, 31 December 2026 |

**What blocks it.** Only one of these, named with its evidence:
- a real fault: the mount moves when it should not or does not stop, home or the park position is left wrong without it saying so, or KStars crashes;
- something KStars's published rules ask for that is not done;
- something it cannot work without.

A wording, a look, a rare case that ends safely and says so, or an idea for more is none of them. It is noted and does not hold it.

**What is tried on the telescope again:** nothing, unless a later change alters how it moves, stops, parks, sets home or works home out, and then
only the run that shows that part. Moving it onto newer KStars code, wording and tests are for the computer.

**Then it stops.** Development is closed once the five are met. It opens again for a fault met in use or an answer from KStars's developers, for
that and nothing else. Ordinary nights add to what is known of it; none is waited for.

## Left to send it, which is not development

1. **The driver's "this is home"**, which it cannot work without: sent to INDI first, at the time agreed with its maintainers.
2. That day: onto KStars's newest code, built, its tests run once, the driver's version number and the links put in the request.
3. The owner opens it once from its window, on the pretend mount, no sky: KStars asks that the person sending a change has tried it. Then their go.

**Known limits, said in the request:** the northern hemisphere only; one mount, two nights; the separate measurement uses the same camera, so an error common to both would not show; the two-hour limit on waiting for cloud has been reached in its tests only.
