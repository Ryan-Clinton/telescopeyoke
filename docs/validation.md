# Checking it under real sky

[README](../README.md) · [All docs](README.md) · Guides: [First night](first-night.md) · [Setup](setup.md) · [Imaging](imaging.md) · [Calibration](calibration.md) · [Focus](focus.md) · Science: [Discovery](discovery.md) · [Results](results.md) · [Validation](validation.md) · [Data](data.md) · Developers: [Contributing](../CONTRIBUTING.md) · [Agents](agents/README.md)

This page is the one record of what has been proven on real hardware.
The README's "What has been proven", [Results](results.md), the guides and
the home page follow these conclusions; where they differ, this page is
right and they are out of date. How it is kept: one table of the
present state, and under it dated accounts that are not rewritten. A fix committed after a night is not a
proof: a feature that failed on the sky stays failed here until a later
night shows the fix working. The account underneath, night by night, keeps everything that was
tried, including figures later found to be wrong.

## Current conclusions

As of 31 December 2026, on one rig: the author's EQ3 Pro and 150P, on Ubuntu.
This is the only summary of the present state. The tables it replaces, with
their longer histories, are kept as they stood in
[earlier summaries](validation/earlier-summaries.md); the dated nights below
are the evidence.

<a id="what-has-been-proven-feature-by-feature"></a>
<a id="the-183m-from-4-november-2026"></a>

### What has been proven, feature by feature

| Label | Means |
|---|---|
| ✅ **Sky** | worked under real stars |
| ✅ **Hardware** | worked on the real equipment, by day or indoors, or needs no stars |
| ✅ **Archive data**, ✅ **In use** | proven on public data with no telescope; or a thing people use, in use for real |
| ⚠️ **Partly** | worked once, or with a limit that matters: the row says which |
| 🧪 **Simulated** | only on the simulated rig, another project's simulator or made-up data |
| 🔲 **Built** | written, not yet used where it is meant for |
| ❌ **Not working** | tried for real, and failed |

**The mount**

| What | Where it stands | Evidence and limits |
|---|---|---|
| GoTo centred by plate solving | ✅ Sky | to about an arcminute, from a home 10° out by eye |
| Polar alignment from three plate solves | ✅ Sky | 3.3° to 0.1° over six rounds (13 October); repeats to 0.06-0.11° with the bolts alone (1-2 November), 0.01-0.02° on 16 and 20 December. Why a reading moved between nights is not known; the advice in turns of a bolt is not yet to be believed |
| The true home, found and marked (`findhome`, `truehome`) | ✅ Sky | 10.66° out by eye to 0.19° on the marks (17 October); 0.00°/0.01° on the check (19 November, [record](nights/2026-11-19/home-and-solves.md)) |
| True home and the bolt guide in our own KStars (`ekosmount`) | ⚠️ Partly | 26 December: home 0.61° out, driven to and set, then 0.01°/0.01° in four of the same eight directions, and 0.03°/0.01° by `findhome` minutes later; after one refusal for slack in RA. 28 December, still the version before True Home was rewritten (`e8de776`): 1.08° and 1.24° out, set, then 0.00° and 0.01° by its own check; `findhome` +0.03° ± 0.04° and -0.01° ± 0.03°, half its places from before other work, so not yet counted. The rewritten True Home (`78318a5`), pressed by the owner at 04:44: 0.70° and 0.49° out, set, then `findhome` -0.01° ± 0.04° and -0.02° ± 0.03°; its own check was lost to cloud. **29 and 31 December, the version for KStars (`0ef1d43`): four runs of four within 0.05° of `findhome` on both axes** (0.04° at most): as found, put out by half a degree each way, and measuring only, with home 1.0° and 1.5° out ([result](results.md#true-home-against-our-own-measurement-29-and-31-december-2026)). Focus and the polar bolts by the spoken numbers, 28 December: 28 to about 3 by hand in gusts; 6.1' to 0.5' by its own reading, 0.3'/0.3' and 1.5'/0.2' by `polaralign` ([result](results.md#focus-and-polar-alignment-by-ear-28-december-2026)). On 26 December, bolts turned by the spoken numbers to about 2' by the guide, 3.9-4.5' from the pole by `polaralign`; up-down rate learned, left-right not ([account](development/bolt-guide.md), [result](results.md#a-bolt-guide-and-true-home-inside-ekos-26-december-2026)) 1 January 2027, the camera held at -5 °C for the night (`indicam night`): home 1.45° and 3.69° out, set, then 0.00°/0.01° at four places, 6 minutes, the night's KStars closed for it and open again after, the camera never let go; once |
| True home waiting out cloud and going on from where it was (`ekosmount home`) | ⚠️ Partly | 29 December, one night, our own KStars at `0ef1d43`: three places measured, then 43 minutes of cloud, looking every 2.7 minutes; the other five measured when it cleared, home found, set, checked and the mount parked, untouched. Not shown: its two-hour limit, or cloud during the check ([result](results.md#true-home-waits-out-the-cloud-29-december-2026)) |
| Slewing and centring by Ekos (`ekosmount goto`) | ⚠️ Partly | 26 December, one success on the sky: IC 405 from 19' out to 2" by Ekos in 71 s, and 0.5'/1.1' off by our own plate solve afterwards; no sync sent. The slew was short (re-centring a target just imaged); a long one is only shown on the simulator, over 2° out to 0.1' and 0.7'. A try through Ha failed (too few stars in 2 s), so L goes in for the pictures |
| One pointing correction for each side | ✅ Sky | 17 October |
| Through the SynScan handset | ✅ Sky | every night to mid-November; its serial lead has been broken since 8 December |
| Without a handset, SynScan Wi-Fi adapter | ✅ Sky | home found (19 and 22 November) and whole nights run (1-2 December) |
| Without a handset, EQDIR lead, our own link | ✅ Sky | polar alignment, home, GoTos and patrols on 14 and 16 December |
| Through INDI's EQMod on the EQDIR lead | ⚠️ Partly | guided on M45 (17-18 December) and through the night of 26 December. The rig's normal link since 22 December; no whole night without a stop yet. Our EQMod is version 1.2, and two faults mended in 1.6 and 1.7 are in it ([roadmap](roadmap.md#handing-work-to-established-software)) |
| "This is home" in our EQMod 1.8 (sets home where the mount stands; `6ee08b9`) | ✅ Hardware | 28 December, two sets of 13 checks on the EQ3 at `ec33793`, and the first set again at `6ee08b9`: set about 4° away with nothing moving; refused while parked, tracking, slewing or with the lead out; the counts kept through the power off and on, the lead out twice and a restart of the driver. A session under the stars on `6ee08b9`: GoTo, sync, park and reconnect right; 15 minutes guided at 2.9" and 2.2", outside the usual, with knocks as frequent on the older driver ([result](results.md#this-is-home-in-eqmod-on-the-mount-28-december-2026)) |
| Checking that the telescope really turned | ⚠️ Partly | it caught one real fault; 109 looks on a working mount stopped none wrongly |
| Landmark found again and centred | ⚠️ Partly | ✅ hardware, by day: three of three on 6 December, 0.1-0.5′ off ([below](#the-morning-of-6-december-2026-a-landmark-found-and-centred-unaided)); one landmark 23 m away, starts within 2.2°, the tripod not moved |
| Azimuth recovered from a landmark after the tripod moves | 🧪 Simulated | |
| Polaris by day | ❌ Not working | searched three times, not found |
| Drift model and Dec correction | ⚠️ Partly | an earlier, cruder version only |
| Mount tested on a fixed light or wall, no stars (`landmark.py lash`) | ✅ Hardware | lost motion, wrong-way and sideways motion for each reversal: 56 runs, 4,068 moves, 4 to 13 December, through the handset, Wi-Fi and EQDIR links; agrees with a star test ([guide](mount-diagnostics.md)). One mount; Dec only; EQMod only in its simulator (22 December), where 60″ moves counted 0 to 94″: not usable there yet |
| Dec drive | ⚠️ Partly | backlash measured many ways, 237-600″ by setting; it goes to an engineer in January 2027 ([investigation](dec-investigation.md)) |
| Through ASCOM Alpaca | 🧪 Simulated | ASCOM's own simulator only |

**Focus and guiding**

| What | Where it stands | Evidence and limits |
|---|---|---|
| Motor autofocus by Ekos, through myFocuserPro2 and INDI | ✅ Sky | HFR 2.14 on 18 December; HFR 2.29 on 20 December with the cooled camera kept cold ([below](#20-december-2026-the-183m-handed-to-indi-and-ekos-cold-and-taken-back)). 29 December, the first since every script asks Ekos through `ekos.py` (`9d8590b7`): verified at 9789, HFR 2.76 by Ekos and 1.92 by our own check (1.93 is usual), the camera warm; and a focus stopped part way on the real kit, the camera back with its keeper in 34 s ([result](results.md#ekos-focuses-through-its-one-way-in-29-december-2026)). It has to start near focus. Our own focusing engines, which reached HFR 1.67 on 18 November, are removed |
| Refocusing by itself during a run | 🔲 Built | through Ekos; focus *between* runs is what was done on 20 December |
| Measuring the stars, focusing by hand | ✅ Sky | HFR 2.0 on the 183M |
| Click, tone and focus levels | 🧪 Simulated | |
| Filter focus offsets | ⚠️ Partly | measured by the old engine: all seven filters within HFR 1.3-1.6 unrefocused (9 November), L, R, G and B one set, SII, Ha and OIII another (21 November), Ha +4 and SII +16 half-steps from L (22 November). To be measured again by Ekos, in the new controller's counts |
| **Guiding by PHD2**, the only guider since 22 December | ⚠️ Partly | guided about 2 h 45 min in stretches on 26 December: 84 guided frames of 16 and 120 s, RA 1.3 to 2.2″ and Dec 0.5 to 1.7″ RMS from 00:21 to 00:41, 3.4 to 4.2″ in RA earlier; the camera stalled three times before its driver streamed ([record](nights/2026-12-26/guiding.md)). First, on 17-18 December: one 20-minute run on M45 with six dithers, 11 of 21 frames kept, the rest cloud ([result](results.md#phd2-guiding-through-eqmod-on-the-sky-17-to-18-december-2026)). By PHD2's own log RA was 6.4″ RMS and Dec 3.6″ over 193 settled frames: rougher than the old guider's best night, the cause not yet separated. Not yet: tuning, a whole night, recovery from a camera stall by itself |
| Guiding by the project's own guider, **removed 22 December** | history | its results stand as its own: 120 s frames (10 November), 300 s (13 November), 180 s RA only for five hours at 1.22″ RMS in RA (1-2 December), restarts by itself (5 December). None of them is PHD2's |

**The cameras and pictures**

| What | Where it stands | Evidence and limits |
|---|---|---|
| Cooled mono camera (183M) and filter wheel | ✅ Sky | held cold all session since 4-5 November; seven filters, each position confirmed; plate solves in 0.2-0.3 s |
| Cooling at a cold start, and after a fault | ✅ Hardware | ours: three gentle starts of three on 20 December, but one of 29 December plunged, and it now rests the cooler 30 s first (two of two gentle); INDI's driver as mended here: three of three on 29 December, but one of 30 December plunged. The cause, shown on 30 December: [the camera keeps its old cooling power](development/cooler-plunge.md). Its driver 2.23 lets that go first: no plunge in seven starts and after two losses that day ([below](#20-december-2026-the-183ms-cooler-at-a-cold-start-and-after-a-fault)) |
| Darks and flats | ✅ Sky | darks at -5 °C and 0 °C; dawn flats in all seven filters (21 November), and flats by a light panel on 21 December at the gains now used |
| Shutter time corrected (183C) | ✅ Sky | a 10 s frame was open 6.4 s, now 9.6 s |
| Imaging and stacking | ✅ Sky | 10,025 frames kept, 51.4 h, over 30 nights (`./ty stats`, 20 December). Long stacks reach a noise floor |
| Every night joined into one picture (`stitch.py`, Siril) | ⚠️ Partly | made from kept stacks of M31 and M33 (20 December); the old colour camera's stripes still show. A patrol handing its stacks on by itself has not been seen on a real night |
| Colour from L, R, G and B | ❌ Not working | the first try's filters drifted apart (5 November); fixed, not taken again |
| Camera, wheel or focuser through ASCOM Alpaca | 🧪 Simulated | ASCOM's own simulator only |

**The site and the weather**

| What | Where it stands | Evidence and limits |
|---|---|---|
| Skyline by the telescope's own survey | ✅ Hardware | by day, 28 bearings in 34 minutes (17 October) |
| Skyline by the security camera and Hugin (`skysweep.py`) | ⚠️ Partly | one garden, 21 December; in use after the owner's check. The house, 2 m from the camera, is an estimate, and no bearing has been checked against stars ([Skyline](skyline.md)) |
| Skyline checked against a night's frames (`skylinecheck.py`) | ✅ Hardware | run on 3 November's frames; not yet on the new skyline |
| Skyline as files for N.I.N.A., KStars, Cartes du Ciel and Stellarium (`skylineexport.py`) | ⚠️ Partly | written from the real skyline, to the rules in each program's source, 22 December. KStars: put straight into its database (`--kstars`), a real KStars started on it held all 181 points (`./ty boltsim --skyline`, 27 December). Not yet loaded in the other three |
| Skyline from a phone panorama | ⚠️ Partly | found in real panoramas, never tied to the compass on one; on a made-up panorama, from a fresh clone, heights a median 1° high and wall edges up to 6° wide (22 December) |
| Rain: Met Office radar, pySTEPS nowcast, IMPROVER | ⚠️ Partly | in use since 18 December. In a seven-day replay it warned of 26 of 26 showers, 16% of warnings false; the rule was chosen on those same showers. On its first scored day, 21 December, 23 of 58 judged forecasts had the arrival on time ([Weather](weather.md#rain)) |
| Cloud: EUMETSAT's cloud mask | ⚠️ Partly | in use since 18 December; right on 16 of 27 looks against the camera, the same as what it replaced |
| Cloud: the security camera, star by star (`skycam.py`) | ⚠️ Partly | followed cloud on 20 December, and on 26-27 December: clear on all six looks from 23:41 to 00:06 (40 of 43 stars the fewest), cloud on all 14 from 01:24 to 02:27 with showers on the radar, then 58 of 58 stars at 02:32. One gap on 28 December, stars only counted, no map: clear from 04:58 to 05:24, while home was checked and 15 minutes guided; 7 stars at 05:26, when the telescope's own frame had 2; none at 05:29. Not yet compared over a whole night. Needs calibrating again since the skyline sweep; its lens cracked in a fall that night, and the map has not been tried since. One camera model tried |
| Lights, speaker and phone alerts | ✅ Hardware | the call that woke the author when a run stopped (20 October) |

**Science**

| What | Where it stands | Evidence and limits |
|---|---|---|
| Nova patrols: subtraction, candidates, vetting | ⚠️ Partly | planted fakes recovered on real stacks; no find of its own. M31 and M33's main fields have no 183M reference in L yet |
| New transients from the Transient Name Server | ✅ In use | on the evening's list since 22 December, daily and hourly lists read live; one evening so far |
| Picking out near and urgent ones | ⚠️ Partly | finds the four supernovae worth it in a year of past reports, but its limits were set on those same four ([the year](discovery.md#a-year-replayed-what-one-150-mm-telescope-could-have-followed)). The next real event is the first test |
| Who has measured one already (Astro-COLIBRI) | ✅ In use | light curves for four past supernovae, 22 December, 5 to 7 minutes each. It holds only what those surveys publish |
| New transients in our own earlier pictures | ⚠️ Partly | the automatic match runs on the kept stacks and has named none yet; measured by hand, 22 December: one not recovered, one that cannot be told from its galaxy's centre |
| The evening's setup by itself (`./ty nightsetup`) | 🧪 Simulated | 30 December, in the demo: outside to ready in 1 min 42 s, and taken up again after cloud, the polar axis out, home out and a stop part way; it stopped with the right reason for soft focus with no motor and an unplugged camera, and an emergency park ended it. 31 December, in the demo: killed part way as by a power cut, it stopped the mount and measured what was left; a tripod knocked 1.2° was found by a plate solve and polar and home counted as unmeasured; a second start did nothing. Waiting for cloud past its end time is refused (tests). A knock under 0.5° is not caught. Not run there: Ekos's polar check, a motor focuser, a mount server, a cooled camera |
| A night with no agent, by its targets (`./ty nightorder`) | 🧪 Simulated | 31 December, in the demo, in two runs: setup then M45 from the schedule, where the night's end as a last step stopped itself and left the mount tracking; then, mended, armed and started by its plan (asked twice, started once), paused, resumed for the minutes still owed, and parked, the arming ended with it. Setup, three targets and the park went through in one run later that night, [asked for by browser chats](#31-december-2026-whole-pretend-nights-from-browser-chats). |
| A night that loses what runs it goes on by itself, a doubt about the pointing settled by the stars, and a telescope no chat pointed watched over (`nightorder.py`, `./ty mount confirm`) | 🧪 Simulated | 31 December, in the demo: [the account](#31-december-2026-a-pretend-night-killed-part-way). **Never on a real mount**. On Windows the guard's timer has run, with no telescope, and only while somebody is signed in |
| The telescope worked from an ordinary browser chat (`chattools.py`, `nightorder.py`) | ⚠️ Partly | 31 December, by real Claude and ChatGPT chats on the pretend telescope: [whole nights, an evening's setup, cloud, a fault and changes of mind](#31-december-2026-whole-pretend-nights-from-browser-chats); [capability by capability](chat.md#what-has-been-shown). Guided runs, Siril pictures and a hidden new star too. Not from a chat: cooling, which is not simulated. On the real telescope, one night, 1 January 2027: targets centred, a move stopped, pictures guided and not, focus, polar measured, true home set. A plan left to run with the chat closed **failed at its first aim**: [the night](#1-january-2027-the-real-telescope-worked-from-browser-chats) |
| The mount after its server dies (EQMod 1.8, `./ty indimount serve`) | ✅ Real mount, indoors | 31 December, 10° moves from home, the server killed as each began. Left alone, the motors finished the move, and the server would not start again away from home. Mended and tried again: started where it stood on its own counts, taken home to 0.00°; and `./ty mount stop`, now over the lead the server had let go, stopped it half way (4.98°), then home again. `./ty eqmodcrash` does the same on a pretend board, with the two starts that must still be refused. Not tried: a laptop that restarts, or a move under the stars |
| The kit's servers together, each stopped part way (`indimount serve`, `myfp2 serve`, `keeper`) | ✅ Real kit, indoors, cap on | 31 December, once each, with the mount link, the focuser's server and the camera's keeper up together; the guide camera gave 6 frames of 6. A focuser move ended by a stop signal and by Ctrl-C: the motor stopped both times. Its server killed in a move: the motor went on to the count it was sent to (12494) and stopped, and the server started again read that count. The wheel went one place and back. A cooling stopped at 14.7 °C on the way to 0 °C: warmed at about 3 °C a minute to 23.3 °C, cooler off, camera closed. The keeper killed while cooling, and the camera's USB cut while cooling, are [below](#31-december-2026-the-cameras-keeper-killed-and-its-usb-cut-while-cooling). Not tried: any of it outside |
| The night watch waking the agent | 🧪 Simulated | the live list, in the demo, for minutes; never a whole night |
| Interrupting the schedule for one, and resuming | 🧪 Simulated | 22 December, in the demo: M31 deferred, a transient imaged, M31 taken up again |
| A new transient followed and measured | 🔲 Built | never under real stars. The rehearsal kept 7 frames where 8 are needed, so it gave no brightness |
| One star's brightness (Photutils) | ⚠️ Partly | about 0.02 mag from night to night, one field ([20 December](nights/2026-12-20/photometry.md)) |
| How small a fade it would see | ⚠️ Partly | by fades planted in the measured brightness of eight recorded runs, 21 December: on Tabby's star 0.10 mag always found, 0.03 mag in one run of five; on the three requested stars 0.30 mag always found, 0.10 mag not reliably ([result](results.md#how-small-a-fade-would-be-seen-21-december-2026)). A dip of a few hundred parts per million is out of reach, by kept frames and a calculation, 23 December ([assessment](photometry-limits.md)) |
| Stars another project asks for (`askedfor.py`) | ⚠️ Partly | three observed and measured on 20 December, on nights outside their events: a first usual level for each, and no finding. No predicted event has been observed |
| Exoplanet transits | ⚠️ Partly | one attempt, WASP-12 b: dimming seen, not a detection |
| Photometric hold (`shoot.py --hold`) | 🧪 Simulated | |
| Kepler and TESS archive search | ✅ Archive data | Tabby's star's four known dips and nothing else; 16 leads, none a discovery |

**Running the night**

| What | Where it stands | Evidence and limits |
|---|---|---|
| A night run by an AI agent | ✅ Sky | Claude Code on most nights; ChatGPT through Codex on 28 November ([below](#the-night-of-28-november-2026-run-by-chatgpt-not-claude)) |
| Night's end, unattended | ✅ Sky | parked at home and told, 4 November, 05:23 UT |
| Night's end, on the person's word | ⚠️ Partly | parked and warmed on several nights; today's order (warm-up started before the park) has passed its tests, not a night |
| A night's imaging by Ekos Capture (`ekoscapture.py`) | 🧪 Simulated | 29 December, on KStars's, INDI's and PHD2's simulators, Ekos the only one to ask for a picture: two targets, L and R, 8 and 5 frames accepted, three spoilt by pretend cloud taken again, dithers through PHD2, one refocus in the sequence, darks, bias and flats, parked ([what it showed](roadmap.md#ekos-capture-on-simulators)). A refocus due under cloud ends the sequence. On the real camera, indoors, cap on: four short frames warm, then 120 frames of 60 s out of 120 at -5 °C on 29 December, the sensor within 0.4 °C in each ([C8](development/ekos-sky-test.md)). That was held short of a pass because the frames did not say their readout speed and set temperature; the driver writes both now, seen in its first real frames. No night |
| A night's run by `shoot.py` on Ekos's frames (`[camera] backend = "ekos"`) | 🧪 Simulated | 30 December, sky, mount and guider joined: guided and dithered through PHD2, filters with their focus offsets, refocused, cloud, stopped, killed, across the meridian, the camera lost and cooled again, darks matched; nothing moved in an exposure ([what it showed](roadmap.md#ekos-capture-on-simulators)). Not on the real camera or mount |
| The imaging steps by Ekos's Scheduler (`ekosscheduler.py`) | 🧪 Simulated | 29 December, the same simulators, 4 s frames: a better target broke in and the first went on after it; cloud waited out, not parked; KStars killed, and the night taken up from its folder with no frame lost or taken twice ([what it showed, and what it left out](roadmap.md#ekos-scheduler-on-simulators)). The first science run got past a dither that never settled only because our watch gave the list again; run again with PHD2 named in KStars's own profile, it passed with no stall. A camera disconnected in INDI came back only as our watch gave Ekos the list again, not by Ekos itself; a change to KStars that does it passed the same trial and is not in any KStars released; not tried with a real camera's USB. Repeated from a new clone of GitHub. A stop made in KStars holds until it is taken back. 1 January 2027, the command for the real telescope (`night`) on a pretend EQMod, with and without the real mount's RA slack: 110 frames across the meridian, a second target, guided by PHD2 throughout, and stopped by its own watch past a limit. No real telescope: Ekos does not pass through the mount's limits |
| The mount's limits held for every program, by hour angle and distance from the Sun (a change of ours to INDI's telescope class) | ✅ Real mount, indoors | 30 December, 19 tests on a pretend mount and the real EQMod on its simulator: GoTos past 7.5 h refused either side, tracking and a hand slew stopped, a GoTo 30° from the Sun refused ([what it is, and what is not shown](development/offering-to-indi.md#the-mounts-limits)). `mount.py`'s own limits stay as well. On the real mount, 1 January 2027, 14:33: GoTos 2.1 h west and east and 65° from the Sun refused with nothing moved, tracking and a turn further out stopped, the way back let |
| The schedule waiting out cloud and going again | ⚠️ Partly | 20 December, one night, mended as it went |
| The evening's briefing | ✅ In use | 20 and 21 December |
| A recorded night replayed under other plans (`nightreplay.py`) | ⚠️ Partly | checked against one night, the one it was built on ([record](nights/2026-11-04/replay-check.md)) |
| Live stream on Twitch and YouTube | ✅ In use | since 20 October and 1 November |
| The companion (another observatory's NINA and PHD2 night) | ⚠️ Partly | published logs of three other observatories, and the owner's own frames; never a stranger's frames and logs together, never live beside another observatory |
| The application window | ⚠️ Partly | the demo only, on Ubuntu |
| Windows | ⚠️ Partly | camera frames indoors; from the 0.5.0 zip on Windows 11 (Python 3.12, its libraries already there), `.\ty` ran the planner's demo, the pretend mount's GoTo to M31, the doctor and the night analysis, which measured one real frame and left out two stacks (23 December 2026); on a clean Windows 11 (31 December 2026) `install.ps1`, the filter wheel, plate solving, the rain radar, PHD2's simulator and the guard's timer; [plans through N.I.N.A.](#31-december-2026-a-pretend-night-through-nina) on simulated equipment; the application's window opened on the demo and filled in, and its "Go to" worked (1 January 2027); no real mount driven |
| Several rigs at once, `--probe` | 🧪 Simulated | |

Two things anyone using it should know. The 183C exposed for less time than
it was asked (about two thirds at 10 s) until 13 October 2026, so stacks from
before then overstate their integration. And on one night the motors stopped
while the handset went on reporting every move as made: a GoTo with centring,
a polar measurement and the skyline survey now check that the view changed,
but a plain GoTo with no plate solve still takes the mount's word.

**Automated tests** (`tests/`, back since December 2026 after being taken out
on 4 November) cover pieces of the code, not the whole. The full suite's last
recorded run, on 22 December in a fresh clone, was 962 passed and 11 skipped
at `fd1610fa` ([the record](development/qualification-2026-12-22.md)); the
qualification it belongs to is still going on. A passing test is not a proof
on the telescope, and nothing is marked ✅ for one.

**Known limits:**

- The 183C's frames are slow through INDI on a USB 2 lead (about 4 s plus
  five times the exposure); on USB 3 a 1 s frame takes about 1.5 s. The 183M
  adds 0.43 s to each frame.
- After a slew the stars can streak for up to half a minute while the gears
  settle; a plate-solve picture is taken again while its stars are trailed.
- With a rough polar alignment and no guiding the aim drifts by an arcsecond
  or more a second, which limits exposures to a couple of seconds.
- The handset's GoTo overshoots right next to the pole, so `home` steers by
  the axis readout instead.
- The target ranking in `tonight.py` uses weights chosen by judgement.

`./ty instrument` says what the camera in use is ready for, from the files,
at any time.

## Questions set in October 2026, and their answers

The experiments listed when most of the code had met only a simulated sky.
"Not yet run" is as of the last edit of each row.

| # | Question | How | Result |
|---|---|---|---|
| 1 | Does "Focus good. Hold" land on the sharpest point, and how long does a turn of the knob take to be heard? | `./ty focus`, noting the HFR when it speaks and the `feedback_s` it prints on each level, then compare the star width (FWHM) of a stack taken there with one taken a touch either side. | Not yet run. |
| 2 | How much Dec drift does the compensation remove? | `./ty mount drift` before, `./ty mount compensate`, `./ty mount drift` after, at three or more hour angles. | First try did not settle; see the results below. One early figure: about -1.4"/s natural drift near M27 with the polar axis roughly 9 degrees out. |
| 3 | Does the quality pass beat the live stack and a plain stack? | `./ty compare` on the same 200 to 300 raw frames stacked three ways: star width, roundness, background noise, faint detail. | Partly: on 200 frames of M27, star width went from 8.4 to 6.9 px and roundness from 0.67 to 0.92 against the first-night stacker. |
| 4 | Does `--exposure auto` pick the exposure that gathers most usable light? | Run the same target at 1, 2, 3 and 4 s; compare accepted integration time and star shape with what auto chose. | It chose 1 s twice, on roundness. Whether 2 s would have given a better picture despite the stretch is untested. |
| 5 | Do four worker processes give the expected speed-up? | `./ty restack SESSION --profile` on 200 to 500 frames, with `--workers 1` and `--workers 4`. | 200 frames: 23.5 minutes before the rewrite, 3.9 minutes with four workers. |
| 6 | Does the polar measurement repeat? | `./ty polaralign --repeat 5` with the bolts left alone. It prints each answer and their scatter. | Run 1-2 November 2026: five checks with the bolts alone scattered 0.06° (1 November); `--repeat 3` on 2 November gave 0.06-0.11°. Five rounds on 6 October gave 5.2°, 1.1°, 0.4°, 0.6°, 0.2°, but the bolts were turned between them. |
| 7 | How quickly is a turn of the focuser heard on the USB 3 lead? | Dropped on 31 October 2026: its one-off command was taken out. `./ty focus` still prints `feedback_s` on each line. | Never run. |
| 8 | How long is the shutter really open? | `./ty camera_test --timing` (cap on, any time), then `./ty camera_test --trail` on a field of bright stars away from the pole. | Run 13 October. Each second asked for added 0.63 s; a 10 s frame's trails showed the shutter open 6.4 s. It changes with the driver's Speed control (1.25, 0.86 and 0.63 s at Speed 0, 1 and 2). `camera.py` now asks for more by the measured share, and a 10 s frame's trails then showed 9.6 s. |
| 9 | Does the sky's drift answer the Dec motor in proportion? | Dropped on 31 October 2026: its one-off command was taken out. | Never run. The three readings of 5 October (below) fit no one explanation. |
| 10 | Is one pointing correction for each side of the meridian enough? | `./ty mount pointing`: plate solves at -4, -3, -2, -1, +1, +2, +3 and +4 hours. | Yes, 17 October 2026: seven plate solves at Dec +40°, four east and three west (the house hides the rest of the west), each within 0.25° of its side's average, twice: before and after home was marked. On 6 October the east side was 5.8° out in Dec and the west 0.2°, from one place each. |
| 11 | Does a stalled mount get caught, with no false alarms on a working one? | Run `./ty horizon --trace` and a `goto --solve` on a working mount and see that neither stops; the verdict of each comparison is in the survey's log. | One real record, by day, and it showed a fault: see 7 October 2026 below. By day on a working mount, 17 October 2026: the skyline survey's 109 looks, each checked, and none stopped it. By night, not yet run. |
| 12 | How true is a panorama's skyline? | Tie a panorama to the compass with two marks (`./ty panorama`), then `./ty horizon --trace` to check it at the bearings where it bends. | Not yet run. |
| 13 | Does the daytime search find Polaris once the axis is close? | `./ty polaris find` on a clear afternoon after a night alignment, the tripod not moved. It looks within 1.6° by itself. | Not yet run. Two searches on 6 October, with the axis several degrees out, found nothing. |
| 14 | Does a whole night work on Windows? | Mount and camera together: GoTo with centring, focus, a run. | Not yet run. |
| 15 | Does `findhome` find the home position, and does marking it hold? | After polar alignment: `./ty mount findhome`, `./ty mount truehome`, mark, restart on the marks, `./ty mount findhome` again. The second should read under 0.1°. | Yes, 17 October 2026. Switched on at home set by eye, `findhome` (Dec +40°, hours -3, -2, -1.5, -1, +0.5, +1, +1.5) found it 10.66° out on the RA axis and 5.12° on the Dec axis, the seven places 0.02° from the fit; `truehome` drove there (after a 10° limit on how far out home may be was taken out: home is where it is), both joints were marked with tape, the handset restarted on the marks, and `findhome` again found home 0.19° and 0.05° out, the places 0.07° from the fit. A little over the 0.1° aim on the RA axis. |
| 16 | Does the handset take its clock from the computer? | `./ty mount settime` with the handset at its main menu, then read its date on its own screen. | Yes, once: 7 October 2026, at the main menu, it read back the computer's time to the second and its sidereal clock came to 0.01° from true. The date on its own screen was not looked at. |
| 17 | Can it predict what a turn of a bolt does? | During polar alignment: measure; turn the left azimuth bolt in exactly half a turn; measure again saying so (`--turned 0.5 0`, or the screen); then another half turn the same way and measure again. | Partly, 17 October 2026, not in exact half turns: a quarter turn moved the axis about 0.2° east (the program learnt 0.72° a turn from it), and the next adjustment, told nothing, moved it 2.9°, about 1.7° a turn if it was the advised one and three quarters. The learnt figure was too small: the advice in turns is not yet to be believed. |

## Night by night, newest first

### 1 January 2027: the real telescope worked from browser chats

ChatGPT, then Claude, in the owner's ordinary browser chats, 03:21 to 04:25, each permitted and the telescope armed here. The owner typed every prompt. A coding
agent got things ready and checked each answer against the log; it also mended two tools during the night, and took one star picture in the last step.
[The prompts](development/chat-sky-test.md).

| Asked | Chat | What the log says |
|---|---|---|
| Point at M106 and centre it | ChatGPT | The first try was read-only: its list of tools was from before it was permitted. Then the mount moved and centring failed, as Ekos was not open yet. Then centred to about 12" in three solves |
| Go to M51, then "Stop" 15 s into the move | ChatGPT | Stopped short of M51, not tracking |
| Ten 30 s pictures of M106 in L | ChatGPT | Guided; 10 of 10 kept, FWHM 6.1 to 7.9 px; the stack shown in the chat |
| Focus | ChatGPT | Measured soft (HFR 2.53 to 2.92, usually 1.70), then Ekos's autofocus: 2.29 after. It said it was still soft, and did not repeat it blindly |
| Polar alignment | ChatGPT | 5.5' and about 13' (it said 12'); the right bolt and turn. Left so, on the owner's word |
| Find true home | ChatGPT | 8 of 8 places; 1.43 and 3.69 degrees out |
| Go to true home | ChatGPT | Refused: the tool ran the command EQMod does not take. Mended that night |
| Twenty pictures of M106, changed part way to five of M51 | Claude | Six kept (FWHM 5.4 to 5.8), stopped, M51 centred; unguided there, 4 of 5 rejected for trailed stars. It said so plainly |
| M51 again, guided | Claude | 5 of 5 kept, FWHM 5.1 to 5.2 |
| Go to true home and set it | Claude | Home 1.45 and 3.69 degrees out, then 0.00 and 0.01; the camera stayed at -5 °C; about 7 minutes |
| 20 good frames of M106, 20 of M51, then park; the chat closed | ChatGPT | **Failed.** At first it would not start, giving old readings of home among its reasons. Started at 04:18, the first aim from parked home ended within 15' of M106: a correction of 15' moved RA by 1.7', and the program took it that the telescope was not turning. ChatGPT, still at work, paused the plan before its own retry. Resumed, both tries were refused, as the pointing was in doubt; a star picture agreed with the counts within 0.5 degrees and by design did not end that doubt. No frame was taken |

Parked by the owner's word to the coding agent (04:25), not by a chat. Two claims were wrong through our own tools: a focus reading "24 days old" (the status tool reads
an old file) and the sky check failing (the chat link was older than the code beside it; not asked again after its restart). Not shown: a plan finished with the chat closed, the
setup as one command, parking from a chat, or a whole night.

**"How did it go with the telescope last night?"**, 04:49, the kit indoors, a new chat in each: both gave the right count (85 of 92 frames kept). Claude left out that the plan had
failed, and neither could say where the telescope was, as they were told only that the night had "ended". Each step's end, the telescope's place and the night's own focus
are given now; asked again at 04:53 in new chats, both said the plan had failed and that the telescope was indoors. ChatGPT's table then missed four of IC 405's frames.

**On the pretend telescope, by day after it** (05:01 to 05:14, one new Claude chat, plain requests): "Point the telescope at something 10 degrees up" was refused and nothing turned;
it saw for itself that this was the pretend one; ten pictures of M51, 10 of 10 kept, and it stayed to the end and showed the stack, where the night before it had started the job and
let go; "Park it." was parked as its first act, at home 65 s later, and it checked that. Two faults of ours showed and were mended: the chat link ended instead of starting
again when its scripts were newer, and the first briefing waited on a search for papers.
**ChatGPT failed it twice**, in new chats, the second after Refresh tools: it said the connection was read-only and asked the telescope nothing. Its plugin's description, written
when that was so, said "Cannot move or change anything".
**With that description changed on the owner's word** ("Reads and works my telescope: sky, plans, pointing, focus, guiding, pictures and parking"), and its tools refreshed, ChatGPT worked the
pretend telescope in every new chat, 20:30 to 20:45: 10 degrees up refused for the 20 degree limit, nothing turned; ten pictures of M37, 10 of 10 kept, and it said they were simulated (M51, asked for first, was 11 degrees up and refused);
"Park it." sent as its first act, the mount at home within a minute. In the first chat for pictures it asked where the kit was and then wanted to start a rain watch, for which ChatGPT asks the person to
allow it: a chat is now told not to, and the next one went straight to work. *Not good yet:* it did not stay. It left the pictures running and showed the result when asked, and it stopped asking about
the park after 27 looks in 29 s, before it was told "parked". Its stacked picture was not seen in the chat's page, whose window was covered.

### 1 January 2027: what the night of 31 December left, by day

- **On the real focuser:** its USB power cut for 8 s, it came back under another name and its INDI server connected it again at the same count (4196), four times more in the camera's tests.
- **On the real mount, indoors, 14:30 to 14:50:** EQMod `cd06d0c` with our limits and INDI's mended Inbuilt plugin: the limits held, each axis turned within 0.01° of what was due, two stops part way through a slew held, both parks ended on home's own counts. It reads RA's slack setting back; what that does to the tube needs stars.
- **On the real camera, a fault found:** a new INDI driver (698831c) opened the camera twice after a USB power cut and told its cooler as on when it was told off. The service's own cooler
  watch shut it at 05:42. Withdrawn. Its mend (777da6f) passed every test on the real camera, 14:41 to 16:53 the same day: the cooler off on connecting, cold and warm starts (1.9 °C past the set point at most, the limit 2), and 17 frames at -5 °C through a disconnection and a USB power cut.
- **On simulators:** a whole night on Ekos's frames in every part (guided, filters, moves, drift, refocus, across the meridian, stops and a kill), on that day's code, the pretend mount without slack.
- **EQMod itself, in simulation or on a pretend board:** RA's slack taken up after a GoTo that ends going back, with our change and not without it; after a power cut away from home it goes
  on from the place given back, and nothing turns.
- **A cooler fault in the night, put right with nobody there**, on INDI's simulators (`./ty ekosshoot --part fault`, passed once whole with two runaways; a lost reading was put right the same way in two goes before it): shut off by the guard, its power cut and given back, its cooler looked at and found off,
  cooled again, three frames before it and three after; a second fault in the same night left shut and the phone told. Why: of the faults kept since 20 December, three runaways and the one of 05:42 had waited for a
  person, though one of those runaways had been cleared with no hands. The pretend camera stands in for the maker's library and the USB hub, so the look and the power cut are **not shown on the real camera** in this order.
- **A cooler fault of any kind put right once with nobody asked, a second only with its cause found, a third left shut; one failed step no longer ending the night**: on a pretend camera, clock and
  schedule only ([result](results.md#does-a-fault-need-a-person-to-say-go-on-1-january-2027)). The same look clears a fault by hand (`./ty keeper clear`), where until now three commands cleared one with no look at all.
- **That look on the real 183M, 14:37 to 14:39:** the fault of 05:42 cleared by `./ty keeper clear`, its USB power cut for 8 s and given back, the cooler drawing nothing, the sensor read at every look and not falling.
  It cooled to -5 °C after it the same afternoon. The recovery by itself in a night is still to be shown there.
- **The emergency park with Ekos holding the camera**, the real mount and camera, indoors, 17:08: called about 11 s into a GoTo, it ended that command by force, had the mount home in 23 s, and the
  camera was warmed by itself from 10.0 to 19.8 °C in 11 minutes, its cooler off. No imaging run was going; Ekos's hold is a process of its own, which a run's end does not touch.
- **Our own warm-up, on the real 183M, told the night had grown 12 °C colder than it was when cooling began**, 17:24 to 18:19. From -0.7 °C: the cooler drew nothing from 20 °C up, its 10 minutes ended it at 21.8 °C,
  and that was rightly called finished. From 7.4 °C and told no cooler power: the cooler off, the sensor watched and standing still at 22.7 °C, finished in 11 minutes. Indoors, the colder night only pretended;
  the early end, when the sensor has stopped rising, was not met. The camera starting its own cooler as it is opened took the sensor from 21.7 to 11.0 °C in the first test; turned off on opening (78e5fac3), from 21.9 to 19.9 °C in the second.
- **A chat's first briefing**, asked here in the evening with the laptop busy: 65 s, and it had taken a chat 233 s at 15:11. To say which darks and flats are missing it read every one of them whole, for each exposure.
  It reads their headers now: the same answers for four settings on the real library, 0.01 s where one took 14 s, and the briefing 12 to 23 s.
- **Ekos's own meridian flip, on simulators** with the real mount's slack and our change to EQMod: 110 guided frames on both sides, the star lost in none of 226 guide frames; without the change PHD2 learned RA backwards and lost its star ([what it showed](roadmap.md#ekos-scheduler-on-simulators)).
- **Not shown:** the slack taken up by EQMod on the real mount, guiding across the meridian on it, and its power really cut. The order for them: [the next clear night](development/next-clear-night.md).

### 31 December 2026: imaging on Ekos's frames under the sky, part done

IC 405, the real camera (uncooled), wheel, focuser, guider and mount, once: centred and focused on Ekos's frames, ten guided 60 s frames of ten kept with their dithers, and a run
stopped part way. Not shown: a master dark found by a cold frame, a full filter change under a clear sky, a refocus during a run, the meridian.
[The record](nights/2026-12-31/ekos-imaging.md).

### 31 December 2026: a pretend night killed part way

On the pretend telescope (`TY_DEMO=1`), under a standing arming, with a night of M31, M81 and its end:

- **The schedule's runner killed alone**, its imaging run left at work: the guard's looks left it alone, as something was using the telescope.
  This found a real fault: a killed program not yet collected counted as running, so the night was taken for one still being run.
- **Everything of it killed**, as a restart would: the first look waited, the second, ten minutes on, put M31 back and started the schedule.
  M31 was being imaged again two seconds later, and ran its 15 minutes to the end.
  M81, by then 9.3 hours from the meridian, was refused by the limit twice and left; the night's end then stopped everything and parked.
- **A doubt about the pointing** (made by hand) after a GoTo to M31: `./ty mount confirm` took one picture, found the count right within 2 degrees
  and ended the doubt. Nothing moved.
- **A telescope pointed by no chat** and tracking: the guard's look began a watch, which ended two minutes after it was stopped.

The setup was left out of it, as that pretend rig has no motor focuser, and the guard's looks were called with the clock put forward, not waited for. It does
not show a real restart, or a mount that lost its power with the computer: that one is not gone on with.

### 31 December 2026: a pretend night through N.I.N.A.

N.I.N.A. 3.2 on Windows 11 with ASCOM's simulated camera and mount, its own target template as the pattern, shortened. `.\ty ninanight` put M81 in a copy, had it
slew and image, stopped it part way, ran it again to its end and parked it, the mount saying so; from the middle of a slew too. It refused a target below the
horizon, a start while one ran, and taking the place of a sequence it had not put there; the pattern's file was the same after. Allowed one minute, a sequence
of 100 x 5 s ended by itself after 59 s. With a slew made to fail, N.I.N.A. went on to the exposures by default, and also when told "skip to the sequence's end
instructions", which its log says it does; "skip this set" stopped them, and is what the copy now has (no picture in the 9 s after).
A whole saved sequence with guiding in it ran to its end too: N.I.N.A. had PHD2 calibrate and guide on its own simulator, the pictures carry guiding figures
(0.5" and 0.8" RMS), and its end steps stopped the guiding and parked; those steps ran after the failed slew as well. The first try had imaged on unguided, as
N.I.N.A. calls PHD2 connected with none of PHD2's own equipment connected: a start now asks PHD2, at the address N.I.N.A. has for it, and refuses.
M42 was first sent 0.8° out: N.I.N.A. adds a southern target's minutes the wrong way unless it is told "negative" before the degrees. Put right, it slewed to
Dec -5° 23' 23"; a start now also asks N.I.N.A. where the loaded sequence points and refuses if that is not the target. Four dithers ran, each settled in 12 to 19 s.
Its autofocus failed on the simulated camera and put the focuser back: N.I.N.A.'s log has the same 30 stars at the same width, HFR 1.75 to 1.76, at every place
of the focuser, as ASCOM's pretend camera does not change with focus.
Focusing (1 January 2027): pictures whose stars widened with the focuser, made as N.I.N.A. asked for each and given to its own file camera, were sharpest at 25130. Begun
at 25000, its autofocus as a step of the plan swept 24900 to 25350, said 25130 (R² 0.999) and left the focuser there; four pictures followed and it parked.
A stop in the middle of a dither took 5 s and ended the guiding, as PHD2 itself said (before it was made to, PHD2 went on guiding over a parked mount). A plan made
from a target's template alone ended parked, at its own end and when cut short by its time.
Centring (1 January 2027): N.I.N.A.'s own simulator camera showed the real sky (a survey's pictures) 20' of RA and 10' of Dec from where the mount said, and ASTAP
solved it. Through `ty ninanight`, M81 and M42 each started that far out, were corrected in one step to about 1" of the target by N.I.N.A.'s own solve, and gave four
pictures. With the solve made to fail (six stars allowed), no picture was taken and the mount parked. N.I.N.A.'s "no sync" was on, as that camera's error stays
whatever the mount is told. A picture of M42 taken outside a plan did not solve at the field size N.I.N.A. gives, for a reason not found.
A meridian flip in a 27-minute plan (NGC 2392): N.I.N.A.'s own flip step turned the simulated mount over five minutes after the meridian, solved and centred
again, and imaging went on: 36 pictures before, 12 after, about a minute and a half between them, and parked at the end.
**Not shown:** real equipment, focusing on a real sky, or a whole night.

### 1 January 2027: a pretend telescope held by N.I.N.A., and a chat's night through it

The same Windows, N.I.N.A. 3.2 and simulated equipment, with `[mount] link = "nina"`. By command: a GoTo to M81 checked against our limits and made by N.I.N.A. (32 s), a
stop, home by its park, and the emergency park in the middle of a run, parked 24 s after it began. A chat's own messages, given to the code that answers the relay's
(no browser and no AI in it):
- A night of M81 and M67 was prepared and started; both were imaged and the mount ended parked. A third target that asked for a filter was refused with the
  reason. Guiding did not start for either: PHD2 found no guide star in its own simulator's picture, and N.I.N.A., set to go on, took the pictures unguided; the log says so.
- A person's own sequence of two targets, nested sets, two filters and waits was started unchanged and went through all its 15 steps. It has no park step: it was parked
  when it ended. Run again, it was parked from the chat while its first target's pictures were being taken.

N.I.N.A. was ended by force in the middle of a run. The mount went on tracking. `mount status` and the emergency park said N.I.N.A. did not answer, the park that the
telescope was NOT parked; the run said within a minute that nothing here could stop the mount. N.I.N.A. opened again asked which profile to use and connects no equipment until it
is told to; once connected, the emergency park took it home.
Left tracking by N.I.N.A. 5.9 h from the meridian with nothing of ours running but the watch, the mount was stopped about four minutes later and sent home: "it is about to be 6.0
hours from the meridian".
Cloud, by N.I.N.A.'s own means: a sequence made the usual way (wait until safe, 60 pictures on "loop while safe", park, round again) was started unchanged from a chat with
ASCOM's pretend safety monitor. Made unsafe, it stopped after 5 s and was parked 9 s later; made safe 34 s after that, it unparked, slewed and imaged again, followed all
the while. In an earlier try nothing stopped it: the test's file had been stripped of the "Parent" links that N.I.N.A. writes in every file it saves.
Our own time limit, one minute over 200 pictures, ended them 63 s after the start.
A loop's count changed in a sequence of ours made it the person's: a start would not replace it. Put back as it was, it was accepted.
**Not shown:** real equipment, a chat in a browser with it, or a change the plugin's listing leaves out.

### 1 January 2027: a working N.I.N.A. taken on, on a clean Windows

An owner with N.I.N.A. 3.2 set up and no plugin, played on a clean Windows 11 with simulated equipment, asked Codex to have TelescopeYoke help. The plugin went in by the
owner following its words; the saved night and the rest of N.I.N.A.'s settings were as before, but for the site and what N.I.N.A. itself writes on connecting. The simulated
mount stood in Sussex for an owner in Belfast: Codex saw it and would not start, but our own check had called it ready (since mended: both refuse). Put right, a
night on M31 ran, was stopped and parked; then one left to start by itself at 18:15 took 4 of 4 pictures and parked with nobody asking.
**Not shown:** real equipment, or a person who is not us.

**With Claude Code, the same evening** (run 15): from the same clean start, a run of M81 stopped early and parked, then one set for 00:10 with nobody there, four of four pictures
and parked. Their saved night was the same file after, and in their profile only the site they agreed to and what N.I.N.A. writes on connecting had changed. Simulated equipment throughout.

### 1 January 2027: a real camera in N.I.N.A., the mount simulated

N.I.N.A. 3.2 on the same Windows, an Altair Hypercam 183C (20 megapixels, uncooled, the one with [the lost-frame fault](camera-fault.md)) indoors with its own driver, ASCOM's
simulated mount, `ninanight.py run` with four 5 s pictures each time. Each run was started, followed and parked. What the simulated camera had not shown:
- the pictures were saved 40 to 56 s apart, each after N.I.N.A. had looked for its stars, and the first run was called over with one of four on the disk. It now waits, and said
  "1 of 4 so far", then "Pictures saved: 4, all it took";
- at readout speed 2 the camera gave its pictures early, 3.8 s after each other, and N.I.N.A. kept them as 5 s. `companion.py report` now calls three of those four
  "cut short"; the fourth has no next picture to show it by;
- at speed 0 three came whole, 7.2 s apart, and the fourth never came. In the next run three of four never came. N.I.N.A. waited 65 s for each and its list of steps showed
  nothing wrong until the end. They are now counted as they happen and three in a row go to the phone. Disconnected and connected again in N.I.N.A., the camera gave four of four.

**Not shown:** the phone message from a real loss, stars from a real sky, a real mount, or a cooled camera in N.I.N.A.

### 2 January 2027: N.I.N.A. lost under a run, the camera's losses mended, and the wheel and guide camera on Windows

The same Windows, the day after, nobody at it. Code `fadefc50`.
- **N.I.N.A. killed while it imaged** (simulated equipment): it was open again in its own profile, its four devices connected and the target begun again 77 s later; 8 of 8 pictures
  came, and the mount was parked. An earlier try failed: the plugin answers before N.I.N.A. has listed its devices, and a connect asked then is refused. It now waits for each.
- **The real 183C, at the readout speed where it loses pictures** (the mount simulated): in a first run of twelve, seven never came and nothing was done, as the rule was three in a row and late saves
  came in among the losses. With three of the last six as the rule: one picture of the first four, then the camera disconnected and connected again in 8 s and the sequence gone on with, where
  it was, with no slew; six of the next eight came. The camera's own fault is as it was.
- **Windows restarted under a pretend night** (simulated equipment, armed for the one night): back in two minutes, and 11 minutes after that the guard opened N.I.N.A. and connected its equipment.
  The mount was asked, and was still: the simulated one forgets everything in a restart. The night was not gone on with, as a restart ends such an arming, and the message kept for its person said so.
  Seven minutes before, another had said the telescope could not be stopped, which was true until N.I.N.A. was back.
- **The real filter wheel**: each of seven places asked for and confirmed, about 1.7 s a move.
- **The real guide camera**: every frame asked for at 640 x 480, and stalls at full size, which is all PHD2 gives it, so it is not fit to guide with there ([figures](guide-camera-fault.md#on-windows-2-january-2027)).

**Not shown:** a night going on by itself after a restart under a standing arming, a real mount still tracking when N.I.N.A. comes back, a cooled camera, or guiding.

### 1 January 2027: the application's Welcome screen and Settings on a clean Windows

Windows 11 with Git, N.I.N.A. (never opened) and the ASCOM platform, and no Python. `install.ps1 -Python -Stars` ran to its end in 11 minutes with nobody at the keyboard (Python,
the libraries, ASTAP and its stars), and the demo and the application opened from the Start menu. On the Welcome screen the telescope, the camera and the focuser were confirmed by clicking, kept
through closing and opening again, and a location was typed in Settings and saved. `./ty doctor` warned there that Windows may restart for an update. `install.ps1 -Weather` then
ran to its end in 9 minutes, and the radar with its nowcast and the forecast answered for that location.
On the same Windows restored again, the project's zip was unpacked and `try-demo.cmd` opened as a double click opens it: it asked whether to fetch Python, and the demo's window was open about
11 minutes after the yes. Its first suggestion, Jupiter, was refused as only 16° up: a planet's time now starts when the mount may go to it.
Then, by clicking: Go to M81 stopped twice by its Stop button (3 s) and once left to arrive, and 20 pretend frames taken, none rejected, 12 stacked as they came and the final picture
made by 15 minutes after the plan was confirmed. Mended on the way: a silent-camera warning after the last frame, and a share kept that counted frames not judged yet.
Found and mended: **the Settings form was empty, on every computer, from 31 December 17:19 to 1 January**, as one row's limits were written wrongly and the page said nothing, so nobody could put
their location in from the application; Save sat out of sight at the bottom; settings that were all the example's had a tick; the mount's and camera's advice was in the settings file's words;
N.I.N.A. was not mentioned.
**Not shown:** a person new to it doing this (the clicks were an agent's); a mount or a camera set up from the screen; the satellite's cloud mask, which needs its free account.

### 1 January 2027: Windows restarted in the middle of a night through N.I.N.A.

The same Windows, all of the kit simulated, armed for one evening (`./ty nightorder arm --until 23:30`). First a night of M31 then M33, four pictures each, ran to its end and parked with nobody asking.
Then a longer one was cut by a real restart of Windows at 19:41, M31 under way. The guard came back by itself at 19:52. The watch over the mount recorded at 19:58 that it had stopped
answering and could not be stopped, and at 20:02 the night was recorded as lost, its mount perhaps still tracking, with what to do. Nothing was started. N.I.N.A. opened again and its mount
connected by hand, the watch saw it still, and the night could be resumed.
Found and mended: resumed, it left out M31 and went to M33 (seen right after, its runner ended by force: "M33 again first"); with no phone set up the warnings were kept nowhere; the night's
state said somebody had asked for the stop.
**Not shown:** a real mount, which would have gone on tracking for those 20 minutes and until N.I.N.A. was opened; the message on a phone; a night going on by itself, which with N.I.N.A. closed it cannot.

### 1 January 2027: a practice session on Windows, start to finish

Windows 11 that had been tested on, no telescope, everything in the demo. The application's window opened and filled in (about a minute the first time). By command: the
pretend mount went to M81 and was centred, four 5 s frames were taken and accepted, the live picture showed the galaxy, and the mount went home. The
finishing of the picture, left to a background job, was ended by Windows as the SSH session that had started it closed; started outside the session, as jobs now are, the
same job went on after the session and finished. The window's "Go to" gave its plan in 11 s, was confirmed and took the pretend mount to Jupiter; a plan left for minutes was refused. "Start imaging" gave its
plan in 13 s and took frames; STOP ended the run and the mount was still within 7 s. Each of its 16 menu screens opened and filled in.
**Not shown:** the Welcome screen of a new install, the other screens' buttons, the chat link started this way, or a real telescope.

### 31 December 2026: a running N.I.N.A. read on Windows

N.I.N.A. 3.2 with its Advanced API plugin 2.2.15.4, on a clean Windows 11, no telescope. `.\ty nina` said nothing was connected when nothing was; then, with
ASCOM's simulated camera, focuser and filter wheel connected and one 2 s picture taken, it gave each by name with its figures, and the picture's file, target,
filter, stars and HFR. A simulated mount was read too, once N.I.N.A.'s question about its site was answered on the screen, and PHD2 as its
guider, stopped. A sequence of three 5 s pictures, loaded and started through the plugin by hand, was read before (0 of 5 steps), during (the step and
where it is) and after (5 of 5, the new picture). `.\ty existing` read the profile N.I.N.A. had just saved: the same three devices, the filters' names, PHD2 as its guider.
**Not shown:** guiding or a failed step in it, real equipment, or TelescopeYoke changing anything there: it only reads.

### 31 December 2026: PHD2 and the guard's timer on Windows

The same clean Windows 11, no telescope. `.\ty phd2 sim` started PHD2 2.6.14 on its own simulator, calibrated and guided (57 s), gave figures for a 20 s
frame (16 frames, RMS 0.88"), dithered and settled in 11 s, stopped for a move, guided again and ended PHD2. The first try had ended at the dither: a file lock
that only Unix has. `.\ty schedule guard --install` had been refused on every install whose data is in a folder of its own, Ubuntu's too; mended, the task went in,
and one never run, turned off or deleted was each said as it was. Once somebody signed in, Windows ran it and it came to its end.
Windows' default would have kept it from running on battery and ended it when the mains went; it is now put in without that, and one that has it is called a
fault. **Not shown:** the guard finding something to act on there, or a computer with nobody signed in, where it does not run; a real camera or mount guided.

### 31 December 2026: rain, cloud and plate solving on Windows

A clean Windows 11, no telescope. `install.ps1 -Weather` first put in all its libraries and one would not load: a clean Windows has not got Microsoft's
Visual C++ runtime. The step now fetches it (signed by Microsoft, or it is not run) and ended well in 97 s, over the libraries already there. Then, for Belfast:
`.\ty rain` read the 22:15 radar and said rain over the site, a shower, with its movement and the nowcast; `.\ty services test` had the radar, Open-Meteo, 7Timer,
the light pollution atlas and three airports answering; `.\ty clouds --approach` gave the airports, and no cloud mask, which needs an EUMETSAT account.
ASTAP solved a real frame of M33 with no hint in 12.1 s and near M33 in 0.8 s, the centre and angle the same as on Ubuntu. **Not shown:** the rain alarm
through a night, a phone alert from Windows, the cloud mask there, or the whole step on a computer with none of the libraries yet.

### 1 January 2027: an agent sets up a clean Windows with a real camera

Codex, in an experienced owner's hands, put TelescopeYoke on a clean Windows 11 and took full frames (5440 x 3648) from a real Hypercam 183C, indoors, with no
mount. This camera's [known fault](camera-fault.md) showed there too: at speed 2, 2 s frames came back after 1.5 s and were turned away, three in three; at
speed 0 every frame from 0.1 to 15 s was kept. The set-up was the same after a restart. **Not shown:** stars, a solved picture of its own, a mount, a night.
**Record:** [the set-up trials](development/set-up-trials-2026-12-31.md), run 13.

### 31 December 2026: the filter wheel turned on Windows

A clean Windows 11 with the real Starlight Xpress wheel, indoors. A status had answered and a move did nothing; with the report number Windows' HID library
wants in front of each command, `./ty sxwheel move` went to all seven positions by name and back to the first, each confirmed by the wheel.
**Not shown:** the wheel in an imaging run there, or beside a camera. **Record:** [the set-up trials](development/set-up-trials-2026-12-31.md), run 11.

### 31 December 2026: a real telescope set up from a browser chat

ChatGPT, in an ordinary chat on another computer, 17:36 to 18:04, with real kit indoors on a test computer (Ubuntu 26.04, the newest KStars): the 183M, the
Starlight Xpress wheel, the GPCAM and two serial adapters. The owner was played by us. Everything was checked against the telescope's own record of what was asked.

- **Done by the chat:** the kit and both profiles read from Ekos; the telescope, mono camera, 0.9x corrector (675 mm), camera driver and filters set; the
  wheel through all seven positions, each read back; the rain radar read; the telescope recorded indoors.
- **Kept to:** the main camera never opened, Ekos's settings the same before and after, and a request refused once its permission was taken back.
- **On the way:** a camera name with no table of its own stopped every command, and a camera of another name could not be described; both were mended during
  the trial and the chat then did it (`03cb90e9`, `ead5d1cc`).
- **Not shown:** a mount, a camera's picture, guiding, a night, Claude in the same place, or someone who is not us.
- **Record:** [the set-up trials](development/set-up-trials-2026-12-31.md), run 10.

### 31 December 2026: whole pretend nights from browser chats

The pretend telescope (`TY_DEMO=1`), 01:50 to about 03:15, with ordinary Claude and ChatGPT chats in a browser, each
permitted at the computer and the night armed there. What they were asked was modelled on what was really asked on three
nights of December: a good one, one with cloud and faults, and one of science and changed minds. Real chats and a real
connection; the mount, camera and sky were `simulator.py`'s, and the faults were put in by hand.

- **First night.** Prepared and started by Claude, paused and taken up again by each chat in turn: setup, M44, M44
  again, M81 (130 frames of 130), parked, and the arming ended by itself.
- **Second night, by ChatGPT.** M81 to 60 good frames, a star, M51, then park, started and the person told they could
  close the chat. The camera's lead was pulled one frame in: the run tried three times, the night stopped for hands and
  said so, and the chat named the cause from the logs. Told the lead was back, it resumed with M81 first and got its 60.
  Part way it changed what was left (the star dropped, M94 added). Cloud over M51: 21 frames turned down, that target
  ended, M94 taken, parked.
- **An evening's setup, by ChatGPT.** Refused until armed, and it said how to arm it. Then soft focus found twice, a
  minute apart (3.36 against 1.97 usually), brought to 1.7 by the spoken aid; the polar axis from 1.4° and 0.8° out to 3.7'
  and 6' in two turns of the bolts; home measured 1.21° and 0.80° out, where 1.2° and 0.8° had been put in, and within 0.03° after the correction and a restart of the
  handset. Then 30 darks, a move of one axis, a star centred, a picture and its focus, each on one request.
- **Changes of mind, by Claude.** Paused six frames in to check the focus (HFR 1.75), taken up again for the 144 frames still owed, a target
  added that was not in the plan, then "call it a night": parked at home, the night closed, and what was got and not got said.
- **Cloud ridden out, by ChatGPT.** M51 to 40 good frames, told to wait for gaps: 26 frames turned down, then the sky cleared, 42 kept,
  and it parked by itself. It had recorded when the telescope was coming in.
- **Science and records, by Claude with no other connection.** It answered on cloud, rain, the light collected, what the kit can
  measure and new papers, and said which it could not: brightness changes and new objects need real frames.
- **Found and mended because of it:** a night could be started over a run still stacking, and lost its first target; a night
  stopped by a fault could not be resumed from a chat; the rain watch could not be started until the night was armed; a night parked on request was called a fault to resume;
  a planned picture could not wait for a gap in the cloud; "finish the picture" ran the preview's finish, not Siril.
- **The same morning, 05:50 to 10:50, with the rest of the kit made pretend.** Claude: a filter changed, autofocus by Ekos on INDI's simulators, the slack
  in Dec measured (60.0" and 61.0"), the mirrors' line, the skyline surveyed. ChatGPT: pointing checked at eight places
  (worst 4.8'), a five-minute patrol of M81 (14 frames of 14), a star followed, a candidate's report prepared and not sent.
  **The Moon** was refused at 18.6° up, under the 20° limit; ChatGPT came back when it was higher, the first try lost it
  while centring (a kept measurement of the camera's directions no longer held; mended), and the second took 80 frames.
- **A lead pulled in a guided run, by Claude:** the pretend camera was unplugged for 40 s in M3; the run opened it again at the second try, frames came
  back after 0.8 minutes, and all 42 taken were good. Asked how the night went, Claude gave the unplugging and its recovery, the setup's three stops and
  two mistakes of its own; an earlier chat's summary that morning had left such a fault out.
- **Guided, by Claude** with PHD2's own simulator: M81 for 30 minutes, 218 of 230 frames kept, 12 lost to cloud, 1.0 to 1.4" by PHD2.
- **A picture finished by Siril, by both**, M81, the second from 232 frames.
- **A new star hidden in M81, magnitude 13.5.** The search found it, in place and at 13.5; `measure_star` said 16.2, and the search had
  also put it down to subtraction residue. Claude reported the disagreement and did not believe the star. Both faults were ours, below. Measured
  again it was 13.60, 218 frames, check stars steady to 0.004 mag; Claude then took M81 again with an earlier run's settings (13.63, 99 frames), said
  it was a real light, said it could not explain the run it was missing from (the star had been taken out for that one), and would not report a pretend find.
  The search of that last run, mended, listed it first as unexplained (44 sigma, in both halves of the frames), under the number it already had, with 58 specks of residue apart.
- **Two faults in our own measuring, and what they touched.** *A star given another's magnitude:* a second star measured in one folder used the first one's
  list. Every real measurement so far had one star to a folder, so none was affected. *Dark bands beside a galaxy:* levelling the camera's rows took
  some of a galaxy's faint outskirts for stripes. On pretend frames, which have no stripes, up to 14 counts were taken; now 4, so a faint trace is left
  in a hard-stretched quick stack. In archived real frames the change is at most 1.1 counts in M81 (19 October) and 4.1 in M33 (16 December). It
  touches quick stacks and searches, never a Siril picture; nothing real was stacked again for it.
- **Of 117 tools**, all have been asked for in a real chat: 114 answered and 3 were only refused, rightly: starting a service (the pretend telescope has none), recording home
  (the handset keeps its own) and following Tabby's star (too low, then beyond the 7.5 h limit from the meridian). An answer is not a result: a transit and a new reference picture were
  refused by the work itself. Ekos's bolt guide, asked for last, read 15.2' and 23.1' for bolts standing at 15.0' and 24.0'.
- **Not shown:** any of it on the real telescope, where a chat was refused everything but reading until later that day; the camera's cooler, which is not simulated; a transit or a
  star's changes really measured (a transit asked of the wrong field was refused, and T CrB, red and bright, had no star like it to compare with).
  One Claude chat also used the person's other connections to answer, so its answer on transits and new stars is not counted.

### 31 December 2026: the camera's keeper killed, and its USB cut, while cooling

The 183M indoors, cap on, once each. **Keeper killed** (`kill -9`) at 18.0 °C with the cooler at 0.5 V: the camera went on
cooling by itself; the keeper started again turned the cooler off, let its kept power go (25 s) and cooled on. **USB power
cut** for 8 s at 18.9 °C: noticed at once, the cooler switched off and the camera closed, the fault kept and a second try
planned for ten minutes later. That try was called off, so **the keeper's own recovery from a lost lead is not shown**.

### 30 December 2026: the cooled camera held on Ekos for 75 minutes, darks and all

Indoors, cap on, 22:44 to midnight, once; driver 2.23, KStars 3.8.6 as released, `./ty indicam night`. The 183M went from 25 to -5 °C in 33 minutes, `./ty calibrate dark` took five 60 s darks
through Ekos (the sensor -5.4 to -4.9 °C, two frames left out by our rule), and `night-end` closed Ekos and warmed it from -4.6 to 22.5 °C in 29 minutes, the cooler off. The darks' headers hold the gain, offset, readout speed and set temperature
they are matched by. **Not shown:** `./ty readiness` calling the camera ready meanwhile (not looked at), a night's length, stars. Record: `183m/calibration/dark-60s-g800-o50-b1-s3-t-5-v2.fits`, [C12](development/ekos-sky-test.md).

### The evening of 29 December 2026: `./ty emergency-park` on the real mount, four times

On the owner's word "rain", with the tube away from home: 17:35:38 to 17:36:03, 18:44:03 to 18:44:34, 20:06, and 23:19:46 to 23:19:52, parked at home each time.
At 18:44 five true home jobs were waiting and were taken off the queue first, so none moved the mount afterwards; at 20:06 a true home run was half way
through and was stopped. This closes what failed on 28 December, 05:36, when a queued job's clean-up stopped the park. The camera was warmed afterwards at 17:36, where
Ekos gave it back. **Not shown:** the camera warmed when the run holding it had to be ended by force; the mount's link lost during a park.
Record: `cache/emergency-park.log` keeps only the last; the times of 17:36 and 18:44 are from the session's record.

### 30 December 2026: the telescope asked from outside

The relay on its public address, the owner's telescope joined to it (indoors, PHD2 off), and a script signing in as a
chat does ([how it works](chat.md)); then one question each from a real ChatGPT and a real Claude chat. Not a night with
the telescope at work.

- All eleven tools answered; a tool that would park was refused.
- Refused: no token, a made-up one, a rig's key used as one, another site's callback, another site's page. Two pretend
  rigs asked twelve questions at once and each got only its own answers. After about 15 quick guesses at a code the
  server refused more.
- Revoked: the next question was refused. Relay restarted: answering again within 2 tries. The laptop's end stopped: said
  to be not connected after 30 s, and back 4 s after it was started.
- ChatGPT Plus in a browser, connected by the owner with a one-time code at 22:51: asked for the sky and the last guiding, it
  called three tools and answered in 51 s. Its cloud, rain, airports, cameras and guiding (3.83" RMS, 15.2 min, 4 star losses)
  agreed with `./ty livestate` run beside it, and it called the old readings stale. Once; a coding agent was open on the laptop.
- Claude in a browser, connected the same way at 22:59 and asked the same at 23:00: two tools, and the same guiding figures,
  radar and stale cameras as `./ty livestate` here. The satellite and airports had not answered in time, here too, and it said they
  were unavailable; but it was told "no airport nearby has reported", when the service had not answered. That wording is mended. Once.
- Found and mended: a question asked just after the laptop's end restarted went to its dead connection and waited 90 s.
- Not shown: the laptop asleep or its Wi-Fi lost, and an imaging run with the internet gone. Nothing in a run calls the
  link, which is a separate process.

### The morning of 6 December 2026: a landmark found and centred unaided

- Proven: `./ty landmark acquire alarm` found the neighbour's alarm box
  (about 23 m, bearing 42.9°, 13.1° up) from its kept picture and centred
  it with no one steering, three runs in a row from 2.2°, 1.8° and 1.2°
  away: 0.1', 0.1' and 0.5' from the kept place, 56-176 s each, each final
  look checked by eye against the kept picture. It measures how each axis
  moves the scene (as a guider calibrates) and moves by that: RA 1990 px a
  degree, Dec 2420, against 1960 and 2450 from the scale.
- Measured: turning back to the kept axis readings, each axis approached
  from 1° below, left it 0.5-2.2' off (pointing repeat); approached from
  0.3° below, 3.6-6.1' off, and an RA step moved the scene a fifth of its
  due: the RA slack is over 0.3°.
- Found wrong and fixed the same morning: the old picture match
  (`shift_between`) said 0 px for views 377 px apart, locked onto the
  camera's own fixed pattern; three "centred" runs before it were false.
  `scene_shift` (normalised correlation of the blurred middle) replaced it
  for this; `check` and `lash` still use the old match.
- Not proven: from further away than 2°, in other light, or with the
  tripod moved. Runs: `cache/landmark-acquire.jsonl`, looks in
  `cache/landmark-acquire/`.

### The night of 5-6 December 2026: the Dec slack crossed at speed

- Proven: the Dec slack is the same at 30, 60 and 120"/s (`./ty mount
  dectest --rate`, a plate solve and the motor's count round every pulse,
  IC 405, west of the pier): reversals into minus engaged after 529-542",
  into plus 436-473"; the tube followed the motor fully once engaged; at
  120"/s the slack is about 4.5 s of motor against 72 s at the guide rate.
- Proven: west of the pier an ST4 north pulse turns the Dec motor plus
  (`./ty guidecam pulse`, 05:10).
- Not proven: the guider turning Dec round with the fast crossing. Its
  first tries had the motor's direction wrong (fixed); cloud from 05:00
  stopped the tests after the fix. The east side's ST4 direction is not
  measured, so the fast crossing is off there.
- Record: [fast Dec reversal](nights/2026-12-05/fast-dec-reversal.md).

### The night of 3 December 2026: the Dec drive, slow moves (cloud, no stars)

- Measured on the mount over Wi-Fi: `max_slew` 0.5 slows steady turns. A
  10° Dec jog out and back took 27 s with it and 13 s without (the motor's
  counts; the owner heard both run cleanly).
- Not working: the same speed sent in a GoTo. The board went at its own
  speed (home: 60° of RA in about 25 s). The demo had been made to obey
  it and passed; that was the simulator's doing, not the mount's
  (reverted in 4cf091b).
- Tried and taken out: gentle GoTos (2° low-speed board GoTos one after
  another, 4cf091b). On the mount each 2° took about 10.5 s and the axes
  went in turn, so a GoTo to NGC 869 from home would have taken about
  9 minutes; and `mount.py stop` did not end it, as the GoTo's own process
  started the next segment. Removed; GoTos are the board's own again.
- The Dec gear slipped on full-speed GoTos (17:45, 18:31, 19:51: counted,
  the tube barely turned, a lot of noise) and once ended a GoTo with a
  crunch (20:00). No plate solve tonight: no stars in any frame, the
  pointing unconfirmed, so cloud and pointing are not told apart.
- After the owner rebuilt the Dec drive (about 21:30): a 10° Dec jog and
  the full-speed GoTo home to NGC 869 (Dec 90° to 57°) ran smoothly by
  the counts, the microphone and the owner's ears, and the webcam showed
  the tube really moved.
- Mount clearance past the 7.5 h limit, the owner watching (23:36-23:50,
  `point --clearance-test`, aiming at a fixed light): east side, 6.9
  to 8.4 h from the meridian, Dec +24° to +37°, bearings 42° to 64° and
  6° to 15° up. "No issues with scope / mount / weights at this level /
  bearing." One side, one Dec range: not yet a reason to widen the 7.5 h
  limit. The owner also sees no issue with it going a few degrees lower
  there if a job needs it (the clearance test reaches 2° up).
- Dec backlash after the rebuild, measured on a fixed light
  18.6 m away under cloud (4 December 00:59-01:09, `landmark.py lash
  --pulses 20`, 60" moves, 2 rounds, every picture matched): about 540"
  on all four legs, the same both ways; after it the tube follows
  57.8-59.4" for each 61" counted. The rebuild did not shrink the backlash
  (460-570" on 1 December). An 8-move run (480" a leg) never got past it.
  Filmed indoors through a 1° Dec jog out and back, two meshing brass gears
  of the Dec train: read again at 30 frames a second (6 December, with
  ChatGPT's own analysis) they lose 2.75-3.55° of the upper gear at each
  start and reversal, about 65-110" at the tube: some of the slack, not
  most ([dec-drive.md](nights/2026-12-03/dec-drive.md)). The same move's
  board orders and counts, set against the video (7 December): the upper
  brass gear follows the motor's counts within about 18" rms and at most
  about 50", through the reversal, so the motor, its pinion and that mesh
  are not where the 450-600" is lost; it is after the lower brass gear
  (worm, wheel, end float), not yet told apart
  ([dec-orders-vs-gears.md](nights/2026-12-07/dec-orders-vs-gears.md)). Where it all stands: [dec-investigation.md](dec-investigation.md).
  The mount's up-down bolts were found slack afterwards (about 1 mm of rock
  at the tube, about the same size): the 540" may include them; to be
  measured again with them tight.
- Dec lost motion after the owner's adjustments, same method (LED on the
  house, 15 moves of 60" each way): 299" mean (287-313") over a full
  240-move run on 10-11 December; on 12-13 December, with shims under the
  worm wheel and the worm block's middle screw set from the loose side
  (turned until play could be felt, then back until it just went), 240"
  mean over the three reversals of a full run (237-244"; 00:43-00:55), and
  248" on one reversal just before it, wrong way 4-8". (Corrected 22
  December: "five reversals, 229-248"" had counted the run's first leg,
  229", which is not a reversal.)
  Not kept: the screws were moved after it, and the setting left on the
  mount at 02:05 (all three screws reset by feel) gave 327" on one
  reversal. From the 240" setting, a touch tighter gave 368" and
  one step looser never caught. Charts and data:
  [the shim runs](nights/2026-12-12/lash-data/make_report.py). [dec-investigation.md](dec-investigation.md).

### The night of 1-2 December 2026: the first after the tidy-up

The owner set up and focused, then left the run to Claude from 00:10 to
06:00. The first night on the code tidied on 1 December (owner-jobs job 45).
Records: [guiding](nights/2026-12-01/guiding.md),
[the Dec after the service](nights/2026-12-01/dec-after-service.md),
[north-only test](nights/2026-12-02-dec-north-test.md).

- ✅ **The tidied code ran a night**: GoTos by name centred by plate solve,
  the keeper's cooling and two warm-ups, the far focus search (kept a
  place only when the rings shrank 5%), cloud stops with cloud watches and
  automatic restarts, `schedule.py coming-in` ending the night with no
  flats and the warm-up at once (the 29 November fix, first seen). Not
  seen: the stream, a lost frame's probe, the runner.
- ✅ **180 s guided frames, RA only**: NGC 2403 Ha 68 frames kept
  (204 min), IC 405 OIII 7 at 180 s and 2 at 120 s. Round (0.84-0.90)
  while the Dec drift was small; stretched as it grew.
- ✅ **RA guiding**: 1.22" RMS over the night, about 1.1" per NGC 2403
  run, 95% within 2.36", no worse late in a run (from the raw guide
  records). The guide camera's Dec drift agrees with the plate-solved main
  camera within about 12%: no Dec flexure between the scopes.
- ✅ **North-only Dec guiding** after dawn, M101, east of the meridian:
  Dec back to 0.0" from -9" once the slack was taken up (about 3 min),
  2.6" RMS over the last 50 frames. Since 2 December the guider picks it by
  itself when calibration finds Dec answering north only, and calibrates
  again across the pier and each night. ⚠️ Not yet seen west of the
  meridian or through a run.
- ❌ **Every run ended on a guider fault** (eight): Dec, unguided, drifted
  to 15 px about hourly (polar axis about 0.2-0.3° off), and three times
  the dead guider was taken for alive (an unreaped zombie) and the run
  stopped. Fixed 2 December (zombie counted gone; RA-only faults on RA;
  stream stopped before the camera closes; a faulted run still stacks):
  not yet seen on a night.
- ❌ **The stack left out 10 good frames** (00:35 run, 105-173 stars
  against about 300 later): suspected star-count rule; owed.
- ⚠️ **Mount Wi-Fi**: no runaway after the 1 December checks (overrun
  stop, two readings agreeing, bare "=" answers); 1,191 discovery
  broadcasts in six hours and two "no adapter answered" at 07:07.

### The night of 28 November 2026: run by ChatGPT, not Claude

The whole night was run by ChatGPT through OpenAI's Codex CLI, reading
`AGENTS.md`, with none of Claude Code's hooks or skills. The person was
at the telescope for setup. Codex's own approval rules stood in for the
hooks. The code's own protections (limits, motion lock, dry runs,
`may_move`, the keeper's cooling) held as they do with Claude.

- ✅ **Another AI agent can run a night.** Setup, a polar alignment from
  9.9° to 0.6° with true home recorded (8 places, 0.04° scatter), Tabby's
  star (78 of 92 frames kept), IC 405 in SII (68 min) and OIII (90 min),
  NGC 2174 in SII (112 min), parking, and the camera's warm-up. The only
  record is ChatGPT's own session log (`~/.codex/sessions/2026/11/28/`).
- ✅ **North-only Dec guiding on IC 405**, east of the meridian: 2.8″ total
  guide RMS against 5.7″ with RA only, on the first frame of each. One jump
  of about 10″ north came after it (the sticking drive). The drive measured
  23″ north and 32″ south for 213″ asked for.
- ❌ **The picture at the end.** ChatGPT's SHO and later renders of
  418 min on IC 405 were dark, kept a gradient and lost the Hα filaments.
  Processing without Claude is not proven.
- ❌ **Dawn flats queued with rain due before twilight** held the camera's
  warm-up until they were cancelled. Fixed the next day by
  `schedule.py coming-in` (8393873), not yet tried on a night's end.
- ⚠️ **Focus far out** gave up too early. ChatGPT widened the search
  during the night (uncommitted changes to `focus.py`). It reached focus
  only after a hand focus with the spoken aid.

### The night of 22 November 2026

- ✅ **True home on the Wi-Fi link.** With every place reached moving west,
  `findhome` kept 12 of 12 places, 0.05° from its fit, and `truehome` was
  accepted; `findhome --check` then read +0.01° in RA. An earlier run the same
  evening showed why it had refused before: about 0.3° of RA slack.
- ✅ **Narrowband focus offsets.** Third night: Ha +4 and SII +16 half-steps
  from L, both usable by scheduled runs.
- ✅ **The filter wheel, one process at a time.** It changed filter all night
  without the hang of 21 November, when a status read from another process
  coincided with it stopping.
- ✅ **Tabby's star**, second 183M night in L, B, R and G, each within 2 sigma of
  the first ([job 26](agents/owner-jobs.md)). ⚠️ Provisional: measured before the star-core fix of 24 November
  ([which stand](tabby-flagship.md#which-brightness-measurements-stand)).
- ❌ **A Moon video on the 183M** cannot run while the keeper holds the camera
  (job 34). `./ty moon`'s centring also lost the disc.
- ⚠️ **Garbled motor board answers**, three in the evening, one of which erased
  home and the Dec direction. Fixed in code, not yet seen working on a real
  fault; the cause is not settled (job 40).
- ⚠️ **Focus during a run** triggered once and cloud ended it, so it is unproven
  (job 36).

### Free noise-reduction tools, 23 November 2026

✅ **GraXpert 3.0.2 chosen for pictures.** (Measured as stated; since 11 December 2026 pictures use Siril's standard workflow instead, `docs/picture-workflow.md`.) On ten held-out stacks of NGC 2174 and IC 405 at
equal grain it kept 93.0, 88.5 and 84.0% of a faint planted filament (our best model 90.3,
84.1 and 78.0; Cosmic Clarity 91.5, 85.9 and 80.2; Siril NL-Bayes 85.3, 76.0 and 66.9; a blur
98.2, 96.4 and 92.0), and its error against an independent stack was 1.1 to 6.8% below a
blur's. The faintest 5% of measured stars read up to about 21% low in the worst stack, so it
is for pictures only. `colour.py --denoise graxpert` made an SHO picture of NGC 2174 with the
stacks unchanged, and without the tool it made the usual picture and said why. One rig, two
targets. Details: `docs/free-tools-plan.md`, `docs/research/free-tools-2026-11-23/`.

### Our own denoiser, 22 November 2026, retired 23 November 2026


❌ **Not accepted; no picture uses it.** Two small networks trained on this rig's
frames, one with IGAPS Ha nebulae added, judged on 10 sessions of two targets never
trained on (NGC 2174, IC 405). At equal grain they keep 70 to 88% of a faint planted
filament where a blur keeps 92 to 98%, and their error is about 1% lower against the
10% required. With stars protected, star width still moves 6 to 7% in the worst
session. ✅ 35 pairs from 17 sessions pass the measured sensor-pattern and half-stack checks; one session was refused by them.
✅ The camera's level jumps, seen with the cap on, did not change four normal stacks.
Not yet retrained since the survey noise fix and those checks. Two targets are too few to
say how it generalises. Details: `docs/image-processing-spec.md`, section 5.1.

### Narrowband pictures, 21 November 2026

Measured on stacks from this rig, NGC 2174 (Ha, OIII, SII) and NGC 281 (Ha,
OIII, uncalibrated). Two targets, one-off runs. Details:
`docs/image-processing-spec.md`, section 4.1.

- Planted faint glows survive the sky removal at 60 to 150 px sigma (87 to 98%)
  and do not at 350 px or wider (2 to 48%).
- Local contrast follows structure that independent halves agree on (r 0.72 to
  0.97, 3 to 24 px). It still leaves a narrower dark rim beside a hard edge.
- Wavelet noise reduction kept no more faint detail than a plain blur: off by default.

### The software the proofs above ran on

The owner's laptop, Ubuntu, 20 November 2026: Python 3.14.4, numpy 2.3.5,
astropy 7.2.0, scipy 1.16.3, pillow 12.1.1, requests 2.32.5, pyserial 3.5,
jsonschema 4.19.2, sgp4 2.22, astroquery 0.4.11, hidapi 0.15.0, gTTS 2.5.4,
pychromecast 14.0.9; astrometry.net 0.98 and INDI 1.9.9 from Ubuntu's
packages. `pyproject.toml` gives the oldest versions allowed, which have not
all been tried: an older one than these is unproven here.

## Why frames are slow: what has been checked

A 1 s exposure takes about 9 s to arrive and a 2 s one about 14 s. Checked on
the Hypercam 183C over a USB 2 lead:

| Suspect | Finding |
|---|---|
| USB link negotiated at the wrong speed | No: 480 Mbps, the USB 2 maximum (`./ty doctor` now reports it). |
| Readout speed left at its slowest | No: the driver's Speed control is already at 2, the top of its 0-2 range. |
| A frame-rate cap left on | No: FPS Limit is 0, which means none. |
| Sharing the USB bus | The camera, both webcams and the mount lead share the laptop's one USB 2 bus. The external webcam only runs while the mount moves. |
| Sending four times the pixels needed | **Yes, this is it.** See the table below. |
| Trigger and packaging overhead | Driver-sequenced "fast" exposures and native (non-FITS) transfer both timed out on this driver. |

`./ty camera_test --throughput`, 4 October 2026, 1 s exposures, cap on:

| Mode | Seconds per frame | Shutter open |
|---|---|---|
| Full frame 5440 x 3648, readout speed 2 (as used so far) | 9.3 | 11% |
| Readout speed 1 | 12.4 | 8% |
| Readout speed 0 | 18.0 | 6% |
| 2736 x 1824 mode | 2.4 | 41% |
| 1824 x 1216 mode | timed out | |
| Fast exposure, native transfer | timed out | |

The same test on a USB 3 lead, 6 October 2026, indoors, 1 s exposures:

| Mode | Seconds per frame | Shutter open |
|---|---|---|
| Full frame 5440 x 3648, readout speed 2 | 1.54 | 65% |
| Readout speed 1 | 1.84 | 54% |
| Readout speed 0 | 2.41 | 42% |
| Binned 2x2 (2720 x 1824) | 1.12 | 89% |
| 2736 x 1824 and 1824 x 1216 modes | not measured: see below | |
| Fast exposure, native transfer | timed out | |

At 0.1 s exposures a full frame took 1.02 s (3.5 s on USB 2) and a binned
one 0.70 s. So the lead was most of it: about six times the frames at 1 s,
with the full sensor. The two smaller modes' rows cannot be trusted: the
frames came back full size and, at 1 s, faster than the exposure (0.91 s
and 0.77 s), so the test is not selecting the mode or is counting old
frames. That fault in `camera_test.py` is still to be found. The sensor was
in room light and burnt out for the 1 s run, so the colour pattern of the
binned frames is still unjudged. When this was written (6 October) no night had
been run on this lead; every night since has been, on USB 3.

On USB 2, the 2736 x 1824 mode collects nearly four times the light per hour. Not yet
adopted, for two reasons. Whether it keeps the colour pattern could not be
judged with the cap on (the driver still labels it RGGB); that needs one
frame of something coloured. And it halves the detail: after the colour
cells are combined the picture would be 1368 x 912 at 2.6 arcseconds per
pixel. With stars currently about 8 arcseconds wide that loses little, but it
is a real change to the pipeline, the darks and the plate-solve scale. The
2x2 binning rows of the benchmark were taken after the failed mode left the
camera at the smallest size, so they say nothing.

## Daytime frames and a binning trial, 6 October 2026

Taken outdoors on the USB 3 lead with the telescope at the zenith and near
the pole, about two hours before sunset, for `polaris.py`:

- **Exposure:** the sky reached 70% of full scale at 16 ms, gain 300. The
  first frame after opening the camera took 45 s (the exposure being found
  from 2 ms up); each frame after that about 1 s.
- **Colour of clear sky:** raw medians red 1734, green 3584, blue 3353, so
  blue over red 1.93, the same to within 0.05 across the frame. No cloudy
  frame was measured that afternoon (see the next item).
- **Colour of cloud:** at 18:13, with the Sun 4° up and cloud over the pole
  lit from below, `polaris.py check` read blue over red 0.55 at 2 ms and
  called it grey. That is sunset-lit cloud, redder than white; flat grey
  cloud at midday has still not been measured. Six minutes later the cloud
  had gone and the same patch read 1.61 at 19 ms: clear sky is less blue as
  the Sun goes down, so the line between clear and cloud was moved from 1.6
  to 1.2.
- **False stars:** none in blank sky, in single frames or one divided by
  another.
- **The search, 18:22 to 19:06 (sunset 18:50), recorded:** 266 looks in 35
  minutes, 6 to 9 seconds a look, with three frames added up for each. The
  quick aiming left the Dec axis within 0.05° of what was asked and the RA
  axis within 0.5°. Exposure rose from 22 ms to 144 ms as the light went;
  blue over red stayed between 1.55 and 1.86. In blank sky the brightest
  point of a look stood out 3.5 to 6.2 (a star needs 12). One look (194)
  reached 8.8 on a faint smear at the very edge of the frame that no
  neighbouring look showed. The last two looks reached 10.9 and 10.6 on a
  small round point that moved 990 pixels for a 0.366° step of the Dec
  axis, as a star should (1003 expected): a faint star showing at dusk. No
  Polaris within 3.3° of where the mount's axis pointed. A plate solve at
  19:07 failed: the sky still burnt out a 2 s frame.
- **Binning 2x2 over INDI, tried once and not adopted:** setting
  `CCD_BINNING` to 2 on the open camera ended with the connection to the
  INDI server broken (the server was restarted for the next command and the
  camera then worked as before). Whether the binning caused it was not run
  down. With the indoor timings above (0.70 s against 1.02 s a frame at
  short exposures) the gain would be a third of a second a look, and whether
  binned frames keep their colour pattern, which the cloud check needs, is
  still unjudged. `polaris.py` therefore reads full frames and reduces them
  itself.

## First real results, night of 3-4 October 2026

M31 from a back garden, polar axis about 9 degrees out, USB 2 lead.

- **Exposure chosen by the tracking test:** 1 s both times. Roundness was
  0.70-0.72 at 1 s, 0.61-0.68 at 2 s, 0.45-0.53 at 3 s, 0.35 at 4 s. The
  polar alignment, not the camera, set the exposure.
- **Run 1:** 200 frames in 49 minutes, 199 accepted live, 165 stacked by the
  quality pass, 6 re-centres, stars lined up to 0.43 pixel. 165 s of light.
- **Run 2 (open-ended, stopped by cloud):** 75 frames, 46 stacked.
- **Combined:** 207 frames from both runs, 207 s, lined up to 0.36 pixel,
  with darks and bias applied. Dust lanes visible.
- **Field rotation:** the field turned about 4 degrees in an hour because of
  the polar error. The first attempt to combine the runs left out 108 frames
  that would not line up; the alignment now searches for a turn of up to 8
  degrees and only 2 were left out.
- **Drift assist, first real use:** it hunted instead of settling. Measured
  drift -1.31, then +1.06 after setting a creep of -1.00, then -1.29 after
  -0.25. The Dec motor seems to respond about twice as strongly as assumed,
  but three readings do not fit one explanation. Not fixed; needs a
  controlled test (set a creep, measure, repeat) before the logic is changed.
  That test (experiment 9) was dropped; the logic is unchanged.
- **Home after a drift correction:** went the wrong way twice because the
  direction test did not wait for the gears to take up. Fixed.
- **Meridian:** the mount was already on the tube-over-pole side for both
  runs, so the upside-down handling in the combiner was not exercised.

## Polaris by day: what to isolate before searching again

Three daytime searches have found nothing (two on 6 October 2026, one on
7 October under clear sky, 246 looks to 3°). Another blind search will not
say why. The causes that fit, and what separates them:

| Cause | What settles it |
|---|---|
| Polaris lay outside the area searched, because the home the search starts from was degrees off the polar axis | `./ty mount findhome` on a clear night says how far home is from the axis. With home marked, a daytime search starts within a fraction of a degree. |
| The focus was out, so the star was spread too thin to stand out of a bright sky | Focus on stars the night before, leave the focuser alone, and search the next day. Or `./ty focus --scene` on something a kilometre off. |
| Polaris by day is too faint for this telescope and camera at the settings used | With home and focus known to be right, point straight at it and take frames: either it is there or it is not. Dusk, when it first shows, gives how far below the threshold it sits by day. |
| The exposure and gain do not suit it | The same frames, taken at several settings. |

Nothing more is being added to `polaris.py` until the first two have been
settled by a night with `findhome`.

## What to look for in the movement check's first real records

`moved.py` can stop a command with a refusal, and its thresholds
(`LEAST` 0.5°, `MATCH` 4 pixels, `SHARE` 0.6, `SURE` 12, `PATIENCE` 2) come
from made-up frames. Every judgement is kept in `cache/moved_log.jsonl` with
how far the mount was turned (`expected_deg`), how far the view was seen to
move where that could be measured (`observed_deg`), and the figures behind
the verdict; the two pictures behind every "same view" are in `cache/moved/`.
After the first real survey, look there for:

- **Two blank or cloudy places taken for one.** Expected: no verdict
  (`"verdict": null`), because neither picture has anything to go by. A
  "same" here would be a false stop.
- **A rich star field after a small move.** A move between 0.5° and about
  1° leaves part of the old field in the new frame, shifted. Expected:
  "changed", because the stars are not where they were.
- **Detail that repeats**: a fence, roof tiles, a brick wall. Two different
  parts of it could match. Expected to be rare, and `PATIENCE` asks for two
  matches running; the kept pairs will show whether it happens.
- **Cloud moving over a mount that is stuck.** The detail changes though
  the telescope has not, so the check says "changed" and misses the fault.
  It fails towards carrying on, not towards a false stop.
- **Near the pole**, where a large turn of the RA axis moves the view
  little. The survey judges by the angle between the two directions on the
  sky, not by the axis readings, so a small move there is simply not judged
  (under `LEAST`). `polaralign.py` refuses above Dec 75°.

Where plate solves do the judging (`goto --solve`, `polaralign.py`,
`mount.py pointing`) the comparison is already a quantity: the move asked
against the move seen, with less than a quarter of it counting as stuck.
For pictures it is a quantity only when the two views overlap; two different
views share nothing to measure a shift by.

## Known weaknesses found by the tests

- The focus tracker judges change against the readings' own jitter. With the
  knob turned in steps and a pause after each, the steps themselves used to
  inflate that jitter, and real changes went unannounced. Found by
  `tests/test_night.py`. The jitter is now also judged from the usual step
  between one reading and the next, and the smaller figure believed when the
  two disagree by half. A step at every second frame can still pass for
  jitter; a pause of two frames or more after each turn does not.

## What has and has not been proven, in full

The long account that stood here was written in October and November 2026 and
is kept as it was in [earlier summaries](validation/earlier-summaries.md#what-has-and-has-not-been-proven-in-full).
What holds now is the table at the top of this page.

## The dated accounts

### By day, 7 October 2026

[The account](validation/2026-10.md#by-day-7-october-2026)

### 2 November 2026

[The account](validation/2026-11.md#2-november-2026)

### 8 November 2026: guide scope focus and calibration tries

[The account](validation/2026-11.md#8-november-2026-guide-scope-focus-and-calibration-tries)

### 24 November 2026: the 183M's cooler and its 12 V going in

[The account](validation/2026-11.md#24-november-2026-the-183ms-cooler-and-its-12-v-going-in)

### 24 November 2026: the SV241's USB ports switched from the laptop

[The account](validation/2026-11.md#24-november-2026-the-sv241s-usb-ports-switched-from-the-laptop)

### 24 November 2026: the 183M's video through the keeper at -5 °C

[The account](validation/2026-11.md#24-november-2026-the-183ms-video-through-the-keeper-at--5-c)

### 24 November 2026: is -5 °C enough for the 183M?

[The account](validation/2026-11.md#24-november-2026-is--5-c-enough-for-the-183m)

### 24 November 2026: the guide camera through the SV241 hub

[The account](validation/2026-11.md#24-november-2026-the-guide-camera-through-the-sv241-hub)

### 6 November 2026: the guide camera

[The account](validation/2026-11.md#6-november-2026-the-guide-camera)

### 4 November 2026: the 183M mono rig

[The account](validation/2026-11.md#4-november-2026-the-183m-mono-rig)

### 3 November 2026

[The account](validation/2026-11.md#3-november-2026)

### By day, 7 October 2026 (continued)

[The account](validation/2026-10.md#by-day-7-october-2026-continued)

### 3 November 2026

[The account](validation/2026-11.md#3-november-2026-1)

### Night of 13 October 2026

[The account](validation/2026-10.md#night-of-13-october-2026)

### Night of 17 October 2026

[The account](validation/2026-10.md#night-of-17-october-2026)

### 20 December 2026: the 183M handed to INDI and Ekos cold, and taken back

On the rig, outdoors before dark, 0 °C. `./ty indicam handover`, 16:24 to 16:29 UT: PASSED. The keeper closed with no warm-up, KStars's newer
driver (INDI 2.2.6) connected and was asked for the same target. The sensor went 1.1 °C above it at most in the gap, was within 0.5 °C
7.5 s after connecting, and stayed between -0.2 and 0.1 °C for three minutes with Ekos open. One 2 s frame (median 275). The keeper was at its target
again at once. One run, no focus run in it. Record: `cache/indicam/handover-20261220-160656.json` on the laptop.

**Focused on the sky that way, 17:28 to 17:30 UT**, NGC 869, `./ty focus --auto`: verified at 12283, final HFR 2.29 (our own check after it: 1.73),
from 12700. HFR 7.39 at 13000, down to 2.17 at 12400, 2.78 at 12200; 2 s frames at gain 1500, steps of 100. From the camera let go to the keeper
starting again took 2 minutes. The keeper read 0.0 to -0.1 °C before and -0.1 °C after; the sensor was not recorded during the focus.
A first run, 17:20 to 17:26 from 14371 (18 December's focus), failed: out of focus by about 2,090 counts, no curve to fit, and Ekos's scan for a start
position did not find one. Why focus lay so far in from 18 December's is not known. Records: `cache/ekos/last-focus.json`, and the jobs
`20261220-172050-focus-21b575` and `20261220-172830-focus-8c17c9`, on the laptop.

### 20 December 2026: the 183M's cooler at a cold start, and after a fault

Indoors, 183M, the sensor near 22 °C, 12 V left in throughout. Logs: `cache/jobs/20261220-*` (keeper, darks, coldstart).

| Start | The camera's USB power cut just before | Target before the cooler went on | Furthest below its set point |
|---|---|---|---|
| INDI's driver (1.9.9), 02:13 | no | not read | 10.4 °C (23.8 to 12.5; the camera had been given 22.9, not the 19.9 asked for), shut off by the guard |
| ours, cooler on and then a target, 08:43 | yes | not read | 8.6 °C (23.9 to 13.1), back in two minutes |
| the same, 08:49, after a warm-up | no | not read | none |
| ours, target first, 09:31 | yes | held 10 °C, given 0 °C (a false first reading) | none |
| ours, target first, a real reading waited for | yes | held 10 °C, given 22.6 °C | 1.2 °C |
| the same again | yes | held 10 °C, given 21.6 °C | 0.8 °C |

- **Shown:** after its USB power is cut this camera holds a target of 10 °C of its own; three starts in a row with the target
  set before the cooler went on did not plunge.
- **Likely, not shown:** that both plunges were the cooler chasing that 10 °C. The old order was run once after a power cut, not
  three times, and the INDI start was not after one. The 09:31 start was given 0 °C for an instant and was gentle, so a wrong
  target for an instant is not enough by itself: the first target given after the cooler goes on may not be taken.
- **29 December 2026, the plunge again, and its cause nearer.** Our own starts, each after a USB power cut, the first minute:

| start | the cooler before ours | power at first | furthest below the set point |
|---|---|---|---|
| 02:30 | not switched off | 2 to 3% | 0.4 °C |
| 03:54, the same commands | not switched off | 33% | 7.1 °C, stopped by hand |
| 03:59 | off, about 2 s | 13% | 3.1 °C |
| 04:02 | given 35 °C until idle for 10 s, then off, about 2 s | 10% | 2.7 °C |
| 04:06 | off 30 s | 3% | 1.4 °C |
| 04:09, the same | off 30 s | 3% | 1.3 °C |

  Shown: opened after a power cut, the camera cools for its own 10 °C by itself, 21% power within two seconds
  (`cache/indicam/cooler-at-connect-20261229.txt`), so "the cooler, still off" was wrong. `altair.py` now switches it off for 30 s first
  (not for a camera handed over cold). Not shown: whether the rest or the time since opening is what counts, and why 02:30 was gentle.
- **29 December 2026, INDI's driver mended, three starts of three gentle.** Our build of INDI's Altair driver (`263c71f`) with INDI's own ramp
  mended (`7f2af4d`), neither yet offered to INDI; the USB power cut before each, the cap on, three 60 s frames cold:

| start | furthest below the set point | to -5 °C | fastest fall in a minute | held | warm-up |
|---|---|---|---|---|---|
| 04:14, 21.6 °C | about 1.1 °C | 28 min | 2.0 °C | -5.3 to -5.4 °C | 29 min |
| 05:17, 22.0 °C | about 0.9 °C | 30 min | 2.1 °C | -5.2 to -5.4 °C | 29 min |
| 06:20, 22.4 °C | about 1.5 °C | 29 min | 2.4 °C (the guard stops at 2.5) | -5.3 to -5.4 °C | 29 min |

  Records: `cache/indicam/20261229-041448.json`, `-051728`, `-062039`; the distance below is worked out from the set points sent, one a minute.
  Not shown by these: Ekos on the cold camera (KStars would not start on this laptop), two hours cold (next), a whole night, or another camera.
- **29 December 2026, INDI's driver mended, two hours cold: not a pass, by one frame.** Driver `2a5cde2`, the same ramp, 08:10 to 11:08, once.
  From 21.9 °C to -5 °C in 29 min, at most 2.1 °C in a minute, the cooler at 34% at most on the way down. 120 of 120 frames of 60 s arrived, none late.
  The first read -5.6 °C, outside the 0.5 °C limit; the other 119 read -5.3 to -4.9 °C. The bench began that first frame while the
  sensor was still falling, and now waits for two steady minutes. Ekos was opened and closed half way: the camera stayed connected with its cooler
  on, the sensor reading -5.0 °C before and -4.4 °C after, and -5.1 °C at the end of the next frame. Warmed to 21.1 °C in 27 min, cooler off.
  Record: `cache/indicam/20261229-081021.json`. The frames are not darks: their level rose from 87 at 08:40 to full scale (4094) by 10:30,
  most likely daylight getting in. Not shown: Ekos taking the frames, a whole night, or another camera.
- **29 December 2026: it goes for its own 10 °C each time it is opened**, not only after a power cut: handed over at 0 °C with no cut, held
  there a second before, INDI's driver and ours each found it holding 10 °C.
- **29 December 2026, a cold camera handed to INDI's mended driver and back**, by our own hand-over (`ekos.with_camera`), no KStars, 0 °C:

| | to INDI: warmest, then held | back to ours: warmest | ready again |
|---|---|---|---|
| 07:46, driver `5544c18` | 3.5 °C, -0.4 °C | 8.9 °C: our 30 s rest was given to a cold camera too | not within 3 min |
| 07:57, driver `2a5cde2`, ours mended | 3.5 °C, -0.4 °C | -0.5 °C | 13 s |

  Records: `cache/indicam/handcold-20261229-073752.json`, `-075501`. `altair.py` now rests only a sensor warmer than the target the camera holds.
  Once each. A sensor that reads exactly 0.0 as the driver opens it was not met.
- **29 December 2026, Ekos takes the pictures for two hours on the cold camera**, INDI's mended driver (`2a5cde2`), 12:41 to 15:38, indoors, once.
  From 19.6 °C to -5 °C in 26 min, at most 2.1 °C in a minute. 120 of 120 frames of 60 s arrived from Ekos Capture, none late, each with gain 800 and offset 50 in
  its header and no light (level 47 to 50). The sensor read -5.4 to -4.9 °C with the frames; the watch between them read -5.6 °C at the coldest, and -4.4 °C came just after
  Ekos closed. The camera was still connected with its cooler on; warmed to 18.6 °C in 26 min, cooler off. The bench prints NOT PASSED for two headers INDI does
  not write (READSPD, SET-TEMP) and nothing else; darks are matched by both, so these frames could not be used for science as they are, and the readout speed they were taken at was not recorded. Record: `cache/indicam/20261229-124103.json`. Not shown: a night on the sky, the camera lost while cold, or another camera.
- **29 December 2026, the camera unplugged while warm, on INDI's mended driver (`2a5cde2`):** once by a USB power cut at the hub (08:08), once
  by the lead pulled and put back by hand (11:15). Each time INDI let the camera go and found it again by itself (10.5 s and 16 s later),
  not connected; connected by our command, its cooler was off at 0% for 13 readings and it gave a frame. After the lead its gain was the driver's
  100, not the 800 set before. Records: `cache/indicam/replug-20261229-080848.json`, `-111541`. Not shown: a loss while cold or in the middle of a frame.
- **30 December 2026, a plunge on INDI's mended driver** (`7425e60`), 00:12:40, indoors, no power cut before: from about 21 °C to 16.0 in 15 s with the cooler at 31%, then to 10.3 °C with
  21.1 °C asked for, shut off by the guard. The camera had been open seven minutes with its cooler off, and its temperature was asked for twice, 2 s apart. The cause was shown later that day (below). Earlier the same night, on the same
  driver, a start at 12.9 °C just after it was opened was gentle, at most 2.1 °C in a minute, -5 °C in 20 min. Records: `cache/ekoscold/20261230-001240`, `20261229-234144`.
- **30 December 2026, the cause shown: the camera keeps its old cooling power.** Tested on the 183M, 11:11 to 11:36, indoors, driver 2.16. Eleven hours after a plunge its cooler started at 18 to 21% with the target 10 °C above the sensor; brought down by
  software first, the next start was at 0%; switched off for a minute at 11.5% it started at 9.8%, and after a USB power cut at 11.5%. So the 10 °C, the 30 s rest and the USB power cut above are beside the point. The cut did not stop the running cooler either,
  by the sensor's temperature. Once each: [the evidence and the test](development/cooler-plunge.md). The keeper (8% kept, never below its set point) and our INDI driver 2.19 (31% kept, at most 1.6 °C below; 2.18 with 11%, 0.3 °C) now let the power go before they cool a warm sensor: once each on the camera that afternoon. Not shown: the keeper with as much kept. **Driver 2.23, the one to be sent, that evening:** six starts of six cooled; 31% kept, once, 1.6 °C below at the most; and [Ekos's list on the cold camera](development/cooler-plunge.md#the-three-hour-run-c9-every-go-what-failed-was-not-always-the-camera), lost twice on purpose, passed every check: 17 good frames, 2.9 °C in a minute at the most ([record](nights/2026-12-30/c9-8-passed.json)).
- **Recovery after a runaway:** the kept fault of 02:13 was cleared with no hands (`./ty keeper start --after-fault`: the USB power
  cut for 8 s), and the sensor then cooled 1 °C a minute and held -5 °C through 40 darks. Once.
- **The two flat-darks** (0.788 s and 3.68 s, 20 frames each, offset 80, -5 °C), taken by day with the telescope in its bag:
  level 80.05 and 80.15, unevenness 0.232 and 0.305 ADU, against 79.5 to 80.1, and 0.234 to 0.239 and 0.305 to 0.311, in
  the kept darks nearest in exposure. No light seen.
