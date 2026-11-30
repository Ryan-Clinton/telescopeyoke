# The measures, checked

Every measure was read on outputs made by hand, so its right answer was known (`controls.py`,
`controls.json`; the D78 "Ha" field, 30 November 2026). The kinds of synthetic data are in
`SYNTHETIC.md`.

## Stars

The field: a real starless background (Dark Star's output for D78 "Ha") with 250 planted stars.
Of the 300 objects the old star finder takes, **141 are planted stars and 159 are the
background's own knots**. The fixed star test (PROTOCOL.md) keeps 139, all of them planted.

| Output | star_scores (all, worst tenth) | Truth at planted stars (median, 10th, 90th) | Two-sided (median of the absolute) | Star test (median, 90th) | Seam score | Dark patch |
|---|---|---|---|---|---|---|
| truth (all stars removed) | 1.4%, **100%** | -0.2%, -4.6%, 4.6% | 1.9% | -0.2%, 2.8% | 1.15 | -17.6 |
| 1% left | 2.4%, 100% | 0.8%, -3.5%, 5.5% | 1.8% | 0.8%, 3.8% | 1.15 | -17.6 |
| 5% left | 6.3%, 100% | 4.8%, 0.7%, 9.4% | 5.0% | 4.8%, 7.7% | 1.17 | -17.58 |
| 20% left | 21.1%, 100% | 19.8%, 16.4%, 23.7% | 19.8% | 19.8%, 22.3% | 1.17 | -17.46 |
| unchanged | 100%, 100% | 100% | 100% | 100%, 100% | 1.2 | -17.18 |
| black | 0, 0 | 0 | 0 | 0, 0 | 0 | 0 |
| heavy blur | 18.1%, 65.6% | 17.1%, 14.5%, 19.5% | 17.1% | 17.1%, 18.7% | 1.43 | -16.98 |
| stars at +30% and -30% | 30.2%, 100% | -0.8%, -33.1%, 32.0% | 30.0% | -25.3%, 30.9% | 1.13 | -17.51 |
| stars removed, tile seams added | 2.0%, 100% | -0.3% | 2.0% | -0.2%, 3.3% | **176** | -16.54 |

What this shows:

- **The old worst-tenth and brightest-20 measures fail a perfect remover**: 100% on the truth,
  because the finder's knots are counted as stars and are rightly kept. The kept scores'
  failures rest on these measures (H-MEASURE).
- The truth at planted stars and the star test read back 0, 1%, 5% and 20% to within about 1 point
  at the median.
- **A median hides residues that cancel** (+30% and -30% read as -0.8%). The 10th and 90th
  percentiles and the two-sided measure (30%) catch it: all three are always reported.
- Star measures cannot see a black image or a blur's damage to the nebula, and only the seam
  score sees seams: these need the nebula measures beside them.
- The dark-patch measure barely moves on any of them: it is not a damage measure on its own.

Two nebula measures on the same field: **fine detail kept** (a Laplacian's variance away from the
planted stars, output over input) and **knots kept** (the same core measure at the finder's
objects that are not planted stars, the background's own knots):

| Output | Fine detail | Knots kept |
|---|---|---|
| truth, 1%, 5%, 20% left, unchanged | 1.00 | 1.00 |
| black | 0.00 | 0.00 |
| heavy blur | **0.00** | 0.62 |
| stars at +30% and -30% | 1.00 | 1.00 |
| tile seams added | 1.44 | 1.00 |
| stars removed, **knots flattened** | 1.01 | **0.00** |

A remover that takes the knots with the stars, which the kept scores rewarded, is caught by
knots kept; a blur by fine detail.

## Filament

The six planted lines of stars.py (sigma 2.5 px across), and the old formula `line_kept`
(projection of the output's change onto the plant, over the line).

| Output | line_kept | line_kept_local | abs_error_local | false_structure |
|---|---|---|---|---|
| 100% kept | 1.000 | 0.995 | 0.006 | 0.029 |
| 75% | 0.750 | 0.746 | 0.254 | 0.022 |
| 50% | 0.500 | 0.497 | 0.503 | 0.015 |
| 10% | 0.100 | 0.099 | 0.901 | 0.003 |
| removed | 0.000 | 0.000 | 1.000 | 0.000 |
| kept, a 0.01 offset | **1.162** | 0.995 | 0.006 | 0.029 |
| kept, both images x0.8 | 0.800 | 0.796 | 0.204 | 0.023 |
| kept plus a copy elsewhere | 1.000 | 0.991 | 0.009 | **2.405** |
| mixed signs, mean 50% | 0.454 | 0.454 | **0.956** | 0.029 |

- `line_kept` is linear and exact for a filament kept in part, but **an offset of 0.01 reads as
  116%**: any level change between the two runs would bias it. `line_kept_local` takes off the
  change in a band beside the line and reads the same filament right.
- A uniform rescale of the output reads as loss (80%); one line cannot tell the two apart.
- An added copy elsewhere is invisible to both; `false_structure` (change away from every line,
  over the plant's own size) catches it.
- Mixed signs hide in the projection (45%); the absolute error (96%) catches them.

## Corrections, 30 November 2026

The table's "background's own knots" is an inference: some of the 159 may be real stars Dark Star
left. The exact-truth scenes replace this field as the reference (`synth2-controls.json`): star
and knot identities known, residue by projection on the part itself, signed and absolute. The old
columns called "left" are a core-height response, not flux. Filament widths here are sigma (FWHM
2.355 times as wide). Fine detail falls to 0.12 on a light denoise, so it is a diagnostic only. The glow
measure is exact for partial loss; an offset of 0.01 reads 126%. The tile-edge finding is no detected
association with an approximate tile-grid distance; the catalogue's uncertainty is a diagnostic estimate.

## Still missing

The glow measure's checks; fine detail on real outputs is not yet split from noise removal (a
denoising remover lowers it too); a fully synthetic field (`SYNTHETIC.md`).
