# Manual telescope steering

Status: first version on the pretend mount, 7 December 2026 (`steer.py`, `console/steer.html`, `tests/test_steer.py`). Done: hold/release on a 0.6 s lease the laptop enforces, Stop and spacebar, taps, speed 1-8, one page at a time, replayed moves refused, a passphrase key in a header, the mount held for the session (anything else that moves it gets MOUNT_IN_USE), the limits checked at the start and on the measured motion 1 s ahead, `--lan` for private addresses addressed by IP only. Not yet: the live picture on the page, picture-direction buttons (they are motor axes for now), and the real mount. `--lan` is the narrow exception to the read-only rule this page proposed; port 8080 and the console are unchanged.

## Objective

An electronic eyepiece with the equivalent of two motorised slow-motion dials. Watch live camera video while directly moving the RA and Dec axes, just as when looking through an eyepiece and turning the mount's dials.

## Requirements

- Reuse the existing lunar video capture capability and camera keeper for continuous live viewing. Prioritise low latency and responsiveness over image quality. Do not record video to disk.
- Four direct motor controls: RA+, RA−, Dec+, Dec−. Hold to move, release to stop, with a readily accessible Stop control.
- Three readily selectable motor speed presets: Fine (precise centring), Medium (moving around the live field) and Fast (coarse positioning). Default to Fine, show the selected speed, and reuse existing supported mount rates. No new speed-control engine or fixed numeric rates are required.
- Adjustable camera exposure and gain. Short exposures should allow a smooth live view; longer exposures naturally reduce the update rate.
- Keep camera and mount connections open during use. Reuse the existing motion and camera code.
- Choose the simplest responsive interface for the owner's PC. Phone/tablet access is desirable if straightforward. A standalone live-view window or lightweight LAN page is fine; there is no requirement to integrate with the existing web preview or observation dashboard.

- Added 11 December 2026 (the owner: "instead of dec + - ra + - i could also have up down left right"): a button on the page swaps the four motor buttons for Up, Down, Left and Right as someone behind the tube sees the sky (height and bearing). Both motors turn together on variable rates, in the mix the parallactic angle gives where the tube points (`steer.sky_rates`, the mount's geometry from `landmark.altaz`), worked out again every half second while held. Left and right are refused above 87° up, and a mix that would turn an axis faster than 3°/s (near the pole) is refused in favour of the RA and Dec buttons. Tried on the pretend mount on both sides of the pier; not yet on the real mount.

The owner steers by watching the image. No image matching, direction calibration, orientation correction, coordinate transformations, target recognition, automatic positioning or mosaicking is required.

## Safety

Explicitly enable manual control; prevent concurrent automated movement (including diagnostic jobs). Retain existing movement limits, collision and solar avoidance, and emergency stop. Use bounded movement commands or a short control lease so motion stops on release, loss of control, disconnect or fault; do not automatically resume movement after reconnect. Stop and release control on exit.

If network-accessible, restrict control to the intended home LAN and authenticate movement requests. Keep the existing read-only port 8080 policy unchanged; any exception requires explicit agreement. No internet exposure.

## Done when

Verify the safety behaviour on the simulator, then demonstrate on the real mount that the owner can comfortably steer both axes from the PC while watching a responsive live image, without reconnecting hardware per movement. Confirm stop on release/disconnect and no conflicting automated movement. Report observed frame rate and latency; there is no fixed FPS target or separate performance research programme.

Keep it small. The measure of success is how naturally it feels to steer, not the sophistication of the software.

## As built, and what is still open (13 December 2026)

Done: the picture's age shows under it, in red past 3 s ("not live"); the
page fetches it every 0.3 s. Speed starts at 8 with Fast (8), Medium (6) and
Fine (4) buttons. A stop carries the page's move number, so a renewal sent
before it but arriving after cannot restart the motor. The watcher and the
halt catch a `Refusal` (a `SystemExit`) as well as errors. Tracking is turned
off when steering starts (with it on, every RA move had the sidereal rate
added). With no picture at all the page says "NO PICTURE" in red. The age
is the JPEG's, written as each frame arrives, so it trails the capture by
the frame's download; steering is not refused on a stale picture, which
the owner may steer without (watching the tube, `--no-picture`). The limit tests
patch `mounts.where`, which `Steering.inside` uses.

Open, in this order:
- The live view is still a still exposure each 0.3 s, written as a JPEG;
  measure its real delay (a moving light, a clock) when the kit is next in,
  then decide whether the lunar video capture serves better.
- Arrows that move the picture up, down, left or right using both motors
  from landmark.py's measured mapping, measured afresh after the mount moves
  indoors (the saved one is from outdoors; the horizon mode assumes polar
  alignment, which an indoor mount lacks).
- The 2° altitude check assumes the outdoor site and alignment; indoors it
  may refuse or allow wrongly. Settle it when the mount is set up there.
- Exposure and gain on the page; go home, remember and return to a target
  (`indoor-light`, kept apart from the LED), with a clear handover to
  landmark.py's commands.
- A mount that stops answering delays a stop as much as a move: one serial
  link, so a dead link cannot be stopped from here. What can still be cut:
  the link's reply timeout and any commands sent ahead of a stop; to be
  measured on the mount.
