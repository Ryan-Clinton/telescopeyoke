# Looking for something new: the design

[README](../../README.md) · Guides: [First night](../first-night.md) · [Setup](../setup.md) · [Imaging](../imaging.md) · [Calibration](../calibration.md) · [Focus](../focus.md) · Science: [Discovery](../discovery.md) · [Validation](../validation.md) · [Data](../data.md) · Developers: [Contributing](../../CONTRIBUTING.md) · [Agents](../agents/README.md)

[The discovery specification](../discovery.md)

Why each choice was made, layer by layer. Where it stands is in the
[specification](../discovery.md); what has been measured is in
[results](results.md).

## What the rig can reach

| | |
|---|---|
| Telescope | Sky-Watcher 150P, 750 mm, f/5 |
| Camera | 183C, 2.4 µm pixels: 0.66″ a pixel, 1.0° × 0.67° field |
| Mount | EQ3 Pro GoTo, tracking unguided |
| Depth | **Measured** on the stacks of 6 to 16 October 2026 ([results](results.md#what-phase-0-measured)) |
| Sky | Ballymoney, 55° N. M31 passes 14° from the zenith |

The surveys we are up against, and where they stop:

| Survey | Depth | Sky | What it leaves |
|---|---|---|---|
| ASAS-SN | g ≈ 18.5, nightly | whole sky | complete only to about 16.7 at peak; crowded galaxy centres are hard for its 8″ pixels |
| ZTF | deeper than ours | northern sky every 2 nights; real-time public alerts. Its Bright Transient Survey takes spectra of almost every non-Galactic transient brighter than 18.5 | nights between its visits, crowded centres; its current run (ZTF 3) is scheduled to 31 December 2026 |
| Rubin (LSST), started 30 June 2026 | far deeper | **southern sky only** | M31 and the far north; it saturates near magnitude 16 |
| Professional M31 nova patrols (Ondřejov and others) | deeper than ours | M31 | weather and gaps; a clear Ulster night when Europe is cloudy |

## The other hunts, and why they wait

| Hunt | Odds of a first | When |
|---|---|---|
| Novae in M81 | low for this rig: they are found near magnitude 20, one in 2025 at 19.8 in a 3000 s stack on a 0.65 m telescope | not yet |
| Supernovae in bright galaxies | low per field: ASAS-SN finds most bright ones within a day, and amateurs who still win image hundreds of galaxies a night with 0.35 to 0.6 m telescopes. ZTF's Bright Transient Survey covers the northern sky every 2 to 3 nights to 18.5, so bright northern supernovae are a crowded race. They can be bright: Koichi Itagaki found SN 2023ixf in M101 at 14.9 | through every session searched, below; no dedicated patrol |
| Galactic novae | low with the 150P's 1° field; they are found with camera lenses covering the Milky Way (John Seach, Tadashi Kojima, 2025) | no: not a telescope's job |
| Exoplanets in TESS data | open to volunteers: Planet Hunters TESS invites it, and NASA's open-source ExoMiner++ flagged 7,000 TESS candidates on its first run | no: another telescope's data, not this one's |
| Known exoplanet transits, timed with the 150P | a hot Jupiter dims its star by 1 to 3% for 2 to 3 hours; ExoClock collects amateur timings for ESA's Ariel mission, and a transit early or late hints at another body | yes: `transits.py` |
| Asteroids and comets through the telescope | very low for discovery; good for recovering known ones | a later programme, `moving.py`, below |

The EQ3 has caught on the mount before, so a patrol of 100 galaxies a
night is the wrong job for it.

## Making a discovery as likely as possible

The odds come less from any one algorithm than from hunting on many
channels at once and answering faster than a person could alone.

| Channel | When it hunts | Telescope |
|---|---|---|
| M31 and M33 novae | clear nights, October to February | yes |
| Public alerts, for unreported transients | all the time; confirmed on clear nights | sometimes |
| Every science picture taken | after every session | yes, already |
| Our old pictures, searched again | whenever a method improves | no |
| Variable stars | from data already held | no |
| Exoplanet transits | a clear night with a transit due | no |

### A discovery scheduler, not a target list

`tonight.py` ranks what is nice to look at. Discovery needs a different
score: the chance of a first find per minute of telescope time.

```math
P_{\text{first}} = P_{\text{event}} \times P_{\text{detect}} \times P_{\text{not yet found}} \times P_{\text{first report}}
```

For a patrol field the working form is

```math
\text{priority} \propto \frac{\text{event rate} \times \text{completeness} \times \text{cadence debt}}{\text{minutes needed}}
```

- **Event rate** for each M31 panel comes from where novae have been
  found: the bulge has the higher rate (38 a year against 27 for the disc,
  Darnley and others), so the map of past nova positions is the prior.
- **Completeness** is the injection-and-recovery figure for that panel
  and that night's conditions. The crowded bulge may have the most novae
  and the worst completeness, so multiplying the two gives a map of
  *detectable* novae. The best panel may not be the nucleus, and on a poor
  night four panels may beat eight.
- **Cadence debt** is the time since each field's last good frame. The
  longer a field goes unwatched, the more may have happened in it.
- A public alert that is setting soon, or a candidate needing a second
  look, can outrank the patrol. The scheduler says why: "M31 is due, but
  an unreported 16.8 transient sets in 45 minutes; observe it first."

The plan it makes is a proposal; the person approves it before anything
moves.

### Cadence before depth

The exposure for each panel is not fixed at 5 minutes. Injection and
recovery run at 60, 120, 180, 300 and 600 s, to find where more depth
stops paying for fewer visits. Novae rise fast: M31N 2026-04c was 16.2 when
found and fainter than 18.4 two days before. Looking often may matter more
than going half a magnitude deeper.

### From candidate to report in under five minutes

TNS names as the formal discoverer "the reporter/s whose discovery report
first turns to public", and a report needs discovery photometry (mandatory)
and the last non-detection, or archival information in its place. So
everything a report needs is kept ready before anything is found:

    position and its uncertainty
    UTC time of discovery
    magnitude, uncertainty and passband
    the 5-sigma limit of the frame
    the last non-detection and its limit
    the reference's date
    science, reference and difference FITS
    a finding chart
    the asteroid, VSX, SIMBAD, TNS and Gaia checks
    the number of independent frames it is in

Every figure in the packet says what kind of figure it is:

| Label | Meaning | Example |
|---|---|---|
| measured | from our own frames | magnitude 17.42 ± 0.08 |
| inferred | worked out from measurements | rising 0.7 mag an hour |
| estimated | a model or a guess, not yet measured | the rig's depth before phase 0 measured it |
| simulated | from planted fakes | 90% recovery at 17.8 |
| reported | from someone else | a ZTF detection, a VSX entry |
| not known | asked and not answered | no spectrum yet |

The same labels go on the candidate page and in `ty candidates --json`,
so nobody reading a packet mistakes a guess for a measurement.

The target: from a confirmed candidate to a packet a person can review in
under five minutes, timed on planted fakes. The person still presses send.

### Public alerts, for unreported transients

Fink enriches the public ZTF alerts with TNS, SIMBAD and other catalogues
and offers filtered streams. `brokers.py` would watch for alerts that are
likely real, bright enough for this rig, have no TNS entry, no SIMBAD,
asteroid or variable-star explanation, are observable from here now, and
are brightening. Then:

    Unreported transient candidate
    ZTF detection 17.2; no TNS object within 5"
    58° high now; the rig should reach it in about 3 minutes
    Recommended: confirm now.  [approve]

Credit is honest about where the pixels came from. A TNS discovery
certificate shows a Reporting Group and a Discovery Data Source separately
(for AT 2026acrv both are ZTF). A transient first seen in ZTF data and
reported by us is reported with ZTF as the data source; it is not "my
telescope discovered it". Our own confirmation picture is then follow-up.

### Old pictures, searched again

Every time the subtraction, the star fitting, the classifier, the depth
measurement or the forced photometry improves, every stored frame is
searched again (`./ty difference --all-history`). Professionals do find
things this way: M31N 2022-10c, a possible symbiotic nova, was found in a
search of 2022 archive frames, with earlier detections back to 2020.

### Several rigs together, in the long run

GOTO's many telescopes reported 6,703 transients in 2025 and were first to
find 2,557; volunteers found 48 of those. The principle scales down. If
other people run telescopeyoke, a shared list of fields and when each was
last observed would let a clear site take the next M31 pass when Ulster is
cloudy, and a candidate here could ask another rig to confirm it. This
needs other users first, and an agreed way to share; it is the furthest-off
part of this plan.

## How it is built: seven layers

Professional transient systems are not one clever classifier. They are
layers: ZTF's pipeline for the pictures, Fink for enriching and
classifying alerts, SkyPortal and Fritz for candidate pages and follow-up.
telescopeyoke takes the same shape, much smaller.

| Layer | Job | Where |
|---|---|---|
| Observe | choose and take the night's science frames | `programmes/`, `patrol.py`, existing `shoot.py` and `mosaic.py` |
| Measure | astrometry, photometry, depth, star size, sky for every frame | `depth.py` (built), existing `solve.py` and `stacking.py` |
| Detect | proper image subtraction; moving sources | `reference.py`, `difference.py`, later `moving.py` |
| Vet | drop artefacts and known objects | `vet.py` |
| Enrich | catalogues, TNS, VSX, SkyBoT, our own earlier frames | `vet.py`, `forced.py` |
| Reason | rank what is unusual; propose the observation that would settle it | the agent, through `ty candidates` |
| Act | ask to re-observe, tell the person, draft a report | `report.py`, the status page |

Who does what:

- **Ordinary code** does calibration, astrometry, star-shape fitting,
  photometry, subtraction, significance, track finding, catalogue
  matching and rejecting known objects.
- **A small trained classifier** scores real against bogus, and later
  ranks candidates. It is trained on our own labelled cut-outs.
- **The language model** explains the evidence, checks outside sources,
  proposes which observation would tell the possibilities apart, plans
  the night within the safety rules, and drafts reports. It never decides
  whether a smudge in the pixels is astrophysical.

### Programmes, not special cases

M31 is the first programme, not the architecture. Each programme is a file:

    programmes/m31-novae.toml
    programmes/m33-novae.toml
    programmes/variable-stars.toml
    programmes/public-alerts.toml

Each names its fields (for M31, `mosaic.py`'s panels), cadence, exposure,
reference, detection settings, catalogues to check, and follow-up policy.
No code says `if target == "M31"`, so M33 now and others later need only
a new file.

### Observe: `patrol.py`

    ./ty patrol m31-novae --plan    panels, order, exposures, expected depth; moves nothing
    ./ty patrol m31-novae           runs the plan through shoot.py

- M31's fields are `mosaic.py`'s panels, kept in `mosaics/M31.json` as
  targets M31-P1, M31-P2 and so on. About 2 × 4 panels cover the disc
  and the bulge (`./ty mosaic M31 4x2 --replace`). Keeping the centres
  fixed lets each night be compared with the last.
- Each panel: about 20 × 15 s frames, short enough that the core does not
  saturate. Frames go where they already go, `frames/M31-P1/` and so on.
- Moves the mount only through `mount.py`, refuses under `MOTION_LOCKED`,
  and is started by the person, like any run.

### Measure: every frame knows its own depth

One depth for the rig is not enough: tonight may reach 18.3 and tomorrow
17.1. Every stack gets a record like this:

    limiting_mag_5sigma  18.14
    seeing_fwhm          3.1"
    sky_background       ...
    transparency         ...
    stars_used           147
    zeropoint            22.37 ± 0.04

calibrated against Gaia stars in the field. A non-detection then means
something: "absent at 21:12, fainter than 18.2", not "not in the earlier
picture".

**Injection and recovery** measure what the pipeline can find. Fake stars
are planted at 16.0, 16.5 and so on to 19.0, in the bulge, the disc,
blank sky and beside bright stars, and the share recovered is counted.
The result is a curve for each region, for example:

    M31 outer disc   90% recovered at 17.8, 50% at 18.3
    M31 bulge        90% recovered at 16.9, 50% at 17.5

(those figures are invented to show the form). This runs again whenever
the camera, the optics or the subtraction change.

### Detect: proper image subtraction

Subtracting one picture from another leaves residuals around bright
stars, the nucleus, gradients, mismatched star sizes and small
registration errors. M31's bulge has all of these. `difference.py` uses
proper image subtraction (ZOGY: Zackay, Ofek and Gal-Yam), the method
ZTF uses. It takes the new and reference images, a variance map for each,
and each one's star shape. It returns a significance image, the difference
flux, the difference star shape and a mask of candidates. photutils
supplies star-shape fitting that copes with crowded fields.

`reference.py` builds each field's reference by proper coaddition of our
best nights (the first clear nights of the season go on this). It can
fetch a Pan-STARRS cut-out through CDS hips2fits for a first night with no
reference of our own. References are kept, with a version, under
`config.DATA/reference/`.

### Candidates are objects, not nightly blobs

A detection is not an object. Each candidate is kept in a small database
under `config.DATA/candidates/`, and a later detection at the same place
joins the same candidate:

    candidate C20261016-003
    position, first seen, last seen
    detections and non-detections (with each night's limit)
    light curve, motion
    catalogue matches
    reference, new and difference cut-outs
    scores, the person's verdict, follow-up history

How a candidate changes is evidence: rising over three nights then
fading looks like a nova.

**Forced photometry** (`forced.py`). Once something is found, its
position is measured in every earlier frame of that field, including
those where nothing was detected. "Not detected, not detected, detected"
can become a rising light curve with a limit on the last night it was
fainter.

### Vet and enrich: an evidence record, not pass or fail

Each candidate gets a record, and is ranked on it:

    Detection significance     11.4σ
    Independent frames         14 / 16
    Star-shape similarity      0.94
    Edge distance              safe
    Near saturation            no
    Flux in reference          none
    Known asteroid (SkyBoT)    no
    Known variable (VSX)       no
    Already reported (TNS)     no
    Gaia or SIMBAD source      no
    Motion                     < 0.2″ an hour
    Host                       M31 disc
    Earlier night (forced)     18.4 ± 0.3
    Now                        17.1 ± 0.1

The checks are those of the first draft: present in at least 3 separate
frames (hot pixels on the uncooled camera, cosmic rays and satellites fail
here); star-shaped; not beside a bright star or an edge; not a known
asteroid (the IMCCE SkyBoT cone search for that time and place); not a
known variable; not already reported (TNS and the Rochester list of M31
novae); still there later. Each result is kept with the query and its
time.

### A real-or-bogus classifier, learned from our own frames

Every dismissal is labelled (hot pixel, edge, bad subtraction, satellite,
cosmic ray, bright-star halo, cloud or tree, real star) and its cut-outs
kept. After a few hundred labels from this camera and these optics, a
small classifier is trained on the science, reference and difference
cut-outs, the star shape, significance, edge distance and saturation. Its
answer is a probability, "real: 97%", never "nova confirmed". Expert
review stays: automated outlier detection alone throws up mostly bogus
candidates. Its effect is measured as the fall in false candidates it
brings.

### Reason and act: the next observation

Most software stops at "candidate detected". telescopeyoke owns the
telescope, so it can ask which observation would best tell the
possibilities apart:

    Stellar, stationary, unknown, 17.4, on M31's disc.
    Possibilities: nova, variable, subtraction artefact.
    Best next: repeat this panel for 5 minutes now.

then, with 16 independent frames in hand:

    Best next: again in 40 minutes, to see if it is brightening.

and, if filters are ever fitted, a g and r pair for colour. The agent
proposes; **the person approves each move**. A re-observation is a slew,
and the mount moves only when asked (CLAUDE.md), through `mount.py`, never
under `MOTION_LOCKED`.

### Every picture is searched

Discovery is not only for patrol frames. Once a field has a reference,
every ordinary session (M27, M81, M51, NGC 7331 and so on) is subtracted
and checked after `restack.py`. The morning answer is "nothing unusual in
last night's 4 fields" or "one unexplained candidate near NGC 7331". This
is how supernovae in bright galaxies get looked for without a dedicated
patrol.

### Public alerts: `brokers.py`

*This section is the record of how it was thought out, in order. What it does now is
[the discovery page's ToO section](../discovery.md#target-of-opportunity-too-observations). Superseded since 22 December 2026: asking for the person's
yes before each one (the first plan, next paragraph). The owner's standing rule covers the urgent ones ([charter](../charter.md)), and
the rest are agreed in the evening's talk.*

Alert brokers such as Fink and ANTARES sort the surveys' alerts and pick
out ones worth following. Besides the search for unreported transients
above, `brokers.py` asks of each alert: is it above our skyline tonight,
bright enough for this rig, better value than tonight's planned target,
and do we have a reference? The first plan, October 2026: "AT xxxx is 54° high at 22:15 at about
16.7; the rig should reach it. Take a confirmation picture?" With the
person's yes, the patrol pauses, the transient is imaged, and the patrol
resumes. RTS2 shows the observatory side of this (scheduling, weather,
targets of opportunity), and its complexity is not needed here.

**Built 17 October 2026, first part.** `./ty brokers` asks ALeRCE (Fink's
API did not answer that week; both carry the same ZTF alerts) for the
objects first seen in the last few days that its stamp classifier calls a
supernova, keeps those up in the dark here tonight for half an hour or
more and at or brighter than `--brighter` (17.5 by default), and names any
that the Rochester lists already have. The Transient Name Server wants a
key even to be searched; it is asked when one is kept, and each answer carries its TNS
search link for a person. Its first run, on 17 October, was given 66
objects from ten days: 35 were not up here and the other 31 fainter than
17.5, so nothing to point at. ALeRCE's newest ZTF detection near M31
was on 27 June 2026 (asked on 17 October), so ZTF says nothing about M31
this autumn, for or against a candidate of ours.

**A year replayed, 22 December 2026: what this rig could have followed.** The
Transient Name Server's whole list (22 December 2025 to 21 December 2026), each object
at its brightest known magnitude (the Server's own, or Rochester's), against this
site's measured skyline, darkness (Sun below -12°), the mount's 7.5 h, and
Open-Meteo's hourly cloud (30% or less counted clear). "Could be followed" is half an
hour of that within 21 days of discovery.

| Brightest known | Found, whole sky | Could be followed | Within a night of discovery |
|---|---|---|---|
| 14 or brighter | 23 | 9 | 7 |
| 15 or brighter | 63 | 21 | 11 |
| 16 or brighter | 141 | 50 | 23 |
| 17 or brighter | 310 | 106 | 52 |

(Two rows filed at magnitude 0, a radio burst and a flux entered as a magnitude, are left out.)

So about one a week at 16 or brighter, where this rig measures well. Being first is rarer:
of those 50, 14 were both public within a day and under a clear sky within a night. The
limits: a model's cloud is not our sky, a magnitude at discovery is often not the peak,
the Moon was not counted, and who else observed each one was not looked at, so this
says nothing about filling a gap in the coverage.

It also showed what the evening's list was missing. Of the 11 at 15.5 or brighter that could
be followed since 1 October, Rochester's page of supernovae had 3. Not on it: the nova
AT 2026afvp (10.3, 18 October) and the outburst AT 2026alft (11.5, 30 November). Since
22 December `./ty night`, `./ty tonight`, `./ty outlook` and the evening's planner list those too,
from the Server's own lists (`feeds.transients`: the day's, and each hour's changes, so a report shows within about
an hour of being public), and
`./ty brokers --follow "AT 2026alft"` images and measures one. Not yet used on the sky.

**Our own frames against the same list.** Of the objects found since June 2026 at 18.5 or
brighter, 12 lie in fields we have imaged. SN 2026aaiv and SN 2026sqf were known when imaged. AT 2026wpf
(15.0, 30 July) lies about 13" from the centre of NGC 3310: the light at its place on 4 November is 13.83 ± 0.04, the
galaxy's own bright middle, and with no picture from before it nothing can be said of the transient. The rest are in M31 (eight) and
NGC 7331 (one), found at 17.1 to 18.3, near or below what our stacks reach. The best chance, AT 2026adgl (17.4 on 29
September, 2.7' from M31's centre), was measured in the unfiltered stacks from 4 October on and not recovered: one stack of 13
October gives 17.42 ± 0.26, but the other of the same session shows nothing to 17.96. Only
one was found after we had imaged its place, AT 2026anfz in M31 (18.27, 13 December), fainter than those stacks reach. `./ty forced FIELD RA DEC` is how a place is
looked up. `./ty brokers` now names any new transient lying in a stack of ours from the 14 days before it was
found, where that stack is as deep as the discovery was bright: a limit on when it began.

### What is worth dropping everything for

The year's 50 at 16 or brighter flatter this rig, as they are counted by the brightest each ever got. Of the 23 that had
a clear sky within a night of discovery, 12 were both public before that night ended and 17 or brighter as announced. Of
those 12, five (novae and outbursts) had 260 to 11,000 AAVSO measurements in their first fortnight and two more had
survey points on 9 and 12 nights; two look like flares, one of them gone within hours. That leaves three with one or two nights of
public data (SN 2026abxl, AT 2026lmp, AT 2026juw), and ATLAS's and ASAS-SN's own unpublished
measurements were not looked up, so three is the most it can be.

The better question is which were rare and changing by the hour. Supernovae on a near galaxy (one of the catalogue's, or
redshift under 0.006), 17.5 or brighter as announced, with a clear sky here (the model's) within two nights: four in the year.

| Supernova | Announced | What was public in its first days | The clear night here |
|---|---|---|---|
| SN 2025aico, IIb, PGC 35384 (GLADE 90979) | 16.86, 24 December, public in 6 h | ASAS-SN a day later; 17.41 on the 26th: it was fading from its first peak | 24 December, in the gap |
| SN 2026dix, IIb, NGC 3913 | 16.2, 16 February, public in 6 h | 17.9 fifteen hours later; ATLAS a day later | 16 February, in the gap |
| SN 2026kid, II, NGC 5907 | 16.6, 22 April, public in half an hour | a point every 6 to 11 h | 23 April, little to add |
| SN 2026aaiv, Ia, NGC 7331 | 17.3, 1 September, public in 32 h | ATLAS at 17.6 that day, then nothing for 1.7 days, until ASAS-SN at 15.9 on the 3rd | 2 September, in the gap |

The third column is the Transient Name Server and, since 22 December, what ATLAS, ZTF, ASAS-SN and the AAVSO hold
(`./ty brokers --coverage NAME`, gathered by Astro-COLIBRI). No known measurement is not proof that nobody has one. SN 2025aico and SN 2026aaiv, as announced, were at the edge of what
a night's stack reaches here (half of planted stars found at 16.7 to 17.6). The evening's list would have
missed all four as announced, at its limit of 15.5, so since 22 December a transient on one of the
catalogue's galaxies is listed down to 17.5, and so is one within 15 kpc of the middle of a GLADE+ galaxy closer than 27 Mpc
(12,803 of them) and at least as luminous there as absolute -12. Run on the four as announced, the rule finds
all four, SN 2025aico's galaxy among them. 17.5 chooses what to look at; whether it can be measured
tonight is for its present brightness, the sky and `depth.py`'s limit to say.

**What `--watch` calls URGENT** is the first row below and nothing wider: classified a supernova, or not
classified yet; on a near galaxy; found within two days; and with a picture from the five days before that reached half a magnitude
deeper than the discovery and showed nothing, so that one merely found late does not count. The half
magnitude was one at first, which left out SN 2026aaiv (17.3, with 18.0 five hours before). So these limits were set on the same four
they find: the next ones are the test. It knows an object by its number, as AT becomes SN when it is classified, and says one again if it becomes urgent later (a classification, a late report), keeps what it
said through a restart, and each line wakes the agent.

What follows, in the terms the Liverpool Telescope and Las Cumbres use (how much is lost by waiting):

| | Which | About how often |
|---|---|---|
| **At once**, the running step deferred | T CrB erupting; a supernova on a near galaxy within two days of discovery, 17.5 or brighter | 4 a year |
| **Tonight**, before the pictures | a Galactic nova or a rare outburst in its first two days; the "at once" ones on their next nights | under one a month (9 at 14 or brighter in the year) |
| **When there is room** | everything else on the list: outbursts the AAVSO already covers, supernovae past their peak | weekly |

T CrB is asked of the AAVSO (`feeds.t_crb`), as a known star is not announced as a new one: two of the last three measurements at
8 or brighter put it on the list. It stands near 10.5. At its peak (about 2.5) `--follow` would give 6 ms at gain 400,
too short to show comparison stars beside it, so it wants the tube stopped down with a mask of about 20 mm (4 magnitudes, some 0.3 s).
Worked out from Tabby's star, not tried.

**Other people's software, looked at the same day.** The question was which of our code it would let us remove.

| | What it is | Verdict |
|---|---|---|
| [AAS2RTO](https://github.com/aidansedgewick/aas2rto) | 17,000 lines ranking ZTF's supernovae for a 1.5 m spectrograph | No: no licence, so its code can't be used; no skyline; the scoring would still be ours to write |
| [Astro-COLIBRI](https://astro-colibri.science/apidoc) | A service: alerts, and light curves gathered from ATLAS, Fink, ASAS-SN and AAVSO | Used since 22 December for "who has already measured it?" (`--coverage`): 5 of a free account's 100 requests a day each, and 5 to 7 minutes |
| [FirstLight](https://github.com/marc-balboa-corominas/FirstLight) | One observer's pipeline for hostless transients | No: no licence, and the opposite targets to ours |
| [N.I.N.A. plugin](https://github.com/chrisastrophoto/Nina.AstroColibri) | Astro-COLIBRI inside N.I.N.A. (C#, Windows) | No: shows the service suits an amateur's night |
| Astro-COLIBRI's alert stream and [SDK](https://pypi.org/project/astro-colibri/) (noncommercial licence) | Alerts pushed within seconds, with filters | Not instead of the Server's lists: over 30 days its search held 27 of the 33 objects those gave us (17.5 or brighter as announced). Missing were four from MASTER and one each from LAST and XOSS, AT 2026amvi among them, the one up here that night. It does carry unclassified ones. Beside the lists it would be more code, to save up to half an hour |
| [REFITT](https://github.com/refitt/refitt) (Apache 2.0) | Purdue's recommender: predicts light curves and shares out follow-up | Nothing to receive today: by its own [roadmap](https://github.com/refitt/refitt/blob/develop/ROADMAP.md) its target list has been empty since 9 November 2026, and the portal and API are being rebuilt from scratch. The closest to what we wanted: look again when the new portal is out |
| [AutoPhOT](https://github.com/Astro-Sean/autophot) | A published pipeline for transients' photometry | Not now. A figure to report already comes from Photutils (`photometry.py`); `forced.py` is the quick look. It skips frames without a filter keyword, as ours without a filter have none. Up to 1.5.15 it is MIT; since 20 December 2026 (1.5.16) its licence shuts out Anthropic and Claude by name, so no agent here fetches or runs that version |
| [BHTOM](https://bh-tom2.astrouw.edu.pl/about/) | A hosted service that measures uploaded FITS itself, on Gaia's scale, and credits the observer | Worth trying with the first real transient: a second measurement of our own frames and a way to the people who use them, with no code. Needs an account and its terms accepted; whether it takes unfiltered frames is not known |
| [Unistellar's alerts](https://science.unistellar.com/cosmic-cataclysms/missions/) | Targets for small telescopes, chosen from ZTF's | Reported cut-offs of 16.8 (2023) and about 16.3 (2025) would have kept two and one of the year's four; nothing to take over |
| [TOM Toolkit](https://github.com/TOMToolkit/tom_base), SNEx 2 | A Django website and database for running a follow-up programme | No: it replaces none of our code and is a server to keep. Worth another look if somebody outside asks for observations |
| Rubin's alerts through Lasair | Needs a separate account and new filters | No: none of the year's 106 followable transients was found by Rubin, and those it finds and reports reach the Server anyway |

**The month's search, 17 October 2026.** `./ty brokers --unreported`
looks back 30 days, keeps what is bright enough whether it is up here or
not, and lists what is on neither Rochester list. It also leaves out what
ZTF's own deep-learning real-or-bogus score (drb) calls bogus on every
detection, as the stamp classifier calls some ghosts beside bright stars a
supernova. Its first run: 292 objects, 290 fainter than 17.5, 2 left. One
was a ghost 3.8" from a G 12.4 star (drb 0.0; ALeRCE's newer classifier:
bogus, 0.99), which the score now removes. The other, ZTF26acaznbf, was
real: r 16.7 twice, 6.6 minutes apart on 9 October without moving, 12.6"
from the middle of the galaxy NGC 3441, with nothing in Gaia within 36".
The Transient Name Server's page, read by a person's browser, has it as
**AT 2026aexm**, reported by ALeRCE's bot the same day as a possible
supernova and not yet classified. So the search works, and the lesson is
the expected one: the Rochester lists leave out most transients nobody
has classified, and only the Server can say a thing is unreported. From
the garden it is too low before dawn for now (about 18° when full dark
ends at 06:00, behind the eastern skyline), better each week into
November: the first real public transient to point at. (The picture, `--follow`, and
pausing a night for it were not built when this was written; both are since, and neither has been used on the sky.)

### Moving objects, later: `moving.py`

Tycho Tracker shows what amateur software does for moving objects:
synthetic tracking, stacking many short frames along a grid of possible
motions so a faint mover shows up without its motion being known. A later
`moving.py`: 50 short frames, stationary stars removed, a velocity grid,
synthetic stacks, tracklets, and a match against SkyBoT. Recovering known
asteroids first makes it a science programme of its own; discovery is the
long shot.

### Variable stars, dippers and transits: `variables.py`, `starwatch.py`, `transits.py`

`variables.py` stacks each night's kept frames in batches and puts each
batch on Gaia's scale; what precision that reaches, and what it has
flagged, is in [results](results.md#variable-stars).

`starwatch.py tabby` is a 10-minute look at Tabby's star (KIC 8462852,
G 11.8) in 4 s frames (programmes/tabby.toml), so it does not fill the
wells; each night's level is kept, and once there are three, a night
3% or more fainter, beyond its noise, is called a dip. In October it is
74° up at 21:00, clear of the house until midnight. `transits.py` lists
the known exoplanet transits whole in the dark here tonight, around stars
of V 10.5 to 13, and fits a night's depth and timing; the first to try
is a deep one, such as HAT-P-32 b (2.2%), to prove the rig on a dip of a
known size before any ExoClock timing.

### The candidate page

On the status page, one page per candidate, a small version of SkyPortal's:

    CANDIDATE C20261207-004
    real (classifier)     96%
    unknown               yes
    stationary            yes
    first detected        22:13:17
    magnitude             17.42 ± 0.08
    limit that night      18.31
    host                  M31

    [reference] [new] [difference]   side by side, or blinked
    light curve, with limits
    checks: 11 frames, star-shaped, no asteroid, no VSX, no TNS,
            not near saturation, still there 43 minutes later
    assessment: a stationary new point source on M31's disc; nova
                plausible, variable or background transient possible
    recommended: observe again now for 5 minutes

    [re-observe]  [dismiss, with a label]  [draft report]

`ty candidates --json` gives the same, read-only, for an agent asking
"anything new last night?". Its schema goes in `schemas/` and its tests
in `tests/test_interface.py`.

### The science ledger

"The AI thought it saw something" is not science. For each candidate the
ledger keeps: the original FITS frames, the calibration masters, the
reference's version, the subtraction's version, the software commit,
every catalogue query with its time, the measurements, the classifier's
version, the person's decisions, follow-up frames and report drafts.
Anyone can then rerun the chain.

### `report.py`: a draft, never a send

Drafts the TNS report (position, time, magnitude, the limit before, the
reference used) and the matching note for CBAT and the BAA. Nothing is
sent by the software. The person sends it, under their own name, from
their own account.

### The evening plan and the morning summary

At dusk, alongside `tonight.py`:

    Clear 21:40 to 01:10.
    M31 not patrolled for 3 nights; well placed until 00:20.
    8 panels, 46 minutes, expected depth about 18.1.
    Public alert AT xxxx observable, likely within reach; time-critical.

    21:45  transient confirmation
    22:00  M31 patrol
    23:05  repeat any M31 candidates
    23:25  variable-star follow-up
    00:10  second transient picture

    The mount moves only when you approve the plan.

In the morning:

    8/8 M31 panels done. Limit 17.9 to 18.3.
    12,481 sources measured, 37 subtraction detections,
    34 artefacts rejected, 2 known variables.
    1 unexplained candidate.  [open]

## What could go wrong

- **False alarms.** The uncooled camera makes hot pixels; satellites
  cross the field; M31's core leaves residuals. Reporting one would be the
  opposite of the news we want. Hence the evidence record, the
  classifier's probability, and a person's eyes before anything is sent.
- **Being second.** A professional patrol may report the same nova hours
  earlier. An independent second report is still a confirmation, but not
  a discovery.
- **Weather.** Northern Ireland might give a handful of clear nights a
  month in winter. The analysis of earlier frames is the work for the
  other nights.
- **Depth.** The 150P reaches about 17.0 in 5 minutes and 17.6 in 54,
  with a floor that more nights did not lower: see "What phase 0
  measured" in [results](results.md#what-phase-0-measured). M31 novae near their peak are within reach, but not the
  fainter half.

## Sources

- [ZTF public releases](https://www.ztf.caltech.edu/ztf-public-releases.html): the 2-night northern survey, real-time alerts, ZTF 3 to 31 December 2026
- [TNS: getting started](https://www.wis-tns.org/content/tns-getting-started): the formal discoverer is the first report made public; discovery photometry and the last non-detection
- [TNS discovery certificate for AT 2026acrv](https://www.wis-tns.org/object/2026acrv/discovery-cert): Reporting Group and Discovery Data Source shown separately
- [ZTF Bright Transient Survey](https://www.ztf.caltech.edu/ztf-bts.html): spectra of almost every non-Galactic transient brighter than 18.5, sky every 2 to 3 nights
- [Nova in M31 discovered by Bromsgrove amateur](https://britastro.org/journal_contents_ite/nova-in-m31-discovered-by-bromsgrove-amateur), BAA: George Carey, 2015
- [Rochester list of 2025 novae](https://rochesterastronomy.org/sn2025/novae.html): M33 novae at 17.3 (ATLAS) to 18.4 (Zhijian Xu and Xing Gao)
- [ATel 17011](https://www.astronomerstelegram.org/?read=17011): a nova in M81 at 19.8
- [ATel 17764](https://www.astronomerstelegram.org/?read=17764): M31N 2026-04c, 16.2, fainter than 18.4 two days before
- [ATel 17810](https://www.astronomerstelegram.org/?read=17810): M31N 2022-10c found in archive frames
- [SN 2023ixf in M101](https://britastro.org/2023/m101-sn2023ixf), BAA: Koichi Itagaki, 14.9
- [GOTO's 2025 transient discoveries](https://goto-observatory.org/2025-summary-of-goto-transient-discoveries/)
- [Planet Hunters TESS](https://science.nasa.gov/citizen-science/planet-hunters-tess/) and [ExoMiner++](https://science.nasa.gov/open-science/deep-learning-exoplanets-tess/), NASA

- [Classical novae from the POINT-AGAPE microlensing survey of M31, II](https://arxiv.org/abs/astro-ph/0509493), Darnley and others: 65 (+16/−15) novae a year, 38 in the bulge and 27 in the disc
- [AT 2025abao in M31, discovered by Koichi Itagaki](https://www.rochesterastronomy.org/sn2025/sn2025abao.html), Rochester list of supernovae and novae
- [Dedicated amateur discovers supernova in remote galaxy](https://www.universetoday.com/articles/dedicated-amateur-discovers-supernova-in-remote-galaxy), Universe Today: Filipp Romanov, AT 2025umq
- [Vera C. Rubin Observatory begins its Legacy Survey of Space and Time](https://www.astronomy.com/science/vera-c-rubin-observatory-begins-its-legacy-survey-of-space-and-time/), Astronomy
- [ASAS-SN Bright Supernova Catalogue](https://par.nsf.gov/biblio/10431061-asas-sn-bright-supernova-catalogue): depth and completeness
- [Proper image subtraction](https://arxiv.org/abs/1601.02655), Zackay, Ofek and Gal-Yam (ZOGY)
- [ZTF Science Data System explanatory supplement](https://irsa.ipac.caltech.edu/data/ZTF/docs/ztf_explanatory_supplement.pdf), IRSA
- [Fink: classification](https://doc.ztf.fink-broker.org/broker/classification/): per-alert labels, "no definitive ground truth"
- [Fritz user guide](https://docs.fritz.science/user_guide.html) and [SkyPortal](https://skyportal.io/docs/): candidate pages and follow-up
- [photutils: PSF matching](https://photutils.readthedocs.io/en/stable/user_guide/psf_matching.html)
- [SkyBoT cone search](https://ssp.imcce.fr/webservices/skybot/howto/conesearch/), IMCCE
- [Anomaly detection and expert review](https://arxiv.org/abs/2012.01419)
- [ANTARES](https://antares.noirlab.edu/faq) alert broker; [RTS2](https://rts2.org/) observatory control
- [Tycho Tracker](https://www.tycho-tracker.com/): synthetic tracking
- [What do I do when I discover a new variable star?](https://aavso.org/node/74808) and [VSX policy changes](https://www.aavso.org/index.php/node/83028), AAVSO
