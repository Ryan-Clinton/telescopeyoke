# What makes it different

[README](../README.md) · [All docs](README.md) · Guides: [First night](first-night.md) · [Setup](setup.md) · [Imaging](imaging.md) · [Calibration](calibration.md) · [Focus](focus.md) · Science: [Discovery](discovery.md) · [Results](results.md) · [Validation](validation.md) · [Data](data.md) · Developers: [Contributing](../CONTRIBUTING.md) · [Agents](agents/README.md)

Most telescope software assumes a mount that has been set up carefully.
This assumes it has not, and measures what is actually there. Each section
below says, in italics, how far it has been proven; the evidence is in
[Validation](validation.md).

**Rather say what you want than run software?** Talk to an ordinary Claude or ChatGPT chat: it takes a beginner through
the kit, sets up the evening, runs a night of several targets to the number of good frames you asked for, waits for gaps in the
cloud, changes the plan, finds a fault, and parks. The night is a schedule on the telescope's computer, so the chat can be
closed ([Operate your telescope from a chat](chat.md)). *Simulated: whole nights through real browser chats, 31 December
2026. The same is there for a real telescope, once permitted and armed at its computer; chats worked one step by step on 1 January 2027, and a plan left to run with the chat closed has yet to finish there.*

`./ty characterise` lists what a rig has had measured about itself so far
(the camera's real exposure, the pointing error on each side, the polar
error and how well it repeats, how the drift answers the motor, the skyline)
and the command for each thing it has not; in the application that is the
Rig knowledge screen, with a "Measure this" button on each line. Each of these
says how far it has been proven; [What has been proven](validation.md#what-has-been-proven-feature-by-feature) has the
table and [docs/validation.md](validation.md) the full account.

**Home position set by eye?** It photographs the sky, plate-solves where the
telescope really ended up, corrects, and repeats until the target is in the
middle. On its first real night an EQ3 that started about ten degrees out
centred M27 in three corrections: 107′ off, then 6′, then 1′
([the run is on the front page](../README.md#see-it-working)). And after a polar alignment it can
measure where home really is, from plate solves either side of the meridian,
drive there, and have you mark the joints, so that home is two marks lined
up from then on ([Calibrating a mount](calibration.md)). *Both are
proven under real stars: finding home took an EQ3 set 10.66° out by eye to
0.19° on the marks (17 October 2026).*

**Manual focuser?** Keep your hand on it and listen. Every frame, once it
has been measured, gives a click: your last turn has been seen. A tone
follows, higher the sharper the stars. It starts on quick binned frames,
moves by itself to many stars and then to the full sensor as focus nears,
tells you when you have passed the minimum, and says "Focus good. Hold" only
when the readings have come back and stayed on it
([Focusing by ear](focus.md)). *The star measurement has brought the
real telescope to focus; the click, tone and levels have run only on made-up
stars.* With a motor, Ekos focuses, the cooled camera kept cold: *two nights
under real stars (18 and 20 December 2026).*

**House and trees hiding half the garden?** It measures your skyline and
plans under it: targets behind the roof are not recommended, and a GoTo to
one is refused. A security camera on the telescope's spot can sweep the view
for Hugin to stitch, with no mount and no clear sky; or the telescope looks
for itself; or you give it a phone panorama. Each spot in the garden keeps
its own skyline ([Custom horizon files for N.I.N.A., KStars, Stellarium and Cartes du Ciel, measured automatically](skyline.md)). *The camera's sweep:
one garden, 21 December 2026, in use after the owner's check, the stretch by the
house an estimate. The telescope's own survey: by day, 28 bearings in 34
minutes, 17 October. A panorama tied to the compass: not yet proven.*

**Will it rain, and is it clear up there?** Met Office radar with a pySTEPS
nowcast and the IMPROVER blend say when rain is due; EUMETSAT's cloud mask
says where the cloud's edge is; a garden security camera maps the cloud in
its view star by star. Each is scored against what was then seen
([Astronomical weather monitoring and rain nowcasting](weather.md)). *In use since 18 December 2026. The
rain rule warned of all 26 showers in a seven-day replay, 16% of its warnings
false, but was chosen on those same showers; cloud arrival times are often
wrong.*

**Kept the same light for science and for pictures?** The nova patrol
searches each night's frames of M31 and M33 for anything new; the same
stacks then join every other night's in one Siril mosaic
([how](picture-workflow.md#every-night-as-one-picture)). *Both joined from
kept nights, 20 December 2026; the patrol handing over by itself has not been seen on
a real night.*

**Something new in the sky tonight?** It watches the public transient reports, picks out a young supernova on a near
galaxy, asks which surveys have measured it already, and the agent can break off the night's schedule to image it and then take
the schedule up again ([Target of Opportunity observations](discovery.md#target-of-opportunity-too-observations)). *Tried on a year of
past reports and rehearsed on the simulated rig, 22 December 2026; no transient followed under real stars yet.*

**Saw nothing: but would it have shown?** One star is measured frame by
frame with Photutils against fixed comparison stars, check stars kept apart
to say how good the night was. Then fades of known depth are planted in the
measured brightness of recorded runs (not in the pictures), to find the smallest that would have been noticed
([result](results.md#how-small-a-fade-would-be-seen-21-december-2026)).
*0.10 mag on Tabby's star; planted, not a real fade.*

**Setting up before dark?** An experimental mode looks for Polaris by day,
when nothing else near the pole would show. `polaris.py` checks whether the sky, the Sun
and the focus make it worth trying, searches round the home position, proves
a candidate is a star by tipping the tube and seeing it move as the sky
should, then turns the RA axis with the star in view to find where the axis
really points and which way to move each bolt. `landmark.py` remembers a
distant chimney or aerial from a night when the mount was aligned, and by day
turns back to it to recover the azimuth. *Experimental: the search has run
on the real mount three times and has not yet found Polaris, though it did
tell sensor blemishes from stars; the rest has run only on the simulated
mount.*

**Polar alignment still rough?** By night, three plate solves measure how
far the axis is from the pole and say which way to turn each adjuster: on
the real mount, six rounds took it from 3.3° to 0.1° (13 October 2026).
That is with the measurement corrected for the handset moving the Dec axis
during it; the figures from 6 October were wrong for that reason
([validation](validation.md#night-of-13-october-2026)). It says what to do
with your hands, with a drawing of each bolt: which to turn in, about how
far, or to turn the whole tripod and by how many centimetres at the feet;
and it learns what a turn of your mount's bolts does from what you tell it
you turned. Or leave it rough:
telescopeyoke works out the declination drift that error causes, predicts it
for any other part of the sky, and creeps the Dec motor against it as a
guider would, correcting part of the error at a time and never reversing the
motor for a small overshoot ([how](tracking.md)). *The measuring is
proven on the real mount. An earlier, cruder drift correction cancelled most
of the drift there; the model that predicts it across the sky has run only
on the simulated mount.*

**Mount says it moved?** That is not proof. On one real night the motors
stopped with no sound while the handset went on reporting every move as
made, and a survey stared at one tree for half an hour. Now a GoTo whose
correction changes nothing, a polar measurement whose plate solves come back
the same, and a survey whose pictures do not change all stop with "the mount
is not moving" instead of carrying on. *Written because it happened; tried
on made-up frames, and by day it only records what it sees, after its first
real frames nearly fooled it.*

**Mount guiding badly, and no clear night to find out why?** Point the
telescope at a small light on a building, or a wall by day, with tracking off.
It turns Dec in small counted moves, photographs the light after each, and
measures how much motion a reversal loses, whether the tube first goes the
wrong way, and when it catches; then you adjust one screw and run it again
([Testing a mount without clear skies](mount-diagnostics.md)). *Hardware: 56
runs on one EQ3 Pro, whose Dec backlash went from 539″ to 240″ at best and
327″ as left. It says what an adjustment changes, not which part is worn, and
guiding has not been shown to improve.*

**Tracking not good enough for long exposures?** It works out the longest
exposure the mount can hold, takes many short ones, checks each as it
arrives, re-centres when the target wanders, and stacks the good ones. The
live picture is never the last word: every raw frame is kept, and the quality
pass goes back over them afterwards to choose, weight and clip, so a better
method next month can remake last night's picture
([How a picture is made](imaging.md)). *Over 10,000 frames
kept on 30 nights to 20 December 2026; longer exposures need guiding, by PHD2, which
has guided one short run here.*

## Everything it does

```
OBSERVE   plan → schedule → GoTo and centre → focus → image → hold → park
MEASURE   pointing · polar error · true home · drift · focus · shutter · depth · precision
DISCOVER  patrol → subtract → vet → second look → follow night to night → report
RESEARCH  Kepler and TESS dips
OPERATE   cloud and rain · stopped runs · alerts by phone, lights and speaker
CONVERSE  an ordinary Claude or ChatGPT chat: set up → plan → image → change → park
REASON    JSON for every command · ty · MCP · skills and specialist agents
SHARE     status page · public live page · YouTube and Twitch broadcast with a presenter and chat
```

**Observe**

- 💬 **Operated through conversation, from an ordinary Claude or ChatGPT chat** ([how](chat.md)): from focus and polar bolts to a night's plan, faults and parking, with no coding agent; on a simulated telescope so far, a real one only answers
- 🌙 **Plans tonight's observing** ([the briefing](night-planner.md)): darkness, the Moon, what each programme still needs, and stars [another project asks for](research-requests.md); the agent weighs them and writes a briefing. `./ty tonight` gives a plain GO / MARGINAL / NO-GO
- 🤖 **Lets an AI agent run the night** ([how](ai-operated-night.md)): it watches the frames, extends, defers or drops a step, and hands over to a fresh session (Claude Code and ChatGPT's Codex have both run real nights)
- 🗓️ **Runs the whole night** (`schedule.py`): the agreed steps in order, not before their times; a failed step stops the rest and fetches you; at the end it parks the mount and tells you (done unattended, 4 November 2026)
- 🧭 **Plate-solves and centres GoTos automatically** (`goto M27 --solve`)
- 🔭 **Controls SynScan mounts** through the handset, with the handset's clock errors corrected
- 📷 **Captures and stacks images**: every raw frame kept, poor frames rejected, stars lined up to a fraction of a pixel, satellite trails clipped out, and the whole stack rebuilt from the raw frames afterwards
- 🎯 **Guides with PHD2**, dithers included, through INDI's EQMod (one short run under real stars)
- ❄️ **Runs a cooled mono camera and filter wheel**: cooled slowly once and held cold all night (`keeper.py`), several filters and targets in one cold session (`shoot.py --blocks`), finished pictures, colour or narrowband, made with Siril's standard workflow (`picture.py`)
- 🎯 **Holds a transit's target on the same pixels all night** (`shoot.py --hold`), learning how the mount answers first (simulator only so far)

**Measure** ([what makes it different](features.md))

- 📐 **Measures the polar alignment**, by night from three plate solves, and says which way to turn each adjuster; before dark from Polaris alone is experimental (not yet found by day)
- 🧮 **Makes the best of a rough polar alignment**: predicts the drift it causes anywhere in the sky and creeps a motor against it
- 🔊 **Focuses**: with a motor focuser through Ekos, or by ear with your hand on the knob: a click and a tone for every frame, and a few words at the turning points
- 📏 **Measures itself**: the true home, the pointing on each side, the camera's real shutter time and stripes, how deep each picture reaches (planted fake stars) and how precise its photometry is
- 🔧 **Tests a mount's drive with no stars** ([guide](mount-diagnostics.md)): lost motion, wrong-way and sideways movement at each reversal, before and after an adjustment
- 🎯 **Ranks targets for your actual sky**: altitude, moonlight, light pollution, and your own [skyline](skyline.md), measured by a security camera, a phone panorama or the telescope

**Discover** ([the discovery station](discovery.md))

- 🌌 **Patrols M31 and M33 for novae**: subtracts a reference, vets every candidate against catalogues, asteroids and a classifier trained on its own pictures, takes a second look, and follows candidates from night to night
- 🪐 **Measures exoplanet transits and variable stars**, with the verdict before any fitted number
- 🚨 **Follows new transients (Target of Opportunity)**: hourly reports, near galaxies, who has measured it already, and a night interrupted and resumed; not yet used on the sky
- 🔁 **Searches public survey alerts and its own old pictures again** as its methods improve, and prepares a report packet for a person to check and send

**Research without the telescope** ([archive](archive.md), [leads](research/README.md))

- 📉 **Searches Kepler's and TESS's light curves for stars like Tabby's** (`archive.py`), ruling out the spacecraft's own events and eclipsing binaries
- 🔎 **Looks into each lead by one fixed procedure** (`investigate.py`) against Gaia, SIMBAD and VSX, and says whether it is explained, an artefact or unexplained, and whether this telescope could watch it

**Operate** ([alerts](alerts.md))

- ☁️ **Checks cloud, rain, wind, dew and seeing**, from radar, satellite, forecast, a security camera and its own frames ([weather](weather.md))
- 📱 **Tells you what matters, by the right channel**: candidates and the end of the night on Telegram with the evidence; for hands now, every light in the house, a spoken sentence on a speaker, and your phone
- 💾 **Keeps a second copy** of every session on another computer, checked file by file (`backup.py`)
- 🛑 **Keeps the mount inside physical limits**, with a motion lock, the handset's state checked before each move, and moves checked against what the camera saw

**Reason** ([for programs and AI agents](agents/README.md))

- 🤖 **Built to be operated with an AI agent**: every command answers in one JSON shape, `ty` is one front door, the web API and MCP server are read-only, and skills and specialist agents hold the routines

**Share** ([streaming](streaming.md))

- 🏠 **Shows it all on a status page** you can watch from indoors, and a public live page with the place left out
- 📺 **Broadcasts the night live on YouTube and Twitch**: the stack building up, what the object is and why it matters, a presenter that explains the method, cards between targets, and chat commands that let viewers ask but not operate
- 🧪 **Has a complete pretend rig built in**: the demo runs the real centring, hand-focusing and imaging code against a simulated mount, camera and sky, and guides through PHD2's own simulator where PHD2 is installed; not Ekos's autofocus

Every script and what it does: [Commands](commands.md).

**Planned.** This is what `./ty serve` shows, to watch from indoors:
tonight's verdict and the targets worth pointing at, ranked for your sky.

![The status page: tonight's verdict, a live imaging run with its quality readings, the stacked picture, the best targets, the night's timeline and the state of the kit](dashboard.jpg)
