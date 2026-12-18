# Roadmap

[README](../README.md) · [All docs](README.md) · [Validation](validation.md)

Next, on the sky (each is in [Validation](validation.md#current-conclusions)
as not yet done):

- Flats for the 183M in each filter, then a colour picture with the
  drift fix in, and a measured depth against the 183C.
- The filter focus offsets proved on the sky (with Ekos's own filter offsets since our
  focusing went to Ekos on 18 December 2026), so the narrowband filters can be used
  without "focus as is".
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

Later, for image quality, in this order: colour calibration from catalogue
stars (the plate solve already identifies them); gentle deconvolution, once
calibration and alignment are proven; sky-gradient removal frame by frame;
drizzle on the 183C's raw Bayer frames. None of these before a controlled comparison has shown what the current
pipeline gains on real data.

Later, if people ask for them:

- Raspberry Pi or other small computer strapped to the telescope.
- Controls on the web page, behind a login.
- Letting an agent request a move over MCP, carried out only after a person
  approves that exact move (designed in `docs/agents/safety.md`, not built).
- The MCP server moved onto the official MCP Python SDK, once MCP is a feature people
  rely on. Today's hand-written one speaks the protocol directly to avoid a dependency;
  the telescope logic stays in `agent.py` either way.
- The agent scenarios in `evals/` run with a real model in the loop.
- Guiding through the guide camera's ST4 lead: proven for 120 s subs (10 November 2026: 10 minutes on Vega at RMS 3.45", then round stars in 120 s Ha frames of the Eastern Veil); longer subs not yet ([Autoguiding](autoguiding.md)).

Already have an observatory that works? [The companion](companion.md) watches its night from the frames it saves and PHD2, and says what went wrong and why, without touching it.

Not planned: ASCOM's Windows-only COM interface (Alpaca reaches the same drivers: a mount, camera, focuser and filter wheel through Alpaca, and guiding by PHD2, are built and tried on simulators only, [Mounts](mounts.md), [Hardware](hardware.md)), mobile apps, a React front end, cloud services, Docker images, plugin systems, a sequencing language. Bigger
projects (NINA, KStars/Ekos) do those well; this one stays small, readable,
and aimed at ordinary SynScan gear.
