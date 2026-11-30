# Merge request text (draft, not sent)

**Title:** Draft: Fix percentage filters keeping too many images when some have no registration data

Fixes #2004

Thanks to the reporter of #2004, who found the cause.

`generic_compute_accepted_value()` gives images without data a stand-in value and sorts them with
the others. For higher-is-better measures (roundness, number of stars, quality) the stand-in is
`DBL_MIN`, which sorts first, but stand-ins are only looked for at the end. The threshold is then
`DBL_MIN`, or a real value that is too low, and too many images are kept.

This copies only the available values before sorting, as
`generic_compute_accepted_value_with_rejection()` already does. It also removes a read before
the start of the array (lower-is-better measure, no data on any image, 100%).

**Measured** with `siril-cli` (no GUI, Linux), on 50 synthetic star images of which 10 have no
stars, after `register -2pass`, with `seqapplyreg`:

| Filter | Kept before | Kept after | By hand |
|---|---|---|---|
| `-filter-round=90%` | 40 of 40 (threshold 2.22507e-308) | 37 | 37 |
| `-filter-round=50%` | 26 | 21 | 21 |
| `-filter-nbstars=90%` | 40 of 40 (threshold 2.22507e-308) | 37 | 37 |
| `-filter-nbstars=50%` | 26 | 21 | 21 |

Thresholds and kept counts are identical before and after for FWHM, weighted FWHM and background,
for k-sigma and fixed values, and for every filter on the same images with none missing.

`sequence_filtering_test` is new: 20 cases, of which 10 fail on master and all pass here.
The other 30 existing tests pass before and after.

Behaviour to note:
- The existing "some images don't have information" warning now also appears for the
  higher-is-better measures.
- NaN is left out, as in the k-sigma function. Infinity no longer hides missing data.
- With no data at all the higher-is-better threshold is 0 rather than `DBL_MIN`; every image is
  still refused.

Not tested: the GUI (its stacking and registration screens call the same functions), macOS and
Windows.

Not changed here: commands accept percentages above 100, which index outside the array.
I can open an issue for it.

The ChangeLog line is under 1.5.0. The 1.4 branch has the same fault; should it go in the 1.4.x
section instead, for a backport?

This was written with Claude (an AI assistant).
