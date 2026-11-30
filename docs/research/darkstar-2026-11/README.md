# Dark Star in crowded fields: research records

The plan is `docs/darkstar-crowded-fields-plan.md`. This folder holds the evidence. Status:
**Phase 0 complete; ready for review gate 1** (30 November 2026).

- `LEDGER.md`: every experiment, in order. `HYPOTHESES.md`: each question and where it stands.
  `DEVIATIONS.md`: every departure from the plan.
- `manifests/environment.json`: the machine, versions and model hashes.
- `experiments/phase0-reproduction/`: the scripts, their outputs and the kept scores they read.

## Gate 1: baseline reproduction

**What was asked** (the plan's gate 1): versions and weights; all measurements and all failures,
raw and blended; the camera-type table; reproduction outside TelescopeYoke; the first coverage and
normalisation checks.

### Findings

1. **The problem is real and reproducible.** Six stacks (four failures across both kinds, two
   passes) were rebuilt exactly and run through the suite's own command line with nothing of
   TelescopeYoke between. Every score matches the kept one to the third decimal, on the GPU and on
   the CPU (outputs at most 3e-5 apart). `repro.py`, `repro.json`.
2. **The current release fails the same way.** V2.1.1's model weights are byte-identical to
   1.24.8's (SHA-256 recorded), its stretch decision and inverse are unchanged, and on the same six
   stacks it gives the same scores; outputs differ by at most 1.3e-5. `repro-v211.json`,
   `v211-vs-1248.json`.
3. **88 stacks, not 53.** The kept scores also hold 20 AstrophotoMarket and 15 of the owner's
   stacks run the same way. Judged on Dark Star alone by the 25 November rule, 15 fail
   (`baseline.md`):

   | Input type | Stacks | Fail | Targets | Failing targets |
   |---|---|---|---|---|
   | colour camera, broadband channel | 32 | 2 | 8 | M101 |
   | colour camera, dual-band channel | 21 | 4 | 9 | M42, NGC 7822, Tarantula |
   | mono narrowband master | 20 | 9 | 16 | Eta Carinae, Heart, IC 1318, NGC 6188, NGC 7822, SMC, Sh2-114, Tarantula |
   | owner's 183 camera | 15 | 0 | 15 | none |

   **The colour-camera lead is weakened:** native mono fails too, on the same targets (the
   Tarantula and NGC 7822 fail in mono as in colour). D31 (M101) B and G, missing before, fail
   on Dark Star alone as well (29 to 31% of the worst tenth left, ours 14 to 17%); the blend makes
   all three M101 channels worse.
4. **Two kinds of failure.** 12 of the 15 remove typical stars almost perfectly and leave the
   worst tenth (D78: 0.3% and 98%). Only the Tarantula's three stacks leave typical stars too
   (D74 "Ha" 94%, D74 "OIII" 13%, the mono Tarantula 26%).
5. **Precision and mode are ruled out** for every kept run: the GTX 1080 (capability 6.1) never
   takes the half-precision path; GPU and CPU agree; both modes give identical scores on 10 stacks.
6. **Uncovered edges do not explain D74**: its input had no uncovered pixels (already cropped) and
   took the stretch branch. Across all 88, only D43 has a notable uncovered share (6%) and it passes.
7. **An association to test, not a cause.** The stretch branch does not separate the failures
   (13 of 60 stretched fail, 2 of 28 not). But the input's floor does: where the lowest pixel
   Dark Star received is 0.045 or more (no dark sky anywhere in the frame), 10 of 18 stacks fail;
   elsewhere 5 of 70. The cut was chosen after looking, the stacks are not independent, and frame-
   filling nebula is also what "crowded bright field" means, so this describes the failures rather
   than explains them. It is the first thing Phase 2 tests, with controlled changes to the same
   stack (`branch.md`).

### Not done, and why

- The suite's **graphical application** was not run; its command line (the same engine) was.
- The other **nine failures** rest on the kept scores alone (each CPU run takes 7 to 11 minutes).
- **Dataset search:** set 9 (mono Tarantula, 37 h) is downloaded and registered. The forum crawl
  read 20 more threads before the forum's layout changed; some were saved with their title only,
  so the crawl needs redoing before its results are trusted. Not part of gate 1's evidence.

### For the reviewer

- Commit: the one that adds this folder (see `git log -- docs/research/darkstar-2026-11`).
- Open questions: whether the 25 November fail rule (10 points over our own removal) is the right
  Phase 0 rule; whether frame-filling nebula should be a Phase 2 factor in its own right.
- Proposed next: Phase 1 (instrumented fork, its neutrality check) and the cheap Phase 2 checks on
  the frame-floor association: the same failing stack with dark sky added round it, the stretch
  forced each way, and the exact inverse.
