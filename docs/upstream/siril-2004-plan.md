# Siril #2004: percentage filters accept too many frames

Status: **dropped by the owner, 30 November 2026: Siril is on GitLab, and the work was meant to be on GitHub. Written and tested; nothing sent to Siril.** The patch is
`docs/upstream/siril-2004.patch` (against `53828abe`, still upstream's `master` that day) and the merge
request text, with the results, `docs/upstream/siril-2004-merge-request.md`. Both wait for review.

**How it went.** Reproduced through `siril-cli`, with the issue's own 2.22507e-308. Both versions were
built together, so the fix was already compiled when the reproduction was run. On unfixed master
10 of the new test's 20 cases fail; with the fix all 31 of Siril's tests pass. The NaN case
passes on both, so it shows the behaviour but not a fault. Quality is covered by the test only.
Issue #2004 was rechecked: open, unassigned, no merge request. The screens were not built or run.

After review: the warning is now given before the early return, so it still appears when no frame
has data (36 such warnings from the new test on both builds), and the test includes `string.h`. Built and
run again with the same results; `docs/upstream/siril-2004-logs/` has the logs (the build logs are of
the changed files being recompiled, not whole builds; paths shortened). The branch
`fix-2004-percent-filters` is ready on the desktop, in `siril-2004/submit`, not pushed.

## Submission steps

1. Sign in to GitLab and fork https://gitlab.com/free-astro/siril (a public fork).
2. Push `fix-2004-percent-filters` to the fork.
3. Open a merge request to free-astro/siril `master` with the title and text in
   `docs/upstream/siril-2004-merge-request.md`, keeping `Draft:`, "allow commits from members" ticked.
4. Once their pipeline has run, mark it ready.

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
measure with no frames missing (NaN and infinity are below). With no data at all the result is 0, as lower-is-better does
now; the filters refuse every frame either way. The existing warning now also appears for the
higher-is-better measures, which is right.

**Callers.** All 18 calls are in `sequence_filtering.c`, `stacking.c` and `registration.c`; each only
passes the result to the matching filter (the commands also log it). None tests for `DBL_MIN`
or `DBL_MAX`. With no data, roundness and quality are refused before the threshold is read, and
the star-count filter turns it into an integer: 0 from `DBL_MIN`, 0 from 0.

**NaN and infinity.** Neither is expected in real data; this is from reading the code.
- NaN: now goes into the sort, where its place is undefined. After, it is left out, as in the k-sigma
  function. The roundness, FWHM, weighted FWHM and quality filters already refuse it.
- Infinity: counted as a measurement before and after. With a lower-is-better measure and
  frames missing, it now hides the stand-ins behind it, so they are counted; after, they aren't.

**Left alone, on purpose:**
- Percentages over 100 from a command are refused neither where they are parsed nor where they are
  used, and index outside the array now and after. 0% or less, or NaN, means no filter. Worth telling the maintainers, not fixing here unasked.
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
   `-filter-nbstars=90%`. More frames than the hand count must be
   kept; `2.22507e-308` in a verbose log would confirm the cause but isn't required.
   **If too many frames aren't kept, stop and report.**
2. **The same script after the fix:** finite thresholds, the kept count worked out by hand,
   failed frames still refused, and the missing-data warning.
3. **Unchanged cases, before against after:** FWHM, weighted FWHM and background with missing
   frames; all six with none missing; one k-sigma run; fixed values. Logged thresholds identical.
4. **A Criterion test** in Siril's own `src/tests/`, registered in its `meson.build`, as their
   guide asks: the public `compute_lowest_accepted_*` and `compute_highest_accepted_fwhm`
   functions on a made-up sequence. Covers missing at the front, in the middle and at the end,
   few and many missing, quality, one measured frame, none at 100% and none missing. All six
   measures; 0%, 1%, 50%, 99% and 100% (0% only in the function: commands ignore it). Star counts
   sharing the threshold: all frames on it pass (`>=`), as now, so the kept count can exceed
   the percentage without being this fault; checked with none missing too, identical before
   and after. One NaN case, and one infinity case with frames missing. The missing-data cases must fail on
   unfixed master; the unchanged ones must pass on both. (Upstream tests are allowed for this work; none goes into TelescopeYoke.)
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

## Settled

- Missing values are left out, rather than counted from the front.
- No caller relies on the old `DBL_MIN` result (above).
- The 100% read before the array goes in this change: the same lines fix it.
- The patch and the merge request text are committed here for review before anything is sent.
