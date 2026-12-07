# Ready-made stitchers against landmark.stitched (7 December 2026)

Why: the landmark search mosaics failed repeatedly on 7 December; before
more bespoke work, the established packages were run on the same saved looks
(`cache/landmark-looks/*_q.npz`, quarter size, grouped into searches by a
gap over 90 s) in an isolated virtual environment. Nothing on the telescope
was touched.

Made-up scenes have known positions (`tests/test_landmark_stitch.py`'s
`scene` and `cut`): a soft 3x3 grid taken back and forth, and repeating
window bars. On them "worst" is the largest placement error.

| Package (version) | Set up as | Made-up: placed, worst error | Saved searches (12-15 sets) |
|---|---|---|---|
| landmark.stitched (29e595 and after) | as in the code | 17/17, 0 px | never crashed; unjoined looks shown apart; e.g. 21/95, 14/44, 16/45, 21/38, 12/12 |
| OpenStitching 0.7.0, defaults | `AffineStitcher(crop=False)` | 10/17, not measurable | crashed or no match on 5-8 sets; 25/95, 10/45, 11/12 |
| OpenStitching, best of 4 detectors x 3 thresholds | ORB or SIFT, confidence 0.2 | (code error in the run) | counted 76/95, 24/45, 30/38; the 76/95 panorama is a 20655 x 15139 canvas with a few looks thrown far apart: the low threshold accepts wrong matches, so its counts are not accuracy |
| OpenCV 5.1 `Stitcher_SCANS` | defaults | 10/17 | crashed on 7 of 12; 28/95 at best |
| OpenFlexure Stitching 0.3.1 | each set's own position-to-pixel map (from landmark._agreeing), every orientation tried, overlap 0.1 | failed ("disconnected") | 4/4 on the centred box set; every other set "images are disconnected" |
| ASHLAR 1.20, NIST MIST | not run | | need an adapter (microscope formats; ImageJ/Java) |

Conclusions, with their limits:
- No package placed more looks correctly than landmark.stitched on these
  sets; OpenStitching's larger counts came with wrong placements.
- OpenFlexure expects a regular grid and a known stage-to-pixel matrix;
  with each set's measured map it still found most looks disconnected. Not
  ruled out with a better-measured map.
- The blurred near scenes (roof, fence, window) defeat every method: the
  limit there is the blur, not the algorithm.
- ASHLAR and MIST are untried.

Reproduce: `bench.py` (kept with the run's output beside the session's
scratch files; to be made a project command if this comparison is repeated).
