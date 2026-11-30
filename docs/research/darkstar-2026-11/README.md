# Dark Star in crowded fields: research records

The plan is `docs/darkstar-crowded-fields-plan.md`. This folder holds the evidence. Status:
**Phase 0 complete, gate 1 passed. Phase 1 under way; its first results change the question**
(30 November 2026).

**Gate 2 packet: `GATE2.md`.** It supersedes the notes below where they differ.

## Phase 1 so far

1. **The instrument is neutral.** Wrappers only, on the suite's own command line; on all 17
   frozen inputs the output is byte-identical to unmodified 1.24.8 (rule declared first,
   `experiments/phase1-instrument/PROTOCOL.md`). Path taken: CUDA, float32, no autocast, batches
   of 8, 512 px tiles.
2. **For a mono FITS the command line does not take the mono path**: it makes three identical
   channels and runs the hybrid path (mono model on the luminance, colour model on the channels,
   recombined), and keeps the first channel. The graphical tool, from its code, takes the mono
   path. H-PATH.
3. **Where residue is high, it is in the network's own output**, before the inverse stretch
   (D74 "Ha": 97% left by the mono model, 96% by the colour model, 94% in the end).
4. **But what is left is not stars.** The per-star catalogue showed the objects left are faint,
   two to four times wider than the stars removed, on bright nebula. Looked at stamp by stamp
   (D78, AM199, D74 "Ha"), each centre is a nebular knot, ridge or filament edge. Many real stars beside
   them are removed, but **not all: small stars on bright nebula visibly remain** (corrected 30
   November; the first wording said all were removed). Counting only objects as narrow as the field's stars (a cut chosen after
   looking), **every one of the 15 failures removes its stars**: median 0 to 1.3% left, 90th
   percentile 1.3 to 10.1%; D74 "Ha" goes from 94% to 0.7% (`starlike.md`). H-MEASURE.

If this holds on a star test fixed in advance, much of the crowded-field "failure" is our benchmark's
(the small stars left on bright nebula still need measuring, against a star catalogue): it counted nebula as stars, and our own removal scored better by taking that
nebula out. It also explains the frame-floor association (frames full of nebula have more knots
for the finder). Nothing goes upstream on the star residue. What stays open is the measure of
faint structure kept (H-STRUCTURE) and the command line's path for mono data (H-PATH).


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
   passes) were rebuilt and run through the suite's own command line with nothing of
   TelescopeYoke's wrapper between. The star measures and the dark-patch measure match the kept
   ones to the third decimal, on the GPU and on the CPU (outputs at most 3e-5 apart). `repro.py`,
   `repro.json`. The glow and line measures were not rerun. All 15 failures and both passes have
   since been rerun on the GPU on frozen inputs (finding 8). This rules out the wrapper, not how
   the input was prepared: GraXpert's denoise and our stretch are still under test (H-DENOISE,
   H-PREP-STRETCH).
2. **The current release fails the same way.** V2.1.1's model weights are byte-identical to
   1.24.8's (SHA-256 of the release archive's files), its stretch decision and inverse are
   unchanged. The first comparison ran on regenerated inputs; on the same frozen files the outputs
   are byte-identical on 16 of 17 stacks and at most 7.5e-8 apart on the last, with equal scores
   (finding 8).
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
6. **Uncovered edges do not explain D74**: its linear stack has no zero-valued or non-finite
   pixels (a proxy: no coverage map came with the set) and
   took the stretch branch. Across all 88, only D43 has a notable uncovered share (6%) and it passes.
7. **An association to test, not a cause.** The stretch branch does not separate the failures
   (13 of 60 stretched fail, 2 of 28 not). But the input's floor does: where the lowest pixel
   Dark Star received is 0.045 or more (no dark sky anywhere in the frame), 10 of 18 stacks fail;
   elsewhere 5 of 70. The cut was chosen after looking, the stacks are not independent, and frame-
   filling nebula is also what "crowded bright field" means, so this describes the failures rather
   than explains them. It is the first thing Phase 2 tests, with controlled changes to the same
   stack (`branch.md`).

8. **Frozen inputs, corrected harness** (DS-P0-FROZEN-001). Each input was made once, kept
   read-only with its hashes, and both releases run on the same file, each run in its own folder,
   accepted only on success and a new, finite output of the right shape, with its full log. All 34
   runs are valid and every star and dark-patch measure equals the kept one, so the nine failures
   that rested on the kept scores are now reproduced. GraXpert's denoise is not bit-reproducible
   (each regeneration gave new bytes), which did not move any score.
9. **Other readings of the kept scores** (checked against them): the stricter cuts count 17
   (worst tenth over 10%) and 19 (typical star over 1%), overlapping the 15; the 15 are
   **comparative failures** (worse than our own removal), not 15 defects. The planted filament
   kept has a median of 20% for ours, 62% for Dark Star alone and 99.8% blended (H-STRUCTURE).
   The floor association holds within mono and within colour dual-band (H-FLOOR). Targets the
   contributors did not name are now labelled as such and each stack carries a sky-region group
   (`baseline.json`), so the 88 are not treated as 88 independent fields.

### Not done, and why

- The suite's **graphical application** was not run; its command line (the same engine) was.
- The **CPU** was not rerun for the other nine failures; GPU and CPU agreed on the six.
- The **glow and line measures** were not rerun; Phase 1 calibrates them first.
- The **research scripts** still borrow `load`, `stretcher` and `star_scores` from the committed
  `docs/research/free-tools-2026-11-23/stars.py` by running its first part; their hashes are in
  `manifests/environment.json`. Phase 1 gives them one entry point with explicit imports.
- **Dataset search:** set 9 (mono Tarantula, 37 h) is downloaded and registered. The forum crawl
  read 20 more threads before the forum's layout changed; some were saved with their title only,
  so the crawl needs redoing before its results are trusted. Not part of gate 1's evidence.

### For the reviewer

- Commit: the one that adds this folder (see `git log -- docs/research/darkstar-2026-11`).
- Open questions: whether the 25 November fail rule (10 points over our own removal) is the right
  Phase 0 rule; whether frame-filling nebula should be a Phase 2 factor in its own right.
- Proposed next: Phase 1 (instrumented fork recording the exact tensor the network receives, its
  neutrality check, the per-star catalogue, the line measure's calibration), then first in Phase 2
  the preparation ablation (with and without the denoise, linear and stretched, on the four
  failures and two passes) and the floor checks (an offset added, the minimum subtracted, one
  pixel changed, dark sky added round it, the stretch forced, the exact inverse).
