# Tabby's star: the four L nights measured again, independently (8 December 2026)

Question: is the kept 21 November L level (0.070 mag fainter than 22
November, 0.059 fainter than 28 November) in the frames, or in the
measurement?

## How

1. `starwatch.py --aperture` (commits 3e509c8, fa1b083), as run at 15:20 UT:
   `frames/Tabby/aperture.json`.
2. A second, independent reduction of the same kept frames with Photutils
   3.1.1 (not a project dependency; run from a scratch environment):
   the same fixed ensemble (8 comparison, 8 check stars, G 11.44-12.07),
   each star centred by its own 2D Gaussian after an S/N test, FWHM by
   Gaussian fit, fixed apertures of 5-26 px, sky in a 32-48 px annulus,
   batches of ten frames. Flat-fielded with the newest L flat (v4, 6 Dec)
   less the 0.7756 s dark, because the matching 0.788 s flat-dark does
   not exist (below); also run without a flat, which moved no night-to-night
   difference by more than 5 mmag.

## Results

Tabby against the ensemble, change from 21 November, mmag (check stars'
median change in brackets):

| Night | FWHM px | r 5 | r 9 | r 14 | r 18 | r 22 | starwatch --aperture | kept |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 22 Nov | 6.2 | +2 (-4) | -4 (-4) | -11 (-1) | -11 (-4) | -10 (0) | -6 | -70 |
| 28 Nov | 6.4 | +53 (+13) | +15 (-1) | -1 (-6) | -3 (-5) | -5 (-7) | +2 | -59 |
| 5 Dec | 11.4 | +112 (+13) | +50 (-5) | +22 (+9) | +7 (+5) | -14 (+3) | +167 | -76 |

Batch scatter within a night: 6-15 mmag for Tabby, 7-14 for the check stars.

- **The 21-22-28 November L nights agree within about 11 mmag** once the
  aperture holds all of the star (14 px and up at 6 px FWHM), and so do the
  check stars. The kept 21 November level is 60-70 mmag away from what
  both independent reductions find in its frames.
- **Small apertures are not safe here**: below about 2 FWHM, Tabby moves
  by up to 53 mmag (28 Nov) while the check stars move 13. Tabby's star
  image was about 5% wider than the ensemble's on 28 November and
  5 December (Gaussian fits on each night's first frame: 1.047 and 1.038;
  0.996 and 0.982 on 21 and 22 November): the PSF varies across the field.
  Each star's own centre against one field shift differs by 0.6-1.3 px:
  not the cause.
- **5 December cannot be judged**: FWHM 10-17 px; Tabby has not settled
  even at 22 px. starwatch's row for it (+167 mmag, a comparison peak of
  4094 ADU, FWHM 19.6) is wrong: Photutils finds no star above 457 ADU
  there.
- **starwatch --aperture's star widths were about 1.5 times too large**
  (9-10 px against 6.2-6.4 px fitted): its widths came from every positive
  pixel in the box, noise included. Its 1.6-FWHM aperture was therefore
  15-16 px, which happens to be in the settled range, so its November
  answer stands. Its centroid also accepted a pure-noise patch as a star.

## The likely cause

The kept 21 November record (`frames/Tabby/20261121-190458/variables-10.json`)
was made on 21 November at 19:37 UT, from commit 4d1a5775, before f266206
(24 November) stopped hot-pixel cleaning cutting star cores (it cost stars
11-23% in a tight aperture, by brightness). 22 and 28 November were
measured again on 2 December with the fixed code; 21 November never was,
and its record has no fingerprint. So the 21 November figure is most likely
a stale measurement made with the core-cutting bug. Not yet proven: it is
confirmed by measuring 21 November again with today's pipeline, which is
refused until the L flat has its flat-dark.

## Calibration found missing

The newest L flat (v4, 6 December, 0.788 s) has no flat-dark. With it
missing, `stacking` applies **no flat at all**, and every Tabby L night is
now refused for science (`require_frames`). starwatch --aperture called the
calibration without that check, so its results were not flat-fielded.
Remedy: `./calibrate.py dark --exposure 0.788481 --gain 1500`, cap on.

## Limits

Four nights, one band. Night-to-night agreement of about 10 mmag, not the
4 mmag a 1.1% transit needs. The same calibration masters are shared by
both reductions.
