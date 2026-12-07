# Manual telescope steering

Status: TODO — revised 7 December 2026. Documentation only; do not interrupt the current Dec mechanical investigation to implement this.

## Objective

An electronic eyepiece with the equivalent of two motorised slow-motion dials. Watch live camera video while directly moving the RA and Dec axes, just as when looking through an eyepiece and turning the mount's dials.

## Requirements

- Reuse the existing lunar video capture capability and camera keeper for continuous live viewing. Prioritise low latency and responsiveness over image quality. Do not record video to disk.
- Four direct motor controls: RA+, RA−, Dec+, Dec−. Hold to move, release to stop, with a readily accessible Stop control.
- Three readily selectable motor speed presets: Fine (precise centring), Medium (moving around the live field) and Fast (coarse positioning). Default to Fine, show the selected speed, and reuse existing supported mount rates. No new speed-control engine or fixed numeric rates are required.
- Adjustable camera exposure and gain. Short exposures should allow a smooth live view; longer exposures naturally reduce the update rate.
- Keep camera and mount connections open during use. Reuse the existing motion and camera code.
- Choose the simplest responsive interface for the owner's PC. Phone/tablet access is desirable if straightforward. A standalone live-view window or lightweight LAN page is fine; there is no requirement to integrate with the existing web preview or observation dashboard.

The owner steers by watching the image. No image matching, direction calibration, orientation correction, coordinate transformations, target recognition, automatic positioning or mosaicking is required.

## Safety

Explicitly enable manual control; prevent concurrent automated movement (including diagnostic jobs). Retain existing movement limits, collision and solar avoidance, and emergency stop. Use bounded movement commands or a short control lease so motion stops on release, loss of control, disconnect or fault; do not automatically resume movement after reconnect. Stop and release control on exit.

If network-accessible, restrict control to the intended home LAN and authenticate movement requests. Keep the existing read-only port 8080 policy unchanged; any exception requires explicit agreement. No internet exposure.

## Done when

Verify the safety behaviour on the simulator, then demonstrate on the real mount that the owner can comfortably steer both axes from the PC while watching a responsive live image, without reconnecting hardware per movement. Confirm stop on release/disconnect and no conflicting automated movement. Report observed frame rate and latency; there is no fixed FPS target or separate performance research programme.

Keep it small. The measure of success is how naturally it feels to steer, not the sophistication of the software.
