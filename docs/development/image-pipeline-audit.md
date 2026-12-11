# Tricks in other people's pipelines that picture.py does not use

> **Superseded on 11 December 2026.** Pictures are made with Siril's own documented workflow (`docs/picture-workflow.md`); the custom processing this page plans or measures was removed. Kept as history.

10 December 2026. The source code of the projects in `image-pipeline-benchmark.md` was cloned to
`~/telescopeyoke-ref/` on the laptop and read. This adds Siril's script repository
(free-astro/siril-scripts, with the VeraLux scripts and NarrowbandNormalization). None of it was
run. Each item says where it comes from, what it does, and how it compares with `picture.py`
today. The test column says how it goes into the benchmark on the kept stacks.

## Checked first, and fine

- **Calibration orientation.** autoSiril has an option to flip calibration masters vertically,
  because software disagrees on FITS row order. `picture.py` writes its masters with astropy and
  Siril reads the lights. Checked on IC 405 (a 120 s Ha light against its master dark): the
  light's median is 924 ADU above its 91 ADU background at the dark's 300 hottest pixels, and 0
  at the same pixels with the rows flipped. The masters are the right way up.

## Stacking

| # | Trick | Where | picture.py now | Test |
|---|---|---|---|---|
| S1 | **The rejection type named.** `stack ... rej w 3 3` (winsorized sigma) | autoSiril's default `rej w 3 3`; astrolab uses winsorized across nights when there are enough | `rej 3 3` with no type. Siril's help doesn't say what that falls back to, so it is unknown | Stack one filter with `w` and with `g` (GESD) and compare noise (`bgnoise`) and stars |
| S2 | **Each frame's gradient removed before stacking** (`seqsubsky`, RBF) | autoSiril's default (`pre_stack_subsky_method = RBF`) | None; levels are matched with `-overlap_norm`, which runs on one core (1.7 h for 122 frames) | NGC 2174's Ha: seqsubsky then a plain `-maximize` stack, against today's stack. If the steps between sessions are gone, `-overlap_norm` may not be needed, saving hours |
| S3 | **`-fastnorm`** (faster level estimators than IKSS) | autoSiril, always | Not used | Time and noise on one filter |
| S4 | **Stack each night, then combine the nights' stacks** (winsorized across nights, `-weight`) | astrolab `combine_stacks` | One stack of every frame across nights | An alternative to S2 for sessions framed differently |
| S5 | **One stack per exposure length, combined afterwards** | autoSiril (stacks per filter and exposure; `hdr.py` combines) | 16 s and 300 s frames stacked together with addscale and noise weights | NGC 281 (16 s and 300 s Ha) is the test case |

## Combining the filters

| # | Trick | Where | picture.py now | Test |
|---|---|---|---|---|
| C1 | **Narrowband balance by background-level pixels only:** `linear_match OIII Ha 0 0.20` after `subsky` on each filter | autoSiril | Each filter stretched on its own | Plan step 2a |
| C2 | **Alchemy's normalisation:** shift each weak filter so its median matches Ha, then scale it about that median by (99.5th percentile − median) of Ha over its own. This is a deliberate OIII and SII boost to Ha strength, for a balanced HOO/SHO palette; it is about 20 lines (`linear_fit_channels`) | VeraLux Alchemy (GPL; a PyQt GUI, so not headless; autoSiril has headless VeraLux ports) | No boost; the OIII is as weak as it was recorded | Do it with Siril's `stat` and `pm` on the kept stacks. Note the median background has the fault found on IC 405, where the nebula fills the frame |
| C3 | **The sky picked automatically for neutralisation:** pixels with brightness below the 25th percentile + 3 × background noise (photutils Background2D), then each channel's median there | Muphrid `analyze._background_channel_medians` | Not done: on 10 December I picked a darkest box and it chose an edge, then faint nebula | Use it for the background match after combining, and as the measure of sky neutrality on the comparison sheets |
| C4 | **NarrowbandNormalization** (Blanshan and Cranfield's method, ported to Siril): on stretched data, per-filter black point and boost, and the palette's lightness taken from Ha | siril-scripts `processing/NarrowbandNormalization.py` | — | A second published option for step 2 |
| C5 | **Background neutralisation after the stretch:** split, `linear_match` G and B to R over background values only (0-0.25), recombine | autoSiril `neutralize_rgb_background` | — | Part of C1. On 10 December it went wrong with a plain autostretch (slope 0.03); it needs autoSiril's own stretch |

## Stars, detail, finish

| # | Trick | Where | picture.py now | Test |
|---|---|---|---|---|
| F1 | **StarNet on the linear image** (`starnet -stretch`), stars put back by a weighted composer | autoSiril (`starnet_stretch`, VeraLux StarComposer) | StarNet on each stretched filter; stars from the Ha, screen-blended | Compare star colour and halo on IC 405 (the bright star's halo) |
| F2 | **Deconvolution** (Siril `rl`, PSF from the stars, 10 iterations, TV regularisation) before the stretch | autoSiril (on by default) | None | Star size (FWHM) and fine filaments, with and without |
| F3 | **`rmgreen` after the stretch** (0.5-0.7) | astro_pipeline_lab nebula scripts | None (the Monkey Head came out green) | The Monkey Head only; check the OIII is kept |
| F4 | **Saturation by a small set amount** (0.25) | autoSiril | `satu 0.6` | By looking, on all four |

## Checking the picture (for the regression check, plan step 5)

| # | Check | Where |
|---|---|---|
| Q1 | Hard gates: fewer stars than a floor (Siril `findstar` on the 16-bit master, not the JPEG); core blown (over 1% of the object saturated); dimensions; orientation against the reference (flipped or rotated) | Photon Finish `qa.score` |
| Q2 | Background flatness and gradient from a Background2D model; noise by wavelets; clipping at both ends; per-quadrant background | Muphrid `analyze.py` |
| Q3 | Where the stacking border is (`measure_border`) | Photon Finish `measure.py` |

## What this changes in the plan (`image-pipeline-benchmark.md`)

1. Step 2 (the narrowband methods) gets C1 to C5. C3, Muphrid's sky mask, replaces the darkest-box
   rule I tried on 10 December.
2. A stacking step joins the benchmark: S1 to S3 on one filter of NGC 2174, from its calibrated
   frames. S2 could remove both the hours of single-core `-overlap_norm` and the level steps
   between sessions.
3. Step 5's regression check takes Q1 to Q3 as its measurements, beside looking at the sheets.
4. F1 to F4 are tried last, one at a time, on all four targets.
