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

Tried on made-up landmarks (6 December 2026: true error 0.6° altitude,
-0.8° azimuth, 0.3° and -0.2° zero points; 1 arcminute of noise on every
reading; 200 trials each), the root-mean-square error of the fitted axis:

| Landmarks | Altitude error | Azimuth error |
|---|---|---|
| 5, spread round the compass, 5-12° up | 0.7' | 1.5' |
| 3, spread round the compass | 1.0' | 1.3' |
| 5, bearings 42-64° only, 11-15° up (this garden so far) | 5.6' | 10.4' |

Spread matters more than number: three landmarks in different directions
beat five bunched in one. Bunched ones cannot tell a tilted axis from a
shifted zero point.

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
2. With three or more landmarks learned on a star-measured night: the axis
   from landmarks agrees with `polaralign.py` within 5' on the next clear
   night, after the tripod has been taken in and set up again.
3. After a deliberate bolt turn (measured by the stars), the landmarks
   report the change within 5'.

## Open question for the owner

Which far fixed things (hundreds of metres or more: masts, chimneys, a hill
line) can the telescope see from its spot, and in which directions.
