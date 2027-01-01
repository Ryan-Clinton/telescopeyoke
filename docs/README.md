# The documentation

[README](../README.md) · Guides: [First night](first-night.md) · [Setup](setup.md) · [Imaging](imaging.md) · [Calibration](calibration.md) · [Focus](focus.md) · Science: [Discovery](discovery.md) · [Results](results.md) · [Validation](validation.md) · Developers: [Contributing](../CONTRIBUTING.md) · [Agents](agents/README.md)

Every page, by what you came for. Four kinds of page are kept apart: a
**guide** walks you through something, a **reference** lists what there is,
a **record** says what happened on a dated night or test, and a
**specification** says what was designed and why (some of it ahead of what
is built). What is proven is decided in one place,
[Validation](validation.md).

## Start here

Want to run a telescope by talking to Claude or ChatGPT: [Operate your telescope from an ordinary chat](chat.md).
Never used a motorised telescope: [From box to first galaxy](first-night.md).
Want to try it with nothing plugged in: the [Quick start](../README.md#quick-start).
Want to read or change the code: [Architecture](architecture.md).

## What brought you here?

| I want to... | Start with |
|---|---|
| Operate a telescope from an ordinary Claude or ChatGPT chat, with no coding agent | [Operate your telescope from a chat](chat.md): whole nights so far on a simulated telescope; a real one can be asked, not moved |
| See what it is like to use, before installing anything | [Conversations at the telescope](conversations.md): real questions and replies |
| Make my Sky-Watcher SynScan mount's GoTos land on target | [SynScan automation](https://ryanclinton.uk/projects/telescopeyoke/synscan-automation/), then [From box to first galaxy](first-night.md) |
| Fix a home position or polar alignment set by eye | [Calibrating a mount](calibration.md): home found from 10.66° out to 0.19° on a real EQ3 |
| Find out how much backlash my mount has, or whether an adjustment helped, on a cloudy night | [Testing a mount without clear skies](mount-diagnostics.md): tried on one EQ3 Pro |
| Measure the houses and trees in the way, for this planner or as a horizon file for N.I.N.A., KStars, Stellarium or Cartes du Ciel | [Custom horizon files for N.I.N.A., KStars, Stellarium and Cartes du Ciel, measured automatically](skyline.md) |
| Know when rain or cloud is coming, and how far to trust it | [Astronomical weather monitoring and rain nowcasting](weather.md) |
| Have my own project's targets observed | [Automated astronomical follow-up observations](research-requests.md) |
| Know why a night run by NINA and PHD2 went wrong | [The companion](https://ryanclinton.uk/projects/telescopeyoke/nina-phd2-night-analysis/) |
| Have an AI agent (Claude Code or ChatGPT's Codex) help run a telescope, with code keeping control of what moves | [With an AI agent](../README.md#with-an-ai-agent), [A person and an AI, together](agents/README.md#a-person-and-an-ai-together), [For programs and AI agents](agents/README.md) |
| Hunt for novae and new transients, or time exoplanet transits | [Discovery](discovery.md) and [results so far](results.md), each with its limits: no transient of its own found yet |
| Follow up new supernovae and other transients as they are reported: Target of Opportunity (ToO) observations, and what a year of them would have offered | [Target of Opportunity observations](discovery.md#target-of-opportunity-too-observations): rehearsed, not yet used on the sky |
| Search Kepler and TESS light curves for strange dips, with no telescope | [Searching the Kepler archive](archive.md) |
| Build a motor focuser, or fix a camera, guide camera or USB fault | [The motor focuser](focuser.md), and [faults by hardware](#faults-by-hardware) |

## I already run an observatory

| Page | Kind | What it is |
|---|---|---|
| [The companion](companion.md) | guide | For an observatory that already works (NINA, PHD2, ASCOM): what went wrong in a night and why, from the frames it saves, without touching it. |

## I have a SynScan mount and want to try it

| Page | Kind | What is in it |
|---|---|---|
| [From box to first galaxy](first-night.md) | guide | A first night for someone who knows none of the words. Says which steps are proven on a real mount. |
| [Operate your telescope from a chat](chat.md) | guide | From an ordinary Claude or ChatGPT chat: what to ask, what has been shown, connecting, permission and arming. |
| [Setup](setup.md) | guide | Installing, the camera driver, the plate solver, what the computer needs; Windows. |
| [Hardware](hardware.md) | reference | What it has run on, what to expect of yours, how to send a report, EQMOD and ASCOM, more than one telescope. |
| [Mounts](mounts.md) | reference | Which mounts can be reached and how, in the order planned. |
| [Calibrating a mount, in order](calibration.md) | guide | Level, polar-align, find the true home and mark it, measure the pointing each side. |
| [Focusing by ear](focus.md) | guide | Turn the knob and the laptop talks you onto focus. |
| [The motor focuser](focuser.md) | record | The project's own focuser motor and what it can lift: a NEMA 17 on a TMC2209, working since 18 November 2026. |
| [Building the focuser](focuser-build.md) | story | From the first 28BYJ-48 on 12 October 2026 to the NEMA 17's first light. |
| [How a picture is made](imaging.md) | guide | Calibration, frame checks, lining up, stacking, the quality pass. |
| [Custom horizon files for N.I.N.A., KStars, Stellarium and Cartes du Ciel, measured automatically](skyline.md) | guide | Four ways to measure what is in the way, and how each is checked. |
| [Astronomical weather monitoring and rain nowcasting](weather.md) | guide | Radar, nowcast, satellite and a security camera: what each gives, and its score. |
| [Imaging the Moon](lucky-imaging.md) | guide | Short frames, no stars to solve on. |
| [The mount is wonky; measure how wonky](tracking.md) | guide | Drift from a rough polar alignment, and how it is cancelled. |
| [Testing a mount without clear skies](mount-diagnostics.md) | guide | Backlash, wrong-way and sideways motion measured on a fixed light or wall, before and after an adjustment. |
| [Collimation](collimation.md) | guide | Lining the 150P's mirrors up. |
| [Commands](commands.md) | reference | Every script, what it does, how they fit together, and a night by hand. |
| [What makes it different](features.md) | reference | Each way it measures and works round modest equipment, with how far each is proven. |

## I want to see what it has found

| Page | Kind | What is in it |
|---|---|---|
| [Results so far](results.md) | record | Each real result as question, method, result and limits: the self-centring GoTo, the mount measured, WASP-12 b, the nova patrol, Kepler, the 183M's first M33. |
| [Validation](validation.md) | record | What is proven now, in one table; under it the dated accounts, some by month ([October](validation/2026-10.md), [November](validation/2026-11.md)), and the [earlier summaries](validation/earlier-summaries.md) it replaced. |
| [How small a dip could be measured](photometry-limits.md) | record | Kept frames and a calculation, 23 December 2026: what limits the photometry of a bright star, and what a larger telescope or a darker site would change. |
| [Looking for something new](discovery.md) | guide and specification | The discovery station: novae in M31 and M33, transits, public alerts, and its phases. |
| [Tabby's star](tabby-flagship.md) | record | A paper's orbital-period windows rebuilt from Kepler's data, and the programme that follows. |
| [Why the Dec drive loses motion](dec-investigation.md) | record | Weeks of measurements on an EQ3 Pro's worm drive; the [engineering briefing](nights/2026-12-10/engineering-briefing.md) is its summary for gear people. |
| [Automated astronomical follow-up observations](research-requests.md) | guide | Stars another project asks for, measured and answered. |
| [Discovery results](discovery/results.md) | record | What each phase measured. |
| [The WASP-12 b transit](discovery/transit-wasp12b-2026-10-20/README.md) | record | The evidence from 20 October 2026: dimming seen, not a detection. |
| [Searching the Kepler archive](archive.md) | guide and record | Tabby-like dips in Kepler's and TESS's light curves. |
| [The leads](research/README.md) | record | Each lead from the archive searches, and what explains it. |
| [What is kept, and what a find needs](data.md) | reference | The files behind a claim. |
| [Naming the satellite in a frame](satellites.md) | guide | Trails identified from their orbits. |
| [Nights](nights/) | record | The dated night files the other pages link to. |

## I want to watch it, or run a broadcast

| Page | Kind | What is in it |
|---|---|---|
| [The live stream](streaming.md) | guide | Running the YouTube and Twitch broadcast: what viewers see, the presenter, the chat's commands. |
| [The videos on YouTube](youtube-videos.md) | record | The films of tests on the channel: address, title and description of each. |
| [The public live page](live-page.md) | reference | What is public while the telescope works, and what it reads. |
| [The stream's design record](stream-look.md) | specification | Why the broadcast looks as it does. |
| [Alerts](alerts.md) | guide | The house's lights and speaker, the phone, and calling the person. |

## I want to read or change the code

| Page | Kind | What is in it |
|---|---|---|
| [Architecture](architecture.md) | reference | How it fits together, where to start for each task, and every module. |
| [Contributing](../CONTRIBUTING.md) | guide | What is useful, and the rules for a change. |
| [How a long job reports](job-reporting-spec.md) | specification | The jobs, their queue and their events. |
| [Windows](windows-port.md) | specification | Where Windows code goes, and what is proven. |

## I build with AI agents

| Page | Kind | What is in it |
|---|---|---|
| [For programs and AI agents](agents/README.md) | guide | `--json`, `--dry-run`, the `ty` command, the web API and the MCP server. |
| [Commands for agents](agents/commands.md) | reference | Every `ty` command, classed by what it may do. |
| [Waiting to be prepared for INDI and KStars](development/upstream-waiting.md) | checklist | The one list of what is still to go to them, and what each waits for. |
| [From a fault to something ready to send upstream](agents/upstream-submission.md) | guide | How `upstream-preparer` finds out whether a fault should go to INDI or KStars, and prepares it to their rules. |
| [Safety](agents/safety.md) | specification | Why the language model never decides what may move. |
| [Skills, agents and hooks](skills-and-agents.md) | specification | The Claude skills and specialist agents that hold the routines. |
| [An AI-operated night](ai-operated-night.md) | guide | What the agent decides, the commands it has, and handing a night over. |
| [The duty astronomer's charter](charter.md) | reference | How the agent chooses and runs work. |
| [The setup routine](agents/setup-routine.md) | guide | The order an agent follows at the telescope. |
| [Worked examples](agents/examples.md) | guide | Common requests, and what an agent runs. |
| [States, errors and the envelope](agents/state-model.md) | reference | What each answer can say. |
| [True Home: what finishes it](development/true-home.md) | checklist | The tool for Ekos that finds and sets a mount's home: what has passed, what would block it, what is left to send it. |
| [A night started from an ordinary chat](development/night-from-a-chat.md) | specification | How a chat's requests become a schedule, who may do what, and the risk; the guide is [here](chat.md). |
| [A browser chat works the real telescope: the clear-sky test](development/chat-sky-test.md) | checklist | What to type into the chat, what must be ready first, and what passes. Half an hour to an hour, the last part with the chat closed; not run yet. |
| [Being listed in Claude's and ChatGPT's directories](development/public-directories.md) | specification | The public connector, which reads and, once permitted, operates: how it is made, what both directories ask for, what is left. Built, closed, nothing submitted. |
| [The directories' rules](development/directory-rules.md) | checklist | Every rule of Anthropic's and OpenAI's directories, what meets it and what does not yet. Holds for every change to the public connector. |
| [Privacy](development/relay-privacy.md), [terms](development/relay-terms.md) and [help](development/connector-help.md) of that connector | current | Published on ryanclinton.uk, 1 January 2027; the connector itself is not open. |
| [The directories' forms, answered](development/submission-answers.md) | draft | What goes in each field, the note to the reviewer and the walkthrough's shots. Nothing submitted. |
| [MCP and the web API](agents/mcp.md) | reference | The interfaces for programs and chats, and which of them only read. |
| [Claiming a find](agents/claiming.md) | guide | The agent fills the form, the person sends it. |
| [Hardware notes](agents/hardware.md) | reference | For an agent at the equipment. |
| [Owner's rig](agents/owner-rig.md), [jobs owed](agents/owner-jobs.md), [setup times](agents/setup-times.md) | record | One telescope's own figures; another rig ignores them. |
| [Windows camera test](agents/windows-camera-test.md) | record | The brief for the test of 31 October 2026. |

## The equipment's own records

| Page | Kind | What is in it |
|---|---|---|
| [Adding the 183M, filter wheel and corrector](mono-upgrade.md) | specification | The cooled mono train: what changed and why. |
| [Autoguiding](autoguiding.md) | guide and record | Guiding by PHD2 through INDI's EQMod, the only guider; and the history of the project's own, removed on 22 December 2026. What is proven: [Validation](validation.md). |
| [The cloud sensor](cloudsensor.md) | specification | A plan for a box on the wall that says whether the sky is clear. Not built. |

## Faults by hardware

Each is a record of a real fault on the author's equipment: the symptom, what was measured, what was ruled out, and what fixed it or is left to try.

| Page | Kind | What is in it |
|---|---|---|
| [Altair GPCAM MT9M034M: frames stall at full resolution](guide-camera-fault.md) | record | The guide camera's gaps of seconds between frames, on hubs and laptop ports; streams 2 x 2 binned, or in a narrow window, at USB speed 0. |
| [Altair Hypercam 183C: lost frames and jams](camera-fault.md) | record | Short exposures lost and the camera jamming, from the first sign to the latest test; Altair ticket #3470. |
| [Altair Hypercam 183C (IMX183): row stripes](banding.md) | record | Green and magenta row banding, worse on a cold damp night: what others found, and what was measured here. |
| [A powered USB hub at the telescope: devices dropping off](usb-hub.md) | record | Every way the hub failed, what other owners report, and what replaced it. |
| [A motor focuser that cannot lift the drawtube](focuser.md#when-the-motor-cannot-lift-the-drawtube) | record | A 28BYJ-48 stalling on a 150P's Crayford with a camera on, measured, and the NEMA 17 that replaced it. |
| [EQ3 Pro: broken latitude bolts](latitude-bolts.md) | record | Replacing the bolts that set the polar axis's altitude: what the forums and parts trade say. Not yet tried. |
| [Dec slack and flex across the sky](mount-probe.md) | record | Why the guider could not hold Dec on one night, measured passively on the sky. |
| [YouTube stream not starting](youtube-stream-problems.md) | record | Seven failed starts collected, against Twitch working. |

## Plans and designs

| Page | Kind | What is in it |
|---|---|---|
| [The application](gui.md) | specification | The window and its companion page. |
| [Running on Windows](windows-port.md) | specification | The Windows port. |
| [The evening's briefing](night-planner.md) | in use from 20 December 2026 | How tonight's written briefing is made and where it is shown. |
| [Planning a night by what it gets](observing-plan-spec.md) | specification | The outcome-led planner, phase by phase. |
| [Flexible plans](flexible-plans.md) | specification | Changing a night's plan when it goes wrong. |
| [Finished pictures](picture-workflow.md) | guide | How a finished picture is made now: Siril's own workflow; and every night of M31 or M33 joined in one. |
| [Storage](storage.md) | record and design | Where the data lives, and the checked second copy. |
| [Free tools for pictures](free-tools-plan.md) | record | Superseded 11 December 2026: the free image tools compared. |
| [Our own picture processing](image-processing-spec.md) | record | Superseded 11 December 2026: what paid tools do; our own models, tried and retired. |
| [Second sweep](development/second-sweep-plan.md) | record | Packages, long functions, records, errors: what was done, and what was left. |
| [Maintainability plan](development/maintainability-plan.md) | record | What the source needed, and what was done. |
| [Daytime landmark calibration](daytime-landmark-calibration-plan.md) | plan | Deferred until the Dec compensation investigation concludes: relative mount metrology and independent pointing references. |
| [Roadmap](roadmap.md) | guide | What is next on the sky, and what is not planned. |
| [Changelog](../CHANGELOG.md) | record | What each release added. |
| [Where it is listed](listings.md) | record | The entry pages, GitHub's description and topics, and the directories it has been sent to, with where each stands. |

## Helping other projects

Work on other people's free software. Each page opens with its own status.

| Page | Kind | What is in it |
|---|---|---|
| [Helping the free tools](helping-the-community.md) | plan | Each case found, and the rules for the work. |
| [Dark Star in crowded fields](darkstar-crowded-fields-plan.md) | plan | The star-removal investigation; its evidence is in [research](research/INDEX.md). |
| [Siril #2004: the plan](upstream/siril-2004-plan.md) | record | Dropped. With [the merge request's text](upstream/siril-2004-merge-request.md), [the patch](upstream/siril-2004.patch) and [the logs](upstream/siril-2004-logs/). |
| [INDI #2517](upstream/indi-2517-plan.md) | record | Dropped. |
| [Which issues could be helped](upstream/deep-research-report.md) | record | An outside report, with corrections at its head. |

## Research, audits and records

| Page | Kind | What is in it |
|---|---|---|
| [Research index](research/INDEX.md) | record | Every investigation, its question and where its answer is. |
| [Discovery: design](discovery/design.md), [reporting](discovery/reporting.md) | specification | The discovery station's detail. |
| [Weather evaluation](development/weather-evaluation.md) | record | Each weather product tried, kept or turned down. |
| [SkyCam spec](skycam-spec.md) | plan | The security camera as the sign that the sky is clearing: readiness, monitoring, telling cloud from faults, and resuming. |
| [SkyCam: parked](development/skycam-handover.md) | current | Waiting for the security camera to come back from repair: where everything is, what needs no camera, and what to do first when it is here. |
| [Security camera cloud map compared](development/skycam-comparison.md) | record | `skycam.py`, indi-allsky and AllClear on the same pictures: why the map stays, and what it has yet to show. |
| [The bolt guide and True home](development/bolt-guide.md) | record | Two additions to our own copy of Ekos: which polar bolt to turn, said aloud, and the mount's home found and set. What the real mount showed. |
| [Learned bolts: on hold](development/learned-bolts-handover.md) | current | Which polar bolt to turn, waiting until the night's work has moved to Ekos: where the code is, what is shown, what is still to do, what the diagrams are to be, the plan on the mount. |
| [Qualification, 22 December 2026](development/qualification-2026-12-22.md) | record | The software checked gate by gate; still going on. |
| [A fresh agent given it cold, 30 December 2026](development/newcomer-trial-2026-12-30.md) | record | One sentence to the working demo on a clean machine, and the faults it found. |
| [Set-up on real kit: the plan](development/set-up-on-real-kit.md) | plan | A clean computer, the real telescope, indoors: who is played, what a run has to show, and what could spoil it. |
| [Through N.I.N.A.: the plan](development/nina.md) | plan | How TelescopeYoke would work through N.I.N.A. on Windows by its Advanced API plugin, what the plugin does and does not guard, and the steps. |
| [The eighteen audits](audits/telescopeyokeaudits.md) | record | November 2026's reviews, each point with its verdict. |
| [KStars/Ekos migration audit](audits/kstars-ekos-migration-2027-01-01.md) | record | ChatGPT's review of 1 January 2027: how far the move is, and what could go to KStars and INDI. Saved as given, its points not judged. |
| [Windows camera test results](records/WINDOWS-RESULTS.md) | record | 31 October 2026, with [Altair's diagnosis](records/altaircapture-diagnose-2026-10-31.txt). |
| [Readability plan](development/readability-plan.md) | record | The tidy-up of December 2026, as agreed and done. |
| [Three idle hours](records/incident-2026-11-24-idle-after-star-test.md) | record | Why a finished job was not noticed. |

## Sources for pages on the website

These are kept here for review. They are written for
[ryanclinton.uk](https://ryanclinton.uk/projects/telescopeyoke/), where their
picture and data links work; read here, some of those links lead nowhere.

| Source | Published page |
|---|---|
| [Tabby's star](tabby-page.md) | [the page](https://ryanclinton.uk/astro/tabby/) |
| [Dec drive engineering briefing](nights/2026-12-10/engineering-briefing.md) | [the briefing](https://ryanclinton.uk/astro/2026-12-10-dec-drive-engineering-briefing/) |
| [Free astrophotography software](research/free-tools-2026-11-23/article-draft-2026-11-27.md) | a draft of 27 November 2026, kept as it was |
