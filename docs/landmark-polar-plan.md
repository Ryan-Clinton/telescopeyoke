# Polar alignment from fixed landmarks, by day: the plan

Status: suspended (6 December 2026), not completed. Acceptance step 1 below
was met the same day (`docs/validation.md`); the rest waits. `landmark.py` today keeps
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
tylib.landmarkpolar`, seeded, so the table below comes out the same;
`--landmarks` gives it for a real set). `solve()` is the fit as it will be
used: it reports each landmark's residual, the terms' uncertainty, whether it
converged, drops a landmark left far off and fits again, and calls the answer
untrustworthy when the polar terms' uncertainty is over 5'.

Made-up landmarks, true error 0.6° altitude and -0.8° azimuth, 200 trials
each. Each cell: root-mean-square error of the fitted polar axis in
arcminutes (altitude / azimuth), the 95th percentile of the total error, and
the share of trials the fit itself flagged untrustworthy. The slack is a part
every look shares and a part of half that size each look has of its own;
the tripod shift is 3 cm sideways with each landmark at its own distance
(6 December 2026):

| case | 5 spread | 3 spread | 5 bunched 42-64 deg |
|---|---|---|---|
| 1' noise, 4 terms, no cone | 0.6 / 1.0, 95%: 2, untrusted 0% | 0.9 / 1.2, 95%: 2, untrusted 0% | 5.0 / 9.1, 95%: 20, untrusted 88% |
| 1' noise, cone 0.2 deg not fitted | 0.7 / 1.5, 95%: 3, untrusted 0% | 1.1 / 1.6, 95%: 3, untrusted 0% | 5.6 / 15.4, 95%: 28, untrusted 89% |
| 1' noise, cone 0.2 deg fitted | 0.7 / 1.2, 95%: 2, untrusted 0% | 1.0 / 1.3, 95%: 3, untrusted 0% | 6.8 / 25.9, 95%: 56, untrusted 99% |
| 3' noise, slack up to 3' one way | 2.1 / 3.6, 95%: 8, untrusted 0% | 3.1 / 4.0, 95%: 9, untrusted 0% | 21.1 / 80.3, 95%: 174, untrusted 100% |
| 3' noise, slack up to 9' one way | 2.6 / 4.5, 95%: 9, untrusted 2% | 4.0 / 5.2, 95%: 12, untrusted 2% | 26.2 / 100.0, 95%: 189, untrusted 100% |
| + tripod 3 cm, landmarks 300-2000 m | 2.1 / 3.5, 95%: 7, untrusted 0% | 3.5 / 4.3, 95%: 10, untrusted 2% | 23.2 / 84.4, 95%: 177, untrusted 100% |
| + tripod 3 cm, landmarks 20-60 m | 2.3 / 3.5, 95%: 7, untrusted 7% | 3.9 / 4.6, 95%: 10, untrusted 9% | 26.9 / 99.1, 95%: 219, untrusted 100% |
| + reference 3' off | 3.1 / 5.0, 95%: 11, untrusted 3% | 4.6 / 5.8, 95%: 14, untrusted 4% | 32.9 / 119.0, 95%: 235, untrusted 100% |
| + one wrong identification | 8.9 / 20.7, 95%: 45, untrusted 100% | 23.3 / 34.5, 95%: 65, untrusted 71% | 250.7 / 736.3, 95%: 1281, untrusted 100% |
| + one wrong, robust fit | 9.5 / 4.7, 95%: 20, untrusted 20% | 23.3 / 40.3, 95%: 98, untrusted 77% | 80.5 / 213.9, 95%: 531, untrusted 100% |
| two more landmarks (150/20, 330/7), one wrong, robust fit | 1.9 / 3.4, 95%: 8, untrusted 3% | 2.6 / 4.0, 95%: 8, untrusted 12% | 2.8 / 10.3, 95%: 29, untrusted 16% |

Read from it:

- Spread matters more than number: five landmarks bunched in 42-64° cannot
  tell a tilted axis from shifted zero points and cone, and the fit says so
  itself (flagged in 88-100% of trials).
- Five spread landmarks with 3' readings, slack up to 9' and a 3'
  reference: about 3' / 5' rms, 95% within 11'.
- One wrong identification: with five, even the robust fit is left 9.5' /
  4.7' (95%: 20'); with two more landmarks, seven, it is rejected and the
  answer is back to 1.9' / 3.4'. So seven, spread, for a measurement that
  survives a mistaken one. The plain fit flags a wrong one itself in most
  trials, so it is not silent.
- The tripod 3 cm off its spot, landmarks 20-60 m: a little worse than at
  300-2000 m, and flagged more often. Far landmarks are still preferred.
- Not in the trials: the optical centre moving as the mount turns (a few cm
  at the landmark's distance, so like the tripod shift but different for each
  look), and a cone error that differs by pier side.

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

## Outstanding before any polar use (left as found, 6 December 2026)

- The trials' cases are not cumulative: no one case has seven landmarks
  with 9' slack, a 3' reference, cone, mixed distances, tripod shift and a
  wrong identification together.
- `solve()` counts three residuals per landmark (unit vectors); a direction
  has two, so its degrees of freedom and uncertainty are wrong.
- Not reported: how often a wrong answer is called trustworthy.
- The 50° Sun margin is checked at each place a look or a move ends, not
  along the slew between them.
- A smaller model (cone and home calibrated once; azimuth from one
  landmark) for a coarse 10-15' by day, refined by stars.
- Measured since, to use in place of assumptions: the pointing repeat to a
  kept place, 0.5-2.2' with a 1° approach; the RA slack over 0.3°.

## Open question for the owner

Which far fixed things (hundreds of metres or more: masts, chimneys, a hill
line) can the telescope see from its spot, and in which directions.
