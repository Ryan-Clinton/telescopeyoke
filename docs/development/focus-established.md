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
