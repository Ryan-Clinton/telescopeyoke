# Dark Star in crowded fields: a research plan

> **Superseded on 11 December 2026.** Pictures are made with Siril's own documented workflow (`docs/picture-workflow.md`); the custom processing this page plans or measures was removed. Kept as history.

> **Correction, 30 November 2026.** The scores behind the crowded-field result (worst tenth and brightest 20 stars left) count nebula knots as stars; a perfect remover reads 100%. The numbers are reproducible but do not show 15 (or 7) fields where Dark Star failed on stars. See `docs/research/darkstar-2026-11/GATE2.md`. Rankings resting on them, our own removal's among them, need reassessing. Nothing above or below was rewritten.

Status: **Phases 0 to 2 done, ready for review gate 3 (`docs/research/darkstar-2026-11/GATE3.md`); nothing sent upstream.** Evidence in `docs/research/darkstar-2026-11/`. Written 29 November 2026, revised four times the same day
after review; the planning reviews are finished, and the next review is of results (gate 1). The data search has started (below); no experiment has. Case 1 of `docs/helping-the-community.md`, split out.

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
  commits, and the rule stands for the rest of the project. The research folder keeps its full
  set of tests whatever the suite's author chooses to take.
- **The contributors' data stays private.** Their links, names and pictures are never in this
  repository (the private register in `cache/` holds them); public files name sets by their
  number only, and nothing of theirs is redistributed without their own permission.

## What was measured

Seti Astro Suite Pro 1.24.8's Dark Star (the AI4 mono model), run by `freetools.remove_stars`
after GraXpert's denoise, on 53 channel stacks from 17 shared collections
(`docs/research/free-tools-2026-11-23/confirmation-results.md`, "Step 2" and "Is it Dark Star,
or our blend?"). Those were measured **blended** (Dark Star's result used only on the stars
found, our code's job); Dark Star's own output was kept beside it and read afterwards.

- Blended, all 53 passed the faint-line rule (within 5 points of our own code): median 99.9%
  of the planted line kept, lowest 70.8% (ours: median 15.8%). Passing the rule is not keeping
  the line whole in every stack.
- Blended, a typical star kept 0.2% of its brightness (ours 1.1%); the brightest 20, 0.8%
  (ours 5.6%).
- In 7 stacks the worst tenth of stars was left whole or nearly. Every one is accounted for:

| Stack | Field | Stars left, ours (all, worst tenth) | Dark Star alone | Dark Star blended | Where the fault is |
|---|---|---|---|---|---|
| D74 "Ha" | Tarantula | 28%, 74% | **94%, 106%** | 100%, 101% | Dark Star's own output |
| D74 "OIII" | Tarantula | 10%, 63% | 13%, **107%** | 14%, 101% | Dark Star's own output |
| D78 "Ha" | M42 | 0.7%, 24% | 0.3%, **98%** | 0.2%, 100% | Dark Star's own output |
| D18 "Ha" | NGC 7822 | 0.8%, 29% | 0%, **101%** | 0%, 100% | Dark Star's own output |
| D31 L | M101 | 0.8%, 13% | 1.3%, 19% | 1.4%, **40%** | our blend (ours to fix, not this plan) |
| D31 B | M101 | not in the table | not in the table | worst tenth 40 to 65% | first job: read from the kept scores |
| D31 G | M101 | not in the table | not in the table | worst tenth 40 to 65% | first job: read from the kept scores |

So four stacks from three fields fail in Dark Star itself. **All four are colour-camera
(533MC and 2600MC) stacks split into channels**, through dual-band filters: their "Ha" and
"OIII" are a colour sensor's channels, not mono narrowband frames. Dark Star's mono model may
not have been trained on data like that, which is a question in itself. Worst-tenth figures
over 100% mean Dark Star's output there is brighter than its input. D74 also has edges with no
data (its field rotated between nights), which matters for the stretch decision below.

"Crowded fields" bundles several things (star density, nebula brightness, star width,
saturation, the stretch); separating them is part of the work.

**The missing denominator.** By the private register, **all 17 collections were taken with
colour sensors** (ZWO 533MC and 2600MC, an SV605CC, Nikon and Canon DSLRs; one, D44, not said).
None of the 53 stacks is native mono. So "all four failures are colour channels" explains
nothing yet: 49 colour-channel stacks passed. The dual-band collections are D07, D18, D37, D41,
D43, D49, D65, D74 and D78; the four failures come from three of those nine. The first job is
the full table from the kept scores, classified on **Dark Star alone**, not the blend:

| Input type | Passed | Failed | Total |
|---|---|---|---|
| Native mono narrowband | 0 | 0 | 0 (none in the 53) |
| Colour camera, dual-band, a channel | to count | 4 (3 targets) | to count |
| Colour camera, broadband, a channel | to count | 0 | to count |

counted by target as well as by stack, since a target's channels are not independent. The
camera question can only be asked with mono data added (set 9, below).

**Two kinds of failure, perhaps.** D74 "Ha" is close to a whole-image failure (94% left even
for a typical star). D78 and D18 remove typical stars almost perfectly (0.3%, 0%) and leave
only the worst tenth. These may be different mechanisms, and no single cause is required to
explain all of them. For each field, the stars it failed on are compared with the stars it
removed **in the same image**, which holds the camera, optics and processing fixed: local
background and its gradient, width and ellipticity, peak and total flux, distance to the
nearest star, saturation, distance to a tile edge, and the nebula's structure round each.
Residuals over 100% are checked to be extra star light, not a changed background or nebula
inside the aperture.

## What Dark Star's code does (read 29 November 2026)

From `src/setiastro/saspro/cosmicclarity_engines/darkstar_engine.py` and `cli.py` on the
suite's public repository (`setiastro/setiastrosuitepro`, GPL-3.0, commit `22b9e9f0c0514dc536d6e076c6b9681f1c40d39b` of 29 November 2026).
Releases have moved from 1.24.8 to **V2.1.1**: these lines are that commit's, which may differ from
the code measured. Every finding from the source names the commit it was read at.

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
| Minimum and median | The stretch decision and the stretch use the whole image's minimum | One very low pixel, or black edges with no data (D74), could move the decision without any change in the sky |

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
- GalSim (github.com/GalSim-developers/GalSim): established simulation of optical and
  atmospheric PSFs (Moffat, Airy, aberrations), photon and read noise, for the synthetic
  fields. Used only in the research folder, not added to TelescopeYoke.
- NIST's Engineering Statistics Handbook on choosing an experimental design, screening
  designs and fractional factorials (section 5.3): for the screening experiment.
- StarNet's tips and tricks and RC Astro's StarXTerminator release notes: both describe
  crowded fields, bright stars and fine nebula as known hard cases for AI star removal, and
  what scale and stretch do to them.

## The evidence: three streams

- **A. Synthetic fields**, with exact ground truth, made by GalSim to a written protocol:
  star profiles Gaussian, Moffat, Airy and measured from real stacks; random sub-pixel
  positions (a star centred on a pixel behaves differently from one between four, most of all
  near 2 px wide, the case the stacking research found hardest); ellipticity, coma and a PSF
  that varies across the field; extended halos; realistic brightness distributions; random and
  clustered crowding; physical saturation; smooth, filamentary and compact nebula; Poisson
  shot noise, read noise and the correlated noise stacking leaves; both over- and
  undersampled. **The development and validation generators differ**, not only in their random
  seed: validation uses PSF families, nebula structures, parameter combinations and measured
  profiles never used while developing.
  **What the right answer is.** The ideal starless image is not the noiseless nebula: Dark Star
  is not a denoiser and must not be marked down for leaving the noise. Each synthetic scene keeps
  the noiseless nebula, the noiseless stars, the combined noiseless scene, the noise realisation
  (with the stars' own shot noise apart), the observed input, a saturation mask, star footprint
  masks and a coverage mask. Saturated regions hold no unique answer and are scored and reported
  apart.
- **B. Real backgrounds with planted stars.** With B the real stack, S the planted stars and F
  Dark Star, the measure is D = F(B + S) - F(B). Inside the planted stars' footprints D is the
  planted light left behind **plus** any change to the nebula there, and the two can cancel (a
  star left over a darkened patch reads as clean). So D is scored as its signed sum, its
  absolute sum, its projection on the planted PSF (star-shaped leftovers), the difference
  outside the masks, and a local structural error; the synthetic stream, where the nebula is
  known, settles what B cannot; **outside them** it is what planting stars changed elsewhere, since
  Dark Star is not linear. The second is a direct measure of context: planting stars in one
  part of a tile changing the nebula in another shows context sensitivity; that the attention is
  the cause needs the replay test below.
- **C. Real, unmodified stacks**, for whether the findings hold on the sky.

No other star remover's output is used as ground truth. For the Tarantula, the Hubble
Tarantula Treasury Project's catalogue (MAST, HLSP "HTTP") is looked at as an outside record of
which features are stars, allowing for its far finer resolution, different filters and the
alignment.

**What data exists, and what can be had.** Finding data is its own workstream, run beside
Phases 0 and 1.

- *Already here:* the 17 shared collections (all now development data), AstrophotoMarket sets
  (development, and six frozen for confirmation, in the private register
  `cache/handover/dataset-register.md`), the owner's own sessions, and the cross-camera sets
  fetched on 26 November and still unopened.
- *Shared but not yet downloaded:* the community dataset forum the 17 came from has 82
  numbered sets in our private register, about 25 of them downloaded, and only 207 of its
  roughly 650 threads have been read. Those read already include crowded and bright-nebula
  fields of exactly the kind needed: a second Tarantula of 37 hours in **mono** SHO (3 nm, a
  2600MM at 700 mm, from D74's imager: the failing field through a mono camera, an association
  worth having, though it does not separate "colour channels" from "crowded field" alone: the
  optics, focal length, pixel scale, filters, integration, stacking and coverage all differ too), a wide 250 mm Tarantula, the Lagoon and Trifid, the
  Prawn (IC 4628), M16 (four threads), M17 (three), M20, the Lobster (NGC 6357), the Fighting
  Dragons (NGC 6188), the Keyhole and Gem Cluster (NGC 3293, by Carina), the Cygnus Wall, the
  Monkey Head, the Heart and Soul, the Cave and the Running Chicken. So the 20 to 30 unseen
  targets the review asked for look obtainable from the forum alone, without asking anyone new.
- *Public:* ESO's and MAST's archives (calibrated professional images; the Hubble Tarantula
  Treasury catalogue as a reference for which features are stars), Telescope Live (paid),
  free example sets offered by imagers (one of Carina in narrowband), and sample data under
  CC BY 4.0, which could be redistributed with the evidence. Not yet checked one by one.
- **Domain.** Dark Star is made for amateur astrophotographs. Professional data (Hubble, JWST,
  ESO) is a separate stream: a failure there is reported as outside its domain, never as a
  defect.

The register gains, for each set: target and coordinates, source (private), telescope and
camera, filters and exposure, pixel scale and measured star width, whether it is truly linear,
its calibration and stacking, format and size, whether it may be redistributed (only when its
owner says so or its licence does; otherwise never), overlap with sets already used, and its
role (development, validation, external). Roles are given from a set's listing alone, before
any pixel is read, as for the frozen sets already chosen. A target already used in development
(the Tarantula, M42, NGC 7822, M101) is never an unseen target, whatever camera took it. A
pilot on development data decides the numbers.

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

**Primary and secondary.** Three primary endpoints, fixed before validation: the star light
left in the difficult cases; non-stellar structure kept (planted lines, knots, the synthetic
truth); and non-inferiority on the fields that already passed. Everything else is secondary or
a diagnostic, and is reported as such.

**The measures are checked first**, with deliberately bad "removers": the image returned
unchanged (must fail star removal), a black image (must fail nebula kept), a heavy blur (must
fail fine detail), filaments added (must fail false structure), stars removed with tile seams
added (must fail seams). If any of these passes, the measures are fixed before Dark Star is run.
**And with good results of known size**, to check the measures are calibrated, not only
discriminating: the exact synthetic starless image (best possible score); known 1%, 5% and 20%
star residue (read back as about 1%, 5%, 20%); a known 5% loss of nebula; a known background
offset; a known seam. And defects combined so that they could cancel (stars left beside
star-shaped holes): the measures must catch both.

**Statistics.** Paired comparisons (old against new on the same data), with confidence
intervals from resampling whole targets. Stars, pixels and channels of one target are not
independent observations. With few targets, each target's paired result is shown as well, since
a bootstrap over a handful of fields is itself unstable. Non-inferiority means the interval sits
inside a margin fixed in advance; "no significant loss" is not enough. "No severe artefacts were
seen" is said of the sample, never as "it cannot make them". Distributions are reported, not
only averages, and every result is reported.

**Fixed in advance:** which inputs are eligible and which are outside Dark Star's domain; what a
failed run is (a crash or an invalid output counts as a failure, it never drops out of the
figures); how missing measurements are handled; whether saturated stars count in each measure;
how overlapping star apertures and masks are treated.

## Order of work

The phases below are the full programme; the order of work follows the evidence, and the
sophistication follows the problem. If D74 turns out to be black edges tipping the stretch,
the attention study is not run to complete the plan.

1. **The baseline**: all seven stacks, the 53-stack table above, the 1.24.8 environment.
2. **Cheap, high-value checks**: black edges, one low pixel, forced stretch branches, the exact
   inverse (Phase 2 items 1 to 3, and D74's variants below).
3. **The camera question**: set 9's mono Tarantula, colour-channel stacks that passed as
   controls, and a controlled Bayer experiment (below).
4. **Where removal fails**: the instrumented stages of Phase 1.
5. **A minimal benchmark**, its measures checked by the controls above.
6. **Then as the evidence says**: precision, tile context, attention, the screening.
7. **Freeze and validate** on the reserved data, and publish every outcome.

The data search, the reading and the records start alongside step 1.

**D74's uncovered edges, first.** The stretch decision is median minus minimum of the whole
image against 0.125. Black uncovered pixels lower the minimum (one is enough) and, when there
are many, the median too, so the two can push the decision opposite ways. Development-only
variants of D74, all scored on the same covered region:

| Variant | Change |
|---|---|
| A | unchanged |
| B | cropped to the fully covered region (moves the tiles too, so not decisive alone) |
| C | same size, uncovered pixels replaced by representative background |
| D | uncovered pixels left out of the stretch statistics only |
| E | stretch forced on |
| F | stretch forced off |
| G | black borders added to a field that passed |
| H | one very low pixel added to a field that passed |

and the uncovered fraction varied step by step. If this is the cause, the fix may be a few
lines (statistics over covered pixels only) and helps everyone whose stacks have ragged edges.

**The camera question, controlled.** From set 9's mono stacks: sample a reference through a
simulated Bayer pattern, rebuild it with documented demosaicing methods, take the channel out,
match its scale, resolution and noise to the mono original, and run Dark Star on both. It cannot
copy a real colour camera's spectral response, but it isolates sampling and reconstruction. A
reproducible effect there would matter to every one-shot-colour user.

**Interactions to keep unaliased** in the screening, once the cheap results are in (its matrix
is reviewed when made): camera type with star width; camera type with noise structure; nebula
brightness with the stretch branch; uncovered fraction with the stretch branch; star contrast
with precision; star density with tile context; image scale with saturation.

## The programme

Each phase has an exit, and every step goes into the ledger. Each experiment has an
identifier (such as `DS-P2-STRETCH-001`) and a machine-readable record: its hypothesis, data
set, code and model versions and hashes, seed, parameters and status.

**Phase 0: reproduce, with provenance.** Reproduce the original failure with 1.24.8 itself (the
same installation, weights and inputs), outside TelescopeYoke too (the suite's own application
and command line), and check that our wrapper, the FITS writing and our stretch are not the
cause, through a matrix of input formats: BSCALE and BZERO, integer against float encodings of
the same data, byte order, negative backgrounds, saturated and hot pixels, NaN and masks,
clipped against kept range, one very low pixel added, black uncovered edges against the same
pixels with full coverage, FITS against TIFF, and 2-D, one-channel and three-channel mono.
The minimum-pixel and black-edge cases come first: they are cheap and could explain more than
crowded fields. Record SHA-256 of the weights, inputs, source revision and packages, and PyTorch, CUDA,
cuDNN, driver, GPU, precision, batch size and every parameter. Repeat with V2.1.1 and see
whether the weights changed; where possible, separate a code change from a weights change.
A result that now passes is not proof of an upstream fix until the change responsible is found.
*Exit:* the failure reproduced, or an explanation of why it cannot be.

Phase 0 also records the path actually taken, not the flags given: the device, tensor types,
autocast, the tile size used (after any cap), the batch size, and any fallback. GPU results may
not be byte-identical across hardware and libraries, so numerical tolerances are set, and what
must reproduce is the scientific conclusion.

**Phase 1: instrument.** On a fork of the suite, save the floating-point arrays and their
statistics at each stage: the FITS input, our stretch, Dark Star's input conversion, its
stretch decision, the exact model input tensors, the raw model outputs, the stitched output,
the inverse stretch and the final starless image. *Exit:* the stage where the stars first
survive.

The instrumented fork is first shown to give the same output as the unmodified code, within
those tolerances, before its intermediate arrays are trusted.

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
5. *Tile context*, in four parts, the stretch bypassed so only context changes: (a) a fixed
   central region (star, surroundings and noise identical in every run); (b) only distant
   nebula changed; (c) only distant star density changed; (d) the change moved closer and
   further, to find how far away it still affects the centre. If context matters, instrument
   the channel-attention layers and record their values, then replay a reference run's values
   in a context-changed run: if replaying removes the effect, that is evidence that the
   tile-wide averaging is the mechanism, not just that tile size matters. A diagnostic, not a
   fix. Then tile size, overlap, origin and padding.
6. *The field's properties*: a screening experiment on streams A and B across star density,
   star contrast, star width (1.5, 2, 3, 4, 6, 8 px), nebula brightness, nebula structure,
   noise, saturation, stretch, tile context and image scale, as a two-level fractional
   factorial (NIST), chosen so that the effects the hypotheses need are not aliased with each
   other (density against a brightness-contrast interaction, for example); then the effects
   that matter are resolved in follow-up designs. The design matrix, run order (randomised),
   factor definitions and alias structure are kept in the ledger. Also: the mono Tarantula
   against D74's colour channels, to separate colour-sensor data from a crowded field. The
   result is a failure envelope: the conditions under which removal fails.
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
validation.** Two levels, reported separately:

- *An improvement*: at least half less residual star light on the failing cases, with the
  fields that already passed non-inferior within the fixed margin.
- *A fix*: an acceptable level in absolute terms as well. Starting proposals, to be justified by
  how reliable the measures are and by what Dark Star already does on easy fields: typical star
  1% or less left, 90th percentile 10% or less, at most 1% of stars keeping over half their
  light, faint structure 95% or more kept where it can be measured.

And for both: synthetic reconstruction no worse; no systematic loss of compact knots;
background bias within a stated tolerance; no new severe artefacts seen; run time ideally no
more than 20% longer; finite output. A candidate that improves the failure but misses the
absolute levels is reported as an improvement, never as a fix.

**How the result is aggregated**, fixed before validation, so one dramatic recovery cannot hide
losses elsewhere: an aggregate primary improvement; a limit on how much worse any one target may
get; a separate catastrophic-failure rule (any target made unusable fails the candidate); and a
non-inferiority margin for structure kept. A candidate that takes two fields from 100% and 80%
to 10% while taking two others from 40% and 20% to 60% and 40% fails the per-target limit,
however good its average. The levels for residue and structure are set separately for synthetic,
planted and natural data, whose truth and uncertainty differ.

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
benchmark: built there, used here. Both use one interface from the start: a standard data set
(images, truth, PSFs, masks, metadata), an adapter per tool that turns its own input and output
(its stretch, range, format) into the common linear domain, and one scoring engine. Each tool's
default settings and its tuned settings are reported separately, so a tuned Dark Star is never
compared with an untuned rival. Two write-ups may follow, the Dark Star investigation and the
benchmark method, with no claim of novelty before a literature search for each. A Zenodo deposit is the owner's choice.

## Review gates

Seven independent reviews of the committed evidence, at milestones, not after each experiment.
Work goes on between gates; it does not pass a gate until the owner has had its evidence reviewed
and said to go on. Gates may be merged when the evidence allows (a simple cause may make 3 and 4
one review).

| Gate | After | What is reviewed | It decides |
|---|---|---|---|
| 1 | Phase 0, baseline | versions and weights; all 53 measurements and all seven failures, raw and blended; the camera-type table; reproduction outside TelescopeYoke; the first coverage and normalisation checks | the problem is real and correctly described |
| 2 | Phase 1, readiness | instrumentation neutrality; intermediate outputs; the scoring's maths; positive and negative controls; the synthetic data's realism; the data split; the statistical design | the measurements show what is happening |
| 3 | Phase 2, cause | the stretch, inverse, coverage and minimum-pixel results; colour against mono; precision; context and attention where run; contradictory evidence and other explanations | whether the evidence supports the cause |
| 4 | Phase 3, freeze | the actual code change; candidates that worked and did not; development results; overhead; the regression tests; the frozen criteria; the held-out data still untouched | whether validation may run |
| 5 | Phase 4, validation | every held-out result, per target; the statistics; regressions; structure kept; failure rates; the frozen criteria | a fix, an improvement or a failure |
| 6 | Phase 5, reproduction | the clean-environment run; code and dependencies; manifests and checksums; instructions; the minimal reproducer; licences and contributors' privacy; the benchmark's portability | someone outside can verify it |
| 7 | Phase 6, release | the report, reading and novelty claims; every figure; the conclusions' strength; the patch, its tests and the pull request's wording; the evidence deposit | ready to release (still the owner's go) |

**For each gate**, committed and pushed: the commit, the gate number, the experiment ledger, raw
measurements, analysis scripts, any source changes, negative and contradictory results,
deviations from this plan, conclusions with their evidence, open questions and the next steps.
The reviewer reads the files, not a summary.

**Findings are graded:** critical (invalidates the work or its integrity: stop), major (must be
dealt with before the next gate), minor (to correct, does not hold up progress), observation (a
possible improvement or opening).

**An unscheduled review is asked for at once** after: a possibly new scientific finding; an
unexpectedly large improvement; evidence against an established conclusion; any change to this
plan; a suspected flaw in the measures; any accidental sight of held-out results; a proposal to
drop an important line of work; or a proposal to change Dark Star's network. A promising line is
not dropped because its first experiments fail, nor kept going when the evidence is against it.

## What goes to the author

Besides the full evidence: **a minimal public reproducer**, one small FITS image (ours or
synthetic, freely redistributable), the exact configuration, the suite's commit, the model's
identifier and hash, and one command that shows the failure, needing neither TelescopeYoke nor
any private data. Beside it a public validation set of licensed images and synthetic scenes; the
contributors' data stays private, with its provenance kept privately. Public logs, FITS headers,
paths, figures and metadata are checked before release so that none identifies a contributor.

## Records

Built in Phase 0, not at the end. In `docs/research/darkstar-2026-11/`: `README.md`,
`PROTOCOL.md` (this plan, versioned), `LITERATURE.md`, `HYPOTHESES.md`,
`ACCEPTANCE-CRITERIA.md`, `DEVIATIONS.md`; `manifests/` (development, validation, models,
environment, by set number only, the private details staying in `cache/`); `experiments/` by
phase; `benchmark/` (generators, metrics, adapters, tests); `results/`, `figures/`,
`reproduction/`, `REPORT.md` and `SHA256SUMS.txt`.

Large arrays and the contributors' data stay out of git, on the desktop, with their manifests
and hashes in the repository. A hash only says a file is the same; it does not make a lost file
reproducible, so any array that is essential evidence is either kept or can be made again
exactly from kept inputs and code.

## Data search, started 29 November 2026

At the owner's go: the dataset forum's remaining threads are being read (a script in the owner's
browser, text only), and set 9, the 37-hour mono SHO Tarantula, is downloading to the desktop.
New sets are added to the private register with their roles chosen from their listings alone.

## What it needs

The desktop's GPU, where the research ran Dark Star (the 1.24.8 install is not yet checked);
the stacks kept for the research; the forum's crowded fields downloaded for validation (see
"What data exists"); no clear sky. Phases 0 and 1 and the data search are a few days; the
synthetic suite and the screening are the large part.
