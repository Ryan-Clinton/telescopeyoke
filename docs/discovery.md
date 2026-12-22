# Looking for something new: the discovery station

[README](../README.md) · [All docs](README.md) · Guides: [First night](first-night.md) · [Setup](setup.md) · [Imaging](imaging.md) · [Calibration](calibration.md) · [Focus](focus.md) · Science: [Discovery](discovery.md) · [Results](results.md) · [Validation](validation.md) · [Data](data.md) · Developers: [Contributing](../CONTRIBUTING.md) · [Agents](agents/README.md)

The discovery station is operational; what remains unproven is an
original astronomical discovery with this rig:

- the software, on planted fakes and archive data: ✅
- known objects found again: ✅ a known nova in ZTF's archive
- an original transient in this rig's own pictures: ❌ not yet

Each programme has its own level of proof (the table below). This says how telescopeyoke
becomes an always-on discovery station with a telescope attached, and
how far it has got (the table below; "Phases" has the detail). The design
and its reasons, what has been measured, and how a find is reported are
on their own pages (the list after the guide). On a clear night it hunts with
the telescope; on a cloudy night or by day it hunts spacecraft pictures and
public data; when a survey sees something, it decides whether this rig can
confirm or report it first; and when its methods improve, it searches its
old pictures again. It looks for change, looks up everything it finds, and
asks for another look when that would settle a question. It hands the
person evidence, not guesses. Written 16 October 2026 from the sources at
the end.

## Target of Opportunity (ToO) observations

Some events are worth more in their first hours than anything planned: a supernova caught
young, a star erupting. Since 22 December 2026 telescopeyoke does automated transient follow-up,
from the public report to a measured brightness. **It has been tried on a year of past reports and rehearsed on the
simulated rig; no transient has been followed under real stars yet** ([how far each part is
proven](validation.md#current-conclusions)).

1. **Hears of it.** The Transient Name Server's daily list and hourly changes: a report shows here within about an
   hour of being public. T CrB, a known star, is asked of the AAVSO.
2. **Asks whether it is near.** A place within 15 kpc of the middle of one of GLADE+'s 12,803 galaxies closer than 27 Mpc, and
   as luminous there as a supernova, is listed to magnitude 17.5; anything else to 15.5.
3. **Asks whether it can be seen from here**: above the measured skyline, in the dark, within the mount's limits.
4. **Weighs it.** Three levels:

   | Level | Which | What happens |
   |---|---|---|
   | At once (`URGENT`) | T CrB erupting; or a supernova, or a likely one not yet classified, on a near galaxy, found within two days, with a recent picture showing nothing there | the agent interrupts the night without asking, by the owner's standing rule ([charter](charter.md)) |
   | Tonight | a nova in our own galaxy or a rare outburst, in its first two days | offered for the night's plan, before the pictures |
   | When there is room | everything else on the list | offered in the evening's talk |

5. **Asks who has measured it already**: ATLAS, ZTF, Rubin, ASAS-SN and the AAVSO, gathered by Astro-COLIBRI. It
   takes 5 to 7 minutes, so an urgent one never waits for it. No known measurement is not proof that nobody has one.
6. **Interrupts, images, resumes.** The agent defers the running step (`./ty schedule defer`), follows the transient, and
   the deferred step is taken up again. Every safety check on the mount stands.
7. **Measures it.** `--follow` gives a provisional figure from its own run, with its band and time, or says `NOT MEASURED`.
   The figure to report comes from `./ty photometry SESSION` on the same frames, against comparison stars.
8. **Looks back.** `./ty brokers` names new transients whose place is in a picture of ours from the 14 days before:
   candidates for a limit on when it began, until `./ty forced FIELD RA DEC` has measured the place.

| Command | What it does | Moves the telescope |
|---|---|---|
| `./ty night` | tonight's facts, with the new transients up here | no |
| `./ty brokers` | the surveys' alerts worth a look, and new transients in our own pictures | no |
| `./ty brokers --watch` | says new and newly urgent ones through the night | no |
| `./ty brokers --coverage "SN 2026aaiv"` | who has measured it, and the longest gaps | no |
| `./ty brokers --follow "AT 2026alft" --plan` | what following it would do | no |
| `./ty brokers --follow "AT 2026alft"` | points at it, images it and measures it | **yes, and uses the camera** |

### A year replayed: what one 150 mm telescope could have followed

Every object the Transient Name Server has from 22 December 2025 to 21 December 2026, set against this
garden's skyline, its darkness, the mount's limits and a weather model's hourly cloud:

| Brightest known | Found, whole sky | Could be followed within 21 days | Within a night of discovery |
|---|---|---|---|
| 14 or brighter | 23 | 9 | 7 |
| 15 or brighter | 63 | 21 | 11 |
| 16 or brighter | 141 | 50 | 23 |
| 17 or brighter | 310 | 106 | 52 |

Most of those were well covered, or not changing fast. The ones worth interrupting a night for were four supernovae on near
galaxies, and three of them had a gap in the public record on a night that was clear here:

| Supernova | As announced | What the surveys checked have from its first days | The clear night here |
|---|---|---|---|
| SN 2025aico (IIb, PGC 35384) | 16.86 | nothing known for about a day | in the gap |
| SN 2026dix (IIb, NGC 3913) | 16.2 | one point at 15 hours, the next surveys' a day on | in the gap |
| SN 2026aaiv (Ia, NGC 7331) | 17.3 | nothing known for 1.7 days, as it rose from 17.6 to 15.9 | in the gap |
| SN 2026kid (II, NGC 5907) | 16.6 | a point every 6 to 11 hours | little to add |

**These are opportunities found by looking back, not observations or discoveries.** The first table counts each object at the brightest it ever got, which nobody
knew at the time; "clear" is a model's cloud, not our sky; the Moon was not counted; two of the four were at the edge of what a
night's stack reaches here; four in one year is a small sample; and the selection limits were set on
these same four, so the next real event is their first test. The method, the reasoning behind each limit and the other
software weighed: [design](discovery/design.md#what-is-worth-dropping-everything-for).

## What the project is for

One mission, two instruments. The telescope hunts what changes in the sky
(novae in M31 and M33, supernovae, new transients, the timing of
exoplanet transits, Tabby's star's level); the archives hunt what is
strange in data already taken (Kepler's and TESS's light curves for
Tabby-like dippers). The person is drawn to the weird and wonderful
(Tabby's star), so the two are weighed together each night,
in this order:

1. A watch window tonight (Tabby's proposed companion's transit).
2. A research lead still unexplained (or only likely explained) that this
   telescope can watch and is up tonight (`./ty night`'s `research`,
   `observe_tonight`): one look says whether the behaviour goes on.
3. The discovery programmes and transits, as planned.
4. Everything without the sky (the screens, the papers,
   the investigations) runs beside it on the desktop, every night and
   every cloudy day.

A fresh session gets this from `./ty context` (the mission, the research
queue, the most intriguing leads and any up tonight) and `./ty night`.

## Recent proofs

- **4-5 November 2026, the cooled mono camera:** a first M33 in L from
  the 183M (126 frames of 16 s at -5 °C); the patrols are blocked on it
  until it has flats, and each field's first visit with it becomes its
  reference ([the night](nights/2026-11-04/183m-first-night.md)).
- **4 November 2026, M31 panel 8:** its recurring false candidates traced
  to the search's noise model underestimating one patch's noise 1.3-1.9
  times; 2 of 34 candidates over four comparisons stood out against their
  own surroundings, both on a cloudy 8-frame night
  ([the record](nights/2026-11-04/p8-false-candidates.md)).
- **3 November 2026, the Kepler archive:** `archive.py` finds Tabby's
  star's four known dips and nothing else at 1% or deeper; 16 leads from
  the search looked into by `investigate.py`, the most intriguing likely
  red giants pulsating, none a discovery ([archive](archive.md),
  [the leads](research/README.md)).
- **1-2 November 2026, M31 and M33:** the subtraction fix cut false
  candidates from 23 to 5, and the second looks found none real; `vet.py`
  now sets aside only clusters of 3 or more as residue
  ([results](discovery/results.md#m31-and-m33-patrols-1-and-2-november-2026)).

- **20 October 2026, WASP-12 b:** the first exoplanet transit attempt, 973
  frames through ingress and the middle. Dimming of about the right size
  was seen and rejected as a detection: no baseline after the transit, and
  about 14 mmag per 40 s point. Measuring the same frames 288 ways showed
  why (short frames against a noisy background, the comparison stars, a
  slope with the airmass), and the next attempt has a hold on the same
  pixels, the calibration warnings and a recipe
  ([the record](discovery/transit-wasp12b-2026-10-20/README.md)).
- **20 October 2026, M31 panel 4:** a candidate from 18 October seemed to
  be seen again; measured in each night's stack with no reference involved,
  nothing was there, so the striped reference was the cause, and a
  candidate from an earlier night seen again is now sent to the person at
  once with how it was seen.

Where it stands, phase by phase (as of 5 November 2026; phase 6 as of 22 December):

| Phase | Software | Proved |
|---|---|---|
| 0 Depth and completeness | built | yes, on our own M31 frames; darks, flats and dithering against the noise floor still to try |
| 1 Transient pipeline | built | on archive data (AT2024koe from ZTF images); not yet a transient in our own frames |
| 2 M31 patrol | built | no: a known nova recovered from our own data is still to come; false candidates cut from 23 to 5 by the subtraction fix (1-2 November), M31-P8's traced to its noise model (4 November) |
| 3 M33 | patrolled with M31 since 1 November | no: a night with its completeness measured is still to come; the first 183M stack (L, 4-5 November) has no flats yet |
| 4 Sungrazer | moved out of telescopeyoke, 8 November 2026 | — |
| 5 Report packet | built | the packet, yes (95 s); a claim filled in on the Transient Name Server and stopped before sending, not yet |
| 6 Public alerts | built | the month's search, yes; following one (since 22 December 2026) rehearsed on the simulated rig; a public transient observed with the 150P, not yet |
| 7 Search everything again | built | not yet run as a rerun that finds fakes planted in old frames |
| 8 Real-or-bogus classifier | built (`realbogus.py`) | the fall in false candidates, yes, on planted stars: night by night 175 of 452 set aside, 98% of planted stars kept; a candidate leading to a useful repeat, not yet |
| 9 Variables, dippers, transits | built; the Kepler and TESS archive search and `investigate.py` since 3 November | no: no VSX submission, no transit timed yet; first attempt on WASP-12 b, 20 October 2026: dimming seen but not a detection (no baseline after it, a 20 mmag floor in the photometry; docs/discovery/transit-wasp12b-2026-10-20). The archive search finds Tabby's star's known dips; 16 leads, none unexplained |
| 10 Several telescopes | not built | needs other users |

Every result these phases keep says which code made it: the version, the
git commit and whether it had changes not committed, the libraries and a
fingerprint of the settings (records.py; schemas/provenance.schema.json).

## The short answer

A discovery is possible, but only where the big surveys leave gaps. A
150 mm telescope cannot out-search Rubin, ZTF or ATLAS across the sky.
It can compete on cadence, persistence, crowded-field work, place and
speed of reporting. The first telescope programme, and the test of the
whole system, is a nightly patrol of the Andromeda Galaxy (M31) for novae,
with the Triangulum Galaxy (M33) added once M31 works:

- M31 has about 65 classical novae a year (Darnley and others, 2006: a
  range of 50 to 81). Many peak at magnitude 17 to 19, and amateurs still
  find some. Koichi Itagaki found AT 2025abao there at 17.8 on 17 October
  2025.
- M31 is at +41°, outside Rubin's southern survey, but it is not
  unwatched: ZTF covers the northern sky every two nights with public
  alerts in real time. Our edge is looking several times a night, every
  clear night, and reporting fast. A 200 mm amateur telescope has done it:
  George Carey found a nova in M31 at about magnitude 17 in 2015 with a
  four-position patrol against a reference from an earlier night.
- M31 stands high over Ballymoney from October to February. It is 3°
  across, so it is a mosaic, which suits this rig.
- M33 is a second, independent population within reach: its 2025 novae
  were found at magnitude 17.3 to 18.4, by surveys (ATLAS, XOSS) and by
  named individual observers.

Programmes that need no clear sky run alongside, so something is always
hunting:

- **Public alerts** from the surveys, searched for transients nobody has
  reported yet, and [followed with the telescope](#target-of-opportunity-too-observations) when the rig can reach them.
- **Our own old pictures,** searched again whenever the methods improve.
- **Variable stars** from the measurements the patrols keep anyway. A new
  one is likely over a season, but how likely is unknown until we know how
  precise our photometry is in M31's crowded field. Useful, but not the
  "new object tonight" kind of find.

The rig's depth is now measured, not estimated (phase 0, `depth.py`, 16
October 2026), and it is shallower than first guessed: the best M31 stack
so far, 54 minutes of 16 s frames, finds half of the stars planted in it
at G 17.6 and 90% at 17.0. A first guess of 17.5 to 18 in 5 minutes was
too hopeful. Novae near their peak (16 to 18) are still within reach;
the fainter half of them are not.

The project has an objective finish line. Can telescopeyoke:

1. recover fake transients planted in its own frames?
2. recover known M31 novae from its own data?
3. produce a candidate packet a professional would trust?
4. flag a source nobody has reported, before somebody else does?

When it can do all four, "AI discovery tool" is a description, not
marketing. The discovery still belongs to the person who reports it.

## Running a discovery night

What a person does; everything else is automatic.

1. Phone alerts, once: put your Telegram bot's token and chat in
   `config.toml` under `[telegram]`, then `./ty notify --test`.
2. On a clear night, after the setup routine: `./ty patrol m31-panels
   --plan` says whether it is ready and what it would do, moving nothing.
   Then `./ty patrol m31-panels` points, images and searches each panel.
   A panel's first good night becomes its reference (`./ty reference
   M31-P3` lists them), whether it was imaged by the patrol or by
   `shoot.py` alone; every night after is searched against it. Each
   panel's final picture and search run in the background while the mount
   goes on to the next panel, and the live picture on the page is drawn in
   the background too, so the camera and the mount never wait for either.
   A subtraction whose stars did not line up with the reference (worse
   than 0.8 px, or as many dark leftovers as bright ones) is not searched:
   the answer says why, and nothing goes to the phone.
3. Anything nothing explains comes to your phone with its pictures and a
   report packet, and the patrol takes a second look: at once for a single
   field, and for a mosaic once its panels are done, going back to the
   panel. The second look dithers before its first frame, so a candidate
   lands on other pixels: a camera defect stays put on the sensor, a real
   object moves with the sky.
   `./ty candidates` lists the open ones; `./ty candidates M31-P3 --dismiss
   ID --reason LABEL` closes one that is not real.
4. To claim one, tell the agent "claim ID": it makes a fresh `./ty report
   ID`, checks the Transient Name Server, fills in the form, and you press
   send ([reporting](discovery/reporting.md)).
5. New transients: `./ty night` and the evening's briefing list those up tonight, and `./ty brokers --watch`
   says new ones through the night ([above](#target-of-opportunity-too-observations)).
6. Old nights are searched again with `./ty patrol --sweep` (the last 3
   days) or `--sweep --all-history` after an improvement.
7. Fresh fields: `./ty night` lists under `other_fields` the big galaxies
   up tonight that no programme watches, and `./ty patrol FIELD` patrols
   any of them. Its first night only makes the reference; later nights
   are searched. A programme "watches" a galaxy when the galaxy's centre
   lies in one of its frames: the camera's rectangle, placed by the
   reference's own plate solve (`./ty reference NAME --locate`; `depth.py`
   keeps the solve of every stack it measures), by a mosaic's plan, or at
   the catalogue centre turned as at the last solve (`planning/footprint.py`). A
   reference counts only when a numbered version is kept with its
   picture, not because a folder exists. The fields are ranked by what
   a watch adds tonight, each with its reasons (`why`): searchable tonight
   (a reference kept) or only giving its reference (half); days since it
   was watched, up to 20, since a supernova stays near its peak about
   three weeks, so a field watched last night adds little; how much of
   the galaxy the frame holds; and how well placed it is. No galaxy
   distances are kept, so the supernova rate is not ranked.

   On 2 November 2026 at 19:50, with the real site and data, the old
   list was M81-M82, NGC 7331, NGC 2683, NGC 147 in the planner's order
   (no reasons). The new one is NGC 2683, NGC 147, NGC 891, M74, all
   never watched. M81-M82 was watched at 02:51 that morning, and NGC
   7331 was being patrolled at 19:48, so each would add the least.
   `best_tonight` was the planner's top five (M39, M45, M81, M82, NGC 869),
   with M82 counted separately and the Double Cluster as one 14' half.
   It is now M39 (0.33 of the frame, never imaged), M45 (a 3x5 mosaic,
   imaged once, 20 days ago), M81 with M82 (one frame, 0.55), NGC 869
   with NGC 884 (the Double Cluster in one frame, never imaged) and M31
   (a 4x6 mosaic, 8 nights). Both lists come from `tonight.py`'s targets,
   which are kept above the measured skyline and its margin in darkness;
   the mount's own limits are checked when a GoTo is asked for
   (`mount.py --dry-run`), not here. Outside M31 and M33 this is a supernova watch, not a nova
   hunt: novae in M81 peak near magnitude 20, beyond this rig's G 17-18
   ([design](discovery/design.md), the table of programmes). A field with a bright supernova in it now (NGC
   7331 with SN 2026aaiv, November 2026) gets a reference holding that
   supernova: the Rochester list explains it on later nights, and the
   subtraction then sees it fade rather than arrive, which takes nothing
   away from a new one elsewhere in the galaxy. A survey picture from
   before it went off would need a different telescope's stars matched to
   ours, which the subtraction does not do.

8. What the outlook gathers besides the programmes (`./ty night`, or
   `./ty outlook` for the same as short text, with `./ty transits` and
   `./ty brokers` beside it, the discovery-night skill). It leads with
   `recommendation`: what to do with the clear spell from now. It starts
   at the later of the clear spell's start and the time asked (setting up is
   not counted: the owner, 20 December 2026), and on a marginal night leaves
   `agent.SLACK` (a fifth, at least 10 minutes) unplanned for cloud and fog. In order: a watch
   window tonight, then a second look at a candidate seen on more than one
   night (a mosaic's panel alone for `agent.FOLLOW_MINUTES`, since the
   panels that fit go by their own priority and may miss it), then a
   research lead up tonight, then the programmes as
   their fields come best, each only if it can finish in the clear; a
   mosaic takes the panels that fit), each field and panel costing
   `patrol.OVERHEAD` (1.5 min: the GoTo and the plate solve) on top of its
   frames, and why each other one is left out. With fog forecast inside
   the clear spell (`fog_hours`), a
   brightness measurement (a star watch, a lead's look) is left out unless
   a watch window makes tonight count. `alternatives` are the other
   choice: big targets up in the plan's time that no step images. The
   short text (`./ty outlook`) is for "what's interesting tonight?": the
   plan, the other choice, the sky, the candidates, and only what is up
   tonight; the research queue and the papers are `./ty research`.
   The clear spell runs to the end of its last clear hour (3 November
   2026: a single clear hour had come out as no time at all). The clear
   spell is the hours at least half of the forecasting centres (Met
   Office, ECMWF, DWD ICON, NOAA GFS, and Meteosource for the next 24 h
   when `[meteosource] key` is set: `feeds.CENTRES`) call clear, as
   [Meanwhile](https://meanwhileinspace.com) counts them; when that differs from
   Open-Meteo's default forecast (the Met Office's in the UK) the sky line
   says "forecasts disagree", and a night is GO only when three in four
   agree through the spell; a split spell names where three of four or
   more agree. Rain, fog, dew and the mean cloud are judged the same way
   (at least half the centres), so the one forecast's rain or fog cannot
   make a night NO-GO that the centres call clear. `./ty tonight --forecast`
   sets the four side by side, hour by hour, with the dew gap, wind and
   visibility ([4 November 2026](nights/2026-11-04/whats-interesting-tonight.png)).
   Without the centres the
   default forecast stands ([3 November 2026](nights/2026-11-03/forecast-centres.md): the
   default gave one hour, three centres cleared 00:00-03:00). The
   research (`./ty research`, and `research` in `./ty night`) names the next leads waiting (`next_waiting`, why each was
   flagged) beside the most intriguing ones already looked into:
   - The catalogue (`data/targets.csv`, built by `build_catalogue.py` from
     OpenNGC's v20260501 release) holds what a stack reaches, not what the
     eye sees: galaxies to magnitude 12 and 1.5' or larger (1,050, from
     193 under the old eyepiece cut of 10.5), clusters and nebulae 20' or
     wider however faint, and everything the old cut kept. Each galaxy
     carries its type, and every recommendation says what the object is
     from the catalogue alone (`what`: "spiral galaxy (Sb), seen nearly
     edge-on", the edge-on or face-on from its two axes). Nothing is
     written about an object that the catalogue does not give.
   - The AAVSO Target Tool (`campaigns`): variable stars AAVSO's alerts,
     campaigns and sections ask for, kept to those measured in V or any
     filter whose range reaches between `variables.py`'s BRIGHTEST and
     FAINTEST, up in the dark here; AAVSO's high-priority ones first, then
     the most overdue for their cadence. It needs a free Target Tool
     account's key, kept in `~/.config/telescopeyoke/aavso-key` (or
     `TY_AAVSO_KEY`); without one the list is empty.
   - ExoClock (`./ty transits`): its priority for each planet (the timings
     kept for ESA's Ariel mission), the timings it has had lately, the
     smallest telescope it lists, and how many minutes tonight's predicted
     middle may be out (the ephemeris's epoch and period errors carried to
     tonight). The transits ExoClock wants timed come first.
   - The surveys' new transients (`./ty brokers`, ALeRCE): about a minute,
     so it runs in the background and its line comes when it lands. Each
     one left also carries what Lasair's Sherlock says it sits on (a
     galaxy, a nucleus, a star), the galaxy's distance and so the
     object's absolute magnitude: a supernova near its peak is -17 to
     -19.5. Lasair needs a token, kept in
     `~/.config/telescopeyoke/lasair-token` (or `TY_LASAIR_TOKEN`).
   - Comets to magnitude 12 (was 11), ten at most, each with how fast it
     moves (`motion_arcsec_min`), which sets the longest frame that keeps
     it sharp.
   - How old each outside feed's data is (`sources`): fresh, cached within
     its time, stale (an older copy kept because the source failed) or
     unavailable. A stale feed is said, never given as tonight's.

   On 3 November 2026 at 11:50, for that night with the real site and
   data, the fresh fields went from NGC 2683, NGC 147, NGC 2403, NGC 891
   to NGC 2683, NGC 3079, NGC 147, NGC 2403: NGC 3079, an edge-on barred
   spiral of magnitude 10.7, was outside the old catalogue. The big
   targets were the same (M81 with M82, M45, M39, M34, the Double
   Cluster). ExoClock listed WASP-11 b and HAT-P-16 b at low priority with
   their middles good to 0.3 minutes, and TOI-4153 b not at all.

   - Papers (`./ty literature`, and `papers` in `ty night`): arXiv's
     newest on Tabby's star, novae in M31 and M33, dipping and dimming
     stars and transit timing, asked once a
     day. On 3 November 2026 its first run found two Tabby's star papers
     the project had not known: Madurga-Favieres et al. (MNRAS 550,
     stag1273, July 2026), a giant companion at 2.3 sigma with a 1.1%
     deep, ~21 h transit, and Zhu & Liu (arXiv 2610.34806, 26 October
     2026), which reads that transit as a planet with a ring.
   - A programme's dated events (`[[watch]]` in its file, with the paper
     it comes from): `ty night` says when tonight is inside a window and
     when the next one is. Tabby's file holds the companion's windows
     from the paper's Table 1: 18-23 October 2026 (the authors'
     likeliest; the star was measured on 17 October, the evening before
     it opened, and not again until 2 November), 14-16 January 2027 and
     28 February to 2 March 2027. A 1.1% dip needs each night's level to
     about 0.3%; the two nights measured so far differ by 0.22 mag, far
     more than that, so the level between nights has to be made steady
     (`precision.py`) before January's window means anything.

   Accounts held since 3 November 2026: the AAVSO Target Tool and Lasair
   (their keys in `~/.config/telescopeyoke/`, readable by their owner
   only), OccultWatcher Cloud (its predictions are read on its site) and
   the Transient Name Server (approved 3 November; its bot TelescopeYoke_bot,
   number 198068, key in `~/.config/telescopeyoke/tns-key`, lets
   `brokers.py` ask it whether a transient is already reported). Not asked: Fink, which sorts the same ZTF alerts ALeRCE
   does. The Minor Planet Center gives an observatory code only once
   measured asteroid positions from here have been sent, so there is no
   account to make for it yet.

What is kept, and what has to be kept to reproduce a find, is in
[data.md](data.md).

## The rest of this specification

- [Design](discovery/design.md): what the rig can reach, the hunts that
  wait, how a discovery is made as likely as possible, the seven layers it
  is built in, what could go wrong, and the sources.
- [Results](discovery/results.md): what phase 0 and phase 1 have measured,
  and the variable-star precision.
- [Reporting](discovery/reporting.md): how a find is reported and credited.

## Phases

Ordered by what most raises the chance of a discovery soonest. Each phase
ends with a scientific proof, not just working code.

| Phase | Build | Proof |
|---|---|---|
| 0 | Depth and completeness: `depth.py`, planted fake stars, at 60 to 600 s | a recovery curve for each M31 region and exposure. **Built 16 October 2026;** [results](discovery/results.md#what-phase-0-measured) |
| 1 | References, calibration, proper subtraction, the candidate database, vetting and forced photometry for M31. **Software complete, 16 and 17 October 2026: all of it built and tested. Scientific validation under way: realistic fakes measured, a real nova recovered from archive images (AT2024koe); a find of our own still to come** | planted fakes recovered; a planted rising fake gets the right light curve; a known asteroid and a known variable set aside |
| 2 | The M31 patrol, scheduled by priority. **Built 16 and 17 October 2026: `patrol.py` for one field or M31's 4 x 2 panels, ordered by novae reported x share caught x days unwatched, fitted to the night; each panel's first night becomes its reference. Proof to come: a known nova recovered** | a known nova, past or current, recovered from our data |
| 3 | M33 | a first M33 night with its completeness measured |
| 4 | Comets in coronagraph pictures. **Moved out of telescopeyoke on 8 November 2026: it needs no telescope** | — |
| 5 | The report packet. **`report.py` built 17 October 2026: 95 s for a real candidate. Since then: made at once for every unexplained candidate and sent to the person's phone (`notify.py`, Telegram), a second look at the field taken while the telescope is there, and the form filled in the browser by an agent for the person to send (`docs/agents/claiming.md`)** | under five minutes from a confirmed planted fake to a packet |
| 6 | Public alerts (`brokers.py`). **Built 17 October 2026: ALeRCE's new transients, bright enough and up here tonight; the month's search run (its one real find was AT 2026aexm, already on the Transient Name Server). Since 22 December 2026: the Server's own hourly lists, the watch, the coverage check and the interruption ([above](#target-of-opportunity-too-observations))** | a real public transient observed; an unreported-transient search run over a past month of alerts |
| 7 | Every session searched; old frames searched again on each improvement. **Built 17 October 2026: each new stack of a field with a reference is searched in the background; `patrol.py --sweep [--all-history]` for the rest** | every science picture checked automatically; a rerun finds fakes planted in old frames |
| 8 | Real-or-bogus classifier; proposed follow-up. **Dismissal labels kept from 17 October 2026 (`candidates.py --dismiss`). `realbogus.py` built 17 October 2026: trained on stars planted in five M31 nights and on the peaks the subtraction left, tested night by night; its probability is in each vetted candidate's evidence ([results](discovery/results.md#real-or-bogus)). Since 2 November 2026 an unexplained candidate that is one of three or more within 2 arcminutes is listed as "probably residue" and not alerted (novae do not come in groups; a bad patch of the subtraction does): that night four M31 alerts were one such group. The score itself still decides nothing: its cut keeps 95% of planted stars, and a real nova must never miss its alert. The classifier never trains on "probably residue"** | a measured fall in false candidates; a candidate leads to a useful repeat |
| 9 | Variable stars, dippers like Tabby's star, and known exoplanet transits timed with the 150P. **Built 17 October 2026: `variables.py` (light curves from batches of each night's frames, against VSX, with any dip flagged), `starwatch.py tabby` (a nightly look at KIC 8462852, warning of a dip; since 3 November `archive.py` searches Kepler's light curves for other stars like it: [archive](archive.md)) and `transits.py` (tonight's whole transits from NASA's Exoplanet Archive; the depth and timing fitted from a night's frames)**. Since 20 October: `transits.py measure` gives a verdict before any fitted number, the calibration and timing checks, BJD_TDB and the exposure headroom; `precision.py` finds what limits a night's photometry; `shoot.py --hold PX` keeps the target on the same pixels | a first VSX submission; a transit timed against its prediction |
| 10 | Several telescopes together: other people's telescopeyoke rigs sharing fields and confirming each other's candidates. **Needs other users first** | a candidate confirmed by another telescope |

Phases 0 to 2 run through the 2026 to 2027 M31 season if the weather
allows.
