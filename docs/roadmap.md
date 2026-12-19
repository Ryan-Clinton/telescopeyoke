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
