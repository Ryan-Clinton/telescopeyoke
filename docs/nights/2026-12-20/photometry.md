# One star's brightness by Photutils: Tabby's kept L nights (20 December 2026)

Question: does `photometry.py` (Photutils, each calibrated frame by itself, one
fixed set of comparison stars) give the same brightness on different nights?

**Answer: to about 0.02 mag, not better.** A first pass the same morning had three
nights within 2.5 mmag; that was luck, and does not stand (below).

`./photometry.py frames/Tabby/SESSION --star Tabby`, on every frame taken. The
comparison stars were chosen on 22 November (8, and 8 check stars apart from them)
and used for all five nights, measured in the order 22, 28, 21 November, 5, 16 December.

| Night | Good points | Level in L | Star width, px | Check stars wandered within the night, mag | Check stars, night to night: together / against each other, mag | Judged |
|---|---:|---:|---:|---:|---:|---|
| 22 Nov | 95 of 97, 4 s, gain 1500 | 11.7614 | 6.2 | 0.017 | the first | good |
| 28 Nov | 92 of 92, 4 s, gain 1500 | 11.7806 | 6.3 | 0.009 | +0.009 / 0.019 | good |
| 21 Nov | 92 of 95, 4 s, gain 1500 | 11.7609 | 6.1 | 0.022 | -0.010 / 0.005 | doubtful: wandered more than 0.020 |
| 5 Dec | 62 of 62, 4 s, gain 1500 | 11.7548 | 9.6 | 0.013 | -0.002 / 0.025 | doubtful: check stars disagree by more than 0.020 |
| 16 Dec | 34 of 34, 16 s, gain 400 | 11.7797 | 7.8 | 0.005 | not compared | doubtful: flat of another gain, and other settings than the series |

- The two good nights differ by 19 mmag, and the check stars moved against each other by 19 mmag between
  the same two nights. One star's level is worth about that from night to night here.
- On these nights a fade of Tabby's star under about 0.10 mag could not have been told from none, by the
  program's own figure (3 times the whole error, the wander and both night-to-night figures in it).

## The first pass, and why it does not stand

It measured the 78 frames the quality pass keeps for a picture (53 on 5 December), with another set of comparison
stars chosen from the same night. Levels: 21 November 11.7272, 22 November 11.7247, 28 November 11.7261. It judged only
the check stars' common shift. Their shifts one by one, 21 against 22 November, ran from -18 to +30 mmag, so the agreement
to 2.5 mmag was chance. Both passes' differences are far under the 70 mmag of the old way's kept figures.

## Limits

- One field, one star of G 11.8, two good nights. Nothing yet on a star asked for, on a fade, or through a
  meridian swing.
- The cause of the 19 mmag is not established. Not ruled out: the flat (the star fell on different parts of the sensor
  each night), and the comparison stars themselves.
- The errors use the sensor's published electrons a count, not a measured figure, and are widened to what
  the check stars really scatter. The magnitudes are L on Gaia G's scale, not a standard band.
- The level is this measurement's own scale: not to be mixed with `starwatch.py`'s, nor with the first pass's.
