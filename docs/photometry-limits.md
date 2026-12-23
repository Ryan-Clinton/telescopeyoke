# How small a dip could this telescope measure? 23 December 2026

[README](../README.md) · [All docs](README.md) · Guides: [First night](first-night.md) · [Setup](setup.md) · [Imaging](imaging.md) · [Calibration](calibration.md) · [Focus](focus.md) · Science: [Discovery](discovery.md) · [Results](results.md) · [Validation](validation.md) · [Data](data.md) · Developers: [Contributing](../CONTRIBUTING.md) · [Agents](agents/README.md)

**Question.** Two candidate planets, found by someone else in public TESS data, dim their stars by 175 and 261 parts per
million (ppm) for 1.4 hours: TIC 370612437 and HIP 114417, both about G 10.5. Could a 150 mm telescope in a garden measure
that, what stops it, and what would it take?

**Answer.** No, and not for want of tuning. On a star this bright, light and the air's own flicker leave an error of about
650-800 ppm on one dip's depth, several times the dip. Reaching 5 sigma would take about 150-240 dips of the deeper one and
340-530 of the shallower, if nothing else added noise. About six to eight dips a year of each fall wholly in the dark here,
before cloud. A larger telescope shortens that and does not remove it. What the telescope can do is look for a larger eclipse
on a *neighbouring* star that might be faking the dip.

Nothing new was observed for this: every measurement is of frames already kept. `./ty precision` remakes it all.

## What was measured

`./ty precision SESSION --floor`: up to 60 isolated Gaia stars in every frame, each against the rest, averaged over longer and
longer stretches. "Random" is what the one-frame scatter would leave if it were pure noise. Frames losing 0.1 mag to cloud are out.

| Run | Camera, filter | Clear frames | Stars | One frame, mmag | Averaged, mmag | If random |
|---|---|---:|---|---:|---|---:|
| WASP-12, 20 October, 3.0 h | 183C (colour), none | 937 of 4 s | G 11.5-12 | 51 | 60 min: 5.4 | 2.9 |
| M33, 5 December, 1.6 h | 183M, L | 46 of 60 s | G 13-14 | 15 | 20 min: 3.9 | 4.7 |
| the same | 183M, L | 46 of 60 s | G 15-16 | 57 | 20 min: 19 | 17 |
| IC405, 21 November, 2.9 h | 183M, Ha | 29 of 120 s | G 8.5-9.5 (3 stars) | 15 | 60 min: 3.1 | 4.8 |

(The averages have a straight line through the night taken out. With three or four stretches each is a rough figure.)

- **Light.** The camera gives 0.256 electrons a count at gain 1500 and 0.98 at gain 400, from the noise between pairs of
  frames; the maker's figures are 0.244 and 0.915. A G 10.5 star gives about 4,000 electrons a second in L.
- **Correlated noise.** The colour camera had plenty: its 1.4 h dips came out with an error of 7,700 ppm where random noise
  alone gives 3,100. The present camera shows none yet, down to about 4 mmag in 20 minutes and 3 in an hour. **That is still
  ten times coarser than the dips, so its real floor is not known.**
- **Method.** On the colour camera, 288 ways of measuring the same frames ranged from 11 to 106 mmag per 10 frames in the
  transit. On the present one, an aperture radius of 1 to 1.4 times the star's width was best on the M33 run (17 mmag a frame)
  and 4 times was more than twice as bad. No choice of method comes near the gap to 0.2 mmag.
- **Improvements since October** (autofocus, cooling, PHD2) had never been tested for photometry. The runs above are the
  first figures for the present camera; none was guided by PHD2.

## Dips planted in real light

Dips of 1.4 h planted in the 30 brightest stars of the two 3 h runs, fitted at a known time:

| Depth | WASP-12 run: 3 sigma | IC405 run (Ha): 3 sigma |
|---:|---:|---:|
| 200 ppm | none beyond chance | 0% |
| 300 ppm | none beyond chance | 0% |
| 500 ppm | none beyond chance | 0% |
| 1,000 ppm | none beyond chance | 0% |

One star of 30 in the WASP-12 run passes at every depth: it does so because of its own drift, not the dip. Looked for without
the time, a planted dip was placed no better than chance. These two runs are not the best the present camera could do (one is
the old camera, the other a filter that passes about a fortieth of the light), so the table shows what the record holds, not the limit.

## What the limit is: a calculation

`./ty precision --budget 10.5 1.4 175 261`: the measured light, the modified Young's formula for the air's flicker (Bryant et
al. 2020, equation 2, with their C_Y of 1.57 for Paranal, as ours is not known), airmass 1.2, two hours outside the dip, and
comparison stars giving three times the target's light. No correlated noise unless it says so.

| Telescope | Light | Air | Error on one dip | Dips for 5 sigma: 261 ppm | 175 ppm |
|---|---:|---:|---:|---:|---:|
| 150 mm, garden, shutter open 55% of the time, as now | 490 | 636 | 803 ppm | 237 | 526 |
| the same, open 85% | 394 | 512 | 646 | 153 | 341 |
| the same, with a 300 ppm nightly floor | 394 | 512 | 712 | 187 | 414 |
| the same, sky a magnitude darker | 376 | 512 | 635 | 148 | 330 |
| the same, darker and 500 m up | 376 | 484 | 613 | 138 | 307 |
| 200 mm, garden | 295 | 422 | 515 | 98 | 217 |
| 254 mm, garden | 233 | 360 | 429 | 68 | 151 |
| 350 mm, garden | 169 | 291 | 336 | 42 | 93 |
| 254 mm, darker and 500 m up | 222 | 340 | 406 | 61 | 135 |

- **A darker site hardly helps** on a star this bright: about 2%. It would help on faint neighbours, where the sky is most of the noise.
- **Height helps by the air above it**: 500 m takes about 6% off the flicker. Steadier air at a particular place could matter
  more, and only measuring there would say.
- **Aperture helps most**: 254 mm cuts one dip's error by a third. That assumes the same camera's efficiency, a mount that
  holds the star on the same pixels for four hours, and a field wide enough for comparison stars. Its focal length, mount,
  camera and filters would have to be known first.
- **Several telescopes at once** average down as the square root of their number. NGTS, with nine 200 mm telescopes at Paranal
  (2,440 m), reached 152 ppm per 30 minutes on a T 8.9 star; the flicker was not shared between telescopes about 2 m apart
  ([Bryant et al. 2020](https://arxiv.org/abs/2004.07589)). With eleven it recovered a transit shallower than 0.1%
  ([Smith et al. 2020](https://arxiv.org/abs/2002.05591)). That is still four to six times deeper than these two.

## What it could do: the neighbours

A faint pair of eclipsing stars beside the target can fake its dip. On the M33 run a G 15-16 star held to 17-19 mmag in 20
minutes. If that goes on averaging down, one 1.4 h dip would show at 5 sigma an eclipse of about 0.06 mag at G 15.5 and
roughly 0.15 at G 16.5. That is scaled, not shown: no eclipse has been caught at a predicted time, and a neighbour 11" from a
G 10.5 star has its glare to contend with, which these isolated stars did not. Seeing nothing would not clear a candidate.

## The one night that would settle the floor

A clear night, no bright Moon near, on HIP 114417's own field (above 30 degrees from dark until about 00:30 in late December):
- one unbroken run of at least four hours in L, gain 400, PHD2 holding the star on the same pixels, no dither, no refocus;
- defocused to about 12 pixels wide, 30-60 s frames, the peak near half the range, so the shutter is open 85% of the time;
- flats and darks at that gain the same night (there is none at gain 400 yet);
- judged by `--floor`: does the scatter still fall as random noise at 60 and 84 minutes, and to what?

It would show the garden's real floor. It would not show either planet, and the calculation above says so beforehand.

## Limits

One field a row and few stretches at the longest times. The Ha run's 29 clear frames say little about broadband light. The
air's flicker here is assumed from Paranal's. The stars of a run share one night, so their spread is a stand-in for many nights.
