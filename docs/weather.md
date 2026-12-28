# Astronomical weather monitoring and rain nowcasting

[README](../README.md) · [All docs](README.md) · Guides: [First night](first-night.md) · [Setup](setup.md) · [Imaging](imaging.md) · [Calibration](calibration.md) · [Focus](focus.md) · Science: [Discovery](discovery.md) · [Results](results.md) · [Validation](validation.md) · [Data](data.md) · Developers: [Contributing](../CONTRIBUTING.md) · [Agents](agents/README.md)

Two questions matter to a telescope standing in a garden: is rain coming,
and is it clear where the telescope is looking? TelescopeYoke answers them
from finished national products and its own cameras, says which source said
what, and scores itself against what was then seen.

**A prediction here is a guide, not a promise.** The arrival times of cloud
have often been wrong, and nothing on this page should be the only thing
between rain and a telescope.

## Rain

| Source | What it gives | Seen here |
|---|---|---|
| Met Office radar composite, 1 km | where rain is falling now | every 15 minutes, about 5 minutes late |
| [pySTEPS](https://pysteps.github.io) nowcast on that radar | where it will be in the next hour or two | run on each new picture |
| Met Office IMPROVER blend | the chance of rain, hour by hour | the site's nearest point is 0.6 km away |

`./ty rain` warns when the radar has rain over the site, or the nowcast has
it there within 45 minutes, or the blend gives 60% or more in that time. A
missing or old radar picture is "unknown", never "dry", and never clears a
warning ([each state](alerts.md#what-the-rain-watch-decides)). The warning
goes to the lights, a speaker and the phone ([Alerts](alerts.md)).

**How well it warns.** Replayed over seven days in December 2026 with 26
showers:

| Rule | Showers warned of | Median warning | Warnings that were false |
|---|---|---|---|
| nowcast alone | 23 of 26 | 40 min | 14% |
| nowcast, or the blend at 60% (in use) | 26 of 26 | 55 min | 16% |

The rule was chosen on those same showers, and what "rained" meant was the
same radar the nowcast is made from. So this is not independent evidence.
Two rain gauges 15 to 18 km away had rain within half an hour of 14 of the 26,
which shows only that the radar was not inventing showers.

**The first scored day**, 21 December 2026, was showery. Of the 58 forecasts of
when rain would arrive that could be judged, 23 were on time, 28 early or late,
4 false alarms and 3 missed the rain. They are not independent (several were
made for each shower), and it is one day. This judges the arrival time, a
harder question than whether a warning was right.

## Cloud

- **From above:** EUMETSAT's operational cloud mask from Meteosat's MTG
  satellite, each scan available about 7 to 8 minutes after it ends.
  `./ty clouds --approach` reads the site, the nearest clear sky and the
  edge of the cloud from it. Against the telescope's camera on kept nights it
  was right on 16 of 27 looks, the same as the thresholds of our own it
  replaced: a satellite pixel is not the telescope's line of sight.
- **From the telescope:** the light of the stars in each imaging frame. This
  is what "clouded out" and "cleared" mean here.

### The security camera, star by star

One picture from a garden security camera shows hardly a star; two dozen
averaged show them to about magnitude 4.5. Once `skycam.py` knows where the
camera points, every catalogue star has its place in the picture: a star
that is there is a clear line of sight, one that is missing is cloud. That
maps patchy cloud in the camera's own view, not the whole sky.

How it works: 24 stills over about 35 seconds, the camera's fixed bright
pixels taken out by their staying put while the sky turns, each still turned
with the sky before they are added, and each catalogue star's brightness set
against what a clear sky gives at its height. `./ty skycam calibrate` finds
where the camera points, once, from a clear sky; `./ty skycam watch` then
says clear, patchy (and which parts) or cloud every five minutes.

It followed cloud on 20 and 26-27 December 2026
([Validation](validation.md)), and when a step of the schedule fails its
"cloud" is believed before the satellite's word. It has not been compared
with the telescope's frames over a night. Its limits:

- a star can be missing for want of a clean lens, not only for cloud: dew, a
  crack or glare look the same to it;
- it knows nothing outside its own view, and gives no warning of rain;
- moving the camera means calibrating it again;
- one camera has been tried, a Reolink that pans and tilts.

Finding cloud by missing stars is not new. For a camera kept for the sky, or
another make of network camera,
[indi-allsky](https://github.com/aaronwmorris/indi-allsky) counts stars and
stacks, and its guide has a Reolink example;
[AllClear](https://github.com/zgazak/allclear) maps cloud star by star from an
all-sky picture, JPEGs included. Tried on this camera's own pictures,
indi-allsky's star count told cloud from stars, but not clear from broken cloud;
neither found where the camera points, and AllClear's map called cloud clear
([The comparison](development/skycam-comparison.md)).

## Scoring itself

`./ty clouds --scores` sets each forecast and each sky reading against what
the cameras then saw, by one star rule, and says "unjudged" when nobody was
looking. `--keep` keeps a night's scores with the commit of the code that
made them, so that a change in the scoring is never taken for a change in
the weather.

## What it needs

`./install.sh --weather`, and a free EUMETSAT account for the cloud mask
([Setup](setup.md#rain-and-cloud)). Tried on Ubuntu only. **The radar and
the blend cover the UK only**; the satellite covers Europe and Africa.
Without all this the planner still has Open-Meteo's ordinary forecast, and
`./ty rain` answers "not known".

The full trial, product by product, with what was rejected and why:
[Weather evaluation](development/weather-evaluation.md).
