# Automated telescope horizon mapping using cameras and Hugin

[README](../README.md) · [All docs](README.md) · Guides: [First night](first-night.md) · [Setup](setup.md) · [Imaging](imaging.md) · [Calibration](calibration.md) · [Focus](focus.md) · Science: [Discovery](discovery.md) · [Results](results.md) · [Validation](validation.md) · [Data](data.md) · Developers: [Contributing](../CONTRIBUTING.md) · [Agents](agents/README.md)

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
| A phone panorama (`panorama.py`) | a phone, and two known bearings | the line found in real panoramas; never yet tied to the compass |
| Dragging the points by hand | the application | |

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

## In other programs

```bash
./ty skylineexport                  # or --to FOLDER
```

writes the skyline in use as files for software you already have:

| File | For | What it holds |
|---|---|---|
| `skyline-limits.hrz` | N.I.N.A., KStars 3.7.4 or later, Cartes du Ciel | how low this planner would go: the margin, each point's doubt, blocked directions and the lowest altitude included |
| `skyline-measured.hrz` | the same three | what is in the way, as measured, nothing added |
| `skyline-stellarium.zip` | Stellarium | the measured line as a landscape to install |

A bearing whose top was never seen is written as blocked to the zenith. The
files do not name the site. They follow the rules in each program's own
source code (22 December 2026) and have not yet been loaded in any of them:
a report from someone who does is welcome.

`./ty horizon --show --json` gives the points themselves, with where each
came from.

Evidence: [Validation](validation.md#current-conclusions). How the code uses
the skyline: [Architecture](architecture.md).
