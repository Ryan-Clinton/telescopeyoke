# Tabby's star as a flagship programme

Written 2 December 2026, for review. `docs/tabby-plan.md` is the test as
it stands, and `docs/tabby-programme.md` is the work to make the instrument
fit for it. This page widens both: what is known today, what we can add
that nobody else has, and the order to do it in. Nothing here goes on
the site, to the authors, to AAVSO or to Zenodo without Ryan's go.

The aim is to be a source worth citing for what happens with KIC 8462852 in
2027, because of our own measured evidence and calculations that can be
checked. It does not need a discovery to succeed: a careful result of
"no transit at this depth on these nights" counts.

## What is known (checked 2 December 2026)

Each item has been read at its source, and what was read is said.

- **The companion.** Madurga-Favieres et al. 2026 (MNRAS 550, stag1273;
  arXiv 2607.20643; the PDF has been read). The evidence:
  - One TESS transit in sector 15: 1.1% deep, about 21 h long,
    mid-time 2458730.164 ± 0.004 BJD.
  - With radial velocities, the mass is 9.4 (+4.9/−4.1) M_Jup, at 2.3σ.
  - The paper assumes the previous transit fell in a Kepler gap or
    inside one of Kepler's deep dips. That leaves five period windows
    (its Table 1). LCO watched windows 1 and 2 in April and May 2025
    and narrowed them (Table 3).
  - The three windows still ahead:

  | Window | Period | Transit (Table 1, UTC) | BJD in Table 1 |
  |---|---|---|---|
  | 3 (the likeliest) | 1301.0–1303.6 d | 18–23 Oct 2026 (past) | 2461332.2–2461337.3 |
  | 4 | 1345.648 ± 0.008 d | 15 Jan 07:47 to 16 Jan 08:15, 2027 | 2461419.8–2461421.8 |
  | 5 | 1367.3–1368.3 d | 28 Feb to 2 Mar 2027 | 2461464.8–2461466.8 |

- **Window 4, settled from Kepler's own data** (`./ty keplerwindows`,
  2 December 2026; 18 long-cadence files from MAST, PDCSAP, quality 0).
  Applying the paper's rule (each earlier pass falls in a Kepler gap, or
  where Kepler is already dimmed) to periods of 776 to 2000 d:
  - **All five windows in Table 1 come back** (the ranges below are from the first version, e52ac38, which measured depth against the quarter's median; the local-baseline version, df21056, widens each edge by 0.2-0.3 d, and its ranges are the ones on the public page, `docs/tabby-page.md`; 8 December 2026):

    | Paper's window | Rebuilt range | Why it is open |
    |---|---|---|
    | 1 | 1029.69–1031.46 d | gap |
    | 2 | 1034.41–1035.52 d | dip |
    | 3 | 1300.60–1303.65 d | gap |
    | 4 | 1345.53–1345.74 d | dip |
    | 5 | 1366.28–1368.10 d | gap |
  - **Window 4 is not a slip.** At 1345.648 d the earlier pass lands at
    BKJD 1205.87 (April 2012), where Kepler has data and its own dip,
    about 20 h long and deepest at BKJD 1205.91: the paper's "~0.4 per
    cent" event. Its depth depends on the baseline it is measured
    against:
    - against the quarter's median, about 0.35%;
    - against a straight line fitted 0.6-2 d either side, 0.18 ± 0.03%,
      because the flux round it is already low.

    Either way, the TESS transit is 3 to 6 times deeper.
  - **Table 1's "0.0 (23 min)" is still not explained.** At the bottom of
    the dip Kepler lost two cadences (BKJD 1205.93 and 1205.97, quality
    flags 32816 and 148, which include a reaction-wheel desaturation) and
    flagged two more (quality 16). That leaves 2.4 h without a quality-0
    point, or about 1 h with none at all. Neither is 23 min.

    A thruster firing at the very bottom of the dip is a caution in its
    own right. The dip lasts about 20 h, so it is not the firing itself,
    but the detrending round it needs checking (workstream 1).
  - The Mysteries Department's "excluded by Kepler" is therefore true for
    a 1.1% transit and wrong under the paper's own rule. The question
    that matters is whether one object can block a third or less of the
    light in Kepler's band that it blocks in TESS's, seven years apart.
  - Rebuilt mid-transit times: 2461421.22-2461421.64, 15 January
    17:17 UTC to 16 January 03:22 UTC, and the transit runs about 10.5 h
    either side of that.
    - Table 1's BJD start (14 January) and its UTC start (15 January)
      differ by a day.
    - Our watch window, 14 January 07:10 to 16 January 07:10 UTC,
      covers every evening the transit touches.
    - Dates here now come from `./ty keplerwindows` (astropy, TDB to
      UTC), not from working by hand.
  - **An open window that is not in the paper: 1354.6-1356.0 d.** Kepler
    has a 2.6 d gap at BKJD 1185.3-1187.9; counted as open, as here, when
    Kepler covers under half the transit.
    - Mid-transit 2461439.38-2461442.14, which is **2 February 21:10 UTC
      to 5 February 15:20 UTC, 2027**. With half the transit either side,
      the window runs 2 February 09:34 to 6 February 02:22 UTC.
    - It agrees with the Mysteries Department's 1354.4-1356.1 d, who
      found it first; this is an independent reproduction.
    - An earlier version of this page said "2 to 4 February", which was
      a slip worked by hand.
  - **The result does not depend on the choices made.** Every one of the
    six windows survives each of these:

    | Change made | Paper's five windows | 1355 d |
    |---|---|---|
    | PDCSAP or raw SAP flux | all survive | survives |
    | Quality 0 or every point kept | all survive | survives |
    | Ruling out 1.1% or 0.35% | all survive | survives |
  - **TESS cannot cut it.** The TESS sectors at MAST (14, 15, 40, 41,
    53, 54, 55, 74, 80, 81, 82) cover first-return periods of 660-716,
    1014-1094, 1583-1609 and 1750-1829 d. None covers 1290-1400 d, whose
    first return fell in March to July 2023. So TESS cannot remove
    1355 d, nor windows 3, 4 or 5.

    Sector 53 (1014-1039 d) does cover windows 1 and 2, which the paper
    says fall "right before sectors 54 and 55". It needs looking at.
  - **The radial velocities are not yet applied.** The paper's period
    posterior is 1211 (+89) d. On that alone 1355 d is no less likely
    than window 5 (1368 d), which the paper keeps. So why 1355 d is
    missing is **still not known**. This is now a fair question for the
    authors (Ryan's decision).
  - **The "dip" rule is too loose.** With the local baseline, 377 narrow
    ranges count as "inside a dip", because any dip significant at
    3 sigma qualifies. The paper's own words are "one of the deeper
    photometric dips". The windows it lists, and 1355 d, are all
    gap windows except 2 and 4. A rule for what counts as deep is
    owed: either the paper's own figure, or one chosen and stated.
- **October 2026 (window 3).** The Mysteries Department says AAVSO
  observers had at least one good point inside a 21 h transit over 74% of
  the window. They say periods of 1301.0–1301.44 d and 1302.0–1303.6 d
  are "disfavoured", which they rate "Suggestive", and they leave
  1301.44–1301.99 d open. These are their figures; we have not
  reproduced them. We took no frames in that window (our first 183M
  look was 21 November).
- **Gaia DR4.** The archive opened today at 12:00 CET. The paper
  predicts an astrometric signature of α = 50.4 ± 16.3 µas, an S/N of
  1.5 ± 0.5. It calls that "a detectable signal", but at S/N 1.5 a
  null result in DR4 is the likeliest outcome and would say little. It
  is worth a careful look today. It is not, as the review called it,
  the critical item. The paper also found the M-dwarf neighbour's DR3
  RUWE was 1.156, slightly high.
- **The ring.** Zhu and Liu (arXiv 2610.34806) propose a ring round a
  smaller planet. By their own figures the ring is only "marginally
  favoured" (ΔBIC < 2), from one transit of "relatively poor data
  quality", and the feature that drives it may be a spot crossing.
- **Recurrence of the dips.** Socas-Navarro (arXiv 2609.02726, not yet
  peer reviewed) finds a Bayes factor of 44.9 for the dip families
  recurring with a period of about 781.6 ± 80 d. It concerns the
  irregular dips, not the companion, and he says it "does not prove"
  recurrence.
- **Others watching:**
  - AAVSO observers;
  - the Mysteries Department, whose archive work is thorough and partly
    behind a beta membership;
  - Bruce Gary's group, whose historical work is the precision standard.

  What we can add is our own observatory, our own raw frames, and code
  anyone can run.

## The workstreams, in order

Each workstream says what it is and when it counts as done. Those marked
**no sky** use archives or kept frames, so they can be done on cloudy days.

### 1. Settle window 4 before 14 January (no sky; first; begun 2 December)

Download Kepler's long-cadence light curve and the TESS sectors from
MAST, then rebuild Table 1 from the paper's own rule: a previous
transit in a gap or inside a deep dip.

**Done when:**
- for each window, the Kepler data at its earlier passes are on a
  plot, with the gaps marked;
- it says whether 1345.648 d and 1355 d are allowed, and why;
- the 0.4% Kepler event the paper cites is found and measured.

If window 4 turns out to be a slip, the question to send the authors
is written down (sending it is Ryan's decision). 2–6 February then
becomes a watch window in `programmes/tabby.toml`, as a separate
change that says why.

Until then, the January window stays, and nights either side of it are
baseline nights anyway.

### 2. Gaia DR4 (no sky; today or this week)

- Fetch DR4's records for KIC 8462852 and its M-dwarf neighbour by DR3
  source ID: RUWE, excess noise, any non-single-star or acceleration
  solution, and the epoch astrometry.
- Keep the queries and the answers as records (`records.write`,
  stamped).
- Set what DR4 shows against the paper's α = 50 µas, and work out what
  DR4 could have detected at Tabby's G magnitude before reading
  anything into a missing solution.

**Done when:** a short note says whether DR4 strengthens or weakens the
companion, or leaves it as it was, with its limits.

### 3. The instrument (`docs/tabby-programme.md`, items A1–A7 and S1–S5)

This keeps everything already planned there. The review asked for four
changes, and they are taken here:

- **Baseline.** Three nights give a first estimate of the noise. They
  are not enough to qualify the instrument. Qualifying needs at least
  ten independent nights at 25–45°, with the night-to-night noise
  reported with its confidence interval.

  By 14 January there will be fewer than ten. So January is observed
  whatever the count, and its result says what depth the nights could
  have seen.
- **Choosing and checking the comparison stars on different nights.**
  The comparison set is chosen from some nights and judged on others,
  so a star is never picked by the same data that prove it steady.
- **A known transit as the benchmark.** Before asking whether we can
  see an unknown 1.1% dip, show we recover a known transit of about
  1% from here. `./ty transits` lists the candidates. One clear night
  counts.
- **An outside check.** Measure the same frames with Photutils or
  AstroImageJ and compare depth, scatter and night-to-night
  repeatability with our pipeline.

  **Done when:** the two agree within their errors, or the difference
  is explained.

The 22 November L night is the first job here. It moved 38 mmag when
re-measured, on a different set of frames, and the 21 and 22 November
L nights now differ by 70 mmag. Until that is explained, the L baseline
is not trustworthy.

#### Which brightness measurements stand

Kept as they were made, and marked (19 December 2026). Until 24 November (f266206)
hot-pixel cleaning cut the cores of stars, by 11-23% in a tight aperture.

| Night | Filters | Kept measurement | Standing |
|---|---|---|---|
| 17 October, 2 November | colour camera | made the same night | provisional: before the fix |
| 21 November | L | same night | **wrong by 60-70 mmag**: measured again on 20 December, the difference from 22 November is 2 mmag ([record](nights/2026-12-08/tabby-aperture-check.md)) |
| 21 November | B, R, G | same night | provisional: before the fix, not measured again |
| 22 November | L | again on 2 December | stands; agrees with Photutils within about 11 mmag |
| 22 November | B, R, G | same night | provisional: before the fix, not measured again |
| 28 November | L | 2 December | stands; agrees with Photutils within about 11 mmag |
| 5 December | L | same night | **cannot be judged**: stars 10-17 px wide; the aperture figure (+167 mmag) is wrong |

The records carry these marks (`starwatch.py tabby --mark`), and no baseline, dip,
colour or gate uses a marked night. That leaves 22 and 28 November in L standing,
neither at the window nights' altitude, so the gate stands at 0 nights of 10.

The B, R and G of 21 and 22 November agreeing within 2 sigma is therefore no
check of the method: both nights have the same fault. The provisional 183M nights
are measured again when Photutils takes over, not before; the colour camera's
are not needed.

### 4. How completely each period is covered (no sky to build; then every night)

Planting the proposed transit at each possible period and timing and
seeing whether our looks would have caught it. For each period, this
gives the chance that our looks would have seen the transit, from the
real times of the looks, their measured noise and the correlated
noise. It is built as `starwatch.py` reporting a curve, not a new
script.

**Done when:**
- a planted transit is recovered where the curve says it should be;
- the report never says "excluded" for a whole window on the strength
  of a few hours.

This replaces "excluded for the hours watched" with the figure that
matters. It also says which future nights would teach the most.

### 5. Reproducing the TESS transit (no sky; after 1–4)

Fetch the sector 15 light curve (TIC 185336364) and reproduce the
1.1%, 21 h transit with documented detrending.

**Done when:**
- the depth, duration and time agree with the paper within its errors,
  under at least two detrendings;
- the transit survives the detrending, or it does not.

Comparing it against the ring and dust models is worth doing only if a
single broadband transit can actually tell them apart, so that is
checked first.

### 6. The public page (telescopeyoke owns it; 8 December 2026)

Ryan, 8 December 2026: telescopeyoke owns the research page's words,
figures, pictures and data; the ryanclinton.uk session only publishes
it. He wanted it "like signal search" in kind (serious, original research a
visitor can read), not in machinery. The frozen-plan, draft and rounding
rules built on 23 November were agents' rules, not his, and are gone.

- **Live:** https://ryanclinton.uk/astro/tabby/ (`/astro/tabby/plan/`
  redirects there; the menu, the research row and `/astro/targets/tabby/`
  link to it).
- **Words:** `docs/tabby-page.md`, a `+++` TOML header (title, summary,
  version, date, `commit = "COMMIT"`, status, one `[[revisions]]` a
  version) then Markdown from `##`, no raw HTML. A caption is the italic
  paragraph after its figure.
- **Figures and data:** `./ty tabbypage` draws them from the records into
  `cache/tabby-page/` (about 15 s): `field.jpg`, nine SVGs 600 px wide,
  `figures.json` (the numbers the words quote) and the downloads
  `tabby-nights.csv`, `tabby-batches.csv`, `tabby-open-periods.csv` (no
  altitude beside a time).
- **Updating it:** after a night or a finding, run `./ty tabbypage`, change
  the words, add a `[[revisions]]` line and bump `version`, commit and push,
  then post:

      H=$(git log -1 --format=%h); D=cache/tabby-post/tabby/plan
      sed "s/^commit = \"COMMIT\"/commit = \"$H\"/" docs/tabby-page.md > $D/report.md
      cp cache/tabby-page/*.svg cache/tabby-page/*.csv cache/tabby-page/field.jpg $D/
      cd cache/tabby-post && rsync -rtR tabby/plan/ ryanclinton-tabby: \
        && touch READY && rsync READY ryanclinton-tabby:READY && rm READY

  The folder name `tabby/plan/` is the site's; only the public address is
  `/astro/tabby/`. It is live within a minute; check the commit shows on
  the page. A post that does not appear was set aside: ask the site session
  (claude-link, `ryanclinton-uk-*` on the desktop) for the reason. The
  folder takes `report.md`, SVG/PNG/JPG/WebP, PDF and plain UTF-8 CSV.
- **Phones:** figures are drawn at 600 px and shown about 350 px wide, so
  labels are scaled 1.35 (`SCALE`); check a change at 350 px in headless
  Chrome before posting.
- Every number on the page comes from the records or the archives, never
  typed by hand; ChatGPT's audits of it (8 December, rounds 1-4) were
  checked point by point.

### 7. Other observers and the AAVSO (8 December 2026)

- **Comparison.** The AAVSO International Database is searchable at
  https://apps.aavso.org/v2/data/search/photometry/ (scripted fetches get
  a Cloudflare challenge: read it in Ryan's Chrome). Query
  `?target=KIC+8462852&start_date=JD&end_date=JD`, 25 rows a page
  (`&page=N`). DFS (Johnson B, V, Cousins R, near nightly), DUBF (B, V, R)
  and FJQ (B, V, I) were active in November-December 2026. Observers
  differ in zero point (B by about 0.19 mag between DUBF and DFS):
  compare changes, not levels.
- **First result** (`docs/nights/2026-12-08/tabby-vs-aavso.md`): the star
  held 11.818-11.843 in V on 13 of 14 AAVSO nights, 20 and 22 November
  included, so instrumental error is the leading explanation of our
  21 November L level (70 mmag low); not settled, since nobody measured the
  21st and the nights either side are different observers.
  Measured again independently (Photutils, 8 December,
  `docs/nights/2026-12-08/tabby-aperture-check.md`): 21, 22 and 28 November
  agree within about 11 mmag in apertures of 14 px and up, so the 70 mmag
  is not in the frames; the likely cause is the 21 November record, made
  before the 24 November core-cutting fix and never measured again. Next:
  measure 21 November again once the L flat has its flat-dark: done on 20 December, and the 70 mmag is gone
  ([record](nights/2026-12-08/tabby-aperture-check.md)).
- **Submitting** (Ryan's decision; recommended, not yet). Needs his free
  AAVSO account and observer code (his to make). Submission is through
  WebObs in the AAVSO Extended File Format, as observer RCIA (account and
  observing site set up 8 December 2026: Ballymoney back garden, 150P). The route needs no new
  filter: AAVSO staff count a luminance filter as clear, reported as CV
  when reduced against the V magnitudes of AAVSO's comparison stars (VSP)
  or CR against R; the colour filters go as TG (against V), TB (B) and TR
  (R). Never as V, and never on Gaia's G scale. Before a first submission,
  our own measurement must stand up on its own: a fixed set of comparison
  and check stars, the check stars steady within their errors, honest
  errors, and the 21 November cause found. Agreement with other observers is
  supporting evidence, not a test to pass: passbands and zero points
  differ, and tuning ours to theirs could hide a real change. The BAA
  passes its data to the AAVSO, so send to one only.
- **Zenodo** (Ryan's decision; recommended): one pre-transit release,
  5-10 January 2027 (page, data, figures, code version), the DOI then on
  the page. The website stays the living record either way.

## What this needs from the sky

Nothing more than what is already set: one short guided L look on every
clear night at 25–45°, without displacing a patrol night, and the S-items
in the programme. Tonight's is the first look under the new rules, at
about 22:00.

## Ryan's decisions

- A Zenodo release before 14 January (recommended, 5-10 January).
- Writing to the authors about window 4, once workstream 1 has an answer.
- The first AAVSO submission, once our own checks pass (section 7).
- Adding 2–6 February as a watch window, if workstream 1 supports it.
