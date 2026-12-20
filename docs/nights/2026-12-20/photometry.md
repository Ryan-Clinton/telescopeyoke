# One star's brightness by Photutils: Tabby's kept L nights (20 December 2026)

Question: does `photometry.py` (Photutils, each calibrated frame by itself, one
fixed set of comparison stars) give the same brightness on different nights?

`./photometry.py frames/Tabby/SESSION --star Tabby`, on frames already kept. The
comparison stars were chosen on 22 November (8, and 8 check stars apart from them)
and used for all five nights.

| Night | Frames | Level in L | Star width, px | Aperture, px | Check stars wandered, mag | Judged |
|---|---:|---:|---:|---:|---:|---|
| 21 Nov | 78 x 4 s, gain 1500 | 11.7272 | 6.0 | 16 | 0.018 | good |
| 22 Nov | 78 x 4 s, gain 1500 | 11.7247 | 6.1 | 18 | 0.015 | good |
| 28 Nov | 78 x 4 s, gain 1500 | 11.7261 | 6.2 | 16 | 0.010 | good |
| 5 Dec | 53 x 4 s, gain 1500 | 11.6872 | 9.6 | 26 | 0.012 | doubtful: the check stars stand 0.032 mag from the other nights |
| 16 Dec | 34 x 16 s, gain 400 | 11.7224 | 7.8 | 22 | 0.003 | doubtful: its flat was taken at another gain |

- The three good nights agree within 2.5 mmag. The kept figures of the old way differed by 70 mmag,
  the 8 December check by about 11.
- 5 December, which the 8 December check said could not be judged, is marked doubtful by the check stars alone.
- "Wandered" is the median check star's scatter, averaged by ten frames.

## Limits

- Three nights, one field, one star of G 11.8. Nothing yet on a star asked for, on a fade, or through a
  meridian swing.
- 2.5 mmag between three nights is not a measured precision: the check stars wandered 10 to 18 mmag within them.
- The errors use the sensor's published electrons a count, not a measured figure, and are widened to what
  the check stars really scatter. The magnitudes are L on Gaia G's scale, not a standard band.
- The level is the new measurement's own scale: not to be mixed with `starwatch.py`'s.
