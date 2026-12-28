# Looking for bugs in other people's astronomy software

For the main session and for `astro-bug-hunter`, which reads the second part.

## The main session's part

**Before.** Everything goes in one folder under `cache/upstream-hunt/` (ignored
by git, and the only place the agent can read):

- the source at a named commit, and the base classes or library it stands on;
- the vendor SDK's header, which is often its only documentation;
- `history.txt`: the component's log with the full messages
  (`git log -60 -- PATH`). A message often says what was tried and did not
  prove true;
- `reports/`: the open **and closed** issues and pull requests that name the
  component, with their comments;
- in the request: the component, the versions, the platform, and the hardware
  here that could prove a finding. Check that hardware is really opened by that
  software first.

**A big program** is not one hunt. List its files, rank them by how likely a
fault is and what it would cost a night (hardware, threads, times, what is
written to disk; old code that nobody has looked at counts as likely), and give
each run one area, from the top. A second run of the same area finds different
things: worth it for the ones that matter, not for all.

**After.** The report is a set of leads. For each one:

1. A fresh agent that has not seen the hunt gets the finding and the source, and
   is asked whether it is real and whether it matters, and to say what would
   make it false. Then read the lines yourself, and look for it upstream again,
   by its symptom.
2. Anything marked PRIVATE goes only to the project's private channel (its
   `SECURITY.md`), on the owner's go. This repository is public: it is not
   written in a commit, a doc, an issue, the site or a shared log.
3. Reproduce it: a fake device, a stub of the SDK, the simulators, or a
   picture with known values. Then the real device where it depends on one.
   Say which of these was done; "read" is not "reproduced". Memory and thread
   faults are run under AddressSanitizer or ThreadSanitizer, which settle them;
   an ordinary fault needs a test that says what should have happened.
4. The owner chooses what is taken further. What a project expects of a fix is in
   [offering-to-indi.md](../development/offering-to-indi.md) and
   [offering-to-kstars.md](../development/offering-to-kstars.md).

Findings stay in `cache/upstream-hunt/` until they are reported.

The ranking, one area to a run, the second agent and running the code to settle
it are Anthropic's published way of working for security bugs
(<https://www.anthropic.com/research/mythos-preview>, 7 April 2026). Theirs took
hundreds to a thousand runs a project with a model that is not generally
available, so its results are not to be expected here.

**Checking the agent.** Give it a component as it was just before a fix, with
nothing later than that in the folder, and see whether it finds what was fixed;
then the same component after the fix. The results are at the end of this page.

## Faults this software really has

### Devices and drivers

- **Done too early.** Parked, homed or in position reported when the command
  is accepted, not when the device has arrived. A roof may close on it.
- **One action breaks another.** A guide pulse, goto, homing or track change
  during a park; a stop meant for one axis that stops both; a pulse's timer
  cancelled or ending something it no longer owns.
- **The driver's memory differs from the device.** A request skipped because
  a cached value already matches; state kept over a reconnect; a setting shown
  but never sent, or sent before a mode change that resets it.
- **Failure shown as success.** A return code ignored; a property set Ok
  whatever happened, or left Busy or in Alert for good.
- **Recovery.** After one failed read or frame, does everything that was
  going on go on? Are retries and resets limited? Is every setting sent again
  after a reopen?
- **Abort and timeout.** A flag, timer or thread left behind; a late result
  taken for the next request's.
- **Serial and network.** A stale reply read as the new one; a flush that
  drops a command not yet sent; short reads; a device gone half way.
- **Threads and lifetime.** An object used after it is deleted, a callback
  that outlives it, a thread that waits for itself, a driver that blocks its
  only loop, a value shared without a lock, locks taken in two orders.
- **Buffers.** Size, binning, depth or subframe changed with a frame in
  flight; a size worked out one way and delivered another; an index of -1 from
  a switch with nothing on; an index used where a value is meant.
- **Connecting or loading settings acts.** Anything that moves, powers or
  cools without being asked.
- **Models and platforms.** Two identical devices; a model without the
  feature; "unsupported" or 0 taken as real; `char` signed on x86 and
  unsigned on ARM; an SDK whose behaviour changed between versions.

### Data that is wrong and looks right

What is saved must be the pixels taken and the conditions they were taken in.

- **Time.** DATE-OBS at the start, middle or end of the exposure, and which one
  is claimed; download time included; local time written as UTC; the clock set
  part way through.
- **Exposure, gain, offset, temperature, filter** in the header taken from the
  request and not from the camera, or from after the exposure.
- **Scale.** Pixel size against binning and reduced resolutions; focal length;
  binning counted twice or not at all.
- **Pixels.** Row length and padding; reference columns; signed against
  unsigned (BZERO); byte order; bit depth stretched or not; saturation level;
  clipping at zero.
- **Colour.** Bayer pattern after a flip, an odd offset or a subframe; row
  order top-down or bottom-up.
- **Sky position.** WCS after a flip, crop or bin; the reference pixel off by
  one or a half (FITS counts from 1); rotation sense.
- **Calibration and stacking.** Darks or flats matched on the wrong gain,
  offset, temperature or binning; weights and rejection that favour bad
  frames; precision lost in stored statistics; saturated stars measured.
- **A plausible answer that is wrong.** A focus curve accepted with its lowest
  point outside what was measured; a plate solve far from the target; a fit
  with too few stars.

### The arithmetic of the sky

- RA, hour angle, azimuth and position angle over their wrap; averages and
  differences over it.
- The pole, the zenith and anything divided by cos(dec) or cos(alt).
- The southern hemisphere; west and east of pier; the sign of longitude.
- Degrees, hours, radians, arcseconds; a sidereal against a solar second.
- J2000, of date, apparent; refraction applied twice or not at all; geocentric
  against from here, for the Moon most of all; proper motion.
- UTC, UT1, TT and local; Julian date against modified; day boundaries.
- A transformation is checked against an independent number (the IAU's SOFA
  routines, or a published example), not by whether it looks right.

### Guiding

- Calibration kept after the binning, camera angle, focal length or pier side
  changed; which mounts reverse Dec after a flip; Dec scaled into the RA rate.
- Backlash corrected in both the guider and the driver.
- The pulse over taken for the mount settled; guiding lost during a dither
  and never taken up again.

### Schedules and observatories

- A night that crosses midnight, a clock change, a target that never sets or
  never rises, no astronomical darkness in summer.
- A flip due during the last exposure, or during a shutdown; a weather stop
  that outlasts the job; a park asked for while something else moves.
- Frames counted twice or lost when a sequence is taken up again.
- An event that comes late, twice, or for a job since deleted.
- Shutdown called complete with the mount not parked.

## How it has done

Each driver as it was just before a fix, the fix kept out of the agent's
folder, one run each, marked against what the fix's own notes say it mended
(28 December 2026).

| Driver | Known bugs | Reported | Seen, but dropped | Missed | Rules |
|---|---|---|---|---|---|
| ZWO camera and wheel, before indi-3rdparty #1425 | 12 | 5 | 0 | 7 | first version |
| Player One camera, before `fc51771` and `c5a9de2` | 6 | 2 | 3 | 1 | first version |

The first version stopped at six findings, and both runs gave exactly six. Three
known Player One bugs were put aside, one under the heading "Real in the code,
but below the six": the limit is gone since. One run each is a first look, not
a rate. Findings beyond the known bugs were not marked as right or wrong.
