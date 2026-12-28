# The security camera's cloud map: other cameras, INDI and KStars

[All docs](../README.md) · [The comparison](skycam-comparison.md) · [Offering a change to KStars](offering-to-kstars.md) · [to INDI](offering-to-indi.md)

28 December 2026. A design, from reading our source and theirs (KStars 07a1f4a, INDI's master). **Nothing here has been run yet.**

Building, trying other cameras and gathering evidence go on side by side. The cracked lens and the whole-night check limit what may be claimed, not
what may be built. The lens does see stars: 31 at 18:01 on 28 December, minutes before the telescope focused on stars.

## Another camera

The map itself needs only grey pictures and their times. What ties `skycam.py` to the Reolink:

| Where | What it assumes | Smallest change |
|---|---|---|
| `capture()` | a camera is anything with `snap(path)`, already an argument | none |
| `capture()` | the picture is upside down (`[::-1, ::-1]`) | the camera says which way up it is |
| `watch()`, `watch_plain()`, `calibrate()` | `OnTheSky` turns the camera to a saved framing | a fixed camera skips it |
| `find_pointing()` | a lens of 1200 to 2400 pixels a radian, right for a 2560-pixel picture | the range in proportion to the picture's width |
| `clear_signal()` | the Reolink's own brightness curve, 0.345 a magnitude | measured for each camera from one clear sky |
| `picture()` | the label's place, for 2560 by 1920 | in proportion |
| `CALIBRATION`, `RECORD`, `LAST` | one camera | a name for each |

**First the laptop's webcam (HP HD Camera), before any of that.** Its longest exposure is 0.8 s. One burst of stills under a clear dark sky, looked at
offline, says whether it sees stars at all; only then is it worth an adapter. It needs the lid turned to the sky and the guide camera idle, since both are on the
same USB 2 controller and the guide camera has stalled on USB before. A phone or a GoPro is tried the same way, one burst first.

## KStars and Ekos: no change to KStars needed to try it

- **Drawing the cloud.** KStars draws a terrain picture over the sky by azimuth and altitude, see-through where the picture is, and loads another when the file's name
  changes, which D-Bus can do while it runs (`setOption terrainSource`; `terrainrenderer.cpp`). So the map can be a picture: green where stars are seen, red where
  they are missing, nothing where the camera does not look. It uses the place of the person's own terrain picture, which would have to be drawn into it.
- **Choosing targets round it.** A running Ekos takes a new artificial horizon (`artificial_horizon_import`, `message.cpp`), and its scheduler keeps to it for jobs that
  enforce it. Cloud low in one direction can be a raised piece of horizon there. A horizon blocks everything under its line, so a clear gap below cloud is lost.
- **On our own rig** `schedule.py` chooses the targets, not Ekos's scheduler, so that is where directions would be used first, once they are shown to foretell
  the telescope's stars.

A change to KStars is worth writing only if these two show something useful and fall short of it.

## INDI

Weather Watcher reads a cloud figure from a file or the web, so one number needs no driver of ours. It has no place for directions, and with weather control on, an alert
makes Ekos's scheduler park. On our rig that control stays off ([Roadmap](../roadmap.md)). INDI has no property for a map: that is a question for its developers once
there is a working picture to show them.

## Rules for all of it

- Sky out of view, an old look or too few stars is unknown, never clear.
- Cloud is never a safety signal, and it parks nothing.
- Tried on kept looks first (`cache/skycam.jsonl` has patchy, clear and clouded ones).
- Nothing is offered or sent to anyone without the owner's go.

## Order

1. The kept looks drawn in a sealed KStars, by day (inside `ekospolar.sealed`: a home folder and a network of its own, so nothing started there reaches the real settings or the internet). A first
   try on 28 December, on a plain `dbus-run-session`, started the installed one instead, on the real settings, and it crashed five times; the settings and
   the live session came to no harm.
2. The same looks as a raised horizon in Ekos's scheduler, on its simulators.
3. One burst from the webcam on a clear night.
4. The whole-night check, on any night that offers it ([owner-jobs](../agents/owner-jobs.md)).
