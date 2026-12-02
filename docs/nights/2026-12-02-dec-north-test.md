# North-only Dec guiding, 2 December 2026, 07:10-07:21 UT

M101, east of the meridian, `./guidecam.py guide --dec-one-way north
--exposure 2` for 10 minutes (log: cache/jobs/20261202-070955-guidetest-8012fb).
Polar axis 0.3° off (measured 07:03, not adjusted).

- 151 guide frames, 31 north pulses, 6.7 s of north in all.
- Dec drifted south to about -9" while the first pulses took up the slack
  (about 3 minutes), then the pulses brought it back: the last 50 frames
  Dec RMS 2.6", ending at 0.0"; RA RMS 1.4" over the test.
- Without Dec guiding the same drift (0.03-0.06"/s) reached 143" in an hour.

Shown on one side of the meridian only, in twilight. Not yet shown: west
of the meridian, and through a whole run with the main camera.
