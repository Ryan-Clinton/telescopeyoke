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
runs the science. Taking frames, guiding, focusing and stacking go to the
software made for it, one responsibility at a time. Each step starts when the
one before has worked on this rig, and ends with our code for it removed, so
two ways of doing a thing are never kept for good. No clear night is spent on
what can be tried indoors.

| Step | Goes to | Starts when | Then removed |
|---|---|---|---|
| 1. Guiding and focus | PHD2, Ekos | under way | the native guider |
| 2. The 183M open all night | INDI's Altair driver | the bench check below passes | `keeper.py`, the handover in `ekos.py`; `altair.py` last |
| 3. An ordinary one-filter run | Ekos Capture, told by D-Bus | 1 and 2 have run whole nights | the exposure, filter, refocus and dither code in `shoot.py`, `filters.py`, `refocus.py`, `sxwheel.py` |
| 4. The live stack and previews | Siril on the laptop | 3, or sooner if the preview needs work | the live stack and `process.py` |
| 5. Star brightness | Photutils | the next Tabby measurement, before January's windows | our aperture sums, in `starwatch.py` first |
| 6. Image subtraction | STDPipe | the discovery pipeline is next worked on | the subtraction in `difference.py` |

**2, the camera.** INDI's own simulated camera (1.9.9, 19 December 2026) showed
that two programs can share it, and that it stays connected at its temperature
when one leaves. It also showed what INDI does not do:
- it does not take turns: a second program's exposure replaced the first's
  6 s one without a word, so only one may expose at a time, and something of
  ours must say which;
- one program's disconnect disconnects it for all, and the 183M's cooler stops
  when it is closed;
- its cooling ramp is off until set, and it has no -5 °C floor: ours stays.

`camera.py` already takes frames through INDI, but does not cool through it.
Ekos has had the 183M through this driver since 17 December, so it works; hours
of it, cold, have not been tried. The bench check is in
[jobs owed](agents/owner-jobs.md#by-day-with-the-kit-indoors-or-out).

**3, the run.** KStars 3.8.6 has the calls needed (load a sequence, start,
suspend, stop, progress). Ekos is not given the mount's moves: its centring and
meridian flips go to EQMod directly, past `Mount.may_move` and our limits, so
centring and flips stay with `mount.py`. The wheel needs INDI's `indi-sx`, not installed.

**4, stacking.** Finished pictures are already stacked from the raw frames by
Siril (`picture.py`), so `restack.py` makes none. It still chooses and stacks
the frames the nova patrols and variable stars are measured from, and stays
until 5 and 6 have something in its place. Siril's live stack does not judge
frames: ours would still say which go in. No kept data is stacked again.

**5 and 6, the science.** Each has a reason beyond fewer lines. Photutils, on the
same frames, showed on 8 December that `starwatch.py`'s star widths were 1.5
times too large and that it had taken noise for a star
([record](nights/2026-12-08/tabby-aperture-check.md)). M31-P8's false candidates
came from our subtraction's noise estimate. Choosing targets, vetting, planted
stars, depth and follow-up stay ours; past results stand as they are.

**Left as it is.** Polar alignment, until the owner has talked it over (19 December
2026). Cloud movement: EXIM needs a registration, a licence and local
processing, so only if the present forecast proves not good enough. The
schedule, skyline, landmark tests and stream are this project's own.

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
