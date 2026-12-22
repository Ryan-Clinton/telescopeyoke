# telescopeyoke 🔭

**Free, open-source astrophotography and telescope control software for Sky-Watcher SynScan GoTo mounts: a self-measuring robotic observatory and discovery station, run by a person and an AI coding agent together.** Ubuntu; on Windows the demo and the camera run, no mount driven yet. Proven on one EQ3 Pro so far.

![A minute and a half of the demo: tonight's report, a target picked, a GoTo shown as a plan and then centred by plate solving, focusing, and an imaging run with cloud coming over](docs/tour.gif)

*The demo, recorded by `./ty tour`. These are not mocked-up screens: a
complete pretend rig is built in (mount, camera, sky, focuser, cloud, drift),
and the real centring, hand-focusing and stacking code runs on it. Motor
autofocus is Ekos's and guiding PHD2's; neither is part of the demo.*

**[Try the demo](#quick-start) · [First night](docs/first-night.md) · [Results](docs/results.md) · [All the docs](docs/README.md) · [Home page](https://ryanclinton.uk/projects/telescopeyoke/) · [Ask a question](https://github.com/Ryan-Clinton/telescopeyoke/discussions)**

TelescopeYoke takes a GoTo mount many amateur astronomers already own,
starting with Sky-Watcher's SynScan family, and adds what much bigger
systems do: it plans and runs the night, and corrects what it measures.
Start from [what brought you here](docs/README.md#what-brought-you-here).

It is built around one idea: **measure the imperfections of modest
equipment instead of pretending they are not there.** A home position set
by eye, a manual focuser, a rough polar alignment, a garden with a house in
the way: each is measured, and then corrected or planned around.

It runs on the author's EQ3 Pro today; other mounts are welcome, and
[Mounts](docs/mounts.md) says which are planned. It is an Ubuntu
application. It also runs natively on Windows, where the demo runs and the
camera has taken frames, but no mount has been driven yet.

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
<a id="what-it-has-done"></a>

## What it does

- **Observes:** plans the night, centres GoTos by plate solving, focuses, images and stacks.
- **Measures itself:** pointing, polar error, home, drift, focus and how deep each picture reaches.
- **Looks for what is new:** novae in M31 and M33, transits, variable stars, and strange dips in Kepler and TESS. No discovery of its own yet.
- **Reads another observatory's night** ([the companion](docs/companion.md)): what went wrong in one run by NINA and PHD2, touching nothing.
- **Tells and shows:** alerts by phone, lights and speaker, a status page, and a live broadcast.

[Everything it does](docs/features.md#everything-it-does); how far each part is proven is [below](#what-has-been-proven).

## Measured on the telescope

Each with its method and limits in [Results](docs/results.md). The December
ones ran on the repository's code after release 0.4.2:

| | What | When |
|---|---|---|
| **~1′** | GoTos centred by plate solving, from a home set 10° out by eye | 3 October 2026 |
| **3.3° → 0.1°** | polar alignment, measured and corrected | 13 October |
| **180 s** | guided frames on an EQ3 Pro: 68 of NGC 2403 in Ha, 204 min, RA guided only | 1-2 December |
| **1.22″** | RA guiding RMS over five unattended hours (RA alone, not the total) | 1-2 December |
| **3 of 3** | guider stops recovered by the run itself, one evening: two made by hand, one real | 5 December |
| **5 of 5** | a published paper's orbital-period windows for Tabby's star rebuilt from Kepler's data (a reproduction, not a discovery) | 2 December |

Also: a night run start to finish by another AI agent (28 November), and a
[report with a DOI](https://doi.org/10.5281/zenodo.24587435) on free
image-processing tools (27 November). No discovery of its own yet.

## See it working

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

**Planned.** The evening's briefing, written by the agent from `./ty plan`
before the talk about the night (21 December 2026): each target with its
time, exposure and distance from the Moon.

![The proposed schedule from the evening's planning page](docs/nights/2026-12-21/screenshots/proposed-schedule.png)

**Asked about the sky.** The same evening, during a shower: the radar, its
nowcast, the Met Office's blend, the satellite and the airports' cloud
reports, set side by side and weighed, where they agree and where not.

![Asked whether the rain would have passed by 21:15](docs/nights/2026-12-21/screenshots/rain-question.png)

![Asked what the airports' cloud sensors were saying](docs/nights/2026-12-21/screenshots/airports-question.png)

## Quick start

**Try the demo: no telescope, nothing to set up, nothing that can move.**

On Ubuntu or Debian:

```bash
wget https://github.com/Ryan-Clinton/telescopeyoke/releases/download/v0.4.2/TelescopeYoke-v0.4.2.zip
unzip TelescopeYoke-v0.4.2.zip
cd TelescopeYoke-v0.4.2
./install.sh --demo           # the Python libraries, then TelescopeYoke (demo) opens
```

On Windows 10 or 11: install 64-bit Python 3.11 or newer from python.org
(tick "Add python.exe to PATH"),
[download TelescopeYoke-v0.4.2.zip](https://github.com/Ryan-Clinton/telescopeyoke/releases/download/v0.4.2/TelescopeYoke-v0.4.2.zip),
unpack it, and double-click **`try-demo.cmd`**. Not yet run on a real Windows
machine: on Windows the camera has taken frames indoors, but `try-demo.cmd`,
`install.ps1`, the Start Menu entries and the application's window are untried.

That zip is release 0.4.2, an experimental hardware preview. It is from 20 November 2026 and guides (`shoot.py --guide`, proven on 10
November). Since then, only in the repository (`git clone`) until the next
release: the guider choosing one-way Dec by itself (2 December), restarting
more than once with a fresh calibration (5 December), the night's cloud
scores kept at its end, and `ty stats`. **0.4.1 does not
refuse a GoTo to a named target within 40° of the Sun**: move to 0.4.2, or
use 0.4.1's GoTo by night only.

**Use the planner for real** (no telescope needed): put your location in
`config.toml`, then `./ty tonight`. **Run a telescope:** `./install.sh`, then
follow [Setup](docs/setup.md). Upgrading:
[Moving to a newer release](docs/setup.md#moving-to-a-newer-release).

<a id="a-person-and-an-ai-together"></a>

### With an AI agent

**AI proposes; deterministic code decides what is safe; a person decides
what the telescope does.** Run `claude` (or `codex`) in a clone of this
repository and ask it to set up your telescope. An agent uses the same
commands, with the same limits, as a person; none is needed to use or change
TelescopeYoke. [For programs and AI agents](docs/agents/README.md).

## Hardware

It has driven one mount, the author's: a Sky-Watcher EQ3 Pro with a SynScan
handset and an Explorer 150P, with an Altair 183C (colour) and a cooled 183M
(mono) with a Starlight Xpress filter wheel, on Ubuntu 26.04. On Windows 11
the demo and camera frames have worked; no mount has been driven. EQ5, HEQ5,
EQ6 and others: [send a report](docs/hardware.md#to-add-a-row). The full
table is [Hardware](docs/hardware.md); planned mounts are in [Mounts](docs/mounts.md).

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

On the author's rig under real stars: plate-solved centring to about an
arcminute from 10° out, polar alignment from 3.3° to 0.1°, the true home
found to 0.19°, motor focusing, imaging, the cooled camera. Partly: long
stacks, discovery (planted fakes; no find), transits (one attempt, not a
detection). Simulator only: photometric hold, azimuth from a landmark, several rigs.
A plain GoTo with no plate solve still takes the handset's word that it
moved. Automated tests (`tests/`) cover pieces of the code since December
2026, not the whole; what is proven is proven on the telescope.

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

Weather: [Open-Meteo](https://open-meteo.com) (its default forecast, checked against the Met Office, ECMWF, DWD ICON and NOAA GFS, and [Meteosource](https://www.meteosource.com) with a free key of your own in `[meteosource] key`). Seeing: [7Timer](https://www.7timer.info).
Light pollution: [D. Lorenz's atlas](https://djlorenz.github.io/astronomy/lp/).
Comets: [COBS](https://cobs.si) and [JPL Horizons](https://ssd.jpl.nasa.gov/horizons/).
Bright supernovae: [the Rochester list of active ones](https://www.rochesterastronomy.org/snimages/snactive.html), in `./ty night` and `./ty tonight` when one brighter than magnitude 15.5 is up.
The sky's events and the news: [in-the-sky.org](https://in-the-sky.org), [Universe Today](https://www.universetoday.com) and the [BAA](https://britastro.org), in `./ty night` and `./ty tonight`.
Cloud imagery: [EUMETSAT](https://view.eumetsat.int).
Light curves: Kepler and TESS, from [MAST](https://archive.stsci.edu).

## Licence

MIT; see [`LICENSE`](LICENSE). The one exception is `data/targets.csv`,
which is derived from [OpenNGC](https://github.com/mattiaverga/OpenNGC) and
is licensed CC-BY-SA-4.0; see [`data/LICENSE`](data/LICENSE).
