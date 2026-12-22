+++
# Source of a page on ryanclinton.uk, kept here for review. Its picture and data links work there, not here.
title = "Tabby's star (KIC 8462852): independent photometry and the 2027 transit windows"
summary = "KIC 8462852 from a 150 mm reflector in Northern Ireland: the proposed companion's transit windows rebuilt from Kepler's own data, what Kepler leaves open that the paper doesn't list, and my own photometry of the star so far, with its problems shown."
version = "1.5"
date = 2026-12-20
commit = "COMMIT"
status = "interim"

[[revisions]]
version = "1.0"
date = 2026-12-08
note = "First version: the windows from Kepler, the TESS transit, four L nights and four-filter looks on two nights."

[[revisions]]
version = "1.1"
date = 2026-12-08
note = "TESS transit dated 3 September 2019 (was 13); lead author's initial; what 'gap' covers; why the rebuilt ranges differ from my first run; limb darkening; the data as CSV."

[[revisions]]
version = "1.2"
date = 2026-12-08
note = "My nights set against the AAVSO's: the star steady in V either side of 21 November; the Mysteries Department linked."

[[revisions]]
version = "1.3"
date = 2026-12-08
note = "The four L nights measured again with Photutils: 21, 22 and 28 November agree within about 11 mmag, so the 70 mmag is in my measurement, most likely a stale 21 November figure made before a fix; 5 December can't be judged."

[[revisions]]
version = "1.4"
date = 2026-12-20
note = "How well one night compares with another: about 20 mmag, not about 10. Measured again on every frame, the two good nights differ by 19 mmag, and so do the check stars."

[[revisions]]
version = "1.5"
date = 2026-12-20
note = "21 November measured again: the 70 mmag drop was a fault in my kept figure, not the star."
+++
## The star

![The field round Tabby's star from my own telescope, with Tabby circled in orange and the ten stars nearest it in brightness circled in blue](field.jpg)

*Tabby's star (orange) in my own stack: 212 seconds of 4-second L-filter frames taken on 5 December 2026 with a 150 mm reflector and a cooled ZWO ASI183MM camera, at 1.47″ a pixel. The blue circles are the ten stars in the field nearest Tabby in brightness, the kind of star each night is checked against. Orientation as the camera saw it.*

KIC 8462852, known as Tabby's star or Boyajian's star, is an ordinary-looking F-type star in Cygnus, about magnitude 11.8: far too faint to see without a telescope, easy for a small one. Between 2009 and 2013 the Kepler spacecraft watched it almost without a break and caught it fading by up to 22%, at irregular times, for days at a stretch. Stars like it don't do that. It was found by volunteers on the Planet Hunters project and written up by Tabetha Boyajian and colleagues in 2016 under the title "Where's the flux?". Ten years on, dust is the explanation most astronomers favour, but no model accounts for all of it.

![Kepler's four-year light curve of KIC 8462852, flat at 1.0 apart from a 16% dip near day 792 and a cluster of dips down to 22% near day 1519](kepler.svg)

*Kepler's light curve, as published at MAST (PDCSAP flux, quality-0 points only, each quarter divided by its median, 0.1-day means). Flat to within a fraction of a percent for years, then the two famous events: 16% at day 792 (March 2011) and 22% at day 1519 (February 2013). 56,346 points.*

## The companion

In 2026 Madurga-Favieres and colleagues proposed something much more specific than dust: a giant companion, about 9 times Jupiter's mass, in an orbit of a few years. The evidence is one transit. In September 2019 TESS saw the star dip by 1.1% for about 21 hours, a smooth, symmetric dip of the kind a planet makes, quite unlike the ragged Kepler events.

![TESS sector 15 light curve round 3 September 2019: a symmetric dip about 1.1% deep and just under a day long, with the paper's 21-hour, 1.1% transit drawn over it](tess.svg)

*The transit in TESS's own data (sector 15, 2-minute cadence, PDCSAP flux, quality 0), normalised outside ±0.7 days. Grey: every point. Blue: hourly means. Red: a box 1.1% deep and 21 hours long, centred on the paper's mid-time. Taking the middle half of the transit, I get 1.11% below normal, which agrees with the paper.*

The paper combines that transit with the star's radial velocities, which give the mass: 9.4 (+4.9/−4.1) Jupiter masses. The 2.3 sigma refers to that mass estimate, the velocity signal, not to the TESS dip itself. So the companion is a hint, not a finding. What makes it testable is that if it's real, it passes in front of the star again, and the paper says when it could.

## When it could come back

With one transit the period isn't known. The paper narrows it with a simple rule: every earlier pass must have fallen where Kepler wasn't looking, or inside one of Kepler's own dips. Otherwise Kepler would have seen it. Adding TESS's later sectors and other ground-based photometry, it lists five possible period windows (its Table 1). Windows 1 and 2 were watched by Las Cumbres Observatory in 2025 and narrowed. Window 3 fell in October 2026. Windows 4 and 5 are this winter.

I wanted to see whether I could get the same windows from Kepler's own data, with code anyone can run. I downloaded the 18 long-cadence Kepler files from MAST and applied the paper's rule to every period from 776 to 2000 days, in steps of 0.01 days. At each earlier pass, the code measures Kepler's flux against a straight line fitted 0.6 to 2 days either side. It counts the pass as "seen" if that rules out a 1.1% dip at three sigma, with correlated noise allowed for. A pass counts as a "dip" if Kepler is significantly down there already, but by less than 1.1%. Everything else that isn't "seen" counts as a "gap". That includes three different cases: Kepler covers less than half the transit; there isn't enough data either side to fit a baseline; or the data are too noisy, or already too deep, to rule a 1.1% transit out. So "gap" means "not ruled out", not always "no data". For the ranges named on this page I've checked which case applies, and the next figures show it.

| The paper's window | Period (paper) | My rebuild from Kepler | Why Kepler missed it |
|---|---|---|---|
| 1 | about 1030 d | 1029.52 to 1031.65 d | a gap in the data |
| 2 | about 1035 d | 1033.96 to 1035.40 d | gaps, with a dip |
| 3 | 1301.0 to 1303.6 d | 1300.32 to 1303.93 d | a gap |
| 4 | 1345.648 ± 0.008 d | 1345.48 to 1346.07 d | inside a shallow dip |
| 5 | 1367.3 to 1368.3 d | 1366.04 to 1368.32 d | a gap |

All five come back, with my ranges a little wider than the paper's. They are also 0.2 to 0.3 days wider at their edges than my first run of 2 December. That run measured the depth against the quarter's median. This one uses the straight-line baseline either side and allows for correlated noise, which is more cautious about ruling a pass out. That says the code applies the rule the way the paper does. It doesn't say it reproduces every choice in the paper, and the next figure shows why.

![Three rows of open period ranges from 1000 to 1400 days: the paper's five windows in red, the ranges where Kepler had a gap in blue, and hundreds of narrow ranges inside Kepler dips in orange](windows.svg)

*Every period from 1000 to 1400 days that Kepler leaves open under the rule, as my code finds them. Red: the paper's five windows. Blue: 50 ranges where an earlier pass falls in a Kepler gap. Orange: 377 narrow ranges where it falls inside a Kepler dip. The grey band is the periods TESS's later sectors could have caught. The green band (1290 to 1400 days) is periods whose first return came in March to July 2023, when TESS wasn't looking at all.*

Two things stand out.

**The "dip" rule is too loose as I've written it.** Any dip significant at three sigma counts, so almost every period has a dip somewhere. The paper's own words are "one of the deeper photometric dips", which is stricter, but it doesn't give a number. Until I pick a threshold and say what it is, the orange row is an upper bound, not a result. Windows 2 and 4 are the only ones of the paper's five that depend on a dip.

**Kepler alone leaves more open than the paper lists.** Kepler is blind to several gap ranges the paper doesn't give, and TESS never looked at them. The widest are around 1355 days and 1390 days.

![Kepler's flux round the earlier pass at five periods: none at windows 3 and 5, a gap at 1355 and 1390 days, and partial coverage at 1359 days](gaps.svg)

*Kepler round the place each period's earlier pass falls (shaded: the 21-hour transit). At windows 3 and 5, and at 1355 and 1390 days, Kepler has no data inside the transit at all. At 1359 days it covers 35%, less than the half the rule asks for, so that one counts as open too, but only just.*

- **1354.6 to 1356.0 days.** Kepler has a 2.6-day gap there. It would put a transit between 2 and 6 February 2027. Another group, the Mysteries Department, found this range first, at 1354.4 to 1356.1 days. Mine is an independent reproduction of theirs, not a new find.
- **1389.1 to 1390.3 days.** Same kind of gap, putting a transit between 12 and 15 April 2027. I haven't seen this one mentioned anywhere.
- **Narrower ranges** at 1358 to 1360 and 1371 days, in February and March 2027.

I don't know why the paper leaves these out. The most likely reason is the part I haven't redone. The paper also uses ground-based photometry and its radial-velocity period estimate, 1211 (+89) days, and either could close them. So these are periods photometrically allowed by Kepler and TESS alone, not new candidate orbits. Checking them against the published ground-based record is the next piece of archive work.

### Window 4 rests on a very shallow dip

At the paper's period for window 4, 1345.648 days, the earlier pass lands in April 2012, where Kepler was looking. So the window survives only because Kepler was already dimmed there.

![Kepler's flux round April 2012 at window 4's earlier pass: a dip about 0.2% deep lasting most of a day, far shallower than the 1.1% box drawn for comparison](window4.svg)

*Kepler's flux round window 4's earlier pass (shaded: 21 hours). Green: the straight line through the flux 0.6 to 2 days either side. Red: what a 1.1% transit would look like against it. The dip there is 0.18% ± 0.03% deep against the line (the error from Kepler's own flux errors, raised for correlated noise) (82% of the transit covered). Measured against the quarter's median instead, it's about 0.35%, because the flux round it is already low.*

The paper calls it a dip of about 0.4%. Either way, the TESS transit is 3 to 6 times deeper. So window 4 asks whether one object can block a third or less of the light in Kepler's band that it blocks in TESS's, seven years later. For a solid, opaque body the depth changes only a little between bands: limb darkening differs with wavelength, and light from a nearby star blended in can dilute it differently. Neither comes near a factor of 3 to 6 for a star like this. Dust can do it. A further caution: at the bottom of the dip Kepler lost two readings, one at a reaction-wheel desaturation (a thruster firing), and flagged two more. That leaves 2.4 hours without a clean point. The paper's Table 1 gives that pass's coverage gap as "0.0 (23 min)", and I can't reproduce the 23 minutes.

### Does it depend on my choices?

I re-ran the scan three ways:

- with Kepler's corrected (PDCSAP) or raw (SAP) flux;
- with only clean (quality 0) points or every point;
- ruling out a 1.1% or a 0.35% transit.

The paper's five windows and the 1355-day range survived every one of these changes. I haven't run the same tests on the 1390-day range or the narrow ranges. And none of this tests the loose dip rule above, which is the choice that matters most.

## The windows still ahead

![A timeline from January to May 2027: window 4 in mid-January and window 5 at the end of February from the paper, and blue ranges in early February, mid-February, early March and mid-April that Kepler also leaves open](campaign.svg)

*When the transit could fall in 2027. Each bar runs from the earliest possible middle of the transit minus 10.5 hours to the latest plus 10.5 hours. Red: the paper's windows. Blue: ranges Kepler alone also leaves open (0.5 days wide or more).*

| Window | Transit could fall (UTC) | From |
|---|---|---|
| 4 | 15 Jan 12:00 to 16 Jan 10:00 | paper |
| 1355 d | 2 Feb 10:40 to 6 Feb 01:55 | Kepler |
| 1359 d | 10 to 14 Feb | Kepler |
| 5 | 27 Feb to 2 Mar | paper |
| 1390 d | 12 to 15 Apr | Kepler |

All of these times include the half-transit either side of the middle. "Kepler" means open by Kepler alone; the 1355-day range was found first by the Mysteries Department. At the paper's window 4 period the middle falls between 22:40 and 23:25 UTC on 15 January.

**What TESS can and can't do.** None of TESS's sectors (14, 15, 40, 41, 53, 54, 55, 74, 80, 81 and 82) caught a first return for periods of 1290 to 1400 days, so TESS can't close windows 3, 4 or 5, or any of the extra ranges. Sector 53 does cover windows 1 and 2, which the paper places "right before sectors 54 and 55". I haven't checked that yet.

January is a hard window from here. Cygnus is low in the north-west after sunset in mid-January, so the useful time is short each evening. I'll watch whatever part of it the sky allows and say exactly which hours were covered.

## What I can measure

A 1.1% transit takes away 12 millimagnitudes. To see that at three sigma, the star's brightness has to repeat from night to night to within about 4 mmag, across nights and across the window. Each look is ten minutes of 4-second guided frames, kept on the same pixels with no dithering, and measured in batches of ten frames. The calibration fits the field's stars to Gaia's catalogue, and Tabby is held out of the fit that sets its own scale.

![Four nights of Tabby's star in the L filter: each night's batch measurements as grey dots and the night's median as a blue bar, with 21 November about 0.07 magnitudes fainter than the other three](photometry.svg)

*Every batch (grey) and each night's median (blue), in L with the 183MM, on Gaia's G scale. The figure along the bottom is each night's batch standard deviation. The green band is 12 mmag wide, the depth of the proposed transit, drawn round the median of the four nights.*

| Night | Median magnitude | Batch scatter | Batches |
|---|---|---|---|
| 21 November | 11.881 | 0.011 | 8 |
| 22 November | 11.811 | 0.014 | 8 |
| 28 November | 11.822 | 0.009 | 8 |
| 5 December | 11.805 | 0.008 | 6 |

Within a night the scatter is already down to about 10 mmag. Between nights it isn't: the four medians span 76 mmag, and 21 to 22 November alone differ by 70. That's six times the transit I'm looking for.

I don't yet know how much of that is the measurement and how much is the star. Tabby does vary by a few percent over months, as well as dipping. But 70 mmag in one day would be a big event, and nobody else reported one. There's also a clear sign of a measurement problem: re-measured from a different set of frames, 22 November moved by 38 mmag. Until that's understood, these four nights show what the setup can do within a night, not the star's level from night to night.

Other observers settle most of it. The AAVSO International Database holds 118 measurements of the star from 15 November to 7 December 2026. In Johnson V, observer DUBF has 11.833 on 20 November and DFS has 11.828 on 22 November, either side of my faint night. On ten of DFS's eleven nights the star stays between 11.818 and 11.843. So the star was steady to within about 25 mmag while my 21 November reading fell 70 mmag. So the leading explanation is my measurement, not the star. It isn't settled: nobody measured the star on the 21st itself, the nights either side are two different observers, and their V isn't my L. Finding which step moved it is the first job.

My own frames now say the same. I measured the four L nights again with Photutils, an established photometry library, sharing nothing with my pipeline but the calibration frames: plain apertures on the raw-sized calibrated frames, every star centred on its own, against one fixed set of eight comparison stars, with eight more as check stars. Once the aperture is big enough to hold the whole star (14 pixels and up, at a star width of about 6 pixels), 21, 22 and 28 November agree to within about 11 mmag, and the check stars move by 7 mmag or less. The 21 November frames don't hold a 70 mmag drop.

| Change from 21 November, mmag | 14 px aperture | 18 px | 22 px | My pipeline |
|---|---|---|---|---|
| 22 November | −11 | −11 | −10 | −70 |
| 28 November | −1 | −3 | −5 | −59 |

The most likely cause is mundane. My 21 November figure was measured that evening, three days before I fixed a hot-pixel cleaning step that was cutting the cores off bright stars, costing them 11 to 23% of their light depending on brightness. 22 and 28 November were measured again after the fix; 21 November never was. On 20 December I measured both nights again with the same code and the missing calibration frame: 21 and 22 November now differ by 2 mmag, not 70. So the drop was in my kept figure, not the star. I didn't test which change since then moved it. The table and figure above still show the figures as first kept.

Two more things came out of it. Small apertures aren't safe on this field: under about twice the star width, Tabby moves by up to 53 mmag against the check stars' 13, most likely because the star images change shape across the field, differently each night. And 5 December, a soft night (star widths 10 to 17 pixels), doesn't settle at any aperture I tried, so it can't be used for the star's level. On those figures I put the night-to-night measurement at about 10 mmag. That was too good.

On 20 December I measured the nights once more, on every frame taken, with the comparison stars chosen again. Only 22 and 28 November passed the checks. They differ by 19 mmag, and the check stars moved against each other by 19 mmag between the same two nights, so that difference says nothing about the star. About 20 mmag from night to night is where the measurement stands, five times the 4 mmag the transit needs. I don't know the cause yet: the flat and the comparison stars themselves are both still possible. The figures are in the [20 December notes](https://github.com/Ryan-Clinton/telescopeyoke/blob/main/docs/nights/2026-12-20/photometry.md). The full numbers of the 8 December check are in the [night's notes](https://github.com/Ryan-Clinton/telescopeyoke/blob/main/docs/nights/2026-12-08/tabby-aperture-check.md).

![Tabby's star in L, B, G and R on 21 and 22 November, each with its batch scatter: L, B and G brighter on the 22nd, R fainter](colours.svg)

*The same two nights in four filters, each a short look of 5 to 8 batches (bars: the batch standard deviation). L, B and G come out brighter on the 22nd, but R comes out fainter. A real change in the star would usually move the filters together. The comparison stars' level against Gaia also shifted by up to 0.1 mag between filters on the 21st, so these are a check on the calibration more than a colour measurement.*

The two October nights, taken on an earlier colour camera without a filter, disagree by 0.22 mag. I've left them out.

## Before January

This is the work to make the measurement good enough to say something about the windows:

- **Find what moves the level by 20 mmag between good nights,** starting with the flat and the comparison stars.
- **Ten baseline nights or more** in L, at 25 to 45 degrees altitude, where the star will be in January. Their night-to-night noise is given with its uncertainty. If there are fewer by January, I watch the window anyway and say what depth those nights could have seen.
- **Choose and test the comparison stars on different nights,** so no star is picked by the same data that prove it steady.
- **Plant fake dips** of 0.25% to 5% in real frames and run them through the whole pipeline, to show what it recovers.
- **Recover a known exoplanet transit** of about 1% from here, as a benchmark.
- **Measure the same frames with independent software:** done with Photutils for the four L nights (above). Repeat it for every new baseline night.
- **For every possible period, give the chance my looks would have caught the transit,** from the real times and noise of the looks, rather than saying "excluded" on the strength of a few hours.
- **Check the extra Kepler ranges** against the published ground-based photometry, and set a stated threshold for "inside a dip".

A careful "no transit this deep on these nights" is a result. So is "this setup can't tell". Either will go here, with the data behind it.

## The data and the code

Everything on this page comes from public archives or my own frames. It's computed by TelescopeYoke, my open-source telescope software:
- `keplerwindows.py` rebuilds the period windows from Kepler;
- `starwatch.py` measures the star;
- `tabbypage.py` draws every figure here from their records.

Anyone with Python can run them on the same MAST files and get the same windows. The code is on [GitHub](https://github.com/Ryan-Clinton/telescopeyoke).

The numbers behind the figures, to download:

- [tabby-nights.csv](tabby-nights.csv): each look's median magnitude on Gaia's G scale, its batch scatter, the number of batches, and how the check stars behaved, with the Julian date, camera and filter.
- [tabby-batches.csv](tabby-batches.csv): every batch measurement.
- [tabby-open-periods.csv](tabby-open-periods.csv): every period range from 1000 to 1400 days that Kepler leaves open, whether as a gap or a dip, with the next mid-transit times in BJD and UTC.

## References

- Boyajian, T. S. et al. 2016, "Planet Hunters IX. KIC 8462852 – where's the flux?", MNRAS 457, 3988. [arXiv:1509.03622](https://arxiv.org/abs/1509.03622)
- Madurga-Favieres, C. et al. 2026, "Evidence for a giant companion orbiting Tabby's star", MNRAS 550, stag1273. [doi:10.1093/mnras/stag1273](https://doi.org/10.1093/mnras/stag1273), [arXiv:2607.20643](https://arxiv.org/abs/2607.20643)
- Kepler long-cadence and TESS sector 15 light curves: the Mikulski Archive for Space Telescopes ([MAST](https://archive.stsci.edu/)).
- The Mysteries Department, [Tabby's star](https://mysteriesdept.com/mysteries/tabbys-star): the 1354.4 to 1356.1-day range, and AAVSO coverage of window 3.
- The AAVSO International Database: observers DFS, DUBF and FJQ, 15 November to 7 December 2026. Kafka, S. 2026, Observations from the AAVSO International Database, https://www.aavso.org.
