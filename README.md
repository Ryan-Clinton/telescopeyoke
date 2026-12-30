# telescopeyoke 🔭

**An AI-operated observatory for amateur telescopes: it measures imperfect equipment, plans and runs the night, and turns what it sees into pictures and science.** Free and open source, for Sky-Watcher SynScan GoTo mounts, on Ubuntu. Proven on one EQ3 Pro so far.

![A minute and a half of the demo: tonight's report, a target picked, a GoTo shown as a plan and then centred by plate solving, focusing, and an imaging run with cloud coming over](docs/tour.gif)

*The built-in demo, recorded by `./ty tour`. Not mocked-up screens: the real
centring, hand-focusing and stacking code runs against a pretend mount,
camera and sky. This recording is older than the
[guided demo](#try-it), and is not a real night.*

**[Try the demo](#quick-start) · [First night](docs/first-night.md) · [Why did my NINA night go wrong?](#analyse-a-night-you-already-have) · [Make a custom horizon file](#make-a-custom-horizon-for-your-own-software) · [Test a mount under cloud](#test-your-mount-without-clear-skies) · [Results](docs/results.md) · [All the docs](docs/README.md) · [Home page](https://ryanclinton.uk/projects/telescopeyoke/) · [Ask a question](https://github.com/Ryan-Clinton/telescopeyoke/discussions)**

TelescopeYoke takes a GoTo mount many amateur astronomers already own and
adds what much bigger systems do. A home position set by eye, a rough polar
alignment, a garden with a house in the way: each is **measured instead of
assumed**, then corrected or planned around. An AI coding agent can run the
night with it, while ordinary code, not the AI, decides what may move.

**It is not another KStars: it is the layer above it.** TelescopeYoke decides what
to observe and why, judges every frame, changes the plan and does the science.
Running the telescope belongs to established software. PHD2 guides and Ekos
focuses already; slewing, imaging and sequencing are
[moving to Ekos](#built-on-established-software), and what KStars and INDI lack
is [written for them and offered to them](#kstars-and-indi).

![TelescopeYoke at the top, for AI orchestration and science. Under it KStars/Ekos, SkyCam and weather monitoring, and scientific analysis. Under KStars/Ekos, INDI for hardware control and PHD2 for guiding. Under INDI, the mount, camera, focuser and filter wheel](docs/how-it-fits-together.png)

*The shape it is moving to. On the telescope today Ekos focuses and PHD2 guides, through INDI; the
pictures and the night's order are still TelescopeYoke's own code, and Ekos has run
whole nights only on simulators.*

> **29 December 2026: whole pretend nights run by Ekos.** On KStars's, INDI's and
> PHD2's simulators, TelescopeYoke gave Ekos the targets and judged its frames, and
> [Ekos Capture](docs/roadmap.md#ekos-capture-on-simulators) and [Ekos's Scheduler](docs/roadmap.md#ekos-scheduler-on-simulators)
> did the rest: a better target breaking in, cloud waited out, spoilt frames taken again, and
> a night taken up again after KStars was killed. **No real night has run this
> way**: on the telescope, imaging is still TelescopeYoke's own code.
> [What has to be shown first](docs/development/ekos-sky-test.md).

**In real use:** 10,025 frames kept, 51.4 hours of exposure, over 30 observing
nights from 3 October to 20 December 2026 (`./ty stats`).

> **The release to download is 0.5.0** (23 December 2026). This page describes
> the `main` branch, which can move ahead of it:
> [which to use](#release-or-development-version).

> **New to motorised telescopes?** Start with
> **[From box to first galaxy](docs/first-night.md)**: a first night, step by
> step, with no knowledge of polar alignment, RA and Dec, plate solving or
> astrophotography assumed.

> **Looking for testers.** So far it has run on one telescope: the author's
> EQ3 Pro. If you have an EQ3, EQ5, HEQ5 or EQ6 with a SynScan handset, on
> Linux or Windows, a report from you is worth more than any new feature.
> You do not have to let it move your mount: `./ty doctor --report` only
> looks at what is connected. See [Hardware](docs/hardware.md#to-add-a-row).

<a id="the-observatory-at-a-glance"></a>
<a id="see-it-working"></a>

## See it operating

**Found.** A real run from the first night. The mount's home position had
been set by eye and was about ten degrees out; the telescope photographed the
sky, worked out where it really was, and corrected itself:

```
$ ./ty mount goto M27 --solve
M27 Dumbbell Nebula: altitude 57°, hour angle +0.36 h (west: a swing over the pole if it is on the east side now)
  off by -107.0' in hour angle, +94.4' in Dec
  off by -6.2' in hour angle, -11.4' in Dec
  off by +1.0' in hour angle, -1.8' in Dec
  centred
```

**Captured.** The Dumbbell Nebula (M27) from that night: 48 two-second
exposures through a 150 mm Newtonian on an EQ3 mount that was polar aligned
by eye.

![The Dumbbell Nebula, stacked by shoot.py](docs/m27-result.jpg)

**Planned.** The evening's briefing, written by the agent from the facts
`./ty plan` gathers, before the talk about the night (21 December 2026): each
target with its time, exposure and distance from the Moon.

![The proposed schedule from the evening's planning page](docs/nights/2026-12-21/screenshots/proposed-schedule.png)

**Asked, at the telescope.** Real questions and replies from observing nights,
redrawn from the saved sessions, word for word. How each one turned out, and
fourteen more: [Conversations at the telescope](docs/conversations.md).

![Asked what the focus is like: far out, then brought back by the motor focuser](docs/conversations/focus.png)

<details>
<summary>A polar alignment, one turn at a time: 2.73° down to 0.62°</summary>

![A polar alignment as a conversation: measure, turn, measure again](docs/conversations/polar-alignment.png)

</details>

![Asked for the rest of the night in full: the plan as a table](docs/conversations/rest-of-the-night.png)

![Asked how the guiding is looking](docs/conversations/guiding.png)

![Asked why so long on one filter: it agrees, and changes the plan](docs/conversations/one-filter.png)

<details>
<summary>Is it the kitchen light? A test made together, and its result</summary>

![Testing whether the kitchen light spoils the frames](docs/conversations/kitchen-light.png)

</details>

![Asked whether the rain would have passed by 21:15: five sources weighed](docs/conversations/will-the-rain-pass.png)

![The night ended: parked, the camera warming, no science frames](docs/conversations/calling-it.png)

<a id="what-it-has-done"></a>

## What makes it different

Each is marked with how far it has been proven: **sky** (under real stars),
**hardware** (on the real equipment, by day), **partly**, or **simulated**.

- **An AI agent runs the night, not just the chat.** You agree the objective;
  the agent writes the briefing, builds the schedule, watches the frames,
  replans when cloud comes and hands over to a fresh session.
  [How](docs/ai-operated-night.md). *Sky: Claude Code on most nights, ChatGPT
  through Codex on one.*
- **It measures its own faults.** Pointing, polar error, true home, drift, the
  camera's real shutter time, how faint a picture reaches; and it can find a
  daytime landmark again and centre it by itself.
  [What it measures](docs/features.md). *Sky; the landmark, hardware: three of
  three, one landmark.*
- **It knows your garden.** A security camera on the telescope's spot sweeps
  the view, Hugin stitches it, and targets behind the house are neither
  planned nor pointed at; the line can be
  [used in other programs](#make-a-custom-horizon-for-your-own-software) too. [The skyline](docs/skyline.md). *Partly: one
  garden.*
- **It turns a garden security camera into a cloud monitor.** It stacks two
  dozen of the camera's stills, turned with the sky, until the stars show, and
  maps the cloud in its view by which catalogue stars are missing.
  [How, and its limits](docs/weather.md#the-security-camera-star-by-star).
  *Partly: one Reolink, on two nights; not yet compared with the telescope's
  frames over a night.*
- **It reads the sky from several sides.** Met Office radar with a pySTEPS
  nowcast and EUMETSAT's cloud mask beside that camera; and it scores its own
  forecasts.
  [The weather](docs/weather.md). *Partly: UK rain only, and arrival times
  are often wrong.*
- **It reacts to time-critical events.** Target of Opportunity (ToO)
  observations: it watches the public transient reports, picks out a young supernova on
  a near galaxy, checks which surveys have measured it already, and the agent
  interrupts the night's schedule for it and takes it up again after.
  [How, and a year replayed](docs/discovery.md#target-of-opportunity-too-observations).
  *Simulated: a year of past reports and a rehearsal on the demo; no transient
  followed under real stars yet.*
- **It plans for results, not for time.** A night is planned from what each
  programme still needs, and frames that were kept count, not hours.
  [The briefing](docs/night-planner.md). *Sky.*
- **Other projects can ask it to look.** A search through archive light
  curves, such as [SignalSearch](https://ryanclinton.uk/astro/signalsearch/),
  can request a star, and gets a measured answer back.
  [How requests work](docs/research-requests.md). *Partly: three stars'
  first nights; no event observed.*
- **It says what it could not have seen.** Brightness by Photutils against
  check stars, with faint fades planted in the measured brightness of real runs to
  find which would have shown. [The figures](docs/results.md#how-small-a-fade-would-be-seen-21-december-2026).
  *Partly: 0.10 mag on Tabby's star.*
- **One night, two products.** The nova patrol's frames are searched for
  anything new, and the same light is added to Siril mosaics of M31 and M33.
  [How](docs/picture-workflow.md#every-night-as-one-picture). *Partly: joined
  from kept nights; the automatic handover not yet seen on a real one.*
- **It explains someone else's night.** [The companion](#analyse-a-night-you-already-have)
  reads what NINA and PHD2 saved. *Partly: published logs of three
  observatories.*

[Everything it does](docs/features.md#everything-it-does).

## Measured on the telescope

Each with its method and limits in [Results](docs/results.md):

| | What | When |
|---|---|---|
| **~1′** | GoTos centred by plate solving, from a home set 10° out by eye | 3 October 2026 |
| **3.3° → 0.1°** | polar alignment, measured and corrected | 13 October |
| **10.7° → 0.19°** | the true home position, found and marked | 17 October |
| **3 of 3** | a landmark found again and centred by itself, by day, from up to 2.2° away | 6 December |
| **355″ → 299″** | Dec lost motion at a reversal, same light, same night, before and after adjusting the worm block; measured with no stars. Guiding not shown to improve | 10-11 December |
| **HFR 2.29** | autofocus by Ekos with the cooled camera kept cold, in 2 minutes | 20 December |
| **5 of 5** | a published paper's orbital-period windows for Tabby's star rebuilt from Kepler's data (a reproduction, not a discovery) | 2 December |

Guiding needs a word. The longest guided nights (180 s frames, 1.22″ RMS in
RA over five hours, 1-2 December) were by **the project's own guider, since
removed**. PHD2 is the only guider now, and under real stars it has guided two
nights: a short run on 17-18 December at RA 6.4″ RMS, and about 2 h 45 min in
stretches on 26 December, 1.3 to 2.2″ at its best. It is not yet tuned.

Also: a night run start to finish by another AI agent (28 November), and a
[report with a DOI](https://doi.org/10.5281/zenodo.24587435) on free
image-processing tools (27 November). No discovery of its own yet.

## Built on established software

TelescopeYoke automates astronomy; it does not try to replace the programs
that already do a job well.

| Job | Done by | Here since |
|---|---|---|
| Guiding | [PHD2](https://openphdguiding.org), through INDI's EQMod | the only guider since 22 December |
| Autofocus | Ekos, with myFocuserPro2 | 18 December |
| Plate solving | ASTAP | October |
| Finished pictures and mosaics | [Siril](https://siril.org) | 11 December |
| Star brightness (`photometry.py`) | [Photutils](https://photutils.readthedocs.io); the older nightly look at Tabby's star (`starwatch.py`) has [not moved to it yet](docs/roadmap.md#handing-work-to-established-software) | 20 December |
| Rain nowcast | pySTEPS on Met Office radar | 18 December |
| Skyline panorama | Hugin | 21 December |

**Moving to Ekos.** A real night's pictures are still taken by TelescopeYoke's own
code (`shoot.py`, `schedule.py`). How far Ekos has got with each job, on the
telescope and on simulators:

| Job | How far Ekos has got here |
|---|---|
| Slewing and centring | *Partly:* one target centred on the sky, a short slew (26 December); not yet how a night does it |
| Polar alignment | *Partly:* the mount aligned by Ekos's figures on 28 December, two checks by our own plate solving within 1.5'; one night |
| Exposures ([`ekoscapture.py`](scripts/ekoscapture.py)) | *Simulated:* [a pretend night](docs/roadmap.md#ekos-capture-on-simulators) with Ekos the only one to ask for a picture, spoilt frames taken again, darks, bias and flats included; and our own run (`shoot.py`) on its frames, guided, refocused and across the meridian. *Hardware:* four short frames, camera warm, indoors |
| Filter changes, dithers and a refocus in a sequence | *Simulated*, in the same night |
| Holding the cooled camera all session | the camera's cold starts through INDI are being tested; until they pass, TelescopeYoke cools it and lends it to Ekos to focus |
| Meridian flips | *Simulated* |
| Running the imaging steps (Ekos's Scheduler, [`ekosscheduler.py`](scripts/ekosscheduler.py)) | *Simulated:* [pretend nights](docs/roadmap.md#ekos-scheduler-on-simulators) of up to three targets and two filters, with an interruption, cloud and a KStars restart. It waits for the rows above before a real night |
| The mount's limits, held whichever program moves it | not yet: Ekos and PHD2 do not pass through TelescopeYoke's checks. [Limit by limit](docs/roadmap.md#handing-work-to-established-software) |

Our code for each is removed once Ekos has done the job on this telescope, as
our own guider and autofocus were.

What is its own: deciding what to observe, the safety limits, the records,
the measuring of the rig, and the search for new objects.
[What goes to whom, and why](docs/roadmap.md#handing-work-to-established-software) ·
[the design, now and intended](docs/architecture.md#the-shape-of-it-today).

<a id="kstars-and-indi"></a>

### Written for KStars and INDI

Where those programs lack something this telescope needed, it is written in
their code, to their rules, tested here, and offered to them when it is ready. **None of it is in a released KStars or INDI yet.** As of
29 December 2026:

| What | For | Where it stands |
|---|---|---|
| Polar error and star size said aloud, for aligning and focusing by hand ([films and figures](docs/results.md#focus-and-polar-alignment-by-ear-28-december-2026)) | KStars | [offered](https://invent.kde.org/education/kstars/-/merge_requests/1935), with [its manual page](https://invent.kde.org/documentation/kstars-docs-kde-org/-/merge_requests/38); waiting for review |
| A mount stopped during a guide pulse stays stopped | INDI's EQMod | [offered](https://github.com/indilib/indi-3rdparty/pull/1455); waiting for review |
| EQMod's own tests wait for the setting they read | INDI's EQMod | [offered](https://github.com/indilib/indi-3rdparty/pull/1456); waiting for review |
| True Home: the mount's home found from the stars and set | KStars | worked on the sky; its last runs are under way |
| "This is home" button | INDI's EQMod | tried on the mount; not yet offered |
| Which polar bolt to turn, and how far, learned from the mount | KStars | up-down bolts learned once, left-right not yet; [on hold](docs/development/learned-bolts-handover.md) until the night's work has moved to Ekos |
| Polar alignment not misled by the mount's own creep | KStars | simulated |
| Autofocus that waits for cloud to pass | KStars | waits and then refocuses on the simulators; not yet tried on the sky |
| A camera's cooler started gently and taken down in even steps, and a failed reading not taken for 0 °C | INDI's Altair driver and INDI itself | three cold starts of three on the real camera were gentle, to -5 °C and back (29 December 2026); held cold for two hours once, 119 of 120 readings within 0.5 °C and the first 0.6 °C out; then two hours once with Ekos taking the pictures, the sensor within 0.5 °C at all 120 (0.6 °C out at times between and just after them); its frames do not yet say all that darks are matched by; a night on the sky is not yet shown. Started warm after being lost cold it plunged, 30 December; the cure has worked once on the camera, with a little power kept |
| Two faults of KStars's own: the southern correction triangle, and a correction that never times out | KStars | mended, tested on simulators |

[What each does and has shown](docs/development/bolt-guide.md) ·
[what is still to be tested](docs/development/ekos-sky-test.md) ·
[how a piece is made ready](docs/development/offering-to-kstars.md)

<a id="quick-start"></a>

## Try it

### The demo: no telescope, nothing that can move

On Ubuntu or Debian:

```bash
wget https://github.com/Ryan-Clinton/telescopeyoke/releases/download/v0.5.0/TelescopeYoke-v0.5.0.zip
unzip TelescopeYoke-v0.5.0.zip
cd TelescopeYoke-v0.5.0
./install.sh --demo           # the Python libraries, then TelescopeYoke (demo) opens
```

On Windows 10 or 11: install 64-bit Python 3.11 or newer from python.org
(tick "Add python.exe to PATH"),
[download TelescopeYoke-v0.5.0.zip](https://github.com/Ryan-Clinton/telescopeyoke/releases/download/v0.5.0/TelescopeYoke-v0.5.0.zip),
unpack it, and double-click **`try-demo.cmd`**. Not yet run on a real Windows
machine: on Windows the camera has taken frames indoors, but `try-demo.cmd`,
`install.ps1`, the Start Menu entries and the application's window are untried.

With PHD2 installed, a guided run
goes through PHD2's own simulator, and faults can be made on purpose:

```bash
TY_DEMO=1 ./ty simulator sky --cloud on       # or --unplugged on, or --focus 6
```

A whole pretend night, from briefing to park, has been rehearsed this way,
faults and handover included
([the record](docs/development/qualification-2026-12-22.md), under review). It is
evidence about the software, not about a telescope. Ekos's autofocus is not
in the demo.

### Operate a telescope

`./install.sh`, then [Setup](docs/setup.md) and
[your first night](docs/first-night.md). The planner needs no telescope: put
your location in `config.toml`, then `./ty tonight`. Upgrading:
[Moving to a newer release](docs/setup.md#moving-to-a-newer-release).

<a id="with-an-ai-agent"></a>
<a id="a-person-and-an-ai-together"></a>

**With an AI agent:** run `claude` (or `codex`) in a clone of this
repository and ask it to set up your telescope. You set the objective, the
agent plans and runs the night, and code decides what is safe to move. An
agent uses the same commands, with the same limits, as a person; none is
needed to use or change TelescopeYoke. [For programs and AI agents](docs/agents/README.md).

### Analyse a night you already have

**Your observatory runs NINA and PHD2, and last night went badly. Why?**
The companion reads the frames and logs they saved and says how much was
usable, what was lost to focus, cloud, guiding or gaps, and what it cannot
tell. It connects to nothing and changes nothing on your rig, and needs no
AI agent.

```
.\ty companion report "D:\Astro\2026-11-18" --phd2-log "PHD2_GuideLog_2026-11-18.txt"
```

(On Linux, `./ty companion report ...`.)
[The companion's guide](docs/companion.md) ·
[a worked example](https://ryanclinton.uk/projects/telescopeyoke/nina-phd2-night-analysis/)

### Make a custom horizon for your own software

**Already using N.I.N.A., KStars/Ekos, Stellarium or Cartes du Ciel?**
TelescopeYoke can measure the houses and trees round your telescope, from a
phone panorama, a Reolink security camera or the telescope itself, and write
the line as a custom horizon file for them. You keep your own software, and
it needs no AI agent and, with a phone, no telescope.

[The guide, start to finish](docs/skyline.md#make-a-horizon-file-for-another-program) ·
[example files from a made-up garden](docs/examples/made-up-skyline/)

*Files written from one real garden. A real KStars held all 181 points (27 December);
not yet loaded in the other three.*

### Test your mount without clear skies

**Bad backlash, or a mount you are adjusting?** Point the telescope at a
small light on a building, or a wall by day. TelescopeYoke turns the Dec
motor in counted steps and measures, with your own camera, how much motion
each reversal loses, whether the tube goes the wrong way first, and when it
catches. Adjust one screw, run it again (about 12 minutes), and see whether it
helped. Afterwards go back to NINA, Ekos or PHD2; no AI agent is needed.

[The guide](docs/mount-diagnostics.md) ·
[two weeks of it on one EQ3 Pro](docs/dec-investigation.md)

*Hardware: one EQ3 Pro, 56 runs; EQ5, HEQ5 and EQ6
untried, and reports wanted. It measures the drive, not tracking or periodic
error.*

### Explore the research

[Results so far](docs/results.md) ·
[Tabby's star](docs/tabby-flagship.md) ·
[searching Kepler and TESS](docs/archive.md) ·
[looking for something new](docs/discovery.md) ·
[why an EQ3's Dec drive loses motion](docs/dec-investigation.md) ·
[every investigation](docs/research/INDEX.md)

## Release or development version?

| | Release 0.5.0 | The `main` branch |
|---|---|---|
| Get it | [the zip](https://github.com/Ryan-Clinton/telescopeyoke/releases/tag/v0.5.0), 23 December 2026 | `git clone` |
| Kind | an experimental hardware preview | what the author's telescope runs, changing daily |

Coming from 0.4.2: commands are now `./ty NAME`, guiding is PHD2's only, and
motor autofocus is Ekos's. [Everything that changed](CHANGELOG.md).
**0.4.1 does not refuse a GoTo to a named target within 40° of the Sun**:
move to 0.5.0, or use 0.4.1's GoTo by night only.

## Hardware

It has driven one mount, the author's: a Sky-Watcher EQ3 Pro with an
Explorer 150P, first through its SynScan handset, then the SynScan Wi-Fi
adapter, and now an EQDIR lead with INDI's EQMod; with an Altair 183C
(colour) and a cooled 183M (mono) with a Starlight Xpress filter wheel, on
Ubuntu 26.04. On Windows 11 the demo and camera frames have worked; no mount
has been driven. EQ5, HEQ5, EQ6 and others:
[send a report](docs/hardware.md#to-add-a-row). The full table is
[Hardware](docs/hardware.md); planned mounts are in [Mounts](docs/mounts.md).

## Safety

The laptop cannot see what the telescope is about to hit.

- **Start the handset properly.** After every power-on, press ENTER through
  the handset's start-up screens to its main menu, entering today's date. A
  handset still on its version screen accepts commands but moves the mount by
  the wrong amounts. `mount.py` refuses to run if the handset's date is still
  its default.
- **Power on in the home position**: counterweight bar at the lowest point of
  its swing, tube on top, pointing at the pole.
- **Keep the tripod legs clear** and leave slack in the cables. Targets west
  of the meridian swing the tube over the pole.
- **The mount's word is checked where a camera can check it.** If a
  correction changes nothing, or picture after picture is the same though
  the mount was turned, the command stops the mount and refuses with
  `MOUNT_NOT_MOVING`. Then watch one small move yourself: if the tube does
  not turn, switch the mount off and on.
- **Never point near the Sun.** `mount.py point` and a `goto` to a named
  target both refuse a target within 40° of the Sun when its calculated
  altitude is above -1°. They check where the telescope is being sent, not
  the path it takes to get there. This does not replace your own responsibility for moving it safely.
- Creating a file called `MOTION_LOCKED` in this folder blocks all movement.
- `mount.py` will not go below 20° altitude or more than 7.5 hours from the
  meridian.
- **A cooled camera is cooled and warmed slowly**, 1 °C a minute, never
  below its set floor, and cooling stops if the cooler fails.
- **Science refuses what it cannot trust**: frames without matching
  calibration, a filter the wheel has not confirmed, a sensor not at its
  temperature, colour from filters that do not overlap.
- **The status page (`serve.py`) is read-only on purpose.** It is served to
  the whole home network with no login, which is fine for pictures and
  reports. Nothing that moves the mount will be added to it.
- **The control console (`console.py`) answers this computer only.** It
  needs a key made each time it starts, shows every move as a plan first,
  and moves the mount only when that plan is confirmed.

<a id="roadmap"></a>

## What has been proven

On one rig, under real stars: plate-solved centring, polar alignment, the
true home, motor focusing, the cooled camera, a night ended unattended with
the mount parked. Partly: PHD2 guiding, discovery (planted fakes; no find),
transits (one attempt, not a detection). Simulator only: interrupting a night
for a new transient, photometric hold,
recovering azimuth from a landmark, several rigs at once. Tried, and not
working: finding Polaris by day.

A plain GoTo with no plate solve still takes the mount's word that it moved.
Automated tests (`tests/`) cover pieces of the code, not the whole; what is
proven is proven on the telescope.

[Feature by feature](docs/validation.md#what-has-been-proven-feature-by-feature),
with the known limits; [Validation](docs/validation.md#current-conclusions) is
the one record, and where this page differs, it is right.
[Results](docs/results.md) gives methods and limits, [Roadmap](docs/roadmap.md) what is next.

<a id="the-documentation"></a>

## Contributing

Reports from other hardware are the most useful contribution: run
`./ty doctor --report` and paste it into a **Hardware compatibility report**
issue, as [Hardware](docs/hardware.md#to-add-a-row) describes. Questions,
ideas and pictures you have taken go in
[Discussions](https://github.com/Ryan-Clinton/telescopeyoke/discussions).
What each release added is in [CHANGELOG.md](CHANGELOG.md); `./ty release`
makes one. For code, see [CONTRIBUTING.md](CONTRIBUTING.md): run
`ruff check` on what you changed, and try anything that changes how the
mount moves in the demo against `simulator.py`.

How the code fits together and where to start: [Architecture](docs/architecture.md).

## Data sources

Rain: Met Office radar composite and IMPROVER blend (open data), with [pySTEPS](https://pysteps.github.io).
Cloud: [EUMETSAT](https://view.eumetsat.int)'s cloud mask and imagery.
Forecast: [Open-Meteo](https://open-meteo.com) (its default forecast, checked against the Met Office, ECMWF, DWD ICON and NOAA GFS, and [Meteosource](https://www.meteosource.com) with a free key of your own in `[meteosource] key`). Seeing: [7Timer](https://www.7timer.info).
Light pollution: [D. Lorenz's atlas](https://djlorenz.github.io/astronomy/lp/).
Comets: [COBS](https://cobs.si) and [JPL Horizons](https://ssd.jpl.nasa.gov/horizons/).
Bright supernovae: [the Rochester list of active ones](https://www.rochesterastronomy.org/snimages/snactive.html), in `./ty night` and `./ty tonight` when one brighter than magnitude 15.5 is up.
New transients of every kind: the [Transient Name Server](https://www.wis-tns.org)'s daily and hourly lists (with a free bot key), to magnitude 15.5, or 17.5 on a near galaxy by [GLADE+](https://vizier.cds.unistra.fr/viz-bin/VizieR?-source=VII/291); T CrB from the [AAVSO](https://www.aavso.org). Survey alerts: ZTF's, through [ALeRCE](https://alerce.online) and [Lasair](https://lasair-ztf.lsst.ac.uk).
Who has already measured one (ATLAS, ZTF, Rubin, ASAS-SN, AAVSO): [Astro-COLIBRI](https://astro-colibri.com), with a free user ID.
The sky's events and the news: [in-the-sky.org](https://in-the-sky.org), [Universe Today](https://www.universetoday.com) and the [BAA](https://britastro.org), in `./ty night` and `./ty tonight`.
Light curves: Kepler and TESS, from [MAST](https://archive.stsci.edu).

## Licence

MIT; see [`LICENSE`](LICENSE). The one exception is `data/targets.csv`,
which is derived from [OpenNGC](https://github.com/mattiaverga/OpenNGC) and
is licensed CC-BY-SA-4.0; see [`data/LICENSE`](data/LICENSE).
