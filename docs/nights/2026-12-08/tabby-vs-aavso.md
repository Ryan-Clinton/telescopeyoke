# Tabby's star: our L nights against the AAVSO's at the same time

8 December 2026. AAVSO International Database, photometry search for
KIC 8462852, JD 2461360-2461382 (15 November to 7 December 2026), read in
the browser (apps.aavso.org/v2/data/search/photometry/): 118 records.

Johnson V, one point a night, by observer:

| Night | DUBF | DFS |
|---|---|---|
| 16 Nov | 11.826 | |
| 18 Nov | 11.841 | |
| 19 Nov | | 11.840 |
| 20 Nov | 11.833 | |
| 22 Nov | | 11.828 |
| 24 Nov | | 11.841 |
| 25 Nov | | 11.831 |
| 27 Nov | | 11.818 |
| 30 Nov | | 11.843 |
| 1 Dec | | 11.830 |
| 2 Dec | | 11.836 |
| 3 Dec | | 11.876 |
| 4 Dec | | 11.839 |
| 5 Dec | | 11.821 |

DFS's quoted errors 0.006-0.009 mag. DFS's Cousins R over the same nights is
11.438-11.496 and Johnson B 12.508-12.578; FJQ adds V, B and I on 18, 26 and
28 November.

Ours (L on Gaia's G scale, `frames/Tabby/starwatch.json`): 21 Nov 11.881,
22 Nov 11.811, 28 Nov 11.822, 5 Dec 11.805.

What it shows:
- Measured: in V the star held within 11.818-11.843 on ten of DFS's eleven
  nights and all three of DUBF's, including 20 and 22 November either side
  of our 21 November.
- Inferred: instrumental error is the leading explanation of our
  21 November level, 70 mmag below our next night, not the star (the nights
  either side are different observers, and V is not our L). Not settled: nobody measured it
  on the 21st itself, and a one-night dip can't be excluded from these.
- DFS's 3 December V (11.876) stands 35-45 mmag off its neighbours, a single
  point, the size of the problem in ours.
- Observers differ in zero point (DUBF's B is about 0.19 mag brighter than
  DFS's), so a comparison across observers is of changes, not levels.

Next: re-measure 21 November four ways (`starwatch.py --compare`) and find
which step moves it.
