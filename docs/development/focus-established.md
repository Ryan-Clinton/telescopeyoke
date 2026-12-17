# Focusing with established software: what was found (17 December 2026)

The question (AGENTS.md, "Established solutions first"): can established software do the
autofocus that `focus.py` does now, keeping our camera, focuser and nightly automation?

## Ekos (KStars), the first choice

- Installed here: KStars 3.6.2, INDI 1.9.9, with focuser drivers that already speak protocols an
  Arduino can answer (`indi_moonlite_focus`, `indi_myfocuserpro2_focus`) and the simulators.
- Scripted from outside, tried on 17 December 2026 with the Simulators profile: `org.kde.kstars.Ekos`
  `setProfile`, `start`; then `/KStars/Ekos/Focus` gives `start`, `abort`, `capture`, `checkFocus(d)`,
  `canAutoFocus`, `setAutoFocusParameters`, and the signals `newStatus`, `newLog`, `newHFR(hfr, position)`.
  `start` ran a sweep by itself ("Focusing inward by 2,500 steps", capture, source detection with its
  own SEP) and reported each step over D-Bus. The CCD simulator showed no stars (it needs the GSC
  catalogue, not installed), so the run ended "No star was selected. Aborting": the failure is
  reported, not hidden. A full run is still to be seen (`docs/agents/owner-jobs.md`).
- While KStars runs, its indiserver holds INDI's one local socket name, so another indiserver on this
  laptop (`indimount.py serve`) cannot start: one INDI server for the night, or KStars closed.
- What it needs from us: the focuser on INDI (our firmware answering an existing driver's protocol),
  the camera on INDI (`camera.py`'s INDI backend), and the night handing both to Ekos for a focus.
  Ekos switches the camera's upload mode for focusing and back (its source).

## AstraFocus: not chosen

A Python library (`pip install astrafocus`, GPL-3.0; this project is MIT): a camera class with
`perform_exposure(texp)` and a focuser with `move_focuser_to_position(new_position)`; sweeps with a
V-curve or hyperbola fit on HFR from photutils' DAOStarFinder. No backlash handling in its docs or
source, 6 stars on GitHub and no releases: less established than what we have, so it does not meet
the rule's reason for using it.

## SEP

Not installed. Taken in through Ekos, which uses it for its own star detection, not on its own.

Sources: https://api.kde.org/kstars/html/group__FocusDBusInterface.html,
https://kstars-docs.kde.org/en/user_manual/ekos-focus.html, https://dgegen.github.io/astrafocus/api.html,
https://github.com/dgegen/astrafocus, https://kstars.kde.org/indi/focusers/

## Second pass (17 December 2026, about 05:00-05:15)

- **The star catalogue without the PPA.** INDI's own `gsc` and `gsc-data` packages for Ubuntu 26.04
  (`1.3+202609080545~ubuntu26.04.1`, from ppa.launchpadcontent.net/mutlaqja/ppa) were fetched and
  unpacked with `dpkg-deb -x` into `cache/gsc` (ignored by git): no PPA added, nothing installed,
  nothing upgraded. They depend only on libc6.
- **An INDI server of its own.** `indiserver -p 7699 -u cache/ekos-trial/indi.sock` with the
  telescope, CCD and focuser simulators runs beside any other (`-u` exists in 1.9.9), and an Ekos
  profile with host `localhost`, port 7699 ("TY focus trial" in `~/.local/share/kstars/userdb.sqlite`;
  the file before it is `cache/ekos-trial/userdb.sqlite.before`) connects to it without starting its
  own server. So Ekos and `indimount.py` need not take turns: one server, several clients.
- **Started by script.** KStars made its Ekos D-Bus objects only once its window was opened:
  `org.kde.KMainWindow.activateAction show_ekos`, then `Ekos.setProfile`, `Ekos.start`,
  `Focus.setAutoStarEnabled true`, `Focus.start`. The startup wizard is off
  (`RunStartupWizard=false` in `~/.config/kstarsrc`, the file before it kept beside the other).
- **Failure seen end to end.** With no stars in its frames Ekos tried four times, then
  "Autofocus failed, moving back to initial focus position 50,000." and status 3 (aborted) on
  D-Bus: the failure and the way back are its own, and a caller sees them.
- **Not yet: a run with stars.** The simulator's frames still had none. Whether the unpacked `gsc`
  answers was not tried: running the downloaded binary was refused by this session's permission
  check, so it waits for the owner's word.

### The Moonlite protocol, as INDI 1.9.9's driver speaks it (its source, moonlite.cpp)

Commands `:..#`, replies ending `#` (none read for any set command), 3 s timeout, polled every
500 ms. Connect: `:GV#` (two bytes, no `#`), then `:GP#`, `:C#`+`:GT#`, `:GD#`, `:GH#`.
Every poll `:GP#` and `:GT#`; `:GI#` ("01#"/"00#") while a move is under way. Move: `:SNxxxx#` then
`:FG#`; stop `:FQ#`; sync `:SPxxxx#`; positions 16-bit hex; temperature signed hex in half
degrees. No reverse or backlash setting in this driver (Ekos's own backlash and overscan do that).

What our firmware lacks for it, as the review said: a move that runs while the serial line is
still answered (`turn()` blocks), stop in the middle of a move, an absolute position the
controller reports, and that position surviving the Nano's restart when its port is opened.
