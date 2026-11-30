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
