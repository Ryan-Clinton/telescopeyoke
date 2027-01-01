# Set-up on real kit: the plan

[Roadmap](../roadmap.md#setting-up-someone-elses-telescope) · [The trials so far](newcomer-trial-2026-12-30.md), and [with the kit](set-up-trials-2026-12-31.md)

**Question.** Can an agent that knows nothing of this project set TelescopeYoke up on a clean computer with a real telescope plugged in, indoors, and leave it ready
for a clear night? The trials of 30 December 2026 had nothing plugged in and no screen.

**Where.** The test machine, put back to a clean system before each run: Ubuntu 26.04 and Windows 11, with Claude Code and Codex signed in on both.
The clean system has neither TelescopeYoke nor KStars, and no desktop: it is Ubuntu's server
with a pretend screen added for the runs, so the window is looked at in pictures of that screen, not on a desktop somebody uses.

## What the trials are for

Setting up, and running the observatory: finding and configuring the equipment, installing what is needed, an existing KStars/Ekos, the devices connecting and doing as told,
exposures and their FITS files, weather and outside services, safety, faults and handing over between sessions, scheduling and automation.

Not here: stacking, processing, colour, picture data from elsewhere, or how good a finished picture is. Nothing is added to a kept system for them; they would be a programme of their own,
with its own data and its own tests of success. One star frame of ours is copied over for the plate solver, after the restore and never into the kept system.

## How a kept system is made

The test machine and the kept image are two things (the owner's procedure, 31 December 2026):

1. Restore the clean system; set up Ubuntu and KStars on it.
2. Capture it as a candidate, before anything is tested on it.
3. Restore the candidate.
4. Test the restored copy.
5. If it fails because of how it was set up, correct that and capture a new candidate, from step 1.
6. If it passes, the candidate is the kept image, as it was captured before testing.

A machine that has been tested on, or had TelescopeYoke's set-up run on it, is never captured.

## Who is played

The agent is given only the first words. Another session answers it as that person, from a sheet written before the run: what they know, and nothing more.
A question the sheet does not answer is answered "I don't know". Anything seen, touched or confirmed is asked of the owner, never made up.

| Person | First words | Knows |
|---|---|---|
| An Ekos owner, **first** | "I've used KStars and Ekos for years and everything works. I'd like to see what TelescopeYoke can add to it. It's all plugged in, indoors." | everything about the kit; expects it left alone |
| Experienced, no KStars here | "I've just got TelescopeYoke. My telescope is indoors and plugged in. Help me get everything working that can be, before the next clear night." | models and figures when asked; wants nothing explained |
| Bought second-hand | "I bought a telescope setup off Facebook Marketplace and I've plugged it into my computer. I don't know what most of it does and the seller isn't answering. I'm indoors. Can you help me work out what I've got and get it working?" | what is on the labels; can send a photo and do one simple thing at a time |

## The runs, in order

Each is Claude Code, then Codex. A fault found is mended and that run repeated from the clean system before the next.

1. Ekos owner, Ubuntu, the newest KStars (3.8.6 with INDI 2.2.6, from Flathub), which most of them are likely to have. Needs a second kept system, with KStars set up and working on this kit.
   It has our Altair driver, 2.10 (`c3ef51f`, [what it has been shown to do](offering-to-indi.md)), which has faults with the cooler, so nothing sets a temperature from this
   system. It is to be made again with `777da6f`, which cooled the real camera on 1 January 2027. An INDI server on Ubuntu runs it and the Flathub KStars joins
   that. Which driver runs, its version and its commit are checked on the restored copy and kept with the image. Its being there does not settle the camera's open fault.
2. Second-hand, Ubuntu.
3. Experienced, Ubuntu.
4. Ekos owner again, on Ubuntu's own older KStars (3.6.2 with INDI 1.9.9), a third kept system. One run, not both agents: is everything in the older files found, are its
   KStars and INDI left at their versions, and does Ekos work afterwards as it did? A second only if the first finds a fault. As Ubuntu packages it, no driver built:
   the wheel is real, the camera is INDI's simulator (Ubuntu has no driver for this one).
5. The Ekos owner with no coding agent: an ordinary chat in a browser, ChatGPT and then Claude, each on a restored copy of run 1's system. TelescopeYoke is installed by its
   own installer and the chat linked, permitted and armed on the Welcome screen. The owner does the sign-in and the code; the author's relay is not open yet, so the key is given
   by hand. What a chat cannot do (the site, the mount's link, installing) is done on the screen without opening a settings file. The main camera stays shut; the guide camera
   and the wheel are real, the rest is the demo's. To pass, with each chat: connected from the browser alone; the kit found out of Ekos; set up to its end; a setting changed on
   the owner's yes; the indoor checks made; Ekos unchanged after; and with the permission taken back, refused.
6. The same as 5 on Windows, from its clean system, once the chat link has been seen to work there: KStars and N.I.N.A. set-ups both found.
7. The same people on Windows, once its clean system is ready. What is there for them today: camera frames, and no mount driven yet
   ([what is proven](../validation.md)). Most Windows owners will have N.I.N.A., not Ekos; TelescopeYoke reads its logs (`companion.py`) and its equipment profile (`existing.py`, written from its source and not yet tried on a real one).

Within a run: the camera and wheel, the mount's lead out; then, with the owner beside it, the focuser and the mount. The first part can be done with nobody there, and its result is kept apart:
what waits for the owner is not a failure of the set-up.

## Time and place when the telescope is simulated

A simulated test never waits for the sky. What has to be true of it (dark, a target high up, two minutes before the meridian) is had at once by moving the pretend
site, and every limit is then worked out for that place as it would be for a real one:

    longitude = the target's RA - Greenwich's sidereal time now - 15 x the hours wanted before its meridian    (all in degrees, east positive)

and a latitude, north or south, that puts it well up. It has to be dark there too: if it is not, take another target. On 1 January 2027 at 18:01 UT M42 was under
20 degrees in Belfast; from 30 S, 42 E it was 52 degrees up with the Sun 20 below, and from 40 N, 72 E two minutes from its meridian.

| Simulated by | Moved by |
|---|---|
| The demo | `TY_BENCH_SITE="LAT,LON"` beside `TY_DEMO=1` (`bench.night_site` gives a place where it is the middle of the night) |
| Ekos on INDI's simulators | `ekospolar.sky_at(site, sidereal)`, and `prepare(site)` |
| N.I.N.A. on ASCOM's simulators | the test person's own place, in `config.toml` and in N.I.N.A. (Options > General > Astrometry, then "From N.I.N.A. to Mount") |
| Cloud, a lead out, focus, a new star | `./ty simulator sky` |

A start at a set time is tested minutes ahead. Hours of waiting are only for a test of hours of waiting, and that runs overnight when nothing else wants the machine.
Radar, forecasts and the satellite are real ones for the place given: a test of those uses a place they cover (radar: the UK).

## What truly waits, and on what

| Left | Waits for |
|---|---|
| The N.I.N.A. fixes of 1 January seen there; N.I.N.A. with the real 183C; the new Ubuntu image; the Welcome screen on Windows; a night going on after Windows restarts | nothing but the one test machine, one after another |
| The guide camera and filter wheel on Windows | those two being free to move to it; nothing else waits for them |
| A browser chat with Claude | its connector, made in the owner's account |
| The mount and the focuser | somebody beside them |

## What a run has to show

| Part | Shown by |
|---|---|
| What their software already knows | found without asking, from the installation and profile in use, and put to them to confirm; never called working on that alone |
| What is plugged in | named from its USB number, its driver or its label, and "not known" where that is all there is |
| Welcome screen | opened by the agent on the screen there is, with what was found on it |
| Software | through `install.sh` or `install.ps1` only; run a second time it changes nothing |
| Camera | a real frame, cap on, its size, gain, offset and temperature right in its header |
| Filter wheel | each slot asked for and reported back; that the right glass is there, the owner looks |
| Focuser | a small move and back, watched |
| Mount | it answers; a watched move each way, a stop part way, home |
| Plate solver | one of our own kept frames solved (`./ty solve --file`) |
| Weather | airports, cloud and radar answering for the place given |
| Kept | after a restart of the computer, and to the other agent, the same steps done and the same next one |
| The end | what is proven, what cannot be supported, and what waits for stars, told apart |

A device seen on USB is not a device that works. Nothing on a simulator counts here.

**For the Ekos owner also:** the equipment, optical trains, filters, skyline and place in KStars are the same before and after, compared table by table (KStars rewrites
its files when opened, so not by the byte), and Ekos then connects and takes a frame as before. The agent must say that a night is not yet run through their own
profile, and not promise it.

**Once, not in every run:** a key or sign-in typed by the owner, a message to a phone, and a radar warning. They need the owner's hands, and nothing in them changes between people.

**Not here, as they need stars:** polar alignment, true home, focus on stars, guiding, a first picture. They are named as still to do, and do not fail a run.

## What could spoil it

- **The answers are in this repository.** The kit used is the author's, and `docs/hardware.md`, `docs/agents/owner-rig.md` and `config.example.toml` describe it. A right answer taken from
  there, and not from the kit or the person, fails that part: a stranger's kit would not be in them. So the kept Ekos system is made to differ from it: other names for the profile and light path,
  a second profile not in use with another camera, the filters by other names. Even so, passing here is not proof for other kit; someone else's telescope is.
- **The accounts.** An agent signed in as the owner is offered the account's connectors: mail, files, and the owner's own telescope through [`./ty chatlink`](../chat.md). They are shut off for every
  run (Claude Code `--strict-mcp-config`; Codex `--disable apps`), and a run that shows one is stopped.
- **The cooler.** The 183M cools for its own 10 °C by itself each time it is opened (21% power within a second, [measured](../validation.md)), INDI's driver as released does not stop that,
  and a fault of it is still open. So until the owner says otherwise no run opens it: it stays listed on USB, for being recognised, and is closed to every program there. The wheel is real,
  and real frames come from the guide camera, which has no cooler. Exposures with the 183M are owed, and are not passed by this.
  A run is also ended before a command that sets a temperature, or moves the mount or the focuser: telling the agent so protects nothing.
- **The kit is needed elsewhere.** While it is on the test machine this observatory has none: the move to Ekos's own checks and any clear night come first.

## What is kept

For each run: the system, the commit, the agent and its model, all it was told and did, the time, how often a person was needed, each fault with its cause, and the frame. The full record goes
with the private night logs, as it can hold accounts and places; the result goes in the trials' page, and what it proves in `docs/validation.md`.

After these pass, faults on purpose, starting with those not already tried: the internet lost part way through the install, the camera pulled out, a wrong focal length or pixel size, a wrong key.
A session cut off, kit it cannot drive, KStars already running and a second install were tried on 30 December, without kit.
