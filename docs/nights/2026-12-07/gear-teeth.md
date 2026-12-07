# Counting the lower brass gear's teeth from the 4 December video (7 December 2026)

Question: the Dec gear train's tooth counts, from the existing footage
(`cache/video/dec-gears-20261204.mp4`, 4K, 33.6 s) before asking for more.

Method (scripts in `gear-teeth/`): six frames (1, 4, 8, 12, 16, 19 s). For
the lower brass gear, the band of teeth found around a rough centre by its
angular texture; an ellipse fitted to it by RANSAC (an ellipse because the
gear is seen at an angle); the rim sampled at even steps of the ellipse's
parameter, which an affine view keeps even, and the tooth count read from
the strongest period around it (FFT), at seven radii.

Result: not established.
- The ellipse fitted well in two frames only (8 s and 19 s, 3-4 px rms);
  their counts were 57.1-59.0 and 56.7-58.0. The other four fitted badly
  (10-27 px) and gave 52-92: rejected.
- Read by eye along the 19 s strip, the tooth pitch is not even: about 6.5°
  a tooth on one side (56 teeth if it held all round) and 4.4-4.6° on the
  other (78-82). The camera was close and oblique, so perspective (which an
  ellipse cannot undo) makes the near side's teeth look larger. The 57-58
  is a weighted mix of the two sides, not a count.
- Part of the strip's teeth point the other way: the upper gear's, where
  the two overlap, which the band finder also picked up.

Best supported: somewhere between about 56 and 82; 65 is inside it and not
favoured over anything else. The upper gear and the black pinion were not
attempted.

What would settle it: the Pixel on `gearcam.py still`, square-on to each
gear with all of it in frame (then a circle fits and the pitch is even), or
the teeth counted on the bench with the cover off.
