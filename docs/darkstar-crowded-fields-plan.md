# Dark Star in crowded fields: a research plan

Status: **a plan, nothing run, nothing sent.** Written 29 November 2026, revised the same day
after review. Case 1 of `docs/helping-the-community.md`, split out.

The aim is a finding the suite's author can reproduce, understand and trust: where Dark Star's
star removal fails, why, and, if the cause is in code, a small fix with the evidence for it.
A demonstrated limitation, or evidence that the fault was in TelescopeYoke's own wrapper, is
an equally valid result. Nothing is assumed defective before the evidence says so.

## Rules

- **No production changes, no upstream submission, no contact** with the author or his
  repository without the owner's go. The work runs on copies, in its own folder
  (`docs/research/darkstar-2026-11/` once it starts), apart from `freetools.py` and `colour.py`.
- **Failing to fix something does not establish its cause.** A cause is named only when an
  experiment changed that one thing and the failure followed it.
- **Every result is kept**, failures and contradictions included, in the experiment ledger.
- **Data is split by target and by where it came from**, never by image: the filters of one
  object, crops of one stack and versions of one stack are one target. Validation targets are
  chosen before work starts and their results are not looked at until a candidate fix and its
  acceptance criteria are frozen. A candidate that fails validation is recorded as failed; any
  further attempt needs newly reserved targets.
- **Tests are allowed here.** The owner made this work an exception to the project's no-tests
  rule (29 November 2026). It covers only this research and what is offered upstream from it:
  the tests live in the research folder or the suite's fork, never run on TelescopeYoke's own
  commits, and the rule stands for the rest of the project.

## What was measured

Seti Astro Suite Pro 1.24.8's Dark Star (the AI4 mono model), run by `freetools.remove_stars`
on 53 channel stacks from 17 collections (`docs/free-tools-plan.md`,
`docs/research/free-tools-2026-11-23/`):

- a planted faint line kept in all 53 stacks (median 100%);
- a typical star left with 0.2% of its brightness (our old code left 1.1%);
- on crowded fields with bright nebula behind the stars (the Tarantula, M42, NGC 7822),
  Dark Star's **own output, before our blend**, leaves the stars; on one Tarantula stack it
  removed almost nothing. 46 of 53 passed for the hardest tenth of the stars.

"Crowded fields" bundles several things (star density, nebula brightness, star width,
saturation, the stretch); separating them is part of the work. M101, where Dark Star removes
the stars and our blend puts a share back, is ours and outside this plan.

## What Dark Star's code does (read 29 November 2026)

From `src/setiastro/saspro/cosmicclarity_engines/darkstar_engine.py` and `cli.py` on the
suite's public repository (`setiastro/setiastrosuitepro`, GPL-3.0, main branch that day).
Releases have moved from 1.24.8 to **V2.1.1**: these are today's lines, which may differ from
the code measured.

| Step | What the code does | The question it raises |
|---|---|---|
| Stretch decision | Stretches (midtones transfer to a median of 0.25) only when the whole image's median above its minimum is under 0.125 | One global figure picks between two quite different inputs; bright nebula raises it |
| Our stretch first | `freetools` hands it our asinh stretch (sky at 3 sigma, top 0.01% clipped) | Most fields may be stretched twice, bright ones once |
| Inverse stretch | Built from the **output's** median, not the input's | Is it meant to undo the forward stretch exactly, or to restore the median? Removing many stars changes the median |
| Tiles | 512 px (capped by device), overlap 0.125 of a tile, soft-blended; 64 px reflect padding | Where the tile edges fall, and what each tile contains |
| Attention | NAFNet blocks with channel attention that averages over the whole tile (`GlobalAvgPool2d`) | A star's treatment may depend on what else is in its tile, not only on the star |
| Precision | Autocast (half precision) on NVIDIA cards of compute capability 8.0 or newer; we ran `--gpu` | Values near 1.0 are coarsest in half precision; TF32 and batching also change results |
| Mono | One plane copied to three channels through the mono-trained network | As intended for mono stacks |
| Mode | `unscreen` or `additive` | Read only where the stars-only image is made (lines 1090, 1133, 1248): it does not change the starless result |

These are questions, not findings.

## Reading first

Each is read for what it offers here; none is assumed to transfer.

- Chen et al., *Simple Baselines for Image Restoration* (ECCV 2022), the NAFNet paper, and its
  code (github.com/megvii-research/NAFNet): how the architecture uses context.
- Chu et al., *Improving Image Restoration by Revisiting Global Information Aggregation*
  (ECCV 2022, arXiv 2112.04491; github.com/megvii-research/TLC): the gap between the image
  statistics a network averages over in training (patches) and at inference (whole tiles), and
  the Test-time Local Converter, which changes that without retraining. Relevant only if the
  experiments implicate the tile-wide averaging.
- Artificial star tests (StarbugII's documentation) and photutils' PSF photometry and source
  generation: the established way to plant stars of known flux and measure what is left,
  used here instead of a measure of our own invention.
- StarNet's tips and tricks and RC Astro's StarXTerminator release notes: both describe
  crowded fields, bright stars and fine nebula as known hard cases for AI star removal, and
  what scale and stretch do to them.

## The evidence: three streams

- **A. Synthetic fields**, with exact ground truth: nebula images (smooth, knots, filaments,
  sharp edges) and star fields of known positions, profiles (Gaussian, Moffat, an empirical PSF)
  and fluxes, added with realistic noise and saturation. The starless truth is known exactly.
- **B. Real backgrounds with planted stars**: our stacks with artificial stars added, run with
  and without them, so the difference measures what Dark Star does to the planted stars alone.
- **C. Real, unmodified stacks**, for whether the findings hold on the sky.

No other star remover's output is used as ground truth. For the Tarantula, the Hubble
Tarantula Treasury Project's catalogue (MAST, HLSP "HTTP") is looked at as an outside record of
which features are stars, allowing for its far finer resolution, different filters and the
alignment.

**What data exists.** Our own collections and the contributors' sets in the research: 17
collections, of which three are the known failing crowded fields. The reviewed aim of 10 to 20
development targets, 20 to 30 unseen validation targets and 10 to 20 from other cameras is more
crowded bright-nebula data than we hold. It would need public data or more contributors' data,
with their permission. What is actually available decides the numbers, and the plan says
plainly what it is; a pilot on development data decides how many are needed. Candidate targets
for new data, if it can be had: Carina, NGC 3603, NGC 6357, M16, the Veil, M24, plus ordinary
fields (sparse fields, galaxies, reflection nebulae, bright single stars).

## Measures

All in one common intensity domain (linear), with fixed display stretches for pictures.

- Stars: residual flux per star (median, 90th and 99th percentiles), the share of stars left
  substantially, PSF-weighted residual, halo residual.
- Nebula: flux kept, filaments kept (the planted line), compact knots kept (knots must not be
  taken for stars), background bias, error against the synthetic truth, false structure (things
  in the output that are not in the truth), the noise's power spectrum (smoothing or invented
  texture).
- Practical: tile-seam error, the same result when the image is shifted or rotated, finite
  output (no NaN or infinity), run time, peak GPU memory.

**The measures are checked first**, with deliberately bad "removers": the image returned
unchanged (must fail star removal), a black image (must fail nebula kept), a heavy blur (must
fail fine detail), filaments added (must fail false structure), stars removed with tile seams
added (must fail seams). If any of these passes, the measures are fixed before Dark Star is run.

**Statistics.** Paired comparisons (old against new on the same data), with confidence
intervals from resampling whole targets. Stars, pixels and channels of one target are not
independent observations. Distributions are reported, not only averages, and every result is
reported, not only the good ones.

## The programme

Each phase has an exit, and every step goes into the ledger.

**Phase 0: reproduce, with provenance.** Reproduce the original failure with 1.24.8 itself (the
same installation, weights and inputs), outside TelescopeYoke too (the suite's own application
and command line), and check that our wrapper, the FITS writing and our stretch are not the
cause. Record SHA-256 of the weights, inputs, source revision and packages, and PyTorch, CUDA,
cuDNN, driver, GPU, precision, batch size and every parameter. Repeat with V2.1.1 and see
whether the weights changed; where possible, separate a code change from a weights change.
A result that now passes is not proof of an upstream fix until the change responsible is found.
*Exit:* the failure reproduced, or an explanation of why it cannot be.

**Phase 1: instrument.** On a fork of the suite, save the floating-point arrays and their
statistics at each stage: the FITS input, our stretch, Dark Star's input conversion, its
stretch decision, the exact model input tensors, the raw model outputs, the stitched output,
the inverse stretch and the final starless image. *Exit:* the stage where the stars first
survive.

**Phase 2: controlled experiments**, one cause at a time:

1. *The stretch decision.* Sweep the same field, by controlled transformations that leave the
   stars where they are, across the 0.125 boundary (0.100, 0.120, 0.124, 0.1249, 0.1250,
   0.1251, 0.126, 0.130, 0.150), and force each branch on identical pixels in the fork. A
   collapse at the boundary that forcing the other branch rescues is evidence for this cause.
2. *The inverse stretch*, as unit tests with no network and no GPU: forward and back on a known synthetic
   image; again after stars are taken out of the stretched image; the current inverse against
   the exact inverse from the forward figures; photometric error, background shift and faint
   structure measured, with clipping (which cannot be undone) kept apart.
3. *The mode*: confirm from the code, and with a unit test on one image, that the starless
   output is identical in both modes. No GPU time beyond that.
4. *Precision*: CPU FP32, GPU FP32 with TF32 off, and GPU autocast, with the weights, batch
   size and input tensors held the same. Only that comparison isolates half precision.
5. *Tile context*: the same star and its near surroundings, with the wider tile around it
   changed (more and more bright nebula, more stars), the star's profile untouched. Then tile
   size, overlap, origin and padding.
6. *The field's properties*: a screening experiment on streams A and B across star density,
   nebula brightness, star contrast, star width (1.5, 2, 3, 4, 6, 8 px), shape, separation,
   saturation, nebula structure, noise and image scale, to find which matter; then their
   interactions, not every combination. The result is a failure envelope: the conditions under
   which removal fails.
7. *The model*: only after the above. A failure that persists with correctly prepared input,
   full precision and a controlled context points at the model; it is reported as that, with
   the envelope, not as proof of a defective model.

*Exit:* a demonstrated mechanism, or the failure narrowed to stated conditions.

**Phase 3: candidate fixes**, smallest and most explainable first, on development data only:
our own input preparation; explicit control of the stretch; an exact inverse; the precision
setting; tile padding and context; then, as experiments, adaptive normalisation and inference at
several scales; the TLC idea only if Phase 2 implicates the tile-wide averaging; retraining last,
and the author's. *Exit:* one candidate frozen, with its acceptance criteria.

**Acceptance criteria, proposed, set by a pilot on development data and frozen before
validation:** at least half less residual star flux on the failing cases; no meaningful loss on
the fields that already passed; faint structure no more than 2 points worse; synthetic
reconstruction no worse; no systematic loss of compact knots; background bias within a stated
tolerance; no new severe artefacts; run time ideally no more than 20% longer; finite output.

**Phase 4: validation**, once, on the reserved targets, other cameras and a frozen synthetic
set. *Exit:* the improvement shown without unacceptable loss elsewhere, or the failure recorded.

**Phase 5: reproduction.** Run again from the evidence package and its instructions alone, in a
clean environment with no TelescopeYoke installed. Reproduction by another person, if the owner
can find one. *Exit:* the findings reproduced.

**Phase 6: what we offer** (all with the owner's go): a minimal pull request with its
justification, regression tests that show existing users lose nothing (the stretch, the
inverse, the branch decision, the starless output on reference tiles), following the suite's own
conventions (it has `PUBLISHING.md` and no contribution guide; it has merged outside pull
requests this month; on 29 November 2026 no issue mentioned Dark Star leaving stars); or, for a
settings cause, the setting and the figures as advice; or, for the model, the failure envelope,
the cases and the scoring code. The report, and the benchmark as a toolkit that runs other star
removers too (StarNet and others), go with case 5 of `docs/helping-the-community.md`, the
benchmark: built there, used here. A Zenodo deposit is the owner's choice.

## Records

Kept in the research folder from the first run: the protocol (this plan, versioned), the
reading notes, dataset manifests with each set's permission, the hypothesis register (each
question above, with its status), the experiment ledger, the deviation register, raw results and
intermediate arrays (or their hashes where too large), the tests and the benchmark's own checks, the frozen
criteria, reproduction instructions, and the final report.

## What it needs

The desktop's GPU, where the research ran Dark Star (it did not answer on 29 November 2026, so
the 1.24.8 install is not checked); the stacks kept for the research; more crowded bright-nebula
data for validation (see "What data exists"); no clear sky. Phases 0 and 1 are a day or so;
the synthetic suite and the screening are the large part.
