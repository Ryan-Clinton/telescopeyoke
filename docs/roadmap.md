# Roadmap

[README](../README.md) · [All docs](README.md) · [Validation](validation.md)

Next, on the sky (each is in [Validation](validation.md#current-conclusions)
as not yet done):

- Flats for the 183M in each filter, then a colour picture with the
  drift fix in, and a measured depth against the 183C.
- Filter focus offsets measured by Ekos and made readable here (nothing reads them
  yet), so the narrowband filters can be used without "focus as is".
- PHD2 guiding whole nights ([Autoguiding](autoguiding.md)).
- Ekos's autofocus through the camera handover proven on the sky: one `./focus.py --auto`
  round trip and one imaging run that refocuses (`docs/agents/owner-jobs.md`).
- A known nova recovered from this rig's own frames; a transit timed
  against its prediction, with `shoot.py --hold` on the real mount.
- A whole night ended by the runner alone: parked, told, flats taken.
- The click-and-tone focusing under real stars.
- A phone panorama tied to the compass and checked by the telescope;
  daytime Polaris again, now the axis is close to the pole.
- A night with mount and camera together on Windows.

## Handing work to established software

TelescopeYoke decides what to observe, keeps the limits and the records, and
runs the science. The question for each part of ours: building it today, would
we write it? Where the answer is no, it goes to the software made for it, and
our code for it is removed once the replacement has worked on this rig, so two
ways of doing a thing are never kept for good.

**Trying a replacement waits for nothing but the kit it needs**, and is done
indoors or on kept frames, never on a clear night. Only *switching the
night over* waits, for the proof named here.

| Part | Goes to | Can be tried now | Switched over when | Then removed |
|---|---|---|---|---|
| Guiding, focus | PHD2, Ekos | under way | whole nights guided; the focus handover proven | the native guider |
| Camera kept cold, exposures | INDI's driver, Ekos the only one to expose | bench check, then Ekos Capture indoors | the bench check passes and a whole night has run on it | `keeper.py`, the handover in `ekos.py`; `altair.py` last |
| An ordinary filter run | Ekos Capture | indoors, with the camera and wheel | guiding, focus and camera above are switched | the exposure, filter, refocus and dither code in `shoot.py`, `filters.py`, `refocus.py`, `sxwheel.py` |
| Polar alignment's measuring | Ekos's Polar Alignment Assistant | on INDI's simulators | it has aligned the real mount once, agreeing with a plate-solved check | the three-picture measuring in `polaralign.py` |
| Centring, meridian flips, limits | Ekos and EQMod, if the gaps below close | on INDI's simulators | every limit below is shown held | to be settled by the trial |
| Live stack, previews | Siril on the laptop | on kept frames | it keeps up with a night's frames | the live stack, `process.py` |
| Star brightness | Photutils | now, on kept frames | before Tabby's January windows | our aperture sums, `starwatch.py` first |
| Stacks for the science | CCDProc (calibrate, combine), reproject (line up) | on one kept field | the search runs on them, planted stars found as before | `restack.py`, the stacking in `stacking.py` |
| Image subtraction | STDPipe | with the stacks | the same trial | the subtraction in `difference.py` |

**The camera.** Ekos is tried as the only program that exposes: we load a
sequence, read the files it writes and watch INDI's figures, and never ask the
camera for a frame ourselves. INDI's simulated camera showed why (1.9.9, 19
December 2026): a second program's exposure silently replaced the first's, and
one program's disconnect closed the camera for all. Only if something needs a
frame Ekos cannot be asked for is there a case for code of ours. The sensor's
-5 °C floor and slow cooling stay ours: on 19 December the 183M's driver
turned the cooler on by itself as it connected and, with INDI's 1 °C a minute
ramp set, fell 2.7 °C in a minute. The bench check is
in [jobs owed](agents/owner-jobs.md#by-day-with-the-kit-indoors-or-out).

**Polar alignment** (the owner agreed this, 19 December 2026): replace the
measuring, keep the rest. Ekos takes and solves the three pictures, works out
the error, and follows it live as the bolts turn. TelescopeYoke makes the moves
between the pictures, through `mount.py` and its limits, and keeps what it has
learned: how far each bolt turn moves the axis, the turns made, the rig's
own instructions and the history. KStars 3.8's source has what this needs:
- "Manual slew", in which Ekos never moves the mount and waits to be told the
  move is done (`PolarAlignmentAssistant::rotatePAH`);
- none of it on D-Bus, but all of it in the protocol of Ekos's own remote
  app (EkosLive): `polar_start`, `polar_slew_done`, `polar_refresh`,
  `polar_stop`, and back from it `azError`, `altError`, and
  `updatedAZError`, `updatedALTError` as the bolts turn. KStars can be pointed
  at a server on the same computer for it.

To find out: whether a small local server is enough for KStars to sign in to;
whether our moves through EQMod and Ekos's view of the mount agree; and how
near the live figure is to a fresh measurement.

**The mount's limits**, ours against what exists. Ours stay until each is shown held.

| Ours (`mount.py`) | Ekos or EQMod |
|---|---|
| 20° least altitude | Ekos Mount's altitude limit; EQMod's horizon limits |
| The measured skyline | EQMod's horizon limits: a list of points that refuses a GoTo and stops a slew or tracking; ours could be written out to it |
| 7.5 h from the meridian, either side | Ekos's hour-angle limit stops tracking past the meridian; whether it refuses a GoTo is to be tried |
| 40° from the Sun | none found |
| The lock file; one command at a time; home recorded; pointing in doubt | none found |

So the limits on where the tube goes may move to EQMod, which holds them
whichever program asks. The Sun and the last row would need a check of ours
before a GoTo is passed on.

**Stacking.** New frames are stacked for pictures by Siril (`picture.py
--tonight`). A picture remade from kept data uses the stacks it has, and the
older of those are `restack.py`'s: used as they are, never made again. For the
science: brightness does not need a stack, as Photutils can measure each
calibrated frame; the nova search does, and gets it from CCDProc and reproject.
Nothing then needs `restack.py`.

**The science.** On the same frames Photutils showed, on 8 December, that
`starwatch.py --aperture`'s star widths were 1.5 times too large and that it had
taken noise for a star ([record](nights/2026-12-08/tabby-aperture-check.md)).
M31-P8's false candidates came from our subtraction's noise estimate. Choosing
targets, vetting, planted stars, depth and follow-up stay ours. Old results are
kept, and those a known fault touches are
[marked](tabby-flagship.md#which-brightness-measurements-stand).

**Left as it is.** Cloud movement: EXIM needs a registration, a licence and
local processing, so only if the present forecast proves not good enough. The
schedule, landmark tests and stream are this project's own.

Then:

- Someone other than the author running it. Reports from other SynScan
  mounts come before any new feature.
- Recordings from real nights for this page: a GoTo-and-centre run
  (`--record` and `replay.py` are ready for it) and a focusing session. The
  animation at the top is the demo.
- More of the cameras' quirks moved into `config.toml` as other cameras are tried.

Finished pictures follow Siril's own workflow ([Picture workflow](picture-workflow.md));
no picture processing of our own is planned.

Later, if people ask for them:

- Raspberry Pi or other small computer strapped to the telescope.
- Controls on the web page, behind a login.
- Letting an agent request a move over MCP, carried out only after a person
  approves that exact move (designed in `docs/agents/safety.md`, not built).
- The MCP server moved onto the official MCP Python SDK, once MCP is a feature people
  rely on. Today's hand-written one speaks the protocol directly to avoid a dependency;
  the telescope logic stays in `agent.py` either way.
- The agent scenarios in `evals/` run with a real model in the loop.

Already have an observatory that works? [The companion](companion.md) watches its night from the frames it saves and PHD2, and says what went wrong and why, without touching it.

Not planned: ASCOM's Windows-only COM interface (Alpaca reaches the same drivers: a mount, camera, focuser and filter wheel through Alpaca are built and tried on simulators only, [Mounts](mounts.md), [Hardware](hardware.md)), mobile apps, a React front end, cloud services, Docker images, plugin systems, a sequencing language. Bigger
projects (NINA, KStars/Ekos) do those well; this one stays small, readable,
and aimed at ordinary SynScan gear.
