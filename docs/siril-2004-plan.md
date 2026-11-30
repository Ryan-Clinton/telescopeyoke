# Siril #2004: percentage filters accept too many frames

Status: **a plan for review, 30 November 2026.** No Siril code has been written and nothing has
been sent to Siril. Work starts only on the owner's go. The fix is small and nothing here needs
research beyond it.

Issue: https://gitlab.com/free-astro/siril/-/work_items/2004 (11 October 2026). Its reporter found
the cause and is credited for it. Upstream's `master` was read at `53828abe` and `1.4` at `42ec35c6`.

## The fault

`generic_compute_accepted_value()` in `src/core/sequence_filtering.c` turns "keep the best 90%"
into a threshold. Frames with no measurement (value 0 or less) are given a stand-in value, and
the list is sorted:

- lower is better (FWHM, weighted FWHM, background): `DBL_MAX`, which sorts last;
- higher is better (roundness, star count, quality): `DBL_MIN`, about 2e-308, which sorts **first**.

The code then looks for stand-ins only at the **end** of the list. For higher-is-better measures
it normally finds none, so it counts the missing frames as real and takes its threshold from a list
with them at the front.

- If the threshold's place falls among them, it is `DBL_MIN`, and every measured frame passes.
- If it falls after them, it is too low, and too many frames pass. The issue does not mention this.

Frames with no measurement are still refused, by the filter itself. The harm is poor frames kept.

Worked out with a Python copy of the old and proposed arithmetic on random roundness values
(a model, **not Siril run**):

| Frames | Without data | Asked | Kept now | Kept after |
|---|---|---|---|---|
| 535 | 65 | 90% | 470 of 470 | 424 |
| 535 | 65 | 95% | 470 of 470 | 447 |
| 535 | 30 | 90% | 482 of 505 | 455 |
| 100 | 5 | 90% | 91 of 95 | 86 |
| 100 | 0 | 90% | 91 of 100 | 91 |

The first two rows use the issue's numbers and agree with what it reports: threshold 2.22507e-308,
all 470 kept.

**Reach.** Both `master` and `1.4` have it (the function differs only in a log call). It affects
the registration and stacking commands' percentage filters and, from the calls in
`src/gui-gtk4/stacking.c` and `registration.c`, the stacking and registration screens. Quality uses
the same path, though the issue names only roundness and star count. The k-sigma filters are not
affected: they leave out missing values before sorting.

**A second fault, in the same function.** With a lower-is-better measure, no data on any frame
and 100%, the index works out as -1: a read before the start of the array. The fix below removes it.

## Has anyone fixed it?

Not that could be found, 30 November 2026:

- **The issue:** open, unassigned, no milestone, no related or closing merge request, no comments
  (`user_notes_count` 0; the notes themselves need a sign-in).
- **Open merge requests:** 27. Their changed files were listed, or their branch compared. Only
  !802 changes this file. It is a draft, delayed to 1.6, which changes how registration data is
  stored and **leaves this fault in place**. It would conflict with ours trivially.
  For !1082 two pages of files were read, and its branch's copy of the file is identical to master's.
- **Merged and closed merge requests:** searched by title and description for 2004, filter,
  percent, sequence_filtering, DBL_MIN and roundness; all those updated since 10 October listed
  by title. None is about this.
- **Branches:** the file in the 45 most recently changed upstream branches is one of four
  versions. The current master and 1.4 versions were read. The 2026 commits to the file are
  only a logging change, include tidying, a GUI split and copyright dates.
- **Issues:** seven searches for duplicates found none. The similar #1993 (GESDT rejection) is a
  different fault, fixed in !1098.
- **Forks:** branches changed since 10 October in five active contributors' forks, by name: none
  looks related. Private or unnamed work can't be ruled out.
- **Release 1.4.5** (27 October): the current 1.4 branch still has the fault, so 1.4.5 should too;
  it was not run.

Checked again just before anything is sent.

## The fix

Do what the k-sigma function beside it already does: copy only real values, then sort those.

```c
	// copy the available values only
	int n = 0;
	for (int i = 0; i < seq->number; i++) {
		double data = datasel(&seq->regparam[layer][i]);
		if (data > 0.0)
			val[n++] = data;
	}
	if (!n) {
		free(val);
		return 0.0;
	}
	if (n < seq->number) {
		siril_log_warning(/* the existing message, unchanged, so no new translation */, n, seq->number);
	}
	quicksort_d(val, n);

	double last = (double)(n - 1);
	int index = (int)((lower_is_better ? percent : 100.0 - percent) * last / 100.0);
	threshold = val[index];
```

The stand-in values and the search for them go. Then `float.h` is removed if nothing else in the
file needs it.

**What changes:** higher-is-better measures with some frames missing. **What must not:** the same
threshold for lower-is-better measures (the model agreed in all eight cases), and for any
measure with no frames missing. With no data at all the result is 0, as lower-is-better does
now; the filters refuse every frame either way. The existing warning now also appears for the
higher-is-better measures, which is right.

**Left alone, on purpose:**
- Percentages over 100 from a command are not refused in the parts read, and index outside the array
  now and after. Worth telling the maintainers, not fixing here unasked.
- The background filter decides "measured" by roundness, the threshold by background above 0, so
  they can disagree on background-subtracted frames.
- `convert_parsed_filter_to_filter()` checks "literal or percent" for four measures, not background or star count.
- Rounding, and whether percentages are of all frames or only the measured ones: the issue, the
  warning's words ("using only available data") and the k-sigma function all say the measured ones.

## Showing it works

On the desktop, in a folder of its own under `~/telescopeyoke-laptop/`, with master built as it
stands and with the fix. The desktop's installed Siril is 1.4.0-rc2 and its source copy is from
November 2025, so neither is used as proof.

1. **Reproduce first** through `siril-cli`: small made-up star frames, some blank so registration
   fails, then `register -2pass` and `seqapplyreg` with each of `-filter-round=90%` and
   `-filter-nbstars=90%`. The log must show `2.22507e-308`. **If it doesn't, stop and report.**
2. **The same script after the fix:** finite thresholds, the kept count worked out by hand,
   failed frames still refused, and the missing-data warning.
3. **Unchanged cases, before against after:** FWHM, weighted FWHM and background with missing
   frames; all five with none missing; one k-sigma run; fixed values. Logged thresholds identical.
4. **A Criterion test** in Siril's own `src/tests/`, registered in its `meson.build`, as their
   guide asks: the public `compute_lowest_accepted_*` and `compute_highest_accepted_fwhm`
   functions on a made-up sequence. Covers missing at the front, in the middle and at the end,
   few and many missing, quality, one measured frame, none at 100% and none missing. It must fail
   on unfixed master. (Upstream tests are allowed for this work; none goes into TelescopeYoke.)
5. Siril's existing unit tests and its build without the GUI.

## Sending it

From Siril's contributor guide: a fork, a branch off `master`, a merge request to `master`
starting as `Draft:`, "allow commits from members" ticked, K&R style, "Fixes #2004", a
`ChangeLog` line. Their guide says a bug in both branches goes to master and is backported by
them, with the ChangeLog line in the 1.4.x section; master's ChangeLog starts with 1.5.0, so
which section is asked in the merge request. The text credits the reporter, says how it was
tested, and says it was made with Claude. No policy on AI help was found in the files searched
(`CONTRIBUTING.md`, `README.md`, `docs/`, `.gitlab/`); say so openly regardless.

Opening it needs the owner's GitLab account and go. Afterwards: answer reviews; no second fix
goes in with this one.

## Time and stopping

About two hours of work. Stop and say so if step 1 doesn't reproduce, if building Siril master
takes over an hour of fighting dependencies, or if a fix appears upstream first.

## Questions for the reviewer

1. Is leaving out missing values right, or is a smaller change (count from the front) safer to get merged?
2. Is any caller relying on the old `DBL_MIN` result?
3. Is the 100% read before the array better in this change, or mentioned separately?
4. Is anything missing from step 3's unchanged cases?
