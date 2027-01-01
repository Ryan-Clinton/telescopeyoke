# Looking for bugs in other people's astronomy software

For the main session, and for `astro-bug-hunter` and `bug-checker`, which read
from "Where a hunt starts" on. The main session prepares the source, chooses
the area and the starting question, and keeps the ledger; the hunter reads and
tests; a fresh checker tries to prove each finding wrong; the owner decides.

## The main session's part

**Before.** Everything goes in one folder under `cache/upstream-hunt/` (ignored
by git, and the only place the agent can read):

- the source at a named commit, and the base classes or library it stands on;
- the vendor SDK's header, which is often its only documentation;
- `history.txt`: the component's log with the full messages
  (`git log -60 -- PATH`). A message often says what was tried and did not
  prove true;
- `reports/`: the open **and closed** issues and pull requests that name the
  component, with their comments. Open pull requests too, as a fix may be on its way. When the hunt
  goes into a file outside the component, fetch that file's history and pull requests before anything there
  is called new (29 December 2026: two fixes to the driver, and an open one to a finding, were missing);
- `FILES.txt`: every file in the folder (`find . -name .git -prune -o -type f -print`). On 28 December
  2026 the hunter, with no way to list or search, read 4 of 40 reports and gave as new one that was among
  them. It now has `./ty bughunt find FOLDER 'PATTERN'`, and its answer says how many reports it opened;
- in the request: the component, the versions, the platform, and the hardware
  here that could prove a finding. Check that hardware is really opened by that
  software first.

**A big program** is not one hunt. List its files, rank them by how likely a
fault is and what it would cost a night (hardware, threads, times, what is
written to disk; old code that nobody has looked at counts as likely), and give
each run one area, from the top. Between areas otherwise alike, the one our own kit runs goes first ("What we can
show", below). A second run of the same area finds different
things: worth it for the ones that matter, not for all.

**After.** The report is a set of leads. For each one:

1. Keep it in the ledger at once, the ideas given up too (below).
   `bug-checker`, which has not seen the hunt, gets the finding and the source.
   One checker: five votes were hardly better than one in KNighter (below). Then
   read the lines yourself, and look for it upstream again, by its symptom. Again before the fix is begun
   and just before it is offered: they work on the same code meanwhile.
2. Anything marked PRIVATE goes only to the project's private channel (its
   `SECURITY.md`), on the owner's go. This repository is public: it is not
   written in a commit, a doc, an issue, the site or a shared log.
3. Reproduce it, in the lab where it can be: a fake device, a stub of the SDK, the simulators, or a
   picture with known values. Then the real device where it depends on one.
   Say which of these was done; "read" is not "reproduced". Memory and thread
   faults are run under AddressSanitizer or ThreadSanitizer, which settle them;
   an ordinary fault needs a test that says what should have happened.
   What should have happened comes from outside the finding (ERFA, a published example, the protocol's
   document): a test that carries the finding's own formula agrees with its mistake.
4. The owner chooses what is taken further. `upstream-preparer` takes it on only if they ask for it by name ([how](upstream-submission.md)). How anything is offered is
   [offering-upstream.md](../development/offering-upstream.md); what a project expects of a fix is in
   [offering-to-indi.md](../development/offering-to-indi.md) and
   [offering-to-kstars.md](../development/offering-to-kstars.md).
5. Say how it could be shown on our own kit (below), then go on: fix, a test that fails without it, the real
   device, a film where it suits, and the offer upstream.

**What we can show** (the owner, 29 December 2026). A fix seen working on a real telescope, checked by something
other than the driver, is worth more to a project than one that is only argued. So between findings otherwise
alike, the one our kit can show goes first. It is a tie-break, never a fence: how serious a finding is comes
before it, nothing is dropped, marked down or left unlooked for because we have not got the hardware, and other
drivers go on being hunted. The kit is "The reference rig now" in [hardware.md](../hardware.md) and, on the
owner's rig, [owner-rig.md](owner-rig.md). Read the driver before saying our kit reaches a fault: on 29 December
one driver turned out to refuse our mount as it connects, and another to reach the faulty code only with a setting
that is off by default.

    ./ty bughunt demo B7 < plan.json      ./ty bughunt list --demo

| In the plan | Says |
|---|---|
| `can` | yes; after a check (say which, in `check`); screen only; no |
| `sky` | indoors, or clear sky |
| `before` | where the fault itself is shown: our kit, simulation only, or a screen. A fault that moves the mount wrongly, or could harm anything, is simulation only: on the kit, only the mended software runs |
| `kit` | which of it, and the settings it needs |
| `verify` | what checks it apart from the driver: a plate solve, the camera's figures, the motors' counts, ERFA |
| `film` | the short film: the fault, the mended software on the kit, the check, then the test and the link upstream |

Anything on the kit keeps to the telescope's own rules (AGENTS.md, "Safety invariants") and takes its turn with
the night's work. Films are kept in [youtube-videos.md](../youtube-videos.md); each goes public on the owner's go,
and none about a private finding before the project publishes it.

**How long.** Tokens, lab minutes and the number of looks are set for each hunt
and said at its start; none is a limit on findings. Go on while a look brings
new evidence or leaves a question that can be tested. Stop when the question is
answered, when something named blocks it, or when looks add nothing. Out of
budget is "unfinished", never "clean". A hunt costs a lot (250,000 to 350,000
tokens each on 28 December 2026): several at once, or a benchmark, is the
owner's to agree first.

## The lab

`./ty bughunt lab FOLDER --why "..."` runs a script on the source in a box with
no network, no device, no home folder and no other process (bubblewrap), an
empty `/tmp` of its own (some 20 of INDI's tests write there by name), under
caps on memory, processor, processes, disk and time (systemd). `./ty bughunt
check` tries to get out and over each cap; no run starts until it has passed for
this version of the lab, bwrap, systemd and the kernel. The telescope comes
first: no run starts while anything has the mount or camera, one going when that
begins is ended within seconds (run it again), and `--wait` starts it once they
have been free for ten minutes. Each run is kept in `cache/bug-lab/RUN`: script,
output, source commit and hash, compiler, seed, limits, exit code. Those are kept for good; what a run built
(`out.tar`) goes after 30 days or past 5 GB in all, unless a finding rests on
it. A shared
kernel is still shared: it keeps faulty code away from the telescope and the
owner's files, and is not for running known malware.

KStars whole has not been built in it. INDI's drivers build against the
installed libindi, or against its source if that is in the folder.

## The ledger

`cache/bug-ledger/ledger.jsonl`, one line for each thing said, never changed or
taken out. Make `cache/bug-ledger` a link into a private repository to have it
backed up. What an attacker could use goes in `cache/bug-ledger-private` only
(`note --private`), a different repository.

    ./ty bughunt note cache/upstream-hunt/NAME < entries.json
    ./ty bughunt mark B7 agrees --by checker --why "..."
    ./ty bughunt mark B7 reproduced --by lab --run RUN --on simulator
    ./ty bughunt list    ./ty bughunt show B7
    ./ty bughunt stale PROJECT cache/upstream-hunt/NEWER

An entry has `title`, `project`, `commit`, `status`, `why` and `files` (each file
the reasoning needs, base classes and headers too), and as wanted `mode`, `where`,
`rests_on`, `depends` (an SDK version, a standard), `security`. `stale` compares
those files with a newer source and marks what moved "recheck", rejected ideas
too: a reason for giving up may have gone. Keep the same folder layout.

| Who | May say |
|---|---|
| hunter | idea, supported, rejected |
| lab | reproduced, not reproduced (with its run, and `--on` software, simulator or fake device) |
| kit | shown, not shown (our own hardware, with the file that shows it in `--run`) |
| checker | agrees, disagrees, unsure |
| main session | duplicate, blocked, recheck, unfinished, in hand (whose, so nobody does it twice) |
| owner | pursue, park, send (in the owner's words) |
| upstream | accepted, declined |

Reproduced on software, a simulator or a fake device is not proven on the real one: only `kit` says that.

## Where the method comes from

| What | From | Its limits |
|---|---|---|
| Reading, and running its own tests: 11 of 21 old logic bugs with no hint, fuzzing with generated checks and symbolic execution none; 20 to 21 when told the rule that was broken | [Anthropic, 2 December 2026](https://www.anthropic.com/research/finding-logic-bugs) | another model, general software |
| A sealed container, files ranked, one area to a run, a last agent asked whether it is real | [Anthropic, Mythos](https://www.anthropic.com/research/mythos-preview) | mostly memory bugs; hundreds of runs a project |
| Starting from a past fix | [Big Sleep](https://projectzero.google/2024/10/from-naptime-to-big-sleep.html) | one published success |
| A pattern tried on the code before and after its fix; five votes no better than one | [KNighter](https://arxiv.org/abs/2503.09002) | 32% false alarms left |
| Rules taken from what the code or its documents claim | [Property-based testing](https://arxiv.org/abs/2510.09907) | Python; 56% of 50 reports valid |
| Several separate looks | [Naptime](https://projectzero.google/2024/06/project-naptime.html) | older models, made-up puzzles |
| Small areas | [Heelan](https://sean.heelan.io/2025/05/22/how-i-used-o3-to-find-cve-2025-37899-a-remote-zeroday-vulnerability-in-the-linux-kernels-smb-implementation/) | one bug |

Our own, and not shown to help yet: the sky's rules below, fake devices, tracing
between programs, reopening by files, the reasons to go on or stop.

**Checking the agent.** Give it a component as it was just before a fix, with
nothing later than that in the folder, and see whether it finds what was fixed;
then the same component after the fix. The results are at the end of this page.

## Where a hunt starts

One of these, given with the component. It is a place to begin, not a fence.

- **Discovery.** One thing a user does (expose, cool, park), followed whole.
- **Variant.** One past fix. Say the mistake in a sentence that would find it
  elsewhere; check that sentence against the code before the fix (it must
  match) and after (it must not); then look for it in the siblings.
- **Invariant.** One rule from the next section, or one the code, its header or
  its manual claims. Where is it broken?
- **Cross-component.** One value or state that passes between two programs: its
  unit, frame, time, and who believes what when one restarts.
- **Regression.** The recent changes: what did each assume that is not so?
- **Neglected.** Old code with no test that is still used: old mounts, rare
  cameras, the southern sky.
- **Data integrity.** One saved value, against what really happened.

## Rules the software must keep

A rule finds bugs only if it is true. Before it counts against anyone's code,
write down its source, when it applies, and its tolerance with the reason for
that number; then show that a trusted reference keeps it (ERFA for the sky) and
that a fault put in on purpose breaks it. A rule the code never claimed is a
question for its authors, not a bug.

| Rule | Holds when | Compare by |
|---|---|---|
| There and back again gives the same place | same time, site, frame and weather; refraction near the horizon is undone only roughly | angle on the sky, never RA (it means little near the pole) |
| Two stars keep their separation | the change is a rotation (precession, nutation, the Earth turning); not across aberration, refraction or proper motion | the reference's own accuracy |
| Going direct equals going by way of a third frame | both ways name the same frame, equator and time | as above |
| Sidereal time gains 236.555 s a day on the clock | UT1 days; UTC steps at a leap second | the code's claimed accuracy |
| Adding 360° or 24 h changes nothing | every angle, hour angle and average of angles | exact, but for rounding |
| What is read back is what was written | FITS integers with BZERO and BSCALE; not lossy compression | exact |
| The header says what the camera did | after a refused, changed or aborted setting too | exact, or the camera's own step |
| Ok means the device has done it | every property that goes Busy | the device's reported state |
| Doing it twice is doing it once | stop, abort, park, disconnect | the same end state |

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

The first whole investigation, hunter then lab then checkers: INDI's sky-coordinate code at `d873401`
(29 December 2026), no known answer to mark it against.

| | |
|---|---|
| Reproduced on a fake mount or in the libraries, then agreed by a separate checker with its own test or reading | 14 |
| Of those, already in hand upstream (an open pull request) | 1 |
| Found only in the second look: one by the main session, one by a checker | 2 |
| Rated a bug by the hunter, then found already reported / a design choice | 1 / 1 |
| Disproved by a checker | 0 |
| Cost | about 2.9 million tokens, a third of it the hunter's |

No real mount was used. The checkers are the same model as the hunter, and none said no, so "agreed" is not
yet a measure of false alarms: what upstream says of them will be. Nearly every finding was narrowed or
corrected in its details by its checker, and two were found to be worse than reported.
