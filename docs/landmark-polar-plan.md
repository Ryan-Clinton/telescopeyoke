# Polar alignment from fixed landmarks, by day: the plan

Status: a plan, nothing built (6 December 2026). `landmark.py` today keeps
one landmark's axis readings and turns back to them; `polaralign.py`
measures the polar axis from stars, and `polaris.py` from Polaris by day,
which this site cannot use (Polaris is behind the house).

## The idea

Several fixed things (a chimney, a mast, the alarm box) are learned once, on
a night when the stars have measured the polar axis. Their true directions
(bearing, height) follow from the axis readings and that measured axis. On a
later day the telescope finds each one again and reads its axes; the
difference between where the readings say it points and where each landmark
truly is gives the mount's polar axis error.

## The mathematics

The mount points along `R · v(HA + dRA, Dec + dDec)`, where `v` is the
direction the axis readings give for a perfect mount and `R` tilts the polar
axis by `dAlt` (about east) and `dAz` (about up). Four unknowns, fitted by
least squares to every landmark's two readings: the polar axis's altitude
and azimuth errors, and the two zero points (where home was set, which
changes every setting-up and must not be read as polar error). This is
Wahba's problem with two extra terms; TPOINT fits the same terms from stars.

A fifth term, the cone (the tube off square with the Dec axis), matters on
this mount, so the fit takes five, and needs three landmarks at least.

The fit and its trials are `tylib/landmarkpolar.py` (`python3 -m
tylib.landmarkpolar`, seeded, so the table below comes out the same; `--landmarks`
gives it for a real set). Made-up landmarks, true error 0.6° altitude and
-0.8° azimuth, 200 trials each; root-mean-square error of the fitted polar
axis in arcminutes, altitude / azimuth (6 December 2026):

| case | 5 spread | 3 spread | 5 bunched 42-64 deg |
|---|---|---|---|
| 1' noise, 4 terms, no cone | 0.7 / 1.0 | 0.9 / 1.2 | 5.3 / 10.4 |
| 1' noise, cone 0.2 deg not fitted | 0.7 / 1.5 | 1.2 / 1.6 | 6.2 / 16.5 |
| 1' noise, cone 0.2 deg fitted | 0.7 / 1.1 | 1.0 / 1.3 | 7.3 / 26.0 |
| 3' noise, slack up to 3' one way | 2.1 / 3.3 | 2.9 / 4.0 | 22.3 / 78.4 |
| + tripod 3 cm, landmarks 500 m | 2.1 / 3.3 | 3.0 / 4.1 | 22.5 / 76.8 |
| + tripod 3 cm, landmarks 25 m | 2.4 / 3.3 | 3.6 / 4.0 | 23.4 / 77.8 |
| + reference 3' off | 2.9 / 4.7 | 4.3 / 6.0 | 32.8 / 113.6 |
| + one wrong identification | 7.8 / 23.0 | 19.5 / 32.7 | 263.6 / 766.6 |
| + one wrong, robust fit | 5.9 / 5.2 | 19.3 / 39.8 | 94.3 / 260.3 |

Read from it:

- Spread matters more than number: five landmarks bunched in 42-64° cannot
  tell a tilted axis from shifted zero points and cone, and once the
  readings carry 3' of noise and slack they are useless (22' / 78').
- With five spread landmarks, 3' readings, one-way slack and a 3' reference
  give about 3' / 5'.
- One wrong identification ruins any fit; a robust fit rescues five spread
  landmarks (6' / 5') but not three (no spare equations). So five or more,
  spread, and a wrong one found by its residual and its kept picture.
- The tripod off its spot by 3 cm adds little even at 25 m in these trials:
  a sideways shift moves every landmark nearly alike, and the zero points
  take most of it up. Far landmarks are still preferred.

## The reference is only as good as the star measurement

`polaralign.py` keeps an answer only when repeats scatter under 0.25°
(TRUSTED_SCATTER, 15'). Measured repeats were tighter: five checks 0.06°,
`--repeat 3` 0.06-0.11° (1-2 November 2026, `docs/validation.md`), so one
star measurement is good to about 4-7'. Landmark directions learned from it
carry that error. So: learn them from the mean of a `--repeat 5`, and judge
the landmark answer against the star answer within their combined scatter,
not a bare 5'.

## What spoils it, and what to do about each

| Source | Size here | Answer |
|---|---|---|
| The tripod not on the same spot (parallax) | 5 cm at the alarm (about 23 m, from where it focuses) is 7.5'; at 500 m, 21" | Far landmarks for the measurement; the near ones only to practise finding |
| The drives' slack | Dec about 540" (9') | Every landmark reached the same way (as the search's rows already are) |
| Home set differently | Any size | Fitted (the zero points), not mistaken for polar error |
| Finding the wrong thing | | Each landmark matched against its kept picture, not by brightness; a bad fit rejected by its residual |
| The Sun | | The clearance test's Sun limit stays; widened while the axis is unknown |

## Acceptance

1. The alarm found and centred again with no one steering, from its kept
   picture, three times running.
2. Learned on a star-measured night (`polaralign.py --repeat 5`), five or
   more spread landmarks, one held out of the fit: the held-out one is
   predicted within 5'.
3. Next clear night, after the tripod has been taken in and set up again:
   the axis from the landmarks agrees with a fresh `polaralign.py --repeat 5`
   within the two measurements' combined scatter.
4. After a deliberate bolt turn (measured by the stars), the landmarks
   report the same change within that scatter.

Kept separately: each landmark's reference direction (set once, on purpose,
from a star-measured night) and every finding of it after (`remember` keeps
earlier readings in `history` and carries everything else over: finding a
landmark again never changes its reference). Searches keep the clearance
test's limits, the 40° from the Sun among them; while the axis is unknown,
a search stays within a few degrees of where the landmark should be.

## Open question for the owner

Which far fixed things (hundreds of metres or more: masts, chimneys, a hill
line) can the telescope see from its spot, and in which directions.
