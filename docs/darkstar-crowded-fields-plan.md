# Dark Star in crowded fields: a research plan

Status: **a plan, nothing run, nothing sent.** Written 29 November 2026, revised twice the same day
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
- **B. Real backgrounds with planted stars.** With B the real stack, S the planted stars and F
  Dark Star, the measure is D = F(B + S) - F(B). Inside the planted stars' footprints D is the
  planted light left behind; **outside them** it is what planting stars changed elsewhere, since
  Dark Star is not linear. The second is a direct measure of context: planting stars in one
  part of a tile changing the nebula in another is evidence for the tile-wide attention question.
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
  2600MM at 700 mm, from D74's imager: the failing field through a mono camera, which separates
  "colour channels" from "crowded field"), a wide 250 mm Tarantula, the Lagoon and Trifid, the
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

## What it needs

The desktop's GPU, where the research ran Dark Star (the 1.24.8 install is not yet checked);
the stacks kept for the research; the forum's crowded fields downloaded for validation (see
"What data exists"); no clear sky. Phases 0 and 1 and the data search are a few days; the
synthetic suite and the screening are the large part.
