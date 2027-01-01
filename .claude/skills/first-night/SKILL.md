---
name: first-night
description: Take someone new from a fresh telescopeyoke checkout to their first picture. Use when they ask to install it, set it up, get started, get it working with their equipment, or type /first-night. Finds what is plugged in and says what is supported before anything is installed or moved.
compatibility: a fresh telescopeyoke checkout, Python 3.11 or later, Ubuntu or Windows, the internet
allowed-tools: Bash(./ty onboard) Bash(./ty onboard --json*) Bash(./ty onboard --no-check*) Bash(./ty existing*) Bash(.\ty existing*) Bash(.\ty.cmd onboard*) Bash(.\ty onboard*) Bash(./ty doctor --offline*) Bash(./ty doctor --json*) Bash(./ty newhardware) Bash(./ty capabilities *) Bash(lsusb) Bash(.\ty doctor --offline*) Bash(.\ty doctor --json*) Bash(.\ty newhardware)
---

# First night

The person's guide is `docs/first-night.md`, the install `docs/setup.md`
(Windows: its "Windows" section), and what is supported `docs/hardware.md`
("What to expect of other equipment"). Read all three now. To someone new
to telescopes, say what each step is for, once, in a line, the first time
it comes up.

On Windows `./ty` is `.\ty` (`ty.cmd`): `.\ty doctor ...` wherever this says
`./ty doctor ...`; from Git Bash, which Claude Code uses there, `./ty.cmd doctor ...`. In release 0.4.2 and earlier the scripts are beside it, and
it is `python doctor.py ...`.

This is not the owner's rig: `docs/agents/owner-rig.md` is not about it.

**What they want first.** Ask what they want from it and how much they want
explained, unless `./ty onboard` already has both, and keep the answers
(`--goal pictures`, `planets`, `science`, `automate` or `learn`;
`--experience new`, `experienced`, `ekos` or `nina`; `--equipment "..."`, all they say
they have, the mount and its handset or lead among it). Keep each answer the
moment it is given, before installing anything: a session that ends half way
leaves the next one only what was kept. Targets they name go in `pictures.toml`
beside their settings (`[[picture]]` with `target` and `aim`, in their words;
`programmes/pictures/aims.toml` is the author's own list and shows the form).
Someone experienced is not
told what polar alignment is. Then aim for the smallest success that fits
what they have: no telescope yet, the demo (`./ty app --demo`); a camera
that works but a mount TelescopeYoke cannot drive, a frame indoors and a
plain line on what the mount needs (`docs/mounts.md`), with the hardware
report offered; the whole rig supported, the steps below. Polar surveys,
home calibration, the motor focuser and the discovery programmes come
later, if ever.

**Where it got to.** Start with `./ty onboard` (it runs before the
installer too): each step of the first setup, how it is known, and the
next. A setup broken off on another evening carries on from there, with
nothing done again and nothing taken as done. What works now (installed,
the mount connected, imaging ready) is checked each time; what was done
once (a frame, a picture) counts only for the camera and light path in
use. When the person says something no command can see, keep their word:
`./ty onboard --confirm telescope` or `camera` (those settings are theirs),
`frame`, `moves`, `first-light`, or `motor-focuser` / `manual-focuser` / `other-focuser`
(the first is only the one in `docs/focuser.md`; the last is any other motor, home-made too, once they have said it is one).
Only on their word, never on your own judgement.

## 1. What is here (reads only, nothing moves)

`./ty doctor --offline --json` (it runs before the installer: a missing
library is an answer, not a failure) and `./ty newhardware`, which lists
the serial ports, SynScan Wi-Fi networks and the USB cameras, wheels and
adapters it knows (one line each, so two of a kind show as two), each with
what TelescopeYoke can do with it, without sending anything to any of
them. A SynScan network it lists is one in reach or joined, not one that
has answered; and an empty list where the system's Wi-Fi tools are missing
proves nothing. A serial
adapter (FTDI, Prolific, CH340) says nothing about what is behind it. Ask what they have where it does not show:
mount and handset, telescope (aperture, focal length), camera, focuser,
filter wheel. Unsure of a model or a figure: a photo of its label helps
(a tube's label usually reads like "D=150mm F=750mm"; a camera's model is
on its body).

**Already using KStars/Ekos, N.I.N.A. or PHD2.** Their equipment is already written down: `./ty onboard` shows
what those programs keep (`./ty existing --json` for all of it: drivers, light paths, telescope, filters and
their offsets, gain, offset, sensor, place, skyline, guiding), read from their files without starting them. So put
it to them as "this is what I found, is it still so?", and ask only for what is not there. Four
things are never the same: configured (in those files), plugged in now (USB), confirmed (they said so) and working (tried).
- A skyline drawn in KStars: `./ty horizon --from-kstars` uses it for the planning, once they say it is still right.
- Two installations, or several profiles: ask which they use, and take everything from that one.
- KStars's own sample telescope was never set: ask. A place may be the nearest town in a list, not theirs.
- "Not the same as there": they changed something in Ekos since. Ask, then change `config.toml`.
- Never change their KStars, its profiles or their INDI; and while `./ty onboard` says one is running, install
  nothing and open no device until they say it is free.
- TelescopeYoke keeps the same figures in its own `config.toml` for now, and does not
  yet run a night through their profile (`docs/roadmap.md`); say so.

What was found can be put in front of them on the application's Welcome screen
(`./ty app`), to confirm or change there.

Then, as a suggestion, one line for each device from `docs/hardware.md`:
proven, unproven on this model, experimental through its ASCOM driver (Alpaca:
another maker's mount, camera, filter wheel or focuser, tried only on ASCOM's
simulator so far), seen but not supported, or not found. Say plainly which is
which: an Alpaca route is there to try with its driver, never proven on that
device; and offer the hardware report
(`./ty doctor --report`) or the Mount support form (`./ty newhardware`
fills it in, the person sends it) instead of a night of trying. Never
send a device a question unless the person names its port and agrees
(`./ty doctor --probe PORT` only reads).

## 2. Install, indoors

1. The installer: `./install.sh` on Ubuntu, `install.ps1` on Windows. Run
   `./install.sh --plan` with the groups their aim needs (`--stars`,
   `--camera`, `--guiding`, `--pictures`, `--ekos`), say what it would add
   and what it changes outside the folder (packages, device rules, the
   serial group), and run it on their yes. Use it, never your own package
   commands: it leaves the INDI, KStars and PHD2 already here as they are.
   `--camera` comes after step 3. Where it says there is no package (Ubuntu
   24.04), do not leave them with a link: take them through `docs/setup.md`,
   step 3, a step at a time (KStars, then a profile with their camera in Ekos,
   then `./ty doctor --need camera`), and say guiding can wait. `./ty software` says what is still
   missing and how to get what it cannot install.
2. Their site in `config.toml`: ask for their latitude and longitude, or
   the nearest town, and say it is kept in a file on this computer, out of
   git, and that the weather services are asked about that place.
   Never guess it; `mount.py` refuses to move on the example site.
3. Their telescope and camera in `config.toml` (focal length, the camera
   and its sensor): the example's 150P and Altair 183C are one person's
   kit, not defaults.
4. The ASTAP star database (`./install.sh --stars`), once they want the
   sky: a camera alone does not need it. A download that needs
   the person (a vendor's camera SDK behind a login): give the link and
   where the files go, then carry on from that step when they are there.
5. The weather: `./ty services test`, then `./ty services`. Say what each
   adds, which do not cover their site, and which want an account; they
   choose. They run `./ty services connect NAME` themselves, or use the
   Welcome screen. Never ask for a key, a code or a password, and never
   take one in the conversation: if they paste one, tell them to make a
   new one. Where no rain radar covers them, say that no rain warning can come.
6. `./ty doctor --need` what their aim needs, until it is ready, plugging
   things in as it asks (`--offline` needs no network): `camera` for a
   frame alone (no plate solver or star database needed); `imaging` for
   the sky; `mount,imaging` to go on to the moves; `goto` before the
   first GoTo. A mount TelescopeYoke cannot drive is never asked for.
7. A first frame from the camera indoors (`./ty snap`), to see it works;
   once they have seen it, `--confirm frame`.

## 3. The first moves, beside the telescope

A suggested order for a mount nobody has watched move yet, with the
person beside it, the mount at home (counterweight down, tube to the pole)
and the handset set up (`docs/agents/setup-routine.md` for a SynScan);
offer it, and let them choose:

1. `./ty mount nudge` with a handset (a few degrees on Dec and back), or
   `./ty mount directions` without one (they say which way it turned):
   the right mount answers, and it turns the way it should.
2. Stopping: Ctrl+C in the terminal running a move (or interrupting the
   command in Claude Code) stops the motors before the command ends, on
   Linux. A second `./ty mount stop` from another window works on Linux
   only; on Windows the running command holds the port, so Ctrl+C there,
   or the mount's power switch.
3. Then one GoTo to something high and near the meridian, watched, and
   `./ty mount home`: the tube clears the tripod both ways.
4. A suggestion: before an unwatched night, one GoTo low in the south
   (25° up) and one near the zenith, watched. The limits in `mount.py`
   (20° up, 7.5 h from the meridian) were measured clear on one rig; on
   another, the camera end can reach the RA motor or the mirror end a
   leg (the owner's, 17 November 2026, before the tube was moved in
   its rings). Again after the tube or the camera train is moved.

Say each result in a line. Once they say it turned the right ways and
stopped, `./ty onboard --confirm moves`.

## 4. First light

At night, outside: the `nightly-setup` skill's order (focus, polar
alignment, GoTo), explaining each step the first time, then `imaging-run`
on something bright and big that the planner suggests (`./ty tonight`).
Finished with their first picture (`--confirm first-light` if it was not
made by an imaging run here).
