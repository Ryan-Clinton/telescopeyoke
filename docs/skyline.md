# Custom horizon files for N.I.N.A., KStars, Stellarium and Cartes du Ciel, measured automatically

[README](../README.md) · [All docs](README.md) · Guides: [First night](first-night.md) · [Setup](setup.md) · [Imaging](imaging.md) · [Calibration](calibration.md) · [Focus](focus.md) · Science: [Discovery](discovery.md) · [Results](results.md) · [Validation](validation.md) · [Data](data.md) · Developers: [Contributing](../CONTRIBUTING.md) · [Agents](agents/README.md)

TelescopeYoke measures the real horizon round a telescope (houses, hedges,
trees) and writes it as custom horizon files for N.I.N.A., KStars/Ekos,
Cartes du Ciel and Stellarium. You can use it for that alone: it does not
replace your imaging software, and needs no AI agent.
[Make a horizon file](#make-a-horizon-file-for-another-program) is the whole
job, start to finish.

*Where it stands, 22 December 2026:* in release 0.5.0 and later. The files have been written from one real garden's skyline and from a
made-up one; nobody has loaded them in the other programs yet.

## What it is for

A small telescope in a garden looks out past a house, a hedge and trees.
TelescopeYoke measures that line, bearing by bearing, and then plans under
it: a target is not recommended while it is behind the roof, and a GoTo to a
place behind the measured skyline is refused (`TARGET_BEHIND_SKYLINE`)
unless a person adds `--behind`. Each spot the telescope stands in keeps its
own skyline (`./ty spot NAME`).

## Four ways to measure it

| Way | Needs | How far it is proven |
|---|---|---|
| A security camera on the telescope's spot, its pictures stitched by Hugin (`skysweep.py`) | a Reolink that pans and tilts, daylight, Hugin; no mount and no clear sky | one garden, 21 December 2026; in use after the owner's check |
| The telescope looks for itself (`horizon.py`) | the mount and camera, daylight or a dark sky | by day, 17 October 2026: 28 bearings in 34 minutes, one checked by eye |
| A phone panorama (`panorama.py`) | a phone, and two known bearings | the line found in real panoramas; tied to the compass only on a made-up one |
| Dragging the points by hand | the application | |

## Make a horizon file for another program

**1. Install.** On Ubuntu or Debian; the release zip does not have the
export:

```bash
git clone https://github.com/Ryan-Clinton/telescopeyoke && cd telescopeyoke
./install.sh --planner
```

`--planner` leaves out the camera, mount and plate-solving packages. Your
location is not needed for this. The steps below have been run in a fresh
clone, on a computer that already had the packages; the installer has not been
tried for this on a newly installed Ubuntu or Debian, nor any of it on Windows.

**2. Choose how to measure.**

| Way | What it needs |
|---|---|
| Phone panorama | no telescope: a panorama, and the true bearing and height of two things in it |
| Security camera | a Reolink that pans and tilts (one model tried), its login in `.env` (`REOLINK_HOST`, `REOLINK_USER`, `REOLINK_PASSWORD`), `sudo apt install hugin-tools enblend`, and, for a first skyline, the bearing of the panorama's centre (`--turn`) |
| The telescope | the full `./install.sh`, a mount and camera already [set up](setup.md) and pointing truly, and someone watching: this one moves the mount all over the sky |

**3. Measure.** With a phone, stand where the telescope stands, hold the
phone at the tube's height, and go all the way round:

```bash
./ty panorama use garden.jpg                    # finds the line; look at the picture it names
./ty panorama move 0.50,0.38                    # put a wrong place right: across, down, as shares of the picture
./ty panorama mark 0.29 0.40 105 38             # this place in it is at bearing 105°, 38° up
./ty panorama mark 0.64 0.58 230 25             # a second, well apart and under half a turn away
./ty panorama save
```

Bearings are from true north, not magnetic. A map gives a landmark's; a
phone's compass and level give rough ones, and the file is no truer than the
two marks. The other two ways: [the camera](#from-a-security-camera), and
`./ty horizon --trace --daylight` (`--dry-run` first).

**4. Look at it.** `./ty horizon --show` prints the line, any warnings, and
how high each bearing is blocked. Walk outside and compare.

**5. Write the files.**

```bash
./ty skylineexport --to my-horizon
```

| File | For | What it holds |
|---|---|---|
| `skyline-limits.hrz` | N.I.N.A., Cartes du Ciel | how low this planner would go: the margin (2°), each point's doubt, blocked directions and the lowest altitude (20°), all set under `[horizon]` in `config.toml` |
| `skyline-kstars.txt` | KStars 3.7.4 or later, by its import button | the same limits, named, at every second degree |
| `skyline-measured.hrz` | N.I.N.A., Cartes du Ciel | the skyline as kept, nothing added |
| `skyline-stellarium.zip` | Stellarium | that same line as a landscape |

**Bearings nobody surveyed are written as open sky, and that is not confirmed
clear sky.** The command says how many there are. Survey them, or check them by
eye, before planning by the file: the other program may not show the warning in
its first lines, and the Stellarium landscape carries none.

Give a planner the limits, unless it adds a margin of its own.

**6. Load it.** From each program's own manual or source; **not yet tried
with these files**, so a [report](https://github.com/Ryan-Clinton/telescopeyoke/issues)
either way is welcome.

- **N.I.N.A.:** Options, General, Custom Horizon: choose the `.hrz` file. The
  line then shows in the altitude charts.
- **KStars and Ekos:** close KStars, then `./ty skylineexport --kstars`: it is there, switched on, at the next start, as "TelescopeYoke
  skyline"; every spot's survey goes in,
  and only the one the telescope stands at is switched on. From then on every new survey or change of spot
  replaces it by itself while KStars is closed, and leaves horizons you drew alone. Or by hand: Settings, Artificial Horizon, import
  `skyline-kstars.txt`, then Apply. Not a `.hrz`: as it starts KStars reads only the first 256 points of a horizon, so 361 of them become
  open sky from 256° to north after a restart. A real KStars was started on the 181 points and gave back every one (27 December 2026).
- **Stellarium:** the View window's Landscape tab, Add/remove landscapes,
  "Install a new landscape from a ZIP archive".
- **Cartes du Ciel:** the observatory settings' Horizon page: choose the file
  under Local Horizon and tick "Display the local horizon line".

### What the numbers mean

- **"Measured" is what was kept, not a promise.** It can hold estimates,
  heights drawn between two looks, and the higher of two surveys that
  disagree. The other programs cannot show which is which;
  `./ty horizon --show --json` says where each point came from.
- **A row for every degree is not accuracy to a degree.** Each row is the
  highest thing within half a degree (a whole degree in the limits), rounded
  up to a tenth.
- **A top never seen** is written as blocked to the zenith. The first lines of
  each `.hrz` file count these, and the bearings nobody surveyed.
- **No file holds your location.** The shape of your garden's skyline is in
  it, so share it as you would a photograph of the garden.

### An example

![A made-up garden's skyline with the observing limit above it](examples/made-up-skyline/made-up-skyline.svg)

[A made-up garden's files](examples/made-up-skyline/) show the format before
you install anything. They came from a drawn panorama put through the steps
above, in a fresh clone on 22 December 2026: the heights came back a median
1° high, and the sides of walls up to 6° wide of the truth, always on the
blocked side. How true a real photograph comes out
has not been measured: it depends on the picture, the two marks and how
ragged the skyline is.

## From a security camera

The camera stands on a tripod where the telescope's open end would be. It
sweeps row by row up its tilt, taking a picture at each step until the
picture stops changing, which is the end of its travel.
[Hugin](https://hugin.sourceforge.io), the established panorama software,
finds each picture's direction and the lens's distortion from the overlaps
and makes one panorama; the highest thing in the way is then read off for
each bearing.

```bash
./ty skysweep probe                 # how far a second of pan and of tilt turns the view
./ty skysweep run                   # the sweep, the stitch and the skyline, set aside
./ty skysweep run --add FOLDER      # a second sweep, the camera leant back, stitched in with it
./ty skysweep use FILE --checked "what you saw"
./ty skysweep selftest              # the stitch and the angles on a made-up garden
```

**Nothing goes into use by itself.** A new skyline is set aside until a
person has looked at it and said what they saw. Where the camera saw
nothing, the skyline already in use is kept; where something rises above the
camera's reach, that bearing stays blocked all the way up.

What it does not settle:

- **North.** The heights are the camera's own; the compass bearing comes
  from matching the shape to the skyline already in use, so an error there
  carries over. A check against stars at night is still owed.
- **Things close by.** The author's house is about 2 m from the camera, and
  a second, tilted sweep did not line up with the first there. That stretch
  (290° through north to 35°) is an estimate, for the telescope to measure.
- One camera model, one garden.

The pictures show the garden, so they stay on the computer and out of the
repository; there is none on this page for that reason.

## Is it right? Asking a real night

```bash
./ty skylinecheck 2026-11-03
```

sets every frame of a night against the skyline: which were taken in the
clear, inside the safety margin, or below the line itself, and how many of
each were kept. Good frames from below the line say the skyline is too high
there. It changes nothing; the margin is the person's setting.

It matters. On 1 November 2026 a transit was planned from a spot with no
measured skyline, and the corner of the house took the whole of it. A
telescope survey of 3 November came out about 30° wrong along one side and
was set aside on the owner's word.

The frames can also say where something is in the way:

```bash
./ty skylinecheck 2026-11-03 --sightings
```

lists each place a target's stars went out and came back, beside the height
the skyline has there. Cloud passes the same way, so each is a place for the
next survey to look, never a new point by itself. No sighting has corrected
the skyline yet.

Evidence: [Validation](validation.md#current-conclusions). How the code uses
the skyline: [Architecture](architecture.md).
