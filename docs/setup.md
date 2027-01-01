# Setup

[README](../README.md) · [All docs](README.md) · Guides: [First night](first-night.md) · [Setup](setup.md) · [Imaging](imaging.md) · [Calibration](calibration.md) · [Focus](focus.md) · Science: [Discovery](discovery.md) · [Results](results.md) · [Validation](validation.md) · [Data](data.md) · Developers: [Contributing](../CONTRIBUTING.md) · [Agents](agents/README.md)

## The whole way, with an ordinary chat

For someone who wants to talk to their telescope and not type commands. One thing is typed, the installer; the rest is buttons and the chat.

1. **Install,** on the computer beside the telescope: `./install.sh` (Windows: `install.ps1`).
2. **Plug the telescope in and open TelescopeYoke** from the applications menu. Its Welcome screen shows what it found; give your location in Settings.
3. **Connect Claude or ChatGPT:** Welcome, "Work it from Claude or ChatGPT", Link and then Show a code. [Each step](chat.md#connect-a-chat).
4. **Let it work the telescope,** once, then arm it for tonight or for every night the telescope is outside. Two buttons, below the code.
5. **Talk.** Start with "Can you see what I've got?" and "Set it up to match". It reads what KStars and Ekos already hold and leaves them as they are.

Still done at that computer: signing in to weather services, the phone's alerts, and how the mount is connected. Step 3 needs a relay, and the
author's is [not open to others yet](chat.md#can-i-use-it-now). Tried this way on Ubuntu with ChatGPT, indoors with no mount
([what happened](development/set-up-trials-2026-12-31.md)). It is on the `main` branch, not in release 0.5.0.

## Piece by piece

1. `./install.sh` installs what the core needs and creates `config.toml`
   from the example. Put in your location, telescope and camera.
2. `./ty software` lists every program and library TelescopeYoke uses, what
   each is for, whether it is here, and how to get the ones that are not.
   The installer adds the rest by group:

   | Option | What it adds |
   |---|---|
   | `--stars` | ASTAP's D20 star database for plate solving (393 MB; a broken download goes on from where it stopped, and its checksum is checked) |
   | `--camera` | INDI's drivers for other makers' cameras, once your camera is in `config.toml` |
   | `--guiding` | PHD2 |
   | `--pictures` | Siril |
   | `--ekos` | KStars and Ekos, from Flathub, for you alone |
   | `--weather` | the rain radar's and satellite's libraries ([below](#rain-and-cloud)) |
   | `--all` | all but `--weather` |

   `./install.sh --plan --all` says what would be added and changes nothing.
   It can be run again at any time and adds only what is missing. It
   rehearses each group first, and leaves that group out, saying why, if the
   KStars, PHD2, Siril or ASTAP already here would change, or an INDI that
   KStars or a driver you built depends on. It asks for the
   administrator's password itself; do not run it with `sudo`.
3. On Ubuntu 24.04 there are no packages of INDI's camera drivers or of PHD2
   that install. For the camera, `./install.sh --ekos`: KStars from Flathub
   brings its own INDI server and most makers' drivers. In KStars open Ekos,
   make a profile with your camera and start it; TelescopeYoke then uses that
   INDI server (leave `manage_server` off). Tried on a clean 24.04 on 30
   December 2026 as far as ZWO's driver starting and answering, with no
   camera there. PHD2 is only for guiding, which a first picture does not
   need. Ubuntu 26.04 has packages of both.
   A driver that neither has is built from the
   [indi-3rdparty](https://github.com/indilib/indi-3rdparty) repository at
   the tag matching your installed INDI (`indiserver --version`). How it was
   done for the Altair driver on one machine is under
   [Building the Altair driver](#building-the-altair-driver-one-machines-notes):
   a record, not a recipe that is tested.
4. INDI server: by default the scripts connect to one you have started
   (`indiserver indi_altair_ccd`). If nothing else uses INDI on the machine,
   set `manage_server = true` under `[indi]` in `config.toml` and they will
   start and restart it themselves. Leave it off if a guider, focuser or
   filter wheel shares the server, because a restart cuts them all off.

5. The weather, accounts and messages: [Services](#services) below.
6. Before leaving a telescope outside: [Rain and cloud](#rain-and-cloud) below.

On Ubuntu and Debian, `install.sh` takes the Python libraries from the
distribution's own packages. The one list of them is
[`scripts/software.toml`](../scripts/software.toml), which the installer,
`./ty doctor`, `./ty software` and the Welcome screen all read;
`pyproject.toml` has the same libraries for `pip install .`, and a test keeps the two alike.

## Services

`./ty services` lists the outside services: what each adds, whether it
covers your site, and how it stands. `./ty services test` asks each for real
data for your site. The list is
[`scripts/services.toml`](../scripts/services.toml).

| Kind | Which | Account |
|---|---|---|
| Forecasts | Open-Meteo, 7Timer | none |
| | Meteosource | a free key |
| Seen near the site | airport reports (the airports are found from your site) | none |
| | Met Office radar (UK only) | none |
| | Met Office DataHub's nearest station (UK only) | a free key |
| | EUMETSAT's satellite (Europe, Africa and the Atlantic) | a free account, signed in to again when it runs out |
| At home | Telegram | a bot you make |
| | Philips Hue, Google Home or Chromecast, a Reolink camera | your own ([Alerts](alerts.md)) |

To connect one, run `./ty services connect NAME` yourself in a terminal, or
press Connect on the application's Welcome screen. It opens the service's own
page and says what to do there. The key is typed there, not shown, tried
against the service, and kept in `config.toml` only if it works. Never paste a key into a
conversation with an AI: it does not need it.

Three different things are told apart:

| Question | Who answers | How long it counts |
|---|---|---|
| Was it set up, and did it work here? | `./ty services` | a month since the last test; a week for the rain radar, 4 days for EUMETSAT |
| Is it working tonight? | `./ty readiness`: the rain watch running, its last look, and whether rain can be judged | that night |
| Is this reading of now? | the command that shows it, which gives its age: `./ty rain` calls a radar picture over 30 minutes old stale | minutes |

A test takes the whole way the data takes: the radar with its nowcast and the
warning's own decision, a cloud mask downloaded and read over your site, a
report from the nearest station. Missing or old data
is "not known", never a clear or dry sky. Outside the UK there is no rain
radar, so no rain warning: do not leave a telescope out on the strength of a forecast.

## Rain and cloud

The rain watch (`rain.py`) and the cloud mask (`clouds.py`) read finished
weather products with libraries the distribution does not package, so they
have a Python environment of their own, `cache/weather-venv`. `install.sh`
does not make it unless asked. Without it `./ty rain` answers "not known",
never "dry", and no rain warning can come.

1. `./install.sh --weather` (Windows: `.\install.ps1 -Weather`) makes it, or mends it, from
   `requirements-weather.txt`: pySTEPS, Satpy, EUMDAC, xarray, and NetCDF
   and HDF5 support. It needs `python3-venv`.
2. Rain needs no account: the Met Office's radar composite and IMPROVER blend
   are open. Both cover the UK only. Check with `./ty rain`: a radar time in
   the last half hour, a line from the pySTEPS nowcast, and the blend's
   chances by the hour.
3. The cloud mask needs a free EUMETSAT account
   (<https://user.eumetsat.int>). Run `./ty services connect eumetsat`, sign in
   on the page it opens, press Copy there, and paste it within a minute.
   EUMDAC renews the sign-in every 8 hours. How long that goes on is not
   known: one sign-in ended after 4 days 7 hours, and the next was still
   working after 8 days (30 December 2026). `./ty services` shows when you
   signed in; `./ty services test eumetsat` says when it has run out. Connect it again then. Check with `./ty clouds --approach`: "clear and cloud by
   EUMETSAT's operational cloud mask".
4. `./ty doctor` says whether the environment and the sign-in are there.

What each state of the rain watch means: [Alerts](alerts.md#what-the-rain-watch-decides).
Tried on Ubuntu 26.04 (Python 3.14) only; on Windows neither works yet.

## With an ordinary Claude or ChatGPT chat

No coding agent, once it is installed: [Operate your telescope from a chat](chat.md) has what to ask, connecting, permission
and arming. It needs a relay on a web server, and has run whole nights on the demo's telescope; it has worked a real one step by step for one night, and a plan left to run with the chat closed has yet to finish there. On the `main` branch, not in release 0.5.0.

## With Claude Code

Clone the repository (or unpack the release zip), run `claude` in the folder and ask it to set up your telescope; the
`first-night` skill takes it from there.

- **The safety hooks** (`.claude/settings.json`) run before every command
  and file change, and refuse (fail closed) when they cannot run: moving the
  mount from an inline script, removing `MOTION_LOCKED`, printing secrets.
  They start through `.claude/hooks/py`, a short `sh` script that uses the
  first Python 3.11 or later it finds as `python3`, `python` or `py -3`, so
  the same settings work on Ubuntu and on Windows (where Claude Code runs
  hooks in Git Bash). If none is found, every command is refused with a
  line saying so: install Python, then start Claude Code again.
- **Claude Code's version:** the hooks' fail-closed setting (`onFailure`)
  is recent; they have been run with Claude Code 2.1.325. Update an older
  one (`claude update`) before the first night.
- **Your own instructions** go in `CLAUDE.local.md` beside `CLAUDE.md`
  (ignored by git): how you like your Claude to work, what your nights are
  for, where notes go.

## The mount without its handset

The tested way to reach the mount is a serial lead to the SynScan handset.
It can also be reached with the handset unplugged, through the SynScan Wi-Fi
adapter or an EQDIR lead. Both are proven on the author's EQ3 Pro
under real stars: the Wi-Fi adapter from 19 November 2026, an EQDIR lead from
9 December ([validation](validation.md#current-conclusions)). To guide with
PHD2 the EQDIR lead goes through INDI's EQMod instead, `link = "indi"`
([Autoguiding](autoguiding.md#running-it)).

1. In `config.toml` under `[mount]`, set `link = "wifi"` (or `"eqdir"`).
   The Wi-Fi adapter is found by asking the network. It makes its own
   network, `SynScan_WiFi_xxxx`; it is simpler to use the SynScan app once to
   have it join yours, so the computer keeps its internet connection.
2. `./ty doctor` says what answered and what is still to do.
3. Put the mount at its home position (counterweight bar down, tube pointing
   at the pole) and run `./ty mount sethome`. It moves nothing. Do it again
   whenever the mount has been switched off and moved, or its clutches
   loosened: unlike the handset, the motor board cannot be told by buttons.
4. Once for each mount, with someone standing by it: `./ty mount directions`.
   It tips the tube 5° from home, asks which way it went, and puts it back.
   Until then a GoTo is refused, because the Dec motor turning the other way
   would send the tube to the wrong side of the pole.
5. Then everything is as with the handset: `./ty mount goto M27 --dry-run`
   first, and stand by the mount for the first real moves.

Close the SynScan app and anything else talking to the mount first.

## Setting the azimuth by day

Once the polar axis's height is right it stays right; what changes each time
the mount is carried out is which way it faces. Two things make that
repeatable:

1. **Mark where the tripod's feet go.** Three dots of paint, or better three
   shallow dimples for the leg tips.
2. **Remember a landmark.** On a night when the polar alignment measurement
   says the axis is right, point the telescope at a distant fixed thing a few
   hundred metres away or more, centre it, and choose "Remember it" (Tools,
   Azimuth by landmark; or `./ty landmark remember chimney`). Next time, by
   day, "Check" turns the telescope to the same axis readings and shows the
   view with a cross where the landmark was. Turn the azimuth bolts until it
   is back on the cross.

Set the home position the same way each time: the axis readings count from
wherever the mount was when it was switched on. A miss left to right is what
the azimuth bolts correct; a miss up or down means home was set a little
differently.

## Polar alignment before dark

*Experimental: the search has not yet found Polaris on the real telescope.*
Polaris should show in a short exposure by day, and the plate solver has
nothing to go by until well after sunset. `polaris.py` (Tools, Polar alignment, "Before
dark") finds that one star and measures the polar axis from it. It is rough,
a few tenths of a degree, and `polaralign.py` after dark is the fine
measurement. The order matters:

1. **Home by the spirit level.** With the mount switched on at about its home
   position, `./ty mount zenith`, then loosen the clutches and set the
   counterweight bar level and the tube upright with a spirit level. The
   readings then match where the mount really is.
2. **Focus.** `./ty focus --scene` on the most distant thing in view. A star
   out of focus does not show against a bright sky, and the search refuses
   to start on a focus nobody has checked that day (`--anyway` overrides).
   Something a kilometre off still focuses half a millimetre from where
   stars do on a 750 mm telescope, so the further the better.
3. **`./ty polaris check`.** Ten frames where the telescope is, nothing
   moved: how bright, blue, even and steady the sky is, where the Sun is,
   and how the chances change over the next hour and a half. The lower the
   Sun, the better.
4. **A landmark, if one is remembered.** `./ty landmark check NAME` first:
   with the mount facing the right way the search covers 0.8° and not 3°.
5. **`./ty polaris find`.** It looks over the part within 1.2° of home first
   and the rest after, one sweep of the RA axis for each. A point of light
   must be there twice and must move with the tube when it is tipped; then
   it is brought to the middle. `--record` keeps every look under
   `polaris-runs/` (pictures, numbers and every point considered), which is
   what a search that found nothing is learnt from.
6. **`./ty polaris align --watch 60`.** Five sightings as the RA axis turns,
   the answer, and then a look every few seconds, spoken, while the bolts
   are turned. Turning the bolts moves the star as far as the mount moves,
   so an error of more than a few tenths of a degree takes it out of the
   picture: do it in stages, with `find` and `align` again in between.

Things to try with it, none of them built in because none has been tried: a
red or infra-red pass filter (the daytime sky is blue, Polaris is not), and
a polarising filter (the sky a right angle from the Sun, where the pole is
late in the day, is strongly polarised). Compare them with `find --record`
on the same afternoon, and refocus for each. In software the red pixels
alone were considered and left: on this sensor they see the sky half as
bright as the green and the star a little under half, so they gain almost
nothing in contrast and lose most of the light.

## The application

`./install.sh` puts **TelescopeYoke** in the applications menu, with
**TelescopeYoke (demo)** beside it for trying everything with nothing plugged
in. On Windows, `install.ps1` puts the same two in the Start Menu. From a
terminal it is `./ty app` (`.\ty app` on Windows).

To go straight to the demo on a computer with nothing set up:
`./install.sh --demo` installs only what the planner and the demo need and
then opens TelescopeYoke (demo). On Windows, double-clicking `try-demo.cmd`
does the same (it runs `install.ps1 -Demo`). With no Python there it offers
to fetch it; the 0.5.0 download does not, so install it first for that one.

It opens in a window of its own. The first time, or whenever something the
telescope needs is missing, it opens on a Welcome screen that lists what is
ready and what is not, with a button to the screen that deals with each:
Camera, Telescope, Plate solver, Webcam, Settings. After that it opens on
Tonight.

**Settings** is where your location, the telescope, the camera and how the
mount is reached are set, each with a note saying what it is. Saving checks
every value first and writes nothing if one is wrong. The settings live in
`config.toml`, which can still be edited by hand; saving from the
application changes only the values you changed, keeps the file's comments,
and leaves the previous version beside it as `config.toml.bak`.

Every move is shown as a plan first and happens only when you confirm it.
Stop is always at the top right. Closing the window ends whatever is running
and tells the mount to stop; if something is running it asks first.

`./ty console` gives the observing screens alone as a page in a browser on
the same computer, without the equipment and tools. The status page
(`serve.py`) is separate and stays read-only for watching from elsewhere in
the house.

## More than one telescope

A rig is one telescope with its own settings and files; use rigs when two
are set up at once. With one telescope, ignore them.

1. `./ty app --new-rig heq5` makes `rigs/heq5.toml`, starting from your
   `config.toml` (the site is the same garden) or from the example, and puts
   **TelescopeYoke (heq5)** in the applications menu or Start Menu. Names
   are letters, digits, `-` and `_`.
2. Open it and change what differs on its Settings screen: how the mount is
   reached, the serial lead's name, the telescope's focal length, the camera.
   Two leads with the same adapter name cannot be told apart by
   `serial_match`; give each rig a different one, or start its commands with
   `--port`.
3. Each rig's frames, pictures, calibration frames and remembered
   measurements are in `rigs/heq5/`. From a terminal, `./ty --rig heq5 ...`
   runs any command for it, and so does setting `TY_RIG=heq5`.
4. `./ty rigs`, or the Rigs screen, shows every rig and what its newest
   imaging run is doing. It reads files; it asks no mount anything.

One window runs one rig. The motion lock stops all of them. On Linux two
cameras through INDI need a different `[indi] port` each.

## Windows

telescopeyoke runs natively on Windows 10 and 11: no WSL, and no ASCOM unless
you choose to reach your ASCOM drivers through Alpaca ([Hardware](hardware.md#already-using-eqmod-or-ascom),
0.4.1 and later, tried on simulators only). What
has and has not been proven there is in [the table](validation.md#what-has-been-proven-feature-by-feature) and, in full, in
[validation.md](validation.md#what-has-and-has-not-been-proven-in-full).

**Ubuntu inside Windows (WSL)** runs the planner and the demo's commands, tried on 30 December 2026. It sees no USB device unless
each is passed through from Windows (`usbipd`), which nobody has tried with a camera or mount here: for the telescope
itself, use Windows as below or a computer running Ubuntu.

**Typing the commands.** These documents write them for Linux, as `./ty NAME`.
On Windows, in the project folder:

| Written here | Release 0.5.0 and later, or a clone | In release 0.4.2 and earlier |
|---|---|---|
| `./ty mount goto M27` | `.\ty mount goto M27` | `python mount.py goto M27` |
| `./ty doctor` | `.\ty doctor` | `python doctor.py` |

`.\ty` is `ty.cmd`, which runs `python ty`. Since 22 December 2026 the scripts
are in `scripts/`, so `python mount.py` works only in the older releases, whose
scripts are beside `ty`. Tried from the 0.5.0 zip on Windows 11 on
23 December 2026: the planner, the pretend mount's GoTo, the doctor and the
night analysis. `install.ps1` ran whole on a clean Windows 11 on 31 December 2026,
Python included (its y/n question has not been seen answered). The rest of this section writes the newer form.

1. In PowerShell in the project folder:

       .\install.ps1

   With no Python there it offers to fetch it from python.org and install it
   for you only, and then ASTAP with its stars (about 400 MB, `-Stars` later
   does the same); 64-bit Python 3.11 or newer put in by hand, with "Add
   python.exe to PATH" ticked, does as well.

   If Windows answers that running scripts is disabled, run it this once as
   `powershell -ExecutionPolicy Bypass -File .\install.ps1`. It installs the
   Python libraries and creates `config.toml`; it needs no administrator
   rights and changes no system setting. `.\ty doctor` then says what
   is still missing, and how to fix each thing.
   To try the demo and nothing else, double-click `try-demo.cmd` instead:
   it runs the same installer and then opens TelescopeYoke (demo). Windows
   may ask whether to run a file that came from the internet.
   If EQMOD or another ASCOM mount driver is installed, the doctor says so.
   Nothing is wrong and nothing of theirs is touched; telescopeyoke opens
   the mount's COM port itself, so close EQMOD (or NINA, or the SynScan app)
   while it has that mount, and the other way round. For a controller that
   is not a SynScan handset, `.\ty doctor --report --probe COM7` asks
   that port what it is without moving anything.
2. **Paths in `config.toml`** are written with forward slashes:
   `"C:/Program Files/astap"`. Inside double quotes a backslash starts an
   escape, so `"C:\Program Files\astap"` is an error. Single quotes also
   work: `'C:\Program Files\astap'`.
3. **Camera.** INDI does not run on Windows, so the camera is read through
   Altair's own library.
   - Download "Altair Camera SDK" from <https://www.altairastro.help>
     (Software downloads). Their site gives it only to a logged-in visitor,
     so register there first; this is the one step nothing can do for you.
     Leave the zip in your Downloads folder.
   - Plug the camera in and run `.\ty camera_setup`, or press "Set up
     the camera" under Tools in the console. It checks the camera is there
     and has a driver, takes `altaircam.py` and the 64-bit `altaircam.dll`
     out of the zip into `vendor\altair\`, loads the library and takes a
     test frame, saying at each step what it found. Those files are
     Altair's and are not part of this repository. `--check` only looks.
   - The driver: on the Windows 11 machine this was tried on, Windows gave
     the camera its own built-in driver (WinUSB) as soon as it was plugged
     in. An early GPCAM gets none. Where there is no working driver, `camera_setup` puts in Altair's own from the same zip: Windows asks you
     twice, and you say yes. AltairCapture from the same site brings the driver too; check the camera shows a picture
     in it, then close it, because only one program can hold the camera.
   - If frames are slow or cut off, open the camera and the USB hub it hangs
     from in Device Manager and, on the Power Management tab, untick "Allow
     the computer to turn off this device to save power".
4. **Mount.** The handset's lead shows up as a COM port, found by its
   adapter's name: `serial_match = "FTDI"` under `[mount]` suits the tested
   lead. A handset plugged in by its own USB socket is a Prolific PL2303
   port: install Prolific's driver and set `serial_match = "Prolific"`.
   `--port COM5` overrides the search. If nothing matches, the command
   refuses and lists the ports it saw; it never guesses one. Close EQMod,
   SharpCap, NINA or anything else holding the port.
   Mounts, cameras, focusers and filter wheels with an ASCOM driver: install [ASCOM Remote](https://github.com/ASCOMInitiative/ASCOMRemote),
   which answers for them on this computer, and choose alpaca with its address in Settings (tried on ASCOM's simulator only: [Mounts](mounts.md)).
   **Guiding** is PHD2's, from <https://openphdguiding.org/downloads/>, with your own profile in it. Turn on Tools > Enable Server once.
   TelescopeYoke starts PHD2 when a guided run needs it; with more than one profile, say in Settings which is this telescope's. Tried on
   Windows on PHD2's own simulator only (31 December 2026).
   **Rain warnings** (UK): `.\install.ps1 -Weather`. First tried that evening: the libraries went in and one would not load, as a clean Windows has not got Microsoft's Visual C++ runtime. It now fetches that from Microsoft first (Windows asks), and with it the rain watch, the airports and the nowcast answered there the same evening ("Rain and cloud" above).
5. **Plate solver.** Install ASTAP's command-line program, `astap_cli.exe`,
   and the D20 star database, both into `C:\Program Files\astap`. To keep
   them elsewhere, name them under `[solver]` in `config.toml`.
6. **Webcam.** Install ffmpeg and put it on PATH. List the cameras with `ffmpeg -list_devices true -f dshow -i dummy`
   and put the one that watches the telescope under `[webcam] device` in
   `config.toml`. The focusing aid's sounds need nothing installed: Windows plays them itself.
7. **Sending `--json` to a file.** The output is UTF-8. Windows PowerShell
   5.1 re-encodes what a program prints before `>` writes it; to keep it
   exact use `cmd /c "ty doctor --json > result.json"`, or PowerShell
   7.

## The demo and the application, in brief

A window opens on a pretend mount, camera and sky: a GoTo is
centred by plate solving (the demo's solves are the simulator's answers, worked out from the pretend
mount; the centring that uses them is the real code, and ASTAP's solving of real skies is proven
apart), the focusing aid follows a focuser you turn with
a button, and an imaging run stacks frames and rejects the ones taken after
you bring the cloud over. It runs the same commands as a real night and
keeps its files in a folder of its own (`demo/`), apart from anything real.
It is in the applications menu (or Start Menu) from then on as
**TelescopeYoke (demo)**.

The same from a terminal, a piece at a time:

```bash
./ty doctor                   # what is installed and connected
./ty tonight --demo           # tonight's report with made-up weather
./ty serve --demo             # the web page, on http://localhost:8080
./ty mount --demo goto M27    # drive a simulated mount
```

On Windows these are written `.\ty doctor`, `.\ty tonight --demo` and so on
([Typing the commands](#windows)).

**The application.** `./install.sh` puts **TelescopeYoke** and **TelescopeYoke
(demo)** in the applications menu (on Windows, `install.ps1` puts them in the
Start Menu). It opens in a window of its own, with no terminal and no
browser: Tonight, Targets, Imaging, Focus and Mount for observing; Camera,
Telescope, Plate solver and Webcam for setting the equipment up; the tools;
and the doctor, settings and logs. With a real mount, a move you make in
the application is checked with a dry run and shown as a plan, and goes
only when you confirm it. A night's schedule you have agreed runs its own
moves, each through the same limits and dry runs.
From a terminal it is `./ty app`, or `./ty app --demo`. It has not yet been
used with a real mount or camera.

## Moving to a newer release

To move to a newer release, close TelescopeYoke and stop anything running
from the old folder (an imaging run, the status page's service) and unpack
the new one beside it. An install made fresh from 0.5.0 on keeps your
settings and files apart from the program, in
`~/.local/share/telescopeyoke/data` (on Windows,
`%LOCALAPPDATA%\TelescopeYoke\data`): the new folder finds them there, so
copy only `vendor/` and the motion lock (below), and run its installer. An
older install keeps them in its own folder: copy across what it keeps of
yours, none of which is in the zip:

- your settings and place: `config.toml`, `rigs/`, `spots/`, `horizon/`;
- your records: `calibration/`, `reference/`, `candidates/`, `mosaics/`,
  `frames/`, `reports/`, `logs/`, `polaris-runs/`, `recordings/`, `clips/`;
- the camera makers' libraries you installed: `vendor/`;
- remembered measurements, which can be made again: `cache/`, `web/`.

Copy the motion lock, `MOTION_LOCKED`, too if there is one: it stops the
mount for a reason, and a new folder without it would not. Leave behind
files ending `.lock` or `.part` (left by programs now stopped). Then run
the new folder's `install.sh` (or `install.ps1`), which points the launchers
at it. The old folder is the way back. `git clone https://github.com/Ryan-Clinton/telescopeyoke` gets the newest
code instead, which changes from day to day. Either is proven on one
telescope (see [What it has been tried on](hardware.md)).

## What it needs from the computer

A 2017 four-core laptop (i7-7700HQ, 22 GB of memory, an SSD) runs all of this
with room to spare while the camera is the slow part. Capture, mount control
and the webcam must stay on the machine the hardware is plugged into. The
quality pass only needs a session's folder of raw frames, so it can be run on
a faster machine later if sessions grow into thousands of frames; the
telescope never depends on a second computer or on Wi-Fi to keep working.

## Building the Altair driver: one machine's notes

Not part of the ordinary install, and not tested by anything: this is what
built `indi_altair_ccd` on the author's laptop (Ubuntu 26.04, INDI 1.9.9,
October 2026). Tags and build files change; check the repository's own
instructions first.

    sudo apt install cmake libindi-dev libcfitsio-dev libnova-dev libusb-1.0-0-dev zlib1g-dev
    git clone --branch v1.9.9 https://github.com/indilib/indi-3rdparty
    cd indi-3rdparty/libaltaircam && cmake -DCMAKE_INSTALL_PREFIX=/usr -DCMAKE_POLICY_VERSION_MINIMUM=3.5 . \
        && make && sudo make install
    cd ../indi-toupbase     # CMakeLists.txt was first trimmed to the indi_altair_ccd target only
    cmake -DCMAKE_INSTALL_PREFIX=/usr -DCMAKE_POLICY_VERSION_MINIMUM=3.5 . \
        && make && sudo make install
