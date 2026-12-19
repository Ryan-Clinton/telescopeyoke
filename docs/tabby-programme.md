# Tabby's star: the work before the January window

Written 2 December 2026. The test itself is `docs/tabby-plan.md`; the wider
programme (window 4 in doubt, Gaia DR4, coverage) is `docs/tabby-flagship.md`; this page
is the work that makes the instrument fit for it, in order, each item with
the result that says it is done. The window opens 14 January 2027.

What the campaign is: an attempt to test a tentative published hypothesis
(a giant companion, Madurga-Favieres et al. 2026, 2.3 sigma), not an
expected discovery. A night without a dip at the needed precision is a
result too.

The two figures that decide everything: **4 mmag** night-to-night noise in
L at 25-45° to qualify for January (a 12 mmag transit at three sigma), and
**2 mmag** as the aim. Neither is measured yet. The 2 mmag matters more
now: the Kepler dip that window 4 rests on is 0.18-0.35% (2-4 mmag), so
seeing a Kepler-like event in one night needs about 1.3 mmag, and the
injection tests (A5) are run at both depths.

## Done (2 December 2026)

- The target and its 10 check stars are held out of the Gaia fit that sets
  the scale (`variables.on_gaia`, `held`); tested by
  `tests/test_held_calibration.py`.
- The transit baseline counts only looks at 25-45° (`starwatch.matched`).
- Looks are guided and never dithered (`programmes/tabby.toml`).
- The focuser's temperature is in every frame (`FOCTEMP`).

## From the frames already kept (no sky time)

| # | Work | Done when |
|---|---|---|
| A1 | **How much the held-out fit moved each night.** 21 November moved 2 mmag in L and 7 mmag in G. G's own error that night was 6 mmag (0.014 over six batches), so 7 is about one sigma, but it is 58% of the transit and wants a reason. Measure every 183M night both ways and per band. | A table per night and band, and a reason for any move above that night's error |
| A2 | **A fixed comparison ensemble.** The same stars, by Gaia ID, every night, chosen by their own steadiness across the nights kept (Gary 2018 kept 18 of 34). | A list of IDs kept in the repo, each star's night-to-night scatter beside it |
| A3 | **Noise against timescale.** Scatter of binned points at 1, 2, 5, 10 minutes for the target and the checks: whether ten minutes is noise-limited or has a floor. | A plot per night; the floor, if any, in mmag |
| A4 | **Single-frame photometry beside the batches.** Measure every calibrated frame, compare with the stacked batches' result. | The two agree within their errors, or the difference is explained |
| A5 | **Injection before measurement.** Dim the target's pixels by 0.25, 0.5, 1.1, 2 and 5% in kept frames, run the whole pipeline. | Recovered depth against planted, and false alarms, per depth |
| A6 | **Brightening as well as dimming.** `judge_night` reports either way. | A test with a planted brightening |
| A7 | **BJD_TDB in the exports** (`transits.py` already computes it). | looks.csv and batches.csv carry it |

## Needs the sky (each a short look, never at the cost of a patrol night)

| # | Work | Done when |
|---|---|---|
| S1 | **Baseline nights at 25-45°.** Three give a first figure for the spread; the gate says yes or no only at ten separate nights, so every clear one counts before 13 January. | `./starwatch.py tabby --transit-reach` says the noise |
| S2 | **Guided against unguided.** Two looks the same night, the same settings. | The night-to-night and within-night scatter of each |
| S3 | **Exposure and gain.** 4, 8, 15, 30 s at gain 1500, then one lower gain, with matched darks. Peak counts against linearity. | The lowest noise per minute, with no frame past the linear range |
| S4 | **A little defocus.** Focused against a measured small defocus, keeping clear of the 2" neighbour. | Whether it lowers the noise; the defocus kept if so |
| S5 | **Interleaved colour.** B, G, R, G, B in one look. | Colour ratios repeatable night to night within their errors |

## What decides January

By 10 January: S1's noise from A2's ensemble. Under 4 mmag, the window is
watched as `docs/tabby-plan.md` says. Over it, January is still watched,
and the result says what depth it could have seen.

## Outward

Writing to the paper's authors, and AAVSO reports, are Ryan's decisions.
The public page is `/astro/tabby/`: the plan once frozen (Ryan's go), and
the results built from the records as nights come in, not a new paper
version each night.
