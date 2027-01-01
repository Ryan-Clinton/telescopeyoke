# telescopeyoke 🔭

**Operate your telescope through conversation.** Say what you want from the night; TelescopeYoke gets the telescope ready,
plans it, takes the pictures, waits for cloud, changes the plan when you do, and parks. From an ordinary Claude or ChatGPT chat it has done this on a simulated telescope;
through a coding agent, on most of the author's real nights. Free and open source, for
Sky-Watcher SynScan GoTo mounts, on Ubuntu. Proven on one EQ3 Pro so far.

**[Operate it from Claude or ChatGPT](docs/chat.md) · [Try the demo](#quick-start) · [First night](docs/first-night.md) · [KStars/Ekos integration](https://ryanclinton.uk/projects/telescopeyoke/kstars-ekos-integration/) · [Why did my NINA night go wrong?](#analyse-a-night-you-already-have) · [Make a custom horizon file](#make-a-custom-horizon-for-your-own-software) · [Test a mount under cloud](#test-your-mount-without-clear-skies) · [Results](docs/results.md) · [All the docs](docs/README.md) · [Home page](https://ryanclinton.uk/projects/telescopeyoke/) · [Ask a question](https://github.com/Ryan-Clinton/telescopeyoke/discussions)**

| [![ChatGPT runs a full astrophotography night](docs/films/thumbnail-chatgpt.jpg)](https://youtu.be/MKL0fb5AXSA) | [![Claude hunts a star hidden in a galaxy](docs/films/thumbnail-claude.jpg)](https://youtu.be/dzYduzrytjI) |
|---|---|
| ▶ [ChatGPT runs a full astrophotography night](https://youtu.be/MKL0fb5AXSA) (4 min) | ▶ [Could Claude find a star hidden in a galaxy?](https://youtu.be/dzYduzrytjI) (4 min) |

## A night, from one conversation

"Andromeda until you've 140 good frames, then the Pleiades until you've 60, then park. If cloud comes over, sit it out. I'm going in, it's freezing."

[![An ordinary ChatGPT conversation beside the telescope's own record: tonight's plan is saved as M31 for 140 good frames, M45 for 60, then park, waiting through cloud](docs/films/pictures/chat-plan.jpg)](docs/films/pictures/chat-plan.jpg)

<table>
<tr><td width="64%"><a href="docs/films/pictures/targets.jpg"><img src="docs/films/pictures/targets.jpg" alt="Tonight&#39;s pick is M31, the Andromeda Galaxy, which climbs to 77 degrees; M33, the Triangulum Galaxy, is another good option"></a></td>
<td width="36%"><b>It says what is worth looking at</b><br><br>From where your telescope stands, tonight: how high each target gets, when, and what an hour on it would show.</td></tr>
<tr><td width="64%"><a href="docs/films/pictures/focus.jpg"><img src="docs/films/pictures/focus.jpg" alt="A graph of star size while the focus knob is turned: it starts at 2.8, drops below the aim of 2.0 and settles at 1.8"></a></td>
<td width="36%"><b>It talks you into focus</b><br><br>Turn the knob and it reads each number out loud. With a motor focuser, Ekos does it for you.</td></tr>
<tr><td width="64%"><a href="docs/films/pictures/bolts.jpg"><img src="docs/films/pictures/bolts.jpg" alt="Two drawings of the mount: loosen the right bolt and tighten the left by half a turn; loosen the front bolt and tighten the rear by half a turn"></a></td>
<td width="36%"><b>It tells you which bolt to turn</b><br><br>Which one, which way and how far, worked out from three pictures of the stars.</td></tr>
<tr><td width="64%"><a href="docs/films/pictures/polar.jpg"><img src="docs/films/pictures/polar.jpg" alt="Polar alignment before and after: 0.9 degrees too far east and 0.6 too high, down to 1.9 and 2.4 arcminutes"></a></td>
<td width="36%"><b>And measures it again</b><br><br>From most of a degree out to about two arcminutes, with half a turn on both pairs of bolts.</td></tr>
<tr><td width="64%"><a href="docs/films/pictures/cloud.jpg"><img src="docs/films/pictures/cloud.jpg" alt="A timeline: imaging, eight minutes waiting for a gap in the cloud, then on again. 146 good frames, 30 thrown away"></a></td>
<td width="36%"><b>It sits out the cloud</b><br><br>Every frame is judged. Spoiled ones are thrown away and do not count, and it goes on when the stars come back.</td></tr>
<tr><td width="64%"><a href="docs/films/pictures/change.jpg"><img src="docs/films/pictures/change.jpg" alt="The plan changed part way: M31 complete, M33 now next with 75 good frames, park still queued"></a></td>
<td width="36%"><b>Change your mind</b><br><br>"Change of plan: after Andromeda do Triangulum instead of the Pleiades." What is running carries on; the rest is swapped.</td></tr>
<tr><td width="64%"><a href="docs/films/pictures/night.jpg"><img src="docs/films/pictures/night.jpg" alt="Night complete, parked at 23:18: the Andromeda and Triangulum galaxies, with 146 of 140 and 80 of 75 good frames"></a></td>
<td width="36%"><b>And come back to this</b><br><br>Both targets done and the telescope parked. The night runs on the telescope&#39;s own computer, so the chat can be closed.</td></tr>
</table>

### Then do some science

A star was hidden in the galaxy M81, and Claude was asked to look for anything new.

<table>
<tr><td width="64%"><a href="docs/films/pictures/map.jpg"><img src="docs/films/pictures/map.jpg" alt="The galaxy M81 with 119 ringed spots where something changed; one, at magnitude 13.5, stands out"></a></td>
<td width="36%"><b>It searches</b><br><br>119 places looked different. It put 106 down to leftovers of the subtraction, and found one that was too bright to be.</td></tr>
<tr><td width="64%"><a href="docs/films/pictures/pair.jpg"><img src="docs/films/pictures/pair.jpg" alt="The same patch of M81 twice: at 21:10 an empty ring, at 21:56 a star in it"></a></td>
<td width="36%"><b>It compares</b><br><br>There in one run and missing from an earlier one, so it took that run again to check.</td></tr>
<tr><td width="64%"><a href="docs/films/pictures/light.jpg"><img src="docs/films/pictures/light.jpg" alt="Brightness of the star over 317 frames, steady near magnitude 13.6, above a steady comparison star"></a></td>
<td width="36%"><b>It measures</b><br><br>317 good frames against 20 comparison stars, one of them plotted beside it to keep the figures honest.</td></tr>
<tr><td width="64%"><a href="docs/films/pictures/guide.jpg"><img src="docs/films/pictures/guide.jpg" alt="Guiding in right ascension and declination over 30 minutes, with a scatter plot: 0.6 arcseconds total RMS"></a></td>
<td width="36%"><b>It shows its working</b><br><br>Every settled reading of PHD2&#39;s guiding. And its verdict on the star: "promising, not proven".</td></tr>
</table>

*From the two films: real chats, edited, on the telescope simulator. The Andromeda and Triangulum pictures are the author's own, through the 150P:*

| ![The Andromeda Galaxy, M31](docs/films/pictures/m31.jpg) | ![The Triangulum Galaxy, M33](docs/films/pictures/m33.jpg) |
|---|---|
| M31, 6 October 2026, 146 frames of 15 s | M33, 2 November 2026, 80 frames of 16 s |

**[What to ask, and how to connect your own chat](docs/chat.md)**

## Two ways to run it

| | An ordinary Claude or ChatGPT chat | A coding agent |
|---|---|---|
| Where you talk | in a browser | Claude Code or Codex, on the laptop at the telescope |
| Best for | someone who wants to observe, not to run software | the whole kit, and changing how it works |
| How far proven | whole nights on a **simulated** telescope; on **real** kit indoors, one has set up the cameras and turned the filter wheel. None has moved a real mount yet | most of the author's **real** nights since October |
| Can you use it today | the demo, through a relay you run yourself | yes |
| Start | [Operate it from a chat](docs/chat.md) | [With an AI agent](#with-an-ai-agent) |

**The conversation directs; the observatory does the work.** The night is a schedule on the telescope's own computer: close the
chat and it carries on, and parks. Ordinary code, not the AI, decides what may move. No AI is needed at all: a person
types the same commands.

Whole chats, word for word: [cloud waited out](docs/conversations/chat/chat-waits-for-cloud.png) ·
[a fault found and the plan changed](docs/conversations/chat/chat-finds-the-fault.png) ·
[the evening's setup, bolt by bolt](docs/conversations/chat/chat-turns-the-bolts.png) ·
[a pause, then calling it a night](docs/conversations/chat/chat-changes-its-plan.png) ·
[what has been shown, capability by capability](docs/chat.md#what-has-been-shown)

## How it fits together

![Three ways in: an ordinary Claude or ChatGPT chat in a browser, through a relay and a permission given at home; a coding agent on the laptop; and a person typing. All reach TelescopeYoke, which also reads the sky and weather, holds the schedule, limits every move, judges frames and does the science. It works KStars/Ekos and PHD2, then INDI's drivers, then the mount, camera, focuser and filter wheel. Finished frames go to science and to Siril for pictures](docs/how-it-fits-together.png)

**It is not another KStars: it is the layer above it.** TelescopeYoke decides what
to observe and why, judges every frame, changes the plan and does the science. The
equipment belongs to established software: KStars/Ekos, INDI and PHD2 run the
telescope, and Siril makes the pictures. What they lack is written in their own code
and [offered to them](#kstars-and-indi): INDI took the first two changes on 29 December 2026.

*The shape it is moving to. On the telescope today Ekos focuses and PHD2 guides, through INDI, and Siril makes the
pictures. Ekos took a real night's frames on 31 December, TelescopeYoke's own code in charge; its Scheduler has not run a real night yet:
[how far the move has got](#moving-the-night-to-ekos).*

**[What exactly is built on KStars, INDI and PHD2](https://ryanclinton.uk/projects/telescopeyoke/kstars-ekos-integration/)** · [job by job](#built-on-established-software) · [run the simulator nights yourself](#ekos-on-simulators)

TelescopeYoke takes a GoTo mount many amateur astronomers already own and
adds what much bigger systems do. A home position set by eye, a rough polar
alignment, a garden with a house in the way: each is **measured instead of
assumed**, then corrected or planned around.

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

## On the real telescope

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

<a id="kstars-and-indi"></a>

## Contributing back to KStars and INDI

Where those programs lack something this telescope needed, it is written in
their code, to their rules, tested here, and offered when it is ready. As of 1 January 2027. **Nothing here is in a released
KStars or INDI yet**, the merged changes included.

| What | For | Where it stands |
|---|---|---|
| A mount stopped during a guide pulse stays stopped | INDI's EQMod | **merged 29 December**, [1455](https://github.com/indilib/indi-3rdparty/pull/1455) |
| EQMod's own tests wait for the setting they read | INDI's EQMod | **merged 29 December**, [1456](https://github.com/indilib/indi-3rdparty/pull/1456) |
| A guide pulse replaced by a second one, or left by a disconnection, is ended | INDI's EQMod | [1460](https://github.com/indilib/indi-3rdparty/pull/1460), waiting for review; passed on the mount |
| Polar error and star size said aloud, for aligning and focusing by hand | KStars | [1935](https://invent.kde.org/education/kstars/-/merge_requests/1935) and [its manual page](https://invent.kde.org/documentation/kstars-docs-kde-org/-/merge_requests/38), waiting for review; used on the telescope |

Written and being tested, **not sent yet**:

| What | For | What it has shown |
|---|---|---|
| A device lost while the Scheduler runs is connected again | KStars | simulators: camera and focuser back in seconds, 7 frames of 7, where KStars had not connected the camera in two minutes. On the real camera, indoors: back in 5 s after a disconnection, its list finished |
| True Home: the mount's home found from the stars and set | KStars | passed its four runs on the sky; not with KStars yet |
| "This is home" button | INDI's EQMod | tried on the mount |
| A camera's cooler started gently and taken down in even steps, and a failed reading not taken for 0 °C | INDI's Altair driver and INDI itself | on the real camera: gentle cold starts, and two hours at -5 °C with Ekos taking 120 one-minute frames (within 0.4 °C in each; up to 0.6 °C out between and just after them). A warm start after a loss had plunged: [the cause is found](docs/development/cooler-plunge.md), and on the final driver every start has been gentle, one with 31% of the power kept and one after a real loss. A fault of our own in it is mended, but the start that showed it has not come again to prove that |
| A filter wheel that loses its USB power found again, on the filter it was on | INDI's Starlight Xpress driver | on the real wheel: three power cuts of three, by itself after 8 s; after 30 s it says it is gone, so that it can be connected again ([record](docs/nights/2026-12-30/wheel-power-cut-8ab152b.json)) |
| Frames that say their readout speed and set temperature, so darks can be matched | INDI's Altair driver | in all 40 good cold frames of two real runs, 30 December |
| The mount's limits, by hour angle and distance from the Sun, whichever program moves it | INDI | held on the real mount, indoors, 1 January 2027; INDI is to be asked first whether it belongs there |
| Autofocus that waits for cloud to pass, and frames without stars taken again | KStars | simulators |
| Polar alignment not misled by the mount's own creep | KStars | simulated |
| Faults of KStars's own: the southern correction triangle, a correction that never times out, and a stop that polar alignment goes on past | KStars | mended; tested on simulators |
| The Inbuilt alignment plugin sending a GoTo the wrong way | INDI | mended; on the real mount, indoors, 1 January 2027: each axis within 0.01° of what was due |
| Which polar bolt to turn, and how far, learned from the mount | KStars | [on hold](docs/development/learned-bolts-handover.md) until the night's work has moved to Ekos |

**On real equipment, on film:**

| Film | What it shows | The change |
|---|---|---|
| [Polar aligning by ear](https://youtu.be/p2TGYgYq55w) | 6.1' out to 0.5', by Ekos's own figure; our own two checks after it, 0.3' and 0.3', then 1.5' and 0.2' | [KStars 1935](https://invent.kde.org/education/kstars/-/merge_requests/1935) · [figures and limits](docs/results.md#focus-and-polar-alignment-by-ear-28-december-2026) |
| [Focusing by ear](https://youtu.be/vDUNKJdxB9c) | star size (HFR) 28 down to 2.7, the knob turned by hand | the same request and record |
| [Told to stop, the motor starts again](https://youtu.be/GeO_vk3t9R8) (sound) | the fault, and the same test with it mended | [INDI 1455](https://github.com/indilib/indi-3rdparty/pull/1455), merged · [test C4](docs/development/ekos-sky-test.md) |
| ["This is home"](https://youtu.be/KvZlCx4VVfI), and [its leads pulled out](https://youtu.be/ju8cFz9dDsk) | the button on a real EQ3 | not sent yet |

[Where each piece for KStars stands](docs/development/offering-to-kstars.md#where-each-piece-stands) ·
[for INDI](docs/development/offering-to-indi.md) ·
[what is still to be tested](docs/development/ekos-sky-test.md)

<a id="what-it-has-done"></a>

## What makes it different

Each is marked with how far it has been proven: **sky** (under real stars),
**hardware** (on the real equipment, by day), **partly**, or **simulated**.

- **You operate it by talking to it, from an ordinary Claude or ChatGPT chat**, with no
  coding agent. Say the scope is out, and it has the focus checked, tells you
  which bolt to turn and how far, runs the night you asked for, finds out why the
  frames stopped, changes the plan and parks. [How](docs/chat.md).
  *Simulated: whole nights by both, 31 December. On a real telescope, 1 January
  2027: each worked the author's, targets centred and guided pictures taken; a plan left to run with the chat closed failed.*
- **A coding agent runs the night, beyond answering questions.** You agree the objective;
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

![TelescopeYoke's scientific objectives, sky monitoring, choice of targets and judging of frames go through one Ekos interface, ekos.py, over D-Bus, to KStars/Ekos's Scheduler, Capture, Focus, and Align and Mount. The Scheduler runs the others and PHD2. Capture's finished FITS frames go back to be judged](docs/telescopeyoke-and-ekos.png)

*TelescopeYoke says what is wanted and judges what comes; Ekos does the observing. Built; run whole on simulators only.*

<a id="moving-the-night-to-ekos"></a>

**Moving the night to Ekos**, as of 1 January 2027. **Ekos has taken a real night's frames; its Scheduler has not run a real night.**

| Step | Where it stands |
|---|---|
| 1. [One way into Ekos](docs/architecture.md#the-way-into-ekos) for every script, `ekos.py` | done; in use on the telescope for focus ([first, 29 December](docs/results.md#ekos-focuses-through-its-one-way-in-29-december-2026)) and, on 31 December, for the frames |
| 2. INDI holds the cooled camera all night | being tested indoors: 120 one-minute frames of 120 by Ekos at -5 °C; [lost on purpose](docs/development/cooler-plunge.md#the-three-hour-run-c9-every-go-what-failed-was-not-always-the-camera), it got cold again and Ekos finished its lists (30 December). Then 75 minutes held cold on Ekos, five darks taken and slowly warmed. Outside, about an hour at -5 °C. A whole cold night is next |
| 3. The mount's limits held for every program | written as a change to INDI's telescope class, not sent; held on the real mount, indoors, 1 January 2027 |
| 4. [Ekos Capture](docs/roadmap.md#ekos-capture-on-simulators) takes the frames | under the stars, 31 December, our own run in charge: guided, dithered frames and filter changes; [pictures after the tube changed sides failed, four tries](docs/nights/2026-12-31/ekos-imaging.md). Simulators: a whole pretend night by Ekos, darks and flats included; and our own imaging run on its frames, guided and dithered, with filter offsets, refocusing, a drift put right and the meridian crossed |
| 5. [Ekos's Scheduler](docs/roadmap.md#ekos-scheduler-on-simulators) runs the targets | simulators: a better target breaking in, cloud waited out, a lost camera, KStars killed and the night taken up again. Short lists on the real camera, indoors |
| 6. A whole real night | not yet ([what has to be shown first](docs/development/ekos-sky-test.md)) |
| 7. Our own code for it removed | our guider and autofocus are gone; the rest after step 6 |

**Job by job.** A real night is still run by TelescopeYoke's own
code (`shoot.py`, `schedule.py`), on Ekos's frames or its own. How far Ekos has got with each job, on the
telescope and on simulators:

| Job | How far Ekos has got here |
|---|---|
| Slewing and centring | *Partly:* one target centred on the sky, a short slew (26 December); not yet how a night does it |
| Polar alignment | *Partly:* the mount aligned by Ekos's figures on 28 December, two checks by our own plate solving within 1.5'; one night |
| Exposures ([`ekoscapture.py`](scripts/ekoscapture.py)) | *Simulated:* [a pretend night](docs/roadmap.md#ekos-capture-on-simulators) with Ekos the only one to ask for a picture, spoilt frames taken again, darks, bias and flats included; and our own run (`shoot.py`) on its frames, guided, refocused and across the meridian. *Hardware:* indoors, 120 one-minute frames of 120 with the camera at -5 °C (29 December); not under the sky |
| Filter changes, dithers and a refocus in a sequence | *Simulated*, in the same night |
| Holding the cooled camera all session | *Partly, indoors:* two hours at -5 °C with Ekos taking the frames; cold again after being [lost on purpose](docs/development/cooler-plunge.md); the final driver passed that too, 30 December. So did 75 minutes held cold, darks taken and slowly warmed. A whole night is still to be shown. Until then TelescopeYoke cools the camera and lends it to Ekos to focus |
| Meridian flips | *Simulated* |
| Running the imaging steps (Ekos's Scheduler, [`ekosscheduler.py`](scripts/ekosscheduler.py)) | *Simulated:* [pretend nights](docs/roadmap.md#ekos-scheduler-on-simulators) of up to three targets and two filters, with an interruption, cloud and a KStars restart. It waits for the rows above before a real night |
| The mount's limits, held whichever program moves it | *Simulated:* the hour angle and the distance from the Sun, by a change of ours to INDI; not on the mount yet, so Ekos is not given it for a night. [Limit by limit](docs/roadmap.md#handing-work-to-established-software) |

<a id="ekos-on-simulators"></a>

**Run it yourself**, with KStars, INDI and PHD2 installed, on their simulators, in a network of their own that no real device is on
([what each showed](docs/roadmap.md#ekos-capture-on-simulators)):

```bash
./ty ekoscapture night                    # a pretend night: every picture asked of Ekos
./ty ekosscheduler sim --part science     # targets and filters, a better one breaking in; also cloud, faults
./ty ekosshoot --part guided              # one imaging run on Ekos's frames; also filters, refocus, drift, meridian
```

Our code for each is removed once Ekos has done the job on this telescope, as
our own guider and autofocus were.

What is its own: deciding what to observe, the safety limits, the records,
the measuring of the rig, and the search for new objects.
[What goes to whom, and why](docs/roadmap.md#handing-work-to-established-software) ·
[the design, now and intended](docs/architecture.md#the-shape-of-it-today).

<a id="quick-start"></a>

## Try it

### The demo: no telescope, nothing that can move

![A minute and a half of the demo: tonight's report, a target picked, a GoTo shown as a plan and then centred by plate solving, focusing, and an imaging run with cloud coming over](docs/tour.gif)

*The built-in demo, recorded by `./ty tour`. Not mocked-up screens: the real
centring, hand-focusing and stacking code runs against a pretend mount,
camera and sky. This recording is older than the
[guided demo](#try-it), and is not a real night.*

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
unpack it, and double-click **`try-demo.cmd`**. The code since that release
fetches Python itself if you say yes. On a clean Windows 11 `install.ps1` has
run to its end (31 December 2026) and the camera has taken frames indoors;
the application's window, its Welcome screen and its Settings have been used there
(1 January 2027), and `try-demo.cmd` opened the demo.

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

**With an ordinary Claude or ChatGPT chat**, in a browser, no coding agent: [the whole way, in five steps](docs/setup.md#the-whole-way-with-an-ordinary-chat).
It works the demo's telescope through a whole evening, and has worked a real one step by step for an hour on 1 January 2027 (pointing, guided pictures, focus, true home); a plan left to run with the chat closed has yet to finish on it.
It needs a relay on a web server: the one running is the author's, and nobody else can sign up to it yet.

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
Ubuntu 26.04. On Windows 11 the demo, camera frames, the filter wheel, plate
solving and the rain radar have worked, and it has run short plans and a person's own
sequence through N.I.N.A. on simulated equipment; no real mount has been driven there. EQ5, HEQ5, EQ6 and others:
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
  altitude is above -1°. A move whose way there passes within 20° of it is refused too, except one going home. This does not replace your own responsibility for moving it safely.
- Creating a file called `MOTION_LOCKED` in this folder blocks all movement.
- `mount.py` will not go below 20° altitude or more than 6 hours from the
  meridian, or as far as you have measured to be clear of your tripod, 7.5 at most.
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

**Operated from an ordinary chat:** whole nights, on a simulated telescope only
([what has and has not been shown](docs/chat.md#what-has-been-shown)).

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
