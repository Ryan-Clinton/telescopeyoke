# Phase 1: instrumenting Dark Star

Written 30 November 2026, before any instrumented run.

## What the instrument is

`instrument.py` runs in the suite's own Python. It wraps (does not edit) these functions of the
installed engine, `setiastro/saspro/cosmicclarity_engines/darkstar_engine.py`, then calls the
suite's own command line, `setiastro.saspro.cli.main(["darkstar", "-i", IN, "-o", OUT, "--gpu"])`.
Each wrapper calls the original with the same arguments and returns its result unchanged; it only
copies what passes through:

| Stage | Captured at | Kept |
|---|---|---|
| Engine input (after the 64 px reflect pad) | `_darkstar_impl` arguments | array, parameters as used (tile size after any cap) |
| Stretch decision | the same input | min, median minus min, the branch |
| Internal stretch | `stretch_image_mono` in and out | the stretched array, its min and median |
| Model input tiles | `_infer_tiles_rgb_batched` in | each tile's first channel, its position |
| Raw model output | the same, out | each tile's first channel |
| Inference path | inside the same | device, dtype of the tensor sent, whether autocast was entered, each batch size used |
| Stitched | `stitch_chunks_soft_blend` out | array |
| Inverse stretch | `unstretch_image_mono` in and out | array, the median it built the inverse from |
| Final | the output FITS | array |

Peak GPU memory (`torch.cuda.max_memory_allocated`) and the time are kept per run.

## Neutrality, declared now

On the 17 frozen inputs of Phase 0, the instrumented run is compared with that input's
`frozen-v1248.json` run (unmodified 1.24.8, same machine):

- **Pass:** the output array's SHA-256 is equal, or the largest absolute pixel difference is at
  most 1e-6 and every star and dark-patch measure is equal at its recorded precision.
- **Fail:** anything else. Then no intermediate array is used as evidence until the difference
  is explained.
- The device, autocast state, tensor type and batch size recorded must be CUDA, not entered,
  float32 and 8 (the code's values for this GPU); any other is reported.
- Time and peak memory are reported, not judged.

## Harness rules

Every run, instrumented or not, goes through `dsresearch.py`: a new folder named by a UUID, the
frozen input's hash checked before and after, a time limit (30 minutes), the child's own
environment recorded, return code 0 and a new, finite, float output of the right shape required,
any exception in reading or scoring recorded as a failed run (never dropped), and one record per
run written once and never overwritten, with its full log, into `records/` here.

## Amendment, 30 November 2026, after the first instrumented run (D29 "L")

That run passed neutrality (output SHA-256 equal to Phase 0's) and showed that the command line
does not take the engine's mono path for a mono FITS: `cosmicclarity_headless._to_rgb01` repeats
the plane into three identical channels (both releases), so the engine takes its colour branch
with the default `hybrid_luma_color` path. The luminance goes through the mono model, the three
channels through the colour model, and the two are recombined (`_recombine_luminance_linear_scale`);
the stretch is the unlinked RGB one. From its code (not run), the suite's graphical tool keeps a mono image 2-D and so
takes the mono path. The instrument now also wraps `stretch_image_unlinked_rgb`,
`unstretch_image_unlinked_rgb`, `_run_channel_chunked`, `_run_rgb_chunked_with_model` and
`_recombine_luminance_linear_scale`, numbers each capture by call (the hybrid path tiles twice),
keeps the first channel of three-channel arrays and records how far the channels differ. The
neutrality rule is unchanged. The first run's arrays were not kept (the first version's capture
missed these stages); its record stands.

## Star test, fixed 30 November 2026 before it is run on the other 71 stacks

Chosen on the 17 stacks (after seeing their stamps), and now fixed: an object in the catalogue is
**star-like** when its FWHM (find_stars) is at most 1.5 times the median FWHM of the field's 50
tallest valid objects. It is checked on the other 71 development stacks, which played no part
in choosing it. Predictions, written before those runs:

1. In every one of the 71, star-like objects are removed: their 90th percentile left is at most
   10% (the 25 November rule's margin). A stack over it is reported by name and looked at.
2. Wider objects carry the residue: where a stack's worst tenth over all objects is above 50%,
   the wider objects' median left is above 50%.
3. Frames with no dark sky have more wide objects: the wide share is higher where the input
   minimum is 0.045 or more than where it is below.

The frozen confirmation sets (the register's six, chosen 26 November) are not opened for this.

## Planted stars on real fields (30 November 2026, before the second version is run)

The first version (Gaussians as wide as the finder's FWHM) is rejected: its controls failed (D29
"L" keeps 90% of planted stars where its real stars are removed to 1%), so its stars were not
believable. Its records stay. Second version: the planted shape is the median of 10 or more of
the field's own isolated, unsaturated, star-like objects (ring-subtracted, peak-normalised 31 px
cutouts). **Rule:** a field is accepted only if its planted stars of height 0.25 are left at a
median of 10% or less, and the results are read only if both controls, D29 "L" and IC 1848, are
accepted. Others are reported as not accepted. Results: share of stars over half left, by height
and by local sky third.

## Corrections after the Gate 2 review (30 November 2026, before these runs)

- **Second synthetic scenes** (`synth2.py`): every part saved, residue by projection on the exact
  part; controls read first (`synth2-controls.json`, made before any Dark Star run on them).
- **Planted stars, third measure** (`starplant3.py`): the existing second-version outputs, read
  again by projection on the exact clipped injection, with signed and absolute error, per source.
  The height-0.25 rule stays a check of the injection; no field is dropped from the report.
- **Paths** (`paths.py`): variants A hybrid default, B mono_per_channel, C colour_only, all by the
  command line, D the engine called on a true 2-D array. Same frozen files, same weights. E, the
  graphical tool, is not run. Equivalence of B and D is measured, not assumed. Development only;
  no variant is chosen as better before the result is read whole.
- **Filaments by noise** (`linesnr.py`): noise from a high-pass residual, heights 3, 10 and 30 of it.
- **Full tensors** (TY_FULL=1 in `instrument.py`): shape, dtype, device and SHA-256 of every
  channel in and out of each forward pass, model weights' SHA-256.
